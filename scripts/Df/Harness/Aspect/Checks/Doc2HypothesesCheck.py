# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Implement HeadingTreeProvider and five atomic DfAnalysis aspect checks": https://github.com/dmitry-ai/harness/issues/883
from __future__ import annotations
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.Grounding.CandidateAdmissibilitySpecification import CandidateAdmissibilitySpecification
from Df.Harness.Grounding.HypothesisCoverageSpecification import HypothesisCoverageSpecification
class Doc2HypothesesCheck:
	ASPECT_ID = 'doc2.hypotheses'
	RULE_REF = 'DOC-2'
	# @used-by :meth:`Doc2HypothesesCheck.evaluate()`
	@staticmethod
	def __evaluate_general(ht) -> list[str]:
		hyps, mets = ht.general_items()
		msgs = CandidateAdmissibilitySpecification.evaluate_aux_sections(ht.body, context='General analysis')
		ht.record_telemetry('general:aux', adm_count=len(msgs))
		if ht.explicit_general_cmd() and (not hyps) and (not mets):
			msgs.append('DOC-2 / DOC-3 / df-analysis: /df-analysis response must present evaluated hypotheses (H-*) and/or solution methods (M-*)')
		if hyps:
			msgs.extend(ht.eval_causes(hyps, ht.body, issue_val=None, allow_clean=False, context='Hypothesis analysis', cache_key='general', check_aux=False)[0])
		return msgs
	# @used-by :meth:`Doc2HypothesesCheck.evaluate()`
	@staticmethod
	def __evaluate_problem_blocks(ht) -> list[str]:
		msgs: list[str] = []
		root = ht.turn_context.get('root')
		for entry in ht.block_entries():
			prefix, secs, hyps = (entry['prefix'], entry['sections'], entry['hyps'])
			if 2 in secs:
				c_errs, _ = ht.eval_causes(hyps, secs[2][1], issue_val=entry['issue_val'], allow_clean=True, context='Root Cause Analysis', cache_key=f"block:{entry['idx']}")
				msgs.extend((f'{prefix}{err}' for err in c_errs))
			cov_errs = HypothesisCoverageSpecification.validate(hyps, issue_urls=entry['issue_urls'], root=root)
			ht.record_telemetry(f"cov:block:{entry['idx']}", adm_count=len(cov_errs))
			msgs.extend((f'{prefix}{err}' for err in cov_errs))
		return msgs
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.__df_analysis_specs()`
	# @used-by :meth:`test_df_analysis_aspect_checks.DfAnalysisAspectChecksTests.test_03_doc2_hypotheses_and_doc3_methods_checks_share_telemetry_and_regimes()`
	# @used-by :meth:`test_df_analysis_aspect_checks.DfAnalysisAspectChecksTests.test_05_parity_with_legacy_df_analysis_validator_across_modes()`
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		ht = ctx.heading_tree()
		if ht.eff_mode in ('mixed_problem', 'problem'):
			msgs = self.__evaluate_problem_blocks(ht)
		elif 'general' == ht.eff_mode:
			msgs = self.__evaluate_general(ht)
		else:
			msgs = []
		return tuple((Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=m) for m in msgs))