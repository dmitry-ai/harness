# 2026-11-28 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.Grounding.AnswerAuditContext import AnswerAuditContext
from Df.Harness.Grounding.DfAnalysisValidator import DfAnalysisValidator
from Df.Harness.Grounding.HeadingTreeParser import HeadingTreeParser
from Df.Harness.Grounding.MixedTurnProblemSchema import MixedTurnProblemSchema
from Df.Harness.Grounding.StandaloneProblemSchema import StandaloneProblemSchema
# 2026-11-28 "Wire ProblemReportEvaluator into answer-check, answer-prepare, Stop Gate, TurnAuditor, and CrashAuditor": https://github.com/dmitry-ai/harness/issues/430
# @used-by :func:`Df.Harness.lib.blocked_report_ops._run_runner_audits()`
# @used-by :func:`Df.Harness.lib.completion_commands._collect_check_payload()`
# @used-by :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__problem_report_messages()`
class ProblemReportEvaluator:
	# 2026-12-05 "Allow continuation blocked reports and progress-aware ThrashCircuitState": https://github.com/dmitry-ai/harness/issues/548
	# @used-by :meth:`ProblemReportEvaluator.from_context()`
	def __init__(self, root: Path | None, turn: dict[str, Any] | None, turn_state: dict[str, Any] | None, response: str | None, *, requests: list | tuple=(), native: dict[str, Any] | None=None, blocked_report: bool=False) -> None:
		self.__root = root
		self.__turn = turn
		self.__turn_state = turn_state
		self.__response = response or ''
		self.__requests = requests
		self.__native = native
		self.__blocked_report = bool(blocked_report)
		# 2026-12-27 "Defer PreTool policy loading and inject AnswerAuditContext across completion": https://github.com/dmitry-ai/harness/issues/1038
		self.__policy: Any = None
	# @used-by :func:`Df.Harness.lib.blocked_report_ops._run_runner_audits()`
	@staticmethod
	def check_runner(runner: Any) -> None:
		reqs = (runner.turn or {}).get('requests') or () if isinstance(getattr(runner, 'turn', None), dict) else ()
		# 2026-12-05 "Allow continuation blocked reports and progress-aware ThrashCircuitState": https://github.com/dmitry-ai/harness/issues/548
		# 2026-12-27 "Defer PreTool policy loading and inject AnswerAuditContext across completion": https://github.com/dmitry-ai/harness/issues/1038
		pol_fn = getattr(runner, 'active_policy', None)
		ctx = AnswerAuditContext(runner.root, native=getattr(runner, 'native', None), policy=pol_fn() if callable(pol_fn) else None, requests=reqs, turn=runner.turn, turn_state=runner.value)
		chk = ProblemReportEvaluator.from_context(runner.response, ctx, blocked_report=bool(getattr(runner, 'blocked_report', False))).evaluate()
		runner.value['problem_report_check'] = chk
		if not chk['verified']:
			runner._fail_gate('problem_report', '; '.join(chk['violations']))
	# @used-by :func:`Df.Harness.lib.completion_commands._collect_check_payload()`
	# @used-by :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__problem_report_messages()`
	# @used-by :meth:`ProblemReportEvaluator.check_runner()`
	def evaluate(self) -> dict[str, Any]:
		# 2026-12-05 "Allow continuation blocked reports and progress-aware ThrashCircuitState": https://github.com/dmitry-ai/harness/issues/548
		# 2026-12-27 "Defer PreTool policy loading and inject AnswerAuditContext across completion": https://github.com/dmitry-ai/harness/issues/1038
		turn_ctx = AnswerAuditContext(self.__root, native=self.__native, policy=self.__policy, requests=self.__requests, turn=self.__turn, turn_state=self.__turn_state).turn_context(blocked_report=self.__blocked_report)
		# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
		# 2026-12-07 "Wire heading_numbering gate across Harness completion pipelines with fixture migration": https://github.com/dmitry-ai/harness/issues/586
		# 2026-12-14 "Implement typed epistemic and Pareto candidate admissibility core": https://github.com/dmitry-ai/harness/issues/720
		violations, quality = DfAnalysisValidator(self.__response, requests=self.__requests, mode='auto', turn_context=turn_ctx).validate_with_telemetry(include_scatter_banner=False, include_heading_numbering=False)
		return {'verified': not violations, 'violations': violations, 'analysis_quality': quality}
	# 2026-12-27 "Defer PreTool policy loading and inject AnswerAuditContext across completion": https://github.com/dmitry-ai/harness/issues/1038
	# @used-by :func:`Df.Harness.lib.completion_commands._collect_check_payload()`
	# @used-by :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__problem_report_messages()`
	# @used-by :meth:`ProblemReportEvaluator.check_runner()`
	@classmethod
	def from_context(cls, response: str | None, ctx: AnswerAuditContext, *, blocked_report: bool=False) -> ProblemReportEvaluator:
		obj = cls(ctx.root, ctx.turn, ctx.turn_state, response, requests=ctx.requests, native=ctx.native, blocked_report=blocked_report)
		obj.__policy = ctx.policy
		return obj
	# @used-by :func:`Df.Harness.lib.hook_crash_ops.dfh_response_documents_hook_crash_structured()`
	@staticmethod
	def has_problem_sections(text: str) -> bool:
		roots = HeadingTreeParser(text or '').parse()
		return MixedTurnProblemSchema.has_mixed_sections(roots) or StandaloneProblemSchema.has_any_problem_block(roots)
