# 2026-12-09 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-09 "Retire turn_budget PreToolGate into post-allow TurnTelemetryRecorder facade": https://github.com/dmitry-ai/harness/issues/642
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
import hashlib
import importlib
import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / 'scripts'
if str(SCRIPTS_DIR) not in sys.path:
	sys.path.insert(0, str(SCRIPTS_DIR))
CID_LIVE = 'aaaaaaaa-1111-2222-3333-444444444444'
# @used-by :meth:`TurnTelemetryRecorderTests.test_02_rules_server_gate_records_telemetry_only_on_allow_never_on_deny()`
# @used-by :meth:`TurnTelemetryRecorderTests.test_03_scoped_turn_context_uses_active_turn_pointer_with_zero_heavy_imports()`
# @used-by :meth:`TurnTelemetryRecorderTests.test_07_cold_bootstrap_o1_sha256_and_fail_closed_parity()`
# @used-by :meth:`TurnTelemetryRecorderTests.test_09_grandchild_multihop_and_pointerless_child_forwards_backend_to_cache_pointer()`
def _seed_pointer_workspace(base: Path, *, turn_key: str='tk-642', step_idx: int=5) -> tuple[Path, Path, Path, dict]:
	from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
	proj = (base / 'proj').resolve()
	turns_dir = proj / '\ua616/data/turns'
	turns_dir.mkdir(parents=True, exist_ok=True)
	backend = (base / 'ag_backend').resolve()
	conv_dir = backend / 'conversations'
	conv_dir.mkdir(parents=True, exist_ok=True)
	conv_db = conv_dir / f'{CID_LIVE}.db'
	conn = sqlite3.connect(str(conv_db))
	conn.execute('CREATE TABLE steps (idx INTEGER, step_type INTEGER, status INTEGER)')
	conn.execute('INSERT INTO steps VALUES (?, 14, 3)', (step_idx,))
	conn.commit()
	conn.close()
	state_f = turns_dir / f'{turn_key}.json'
	state_f.write_text(json.dumps({'conversation_id': CID_LIVE, 'key': turn_key, 'native_start_step': step_idx, 'status': 'open'}), encoding='utf-8')
	st_stat = state_f.stat()
	ActiveTurnPointer.write(turns_dir, CID_LIVE, {'backend': str(backend), 'canon_root': str(proj), 'handoff_target_root': None, 'launcher_turns_dir': None, 'native_start_step': step_idx, 'role': 'primary', 'state_sig': [st_stat.st_mtime_ns, st_stat.st_size], 't_path': None, 'turn_id': f'ag-{CID_LIVE}-{step_idx}', 'turn_key': turn_key, 'turns_dir': str(turns_dir)})
	return (proj, turns_dir, backend, {'conversationId': CID_LIVE, 'cwd': str(proj)})
