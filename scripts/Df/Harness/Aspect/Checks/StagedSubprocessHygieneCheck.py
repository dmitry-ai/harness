# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Route StagedGates per-file checks through GateEngine GIT_STAGED pipeline": https://github.com/dmitry-ai/harness/issues/890
from __future__ import annotations
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.Gate.StagedGates import StagedGates
from Df.Harness.Gate.SubprocessHygieneChecker import SubprocessHygieneChecker
class StagedSubprocessHygieneCheck:
	ASPECT_ID = 'staged.subprocess_hygiene'
	RULE_REF = 'EXEC-1'
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.__staged_hard_specs()`
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		rel = StagedGates.norm_rel(ctx.target.path)
		msgs = SubprocessHygieneChecker(rel, ctx.raw_text(), baseline_source=ctx.baseline_text()).check() if SubprocessHygieneChecker.is_target(rel) else []
		return tuple((Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=m) for m in msgs))