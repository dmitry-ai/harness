# 2026-12-09 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-09 "Retire turn_budget PreToolGate into post-allow TurnTelemetryRecorder facade": https://github.com/dmitry-ai/harness/issues/642
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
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
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp).resolve()
			turns_dir = root / '\ua616/data/turns'
			turns_dir.mkdir(parents=True, exist_ok=True)
			(turns_dir / 'tkwt.json').write_text(json.dumps({'conversation_id': CID_LIVE, 'key': 'tkwt', 'native_turn_id': 'ag-wt', 'status': 'open'}), encoding='utf-8')
			wt_py = root / '\ua616/data/worktrees/t1/scripts/Df/Harness/NewMod.py'
			wt_py.parent.mkdir(parents=True, exist_ok=True)
			wt_py.write_text('x = 1\n', encoding='utf-8')
			scratch_f = root / '\ua616/data/scratch/note.md'
			pay = {'conversationId': CID_LIVE, 'cwd': str(wt_py.parent)}
			with patch('Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.resolve_turn_context', return_value=None), patch('Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.resolve_target', return_value={'classification': 'production', 'rel_path': 'scripts/Df/Harness/NewMod.py'}):
				TurnTelemetryRecorder.record_allowed_write_telemetry('write_file', {'Content': 'hi', 'Path': str(scratch_f)}, pay)
				self.assertFalse((turns_dir / 'tkwt-budget.json').exists())
				TurnTelemetryRecorder.record_allowed_write_telemetry('write_file', {'Content': 'x = 1\n', 'Path': str(wt_py)}, pay)
			data = json.loads((turns_dir / 'tkwt-budget.json').read_text(encoding='utf-8'))
			self.assertEqual(1, data['production_write_count'])
			self.assertEqual(1, data['tracked_code_write_count'])
			self.assertEqual(['scripts/Df/Harness/NewMod.py'], data['production_touched_files'])
	# @used-by :mod:`unittest`
	def test_05_child_write_telemetry_supports_dual_repo_v2_software_subdirs_and_workspace_paths(self) -> None:
		from Df.Harness.Gate.TurnTelemetryRecorder import TurnTelemetryRecorder
		cid_child = 'bbbbbbbb-1111-2222-3333-444444444444'
		with tempfile.TemporaryDirectory() as tmp:
			base = Path(tmp).resolve()
			dual, v2, flat = (base / 'dual', base / 'v2proj', base / 'flatproj')
			dual_turns, v2_turns, flat_turns = (dual / '_/\ua616/data/turns', v2 / '\ua616/data/turns', flat / '\ua616/data/turns')
			for tdir, key in ((dual_turns, 'tkdual'), (v2_turns, 'tkv2'), (flat_turns, 'tkflat')):
				tdir.mkdir(parents=True)
				(tdir / f'{key}.json').write_text(json.dumps({'conversation_id': CID_LIVE, 'key': key, 'native_turn_id': f'ag-{key}', 'status': 'open'}), encoding='utf-8')
			(dual / 'code').mkdir()
			targets = (dual / '_/\ua616/data/worktrees/wt1/scripts/A.py', dual / 'code/src/D.py', v2 / '\u2c0f/\u227b/\u2655/\u26ef/scripts/B.py', flat / 'src/nested/C.py')
			for target in targets:
				target.parent.mkdir(parents=True)
				target.write_text('x = 1\n', encoding='utf-8')
			dual_wt_py, dual_code_py, v2_py, flat_py = targets
			with patch('Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.resolve_turn_context', return_value=None), patch('Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.resolve_target', side_effect=lambda p, **_kw: {'classification': 'production', 'rel_path': p.name}), patch('Df.Harness.Issue.TurnScopeResolver.TurnScopeResolver.resolve_primary_cid', side_effect=lambda _plat, cid: CID_LIVE if cid_child == cid else cid) as mock_prim:
				TurnTelemetryRecorder.record_allowed_write_telemetry('write_file', {'Content': 'x = 1\n', 'Path': str(dual_wt_py)}, {'conversationId': cid_child, 'workspacePaths': [dual_wt_py.parent.as_uri()]})
				TurnTelemetryRecorder.record_allowed_write_telemetry('write_file', {'Content': 'x = 1\n', 'Path': str(dual_code_py)}, {'conversationId': cid_child, 'cwd': str(dual_code_py.parent)})
				TurnTelemetryRecorder.record_allowed_write_telemetry('write_file', {'Content': 'x = 1\n', 'Path': str(v2_py)}, {'conversationId': cid_child, 'cwd': str(v2_py.parent)})
				TurnTelemetryRecorder.record_allowed_write_telemetry('write_file', {'Content': 'x = 1\n', 'Path': str(flat_py)}, {'conversationId': CID_LIVE, 'cwd': str(flat_py.parent)})
				self.assertEqual(3, mock_prim.call_count)
			self.assertEqual(2, json.loads((dual_turns / 'tkdual-budget.json').read_text(encoding='utf-8'))['production_write_count'])
			self.assertEqual(1, json.loads((v2_turns / 'tkv2-budget.json').read_text(encoding='utf-8'))['production_write_count'])
			self.assertEqual(1, json.loads((flat_turns / 'tkflat-budget.json').read_text(encoding='utf-8'))['production_write_count'])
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
if '__main__' == __name__:
	unittest.main()
