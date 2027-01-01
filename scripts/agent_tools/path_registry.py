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
def _candidate_discovery_roots(reg: PathRegistry) -> tuple[tuple, tuple[Path, ...]]:
	return dfh_candidate_discovery_roots(reg)
# @used-by :func:`project_paths()`
def _journal_cache_sig(root: Path, reg: PathRegistry) -> tuple:
	return dfh_journal_cache_sig(root, reg)
# @used-by :func:`Df.Harness.lib.research._resolve_relocated_target()`
# @used-by :meth:`Df.Harness.Upwork.ProjectDirResolver.ProjectDirResolver.__resolve_indexed()`
def _path_key(value: str | Path) -> str:
	return dfh_path_key(value)
# @used-by unused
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
def canonicalize_root_dir(value: str | Path, *, registry: PathRegistry | None=None) -> Path:
	return dfh_canonicalize_root_dir(value, registry or load_registry())
# @used-by :func:`git_fixture_cache._clear_harness_caches()`
# @used-by :meth:`Df.Harness.Project.Rename.ProjectRenamer.ProjectRenamer.__apply_mutations()`
# @used-by :meth:`Df.Harness.Project.Rename.ProjectRenamer.ProjectRenamer.__rollback()`
def clear_registry_cache() -> None:
	dfh_clear_registry_cache()
# @used-by :meth:`Df.Harness.Upwork.GlobalCustomizationManager.GlobalCustomizationManager.antigravity_global_config_dirs()`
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
def evaluate_similar_project_touches(touched_repo_files: list[Path] | tuple[Path, ...] | set[Path], *, registry: PathRegistry | None=None) -> list[dict[str, Any]]:
	return SimilarProjectAuditor(touched_repo_files, registry=registry).run()
# @used-by unused
def expand_structure(value: Any, variables: dict[str, str], *, env: dict[str, str] | None=None) -> Any:
	return dfh_expand_structure(value, variables, env=env)
# @used-by :meth:`Df.Harness.Git.VerificationSpecResolver.VerificationSpecResolver.__expand_token()`
def expand_template(template: str, variables: dict[str, str], *, env: dict[str, str] | None=None, normalize: bool=True, _resolving: tuple[str, ...]=()) -> str:
	return dfh_expand_template(template, variables, env=env, normalize=normalize, _resolving=_resolving)
# @used-by unused
def is_tracked_workspace(root: str | Path, *, registry: PathRegistry | None=None, projects_dirs=None) -> tuple[bool, Path]:
	return dfh_is_tracked_workspace(root, registry=registry, projects_dirs=projects_dirs)
# @used-by :func:`Df.Harness.lib.research._resolve_relocated_target()`
# @used-by :func:`canonicalize_root_dir()`
# @used-by :func:`discover_overlay_file()`
# @used-by :meth:`Df.Apps.Magento.Common.WinAdaptationCatalog.WinAdaptationCatalog.__fallback_reference_provider()`
# @used-by :meth:`Df.Harness.Gate.RepoOwnershipSpecification.RepoOwnershipSpecification.is_owned_repo()`
# @used-by :meth:`Df.Harness.Gate.RepoOwnershipSpecification.RepoOwnershipSpecification.is_upstream_readonly_repo()`
# @used-by :meth:`Df.Harness.Git.VerificationSpecResolver.VerificationSpecResolver.resolve()`
# @used-by :meth:`Df.Harness.Issue.RepoLocator.RepoLocator.search_registry_and_roots()`
# @used-by :meth:`Df.Harness.Text.Browser.ChromeExtensionInstaller.ChromeExtensionInstaller.__init__()`
# @used-by :meth:`Df.Harness.Text.Browser.ChromeSettingsSyncer.ChromeSettingsSyncer.__init__()`
# @used-by :meth:`Df.Harness.Text.Browser.ChromeWindowSnapshot.ChromeWindowSnapshot.__is_primary_udd()`
# @used-by :meth:`Df.Harness.Text.Browser.ChromeWorkspaceRestarter.ChromeWorkspaceRestarter.__init__()`
# @used-by :meth:`Df.Harness.Text.Browser.Win32ChromeAdapter.Win32ChromeAdapter.__resolve_pwsh()`
# @used-by :meth:`Df.Harness.Upwork.DoctorAuditor.DoctorAuditor.__audit_body()`
# @used-by :meth:`Df.Harness.Upwork.ProjectDirResolver.ProjectDirResolver.__resolve_indexed()`
# @used-by tests/201–220/213.py
# @used-by tests/201–220/219.py
# @used-by tests/201–220/220.py
# @used-by tests/21–40/34.py::T34::t1
# @used-by tests/21–40/34.py::T34::t2
# @used-by tests/21–40/34.py::T34::t3
# @used-by tests/61–80/71.py
# @used-by tests/61–80/71.py::T71::t1
# @used-by tests/61–80/76.py
# @used-by tests/81–100/81.py
def load_registry(registry_path: str | Path | None=None, *, primary: str | Path | None=None, env: dict[str, str] | None=None) -> PathRegistry:
	return dfh_load_registry(registry_path, primary=primary, env=env, default_registry_file=DEFAULT_REGISTRY_FILE)
