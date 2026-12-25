# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from typing import Any
from Df.Harness.lib.grounding_md import dfh_markdown_table_issues
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
# 2026-11-28 "Implement hierarchical mixed-turn DOC-5 parser and problem-issue specification": https://github.com/dmitry-ai/harness/issues/428
# 2026-12-14 "Implement typed epistemic and Pareto candidate admissibility core": https://github.com/dmitry-ai/harness/issues/720
# 2026-12-24 "Switch DfAnalysisValidator facade onto GateEngine with remaining analysis checks": https://github.com/dmitry-ai/harness/issues/885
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
	# @used-by :meth:`test_df_analysis_gate_engine.DfAnalysisGateEngineTests.test_03_df_analysis_validator_facade_delegates_to_gate_engine_with_flags_and_telemetry()`
	# @used-by :meth:`test_df_analysis_gate_engine.DfAnalysisGateEngineTests.test_04_df_analysis_validator_resolves_policy_instances_and_persisted_repo()`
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
	# 2026-12-24 "Switch DfAnalysisValidator facade onto GateEngine with remaining analysis checks": https://github.com/dmitry-ai/harness/issues/885
	# @used-by :meth:`DfAnalysisValidator.validate_with_telemetry()`
	@staticmethod
	def __resolve_policy(turn_context: dict | None) -> Any:
		from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
		tc = turn_context if isinstance(turn_context, dict) else {}
		raw = tc.get('aspect_policy')
		if isinstance(raw, TurnAspectPolicy):
			r: Any = raw
		elif isinstance(raw, Mapping):
			r = TurnAspectPolicy.from_dict(raw)
		elif any((None is not tc.get(k) for k in ('native', 'root', 'turn', 'turn_key', 'turn_state', 'turns_dir'))):
			from Df.Harness.Gate.PlanDeliverableSpecification import PlanDeliverableSpecification
			r = PlanDeliverableSpecification.resolve_answer_policy(root=tc.get('root'), turns_dir=tc.get('turns_dir'), conversation_id=tc.get('conversation_id'), turn_key=tc.get('turn_key'), turn=tc.get('turn'), native=tc.get('native'), turn_state=tc.get('turn_state'))
		else:
			r = TurnAspectPolicy.empty()
		return r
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
	# @used-by :meth:`DfAnalysisValidator.analysis_gate_issues()`
	# @used-by :meth:`test_blocked_report_policy_and_review3_guard.BlockedReportPolicyAndReview3GuardTests.test_06_f1_to_f5_leading_trailing_h1_standalone_cont_schema_doc5_and_same_conv_orphans()`
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_01_standalone_oneline_clean_journal_and_hygiene_tracks_accepted_without_ttl()`
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_02_cli_failures_reject_oneline_clean_and_require_three_point_analysis()`
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_03_red_first_tdd_exempt_while_invocation_error_and_file3_enforce()`
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_04_mixed_turn_companion_blocks_and_extra_h1_guard()`
	# @used-by :meth:`test_command_hygiene_and_oneline_clean_tracks.CommandHygieneAndOnelineCleanTracksTests.test_06_r1_consumer_roundtrip_evaluator_blocked_report_resolver_replay_and_fenced_json_hygiene()`
	# @used-by :meth:`test_cross_repo_null_issue_and_problem_metadata_cli.CrossRepoNullIssueAndProblemMetadataCliTests.test_02_df_analysis_and_problem_spec_reject_null_issue_with_github_source_project_path()`
	# @used-by :meth:`test_cross_repo_null_issue_and_problem_metadata_cli.CrossRepoNullIssueAndProblemMetadataCliTests.test_05_f1_to_f4_verified_clean_relative_path_platform_and_non_file_uri_hardening()`
	# @used-by :meth:`test_df_analysis_gate_engine.DfAnalysisGateEngineTests.test_03_df_analysis_validator_facade_delegates_to_gate_engine_with_flags_and_telemetry()`
	# @used-by :meth:`test_df_analysis_gate_engine.DfAnalysisGateEngineTests.test_04_df_analysis_validator_resolves_policy_instances_and_persisted_repo()`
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
	# 2026-12-24 "Switch DfAnalysisValidator facade onto GateEngine with remaining analysis checks": https://github.com/dmitry-ai/harness/issues/885
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_analysis_check()`
	# @used-by :meth:`Df.Harness.Grounding.ProblemReportEvaluator.ProblemReportEvaluator.evaluate()`
	# @used-by :meth:`DfAnalysisValidator.validate()`
	# @used-by :meth:`test_df_analysis_aspect_checks.DfAnalysisAspectChecksTests.test_05_parity_with_legacy_df_analysis_validator_across_modes()`
	# @used-by :meth:`test_df_analysis_gate_engine.DfAnalysisGateEngineTests.test_03_df_analysis_validator_facade_delegates_to_gate_engine_with_flags_and_telemetry()`
	# @used-by :meth:`test_epistemic_admissibility.EpistemicAdmissibilityTests.test_08_russian_labels_orthogonal_remediation_and_458_rejected_duplication()`
	# @used-by :meth:`test_epistemic_admissibility.EpistemicAdmissibilityTests.test_11_r2_null_issue_no_remediation_guard_general_aux_and_non_code_context()`
	def validate_with_telemetry(self, *, include_scatter_banner: bool=True, include_heading_numbering: bool=True) -> tuple[list[str], dict[str, Any]]:
		from Df.Harness.Aspect.AspectCatalog import AspectCatalog
		from Df.Harness.Aspect.GateEngine import GateEngine
		from Df.Harness.Aspect.Stage import Stage
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		active = set(AspectCatalog.DF_ANALYSIS_ASPECT_IDS)
		if not include_scatter_banner:
			active.discard('file6.scatter_banner')
		if not include_heading_numbering:
			active.discard('doc4.heading_numbering')
		pol = self.__resolve_policy(self.__turn_context)
		tgt, ctx = StageAdapter.for_answer_prepare(self.__response or '', extra={'mode': self.__mode, 'requests': self.__requests, 'turn_context': self.__turn_context}, policy=pol)
		dec = GateEngine(AspectCatalog.sub_registry(active)).evaluate(Stage.ANSWER_PREPARE, tgt, ctx, policy=pol)
		return ([v.message for v in dec['violations']], ctx.heading_tree().finalize_telemetry())