# 2026-11-19 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
from Df.Harness.Path.PathReporter import PathReporter
from Df.Harness.Path.ProjectPaths import ProjectPaths
from Df.Harness.Path.Registry import Registry as PathRegistry
from Df.Harness.Path.SimilarProjectAuditor import SimilarProjectAuditor
from Df.Harness.lib.path_discovery import dfh_candidate_discovery_roots, dfh_default_platform_paths, dfh_derive_platform_system_paths, dfh_find_local_marker_root, dfh_is_registered_single_project, dfh_refresh_known_overlay_links
from Df.Harness.lib.path_resolve import dfh_is_tracked_workspace, dfh_load_registry, dfh_project_paths, dfh_relocated_harness_code_dirs, dfh_relocated_roots, dfh_resolve_project_root, dfh_same_project_root, dfh_store_path, dfh_store_value, dfh_tool_list, dfh_tool_path, dfh_tool_value, dfh_var_value, dfh_workspace_override
from Df.Harness.lib.path_schema import dfh_canonicalize_root_dir, dfh_discover_overlay_file, dfh_has_v2_markers, dfh_infer_default_profile, dfh_inspect_journal_dir_on_disk, dfh_journal_cache_sig, dfh_v2_software_deliverable_dir, dfh_validate_overlay, dfh_validate_similar_project_groups
from Df.Harness.lib.path_state import DISCOVERY_STATE as _DISCOVERY_STATE, OVERLAY_REVERSE_MAP as _OVERLAY_REVERSE_MAP, PROJECT_PATHS_CACHE as _PROJECT_PATHS_CACHE, REGISTRY_CACHE as _REGISTRY_CACHE, SIMILAR_REVERSE_MAP as _SIMILAR_REVERSE_MAP, dfh_clear_registry_cache
from Df.Harness.lib.path_template import ESC_DOLLAR as _ESC_DOLLAR, ESC_PERCENT as _ESC_PERCENT, EXCLUDED_PROJECT_IDS as _EXCLUDED_PROJECT_IDS, INITIAL_HOME as _INITIAL_HOME, JOURNAL_BUCKET_DIR_RE as _JOURNAL_BUCKET_DIR_RE, SIMILAR_GROUP_ID_RE as _SIMILAR_GROUP_ID_RE, TOKEN_RE as _TOKEN_RE, URI_SCHEME_RE as _URI_SCHEME_RE, VAR_NAME_RE as _VAR_NAME_RE, dfh_canonical_journal_bucket, dfh_env_fingerprint, dfh_escape_template_literal, dfh_expand_structure, dfh_expand_template, dfh_glob_parent_stat, dfh_infer_harness_anchor, dfh_is_linked, dfh_lookup_env, dfh_normalize_path_str, dfh_path_key, dfh_resolve_os_user_home, dfh_resolve_process_home, dfh_validate_string_list, dfh_validate_string_map, dfh_validate_variables_map
from .path_cache import clear_path_cache, default_runtime_file, get_ttl_overlay_links, lookup_fast_project_paths, lru_get, lru_put, mark_overlay_links_refreshed, overlay_signature_for_roots, resolve_code_anchor, resolve_reverse_map, store_fast_project_paths
_CODE_ANCHOR = resolve_code_anchor(Path(__file__).resolve().parents[2])
DEFAULT_REGISTRY_FILE = Path(__file__).resolve().parents[2] / 'paths.json'
# @used-by :func:`_refresh_known_overlay_links()`
# @used-by :meth:`Df.Harness.Issue.RepoLocator.RepoLocator.__index_discovery_roots()`
# @used-by :meth:`test_path_registry_perf.PathRegistryPerformanceTests.test_refresh_known_overlay_links_uses_ttl_and_resets_on_clear()`
def _candidate_discovery_roots(reg: PathRegistry) -> tuple[tuple, tuple[Path, ...]]:
	return dfh_candidate_discovery_roots(reg)
# @used-by :func:`project_paths()`
def _journal_cache_sig(root: Path, reg: PathRegistry) -> tuple:
	return dfh_journal_cache_sig(root, reg)
# @used-by :func:`Df.Harness.lib.research._resolve_relocated_target()`
# @used-by :meth:`Df.Harness.Upwork.ProjectDirResolver.ProjectDirResolver.__resolve_indexed()`
# @used-by :meth:`test_df_harness_s11_wave2c_cov_research.DfHarnessS11Wave2CCovResearchTests.test_research_lib_blob_errors_relocation_and_tab()`
def _path_key(value: str | Path) -> str:
	return dfh_path_key(value)
# @used-by :meth:`test_path_registry_perf.PathRegistryPerformanceTests.test_refresh_known_overlay_links_uses_ttl_and_resets_on_clear()`
def _refresh_known_overlay_links(reg: PathRegistry) -> dict[str, Path]:
	return dfh_refresh_known_overlay_links(reg, candidate_roots_fn=_candidate_discovery_roots, default_registry_file=DEFAULT_REGISTRY_FILE)
# @used-by :func:`Df.Harness.lib.text_workflow.dfh_text_roots()`
# @used-by :meth:`Df.Harness.Git.RepoGate.RepoGate.is_issue_tracked()`
# @used-by :meth:`Df.Harness.Issue.ParityAuditor.ParityAuditor.audit()`
# @used-by :meth:`Df.Harness.Meta.Blocks.Blocks.__turn_state_platform()`
# @used-by :meth:`Df.Harness.Meta.Builders.Builders.__insert_source_project()`
# @used-by :meth:`Df.Harness.Meta.Builders.Builders.__validate_problem_issue()`
# @used-by :meth:`Df.Harness.Meta.Builders.Builders.build_github_issue()`
# @used-by :meth:`Df.Harness.Meta.Builders.Builders.build_journal()`
# @used-by :meth:`Df.Harness.Meta.ProjectIdentity.ProjectIdentity.resolve()`
# @used-by :meth:`Df.Harness.Project.Context.ContextAssembler.ContextAssembler.assemble()`
# @used-by :meth:`Df.Harness.Project.Context.ContextGenerator.ContextGenerator.generate()`
# @used-by :meth:`Df.Harness.Review.PackageEnvelopeReader.PackageEnvelopeReader.read_envelope()`
# @used-by :meth:`Df.Harness.Review.ReportValidator.ReportValidator.__init__()`
# @used-by :meth:`Df.Harness.Tdd.MechanicalExemption.MechanicalExemption.record_exemption()`
# @used-by :meth:`Df.Harness.Text.Workspace.Workspace.__init__()`
# @used-by :meth:`test_opencode_addons_registry.OpenCodeAddonsRegistryTests.test_relocation_maps_the_former_anomaly_location_to_the_current_root()`
# @used-by :meth:`test_path_registry.PathRegistryTests.test_df_servers_relocation_and_nested_server_artifact_root()`
# @used-by :meth:`test_path_registry.PathRegistryTests.test_live_five_projects_integration_across_harness_subsystems_and_cli()`
# @used-by :meth:`test_path_registry.PathRegistryTests.test_v2_filesystem_auto_detection_journals_context_provenance_and_migration()`
def canonicalize_root_dir(value: str | Path, *, registry: PathRegistry | None=None) -> Path:
	return dfh_canonicalize_root_dir(value, registry or load_registry())