# @used-by unused
def normalize_path_str(raw: str, *, preserve_trailing_slash: bool=False) -> str:
	return dfh_normalize_path_str(raw, preserve_trailing_slash=preserve_trailing_slash)
# @used-by :meth:`Df.Harness.Upwork.CliRunner.CliRunner.__run_paths()`
# @used-by :meth:`Df.Harness.Upwork.DoctorAuditor.DoctorAuditor.__audit_body()`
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
# @used-by :func:`agent_tools.worktree_flow._dispatch_single_with_budget()`
# @used-by :func:`agent_tools.worktree_flow._resolve_wait_ticket_repo()`
# @used-by :func:`agent_tools.worktree_flow.worktree_land()`
# @used-by :func:`agent_tools.worktree_flow.worktree_land_batch()`
# @used-by :meth:`Df.Apps.Magento.Aspect.ForeignVendorPatchCheck.ForeignVendorPatchCheck.__read_registry_paths()`
# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.__collect_candidate_repos()`
# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.__fallback_paths_store()`
# @used-by :meth:`Df.Apps.Magento.Common.CleanCoreReferenceProvider.CleanCoreReferenceProvider.__resolve_project_m2v()`
# @used-by :meth:`Df.Apps.Magento.Common.ComposerModuleLocator.ComposerModuleLocator.__collect_project_repos()`
# @used-by :meth:`Df.Apps.Magento.Common.WinAdaptationCatalog.WinAdaptationCatalog.__overlay_m2v()`
# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.__resolve_store_root()`
# @used-by :meth:`Df.Apps.Magento.Sync.GitignoreRegistrySynchronizer.GitignoreRegistrySynchronizer.resolve_project_store()`
# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.__resolve_roots()`
# @used-by :meth:`Df.Apps.Magento.Verify.MagentoLocalVhostCheck.MagentoLocalVhostCheck.__load_project_paths()`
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
# @used-by :meth:`Df.Harness.Arch.ReviewIndexRepository.ReviewIndexRepository.temp_arch_dir()`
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
# @used-by :meth:`Df.Harness.Command.ShellWriteTargetInspector.ShellWriteTargetInspector.__store_from_paths_json()`
# @used-by :meth:`Df.Harness.Deploy.EnvironmentRegistry.EnvironmentRegistry.load()`
# @used-by :meth:`Df.Harness.Experiment.ArtifactVerifier.ArtifactVerifier.verify()`
# @used-by :meth:`Df.Harness.Experiment.PlanLoader.PlanLoader.__init__()`
# @used-by :meth:`Df.Harness.Experiment.PlanPreparer.PlanPreparer.__init__()`
# @used-by :meth:`Df.Harness.Experiment.PlanStore.PlanStore.__init__()`
# @used-by :meth:`Df.Harness.Experiment.PreregistrationAuditor.PreregistrationAuditor.__init__()`
# @used-by :meth:`Df.Harness.Experiment.ResultValidator.ResultValidator.__check_run()`
# @used-by :meth:`Df.Harness.Experiment.RunLoader.RunLoader.load_run()`
# @used-by :meth:`Df.Harness.Experiment.RunRecorder.RunRecorder.record_run()`
# @used-by :meth:`Df.Harness.Gate.ExternalWriteGate.ExternalWriteGate.__match_project_path()`
# @used-by :meth:`Df.Harness.Git.IssueCloseVerifier.IssueCloseVerifier.__evidence_dirs_for_root()`
# @used-by :meth:`Df.Harness.Git.LandAttemptLedger.LandAttemptLedger.__resolve_turns_dir()`
# @used-by :meth:`Df.Harness.Git.LandAttemptLedger.LandAttemptLedger.default_path()`
# @used-by :meth:`Df.Harness.Git.LandingLease.LandingLease.__init__()`
# @used-by :meth:`Df.Harness.Git.LandingQueue.LandingQueue.__init__()`
# @used-by :meth:`Df.Harness.Git.MainCheckoutMutationSpecification.MainCheckoutMutationSpecification.__lease_auth_path()`
# @used-by :meth:`Df.Harness.Git.PolyglotTestRunner.PolyglotTestRunner.__sandbox_root()`
# @used-by :meth:`Df.Harness.Git.RepoGate.RepoGate.is_issue_tracked()`
# @used-by :meth:`Df.Harness.Git.RepoGate.RepoGate.tdd_project_root()`
# @used-by :meth:`Df.Harness.Git.TransientWaitRunner.TransientWaitRunner.__active_turn_paths()`
# @used-by :meth:`Df.Harness.Git.TransientWaitRunner.TransientWaitRunner.__workspace_code_repos()`
# @used-by :meth:`Df.Harness.Git.WorktreePathResolver.WorktreePathResolver.__resolve_deleted()`
# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__check_parent_requirement()`
# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__run_land_checks()`
# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__verify_rebased()`
# @used-by :meth:`Df.Harness.Grounding.ActiveCorpusBuilder.ActiveCorpusBuilder.__evidence_dirs()`
# @used-by :meth:`Df.Harness.Grounding.DeliveredIssueTracker.DeliveredIssueTracker.__append_registry_turns_dir()`
# @used-by :meth:`Df.Harness.Grounding.EvidenceBundleIngestor.EvidenceBundleIngestor.__evidence_dirs()`
# @used-by :meth:`Df.Harness.Grounding.EvidenceBundleIngestor.EvidenceBundleIngestor.__ingest_verified_probe_errors()`
# @used-by :meth:`Df.Harness.Grounding.Tier0Index.Tier0Index.__init__()`
# @used-by :meth:`Df.Harness.Issue.AcceptanceGate.AcceptanceGate.__load_receipt()`
# @used-by :meth:`Df.Harness.Issue.CompetingTurnChecker.CompetingTurnChecker.__candidate_turns_dirs()`
# @used-by :meth:`Df.Harness.Issue.EvidenceWorkspace.EvidenceWorkspace.__target_for_project_root()`
# @used-by :meth:`Df.Harness.Issue.EvidenceWorkspace.EvidenceWorkspace.evidence_issue_files()`
# @used-by :meth:`Df.Harness.Issue.EvidenceWorkspace.EvidenceWorkspace.issue_target_for_path()`
# @used-by :meth:`Df.Harness.Issue.EvidenceWorkspace.EvidenceWorkspace.meta_dir_for_project_root()`
# @used-by :meth:`Df.Harness.Issue.IssueEvidenceGrounder.IssueEvidenceGrounder.__resolve_code_repo_root()`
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
# @used-by :meth:`Df.Harness.Tdd.RatchetGuard.RatchetGuard.turn_receipt_dirs()`
# @used-by :meth:`Df.Harness.Tdd.WorktreeLandParityChecker.WorktreeLandParityChecker.__find_active_turn()`
# @used-by :meth:`Df.Harness.Tdd.WorktreeLandParityChecker.WorktreeLandParityChecker.__resolve_project_root()`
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
# @used-by tests/101–120/104.py
# @used-by tests/101–120/105.py
# @used-by tests/101–120/107.py
# @used-by tests/101–120/109.py
# @used-by tests/101–120/111.py
# @used-by tests/141–160/141.py
# @used-by tests/141–160/142.py
# @used-by tests/141–160/143.py
# @used-by tests/161–180/163.py
# @used-by tests/181–200/193.py
# @used-by tests/1–20/14.py
# @used-by tests/1–20/16.py::T16::_seed_t4_fix
# @used-by tests/61–80/67.py
# @used-by tests/61–80/68.py
# @used-by tests/61–80/73.py
# @used-by tests/81–100/100.py
# @used-by tests/81–100/100.py::T100::_build_store
# @used-by tests/81–100/82.py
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
# @used-by :meth:`Df.Harness.Issue.IssueEvidenceGrounder.IssueEvidenceGrounder.__resolve_cwd_root()`
# @used-by :meth:`Df.Harness.Issue.IssueMetadataPrepender.IssueMetadataPrepender.resolve_project_root()`
# @used-by :meth:`Df.Harness.Upwork.CliRunner.CliRunner.__cmd_journal_upgrade()`
def resolve_project_root(target: str | Path, *, registry: PathRegistry | None=None, env: dict[str, str] | None=None) -> Path:
	return dfh_resolve_project_root(target, registry=registry, env=env, default_registry_file=DEFAULT_REGISTRY_FILE)