# @used-by :mod:`unittest`
class TurnTelemetryRecorderTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_turn_budget_gate_physically_deleted_and_deregistered(self) -> None:
		from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
		from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
		self.assertFalse((SCRIPTS_DIR / 'agent_tools/gates/turn_budget.py').exists())
		self.assertFalse((SCRIPTS_DIR / 'Df/Harness/Gate/TurnBudgetPreToolGate.py').exists())
		self.assertNotIn('turn_budget', PreToolRegistry.BUILTIN_TOOLS_MANIFEST)
		self.assertNotIn('turn_budget', GateEnforcementPolicy.DEFERRABLE_PRE_TOOL_MODULES)
		self.assertNotIn('turn_budget', GateEnforcementPolicy.NON_WAIVABLE_PRE_TOOL_MODULES)
		gate_names = {g['name'] for g in PreToolRegistry.discover()}
		self.assertNotIn('EXEC-4-TURN-BUDGET-GATE', gate_names)
		with self.assertRaises(ModuleNotFoundError):
			importlib.import_module('agent_tools.gates.turn_budget')
		with self.assertRaises(ModuleNotFoundError):
			importlib.import_module('Df.Harness.Gate.TurnBudgetPreToolGate')
	# @used-by :mod:`unittest`
	def test_02_rules_server_gate_records_telemetry_only_on_allow_never_on_deny(self) -> None:
		from Df.Harness.Gate.TurnTelemetryRecorder import TurnTelemetryRecorder
		from Df.Harness.Hook.RulesServerGate import RulesServerGate
		with tempfile.TemporaryDirectory() as tmp:
			proj, turns_dir, _, base_pay = _seed_pointer_workspace(Path(tmp))
			budget_f = turns_dir / 'tk-642-budget.json'
			deny_pay = {**base_pay, 'toolCall': {'args': {'CommandLine': 'git commit --no-verify -m x'}, 'name': 'run_command'}}
			deny_dec = RulesServerGate(deny_pay).run()
			self.assertEqual('deny', deny_dec['decision'])
			self.assertFalse(budget_f.exists(), 'Denied PreToolUse call must not create or increment budget sidecar')
			deny_md = {**base_pay, 'toolCall': {'args': {'Content': '| A | B |\n|---|---|\n| 1 | 2 |\n', 'Path': str(proj / 'notes.md')}, 'name': 'write_file'}}
			self.assertEqual('deny', RulesServerGate(deny_md).run()['decision'])
			self.assertFalse(budget_f.exists(), 'Denied MarkdownSlopGate call must not create or increment budget sidecar')
			allow_note = proj / 'notes.txt'
			allow_pay = {**base_pay, 'toolCall': {'args': {'Content': 'Hello\n', 'Path': str(allow_note)}, 'name': 'write_file'}}
			allow_dec = RulesServerGate(allow_pay).run()
			self.assertEqual('allow', allow_dec['decision'])
			self.assertTrue(budget_f.is_file())
			self.assertEqual(1, json.loads(budget_f.read_text(encoding='utf-8'))['tool_step_count'])
			harness_py = SCRIPTS_DIR / 'harness.py'
			for rec_tool, rec_args in (
				('write_file', {'Content': 'Blocked\n', 'Path': str(proj / '\ua616/data/scratch/blocked-turn1.md')}),
				('write_file', {'Content': 'State\n', 'Path': str(proj / '\ua616/data/continuation.md')}),
				('run_command', {'CommandLine': f'python "{harness_py}" answer-check "{proj}"'}),
			):
				rec_dec = RulesServerGate({**base_pay, 'toolCall': {'args': rec_args, 'name': rec_tool}}).run()
				self.assertEqual('allow', rec_dec['decision'], rec_dec)
			self.assertEqual(1, json.loads(budget_f.read_text(encoding='utf-8'))['tool_step_count'])
			sub_pay = {**base_pay, 'toolCall': {'args': {'Prompt': 'Read files only', 'Role': 'Reader', 'TypeName': 'research'}, 'name': 'invoke_subagent'}}
			self.assertEqual('allow', RulesServerGate(sub_pay).run()['decision'])
			self.assertEqual(2, json.loads(budget_f.read_text(encoding='utf-8'))['tool_step_count'])
			self.assertIn('invoke_subagent', TurnTelemetryRecorder.STEP_TOOLS)
			self.assertNotIn('invoke_subagent', TurnTelemetryRecorder.WRITE_TOOLS)
	# @used-by :mod:`unittest`
	def test_03_scoped_turn_context_uses_active_turn_pointer_with_zero_heavy_imports(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			proj, _, _, base_pay = _seed_pointer_workspace(Path(tmp))
			payload = {**base_pay, 'toolCall': {'args': {'Content': 'ok\n', 'Path': str(proj / 'note.txt')}, 'name': 'write_file'}}
			code = (
				'import json, sys\n'
				f'sys.path.insert(0, {str(SCRIPTS_DIR)!r})\n'
				'from Df.Harness.Hook.RulesServerGate import RulesServerGate\n'
				f'dec = RulesServerGate({payload!r}).run()\n'
				'heavy = [m for m in ("Df.Harness.Gate.TurnBudgetPreToolGate", "Df.Harness.Hook.WorkspaceContextFacade", "Df.Harness.Hook.TraceEventCache") if m in sys.modules]\n'
				'print(json.dumps({"decision": dec["decision"], "heavy": heavy}))\n'
			)
			proc = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True, check=True, stdin=subprocess.DEVNULL, timeout=30)
			out = json.loads(proc.stdout.strip().splitlines()[-1])
			self.assertEqual('allow', out['decision'])
			self.assertEqual([], out['heavy'])
	# @used-by :mod:`unittest`
	def test_04_write_telemetry_skips_meta_paths_and_records_worktree_production_writes(self) -> None:
		from Df.Harness.Gate.TurnTelemetryRecorder import TurnTelemetryRecorder
		cid_child = 'bbbbbbbb-1111-2222-3333-444444444444'
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp).resolve()
			turns_dir = root / '\ua616/data/turns'
			turns_dir.mkdir(parents=True, exist_ok=True)
			(turns_dir / 'tkwt.json').write_text(json.dumps({'conversation_id': CID_LIVE, 'key': 'tkwt', 'native_start_step': 2, 'native_turn_id': 'ag-wt', 'status': 'open'}), encoding='utf-8')
			wt_py = root / '\ua616/data/worktrees/t1/scripts/Df/Harness/NewMod.py'
			wt_py.parent.mkdir(parents=True, exist_ok=True)
			wt_py.write_text('x = 1\n', encoding='utf-8')
			scratch_f = root / '\ua616/data/scratch/note.md'
			pay = {'conversationId': cid_child, 'cwd': str(wt_py.parent)}
			with patch('Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.resolve_turn_context', return_value=None), patch('Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.resolve_target', return_value={'classification': 'production', 'rel_path': 'scripts/Df/Harness/NewMod.py'}), patch('Df.Harness.Issue.TurnScopeResolver.TurnScopeResolver.resolve_primary_cid', return_value=CID_LIVE):
				TurnTelemetryRecorder.record_allowed_write_telemetry('write_file', {'Content': 'hi', 'Path': str(scratch_f)}, pay)
				self.assertFalse((turns_dir / 'tkwt-budget.json').exists())
				TurnTelemetryRecorder.record_allowed_write_telemetry('write_file', {'Content': 'x = 1\n', 'Path': str(wt_py)}, pay)
			data = json.loads((turns_dir / 'tkwt-budget.json').read_text(encoding='utf-8'))
			self.assertEqual(1, data['production_write_count'])
			self.assertEqual(1, data['tracked_code_write_count'])
			self.assertEqual(['scripts/Df/Harness/NewMod.py'], data['production_touched_files'])
	# @used-by :mod:`unittest`
	def test_05_child_write_telemetry_supports_dual_v2_uri_and_blocks_ancestor_hijack(self) -> None:
		from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
		from Df.Harness.Gate.TurnTelemetryRecorder import TurnTelemetryRecorder
		cid_child = 'bbbbbbbb-1111-2222-3333-444444444444'
		self.assertFalse(hasattr(HookWorkspaceLocator, 'find_turns_dir'))
		with tempfile.TemporaryDirectory() as tmp:
			base = Path(tmp).resolve()
			dual, v2, ancestor = (base / 'dual', base / 'v2proj', base / 'Software')
			dual_turns, v2_turns, anc_turns = (dual / '_/\ua616/data/turns', v2 / '\ua616/data/turns', ancestor / '\ua616/data/turns')
			for tdir, key in ((dual_turns, 'tkdual'), (v2_turns, 'tkv2'), (anc_turns, 'tkanc')):
				tdir.mkdir(parents=True)
				(tdir / f'{key}.json').write_text(json.dumps({'conversation_id': CID_LIVE, 'key': key, 'native_start_step': 1, 'native_turn_id': f'ag-{key}', 'status': 'open'}), encoding='utf-8')
			(dual / 'code').mkdir()
			targets = (dual / '_/\ua616/data/worktrees/wt1/scripts/A.py', dual / 'code/src/D.py', v2 / '\u2c0f/\u227b/\u2655/\u26ef/scripts/B.py', ancestor / 'Vendor/Unregistered/C.py')
			for target in targets:
				target.parent.mkdir(parents=True)
				target.write_text('x = 1\n', encoding='utf-8')
			dual_wt_py, dual_code_py, v2_py, unreg_py = targets
			(v2 / '\ua616/paths.json').write_text(json.dumps({'profile': 'v2_software'}), encoding='utf-8')
			with patch('Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.resolve_turn_context', return_value=None), patch('Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.resolve_target', side_effect=lambda p, **_kw: {'classification': 'production', 'rel_path': p.name}), patch('Df.Harness.Issue.TurnScopeResolver.TurnScopeResolver.resolve_primary_cid', side_effect=lambda _plat, cid: CID_LIVE if cid_child == cid else cid):
				TurnTelemetryRecorder.record_allowed_write_telemetry('write_file', {'Content': 'x = 1\n', 'Path': str(dual_wt_py)}, {'conversationId': cid_child, 'workspacePaths': [dual_wt_py.parent.as_uri()]})
				TurnTelemetryRecorder.record_allowed_write_telemetry('write_file', {'Content': 'x = 1\n', 'Path': str(dual_code_py)}, {'conversationId': cid_child, 'cwd': str(dual_code_py.parent)})
				TurnTelemetryRecorder.record_allowed_write_telemetry('write_file', {'Content': 'x = 1\n', 'Path': str(v2_py)}, {'conversationId': cid_child, 'cwd': str(v2_py.parent)})
				(v2 / '\ua616/paths.json').write_text(json.dumps({'paths': {'turns_dir': 'custom'}}), encoding='utf-8')
				TurnTelemetryRecorder.record_allowed_write_telemetry('write_file', {'Content': 'x = 1\n', 'Path': str(v2_py)}, {'conversationId': cid_child, 'cwd': str(v2_py.parent)})
				TurnTelemetryRecorder.record_allowed_write_telemetry('write_file', {'Content': 'x = 1\n', 'Path': str(unreg_py)}, {'conversationId': CID_LIVE, 'cwd': str(unreg_py.parent)})
				TurnTelemetryRecorder.record_allowed_write_telemetry('write_file', {'Content': 'x = 1\n', 'Path': str(unreg_py)}, {'conversationId': cid_child, 'cwd': str(unreg_py.parent)})
			self.assertEqual(2, json.loads((dual_turns / 'tkdual-budget.json').read_text(encoding='utf-8'))['production_write_count'])
			self.assertEqual(1, json.loads((v2_turns / 'tkv2-budget.json').read_text(encoding='utf-8'))['production_write_count'])
			self.assertFalse((anc_turns / 'tkanc-budget.json').exists())
	# @used-by :mod:`unittest`
	def test_06_untracked_write_telemetry_skips_turn_scope_resolver_and_meta_imports(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			untracked = (Path(tmp).resolve() / 'plain_untracked')
			untracked.mkdir()
			u_py = untracked / 'u.py'
			u_pay = {'conversationId': CID_LIVE, 'cwd': str(untracked)}
			code = (
				'import json, sys\n'
				f'sys.path.insert(0, {str(SCRIPTS_DIR)!r})\n'
				'from Df.Harness.Gate.TurnTelemetryRecorder import TurnTelemetryRecorder\n'
				f'TurnTelemetryRecorder.record_allowed_write_telemetry("write_file", {{"Content": "x = 1\\n", "Path": {str(u_py)!r}}}, {u_pay!r})\n'
				'heavy = [m for m in ("Df.Harness.Issue.TurnScopeResolver", "Df.Harness.Meta.Builders", "agent_tools.meta.builders") if m in sys.modules]\n'
				'print(json.dumps({"heavy": heavy}))\n'
			)
			proc = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True, check=True, stdin=subprocess.DEVNULL, timeout=30)
			self.assertEqual([], json.loads(proc.stdout.strip().splitlines()[-1])['heavy'])
	# @used-by :mod:`unittest`
	def test_07_cold_bootstrap_o1_sha256_and_fail_closed_parity(self) -> None:
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			backend = (base / 'ag_backend').resolve()
			exp_key = hashlib.sha256((json.dumps(['antigravity', str(backend), CID_LIVE, f'ag-{CID_LIVE}-0'], ensure_ascii=False, indent=2) + '\n').encode('utf-8')).hexdigest()[:40]
			proj, turns_dir, _, _ = _seed_pointer_workspace(base, turn_key=exp_key, step_idx=0)
			for ptr in turns_dir.glob('*-active-context.json'):
				ptr.unlink()
			log = backend / 'brain' / CID_LIVE / '.system_generated/logs/transcript_full.jsonl'
			log.parent.mkdir(parents=True, exist_ok=True)
			log.write_text(json.dumps({'step_index': 0, 'type': 'USER_INPUT', 'content': 'Hi'}) + '\n', encoding='utf-8')
			pay = {'cwd': str(proj), 'transcriptPath': str(log)}
			code = (
				'import json, sys\n'
				f'sys.path.insert(0, {str(SCRIPTS_DIR)!r})\n'
				'from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer\n'
				f'b = ActiveTurnPointer.resolve_turn_context({pay!r})\n'
				'leaked = [m for m in ("Df.Harness.lib.hook_pre_invocation_ops", "Df.Harness.lib.hook_stop_ops", "Df.Harness.Journal.Publisher") if m in sys.modules]\n'
				'print(json.dumps({"key": b.get("turn_key") if b else None, "leaked": leaked}))\n'
			)
			out = json.loads(subprocess.run([sys.executable, '-c', code], capture_output=True, text=True, check=True, stdin=subprocess.DEVNULL, timeout=30).stdout.strip().splitlines()[-1])
			self.assertEqual(exp_key, out['key'])
			self.assertEqual([], out['leaked'])
			(turns_dir / f'{CID_LIVE}-active-context.json').unlink()
			(turns_dir / f'{exp_key}.json').write_text(json.dumps({'conversation_id': CID_LIVE, 'key': exp_key, 'native_backend': str(base / 'other_be'), 'native_start_step': 0, 'status': 'open'}), encoding='utf-8')
			with patch.object(ActiveTurnPointer, '_ActiveTurnPointer__resolve_fallback', return_value={'turn_key': 'fb-be'}) as fb_be:
				self.assertEqual('fb-be', ActiveTurnPointer.resolve_turn_context(pay)['turn_key'])
				self.assertEqual(1, fb_be.call_count)
			(turns_dir / f'{exp_key}.json').write_text(json.dumps({'conversation_id': CID_LIVE, 'key': exp_key, 'native_backend': str(backend), 'native_start_step': 0, 'status': 'open'}), encoding='utf-8')
			(turns_dir / 'tk-642.json').write_text(json.dumps({'conversation_id': CID_LIVE, 'key': 'tk-642', 'native_turn_id': f'ag-{CID_LIVE}-0', 'status': 'handed_off'}), encoding='utf-8')
			with patch.object(ActiveTurnPointer, '_ActiveTurnPointer__resolve_fallback', return_value={'turn_key': 'fb-hy'}) as fb_hy:
				self.assertEqual('fb-hy', ActiveTurnPointer.resolve_turn_context(pay)['turn_key'])
				self.assertEqual(1, fb_hy.call_count)
	# @used-by :mod:`unittest`
	def test_08_child_transcript_only_ranking_and_handoff_write_telemetry(self) -> None:
		from Df.Harness.Gate.TurnTelemetryRecorder import TurnTelemetryRecorder
		cid_child = 'cccccccc-1111-2222-3333-444444444444'
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			launcher, target, backend = (base / 'launcher', base / 'target', base / 'ag_backend')
			l_turns, t_turns = (launcher / '\ua616/data/turns', target / '\ua616/data/turns')
			for d in (l_turns, t_turns, backend):
				d.mkdir(parents=True)
			conn = sqlite3.connect(str(backend / 'conversation_summaries.db'))
			conn.execute('CREATE TABLE conversation_summaries (conversation_id TEXT PRIMARY KEY, parent_conversation_id TEXT)')
			conn.execute('INSERT INTO conversation_summaries VALUES (?, ?)', (cid_child, CID_LIVE))
			conn.commit()
			conn.close()
			child_log = backend / 'brain' / cid_child / '.system_generated/logs/transcript_full.jsonl'
			child_log.parent.mkdir(parents=True)
			child_log.write_text('{}\n', encoding='utf-8')
			(l_turns / 'tk0old.json').write_text(json.dumps({'conversation_id': CID_LIVE, 'key': 'tk0old', 'native_start_step': 0, 'status': 'open'}), encoding='utf-8')
			(l_turns / 'tk1ho.json').write_text(json.dumps({'conversation_id': CID_LIVE, 'handed_off_to': {'project_root': str(target)}, 'key': 'tk1ho', 'native_start_step': 5, 'status': 'handed_off'}), encoding='utf-8')
			(t_turns / 'tk2old.json').write_text(json.dumps({'conversation_id': CID_LIVE, 'key': 'tk2old', 'native_start_step': 1, 'status': 'open'}), encoding='utf-8')
			(t_turns / 'tk2cur.json').write_text(json.dumps({'conversation_id': CID_LIVE, 'key': 'tk2cur', 'native_start_step': 5, 'status': 'open'}), encoding='utf-8')
			app_py = target / 'scripts/app.py'
			app_py.parent.mkdir(parents=True)
			app_py.write_text('x = 1\n', encoding='utf-8')
			pay = {'cwd': str(launcher), 'transcriptPath': str(child_log)}
			with patch('Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.resolve_target', return_value={'classification': 'production', 'rel_path': 'scripts/app.py'}), patch('Df.Harness.Issue.TurnScopeResolver.TurnScopeResolver.resolve_primary_cid', side_effect=AssertionError('should use pure-stdlib summary DB first')):
				TurnTelemetryRecorder.record_allowed_write_telemetry('write_file', {'Content': 'x = 1\n', 'Path': str(app_py)}, pay)
			self.assertFalse((l_turns / 'tk0old-budget.json').exists())
			self.assertFalse((t_turns / 'tk2old-budget.json').exists())
			self.assertEqual(1, json.loads((t_turns / 'tk2cur-budget.json').read_text(encoding='utf-8'))['production_write_count'])
	# @used-by :mod:`unittest`
	def test_09_grandchild_multihop_and_pointerless_child_forwards_backend_to_cache_pointer(self) -> None:
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		from Df.Harness.Gate.TurnTelemetryRecorder import TurnTelemetryRecorder
		cid_child, cid_grand = ('cccccccc-1111-2222-3333-444444444444', 'dddddddd-1111-2222-3333-444444444444')
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			backend = (base / 'ag_backend').resolve()
			exp_key = hashlib.sha256((json.dumps(['antigravity', str(backend), CID_LIVE, f'ag-{CID_LIVE}-0'], ensure_ascii=False, indent=2) + '\n').encode('utf-8')).hexdigest()[:40]
			proj, turns_dir, _, _ = _seed_pointer_workspace(base, turn_key=exp_key, step_idx=0)
			for ptr in turns_dir.glob('*-active-context.json'):
				ptr.unlink()
			conn = sqlite3.connect(str(backend / 'conversation_summaries.db'))
			conn.execute('CREATE TABLE conversation_summaries (conversation_id TEXT PRIMARY KEY, parent_conversation_id TEXT)')
			conn.executemany('INSERT INTO conversation_summaries VALUES (?, ?)', ((CID_LIVE, ''), (cid_child, CID_LIVE), (cid_grand, cid_child)))
			conn.commit()
			conn.close()
			g_log = backend / 'brain' / cid_grand / '.system_generated/logs/transcript_full.jsonl'
			g_log.parent.mkdir(parents=True)
			g_log.write_text('{}\n', encoding='utf-8')
			app_py = proj / 'scripts/grand.py'
			app_py.parent.mkdir(parents=True)
			app_py.write_text('x = 1\n', encoding='utf-8')
			pay = {'cwd': str(proj), 'transcriptPath': str(g_log)}
			with patch.object(ActiveTurnPointer, '_ActiveTurnPointer__resolve_fallback', side_effect=AssertionError('must use O(1) eff_be bootstrap')), patch('Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.resolve_target', return_value={'classification': 'production', 'rel_path': 'scripts/grand.py'}):
				TurnTelemetryRecorder.record_allowed_write_telemetry('write_file', {'Content': 'x = 1\n', 'Path': str(app_py)}, pay)
			self.assertIsNotNone(ActiveTurnPointer.read(turns_dir, CID_LIVE))
			self.assertEqual(1, json.loads((turns_dir / f'{exp_key}-budget.json').read_text(encoding='utf-8'))['production_write_count'])
if '__main__' == __name__:
	unittest.main()
