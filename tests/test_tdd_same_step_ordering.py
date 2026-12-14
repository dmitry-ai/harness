# 2026-12-13 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-13 "Set sub_step call ordinal on Antigravity TDD events in EventsExtractor": https://github.com/dmitry-ai/harness/issues/708
from __future__ import annotations
from pathlib import Path
import json
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
class TddSameStepOrderingTests(unittest.TestCase):
	# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
	# @used-by :mod:`unittest`
	def test_01_same_step_parallel_test_edit_and_run_command_rejected_while_next_step_verifies_red(self) -> None:
		from Df.Harness.Tdd.Evaluator import Evaluator
		from Df.Harness.Tdd.EventsExtractor import EventsExtractor
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			repo = base / 'repo'
			(repo / '.git').mkdir(parents=True)
			test_f = repo / 'tests/test_demo.py'
			prod_f = repo / 'scripts/demo.py'
			test_f.parent.mkdir(parents=True)
			prod_f.parent.mkdir(parents=True)
			test_f.write_text('pass\n', encoding='utf-8')
			prod_f.write_text('pass\n', encoding='utf-8')
			tx_race = base / 'transcript_race.jsonl'
			rows_race = [
				{'step_index': 0, 'type': 'USER_INPUT', 'content': 'fix bug'},
				{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'edit_file', 'args': {'Path': str(test_f)}}, {'name': 'run_command', 'args': {'CommandLine': f'python -m unittest -f {test_f}'}}]},
				{'step_index': 2, 'type': 'GENERIC', 'content': f'Made 1 replacement in {test_f}.'},
				{'step_index': 3, 'type': 'GENERIC', 'content': 'Command exited with code 1.\nCommand output:\nFAIL: test_demo\nFAILED (failures=1)'},
				{'step_index': 4, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'edit_file', 'args': {'Path': str(prod_f)}}]},
				{'step_index': 5, 'type': 'GENERIC', 'content': f'Made 1 replacement in {prod_f}.'},
			]
			tx_race.write_text('\n'.join((json.dumps(r) for r in rows_race)) + '\n', encoding='utf-8')
			res_race = Evaluator(EventsExtractor(tx_race, cwd=repo).extract(), require_final_full_green=False, project_root=repo).evaluate()
			self.assertFalse(res_race['verified'], 'Parallel same-step test edit and run_command must be rejected')
			tx_seq = base / 'transcript_seq.jsonl'
			rows_seq = [
				{'step_index': 0, 'type': 'USER_INPUT', 'content': 'fix bug'},
				{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'edit_file', 'args': {'Path': str(test_f)}}]},
				{'step_index': 2, 'type': 'GENERIC', 'content': f'Made 1 replacement in {test_f}.'},
				{'step_index': 3, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': f'python -m unittest -f {test_f}'}}]},
				{'step_index': 4, 'type': 'GENERIC', 'content': 'Command exited with code 1.\nCommand output:\nFAIL: test_demo\nFAILED (failures=1)'},
				{'step_index': 5, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'edit_file', 'args': {'Path': str(prod_f)}}]},
				{'step_index': 6, 'type': 'GENERIC', 'content': f'Made 1 replacement in {prod_f}.'},
			]
			tx_seq.write_text('\n'.join((json.dumps(r) for r in rows_seq)) + '\n', encoding='utf-8')
			res_seq = Evaluator(EventsExtractor(tx_seq, cwd=repo).extract(), require_final_full_green=False, project_root=repo).evaluate()
			self.assertTrue(res_seq['verified'], res_seq['violations'])
	# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
	# @used-by :mod:`unittest`
	def test_02_turn_scanner_child_trace_and_subagent_same_step_race_rejection_parity(self) -> None:
		from Df.Harness.Platform.Antigravity.TurnScanner import TurnScanner
		from Df.Harness.Tdd.Evaluator import Evaluator
		from Df.Harness.lib.completion_child_trace import _process_tool_calls_row
		from Df.Harness.lib.trace_effects import dfh_init_turn_accumulator
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve() / 'repo'
			(repo / '.git').mkdir(parents=True)
			test_f, prod_f = (repo / 'tests/test_demo.py', repo / 'scripts/demo.py')
			test_f.parent.mkdir(parents=True)
			prod_f.parent.mkdir(parents=True)
			test_f.write_text('pass\n', encoding='utf-8')
			prod_f.write_text('pass\n', encoding='utf-8')
			calls = [{'name': 'edit_file', 'args': {'Path': str(test_f)}}, {'name': 'run_command', 'args': {'CommandLine': f'python -m unittest -f {test_f}'}}]
			outs = [f'Made 1 replacement in {test_f}.', 'Command exited with code 1.\nFAIL: test_demo\nFAILED (failures=1)']
			rows = [{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': calls}, {'step_index': 2, 'type': 'GENERIC', 'content': outs[0]}, {'step_index': 3, 'type': 'GENERIC', 'content': outs[1]}]
			seg_c = dfh_init_turn_accumulator(extra={'issue_actions': [], 'tool_records': [], 'tool_steps': []})
			_process_tool_calls_row(repo, rows, 0, 1, calls, seg_c, {})
			_process_tool_calls_row(repo, [], 0, 4, [{'name': 'edit_file', 'args': {'Path': str(prod_f)}}], seg_c, {})
			self.assertFalse(Evaluator(seg_c['tdd_events'], require_final_full_green=False, project_root=repo).evaluate()['verified'])
			sc = object.__new__(TurnScanner)
			sc._TurnScanner__root_p, sc._TurnScanner__ops = (repo, {})
			seg_p = dfh_init_turn_accumulator(extra={'bg_tasks': [], 'bg_tdd_index': {}, 'issue_actions': [], 'tool_records': [], 'tool_steps': []})
			sc._TurnScanner__record_tool_calls(1, calls, outs, seg_p)
			sc._TurnScanner__record_tool_calls(4, [{'name': 'edit_file', 'args': {'Path': str(prod_f)}}], [f'Made 1 replacement in {prod_f}.'], seg_p)
			self.assertFalse(Evaluator(seg_p['tdd_events'], require_final_full_green=False, project_root=repo).evaluate()['verified'])
			seg_s = dfh_init_turn_accumulator(extra={'issue_actions': []})
			sc._TurnScanner__record_subagent_tool_calls('sub-1', rows, 0, calls, 10, seg_s, {})
			self.assertEqual([0, 0], [e['sub_step'] for e in seg_s['tdd_events']])
	# @used-by :mod:`unittest`
	def test_03_evaluator_keeps_primary_sub_seq_zero_distinct_from_subagent_one(self) -> None:
		from Df.Harness.Tdd.Evaluator import Evaluator
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve() / 'repo'
			(repo / '.git').mkdir(parents=True)
			test_f, prod_f = (repo / 'tests/test_a.py', repo / 'scripts/a.py')
			test_f.parent.mkdir(parents=True)
			prod_f.parent.mkdir(parents=True)
			test_f.write_text('pass\n', encoding='utf-8')
			prod_f.write_text('pass\n', encoding='utf-8')
			evs = [
				{'kind': 'file_write', 'step': 1, 'sub_step': 0, 'classification': 'test', 'path': str(test_f), 'scope': str(repo)},
				{'kind': 'command', 'step': 1, 'sub_step': 1, 'cmd': 'python -m unittest -f test_a', 'cwd': str(repo), 'is_git_commit': False, 'commit_scope': None, 'test_info': {'is_test_cmd': True, 'is_full_suite': False, 'target_paths': [str(test_f)]}, 'outcome': {'is_failure': True, 'is_pass': False, 'has_fail_log': True}},
				{'kind': 'file_write', 'step': 1, 'sub_step': 0, 'subagent_id': 'sub-1', 'classification': 'production', 'path': str(prod_f), 'scope': str(repo)},
			]
			res = Evaluator(evs, require_final_full_green=False, project_root=repo).evaluate()
			self.assertTrue(res['verified'], res['violations'])
	# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
	# @used-by :mod:`unittest`
	def test_04_subagent_distinct_rows_and_merged_receipt_ordering(self) -> None:
		from Df.Harness.Platform.Antigravity.TurnScanner import TurnScanner
		from Df.Harness.Tdd.Evaluator import Evaluator
		from Df.Harness.lib.trace_effects import dfh_init_turn_accumulator
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve() / 'repo'
			(repo / '.git').mkdir(parents=True)
			test_f, prod_f = (repo / 'tests/test_sub.py', repo / 'scripts/sub.py')
			test_f.parent.mkdir(parents=True)
			prod_f.parent.mkdir(parents=True)
			test_f.write_text('pass\n', encoding='utf-8')
			prod_f.write_text('pass\n', encoding='utf-8')
			c_rows = [
				{'step_index': 0, 'type': 'USER_INPUT', 'content': 'do task'},
				{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'edit_file', 'args': {'Path': str(test_f)}}]},
				{'step_index': 2, 'type': 'GENERIC', 'content': f'Made 1 replacement in {test_f}.'},
				{'step_index': 3, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': f'python -m unittest -f {test_f}'}}]},
				{'step_index': 4, 'type': 'GENERIC', 'content': 'Command exited with code 1.\nFAIL: test_sub\nFAILED (failures=1)'},
				{'step_index': 5, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'edit_file', 'args': {'Path': str(prod_f)}}]},
				{'step_index': 6, 'type': 'GENERIC', 'content': f'Made 1 replacement in {prod_f}.'},
			]
			sc = object.__new__(TurnScanner)
			sc._TurnScanner__root_p, sc._TurnScanner__ops = (repo, {})
			seg = dfh_init_turn_accumulator(extra={'issue_actions': []})
			sc._TurnScanner__record_subagent_calls('sub-1', c_rows, 10, seg)
			self.assertEqual([0, 1, 2], [e['sub_step'] for e in seg['tdd_events']])
			receipt = {'kind': 'command', 'step': 10, 'sub_step': 900, 'subagent_id': 'sub-1', 'from_receipt': True, 'cmd': 'harness.py run-tests', 'cwd': str(repo), 'is_git_commit': False, 'commit_scope': None, 'test_info': {'is_test_cmd': True, 'is_full_suite': True, 'ordinary_full_suite': True, 'target_paths': [str(repo)]}, 'outcome': {'is_failure': False, 'is_pass': True, 'has_fail_log': False}}
			res = Evaluator([*seg['tdd_events'], receipt], require_final_full_green=True, project_root=repo).evaluate()
			self.assertTrue(res['verified'], res['violations'])
if '__main__' == __name__:
	unittest.main()