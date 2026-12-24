# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Enforce RefusalBannerSpecification and semantic AskQuestionGate while retiring LitePromptSpecification": https://github.com/dmitry-ai/harness/issues/881
from __future__ import annotations
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.Gate.RefusalBannerSpecification import RefusalBannerSpecification
class RefusalBannerCheck:
	ASPECT_ID = 'file6.refusal_banner'
	RULE_REF = 'FILE-6'
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.__refusal_banner_specs()`
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		extra = ctx.extra
		active = True is extra.get('refusal_context') or (True is extra.get('blocked_report') and RefusalBannerSpecification.is_harness_refusal_context(extra.get('root'), extra.get('turn'), extra.get('turn_state')))
		return tuple((Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=m) for m in RefusalBannerSpecification.validate_text(ctx.raw_text()))) if active else ()