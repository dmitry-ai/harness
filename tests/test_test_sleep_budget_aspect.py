# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Implement Python CODE-1 and test-sleep budget checks in AspectCatalog": https://github.com/dmitry-ai/harness/issues/888
from __future__ import annotations
from pathlib import Path
from unittest import mock
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
# @used-by :meth:`TestSleepBudgetAspectTests.test_04_code_style_checker_pretool_and_staged_gates_enforce_test_sleep_budget()`
# @used-by :meth:`TestSleepBudgetAspectTests.test_05_r1_single_parse_pretool_policy_and_lite_non_deferral()`
def _git_init(repo: Path) -> None:
	for args in (('init', '-b', 'main'), ('config', 'user.email', 't@e.com'), ('config', 'user.name', 'T')):
		subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30, check=True)
# @used-by :mod:`unittest`
class TestSleepBudgetAspectTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_aspect_catalog_registers_python_style_and_hard_invariant_sleep_budget_lazily(self) -> None:
		from Df.Harness.Aspect.AspectCatalog import AspectCatalog
		from Df.Harness.Aspect.Polarity import Polarity
		from Df.Harness.Aspect.Stage import Stage
		from Df.Harness.Policy.PolicyPromptBuilder import PolicyPromptBuilder
		expected = frozenset({'code1.no_blank_lines', 'code1.single_quotes', 'code1.single_return', 'code1.tab_indent', 'code1.yoda', 'code4.test_sleep_budget'})
		self.assertEqual(expected, AspectCatalog.PYTHON_CODE_STYLE_ASPECT_IDS)
		check_mods = ('Df.Harness.Aspect.Checks.Code1NoBlankLinesCheck', 'Df.Harness.Aspect.Checks.Code1SingleQuotesCheck', 'Df.Harness.Aspect.Checks.Code1SingleReturnCheck', 'Df.Harness.Aspect.Checks.Code1TabIndentCheck', 'Df.Harness.Aspect.Checks.Code1YodaCheck', 'Df.Harness.Aspect.Checks.TestSleepBudgetCheck')
		for mod in check_mods:
			sys.modules.pop(mod, None)
		reg = AspectCatalog.build_registry()
		for mod in check_mods:
			self.assertNotIn(mod, sys.modules)
		spec = reg.get('code4.test_sleep_budget')
		self.assertIsNotNone(spec)
		assert None is not spec
		self.assertEqual(Polarity.HARD_INVARIANT, spec.polarity)
		self.assertFalse(spec.waivable)
		self.assertTrue(spec.ratchet_legacy)
		self.assertEqual(frozenset({Stage.PRE_TOOL, Stage.GIT_STAGED}), spec.stages)
		waivable_ids = {s.id for s in reg.waivable_specs()}
		self.assertNotIn('code4.test_sleep_budget', waivable_ids)
		prompt = PolicyPromptBuilder.build(reg, [{'text': 'hello'}])['prompt']
		self.assertNotIn('code4.test_sleep_budget', prompt)
	# @used-by :mod:`unittest`
	def test_02_code1_atomic_checks_share_single_analysis_and_match_baseline_ratchet(self) -> None:
		from Df.Harness.Aspect.AspectCatalog import AspectCatalog
		from Df.Harness.Aspect.GateEngine import GateEngine
		from Df.Harness.Aspect.Stage import Stage
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		from Df.Harness.Gate.CodeStyleAnalyzer import CodeStyleAnalyzer
		from Df.Harness.Gate.CodeStyleChecker import CodeStyleChecker
		bad_src = 'def f(x):\n\n    s = "hello"\n    if x == None:\n        return 1\n    return 2\n'
		calls = {'n': 0}
		orig = CodeStyleAnalyzer.analyze
		# @used-by :meth:`TestSleepBudgetAspectTests.test_02_code1_atomic_checks_share_single_analysis_and_match_baseline_ratchet()`
		def _spy(self_inst):
			calls['n'] += 1
			return orig(self_inst)
		code1_ids = AspectCatalog.PYTHON_CODE_STYLE_ASPECT_IDS - {'code4.test_sleep_budget'}
		with mock.patch.object(CodeStyleAnalyzer, 'analyze', _spy):
			tgt, ctx = StageAdapter.for_git_staged('scripts/demo.py', bad_src, baseline_text=None)
			res = GateEngine(AspectCatalog.sub_registry(code1_ids)).evaluate(Stage.GIT_STAGED, tgt, ctx)
		self.assertEqual(1, calls['n'])
		self.assertEqual('deny', res['decision'])
		got_ids = {v.aspect_id for v in res['violations']}
		self.assertEqual(code1_ids, got_ids)
		legacy_base = 'def f(x):\n    if x == None:\n        return 1\n    return 2\n'
		edited_ok = 'def f(x):\n    y = 1\n    if x == None:\n        return 1\n    return 2\n'
		self.assertEqual([], CodeStyleChecker('scripts/demo.py', edited_ok, baseline_source=legacy_base).check())
		edited_worse = 'def f(x):\n\n    if x == None:\n        return 1\n    return 2\n'
		errs = CodeStyleChecker('scripts/demo.py', edited_worse, baseline_source=legacy_base).check()
		self.assertEqual(1, len(errs))
		self.assertIn('Blank line', errs[0])
	# @used-by :mod:`unittest`
	def test_03_test_sleep_budget_blocks_direct_sleep_unoverridden_canary_and_watchdog_and_exempts_live(self) -> None:
		from Df.Harness.Aspect.AspectCatalog import AspectCatalog
		from Df.Harness.Aspect.GateEngine import GateEngine
		from Df.Harness.Aspect.Stage import Stage
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		eng = GateEngine(AspectCatalog.sub_registry({'code4.test_sleep_budget'}))
		# @used-by :meth:`TestSleepBudgetAspectTests.test_03_test_sleep_budget_blocks_direct_sleep_unoverridden_canary_and_watchdog_and_exempts_live()`
		def _run(rel: str, src: str, base: str | None=None) -> dict:
			tgt, ctx = StageAdapter.for_git_staged(rel, src, baseline_text=base)
			return eng.evaluate(Stage.GIT_STAGED, tgt, ctx)
		self.assertEqual('deny', _run('tests/test_a.py', 'import time\ndef test_x():\n\ttime.sleep(0.5)\n')['decision'])
		self.assertEqual('allow', _run('tests/test_a.py', 'import time\ndef test_x():\n\ttime.sleep(0.05)\n')['decision'])
		self.assertEqual('allow', _run('tests/live/test_a.py', 'import time\ndef test_x():\n\ttime.sleep(5.0)\n')['decision'])
		self.assertEqual('allow', _run('scripts/a.py', 'import time\ndef f():\n\ttime.sleep(5.0)\n')['decision'])
		canary_bad = "def test_hang():\n\tstub = 'import time; time.sleep(5)'\n\tpromote_runtime_snapshot(repo, store_dir=store)\n"
		canary_ok = "def test_hang():\n\tstub = 'import time; time.sleep(5)'\n\tpromote_runtime_snapshot(repo, store_dir=store, hang_timeout_seconds=0.15)\n"
		canary_hi = "def test_hang():\n\tCanaryProbe(repo, hang_timeout_seconds=2.0).run()\n"
		self.assertEqual('deny', _run('tests/test_c.py', canary_bad)['decision'])
		self.assertEqual('allow', _run('tests/test_c.py', canary_ok)['decision'])
		self.assertEqual('deny', _run('tests/test_c.py', canary_hi)['decision'])
		wd_bad = "import subprocess\ndef test_wd():\n\tstub = 'import time; time.sleep(5)'\n\trunner = base / 'harness_hook_runner.py'\n\tsubprocess.run([str(runner)], stdin=subprocess.DEVNULL, timeout=5)\n"
		wd_ok = "import subprocess\ndef test_wd():\n\tstub = 'import time; time.sleep(5)'\n\tenv = {'HARNESS_HOOK_WATCHDOG_SECONDS': '0.15'}\n\trunner = base / 'harness_hook_runner.py'\n\tsubprocess.run([str(runner)], env=env, stdin=subprocess.DEVNULL, timeout=5)\n"
		wd_hi = "def test_wd():\n\tenv = {'HARNESS_HOOK_WATCHDOG_SECONDS': '2.0'}\n"
		self.assertEqual('deny', _run('tests/test_w.py', wd_bad)['decision'])
		self.assertEqual('allow', _run('tests/test_w.py', wd_ok)['decision'])
		self.assertEqual('deny', _run('tests/test_w.py', wd_hi)['decision'])
		base_legacy = 'import time\ndef test_old():\n\ttime.sleep(1.0)\n'
		edit_same = '# comment\nimport time\ndef test_old():\n\ttime.sleep(1.0)\n'
		edit_new = 'import time\ndef test_old():\n\ttime.sleep(1.0)\n\ttime.sleep(0.8)\n'
		self.assertEqual('allow', _run('tests/test_leg.py', edit_same, base=base_legacy)['decision'])
		self.assertEqual('deny', _run('tests/test_leg.py', edit_new, base=base_legacy)['decision'])
	# @used-by :mod:`unittest`
	def test_04_code_style_checker_pretool_and_staged_gates_enforce_test_sleep_budget(self) -> None:
		from Df.Harness.Gate.CodeStyleChecker import CodeStyleChecker
		from Df.Harness.Gate.CodeStylePreToolGate import CodeStylePreToolGate
		from Df.Harness.Gate.CodeStyleStagedGate import CodeStyleStagedGate
		bad_test = 'import time\ndef test_slow():\n\ttime.sleep(1.2)\n'
		errs = CodeStyleChecker('tests/test_slow.py', bad_test).check()
		self.assertTrue(any(('CODE-4' in e and '0.5' in e for e in errs)))
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			_git_init(repo)
			(repo / 'tests').mkdir()
			tp = repo / 'tests/test_slow.py'
			tp.write_text(bad_test, encoding='utf-8')
			pre_err = CodeStylePreToolGate().check('write_file', {'Path': str(tp), 'Content': bad_test}, {'cwd': str(repo)})
			self.assertIsNotNone(pre_err)
			assert None is not pre_err
			self.assertIn('CODE-4', pre_err)
			staged_errs = CodeStyleStagedGate(repo, ['tests/test_slow.py'], use_index=False).verify()
			self.assertTrue(any(('CODE-4' in e for e in staged_errs)))
	# @used-by :mod:`unittest`
	def test_05_r1_single_parse_pretool_policy_and_lite_non_deferral(self) -> None:
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
		from Df.Harness.Gate.CodeStyleChecker import CodeStyleChecker
		from Df.Harness.Gate.CodeStylePreToolGate import CodeStylePreToolGate
		from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
		import ast
		bad_all = 'import time\ndef f(x):\n\n    s = "hi"\n    if x == None:\n        time.sleep(1.0)\n        return 1\n    return 2\n'
		parse_calls = {'n': 0}
		orig_parse = ast.parse
		# @used-by :meth:`TestSleepBudgetAspectTests.test_05_r1_single_parse_pretool_policy_and_lite_non_deferral()`
		def _spy_parse(*a, **kw):
			parse_calls['n'] += 1
			return orig_parse(*a, **kw)
		with mock.patch('ast.parse', side_effect=_spy_parse):
			errs = CodeStyleChecker('tests/test_mix.py', bad_all).check()
		self.assertEqual(1, parse_calls['n'])
		self.assertTrue(errs[0].startswith('CODE-4 ('))
		self.assertFalse(GateEnforcementPolicy.can_defer_pre_tool_violation('code_style', '; '.join(errs[:3])))
		self.assertTrue(GateEnforcementPolicy.can_defer_pre_tool_violation('code_style', 'CODE-1: Blank line(s) in scripts/CODE-4_demo.py at line(s) [2]'))
		pol = TurnAspectPolicy.from_dict({'effective': {'grants': {'code1.no_blank_lines': ['code_file'], 'code1.single_quotes': ['code_file'], 'code1.single_return': ['code_file'], 'code1.tab_indent': ['code_file'], 'code1.yoda': ['code_file']}, 'restrictions': {}}, 'policy_sha256': 's'})
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			_git_init(repo)
			(repo / 'scripts').mkdir()
			sp = repo / 'scripts/demo.py'
			with mock.patch.object(StageAdapter, 'resolve_policy_for_pre_tool', return_value=pol):
				self.assertIsNone(CodeStylePreToolGate().check('write_file', {'Path': str(sp), 'Content': 'def f(x):\n\n    return "hi"\n'}, {'cwd': str(repo)}))
				(repo / 'tests').mkdir()
				tp = repo / 'tests/test_waive.py'
				err_sleep = CodeStylePreToolGate().check('write_file', {'Path': str(tp), 'Content': bad_all}, {'cwd': str(repo)})
				self.assertIsNotNone(err_sleep)
				assert None is not err_sleep
				self.assertTrue(err_sleep.startswith('CODE-4 ('))
	# @used-by :mod:`unittest`
	def test_06_r1_test_sleep_budget_ast_scoping_and_line_order(self) -> None:
		from Df.Harness.Aspect.AspectCatalog import AspectCatalog
		from Df.Harness.Aspect.GateEngine import GateEngine
		from Df.Harness.Aspect.Stage import Stage
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		eng = GateEngine(AspectCatalog.sub_registry({'code4.test_sleep_budget'}))
		cross_fn = "import subprocess\ndef test_01_ok():\n\tenv = {'HARNESS_HOOK_WATCHDOG_SECONDS': '0.15'}\n\treturn env\ndef test_02_bad():\n\tstub = 'import time; time.sleep(5)'\n\trunner = base / 'harness_hook_runner.py'\n\tsubprocess.run([str(runner)], stdin=subprocess.DEVNULL, timeout=5)\n"
		t1, c1 = StageAdapter.for_git_staged('tests/test_cross.py', cross_fn)
		self.assertEqual('deny', eng.evaluate(Stage.GIT_STAGED, t1, c1)['decision'])
		nested_src = "def test_outer():\n\tstub = 'import time; time.sleep(5)'\n\tdef _inner():\n\t\tpromote_runtime_snapshot(repo)\n\t_inner()\n"
		t2, c2 = StageAdapter.for_git_staged('tests/test_nested.py', nested_src)
		self.assertEqual(1, len(eng.evaluate(Stage.GIT_STAGED, t2, c2)['violations']))
		pre_stub = "def test_base():\n\tpromote_runtime_snapshot(repo, store_dir=store)\n\tstub = 'import time; time.sleep(5)'\n\tpromote_runtime_snapshot(repo, store_dir=store, hang_timeout_seconds=0.15)\n"
		t3, c3 = StageAdapter.for_git_staged('tests/test_order.py', pre_stub)
		self.assertEqual('allow', eng.evaluate(Stage.GIT_STAGED, t3, c3)['decision'])
		top_hi = 'CanaryProbe(repo, hang_timeout_seconds=2.0).run()\n'
		t4, c4 = StageAdapter.for_git_staged('tests/test_top.py', top_hi)
		self.assertEqual('deny', eng.evaluate(Stage.GIT_STAGED, t4, c4)['decision'])
if '__main__' == __name__:
	unittest.main()