# @used-by :func:`git_fixture_cache._clear_harness_caches()`
# @used-by :func:`historical_admission_base.restore_tree_in_place()`
# @used-by :meth:`Df.Harness.Project.Rename.ProjectRenamer.ProjectRenamer.__apply_mutations()`
# @used-by :meth:`Df.Harness.Project.Rename.ProjectRenamer.ProjectRenamer.__rollback()`
# @used-by :meth:`test_addons_profile_adapter.AddonsProfileAdapterTests.test_escapes_template_literals_and_rejects_traversal_and_symlinks()`
# @used-by :meth:`test_addons_profile_adapter.AddonsProfileAdapterTests.test_projects_addons_profiles_with_overrides_and_env_expansion()`
# @used-by :meth:`test_opencode_addons_registry.OpenCodeAddonsRegistryTests.setUp()`
# @used-by :meth:`test_opencode_runtime_config.OpenCodeRuntimeConfigTests.test_01_live_runtime_and_paths_register_opencode_a0o_a6o_without_ag_collision()`
# @used-by :meth:`test_path_overlay_isolation.PathOverlayIsolationTests.tearDown()`
# @used-by :meth:`test_path_registry.PathRegistryTests.tearDown()`
# @used-by :meth:`test_path_registry.PathRegistryTests.test_cross_root_relocation_workflow_completion_review_and_antigravity_registration()`
# @used-by :meth:`test_path_registry.PathRegistryTests.test_custom_overlay_end_to_end_context_workflow_text_diagnostics_and_completion_canonicalization()`
# @used-by :meth:`test_path_registry.PathRegistryTests.test_redirected_userprofile_separates_os_user_home_preserves_sandboxes_and_auto_detects_a6()`
# @used-by :meth:`test_path_registry.PathRegistryTests.test_v2_filesystem_auto_detection_journals_context_provenance_and_migration()`
# @used-by :meth:`test_path_registry_perf.PathRegistryPerformanceTests.tearDown()`
# @used-by :meth:`test_path_registry_perf.PathRegistryPerformanceTests.test_non_temp_overlay_scan_and_scratch_md_skip_journal_disk_inspection()`
# @used-by :meth:`test_path_registry_perf.PathRegistryPerformanceTests.test_project_paths_lru_retains_more_than_256_entries()`
# @used-by :meth:`test_path_registry_perf.PathRegistryPerformanceTests.test_refresh_known_overlay_links_uses_ttl_and_resets_on_clear()`
# @used-by :meth:`test_repo_locator_perf.RepoLocatorPerformanceTests.tearDown()`
# @used-by :meth:`test_repo_locator_perf.RepoLocatorPerformanceTests.test_pruned_walk_skips_heavy_dirs_and_respects_ttl_cache_and_reset()`
# @used-by :meth:`test_repo_owner_resolver.RepoOwnerResolverTests.test_04_registry_reverse_lookup_overrides_and_tempdir_isolation()`
# @used-by :meth:`test_runtime_cache_and_evidence_fastpath_m9.RuntimeCacheAndEvidenceFastpathM9Tests.test_evidence_loader_reuses_saved_extracted_html_and_caches_fragment_parse()`
# @used-by :meth:`test_runtime_cache_and_evidence_fastpath_m9.RuntimeCacheAndEvidenceFastpathM9Tests.test_runtime_settings_cache_invalidates_on_file_or_env_change_and_isolates_mutations()`
# @used-by :meth:`test_upwork_v2_root_card.UpworkV2RootCardTests.test_custom_registry_without_v2_upwork_falls_back_to_v2()`
def clear_registry_cache() -> None:
	dfh_clear_registry_cache()
# @used-by :meth:`Df.Harness.Upwork.GlobalCustomizationManager.GlobalCustomizationManager.antigravity_global_config_dirs()`
# @used-by :meth:`test_path_registry.PathRegistryTests.test_redirected_userprofile_separates_os_user_home_preserves_sandboxes_and_auto_detects_a6()`
def default_platform_paths(adapter_kind: str, *, home: str | Path | None=None, user_data_dir: str | Path | None=None, registry: PathRegistry | None=None) -> dict[str, str]:
	return dfh_default_platform_paths(adapter_kind, home=home, user_data_dir=user_data_dir, registry=registry)
# @used-by unused
def derive_platform_system_paths(adapter_kind: str, explicit_paths: dict[str, str] | None=None, *, home: str | Path | None=None, user_data_dir: str | Path | None=None, plat_cfg: dict[str, Any] | None=None, registry: PathRegistry | None=None) -> dict[str, str]:
	return dfh_derive_platform_system_paths(adapter_kind, explicit_paths, home=home, user_data_dir=user_data_dir, plat_cfg=plat_cfg, registry=registry)
# @used-by unused
def discover_overlay_file(root: str | Path, *, registry: PathRegistry | None=None, _resolved_root: bool=False) -> Path | None:
	return dfh_discover_overlay_file(root, registry or load_registry(), _resolved_root=_resolved_root)
# @used-by unused
def escape_template_literal(value: str) -> str:
	return dfh_escape_template_literal(value)
# @used-by :meth:`Df.Harness.Issue.ParityAuditor.ParityAuditor.audit()`
# @used-by :meth:`test_opencode_addons_registry.OpenCodeAddonsRegistryTests.test_opencode_file_touch_requires_antigravity_and_chatgpt_parity()`
# @used-by :meth:`test_path_registry.PathRegistryTests.test_similar_projects_groups_symmetric_overlays_affiliated_paths_and_validation()`
def evaluate_similar_project_touches(touched_repo_files: list[Path] | tuple[Path, ...] | set[Path], *, registry: PathRegistry | None=None) -> list[dict[str, Any]]:
	return SimilarProjectAuditor(touched_repo_files, registry=registry).run()
# @used-by unused
def expand_structure(value: Any, variables: dict[str, str], *, env: dict[str, str] | None=None) -> Any:
	return dfh_expand_structure(value, variables, env=env)
# @used-by :meth:`Df.Harness.Git.VerificationSpecResolver.VerificationSpecResolver.__expand_token()`
# @used-by :meth:`test_path_registry.PathRegistryTests.test_apache_prefix_concatenation_windows_env_vars_globs_and_escapes()`
# @used-by :meth:`test_path_registry.PathRegistryTests.test_template_and_schema_error_paths_reject_cycles_unknowns_symlinks_and_conflicts()`
# @used-by :meth:`test_path_registry.PathRegistryTests.test_transitive_escapes_literal_dollar_in_env_and_relative_slot_anchoring()`
def expand_template(template: str, variables: dict[str, str], *, env: dict[str, str] | None=None, normalize: bool=True, _resolving: tuple[str, ...]=()) -> str:
	return dfh_expand_template(template, variables, env=env, normalize=normalize, _resolving=_resolving)
# @used-by :meth:`test_path_registry.PathRegistryTests.test_is_tracked_workspace_supports_registered_single_projects_and_declarative_opt_outs()`
def is_tracked_workspace(root: str | Path, *, registry: PathRegistry | None=None, projects_dirs=None) -> tuple[bool, Path]:
	return dfh_is_tracked_workspace(root, registry=registry, projects_dirs=projects_dirs)
