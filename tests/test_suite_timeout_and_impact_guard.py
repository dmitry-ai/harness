# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Fix full-anchor 900s timeout ceiling and cold-subprocess bottleneck in worktree-land": https://github.com/dmitry-ai/harness/issues/897
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import argparse
import importlib
import json
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
# @used-by :mod:`unittest`
class SuiteTimeoutAndImpactGuardTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_compute_suite_timeout_and_graceful_failfast_drain(self) -> None:
		from Df.Harness.TestRunner.ParallelRunner import ParallelRunner
		from Df.Harness.TestRunner.PytestWorkstealRunner import PytestWorkstealRunner
		from agent_tools.parallel_runner import run_parallel_tests
		self.assertEqual(300.0, PytestWorkstealRunner.compute_suite_timeout(300.0, 1))
		self.assertEqual(900.0, PytestWorkstealRunner.compute_suite_timeout(300.0, 10))
		self.assertEqual(1800.0, PytestWorkstealRunner.compute_suite_timeout(300.0, 518))
		self.assertEqual(2400.0, PytestWorkstealRunner.compute_suite_timeout(300.0, 518, suite_timeout=2400.0))
		self.assertEqual(1.05, round(PytestWorkstealRunner.compute_suite_timeout(0.35, 2), 3))
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			tdir = root / 'tests'
			tdir.mkdir()
			mod_a = tdir / 'test_a.py'
			mod_b = tdir / 'test_b.py'
			mod_a.write_text('import unittest\nclass A(unittest.TestCase):\n\tdef test_1(self):\n\t\tself.assertTrue(True)\n', encoding='utf-8')
			mod_b.write_text('import unittest\nclass B(unittest.TestCase):\n\tdef test_2(self):\n\t\tself.assertTrue(True)\n', encoding='utf-8')
			log_p = root / 'pytest.log'
			log_p.write_text('FAILED tests/test_a.py::A::test_1\n', encoding='utf-8')
			state: list = [0, '', None, None]
			fake_proc = SimpleNamespace(pid=999999)
			self.assertFalse(PytestWorkstealRunner._PytestWorkstealRunner__advance_failfast(fake_proc, log_p, 10.0, state))
			self.assertEqual(12.0, state[2])
			with patch('Df.Harness.TestRunner.ProcessTree.ProcessTree.kill_children') as kc_mock:
				self.assertFalse(PytestWorkstealRunner._PytestWorkstealRunner__advance_failfast(fake_proc, log_p, 12.0, state))
				kc_mock.assert_called_once()
			self.assertEqual(14.0, state[3])
			seen_timeouts: list[float] = []
			# @used-by :meth:`SuiteTimeoutAndImpactGuardTests.test_01_compute_suite_timeout_and_graceful_failfast_drain()`
			def _fake_run(self_runner) -> dict:
				seen_timeouts.append(float(getattr(self_runner, '_PytestWorkstealRunner__timeout')))
				return {'elapsed': 0.1, 'failed_module': None, 'failed_tests': 0, 'module_durations': {'test_a': 0.05}, 'ok': True, 'output': '2 passed in 0.10s\n', 'passed_tests': 2, 'returncode': 0, 'runner': 'pytest', 'skipped_tests': 0, 'timed_out': False, 'total_tests': 2}
			with patch.object(PytestWorkstealRunner, 'xdist_available', return_value=True), patch.object(PytestWorkstealRunner, 'run', _fake_run):
				res = run_parallel_tests(tdir, workers=2, suite_timeout=2100.0, emit_receipt=False)
				res_s = PytestWorkstealRunner.run_for_suite(tdir, [mod_a, mod_b], workers=2, suite_timeout=1950.0)
			self.assertTrue(res['ok'])
			self.assertTrue(res_s['ok'])
			self.assertEqual([2100.0, 1950.0], seen_timeouts)
			self.assertIsInstance(ParallelRunner(tdir, suite_timeout=1800.0, emit_receipt=False), ParallelRunner)
	# @used-by :mod:`unittest`
	def test_02_test_impact_recorder_avoids_global_restart_events_across_tests(self) -> None:
		from Df.Harness.Tdd.TestImpactRecorder import TestImpactRecorder
		mon = getattr(sys, 'monitoring', None)
		self.assertIsNotNone(mon)
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			for sub in ('scripts/pkg', 'tests', 'shards'):
				(repo / sub).mkdir(parents=True)
			(repo / 'scripts/pkg/ sample_ops.py'.replace(' ', '')).write_text('def alpha(v: int) -> int:\n\treturn v + 1\ndef beta(v: int) -> int:\n\treturn v * 2\n', encoding='utf-8')
			sys.path.insert(0, str(repo / 'scripts'))
			try:
				mod = importlib.import_module('pkg.sample_ops')
				rec = TestImpactRecorder(repo_root=repo, shards_dir=repo / 'shards')
				with patch.object(mon, 'restart_events', wraps=mon.restart_events) as restart_spy:
					rec.start()
					try:
						rec.begin_test('tests/test_ops.py::test_first')
						self.assertEqual(4, mod.alpha(3))
						self.assertEqual(5, mod.alpha(4))
						fake_ext = SimpleNamespace(co_filename=str(repo / 'tests/test_ops.py'), co_name='helper', co_qualname='helper')
						self.assertIs(mon.DISABLE, rec._TestImpactRecorder__on_py_start(fake_ext, 0))
						rec.end_test()
						rec.begin_test('tests/test_ops.py::test_second')
						self.assertEqual(11, mod.alpha(10))
						self.assertEqual(12, mod.beta(6))
						rec.end_test()
						rec.begin_test('tests/test_ops_b.py::test_third')
						self.assertEqual(7, mod.alpha(6))
						rec.end_test()
					finally:
						shard = rec.stop_and_flush()
					self.assertEqual(0, restart_spy.call_count)
			finally:
				sys.path.remove(str(repo / 'scripts'))
				_, _ = (sys.modules.pop('pkg.sample_ops', None), sys.modules.pop('pkg', None))
			self.assertIsNotNone(shard)
			data = json.loads(shard.read_text(encoding='utf-8'))
			# 2026-12-24 "Isolate TestImpactIndex in dedicated test-impact cache with module-level interning": https://github.com/dmitry-ai/harness/issues/904
			self.assertEqual(['tests/test_ops.py', 'tests/test_ops_b.py'], data.get('sym:scripts/pkg/sample_ops.py::alpha'))
			self.assertEqual(['tests/test_ops.py'], data.get('sym:scripts/pkg/sample_ops.py::beta'))
	# @used-by :mod:`unittest`
	def test_03_worktree_land_cli_defaults_record_impact_false_and_routes_suite_timeout(self) -> None:
		from Df.Harness.Git.WorktreeLander import WorktreeLander
		from Df.Harness.Git.WorktreeRebaseVerifier import WorktreeRebaseVerifier
		from Df.Harness.lib import cli_registry_defs, cli_registry_handlers
		parser = argparse.ArgumentParser()
		sub = parser.add_subparsers(dest='cmd')
		self.assertTrue(cli_registry_defs.dfh_add_registered_parsers(sub, target_cmd='worktree-land'))
		parsed_def = parser.parse_args(['worktree-land', 'wt-a'])
		self.assertFalse(parsed_def.record_impact)
		self.assertIsNone(parsed_def.suite_timeout)
		self.assertEqual(600.0, parsed_def.timeout)
		parsed_opt = parser.parse_args(['worktree-land', 'wt-a', '--record-impact', '--suite-timeout', '2400', '--timeout', '300'])
		self.assertTrue(parsed_opt.record_impact)
		self.assertEqual(2400.0, parsed_opt.suite_timeout)
		self.assertEqual(300.0, parsed_opt.timeout)
		captured_cli: list[dict] = []
		with patch('agent_tools.worktree_flow.worktree_land', side_effect=lambda wt, **kw: (captured_cli.append({'wt': wt, **kw}) or {'valid': True})):
			cli_registry_handlers.dfh_exec_worktree_land(parsed_def)
			cli_registry_handlers.dfh_exec_worktree_land(parsed_opt)
		self.assertFalse(captured_cli[0]['record_impact'])
		self.assertIsNone(captured_cli[0]['suite_timeout'])
		self.assertTrue(captured_cli[1]['record_impact'])
		self.assertEqual(2400.0, captured_cli[1]['suite_timeout'])
		self.assertEqual(300.0, captured_cli[1]['wait_timeout'])
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			seen_v: list[tuple[bool, float | None]] = []
			real_v_init = WorktreeRebaseVerifier.__init__
			# @used-by :meth:`SuiteTimeoutAndImpactGuardTests.test_03_worktree_land_cli_defaults_record_impact_false_and_routes_suite_timeout()`
			def _spy_v_init(self_v, *a, **kw) -> None:
				seen_v.append((bool(kw.get('record_impact', False)), kw.get('suite_timeout')))
				real_v_init(self_v, *a, **kw)
			base_cfg = {'leases_dir': root / 'leases', 'no_tests_reason': None, 'owner': 'o', 'post_merge_fn': None, 'promote_snapshot': False, 'push': False, 'remove': False, 'run_tests': True, 'snapshot_store': None, 'tag': False, 'target_branch': 'main', 'wait_timeout': 5.0, 'workers': 1}
			with patch('Df.Harness.Git.RepoGate.RepoGate.git', return_value=b''), patch('Df.Harness.Tdd.Enforcement.Enforcement.verify_worktree_land_parity', return_value={'verified': True, 'violations': []}), patch('Df.Harness.Git.LandTimeoutEscalationSpecification.LandTimeoutEscalationSpecification.run_guarded', side_effect=lambda *_a, **kw: kw['run_fn']()), patch.object(WorktreeRebaseVerifier, '__init__', _spy_v_init), patch.object(WorktreeRebaseVerifier, 'verify', return_value=({'valid': False, 'stage': 'tests'}, 1, {'ok': False}, None)):
				WorktreeLander(root, root, 'task/wt', base_cfg, max_optimistic_retries=1).land()
				WorktreeLander(root, root, 'task/wt', {**base_cfg, 'record_impact': True, 'suite_timeout': 2100.0}, max_optimistic_retries=1).land()
			self.assertEqual([(False, None), (True, 2100.0)], seen_v)
	# @used-by :mod:`unittest`
	def test_04_batch_lander_and_land_suite_runner_forward_record_impact_and_suite_timeout(self) -> None:
		from Df.Harness.Git.BatchWorktreeLander import BatchWorktreeLander
		from Df.Harness.Git.LandSuiteRunner import LandSuiteRunner
		from Df.Harness.Git.WorktreeRebaseVerifier import WorktreeRebaseVerifier
		from Df.Harness.TestRunner.ParallelRunner import ParallelRunner
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			seen_batch: list[tuple[bool, float | None]] = []
			real_v_init = WorktreeRebaseVerifier.__init__
			# @used-by :meth:`SuiteTimeoutAndImpactGuardTests.test_04_batch_lander_and_land_suite_runner_forward_record_impact_and_suite_timeout()`
			def _spy_bv(self_v, *a, **kw) -> None:
				seen_batch.append((bool(kw.get('record_impact', False)), kw.get('suite_timeout')))
				real_v_init(self_v, *a, **kw)
			st_dir = root / 'st'
			st_dir.mkdir()
			b_cfg = {'leases_dir': root / 'leases', 'no_tests_reason': None, 'owner': 'o', 'post_merge_fn': None, 'promote_snapshot': False, 'push': False, 'remove': False, 'run_tests': True, 'snapshot_store': None, 'tag': False, 'target_branch': 'main', 'wait_timeout': 5.0, 'workers': 2}
			items = [{'branch': 'task/a', 'commits': [], 'main_repo': root, 'mb': '0' * 40, 'semantic': set(), 'wt': root / 'a', 'xref_only': set()}]
			with patch('Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander._BatchWorktreeLander__branch_sha', return_value='0' * 40), patch('Df.Harness.Git.WorktreeCreator.WorktreeCreator.begin', return_value={'branch': 'task/st', 'worktree': str(st_dir)}), patch('Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander._BatchWorktreeLander__replay_worktrees', return_value=(None, [1])), patch('Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander._BatchWorktreeLander__cleanup_staging'), patch.object(WorktreeRebaseVerifier, '__init__', _spy_bv), patch.object(WorktreeRebaseVerifier, 'verify', return_value=({'valid': False, 'stage': 'tests'}, 1, {'ok': False}, None)):
				BatchWorktreeLander((root / 'a', root / 'b'), b_cfg, max_optimistic_retries=1)._BatchWorktreeLander__stage_and_verify(root, items, under_lease=False, attempt=0, prior_runs=0)
				BatchWorktreeLander((root / 'a', root / 'b'), {**b_cfg, 'record_impact': True, 'suite_timeout': 2100.0}, max_optimistic_retries=1)._BatchWorktreeLander__stage_and_verify(root, items, under_lease=False, attempt=0, prior_runs=0)
			self.assertEqual([(False, None), (True, 2100.0)], seen_batch)
			tdir = root / 'tests'
			tdir.mkdir()
			seen_pr: list[float | None] = []
			real_pr = ParallelRunner.__init__
			# @used-by :meth:`SuiteTimeoutAndImpactGuardTests.test_04_batch_lander_and_land_suite_runner_forward_record_impact_and_suite_timeout()`
			def _spy_pr(self_pr, *a, **kw) -> None:
				seen_pr.append(kw.get('suite_timeout'))
				real_pr(self_pr, *a, **kw)
			lsr = LandSuiteRunner(root, root, 'main', workers=1, suite_timeout=2250.0)
			sub_plan = SimpleNamespace(browser_subgraph_sha256='', fallback_reason=None, impact_proof_sha256='b' * 64, live_modules=(), mode='impact_subset', run_live_tier=False, tier1_modules=('test_a.py',))
			anc_plan = SimpleNamespace(browser_subgraph_sha256='', fallback_reason='force_full_anchor', impact_proof_sha256='c' * 64, live_modules=(), mode='full_anchor', run_live_tier=False, tier1_modules=())
			with patch.object(ParallelRunner, '__init__', _spy_pr), patch.object(ParallelRunner, 'run', return_value={'ok': True, 'total_tests': 1}):
				lsr.run_suite(tdir, selection=sub_plan, added={}, timings_path=None)
				lsr.run_suite(tdir, selection=anc_plan, added={}, timings_path=None)
			self.assertEqual([2250.0, 2250.0], seen_pr)
if '__main__' == __name__:
	unittest.main()
