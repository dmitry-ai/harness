# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from Df.Harness.Aspect.Checks.StagedGatePolicyCheck import StagedGatePolicyCheck
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Gate.TestPolicyInvariantSpecification import TestPolicyInvariantSpecification
from Df.Harness.Git.LandSuiteRunner import LandSuiteRunner
from Df.Harness.Git.WorktreeMerger import WorktreeMerger
# 2026-12-27 "Isolate coverage preflight duration shards in WorktreeRebaseVerifier": https://github.com/dmitry-ai/harness/issues/1025
from Df.Harness.Git.WorktreeRebaseVerifier import WorktreeRebaseVerifier
# 2026-12-29
# "Optimize worktree-land verification with single-pass PEP 669 coverage and merge-tree probing":
# https://github.com/dmitry-ai/harness/issues/1270
from Df.Harness.Git.XrefCallerSelector import XrefCallerSelector
from Df.Harness.Receipt.PerTestDurationPlugin import PerTestDurationPlugin
from Df.Harness.Tdd.DiffCoverageHook import DiffCoverageHook
from Df.Harness.Tdd.OutcomeParser import OutcomeParser
# 2026-12-26 "Dismantle retired selective test caches and test-timings persistence": https://github.com/dmitry-ai/harness/issues/955
from Df.Harness.TestRunner.ParallelRunner import ParallelRunner
from Df.Harness.TestRunner.ProcessTree import ProcessTree
from Df.Harness.TestRunner.PytestWorkstealRunner import PytestWorkstealRunner
from Df.Harness.TestRunner.SuiteRunner import SuiteRunner
from Df.Harness.TestRunner.WatchdogRunner import WatchdogRunner
from Df.Harness.Text.Browser.CdpSession import CdpSession
# 2026-12-26 "Enforce zero-pytest duration shards for unittest and fix conftest path order": https://github.com/dmitry-ai/harness/issues/957
import conftest
import contextlib
import json
import tempfile
import unittest
# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
class T5(unittest.TestCase):
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		bad_cases = (
			('scripts/Df/Harness/Receipt/PerTestDurationPlugin.py', 'class PerTestDurationPlugin:\n\tHARD_MAX_TEST_SECONDS = 0.25\n'),
			('scripts/Df/Harness/Tdd/PerTestDurationGate.py', 'class PerTestDurationGate:\n\tHARD_MAX_TEST_SECONDS = 0.2\n\tMAX_CONFIRM_CANDIDATES = 25\n'),
			('scripts/Df/Harness/Tdd/PerTestDurationGate.py', 'class PerTestDurationGate:\n\tHARD_MAX_TEST_SECONDS = 0.1\n\tMAX_CONFIRM_CANDIDATES = 50\n'),
			('scripts/Df/Harness/Tdd/PerTestDurationGate.py', 'from Df.Harness.Tdd.RatchetGuard import RatchetGuard\nclass PerTestDurationGate:\n\tHARD_MAX_TEST_SECONDS = 0.1\n\tMAX_CONFIRM_CANDIDATES = 25\n'),
			('scripts/Df/Harness/Tdd/PerTestDurationGate.py', "class PerTestDurationGate:\n\tHARD_MAX_TEST_SECONDS = 0.1\n\tMAX_CONFIRM_CANDIDATES = 25\n\tX = 'RATCHET-OK'\n"),
			('scripts/Df/Harness/Aspect/Checks/TestSleepBudgetCheck.py', 'class TestSleepBudgetCheck:\n\tMAX_SLEEP_SECONDS = 0.05\n\tMAX_WATCHDOG_SECONDS = 0.02\n'),
			# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
			('scripts/Df/Harness/Aspect/Checks/TestSleepBudgetCheck.py', 'class TestSleepBudgetCheck:\n\tMAX_SLEEP_SECONDS = 0.01\n\tMAX_WATCHDOG_SECONDS = 0.02\n'),
			('scripts/Df/Harness/Aspect/Checks/TestSleepBudgetCheck.py', 'class TestSleepBudgetCheck:\n\tMAX_SLEEP_SECONDS = 0.0\n\tMAX_WATCHDOG_SECONDS = 0.0\n'),
			('scripts/Df/Harness/lib/code_size_ops.py', 'TEST_FUNC_SLOC_LIMIT = 40\nTEST_MCCABE_LIMIT = 8\n'),
			('scripts/Df/Harness/lib/code_size_ops.py', 'TEST_FUNC_SLOC_LIMIT = 20\nTEST_MCCABE_LIMIT = 12\n'),
		)
		for rel, src in bad_cases:
			with self.subTest(rel=rel):
				self.assertTrue(bool(TestPolicyInvariantSpecification.evaluate_source(src, rel_path=rel)), rel)
		self.assertEqual([], TestPolicyInvariantSpecification.evaluate_source('class TestSleepBudgetCheck:\n\tMAX_SLEEP_SECONDS = 0.0\n\tMAX_WATCHDOG_SECONDS = 0.02\n', rel_path='scripts/Df/Harness/Aspect/Checks/TestSleepBudgetCheck.py'))
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		# 2026-12-26 "Enable universal SCOPE-1 waivability across Harness and App aspect registries": https://github.com/dmitry-ai/harness/issues/980
		bad_cat = "class AspectCatalog:\n\t@staticmethod\n\tdef f():\n\t\treturn (AspectSpec(id='code4.test_subprocess_guard', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, ratchet_legacy=True),)\n"
		self.assertTrue(bool(TestPolicyInvariantSpecification.evaluate_source(bad_cat, rel_path='scripts/Df/Harness/Aspect/AspectCatalog.py')))
		# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
		no_hyg = "class AspectCatalog:\n\t@staticmethod\n\tdef f():\n\t\treturn (AspectSpec(id='code3.test_structure_header', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, ratchet_legacy=False), AspectSpec(id='code4.test_sleep_budget', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, ratchet_legacy=False), AspectSpec(id='code4.test_subprocess_guard', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, ratchet_legacy=False))\n"
		self.assertTrue(bool(TestPolicyInvariantSpecification.evaluate_source(no_hyg, rel_path='scripts/Df/Harness/Aspect/AspectCatalog.py')))
		bad_pol = 'class GateEnforcementPolicy:\n\t@staticmethod\n\tdef can_defer_pre_tool_violation(k, r):\n\t\treturn True\n'
		self.assertTrue(bool(TestPolicyInvariantSpecification.evaluate_source(bad_pol, rel_path='scripts/Df/Harness/Gate/GateEnforcementPolicy.py')))
		bad_stg = 'class StagedGatePolicyCheck:\n\tdef evaluate(self, ctx):\n\t\treturn ()\n'
		self.assertTrue(bool(TestPolicyInvariantSpecification.evaluate_source(bad_stg, rel_path='scripts/Df/Harness/Aspect/Checks/StagedGatePolicyCheck.py')))
		for rel, src in (('scripts/Df/Harness/Git/X.py', 'from Df.Harness.Git.LandBootstrapPolicy import LandBootstrapPolicy\n'), ('scripts/Df/Harness/Git/X.py', 'from Df.Harness.Tdd.TestDurationRatchet import TestDurationRatchet\n'), ('scripts/Df/Harness/Git/X.py', "M = 'targeted_bootstrap'\n"), ('scripts/Df/Harness/Git/LandBootstrapPolicy.py', 'x = 1\n'), ('scripts/Df/Harness/Tdd/TestDurationRatchet.py', 'x = 1\n')):
			self.assertTrue(bool(TestPolicyInvariantSpecification.evaluate_source(src, rel_path=rel)), rel)
		self.assertFalse(TestPolicyInvariantSpecification.is_target('scripts/Df/Harness/Gate/TestPolicyInvariantSpecification.py'))
		_, ctx = StageAdapter.for_git_staged('scripts/Df/Harness/lib/code_size_ops.py', 'TEST_FUNC_SLOC_LIMIT = 40\nTEST_MCCABE_LIMIT = 8\n', surface='code_file')
		self.assertTrue(bool(StagedGatePolicyCheck().evaluate(ctx)))
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		sha = 'a' * 64
		self.assertFalse(OutcomeParser.is_valid_land_selection('targeted_bootstrap', sha))
		self.assertTrue(OutcomeParser.is_valid_land_selection('full_anchor', None))
		self.assertTrue(OutcomeParser.is_valid_land_selection('impact_subset', sha))
		boot_res = {'valid': True, 'landed': True, 'test_runs': 1, 'selection_mode': 'targeted_bootstrap', 'impact_proof_sha256': sha, 'test_result': {'ok': True, 'total_tests': 0, 'selection_mode': 'targeted_bootstrap', 'impact_proof_sha256': sha}}
		self.assertFalse(OutcomeParser.is_verified_land_result(boot_res))
		self.assertFalse(OutcomeParser(f'Command exited with code 0.\nCommand output:\n{json.dumps(boot_res)}').parse()['worktree_land_full_green'])
		zero_res = {'valid': True, 'landed': True, 'test_runs': 1, 'selection_mode': 'full_anchor', 'test_result': {'ok': True, 'total_tests': 0, 'selection_mode': 'full_anchor'}}
		self.assertFalse(OutcomeParser.is_verified_land_result(zero_res))
		good_res = {'valid': True, 'landed': True, 'test_runs': 1, 'selection_mode': 'full_anchor', 'test_result': {'ok': True, 'total_tests': 5, 'selection_mode': 'full_anchor'}}
		self.assertTrue(OutcomeParser.is_verified_land_result(good_res))
		self.assertTrue(OutcomeParser(f'Command exited with code 0.\nCommand output:\n{json.dumps(good_res)}').parse()['worktree_land_full_green'])
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		m1 = LandSuiteRunner.compose_env_overlays({'A': '1'}, {'B': '2'})
		self.assertEqual({'A': '1', 'B': '2'}, m1)
		self.assertNotIn('PYTHONPATH', m1)
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			tdir = root / 'tests'
			(tdir / '1\u201320').mkdir(parents=True)
			(tdir / '1\u201320/1.py').write_text('import unittest\nclass T1(unittest.TestCase):\n\tdef t1(self):\n\t\tself.assertTrue(True)\n', encoding='utf-8')
			runner = LandSuiteRunner(root, 'main', workers=1)
			# 2026-12-26 "Dismantle retired selective test caches and test-timings persistence": https://github.com/dmitry-ai/harness/issues/955
			self.assertFalse(hasattr(LandSuiteRunner, 'finalize_landed_impact_index'))
			self.assertFalse(hasattr(LandSuiteRunner, 'select_plan'))
			# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
			# @used-by :meth:`T5.t4()`
			def _fake_anchor(env: dict[str, str] | None):
				sdir = Path((env or {})[PerTestDurationPlugin.SHARDS_DIR_ENV])
				(sdir / 'w0.json').write_text(json.dumps({'tests/1\u201320/1.py::T1::t1': {'setup': 0.0, 'call': 0.25, 'teardown': 0.0, 'total': 0.25}}), encoding='utf-8')
				return (True, 1, {'ok': True, 'total_tests': 1, 'module_durations': {'1': 0.25}}, {'valid': True})
			with patch('Df.Harness.Tdd.PerTestDurationGate.PerTestDurationGate._PerTestDurationGate__confirm_batch', return_value={'tests/1\u201320/1.py::T1::t1': {'setup': 0.0, 'call': 0.25, 'teardown': 0.0, 'total': 0.25}}):
				ok, _, res, _ = runner.run_suite(tdir, anchor_fn=_fake_anchor)
			self.assertFalse(ok)
			self.assertEqual('duration_ratchet', res['failure_stage'])
			self.assertEqual('full_anchor', res['selection_mode'])
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			tdir = root / 'tests'
			(tdir / '1\u201320').mkdir(parents=True)
			(root / 'scripts').mkdir()
			(tdir / '1\u201320/1.py').write_text('import unittest\nclass T1(unittest.TestCase):\n\tdef t1(self):\n\t\tself.assertTrue(True)\n', encoding='utf-8')
			health_calls: list[Path] = []
			merger = WorktreeMerger(root, root, 'task/x', 'main', run_tests=True, push=False, remove=False, test_runs=1, test_res={'ok': True}, post_merge_fn=None, health_fn=lambda p: (health_calls.append(p) or {'ok': True}))
			self.assertEqual((None, None, None), merger._WorktreeMerger__post_merge_checks(None, None))
			self.assertEqual([root], health_calls)
			# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
			# @used-by :meth:`T5.t5()`
			def _fake_suite(_b, _o, *, env_extra=None, **_kw):
				sdir = Path((env_extra or {})[PerTestDurationPlugin.SHARDS_DIR_ENV])
				(sdir / 'w0.json').write_text(json.dumps({'tests/1\u201320/1.py::T1::t1': {'setup': 0.0, 'call': 0.22, 'teardown': 0.0, 'total': 0.22}}), encoding='utf-8')
				return {'cancelled_modules': 0, 'elapsed': 0.22, 'exit_code': 0, 'failed_modules': 0, 'failfast': True, 'module_durations': {'1': 0.22}, 'module_timeout': 300.0, 'ok': True, 'passed_modules': 1, 'results': [], 'runner': 'pytest', 'scheduled_order': ['1\u201320/1.py'], 'skipped_tests': 0, 'tests_dir': tdir.as_posix(), 'timed_out_modules': 0, 'total_modules': 1, 'total_tests': 1, 'workers': 1}
			with patch.object(PytestWorkstealRunner, 'resolve_runner_mode', return_value='pytest'), patch.object(PytestWorkstealRunner, 'run_for_suite', side_effect=_fake_suite), patch('Df.Harness.Tdd.PerTestDurationGate.PerTestDurationGate._PerTestDurationGate__confirm_batch', return_value={'tests/1\u201320/1.py::T1::t1': {'setup': 0.0, 'call': 0.22, 'teardown': 0.0, 'total': 0.22}}), patch.object(SuiteRunner, '_SuiteRunner__emit_receipt'):
				rep = SuiteRunner(tdir, workers=1, slot_budget_fn=lambda req: contextlib.nullcontext({'granted': req})).run()
			self.assertFalse(rep['ok'])
			self.assertEqual('duration_ratchet', rep['failure_stage'])
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		# 2026-12-26 "Dismantle retired selective test caches and test-timings persistence": https://github.com/dmitry-ai/harness/issues/955
		self.assertFalse(hasattr(ParallelRunner, 'save_timings_map'))
		self.assertFalse(hasattr(ParallelRunner, 'load_timings'))
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			tdir = root / 'tests'
			(tdir / '1\u201320').mkdir(parents=True)
			f1 = tdir / '1\u201320/1.py'
			f2 = tdir / '1\u201320/2.py'
			f1.write_text('import unittest\nclass T1(unittest.TestCase):\n\tdef t1(self):\n\t\tself.assertTrue(True)\n', encoding='utf-8')
			f2.write_text('import unittest\nclass T2(unittest.TestCase):\n\tdef t1(self):\n\t\tself.assertTrue(True)\n\tdef t2(self):\n\t\tself.assertEqual(1, 1)\n', encoding='utf-8')
			ordered = ParallelRunner.discover_modules(tdir)
			self.assertEqual([f2.resolve(), f1.resolve()], ordered)
			tp = root / 'test-timings.json'
			fake_py = {'duration_seconds': 0.01, 'exit_code': 0, 'failed_module': None, 'failure_output': '', 'module_durations': {'1': 0.01, '2': 0.01}, 'ok': True, 'passed_modules': 2, 'runner': 'pytest', 'slowest_modules': [], 'summary': 'OK', 'timed_out': False, 'total_modules': 2, 'total_tests': 3, 'valid': True, 'workers': 1}
			with patch.object(PytestWorkstealRunner, 'resolve_runner_mode', return_value='pytest'), patch.object(PytestWorkstealRunner, 'run_for_parallel', return_value=fake_py):
				res = ParallelRunner(tdir, workers=1, timings_file=tp, emit_receipt=False, slot_budget_fn=lambda req: contextlib.nullcontext({'granted': req})).run()
			self.assertTrue(res['ok'])
			self.assertFalse(tp.exists())
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		# 2026-12-26 "Dismantle retired selective test caches and test-timings persistence": https://github.com/dmitry-ai/harness/issues/955
		mods = ('AstDiffImpactSelector', 'AstSymbolHasher', 'LandBootstrapPolicy', 'ModuleSubgraphCache', 'Phase1VerificationCache', 'TestDurationRatchet', 'TestImpactIndex', 'TestImpactRecorder')
		cases = [('scripts/Df/Harness/Git/X.py', f'from Df.Harness.Tdd import {m}\n') for m in mods] + [('scripts/Df/Harness/Git/X.py', s) for s in ("X = 'targeted_bootstrap'\n", "X = 'data/test-timings.json'\n", "X = f'{d}/test-timings.json'\n", "X = 'suite:tier2_live'\n")] + [('scripts/Df/Harness/Git/Phase1VerificationCache.py', 'x = 1\n'), ('scripts/Df/Harness/Tdd/TestImpactRecorder.py', 'x = 1\n'), ('scripts/Df/Harness/Tdd/PerTestDurationGate.py', 'class PerTestDurationGate:\n\tHARD_MAX_TEST_SECONDS = 10.0\n\tMAX_CONFIRM_CANDIDATES = 25\ndef _f():\n\tHARD_MAX_TEST_SECONDS = 0.100\n'), ('scripts/Df/Harness/Tdd/PerTestDurationGate.py', 'class PerTestDurationGate:\n\tHARD_MAX_TEST_SECONDS = 0.100\n\tHARD_MAX_TEST_SECONDS = 0.100 + 9.9\n\tMAX_CONFIRM_CANDIDATES = 25\n')]
		for rel, src in cases:
			self.assertTrue(bool(TestPolicyInvariantSpecification.evaluate_source(src, rel_path=rel)), rel)
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			tdir = root / 'tests'
			(tdir / '1\u201320').mkdir(parents=True)
			runner = LandSuiteRunner(root, 'main', workers=1)
			ok_cov, _, res_cov, cov = runner.run_suite(tdir, anchor_fn=lambda _e: (True, 1, {'ok': True, 'total_tests': 1}, {'valid': False, 'uncovered': ['a.py:f']}))
			self.assertTrue(ok_cov)
			self.assertFalse(cov['valid'])
			self.assertNotIn('failure_stage', res_cov)
	# 2026-12-26 "Enforce zero-pytest duration shards for unittest and fix conftest path order": https://github.com/dmitry-ai/harness/issues/957
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			tdir = root / 'tests'
			(tdir / '1\u201320').mkdir(parents=True)
			mod_p = tdir / '1\u201320/1.py'
			mod_p.write_text('import unittest\nclass T1(unittest.TestCase):\n\tdef t1(self):\n\t\tself.assertTrue(True)\n', encoding='utf-8')
			cmd = ParallelRunner._ParallelRunner__build_worker_cmd(mod_p, tdir, failfast=True, buffer_output=True)
			self.assertIn('Df.Harness.TestRunner.UnittestDurationRunner', cmd)
			# 2026-12-26 "Enforce zero-pytest duration shards for unittest and fix conftest path order": https://github.com/dmitry-ai/harness/issues/957
			# @used-by :meth:`T5.t8()`
			def _fake_ut(_b, _o, *, env_extra=None, **_kw):
				sdir = Path((env_extra or {})[PerTestDurationPlugin.SHARDS_DIR_ENV])
				(sdir / 'u0.json').write_text(json.dumps({'tests/1\u201320/1.py::T1::t1': {'call': 0.22, 'passed': True, 'setup': 0.0, 'teardown': 0.0, 'total': 0.22}}), encoding='utf-8')
				return [{'elapsed': 0.22, 'module': '1\u201320/1.py', 'output': 'Ran 1 test in 0.220s\nOK', 'returncode': 0, 'skipped': 0, 'status': 'passed', 'tests': 1}]
			with patch.object(PytestWorkstealRunner, 'resolve_runner_mode', return_value='unittest'), patch.object(SuiteRunner, '_SuiteRunner__run_unittest_suite', side_effect=_fake_ut), patch('Df.Harness.Tdd.PerTestDurationGate.PerTestDurationGate._PerTestDurationGate__confirm_batch', return_value={'tests/1\u201320/1.py::T1::t1': {'call': 0.22, 'passed': True, 'setup': 0.0, 'teardown': 0.0, 'total': 0.22}}), patch.object(SuiteRunner, '_SuiteRunner__emit_receipt'):
				rep = SuiteRunner(tdir, workers=1, runner='unittest', slot_budget_fn=lambda req: contextlib.nullcontext({'granted': req})).run()
			self.assertFalse(rep['ok'])
			self.assertEqual('duration_ratchet', rep['failure_stage'])
	# 2026-12-26 "Enforce zero-pytest duration shards for unittest and fix conftest path order": https://github.com/dmitry-ai/harness/issues/957
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		s_dir, t_dir = (str(conftest.SCRIPTS_DIR), str(conftest.TESTS_DIR))
		for init_p in ([], [s_dir], [t_dir, s_dir], [t_dir, t_dir, s_dir], ['/x', s_dir], ['/x', t_dir, '/y', s_dir]):
			p = list(init_p)
			conftest.configure_test_environment(sys_path=p, env={})
			self.assertEqual(1, p.count(t_dir), init_p)
			self.assertLess(p.index(s_dir), p.index(t_dir), init_p)
	# 2026-12-26 "Expand TestPolicyInvariantSpecification to allow waivable DEFAULT_ENFORCED test guards": https://github.com/dmitry-ai/harness/issues/982
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		rel = 'scripts/Df/Harness/Aspect/AspectCatalog.py'
		waiv = "class AspectCatalog:\n\t@staticmethod\n\tdef f():\n\t\treturn (AspectSpec(id='code3.test_structure_header', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, ratchet_legacy=False), AspectSpec(id='code4.test_quality_hygiene', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, ratchet_legacy=False), AspectSpec(id='code4.test_sleep_budget', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, ratchet_legacy=False), AspectSpec(id='code4.test_subprocess_guard', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, ratchet_legacy=False))\n"
		hard = waiv.replace('Polarity.DEFAULT_ENFORCED, waivable=True', 'Polarity.HARD_INVARIANT, waivable=False')
		self.assertEqual([], TestPolicyInvariantSpecification.evaluate_source(waiv, rel_path=rel))
		# 2026-12-26 "Enable universal SCOPE-1 waivability across Harness and App aspect registries": https://github.com/dmitry-ai/harness/issues/980
		self.assertTrue(bool(TestPolicyInvariantSpecification.evaluate_source(hard, rel_path=rel)))
		self.assertTrue(bool(TestPolicyInvariantSpecification.evaluate_source(waiv.replace('ratchet_legacy=False', 'ratchet_legacy=True', 1), rel_path=rel)))
		self.assertTrue(bool(TestPolicyInvariantSpecification.evaluate_source(waiv.replace('waivable=True', 'waivable=False', 1), rel_path=rel)))
	# 2026-12-27 "Isolate coverage preflight duration shards in WorktreeRebaseVerifier": https://github.com/dmitry-ai/harness/issues/1025
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			tdir, dur_dir = (root / 'tests', root / 'real_dur')
			t1 = tdir / '1\u201320/1.py'
			t1.parent.mkdir(parents=True)
			t1.write_text('import unittest\n', encoding='utf-8')
			dur_env, seen_pre, seen_post = ({PerTestDurationPlugin.SHARDS_DIR_ENV: str(dur_dir), 'EXTRA_LAND_KEY': '1'}, [], [])
			fake_pr = lambda _td, **kw: (seen_pre.append(dict(kw.get('env_extra') or {})) or SimpleNamespace(run=lambda: {'ok': True}))
			v = WorktreeRebaseVerifier(root, root, 'task/x', 'main', run_tests=True, workers=2)
			# 2026-12-29
			# "Optimize worktree-land verification with single-pass PEP 669 coverage and merge-tree probing":
			# https://github.com/dmitry-ai/harness/issues/1270
			with patch.object(DiffCoverageHook, 'resolve_trace_backend', return_value='sys.settrace'), patch('Df.Harness.Tdd.TestLayoutSpecification.TestLayoutSpecification.discover_test_files', return_value=[t1, *(tdir / f'1\u201320/{i}.py' for i in range(2, 6))]), patch.object(XrefCallerSelector, 'select_preflight_tests', return_value=([t1], True)), patch('Df.Harness.TestRunner.ParallelRunner.ParallelRunner', fake_pr), patch('Df.Harness.Tdd.DiffCoverage.DiffCoverage.evaluate_collected', return_value={'checked_functions': 1, 'uncovered': [], 'valid': True}), patch('agent_tools.parallel_runner.run_parallel_tests', side_effect=lambda *_a, **kw: (seen_post.append(kw.get('env_extra')) or {'ok': True})):
				ok, runs, _, cov = v._WorktreeRebaseVerifier__run_added_cov_suite(tdir, {'scripts/m.py': [{'name': 'f'}]}, dur_env=dur_env)
				v._WorktreeRebaseVerifier__run_preflight_cov(tdir, {'scripts/m.py': [{'name': 'f'}]}, [t1], dur_env=None)
			self.assertTrue(ok and 2 == runs and cov['valid'])
			pre_dir = seen_pre[0].get(PerTestDurationPlugin.SHARDS_DIR_ENV, '')
			self.assertTrue(bool(pre_dir) and str(dur_dir) != pre_dir and '1' == seen_pre[0].get('EXTRA_LAND_KEY'))
			self.assertTrue(bool(seen_pre[1].get(PerTestDurationPlugin.SHARDS_DIR_ENV, '')))
			self.assertEqual(dur_env, seen_post[0])
	# 2026-12-27
	# "Run duration-gated PytestWorkstealRunner workers at normal priority":
	# https://github.com/dmitry-ai/harness/issues/1127
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			tdir = root / 'tests'
			t1 = tdir / '1\u201320/1.py'
			t1.parent.mkdir(parents=True)
			t1.write_text('import unittest\n', encoding='utf-8')
			seen, pr_low, sr_low = ([], [], [])
			fake_exec = lambda _c, _w, _e, **kw: (seen.append(bool(kw.get('low_priority'))) or (0, False, '1 passed in 0.01s\n'))
			with patch.object(PytestWorkstealRunner, '_PytestWorkstealRunner__execute_pytest', side_effect=fake_exec):
				with patch.dict('os.environ', {PerTestDurationPlugin.SHARDS_DIR_ENV: ''}):
					PytestWorkstealRunner(tdir, [t1], workers=2).run()
				with patch.dict('os.environ', {PerTestDurationPlugin.SHARDS_DIR_ENV: str(root / 'outer')}):
					PytestWorkstealRunner(tdir, [t1], workers=2, env_extra={PerTestDurationPlugin.SHARDS_DIR_ENV: str(root / 's')}, low_priority=True).run()
			self.assertEqual([False, True], seen)
			slot = lambda req: contextlib.nullcontext({'granted': req})
			with patch.object(PytestWorkstealRunner, 'resolve_runner_mode', return_value='pytest'), patch.object(PytestWorkstealRunner, 'run_for_parallel', side_effect=lambda *_a, **kw: (pr_low.append(bool(kw.get('low_priority'))) or {'ok': True, 'total_tests': 1})), patch.object(PytestWorkstealRunner, 'run_for_suite', side_effect=lambda *_a, **kw: (sr_low.append(bool(kw.get('low_priority'))) or {'ok': True, 'total_tests': 1, 'results': []})), patch.object(SuiteRunner, '_SuiteRunner__apply_duration_gate', side_effect=lambda _b, _d, r: r), patch.object(SuiteRunner, '_SuiteRunner__emit_receipt'):
				ParallelRunner(tdir, workers=1, emit_receipt=False, slot_budget_fn=slot).run()
				SuiteRunner(tdir, workers=1, slot_budget_fn=slot).run()
			self.assertEqual(([False], [False]), (pr_low, sr_low))
	# 2026-12-29
	# "Enforce try-finally subprocess teardown in WatchdogRunner, PytestWorkstealRunner, and CdpSession":
	# https://github.com/dmitry-ai/harness/issues/1238
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		import Df.Harness.TestRunner.PytestWorkstealRunner as pw_mod
		import Df.Harness.TestRunner.WatchdogRunner as wd_mod
		mk_p = lambda: MagicMock(poll=lambda: None, wait=lambda **_k: (_ for _ in ()).throw(wd_mod.subprocess.TimeoutExpired('x', 1)))
		with tempfile.TemporaryDirectory() as td:
			with patch.object(wd_mod.subprocess, 'Popen', side_effect=lambda *_a, **_k: mk_p()), patch.object(wd_mod.time, 'sleep', side_effect=KeyboardInterrupt), patch.object(ProcessTree, 'kill') as k1:
				with self.assertRaises(KeyboardInterrupt):
					WatchdogRunner(['python', '-V'], timeout=5.0, cwd=td, env={}).run()
				self.assertGreaterEqual(k1.call_count, 1)
			p_hang = mk_p()
			with patch.object(wd_mod.subprocess, 'Popen', return_value=p_hang), patch.object(wd_mod.time, 'monotonic', side_effect=[0.0, 10.0, 10.0]), patch.object(ProcessTree, 'kill'):
				res = WatchdogRunner(['python', '-V'], timeout=1.0, cwd=td, env={}).run()
				self.assertTrue(res['timed_out'] and 124 == res['exit_code'] and (not p_hang.__enter__.called))
			t1 = Path(td) / 'tests/1\u201320/1.py'
			t1.parent.mkdir(parents=True)
			with patch('Df.Harness.TestRunner.PytestWorkstealRunner.subprocess.Popen', return_value=mk_p()), patch.object(pw_mod.time, 'sleep', side_effect=KeyboardInterrupt), patch.object(ProcessTree, 'kill') as k2:
				with self.assertRaises(KeyboardInterrupt):
					PytestWorkstealRunner(Path(td) / 'tests', [t1], workers=1, timeout=5.0).run()
				self.assertEqual(1, k2.call_count)
	# 2026-12-29
	# "Enforce try-finally subprocess teardown in WatchdogRunner, PytestWorkstealRunner, and CdpSession":
	# https://github.com/dmitry-ai/harness/issues/1238
	# @used-by :mod:`unittest`
	def t14(self) -> None:
		import Df.Harness.Text.Browser.CdpSession as cdp_mod
		closed: list[str] = []
		fake_s = lambda n: SimpleNamespace(closed=False, close=lambda: closed.append(n), flush=lambda: None, read=lambda: '', readline=lambda: '{bad-json', write=lambda _x: None)
		proc = MagicMock(poll=lambda: None, stdin=fake_s('in'), stdout=fake_s('out'), stderr=fake_s('err'), wait=lambda **_k: (_ for _ in ()).throw(cdp_mod.subprocess.TimeoutExpired('x', 1)))
		with patch.object(cdp_mod, 'dfh_node_binary', return_value='node'), patch.object(cdp_mod.subprocess, 'Popen', return_value=proc) as popen, patch.object(ProcessTree, 'kill', side_effect=OSError('kill failed')):
			with self.assertRaises(OSError):
				CdpSession('ws://127.0.0.1:9222').__enter__()
			for k, v in ProcessTree.normal_popen_kwargs().items():
				self.assertEqual(v, popen.call_args.kwargs.get(k))
			self.assertEqual(['in', 'out', 'err'], closed)
	# 2026-12-29
	# "Enforce cross-process liveness invariants on landing and test-runner changes":
	# https://github.com/dmitry-ai/harness/issues/1249
	# @used-by :mod:`unittest`
	def t15(self) -> None:
		ws_rel, wq_rel = ('scripts/Df/Harness/TestRunner/WorkerSemaphore.py', 'scripts/Df/Harness/TestRunner/WorkerSlotQueue.py')
		ok_ws = "class WorkerSemaphore:\n\t@staticmethod\n\tdef full_suite_slot():\n\t\tyield {'owner': 'nested-worker', 'reserved': False}\n\t@staticmethod\n\tdef slot_budget():\n\t\tdef _ctx():\n\t\t\tyield {'owner': 'nested-worker', 'reserved': False}\n\t\treturn _ctx()\n"
		bad_ws1 = "class WorkerSemaphore:\n\tdef acquire(self):\n\t\treturn {'granted': 1, 'owner': 'fallback', 'reserved': False}\n"
		bad_ws2 = "class WorkerSemaphore:\n\t@staticmethod\n\tdef slot_budget():\n\t\treturn {'owner': 'other', 'reserved': False}\n"
		bad_wq = "class WorkerSlotQueue:\n\tdef acquire_slots(self):\n\t\treturn {'owner': 'nested-worker', 'reserved': False}\n"
		ok_wq = "class WorkerSlotQueue:\n\tdef acquire_slots(self):\n\t\treturn {'owner': 'w1', 'reserved': True}\n"
		self.assertEqual([], TestPolicyInvariantSpecification.evaluate_source(ok_ws, rel_path=ws_rel))
		self.assertEqual([], TestPolicyInvariantSpecification.evaluate_source(ok_wq, rel_path=wq_rel))
		for rel, src in ((ws_rel, bad_ws1), (ws_rel, bad_ws2), (wq_rel, bad_wq)):
			self.assertTrue(bool(TestPolicyInvariantSpecification.evaluate_source(src, rel_path=rel)), rel)
	# 2026-12-29
	# "Enforce cross-process liveness invariants on landing and test-runner changes":
	# https://github.com/dmitry-ai/harness/issues/1249
	# @used-by :mod:`unittest`
	def t16(self) -> None:
		dg_rel = 'scripts/Df/Harness/Tdd/PerTestDurationGate.py'
		lg_rel = 'scripts/Df/Harness/Git/LandAttemptLedger.py'
		es_rel = 'scripts/Df/Harness/Git/LandTimeoutEscalationSpecification.py'
		ok_dg = 'class PerTestDurationGate:\n\tHARD_MAX_TEST_SECONDS = 0.100\n\tMAX_CONFIRM_CANDIDATES = 25\n\tdef c(self):\n\t\treturn WorkerSemaphore.exclusive_barrier()\n'
		bad_dg = 'class PerTestDurationGate:\n\tHARD_MAX_TEST_SECONDS = 0.100\n\tMAX_CONFIRM_CANDIDATES = 25\n\tdef c(self):\n\t\treturn None\n'
		ok_lg = "class LandAttemptLedger:\n\t__TEST_STAGES = frozenset({'', 'duration_ratchet', 'tests'})\n"
		bad_lg = "class LandAttemptLedger:\n\t__TEST_STAGES = frozenset({'', 'tests'})\n"
		ok_es = "class LandTimeoutEscalationSpecification:\n\t__SKIP_RECORD_STAGES = frozenset({'lease_timeout', 'queued_pending', 'worker_slot_timeout'})\n\t__TRACKED_TEST_STAGES = frozenset({'', 'duration_ratchet', 'tests'})\n"
		bad_es1 = ok_es.replace("'duration_ratchet', ", '')
		bad_es2 = ok_es.replace("'queued_pending', ", '')
		self.assertEqual([], TestPolicyInvariantSpecification.evaluate_source(ok_dg, rel_path=dg_rel))
		self.assertEqual([], TestPolicyInvariantSpecification.evaluate_source(ok_lg, rel_path=lg_rel))
		self.assertEqual([], TestPolicyInvariantSpecification.evaluate_source(ok_es, rel_path=es_rel))
		for rel, src in ((dg_rel, bad_dg), (lg_rel, bad_lg), (es_rel, bad_es1), (es_rel, bad_es2)):
			self.assertTrue(bool(TestPolicyInvariantSpecification.evaluate_source(src, rel_path=rel)), rel)