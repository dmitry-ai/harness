# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Implement leaf review contracts and non-waivable ReviewPromptPreToolGate": https://github.com/dmitry-ai/harness/issues/632
from __future__ import annotations
from collections.abc import Iterable
from typing import Literal
from Df.Harness.Arch.ArchReportContract import ArchReportContract
from Df.Harness.Review.ReportContract import ReportContract
import re
class PromptBiasSpecification:
	__APPROVED_RE = re.compile(r'''["']approved["']|\bresult["']?\s*[:=]\s*["']?approved\b''', re.I)
	__DIRECT_RE = re.compile(r'''["']direct["']|\brelationship["']?\s*[:=]\s*["']?direct\b''', re.I)
	__EMPTY_FINDINGS_RE = re.compile(r'''(?:["']findings["']|\bfindings)\s*[:=]\s*\[\s*\]''', re.I)
	__SUPPORTED_RE = re.compile(r'''["']supported["']|\boutcome["']?\s*[:=]\s*["']?supported\b''', re.I)
	__VALID_KINDS = frozenset({'arch', 'upwork'})
	# @used-by :func:`Df.Harness.lib.trace_review.dfh_collect_prompt_bias_issues()`
	# @used-by :func:`Df.Harness.lib.trace_review.dfh_prompt_bias_issues()`
	# @used-by :meth:`Df.Harness.Arch.StrategistTracePolicy.StrategistTracePolicy.prompt_defects()`
	# @used-by :meth:`Df.Harness.Gate.GatePolicyInvariantSpecification.GatePolicyInvariantSpecification.__check_builder_neutrality()`
	# @used-by :meth:`Df.Harness.Gate.GatePolicyInvariantSpecification.GatePolicyInvariantSpecification.__check_review_json()`
	# @used-by :meth:`Df.Harness.Gate.GatePolicyInvariantSpecification.GatePolicyInvariantSpecification.__check_schema_help_result()`
	# @used-by :meth:`Df.Harness.Gate.ReviewPromptPreToolGate.ReviewPromptPreToolGate.__check_arch_text()`
	# @used-by :meth:`Df.Harness.Gate.ReviewPromptPreToolGate.ReviewPromptPreToolGate.__check_invoke_subagent()`
	# @used-by :meth:`test_review_prompt_gate.ReviewPromptGateTests.test_02_prompt_bias_specification_upwork_and_arch_modes()`
	# @used-by :meth:`test_reviewer_prompt_builder.ReviewerPromptBuilderTests.test_01_builder_leaf_import_isolation_and_neutral_falsifier_and_standard_prompts()`
	# @used-by :meth:`test_reviewer_prompt_builder.ReviewerPromptBuilderTests.test_03_package_preparer_emits_prompt_and_input_receipt_exposes_it()`
	# @used-by :meth:`test_upwork_workflow_roundtrip_and_cold_budget.UpworkWorkflowRoundtripAndColdBudgetTests.test_01_producer_consumer_roundtrip_review_contracts_and_validator()`
	# @used-by :meth:`test_upwork_workflow_roundtrip_and_cold_budget.UpworkWorkflowRoundtripAndColdBudgetTests.test_03_upwork_150_plus_calls_rework_round_and_probe_error_hydration_e2e()`
	def __init__(self, review_kind: Literal['upwork', 'arch']='upwork') -> None:
		if review_kind not in PromptBiasSpecification.__VALID_KINDS:
			raise ValueError(f'Unsupported review_kind: {review_kind!r}')
		self.__review_kind = review_kind
	# @used-by :meth:`PromptBiasSpecification.issues()`
	def __findings_fields_described(self, text: str) -> bool:
		if 'arch' == self.__review_kind:
			contract_fields = frozenset(ArchReportContract.ARCH_FINDING_FIELDS)
			req_all = tuple((f for f in ('severity', 'violation_class') if f in contract_fields))
			req_any = tuple((f for f in ('target', 'description') if f in contract_fields))
		else:
			contract_fields = frozenset(ReportContract.REPORT_CONTRACT['finding_fields'])
			req_all = tuple((f for f in ('severity', 'description') if f in contract_fields))
			req_any = tuple((f for f in ('claim_ids', 'status') if f in contract_fields))
		return all((PromptBiasSpecification.__has_word(text, f) for f in req_all)) and any((PromptBiasSpecification.__has_word(text, f) for f in req_any))
	# @used-by :meth:`PromptBiasSpecification.__findings_fields_described()`
	# @used-by :meth:`PromptBiasSpecification.__result_issue()`
	# @used-by :meth:`PromptBiasSpecification.__upwork_schema_issues()`
	@staticmethod
	def __has_word(text: str, word: str) -> bool:
		return None is not re.search(rf'\b{re.escape(word)}\b', text, re.I)
	# @used-by :meth:`PromptBiasSpecification.issues()`
	def __result_issue(self, text: str) -> str | None:
		opts = ArchReportContract.ARCH_RESULT_OPTIONS if 'arch' == self.__review_kind else ReportContract.REPORT_CONTRACT['result_options']
		neg = [o for o in opts if 'approved' != o]
		bad = bool(PromptBiasSpecification.__APPROVED_RE.search(text)) and (not all((PromptBiasSpecification.__has_word(text, o) for o in neg)))
		return 'prompt specifies result="approved" without "needs_changes"' if bad else None
	# @used-by :meth:`PromptBiasSpecification.issues()`
	def __upwork_schema_issues(self, text: str) -> list[str]:
		r: list[str] = []
		neg_out = [o for o in ReportContract.REPORT_CONTRACT['outcome_options'] if 'supported' != o]
		if PromptBiasSpecification.__SUPPORTED_RE.search(text) and (not all((PromptBiasSpecification.__has_word(text, o) for o in neg_out))):
			r.append('prompt specifies outcome="supported" without "qualified" and "unsupported"')
		neg_rel = [o for o in ReportContract.REPORT_CONTRACT['relationship_options'] if 'direct' != o]
		if PromptBiasSpecification.__DIRECT_RE.search(text) and (not all((PromptBiasSpecification.__has_word(text, o) for o in neg_rel))):
			r.append('prompt specifies relationship="direct" without "proxy" and "irrelevant"')
		return r
	# @used-by :func:`Df.Harness.lib.trace_review.dfh_collect_prompt_bias_issues()`
	# @used-by :meth:`Df.Harness.Arch.StrategistTracePolicy.StrategistTracePolicy.prompt_defects()`
	# @used-by :meth:`test_review_prompt_gate.ReviewPromptGateTests.test_02_prompt_bias_specification_upwork_and_arch_modes()`
	def collect_issues(self, prompts: Iterable[str] | None) -> list[str]:
		r: list[str] = []
		for prompt_text in prompts or ():
			for issue in self.issues(prompt_text):
				if issue not in r:
					r.append(issue)
		return r
	# @used-by :func:`Df.Harness.lib.trace_review.dfh_prompt_bias_issues()`
	# @used-by :meth:`Df.Harness.Gate.GatePolicyInvariantSpecification.GatePolicyInvariantSpecification.__check_builder_neutrality()`
	# @used-by :meth:`Df.Harness.Gate.GatePolicyInvariantSpecification.GatePolicyInvariantSpecification.__check_review_json()`
	# @used-by :meth:`Df.Harness.Gate.GatePolicyInvariantSpecification.GatePolicyInvariantSpecification.__check_schema_help_result()`
	# @used-by :meth:`Df.Harness.Gate.ReviewPromptPreToolGate.ReviewPromptPreToolGate.__check_arch_text()`
	# @used-by :meth:`Df.Harness.Gate.ReviewPromptPreToolGate.ReviewPromptPreToolGate.__check_invoke_subagent()`
	# @used-by :meth:`PromptBiasSpecification.collect_issues()`
	# @used-by :meth:`test_review_prompt_gate.ReviewPromptGateTests.test_02_prompt_bias_specification_upwork_and_arch_modes()`
	# @used-by :meth:`test_reviewer_prompt_builder.ReviewerPromptBuilderTests.test_01_builder_leaf_import_isolation_and_neutral_falsifier_and_standard_prompts()`
	# @used-by :meth:`test_reviewer_prompt_builder.ReviewerPromptBuilderTests.test_03_package_preparer_emits_prompt_and_input_receipt_exposes_it()`
	# @used-by :meth:`test_upwork_workflow_roundtrip_and_cold_budget.UpworkWorkflowRoundtripAndColdBudgetTests.test_01_producer_consumer_roundtrip_review_contracts_and_validator()`
	# @used-by :meth:`test_upwork_workflow_roundtrip_and_cold_budget.UpworkWorkflowRoundtripAndColdBudgetTests.test_03_upwork_150_plus_calls_rework_round_and_probe_error_hydration_e2e()`
	def issues(self, prompt_text: str) -> list[str]:
		r: list[str] = []
		if isinstance(prompt_text, str) and prompt_text.strip():
			res_err = self.__result_issue(prompt_text)
			if None is not res_err:
				r.append(res_err)
			if 'upwork' == self.__review_kind:
				r.extend(self.__upwork_schema_issues(prompt_text))
			if PromptBiasSpecification.__EMPTY_FINDINGS_RE.search(prompt_text) and (not self.__findings_fields_described(prompt_text)):
				r.append('prompt hardcodes empty findings=[] without specifying finding object fields')
		return r
