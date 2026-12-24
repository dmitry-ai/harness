# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Route StagedGates per-file checks through GateEngine GIT_STAGED pipeline": https://github.com/dmitry-ai/harness/issues/890
from __future__ import annotations
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.Gate.HookManifestOverlapSpecification import HookManifestOverlapSpecification
from Df.Harness.Gate.HookStartupBudgetSpecification import HookStartupBudgetSpecification
from Df.Harness.Gate.StagedGates import StagedGates
from Df.Harness.Gate.TurnBeginCommandSpecification import TurnBeginCommandSpecification
class StagedHookSpecsCheck:
	ASPECT_ID = 'staged.hook_specs'
	RULE_REF = 'EXEC-1'
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.__staged_hard_specs()`
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		rel = StagedGates.norm_rel(ctx.target.path)
		raw = ctx.raw_text()
		msgs: list[str] = []
		if HookStartupBudgetSpecification.is_target(rel):
			msgs.extend(HookStartupBudgetSpecification.evaluate_source(rel, raw))
		if HookManifestOverlapSpecification.HOOKS_JSON_PATH == rel:
			msgs.extend(HookManifestOverlapSpecification.evaluate_manifest_json(raw, source_label=rel))
		if HookManifestOverlapSpecification.GLOBAL_CUSTOMIZATION_PATH == rel:
			msgs.extend(HookManifestOverlapSpecification.evaluate_global_customization_source(raw, source_label=rel))
		if TurnBeginCommandSpecification.is_target(rel):
			msgs.extend(TurnBeginCommandSpecification.evaluate_source(raw, rel_path=rel))
		return tuple((Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=m) for m in msgs))