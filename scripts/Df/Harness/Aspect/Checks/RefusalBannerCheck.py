# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Enforce RefusalBannerSpecification and semantic AskQuestionGate while retiring LitePromptSpecification": https://github.com/dmitry-ai/harness/issues/881
from __future__ import annotations
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.Gate.BlockedEscalationBannerSpecification import BlockedEscalationBannerSpecification
from Df.Harness.Gate.RefusalBannerSpecification import RefusalBannerSpecification
class RefusalBannerCheck:
	ASPECT_ID = 'file6.refusal_banner'
	RULE_REF = 'FILE-6'
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.__refusal_banner_specs()`
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		extra = ctx.extra
		# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
		# 2026-12-28
		# "Decouple verified terminal blocked-report escalations from ask_question refusal banner":
		# https://github.com/dmitry-ai/harness/issues/1165
		if True is extra.get('terminal_escalation_context'):
			msgs = BlockedEscalationBannerSpecification.validate_terminal_escalation_response(ctx.raw_text(), extra)
		elif True is extra.get('unfinished_work_context'):
			msgs = RefusalBannerSpecification.validate_unfinished_work_response(ctx.raw_text(), unresolved_actions=extra.get('unresolved_actions') or (), deferred_children=extra.get('deferred_children') or (), unfinished_items=extra.get('unfinished_items') or ())
		elif True is extra.get('refusal_context') or (True is extra.get('blocked_report') and RefusalBannerSpecification.is_harness_refusal_context(extra.get('root'), extra.get('turn'), extra.get('turn_state'))):
			msgs = RefusalBannerSpecification.validate_text(ctx.raw_text())
		else:
			msgs = []
		return tuple((Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=m) for m in msgs))