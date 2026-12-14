# 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-14 "Add realistic Antigravity JSONL TDD and worktree retirement E2E suite": https://github.com/dmitry-ai/harness/issues/751
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
import json
import os
import subprocess
import sys
import tempfile
import unittest
_MOD_SRC = 'PROMPT = """\n# prompt title\n"""\ndef compute() -> int:\n\treturn 1\n'
_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
_WT_ROOT = Path(__file__).resolve().parents[1]
for _p in (_WT_ROOT / 'scripts', _WT_ROOT / 'tests'):
	if str(_p) not in sys.path:
		sys.path.insert(0, str(_p))
# @used-by :func:`_init_e2e_workspace()`
# @used-by :meth:`TddSameStepAndRetiredWorktreeTests.test_04_new_test_write_file_survives_retroactive_used_by_commit_in_same_turn()`
def _git(repo: Path, *args: str) -> None:
	proc = subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30, check=False, creationflags=_NO_WINDOW)
	if 0 != proc.returncode:
		raise AssertionError(f'git {args} failed: {proc.stderr or proc.stdout}')
# @used-by :meth:`TddSameStepAndRetiredWorktreeTests.test_01_subsecond_red_watchdog_boundary_keeps_order_in_turn_scanner_events_and_pretool()`
# @used-by :meth:`TddSameStepAndRetiredWorktreeTests.test_02_parallel_same_step_test_write_and_run_command_rejected_in_pretool_and_evaluator()`
# @used-by :meth:`TddSameStepAndRetiredWorktreeTests.test_03_post_green_comment_edit_versus_multiline_string_hash_line_classification()`
# @used-by :meth:`TddSameStepAndRetiredWorktreeTests.test_04_new_test_write_file_survives_retroactive_used_by_commit_in_same_turn()`
# @used-by :meth:`TddSameStepAndRetiredWorktreeTests.test_05_unmerged_worktree_cleanup_retires_scope_and_replacement_worktree_lands_cleanly()`
def _init_e2e_workspace(base: Path, wt_names: tuple[str, ...]) -> tuple[Path, Path, Path, dict[str, Path], Path]:
	proj, backend = (base / 'proj', base / 'backend')
	main_repo = (proj / '\u2c0f/\u227b/\u2655/\u26ef').resolve()
	turns_dir = (proj / '\ua616/data/turns').resolve()
	main_repo.mkdir(parents=True)
	turns_dir.mkdir(parents=True)
	_git(main_repo, 'init', '-q', '-b', 'main')
	_git(main_repo, 'config', 'user.email', 'test@example.com')
	_git(main_repo, 'config', 'user.name', 'Test User')
	(main_repo / 'scripts').mkdir()
	(main_repo / 'tests').mkdir()
	(main_repo / 'scripts/mod.py').write_text(_MOD_SRC, encoding='utf-8')
	(main_repo / 'tests/test_base.py').write_text('def test_base() -> None:\n\tassert True\n', encoding='utf-8')
	_git(main_repo, 'add', '-A')
	_git(main_repo, 'commit', '-q', '--no-verify', '-m', 'init')
	wts: dict[str, Path] = {}
	for wname in wt_names:
		wt = (proj / '\ua616/data/worktrees' / wname).resolve()
		wt.parent.mkdir(parents=True, exist_ok=True)
		_git(main_repo, 'worktree', 'add', '-q', '-b', f'task/{wname}', str(wt), 'main')
		wts[wname] = wt
	return (proj, backend, main_repo, wts, turns_dir)