# @used-by :func:`Df.Harness.lib.research._resolve_relocated_target()`
# @used-by :meth:`Df.Harness.Experiment.PreregistrationAuditor.PreregistrationAuditor.__is_plan_commit()`
# @used-by :meth:`Df.Harness.Review.PackageEnvelopeReader.PackageEnvelopeReader.read_envelope()`
# @used-by :meth:`Df.Harness.Text.IntegrityVerifier.IntegrityVerifier.reconciled_integrity()`
# @used-by :meth:`Df.Harness.Text.Workspace.Workspace.operation_meta()`
# @used-by :meth:`Df.Harness.Text.Workspace.Workspace.read_check()`
# @used-by :meth:`Df.Harness.Workflow.StateLoader.StateLoader.load()`
def same_project_root(first: str | Path | None, second: str | Path | None, *, registry: PathRegistry | None=None) -> bool:
	return dfh_same_project_root(first, second, registry=registry)
# @used-by :func:`Df.Harness.lib.issue_turn._evidence_roots()`
# @used-by :meth:`Df.Harness.Arch.IssueSpecHydrator.IssueSpecHydrator.__evidence_candidates()`
# @used-by :meth:`Df.Harness.Arch.SiblingSupersessionSpecification.SiblingSupersessionSpecification.__evidence_candidates()`
# @used-by :meth:`Df.Harness.Git.IssueCloseVerifier.IssueCloseVerifier.__release_evidence_files()`
# @used-by :meth:`Df.Harness.Issue.EvidenceWorkspace.EvidenceWorkspace.__target_for_project_root()`
# @used-by :meth:`Df.Harness.Issue.EvidenceWorkspace.EvidenceWorkspace.evidence_issue_files()`
# @used-by :meth:`Df.Harness.Issue.EvidenceWorkspace.EvidenceWorkspace.issue_target_for_path()`
# @used-by :meth:`Df.Harness.Issue.EvidenceWorkspace.EvidenceWorkspace.resolve_issue_targets()`
# @used-by :meth:`Df.Harness.Issue.IssueScopeContextResolver.IssueScopeContextResolver.__primary_root_if_match()`
# @used-by :meth:`Df.Harness.Project.Intake.CaptureCommitter.CaptureCommitter.__init__()`
# @used-by :meth:`Df.Harness.Project.Intake.CaptureCommitter.CaptureCommitter.drain_incoming()`
# @used-by :meth:`Df.Harness.Project.Intake.CaptureCommitter.CaptureCommitter.resolve_project()`
# @used-by :meth:`Df.Harness.Project.Rename.ProjectRenamer.ProjectRenamer.update_projects_index()`
# @used-by :meth:`Df.Harness.Upwork.CliRunner.CliRunner.__cmd_init()`
# @used-by :meth:`Df.Harness.Upwork.CliRunner.CliRunner.__run_intake_drain()`
# @used-by :meth:`Df.Harness.Upwork.ProjectDirResolver.ProjectDirResolver.resolve_or_create()`
# @used-by :mod:`agent_tools.intake`
# @used-by :mod:`agent_tools.runtime`
# @used-by tests/121–140/138.py
def store_path(name: str, *, registry: PathRegistry | None=None) -> Path:
	return dfh_store_path(name, registry=registry)
