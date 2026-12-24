# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
import re
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
# @used-by :func:`dfh_check_doc_grounding_and_links()`
def _format_grounding_issues(issues: list[str]) -> str:
	from Df.Core.lib.array.other.unique_fast import dfa_unique_fast
	unique = dfa_unique_fast(issues)
	return unique[0] if 1 == len(unique) else f'{len(unique)} grounding issues: ' + '; '.join(unique)
# 2026-11-29 "Enforce one-way legacy ratchet on edits to existing Markdown files in MarkdownSlopGate and ResponseAuditor": https://github.com/dmitry-ai/harness/issues/470
# @used-by :func:`dfh_check_doc_grounding_and_links()`
def _raw_doc_grounding_and_links(proj_root: Path, content: str, p_obj: Path, *, dedupe: bool) -> list[str]:
	from Df.Harness.Grounding.LocalSourceAuditor import LocalSourceAuditor
	from agent_tools.repo_link_gate import file_repo_link_issues, is_skipped_repo_link_doc
	issues = list(LocalSourceAuditor(proj_root, content, doc_path=p_obj, dedupe=dedupe).run())
	if not is_skipped_repo_link_doc(p_obj):
		issues.extend(file_repo_link_issues(p_obj, content, repo_root=proj_root))
	return issues
# 2026-11-29 "Enforce one-way legacy ratchet on edits to existing Markdown files in MarkdownSlopGate and ResponseAuditor": https://github.com/dmitry-ai/harness/issues/470
# 2026-12-22 "Honor explicit SCOPE-1 Markdown table permission across DOC-4 gates": https://github.com/dmitry-ai/harness/issues/831
# @used-by :func:`dfh_check_markdown_content()`
def _slop_violation(content: str, baseline: str | None, *, allow_markdown_tables: bool=False) -> str | None:
	from Df.Harness.Grounding.MarkdownRatchet import MarkdownRatchet
	slop = dfh_markdown_slop_issues(content, allow_markdown_tables=allow_markdown_tables)
	if slop and None is not baseline:
		slop = MarkdownRatchet.new_slop_issues(dfh_markdown_slop_issues(baseline, allow_markdown_tables=allow_markdown_tables), slop)
	return re.sub('^DOC-4\\s+', '', slop[0]) if slop else None
# 2026-11-29 "Enforce one-way legacy ratchet on edits to existing Markdown files in MarkdownSlopGate and ResponseAuditor": https://github.com/dmitry-ai/harness/issues/470
# @used-by :func:`dfh_check_markdown_content()`
def dfh_check_doc_grounding_and_links(proj_root: Path, content: str, p_obj: Path, *, baseline: str | None=None) -> str | None:
	from Df.Harness.Grounding.MarkdownRatchet import MarkdownRatchet
	issues = _raw_doc_grounding_and_links(proj_root, content, p_obj, dedupe=(None is baseline))
	if issues and None is not baseline:
		issues = MarkdownRatchet.new_grounding_issues(_raw_doc_grounding_and_links(proj_root, baseline, p_obj, dedupe=False), issues)
	return _format_grounding_issues(issues) if issues else None
