# 2026-12-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-02 "Implement TurnBudgetPreToolGate with TurnBudgetCounter and code-workspace ceilings": https://github.com/dmitry-ai/harness/issues/521
from __future__ import annotations
from pathlib import Path
import json
import sqlite3
import sys
import tempfile
import time
import unittest
import uuid
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
# @used-by :meth:`TurnBudgetPreToolGateTests.test_pre_tool_gate_skips_untracked_missing_context_and_child_conversations()`
def _create_child_db(backend: Path, child_cid: str, parent_cid: str) -> Path:
	db_path = backend / 'conversation_summaries.db'
	db_path.parent.mkdir(parents=True, exist_ok=True)
	conn = sqlite3.connect(str(db_path))
	try:
		conn.execute('CREATE TABLE conversation_summaries (conversation_id TEXT PRIMARY KEY, parent_conversation_id TEXT)')
		conn.execute('INSERT INTO conversation_summaries (conversation_id, parent_conversation_id) VALUES (?, ?)', (child_cid, parent_cid))
		conn.commit()
	finally:
		conn.close()
	return db_path
# @used-by :meth:`TurnBudgetPreToolGateTests.test_pre_tool_gate_allows_long_code_runs_and_blocks_client_compaction_ceiling()`
# @used-by :meth:`TurnBudgetPreToolGateTests.test_pre_tool_gate_latency_stays_fast_on_multi_megabyte_transcript()`
# @used-by :meth:`TurnBudgetPreToolGateTests.test_pre_tool_gate_recovery_exemptions_pass_through_when_tripped_and_reject_chaining()`
# @used-by :meth:`TurnBudgetPreToolGateTests.test_pre_tool_gate_recovery_exemptions_reject_attached_flags_glued_quotes_substitution_and_redirection()`
# @used-by :meth:`TurnBudgetPreToolGateTests.test_pre_tool_gate_registry_discovery_code_autonomy_and_client_blocking()`
# @used-by :meth:`TurnBudgetPreToolGateTests.test_pre_tool_gate_routes_launcher_handoff_and_enforces_client_project_ceilings()`
# @used-by :meth:`TurnBudgetPreToolGateTests.test_pre_tool_gate_skips_untracked_missing_context_and_child_conversations()`
def _seed_tracked_turn(base: Path, name: str, *, client_project: bool=False, turn_key: str='turnkey001', checkpoints: int=0, prior_checkpoints: int=0, initial_steps: int | None=None) -> dict:
	proj = base / name
	turns_dir = proj / '\ua616/data/turns'
	turns_dir.mkdir(parents=True, exist_ok=True)
	if client_project:
		(proj / '\ua616/project.json').write_text(json.dumps({'job_id': '~123'}), encoding='utf-8')
	cid = str(uuid.uuid4())
	backend = base / 'ag_backend'
	tpath = backend / 'brain' / cid / '.system_generated/logs/transcript_full.jsonl'
	rows: list[dict] = [{'step_index': 0, 'type': 'USER_INPUT', 'content': 'Previous turn'}]
	step = 1
	for _ in range(prior_checkpoints):
		rows.append({'step_index': step, 'type': 'CHECKPOINT', 'content': 'Old compaction'})
		step += 1
	active_user_step = step
	rows.append({'step_index': active_user_step, 'type': 'USER_INPUT', 'content': 'Current turn'})
	step += 1
	for _ in range(checkpoints):
		rows.append({'step_index': step, 'type': 'CHECKPOINT', 'content': 'Active compaction'})
		step += 1
	_write_jsonl(tpath, rows)
	turn_state = {'conversation_id': cid, 'key': turn_key, 'native_start_step': active_user_step, 'native_turn_id': f'ag-{cid}-{active_user_step}', 'status': 'open'}
	(turns_dir / f'{turn_key}.json').write_text(json.dumps(turn_state), encoding='utf-8')
	if None is not initial_steps:
		budget = {'conversation_id': cid, 'tool_step_count': initial_steps, 'turn_key': turn_key, 'updated_at': '2026-12-02T00:00:00+00:00'}
		(turns_dir / f'{turn_key}-budget.json').write_text(json.dumps(budget), encoding='utf-8')
	payload = {'conversationId': cid, 'cwd': str(proj), 'transcriptPath': str(tpath)}
	return {'backend': backend, 'cid': cid, 'payload': payload, 'proj': proj, 'tpath': tpath, 'turn_key': turn_key, 'turns_dir': turns_dir}
