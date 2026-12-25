# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Implement HeadingTreeProvider and five atomic DfAnalysis aspect checks": https://github.com/dmitry-ai/harness/issues/883
from __future__ import annotations
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.Grounding.ProblemTrackAuditor import ProblemTrackAuditor
class Doc5SchemaCheck:
	ASPECT_ID = 'doc5.schema'
	RULE_REF = 'DOC-5'
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.__df_analysis_specs()`
	# @used-by :meth:`test_df_analysis_aspect_checks.DfAnalysisAspectChecksTests.test_02_doc5_schema_and_verbatim_desc_checks_enforce_standalone_and_mixed_rules()`
	# @used-by :meth:`test_df_analysis_aspect_checks.DfAnalysisAspectChecksTests.test_05_parity_with_legacy_df_analysis_validator_across_modes()`
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		ht = ctx.heading_tree()
		msgs: list[str] = []
		if ht.eff_mode in ('mixed_problem', 'problem'):
			is_mixed = 'mixed_problem' == ht.eff_mode
			msgs.extend(ht.schema_errors)
			for entry in ht.block_entries():
				prefix = entry['prefix']
				if not is_mixed:
					msgs.extend((f'{prefix}DOC-5 / df-analysis: Problem analysis is missing required section ## {num}' for num in range(5) if num not in entry['sections']))
				msgs.extend((f'{prefix}{err}' for err in entry['meta_errs']))
			if not is_mixed:
				msgs.extend(ProblemTrackAuditor(ht.blocks).audit())
		return tuple((Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=m) for m in msgs))