# @used-by :func:`Df.Harness.lib.research._resolve_relocated_target()`
# @used-by :func:`canonicalize_root_dir()`
# @used-by :func:`discover_overlay_file()`
# @used-by :func:`live.test_live_chrome_ua_extension._chrome_paths()`
# @used-by :func:`test_chrome_ua_extension._df_ext_dir()`
# @used-by :meth:`Df.Harness.Gate.RepoOwnershipSpecification.RepoOwnershipSpecification.is_owned_repo()`
# @used-by :meth:`Df.Harness.Git.VerificationSpecResolver.VerificationSpecResolver.resolve()`
# @used-by :meth:`Df.Harness.Issue.RepoLocator.RepoLocator.search_registry_and_roots()`
# @used-by :meth:`Df.Harness.Text.Browser.ChromeExtensionInstaller.ChromeExtensionInstaller.__init__()`
# @used-by :meth:`Df.Harness.Text.Browser.ChromeSettingsSyncer.ChromeSettingsSyncer.__init__()`
# @used-by :meth:`Df.Harness.Text.Browser.ChromeWindowSnapshot.ChromeWindowSnapshot.__is_primary_udd()`
# @used-by :meth:`Df.Harness.Text.Browser.ChromeWorkspaceRestarter.ChromeWorkspaceRestarter.__init__()`
# @used-by :meth:`Df.Harness.Text.Browser.Win32ChromeAdapter.Win32ChromeAdapter.__resolve_pwsh()`
# @used-by :meth:`Df.Harness.Upwork.DoctorAuditor.DoctorAuditor.audit()`
# @used-by :meth:`Df.Harness.Upwork.ProjectDirResolver.ProjectDirResolver.__resolve_indexed()`
# @used-by :meth:`live.test_live_chrome_extension_installer.LiveChromeExtensionInstallerTests.test_01_live_chrome_139_installs_persists_without_flags_and_preserves_sessions()`
# @used-by :meth:`live.test_live_chrome_settings_syncer.LiveChromeSettingsSyncerTests.test_01_live_chrome_139_inspects_and_syncs_settings_without_crash()`
# @used-by :meth:`test_path_overlay_isolation.PathOverlayIsolationTests.test_01_paths_report_check_isolates_harness_from_broken_external_project_overlays()`
# @used-by :meth:`test_path_overlay_isolation.PathOverlayIsolationTests.test_02_discovery_globs_filter_non_overlay_dirs_and_repo_locator_skips_non_overlays()`
# @used-by :meth:`test_path_overlay_isolation.PathOverlayIsolationTests.test_03_repo_locator_isolates_conflicting_overlay_and_discovers_mid_process_overlay()`
# @used-by :meth:`test_path_registry.PathRegistryTests.test_cross_root_relocation_workflow_completion_review_and_antigravity_registration()`
# @used-by :meth:`test_path_registry.PathRegistryTests.test_custom_overlay_end_to_end_context_workflow_text_diagnostics_and_completion_canonicalization()`
# @used-by :meth:`test_path_registry.PathRegistryTests.test_df_servers_relocation_and_nested_server_artifact_root()`
# @used-by :meth:`test_path_registry.PathRegistryTests.test_is_tracked_workspace_supports_registered_single_projects_and_declarative_opt_outs()`
# @used-by :meth:`test_path_registry.PathRegistryTests.test_mid_process_overlay_creation_and_edit_invalidate_reverse_links_and_stay_fast()`
# @used-by :meth:`test_path_registry.PathRegistryTests.test_redirected_userprofile_separates_os_user_home_preserves_sandboxes_and_auto_detects_a6()`
# @used-by :meth:`test_path_registry.PathRegistryTests.test_similar_projects_groups_symmetric_overlays_affiliated_paths_and_validation()`
# @used-by :meth:`test_path_registry.PathRegistryTests.test_template_and_schema_error_paths_reject_cycles_unknowns_symlinks_and_conflicts()`
# @used-by :meth:`test_path_registry.PathRegistryTests.test_v2_filesystem_auto_detection_journals_context_provenance_and_migration()`
# @used-by :meth:`test_path_registry_perf.PathRegistryPerformanceTests.test_refresh_known_overlay_links_uses_ttl_and_resets_on_clear()`
# @used-by :meth:`test_text_browser.TextBrowserTests.test_m2a_extension_manifest_key_and_multi_profile_tab_broker_isolation()`
# @used-by :meth:`test_upwork_v2_root_card.UpworkV2RootCardTests.test_custom_registry_without_v2_upwork_falls_back_to_v2()`
def load_registry(registry_path: str | Path | None=None, *, primary: str | Path | None=None, env: dict[str, str] | None=None) -> PathRegistry:
	return dfh_load_registry(registry_path, primary=primary, env=env, default_registry_file=DEFAULT_REGISTRY_FILE)
# @used-by unused
def normalize_path_str(raw: str, *, preserve_trailing_slash: bool=False) -> str:
	return dfh_normalize_path_str(raw, preserve_trailing_slash=preserve_trailing_slash)
# @used-by :meth:`Df.Harness.Upwork.CliRunner.CliRunner.__run_paths()`
# @used-by :meth:`Df.Harness.Upwork.DoctorAuditor.DoctorAuditor.audit()`
# @used-by :meth:`test_opencode_addons_registry.OpenCodeAddonsRegistryTests.test_project_overlay_is_discovered_from_the_registered_root()`
# @used-by :meth:`test_path_overlay_isolation.PathOverlayIsolationTests.test_01_paths_report_check_isolates_harness_from_broken_external_project_overlays()`
# @used-by :meth:`test_path_registry.PathRegistryTests.test_live_registry_and_runtime_contain_no_hardcoded_host_paths_outside_r_and_validate_five_overlays()`
# @used-by :meth:`test_path_registry.PathRegistryTests.test_similar_projects_groups_symmetric_overlays_affiliated_paths_and_validation()`
def paths_report(project: str | Path | None=None, *, expand: str | None=None, check: bool=False, registry: PathRegistry | None=None) -> dict[str, Any]:
	return PathReporter(project, expand=expand, check=check, registry=registry).run()
