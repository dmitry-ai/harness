# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Implement HeadingTreeProvider and five atomic DfAnalysis aspect checks": https://github.com/dmitry-ai/harness/issues/883
from __future__ import annotations
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.Grounding.ProblemIssueSpecification import ProblemIssueSpecification
class Exec5ProblemIssueCheck:
	ASPECT_ID = 'exec5.problem_issue'
	RULE_REF = 'EXEC-5'
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.__df_analysis_specs()`
	# @used-by :meth:`test_df_analysis_aspect_checks.DfAnalysisAspectChecksTests.test_04_exec5_problem_issue_check_validates_metadata_issue_entries()`
	# @used-by :meth:`test_df_analysis_aspect_checks.DfAnalysisAspectChecksTests.test_05_parity_with_legacy_df_analysis_validator_across_modes()`
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		ht = ctx.heading_tree()
		msgs: list[str] = []
		if ht.eff_mode in ('mixed_problem', 'problem'):
			tc = ht.turn_context
			entries = [{'additional_issues': e['meta_obj'].get('Additional Issues'), 'issue': e['meta_obj']['Issue'], 'mode': e['meta_obj'].get('Mode'), 'prefix': e['prefix'], 'source_project': e['meta_obj'].get('Source Project')} for e in ht.block_entries() if isinstance(e['meta_obj'], dict) and 'Issue' in e['meta_obj']]
			has_turn = bool(tc.get('turn') or tc.get('turn_state'))
			msgs = ProblemIssueSpecification(entries, root=tc.get('root'), turn=tc.get('turn'), turn_state=tc.get('turn_state'), requests=ht.requests, schema_mode=ht.eff_mode, native=tc.get('native'), check_completeness=has_turn, blocked_report=bool(tc.get('blocked_report', False)), allow_triage_only=ht.allow_triage_only(), allow_design_draft=ht.allow_design_draft()).validate()
		return tuple((Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=m) for m in msgs))