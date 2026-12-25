# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Implement HeadingTreeProvider and five atomic DfAnalysis aspect checks": https://github.com/dmitry-ai/harness/issues/883
from __future__ import annotations
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
import re
class Doc5VerbatimDescCheck:
	ASPECT_ID = 'doc5.verbatim_desc'
	RULE_REF = 'DOC-5'
	__VERBATIM_RE = re.compile(r'```|^\s*>\s*\S|\u00ab[^\u00bb]{4,}\u00bb|"[^"\n]{4,}"|`[^`\n]{3,}`', re.M)
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.__df_analysis_specs()`
	# @used-by :meth:`test_df_analysis_aspect_checks.DfAnalysisAspectChecksTests.test_02_doc5_schema_and_verbatim_desc_checks_enforce_standalone_and_mixed_rules()`
	# @used-by :meth:`test_df_analysis_aspect_checks.DfAnalysisAspectChecksTests.test_05_parity_with_legacy_df_analysis_validator_across_modes()`
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		ht = ctx.heading_tree()
		msgs: list[str] = []
		if ht.eff_mode in ('mixed_problem', 'problem'):
			is_mixed = 'mixed_problem' == ht.eff_mode
			for entry in ht.block_entries():
				secs, prefix = (entry['sections'], entry['prefix'])
				if 1 in secs and (15 > len(secs[1][1].strip()) or (not self.__VERBATIM_RE.search(secs[1][1].strip()))):
					msgs.append(f'{prefix}DOC-5 / df-analysis: Problem Description section must include verbatim diagnostic messages or quoted output')
				if (not is_mixed) and 3 in secs and 10 > len(secs[3][1].strip()):
					msgs.append(f'{prefix}DOC-5 / df-analysis: Section ## 3 (Source Project Attribution) must identify the owning source project')
		return tuple((Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=m) for m in msgs))