# @used-by :func:`Df.Harness.lib.browser.dfh_endpoint_lock()`
# @used-by :func:`Df.Harness.lib.browser.dfh_save_cdp_identity()`
# @used-by :func:`Df.Harness.lib.grounding.dfh_load_fact_ledger()`
# @used-by :func:`Df.Harness.lib.issue_turn._evidence_roots()`
# @used-by :func:`Df.Harness.lib.issue_turn.dfh_workspace_repo_slugs()`
# @used-by :func:`Df.Harness.lib.research.dfh_observed_use()`
# @used-by :func:`Df.Harness.lib.text_claims.dfh_registry_path()`
# @used-by :func:`Df.Harness.lib.text_workflow.dfh_text_folder()`
# @used-by :func:`Df.Harness.lib.worktree.dfh_prepare_worktrees_base_dir()`
# @used-by :func:`agent_tools.evidence.source_reference()`
# @used-by :func:`agent_tools.repo_wait._workspace_code_repos()`
# @used-by :func:`agent_tools.worktree_flow.worktree_land()`
# @used-by :func:`agent_tools.worktree_flow.worktree_land_batch()`
# @used-by :func:`test_arch_review_cli._init_text_workspace()`
# @used-by :func:`test_df_harness_s11_wave2a_workflow._seed_project()`
# @used-by :func:`test_probe_error_claim_and_grounding._seed_grounding_project()`
# @used-by :meth:`Df.Harness.Analysis.Claim.ManifestPrimaryVerifier.ManifestPrimaryVerifier.verify()`
# @used-by :meth:`Df.Harness.Analysis.LocalSourceResolver.LocalSourceResolver.resolve()`
# @used-by :meth:`Df.Harness.Analysis.Merger.Merger.save()`
# @used-by :meth:`Df.Harness.Analysis.ObservationResolver.ObservationResolver.__lookup_index()`
# @used-by :meth:`Df.Harness.Analysis.OwnedPublisher.OwnedPublisher.publish()`
# @used-by :meth:`Df.Harness.Analysis.Publisher.Publisher.__resolve_project_root()`
# @used-by :meth:`Df.Harness.Analysis.RedFlagSyncer.RedFlagSyncer.sync()`
# @used-by :meth:`Df.Harness.Analysis.Saver.Saver.save()`
# @used-by :meth:`Df.Harness.Arch.IssueSpecHydrator.IssueSpecHydrator.__root_evidence_dirs()`
# @used-by :meth:`Df.Harness.Arch.ModuleBlobStore.ModuleBlobStore.__collect_active_package_hashes()`
# @used-by :meth:`Df.Harness.Arch.PivotDivergenceSpecification.PivotDivergenceSpecification.__find_context_pointer()`
# @used-by :meth:`Df.Harness.Arch.RepoReceiptSpecification.RepoReceiptSpecification.__sole_workspace_repo()`
# @used-by :meth:`Df.Harness.Arch.ReviewIndexRepository.ReviewIndexRepository.arch_dir()`
# @used-by :meth:`Df.Harness.Arch.ReviewLedgerWriter.ReviewLedgerWriter.register_package_index()`
# @used-by :meth:`Df.Harness.Arch.ReviewStorageRouter.ReviewStorageRouter.__find_indexed_entry()`
# @used-by :meth:`Df.Harness.Arch.ReviewStorageRouter.ReviewStorageRouter.__resolve_unlinked_pkg_path()`
# @used-by :meth:`Df.Harness.Arch.ReviewStorageRouter.ReviewStorageRouter.__workspace_related_owners()`
# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.prepare_package()`
# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.read_review_input()`
# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.record_review()`
# @used-by :meth:`Df.Harness.Arch.SiblingSupersessionSpecification.SiblingSupersessionSpecification.__evidence_candidates()`
# @used-by :meth:`Df.Harness.Arch.StrategicPivotPackager.StrategicPivotPackager.__failed_boundary_class()`
# @used-by :meth:`Df.Harness.Arch.StrategicPivotPackager.StrategicPivotPackager.__freeze_pivot_payload()`
# @used-by :meth:`Df.Harness.Arch.StrategicPivotPackager.StrategicPivotPackager.__load_primary_request()`
# @used-by :meth:`Df.Harness.Arch.StrategicPivotStore.StrategicPivotStore.__persist_report_bytes()`
# @used-by :meth:`Df.Harness.Arch.WorktreePivotResetter.WorktreePivotResetter.__archive_and_reset()`
# @used-by :meth:`Df.Harness.Aspect.Providers.EvidenceIndexProvider.EvidenceIndexProvider.hydrate_external()`
# @used-by :meth:`Df.Harness.Experiment.ArtifactVerifier.ArtifactVerifier.verify()`
# @used-by :meth:`Df.Harness.Experiment.PlanLoader.PlanLoader.__init__()`
# @used-by :meth:`Df.Harness.Experiment.PlanPreparer.PlanPreparer.__init__()`
# @used-by :meth:`Df.Harness.Experiment.PlanStore.PlanStore.__init__()`
# @used-by :meth:`Df.Harness.Experiment.PreregistrationAuditor.PreregistrationAuditor.__init__()`
# @used-by :meth:`Df.Harness.Experiment.ResultValidator.ResultValidator.__check_run()`
# @used-by :meth:`Df.Harness.Experiment.RunLoader.RunLoader.load_run()`
# @used-by :meth:`Df.Harness.Experiment.RunRecorder.RunRecorder.record_run()`
# @used-by :meth:`Df.Harness.Gate.ExternalWriteGate.ExternalWriteGate.__match_turns_dir()`
# @used-by :meth:`Df.Harness.Gate.ExternalWriteGate.ExternalWriteGate.__match_upwork_root()`
# @used-by :meth:`Df.Harness.Git.LandAttemptLedger.LandAttemptLedger.__resolve_turns_dir()`
# @used-by :meth:`Df.Harness.Git.LandAttemptLedger.LandAttemptLedger.default_path()`
# @used-by :meth:`Df.Harness.Git.LandBootstrapPolicy.LandBootstrapPolicy.__mode_path()`
# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.__evaluate_ratchet_breach()`
# @used-by :meth:`Df.Harness.Git.LandingLease.LandingLease.__init__()`
# @used-by :meth:`Df.Harness.Git.MagentoComposerLocator.MagentoComposerLocator.__collect_project_repos()`
# @used-by :meth:`Df.Harness.Git.MainCheckoutMutationSpecification.MainCheckoutMutationSpecification.__lease_auth_path()`
# @used-by :meth:`Df.Harness.Git.Phase1VerificationCache.Phase1VerificationCache.__init__()`
# @used-by :meth:`Df.Harness.Git.PolyglotTestRunner.PolyglotTestRunner.__sandbox_root()`
# @used-by :meth:`Df.Harness.Git.RepoGate.RepoGate.is_issue_tracked()`
# @used-by :meth:`Df.Harness.Git.RepoGate.RepoGate.tdd_project_root()`
# @used-by :meth:`Df.Harness.Git.TransientWaitRunner.TransientWaitRunner.__active_turn_paths()`
# @used-by :meth:`Df.Harness.Git.TransientWaitRunner.TransientWaitRunner.__workspace_code_repos()`
# @used-by :meth:`Df.Harness.Git.WorktreePathResolver.WorktreePathResolver.__resolve_deleted()`
# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__check_parent_requirement()`
# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__run_land_checks()`
# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__run_python_suite_with_cov()`
# @used-by :meth:`Df.Harness.Grounding.DeliveredIssueTracker.DeliveredIssueTracker.__append_registry_turns_dir()`
# @used-by :meth:`Df.Harness.Grounding.EvidenceBundleIngestor.EvidenceBundleIngestor.__evidence_dirs()`
# @used-by :meth:`Df.Harness.Grounding.EvidenceBundleIngestor.EvidenceBundleIngestor.__ingest_verified_probe_errors()`
# @used-by :meth:`Df.Harness.Grounding.Tier0Index.Tier0Index.__init__()`
# @used-by :meth:`Df.Harness.Issue.AcceptanceGate.AcceptanceGate.__load_receipt()`
# @used-by :meth:`Df.Harness.Issue.CommentGrounder.CommentGrounder.__resolve_root()`
# @used-by :meth:`Df.Harness.Issue.CompetingTurnChecker.CompetingTurnChecker.__candidate_turns_dirs()`
# @used-by :meth:`Df.Harness.Issue.EvidenceWorkspace.EvidenceWorkspace.__target_for_project_root()`
# @used-by :meth:`Df.Harness.Issue.EvidenceWorkspace.EvidenceWorkspace.evidence_issue_files()`
# @used-by :meth:`Df.Harness.Issue.EvidenceWorkspace.EvidenceWorkspace.issue_target_for_path()`
# @used-by :meth:`Df.Harness.Issue.EvidenceWorkspace.EvidenceWorkspace.meta_dir_for_project_root()`
# @used-by :meth:`Df.Harness.Issue.IssueFirstInheritor.IssueFirstInheritor.__candidate_project_roots()`
# @used-by :meth:`Df.Harness.Issue.IssueMetadataPrepender.IssueMetadataPrepender.resolve_project_root()`
# @used-by :meth:`Df.Harness.Issue.ParityAuditor.ParityAuditor.__load_exemptions()`
# @used-by :meth:`Df.Harness.Issue.ParityAuditor.ParityAuditor.peer_code_repo_candidates()`
# @used-by :meth:`Df.Harness.Issue.PendingPeerFinder.PendingPeerFinder.find()`
# @used-by :meth:`Df.Harness.Issue.PendingRepoResolver.PendingRepoResolver.__is_declared_code_repo()`
# @used-by :meth:`Df.Harness.Issue.RepoLocator.RepoLocator.__append_peer_repos()`
# @used-by :meth:`Df.Harness.Issue.RepoLocator.RepoLocator.__append_project_paths()`
# @used-by :meth:`Df.Harness.Issue.RepoLocator.RepoLocator.__index_discovery_roots()`
# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.__collect_repos_and_issues()`
# @used-by :meth:`Df.Harness.Magento.DeployConfig.DeployConfig.load()`
# @used-by :meth:`Df.Harness.Meta.Blocks.Blocks.__turn_state_platform()`
# @used-by :meth:`Df.Harness.Meta.Builders.Builders.__find_issue_state_pair()`
# @used-by :meth:`Df.Harness.Meta.Builders.Builders.build_journal()`
# @used-by :meth:`Df.Harness.Meta.MetricsSummarizer.MetricsSummarizer.__save_executor_metadata()`
# @used-by :meth:`Df.Harness.Meta.MetricsSummarizer.MetricsSummarizer.project_metrics()`
# @used-by :meth:`Df.Harness.Meta.ProjectIdentity.ProjectIdentity.__lookup_name_from_project_json()`
# @used-by :meth:`Df.Harness.Project.AttachmentInventory.AttachmentInventory.__init__()`
# @used-by :meth:`Df.Harness.Project.AttachmentKbSyncer.AttachmentKbSyncer.sync()`
# @used-by :meth:`Df.Harness.Project.CardSyncer.CardSyncer.sync()`
# @used-by :meth:`Df.Harness.Project.Context.ContextAssembler.ContextAssembler.assemble()`
# @used-by :meth:`Df.Harness.Project.Context.ContextGenerator.ContextGenerator.generate()`
# @used-by :meth:`Df.Harness.Project.Context.LetterDiscoverer.LetterDiscoverer.default_config()`
# @used-by :meth:`Df.Harness.Project.DriftAuditor.DriftAuditor.audit()`
# @used-by :meth:`Df.Harness.Project.ExtraSourceBuilder.ExtraSourceBuilder.build()`
# @used-by :meth:`Df.Harness.Project.ExtraSourceBuilder.ExtraSourceBuilder.load_media_descriptions()`
# @used-by :meth:`Df.Harness.Project.FinalizeDriftGuard.FinalizeDriftGuard.require()`
# @used-by :meth:`Df.Harness.Project.Intake.CaptureCommitter.CaptureCommitter.__run_commit()`
# @used-by :meth:`Df.Harness.Project.Intake.CaptureCommitter.CaptureCommitter.resolve_project()`
# @used-by :meth:`Df.Harness.Project.Intake.IntakeIndexer.IntakeIndexer.rebuild()`
# @used-by :meth:`Df.Harness.Project.Intake.ReceiptBuilder.ReceiptBuilder.build()`
# @used-by :meth:`Df.Harness.Project.Intake.ReceiptValidator.ReceiptValidator.validate()`
# @used-by :meth:`Df.Harness.Project.Intake.ReceiptValidator.ReceiptValidator.verify_snapshot()`
# @used-by :meth:`Df.Harness.Project.KbPopulator.KbPopulator.populate()`
# @used-by :meth:`Df.Harness.Project.RegistrationAttemptStarter.RegistrationAttemptStarter.begin()`
# @used-by :meth:`Df.Harness.Project.RegistrationExpectation.RegistrationExpectation.build()`
# @used-by :meth:`Df.Harness.Project.RegistrationStore.RegistrationStore.save()`
# @used-by :meth:`Df.Harness.Project.Rename.PostRenameVerifier.PostRenameVerifier.__launcher_stale_files()`
# @used-by :meth:`Df.Harness.Project.Rename.PostRenameVerifier.PostRenameVerifier.__probe_workflow()`
# @used-by :meth:`Df.Harness.Project.Rename.ProjectRenamer.ProjectRenamer.__extract_prior_ag_id()`
# @used-by :meth:`Df.Harness.Project.Rename.ProjectRenamer.ProjectRenamer.__sync_registrations()`
# @used-by :meth:`Df.Harness.Project.Rename.ProjectRenamer.ProjectRenamer.__validate_inputs()`
# @used-by :meth:`Df.Harness.Project.Rename.ProjectRenamer.ProjectRenamer.maybe_promote_domain()`
# @used-by :meth:`Df.Harness.Project.Rename.StateRewriter.StateRewriter.__update_project_json()`
# @used-by :meth:`Df.Harness.Project.Rename.StateRewriter.StateRewriter.migrate_journal_state()`
# @used-by :meth:`Df.Harness.Project.Rename.StateRewriter.StateRewriter.refresh_workflow_file_hash()`
# @used-by :meth:`Df.Harness.Project.Rename.StateRewriter.StateRewriter.rewrite()`
# @used-by :meth:`Df.Harness.Project.Rename.StateRewriter.StateRewriter.rewrite_launcher_handoffs()`
# @used-by :meth:`Df.Harness.Project.WebsiteCardSyncer.WebsiteCardSyncer.sync()`
# @used-by :meth:`Df.Harness.Project.WebsiteCardSyncer.WebsiteCardSyncer.sync_initial()`
# @used-by :meth:`Df.Harness.Research.Collector.Collector.collect()`
# @used-by :meth:`Df.Harness.Research.Collector.Collector.load_observation()`
# @used-by :meth:`Df.Harness.Research.EvidenceQuerier.EvidenceQuerier.query()`
# @used-by :meth:`Df.Harness.Research.Extractor.Extractor.extract_file()`
# @used-by :meth:`Df.Harness.Research.Extractor.Extractor.extract_observation()`
# @used-by :meth:`Df.Harness.Research.SiteSummarizer.SiteSummarizer.summarize()`
# @used-by :meth:`Df.Harness.Review.DispositionRecorder.DispositionRecorder.record()`
# @used-by :meth:`Df.Harness.Review.MerkleCacheUpdater.MerkleCacheUpdater.__default_analysis()`
# @used-by :meth:`Df.Harness.Review.MerkleCacheUpdater.MerkleCacheUpdater.update()`
# @used-by :meth:`Df.Harness.Review.MerkleDeltaCalculator.MerkleDeltaCalculator.load_cache()`
# @used-by :meth:`Df.Harness.Review.PackageEnvelopeReader.PackageEnvelopeReader.load_analysis()`
# @used-by :meth:`Df.Harness.Review.PackagePreparer.PackagePreparer.prepare()`
# @used-by :meth:`Df.Harness.Review.VerdictPreparer.VerdictPreparer.__write_artifacts()`
# @used-by :meth:`Df.Harness.Tdd.CodeClassifier.CodeClassifier.__deleted_worktree_repos()`
# @used-by :meth:`Df.Harness.Tdd.MechanicalExemption.MechanicalExemption.__candidate_recipe_dirs()`
# @used-by :meth:`Df.Harness.Tdd.MechanicalExemption.MechanicalExemption.record_exemption()`
# @used-by :meth:`Df.Harness.Tdd.ModuleSubgraphCache.ModuleSubgraphCache.default_path()`
# @used-by :meth:`Df.Harness.Tdd.RatchetGuard.RatchetGuard.turn_receipt_dirs()`
# @used-by :meth:`Df.Harness.Tdd.TestImpactIndex.TestImpactIndex.default_path()`
# @used-by :meth:`Df.Harness.Tdd.WorktreeLandParityChecker.WorktreeLandParityChecker.__find_active_turn()`
# @used-by :meth:`Df.Harness.Tdd.WorktreeLandParityChecker.WorktreeLandParityChecker.__resolve_project_root()`
# @used-by :meth:`Df.Harness.TestRunner.SuiteRunner.SuiteRunner.__resolve_storage_paths()`
# @used-by :meth:`Df.Harness.TestRunner.WorkerSemaphore.WorkerSemaphore.default_slots_dir()`
# @used-by :meth:`Df.Harness.Text.ClaimRegistryStore.ClaimRegistryStore.save()`
# @used-by :meth:`Df.Harness.Text.DiagnosticsScanner.DiagnosticsScanner.__scan_ancestry_scope()`
# @used-by :meth:`Df.Harness.Text.IntakeSourceEvaluator.IntakeSourceEvaluator.__load_verified_project_state()`
# @used-by :meth:`Df.Harness.Text.SourceEvaluator.SourceEvaluator.__verify_dom_identity()`
# @used-by :meth:`Df.Harness.Text.Workspace.Workspace.__init__()`
# @used-by :meth:`Df.Harness.Upwork.CliRunner.CliRunner.__cmd_journal_upgrade()`
# @used-by :meth:`Df.Harness.Upwork.ConfigurationChecker.ConfigurationChecker.check()`
# @used-by :meth:`Df.Harness.Upwork.ProjectConfigurator.ProjectConfigurator.configure()`
# @used-by :meth:`Df.Harness.Upwork.ProjectConfigurator.ProjectConfigurator.default_context_config()`
# @used-by :meth:`Df.Harness.Upwork.ProjectInitializer.ProjectInitializer.__init_locked_state()`
# @used-by :meth:`Df.Harness.Workflow.AnalysisCardAuditor.AnalysisCardAuditor.__init__()`
# @used-by :meth:`Df.Harness.Workflow.AnswerRecorder.AnswerRecorder.record()`
# @used-by :meth:`Df.Harness.Workflow.AttachmentAuditor.AttachmentAuditor.__init__()`
# @used-by :meth:`Df.Harness.Workflow.HashCollector.HashCollector.evidence_paths()`
# @used-by :meth:`Df.Harness.Workflow.HashCollector.HashCollector.kb_paths()`
# @used-by :meth:`Df.Harness.Workflow.HealthAuditor.HealthAuditor.__init__()`
# @used-by :meth:`Df.Harness.Workflow.KbAuditor.KbAuditor.__init__()`
# @used-by :meth:`Df.Harness.Workflow.ProgressPublisher.ProgressPublisher.__init__()`
# @used-by :meth:`Df.Harness.Workflow.QuestionAdder.QuestionAdder.__init__()`
# @used-by :meth:`Df.Harness.Workflow.QuestionClaimer.QuestionClaimer.__init__()`
# @used-by :meth:`Df.Harness.Workflow.QuestionFinisher.QuestionFinisher.__init__()`
# @used-by :meth:`Df.Harness.Workflow.QuestionHandoff.QuestionHandoff.__init__()`
# @used-by :meth:`Df.Harness.Workflow.QuestionRefresher.QuestionRefresher.__init__()`
# @used-by :meth:`Df.Harness.Workflow.QuestionRegistry.QuestionRegistry.__init__()`
# @used-by :meth:`Df.Harness.Workflow.QuestionSearchRecorder.QuestionSearchRecorder.__init__()`
# @used-by :meth:`Df.Harness.Workflow.ReceiptVerifier.ReceiptVerifier.__init__()`
# @used-by :meth:`Df.Harness.Workflow.RegistrationStatusChecker.RegistrationStatusChecker.__init__()`
# @used-by :meth:`Df.Harness.Workflow.RequestAdopter.RequestAdopter.adopt()`
# @used-by :meth:`Df.Harness.Workflow.StageCompleter.StageCompleter.__init__()`
# @used-by :meth:`Df.Harness.Workflow.StageEngine.StageEngine.__init__()`
# @used-by :meth:`Df.Harness.Workflow.StateLoader.StateLoader.__init__()`
# @used-by :meth:`Df.Harness.Workflow.StateLoader.StateLoader.state_path()`
# @used-by :meth:`Df.Harness.Workflow.StateUpdater.StateUpdater.__init__()`
# @used-by :meth:`Df.Harness.Workflow.StatusSnapshotBuilder.StatusSnapshotBuilder.__init__()`
# @used-by :meth:`Df.Harness.Workflow.WorkflowResumer.WorkflowResumer.resume()`
# @used-by :meth:`test_blocked_report_anti_escape_and_scoped_hygiene.BlockedReportAntiEscapeAndScopedHygieneTests.test_01_forbidden_convergence_lock_excuses_rejected_in_response_and_continuation()`
# @used-by :meth:`test_blocked_report_anti_escape_and_scoped_hygiene.BlockedReportAntiEscapeAndScopedHygieneTests.test_02_unblocked_independent_open_turn_issues_rejected_while_blocked_family_and_closed_allowed()`
# @used-by :meth:`test_blocked_report_anti_escape_and_scoped_hygiene.BlockedReportAntiEscapeAndScopedHygieneTests.test_04_real_issue_first_readcache_worktree_liveness_and_external_request_urls()`
# @used-by :meth:`test_blocked_report_anti_escape_and_scoped_hygiene.BlockedReportAntiEscapeAndScopedHygieneTests.test_05_repo_local_evidence_global_isolation_and_uncommitted_files_msg()`
# @used-by :meth:`test_blocked_report_code_workspace.BlockedReportCodeWorkspaceTests.test_blocked_report_prepared_turn_allows_stop_checks_and_stop_gate_e2e()`
# @used-by :meth:`test_blocked_report_code_workspace.BlockedReportCodeWorkspaceTests.test_blocked_report_rejects_context_rotation_compaction_and_budget_reasons()`
# @used-by :meth:`test_blocked_report_code_workspace.BlockedReportCodeWorkspaceTests.test_tracked_code_workspace_allows_4track_doc5_with_local_open_parent_issue_and_e2e_prepare()`
# @used-by :meth:`test_blocked_report_code_workspace.BlockedReportCodeWorkspaceTests.test_tracked_code_workspace_rejects_finalized_untracked_missing_cont_and_bad_issues()`
# @used-by :meth:`test_blocked_report_code_workspace.BlockedReportCodeWorkspaceTests.test_tracked_code_workspace_rejects_plain_incomplete_doc5_client_tags_and_upwork_stages()`
# @used-by :meth:`test_blocked_report_hygiene_and_doc5_m2.BlockedReportHygieneAndDoc5M2Tests.test_blocked_report_records_journal_despite_hygiene_failures_and_allows_doc5()`
# @used-by :meth:`test_blocked_report_hygiene_and_doc5_m2.BlockedReportHygieneAndDoc5M2Tests.test_blocked_report_still_rejects_client_claim_ids_inside_doc5()`
# @used-by :meth:`test_blocked_report_input_spec.BlockedReportInputSpecTests.test_01_specification_rejects_continuation_variants_and_allows_scratch_and_stdin()`
# @used-by :meth:`test_blocked_report_input_spec.BlockedReportInputSpecTests.test_02_auditor_facade_and_ops_thread_response_path_and_preserve_629()`
# @used-by :meth:`test_blocked_report_input_spec.BlockedReportInputSpecTests.test_03_check_answer_and_prepare_reject_continuation_and_accept_scratch_e2e()`
# @used-by :meth:`test_blocked_report_input_spec.BlockedReportInputSpecTests.test_04_cli_execute_threads_response_file_without_type_error()`
# @used-by :meth:`test_blocked_report_local_defect.BlockedReportLocalDefectTests.test_01_prose_blaming_a_local_harness_defect_is_rejected()`
# @used-by :meth:`test_blocked_report_local_defect.BlockedReportLocalDefectTests.test_02_continuation_blocker_blaming_a_local_harness_defect_is_rejected()`
# @used-by :meth:`test_blocked_report_local_defect.BlockedReportLocalDefectTests.test_03_fenced_mentions_and_external_blockers_are_accepted()`
# @used-by :meth:`test_blocked_report_policy_and_review3_guard.BlockedReportPolicyAndReview3GuardTests.test_01_workflow_blocked_report_rejects_plain_non_doc5_response_like_step5()`
# @used-by :meth:`test_blocked_report_policy_and_review3_guard.BlockedReportPolicyAndReview3GuardTests.test_02_continuation_freshness_rejects_stale_prior_turn_and_archived_only_continuation()`
# @used-by :meth:`test_blocked_report_policy_and_review3_guard.BlockedReportPolicyAndReview3GuardTests.test_03_review3_structural_guard_blocks_renamed_hypotheses_and_probs_in_part1_while_allowing_part2()`
# @used-by :meth:`test_blocked_report_policy_and_review3_guard.BlockedReportPolicyAndReview3GuardTests.test_04_blocked_report_emits_workflow_adoption_diagnostics_for_orphaned_and_unadopted_requests()`
# @used-by :meth:`test_blocked_report_policy_and_review3_guard.BlockedReportPolicyAndReview3GuardTests.test_05_schema_help_blocked_report_example_roundtrips_with_doc5_requirement()`
# @used-by :meth:`test_blocked_report_policy_and_review3_guard.BlockedReportPolicyAndReview3GuardTests.test_06_f1_to_f5_leading_trailing_h1_standalone_cont_schema_doc5_and_same_conv_orphans()`
# @used-by :meth:`test_blocked_report_policy_and_review3_guard.BlockedReportPolicyAndReview3GuardTests.test_07_complete_stage_and_reply_prepared_invalidate_stale_continuation()`
# @used-by :meth:`test_df_harness_s11_wave2a.DfHarnessS11Wave2aTests.test_drift_red_flags_and_card_sync_classes()`
# @used-by :meth:`test_df_harness_s11_wave2c_cov_tail.DfHarnessS11Wave2CCovTailTests.test_grounding_ingestor_kb_membership_and_locale_fallback()`
# @used-by :meth:`test_external_spec_memento_and_kb_credit.ExternalSpecMementoAndKbCreditTests.test_03_response_auditor_auto_credits_verified_http_only_with_non_www_aliases()`
# @used-by :meth:`test_opencode_addons_registry.OpenCodeAddonsRegistryTests.test_project_is_a_symmetric_member_of_the_desktop_agent_addons_group()`
# @used-by :meth:`test_opencode_addons_registry.OpenCodeAddonsRegistryTests.test_project_overlay_is_discovered_from_the_registered_root()`
# @used-by :meth:`test_path_overlay_isolation.PathOverlayIsolationTests.test_02_discovery_globs_filter_non_overlay_dirs_and_repo_locator_skips_non_overlays()`
# @used-by :meth:`test_path_registry.PathRegistryTests.test_is_tracked_workspace_supports_registered_single_projects_and_declarative_opt_outs()`
# @used-by :meth:`test_path_registry.PathRegistryTests.test_live_five_projects_integration_across_harness_subsystems_and_cli()`
# @used-by :meth:`test_path_registry.PathRegistryTests.test_project_overlay_dag_cascades_and_remains_isolated_per_project()`
# @used-by :meth:`test_path_registry.PathRegistryTests.test_similar_projects_groups_symmetric_overlays_affiliated_paths_and_validation()`
# @used-by :meth:`test_path_registry.PathRegistryTests.test_template_and_schema_error_paths_reject_cycles_unknowns_symlinks_and_conflicts()`
# @used-by :meth:`test_path_registry.PathRegistryTests.test_transitive_escapes_literal_dollar_in_env_and_relative_slot_anchoring()`
# @used-by :meth:`test_path_registry.PathRegistryTests.test_v1_journal_only_upgrade_preserves_v1_project_layout_and_historical_receipts()`
# @used-by :meth:`test_path_registry.PathRegistryTests.test_v2_filesystem_auto_detection_journals_context_provenance_and_migration()`
# @used-by :meth:`test_path_registry_perf.PathRegistryPerformanceTests.test_project_paths_fast_cache_hits_and_invalidates_on_fs_mutations()`
# @used-by :meth:`test_path_registry_perf.PathRegistryPerformanceTests.test_project_paths_lru_retains_more_than_256_entries()`
# @used-by :meth:`test_turn_completion.AnswerPreparationRunnerTests.test_automatic_journal_only_upgrade_and_cli_subcommand()`
# @used-by :meth:`test_upwork_card_and_red_flags.UpworkCardAndRedFlagsTests.__make_project()`
# @used-by :meth:`test_upwork_card_and_red_flags.UpworkCardAndRedFlagsTests.test_bare_url_website_sync_and_legacy_migration()`
# @used-by :meth:`test_upwork_card_and_red_flags.UpworkCardAndRedFlagsTests.test_sync_initial_hypothesis_writes_bare_url_and_no_markers()`
# @used-by :meth:`test_upwork_intake_and_blocked_report_e2e.UpworkIntakeAndBlockedReportE2ETests.test_04_adversarial_silent_blocked_report_client_prose_and_tier0_arch()`
# @used-by :meth:`test_upwork_intake_and_blocked_report_e2e.UpworkIntakeAndBlockedReportE2ETests.test_05_progress_publisher_and_renderer_pass_doc4_hook_mode_across_all_blocks()`
# @used-by :meth:`test_upwork_v2_root_card.UpworkV2RootCardTests.test_custom_registry_without_v2_upwork_falls_back_to_v2()`
# @used-by :meth:`test_upwork_v2_root_card.UpworkV2RootCardTests.test_legacy_v2_readme_fallback_works_across_card_consumers()`
# @used-by :meth:`test_upwork_v2_root_card.UpworkV2RootCardTests.test_new_v2_upwork_project_creates_dot_md_not_readme()`
# @used-by :meth:`test_upwork_v2_root_card.UpworkV2RootCardTests.test_profile_routing_separates_upwork_and_standalone_v2_repos()`
def project_paths(path_or_root: str | Path, *, registry: PathRegistry | None=None, env: dict[str, str] | None=None, exact_root: bool=False) -> ProjectPaths:
	return dfh_project_paths(path_or_root, registry=registry, env=env, exact_root=exact_root, journal_sig_fn=_journal_cache_sig)
