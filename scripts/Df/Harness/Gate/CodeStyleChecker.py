# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any, TYPE_CHECKING
from Df.Harness.Gate.CodeStyleAnalyzer import CodeStyleAnalyzer
if TYPE_CHECKING:
	from Df.Harness.Aspect.Stage import Stage
	from Df.Harness.Aspect.StageContext import StageContext
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
# 2026-12-24 "Implement Python CODE-1 and test-sleep budget checks in AspectCatalog": https://github.com/dmitry-ai/harness/issues/888
class CodeStyleChecker:
	# @used-by :func:`agent_tools.code_style_gate.check_python_style_violations()`
	# @used-by :meth:`Df.Harness.Gate.CodeStylePreToolGate.CodeStylePreToolGate.__check_python()`
	# @used-by :meth:`Df.Harness.Gate.CodeStyleStagedGate.CodeStyleStagedGate.verify()`
	# @used-by :meth:`test_df_harness_s11_wave2b.DfHarnessS11Wave2bTests.test_gate_classes_enforce_python_and_pretool_checks()`
	# @used-by :meth:`test_df_harness_s11_wave2b_gate.DfHarnessS11Wave2bGateTests.test_gate_analyzers_and_checkers()`
	# @used-by :meth:`test_test_sleep_budget_aspect.TestSleepBudgetAspectTests.test_02_code1_atomic_checks_share_single_analysis_and_match_baseline_ratchet()`
	# @used-by :meth:`test_test_sleep_budget_aspect.TestSleepBudgetAspectTests.test_04_code_style_checker_pretool_and_staged_gates_enforce_test_sleep_budget()`
	# @used-by :meth:`test_test_sleep_budget_aspect.TestSleepBudgetAspectTests.test_05_r1_single_parse_pretool_policy_and_lite_non_deferral()`
	def __init__(self, path: str | Path, source: str, *, baseline_source: str | None=None, policy: Any=None, stage: Stage | None=None, tool_name: str | None=None) -> None:
		self.__path = path
		self.__source = source
		self.__baseline_source = baseline_source
		self.__policy = policy
		self.__stage = stage
		self.__tool_name = tool_name
	# @used-by :meth:`CodeStyleChecker.analyze_context()`
	@staticmethod
	def __analyze_ctx_cached(ctx: StageContext) -> dict | None:
		# @used-by :meth:`CodeStyleChecker.__analyze_ctx_cached()`
		def _compute() -> dict | None:
			r: dict | None = None
			tree = ctx.py_ast()
			if None is not tree:
				raw = CodeStyleAnalyzer(ctx.raw_text(), tree=tree).analyze()
				r = raw if not raw['syntax_error'] else None
			return r
		return ctx.get_or_compute('py_style_analysis', _compute)
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1NoBlankLinesCheck.Code1NoBlankLinesCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1SingleQuotesCheck.Code1SingleQuotesCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1SingleReturnCheck.Code1SingleReturnCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1TabIndentCheck.Code1TabIndentCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1YodaCheck.Code1YodaCheck.evaluate()`
	@classmethod
	def analyze_context(cls, ctx: StageContext) -> tuple[dict | None, dict | None]:
		cur, base = (None, None)
		if ctx.target.path.lower().endswith('.py'):
			cur = cls.__analyze_ctx_cached(ctx)
			if None is not cur and None is not ctx.baseline_text():
				base = cls.__analyze_ctx_cached(ctx.for_baseline())
		return (cur, base)
	# @used-by :func:`agent_tools.code_style_gate.check_python_style_violations()`
	# @used-by :meth:`Df.Harness.Gate.CodeStylePreToolGate.CodeStylePreToolGate.__check_python()`
	# @used-by :meth:`Df.Harness.Gate.CodeStyleStagedGate.CodeStyleStagedGate.verify()`
	# @used-by :meth:`test_df_harness_s11_wave2b.DfHarnessS11Wave2bTests.test_gate_classes_enforce_python_and_pretool_checks()`
	# @used-by :meth:`test_df_harness_s11_wave2b_gate.DfHarnessS11Wave2bGateTests.test_gate_analyzers_and_checkers()`
	# @used-by :meth:`test_test_sleep_budget_aspect.TestSleepBudgetAspectTests.test_02_code1_atomic_checks_share_single_analysis_and_match_baseline_ratchet()`
	# @used-by :meth:`test_test_sleep_budget_aspect.TestSleepBudgetAspectTests.test_04_code_style_checker_pretool_and_staged_gates_enforce_test_sleep_budget()`
	# @used-by :meth:`test_test_sleep_budget_aspect.TestSleepBudgetAspectTests.test_05_r1_single_parse_pretool_policy_and_lite_non_deferral()`
	def check(self) -> list[str]:
		from Df.Harness.Aspect.AspectCatalog import AspectCatalog
		from Df.Harness.Aspect.GateEngine import GateEngine
		from Df.Harness.Aspect.Stage import Stage
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		rel = Path(self.__path).as_posix()
		eff_stage = self.__stage if None is not self.__stage else Stage.GIT_STAGED
		if Stage.PRE_TOOL == eff_stage:
			tgt, ctx = StageAdapter.for_pre_tool({'toolCall': {'name': self.__tool_name or 'edit_file', 'args': {'Path': rel}}}, raw_text=self.__source, baseline_text=self.__baseline_source, surface='code_file', allow_disk_baseline=False, policy=self.__policy)
		else:
			tgt, ctx = StageAdapter.for_git_staged(rel, self.__source, baseline_text=self.__baseline_source, surface='code_file', policy=self.__policy)
		res = GateEngine(AspectCatalog.sub_registry(AspectCatalog.PYTHON_CODE_STYLE_ASPECT_IDS)).evaluate(eff_stage, tgt, ctx)
		return [v.message for v in res['violations']]