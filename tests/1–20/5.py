# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Harness.Aspect.Checks.StagedGatePolicyCheck import StagedGatePolicyCheck
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Gate.TestPolicyInvariantSpecification import TestPolicyInvariantSpecification
from Df.Harness.Git.LandSuiteRunner import LandSuiteRunner
from Df.Harness.Git.WorktreeMerger import WorktreeMerger
from Df.Harness.Receipt.PerTestDurationPlugin import PerTestDurationPlugin
from Df.Harness.Tdd.AstDiffImpactSelector import AstDiffImpactSelector
from Df.Harness.Tdd.ModuleSubgraphCache import ModuleSubgraphCache
from Df.Harness.Tdd.OutcomeParser import OutcomeParser
from Df.Harness.Tdd.TestImpactIndex import TestImpactIndex
from Df.Harness.TestRunner.PytestWorkstealRunner import PytestWorkstealRunner
from Df.Harness.TestRunner.SuiteRunner import SuiteRunner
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
			('scripts/Df/Harness/Aspect/Checks/TestSleepBudgetCheck.py', 'class TestSleepBudgetCheck:\n\tMAX_SLEEP_SECONDS = 0.05\n'),
			('scripts/Df/Harness/lib/code_size_ops.py', 'TEST_FUNC_SLOC_LIMIT = 40\nTEST_MCCABE_LIMIT = 8\n'),
			('scripts/Df/Harness/lib/code_size_ops.py', 'TEST_FUNC_SLOC_LIMIT = 20\nTEST_MCCABE_LIMIT = 12\n'),
		)
		for rel, src in bad_cases:
			with self.subTest(rel=rel):
				self.assertTrue(bool(TestPolicyInvariantSpecification.evaluate_source(src, rel_path=rel)), rel)
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		bad_cat = "class AspectCatalog:\n\t@staticmethod\n\tdef f():\n\t\treturn (AspectSpec(id='code4.test_subprocess_guard', polarity=Polarity.HARD_INVARIANT, waivable=True, ratchet_legacy=False),)\n"
		self.assertTrue(bool(TestPolicyInvariantSpecification.evaluate_source(bad_cat, rel_path='scripts/Df/Harness/Aspect/AspectCatalog.py')))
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
			runner = LandSuiteRunner(root, root, 'main', workers=1)
			sel = AstDiffImpactSelector.Plan(mode='full_anchor', fallback_reason='force_full_anchor', tier1_modules=(), live_modules=(), run_live_tier=False, changed_aspects=(), impact_proof_sha256='b' * 64, browser_subgraph_sha256='')
			# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
			# @used-by :meth:`T5.t4()`
			def _fake_anchor(env: dict[str, str] | None, _mods=None):
				sdir = Path((env or {})[PerTestDurationPlugin.SHARDS_DIR_ENV])
				(sdir / 'w0.json').write_text(json.dumps({'tests/1\u201320/1.py::T1::t1': {'setup': 0.0, 'call': 0.25, 'teardown': 0.0, 'total': 0.25}}), encoding='utf-8')
				return (True, 1, {'ok': True, 'total_tests': 1, 'module_durations': {'1': 0.25}}, {'valid': True})
			with patch('Df.Harness.Tdd.PerTestDurationGate.PerTestDurationGate._PerTestDurationGate__confirm_batch', return_value={'tests/1\u201320/1.py::T1::t1': {'setup': 0.0, 'call': 0.25, 'teardown': 0.0, 'total': 0.25}}):
				ok, _, res, _ = runner.run_suite(tdir, selection=sel, added={}, timings_path=None, anchor_fn=_fake_anchor)
			self.assertFalse(ok)
			self.assertEqual('duration_ratchet', res['failure_stage'])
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
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			tdir, cdir = (root / 'tests', root / 'cache')
			(tdir / '1\u201320').mkdir(parents=True)
			(root / 'scripts').mkdir()
			(root / 'scripts/a.py').write_text('def f():\n\treturn 1\n', encoding='utf-8')
			cdir.mkdir(parents=True)
			tf = tdir / '1\u201320/1.py'
			tf.write_text('import unittest\nclass T1(unittest.TestCase):\n\tdef t1(self):\n\t\tself.assertTrue(True)\n', encoding='utf-8')
			cache_p = cdir / 'module-verify-cache.json'
			idx = {'anchor_commit_sha': 'a' * 40, 'aspect_to_tests': {'sym:scripts/a.py::f': ['tests/1\u201320/1.py']}}
			unc, keys, hits = ModuleSubgraphCache.partition_modules(root, tdir, [tf], index_data=idx, cache_path=cache_p)
			self.assertEqual(([tf], 0), (unc, hits))
			ModuleSubgraphCache.record_passed(cache_p, ['1'], keys)
			unc2, _, hits2 = ModuleSubgraphCache.partition_modules(root, tdir, [tf], index_data=idx, cache_path=cache_p)
			self.assertEqual(([], 1), (unc2, hits2))
			merged = TestImpactIndex.merge_incremental_shards(idx, None, repo_root=root, anchor_commit_sha='b' * 40, refreshed_stems=set(), active_t1_stems={'1'})
			self.assertEqual('b' * 40, merged['anchor_commit_sha'])
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		for rel, src in (('scripts/Df/Harness/Git/X.py', 'from Df.Harness.Git import LandBootstrapPolicy\n'), ('scripts/Df/Harness/Git/X.py', 'from Df.Harness.Tdd import TestDurationRatchet\n'), ('scripts/Df/Harness/Tdd/PerTestDurationGate.py', 'class PerTestDurationGate:\n\tHARD_MAX_TEST_SECONDS = 10.0\n\tMAX_CONFIRM_CANDIDATES = 25\ndef _f():\n\tHARD_MAX_TEST_SECONDS = 0.100\n'), ('scripts/Df/Harness/Tdd/PerTestDurationGate.py', 'class PerTestDurationGate:\n\tHARD_MAX_TEST_SECONDS = 0.100\n\tHARD_MAX_TEST_SECONDS = 0.100 + 9.9\n\tMAX_CONFIRM_CANDIDATES = 25\n')):
			self.assertTrue(bool(TestPolicyInvariantSpecification.evaluate_source(src, rel_path=rel)), rel)
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			tdir = root / 'tests'
			(tdir / '1\u201320').mkdir(parents=True)
			runner = LandSuiteRunner(root, root, 'main', workers=1)
			sel = AstDiffImpactSelector.Plan(mode='full_anchor', fallback_reason='force_full_anchor', tier1_modules=(), live_modules=(), run_live_tier=False, changed_aspects=(), impact_proof_sha256='b' * 64, browser_subgraph_sha256='')
			ok_cov, _, res_cov, cov = runner.run_suite(tdir, selection=sel, added={'a.py': []}, timings_path=None, anchor_fn=lambda _e, _m=None: (True, 1, {'ok': True, 'total_tests': 1}, {'valid': False, 'uncovered': ['a.py:f']}))
			self.assertTrue(ok_cov)
			self.assertFalse(cov['valid'])
			self.assertNotIn('failure_stage', res_cov)
			merged_live = LandSuiteRunner._LandSuiteRunner__merge_live_result({'ok': True, 'total_tests': 1, 'module_durations': {'1': 0.01}}, {'ok': True, 'total_tests': 2, 'phase1_cached': True})
			self.assertEqual(2, merged_live['cached_live_tests'])