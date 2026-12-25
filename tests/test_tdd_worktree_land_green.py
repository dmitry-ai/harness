# 2026-11-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-11-27 "Recognize passing worktree-land full test runs in TDD-FULL-GATE": https://github.com/dmitry-ai/harness/issues/398
from __future__ import annotations
from pathlib import Path
import json
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
TESTS = WT_ROOT / 'tests'
for p in (SCRIPTS, TESTS):
	if str(p) not in sys.path:
		sys.path.insert(0, str(p))
# @used-by :meth:`TddWorktreeLandGreenTests.test_antigravity_scanners_forward_untruncated_output_to_tdd_while_capping_tool_records()`
# @used-by :meth:`TddWorktreeLandGreenTests.test_evaluator_worktree_land_green_and_compound_soundness()`
# @used-by :meth:`TddWorktreeLandGreenTests.test_outcome_parser_worktree_land_json_truncation_and_log_fallback()`
# @used-by :meth:`TddWorktreeLandGreenTests.test_targeted_bootstrap_zero_test_receipt_and_merger_health_skip()`
def _land_json_output(main_repo: str, *, valid: bool=True, landed: bool=True, test_runs: object=1, test_result: object=None, pad_chars: int=0, exit_code: int=0) -> str:
	payload: dict[str, object] = {'valid': valid, 'landed': landed, 'main_repo': main_repo, 'test_runs': test_runs, 'test_result': test_result}
	if 0 < pad_chars:
		payload['padding'] = 'x' * pad_chars
	return f'Command exited with code {exit_code}.\n\nCommand output:\n' + json.dumps(payload, indent=2) + '\n'
