# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Implement leaf review contracts and non-waivable ReviewPromptPreToolGate": https://github.com/dmitry-ai/harness/issues/632
from __future__ import annotations
from typing import Literal
from Df.Harness.Review.PromptBiasSpecification import PromptBiasSpecification
import json
import re
class ReviewPromptPreToolGate:
	NAME = 'REVIEW-PROMPT-GATE'
	PRIORITY = 45
	TOOLS = frozenset({'invoke_subagent'})
	__IGNORED_TYPES = frozenset({'af-worker', 'browser', 'research'})
	__UPWORK_RE = re.compile(r'(?<![a-z0-9-])review-input\b|-inputs\.json', re.I)
	# @used-by :meth:`ReviewPromptPreToolGate.check()`
	@staticmethod
	def __iter_subagent_items(args: dict) -> list[dict]:
		raw_subs = args.get('Subagents')
		invalid = False
		if not isinstance(raw_subs, str):
			subs = raw_subs
		else:
			try:
				subs = json.loads(raw_subs)
			except ValueError:
				subs, invalid = ([], True)
		if not subs and (not invalid):
			subs = [args]
		return [item for item in subs if isinstance(item, dict)] if isinstance(subs, list) else []
	# @used-by :func:`agent_tools.gates.review_prompt.check()`
	# @used-by :meth:`test_review_prompt_gate.ReviewPromptGateTests.test_03_pre_tool_gate_classifies_scopes_and_allows_non_review_subagents()`
	# @used-by :meth:`test_reviewer_prompt_builder.ReviewerPromptBuilderTests.test_01_builder_leaf_import_isolation_and_neutral_falsifier_and_standard_prompts()`
	# @used-by :meth:`test_upwork_workflow_roundtrip_and_cold_budget.UpworkWorkflowRoundtripAndColdBudgetTests.test_01_producer_consumer_roundtrip_review_contracts_and_validator()`
	def check(self, name: str, args: dict, payload: dict | None=None) -> str | None:
		r: str | None = None
		if 'invoke_subagent' == name and isinstance(args, dict):
			for item in ReviewPromptPreToolGate.__iter_subagent_items(args):
				kind = ReviewPromptPreToolGate.classify_review_kind(item)
				if None is not kind:
					errs = PromptBiasSpecification(review_kind=kind).issues(str(item.get('Prompt') or ''))
					if errs:
						r = f"Reviewer prompt ({kind}) biases verdict or omits negative schema outcomes: {'; '.join(errs)}. Remove biased outcome literals or include all negative options and required finding fields."
						break
		return r
	# @used-by :meth:`Df.Harness.Gate.SubagentConcurrencyPreToolGate.SubagentConcurrencyPreToolGate.__is_exempt_reviewer()`
	# @used-by :meth:`ReviewPromptPreToolGate.check()`
	@staticmethod
	def classify_review_kind(args: dict) -> Literal['arch', 'upwork'] | None:
		type_name = str(args.get('TypeName') or '').strip()
		norm_prompt = str(args.get('Prompt') or '').replace('\\', '/')
		if type_name in ReviewPromptPreToolGate.__IGNORED_TYPES:
			r: Literal['arch', 'upwork'] | None = None
		elif 'arch-auditor' == type_name:
			r = 'arch'
		elif 'self' == type_name and None is not ReviewPromptPreToolGate.__UPWORK_RE.search(norm_prompt):
			r = 'upwork'
		else:
			r = None
		return r