# @used-by :func:`_seed_tracked_turn()`
# @used-by :meth:`TurnBudgetPreToolGateTests.test_pre_tool_gate_latency_stays_fast_on_multi_megabyte_transcript()`
# @used-by :meth:`TurnBudgetPreToolGateTests.test_pre_tool_gate_multi_job_launcher_with_lazy_proxy_binds_open_turn_not_stale_handoff()`
# @used-by :meth:`TurnBudgetPreToolGateTests.test_pre_tool_gate_routes_launcher_handoff_and_enforces_client_project_ceilings()`
# @used-by :meth:`TurnBudgetPreToolGateTests.test_pre_tool_gate_skips_untracked_missing_context_and_child_conversations()`
# @used-by :meth:`TurnBudgetPreToolGateTests.test_turn_budget_counter_o1_persistence_and_trace_event_cache_checkpoints()`
def _write_jsonl(path: Path, rows: list[dict]) -> None:
	path.parent.mkdir(parents=True, exist_ok=True)
	path.write_text(''.join((json.dumps(row, ensure_ascii=False) + '\n' for row in rows)), encoding='utf-8')
# @used-by :mod:`unittest`
class TurnBudgetPreToolGateTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_aux_turn_suffixes_excludes_budget_sidecar_from_turn_state_iteration(self) -> None:
		from Df.Harness.lib.completion_core import NON_TURN_STATE_SUFFIXES
		from Df.Harness.lib.hook_runtime_ops import AUX_TURN_SUFFIXES, dfh_iter_turn_state_files
		from Df.Harness.lib.journal_integrity_ops import dfh_turn_index_for_project
		self.assertIn('-budget.json', AUX_TURN_SUFFIXES)
		self.assertIn('-budget.json', NON_TURN_STATE_SUFFIXES)
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve()
			turns_dir = proj / '\ua616/data/turns'
			turns_dir.mkdir(parents=True)
			(turns_dir / 'abc123.json').write_text(json.dumps({'conversation_id': 'c1', 'key': 'abc123', 'status': 'open'}), encoding='utf-8')
			(turns_dir / 'abc123-budget.json').write_text(json.dumps({'conversation_id': 'c1', 'tool_step_count': 42, 'turn_key': 'abc123'}), encoding='utf-8')
			loaded = dfh_iter_turn_state_files(turns_dir)
			self.assertEqual(['abc123.json'], [p.name for p, _ in loaded])
			by_key, _ = dfh_turn_index_for_project(proj)
			self.assertEqual({'abc123'}, set(by_key.keys()))
			self.assertEqual('open', by_key['abc123'].get('status'))
	# 2026-12-02 "Disable hard code-workspace volume ceilings in BudgetEvaluator and TurnBudgetPreToolGate": https://github.com/dmitry-ai/harness/issues/535
	# @used-by :mod:`unittest`
	def test_budget_evaluator_disables_code_workspace_ceilings_while_preserving_client_scoping(self) -> None:
		from Df.Harness.Completion.BudgetEvaluator import BudgetEvaluator
		import inspect
		params = inspect.signature(BudgetEvaluator.__init__).parameters
		for removed in ('code_max_checkpoints', 'code_max_tool_steps', 'code_max_window_5h_steps', 'enforce_code_workspace'):
			self.assertNotIn(removed, params)
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			code_proj = base / 'code-repo'
			(code_proj / '\ua616/data/turns').mkdir(parents=True)
			long_run = {'compaction': {'checkpoint_steps': [1, 2, 3, 4, 5, 6, 7, 8]}, 'delegation': {'tool_step_count': 1200}, 'touched_files': [], 'turn_id': 'ag-1'}
			st_code = BudgetEvaluator(code_proj, long_run).run()
			self.assertFalse(st_code['client_artifacts_scoped'])
			self.assertFalse(st_code['graceful_checkpoint_required'], st_code)
			self.assertEqual(8, st_code['checkpoint_count'])
			self.assertEqual(1200, st_code['tool_step_count'])
			client_proj = base / 'client-job'
			(client_proj / '\ua616/data/turns').mkdir(parents=True)
			(client_proj / '\ua616/project.json').write_text(json.dumps({'job_id': '~55'}), encoding='utf-8')
			client_steps = {'compaction': {'checkpoint_steps': []}, 'delegation': {'tool_step_count': 120}, 'touched_files': [], 'turn_id': 'ag-4'}
			st_client = BudgetEvaluator(client_proj, client_steps).run()
			# 2026-12-08 "Disable client volume ceilings and prohibit rotation or compaction blocked-report exits": https://github.com/dmitry-ai/harness/issues/629
			self.assertTrue(st_client['client_artifacts_scoped'])
			self.assertFalse(st_client['graceful_checkpoint_required'], st_client)
			self.assertEqual(120, st_client['tool_step_count'])
			client_cp = {'compaction': {'checkpoint_steps': [10, 20]}, 'delegation': {'tool_step_count': 5}, 'touched_files': [], 'turn_id': 'ag-5'}
			st_explicit = BudgetEvaluator(client_proj, client_cp, max_checkpoints=2, max_tool_steps=120, max_window_5h_steps=400).run()
			self.assertFalse(st_explicit['graceful_checkpoint_required'])
			self.assertIsNone(st_explicit['max_checkpoints'])
			self.assertIsNone(st_explicit['max_tool_steps'])
			self.assertIsNone(st_explicit['max_window_5h_tool_steps'])
	# @used-by :mod:`unittest`
	def test_pre_tool_gate_allows_long_code_runs_and_blocks_client_compaction_ceiling(self) -> None:
		from Df.Harness.Gate.TurnTelemetryRecorder import TurnTelemetryRecorder
		from Df.Harness.lib.hook_trace_cache import dfh_clear_in_process_trace_cache
		dfh_clear_in_process_trace_cache()
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			long_code = _seed_tracked_turn(base, 'overnight-code', client_project=False, checkpoints=10, prior_checkpoints=5, initial_steps=1000)
			self.assertIsNotNone(TurnTelemetryRecorder.record_allowed_step_telemetry('write_file', {'Path': str(long_code['proj'] / 'app.py'), 'Content': 'x = 1\n'}, long_code['payload'], backend_override=long_code['backend']))
			saved = json.loads((long_code['turns_dir'] / f"{long_code['turn_key']}-budget.json").read_text(encoding='utf-8'))
			self.assertEqual(1001, saved['tool_step_count'])
			under_client = _seed_tracked_turn(base, 'under-client-cp', client_project=True, checkpoints=1, prior_checkpoints=3, initial_steps=5)
			self.assertIsNotNone(TurnTelemetryRecorder.record_allowed_step_telemetry('edit_file', {'Path': str(under_client['proj'] / 'draft.md')}, under_client['payload'], backend_override=under_client['backend']))
			# 2026-12-08 "Disable client volume ceilings and prohibit rotation or compaction blocked-report exits": https://github.com/dmitry-ai/harness/issues/629
			over_client = _seed_tracked_turn(base, 'over-client-cp', client_project=True, checkpoints=2, prior_checkpoints=0, initial_steps=5)
			self.assertIsNotNone(TurnTelemetryRecorder.record_allowed_step_telemetry('write_file', {'Path': str(over_client['proj'] / 'draft.md'), 'Content': 'x\n'}, over_client['payload'], backend_override=over_client['backend']))
			saved_client = json.loads((over_client['turns_dir'] / f"{over_client['turn_key']}-budget.json").read_text(encoding='utf-8'))
			self.assertEqual(6, saved_client['tool_step_count'])
	# @used-by :mod:`unittest`
	def test_pre_tool_gate_latency_stays_fast_on_multi_megabyte_transcript(self) -> None:
		from Df.Harness.Gate.TurnTelemetryRecorder import TurnTelemetryRecorder
		from Df.Harness.Hook.TraceEventCache import TraceEventCache
		from Df.Harness.lib.hook_trace_cache import dfh_clear_in_process_trace_cache
		dfh_clear_in_process_trace_cache()
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			seeded = _seed_tracked_turn(base, 'big-repo', initial_steps=10)
			blob = ('line ' + ('x' * 120) + '\n') * 120
			rows = [{'step_index': 0, 'type': 'USER_INPUT', 'content': 'Large turn'}]
			step = 1
			while 4_000_000 > len(rows) * 15_000:
				rows.append({'step_index': step, 'type': 'GENERIC', 'content': blob})
				step += 1
			_write_jsonl(seeded['tpath'], rows)
			TraceEventCache(seeded['tpath'], cwd=seeded['proj']).run()
			TurnTelemetryRecorder.record_allowed_step_telemetry('write_file', {'Path': str(seeded['proj'] / 'a.py')}, seeded['payload'], backend_override=seeded['backend'])
			t0 = time.perf_counter()
			res = TurnTelemetryRecorder.record_allowed_step_telemetry('edit_file', {'Path': str(seeded['proj'] / 'a.py')}, seeded['payload'], backend_override=seeded['backend'])
			elapsed = time.perf_counter() - t0
			self.assertIsNotNone(res)
			self.assertLess(elapsed, 0.25, f'Warm PreToolUse latency too high: {elapsed:.4f}s')
	# @used-by :mod:`unittest`
	def test_pre_tool_gate_multi_job_launcher_with_lazy_proxy_binds_open_turn_not_stale_handoff(self) -> None:
		from Df.Harness.Gate.TurnTelemetryRecorder import TurnTelemetryRecorder
		from Df.Harness.Hook.LazyTranscriptRowProxy import LazyTranscriptRowProxy
		from Df.Harness.Hook.TraceEventCache import TraceEventCache
		from Df.Harness.lib.hook_trace_cache import dfh_clear_in_process_trace_cache
		dfh_clear_in_process_trace_cache()
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			launcher = base / 'launcher'
			(launcher / '\ua616/data/turns').mkdir(parents=True)
			old_job = base / 'old-job-111'
			(old_job / '\ua616/data/turns').mkdir(parents=True)
			(old_job / '\ua616/project.json').write_text(json.dumps({'job_id': '~111111111111111111'}), encoding='utf-8')
			cid = str(uuid.uuid4())
			tpath = base / 'ag/brain' / cid / '.system_generated/logs/transcript_full.jsonl'
			rows = [
				{'step_index': 0, 'type': 'USER_INPUT', 'content': '/upwork-init https://www.upwork.com/jobs/~111111111111111111'},
				{'step_index': 1, 'type': 'GENERIC', 'content': 'Q' * 2048},
				{'step_index': 4, 'type': 'USER_INPUT', 'content': '/upwork-init https://www.upwork.com/jobs/~222222222222222222'},
				{'step_index': 5, 'type': 'GENERIC', 'content': 'R' * 2048},
			]
			_write_jsonl(tpath, rows)
			old_st = {'conversation_id': cid, 'handed_off_to': {'job_id': '~111111111111111111', 'project_root': str(old_job)}, 'key': 'oldhandoff', 'native_start_step': 0, 'native_turn_id': f'ag-{cid}-0', 'status': 'handed_off'}
			new_st = {'conversation_id': cid, 'key': 'newopenkey', 'native_start_step': 4, 'native_turn_id': f'ag-{cid}-4', 'status': 'open'}
			(launcher / '\ua616/data/turns/oldhandoff.json').write_text(json.dumps(old_st), encoding='utf-8')
			(launcher / '\ua616/data/turns/newopenkey.json').write_text(json.dumps(new_st), encoding='utf-8')
			(old_job / '\ua616/data/turns/oldhandoff-budget.json').write_text(json.dumps({'conversation_id': cid, 'tool_step_count': 500, 'turn_key': 'oldhandoff'}), encoding='utf-8')
			TraceEventCache(tpath, cwd=launcher).run()
			dfh_clear_in_process_trace_cache()
			pay = {'conversationId': cid, 'cwd': str(launcher), 'transcriptPath': str(tpath)}
			self.assertIsNotNone(TurnTelemetryRecorder.record_allowed_step_telemetry('write_file', {'Path': str(launcher / 'notes.md')}, pay))
			saved = json.loads((launcher / '\ua616/data/turns/newopenkey-budget.json').read_text(encoding='utf-8'))
			self.assertEqual(1, saved['tool_step_count'])
			self.assertFalse((launcher / '\ua616/data/turns/oldhandoff-budget.json').exists())
			cached = TraceEventCache(tpath, cwd=launcher).run()
			self.assertTrue(isinstance(cached[1], LazyTranscriptRowProxy) and (not cached[1].is_hydrated))
			self.assertTrue(isinstance(cached[3], LazyTranscriptRowProxy) and (not cached[3].is_hydrated))
	# @used-by :mod:`unittest`
	def test_pre_tool_gate_recovery_exemptions_pass_through_when_tripped_and_reject_chaining(self) -> None:
		from Df.Harness.Gate.RecoveryExemptionPolicy import RecoveryExemptionPolicy
		from Df.Harness.Gate.TurnTelemetryRecorder import TurnTelemetryRecorder
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			seeded = _seed_tracked_turn(base, 'tripped-client', client_project=True, initial_steps=150)
			pay = seeded['payload']
			proj_s = str(seeded['proj'])
			# 2026-12-08 "Disable client volume ceilings and prohibit rotation or compaction blocked-report exits": https://github.com/dmitry-ai/harness/issues/629
			self.assertTrue(RecoveryExemptionPolicy.is_recovery_exempt('write_file', {'Path': str(seeded['proj'] / '\ua616/data/continuation.md'), 'Content': 'State\n'}))
			self.assertTrue(RecoveryExemptionPolicy.is_recovery_exempt('edit_file', {'Path': str(seeded['proj'] / '\ua616/data/scratch/answer-turn1.md'), 'Target': 'a', 'Replacement': 'b'}))
			self.assertFalse(RecoveryExemptionPolicy.is_recovery_exempt('write_file', {'Path': str(seeded['proj'] / '\ua616/data/scratch/../../src/app.py'), 'Content': 'x = 1\n'}))
			exempt_cmds = ('answer-check', 'answer-prepare', 'recover-checkpoint', 'arch-check', 'arch-record-review', 'lite-enable', 'lite-disable', 'lite-status', 'git-read', 'worktree-status', 'land-status')
			for sub in exempt_cmds:
				cmd = f'python "C:/work/scripts/harness.py" {sub} "{proj_s}"'
				self.assertTrue(RecoveryExemptionPolicy.is_recovery_exempt('run_command', {'CommandLine': cmd}), f'Expected exemption for {sub}')
			self.assertFalse(RecoveryExemptionPolicy.is_recovery_exempt('run_command', {'CommandLine': f'python "C:/work/scripts/harness.py" arch-prepare "{proj_s}"'}))
			self.assertFalse(RecoveryExemptionPolicy.is_recovery_exempt('run_command', {'CommandLine': f'python scripts/harness.py answer-check "{proj_s}" && python evil.py'}))
			self.assertFalse(RecoveryExemptionPolicy.is_recovery_exempt('run_command', {'CommandLine': 'python -c "print(1)" harness.py answer-check'}))
			self.assertIsNotNone(TurnTelemetryRecorder.record_allowed_step_telemetry('write_file', {'Path': str(seeded['proj'] / 'app.py'), 'Content': 'x = 1\n'}, pay, backend_override=seeded['backend']))
	# @used-by :mod:`unittest`
	def test_pre_tool_gate_recovery_exemptions_reject_attached_flags_glued_quotes_substitution_and_redirection(self) -> None:
		from Df.Harness.Gate.RecoveryExemptionPolicy import RecoveryExemptionPolicy
		from Df.Harness.Gate.TurnTelemetryRecorder import TurnTelemetryRecorder
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			seeded = _seed_tracked_turn(base, 'hardened-client', client_project=True, initial_steps=150)
			pay = seeded['payload']
			proj_s = str(seeded['proj'])
			# 2026-12-08 "Disable client volume ceilings and prohibit rotation or compaction blocked-report exits": https://github.com/dmitry-ai/harness/issues/629
			self.assertTrue(RecoveryExemptionPolicy.is_recovery_exempt('run_command', {'CommandLine': f'python -B -I -u "C:/Program Files (x86)/scripts/harness.py" answer-check "{proj_s}"'}))
			blocked_cmds = (
				'python -c"print(1)" harness.py answer-check',
				'python -mpytest harness.py answer-check',
				'python -Wignore harness.py answer-check',
				'python -X harness.py git-read',
				'python -i harness.py git-read',
				'python harness.py git-read "a"&&evil.exe"b"',
				'python harness.py git-read "a";evil.exe"b"',
				'python harness.py git-read "$(evil)"',
				'python harness.py git-read "`evil`"',
				'python harness.py git-read > app.py',
				'python harness.py git-read < in.txt',
				'python harness.py git-read (python evil.py)',
				'python harness.py git-read @(python evil.py)',
				'python harness.py git-read \\" ; evil \\"',
				'python harness.py git-read ^" && evil ^"',
				"python harness.py git-read $'\\'' ; evil # '",
				'python harness.py git-read "a\\" " && evil ""',
				"python harness.py git-read ' & python evil.py '",
				"python harness.py git-read ' || evil '",
				"python harness.py git-read ' | evil '",
				"python harness.py git-read ' > app.py '",
				"python harness.py git-read ' (evil) '",
				'python harness.py git-read "a\u201d ; evil \u201c"',
				'python harness.py git-read "a\u201c(evil)\u201d"',
				'python -c"print(1) # /harness.py" git-read',
				'python "-cprint(1) # /harness.py" git-read',
				'python harness.py git-read \'"\' (python evil.py) \'"\'',
				'python harness.py git-read \'"\' @(python evil.py) \'"\'',
				"python -X'a -m pytest /harness.py' git-read",
			)
			for cmd in blocked_cmds:
				self.assertFalse(RecoveryExemptionPolicy.is_recovery_exempt('run_command', {'CommandLine': cmd}), f'Must not exempt bypass command: {cmd}')
			self.assertIsNotNone(TurnTelemetryRecorder.record_allowed_step_telemetry('run_command', {'CommandLine': blocked_cmds[0]}, pay, backend_override=seeded['backend']))
	# @used-by :mod:`unittest`
	def test_pre_tool_gate_registry_discovery_code_autonomy_and_client_blocking(self) -> None:
		from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
		from Df.Harness.Gate.TurnTelemetryRecorder import TurnTelemetryRecorder
		from Df.Harness.Hook.RulesServerGate import RulesServerGate
		from agent_tools.gates import discover_pre_tool_gates
		expected_tools = frozenset({'write_file', 'edit_file', 'run_command', 'invoke_subagent'})
		self.assertNotIn('turn_budget', PreToolRegistry.BUILTIN_TOOLS_MANIFEST)
		self.assertEqual(expected_tools, TurnTelemetryRecorder.STEP_TOOLS)
		for tool_name in (*expected_tools, 'read_file'):
			names = [g['name'] for g in discover_pre_tool_gates(tool_name=tool_name)]
			self.assertNotIn('EXEC-4-TURN-BUDGET-GATE', names)
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			code_seeded = _seed_tracked_turn(base, 'code-repo', client_project=False, checkpoints=6, initial_steps=500)
			self.assertIsNotNone(TurnTelemetryRecorder.record_allowed_step_telemetry('write_file', {'Path': str(code_seeded['proj'] / 'app.py')}, code_seeded['payload'], backend_override=code_seeded['backend']))
			self.assertIsNotNone(TurnTelemetryRecorder.record_allowed_step_telemetry('invoke_subagent', {'TypeName': 'research', 'Role': 'Check', 'Prompt': 'Go'}, code_seeded['payload'], backend_override=code_seeded['backend']))
			# 2026-12-08 "Disable client volume ceilings and prohibit rotation or compaction blocked-report exits": https://github.com/dmitry-ai/harness/issues/629
			client_seeded = _seed_tracked_turn(base, 'client-repo', client_project=True, checkpoints=4, initial_steps=500)
			dec = RulesServerGate({**client_seeded['payload'], 'toolCall': {'name': 'invoke_subagent', 'args': {'TypeName': 'research', 'Role': 'Check', 'Prompt': 'Go'}}}).run()
			self.assertEqual('allow', dec['decision'])
			saved_cli = json.loads((client_seeded['turns_dir'] / f"{client_seeded['turn_key']}-budget.json").read_text(encoding='utf-8'))
			self.assertEqual(501, saved_cli['tool_step_count'])
	# @used-by :mod:`unittest`
	# 2026-12-09 "Retire TurnBudgetPreToolGate and record post-allow telemetry via TurnTelemetryRecorder": https://github.com/dmitry-ai/harness/issues/642
	def test_pre_tool_gate_routes_launcher_handoff_and_enforces_client_project_ceilings(self) -> None:
		from Df.Harness.Gate.TurnTelemetryRecorder import TurnTelemetryRecorder
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			launcher = base / 'launcher'
			(launcher / '\ua616/data/turns').mkdir(parents=True)
			target = _seed_tracked_turn(base, 'client-target', client_project=True, turn_key='clienttk1', initial_steps=119)
			handoff_state = {'conversation_id': target['cid'], 'handed_off_to': {'project_root': str(target['proj'])}, 'key': 'launchtk1', 'native_start_step': 1, 'native_turn_id': f"ag-{target['cid']}-1", 'status': 'handed_off'}
			(launcher / '\ua616/data/turns/launchtk1.json').write_text(json.dumps(handoff_state), encoding='utf-8')
			# 2026-12-08 "Disable client volume ceilings and prohibit rotation or compaction blocked-report exits": https://github.com/dmitry-ai/harness/issues/629
			pay = {'conversationId': target['cid'], 'cwd': str(launcher), 'transcriptPath': str(target['tpath'])}
			self.assertIsNotNone(TurnTelemetryRecorder.record_allowed_step_telemetry('write_file', {'Path': str(target['proj'] / 'Letters/draft.md')}, pay))
			saved_routed = json.loads((target['turns_dir'] / f"{target['turn_key']}-budget.json").read_text(encoding='utf-8'))
			self.assertEqual(120, saved_routed['tool_step_count'])
			fallback_proj = base / 'no-state-proj'
			(fallback_proj / '\ua616/data/turns').mkdir(parents=True)
			fb_cid = str(uuid.uuid4())
			fb_tpath = base / 'ag_fb/brain' / fb_cid / '.system_generated/logs/transcript_full.jsonl'
			_write_jsonl(fb_tpath, [{'step_index': 7, 'type': 'USER_INPUT', 'content': 'Work before turn-begin'}])
			fb_pay = {'conversationId': fb_cid, 'cwd': str(fallback_proj), 'transcriptPath': str(fb_tpath)}
			self.assertIsNotNone(TurnTelemetryRecorder.record_allowed_step_telemetry('write_file', {'Path': str(fallback_proj / 'x.py')}, fb_pay))
			self.assertTrue((fallback_proj / f'\ua616/data/turns/{fb_cid}-7-budget.json').is_file())
	# @used-by :mod:`unittest`
	def test_pre_tool_gate_skips_untracked_missing_context_and_child_conversations(self) -> None:
		from Df.Harness.Gate.TurnTelemetryRecorder import TurnTelemetryRecorder
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			untracked = base / 'plain_untracked'
			untracked.mkdir()
			cid = str(uuid.uuid4())
			u_tpath = base / 'ag_backend/brain' / cid / '.system_generated/logs/transcript.jsonl'
			_write_jsonl(u_tpath, [{'step_index': 0, 'type': 'USER_INPUT', 'content': 'Hi'}])
			self.assertIsNone(TurnTelemetryRecorder.record_allowed_step_telemetry('write_file', {'Path': str(untracked / 'a.py')}, {'conversationId': cid, 'cwd': str(untracked), 'transcriptPath': str(u_tpath)}, backend_override=base / 'ag_backend', settings_fn=lambda: {}))
			self.assertEqual([], list(untracked.rglob('*')))
			seeded = _seed_tracked_turn(base, 'tracked-repo', initial_steps=500, checkpoints=5)
			self.assertIsNone(TurnTelemetryRecorder.record_allowed_step_telemetry('write_file', {'Path': str(seeded['proj'] / 'a.py')}, {'cwd': str(seeded['proj'])}, backend_override=base / 'ag_backend', settings_fn=lambda: {}))
			no_turn_proj = base / 'no-turn-repo'
			(no_turn_proj / '\ua616/data/turns').mkdir(parents=True)
			self.assertIsNone(TurnTelemetryRecorder.record_allowed_step_telemetry('write_file', {'Path': str(no_turn_proj / 'a.py')}, {'conversationId': str(uuid.uuid4()), 'cwd': str(no_turn_proj)}, backend_override=base / 'ag_backend', settings_fn=lambda: {}))
			_create_child_db(seeded['backend'], seeded['cid'], str(uuid.uuid4()))
			self.assertIsNone(TurnTelemetryRecorder.record_allowed_step_telemetry('write_file', {'Path': str(seeded['proj'] / 'a.py')}, seeded['payload'], backend_override=seeded['backend']))
			self.assertEqual([], list(untracked.rglob('*')))
	# @used-by :mod:`unittest`
	def test_turn_budget_counter_o1_persistence_and_trace_event_cache_checkpoints(self) -> None:
		from Df.Harness.Gate.TurnBudgetCounter import TurnBudgetCounter
		from Df.Harness.Hook.LazyTranscriptRowProxy import LazyTranscriptRowProxy
		from Df.Harness.Hook.TraceEventCache import TraceEventCache
		from Df.Harness.lib.hook_trace_cache import dfh_clear_in_process_trace_cache
		dfh_clear_in_process_trace_cache()
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj = base / 'proj'
			turns_dir = proj / '\ua616/data/turns'
			turns_dir.mkdir(parents=True)
			cid = str(uuid.uuid4())
			tpath = base / 'brain' / cid / '.system_generated/logs/transcript_full.jsonl'
			rows = [
				{'step_index': 0, 'type': 'USER_INPUT', 'content': 'Turn 1'},
				{'step_index': 1, 'type': 'CHECKPOINT', 'content': 'Old cp'},
				{'step_index': 2, 'type': 'USER_INPUT', 'content': 'Turn 2'},
				{'step_index': 3, 'type': 'GENERIC', 'content': 'Z' * 4096},
				{'step_index': 4, 'type': 'CHECKPOINT', 'content': 'Active cp 1'},
				{'step_index': 5, 'type': 'CHECKPOINT', 'content': 'Active cp 2'},
			]
			_write_jsonl(tpath, rows)
			TraceEventCache(tpath, cwd=proj).run()
			dfh_clear_in_process_trace_cache()
			counter = TurnBudgetCounter(proj, turns_dir, 'tk42', cid, transcript_path=tpath, turn_id=f'ag-{cid}-2')
			self.assertEqual(turns_dir / 'tk42-budget.json', counter.budget_path)
			snap1 = counter.increment()
			snap2 = counter.increment()
			self.assertEqual(1, snap1['delegation']['tool_step_count'])
			self.assertEqual(2, snap2['delegation']['tool_step_count'])
			self.assertEqual([4, 5], snap2['compaction']['checkpoint_steps'])
			saved = json.loads((turns_dir / 'tk42-budget.json').read_text(encoding='utf-8'))
			self.assertEqual('tk42', saved['turn_key'])
			self.assertEqual(cid, saved['conversation_id'])
			self.assertEqual(2, saved['tool_step_count'])
			self.assertIn('updated_at', saved)
			cached = TraceEventCache(tpath, cwd=proj).run()
			self.assertIsInstance(cached[3], LazyTranscriptRowProxy)
			self.assertFalse(cached[3].is_hydrated)
if '__main__' == __name__:
	unittest.main()
