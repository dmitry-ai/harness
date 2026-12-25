# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Prevent CodeClassifier from misclassifying production Specification modules as test files":
# https://github.com/dmitry-ai/harness/issues/493
from __future__ import annotations
from pathlib import Path
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
# 2026-12-25 "Implement Journal-mirrored numbered test bucket layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/934
from Df.Harness.Git.LandBootstrapPolicy import LandBootstrapPolicy
from Df.Harness.Git.WorktreeRebaseVerifier import WorktreeRebaseVerifier
from Df.Harness.Tdd.CodeClassifier import CodeClassifier
from Df.Harness.Tdd.DiffCoverage import DiffCoverage
from Df.Harness.Tdd.TestLayoutSpecification import TestLayoutSpecification
from Df.Harness.TestRunner.ParallelRunner import ParallelRunner
from Df.Harness.TestRunner.PytestWorkstealRunner import PytestWorkstealRunner
from Df.Harness.TestRunner.SuiteRunner import SuiteRunner
from git_fixture_cache import clone_template_git_repo, fast_git_commit
class CodeClassifierPythonSpecTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_python_production_camel_spec_modules_classify_as_production(self) -> None:
		for rel in (
			'scripts/Df/Harness/Arch/FindingScopeSpec.py',
			'scripts/Df/Harness/Aspect/AspectSpec.py',
			'src/pkg/DomainSpecs.py',
		):
			self.assertEqual('production', CodeClassifier(rel).classify(), rel)
			self.assertFalse(CodeClassifier.is_test_file(rel), rel)
	# @used-by :mod:`unittest`
	def test_02_actual_test_files_across_languages_remain_test(self) -> None:
		for rel in (
			'tests/FindingScopeSpec.py',
			'spec/AspectSpec.py',
			'scripts/foo_spec.py',
			'src/foo.spec.ts',
			'tests/test_foo.py',
			'FooTest.java',
			'FooSpec.scala',
			'scripts/FooTest.py',
		):
			self.assertEqual('test', CodeClassifier(rel).classify(), rel)
			self.assertTrue(CodeClassifier.is_test_file(rel), rel)
	# 2026-12-25 "Implement Journal-mirrored numbered test bucket layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/934
	# @used-by :mod:`unittest`
	def test_03_test_layout_specification_validates_journal_buckets_and_helpers(self) -> None:
		self.assertEqual('Test* T[1-9]*', TestLayoutSpecification.PYTEST_CLASSES_GLOB)
		self.assertEqual('1\u201320', TestLayoutSpecification.bucket_for_number(1))
		self.assertEqual('1\u201320', TestLayoutSpecification.bucket_for_number(20))
		self.assertEqual('21\u201340', TestLayoutSpecification.bucket_for_number(21))
		self.assertEqual('T1', TestLayoutSpecification.expected_class_name(1))
		with self.assertRaises(ValueError):
			TestLayoutSpecification.bucket_for_number(0)
		self.assertTrue(TestLayoutSpecification.is_valid_bucket_pair('1\u201320', '1'))
		self.assertTrue(TestLayoutSpecification.is_valid_bucket_pair('21\u201340', '40'))
		for bad_b, bad_s in (('0\u201320', '1'), ('1-20', '1'), ('1\u201320', '21'), ('1\u201320', '01'), ('2\u201321', '2')):
			self.assertFalse(TestLayoutSpecification.is_valid_bucket_pair(bad_b, bad_s), (bad_b, bad_s))
		self.assertEqual(('1\u201320', 1), TestLayoutSpecification.parse_numbered_rel('tests/1\u201320/1.py'))
		self.assertIsNone(TestLayoutSpecification.parse_numbered_rel('tests/0\u201320/1.py'))
		self.assertTrue(TestLayoutSpecification.is_discoverable_test_rel('tests/1\u201320/1.py'))
		self.assertTrue(TestLayoutSpecification.is_discoverable_test_rel('tests/test_legacy.py'))
		self.assertFalse(TestLayoutSpecification.is_discoverable_test_rel('tests/git_fixture_cache.py'))
		self.assertFalse(TestLayoutSpecification.is_discoverable_test_rel(''))
		for h_name in ('git_fixture_cache.py', 'historical_admission_base.py', 'problem_report_fixtures.py', 'turn_completion_bases.py'):
			self.assertIn(h_name, CodeClassifier.TEST_HELPER_FILENAMES)
			self.assertTrue(CodeClassifier.is_test_file(f'tests/{h_name}'))
	# 2026-12-25 "Implement Journal-mirrored numbered test bucket layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/934
	# @used-by :mod:`unittest`
	def test_04_runners_bootstrap_diff_cov_and_xref_verifier_discover_numbered_buckets(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			tdir = root / 'tests'
			b1, live, bad = (tdir / '1\u201320', tdir / 'live', tdir / '0\u201320')
			for d in (b1, live, bad, root / 'scripts'):
				d.mkdir(parents=True)
			f1, f_leg, f_live = (b1 / '1.py', tdir / 'test_alpha.py', live / 'test_live_x.py')
			for fp in (f1, f_leg, f_live, bad / '1.py', tdir / 'git_fixture_cache.py'):
				fp.write_text('import unittest\nclass T1(unittest.TestCase):\n\tdef test_ok(self):\n\t\tself.assertTrue(True)\n', encoding='utf-8')
			self.assertTrue(TestLayoutSpecification.has_discoverable_tests(tdir))
			self.assertEqual([f1, f_leg], TestLayoutSpecification.discover_test_files(tdir))
			self.assertEqual([f1, f_live, f_leg], sorted(TestLayoutSpecification.discover_test_files(tdir, include_live=True)))
			self.assertEqual([f_leg], TestLayoutSpecification.discover_test_files(tdir, pattern='test_a*.py'))
			self.assertEqual({'1', 'test_alpha'}, {p.stem for p in ParallelRunner.discover_modules(tdir)})
			self.assertEqual([f1], ParallelRunner.discover_modules(tdir, modules=['1\u201320/1.py']))
			resolved_base, s_mods = SuiteRunner.discover_modules(root, modules=['1'])
			self.assertEqual((tdir, [f1]), (resolved_base, s_mods))
			self.assertEqual(tdir, SuiteRunner.discover_modules(tdir)[0])
			self.assertTrue(TestLayoutSpecification.matches_module_filters(f1, tdir, None))
			cmd = PytestWorkstealRunner._PytestWorkstealRunner__build_pytest_cmd([f1, f_leg], workers=1, failfast=True, tests_dir=tdir, run_cwd=root)
			self.assertIn(f'python_files={TestLayoutSpecification.PYTEST_FILES_GLOB}', cmd)
			self.assertIn('tests/1\u201320/1.py', cmd)
			self.assertNotIn('tests', cmd)
			self.assertIn(f'python_classes={TestLayoutSpecification.PYTEST_CLASSES_GLOB}', DiffCoverage._DiffCoverage__pytest_argv([f1], workers=1))
			plan = LandBootstrapPolicy.select_plan(root, 'main', diff_entries=[('A', 'tests/1\u201320/1.py', None), ('M', 'tests/test_alpha.py', None), ('M', 'tests/git_fixture_cache.py', None), ('M', 'tests/live/test_live_x.py', None)])
			self.assertEqual(('1\u201320/1.py', 'test_alpha.py'), plan.tier1_modules)
			self.assertEqual(('test_live_x.py',), plan.live_modules)
			self.assertEqual([f1, f_live, f_leg], sorted(DiffCoverage.select_targeted_test_modules(root, ['scripts/a.py'])))
			wrv = WorktreeRebaseVerifier(root, root, 'task/x', 'main', run_tests=False, workers=1)
			self.assertEqual(('test', f1), wrv._WorktreeRebaseVerifier__resolve_xref_target(tdir, ':meth:`1\u201320.1.T1.test_ok()`', root / 'scripts/a.py'))
			self.assertEqual(('test', f_leg), wrv._WorktreeRebaseVerifier__resolve_xref_target(tdir, ':meth:`test_alpha.T1.test_ok()`', root / 'scripts/a.py'))
			self.assertEqual('1\u201320/1.py', TestLayoutSpecification.module_selector(f1, tdir))
			self.assertFalse(TestLayoutSpecification.is_live_test_path(f1, tdir))
			self.assertTrue(TestLayoutSpecification.is_live_test_path(f_live, tdir))
	# 2026-12-25 "Implement Journal-mirrored numbered test bucket layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/934
	# @used-by :mod:`unittest`
	def test_05_bucket_root_collapse_guard_unittest_fallback_and_unquoted_git_paths(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			clone_template_git_repo(repo)
			fast_git_commit(repo, {'readme.txt': 'init\n'}, message='init')
			tdir, b1, bad = (repo / 'tests', repo / 'tests/1\u201320', repo / 'tests/0\u201320')
			for d in (b1, bad, repo / 'scripts'):
				d.mkdir(parents=True, exist_ok=True)
			f1 = b1 / '1.py'
			body = 'import unittest\nclass T1(unittest.TestCase):\n\tdef test_ok(self) -> None:\n\t\tself.assertTrue(True)\n'
			f1.write_text(body, encoding='utf-8')
			(bad / '1.py').write_text(body, encoding='utf-8')
			self.assertEqual([f1], TestLayoutSpecification.discover_test_files(b1))
			self.assertEqual(repo, TestLayoutSpecification.resolve_repo_root(b1))
			self.assertEqual(repo, TestLayoutSpecification.resolve_repo_root(tdir))
			self.assertFalse(TestLayoutSpecification.can_collapse_pytest_dir(tdir, [f1]))
			(bad / '1.py').unlink()
			self.assertTrue(TestLayoutSpecification.can_collapse_pytest_dir(tdir, [f1]))
			pp = TestLayoutSpecification.unittest_pythonpath(b1)
			self.assertIn(str(tdir), pp)
			self.assertIn(str(repo / 'scripts'), pp)
			fast_git_commit(repo, {'tests/1\u201320/1.py': body}, branch='task/q', message='en-dash')
			self.assertIn('tests/1\u201320/1.py', DiffCoverage._DiffCoverage__changed_py_files(repo, base_ref='main', include_working_tree=False))
if '__main__' == __name__:
	unittest.main()