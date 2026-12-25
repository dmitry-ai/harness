# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Implement HeadingTreeProvider and five atomic DfAnalysis aspect checks": https://github.com/dmitry-ai/harness/issues/883
from __future__ import annotations
from typing import Any
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.Grounding.CandidateAdmissibilitySpecification import CandidateAdmissibilitySpecification
from Df.Harness.Grounding.CandidateItemParser import CandidateItemParser
from Df.Harness.Grounding.EpistemicRegimeSpecification import EpistemicRegimeSpecification
from Df.Harness.lib.grounding_md import dfh_parse_section_items
class Doc3MethodsCheck:
	ASPECT_ID = 'doc3.methods'
	RULE_REF = 'DOC-3'
	# @used-by :meth:`Doc3MethodsCheck.__evaluate_problem_blocks()`
	# @used-by :meth:`Doc3MethodsCheck.evaluate()`
	@staticmethod
	def __eval_methods(ht, mets: list[dict[str, Any]], sol_body: str, *, active_hyp_ids: tuple[str, ...], hyp_clean: bool, has_active_hyps: bool, issue_val: Any, allow_clean: bool, is_code_context: bool, context: str, tel_key: str, check_aux: bool=True) -> list[str]:
		directives = CandidateItemParser.parse_section_directives(sol_body)
		allow_prev = allow_clean and hyp_clean and (not has_active_hyps) and 'no_remediation_required' == directives.get('mode') and (None is issue_val)
		aux_errs = CandidateAdmissibilitySpecification.evaluate_aux_sections(sol_body, context=context) if check_aux else []
		adm_errs = CandidateAdmissibilitySpecification.evaluate_methods(mets, context=context, active_hyp_ids=active_hyp_ids, requests=ht.requests, allow_preventive=allow_prev, is_code_context=is_code_context)
		reg_errs, regs = EpistemicRegimeSpecification.evaluate_methods(mets, directives=directives, issue=issue_val, allow_clean=allow_clean, hyp_clean=hyp_clean, has_active_hyps=has_active_hyps, section_body=sol_body, requests=ht.requests, turn_context=ht.turn_context, context=context)
		ht.record_telemetry(tel_key, mets=mets, met_regimes=regs, adm_count=len(aux_errs) + len(adm_errs))
		return [*aux_errs, *adm_errs, *reg_errs]
	# @used-by :meth:`Doc3MethodsCheck.evaluate()`
	@classmethod
	def __evaluate_problem_blocks(cls, ht) -> list[str]:
		msgs: list[str] = []
		for entry in ht.block_entries():
			secs, hyps, prefix = (entry['sections'], entry['hyps'], entry['prefix'])
			if 4 in secs:
				mets = CandidateItemParser.parse_items(dfh_parse_section_items(secs[4][1]), kind='method')
				hyp_reg = ht.block_hyp_regime(entry)
				is_code = ht.is_code_context(tuple((secs[k][1] for k in (1, 2, 3, 4) if k in secs)))
				m_errs = cls.__eval_methods(ht, mets, secs[4][1], active_hyp_ids=tuple((h['id'] for h in hyps if h['id'])), hyp_clean='verified_clean' == hyp_reg and (not hyps), has_active_hyps=bool(hyps), issue_val=entry['issue_val'], allow_clean=True, is_code_context=is_code, context='Systemic Solutions', tel_key=f"methods:block:{entry['idx']}")
				msgs.extend((f'{prefix}{err}' for err in m_errs))
		return msgs
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.__df_analysis_specs()`
	# @used-by :meth:`test_df_analysis_aspect_checks.DfAnalysisAspectChecksTests.test_03_doc2_hypotheses_and_doc3_methods_checks_share_telemetry_and_regimes()`
	# @used-by :meth:`test_df_analysis_aspect_checks.DfAnalysisAspectChecksTests.test_05_parity_with_legacy_df_analysis_validator_across_modes()`
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		ht = ctx.heading_tree()
		if ht.eff_mode in ('mixed_problem', 'problem'):
			msgs = self.__evaluate_problem_blocks(ht)
		elif 'general' == ht.eff_mode:
			hyps, mets = ht.general_items()
			msgs = self.__eval_methods(ht, mets, ht.body, active_hyp_ids=tuple((h['id'] for h in hyps if h['id'])), hyp_clean=False, has_active_hyps=bool(hyps), issue_val=None, allow_clean=False, is_code_context=ht.is_code_context((ht.body,)), context='Solution method analysis', tel_key='methods:general', check_aux=False) if mets else []
		else:
			msgs = []
		return tuple((Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=m) for m in msgs))