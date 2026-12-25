# 2026-12-25 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.Runtime.CanaryProbeScripts import CanaryProbeScripts
from Df.Harness.Tdd.AstDiffImpactSelector import AstDiffImpactSelector
from Df.Harness.Tdd.DiffCoverage import DiffCoverage
from Df.Harness.Tdd.RatchetGuard import RatchetGuard
from Df.Harness.Tdd.TestImpactIndex import TestImpactIndex
from Df.Harness.Tdd.TestLayoutSpecification import TestLayoutSpecification
from Df.Harness.TestRunner.PytestWorkstealRunner import PytestWorkstealRunner
from Df.Harness.Xref.Python.Graph import Graph
from Df.Harness.Xref.Python.Model import Model
from git_fixture_cache import FakeClock
import os
import tempfile
import unittest
# 2026-12-25 "Remove legacy subprocess tests while preserving conftest and git_fixture_cache": https://github.com/dmitry-ai/harness/issues/941
# 2026-12-25 "Enforce Journal-mirrored numbered test layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/942
class T1(unittest.TestCase):
	# 2026-12-25 "Enforce Journal-mirrored numbered test layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/942
	# @used-by :meth:`T1.t2()`
	# @used-by :meth:`T1.t3()`
	@staticmethod
	def _seed_layout(root: Path) -> Path:
		(root / 'scripts').mkdir(parents=True, exist_ok=True)
		num_f = root / 'tests/1\u201320/1.py'
		num_f.parent.mkdir(parents=True, exist_ok=True)
		num_f.write_text('import unittest\nclass T1(unittest.TestCase):\n\tdef t1(self):\n\t\tself.assertTrue(True)\n', encoding='utf-8')
		(root / 'tests/test_legacy.py').write_text('import unittest\n', encoding='utf-8')
		live_f = root / 'tests/live/test_live_x.py'
		live_f.parent.mkdir(parents=True, exist_ok=True)
		live_f.write_text('import unittest\n', encoding='utf-8')
		return num_f
	# 2026-12-25 "Remove legacy subprocess tests while preserving conftest and git_fixture_cache": https://github.com/dmitry-ai/harness/issues/941
	# 2026-12-25 "Enforce Journal-mirrored numbered test layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/942
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		clock = FakeClock(100.0)
		self.assertEqual(100.0, clock.time())
		self.assertEqual(105.0, clock.advance(5.0))
		clock.sleep(0.01)
		self.assertEqual([0.01], clock.sleeps)
		self.assertEqual(105.01, clock.monotonic())
		loader = unittest.TestLoader()
		self.assertEqual(['t1', 't2', 't3', 't4', 't5'], loader.getTestCaseNames(T1))
		loader.testNamePatterns = ['*t2*']
		self.assertEqual(['t2'], loader.getTestCaseNames(T1))
	# 2026-12-25 "Enforce Journal-mirrored numbered test layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/942
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		self.assertEqual('T[1-9]*', TestLayoutSpecification.PYTEST_CLASSES_GLOB)
		self.assertEqual('[1-9]*.py', TestLayoutSpecification.PYTEST_FILES_GLOB)
		self.assertEqual('t[1-9]*', TestLayoutSpecification.PYTEST_FUNCTIONS_GLOB)
		self.assertTrue(TestLayoutSpecification.is_test_method_name('t1'))
		self.assertTrue(TestLayoutSpecification.is_test_method_name('t12'))
		self.assertFalse(TestLayoutSpecification.is_test_method_name('t0'))
		self.assertFalse(TestLayoutSpecification.is_test_method_name('test_1'))
		self.assertTrue(TestLayoutSpecification.is_test_class_name('T1'))
		self.assertFalse(TestLayoutSpecification.is_test_class_name('T0'))
		self.assertTrue(TestLayoutSpecification.is_helper_method_name('_seed_layout'))
		self.assertTrue(TestLayoutSpecification.is_helper_method_name('__build'))
		self.assertFalse(TestLayoutSpecification.is_helper_method_name('__init__'))
		self.assertTrue(TestLayoutSpecification.is_valid_method_name('_seed_layout'))
		self.assertFalse(TestLayoutSpecification.is_valid_method_name('helper'))
		self.assertTrue(TestLayoutSpecification.is_numbered_test_method('T1', 't1', 'tests/1\u201320/1.py'))
		self.assertFalse(TestLayoutSpecification.is_numbered_test_method('T2', 't1', 'tests/1\u201320/1.py'))
		self.assertFalse(TestLayoutSpecification.is_numbered_test_method('T1', '_seed_layout', 'tests/1\u201320/1.py'))
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			num_f = T1._seed_layout(root)
			tdir = root / 'tests'
			self.assertEqual([num_f.resolve()], TestLayoutSpecification.discover_test_files(tdir))
			self.assertEqual([num_f.resolve()], TestLayoutSpecification.discover_test_files(tdir, include_live=True))
			self.assertEqual([num_f.resolve()], TestLayoutSpecification.discover_test_files(tdir, pattern='[1-9]*.py'))
			(tdir / 'test_legacy.py').unlink()
			self.assertFalse(TestLayoutSpecification.can_collapse_pytest_dir(tdir, [num_f]))
			(tdir / 'live/test_live_x.py').unlink()
			self.assertTrue(TestLayoutSpecification.can_collapse_pytest_dir(tdir, [num_f]))
			self.assertTrue(TestLayoutSpecification.is_discoverable_test_rel('tests/1\u201320/1.py'))
			self.assertFalse(TestLayoutSpecification.is_discoverable_test_rel('tests/test_legacy.py'))
			self.assertFalse(TestLayoutSpecification.is_discoverable_test_rel('tests/live/test_live_x.py', include_live=True))
			self.assertEqual(('tier1', '1\u201320/1.py'), TestLayoutSpecification.classify_land_test_rel('tests/1\u201320/1.py'))
			self.assertIsNone(TestLayoutSpecification.classify_land_test_rel('tests/test_legacy.py'))
			self.assertEqual(num_f.resolve(), TestLayoutSpecification.resolve_xref_test_target(tdir, ['1\u201320', '1', 'T1', 't1']))
			self.assertIsNone(TestLayoutSpecification.resolve_xref_test_target(tdir, ['test_legacy']))
			pp_entries = TestLayoutSpecification.unittest_pythonpath(tdir).split(os.pathsep)
			self.assertLess(pp_entries.index(str(root / 'scripts')), pp_entries.index(str(tdir)))
	# 2026-12-25 "Enforce Journal-mirrored numbered test layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/942
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			num_f = T1._seed_layout(root)
			cmd = PytestWorkstealRunner._PytestWorkstealRunner__build_pytest_cmd([num_f], workers=1, failfast=True, tests_dir=root / 'tests', run_cwd=root)
			self.assertIn('python_classes=T[1-9]*', cmd)
			self.assertIn('python_files=[1-9]*.py', cmd)
			self.assertIn('python_functions=t[1-9]*', cmd)
			self.assertFalse(any((a.startswith('--ignore=') for a in cmd)))
			cov_cmd = DiffCoverage._DiffCoverage__pytest_argv([num_f], workers=1)
			self.assertIn('python_classes=T[1-9]*', cov_cmd)
			self.assertIn('python_files=[1-9]*.py', cov_cmd)
			self.assertIn('python_functions=t[1-9]*', cov_cmd)
	# 2026-12-25 "Enforce Journal-mirrored numbered test layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/942
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			for idx in (1, 2, 3):
				tf = base / f'tests/1\u201320/{idx}.py'
				tf.parent.mkdir(parents=True, exist_ok=True)
				tf.write_text(f'import unittest\nclass T{idx}(unittest.TestCase):\n\tdef t1(self):\n\t\tself.assertEqual({idx}, {idx})\n', encoding='utf-8')
			idx_p = base / 'idx.json'
			TestImpactIndex.save(idx_p, {'anchor_commit_sha': 'a' * 40, 'aspect_to_tests': {'sym:scripts/m.py::f': ['tests/1\u201320/1.py']}, 'selective_commits_since_anchor': 0})
			# @used-by :meth:`T1.t4()`
			def _fake_read(_gate: object, args: list[str], **_kw: object) -> SimpleNamespace:
				cmd = args[0] if args else ''
				out = b'M\x00tests/1\xe2\x80\x9320/1.py\x00' if 'diff' == cmd else (b'a' * 40 if 'rev-parse' == cmd else b'')
				return SimpleNamespace(returncode=0, stdout=out)
			with patch.object(RepoGate, 'run_read', _fake_read):
				plan = AstDiffImpactSelector.select(base, 'main', index_path=idx_p)
			self.assertEqual('impact_subset', plan.mode)
			self.assertIsNone(plan.fallback_reason)
			self.assertEqual(('1\u201320/1.py',), plan.tier1_modules)
			self.assertEqual((), plan.live_modules)
			# @used-by :meth:`T1.t4()`
			def _fake_bad(_gate: object, args: list[str], **_kw: object) -> SimpleNamespace:
				cmd = args[0] if args else ''
				out = b'M\x00tests/foo/tests/1\xe2\x80\x9320/1.py\x00' if 'diff' == cmd else (b'a' * 40 if 'rev-parse' == cmd else b'')
				return SimpleNamespace(returncode=0, stdout=out)
			with patch.object(RepoGate, 'run_read', _fake_bad):
				bad_plan = AstDiffImpactSelector.select(base, 'main', index_path=idx_p)
			self.assertEqual('global_infra_changed', bad_plan.fallback_reason)
	# 2026-12-25 "Enforce Journal-mirrored numbered test layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/942
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		old_src = 'import unittest\nclass T1(unittest.TestCase):\n\tdef t1(self) -> None:\n\t\tself.assertTrue(True)\n'
		new_src = 'import unittest\nclass T1(unittest.TestCase):\n\tpass\n'
		errs = RatchetGuard('tests/1\u201320/1.py', old_src, new_src).check()
		self.assertTrue(any(('Existing test definition deleted' in e for e in errs)))
		self.assertFalse(RatchetGuard.is_wildcard_target('tests/1\u201320/1.py'))
		self.assertFalse(RatchetGuard.is_wildcard_target('1\u201320/1'))
		self.assertTrue(RatchetGuard.is_wildcard_target('1'))
		self.assertTrue(RatchetGuard.match_target('1\u201320/1', 'tests/1\u201320/1.py'))
		self.assertTrue(RatchetGuard.match_target('tests/1\u201320/1', 'tests/1\u201320/1.py'))
		self.assertFalse(RatchetGuard.match_target('1\u201320/2', 'tests/1\u201320/1.py'))
		parsed = RatchetGuard.parse_ratchet_ok_lines('RATCHET-OK: tests/1\u201320/1.py \u2014 User authorized numbered test contract migration\nRATCHET-OK: 1\u201320/1 \u2013 User authorized numbered test contract migration\nRATCHET-OK: 1\u201320/1: User authorized numbered test contract migration')
		self.assertEqual(['tests/1\u201320/1.py', '1\u201320/1', '1\u201320/1'], [t for t, _ in parsed])
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			tf = root / 'tests/1\u201320/1.py'
			tf.parent.mkdir(parents=True, exist_ok=True)
			tf.write_text('import unittest\nclass T1(unittest.TestCase):\n\tdef _helper(self):\n\t\treturn 1\n\tdef t1(self):\n\t\tself.assertEqual(1, self._helper())\n', encoding='utf-8')
			edges = Graph(Model(root).build_repo_index()).build()
			self.assertIn(('unittest', 'mod'), edges.get('1\u201320.1.T1.t1', set()))
			self.assertIn(('1\u201320.1.T1.t1', 'meth'), edges.get('1\u201320.1.T1._helper', set()))
		self.assertIn(r'tests/1\u201320/1.py', CanaryProbeScripts.CANARY_PROBE)
		self.assertNotIn('test_canary.py', CanaryProbeScripts.CANARY_PROBE)
		self.assertIn(r'tests/1\u201320/1.py', CanaryProbeScripts.LARGE_CANARY_PROBE)
		self.assertNotIn('test_canary.py', CanaryProbeScripts.LARGE_CANARY_PROBE)