# @used-by :meth:`Df.Harness.Issue.EvidenceWorkspace.EvidenceWorkspace.resolve_issue_targets()`
# @used-by :meth:`Df.Harness.Issue.IssueScopeContextResolver.IssueScopeContextResolver.__primary_root_if_match()`
# @used-by :meth:`Df.Harness.Issue.RepoLocator.RepoLocator.search_registry_and_roots()`
# @used-by tests/21–40/34.py::T34::t1
# @used-by tests/21–40/34.py::T34::t2
def store_value(name: str, *, registry: PathRegistry | None=None) -> Any:
	return dfh_store_value(name, registry=registry)
# @used-by :func:`Df.Harness.lib.text_core.dfh_default_shell()`
# @used-by :meth:`Df.Harness.Git.CredentialLockCleaner.CredentialLockCleaner.__collect_candidates()`
# @used-by :meth:`Df.Harness.Upwork.PdfExtractor.PdfExtractor.find_poppler_tool()`
def tool_list(name: str, *, project_root: str | Path | None=None, registry: PathRegistry | None=None) -> list[str]:
	return dfh_tool_list(name, project_root=project_root, registry=registry)
# @used-by :meth:`Df.Harness.Deploy.SshPosixTransport.SshPosixTransport.build_ssh_argv()`
# @used-by :meth:`Df.Harness.Git.HookInstaller.HookInstaller.install()`
# @used-by :meth:`Df.Harness.Git.VerificationSpecResolver.VerificationSpecResolver.__resolve_node_exe()`
# @used-by :mod:`agent_tools.git_gate`
def tool_path(name: str, *, project_root: str | Path | None=None, registry: PathRegistry | None=None) -> Path:
	return dfh_tool_path(name, project_root=project_root, registry=registry)
# @used-by unused
def tool_value(name: str, *, project_root: str | Path | None=None, registry: PathRegistry | None=None) -> Any:
	return dfh_tool_value(name, project_root=project_root, registry=registry)
# @used-by :meth:`Df.Harness.Deploy.SshPosixTransport.SshPosixTransport.__build_subprocess_env()`
# @used-by :mod:`agent_tools.runtime`
# @used-by tests/21–40/34.py::T34::t1
def var_value(name: str, *, registry: PathRegistry | None=None) -> str:
	return dfh_var_value(name, registry=registry)
# @used-by :func:`Df.Harness.lib.browser.dfh_endpoint_lock()`
# @used-by :meth:`Df.Harness.Issue.EvidenceWorkspace.EvidenceWorkspace.__target_for_project_root()`
# @used-by :meth:`Df.Harness.Issue.EvidenceWorkspace.EvidenceWorkspace.issue_target_for_path()`
def workspace_override(path: str | Path, key: str | None=None, *, registry: PathRegistry | None=None) -> Any:
	return dfh_workspace_override(path, key, registry=registry)
