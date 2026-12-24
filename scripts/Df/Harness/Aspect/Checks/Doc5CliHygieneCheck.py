# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Switch DfAnalysisValidator facade onto GateEngine with remaining analysis checks": https://github.com/dmitry-ai/harness/issues/885
from __future__ import annotations
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.Grounding.CommandHygieneAuditSpecification import CommandHygieneAuditSpecification
class Doc5CliHygieneCheck:
	ASPECT_ID = 'doc5.cli_hygiene'
	RULE_REF = 'DOC-5'
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.__df_analysis_specs()`
	# @used-by :meth:`test_df_analysis_gate_engine.DfAnalysisGateEngineTests.test_02_scatter_banner_cli_hygiene_and_heading_numbering_checks_share_heading_tree()`
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		ht = ctx.heading_tree()
		msgs = CommandHygieneAuditSpecification.audit_blocks(ht.blocks, ht.turn_context, mode=ht.eff_mode)
		return tuple((Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=m) for m in msgs))