# 2026-11-29 "Enforce one-way legacy ratchet on edits to existing Markdown files in MarkdownSlopGate and ResponseAuditor": https://github.com/dmitry-ai/harness/issues/470
# 2026-12-06 "Consolidate doc4-anti-slop-gate into RulesServerGate and skip scratch root scan": https://github.com/dmitry-ai/harness/issues/557
# 2026-12-22 "Honor explicit SCOPE-1 Markdown table permission across DOC-4 gates": https://github.com/dmitry-ai/harness/issues/831
# @used-by :meth:`test_df_harness_s11_wave2d_hook_cov.DfHarnessS11Wave2dHookCovTests.test_addon_and_markdown_ops()`
# @used-by :meth:`test_hook_consolidation_and_scratch_fastpath.HookConsolidationAndScratchFastpathTests.test_scratch_markdown_draft_enforces_doc4_without_root_inference_or_budget_scan()`
# @used-by :meth:`test_onboarding.InitializationTests.test_native_manifests_and_full_initial_port()`
# @used-by :meth:`test_path_registry.PathRegistryTests.test_v2_filesystem_auto_detection_journals_context_provenance_and_migration()`
# @used-by :meth:`test_path_registry_perf.PathRegistryPerformanceTests.test_non_temp_overlay_scan_and_scratch_md_skip_journal_disk_inspection()`
# @used-by :meth:`test_recovery_exemption_policy.RecoveryExemptionPolicyTests.test_05_obsolete_dfh_check_turn_budget_gate_removed_from_markdown_hooks()`
# @used-by :meth:`test_repo_link_gate.RepoLinkGateTests.test_issue_linter_staged_gate_and_markdown_hook_enforce_repo_link_ban()`
# @used-by :meth:`test_scratch_slop_and_grounding_loc_m7.ScratchSlopAndGroundingLocM7Tests.test_non_scratch_md_reports_all_unique_grounding_issues_with_line_numbers_and_relpaths()`
# @used-by :meth:`test_scratch_slop_and_grounding_loc_m7.ScratchSlopAndGroundingLocM7Tests.test_scratch_draft_defers_grounding_but_keeps_doc4_syntax_checks()`
# @used-by :meth:`test_turn_completion_ag_c.TurnCompletionAgCTests.test_parallel_turn_scratch_isolation_and_budget_gate()`
def dfh_check_markdown_content(content, path=None, *, baseline: str | None=None, allow_markdown_tables: bool=False) -> str | None:
	r: str | None = None
	if content and isinstance(content, str):
		r = _slop_violation(content, baseline, allow_markdown_tables=allow_markdown_tables)
		if None is r and path:
			path_str = str(path)
			p_obj = Path(path_str)
			norm_p = path_str.replace('\\', '/').lower()
			if not dfh_is_request_journal_file(norm_p) and (not dfh_is_scratch_draft_file(norm_p)) and '/source/' not in norm_p and 'source.md' != p_obj.name.lower():
				proj_root = dfh_infer_project_root(p_obj)
				# 2026-12-08 "Add RecoveryExemptionPolicy and migrate StallCircuitGate to ActiveTurnPointer": https://github.com/dmitry-ai/harness/issues/639
				r = dfh_check_doc_grounding_and_links(proj_root, content, p_obj, baseline=baseline)
	return r
# @used-by :func:`dfh_check_markdown_content()`
# @used-by :meth:`Df.Harness.Aspect.Checks.Link6RepoBlobCheck.Link6RepoBlobCheck.__collect_file_issues()`
# @used-by :meth:`Df.Harness.Aspect.Checks.Verify1LocalNumbersCheck.Verify1LocalNumbersCheck.evaluate()`
# @used-by :meth:`test_path_registry.PathRegistryTests.test_live_five_projects_integration_across_harness_subsystems_and_cli()`
def dfh_infer_project_root(target: Path) -> Path:
	from Df.Harness.lib.path_resolve import dfh_resolve_project_root
	resolved = dfh_resolve_project_root(target)
	markers = ('\ua616', '_/\ua616', '\ua66e', '\U0001f56e')
	if resolved != target.resolve().parent or any(((resolved / m).is_dir() for m in markers)):
		r = resolved
	else:
		cwd_res = dfh_resolve_project_root(Path.cwd().resolve())
		r = cwd_res if any(((cwd_res / m).is_dir() for m in markers)) else resolved
	return r
# @used-by :meth:`test_df_harness_s11_wave2d_hook_cov.DfHarnessS11Wave2dHookCovTests.test_addon_and_markdown_ops()`
def dfh_is_abbreviation_end(text: str) -> bool:
	from Df.Harness.lib.hook_runtime_ops import ABBR_RE
	return bool(ABBR_RE.search(text.rstrip()))
