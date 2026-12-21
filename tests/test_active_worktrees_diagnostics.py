# 2026-12-21 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from datetime import datetime, timezone
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
_CID = '44444444-5555-4666-8777-888888888888'
_TK = 'b' * 40
# @used-by :func:`_init_git_repo()`
# @used-by :meth:`ActiveWorktreesDiagnosticsTests.test_01_list_active_worktrees_parses_linked_worktrees_and_ignores_stale_or_non_worktree_dirs()`
def _git(repo: Path, *args: str) -> str:
	proc = subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=30, check=True)
	return (proc.stdout or '').strip()
# @used-by :meth:`ActiveWorktreesDiagnosticsTests.test_01_list_active_worktrees_parses_linked_worktrees_and_ignores_stale_or_non_worktree_dirs()`
# @used-by :meth:`ActiveWorktreesDiagnosticsTests.test_02_active_worktrees_included_in_recover_checkpoint_dry_run_live_and_compaction_index()`
# @used-by :meth:`ActiveWorktreesDiagnosticsTests.test_03_turn_begin_message_and_worktree_isolation_gate_surface_active_worktrees()`
def _init_git_repo(repo: Path, files: dict[str, str]) -> Path:
	repo.mkdir(parents=True, exist_ok=True)
	_git(repo, 'init', '-b', 'main')
	_git(repo, 'config', 'user.email', 'test@example.com')
	_git(repo, 'config', 'user.name', 'Test')
	for rel, body in files.items():
		fp = repo / rel
		fp.parent.mkdir(parents=True, exist_ok=True)
		fp.write_text(body, encoding='utf-8')
	_git(repo, 'add', '.')
	_git(repo, 'commit', '-m', 'init')
	return repo