# @used-by :meth:`Df.Harness.Upwork.ConfigurationChecker.ConfigurationChecker.check()`
# @used-by :meth:`Df.Harness.Upwork.ProjectConfigurator.ProjectConfigurator.configure()`
def relocated_harness_code_dirs(*, primary: str | Path | None=None, registry: PathRegistry | None=None) -> tuple[Path, ...]:
	return dfh_relocated_harness_code_dirs(primary=primary, registry=registry)
# @used-by unused
def relocated_roots(*, registry: PathRegistry | None=None) -> dict[str, str]:
	return dfh_relocated_roots(registry=registry)
# @used-by :meth:`Df.Harness.Analysis.Publisher.Publisher.__resolve_project_root()`
# @used-by :meth:`Df.Harness.Issue.CommentGrounder.CommentGrounder.__resolve_root()`
# @used-by :meth:`Df.Harness.Issue.IssueMetadataPrepender.IssueMetadataPrepender.resolve_project_root()`
# @used-by :meth:`Df.Harness.Upwork.CliRunner.CliRunner.__cmd_journal_upgrade()`
# @used-by :meth:`test_path_registry.PathRegistryTests.test_live_five_projects_integration_across_harness_subsystems_and_cli()`
# @used-by :meth:`test_path_registry.PathRegistryTests.test_mid_process_overlay_creation_and_edit_invalidate_reverse_links_and_stay_fast()`
# @used-by :meth:`test_path_registry.PathRegistryTests.test_project_overlay_dag_cascades_and_remains_isolated_per_project()`
# @used-by :meth:`test_path_registry.PathRegistryTests.test_v2_filesystem_auto_detection_journals_context_provenance_and_migration()`
# @used-by :meth:`test_path_registry_perf.PathRegistryPerformanceTests.test_resolve_project_root_skips_host_overlay_scan_for_temp_subdirs()`
def resolve_project_root(target: str | Path, *, registry: PathRegistry | None=None, env: dict[str, str] | None=None) -> Path:
	return dfh_resolve_project_root(target, registry=registry, env=env, default_registry_file=DEFAULT_REGISTRY_FILE)
