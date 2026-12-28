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
from Df.Harness.Tdd.TestLayoutSpecification import TestLayoutSpecification
from Df.Harness.lib.env_isolation_ops import WORKTREE_LAND_GATE_CONTRACTS, dfh_audit_metadata_test_env_isolation, dfh_audit_worktree_land_gate_contracts
import tempfile
import unittest
# 2026-12-25 "Enforce non-waivable static AST guards for numbered tests": https://github.com/dmitry-ai/harness/issues/943
class T2(unittest.TestCase):
	# 2026-12-25 "Enforce non-waivable static AST guards for numbered tests": https://github.com/dmitry-ai/harness/issues/943
	# @used-by :meth:`T2.t1()`
	# @used-by :meth:`T2.t10()`
	# @used-by :meth:`T2.t11()`
	# @used-by :meth:`T2.t12()`
	# @used-by :meth:`T2.t13()`
	# @used-by :meth:`T2.t14()`
	# @used-by :meth:`T2.t15()`
	# @used-by :meth:`T2.t16()`
	# @used-by :meth:`T2.t17()`
	# @used-by :meth:`T2.t2()`
	# @used-by :meth:`T2.t3()`
	# @used-by :meth:`T2.t6()`
	# @used-by :meth:`T2.t7()`
	# @used-by :meth:`T2.t8()`
	# @used-by :meth:`T2.t9()`
	@staticmethod
	def _ctx(rel: str, src: str):
		return StageAdapter.for_git_staged(rel, src, surface='code_file')[1]
	# 2026-12-25 "Enforce non-waivable static AST guards for numbered tests": https://github.com/dmitry-ai/harness/issues/943
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		chk = TestSleepBudgetCheck()
		# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
		self.assertEqual(0.0, TestSleepBudgetCheck.MAX_SLEEP_SECONDS)
		ok_src = 'import time, unittest\nclass T9(unittest.TestCase):\n\tdef t1(self):\n\t\ttime.sleep(0)\n'
		self.assertEqual((), chk.evaluate(T2._ctx('tests/1\u201320/9.py', ok_src)))
		hi_src = 'import time, unittest\nclass T9(unittest.TestCase):\n\tdef t1(self):\n\t\ttime.sleep(0.001)\n'
		self.assertTrue(bool(chk.evaluate(T2._ctx('tests/1\u201320/9.py', hi_src))))
		self.assertTrue(bool(chk.evaluate(T2._ctx('tests/live/9.py', hi_src))))
		dyn_src = 'import time, unittest\nclass T9(unittest.TestCase):\n\tdef t1(self):\n\t\tx = 0.0\n\t\ttime.sleep(x)\n'
		self.assertTrue(bool(chk.evaluate(T2._ctx('tests/1\u201320/9.py', dyn_src))))
		sum_src = 'import time, unittest\nclass T9(unittest.TestCase):\n\tdef t1(self):\n\t\ttime.sleep(0.01)\n\t\ttime.sleep(0.01)\n'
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
		# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
		c_hdr = '# 2026-12-25 "Cls": https://github.com/dmitry-ai/harness/issues/943\n'
		m_hdr = '# 2026-12-25 "Test": https://github.com/dmitry-ai/harness/issues/943\n'
		good = f'# 2026-12-25 Dmitrii Fediuk https://github.com/dmitrii-fediuk\nfrom git_fixture_cache import FakeClock\nimport unittest\n{c_hdr}class T9(unittest.TestCase):\n\tdef _helper(self):\n\t\treturn FakeClock()\n{m_hdr}\tdef t1(self):\n\t\tself.assertIsNotNone(self._helper())\n'
		self.assertEqual((), chk.evaluate(T2._ctx('tests/1\u201320/9.py', good)))
		self.assertEqual((), chk.evaluate(T2._ctx('tests/conftest.py', 'def helper():\n\treturn 1\n')))
		self.assertEqual((), chk.evaluate(T2._ctx('tests/git_fixture_cache.py', 'def helper():\n\treturn 1\n')))
		for bad_rel, bad_src in (('tests/test_legacy.py', good), ('tests/1\u201320/9.py', good.replace('class T9', 'class T8')), ('tests/1\u201320/9.py', good + 'def top():\n\treturn 1\n'), ('tests/1\u201320/9.py', good.replace('def t1', 'def test_t1')), ('tests/1\u201320/9.py', good.replace(c_hdr, '')), ('tests/1\u201320/9.py', good.replace(m_hdr, '')), ('tests/1\u201320/9.py', 'import test_other\n' + good), ('tests/1\u201320/9.py', 'from tests import foo\n' + good)):
			self.assertTrue(bool(chk.evaluate(T2._ctx(bad_rel, bad_src))), bad_rel)
	# 2026-12-25 "Enforce non-waivable static AST guards for numbered tests": https://github.com/dmitry-ai/harness/issues/943
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		reg = AspectCatalog.default_registry()
		# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
		for aid in ('code3.test_structure_header', 'code4.test_quality_hygiene', 'code4.test_sleep_budget', 'code4.test_subprocess_guard'):
			self.assertIn(aid, AspectCatalog.PYTHON_CODE_STYLE_ASPECT_IDS)
			self.assertIn(aid, AspectCatalog.GIT_STAGED_ASPECT_IDS)
			spec = reg.get(aid)
			self.assertIsNotNone(spec)
			# 2026-12-26 "Enable universal SCOPE-1 waivability across Harness and App aspect registries": https://github.com/dmitry-ai/harness/issues/980
			self.assertEqual(Polarity.DEFAULT_ENFORCED, spec.polarity)
			self.assertTrue(spec.waivable)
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
			sdir = root / 'scripts/agent_tools'
			sdir.mkdir(parents=True, exist_ok=True)
			(sdir / 'worktree_flow.py').write_text('def _rebase_and_test():\n\trun_parallel_tests()\n', encoding='utf-8')
			c_errs = dfh_audit_worktree_land_gate_contracts(root / 'scripts', root / 'tests', registry={'run_parallel_tests': {'timeout_tests': (('1\u201320/1.py', 'T1.t1'),)}})
			self.assertEqual([], c_errs)
		# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
		self.assertTrue(bool(WORKTREE_LAND_GATE_CONTRACTS))
		self.assertIn('run_parallel_tests', WORKTREE_LAND_GATE_CONTRACTS)
	# 2026-12-25 "Enforce non-waivable static AST guards for numbered tests": https://github.com/dmitry-ai/harness/issues/943
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		# 2026-12-26 "Enforce strict method issue-comment placement and 20-SLOC test limit": https://github.com/dmitry-ai/harness/issues/945
		self.assertFalse(GateEnforcementPolicy.can_defer_pre_tool_violation('code_style', 'CODE-3 (tests/1\u201320/9.py:1): bad'))
		self.assertFalse(GateEnforcementPolicy.can_defer_pre_tool_violation('code_style', 'CODE-1: x; CODE-3 (tests/1\u201320/9.py:1): bad'))
		slp = TestSleepBudgetCheck()
		fake_src = 'from git_fixture_cache import FakeClock\nclock = FakeClock()\nclock.sleep(5.0)\n'
		self.assertEqual((), slp.evaluate(T2._ctx('tests/1\u201320/9.py', fake_src)))
		# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
		self.assertEqual((), slp.evaluate(T2._ctx('tests/1\u201320/9.py', 'import asyncio\nasync def f():\n\tawait asyncio.sleep(delay=0.0)\n')))
		for s_bad in ('import asyncio\nasync def f():\n\tawait asyncio.sleep(delay=0.01)\n', 'from time import sleep as s\ns(10)\n', 'from asyncio import sleep as a\nasync def f():\n\tawait a(10)\n', 'from asyncio.tasks import sleep\nasync def f():\n\tawait sleep(5.0)\n', 'import asyncio.tasks\nasync def f():\n\tawait asyncio.tasks.sleep(5.0)\n', 'from time import *\nsleep(5.0)\n', 'import importlib\nimportlib.import_module("time").sleep(5.0)\n'):
			self.assertTrue(bool(slp.evaluate(T2._ctx('/repo/tests/1\u201320/9.py', s_bad))))
		self.assertEqual('1\u201320/1.py', TestLayoutSpecification.test_tail('/repo/tests/1\u201320/1.py', repo_root='/repo'))
		self.assertEqual('1\u201320/1.py', TestLayoutSpecification.test_tail('/repo/tests/1\u201320/1.py'))
		self.assertIsNone(TestLayoutSpecification.test_tail('.tests/1\u201320/1.py'))
		self.assertIsNone(TestLayoutSpecification.test_tail('C:/work/repo/scripts/foo/tests/bar.py'))
		self.assertIsNone(TestLayoutSpecification.test_tail('scripts/foo/tests/bar.py'))
	# 2026-12-26 "Enforce strict method issue-comment placement and 20-SLOC test limit": https://github.com/dmitry-ai/harness/issues/945
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		from Df.Harness.Aspect.Checks.TestStructureHeaderCheck import TestStructureHeaderCheck
		from Df.Harness.Aspect.Checks.TestSubprocessGuardCheck import TestSubprocessGuardCheck
		sub = TestSubprocessGuardCheck()
		for src in ('from asyncio.subprocess import create_subprocess_exec\n', 'import asyncio.subprocess\nasyncio.subprocess.create_subprocess_exec("x")\n', 'from asyncio import subprocess as sp\nsp.create_subprocess_exec("x")\n', 'from importlib import import_module\nimport_module("subprocess")\n', 'import importlib\nimportlib.import_module(name="subprocess")\n', 'import builtins\nbuiltins.__import__("subprocess")\n', 'from concurrent.futures import ProcessPoolExecutor\n', 'import os\nos.posix_spawn("x", [], {})\n', 'from concurrent.futures.process import ProcessPoolExecutor as P\nP()\n', 'import concurrent.futures.process as p\np.ProcessPoolExecutor()\n', 'from concurrent.futures import process\nprocess.ProcessPoolExecutor()\n', 'import concurrent as c\nc.futures.ProcessPoolExecutor()\n', 'import importlib\nimportlib.import_module("concurrent.futures.process")\n', 'from os import *\nsystem("x")\n', 'from asyncio import *\nasync def f():\n\tawait create_subprocess_exec("x")\n', 'import importlib\nimportlib.import_module("os").system("x")\n', '__import__("os").popen("x")\n'):
			self.assertTrue(bool(sub.evaluate(T2._ctx('/repo/tests/1\u201320/9.py', src))))
		self.assertTrue(bool(sub.evaluate(T2._ctx('tests/foo/tests/conftest.py', 'import subprocess\n'))))
		self.assertEqual((), sub.evaluate(T2._ctx('scripts/foo/tests/bar.py', 'import subprocess\n')))
		hdr = TestStructureHeaderCheck()
		# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
		good = '# 2026-12-25 Dmitrii Fediuk https://github.com/dmitrii-fediuk\nimport unittest\n# 2026-12-25 "C": https://github.com/dmitry-ai/harness/issues/943\nclass T1(unittest.TestCase):\n# 2026-12-25 "T": https://github.com/dmitry-ai/harness/issues/943\n\tdef t1(self):\n\t\tself.assertTrue(True)\n'
		for bad_rel, bad_src in (('tests/foo/tests/1\u201320/1.py', good), ('tests/foo/tests/conftest.py', good), ('tests/1\u201320/1.py', 'import importlib\nimportlib.import_module("tests.1\u201320.2")\n' + good), ('tests/1\u201320/1.py', 'import importlib\nimportlib.import_module("1\u201320.2")\n' + good)):
			self.assertTrue(bool(hdr.evaluate(T2._ctx(bad_rel, bad_src))))
	# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		from Df.Harness.Aspect.Checks.TestQualityHygieneCheck import TestQualityHygieneCheck
		chk = TestQualityHygieneCheck()
		wrap = lambda body: f'import unittest\nclass T9(unittest.TestCase):\n{body}\n'
		for bad_body in ('\tdef t1(self):\n\t\tx = 1', '\tdef t1(self):\n\t\tself.assertTrue(True)', '\tdef t1(self):\n\t\tself.assertEqual(1, 1)', '\tdef t1(self):\n\t\tself.assertIsInstance(1, int)', '\tdef t1(self):\n\t\tself.assertTrue(hasattr(object, "x"))', '\tdef t1(self):\n\t\tassert callable(len)', '\tdef _noop(self):\n\t\treturn 1\n\tdef t1(self):\n\t\tself._noop()'):
			self.assertTrue(any(('no_behavioral_assert' in v.fingerprint for v in chk.evaluate(T2._ctx('tests/1\u201320/9.py', wrap(bad_body))))), bad_body)
		for ok_body in ('\tdef t1(self):\n\t\tself.assertEqual(1, len("a"))', '\tdef t1(self):\n\t\twith self.assertRaises(ValueError):\n\t\t\tint("x")', '\tdef _chk(self, v):\n\t\tself.assertEqual(2, v)\n\tdef t1(self):\n\t\tself._chk(len("ab"))'):
			self.assertEqual((), chk.evaluate(T2._ctx('tests/1\u201320/9.py', wrap(ok_body))), ok_body)
	# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		from Df.Harness.Aspect.Checks.TestQualityHygieneCheck import TestQualityHygieneCheck
		chk = TestQualityHygieneCheck()
		for bad in ('from pathlib import Path\nimport unittest\nclass T9(unittest.TestCase):\n\tdef t1(self):\n\t\tr = Path(__file__).resolve().parents[2]\n\t\tself.assertIn("x", (r / "rules/08-execution-and-tools.md").read_text())\n', 'from pathlib import Path\nimport unittest\nclass T9(unittest.TestCase):\n\tdef t1(self):\n\t\tself.assertTrue(bool(open(Path(__file__).parents[2] / "skills/df-analysis/SKILL.md").read()))\n', 'from pathlib import Path\nimport unittest\nclass T9(unittest.TestCase):\n\tdef t1(self):\n\t\tr = Path(__file__).resolve().parents[2]\n\t\tself.assertTrue(bool(list(r.rglob("*.py"))))\n', 'import os, unittest\nclass T9(unittest.TestCase):\n\tdef t1(self):\n\t\tself.assertTrue(bool(list(os.walk(SCRIPTS_DIR))))\n'):
			self.assertTrue(bool(chk.evaluate(T2._ctx('tests/1\u201320/9.py', bad))), bad)
		ok_tmp = 'from pathlib import Path\nimport tempfile, unittest\nclass T9(unittest.TestCase):\n\tdef t1(self):\n\t\twith tempfile.TemporaryDirectory() as td:\n\t\t\tr = Path(td)\n\t\t\t(r / "rules/a.md").write_text("hi")\n\t\t\tself.assertEqual("hi", (r / "rules/a.md").read_text())\n\t\t\tself.assertEqual(1, len(list(r.rglob("*.md"))))\n'
		ok_stat = 'from pathlib import Path\nimport unittest\nclass T9(unittest.TestCase):\n\tdef t1(self):\n\t\tr = Path(__file__).resolve().parents[2]\n\t\tself.assertTrue((r / "apps/magento/skills/s/SKILL.md").is_file())\n'
		self.assertEqual((), chk.evaluate(T2._ctx('tests/1\u201320/9.py', ok_tmp)))
		self.assertEqual((), chk.evaluate(T2._ctx('tests/1\u201320/9.py', ok_stat)))
	# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		from Df.Harness.Aspect.Checks.TestQualityHygieneCheck import TestQualityHygieneCheck
		chk = TestQualityHygieneCheck()
		for bad in ('import unittest\nclass T9(unittest.TestCase):\n\tdef t1(self):\n\t\tself.assertTrue(SuiteRunner(tdir).run()["ok"])\n', 'import unittest\nclass T9(unittest.TestCase):\n\tdef t1(self):\n\t\tr = ParallelRunner(tdir)\n\t\tself.assertTrue(r.run()["ok"])\n', 'import unittest\nclass T9(unittest.TestCase):\n\tdef t1(self):\n\t\tself.assertTrue(PytestWorkstealRunner.run_for_suite(a, b)["ok"])\n', 'import unittest\nclass T9(unittest.TestCase):\n\tdef t1(self):\n\t\tself.assertTrue(LandSuiteRunner(root, "main").run_suite(tdir)[0])\n'):
			self.assertTrue(any(('unmocked_nested_runner' in v.fingerprint for v in chk.evaluate(T2._ctx('tests/1\u201320/9.py', bad)))), bad)
		for ok in ('import unittest\nclass T9(unittest.TestCase):\n\tdef t1(self):\n\t\twith patch.object(PytestWorkstealRunner, "run_for_suite"):\n\t\t\tself.assertTrue(SuiteRunner(tdir).run()["ok"])\n', 'import unittest\nclass T9(unittest.TestCase):\n\tdef t1(self):\n\t\tself.assertTrue(LandSuiteRunner(root, "main").run_suite(tdir, anchor_fn=f)[0])\n'):
			self.assertEqual((), chk.evaluate(T2._ctx('tests/1\u201320/9.py', ok)), ok)
		self.assertEqual((), chk.evaluate(T2._ctx('tests/conftest.py', 'SuiteRunner(t).run()\n')))
	# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		from Df.Harness.Aspect.Checks.TestQualityHygieneCheck import TestQualityHygieneCheck
		chk = TestQualityHygieneCheck()
		bad_cases = (
			'from pathlib import Path\nimport unittest\nclass T9(unittest.TestCase):\n\tdef t1(self):\n\t\tp = Path(__file__).parents[2] / "rules/00-scope.md"\n\t\tself.assertTrue(bool(p.read_text()))\n',
			'import os as o, unittest\nclass T9(unittest.TestCase):\n\tdef t1(self):\n\t\tself.assertTrue(bool(list(o.walk(SCRIPTS_DIR))))\n',
			'from os import walk as w\nimport unittest\nclass T9(unittest.TestCase):\n\tdef t1(self):\n\t\tself.assertTrue(bool(list(w(SCRIPTS_DIR))))\n',
			'from Df.Harness.TestRunner.SuiteRunner import SuiteRunner as SR\nimport unittest\nclass T9(unittest.TestCase):\n\tdef t1(self):\n\t\tself.assertTrue(SR(tdir).run()["ok"])\n',
			'import unittest\nclass T9(unittest.TestCase):\n\tdef t1(self):\n\t\tdef _go():\n\t\t\treturn SuiteRunner(tdir).run()\n\t\tself.assertTrue(_go()["ok"])\n',
		)
		for src in bad_cases:
			self.assertTrue(bool(chk.evaluate(T2._ctx('tests/1\u201320/9.py', src))), src)
		ok_try = 'import unittest\nclass T9(unittest.TestCase):\n\tdef t1(self):\n\t\ttry:\n\t\t\twith patch.object(PytestWorkstealRunner, "run_for_suite"):\n\t\t\t\tself.assertTrue(SuiteRunner(tdir).run()["ok"])\n\t\tfinally:\n\t\t\tpass\n'
		self.assertEqual((), chk.evaluate(T2._ctx('tests/1\u201320/9.py', ok_try)))
	# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		from Df.Harness.Aspect.Checks.TestQualityHygieneCheck import TestQualityHygieneCheck
		from Df.Harness.Aspect.Checks.TestStructureHeaderCheck import TestStructureHeaderCheck
		from Df.Harness.Gate.CodeStyleChecker import CodeStyleChecker
		# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
		from Df.Harness.Runtime.CanaryWorkspaceBuilder import CanaryWorkspaceBuilder
		# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
		slp = TestSleepBudgetCheck()
		self.assertEqual(0.02, TestSleepBudgetCheck.MAX_WATCHDOG_SECONDS)
		ok_wd = "import subprocess\nenv = {'HARNESS_HOOK_WATCHDOG_SECONDS': '0.01'}\nstub = 'sleep(5)'\nsubprocess.run(['harness_hook_runner'], env=env)\nCanaryProbe(hang_timeout_seconds=0.01)\n"
		self.assertEqual((), slp.evaluate(T2._ctx('tests/1\u201320/9.py', ok_wd)))
		for bad_wd in ("env = {'HARNESS_HOOK_WATCHDOG_SECONDS': '0.0'}\n", "env = {'HARNESS_HOOK_WATCHDOG_SECONDS': '0.05'}\n", 'CanaryProbe(hang_timeout_seconds=0.0)\n', 'CanaryProbe(hang_timeout_seconds=0.05)\n'):
			self.assertTrue(bool(slp.evaluate(T2._ctx('tests/1\u201320/9.py', bad_wd))), bad_wd)
		# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
		snippet = CanaryWorkspaceBuilder.CANARY_TEST_SOURCE
		self.assertEqual([], CodeStyleChecker('tests/1\u201320/2.py', snippet, stage=Stage.PRE_TOOL, tool_name='write_file').check())
		self.assertEqual((), TestStructureHeaderCheck().evaluate(T2._ctx('tests/1\u201320/2.py', snippet)))
		self.assertEqual((), TestQualityHygieneCheck().evaluate(T2._ctx('tests/1\u201320/2.py', snippet)))
	# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		from Df.Harness.Aspect.Checks.TestQualityHygieneCheck import TestQualityHygieneCheck
		chk = TestQualityHygieneCheck()
		ok_cases = (
			'from pathlib import Path\nimport unittest\nclass T9(unittest.TestCase):\n\tdef t1(self):\n\t\tself.repo = REPO_ROOT\n\t\tself.assertEqual(0, len(list(self.tmp.rglob("*.py"))))\n',
			'from pathlib import Path\nimport unittest\nroot = Path(__file__).parents[2]\nclass T9(unittest.TestCase):\n\tdef t1(self):\n\t\troot = Path(td)\n\t\tstem = Path(__file__).stem\n\t\tself.assertEqual(0, len(list((root / stem).rglob("*.md"))))\n',
			'from ast import parse, walk\nfrom pathlib import Path\nimport unittest\nclass T9(unittest.TestCase):\n\tdef t1(self):\n\t\tt = parse((Path(__file__).parents[2] / "scripts/x.py").read_text())\n\t\tself.assertTrue(bool(list(walk(t))))\n',
			'import unittest\nclass T9(unittest.TestCase):\n\tdef t1(self):\n\t\tmatch mode:\n\t\t\tcase 1:\n\t\t\t\twith patch.object(PytestWorkstealRunner, "run_for_suite"):\n\t\t\t\t\tself.assertTrue(SuiteRunner(tdir).run()["ok"])\n',
		)
		for src in ok_cases:
			self.assertEqual((), chk.evaluate(T2._ctx('tests/1\u201320/9.py', src)), src)
		bad_cases = (
			'from pathlib import Path\nimport unittest\nclass T9(unittest.TestCase):\n\tFILES = list(SCRIPTS_DIR.rglob("*.py"))\n\tdef t1(self):\n\t\tself.assertTrue(bool(self.FILES))\n',
			'from pathlib import Path\nimport unittest\nclass T9(unittest.TestCase):\n\tclass _Inner:\n\t\tP = (REPO_ROOT / "rules/a.md").read_text()\n\tdef t1(self):\n\t\tself.assertTrue(bool(self._Inner.P))\n',
			'from pathlib import Path\nimport unittest\nclass T9(unittest.TestCase):\n\tdef t1(self):\n\t\tfor p in (REPO_ROOT / "rules").glob("*.md"):\n\t\t\tself.assertTrue(bool(p.read_text()))\n',
			'import os, unittest\nfrom pathlib import Path\nclass T9(unittest.TestCase):\n\tdef t1(self):\n\t\tself.assertTrue(bool(open(file=REPO_ROOT / "skills/x/SKILL.md").read()))\n',
			'import os, unittest\nfrom pathlib import Path\nclass T9(unittest.TestCase):\n\tdef t1(self):\n\t\tself.assertTrue(bool(list(os.walk(top=SCRIPTS_DIR))))\n',
			'from pathlib import Path\nimport unittest\nclass T9(unittest.TestCase):\n\tdef t1(self):\n\t\tself.assertTrue(bool(list(Path.rglob(REPO_ROOT, "*.py"))))\n',
		)
		for src in bad_cases:
			self.assertTrue(bool(chk.evaluate(T2._ctx('tests/1\u201320/9.py', src))), src)
	# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
	# @used-by :mod:`unittest`
	def t14(self) -> None:
		from Df.Harness.Aspect.Checks.TestQualityHygieneCheck import TestQualityHygieneCheck
		chk = TestQualityHygieneCheck()
		ok_cases = (
			'from pathlib import Path\nimport unittest\nclass T9(unittest.TestCase):\n\tdef t1(self):\n\t\tfor rel in ("rules/a.md", "skills/s/SKILL.md"):\n\t\t\tself.assertEqual("x", (Path(td) / rel).read_text())\n',
			'from pathlib import Path\nimport unittest\nclass T9(unittest.TestCase):\n\tdef t1(self):\n\t\tnm = (REPO_ROOT / "skills/s/SKILL.md").name\n\t\tself.assertEqual("x", (Path(td) / nm).read_text())\n',
			'from pathlib import Path\nimport unittest\nroot = Path(__file__).parents[2]\nclass T9(unittest.TestCase):\n\tdef _scan(self, root):\n\t\treturn list(root.rglob("*.py"))\n\tdef t1(self):\n\t\ttmp, ref = (Path(td), REPO_ROOT)\n\t\tself.assertEqual(0, len(list(tmp.rglob("*.py"))) + len(self._scan(tmp)))\n',
		)
		for src in ok_cases:
			self.assertEqual((), chk.evaluate(T2._ctx('tests/1\u201320/9.py', src)), src)
		bad_cases = (
			'import unittest\nclass T9(unittest.TestCase):\n\tdef t1(self):\n\t\tr, x = (SuiteRunner(tdir), 1)\n\t\tself.assertTrue(r.run()["ok"])\n',
			'from pathlib import Path\nimport unittest\nclass T9(unittest.TestCase):\n\tdef t1(self):\n\t\tself.assertTrue(bool([p.read_text() for p in (REPO_ROOT / "rules").glob("*.md")]))\n',
			'from pathlib import Path\nimport unittest\nclass T9(unittest.TestCase):\n\tdef t1(self):\n\t\tif True:\n\t\t\tp = REPO_ROOT / "rules/08-execution-and-tools.md"\n\t\tself.assertTrue(bool(p.read_text()))\n',
			'import unittest\nclass T9(unittest.TestCase):\n\tdef t1(self):\n\t\ttry:\n\t\t\tr = SuiteRunner(tdir)\n\t\tfinally:\n\t\t\tpass\n\t\tself.assertTrue(r.run()["ok"])\n',
			'from pathlib import Path\nimport unittest\nclass T9(unittest.TestCase):\n\tdef _h(self, xs=list(SCRIPTS_DIR.rglob("*.py"))):\n\t\treturn xs\n\tdef t1(self):\n\t\tself.assertTrue(bool(self._h()))\n',
		)
		for src in bad_cases:
			self.assertTrue(bool(chk.evaluate(T2._ctx('tests/1\u201320/9.py', src))), src)
	# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
	# @used-by :mod:`unittest`
	def t15(self) -> None:
		from Df.Harness.Aspect.Checks.TestQualityHygieneCheck import TestQualityHygieneCheck
		chk = TestQualityHygieneCheck()
		ok_cases = (
			'from pathlib import Path\nimport unittest\nroot = Path(__file__).parents[2]\nclass T9(unittest.TestCase):\n\tdef t1(self):\n\t\tfn = lambda root: list(root.rglob("*.py"))\n\t\tnm = Path("skills/s/SKILL.md").name\n\t\tself.assertEqual(0, len(fn(Path(td))) + len(Path(nm).read_text()))\n',
		)
		for src in ok_cases:
			self.assertEqual((), chk.evaluate(T2._ctx('tests/1\u201320/9.py', src)), src)
		bad_cases = (
			'from pathlib import Path\nimport unittest\nclass T9(unittest.TestCase):\n\tdef t1(self):\n\t\tp = Path("rules/08-execution-and-tools.md")\n\t\tself.assertTrue(bool(p.read_text()))\n',
			'from pathlib import Path\nimport unittest\nclass T9(unittest.TestCase):\n\tdef t1(self):\n\t\trel = "rules/08-execution-and-tools.md"\n\t\tself.assertTrue(bool((REPO_ROOT / rel).read_text()))\n',
			'from pathlib import Path\nimport unittest\nclass T9(unittest.TestCase):\n\tdef t1(self):\n\t\tfor rel in ("rules/a.md", "skills/s/SKILL.md"):\n\t\t\tself.assertTrue(bool(Path(rel).read_text()))\n',
			'from pathlib import Path\nimport unittest\nclass T9(unittest.TestCase):\n\tdef t1(self):\n\t\ttry:\n\t\t\tp = REPO_ROOT / "rules/08-execution-and-tools.md"\n\t\tfinally:\n\t\t\tself.assertTrue(bool(p.read_text()))\n',
			'from pathlib import Path\nimport unittest\nclass T9(unittest.TestCase):\n\tdef t1(self):\n\t\tif (p := REPO_ROOT / "rules/08-execution-and-tools.md").exists():\n\t\t\tself.assertTrue(bool(p.read_text()))\n',
		)
		for src in bad_cases:
			self.assertTrue(bool(chk.evaluate(T2._ctx('tests/1\u201320/9.py', src))), src)
	# 2026-12-29
	# "Extract TestLivePathSpecification to block live governed prose reads":
	# https://github.com/dmitry-ai/harness/issues/1200
	# @used-by :mod:`unittest`
	def t16(self) -> None:
		from Df.Harness.Aspect.Checks.TestLivePathSpecification import TestLivePathSpecification
		from Df.Harness.Aspect.Checks.TestQualityHygieneCheck import TestQualityHygieneCheck
		self.assertEqual(frozenset({'agents', 'platforms', 'references', 'rules', 'skills'}), TestLivePathSpecification.PROSE_SEGMENTS)
		chk = TestQualityHygieneCheck()
		bad_cases = (
			'from pathlib import Path\nimport unittest\nclass T9(unittest.TestCase):\n\t_WT = Path(__file__).resolve().parents[2]\n\tdef t1(self):\n\t\tself.assertIn("x", (self._WT / "agents/worker.md").read_text())\n',
			'from pathlib import Path\nimport unittest\nclass T9(unittest.TestCase):\n\t_REPO = REPO_ROOT\n\t@classmethod\n\tdef _r(cls):\n\t\treturn (cls._REPO / "platforms/codex.md").read_text()\n\tdef t1(self):\n\t\tself.assertTrue(bool(self._r()))\n',
			'from pathlib import Path\nimport unittest\nclass T9(unittest.TestCase):\n\t_WT = Path(__file__).parents[2]\n\tdef t1(self):\n\t\tself.assertTrue(bool((T9._WT / "references/turn-completion.md").read_text()))\n',
			'from pathlib import Path\nimport unittest\nclass T9(unittest.TestCase):\n\tdef t1(self):\n\t\tself.repo = REPO_ROOT\n\t\tself.assertTrue(bool((self.repo / "references/rules/execution-and-tdd.md").read_text()))\n',
			'from pathlib import Path\nimport unittest\nclass T9(unittest.TestCase):\n\tdef t1(self):\n\t\tself.assertTrue(bool(Path("agents/worker.md").read_text()))\n',
			'from pathlib import Path\nimport unittest\nclass T9(unittest.TestCase):\n\tdef t1(self):\n\t\tself.repo = REPO_ROOT\n\t\tself.assertTrue(bool(list(self.repo.rglob("*.py"))))\n',
		)
		for src in bad_cases:
			self.assertTrue(bool(chk.evaluate(T2._ctx('tests/1–20/9.py', src))), src)
	# 2026-12-29
	# "Extract TestLivePathSpecification to block live governed prose reads":
	# https://github.com/dmitry-ai/harness/issues/1200
	# @used-by :mod:`unittest`
	def t17(self) -> None:
		from Df.Harness.Aspect.Checks.TestQualityHygieneCheck import TestQualityHygieneCheck
		chk = TestQualityHygieneCheck()
		ok_cases = (
			'from pathlib import Path\nimport tempfile, unittest\nclass T9(unittest.TestCase):\n\tdef t1(self):\n\t\twith tempfile.TemporaryDirectory() as td:\n\t\t\tself.assertEqual("ok", (Path(td) / "agents/worker.md").read_text())\n',
			'from pathlib import Path\nimport unittest\nclass T9(unittest.TestCase):\n\tdef t1(self):\n\t\tself.wt = Path(td)\n\t\tself.assertEqual("ok", (self.wt / "platforms/codex.md").read_text())\n',
			'from pathlib import Path\nimport unittest\nclass T9(unittest.TestCase):\n\t_WT = Path(__file__).resolve().parents[2]\n\tdef t1(self):\n\t\tself.assertIn("class", (self._WT / "scripts/Foo.py").read_text())\n',
			'from pathlib import Path\nimport unittest\nclass T9(unittest.TestCase):\n\t_WT = Path(__file__).resolve().parents[2]\n\tdef t1(self):\n\t\tself.assertTrue((self._WT / "agents/worker.md").is_file())\n',
			'from pathlib import Path\nimport unittest\nclass T9(unittest.TestCase):\n\t_WT = Path(__file__).resolve().parents[2]\n\tdef t1(self):\n\t\tself._WT = Path(td)\n\t\tself.assertEqual("ok", (self._WT / "references/a.md").read_text())\n',
		)
		for src in ok_cases:
			self.assertEqual((), chk.evaluate(T2._ctx('tests/1–20/9.py', src)), src)