# 2026-12-21 "Implement SHA-256 COMPACT-1 verification and live active_worktrees diagnostics": https://github.com/dmitry-ai/harness/issues/806
# @used-by :mod:`unittest`
class ActiveWorktreesDiagnosticsTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_list_active_worktrees_parses_linked_worktrees_and_ignores_stale_or_non_worktree_dirs(self) -> None:
		from Df.Harness.Git.ActiveWorktreeLocator import ActiveWorktreeLocator
		from agent_tools.worktree_flow import worktree_begin
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve() / 'proj'
			repo = _init_git_repo(proj / '\u2c0f/\u227b/\u2655/\u26ef', {'paths.json': '{}\n', 'runtime.json': '{}\n', 'scripts/check_rules_and_server_gate.py': 'X = 1\n'})
			wt_dir = proj / '\ua616/data/worktrees'
			wt1 = Path(worktree_begin(repo, 'alpha-task', worktrees_dir=wt_dir)['worktree'])
			wt2 = Path(worktree_begin(repo, 'detached-task', worktrees_dir=wt_dir)['worktree'])
			_git(wt2, 'checkout', '--detach', 'HEAD')
			(wt_dir / 'plain-dir').mkdir(parents=True)
			stale = wt_dir / 'stale-wt'
			stale.mkdir(parents=True)
			(stale / '.git').write_text('gitdir: /nonexistent/path/worktrees/stale\n', encoding='utf-8')
			custom_gd = wt_dir / 'custom-ref-gd'
			custom_gd.mkdir(parents=True)
			(custom_gd / 'HEAD').write_text('ref: refs/tags/v1\n', encoding='utf-8')
			custom_wt = wt_dir / 'custom-ref'
			custom_wt.mkdir(parents=True)
			(custom_wt / '.git').write_text(f'gitdir: {custom_gd.as_posix()}\n', encoding='utf-8')
			found = ActiveWorktreeLocator.list_active_worktrees(proj)
			by_name = {it['name']: it for it in found}
			self.assertEqual({'alpha-task', 'custom-ref', 'detached-task'}, set(by_name.keys()))
			self.assertEqual('task/alpha-task', by_name['alpha-task']['branch'])
			self.assertEqual(wt1.resolve().as_posix(), by_name['alpha-task']['path'])
			self.assertEqual(12, len(by_name['detached-task']['branch']))
			self.assertEqual('refs/tags/v1', by_name['custom-ref']['branch'])
			found_from_repo = ActiveWorktreeLocator.list_active_worktrees(repo)
			self.assertEqual(found, found_from_repo)
	# @used-by :mod:`unittest`
	def test_02_active_worktrees_included_in_recover_checkpoint_dry_run_live_and_compaction_index(self) -> None:
		from Df.Harness.lib import completion_recovery as cr
		from agent_tools.worktree_flow import worktree_begin
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve() / 'proj'
			repo = _init_git_repo(proj / 'repo', {'app.py': 'X = 1\n'})
			(proj / '\ua616/data/turns').mkdir(parents=True)
			wt_dir = proj / '\ua616/data/worktrees'
			wt = Path(worktree_begin(repo, 'live-wt', worktrees_dir=wt_dir)['worktree'])
			turn = {'turn_id': 't0', 'start_step': 0, 'owned': True, 'aborted': False, 'requests': [{'id': 'r1', 'native_step': 0, 'text': 'hi'}], 'compaction': {'occurred': True, 'checkpoint_steps': [2], 'last_checkpoint_step': 2, 'pre_checkpoint_tool_steps': [1], 'pre_checkpoint_read_files': [], 'post_checkpoint_read_files': [], 'post_checkpoint_written_files': [], 'evicted_unreread_files': [], 'pre_checkpoint_records': [{'step': 1, 'tools': ['read_file'], 'outputs': ['o']}], 'recovered_in_trace': False}}
			native = {'primary': True, 'platform': 'antigravity', 'conversation_id': _CID, 'native_backend': str(proj / 'ag'), 'backend': str(proj / 'ag'), 'active_turn_id': 't0', 'turns': [turn]}
			ops = {'native': lambda *_a, **_k: native, 'key': lambda _n, _t: 'k-wt', 'now': lambda: '2026-12-21T18:35:00Z'}
			dry = cr.dfh_recover_checkpoint(proj, _CID, dry_run=True, ops=ops)
			self.assertEqual([wt.resolve().as_posix()], [it['path'] for it in dry['active_worktrees']])
			live = cr.dfh_recover_checkpoint(proj, _CID, dry_run=False, ops=ops)
			self.assertEqual([wt.resolve().as_posix()], [it['path'] for it in live['active_worktrees']])
			idx_data = json.loads((proj / live['index_file']).read_text(encoding='utf-8'))
			self.assertEqual([wt.resolve().as_posix()], [it['path'] for it in idx_data['active_worktrees']])
			self.assertEqual('task/live-wt', idx_data['active_worktrees'][0]['branch'])
	# @used-by :mod:`unittest`
	def test_03_turn_begin_message_and_worktree_isolation_gate_surface_active_worktrees(self) -> None:
		from Df.Harness.Gate.TurnBeginCommandSpecification import TurnBeginCommandSpecification
		from Df.Harness.Gate.WorktreeIsolationGate import WorktreeIsolationGate
		from Df.Harness.lib.hook_pre_invocation_ops import dfh_format_turn_begin_message
		from agent_tools.worktree_flow import worktree_begin
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve() / 'proj'
			repo = _init_git_repo(proj / '\u2c0f/\u227b/\u2655/\u26ef', {'paths.json': '{}\n', 'runtime.json': '{}\n', 'scripts/check_rules_and_server_gate.py': 'X = 1\n'})
			empty_msg = dfh_format_turn_begin_message(proj, {'turn_key': _TK, 'conversation_id': _CID}, conversation_id=_CID)
			self.assertNotIn('active_worktrees=', empty_msg['injectSteps'][0]['systemMessage']['systemMessage'])
			wt_dir = proj / '\ua616/data/worktrees'
			wt = Path(worktree_begin(repo, 'diag-wt', worktrees_dir=wt_dir)['worktree'])
			live_msg = dfh_format_turn_begin_message(proj, {'turn_key': _TK, 'conversation_id': _CID}, conversation_id=_CID)
			sys_text = live_msg['injectSteps'][0]['systemMessage']['systemMessage']
			self.assertIn('active_worktrees=', sys_text)
			self.assertIn(wt.resolve().as_posix(), sys_text)
			self.assertIn('task/diag-wt', sys_text)
			self.assertTrue(TurnBeginCommandSpecification.is_message_satisfied(live_msg, expected_turn_key=_TK, expected_conversation_id=_CID))
			gate = WorktreeIsolationGate()
			err_harness = gate.check('edit_file', {'Path': str(repo / 'scripts/check_rules_and_server_gate.py')}, {'cwd': str(proj)})
			self.assertIsNotNone(err_harness)
			self.assertIn('Active worktrees:', err_harness or '')
			self.assertIn(wt.resolve().as_posix(), err_harness or '')
			other_proj = Path(td).resolve() / 'other'
			other_repo = _init_git_repo(other_proj / 'code', {'app.py': 'V = 1\n'})
			other_turns = other_proj / '\ua616/data/turns'
			other_turns.mkdir(parents=True)
			now_iso = datetime.now(timezone.utc).isoformat()
			for idx in (1, 2):
				(other_turns / f't{idx}.json').write_text(json.dumps({'status': 'open', 'conversation_id': f'c{idx}', 'updated_at': now_iso, 'created_at': now_iso}), encoding='utf-8')
			other_wt = Path(worktree_begin(other_repo, 'peer-wt', worktrees_dir=other_proj / '\ua616/data/worktrees')['worktree'])
			err_other = gate.check('edit_file', {'Path': str(other_repo / 'app.py')}, {'cwd': str(other_proj)})
			self.assertIsNotNone(err_other)
			self.assertIn('Active worktrees:', err_other or '')
			self.assertIn(other_wt.resolve().as_posix(), err_other or '')
if '__main__' == __name__:
	unittest.main()