# @used-by :func:`dfh_check_markdown_content()`
# @used-by :meth:`Df.Harness.Aspect.Checks.Link6RepoBlobCheck.Link6RepoBlobCheck.__collect_file_issues()`
# @used-by :meth:`Df.Harness.Aspect.Checks.Verify1LocalNumbersCheck.Verify1LocalNumbersCheck.__should_skip()`
# @used-by :meth:`Df.Harness.Hook.MarkdownSlopGate.MarkdownSlopGate.check_violation()`
def dfh_is_request_journal_file(norm_p: str) -> bool:
	return '/req/' in norm_p or bool(re.search('(?:^|/)\\ua66e/(?:[^/]+/)?\\u227b/', norm_p))
# @used-by :func:`dfh_check_markdown_content()`
# @used-by :meth:`Df.Harness.Aspect.Checks.Link6RepoBlobCheck.Link6RepoBlobCheck.__collect_file_issues()`
# @used-by :meth:`Df.Harness.Aspect.Checks.Verify1LocalNumbersCheck.Verify1LocalNumbersCheck.__should_skip()`
def dfh_is_scratch_draft_file(norm_p: str) -> bool:
	return '/data/scratch/' in norm_p
# 2026-12-22 "Honor explicit SCOPE-1 Markdown table permission across DOC-4 gates": https://github.com/dmitry-ai/harness/issues/831
# 2026-12-23 "Unify composite answer envelopes and completion checks on GateEngine": https://github.com/dmitry-ai/harness/issues/860
# @used-by :func:`_slop_violation()`
# @used-by :meth:`Df.Harness.Gate.PlanDeliverableSpecification.PlanDeliverableSpecification.markdown_slop_issues()`
# @used-by :meth:`test_arch_audit_gates.ArchAuditGatesTests.test_stage4_docs_document_arch_audit_gate_and_lint_cleanly()`
# @used-by :meth:`test_arch_bounded_delta_convergence.ArchBoundedDeltaConvergenceTests.test_05_cli_remediation_flags_parser_and_protocol()`
# @used-by :meth:`test_arch_review_cli.ArchReviewCliTests.test_native_profiles_generates_arch_auditor_for_antigravity_and_codex()`
# @used-by :meth:`test_arch_rules_contract.ArchRulesContractTests.test_architecture_rule_is_compact_always_on_and_passes_doctor_and_rules_audit()`
# @used-by :meth:`test_arch_rules_contract.ArchRulesContractTests.test_df_architecture_skill_discovered_and_lints_cleanly()`
# @used-by :meth:`test_arch_worktree_claims_and_adr_precedents.ArchWorktreeClaimsAndAdrPrecedentsTests.test_05_cli_commands_registration_and_protocol_parity()`
# @used-by :meth:`test_ask_question_clarifications_m8.AskQuestionClarificationsM8Tests.test_skill_and_turn_completion_docs_prohibit_ask_question_stop_gate_bypass()`
# @used-by :meth:`test_ask_question_pre_tool_gate.AskQuestionPreToolGateTests.test_pre_tool_gate_blocks_stop_gate_bypass_and_docs_codify_rule()`
# @used-by :meth:`test_budget_status_scoping.BudgetStatusScopingTests.test_turn_completion_doc_describes_client_artifact_budget_scoping()`
# @used-by :meth:`test_cli_registry.CliRegistryTests.test_modular_docs_and_per_feature_test_rule_valid()`
# @used-by :meth:`test_code_formatting_rules.CodeFormattingRulesContractTests._assert_clean_doc()`
# @used-by :meth:`test_code_size_gate.CodeSizeGateTests.test_rules_doc_codifies_code4_size_ratchet()`
# @used-by :meth:`test_composite_answer_gate_engine.CompositeAnswerGateEngineTests.test_03_resolve_answer_policy_and_o1_lazy_markdown_slop_without_substring_filter()`
# @used-by :meth:`test_df_analysis.DfAnalysisGatesTests.test_markdown_table_blocked_across_doc4_hook_linter_and_grounding()`
# @used-by :meth:`test_df_analysis_companion_tracks.DfAnalysisCompanionTracksTests.test_skill_rules_and_docs_codify_mandatory_separate_companion_tracks()`
# @used-by :meth:`test_df_analysis_rules_contract.DfAnalysisRulesAndSkillContractTests.test_df_analysis_skill_discovered_by_native_profiles_and_lints_cleanly()`
# @used-by :meth:`test_df_analysis_rules_contract.DfAnalysisRulesAndSkillContractTests.test_rules_adapters_and_docs_codify_df_analysis_and_pass_lint()`
# @used-by :meth:`test_df_analysis_rules_contract.DfAnalysisRulesAndSkillContractTests.test_unified_heading_numbering_codified_across_rules_and_docs()`
# @used-by :meth:`test_diff_executability_contract.DiffExecutabilityContractTests.test_docs_and_rules_codify_contract_within_rules_audit_budgets()`
# @used-by :meth:`test_hook_unification.HookUnificationTests.test_doc4_scanner_supports_hook_and_workflow_modes()`
# @used-by :meth:`test_issue_first_rules_contract.IssueFirstRulesAndDocsContractTests.test_rules_skill_and_docs_codify_issue_first_before_tdd_and_pass_lint()`
# @used-by :meth:`test_journal_clarifications_and_disclosure.JournalClarificationsAndDisclosureTests.test_turn_completion_doc_covers_clarifications_header_and_deferral_disclosure()`
# @used-by :meth:`test_landing_lease.LandingLeaseTests.test_exec4_documents_fifo_lease_and_swarm()`
# @used-by :meth:`test_metadata_rules_contract.MetadataRulesAndDocsContractTests.test_rules_skill_and_docs_codify_json_metadata_headers_and_pass_lint()`
# @used-by :meth:`test_mixed_commit_audit.MixedCommitAuditTests.test_df_github_issue_skill_documents_decomposition_and_passes_lint()`
# @used-by :meth:`test_paradigm_invariants_and_contract_locks.ParadigmInvariantsAndContractLocksTests.test_05_executable_lazy_import_layer_and_protocol_contract_locks()`
# @used-by :meth:`test_perf_improvement_skill_contract.PerfImprovementSkillContractTests.test_adapters_and_readme_document_skill_and_perf_cli_and_pass_lint()`
# @used-by :meth:`test_perf_improvement_skill_contract.PerfImprovementSkillContractTests.test_perf_improvement_skill_discovered_and_references_pass_lint()`
# @used-by :meth:`test_r2_harness_docs_contract.R2HarnessDocsContractTests.__assert_clean_doc()`
# @used-by :meth:`test_refusal_banner_and_ask_question_gate.RefusalBannerAndAskQuestionGateTests.test_06_r2_fixes_doc4_roundtrip_opencode_ag_payload_and_turn_state_dataflow()`
# @used-by :meth:`test_repo_tags_docs.RepoTagsDocsTests.test_rules_and_docs_codify_daily_tagging_and_link6_within_budgets()`
# @used-by :meth:`test_repo_wait_and_retry.RepoWaitAndRetryTests.test_exec4_documents_wait_repo_wait_timeout_and_no_premature_user_escalation()`
# @used-by :meth:`test_reviewer_prompt_builder.ReviewerPromptBuilderTests.test_01_builder_leaf_import_isolation_and_neutral_falsifier_and_standard_prompts()`
# @used-by :meth:`test_rules_architecture_m2.RulesArchitectureM2Tests.test_rules_have_zero_html_comments_valid_links_and_legacy_reference()`
# @used-by :meth:`test_scatter_banner_gate.ScatterBannerGateTests.test_rules_and_skill_codify_file6_banner_and_pass_lint()`
# @used-by :meth:`test_scope1_markdown_table_permission.Scope1MarkdownTablePermissionTests.test_02_doc4_scanners_and_grounding_validators_use_turn_aspect_policy_not_regex_prose()`
# @used-by :meth:`test_shadow_replay_m3.ShadowReplayM3Tests.test_exec2_rules_and_readme_document_shadow_replay_gate()`
# @used-by :meth:`test_snapshot_latency_and_delegation_policy.SnapshotLatencyAndDelegationPolicyTests.test_delegation_rule_and_worktree_doc_codify_multi_track_policy_and_pass_audits()`
# @used-by :meth:`test_snapshot_latency_and_delegation_policy.SnapshotLatencyAndDelegationPolicyTests.test_review_1_and_docs_require_step_by_step_sequential_child_issues()`
# @used-by :meth:`test_tdd_rules_contract.TddRulesAndDocumentationContractTests.test_rules_and_docs_codify_tdd_contract_and_pass_lint_checks()`
# @used-by :meth:`test_tier0_code_budget_and_ast_manifest.Tier0CodeBudgetAndAstManifestTests.test_04_arch_protocol_documents_ast_manifest_and_forbids_manual_code4()`
# @used-by :meth:`test_worktree_flow.WorktreeFlowTests.test_exec5_documents_worktree_and_landing_only_host_mutations()`
def dfh_markdown_slop_issues(content: str, *, allow_markdown_tables: bool=False) -> list[str]:
	from Df.Harness.Aspect.AspectCatalog import AspectCatalog
	from Df.Harness.Aspect.GateEngine import GateEngine
	from Df.Harness.Aspect.StageAdapter import StageAdapter
	from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
	ids = ('doc4.single_sentence', 'doc4.hard_break') if allow_markdown_tables else AspectCatalog.ANSWER_DOC4_ASPECT_IDS
	tgt, ctx = StageAdapter.for_answer_prepare(content or '', surface='chat_reply')
	res = GateEngine(AspectCatalog.sub_registry(ids)).evaluate(ctx.stage, tgt, ctx, TurnAspectPolicy.empty())
	return [v.message for v in res['violations']]
