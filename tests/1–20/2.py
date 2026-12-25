# 2026-12-25 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Aspect.Checks.TestSleepBudgetCheck import TestSleepBudgetCheck
from Df.Harness.Aspect.GateEngine import GateEngine
from Df.Harness.Aspect.Polarity import Polarity
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
from Df.Harness.Tdd.ModuleSubgraphCache import ModuleSubgraphCache
from Df.Harness.Tdd.TestLayoutSpecification import TestLayoutSpecification
from Df.Harness.lib.env_isolation_ops import WORKTREE_LAND_GATE_CONTRACTS, dfh_audit_metadata_test_env_isolation, dfh_audit_worktree_land_gate_contracts
import tempfile
import unittest
# 2026-12-25 "Enforce non-waivable static AST guards for numbered tests": https://github.com/dmitry-ai/harness/issues/943
class T2(unittest.TestCase):
	# 2026-12-25 "Enforce non-waivable static AST guards for numbered tests": https://github.com/dmitry-ai/harness/issues/943
	# @used-by :meth:`T2.t1()`
	# @used-by :meth:`T2.t2()`
	# @used-by :meth:`T2.t3()`
	# @used-by :meth:`T2.t6()`
	@staticmethod
	def _ctx(rel: str, src: str):
		return StageAdapter.for_git_staged(rel, src, surface='code_file')[1]
	# 2026-12-25 "Enforce non-waivable static AST guards for numbered tests": https://github.com/dmitry-ai/harness/issues/943
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		chk = TestSleepBudgetCheck()
		self.assertEqual(0.02, TestSleepBudgetCheck.MAX_SLEEP_SECONDS)
		ok_src = 'import time, unittest\nclass T9(unittest.TestCase):\n\tdef t1(self):\n\t\ttime.sleep(0.01)\n'
		self.assertEqual((), chk.evaluate(T2._ctx('tests/1\u201320/9.py', ok_src)))
		hi_src = 'import time, unittest\nclass T9(unittest.TestCase):\n\tdef t1(self):\n\t\ttime.sleep(0.021)\n'
		self.assertTrue(bool(chk.evaluate(T2._ctx('tests/1\u201320/9.py', hi_src))))
		self.assertTrue(bool(chk.evaluate(T2._ctx('tests/live/9.py', hi_src))))
		dyn_src = 'import time, unittest\nclass T9(unittest.TestCase):\n\tdef t1(self):\n\t\tx = 0.01\n\t\ttime.sleep(x)\n'
		self.assertTrue(bool(chk.evaluate(T2._ctx('tests/1\u201320/9.py', dyn_src))))
		sum_src = 'import time, unittest\nclass T9(unittest.TestCase):\n\tdef t1(self):\n\t\ttime.sleep(0.015)\n\t\ttime.sleep(0.015)\n'
		self.assertTrue(bool(chk.evaluate(T2._ctx('tests/1\u201320/9.py', sum_src))))
	# 2026-12-25 "Enforce non-waivable static AST guards for numbered tests": https://github.com/dmitry-ai/harness/issues/943
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		from Df.Harness.Aspect.Checks.TestSubprocessGuardCheck import TestSubprocessGuardCheck
		chk = TestSubprocessGuardCheck()
		bad_cases = (
			'import subprocess\n',
			'from subprocess import run as r\n',
			'import os as o\no.system("echo x")\n',
			'from os import popen as p\np("echo x")\n',
			'import multiprocessing\n',
			'import pty\n',
			'import asyncio\nasync def f():\n\tawait asyncio.create_subprocess_exec("x")\n',
			'import importlib\nimportlib.import_module("subprocess")\n',
		)
		for src in bad_cases:
			with self.subTest(src=src):
				self.assertTrue(bool(chk.evaluate(T2._ctx('tests/1\u201320/9.py', src))))
		self.assertEqual((), chk.evaluate(T2._ctx('tests/conftest.py', 'import subprocess\n')))
		self.assertEqual((), chk.evaluate(T2._ctx('tests/git_fixture_cache.py', 'import subprocess\n')))
		self.assertTrue(bool(chk.evaluate(T2._ctx('tests/sub/conftest.py', 'import subprocess\n'))))
		self.assertEqual((), chk.evaluate(T2._ctx('scripts/Df/Core/x.py', 'import subprocess\n')))
	# 2026-12-25 "Enforce non-waivable static AST guards for numbered tests": https://github.com/dmitry-ai/harness/issues/943
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		from Df.Harness.Aspect.Checks.TestStructureHeaderCheck import TestStructureHeaderCheck
		chk = TestStructureHeaderCheck()
		good = '# 2026-12-25 Dmitrii Fediuk https://github.com/dmitrii-fediuk\nfrom git_fixture_cache import FakeClock\nimport unittest\nclass T9(unittest.TestCase):\n\tdef _helper(self):\n\t\treturn FakeClock()\n# 2026-12-25 "Test": https://github.com/dmitry-ai/harness/issues/943\n\tdef t1(self):\n\t\tself.assertIsNotNone(self._helper())\n'
		self.assertEqual((), chk.evaluate(T2._ctx('tests/1\u201320/9.py', good)))
		self.assertEqual((), chk.evaluate(T2._ctx('tests/conftest.py', 'def helper():\n\treturn 1\n')))
		self.assertEqual((), chk.evaluate(T2._ctx('tests/git_fixture_cache.py', 'def helper():\n\treturn 1\n')))
		self.assertTrue(bool(chk.evaluate(T2._ctx('tests/test_legacy.py', good))))
		self.assertTrue(bool(chk.evaluate(T2._ctx('tests/1\u201320/9.py', good.replace('class T9', 'class T8')))))
		self.assertTrue(bool(chk.evaluate(T2._ctx('tests/1\u201320/9.py', good + 'def top():\n\treturn 1\n'))))
		self.assertTrue(bool(chk.evaluate(T2._ctx('tests/1\u201320/9.py', good.replace('def t1', 'def test_t1')))))
		self.assertTrue(bool(chk.evaluate(T2._ctx('tests/1\u201320/9.py', good.replace('# 2026-12-25 "Test": https://github.com/dmitry-ai/harness/issues/943\n', '')))))
		self.assertTrue(bool(chk.evaluate(T2._ctx('tests/1\u201320/9.py', 'import test_other\n' + good))))
		self.assertTrue(bool(chk.evaluate(T2._ctx('tests/1\u201320/9.py', 'from tests import foo\n' + good))))
	# 2026-12-25 "Enforce non-waivable static AST guards for numbered tests": https://github.com/dmitry-ai/harness/issues/943
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		reg = AspectCatalog.default_registry()
		for aid in ('code3.test_structure_header', 'code4.test_sleep_budget', 'code4.test_subprocess_guard'):
			self.assertIn(aid, AspectCatalog.PYTHON_CODE_STYLE_ASPECT_IDS)
			self.assertIn(aid, AspectCatalog.GIT_STAGED_ASPECT_IDS)
			spec = reg.get(aid)
			self.assertIsNotNone(spec)
			self.assertEqual(Polarity.HARD_INVARIANT, spec.polarity)
			self.assertFalse(spec.waivable)
			self.assertFalse(spec.ratchet_legacy)
			self.assertEqual(frozenset({Stage.PRE_TOOL, Stage.GIT_STAGED}), spec.stages)
		bad_src = 'import subprocess, unittest\nclass T9(unittest.TestCase):\n\tdef t1(self):\n\t\tself.assertTrue(True)\n'
		tgt, ctx = StageAdapter.for_git_staged('tests/1\u201320/9.py', bad_src, baseline_text=bad_src, surface='code_file')
		res = GateEngine(AspectCatalog.sub_registry(AspectCatalog.PYTHON_CODE_STYLE_ASPECT_IDS)).evaluate(Stage.GIT_STAGED, tgt, ctx)
		self.assertTrue(any(('code4.test_subprocess_guard' == v.aspect_id for v in res['violations'])))
	# 2026-12-25 "Enforce non-waivable static AST guards for numbered tests": https://github.com/dmitry-ai/harness/issues/943
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			tf = root / 'tests/1\u201320/1.py'
			tf.parent.mkdir(parents=True, exist_ok=True)
			tf.write_text('import unittest\nclass T1(unittest.TestCase):\n\tdef t1(self):\n\t\tbuild_answer_metadata()\n\t\tself.assertTrue(True)\n', encoding='utf-8')
			errs = dfh_audit_metadata_test_env_isolation(root / 'tests')
			self.assertTrue(any(('build_answer_metadata' in e for e in errs)))
			self.assertEqual(1, ModuleSubgraphCache.count_test_defs([tf]))
			sdir = root / 'scripts/agent_tools'
			sdir.mkdir(parents=True, exist_ok=True)
			(sdir / 'worktree_flow.py').write_text('def _rebase_and_test():\n\trun_parallel_tests()\n', encoding='utf-8')
			c_errs = dfh_audit_worktree_land_gate_contracts(root / 'scripts', root / 'tests', registry={'run_parallel_tests': {'timeout_tests': (('1\u201320/1.py', 'T1.t1'),)}})
			self.assertEqual([], c_errs)
		for entry in WORKTREE_LAND_GATE_CONTRACTS.values():
			for refs in entry.values():
				for fn, _ in refs:
					self.assertFalse(fn.startswith('test_'))
					self.assertIn('\u2013', fn)
		self.assertEqual({}, WORKTREE_LAND_GATE_CONTRACTS)
		self.assertEqual(2, ModuleSubgraphCache.SCHEMA_VERSION)
	# 2026-12-25 "Enforce non-waivable static AST guards for numbered tests": https://github.com/dmitry-ai/harness/issues/943
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		from Df.Harness.Aspect.Checks.TestStructureHeaderCheck import TestStructureHeaderCheck
		from Df.Harness.Aspect.Checks.TestSubprocessGuardCheck import TestSubprocessGuardCheck
		self.assertFalse(GateEnforcementPolicy.can_defer_pre_tool_violation('code_style', 'CODE-3 (tests/1\u201320/9.py:1): bad'))
		self.assertFalse(GateEnforcementPolicy.can_defer_pre_tool_violation('code_style', 'CODE-1: x; CODE-3 (tests/1\u201320/9.py:1): bad'))
		slp = TestSleepBudgetCheck()
		fake_src = 'from git_fixture_cache import FakeClock\nclock = FakeClock()\nclock.sleep(5.0)\n'
		self.assertEqual((), slp.evaluate(T2._ctx('tests/1\u201320/9.py', fake_src)))
		self.assertTrue(bool(slp.evaluate(T2._ctx('tests/1\u201320/9.py', 'from time import sleep as s\ns(10)\n'))))
		self.assertTrue(bool(slp.evaluate(T2._ctx('tests/1\u201320/9.py', 'from asyncio import sleep as a\nasync def f():\n\tawait a(10)\n'))))
		sub = TestSubprocessGuardCheck()
		for src in ('from asyncio.subprocess import create_subprocess_exec\n', 'import asyncio.subprocess\nasyncio.subprocess.create_subprocess_exec("x")\n', 'from asyncio import subprocess as sp\nsp.create_subprocess_exec("x")\n', 'from importlib import import_module\nimport_module("subprocess")\n', 'import importlib\nimportlib.import_module(name="subprocess")\n', 'import builtins\nbuiltins.__import__("subprocess")\n', 'from concurrent.futures import ProcessPoolExecutor\n', 'import os\nos.posix_spawn("x", [], {})\n'):
			self.assertTrue(bool(sub.evaluate(T2._ctx('tests/1\u201320/9.py', src))))
		self.assertTrue(bool(sub.evaluate(T2._ctx('tests/foo/tests/conftest.py', 'import subprocess\n'))))
		self.assertEqual((), sub.evaluate(T2._ctx('scripts/foo/tests/bar.py', 'import subprocess\n')))
		hdr = TestStructureHeaderCheck()
		self.assertIsNone(TestLayoutSpecification.test_tail('scripts/foo/tests/bar.py'))
		good = '# 2026-12-25 Dmitrii Fediuk https://github.com/dmitrii-fediuk\nimport unittest\nclass T1(unittest.TestCase):\n# 2026-12-25 "T": https://github.com/dmitry-ai/harness/issues/943\n\tdef t1(self):\n\t\tself.assertTrue(True)\n'
		self.assertTrue(bool(hdr.evaluate(T2._ctx('tests/foo/tests/1\u201320/1.py', good))))
		self.assertTrue(bool(hdr.evaluate(T2._ctx('tests/foo/tests/conftest.py', good))))
		self.assertTrue(bool(hdr.evaluate(T2._ctx('tests/1\u201320/1.py', 'import importlib\nimportlib.import_module("tests.1\u201320.2")\n' + good))))
		self.assertTrue(bool(hdr.evaluate(T2._ctx('tests/1\u201320/1.py', 'import importlib\nimportlib.import_module("1\u201320.2")\n' + good))))
		self.assertEqual('1\u201320/1.py', TestLayoutSpecification.test_tail('/repo/tests/1\u201320/1.py', repo_root='/repo'))
		self.assertEqual('1\u201320/1.py', TestLayoutSpecification.test_tail('/repo/tests/1\u201320/1.py'))
		self.assertIsNone(TestLayoutSpecification.test_tail('.tests/1\u201320/1.py'))
		self.assertIsNone(TestLayoutSpecification.test_tail('C:/work/repo/scripts/foo/tests/bar.py'))
		self.assertEqual((), slp.evaluate(T2._ctx('tests/1\u201320/9.py', 'import asyncio\nasync def f():\n\tawait asyncio.sleep(delay=0.01)\n')))
		for s_bad in ('from asyncio.tasks import sleep\nasync def f():\n\tawait sleep(5.0)\n', 'import asyncio.tasks\nasync def f():\n\tawait asyncio.tasks.sleep(5.0)\n', 'from time import *\nsleep(5.0)\n', 'import importlib\nimportlib.import_module("time").sleep(5.0)\n'):
			self.assertTrue(bool(slp.evaluate(T2._ctx('/repo/tests/1\u201320/9.py', s_bad))))
		for p_bad in ('from concurrent.futures.process import ProcessPoolExecutor as P\nP()\n', 'import concurrent.futures.process as p\np.ProcessPoolExecutor()\n', 'from concurrent.futures import process\nprocess.ProcessPoolExecutor()\n', 'import concurrent as c\nc.futures.ProcessPoolExecutor()\n', 'import importlib\nimportlib.import_module("concurrent.futures.process")\n', 'from os import *\nsystem("x")\n', 'from asyncio import *\nasync def f():\n\tawait create_subprocess_exec("x")\n', 'import importlib\nimportlib.import_module("os").system("x")\n', '__import__("os").popen("x")\n'):
			self.assertTrue(bool(sub.evaluate(T2._ctx('/repo/tests/1\u201320/9.py', p_bad))))