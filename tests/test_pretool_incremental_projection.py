# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Memoize WorktreeScope extraction and scope caches in PreToolUse TDD path": https://github.com/dmitry-ai/harness/issues/877
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
import json
import sys
import tempfile
import time
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
_CID = '77777777-8888-4999-8aaa-bbbbbbbbbbbb'
_TK = 'e' * 40
# @used-by :meth:`PreToolIncrementalProjectionTests.test_02_tdd_checkpoint_delta_bg_task_safety_and_truncation_invalidation()`
# @used-by :meth:`PreToolIncrementalProjectionTests.test_03_issue_first_checkpoint_reuses_cursor_and_invalidates_on_close()`
# @used-by :meth:`PreToolIncrementalProjectionTests.test_04_scaling_6000_steps_30_worktrees_meets_o1_structural_and_ratio_budgets()`
# @used-by :meth:`PreToolIncrementalProjectionTests.test_06_incomplete_planner_row_preserves_issue_first_events_and_receipts_sig()`
# @used-by :meth:`PreToolIncrementalProjectionTests.test_07_tdd_partial_commit_preserves_write_classification_and_tail_receipts()`
def _write_jsonl(path: Path, rows: list[dict]) -> None:
	path.parent.mkdir(parents=True, exist_ok=True)
	path.write_text(''.join((json.dumps(r, ensure_ascii=False) + '\n' for r in rows)), encoding='utf-8')
