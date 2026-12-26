# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from typing import Any
from Df.Harness.lib.grounding_md import dfh_markdown_table_issues
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
# 2026-11-28 "Implement hierarchical mixed-turn DOC-5 parser and problem-issue specification": https://github.com/dmitry-ai/harness/issues/428
# 2026-12-14 "Implement typed epistemic and Pareto candidate admissibility core": https://github.com/dmitry-ai/harness/issues/720
# 2026-12-24 "Switch DfAnalysisValidator facade onto GateEngine with remaining analysis checks": https://github.com/dmitry-ai/harness/issues/885
class DfAnalysisValidator:
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_analysis_check()`
	# @used-by :func:`agent_tools.statements.validate_df_analysis()`
	# @used-by :meth:`Df.Harness.Grounding.CliCommandAuditor.CliCommandAuditor.response_turn_gate_issues()`
	# @used-by :meth:`Df.Harness.Grounding.Doc5ReplayAuditor.Doc5ReplayAuditor.__run_contrast_checks()`
	# @used-by :meth:`Df.Harness.Grounding.ProblemReportEvaluator.ProblemReportEvaluator.evaluate()`
	# @used-by :meth:`DfAnalysisValidator.analysis_gate_issues()`
	# @used-by tests/21–40/25.py::T25::t3
	# @used-by tests/21–40/36.py
	# @used-by tests/21–40/36.py::T36::t8
	def __init__(self, response: str, *, requests: list | tuple=(), mode: str='auto', turn_context: dict | None=None) -> None:
		self.__response = response
		self.__requests = requests
		self.__mode = mode
		self.__turn_context = turn_context
	# 2026-12-24 "Switch DfAnalysisValidator facade onto GateEngine with remaining analysis checks": https://github.com/dmitry-ai/harness/issues/885
	# @used-by :meth:`DfAnalysisValidator.validate_with_telemetry()`
	@staticmethod
	def __resolve_policy(turn_context: dict | None) -> Any:
		from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
		tc = turn_context if isinstance(turn_context, dict) else {}
		raw = tc.get('aspect_policy')
		if isinstance(raw, TurnAspectPolicy):
			r: Any = raw
		elif isinstance(raw, Mapping):
			r = TurnAspectPolicy.from_dict(raw)
		elif any((None is not tc.get(k) for k in ('native', 'root', 'turn', 'turn_key', 'turn_state', 'turns_dir'))):
			from Df.Harness.Gate.PlanDeliverableSpecification import PlanDeliverableSpecification
			r = PlanDeliverableSpecification.resolve_answer_policy(root=tc.get('root'), turns_dir=tc.get('turns_dir'), conversation_id=tc.get('conversation_id'), turn_key=tc.get('turn_key'), turn=tc.get('turn'), native=tc.get('native'), turn_state=tc.get('turn_state'))
		else:
			r = TurnAspectPolicy.empty()
		return r
	# 2026-12-22 "Honor explicit SCOPE-1 Markdown table permission across DOC-4 gates": https://github.com/dmitry-ai/harness/issues/831
	# 2026-12-23 "Migrate DOC-4 consumers to TurnAspectPolicy and retire MarkdownTablePermissionSpecification": https://github.com/dmitry-ai/harness/issues/855
	# @used-by :func:`agent_tools.statements.analysis_gate_issues()`
	@classmethod
	def analysis_gate_issues(cls, response: str, *, requests: list | tuple=(), turn_context: dict | None=None) -> list[str]:
		tc = turn_context if isinstance(turn_context, dict) else {}
		tbl_raw = dfh_markdown_table_issues(response)
		if not tbl_raw:
			tbl_errs: list[str] = []
		else:
			# 2026-12-23 "Switch completion and grounding consumers atomically to composite GateEngine": https://github.com/dmitry-ai/harness/issues/869
			from Df.Harness.Gate.PlanDeliverableSpecification import PlanDeliverableSpecification
			pol = PlanDeliverableSpecification.resolve_answer_policy(root=tc.get('root'), turn=tc.get('turn'), native=tc.get('native'), turn_state=tc.get('turn_state'))
			tbl_errs = PlanDeliverableSpecification.evaluate_answer_aspects(response, ('doc4.markdown_table',), policy=pol)
		return [*tbl_errs, *cls(response, requests=requests, mode='auto', turn_context=turn_context).validate()]
	# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
	# 2026-12-07 "Wire heading_numbering gate across Harness completion pipelines with fixture migration": https://github.com/dmitry-ai/harness/issues/586
	# 2026-12-14 "Implement typed epistemic and Pareto candidate admissibility core": https://github.com/dmitry-ai/harness/issues/720
	# @used-by :func:`agent_tools.statements.validate_df_analysis()`
	# @used-by :meth:`Df.Harness.Grounding.CliCommandAuditor.CliCommandAuditor.response_turn_gate_issues()`
	# @used-by :meth:`Df.Harness.Grounding.Doc5ReplayAuditor.Doc5ReplayAuditor.__run_contrast_checks()`
	# @used-by :meth:`DfAnalysisValidator.analysis_gate_issues()`
	# @used-by tests/21–40/25.py::T25::t3
	# @used-by tests/21–40/36.py
	# @used-by tests/21–40/36.py::T36::t8
	def validate(self, *, include_scatter_banner: bool=True, include_heading_numbering: bool=True) -> list[str]:
		return self.validate_with_telemetry(include_scatter_banner=include_scatter_banner, include_heading_numbering=include_heading_numbering)[0]
	# 2026-12-14 "Implement typed epistemic and Pareto candidate admissibility core": https://github.com/dmitry-ai/harness/issues/720
	# 2026-12-24 "Switch DfAnalysisValidator facade onto GateEngine with remaining analysis checks": https://github.com/dmitry-ai/harness/issues/885
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_analysis_check()`
	# @used-by :meth:`Df.Harness.Grounding.ProblemReportEvaluator.ProblemReportEvaluator.evaluate()`
	# @used-by :meth:`DfAnalysisValidator.validate()`
	# @used-by tests/21–40/25.py::T25::t3
	def validate_with_telemetry(self, *, include_scatter_banner: bool=True, include_heading_numbering: bool=True) -> tuple[list[str], dict[str, Any]]:
		from Df.Harness.Aspect.AspectCatalog import AspectCatalog
		from Df.Harness.Aspect.GateEngine import GateEngine
		from Df.Harness.Aspect.Stage import Stage
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		active = set(AspectCatalog.DF_ANALYSIS_ASPECT_IDS)
		if not include_scatter_banner:
			active.discard('file6.scatter_banner')
		if not include_heading_numbering:
			active.discard('doc4.heading_numbering')
		pol = self.__resolve_policy(self.__turn_context)
		tgt, ctx = StageAdapter.for_answer_prepare(self.__response or '', extra={'mode': self.__mode, 'requests': self.__requests, 'turn_context': self.__turn_context}, policy=pol)
		dec = GateEngine(AspectCatalog.sub_registry(active)).evaluate(Stage.ANSWER_PREPARE, tgt, ctx, policy=pol)
		return ([v.message for v in dec['violations']], ctx.heading_tree().finalize_telemetry())