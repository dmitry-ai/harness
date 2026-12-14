# 2026-11-28 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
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
	# @used-by :func:`Df.Harness.lib.completion_commands._collect_check_payload()`
	# @used-by :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__problem_report_messages()`
	# @used-by :meth:`ProblemReportEvaluator.check_runner()`
	# @used-by :meth:`test_cross_gate_readonly_and_lite_regressions.CrossGateReadOnlyAndLiteRegressionsTests.test_03_cross_turn_problem_issue_provenance_antireuse_and_omitted_disclosure()`
	# @used-by :meth:`test_cross_turn_issue_provenance.CrossTurnIssueProvenanceTests.test_admits_unreported_same_conversation_issue_from_earlier_turn()`
	# @used-by :meth:`test_cross_turn_issue_provenance.CrossTurnIssueProvenanceTests.test_preserves_check_completeness_omitted_created_problem_issue_with_earlier_turn_issue()`
	# @used-by :meth:`test_epistemic_admissibility.EpistemicAdmissibilityTests.test_07_excluded_options_ignored_by_parser_and_scatter_banner_and_telemetry()`
	# @used-by :meth:`test_heading_numbering_gates.HeadingNumberingGatesTests.test_01_df_analysis_validator_and_problem_report_separation()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_02_standalone_scatter_banner_split_blocks_under_active_and_prepared_lite()`
	# @used-by :meth:`test_problem_report_governance.ProblemReportGovernanceTests.test_problem_report_evaluator_answer_gates_preparer_and_stop_gate_pipeline()`
	# @used-by :meth:`test_turn_issue_disclosure.TurnIssueDisclosureTests.test_mixed_code_turn_causal_ordering_and_timestamp_fallback()`
	# @used-by :meth:`test_turn_issue_disclosure.TurnIssueDisclosureTests.test_readonly_scratch_paths_foreign_cid_and_precedence_isolation()`
	# @used-by :meth:`test_turn_issue_disclosure.TurnIssueDisclosureTests.test_step_295_readonly_and_code_editing_mixed_turns_enforce_omitted_created_problem_issue()`
	def __init__(self, root: Path | None, turn: dict[str, Any] | None, turn_state: dict[str, Any] | None, response: str | None, *, requests: list | tuple=(), native: dict[str, Any] | None=None, blocked_report: bool=False) -> None:
		self.__root = root
		self.__turn = turn
		self.__turn_state = turn_state
		self.__response = response or ''
		self.__requests = requests
		self.__native = native
		self.__blocked_report = bool(blocked_report)
	# @used-by :func:`Df.Harness.lib.blocked_report_ops._run_runner_audits()`
	# @used-by :meth:`test_problem_report_governance.ProblemReportGovernanceTests.test_problem_report_evaluator_answer_gates_preparer_and_stop_gate_pipeline()`
	@staticmethod
	def check_runner(runner: Any) -> None:
		reqs = (runner.turn or {}).get('requests') or () if isinstance(getattr(runner, 'turn', None), dict) else ()
		# 2026-12-05 "Allow continuation blocked reports and progress-aware ThrashCircuitState": https://github.com/dmitry-ai/harness/issues/548
		chk = ProblemReportEvaluator(runner.root, runner.turn, runner.value, runner.response, requests=reqs, native=getattr(runner, 'native', None), blocked_report=bool(getattr(runner, 'blocked_report', False))).evaluate()
		runner.value['problem_report_check'] = chk
		if not chk['verified']:
			runner._fail_gate('problem_report', '; '.join(chk['violations']))
	# @used-by :func:`Df.Harness.lib.completion_commands._collect_check_payload()`
	# @used-by :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__problem_report_messages()`
	# @used-by :meth:`ProblemReportEvaluator.check_runner()`
	# @used-by :meth:`test_cross_gate_readonly_and_lite_regressions.CrossGateReadOnlyAndLiteRegressionsTests.test_03_cross_turn_problem_issue_provenance_antireuse_and_omitted_disclosure()`
	# @used-by :meth:`test_cross_turn_issue_provenance.CrossTurnIssueProvenanceTests.test_admits_unreported_same_conversation_issue_from_earlier_turn()`
	# @used-by :meth:`test_cross_turn_issue_provenance.CrossTurnIssueProvenanceTests.test_preserves_check_completeness_omitted_created_problem_issue_with_earlier_turn_issue()`
	# @used-by :meth:`test_epistemic_admissibility.EpistemicAdmissibilityTests.test_07_excluded_options_ignored_by_parser_and_scatter_banner_and_telemetry()`
	# @used-by :meth:`test_heading_numbering_gates.HeadingNumberingGatesTests.test_01_df_analysis_validator_and_problem_report_separation()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_02_standalone_scatter_banner_split_blocks_under_active_and_prepared_lite()`
	# @used-by :meth:`test_problem_report_governance.ProblemReportGovernanceTests.test_problem_report_evaluator_answer_gates_preparer_and_stop_gate_pipeline()`
	# @used-by :meth:`test_turn_issue_disclosure.TurnIssueDisclosureTests.test_mixed_code_turn_causal_ordering_and_timestamp_fallback()`
	# @used-by :meth:`test_turn_issue_disclosure.TurnIssueDisclosureTests.test_readonly_scratch_paths_foreign_cid_and_precedence_isolation()`
	# @used-by :meth:`test_turn_issue_disclosure.TurnIssueDisclosureTests.test_step_295_readonly_and_code_editing_mixed_turns_enforce_omitted_created_problem_issue()`
	def evaluate(self) -> dict[str, Any]:
		# 2026-12-05 "Allow continuation blocked reports and progress-aware ThrashCircuitState": https://github.com/dmitry-ai/harness/issues/548
		turn_ctx = {'root': self.__root, 'turn': self.__turn, 'turn_state': self.__turn_state, 'native': self.__native, 'blocked_report': self.__blocked_report}
		# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
		# 2026-12-07 "Wire heading_numbering gate across Harness completion pipelines with fixture migration": https://github.com/dmitry-ai/harness/issues/586
		# 2026-12-14 "Implement typed epistemic and Pareto candidate admissibility core": https://github.com/dmitry-ai/harness/issues/720
		violations, quality = DfAnalysisValidator(self.__response, requests=self.__requests, mode='auto', turn_context=turn_ctx).validate_with_telemetry(include_scatter_banner=False, include_heading_numbering=False)
		return {'verified': not violations, 'violations': violations, 'analysis_quality': quality}
	# @used-by :func:`Df.Harness.lib.hook_crash_ops.dfh_response_documents_hook_crash_structured()`
	@staticmethod
	def has_problem_sections(text: str) -> bool:
		roots = HeadingTreeParser(text or '').parse()
		return MixedTurnProblemSchema.has_mixed_sections(roots) or StandaloneProblemSchema.has_any_problem_block(roots)