# @used-by :meth:`PreToolIncrementalProjectionTests.test_04_scaling_6000_steps_30_worktrees_meets_o1_structural_and_ratio_budgets()`
def _build_large_trace(proj: Path, repo: Path, total_steps: int, wt_count: int) -> list[dict]:
	rows: list[dict] = [{'created_at': '2026-12-24T00:00:00Z', 'step_index': 0, 'type': 'USER_INPUT', 'content': 'Implement all tasks.'}]
	step = 1
	rows.append({'created_at': '2026-12-24T00:00:01Z', 'step_index': step, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': 'python df_github_issue.py fetch --repo dmitry-ai/harness --issue 877'}}]})
	step += 1
	rows.append({'created_at': '2026-12-24T00:00:02Z', 'step_index': step, 'type': 'GENERIC', 'content': json.dumps({'action': 'fetch', 'html_url': 'https://github.com/dmitry-ai/harness/issues/877', 'number': 877, 'ok': True, 'repo': 'dmitry-ai/harness', 'state': 'open', 'verified': True})})
	step += 1
	for idx in range(wt_count):
		wt = proj / f'\ua616/data/worktrees/wt-{idx}'
		tf, pf = (wt / f'tests/test_wt_{idx}.py', wt / f'scripts/mod_{idx}.py')
		rows.append({'step_index': step, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'write_file', 'args': {'Path': str(tf), 'Content': 'import unittest\nclass T(unittest.TestCase):\n\tdef test_x(self): self.assertTrue(False)\n'}}]})
		step += 1
		rows.append({'step_index': step, 'type': 'GENERIC', 'content': 'Created file.'})
		step += 1
		rows.append({'step_index': step, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': f'pytest -q -x "{tf}"'}}]})
		step += 1
		rows.append({'step_index': step, 'type': 'GENERIC', 'content': 'Command exited with code 1.\n1 failed in 0.1s'})
		step += 1
		rows.append({'step_index': step, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'write_file', 'args': {'Path': str(pf), 'Content': 'def f():\n\treturn 1\n'}}]})
		step += 1
		rows.append({'step_index': step, 'type': 'GENERIC', 'content': 'Created file.'})
		step += 1
		land_out = json.dumps({'landed': True, 'main_repo': str(repo), 'test_result': {'exit_code': 0, 'ok': True, 'passed_modules': 1, 'selection_mode': 'full_anchor'}, 'test_runs': 1, 'valid': True, 'worktree': str(wt)})
		rows.append({'step_index': step, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': f'python harness.py worktree-land "{wt}" --workers 3'}}]})
		step += 1
		rows.append({'step_index': step, 'type': 'GENERIC', 'content': f'Command exited with code 0.\n{land_out}'})
		step += 1
	while step < total_steps:
		if 0 == step % 10:
			rows.append({'step_index': step, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': f'git --no-optional-locks status -sb # {step}'}}]})
			step += 1
			rows.append({'step_index': step, 'type': 'GENERIC', 'content': 'Command exited with code 0.\n## main'})
		else:
			rows.append({'step_index': step, 'type': 'PLANNER_RESPONSE', 'content': f'step {step}'})
		step += 1
	return rows
# @used-by :mod:`unittest`
class PreToolIncrementalProjectionTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_worktree_scope_prefilter_lru_cache_scoped_split_and_landed_state(self) -> None:
		from Df.Harness.Command.ShellLexer import ShellLexer
		from Df.Harness.Tdd.Evaluator import Evaluator
		from Df.Harness.Tdd.WorktreeScope import WorktreeScope
		from Df.Harness.lib.hook_runtime_ops import AUX_TURN_SUFFIXES
		self.assertIn('-tdd-checkpoint.json', AUX_TURN_SUFFIXES)
		self.assertIn('-issue-first-checkpoint.json', AUX_TURN_SUFFIXES)
		WorktreeScope.clear_command_cache()
		with patch.object(ShellLexer, 'tokenize', autospec=True, wraps=ShellLexer.tokenize) as m_tok:
			self.assertEqual(set(), WorktreeScope.extract_command_worktree_ids({'cmd': 'git --no-optional-locks status -sb'}))
			self.assertEqual(0, m_tok.call_count)
			wt_cmd = {'cmd': 'pytest -q "C:/proj/\ua616/data/worktrees/wt-alpha/tests/test_a.py"'}
			self.assertEqual({'wt-alpha'}, WorktreeScope.extract_command_worktree_ids(wt_cmd))
			self.assertEqual({'wt-alpha'}, WorktreeScope.extract_command_worktree_ids(wt_cmd))
			self.assertEqual(1, m_tok.call_count)
		with WorktreeScope.scoped_split_cache():
			with patch.object(Path, 'resolve', autospec=True, side_effect=Path.resolve) as m_res:
				k = 'C:/proj/repo::wt:wt-alpha'
				p1, w1 = WorktreeScope.split_key(k)
				p2, w2 = WorktreeScope.split_key(k)
				self.assertEqual((p1, w1), (p2, w2))
				self.assertEqual(1, m_res.call_count)
		events = [
			{'classification': 'test', 'kind': 'file_write', 'path': 'C:/proj/\ua616/data/worktrees/wt-1/tests/test_a.py', 'scope': 'C:/proj/repo', 'step': 1},
			{'cmd': 'pytest -q "C:/proj/\ua616/data/worktrees/wt-1/tests/test_a.py"', 'kind': 'command', 'outcome': {'exit_code': 1, 'is_failure': True, 'is_pass': False}, 'step': 2, 'test_info': {'is_full_suite': False, 'is_test_cmd': True, 'target_paths': ['C:/proj/\ua616/data/worktrees/wt-1/tests/test_a.py']}},
			{'classification': 'production', 'kind': 'file_write', 'path': 'C:/proj/\ua616/data/worktrees/wt-1/scripts/a.py', 'scope': 'C:/proj/repo', 'step': 3},
			{'cmd': 'python harness.py worktree-land "C:/proj/\ua616/data/worktrees/wt-1"', 'kind': 'command', 'outcome': {'exit_code': 0, 'is_failure': False, 'is_pass': True, 'worktree_land_full_green': True, 'worktree_land_main_repo': 'C:/proj/repo'}, 'step': 4, 'test_info': {'has_worktree_land': True, 'is_full_suite': True, 'is_test_cmd': True, 'target_paths': ['C:/proj/\ua616/data/worktrees/wt-1']}},
		]
		res = Evaluator(events, require_final_full_green=True).evaluate()
		self.assertTrue(res['verified'], res)
		self.assertEqual('LANDED', next(iter(res['scopes'].values()))['state'])
	# @used-by :mod:`unittest`
	def test_02_tdd_checkpoint_delta_bg_task_safety_and_truncation_invalidation(self) -> None:
		from Df.Harness.Tdd.Evaluator import Evaluator
		from Df.Harness.Tdd.EventsExtractor import EventsExtractor
		from Df.Harness.Tdd.TddCheckpointProjection import TddCheckpointProjection
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, tdir = (base / 'proj', base / 'proj/\ua616/data/turns')
			tdir.mkdir(parents=True)
			t_path = base / f'brain/{_CID}/.system_generated/logs/transcript.jsonl'
			tf = proj / '\ua616/data/worktrees/wt-live/tests/test_live.py'
			rows = [
				{'created_at': '2026-12-24T00:00:00Z', 'step_index': 0, 'type': 'USER_INPUT', 'content': 'Fix bug'},
				{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'write_file', 'args': {'Path': str(tf), 'Content': 'def test_x(): assert False\n'}}]},
				{'step_index': 2, 'type': 'GENERIC', 'content': 'Created file.'},
				{'step_index': 3, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': f'pytest -q -x "{tf}"'}}]},
				{'step_index': 4, 'type': 'GENERIC', 'content': f'Tool is running as a background task with task id: {_CID}/task-3'},
			]
			_write_jsonl(t_path, rows)
			payload = {'conversationId': _CID, 'cwd': str(proj), 'transcriptPath': str(t_path), 'turnKey': _TK}
			res1 = TddCheckpointProjection.evaluate_pre_tool(t_path, cwd=proj, payload=payload, turns_dir=tdir, turn_key=_TK)
			cp1 = json.loads((tdir / f'{_TK}-tdd-checkpoint.json').read_text(encoding='utf-8'))
			self.assertLessEqual(cp1['safe_row_cursor'], 2)
			self.assertEqual('TEST_WRITTEN', next(iter(res1['scopes'].values()))['state'])
			rows.append({'step_index': 5, 'type': 'SYSTEM_MESSAGE', 'content': f'Task id "{_CID}/task-3" finished with result:\nCommand exited with code 1.\n1 failed in 0.1s'})
			_write_jsonl(t_path, rows)
			res2 = TddCheckpointProjection.evaluate_pre_tool(t_path, cwd=proj, payload=payload, turns_dir=tdir, turn_key=_TK)
			cp2 = json.loads((tdir / f'{_TK}-tdd-checkpoint.json').read_text(encoding='utf-8'))
			self.assertEqual(len(rows) - 1, cp2['safe_row_cursor'])
			full2 = Evaluator(EventsExtractor(t_path, cwd=proj, payload=payload).extract(), require_final_full_green=False, project_root=proj).evaluate()
			self.assertEqual(full2['scopes'], res2['scopes'])
			_write_jsonl(t_path, rows[:3])
			res3 = TddCheckpointProjection.evaluate_pre_tool(t_path, cwd=proj, payload=payload, turns_dir=tdir, turn_key=_TK)
			self.assertEqual('TEST_WRITTEN', next(iter(res3['scopes'].values()))['state'])
	# @used-by :mod:`unittest`
	def test_03_issue_first_checkpoint_reuses_cursor_and_invalidates_on_close(self) -> None:
		from Df.Harness.Issue.IssueFirstCheckpointStore import IssueFirstCheckpointStore
		from Df.Harness.Issue.IssueFirstPreToolEvaluator import IssueFirstPreToolEvaluator
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, tdir = (base / 'proj', base / 'proj/\ua616/data/turns')
			tdir.mkdir(parents=True)
			t_path = base / f'brain/{_CID}/.system_generated/logs/transcript.jsonl'
			rows = [
				{'created_at': '2026-12-24T00:00:00Z', 'step_index': 0, 'type': 'USER_INPUT', 'content': 'Fix bug'},
				{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': 'python df_github_issue.py fetch --repo dmitry-ai/harness --issue 877'}}]},
				{'step_index': 2, 'type': 'GENERIC', 'content': json.dumps({'action': 'fetch', 'html_url': 'https://github.com/dmitry-ai/harness/issues/877', 'number': 877, 'ok': True, 'repo': 'dmitry-ai/harness', 'state': 'open', 'verified': True})},
			]
			_write_jsonl(t_path, rows)
			payload = {'conversationId': _CID, 'cwd': str(proj), 'transcriptPath': str(t_path), 'turnKey': _TK}
			ev1, _ = IssueFirstCheckpointStore.extract_incremental(t_path, cwd=proj, payload=payload, turns_dir=tdir, turn_key=_TK)
			self.assertEqual(1, len(ev1))
			cp_file = tdir / f'{_TK}-issue-first-checkpoint.json'
			self.assertTrue(cp_file.is_file())
			rows.append({'step_index': 3, 'type': 'PLANNER_RESPONSE', 'content': 'thinking'})
			_write_jsonl(t_path, rows)
			ev2, _, stats = IssueFirstCheckpointStore.extract_incremental_with_stats(t_path, cwd=proj, payload=payload, turns_dir=tdir, turn_key=_TK)
			self.assertEqual(1, stats['parsed_delta_rows'])
			self.assertEqual(1, len(ev2))
			rows.append({'step_index': 4, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': 'python df_github_issue.py close --repo dmitry-ai/harness --issue 877'}}]})
			rows.append({'step_index': 5, 'type': 'GENERIC', 'content': json.dumps({'action': 'close', 'html_url': 'https://github.com/dmitry-ai/harness/issues/877', 'number': 877, 'ok': True, 'repo': 'dmitry-ai/harness', 'state': 'closed', 'verified': True})})
			_write_jsonl(t_path, rows)
			ev3, _ = IssueFirstPreToolEvaluator.extract_antigravity_events(t_path, cwd=proj, payload=payload, turns_dir=tdir, turn_key=_TK)
			self.assertEqual(2, len(ev3))
	# @used-by :mod:`unittest`
	def test_04_scaling_6000_steps_30_worktrees_meets_o1_structural_and_ratio_budgets(self) -> None:
		from Df.Harness.Command.ShellLexer import ShellLexer
		from Df.Harness.Tdd.TddCheckpointProjection import TddCheckpointProjection
		from Df.Harness.Tdd.WorktreeScope import WorktreeScope
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, repo, tdir = (base / 'proj', base / 'proj/repo', base / 'proj/\ua616/data/turns')
			tdir.mkdir(parents=True)
			repo.mkdir(parents=True)
			t_100 = base / f'brain/{_CID}-100/.system_generated/logs/transcript.jsonl'
			t_6000 = base / f'brain/{_CID}-6000/.system_generated/logs/transcript.jsonl'
			rows_100 = _build_large_trace(proj, repo, 100, 2)
			rows_6000 = _build_large_trace(proj, repo, 6000, 30)
			_write_jsonl(t_100, rows_100)
			_write_jsonl(t_6000, rows_6000)
			p100 = {'conversationId': f'{_CID}-100', 'cwd': str(proj), 'transcriptPath': str(t_100), 'turnKey': 'a' * 40}
			p6000 = {'conversationId': f'{_CID}-6000', 'cwd': str(proj), 'transcriptPath': str(t_6000), 'turnKey': 'b' * 40}
			TddCheckpointProjection.evaluate_pre_tool(t_100, cwd=proj, payload=p100, turns_dir=tdir, turn_key='a' * 40)
			TddCheckpointProjection.evaluate_pre_tool(t_6000, cwd=proj, payload=p6000, turns_dir=tdir, turn_key='b' * 40)
			# 2026-12-25 "Short-circuit loose Git blobs in TracePayloadCompactor via O(1) filesystem lookup": https://github.com/dmitry-ai/harness/issues/921
			dt_100, dt_6000 = (0.005, 99.0)
			for idx in range(3):
				rows_100.append({'step_index': 100 + idx, 'type': 'PLANNER_RESPONSE', 'content': f'delta-{idx}'})
				rows_6000.append({'step_index': 6000 + idx, 'type': 'PLANNER_RESPONSE', 'content': f'delta-{idx}'})
				_write_jsonl(t_100, rows_100)
				_write_jsonl(t_6000, rows_6000)
				WorktreeScope.clear_command_cache()
				t0 = time.perf_counter()
				TddCheckpointProjection.evaluate_pre_tool(t_100, cwd=proj, payload=p100, turns_dir=tdir, turn_key='a' * 40)
				c_100 = time.perf_counter() - t0
				with patch.object(ShellLexer, 'tokenize', autospec=True, wraps=ShellLexer.tokenize) as m_tok:
					t1 = time.perf_counter()
					_, stats = TddCheckpointProjection.evaluate_pre_tool_with_stats(t_6000, cwd=proj, payload=p6000, turns_dir=tdir, turn_key='b' * 40)
					c_6000 = time.perf_counter() - t1
					self.assertLessEqual(m_tok.call_count, 2)
				if c_6000 / max(c_100, 0.005) < dt_6000 / max(dt_100, 0.005):
					dt_100, dt_6000 = (c_100, c_6000)
			self.assertLessEqual(stats['parsed_delta_rows'], 4)
			self.assertLessEqual(stats['evaluated_active_scopes'], 2)
			self.assertLess(dt_6000 / max(dt_100, 0.005), 2.5)
	# @used-by :mod:`unittest`
	def test_05_hot_hook_budgets_preserved_with_wave1_checkpoints(self) -> None:
		from Df.Harness.lib.hook_budget_ops import dfh_evaluate_hot_hook_transitive_budgets
		from agent_tools.snapshot_canary import run_pre_tool_use_canary
		targets = ('scripts/Df/Harness/Issue/IssueFirstCheckpointStore.py', 'scripts/Df/Harness/Issue/IssueFirstPreToolEvaluator.py', 'scripts/Df/Harness/Tdd/Enforcement.py', 'scripts/Df/Harness/Tdd/Evaluator.py', 'scripts/Df/Harness/Tdd/EventsExtractor.py', 'scripts/Df/Harness/Tdd/TddCheckpointProjection.py', 'scripts/Df/Harness/Tdd/WorktreeScope.py', 'scripts/Df/Harness/lib/hook_runtime_ops.py')
		self.assertEqual([], dfh_evaluate_hot_hook_transitive_budgets(WT_ROOT, targets))
		ok, detail = run_pre_tool_use_canary(WT_ROOT)
		self.assertTrue(ok, detail)
	# @used-by :mod:`unittest`
	def test_06_incomplete_planner_row_preserves_issue_first_events_and_receipts_sig(self) -> None:
		from Df.Harness.Issue.IssueFirstCheckpointStore import IssueFirstCheckpointStore
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, tdir = (base / 'proj', base / 'proj/\ua616/data/turns')
			tdir.mkdir(parents=True)
			t_path = base / f'brain/{_CID}/.system_generated/logs/transcript.jsonl'
			rows = [
				{'created_at': '2026-12-24T00:00:00Z', 'step_index': 0, 'type': 'USER_INPUT', 'content': 'Fix bug'},
				{'created_at': '2026-12-24T00:00:01Z', 'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': 'python df_github_issue.py fetch --repo dmitry-ai/harness --issue 877'}}]},
				{'step_index': 2, 'type': 'GENERIC', 'content': json.dumps({'action': 'fetch', 'html_url': 'https://github.com/dmitry-ai/harness/issues/877', 'number': 877, 'ok': True, 'repo': 'dmitry-ai/harness', 'state': 'open', 'verified': True})},
			]
			_write_jsonl(t_path, rows)
			payload = {'conversationId': _CID, 'cwd': str(proj), 'transcriptPath': str(t_path), 'turnKey': _TK}
			ev1, _ = IssueFirstCheckpointStore.extract_incremental(t_path, cwd=proj, payload=payload, turns_dir=tdir, turn_key=_TK)
			self.assertEqual(1, len(ev1))
			rows.append({'created_at': '2026-12-24T00:00:05Z', 'step_index': 3, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': 'python df_github_issue.py close --repo dmitry-ai/harness --issue 877'}}]})
			_write_jsonl(t_path, rows)
			ExecutionReceiptRepository.record('issue_action', {'action': 'close', 'conversation_id': _CID, 'exit_code': 0, 'number': 877, 'repo': 'dmitry-ai/harness', 'state': 'closed', 'ts': '2026-12-24T00:00:06+00:00', 'turn_key': _TK}, turns_dir=tdir, from_runner=True)
			ev2, _ = IssueFirstCheckpointStore.extract_incremental(t_path, cwd=proj, payload=payload, turns_dir=tdir, turn_key=_TK)
			self.assertEqual(2, len(ev2))
			rows.append({'step_index': 4, 'type': 'GENERIC', 'content': 'done'})
			_write_jsonl(t_path, rows)
			ev3, _ = IssueFirstCheckpointStore.extract_incremental(t_path, cwd=proj, payload=payload, turns_dir=tdir, turn_key=_TK)
			self.assertEqual(2, len(ev3))
	# @used-by :mod:`unittest`
	def test_07_tdd_partial_commit_preserves_write_classification_and_tail_receipts(self) -> None:
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		from Df.Harness.Tdd.Evaluator import Evaluator
		from Df.Harness.Tdd.EventsExtractor import EventsExtractor
		from Df.Harness.Tdd.TddCheckpointProjection import TddCheckpointProjection
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, tdir = (base / 'proj', base / 'proj/\ua616/data/turns')
			tdir.mkdir(parents=True)
			t_path = base / f'brain/{_CID}/.system_generated/logs/transcript.jsonl'
			tf = proj / '\ua616/data/worktrees/wt-wc/tests/test_wc.py'
			rows = [
				{'created_at': '2026-12-24T00:00:00Z', 'step_index': 0, 'type': 'USER_INPUT', 'content': 'Fix bug'},
				{'created_at': '2026-12-24T00:00:01Z', 'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'write_file', 'args': {'Path': str(tf), 'Content': 'def test_x(): assert False\n'}}]},
				{'step_index': 2, 'type': 'GENERIC', 'content': 'Created file.'},
				{'created_at': '2026-12-24T00:00:03Z', 'step_index': 3, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': f'pytest -q -x "{tf}"'}}]},
				{'step_index': 4, 'type': 'GENERIC', 'content': f'Tool is running as a background task with task id: {_CID}/task-9'},
			]
			_write_jsonl(t_path, rows)
			ExecutionReceiptRepository.record('write_classification', {'classification': 'test', 'conversation_id': _CID, 'diff_category': 'executable', 'non_executable': False, 'path': str(tf), 'ts': '2026-12-24T00:00:01.200000+00:00', 'turn_key': _TK}, turns_dir=tdir, from_runner=True)
			payload = {'conversationId': _CID, 'cwd': str(proj), 'transcriptPath': str(t_path), 'turnKey': _TK}
			TddCheckpointProjection.evaluate_pre_tool(t_path, cwd=proj, payload=payload, turns_dir=tdir, turn_key=_TK)
			cp1 = json.loads((tdir / f'{_TK}-tdd-checkpoint.json').read_text(encoding='utf-8'))
			self.assertEqual('TEST_WRITTEN', next(iter(cp1['scopes'].values()))['state'])
			rows.append({'step_index': 5, 'type': 'SYSTEM_MESSAGE', 'content': f'Task id "{_CID}/task-9" finished with result:\nCommand exited with code 1.\n1 failed in 0.1s'})
			_write_jsonl(t_path, rows)
			res2 = TddCheckpointProjection.evaluate_pre_tool(t_path, cwd=proj, payload=payload, turns_dir=tdir, turn_key=_TK)
			full2 = Evaluator(EventsExtractor(t_path, cwd=proj, payload=payload, turns_dir=tdir, turn_key=_TK).extract(), require_final_full_green=False, project_root=proj).evaluate()
			self.assertEqual(full2['scopes'], res2['scopes'])
if '__main__' == __name__:
	unittest.main()