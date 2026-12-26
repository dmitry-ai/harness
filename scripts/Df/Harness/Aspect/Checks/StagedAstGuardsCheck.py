# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Route StagedGates per-file checks through GateEngine GIT_STAGED pipeline": https://github.com/dmitry-ai/harness/issues/890
from __future__ import annotations
# 2026-12-25 "Wire AppRegistry into PreToolUse and staged gate pipelines": https://github.com/dmitry-ai/harness/issues/925
from Df.Harness.App.AppBoundarySpecification import AppBoundarySpecification
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.Gate.CommandRegexBanSpecification import CommandRegexBanSpecification
# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
from Df.Harness.Gate.NlParserBanSpecification import NlParserBanSpecification
from Df.Harness.Gate.SingleCodecAstVisitor import SingleCodecAstVisitor
from Df.Harness.Gate.StagedGates import StagedGates
class StagedAstGuardsCheck:
	ASPECT_ID = 'staged.ast_guards'
	RULE_REF = 'EXEC-1'
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.__staged_hard_specs()`
	# @used-by tests/41–60/43.py::T43::t6
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		rel = StagedGates.norm_rel(ctx.target.path)
		raw = ctx.raw_text()
		msgs: list[str] = []
		if CommandRegexBanSpecification.is_target(rel):
			msgs.extend(CommandRegexBanSpecification.evaluate_source(raw, rel_path=rel))
		# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
		if NlParserBanSpecification.is_target(rel):
			msgs.extend(NlParserBanSpecification.evaluate_source(raw, rel_path=rel, baseline_source=ctx.baseline_text()))
		if SingleCodecAstVisitor.is_target(rel):
			msgs.extend(SingleCodecAstVisitor.evaluate_source(raw, rel_path=rel))
		# 2026-12-25 "Wire AppRegistry into PreToolUse and staged gate pipelines": https://github.com/dmitry-ai/harness/issues/925
		if AppBoundarySpecification.is_target(rel):
			msgs.extend(AppBoundarySpecification.evaluate_source(raw, rel_path=rel))
		return tuple((Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=m) for m in msgs))