# @used-by :func:`Df.Harness.lib.research._resolve_relocated_target()`
# @used-by :meth:`Df.Harness.Experiment.PreregistrationAuditor.PreregistrationAuditor.__is_plan_commit()`
# @used-by :meth:`Df.Harness.Review.PackageEnvelopeReader.PackageEnvelopeReader.read_envelope()`
# @used-by :meth:`Df.Harness.Text.IntegrityVerifier.IntegrityVerifier.reconciled_integrity()`
# @used-by :meth:`Df.Harness.Text.Workspace.Workspace.operation_meta()`
# @used-by :meth:`Df.Harness.Text.Workspace.Workspace.read_check()`
# @used-by :meth:`Df.Harness.Workflow.StateLoader.StateLoader.load()`
# @used-by :meth:`test_path_registry.PathRegistryTests.test_cross_root_relocation_workflow_completion_review_and_antigravity_registration()`
# @used-by :meth:`test_path_registry.PathRegistryTests.test_df_servers_relocation_and_nested_server_artifact_root()`
# @used-by :meth:`test_project_rename.ProjectRenameTests.test_rename_preserves_launcher_handoff_reg_hash_and_review_lineage()`
def same_project_root(first: str | Path | None, second: str | Path | None, *, registry: PathRegistry | None=None) -> bool:
	return dfh_same_project_root(first, second, registry=registry)
