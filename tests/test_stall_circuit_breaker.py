# 2026-12-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-02 "Implement StallCircuitState and StallCircuitGate zero-progress loop detector": https://github.com/dmitry-ai/harness/issues/537
from __future__ import annotations
from pathlib import Path
import json
import sqlite3
import sys
import tempfile
import unittest
import uuid
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
# @used-by :meth:`StallCircuitBreakerTests.test_read_only_untracked_and_child_conversations_skip_with_zero_files()`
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
# @used-by :meth:`StallCircuitBreakerTests.test_eight_consecutive_identical_denials_trip_stall_and_block_mutating_calls()`
# @used-by :meth:`StallCircuitBreakerTests.test_productive_overnight_run_and_progress_resets_denial_streak()`
# @used-by :meth:`StallCircuitBreakerTests.test_r1_failfast_markdown_slop_lock_balk_and_budget_counter_normalization()`
# @used-by :meth:`StallCircuitBreakerTests.test_r2_dual_hook_md_denial_contextvar_sharing_and_zero_lock_fast_path()`
# @used-by :meth:`StallCircuitBreakerTests.test_read_only_untracked_and_child_conversations_skip_with_zero_files()`
# @used-by :meth:`StallCircuitBreakerTests.test_recovery_operations_pass_through_when_tripped_without_resetting_stall()`
def _seed_tracked_turn(base: Path, name: str, *, checkpoints: int=0, turn_key: str='stalltk001') -> dict:
	proj = base / name
	turns_dir = proj / '\ua616/data/turns'
	turns_dir.mkdir(parents=True, exist_ok=True)
	cid = str(uuid.uuid4())
	backend = base / 'ag_backend'
	tpath = backend / 'brain' / cid / '.system_generated/logs/transcript_full.jsonl'
	tpath.parent.mkdir(parents=True, exist_ok=True)
	rows: list[dict] = [{'step_index': 0, 'type': 'USER_INPUT', 'content': 'Work on task'}]
	for idx in range(1, checkpoints + 1):
		rows.append({'step_index': idx, 'type': 'CHECKPOINT', 'content': f'Compaction {idx}'})
	step = checkpoints + 1
	rows.append({'step_index': step, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'write_file', 'args': {'Path': str(proj / 'tests/test_app.py'), 'Content': 'import unittest\n'}}]})
	rows.append({'step_index': step + 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': 'python -m unittest tests/test_app.py -f'}}]})
	rows.append({'step_index': step + 2, 'type': 'GENERIC', 'content': 'Command exited with code 1.\nFAILED (failures=1)\n'})
	tpath.write_text(''.join((json.dumps(row, ensure_ascii=False) + '\n' for row in rows)), encoding='utf-8')
	turn_state = {'conversation_id': cid, 'key': turn_key, 'native_start_step': 0, 'native_turn_id': f'ag-{cid}-0', 'status': 'open'}
	(turns_dir / f'{turn_key}.json').write_text(json.dumps(turn_state), encoding='utf-8')
	payload = {'conversationId': cid, 'cwd': str(proj), 'transcriptPath': str(tpath)}
	return {'backend': backend, 'cid': cid, 'payload': payload, 'proj': proj, 'tpath': tpath, 'turn_key': turn_key, 'turns_dir': turns_dir}
# @used-by :meth:`StallCircuitBreakerTests.test_eight_consecutive_identical_denials_trip_stall_and_block_mutating_calls()`
# @used-by :meth:`StallCircuitBreakerTests.test_productive_overnight_run_and_progress_resets_denial_streak()`
def _write_failing_plugin(plug_dir: Path, gate_name: str, reason_expr: str, *, priority: int=108, tool: str='write_file') -> None:
	src = (
		f"NAME = '{gate_name}'\n"
		f'PRIORITY = {priority}\n'
		f"TOOLS = frozenset({{'{tool}'}})\n"
		'_COUNT = 0\n'
		'def check(name, args, payload):\n'
		'\tglobal _COUNT\n'
		'\t_COUNT += 1\n'
		f"\treturn ({reason_expr}) if '{tool}' == name and 'trigger' in str(args.get('Path') or '') else None\n"
	)
	(plug_dir / 'deny_trigger.py').write_text(src, encoding='utf-8')
# @used-by :mod:`unittest`
class StallCircuitBreakerTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_aux_turn_suffixes_excludes_stall_sidecar_from_turn_scanners(self) -> None:
		from Df.Harness.lib.completion_core import NON_TURN_STATE_SUFFIXES
		from Df.Harness.lib.hook_runtime_ops import AUX_TURN_SUFFIXES, dfh_iter_turn_state_files
		from Df.Harness.lib.journal_integrity_ops import _TURN_AUX_SUFFIXES, dfh_turn_index_for_project
		self.assertIn('-stall.json', AUX_TURN_SUFFIXES)
		self.assertIn('-stall.json', NON_TURN_STATE_SUFFIXES)
		self.assertIn('-stall.json', _TURN_AUX_SUFFIXES)
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve()
			turns_dir = proj / '\ua616/data/turns'
			turns_dir.mkdir(parents=True)
			(turns_dir / 'tk1.json').write_text(json.dumps({'conversation_id': 'c1', 'key': 'tk1', 'status': 'open'}), encoding='utf-8')
			(turns_dir / 'tk1-stall.json').write_text(json.dumps({'consecutive_denials': 3, 'state': 'OPEN', 'turn_key': 'tk1'}), encoding='utf-8')
			loaded = dfh_iter_turn_state_files(turns_dir)
			self.assertEqual(['tk1.json'], [p.name for p, _ in loaded])
			by_key, _ = dfh_turn_index_for_project(proj)
			self.assertEqual({'tk1'}, set(by_key.keys()))
	# @used-by :mod:`unittest`
	def test_distinct_consecutive_denials_reset_streak_and_fingerprint_normalization(self) -> None:
		from Df.Harness.Gate.StallCircuitState import StallCircuitState
		fp_a = StallCircuitState.normalize_fingerprint('CODE-STYLE-GATE', 'Violation in scripts/a.py at line 12 at 2026-12-02T20:01:02Z hash 0123456789abcdef0123')
		fp_b = StallCircuitState.normalize_fingerprint('code-style-gate', 'REJECTED (CODE-STYLE-GATE): Violation in scripts/a.py at line 99 at 2026-12-02T20:05:19Z hash fedcba9876543210fedc')
		fp_other_gate = StallCircuitState.normalize_fingerprint('EXEC-2-TDD-GATE', 'Violation in scripts/a.py at line 12')
		fp_other_file = StallCircuitState.normalize_fingerprint('CODE-STYLE-GATE', 'Violation in scripts/b2.py at line 12')
		self.assertEqual(fp_a, fp_b)
		self.assertNotEqual(fp_a, fp_other_gate)
		self.assertNotEqual(fp_a, fp_other_file)
		with tempfile.TemporaryDirectory() as td:
			turns_dir = Path(td).resolve() / '\ua616/data/turns'
			turns_dir.mkdir(parents=True)
			st = StallCircuitState(turns_dir, 'tk-diff', 'cid-1')
			self.assertEqual('OPEN', st.record_denial('STALL-CIRCUIT-GATE', 'ignored')['state'])
			self.assertFalse(st.state_path.exists())
			for _ in range(7):
				snap = st.record_denial('CODE-STYLE-GATE', 'Yoda violation in scripts/a.py line 10')
			self.assertEqual(7, snap['consecutive_denials'])
			self.assertEqual('OPEN', snap['state'])
			diff_gate = st.record_denial('EXEC-2-TDD-GATE', 'Missing Red test for scripts/a.py')
			self.assertEqual(1, diff_gate['consecutive_denials'])
			self.assertEqual('OPEN', diff_gate['state'])
			for _ in range(6):
				snap2 = st.record_denial('EXEC-2-TDD-GATE', 'Missing Red test for scripts/a.py')
			self.assertEqual(7, snap2['consecutive_denials'])
			diff_file = st.record_denial('EXEC-2-TDD-GATE', 'Missing Red test for scripts/b.py')
			self.assertEqual(1, diff_file['consecutive_denials'])
			self.assertEqual('OPEN', diff_file['state'])
			self.assertIsNone(st.check_allowed())
	# @used-by :mod:`unittest`
	def test_eight_consecutive_identical_denials_trip_stall_and_block_mutating_calls(self) -> None:
		from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
		from Df.Harness.Gate.StallCircuitGate import StallCircuitGate
		from agent_tools.gates import discover_pre_tool_gates, run_pre_tool_gates
		self.assertEqual(StallCircuitGate.TOOLS, PreToolRegistry.BUILTIN_TOOLS_MANIFEST.get('stall_circuit'))
		names = [g['name'] for g in discover_pre_tool_gates()]
		self.assertIn('STALL-CIRCUIT-GATE', names)
		self.assertLess(names.index('STALL-CIRCUIT-GATE'), names.index('RULES-BUDGET-GATE'))
		self.assertLess(names.index('STALL-CIRCUIT-GATE'), names.index('ARCH-AUDIT-GATE'))
		self.assertNotIn('EXEC-4-TURN-BUDGET-GATE', names)
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			seeded = _seed_tracked_turn(base, 'stall-repo', turn_key='tripkey1')
			plug_dir = base / 'plugs'
			plug_dir.mkdir()
			_write_failing_plugin(plug_dir, 'SYNTHETIC-FAIL-GATE', "f'Blocked scripts/x.py at line {_COUNT} on 2026-12-02T20:00:0{_COUNT}Z'", priority=15)
			stall_file = seeded['turns_dir'] / 'tripkey1-stall.json'
			for idx in range(1, 9):
				dec = run_pre_tool_gates('write_file', {'Path': str(seeded['proj'] / 'trigger.txt'), 'Content': 'x = 1\n'}, seeded['payload'], extra_dirs=[plug_dir])
				self.assertEqual('deny', dec['decision'])
				self.assertIn('SYNTHETIC-FAIL-GATE', dec['reason'])
				saved = json.loads(stall_file.read_text(encoding='utf-8'))
				self.assertEqual(idx, saved['consecutive_denials'])
				self.assertEqual('TRIPPED_STALL' if 8 == idx else 'OPEN', saved['state'])
			for tool, args in (('write_file', {'Path': str(seeded['proj'] / 'trigger.txt'), 'Content': 'x = 1\n'}), ('edit_file', {'Path': str(seeded['proj'] / 'clean.txt'), 'Target': 'a', 'Replacement': 'b'}), ('run_command', {'CommandLine': 'python -c "print(1)"'}), ('invoke_subagent', {'TypeName': 'research', 'Role': 'Check', 'Prompt': 'Go'})):
				blocked = run_pre_tool_gates(tool, args, seeded['payload'], extra_dirs=[plug_dir])
				self.assertEqual('deny', blocked['decision'])
				self.assertIn('STALL-CIRCUIT-GATE', blocked['reason'])
				self.assertIn('SYNTHETIC-FAIL-GATE', blocked['reason'])
				self.assertIn('8/8', blocked['reason'])
				self.assertIn('continuation.md', blocked['reason'])
				self.assertIn('--blocked-report', blocked['reason'])
			after = json.loads(stall_file.read_text(encoding='utf-8'))
			self.assertEqual(8, after['consecutive_denials'])
			self.assertEqual('TRIPPED_STALL', after['state'])
	# @used-by :mod:`unittest`
	def test_productive_overnight_run_and_progress_resets_denial_streak(self) -> None:
		from Df.Harness.lib.hook_trace_cache import dfh_clear_in_process_trace_cache
		from agent_tools.gates import run_pre_tool_gates
		dfh_clear_in_process_trace_cache()
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			seeded = _seed_tracked_turn(base, 'overnight-repo', checkpoints=10, turn_key='overnight1')
			pay = seeded['payload']
			stall_file = seeded['turns_dir'] / 'overnight1-stall.json'
			for idx in range(15):
				self.assertEqual('allow', run_pre_tool_gates('write_file', {'Path': str(seeded['proj'] / f'f{idx}.py'), 'Content': 'x = 1\n'}, pay)['decision'])
				self.assertEqual('allow', run_pre_tool_gates('edit_file', {'Path': str(seeded['proj'] / f'f{idx}.py'), 'Target': 'x', 'Replacement': 'y'}, pay)['decision'])
				self.assertEqual('allow', run_pre_tool_gates('read_file', {'Path': str(seeded['proj'] / f'f{idx}.py')}, pay)['decision'])
				self.assertEqual('allow', run_pre_tool_gates('run_command', {'CommandLine': 'python --version'}, pay)['decision'])
			self.assertFalse(stall_file.exists())
			plug_dir = base / 'plugs'
			plug_dir.mkdir()
			_write_failing_plugin(plug_dir, 'SYNTHETIC-FAIL-GATE', "'Repeated rejection on scripts/mod.py'")
			for _ in range(7):
				self.assertEqual('deny', run_pre_tool_gates('write_file', {'Path': str(seeded['proj'] / 'trigger.py'), 'Content': 'x\n'}, pay, extra_dirs=[plug_dir])['decision'])
			self.assertEqual(7, json.loads(stall_file.read_text(encoding='utf-8'))['consecutive_denials'])
			self.assertEqual('allow', run_pre_tool_gates('edit_file', {'Path': str(seeded['proj'] / 'ok.py'), 'Target': 'a', 'Replacement': 'b'}, pay)['decision'])
			reset_snap = json.loads(stall_file.read_text(encoding='utf-8'))
			self.assertEqual('OPEN', reset_snap['state'])
			self.assertEqual(0, reset_snap['consecutive_denials'])
			self.assertIsNone(reset_snap['last_gate'])
			self.assertIsNone(reset_snap['last_fingerprint'])
			for _ in range(7):
				self.assertEqual('deny', run_pre_tool_gates('write_file', {'Path': str(seeded['proj'] / 'trigger.py'), 'Content': 'x\n'}, pay, extra_dirs=[plug_dir])['decision'])
			self.assertEqual('OPEN', json.loads(stall_file.read_text(encoding='utf-8'))['state'])
			self.assertEqual('allow', run_pre_tool_gates('invoke_subagent', {'TypeName': 'research', 'Role': 'Check', 'Prompt': 'Go'}, pay)['decision'])
			self.assertEqual(0, json.loads(stall_file.read_text(encoding='utf-8'))['consecutive_denials'])
	# @used-by :mod:`unittest`
	def test_read_only_untracked_and_child_conversations_skip_with_zero_files(self) -> None:
		from Df.Harness.Gate.StallCircuitGate import StallCircuitGate
		from Df.Harness.Gate.StallCircuitState import StallCircuitState
		from agent_tools.gates import discover_pre_tool_gates, run_pre_tool_gates
		self.assertNotIn('STALL-CIRCUIT-GATE', [g['name'] for g in discover_pre_tool_gates(tool_name='read_file')])
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			untracked = base / 'plain_untracked'
			untracked.mkdir()
			cid = str(uuid.uuid4())
			u_tpath = base / 'ag_backend/brain' / cid / '.system_generated/logs/transcript.jsonl'
			u_tpath.parent.mkdir(parents=True, exist_ok=True)
			u_tpath.write_text(json.dumps({'step_index': 0, 'type': 'USER_INPUT', 'content': 'Hi'}) + '\n', encoding='utf-8')
			gate = StallCircuitGate(backend_override=base / 'ag_backend', settings_fn=lambda: {})
			u_pay = {'conversationId': cid, 'cwd': str(untracked), 'transcriptPath': str(u_tpath)}
			self.assertIsNone(gate.check('write_file', {'Path': str(untracked / 'a.py')}, u_pay))
			gate.record_outcome('write_file', {'Path': str(untracked / 'a.py')}, u_pay, {'decision': 'deny'}, denied_gate='G1', denied_reason='err')
			self.assertEqual([], list(untracked.rglob('*')))
			self.assertIsNone(gate.check('write_file', {'Path': str(untracked / 'a.py')}, None))
			seeded = _seed_tracked_turn(base, 'child-repo', turn_key='childtk1')
			_create_child_db(seeded['backend'], seeded['cid'], str(uuid.uuid4()))
			child_gate = StallCircuitGate(backend_override=seeded['backend'])
			child_gate.record_outcome('write_file', {'Path': str(seeded['proj'] / 'a.py')}, seeded['payload'], {'decision': 'deny'}, denied_gate='G1', denied_reason='err')
			self.assertFalse((seeded['turns_dir'] / 'childtk1-stall.json').exists())
			ro_seeded = _seed_tracked_turn(base, 'ro-repo', turn_key='rotk1')
			st = StallCircuitState(ro_seeded['turns_dir'], 'rotk1', ro_seeded['cid'])
			for _ in range(8):
				st.record_denial('G1', 'same error')
			self.assertEqual('allow', run_pre_tool_gates('read_file', {'Path': str(ro_seeded['proj'] / 'a.py')}, ro_seeded['payload'])['decision'])
			self.assertEqual('TRIPPED_STALL', json.loads(st.state_path.read_text(encoding='utf-8'))['state'])
	# @used-by :mod:`unittest`
	def test_recovery_operations_pass_through_when_tripped_without_resetting_stall(self) -> None:
		from Df.Harness.Gate.StallCircuitState import StallCircuitState
		from agent_tools.gates import run_pre_tool_gates
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			seeded = _seed_tracked_turn(base, 'recovery-repo', turn_key='rectk1')
			st = StallCircuitState(seeded['turns_dir'], 'rectk1', seeded['cid'])
			for _ in range(8):
				st.record_denial('EXEC-2-TDD-GATE', 'Missing Red test for scripts/app.py')
			pay = seeded['payload']
			proj_s = str(seeded['proj'])
			self.assertEqual('allow', run_pre_tool_gates('write_file', {'Path': str(seeded['proj'] / '\ua616/data/continuation.md'), 'Content': 'State\n'}, pay)['decision'])
			self.assertEqual('allow', run_pre_tool_gates('edit_file', {'Path': str(seeded['proj'] / '\ua616/data/scratch/answer-turn1.md'), 'Target': 'a', 'Replacement': 'b'}, pay)['decision'])
			exempt_cmds = ('answer-check', 'answer-prepare', 'recover-checkpoint', 'git-read', 'lite-enable', 'lite-disable', 'lite-status', 'arch-check', 'arch-record-review', 'worktree-status', 'land-status')
			for sub in exempt_cmds:
				cmd = f'python "C:/work/scripts/harness.py" {sub} "{proj_s}"'
				self.assertEqual('allow', run_pre_tool_gates('run_command', {'CommandLine': cmd}, pay)['decision'], f'Expected recovery pass-through for {sub}')
			saved = json.loads(st.state_path.read_text(encoding='utf-8'))
			self.assertEqual('TRIPPED_STALL', saved['state'])
			self.assertEqual(8, saved['consecutive_denials'])
			for blocked_cmd in (f'python "C:/work/scripts/harness.py" arch-prepare "{proj_s}"', f'python scripts/harness.py answer-check "{proj_s}" && python evil.py'):
				dec = run_pre_tool_gates('run_command', {'CommandLine': blocked_cmd}, pay)
				self.assertEqual('deny', dec['decision'])
				self.assertIn('STALL-CIRCUIT-GATE', dec['reason'])
	# @used-by :mod:`unittest`
	def test_r1_failfast_markdown_slop_lock_balk_and_budget_counter_normalization(self) -> None:
		from Df.Harness.Gate.StallCircuitState import StallCircuitState
		from Df.Harness.Hook.MarkdownSlopGate import MarkdownSlopGate
		from Df.Harness.Hook.RulesServerGate import RulesServerGate
		from unittest.mock import patch
		fp1 = StallCircuitState.normalize_fingerprint('EXEC-4-TURN-BUDGET-GATE', 'Turn budget ceiling exceeded (tool_steps=120/120, checkpoints=2/2, window_5h=400/400).')
		fp2 = StallCircuitState.normalize_fingerprint('EXEC-4-TURN-BUDGET-GATE', 'Turn budget ceiling exceeded (tool_steps=125/120, checkpoints=3/2, window_5h=411/400).')
		self.assertEqual(fp1, fp2)
		self.assertLessEqual(StallCircuitState.LOCK_TIMEOUT_SECONDS, 2.0)
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			seeded = _seed_tracked_turn(base, 'r1-repo', turn_key='r1tk01')
			st = StallCircuitState(seeded['turns_dir'], 'r1tk01', seeded['cid'])
			st.record_denial('G1', 'err-1')
			with patch('Df.Harness.Gate.StallCircuitState.dfh_locked', side_effect=TimeoutError('busy')):
				self.assertEqual(1, st.record_denial('G1', 'err-1')['consecutive_denials'])
				self.assertEqual(1, st.record_progress()['consecutive_denials'])
			bad_ff = {**seeded['payload'], 'toolCall': {'name': 'run_command', 'args': {'CommandLine': 'python -m unittest a.py; python -m unittest b.py'}}}
			for idx in range(1, 9):
				dec = RulesServerGate(bad_ff).run()
				self.assertEqual('deny', dec['decision'])
				self.assertIn('EXEC-2-TEST-FAILFAST-GATE', dec['reason'])
				self.assertEqual(idx, json.loads(st.state_path.read_text(encoding='utf-8'))['consecutive_denials'])
			self.assertIn('STALL-CIRCUIT-GATE', RulesServerGate(bad_ff).run()['reason'])
			s2 = _seed_tracked_turn(base, 'md-repo', turn_key='mdtk01')
			md_path = s2['proj'] / 'notes.md'
			bad_md = {**s2['payload'], 'toolCall': {'name': 'write_file', 'args': {'Path': str(md_path), 'Content': '| A | B |\n| --- | --- |\n| 1 | 2 |\n'}}}
			md_stall = s2['turns_dir'] / 'mdtk01-stall.json'
			for idx in range(1, 9):
				self.assertEqual('deny', RulesServerGate(bad_md).run()['decision'])
				self.assertEqual('deny', MarkdownSlopGate(bad_md).run()['decision'])
				self.assertEqual(idx, json.loads(md_stall.read_text(encoding='utf-8'))['consecutive_denials'])
			self.assertIn('STALL-CIRCUIT-GATE', RulesServerGate(bad_md).run()['reason'])
	# 2026-12-09 "Retire TurnBudgetPreToolGate and record post-allow telemetry via TurnTelemetryRecorder": https://github.com/dmitry-ai/harness/issues/642
	# @used-by :mod:`unittest`
	def test_r2_dual_hook_md_denial_contextvar_sharing_and_zero_lock_fast_path(self) -> None:
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		from Df.Harness.Gate.StallCircuitState import StallCircuitState
		from Df.Harness.Hook.MarkdownSlopGate import MarkdownSlopGate
		from Df.Harness.Hook.RulesServerGate import RulesServerGate
		from unittest.mock import patch
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			s1 = _seed_tracked_turn(base, 'dual-md', turn_key='dualtk1')
			dual_md = {**s1['payload'], 'toolCall': {'name': 'write_file', 'args': {'Path': str(s1['proj'] / '\ua66e/\u227a/1.md'), 'Content': '| A | B |\n| --- | --- |\n| 1 | 2 |\n'}}}
			dual_stall = s1['turns_dir'] / 'dualtk1-stall.json'
			for idx in range(1, 9):
				r_dec = RulesServerGate(dual_md).run()
				m_dec = MarkdownSlopGate(dual_md).run()
				self.assertEqual(('deny', 'deny'), (r_dec['decision'], m_dec['decision']))
				self.assertIn('FILE-3-JOURNAL-GATE', r_dec['reason'])
				self.assertEqual(idx, json.loads(dual_stall.read_text(encoding='utf-8'))['consecutive_denials'])
			self.assertIn('STALL-CIRCUIT-GATE', RulesServerGate(dual_md).run()['reason'])
			s2 = _seed_tracked_turn(base, 'ctx-share', turn_key='ctxtk1')
			calls: list[int] = []
			orig = ActiveTurnPointer._ActiveTurnPointer__resolve_fallback
			ok_pay = {**s2['payload'], 'toolCall': {'name': 'run_command', 'args': {'CommandLine': 'python --version'}}}
			with patch.object(ActiveTurnPointer, '_ActiveTurnPointer__resolve_fallback', classmethod(lambda cls, *a, **kw: (calls.append(1) or orig(*a, **kw)))):
				self.assertEqual('allow', RulesServerGate(ok_pay).run()['decision'])
			self.assertEqual(1, len(calls))
			st = StallCircuitState(s2['turns_dir'], 'ctxtk1', s2['cid'])
			st.record_denial('G1', 'err')
			st.record_progress()
			with patch('Df.Harness.Gate.StallCircuitState.dfh_locked', side_effect=AssertionError('lock must not be acquired when consecutive_denials == 0')):
				self.assertEqual(0, st.record_progress()['consecutive_denials'])
if '__main__' == __name__:
	unittest.main()
