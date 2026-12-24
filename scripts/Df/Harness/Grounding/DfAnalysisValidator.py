# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from typing import Any
# 2026-12-14 "Implement typed epistemic and Pareto candidate admissibility core": https://github.com/dmitry-ai/harness/issues/720
from Df.Harness.Grounding.CandidateAdmissibilitySpecification import CandidateAdmissibilitySpecification
from Df.Harness.Grounding.CandidateItemParser import CandidateItemParser
# 2026-12-21 "Implement conditional one-line clean companion tracks and Command-Line Hygiene audit": https://github.com/dmitry-ai/harness/issues/808
from Df.Harness.Grounding.CommandHygieneAuditSpecification import CommandHygieneAuditSpecification
from Df.Harness.Grounding.Doc5ContextDetector import Doc5ContextDetector
from Df.Harness.Grounding.EpistemicRegimeSpecification import EpistemicRegimeSpecification
# 2026-12-07 "Wire heading_numbering gate across Harness completion pipelines with fixture migration": https://github.com/dmitry-ai/harness/issues/586
from Df.Harness.Grounding.HeadingNumberingSpecification import HeadingNumberingSpecification
from Df.Harness.Grounding.HeadingTreeParser import HeadingTreeParser
from Df.Harness.Grounding.MixedTurnProblemSchema import MixedTurnProblemSchema
from Df.Harness.Grounding.ProblemIssueSpecification import ProblemIssueSpecification
from Df.Harness.Grounding.ProblemTrackAuditor import ProblemTrackAuditor
from Df.Harness.Grounding.ScatterBannerAuditor import ScatterBannerAuditor
from Df.Harness.Grounding.StandaloneProblemSchema import StandaloneProblemSchema
from Df.Harness.lib.grounding_md import dfh_markdown_table_issues, dfh_mask_fenced_lines, dfh_parse_explicit_items, dfh_parse_section_items
import json
import re
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
_CMD_RE = re.compile(r'(?i)(?:^|[\s(\[])(?:/df-analysis|\$df-analysis|\[df-analysis\]\(slashCommand;df-analysis\))(?=$|[\s.,;:!?)\]])')
_CODE_CTX_RE = re.compile(r'(?i)(?:\.(?:py|js|ts|jsx|tsx|php|java|go|rs|cpp|c|h|ps1|sh)\b|scripts/|tests/|traceback|assertionerror|exit\s+code|pretooluse|posttooluse|stopchecksgate|pytest|unittest|\b(?:validator|parser|hook|gate|class\s+[A-Z]\w*|def\s+\w+)\b)')
_JSON_FENCE_RE = re.compile(r'```json[ \t]*\r?\n([\s\S]*?)\r?\n```')
_PROB_HEAD_RE = re.compile(r'(?i)(?:\u043f\u0440\u043e\u0431\u043b\u0435\u043c|problem|defect|\u0441\u0431\u043e|\u043e\u0448\u0438\u0431\u043a|bug|failure|\u043c\u0435\u0442\u0430-?\u0434\u0430\u043d\u043d|metadata)')
_VERBATIM_RE = re.compile(r'```|^\s*>\s*\S|\u00ab[^\u00bb]{4,}\u00bb|"[^"\n]{4,}"|`[^`\n]{3,}`', re.M)
# 2026-11-28 "Implement hierarchical mixed-turn DOC-5 parser and problem-issue specification": https://github.com/dmitry-ai/harness/issues/428
# 2026-12-14 "Implement typed epistemic and Pareto candidate admissibility core": https://github.com/dmitry-ai/harness/issues/720
class DfAnalysisValidator:
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_analysis_check()`
	# @used-by :func:`agent_tools.statements.validate_df_analysis()`
	# @used-by :meth:`Df.Harness.Grounding.CliCommandAuditor.CliCommandAuditor.response_turn_gate_issues()`
	# @used-by :meth:`Df.Harness.Grounding.Doc5ReplayAuditor.Doc5ReplayAuditor.__run_contrast_checks()`
	# @used-by :meth:`Df.Harness.Grounding.ProblemReportEvaluator.ProblemReportEvaluator.evaluate()`
	# @used-by :meth:`DfAnalysisValidator.analysis_gate_issues()`
	# @used-by :meth:`test_blocked_report_policy_and_review3_guard.BlockedReportPolicyAndReview3GuardTests.test_06_f1_to_f5_leading_trailing_h1_standalone_cont_schema_doc5_and_same_conv_orphans()`
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_01_standalone_oneline_clean_journal_and_hygiene_tracks_accepted_without_ttl()`
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_02_cli_failures_reject_oneline_clean_and_require_three_point_analysis()`
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_03_red_first_tdd_exempt_while_invocation_error_and_file3_enforce()`
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_04_mixed_turn_companion_blocks_and_extra_h1_guard()`
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_06_r1_consumer_roundtrip_evaluator_blocked_report_resolver_replay_and_fenced_json_hygiene()`
	# @used-by :meth:`test_cross_repo_null_issue_and_problem_metadata_cli.CrossRepoNullIssueAndProblemMetadataCliTests.test_02_df_analysis_and_problem_spec_reject_null_issue_with_github_source_project_path()`
	# @used-by :meth:`test_cross_repo_null_issue_and_problem_metadata_cli.CrossRepoNullIssueAndProblemMetadataCliTests.test_05_f1_to_f4_verified_clean_relative_path_platform_and_non_file_uri_hardening()`
	# @used-by :meth:`test_df_analysis_aspect_checks.DfAnalysisAspectChecksTests.test_05_parity_with_legacy_df_analysis_validator_across_modes()`
	# @used-by :meth:`test_df_harness_s11_wave2c_grounding.DfHarnessS11Wave2CGroundingTests.test_df_analysis_problem_tracks_scatter_banner_and_statements()`
	# @used-by :meth:`test_epistemic_admissibility.EpistemicAdmissibilityTests.test_01_verified_clean_null_issue_track_and_nonzero_issue_rejection()`
	# @used-by :meth:`test_epistemic_admissibility.EpistemicAdmissibilityTests.test_02_verified_cause_with_inspection_proof_and_armchair_block()`
	# @used-by :meth:`test_epistemic_admissibility.EpistemicAdmissibilityTests.test_03_open_uncertainty_unverified_cap_and_excluded_checks()`
	# @used-by :meth:`test_epistemic_admissibility.EpistemicAdmissibilityTests.test_04_method_admissibility_decoys_and_user_prohibition_preservation()`
	# @used-by :meth:`test_epistemic_admissibility.EpistemicAdmissibilityTests.test_05_single_canonical_fix_convergent_and_small_gof_without_matrix()`
	# @used-by :meth:`test_epistemic_admissibility.EpistemicAdmissibilityTests.test_06_dominant_paradigm_orthogonal_set_and_pareto_tradeoff()`
	# @used-by :meth:`test_epistemic_admissibility.EpistemicAdmissibilityTests.test_08_russian_labels_orthogonal_remediation_and_458_rejected_duplication()`
	# @used-by :meth:`test_epistemic_admissibility.EpistemicAdmissibilityTests.test_09_r2_track_isolation_empty_paradigm_and_non_temp_scale_leakage()`
	# @used-by :meth:`test_epistemic_admissibility.EpistemicAdmissibilityTests.test_10_r2_inline_aux_boundaries_multiline_fields_and_expert_score_keys()`
	# @used-by :meth:`test_epistemic_admissibility.EpistemicAdmissibilityTests.test_11_r2_null_issue_no_remediation_guard_general_aux_and_non_code_context()`
	# @used-by :meth:`test_epistemic_admissibility.EpistemicAdmissibilityTests.test_12_r3_bold_inline_aux_dominant_ask_opts_proposal_slice_and_h4_invariants()`
	# @used-by :meth:`test_heading_numbering.HeadingNumberingTests.test_04_doc5_schemas_and_non_hijack_general_numbered_answers()`
	# @used-by :meth:`test_heading_numbering_gates.HeadingNumberingGatesTests.test_01_df_analysis_validator_and_problem_report_separation()`
	# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_01_unidentified_and_uncovered_leading_hypotheses()`
	# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_02_issue_hypothesis_divergence_292_track3_and_header_stripping()`
	# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_03_liveness_verified_clean_triage_only_and_cross_language_union()`
	# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_06_pure_cyrillic_and_essence_anchor_divergence()`
	# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_07_r2_mode_consistency_numeric_tier2_multirepo_and_null_guard()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_02_standalone_scatter_banner_split_blocks_under_active_and_prepared_lite()`
	# @used-by :meth:`test_readonly_triage_and_blocked_tier0_arch.ReadOnlyTriageAndBlockedTier0ArchTests.test_02_mixed_turn_triage_only_with_slots_5_or_6_emits_conflict_and_still_triggers()`
	# @used-by :meth:`test_readonly_triage_and_blocked_tier0_arch.ReadOnlyTriageAndBlockedTier0ArchTests.test_05_localized_m_and_h4_solution_headings_preserve_triage_boundary()`
	# @used-by :meth:`test_readonly_triage_and_blocked_tier0_arch.ReadOnlyTriageAndBlockedTier0ArchTests.test_06_triage_h3_domain_titles_and_h4_hypotheses_avoid_false_positive_conflicts()`
	# @used-by :meth:`test_readonly_triage_and_blocked_tier0_arch.ReadOnlyTriageAndBlockedTier0ArchTests.test_07_compound_h3_list_m_proposals_and_tilde_fence_roundtrip_parity()`
	# @used-by :meth:`test_readonly_triage_and_blocked_tier0_arch.ReadOnlyTriageAndBlockedTier0ArchTests.test_08_trailing_blank_lines_and_commonmark_tilde_four_backtick_fences()`
	# @used-by :meth:`test_triage_split_and_regression_genealogy.TriageSplitAndRegressionGenealogyTests.test_02a_mixed_turn_and_builders_enforce_fatigue_and_skip_arch_receipts()`
	# @used-by :meth:`test_upwork_intake_and_blocked_report_e2e.UpworkIntakeAndBlockedReportE2ETests.test_03_adversarial_monorepo_null_issue_readonly_cid_and_triage_conflicts()`
	def __init__(self, response: str, *, requests: list | tuple=(), mode: str='auto', turn_context: dict | None=None) -> None:
		self.__response = response
		self.__requests = requests
		self.__mode = mode
		self.__turn_context = turn_context
	# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
	# @used-by :meth:`DfAnalysisValidator.__check_issue_entries()`
	def __allow_design_draft(self) -> bool:
		tc = self.__turn_context if isinstance(self.__turn_context, dict) else {}
		if 'allow_design_draft' in tc:
			r = bool(tc['allow_design_draft'])
		else:
			from Df.Harness.Arch.ReadOnlyTurnSpecification import ReadOnlyTurnSpecification
			r = ReadOnlyTurnSpecification.is_zero_code_writes_turn(tc.get('root'), tc.get('turn'), tc.get('turn_state'))
		return r
	# 2026-12-07 "Implement triage split and zero-subprocess regression genealogy": https://github.com/dmitry-ai/harness/issues/579
	# @used-by :meth:`DfAnalysisValidator.__check_issue_entries()`
	# @used-by :meth:`DfAnalysisValidator.__dispatch_mode()`
	def __allow_triage_only(self) -> bool:
		tc = self.__turn_context if isinstance(self.__turn_context, dict) else {}
		if 'allow_triage_only' in tc:
			r = bool(tc['allow_triage_only'])
		else:
			from Df.Harness.Arch.TriageIssuePolicy import TriageIssuePolicy
			r = TriageIssuePolicy.is_fatigued_turn(tc.get('root'), tc.get('turn_state'), turn=tc.get('turn'))
		return r
	# @used-by :meth:`DfAnalysisValidator.__check_problem_sections()`
	# @used-by :meth:`DfAnalysisValidator.__validate_general()`
	def __check_causes(self, hyps: list[dict[str, Any]], sec_body: str, *, issue_val: Any, allow_clean: bool, context: str, tel: dict[str, Any], check_aux: bool=True) -> tuple[list[str], str]:
		tc = self.__turn_context if isinstance(self.__turn_context, dict) else {}
		directives = CandidateItemParser.parse_section_directives(sec_body)
		aux_errs = CandidateAdmissibilitySpecification.evaluate_aux_sections(sec_body, context=context) if check_aux else []
		adm_errs = CandidateAdmissibilitySpecification.evaluate_hypotheses(hyps, context=context)
		reg_errs, reg = EpistemicRegimeSpecification.evaluate_hypotheses(hyps, directives=directives, issue=issue_val, allow_clean=allow_clean, turn=tc.get('turn'), context=context)
		self.__record_telemetry(tel, hyps=hyps, hyp_regime=reg, adm_count=len(aux_errs) + len(adm_errs))
		return ([*aux_errs, *adm_errs, *reg_errs], reg)
	# @used-by :meth:`DfAnalysisValidator.__check_problem_sections()`
	@staticmethod
	def __check_desc_and_source(sections: dict[int, tuple[str, str]], *, is_mixed: bool) -> list[str]:
		errs = [] if is_mixed else [f'DOC-5 / df-analysis: Problem analysis is missing required section ## {num}' for num in range(5) if num not in sections]
		if 1 in sections and (15 > len(sections[1][1].strip()) or (not _VERBATIM_RE.search(sections[1][1].strip()))):
			errs.append('DOC-5 / df-analysis: Problem Description section must include verbatim diagnostic messages or quoted output')
		if (not is_mixed) and 3 in sections and 10 > len(sections[3][1].strip()):
			errs.append('DOC-5 / df-analysis: Section ## 3 (Source Project Attribution) must identify the owning source project')
		return errs
	# 2026-12-14 "Enforce HypothesisCoverageSpec traceability and multi-issue problem metadata": https://github.com/dmitry-ai/harness/issues/455
	# @used-by :meth:`DfAnalysisValidator.__check_problem_sections()`
	def __check_hypothesis_coverage(self, hyps: list[dict[str, Any]], issue_urls: list[str], tel: dict[str, Any]) -> list[str]:
		from Df.Harness.Grounding.HypothesisCoverageSpecification import HypothesisCoverageSpecification
		tc = self.__turn_context if isinstance(self.__turn_context, dict) else {}
		cov_errs = HypothesisCoverageSpecification.validate(hyps, issue_urls=issue_urls, root=tc.get('root'))
		self.__record_telemetry(tel, adm_count=len(cov_errs))
		return cov_errs
	# 2026-12-02 "Implement TurnIssueDisclosureSpecification and bidirectional DOC-5 issue completeness": https://github.com/dmitry-ai/harness/issues/515
	# 2026-12-05 "Allow continuation blocked reports and progress-aware ThrashCircuitState": https://github.com/dmitry-ai/harness/issues/548
	# 2026-12-07 "Implement triage split and zero-subprocess regression genealogy": https://github.com/dmitry-ai/harness/issues/579
	# @used-by :meth:`DfAnalysisValidator.__check_mixed_blocks()`
	# @used-by :meth:`DfAnalysisValidator.__check_problem_blocks()`
	def __check_issue_entries(self, issue_entries: list[dict], schema_mode: str) -> list[str]:
		tc = self.__turn_context if isinstance(self.__turn_context, dict) else {}
		has_turn = bool(tc.get('turn') or tc.get('turn_state'))
		return ProblemIssueSpecification(issue_entries, root=tc.get('root'), turn=tc.get('turn'), turn_state=tc.get('turn_state'), requests=self.__requests, schema_mode=schema_mode, native=tc.get('native'), check_completeness=has_turn, blocked_report=bool(tc.get('blocked_report', False)), allow_triage_only=self.__allow_triage_only(), allow_design_draft=self.__allow_design_draft()).validate()
	# @used-by :meth:`DfAnalysisValidator.__check_problem_sections()`
	# @used-by :meth:`DfAnalysisValidator.__validate_general()`
	def __check_methods(self, mets: list[dict[str, Any]], sol_body: str, *, active_hyp_ids: tuple[str, ...], hyp_clean: bool, has_active_hyps: bool, issue_val: Any, allow_clean: bool, is_code_context: bool, context: str, tel: dict[str, Any], check_aux: bool=True) -> list[str]:
		tc = self.__turn_context if isinstance(self.__turn_context, dict) else {}
		directives = CandidateItemParser.parse_section_directives(sol_body)
		allow_prev = allow_clean and hyp_clean and (not has_active_hyps) and 'no_remediation_required' == directives.get('mode') and (None is issue_val)
		aux_errs = CandidateAdmissibilitySpecification.evaluate_aux_sections(sol_body, context=context) if check_aux else []
		adm_errs = CandidateAdmissibilitySpecification.evaluate_methods(mets, context=context, active_hyp_ids=active_hyp_ids, requests=self.__requests, allow_preventive=allow_prev, is_code_context=is_code_context)
		reg_errs, regs = EpistemicRegimeSpecification.evaluate_methods(mets, directives=directives, issue=issue_val, allow_clean=allow_clean, hyp_clean=hyp_clean, has_active_hyps=has_active_hyps, section_body=sol_body, requests=self.__requests, turn_context=tc, context=context)
		self.__record_telemetry(tel, mets=mets, met_regimes=regs, adm_count=len(aux_errs) + len(adm_errs))
		return [*aux_errs, *adm_errs, *reg_errs]
	# 2026-12-21 "Implement conditional one-line clean companion tracks and Command-Line Hygiene audit": https://github.com/dmitry-ai/harness/issues/808
	# @used-by :meth:`DfAnalysisValidator.__dispatch_mode()`
	def __check_mixed_blocks(self, blocks: list[dict], tel: dict[str, Any]) -> list[str]:
		errs: list[str] = []
		issue_entries: list[dict] = []
		for idx, blk in enumerate(blocks, 1):
			if CommandHygieneAuditSpecification.is_companion_shorthand(blk):
				continue
			prefix = f'[Problem #{idx}] '
			sec_errs, meta_obj = self.__check_problem_sections(blk['sections'], tel, is_mixed=True)
			errs.extend((f'{prefix}{err}' for err in sec_errs))
			if isinstance(meta_obj, dict) and 'Issue' in meta_obj:
				# 2026-12-07 "Implement triage split and zero-subprocess regression genealogy": https://github.com/dmitry-ai/harness/issues/579
				# 2026-12-10 "Enforce cross-repository DOC-5 issue ownership and problem-metadata conversation binding": https://github.com/dmitry-ai/harness/issues/658
				# 2026-12-14 "Enforce HypothesisCoverageSpec traceability and multi-issue problem metadata": https://github.com/dmitry-ai/harness/issues/455
				issue_entries.append({'additional_issues': meta_obj.get('Additional Issues'), 'issue': meta_obj['Issue'], 'mode': meta_obj.get('Mode'), 'prefix': prefix, 'source_project': meta_obj.get('Source Project')})
		errs.extend(self.__check_issue_entries(issue_entries, 'mixed_problem'))
		errs.extend(CommandHygieneAuditSpecification.audit_blocks(blocks, self.__turn_context, mode='mixed_problem'))
		return errs
	# 2026-12-21 "Implement conditional one-line clean companion tracks and Command-Line Hygiene audit": https://github.com/dmitry-ai/harness/issues/808
	# @used-by :meth:`DfAnalysisValidator.__dispatch_mode()`
	def __check_problem_blocks(self, blocks: list[dict], tel: dict[str, Any]) -> list[str]:
		errs: list[str] = []
		issue_entries: list[dict] = []
		multi = 1 < len(blocks)
		for idx, blk in enumerate(blocks, 1):
			if CommandHygieneAuditSpecification.is_companion_shorthand(blk):
				continue
			prefix = f'[Analysis #{idx}] ' if multi else ''
			sec_errs, meta_obj = self.__check_problem_sections(blk['sections'], tel, is_mixed=False)
			errs.extend((f'{prefix}{err}' for err in sec_errs))
			if isinstance(meta_obj, dict) and 'Issue' in meta_obj:
				# 2026-12-07 "Implement triage split and zero-subprocess regression genealogy": https://github.com/dmitry-ai/harness/issues/579
				# 2026-12-10 "Enforce cross-repository DOC-5 issue ownership and problem-metadata conversation binding": https://github.com/dmitry-ai/harness/issues/658
				# 2026-12-14 "Enforce HypothesisCoverageSpec traceability and multi-issue problem metadata": https://github.com/dmitry-ai/harness/issues/455
				issue_entries.append({'additional_issues': meta_obj.get('Additional Issues'), 'issue': meta_obj['Issue'], 'mode': meta_obj.get('Mode'), 'prefix': prefix, 'source_project': meta_obj.get('Source Project')})
		errs.extend(ProblemTrackAuditor(blocks).audit())
		errs.extend(self.__check_issue_entries(issue_entries, 'problem'))
		errs.extend(CommandHygieneAuditSpecification.audit_blocks(blocks, self.__turn_context, mode='problem'))
		return errs
	# @used-by :meth:`DfAnalysisValidator.__check_problem_sections()`
	@classmethod
	def __check_problem_metadata(cls, body: str) -> tuple[list[str], dict | None]:
		m = _JSON_FENCE_RE.search(body or '')
		if None is m:
			r: tuple[list[str], dict | None] = (['DOC-5 / df-analysis: Metadata section must contain a fenced ```json metadata block'], None)
		else:
			try:
				obj = json.loads(m.group(1))
			except ValueError as exc:
				r = ([f'DOC-5 / df-analysis: JSON metadata block is invalid: {exc}'], None)
			else:
				r = (cls.__validate_metadata_obj(obj), obj if isinstance(obj, dict) else None)
		return r
	# @used-by :meth:`DfAnalysisValidator.__check_mixed_blocks()`
	# @used-by :meth:`DfAnalysisValidator.__check_problem_blocks()`
	def __check_problem_sections(self, sections: dict[int, tuple[str, str]], tel: dict[str, Any], *, is_mixed: bool=False) -> tuple[list[str], dict | None]:
		errs = self.__check_desc_and_source(sections, is_mixed=is_mixed)
		m_errs, meta_obj = self.__check_problem_metadata(sections[0][1]) if 0 in sections else ([], None)
		errs.extend(m_errs)
		urls, issue_val = self.__effective_problem_issue_urls(meta_obj)
		hyps = CandidateItemParser.parse_items(dfh_parse_section_items(sections[2][1]), kind='hypothesis') if 2 in sections else []
		hyp_reg = ''
		if 2 in sections:
			c_errs, hyp_reg = self.__check_causes(hyps, sections[2][1], issue_val=issue_val, allow_clean=True, context='Root Cause Analysis', tel=tel)
			errs.extend(c_errs)
		if 4 in sections:
			mets = CandidateItemParser.parse_items(dfh_parse_section_items(sections[4][1]), kind='method')
			is_code = self.__is_code_context(tuple((sections[k][1] for k in (1, 2, 3, 4) if k in sections)))
			errs.extend(self.__check_methods(mets, sections[4][1], active_hyp_ids=tuple((h['id'] for h in hyps if h['id'])), hyp_clean='verified_clean' == hyp_reg and (not hyps), has_active_hyps=bool(hyps), issue_val=issue_val, allow_clean=True, is_code_context=is_code, context='Systemic Solutions', tel=tel))
		# 2026-12-14 "Enforce HypothesisCoverageSpec traceability and multi-issue problem metadata": https://github.com/dmitry-ai/harness/issues/455
		errs.extend(self.__check_hypothesis_coverage(hyps, urls, tel))
		return (errs, meta_obj)
	# @used-by :meth:`DfAnalysisValidator.validate_with_telemetry()`
	def __dispatch_mode(self, eff_mode: str, body: str, roots: list, st_res: dict, tel: dict[str, Any]) -> tuple[list[str], list[dict], list[str]]:
		blocks, method_bodies = (st_res['blocks'], [])
		if 'mixed_problem' == eff_mode:
			# 2026-12-07 "Implement triage split and zero-subprocess regression genealogy": https://github.com/dmitry-ai/harness/issues/579
			mx_res = MixedTurnProblemSchema(roots, allow_triage_only=self.__allow_triage_only()).extract()
			blocks, method_bodies = (mx_res['blocks'], mx_res['method_bodies'])
			errs = [*mx_res['errors'], *self.__check_mixed_blocks(blocks, tel)]
		elif 'problem' == eff_mode:
			method_bodies = st_res['method_bodies']
			errs = [*st_res['errors'], *self.__check_problem_blocks(blocks, tel)]
		elif 'general' == eff_mode:
			errs = [*self.__validate_general(body, self.__requests_invoke_df_analysis(self.__requests) or 'general' == self.__mode, tel), *CommandHygieneAuditSpecification.audit_blocks(blocks, self.__turn_context, mode='general')]
		else:
			# 2026-12-21 "Implement conditional one-line clean companion tracks and Command-Line Hygiene audit": https://github.com/dmitry-ai/harness/issues/808
			errs = CommandHygieneAuditSpecification.audit_blocks(blocks, self.__turn_context, mode='none')
		return (errs, blocks, method_bodies)
	# 2026-12-14 "Enforce HypothesisCoverageSpec traceability and multi-issue problem metadata": https://github.com/dmitry-ai/harness/issues/455
	# @used-by :meth:`DfAnalysisValidator.__check_problem_sections()`
	@staticmethod
	def __effective_problem_issue_urls(meta_obj: dict | None) -> tuple[list[str], Any]:
		from Df.Harness.lib.problem_issue_urls import dfh_extract_metadata_issue_urls
		urls = dfh_extract_metadata_issue_urls(meta_obj)
		raw_issue = meta_obj.get('Issue') if isinstance(meta_obj, dict) else None
		return (urls, raw_issue if None is not raw_issue else (urls[0] if urls else None))
	# @used-by :meth:`DfAnalysisValidator.validate_with_telemetry()`
	def __finalize_telemetry(self, tel: dict[str, Any], eff_mode: str) -> dict[str, Any]:
		tc = self.__turn_context if isinstance(self.__turn_context, dict) else {}
		deleg = (tc.get('turn') or {}).get('delegation') if isinstance(tc.get('turn'), dict) else None
		insp = int(deleg['primary_inspection_step_count']) if isinstance(deleg, dict) and 'primary_inspection_step_count' in deleg else None
		return {'admissibility_violation_count': tel['adm_count'], 'hypothesis_count': tel['h_count'], 'hypothesis_regimes': list(tel['h_regimes']), 'method_count': tel['m_count'], 'method_regimes': list(tel['m_regimes']), 'min_hypothesis_score_pct': min(tel['h_scores']) if tel['h_scores'] else None, 'min_method_score_pct': min(tel['m_scores']) if tel['m_scores'] else None, 'mode': eff_mode, 'primary_inspection_step_count': insp}
	# @used-by :meth:`DfAnalysisValidator.__check_problem_sections()`
	# @used-by :meth:`DfAnalysisValidator.__validate_general()`
	@staticmethod
	def __is_code_context(texts: tuple[str, ...]) -> bool:
		return any((bool(_CODE_CTX_RE.search(t or '')) for t in texts))
	# @used-by :meth:`DfAnalysisValidator.__check_causes()`
	# @used-by :meth:`DfAnalysisValidator.__check_hypothesis_coverage()`
	# @used-by :meth:`DfAnalysisValidator.__check_methods()`
	# @used-by :meth:`DfAnalysisValidator.__validate_general()`
	@staticmethod
	def __record_telemetry(tel: dict[str, Any], *, hyps: list[dict[str, Any]]=(), mets: list[dict[str, Any]]=(), hyp_regime: str='', met_regimes: list[str]=(), adm_count: int=0) -> None:
		tel['adm_count'] += adm_count
		tel['h_count'] += len(hyps)
		tel['m_count'] += len(mets)
		if hyp_regime:
			tel['h_regimes'].append(hyp_regime)
		tel['m_regimes'].extend(met_regimes)
		tel['h_scores'].extend((it['score_pct'] for it in hyps if None is not it['score_pct']))
		tel['m_scores'].extend((it['score_pct'] for it in mets if None is not it['score_pct']))
	# @used-by :meth:`DfAnalysisValidator.__dispatch_mode()`
	# @used-by :meth:`DfAnalysisValidator.validate_with_telemetry()`
	@staticmethod
	def __requests_invoke_df_analysis(requests: list | tuple) -> bool:
		r = False
		for req in requests or ():
			raw = str(req.get('text') or req.get('content') or '') if isinstance(req, dict) else str(req or '')
			plain = '\n'.join((line for _, line, fenced in dfh_mask_fenced_lines(raw) if not fenced))
			if _CMD_RE.search(plain):
				r = True
				break
		return r
	# @used-by :meth:`DfAnalysisValidator.__dispatch_mode()`
	def __validate_general(self, text: str, explicit_cmd: bool, tel: dict[str, Any]) -> list[str]:
		raw_hyps, raw_mets = dfh_parse_explicit_items(text)
		hyps = CandidateItemParser.parse_items(raw_hyps, kind='hypothesis')
		mets = CandidateItemParser.parse_items(raw_mets, kind='method')
		errs = CandidateAdmissibilitySpecification.evaluate_aux_sections(text, context='General analysis')
		self.__record_telemetry(tel, adm_count=len(errs))
		if explicit_cmd and (not hyps) and (not mets):
			errs.append('DOC-2 / DOC-3 / df-analysis: /df-analysis response must present evaluated hypotheses (H-*) and/or solution methods (M-*)')
		if hyps:
			errs.extend(self.__check_causes(hyps, text, issue_val=None, allow_clean=False, context='Hypothesis analysis', tel=tel, check_aux=False)[0])
		if mets:
			errs.extend(self.__check_methods(mets, text, active_hyp_ids=tuple((h['id'] for h in hyps if h['id'])), hyp_clean=False, has_active_hyps=bool(hyps), issue_val=None, allow_clean=False, is_code_context=self.__is_code_context((text,)), context='Solution method analysis', tel=tel, check_aux=False))
		return errs
	# @used-by :meth:`DfAnalysisValidator.__check_problem_metadata()`
	@staticmethod
	def __validate_metadata_obj(obj: object) -> list[str]:
		errs: list[str] = []
		if not isinstance(obj, dict):
			errs.append('DOC-5 / df-analysis: JSON metadata must be a JSON object')
		else:
			if 'Issue' not in obj:
				errs.append('DOC-5 / df-analysis: Metadata is missing mandatory "Issue" key')
			for req_key in ('Time', 'Project'):
				if req_key not in obj:
					errs.append(f'DOC-5 / df-analysis: Metadata is missing required "{req_key}" key')
		return errs
	# 2026-12-22 "Honor explicit SCOPE-1 Markdown table permission across DOC-4 gates": https://github.com/dmitry-ai/harness/issues/831
	# 2026-12-23 "Migrate DOC-4 consumers to TurnAspectPolicy and retire MarkdownTablePermissionSpecification": https://github.com/dmitry-ai/harness/issues/855
	# @used-by :func:`agent_tools.statements.analysis_gate_issues()`
	# @used-by :meth:`test_composite_answer_consumer_parity.CompositeAnswerConsumerParityTests.test_01_answer_check_prepare_and_grounding_parity_on_doc4_surface_grants()`
	# @used-by :meth:`test_df_harness_s11_wave2c_cov_grounding.DfHarnessS11Wave2CCovGroundingTests.test_df_analysis_validator_general_and_section_lists()`
	# @used-by :meth:`test_scope1_markdown_table_permission.Scope1MarkdownTablePermissionTests.test_02_doc4_scanners_and_grounding_validators_use_turn_aspect_policy_not_regex_prose()`
	# @used-by :meth:`test_scope1_markdown_table_permission.Scope1MarkdownTablePermissionTests.test_05_multi_turn_aspect_policy_propagates_across_all_six_consumers_without_cross_chat_leak()`
	# @used-by :meth:`test_table_permission_o1_lazy_consumers.TablePermissionO1LazyConsumersTests.test_03_all_five_completion_and_grounding_consumers_skip_policy_lookup_on_table_free_text()`
	@classmethod
	def analysis_gate_issues(cls, response: str, *, requests: list | tuple=(), turn_context: dict | None=None) -> list[str]:
		tc = turn_context if isinstance(turn_context, dict) else {}
		tbl_raw = dfh_markdown_table_issues(response)
		if not tbl_raw:
			tbl_errs: list[str] = []
		else:
			# 2026-12-23 "Switch completion and grounding consumers atomically to composite GateEngine": https://github.com/dmitry-ai/harness/issues/869
			from Df.Harness.Gate.PlanDeliverableSpecification import PlanDeliverableSpecification
			pol = PlanDeliverableSpecification.resolve_answer_policy(root=tc.get('root'), turn=tc.get('turn'), native=tc.get('native'), turn_state=tc.get('turn_state'))
			tbl_errs = PlanDeliverableSpecification.evaluate_answer_aspects(response, ('doc4.markdown_table',), policy=pol)
		return [*tbl_errs, *cls(response, requests=requests, mode='auto', turn_context=turn_context).validate()]
	# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
	# 2026-12-07 "Wire heading_numbering gate across Harness completion pipelines with fixture migration": https://github.com/dmitry-ai/harness/issues/586
	# 2026-12-14 "Implement typed epistemic and Pareto candidate admissibility core": https://github.com/dmitry-ai/harness/issues/720
	# @used-by :func:`agent_tools.statements.validate_df_analysis()`
	# @used-by :meth:`Df.Harness.Grounding.CliCommandAuditor.CliCommandAuditor.response_turn_gate_issues()`
	# @used-by :meth:`Df.Harness.Grounding.Doc5ReplayAuditor.Doc5ReplayAuditor.__run_contrast_checks()`
	# @used-by :meth:`test_blocked_report_policy_and_review3_guard.BlockedReportPolicyAndReview3GuardTests.test_06_f1_to_f5_leading_trailing_h1_standalone_cont_schema_doc5_and_same_conv_orphans()`
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_01_standalone_oneline_clean_journal_and_hygiene_tracks_accepted_without_ttl()`
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_02_cli_failures_reject_oneline_clean_and_require_three_point_analysis()`
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_03_red_first_tdd_exempt_while_invocation_error_and_file3_enforce()`
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_04_mixed_turn_companion_blocks_and_extra_h1_guard()`
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_06_r1_consumer_roundtrip_evaluator_blocked_report_resolver_replay_and_fenced_json_hygiene()`
	# @used-by :meth:`test_cross_repo_null_issue_and_problem_metadata_cli.CrossRepoNullIssueAndProblemMetadataCliTests.test_02_df_analysis_and_problem_spec_reject_null_issue_with_github_source_project_path()`
	# @used-by :meth:`test_cross_repo_null_issue_and_problem_metadata_cli.CrossRepoNullIssueAndProblemMetadataCliTests.test_05_f1_to_f4_verified_clean_relative_path_platform_and_non_file_uri_hardening()`
	# @used-by :meth:`test_df_harness_s11_wave2c_grounding.DfHarnessS11Wave2CGroundingTests.test_df_analysis_problem_tracks_scatter_banner_and_statements()`
	# @used-by :meth:`test_epistemic_admissibility.EpistemicAdmissibilityTests.test_01_verified_clean_null_issue_track_and_nonzero_issue_rejection()`
	# @used-by :meth:`test_epistemic_admissibility.EpistemicAdmissibilityTests.test_02_verified_cause_with_inspection_proof_and_armchair_block()`
	# @used-by :meth:`test_epistemic_admissibility.EpistemicAdmissibilityTests.test_03_open_uncertainty_unverified_cap_and_excluded_checks()`
	# @used-by :meth:`test_epistemic_admissibility.EpistemicAdmissibilityTests.test_04_method_admissibility_decoys_and_user_prohibition_preservation()`
	# @used-by :meth:`test_epistemic_admissibility.EpistemicAdmissibilityTests.test_05_single_canonical_fix_convergent_and_small_gof_without_matrix()`
	# @used-by :meth:`test_epistemic_admissibility.EpistemicAdmissibilityTests.test_06_dominant_paradigm_orthogonal_set_and_pareto_tradeoff()`
	# @used-by :meth:`test_epistemic_admissibility.EpistemicAdmissibilityTests.test_08_russian_labels_orthogonal_remediation_and_458_rejected_duplication()`
	# @used-by :meth:`test_epistemic_admissibility.EpistemicAdmissibilityTests.test_09_r2_track_isolation_empty_paradigm_and_non_temp_scale_leakage()`
	# @used-by :meth:`test_epistemic_admissibility.EpistemicAdmissibilityTests.test_10_r2_inline_aux_boundaries_multiline_fields_and_expert_score_keys()`
	# @used-by :meth:`test_epistemic_admissibility.EpistemicAdmissibilityTests.test_11_r2_null_issue_no_remediation_guard_general_aux_and_non_code_context()`
	# @used-by :meth:`test_epistemic_admissibility.EpistemicAdmissibilityTests.test_12_r3_bold_inline_aux_dominant_ask_opts_proposal_slice_and_h4_invariants()`
	# @used-by :meth:`test_heading_numbering.HeadingNumberingTests.test_04_doc5_schemas_and_non_hijack_general_numbered_answers()`
	# @used-by :meth:`test_heading_numbering_gates.HeadingNumberingGatesTests.test_01_df_analysis_validator_and_problem_report_separation()`
	# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_01_unidentified_and_uncovered_leading_hypotheses()`
	# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_02_issue_hypothesis_divergence_292_track3_and_header_stripping()`
	# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_03_liveness_verified_clean_triage_only_and_cross_language_union()`
	# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_06_pure_cyrillic_and_essence_anchor_divergence()`
	# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_07_r2_mode_consistency_numeric_tier2_multirepo_and_null_guard()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_02_standalone_scatter_banner_split_blocks_under_active_and_prepared_lite()`
	# @used-by :meth:`test_readonly_triage_and_blocked_tier0_arch.ReadOnlyTriageAndBlockedTier0ArchTests.test_02_mixed_turn_triage_only_with_slots_5_or_6_emits_conflict_and_still_triggers()`
	# @used-by :meth:`test_readonly_triage_and_blocked_tier0_arch.ReadOnlyTriageAndBlockedTier0ArchTests.test_05_localized_m_and_h4_solution_headings_preserve_triage_boundary()`
	# @used-by :meth:`test_readonly_triage_and_blocked_tier0_arch.ReadOnlyTriageAndBlockedTier0ArchTests.test_06_triage_h3_domain_titles_and_h4_hypotheses_avoid_false_positive_conflicts()`
	# @used-by :meth:`test_readonly_triage_and_blocked_tier0_arch.ReadOnlyTriageAndBlockedTier0ArchTests.test_07_compound_h3_list_m_proposals_and_tilde_fence_roundtrip_parity()`
	# @used-by :meth:`test_readonly_triage_and_blocked_tier0_arch.ReadOnlyTriageAndBlockedTier0ArchTests.test_08_trailing_blank_lines_and_commonmark_tilde_four_backtick_fences()`
	# @used-by :meth:`test_triage_split_and_regression_genealogy.TriageSplitAndRegressionGenealogyTests.test_02a_mixed_turn_and_builders_enforce_fatigue_and_skip_arch_receipts()`
	# @used-by :meth:`test_upwork_intake_and_blocked_report_e2e.UpworkIntakeAndBlockedReportE2ETests.test_03_adversarial_monorepo_null_issue_readonly_cid_and_triage_conflicts()`
	def validate(self, *, include_scatter_banner: bool=True, include_heading_numbering: bool=True) -> list[str]:
		return self.validate_with_telemetry(include_scatter_banner=include_scatter_banner, include_heading_numbering=include_heading_numbering)[0]
	# 2026-12-14 "Implement typed epistemic and Pareto candidate admissibility core": https://github.com/dmitry-ai/harness/issues/720
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_analysis_check()`
	# @used-by :meth:`Df.Harness.Grounding.ProblemReportEvaluator.ProblemReportEvaluator.evaluate()`
	# @used-by :meth:`DfAnalysisValidator.validate()`
	# @used-by :meth:`test_df_analysis_aspect_checks.DfAnalysisAspectChecksTests.test_05_parity_with_legacy_df_analysis_validator_across_modes()`
	# @used-by :meth:`test_epistemic_admissibility.EpistemicAdmissibilityTests.test_08_russian_labels_orthogonal_remediation_and_458_rejected_duplication()`
	# @used-by :meth:`test_epistemic_admissibility.EpistemicAdmissibilityTests.test_11_r2_null_issue_no_remediation_guard_general_aux_and_non_code_context()`
	def validate_with_telemetry(self, *, include_scatter_banner: bool=True, include_heading_numbering: bool=True) -> tuple[list[str], dict[str, Any]]:
		from agent_tools.metadata import strip_leading_metadata_header
		body = strip_leading_metadata_header(self.__response or '')
		roots = HeadingTreeParser(body).parse()
		st_res = StandaloneProblemSchema(roots).extract()
		eff_mode = Doc5ContextDetector(body, st_res['blocks'], self.__requests, self.__mode, turn_context=self.__turn_context, prob_head_re=_PROB_HEAD_RE, req_cmd_fn=self.__requests_invoke_df_analysis, explicit_fn=dfh_parse_explicit_items, roots=roots).detect()
		tel: dict[str, Any] = {'adm_count': 0, 'h_count': 0, 'h_regimes': [], 'h_scores': [], 'm_count': 0, 'm_regimes': [], 'm_scores': []}
		errs, blocks, method_bodies = self.__dispatch_mode(eff_mode, body, roots, st_res, tel)
		if include_scatter_banner:
			errs.extend(ScatterBannerAuditor(body, blocks=blocks, mode=eff_mode, method_bodies=method_bodies).audit())
		if include_heading_numbering:
			errs.extend(HeadingNumberingSpecification(roots).validate())
		return (errs, self.__finalize_telemetry(tel, eff_mode))