# 2026-11-29 "Enforce one-way legacy ratchet on edits to existing Markdown files in MarkdownSlopGate and ResponseAuditor": https://github.com/dmitry-ai/harness/issues/470
# @used-by :meth:`test_df_harness_s11_wave2d_hook_cov.DfHarnessS11Wave2dHookCovTests.test_addon_and_markdown_ops()`
def dfh_resolve_markdown_content(name: str, args: dict, path: str):
	return dfh_resolve_markdown_content_with_baseline(name, args, path)[0]
# 2026-11-29 "Enforce one-way legacy ratchet on edits to existing Markdown files in MarkdownSlopGate and ResponseAuditor": https://github.com/dmitry-ai/harness/issues/470
# @used-by :func:`dfh_resolve_markdown_content()`
# @used-by :meth:`Df.Harness.Hook.MarkdownSlopGate.MarkdownSlopGate.check_violation()`
def dfh_resolve_markdown_content_with_baseline(name: str, args: dict, path: str) -> tuple[str | None, str | None]:
	p_file = Path(path)
	raw_doc: str | None = None
	if p_file.is_file():
		try:
			raw_doc = p_file.read_text(encoding='utf-8')
		except OSError:
			raw_doc = None
	if 'write_file' == name:
		r = (args.get('Content'), raw_doc)
	else:
		rep, target_str = (args.get('Replacement'), args.get('Target'))
		if None is not raw_doc and isinstance(target_str, str) and target_str and isinstance(rep, str) and (target_str in raw_doc):
			r = (raw_doc.replace(target_str, rep), raw_doc)
		else:
			r = (rep, None)
	return r