# @used-by :mod:`unittest`
class TddWorktreeLandGreenTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_antigravity_scanners_forward_untruncated_output_to_tdd_while_capping_tool_records(self) -> None:
		from Df.Harness.Platform.Antigravity.TurnScanner import TurnScanner
		from Df.Harness.lib.completion_child_trace import _process_tool_calls_row
		from Df.Harness.lib.trace_effects import dfh_init_turn_accumulator
		from test_stop_emergency_capture_and_foreign_sync import _seed_ag_conversation
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, backend = (base / 'proj', base / 'backend')
			proj.mkdir()
			big_out = _land_json_output(str(proj / 'repo'), test_result={'ok': True, 'total_tests': 12, 'summary': 'Ran 12 tests in 1s\nOK'}, pad_chars=4500)
			wt_p = proj / '\ua616/data/worktrees/big-wt'
			rows = [
				{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': f'python scripts/harness.py worktree-land "{wt_p}"'}}]},
				{'step_index': 2, 'type': 'GENERIC', 'content': big_out},
			]
			seg = dfh_init_turn_accumulator(extra={'issue_actions': []})
			_process_tool_calls_row(proj, rows, 0, 1, rows[0]['tool_calls'], seg, {})
			self.assertEqual(4000, len(seg['tool_records'][0]['outputs'][0]))
			self.assertTrue(seg['tdd_events'][0]['outcome'].get('worktree_land_full_green'))
			cid = '77777777-1111-2222-3333-444444444444'
			tx = _seed_ag_conversation(backend, proj, cid, 'Land task', 'Done.  \n')
			full_rows = [{'step_index': 0, 'type': 'USER_INPUT', 'content': 'Land task'}, *rows, {'step_index': 3, 'type': 'PLANNER_RESPONSE', 'content': 'Done.  \n', 'tool_calls': []}]
			tx.write_text(''.join((json.dumps(r, ensure_ascii=False) + '\n' for r in full_rows)), encoding='utf-8')
			scanned = TurnScanner(proj, cid, backend=backend).scan()
			self.assertTrue(scanned['turns'][0]['tdd_events'][0]['outcome'].get('worktree_land_full_green'))
	# @used-by :mod:`unittest`
	def test_command_inspector_classifies_worktree_land_variants(self) -> None:
		from Df.Harness.Tdd.CommandInspector import CommandInspector
		c_land = CommandInspector('python "C:/x/scripts/harness.py" worktree-land "C:/x/wt" --push --tag').classify_test_command()
		self.assertTrue(c_land['is_test_cmd'])
		self.assertTrue(c_land['is_full_suite'])
		self.assertTrue(c_land['has_worktree_land'])
		self.assertTrue(c_land['worktree_land_only'])
		self.assertFalse(c_land['ordinary_full_suite'])
		self.assertFalse(c_land['has_ordinary_test'])
		c_reason = CommandInspector('python upwork_project.py worktree-land "C:/x/wt" --no-tests-reason "docs"').classify_test_command()
		self.assertTrue(c_reason['has_worktree_land'])
		c_skip = CommandInspector('python harness.py worktree-land "C:/x/wt" --no-tests').classify_test_command()
		self.assertFalse(c_skip['is_test_cmd'])
		self.assertFalse(c_skip['has_worktree_land'])
		c_echo = CommandInspector('echo "harness.py worktree-land C:/x/wt"').classify_test_command()
		self.assertFalse(c_echo['is_test_cmd'])
		c_comp = CommandInspector('python -m unittest -f tests/test_a.py && python harness.py worktree-land "C:/x/wt"').classify_test_command()
		self.assertTrue(c_comp['has_ordinary_test'])
		self.assertFalse(c_comp['ordinary_full_suite'])
		self.assertTrue(c_comp['has_worktree_land'])
		self.assertFalse(c_comp['worktree_land_only'])
	# @used-by :mod:`unittest`
	def test_evaluator_worktree_land_green_and_compound_soundness(self) -> None:
		from Df.Harness.Tdd.Evaluator import Evaluator
		from Df.Harness.Tdd.EventsExtractor import EventsExtractor
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			ext_repo = root / 'ext_repo'
			(ext_repo / '.git').mkdir(parents=True)
			(ext_repo / 'tests').mkdir()
			(ext_repo / 'tests/test_a.py').write_text('x = 1\n', encoding='utf-8')
			(ext_repo / 'tests/test_b.py').write_text('x = 1\n', encoding='utf-8')
			dead_wt = root / '\ua616/data/worktrees/land-wt'
			test_x = dead_wt / 'tests/test_x.py'
			ev_t = EventsExtractor.build_file_write_event(1, test_x, cwd=root)
			ev_t['scope'] = str(ext_repo)
			ev_bad_land = EventsExtractor.build_command_event(2, f'python harness.py worktree-land "{dead_wt}"', _land_json_output(str(ext_repo), valid=False, landed=False, test_runs=0, exit_code=1), cwd=root)
			ev_p = EventsExtractor.build_file_write_event(3, dead_wt / 'scripts/mod.py', cwd=root)
			ev_p['scope'] = str(ext_repo)
			self.assertFalse(Evaluator([ev_t, ev_bad_land, ev_p], require_final_full_green=False).evaluate()['verified'])
			ev_comp_err = EventsExtractor.build_command_event(2, f'python -m pytest -x "{test_x}" && python harness.py worktree-land "{dead_wt}"', 'Command exited with code 1.\nERROR: ValueError: dirty\n', cwd=root)
			self.assertFalse(Evaluator([ev_t, ev_comp_err, ev_p], require_final_full_green=False).evaluate()['verified'])
			ev_red = EventsExtractor.build_command_event(2, f'python -m pytest -x "{test_x}"', 'Command exited with code 1.\nFAILED tests/test_x.py\n', cwd=root)
			ev_skip_comp = EventsExtractor.build_command_event(4, f'python -m pytest -x "{test_x}" && python harness.py worktree-land "{dead_wt}"', _land_json_output(str(ext_repo), valid=True, landed=True, test_runs=0, test_result=None), cwd=root)
			self.assertFalse(Evaluator([ev_t, ev_red, ev_p, ev_skip_comp], require_final_full_green=True).evaluate()['verified'])
			ev_ok_land = EventsExtractor.build_command_event(4, f'python harness.py worktree-land "{dead_wt}" --push --tag', _land_json_output(str(ext_repo), test_result={'ok': True, 'total_tests': 50, 'summary': 'Ran 50 tests in 5s\nOK'}), cwd=root)
			ok_res = Evaluator([ev_t, ev_red, ev_p, ev_ok_land], require_final_full_green=True).evaluate()
			self.assertTrue(ok_res['verified'], ok_res)
	# @used-by :mod:`unittest`
	def test_outcome_parser_worktree_land_json_truncation_and_log_fallback(self) -> None:
		from Df.Harness.Tdd.OutcomeParser import OutcomeParser
		ok_out = _land_json_output('C:/repo', test_result={'ok': True, 'total_tests': 1751, 'summary': 'Ran 1751 tests in 200s\nOK'})
		parsed = OutcomeParser(ok_out).parse()
		self.assertTrue(parsed['worktree_land_full_green'])
		self.assertEqual('C:/repo', parsed['worktree_land_main_repo'])
		self.assertFalse(parsed['worktree_land_failed'])
		self.assertFalse(OutcomeParser(_land_json_output('C:/repo', test_runs=0, test_result=None)).parse()['worktree_land_full_green'])
		self.assertFalse(OutcomeParser(_land_json_output('C:/repo', test_runs=1, test_result={'ok': True, 'total_tests': 0, 'summary': 'Ran 0 tests in 0.1s\nOK'})).parse()['worktree_land_full_green'])
		self.assertFalse(OutcomeParser(_land_json_output('C:/repo', test_runs=True, test_result={'ok': True, 'total_tests': 5})).parse()['worktree_land_full_green'])
		self.assertFalse(OutcomeParser(_land_json_output('C:/repo', test_runs='abc', test_result={'ok': True, 'total_tests': 5})).parse()['worktree_land_full_green'])
		self.assertTrue(OutcomeParser('Command exited with code 1.\n{\n  "valid": false,\n  "stage": "rebase"\n').parse()['worktree_land_failed'])
		with tempfile.TemporaryDirectory() as td:
			log_p = Path(td).resolve() / 'task-1.log'
			log_p.write_text(_land_json_output('C:/repo', test_result={'ok': True, 'total_tests': 9, 'summary': 'Ran 9 tests in 1s\nOK'}, pad_chars=4500), encoding='utf-8')
			trunc_msg = f'Command exited with code 0.\n\nCommand output:\n{{\n  "valid": true\nLog: {log_p.as_uri()}\n'
			via_log = OutcomeParser(trunc_msg).parse()
			self.assertTrue(via_log['worktree_land_full_green'], via_log)
			self.assertEqual('C:/repo', via_log['worktree_land_main_repo'])
	# 2026-12-25 "Add targeted_bootstrap landing mode for sub-100ms suite migration": https://github.com/dmitry-ai/harness/issues/932
	# @used-by :mod:`unittest`
	def test_targeted_bootstrap_fail_closed_and_proof_roundtrip(self) -> None:
		from Df.Harness.Git.BatchWorktreeLander import BatchWorktreeLander
		from Df.Harness.Git.LandBootstrapPolicy import LandBootstrapPolicy
		from Df.Harness.Git.RepoGate import RepoGate
		from Df.Harness.Git.WorktreeLander import WorktreeLander
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		from subprocess import CompletedProcess
		from unittest.mock import patch
		with tempfile.TemporaryDirectory() as td:
			wt = Path(td).resolve() / 'wt'
			(wt / 'tests/live').mkdir(parents=True)
			(wt / 'tests/test_fast.py').write_text('x = 1\n', encoding='utf-8')
			(wt / 'tests/live/test_live_x.py').write_text('x = 1\n', encoding='utf-8')
			with patch.object(RepoGate, 'run_read', return_value=CompletedProcess([], 128, b'', b'fatal: bad revision')):
				with self.assertRaises(RuntimeError):
					LandBootstrapPolicy.select_plan(wt, 'main')
			plan_both = LandBootstrapPolicy.select_plan(wt, 'main', diff_entries=[('M', 'tests/test_fast.py', None), ('M', 'tests/live/test_live_x.py', None)])
			ok_t1 = {'duration_seconds': 0.01, 'exit_code': 0, 'module_durations': {'test_fast': 0.01}, 'ok': True, 'passed_modules': 1, 'total_modules': 1, 'total_tests': 2, 'valid': True}
			bad_l = {'duration_seconds': 0.2, 'exit_code': 1, 'failed_module': 'test_live_x', 'failure_output': 'TIMEOUT', 'module_durations': {}, 'ok': False, 'passed_modules': 0, 'timed_out': True, 'total_modules': 1, 'total_tests': 0, 'valid': False}
			ok_l, _, res_l, _ = LandBootstrapPolicy.run_suite(wt, wt / 'tests', plan_both, added={}, workers=1, runner_fn=lambda d, _m, _c: bad_l if 'live' == d.name else ok_t1)
			self.assertFalse(ok_l or res_l['ok'] or res_l['valid'])
			self.assertTrue(res_l['timed_out'] and 1 == res_l['exit_code'] and 'test_live_x' == res_l['failed_module'])
			tr_bad = {'impact_proof_sha256': 'bad', 'ok': True, 'selection_mode': 'targeted_bootstrap', 'total_tests': 0}
			recorded: list[tuple[str, dict]] = []
			lander = WorktreeLander(wt, wt, 'task/b', {'target_branch': 'main'})
			with patch.object(ExecutionReceiptRepository, 'record', side_effect=lambda k, p, **_kw: recorded.append((k, p))):
				BatchWorktreeLander._BatchWorktreeLander__record_batch_receipts(wt, [{'branch': 'task/b', 'wt': wt}], {'landed': True, 'test_result': tr_bad, 'test_runs': 1, 'valid': True}, started_ts='2026-12-25T00:00:00+00:00')
				lander._WorktreeLander__record_land_receipt({'landed': True, 'test_result': tr_bad, 'test_runs': 1, 'valid': True}, started_ts='2026-12-25T00:00:00+00:00')
			self.assertEqual(0, len(recorded))
	# 2026-12-25 "Add targeted_bootstrap landing mode for sub-100ms suite migration": https://github.com/dmitry-ai/harness/issues/932
	# @used-by :mod:`unittest`
	def test_targeted_bootstrap_policy_and_suite_runner_in_memory(self) -> None:
		from Df.Harness.Git.LandBootstrapPolicy import LandBootstrapPolicy
		from Df.Harness.Git.LandSuiteRunner import LandSuiteRunner
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			repo, wt = (root / 'repo', root / 'wt')
			(wt / 'tests/live').mkdir(parents=True)
			(wt / 'tests/test_fast.py').write_text('x = 1\n', encoding='utf-8')
			(wt / 'tests/test_untouched.py').write_text('x = 1\n', encoding='utf-8')
			mode_fp = root / 'land-suite-mode.json'
			self.assertFalse(LandBootstrapPolicy.is_active(repo, mode_file=mode_fp))
			mode_fp.write_text(json.dumps({'epic_issue': 'https://github.com/dmitry-ai/harness/issues/931', 'mode': 'targeted_bootstrap'}), encoding='utf-8')
			self.assertTrue(LandBootstrapPolicy.is_active(repo, mode_file=mode_fp))
			plan_mod = LandBootstrapPolicy.select_plan(wt, 'main', diff_entries=[('M', 'tests/test_fast.py', None), ('D', 'tests/test_dead.py', None)])
			self.assertEqual('targeted_bootstrap', plan_mod.mode)
			self.assertEqual(('test_fast.py',), plan_mod.tier1_modules)
			self.assertEqual(64, len(plan_mod.impact_proof_sha256))
			calls: list[tuple[str, list[str]]] = []
			fake_run = lambda tdir, mods, _cov: (calls.append((tdir.name, list(mods))) or {'duration_seconds': 0.01, 'exit_code': 0, 'module_durations': {'test_fast': 0.01}, 'ok': True, 'passed_modules': len(mods), 'total_modules': len(mods), 'total_tests': 2, 'valid': True})
			lsr = LandSuiteRunner(repo, wt, 'main', workers=2)
			ok, runs, res, cov = LandBootstrapPolicy.run_suite(wt, wt / 'tests', plan_mod, added={}, workers=2, runner_fn=fake_run)
			self.assertTrue(ok and 1 == runs and cov['valid'])
			self.assertEqual([('tests', ['test_fast.py'])], calls)
			self.assertEqual('targeted_bootstrap', res['selection_mode'])
			plan_del = LandBootstrapPolicy.select_plan(wt, 'main', diff_entries=[('D', 'tests/test_dead.py', None)])
			ok_d, runs_d, res_d, _ = lsr.run_suite(wt / 'tests', selection=plan_del, added={}, timings_path=None)
			self.assertTrue(ok_d and 1 == runs_d and 0 == res_d['total_tests'] and 'targeted_bootstrap' == res_d['selection_mode'])
			from Df.Harness.Git.RepoGate import RepoGate
			from Df.Harness.Tdd.DiffCoverage import DiffCoverage
			from subprocess import CompletedProcess
			from unittest.mock import patch
			with patch.object(RepoGate, 'run_read', return_value=CompletedProcess([], 0, b'A\x00tests/test_fast.py\x00', b'')), patch.object(LandBootstrapPolicy, 'is_active', return_value=True):
				self.assertEqual(('test_fast.py',), lsr.select_plan().tier1_modules)
			with patch.object(DiffCoverage, 'select_targeted_test_modules', return_value=[wt / 'tests/test_untouched.py']):
				_, _, _, cov_fb = LandBootstrapPolicy.run_suite(wt, wt / 'tests', plan_mod, added={'scripts/mod.py': [{'end_line': 2, 'lineno': 1, 'name': 'fn', 'start_line': 1}]}, workers=1, runner_fn=fake_run)
			self.assertFalse(cov_fb['valid'])
			self.assertEqual(['test_untouched.py'], calls[-1][1])
	# 2026-12-25 "Add targeted_bootstrap landing mode for sub-100ms suite migration": https://github.com/dmitry-ai/harness/issues/932
	# @used-by :mod:`unittest`
	def test_targeted_bootstrap_zero_test_receipt_and_merger_health_skip(self) -> None:
		from Df.Harness.Git.BatchWorktreeLander import BatchWorktreeLander
		from Df.Harness.Git.LandBootstrapPolicy import LandBootstrapPolicy
		from Df.Harness.Git.WorktreeMerger import WorktreeMerger
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		from Df.Harness.Tdd.Evaluator import Evaluator
		from Df.Harness.Tdd.EventsExtractor import EventsExtractor
		from Df.Harness.Tdd.OutcomeParser import OutcomeParser
		from unittest.mock import patch
		proof = 'a' * 64
		self.assertFalse(OutcomeParser.is_valid_land_selection('targeted_bootstrap', 'bad'))
		self.assertTrue(OutcomeParser.is_valid_land_selection('targeted_bootstrap', proof))
		tr_zero = {'impact_proof_sha256': proof, 'ok': True, 'selection_mode': 'targeted_bootstrap', 'summary': 'Targeted bootstrap: 0 changed test modules\nOK', 'total_tests': 0}
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			repo, dead_wt = (root / 'ext_repo', root / '\ua616/data/worktrees/boot-wt')
			(repo / '.git').mkdir(parents=True)
			out_txt = _land_json_output(str(repo), test_result=tr_zero)
			self.assertTrue(OutcomeParser(out_txt).parse()['worktree_land_full_green'])
			test_x = dead_wt / 'tests/test_x.py'
			ev_t = {**EventsExtractor.build_file_write_event(1, test_x, cwd=root), 'scope': str(repo)}
			ev_red = EventsExtractor.build_command_event(2, f'python -m pytest -x "{test_x}"', 'Command exited with code 1.\nFAILED tests/test_x.py\n', cwd=root)
			ev_p = {**EventsExtractor.build_file_write_event(3, dead_wt / 'scripts/mod.py', cwd=root), 'scope': str(repo)}
			ev_land = EventsExtractor.build_command_event(4, f'python harness.py worktree-land "{dead_wt}"', out_txt, cwd=root)
			self.assertTrue(Evaluator([ev_t, ev_red, ev_p, ev_land], require_final_full_green=True).evaluate()['verified'])
			recorded: list[tuple[str, dict]] = []
			with patch.object(ExecutionReceiptRepository, 'record', side_effect=lambda k, p, **_kw: recorded.append((k, p))):
				BatchWorktreeLander._BatchWorktreeLander__record_batch_receipts(repo, [{'branch': 'task/b', 'wt': dead_wt}], {'landed': True, 'test_result': tr_zero, 'test_runs': 1, 'valid': True}, started_ts='2026-12-25T00:00:00+00:00')
			self.assertEqual(1, len(recorded))
			health_calls: list[Path] = []
			merger = WorktreeMerger(repo, dead_wt, 'task/b', 'main', run_tests=True, push=False, remove=False, test_runs=1, test_res=tr_zero, post_merge_fn=None, promote_snapshot=False, health_fn=lambda p: (health_calls.append(p) or {'ok': True}))
			with patch.object(LandBootstrapPolicy, 'is_active', return_value=True):
				_, err_st, _ = merger._WorktreeMerger__post_merge_checks(None, None)
			self.assertIsNone(err_st)
			self.assertEqual([], health_calls)
if '__main__' == __name__:
	unittest.main()