# @used-by :meth:`TddSameStepAndRetiredWorktreeTests.test_01_subsecond_red_watchdog_boundary_keeps_order_in_turn_scanner_events_and_pretool()`
# @used-by :meth:`TddSameStepAndRetiredWorktreeTests.test_02_parallel_same_step_test_write_and_run_command_rejected_in_pretool_and_evaluator()`
# @used-by :meth:`TddSameStepAndRetiredWorktreeTests.test_03_post_green_comment_edit_versus_multiline_string_hash_line_classification()`
# @used-by :meth:`TddSameStepAndRetiredWorktreeTests.test_04_new_test_write_file_survives_retroactive_used_by_commit_in_same_turn()`
# @used-by :meth:`TddSameStepAndRetiredWorktreeTests.test_05_unmerged_worktree_cleanup_retires_scope_and_replacement_worktree_lands_cleanly()`
def _scan_both_paths(proj: Path, backend: Path, cid: str, rows: list[dict], cwd: Path, turns_dir: Path, *, require_final_full_green: bool=True) -> tuple[dict, dict, Path]:
	from Df.Harness.Platform.Antigravity.TurnScanner import TurnScanner
	from Df.Harness.Tdd.Evaluator import Evaluator
	from Df.Harness.Tdd.EventsExtractor import EventsExtractor
	from Df.Harness.lib.completion_checks import dfh_tdd_status
	from test_stop_emergency_capture_and_foreign_sync import _seed_ag_conversation
	tx = _seed_ag_conversation(backend, proj, cid, 'Run task', 'Done.  \n')
	tx.write_text(''.join((json.dumps(r, ensure_ascii=False) + '\n' for r in rows)), encoding='utf-8')
	evs_pre = EventsExtractor(tx, cwd=cwd, payload={'conversationId': cid}, turns_dir=turns_dir).extract()
	res_pre = Evaluator(evs_pre, require_final_full_green=require_final_full_green, project_root=proj).evaluate()
	scanned = TurnScanner(proj, cid, backend=backend).scan()
	res_ans = dfh_tdd_status(proj, scanned['turns'][0], conversation_id=cid)
	return (res_pre, res_ans, tx)
class TddSameStepAndRetiredWorktreeTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_subsecond_red_watchdog_boundary_keeps_order_in_turn_scanner_events_and_pretool(self) -> None:
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		from Df.Harness.Tdd.Enforcement import Enforcement
		with tempfile.TemporaryDirectory() as td:
			proj, backend, _, wts, turns_dir = _init_e2e_workspace(Path(td).resolve(), ('wt-subsec',))
			wt = wts['wt-subsec']
			tf, pf, h_py, t_dir = (wt / 'tests/test_feat.py', wt / 'scripts/mod.py', wt / 'scripts/harness.py', wt / 'tests')
			tf.write_text('def test_feat() -> None:\n\tassert False\n', encoding='utf-8')
			cid = '11111111-1111-4111-8111-111111111101'
			red_cmd = f'python "{h_py}" test-watchdog --timeout 60 -- python -m pytest -x "{tf}"'
			rows = [
				{'step_index': 0, 'type': 'USER_INPUT', 'created_at': '2026-12-14T10:00:00Z', 'content': 'Run task'},
				{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'created_at': '2026-12-14T10:00:01Z', 'tool_calls': [{'name': 'write_file', 'args': {'Path': str(tf), 'Content': tf.read_text(encoding='utf-8')}}]},
				{'step_index': 2, 'type': 'GENERIC', 'content': f'Created {tf}'},
				{'step_index': 3, 'type': 'PLANNER_RESPONSE', 'created_at': '2026-12-14T10:00:05Z', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': red_cmd}}]},
				{'step_index': 4, 'type': 'GENERIC', 'content': 'Command exited with code 1.\nFAILED tests/test_feat.py\n'},
				{'step_index': 5, 'type': 'PLANNER_RESPONSE', 'created_at': '2026-12-14T10:00:05Z', 'tool_calls': [{'name': 'edit_file', 'args': {'Path': str(pf), 'Target': 'return 1', 'Replacement': 'return 2'}}]},
				{'step_index': 6, 'type': 'GENERIC', 'content': f'Made 1 replacement in {pf}.'},
				{'step_index': 7, 'type': 'PLANNER_RESPONSE', 'created_at': '2026-12-14T10:00:08Z', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': f'python -m pytest -x "{t_dir}"'}}]},
				{'step_index': 8, 'type': 'GENERIC', 'content': 'Command exited with code 0.\n2 passed in 0.10s\n'},
				{'step_index': 9, 'type': 'PLANNER_RESPONSE', 'created_at': '2026-12-14T10:00:09Z', 'content': 'Done.  \n', 'tool_calls': []},
			]
			env = {'ANTIGRAVITY_CONVERSATION_ID': cid, 'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns_dir)}
			with patch.dict(os.environ, env, clear=False), patch.object(ExecutionReceiptRepository, 'is_suppressed', return_value=False):
				ExecutionReceiptRepository.record('test_run', {'argv': ['python', '-m', 'pytest', '-x', str(tf)], 'cmd': red_cmd, 'cwd': str(proj), 'exit_code': 1, 'is_failure': True, 'is_full_suite': False, 'is_pass': False, 'scope_root': str(wt), 'started_ts': '2026-12-14T10:00:05.050000+00:00', 'targets': [str(tf)], 'ts': '2026-12-14T10:00:05.321677+00:00'}, target_path=wt, from_runner=True)
				res_pre, res_ans, tx = _scan_both_paths(proj, backend, cid, rows, wt, turns_dir)
				tx.write_text(''.join((json.dumps(r, ensure_ascii=False) + '\n' for r in rows[:5])), encoding='utf-8')
				pre_err = Enforcement().evaluate_pre_tool_use('edit_file', {'Path': str(pf), 'Target': 'return 1', 'Replacement': 'return 2'}, {'conversationId': cid, 'cwd': str(wt), 'transcriptPath': str(tx)})
			self.assertTrue(res_pre['verified'], res_pre)
			self.assertTrue(res_ans['verified'], res_ans)
			self.assertIsNone(pre_err, pre_err)
	# @used-by :mod:`unittest`
	def test_02_parallel_same_step_test_write_and_run_command_rejected_in_pretool_and_evaluator(self) -> None:
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		from Df.Harness.Tdd.Enforcement import Enforcement
		with tempfile.TemporaryDirectory() as td:
			proj, backend, _, wts, turns_dir = _init_e2e_workspace(Path(td).resolve(), ('wt-race',))
			wt = wts['wt-race']
			tf, pf, h_py = (wt / 'tests/test_race.py', wt / 'scripts/mod.py', wt / 'scripts/harness.py')
			tf.write_text('def test_race() -> None:\n\tassert False\n', encoding='utf-8')
			cid = '11111111-1111-4111-8111-111111111102'
			red_cmd = f'python "{h_py}" test-watchdog --timeout 60 -- python -m pytest -x "{tf}"'
			rows = [
				{'step_index': 0, 'type': 'USER_INPUT', 'created_at': '2026-12-14T10:00:00Z', 'content': 'Run task'},
				{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'created_at': '2026-12-14T10:00:02Z', 'tool_calls': [{'name': 'write_file', 'args': {'Path': str(tf), 'Content': tf.read_text(encoding='utf-8')}}, {'name': 'run_command', 'args': {'CommandLine': red_cmd}}]},
				{'step_index': 2, 'type': 'GENERIC', 'content': f'Created {tf}'},
				{'step_index': 3, 'type': 'GENERIC', 'content': 'Command exited with code 1.\nFAILED tests/test_race.py\n'},
				{'step_index': 4, 'type': 'PLANNER_RESPONSE', 'created_at': '2026-12-14T10:00:06Z', 'tool_calls': [{'name': 'edit_file', 'args': {'Path': str(pf), 'Target': 'return 1', 'Replacement': 'return 2'}}]},
				{'step_index': 5, 'type': 'GENERIC', 'content': f'Made 1 replacement in {pf}.'},
				{'step_index': 6, 'type': 'PLANNER_RESPONSE', 'created_at': '2026-12-14T10:00:09Z', 'content': 'Done.  \n', 'tool_calls': []},
			]
			env = {'ANTIGRAVITY_CONVERSATION_ID': cid, 'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns_dir)}
			with patch.dict(os.environ, env, clear=False), patch.object(ExecutionReceiptRepository, 'is_suppressed', return_value=False):
				ExecutionReceiptRepository.record('test_run', {'argv': ['python', '-m', 'pytest', '-x', str(tf)], 'cmd': red_cmd, 'cwd': str(proj), 'exit_code': 1, 'is_failure': True, 'is_full_suite': False, 'is_pass': False, 'scope_root': str(wt), 'started_ts': '2026-12-14T10:00:02.100000+00:00', 'targets': [str(tf)], 'ts': '2026-12-14T10:00:03.500000+00:00'}, target_path=wt, from_runner=True)
				res_pre, res_ans, tx = _scan_both_paths(proj, backend, cid, rows, wt, turns_dir, require_final_full_green=False)
				tx.write_text(''.join((json.dumps(r, ensure_ascii=False) + '\n' for r in rows[:4])), encoding='utf-8')
				pre_err = Enforcement().evaluate_pre_tool_use('edit_file', {'Path': str(pf), 'Target': 'return 1', 'Replacement': 'return 2'}, {'conversationId': cid, 'cwd': str(wt), 'transcriptPath': str(tx)})
			self.assertFalse(res_pre['verified'], res_pre)
			self.assertFalse(res_ans['verified'], res_ans)
			self.assertIsNotNone(pre_err)
			self.assertIn('TDD-RED-GATE', str(pre_err))
	# @used-by :mod:`unittest`
	def test_03_post_green_comment_edit_versus_multiline_string_hash_line_classification(self) -> None:
		from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		with tempfile.TemporaryDirectory() as td:
			proj, backend, _, wts, turns_dir = _init_e2e_workspace(Path(td).resolve(), ('wt-comment',))
			wt = wts['wt-comment']
			tf, pf, t_dir = (wt / 'tests/test_comm.py', wt / 'scripts/mod.py', wt / 'tests')
			tf.write_text('def test_comm() -> None:\n\tassert True\n', encoding='utf-8')
			cid_ok, cid_str = ('11111111-1111-4111-8111-111111111103', '11111111-1111-4111-8111-111111111104')
			base_rows = [
				{'step_index': 0, 'type': 'USER_INPUT', 'created_at': '2026-12-14T10:00:00Z', 'content': 'Run task'},
				{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'created_at': '2026-12-14T10:00:01Z', 'tool_calls': [{'name': 'write_file', 'args': {'Path': str(tf), 'Content': tf.read_text(encoding='utf-8')}}]},
				{'step_index': 2, 'type': 'PLANNER_RESPONSE', 'created_at': '2026-12-14T10:00:02Z', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': f'python -m pytest -x "{tf}"'}}]},
				{'step_index': 3, 'type': 'GENERIC', 'content': 'Command exited with code 1.\nFAILED\n'},
				{'step_index': 4, 'type': 'PLANNER_RESPONSE', 'created_at': '2026-12-14T10:00:03Z', 'tool_calls': [{'name': 'edit_file', 'args': {'Path': str(pf), 'Target': 'return 1', 'Replacement': 'return 2'}}]},
				{'step_index': 5, 'type': 'PLANNER_RESPONSE', 'created_at': '2026-12-14T10:00:05Z', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': f'python -m pytest -x "{t_dir}"'}}]},
				{'step_index': 6, 'type': 'GENERIC', 'content': 'Command exited with code 0.\n2 passed in 0.1s\n'},
			]
			rows_ok = [*base_rows, {'step_index': 7, 'type': 'PLANNER_RESPONSE', 'created_at': '2026-12-14T10:00:08Z', 'tool_calls': [{'name': 'edit_file', 'args': {'Path': str(pf), 'Target': 'def compute() -> int:', 'Replacement': '# note\ndef compute() -> int:'}}]}, {'step_index': 8, 'type': 'PLANNER_RESPONSE', 'created_at': '2026-12-14T10:00:09Z', 'content': 'Done.  \n', 'tool_calls': []}]
			rows_str = [*base_rows, {'step_index': 7, 'type': 'PLANNER_RESPONSE', 'created_at': '2026-12-14T10:00:08Z', 'tool_calls': [{'name': 'replace_file_content', 'args': {'TargetFile': str(pf), 'StartLine': 1, 'EndLine': 3, 'TargetContent': '# prompt title', 'ReplacementContent': '# changed prompt'}}]}, {'step_index': 8, 'type': 'PLANNER_RESPONSE', 'created_at': '2026-12-14T10:00:09Z', 'content': 'Done.  \n', 'tool_calls': []}]
			with patch.dict(os.environ, {'ANTIGRAVITY_CONVERSATION_ID': cid_ok, 'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns_dir)}, clear=False), patch.object(ExecutionReceiptRepository, 'is_suppressed', return_value=False), patch.object(PreToolRegistry, 'discover', return_value=[]):
				reg = PreToolRegistry()
				reg.run('edit_file', {'Path': str(pf), 'Target': 'def compute() -> int:', 'Replacement': '# note\ndef compute() -> int:'}, {'conversationId': cid_ok, 'cwd': str(wt)}, record_stall=False)
				live_ok = ExecutionReceiptRepository.query(turns_dir=turns_dir, kind='write_classification', conversation_id=cid_ok)
				self.assertTrue(live_ok and live_ok[-1]['non_executable'], live_ok)
				ExecutionReceiptRepository.record('write_classification', {'classification': 'production', 'diff_category': 'executable', 'non_executable': False, 'path': str(pf), 'ts': '2026-12-14T10:00:03.200000+00:00'}, target_path=pf, from_runner=True)
				ExecutionReceiptRepository.record('write_classification', {'classification': 'production', 'diff_category': 'comment_only', 'non_executable': True, 'path': str(pf), 'ts': '2026-12-14T10:00:08.200000+00:00'}, target_path=pf, from_runner=True)
				res_ok_pre, res_ok_ans, _ = _scan_both_paths(proj, backend, cid_ok, rows_ok, wt, turns_dir)
			with patch.dict(os.environ, {'ANTIGRAVITY_CONVERSATION_ID': cid_str, 'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns_dir)}, clear=False), patch.object(ExecutionReceiptRepository, 'is_suppressed', return_value=False), patch.object(PreToolRegistry, 'discover', return_value=[]):
				PreToolRegistry().run('replace_file_content', {'TargetFile': str(pf), 'StartLine': 1, 'EndLine': 3, 'TargetContent': '# prompt title', 'ReplacementContent': '# changed prompt'}, {'conversationId': cid_str, 'cwd': str(wt)}, record_stall=False)
				live_str = ExecutionReceiptRepository.query(turns_dir=turns_dir, kind='write_classification', conversation_id=cid_str)
				self.assertTrue(live_str and (not live_str[-1]['non_executable']), live_str)
				ExecutionReceiptRepository.record('write_classification', {'classification': 'production', 'diff_category': 'executable', 'non_executable': False, 'path': str(pf), 'ts': '2026-12-14T10:00:03.200000+00:00'}, target_path=pf, from_runner=True)
				ExecutionReceiptRepository.record('write_classification', {'classification': 'production', 'diff_category': 'executable', 'non_executable': False, 'path': str(pf), 'ts': '2026-12-14T10:00:08.200000+00:00'}, target_path=pf, from_runner=True)
				res_str_pre, res_str_ans, _ = _scan_both_paths(proj, backend, cid_str, rows_str, wt, turns_dir)
			self.assertTrue(res_ok_pre['verified'] and res_ok_ans['verified'], (res_ok_pre, res_ok_ans))
			self.assertFalse(res_str_pre['verified'] or res_str_ans['verified'], (res_str_pre, res_str_ans))
	# @used-by :mod:`unittest`
	def test_04_new_test_write_file_survives_retroactive_used_by_commit_in_same_turn(self) -> None:
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		with tempfile.TemporaryDirectory() as td:
			proj, backend, _, wts, turns_dir = _init_e2e_workspace(Path(td).resolve(), ('wt-retro',))
			wt = wts['wt-retro']
			tf, pf, t_dir = (wt / 'tests/test_new_feat.py', wt / 'scripts/mod.py', wt / 'tests')
			tf.write_text('def test_new_feat() -> None:\n\tassert True\n', encoding='utf-8')
			_git(wt, 'add', 'tests/test_new_feat.py')
			_git(wt, 'commit', '-q', '--no-verify', '-m', 'add test')
			tf.write_text('# @used-by :mod:`unittest`\ndef test_new_feat() -> None:\n\tassert True\n', encoding='utf-8')
			_git(wt, 'add', 'tests/test_new_feat.py')
			_git(wt, 'commit', '-q', '--no-verify', '-m', 'add xref')
			cid = '11111111-1111-4111-8111-111111111105'
			rows = [
				{'step_index': 0, 'type': 'USER_INPUT', 'created_at': '2026-12-14T10:00:00Z', 'content': 'Run task'},
				{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'created_at': '2026-12-14T10:00:01Z', 'tool_calls': [{'name': 'write_file', 'args': {'Path': str(tf), 'Content': 'def test_new_feat() -> None:\n\tassert True\n'}}]},
				{'step_index': 2, 'type': 'PLANNER_RESPONSE', 'created_at': '2026-12-14T10:00:02Z', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': f'python -m pytest -x "{tf}"'}}]},
				{'step_index': 3, 'type': 'GENERIC', 'content': 'Command exited with code 1.\nFAILED\n'},
				{'step_index': 4, 'type': 'PLANNER_RESPONSE', 'created_at': '2026-12-14T10:00:04Z', 'tool_calls': [{'name': 'edit_file', 'args': {'Path': str(pf), 'Target': 'return 1', 'Replacement': 'return 2'}}]},
				{'step_index': 5, 'type': 'PLANNER_RESPONSE', 'created_at': '2026-12-14T10:00:06Z', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': f'python -m pytest -x "{t_dir}"'}}]},
				{'step_index': 6, 'type': 'GENERIC', 'content': 'Command exited with code 0.\n2 passed in 0.1s\n'},
				{'step_index': 7, 'type': 'PLANNER_RESPONSE', 'created_at': '2026-12-14T10:00:08Z', 'content': 'Done.  \n', 'tool_calls': []},
			]
			env = {'ANTIGRAVITY_CONVERSATION_ID': cid, 'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns_dir)}
			with patch.dict(os.environ, env, clear=False), patch.object(ExecutionReceiptRepository, 'is_suppressed', return_value=False):
				res_pre, res_ans, _ = _scan_both_paths(proj, backend, cid, rows, wt, turns_dir)
			self.assertTrue(res_pre['verified'], res_pre)
			self.assertTrue(res_ans['verified'], res_ans)
	# @used-by :mod:`unittest`
	def test_05_unmerged_worktree_cleanup_retires_scope_and_replacement_worktree_lands_cleanly(self) -> None:
		from Df.Harness.Git.WorktreeCleaner import WorktreeCleaner
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		from Df.Harness.Receipt.ReceiptEventAdapter import ReceiptEventAdapter
		with tempfile.TemporaryDirectory() as td:
			proj, backend, main_repo, wts, turns_dir = _init_e2e_workspace(Path(td).resolve(), ('wt-abandoned', 'wt-clean', 'wt-merged'))
			wt_ab, wt_ok, wt_m = (wts['wt-abandoned'], wts['wt-clean'], wts['wt-merged'])
			tf_ok, pf_ok, t_dir = (wt_ok / 'tests/test_clean.py', wt_ok / 'scripts/mod.py', wt_ok / 'tests')
			tf_ok.write_text('def test_clean() -> None:\n\tassert True\n', encoding='utf-8')
			cid = '11111111-1111-4111-8111-111111111106'
			env = {'ANTIGRAVITY_CONVERSATION_ID': cid, 'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns_dir)}
			with patch.dict(os.environ, env, clear=False), patch.object(ExecutionReceiptRepository, 'is_suppressed', return_value=False):
				c_unm = WorktreeCleaner(main_repo, wt_ab, force=True).cleanup()
				c_mrg = WorktreeCleaner(main_repo, wt_m, force=True, merged=True).cleanup()
				self.assertTrue(c_unm['valid'] and c_mrg['valid'], (c_unm, c_mrg))
				c_recs = [r for r in ReceiptEventAdapter.load_tdd_receipts(turns_dir=turns_dir, conversation_id=cid) if 'worktree_cleanup' == r.get('kind')]
				self.assertEqual(1, len(c_recs), c_recs)
				t0 = str(c_recs[0]['ts'])[:19] + 'Z'
				rows = [
					{'step_index': 0, 'type': 'USER_INPUT', 'created_at': '2026-12-14T00:00:00Z', 'content': 'Run task'},
					{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'created_at': '2026-12-14T00:00:01Z', 'tool_calls': [{'name': 'edit_file', 'args': {'Path': str(wt_ab / 'scripts/mod.py'), 'Target': 'return 1', 'Replacement': 'return 9'}}]},
					{'step_index': 2, 'type': 'PLANNER_RESPONSE', 'created_at': t0, 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': f'python scripts/harness.py worktree-cleanup "{wt_ab}" --force'}}]},
					{'step_index': 3, 'type': 'GENERIC', 'content': 'Command exited with code 0.\n{"valid": true}\n'},
					{'step_index': 4, 'type': 'PLANNER_RESPONSE', 'created_at': '2099-01-01T00:00:01Z', 'tool_calls': [{'name': 'write_file', 'args': {'Path': str(tf_ok), 'Content': tf_ok.read_text(encoding='utf-8')}}]},
					{'step_index': 5, 'type': 'PLANNER_RESPONSE', 'created_at': '2099-01-01T00:00:02Z', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': f'python -m pytest -x "{tf_ok}"'}}]},
					{'step_index': 6, 'type': 'GENERIC', 'content': 'Command exited with code 1.\nFAILED\n'},
					{'step_index': 7, 'type': 'PLANNER_RESPONSE', 'created_at': '2099-01-01T00:00:03Z', 'tool_calls': [{'name': 'edit_file', 'args': {'Path': str(pf_ok), 'Target': 'return 1', 'Replacement': 'return 2'}}]},
					{'step_index': 8, 'type': 'PLANNER_RESPONSE', 'created_at': '2099-01-01T00:00:04Z', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': f'python -m pytest -x "{t_dir}"'}}]},
					{'step_index': 9, 'type': 'GENERIC', 'content': 'Command exited with code 0.\n2 passed in 0.1s\n'},
					{'step_index': 10, 'type': 'PLANNER_RESPONSE', 'created_at': '2099-01-01T00:00:05Z', 'content': 'Done.  \n', 'tool_calls': []},
				]
				res_pre, res_ans, _ = _scan_both_paths(proj, backend, cid, rows, wt_ok, turns_dir)
			self.assertTrue(res_pre['verified'], res_pre)
			self.assertTrue(res_ans['verified'], res_ans)
			retired = [st for sk, st in res_ans['scopes'].items() if 'wt-abandoned' in sk.lower()]
			self.assertTrue(retired and 'RETIRED' == retired[0]['state'], res_ans['scopes'])
if '__main__' == __name__:
	unittest.main()