# 2026-12-25 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
# 2026-12-26 "Migrate remaining per-file git show callers to GitBatchBlobReader": https://github.com/dmitry-ai/harness/issues/961
from Df.Core.Git.GitBatchBlobReader import GitBatchBlobReader
# 2026-12-25 "Emit repo-relative nodeids instead of invalid Sphinx roles for numbered tests": https://github.com/dmitry-ai/harness/issues/944
from Df.Harness.Git.BatchWorktreeLander import BatchWorktreeLander
# 2026-12-26 "Dismantle retired selective test caches and test-timings persistence": https://github.com/dmitry-ai/harness/issues/955
from Df.Harness.Git.LandTimeoutEscalationSpecification import LandTimeoutEscalationSpecification
from Df.Harness.Git.RepoGate import RepoGate
# 2026-12-25 "Emit repo-relative nodeids instead of invalid Sphinx roles for numbered tests": https://github.com/dmitry-ai/harness/issues/944
from Df.Harness.Git.WorktreeRebaseVerifier import WorktreeRebaseVerifier
# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
from Df.Harness.Runtime.CanaryWorkspaceBuilder import CanaryWorkspaceBuilder
# 2026-12-25 "Emit repo-relative nodeids instead of invalid Sphinx roles for numbered tests": https://github.com/dmitry-ai/harness/issues/944
from Df.Harness.Tdd.CommentDiff import CommentDiff
from Df.Harness.Tdd.DiffCoverage import DiffCoverage
from Df.Harness.Tdd.RatchetGuard import RatchetGuard
from Df.Harness.Tdd.TestLayoutSpecification import TestLayoutSpecification
from Df.Harness.TestRunner.PytestWorkstealRunner import PytestWorkstealRunner
from Df.Harness.Xref.Python.Graph import Graph
from Df.Harness.Xref.Python.Model import Model
# 2026-12-25 "Emit repo-relative nodeids instead of invalid Sphinx roles for numbered tests": https://github.com/dmitry-ai/harness/issues/944
from Df.Harness.Xref.Python.Syncer import Syncer
from Df.Harness.Xref.Python.Tags import Tags
from git_fixture_cache import FakeClock
import os
import tempfile
import unittest
# 2026-12-25 "Remove legacy subprocess tests while preserving conftest and git_fixture_cache": https://github.com/dmitry-ai/harness/issues/941
# 2026-12-25 "Enforce Journal-mirrored numbered test layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/942
class T1(unittest.TestCase):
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
		# 2026-12-26 "Enforce strict method issue-comment placement and 20-SLOC test limit": https://github.com/dmitry-ai/harness/issues/945
		self.assertEqual(['t1', 't2', 't3', 't4', 't5', 't6', 't7', 't8', 't9', 't10'], loader.getTestCaseNames(T1))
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
		# 2026-12-26 "Dismantle retired selective test caches and test-timings persistence": https://github.com/dmitry-ai/harness/issues/955
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			t1 = base / 'tests/1\u201320/1.py'
			t1.parent.mkdir(parents=True, exist_ok=True)
			t1.write_text('import unittest\nclass T1(unittest.TestCase):\n\tdef t1(self):\n\t\tself.assertEqual(1, 1)\n', encoding='utf-8')
			with patch.object(DiffCoverage, 'select_targeted_test_modules', return_value=[base / 'tests/1\u201320/2.py']):
				stems = LandTimeoutEscalationSpecification._LandTimeoutEscalationSpecification__related_test_stems(base, 'main', ['tests/1\u201320/1.py', 'scripts/m.py'])
			self.assertEqual({'1', '2'}, stems)
			with patch.object(RepoGate, 'run_read', T1._fake_git_read(b'tests/1\xe2\x80\x9320/1.py\n')):
				ch, rel = LandTimeoutEscalationSpecification._LandTimeoutEscalationSpecification__collect_scope(base, (base,), 'main')
			self.assertEqual(['tests/1\u201320/1.py'], ch)
			self.assertIn('1', rel)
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
	# 2026-12-25 "Emit repo-relative nodeids instead of invalid Sphinx roles for numbered tests": https://github.com/dmitry-ai/harness/issues/944
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		self.assertTrue(Tags.is_valid_sphinx_dotted('Df.Harness.Foo.bar()'))
		self.assertTrue(Tags.is_valid_sphinx_dotted('T1.t4()'))
		self.assertFalse(Tags.is_valid_sphinx_dotted('1\u201320.1.T1.t4()'))
		self.assertFalse(Tags.is_valid_sphinx_dotted('1.T1.t1()'))
		self.assertEqual(('tests/1\u201320/1.py', 'T1.t4'), Tags.parse_py_nodeid('tests/1\u201320/1.py::T1::t4'))
		self.assertIsNone(Tags.parse_py_nodeid(':meth:`T1.t4()`'))
		self.assertEqual('tests/1\u201320/1.py::T1::t4', Tags.format_ref('1\u201320.1.T1.t4', 'meth', 'pkg.m', caller_rel='tests/1\u201320/1.py', caller_qualname='T1.t4'))
		self.assertEqual(':meth:`T1.t4()`', Tags.format_ref('1\u201320.1.T1.t4', 'meth', '1\u201320.1', caller_rel='tests/1\u201320/1.py', caller_qualname='T1.t4'))
		self.assertEqual('tests/1\u201320/1.py', Tags.format_ref('1\u201320.1', 'mod', 'pkg.m', caller_rel='tests/1\u201320/1.py'))
	# 2026-12-25 "Emit repo-relative nodeids instead of invalid Sphinx roles for numbered tests": https://github.com/dmitry-ai/harness/issues/944
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			# 2026-12-26 "Enforce strict method issue-comment placement and 20-SLOC test limit": https://github.com/dmitry-ai/harness/issues/945
			mf, tf = T1._seed_xref(root, 'def calc() -> int:\n\treturn 1\n', 'from pkg.m import calc\nimport unittest\nclass T1(unittest.TestCase):\n\tdef _helper(self) -> int:\n\t\treturn calc()\n\tdef t1(self) -> None:\n\t\tself.assertEqual(1, self._helper())\n')
			Syncer(root).sync(apply=True)
			files = Model(root).build_repo_index()['files']
			m_src, t_src = (files['scripts/pkg/m.py']['source'], files['tests/1\u201320/1.py']['source'])
			self.assertIn('# @used-by tests/1\u201320/1.py::T1::_helper', m_src)
			self.assertNotIn(':meth:`1\u201320.', m_src)
			self.assertIn('# @used-by :meth:`T1.t1()`', t_src)
			self.assertTrue(Syncer.check_repo(root)['valid'])
			mf.write_text(m_src.replace('tests/1\u201320/1.py::T1::_helper', ':meth:`1\u201320.1.T1._helper()`'), encoding='utf-8')
			self.assertTrue(any(('non-identifier' in e for e in Syncer.check_repo(root)['issues'])))
			mf.write_text(m_src, encoding='utf-8')
			tf.write_text('import unittest\nclass T1(unittest.TestCase):\n\t# @used-by :mod:`unittest`\n\tdef t1(self) -> None:\n\t\tself.assertTrue(True)\n', encoding='utf-8')
			self.assertFalse(Syncer.check_repo(root)['valid'])
			v = WorktreeRebaseVerifier(root, root, 'task/x', 'main', run_tests=True, workers=1)
			self.assertEqual(('test', tf), v._WorktreeRebaseVerifier__resolve_xref_target(root / 'tests', 'tests/1\u201320/1.py::T1::t1', mf))
	# 2026-12-25 "Emit repo-relative nodeids instead of invalid Sphinx roles for numbered tests": https://github.com/dmitry-ai/harness/issues/944
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		self.assertTrue(Tags.is_auto_used_by_line('\t# @used-by tests/1\u201320/1.py::T1::t4'))
		self.assertTrue(Tags.is_auto_used_by_line('# @used-by tests/1\u201320/1.py'))
		self.assertFalse(Tags.is_auto_used_by_line('# @used-by tests/1\u201320/1.py::123bad'))
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			for bad in ('tests/1\u201320/999.py', 'tests/1\u201320/1.py::123bad', 'tests/1\u201320/1.py::T1.t4', 'tests/1\u201320/1.py::T1::t4 extra'):
				self.assertFalse(Tags.is_valid_external_target(bad, root))
			# 2026-12-26 "Enforce strict method issue-comment placement and 20-SLOC test limit": https://github.com/dmitry-ai/harness/issues/945
			mf, _ = T1._seed_xref(root, '# @used-by unused\ndef calc() -> int:\n\t# @uses :meth:`1\u201320.1.T1.t1()`\n\treturn 1\n', 'import unittest\nclass T1(unittest.TestCase):\n\t# @used-by :mod:`unittest`\n\tdef t1(self) -> None:\n\t\tself.assertTrue(True)\n')
			self.assertFalse(Syncer.check_repo(root)['valid'])
			v = WorktreeRebaseVerifier(root, root, 'task/x', 'main', run_tests=True, workers=1)
			self.assertEqual(('unresolved', None), v._WorktreeRebaseVerifier__resolve_xref_target(root / 'tests', 'tests/1\u201320/1.py::123bad', mf))
			self.assertEqual(('unresolved', None), v._WorktreeRebaseVerifier__resolve_xref_target(root / 'tests', ':meth:`foo.1bad.bar()`', mf))
			# 2026-12-26 "Migrate remaining per-file git show callers to GitBatchBlobReader": https://github.com/dmitry-ai/harness/issues/961
			with patch.object(GitBatchBlobReader, 'read_batch_text', return_value={'a:scripts/pkg/m.py': 'def f():\n\treturn 1\n', 'b:scripts/pkg/m.py': '# @used-by tests/1\u201320/1.py::T1::t1\ndef f():\n\treturn 1\n'}):
				self.assertTrue(BatchWorktreeLander._BatchWorktreeLander__is_xref_comment_only(root, 'a', 'b', 'scripts/pkg/m.py'))
	# 2026-12-26 "Enforce strict method issue-comment placement and 20-SLOC test limit": https://github.com/dmitry-ai/harness/issues/945
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			num_f, tdir = (T1._seed_layout(root), root / 'tests')
			for kw in ({}, {'include_live': True}, {'pattern': '[1-9]*.py'}):
				self.assertEqual([num_f.resolve()], TestLayoutSpecification.discover_test_files(tdir, **kw))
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
			pp = TestLayoutSpecification.unittest_pythonpath(tdir).split(os.pathsep)
			self.assertLess(pp.index(str(root / 'scripts')), pp.index(str(tdir)))
	# 2026-12-26 "Enforce strict method issue-comment placement and 20-SLOC test limit": https://github.com/dmitry-ai/harness/issues/945
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			tf = root / 'tests/1\u201320/1.py'
			tf.parent.mkdir(parents=True, exist_ok=True)
			tf.write_text('import unittest\nclass T1(unittest.TestCase):\n\tdef _helper(self):\n\t\treturn 1\n\tdef t1(self):\n\t\tself.assertEqual(1, self._helper())\n', encoding='utf-8')
			edges = Graph(Model(root).build_repo_index()).build()
			self.assertIn(('unittest', 'mod'), edges.get('1\u201320.1.T1.t1', set()))
			self.assertIn(('1\u201320.1.T1.t1', 'meth'), edges.get('1\u201320.1.T1._helper', set()))
		# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
		self.assertEqual('tests/1\u201320/1.py', CanaryWorkspaceBuilder.CANARY_TEST_REL)
		self.assertEqual('tests/1\u201320/2.py', CanaryWorkspaceBuilder.CANARY_WRITE_TEST_REL)
		self.assertNotIn('test_canary.py', CanaryWorkspaceBuilder.CANARY_SEED_TEST_SOURCE)
		self.assertNotIn('test_canary.py', CanaryWorkspaceBuilder.CANARY_TEST_SOURCE)
	# 2026-12-26 "Enforce strict method issue-comment placement and 20-SLOC test limit": https://github.com/dmitry-ai/harness/issues/945
	# @used-by :meth:`T1.t4()`
	@staticmethod
	def _fake_git_read(diff_out: bytes):
		# 2026-12-26 "Enforce strict method issue-comment placement and 20-SLOC test limit": https://github.com/dmitry-ai/harness/issues/945
		# @used-by :meth:`T1._fake_git_read()`
		def _read(_gate: object, args: list[str], **_kw: object) -> SimpleNamespace:
			cmd = args[0] if args else ''
			out = diff_out if 'diff' == cmd else (b'a' * 40 if 'rev-parse' == cmd else b'')
			return SimpleNamespace(returncode=0, stdout=out)
		return _read
	# 2026-12-25 "Enforce Journal-mirrored numbered test layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/942
	# @used-by :meth:`T1.t3()`
	# @used-by :meth:`T1.t9()`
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
	# 2026-12-26 "Enforce strict method issue-comment placement and 20-SLOC test limit": https://github.com/dmitry-ai/harness/issues/945
	# @used-by :meth:`T1.t7()`
	# @used-by :meth:`T1.t8()`
	@staticmethod
	def _seed_xref(root: Path, m_src: str, t_src: str) -> tuple[Path, Path]:
		mf, tf = (root / 'scripts/pkg/m.py', root / 'tests/1\u201320/1.py')
		mf.parent.mkdir(parents=True, exist_ok=True)
		tf.parent.mkdir(parents=True, exist_ok=True)
		mf.write_text(m_src, encoding='utf-8')
		tf.write_text(t_src, encoding='utf-8')
		return (mf, tf)