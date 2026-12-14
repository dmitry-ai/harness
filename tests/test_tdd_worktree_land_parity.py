# 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-14 "Enforce TDD land parity and verified worktree_land receipts in WorktreeLander": https://github.com/dmitry-ai/harness/issues/741
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
_CID = 'cccccccc-3333-4333-8333-333333333333'
_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
# @used-by :func:`_seed_repo_and_wt()`
# @used-by :meth:`TddWorktreeLandParityTests.test_01_worktree_land_blocks_on_target_worktree_tdd_red_violation()`
# @used-by :meth:`TddWorktreeLandParityTests.test_04_merge_base_ignores_newer_main_commits_and_sibling_prefix_does_not_collide()`
def _git(cwd: Path, *args: str) -> str:
	proc = subprocess.run(['git', '--no-optional-locks', '-C', str(cwd), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30, check=False, creationflags=_NO_WINDOW)
	if 0 != proc.returncode:
		raise AssertionError(f'git {args} failed: {proc.stdout}\n{proc.stderr}')
	return proc.stdout.strip()
# @used-by :meth:`TddWorktreeLandParityTests.test_01_worktree_land_blocks_on_target_worktree_tdd_red_violation()`
# @used-by :meth:`TddWorktreeLandParityTests.test_02_sibling_violation_and_non_agent_cli_do_not_block_and_receipt_recorded()`
# @used-by :meth:`TddWorktreeLandParityTests.test_03_no_tests_override_on_executable_diff_does_not_forge_worktree_land_receipt()`
# @used-by :meth:`TddWorktreeLandParityTests.test_04_merge_base_ignores_newer_main_commits_and_sibling_prefix_does_not_collide()`
# @used-by :meth:`TddWorktreeLandParityTests.test_05_opencode_mixed_case_session_id_and_none_test_result_guard()`
def _land_cfg(proj: Path, *, run_tests: bool=True, no_tests_reason: str | None=None) -> dict:
	return {'cleanup_fn': None, 'git_exec_fn': None, 'health_fn': lambda _r: {'ok': True}, 'leases_dir': proj / '\ua616/data/leases', 'no_tests_reason': no_tests_reason, 'owner': 'test-owner', 'polyglot_test_fn': lambda *_a, **_kw: (True, {'ok': True}), 'post_merge_fn': None, 'promote_snapshot': False, 'push': False, 'remove': True, 'run_tests': run_tests, 'snapshot_store': None, 'tag': False, 'target_branch': 'main', 'wait_timeout': 5.0, 'workers': 1}
# @used-by :meth:`TddWorktreeLandParityTests.test_01_worktree_land_blocks_on_target_worktree_tdd_red_violation()`
# @used-by :meth:`TddWorktreeLandParityTests.test_02_sibling_violation_and_non_agent_cli_do_not_block_and_receipt_recorded()`
# @used-by :meth:`TddWorktreeLandParityTests.test_03_no_tests_override_on_executable_diff_does_not_forge_worktree_land_receipt()`
# @used-by :meth:`TddWorktreeLandParityTests.test_04_merge_base_ignores_newer_main_commits_and_sibling_prefix_does_not_collide()`
def _seed_ag_turn(proj: Path, rows: list[dict]) -> Path:
	ag = proj / 'ag_backend'
	logs = ag / f'brain/{_CID}/.system_generated/logs'
	logs.mkdir(parents=True, exist_ok=True)
	(ag / 'conversations').mkdir(parents=True, exist_ok=True)
	(logs / 'transcript_full.jsonl').write_text('\n'.join((json.dumps(r) for r in rows)) + ('\n' if rows else ''), encoding='utf-8')
	sconn = sqlite3.connect(str(ag / 'conversation_summaries.db'))
	try:
		sconn.execute('CREATE TABLE conversation_summaries (conversation_id TEXT, parent_conversation_id TEXT, title TEXT, status TEXT, not_fully_idle INTEGER, killed INTEGER, last_modified_time TEXT, last_user_input_step_index INTEGER, workspace_uris TEXT)')
		sconn.execute('INSERT INTO conversation_summaries VALUES (?,?,?,?,?,?,?,?,?)', (_CID, '', 'T', 'CASCADE_RUN_STATUS_RUNNING', 1, 0, '2026-12-14T10:00:00Z', 0, json.dumps([proj.as_uri()])))
		sconn.commit()
	finally:
		sconn.close()
	cconn = sqlite3.connect(str(ag / f'conversations/{_CID}.db'))
	try:
		cconn.execute('CREATE TABLE steps (idx INTEGER, step_type INTEGER, status INTEGER, step_format INTEGER, step_payload BLOB)')
		cconn.execute('INSERT INTO steps VALUES (0, 14, 3, 0, ?)', (b'\x9a\x01\x05\x12\x03Fix',))
		cconn.commit()
	finally:
		cconn.close()
	turns_dir = proj / '\ua616/data/turns'
	turns_dir.mkdir(parents=True, exist_ok=True)
	state = {'key': 'tk-741', 'status': 'open', 'platform': 'antigravity', 'conversation_id': _CID, 'native_backend': str(ag), 'native_turn_id': f'ag-{_CID}-0', 'project_root': str(proj)}
	(turns_dir / 'tk-741.json').write_text(json.dumps(state), encoding='utf-8')
	return turns_dir
# @used-by :meth:`TddWorktreeLandParityTests.test_01_worktree_land_blocks_on_target_worktree_tdd_red_violation()`
# @used-by :meth:`TddWorktreeLandParityTests.test_02_sibling_violation_and_non_agent_cli_do_not_block_and_receipt_recorded()`
# @used-by :meth:`TddWorktreeLandParityTests.test_03_no_tests_override_on_executable_diff_does_not_forge_worktree_land_receipt()`
# @used-by :meth:`TddWorktreeLandParityTests.test_04_merge_base_ignores_newer_main_commits_and_sibling_prefix_does_not_collide()`
# @used-by :meth:`TddWorktreeLandParityTests.test_05_opencode_mixed_case_session_id_and_none_test_result_guard()`
def _seed_repo_and_wt(base: Path, wt_name: str, *, wt_file: str='src/mod.py', wt_content: str='def val() -> int:\n\treturn 2\n') -> tuple[Path, Path, Path]:
	proj = base / 'proj'
	repo = proj / 'code'
	(repo / 'src').mkdir(parents=True)
	(repo / 'src/mod.py').write_text('def val() -> int:\n\treturn 1\n', encoding='utf-8', newline='\n')
	_git(repo, 'init', '-b', 'main')
	_git(repo, 'config', 'user.email', 'test@example.com')
	_git(repo, 'config', 'user.name', 'Test User')
	_git(repo, 'add', '.')
	_git(repo, 'commit', '--no-verify', '-m', 'init')
	wt = (proj / '\ua616/data/worktrees' / wt_name).resolve()
	wt.parent.mkdir(parents=True, exist_ok=True)
	_git(repo, 'worktree', 'add', '-b', f'task/{wt_name}', str(wt), 'main')
	target = wt / wt_file
	target.parent.mkdir(parents=True, exist_ok=True)
	target.write_text(wt_content, encoding='utf-8', newline='\n')
	_git(wt, 'add', '.')
	_git(wt, 'commit', '--no-verify', '-m', 'change')
	return (proj.resolve(), repo.resolve(), wt)
class TddWorktreeLandParityTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_worktree_land_blocks_on_target_worktree_tdd_red_violation(self) -> None:
		from Df.Harness.Git.WorktreeLander import WorktreeLander
		with tempfile.TemporaryDirectory() as td:
			proj, repo, wt_bad = _seed_repo_and_wt(Path(td).resolve(), 'wt-bad')
			head_before = _git(repo, 'rev-parse', 'HEAD')
			rows = [{'step_index': 0, 'type': 'USER_INPUT', 'content': 'Fix'}, {'step_index': 2, 'type': 'PLANNER_RESPONSE', 'created_at': '2026-12-14T10:00:01Z', 'tool_calls': [{'name': 'write_file', 'args': {'Path': str(wt_bad / 'src/mod.py'), 'Content': 'def val() -> int:\n\treturn 2\n'}}]}]
			_seed_ag_turn(proj, rows)
			with patch.dict('os.environ', {'ANTIGRAVITY_CONVERSATION_ID': _CID}):
				res = WorktreeLander(repo, wt_bad, 'task/wt-bad', _land_cfg(proj)).land()
			self.assertFalse(res['valid'], res)
			self.assertEqual('tdd_parity', res.get('stage'))
			self.assertTrue(wt_bad.is_dir())
			self.assertEqual(head_before, _git(repo, 'rev-parse', 'HEAD'))
	# @used-by :mod:`unittest`
	def test_02_sibling_violation_and_non_agent_cli_do_not_block_and_receipt_recorded(self) -> None:
		from Df.Harness.Git.WorktreeLander import WorktreeLander
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		from Df.Harness.Tdd.Enforcement import Enforcement
		with tempfile.TemporaryDirectory() as td:
			proj, repo, wt_ok = _seed_repo_and_wt(Path(td).resolve(), 'wt-ok')
			wt_sib = (proj / '\ua616/data/worktrees/wt-sib').resolve()
			test_f = wt_ok / 'tests/test_mod.py'
			self.assertFalse(Enforcement.verify_worktree_land_parity(repo, wt_ok, project_root=proj, env={})['checked'])
			rows = [{'step_index': 0, 'type': 'USER_INPUT', 'content': 'Fix'}, {'step_index': 1, 'type': 'PLANNER_RESPONSE', 'created_at': '2026-12-14T10:00:01Z', 'tool_calls': [{'name': 'write_file', 'args': {'Path': str(wt_sib / 'src/other.py'), 'Content': 'x = 1\n'}}]}, {'step_index': 2, 'type': 'PLANNER_RESPONSE', 'created_at': '2026-12-14T10:00:02Z', 'tool_calls': [{'name': 'write_file', 'args': {'Path': str(test_f), 'Content': 'assert True\n'}}]}, {'step_index': 3, 'type': 'PLANNER_RESPONSE', 'created_at': '2026-12-14T10:00:03Z', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': f'python -m unittest -f {test_f}'}}]}, {'step_index': 4, 'type': 'GENERIC', 'content': 'Command exited with code 1.\nFAIL\n'}, {'step_index': 5, 'type': 'PLANNER_RESPONSE', 'created_at': '2026-12-14T10:00:04Z', 'tool_calls': [{'name': 'write_file', 'args': {'Path': str(wt_ok / 'src/mod.py'), 'Content': 'def val() -> int:\n\treturn 2\n'}}]}]
			turns_dir = _seed_ag_turn(proj, rows)
			with patch.dict('os.environ', {'ANTIGRAVITY_CONVERSATION_ID': _CID, 'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns_dir)}):
				res = WorktreeLander(repo, wt_ok, 'task/wt-ok', _land_cfg(proj)).land()
			self.assertTrue(res['valid'], res)
			self.assertTrue(res['landed'])
			recs = ExecutionReceiptRepository.query(turns_dir=turns_dir, kind='worktree_land')
			self.assertEqual(1, len(recs), recs)
			self.assertTrue(recs[0]['ok'])
	# @used-by :mod:`unittest`
	def test_03_no_tests_override_on_executable_diff_does_not_forge_worktree_land_receipt(self) -> None:
		from Df.Harness.Git.WorktreeLander import WorktreeLander
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		with tempfile.TemporaryDirectory() as td:
			proj, repo, wt_nt = _seed_repo_and_wt(Path(td).resolve(), 'wt-nt')
			turns_dir = _seed_ag_turn(proj, [{'step_index': 0, 'type': 'USER_INPUT', 'content': 'Fix'}])
			cfg = _land_cfg(proj, run_tests=False, no_tests_reason='External integration verification completed on staging harness runner.')
			with patch.dict('os.environ', {'ANTIGRAVITY_CONVERSATION_ID': _CID, 'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns_dir)}):
				res = WorktreeLander(repo, wt_nt, 'task/wt-nt', cfg).land()
			self.assertTrue(res['valid'], res)
			self.assertEqual(0, res['test_runs'])
			recs = ExecutionReceiptRepository.query(turns_dir=turns_dir, kind='worktree_land')
			self.assertEqual([], recs)
	# @used-by :mod:`unittest`
	def test_04_merge_base_ignores_newer_main_commits_and_sibling_prefix_does_not_collide(self) -> None:
		from Df.Harness.Git.WorktreeLander import WorktreeLander
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		from Df.Harness.Tdd.Enforcement import Enforcement
		with tempfile.TemporaryDirectory() as td:
			proj, repo, wt_short = _seed_repo_and_wt(Path(td).resolve(), 'wt-74', wt_file='docs/note.md', wt_content='# Note\n')
			(repo / 'src/newer.py').write_text('def extra() -> int:\n\treturn 9\n', encoding='utf-8', newline='\n')
			_git(repo, 'add', '.')
			_git(repo, 'commit', '--no-verify', '-m', 'main-advance')
			wt_long = (proj / '\ua616/data/worktrees/wt-741').resolve()
			rows = [{'step_index': 0, 'type': 'USER_INPUT', 'content': 'Fix'}, {'step_index': 2, 'type': 'PLANNER_RESPONSE', 'created_at': '2026-12-14T10:00:01Z', 'tool_calls': [{'name': 'write_file', 'args': {'Path': str(wt_long / 'src/mod.py'), 'Content': 'x = 2\n'}}]}]
			turns_dir = _seed_ag_turn(proj, rows)
			parity_doc = Enforcement.verify_worktree_land_parity(repo, wt_short, project_root=proj, env={'ANTIGRAVITY_CONVERSATION_ID': _CID})
			self.assertFalse(parity_doc['checked'], parity_doc)
			self.assertTrue(parity_doc['verified'], parity_doc)
			(wt_short / 'src/mod.py').write_text('def val() -> int:\n\treturn 3\n', encoding='utf-8', newline='\n')
			_git(wt_short, 'add', '.')
			_git(wt_short, 'commit', '--no-verify', '-m', 'exec-on-short')
			parity_sib = Enforcement.verify_worktree_land_parity(repo, wt_short, project_root=proj, env={'ANTIGRAVITY_CONVERSATION_ID': _CID})
			self.assertTrue(parity_sib['checked'], parity_sib)
			self.assertTrue(parity_sib['verified'], parity_sib)
			res = WorktreeLander(repo, wt_short, 'task/wt-74', _land_cfg(proj, run_tests=False, no_tests_reason='Verified sibling prefix isolation in unit test.')).land()
			self.assertTrue(res['valid'], res)
			self.assertEqual([], ExecutionReceiptRepository.query(turns_dir=turns_dir, kind='worktree_land'))
	# @used-by :mod:`unittest`
	def test_05_opencode_mixed_case_session_id_and_none_test_result_guard(self) -> None:
		from Df.Harness.Git.WorktreeLander import WorktreeLander
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		from Df.Harness.Tdd.Enforcement import Enforcement
		with tempfile.TemporaryDirectory() as td:
			proj, repo, wt_oc = _seed_repo_and_wt(Path(td).resolve(), 'wt-oc')
			oc_dir, sid = (proj / 'oc_backend', 'ses_Prim001')
			oc_dir.mkdir(parents=True, exist_ok=True)
			conn = sqlite3.connect(str(oc_dir / 'opencode.db'))
			try:
				conn.execute('CREATE TABLE session_v2 (id TEXT, parent_id TEXT, title TEXT, directory TEXT, time_created INTEGER, time_updated INTEGER, model TEXT)')
				conn.execute('CREATE TABLE session_message (id TEXT, session_id TEXT, type TEXT, seq INTEGER, time_created INTEGER, time_updated INTEGER, data TEXT)')
				conn.execute('CREATE TABLE session_part (message_id TEXT, session_id TEXT, ordinal INTEGER, type TEXT, call_id TEXT, time_created INTEGER, time_updated INTEGER, data TEXT)')
				conn.execute('INSERT INTO session_v2 VALUES (?,?,?,?,?,?,?)', (sid, '', 'T', str(proj), 1700000000000, 1700000005000, ''))
				conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('m0', sid, 'user', 0, 1700000000000, 1700000000000, json.dumps({'text': 'Fix'})))
				conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('m1', sid, 'assistant', 1, 1700000001000, 1700000002000, json.dumps({'time': {'created': 1700000001000, 'completed': 1700000002000}})))
				pdata = {'name': 'write', 'state': {'status': 'completed', 'input': {'path': str(wt_oc / 'src/mod.py'), 'content': 'def val() -> int:\n\treturn 2\n'}}}
				conn.execute('INSERT INTO session_part VALUES (?,?,?,?,?,?,?,?)', ('m1', sid, 0, 'tool', 'c1', 1700000001000, 1700000002000, json.dumps(pdata)))
				conn.commit()
			finally:
				conn.close()
			turns_dir = proj / '\ua616/data/turns'
			turns_dir.mkdir(parents=True, exist_ok=True)
			(turns_dir / 'tk-oc.json').write_text(json.dumps({'key': 'tk-oc', 'status': 'open', 'platform': 'opencode', 'conversation_id': sid, 'native_backend': str(oc_dir), 'native_turn_id': f'oc-{sid}-0', 'project_root': str(proj)}), encoding='utf-8')
			parity = Enforcement.verify_worktree_land_parity(repo, wt_oc, project_root=proj, env={'OPENCODE_SESSION_ID': sid.lower()})
			self.assertTrue(parity['checked'], parity)
			self.assertFalse(parity['verified'], parity)
			lander = WorktreeLander(repo, wt_oc, 'task/wt-oc', _land_cfg(proj))
			with patch.dict('os.environ', {'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns_dir), 'OPENCODE_SESSION_ID': sid}):
				lander._WorktreeLander__record_land_receipt({'valid': True, 'landed': True, 'test_runs': 1, 'test_result': None})
			self.assertEqual([], ExecutionReceiptRepository.query(turns_dir=turns_dir, kind='worktree_land'))
if '__main__' == __name__:
	unittest.main()