# @used-by :func:`Df.Harness.lib.issue_turn._evidence_roots()`
# @used-by :meth:`Df.Harness.Arch.IssueSpecHydrator.IssueSpecHydrator.__evidence_candidates()`
# @used-by :meth:`Df.Harness.Arch.SiblingSupersessionSpecification.SiblingSupersessionSpecification.__evidence_candidates()`
# @used-by :meth:`Df.Harness.Issue.EvidenceWorkspace.EvidenceWorkspace.__target_for_project_root()`
# @used-by :meth:`Df.Harness.Issue.EvidenceWorkspace.EvidenceWorkspace.evidence_issue_files()`
# @used-by :meth:`Df.Harness.Issue.EvidenceWorkspace.EvidenceWorkspace.issue_target_for_path()`
# @used-by :meth:`Df.Harness.Issue.EvidenceWorkspace.EvidenceWorkspace.resolve_issue_targets()`
# @used-by :meth:`Df.Harness.Project.Intake.CaptureCommitter.CaptureCommitter.__init__()`
# @used-by :meth:`Df.Harness.Project.Intake.CaptureCommitter.CaptureCommitter.drain_incoming()`
# @used-by :meth:`Df.Harness.Project.Intake.CaptureCommitter.CaptureCommitter.resolve_project()`
# @used-by :meth:`Df.Harness.Project.Rename.ProjectRenamer.ProjectRenamer.update_projects_index()`
# @used-by :meth:`Df.Harness.Upwork.CliRunner.CliRunner.__cmd_init()`
# @used-by :meth:`Df.Harness.Upwork.CliRunner.CliRunner.__run_intake_drain()`
# @used-by :meth:`Df.Harness.Upwork.ProjectDirResolver.ProjectDirResolver.resolve_or_create()`
# @used-by :mod:`agent_tools.intake`
# @used-by :mod:`agent_tools.runtime`
def store_path(name: str, *, registry: PathRegistry | None=None) -> Path:
	return dfh_store_path(name, registry=registry)
# @used-by :meth:`Df.Harness.Issue.EvidenceWorkspace.EvidenceWorkspace.resolve_issue_targets()`
# @used-by :meth:`Df.Harness.Issue.RepoLocator.RepoLocator.search_registry_and_roots()`
def store_value(name: str, *, registry: PathRegistry | None=None) -> Any:
	return dfh_store_value(name, registry=registry)
# @used-by :func:`Df.Harness.lib.text_core.dfh_default_shell()`
# @used-by :meth:`Df.Harness.Git.CredentialLockCleaner.CredentialLockCleaner.__collect_candidates()`
# @used-by :meth:`Df.Harness.Upwork.PdfExtractor.PdfExtractor.find_poppler_tool()`
def tool_list(name: str, *, project_root: str | Path | None=None, registry: PathRegistry | None=None) -> list[str]:
	return dfh_tool_list(name, project_root=project_root, registry=registry)
# @used-by :meth:`Df.Harness.Git.HookInstaller.HookInstaller.install()`
# @used-by :meth:`Df.Harness.Git.VerificationSpecResolver.VerificationSpecResolver.__resolve_node_exe()`
# @used-by :meth:`Df.Harness.Magento.DeployConfig.DeployConfig.__resolve_tool()`
# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_07_cli_commands_registration_help_dry_run_and_exit_codes()`
# @used-by :mod:`agent_tools.git_gate`
def tool_path(name: str, *, project_root: str | Path | None=None, registry: PathRegistry | None=None) -> Path:
	return dfh_tool_path(name, project_root=project_root, registry=registry)
# @used-by unused
def tool_value(name: str, *, project_root: str | Path | None=None, registry: PathRegistry | None=None) -> Any:
	return dfh_tool_value(name, project_root=project_root, registry=registry)
# @used-by :meth:`test_opencode_addons_registry.OpenCodeAddonsRegistryTests.setUp()`
# @used-by :meth:`test_opencode_addons_registry.OpenCodeAddonsRegistryTests.test_relocation_maps_the_former_anomaly_location_to_the_current_root()`
# @used-by :meth:`test_opencode_addons_registry.OpenCodeAddonsRegistryTests.test_variables_expand_to_the_opencode_project_roots()`
# @used-by :meth:`test_path_registry.PathRegistryTests.test_similar_projects_groups_symmetric_overlays_affiliated_paths_and_validation()`
# @used-by :mod:`agent_tools.runtime`
def var_value(name: str, *, registry: PathRegistry | None=None) -> str:
	return dfh_var_value(name, registry=registry)
# @used-by :func:`Df.Harness.lib.browser.dfh_endpoint_lock()`
# @used-by :meth:`Df.Harness.Issue.EvidenceWorkspace.EvidenceWorkspace.__target_for_project_root()`
# @used-by :meth:`Df.Harness.Issue.EvidenceWorkspace.EvidenceWorkspace.issue_target_for_path()`
def workspace_override(path: str | Path, key: str | None=None, *, registry: PathRegistry | None=None) -> Any:
	return dfh_workspace_override(path, key, registry=registry)
