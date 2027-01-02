# 2026-10-11 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from pathlib import Path
import os
import tempfile
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
from Df.Core.lib.state import df_is_windows
from Df.Harness.lib.storage import dfh_create_bytes, dfh_data_dir_for, dfh_iter_embedded_json_objects, dfh_journal_data_dir_for, dfh_locked, dfh_read_addressed_json, dfh_replace_bytes, dfh_write_immutable_bytes
# @used-by :func:`Df.Harness.lib.text_workflow.dfh_write_candidate_output()`
# @used-by :func:`agent_tools.cleanup.restore_antigravity()`
# @used-by :func:`agent_tools.intake.commit_capture()`
# @used-by :func:`agent_tools.journal._publish()`
# @used-by :func:`agent_tools.journal.record_answer()`
# @used-by :func:`agent_tools.journal.record_step()`
# @used-by :func:`agent_tools.native_profiles._facade_ops()`
# @used-by :meth:`Df.Harness.Analysis.RedFlagSyncer.RedFlagSyncer.__write_card()`
# @used-by :meth:`Df.Harness.Analysis.Saver.Saver.__commit_locked()`
# @used-by :meth:`Df.Harness.Experiment.PlanPreparer.PlanPreparer.prepare_plan()`
# @used-by :meth:`Df.Harness.Experiment.RunRecorder.RunRecorder.__write_run()`
# @used-by :meth:`Df.Harness.Project.AttachmentInventory.AttachmentInventory.__register_bytes()`
# @used-by :meth:`Df.Harness.Project.ExtraSourceBuilder.ExtraSourceBuilder.__process_asset()`
# @used-by :meth:`Df.Harness.Project.Intake.CaptureCommitter.CaptureCommitter.__init__()`
# @used-by :meth:`Df.Harness.Project.KbPopulator.KbPopulator.populate()`
# @used-by :meth:`Df.Harness.Project.OnceFileWriter.OnceFileWriter.write()`
# @used-by :meth:`Df.Harness.Research.Collector.Collector.__persist_fresh()`
# @used-by :meth:`Df.Harness.Research.Extractor.Extractor.__write_cached()`
# @used-by :meth:`Df.Harness.Text.ClaimRegistryStore.ClaimRegistryStore.__persist()`
# @used-by :meth:`Df.Harness.Text.Workspace.Workspace.__write_applied_target()`
# @used-by :meth:`Df.Harness.Upwork.AttachmentDownloader.AttachmentDownloader.download()`
# @used-by :meth:`Df.Harness.Upwork.CliRunner.CliRunner.__cmd_inspect()`
# @used-by :meth:`Df.Harness.Upwork.ProjectConfigurator.ProjectConfigurator.__sync_context_config()`
# @used-by :mod:`agent_tools.intake`
def create_bytes(path: Path, data: bytes):
	dfh_create_bytes(path, data)
# @used-by :func:`Df.Harness.lib.text_core.dfh_find_bans()`
# @used-by :func:`Df.Harness.lib.text_workflow.dfh_write_candidate_output()`
# @used-by :meth:`Df.Harness.Project.Context.ContextGenerator.ContextGenerator.generate()`
# @used-by :meth:`Df.Harness.Text.DiagnosticsScanner.DiagnosticsScanner.__verify_projection_receipt()`
def data_dir_for(path: Path, *, exact_root: bool=False) -> Path:
	return dfh_data_dir_for(path, exact_root=exact_root)
# @used-by :func:`Df.Harness.lib.issue._decode_gh_stdout()`
# @used-by :meth:`Df.Harness.Experiment.NativeGeoExtractor.NativeGeoExtractor.extract_country()`
# @used-by :meth:`Df.Harness.Experiment.PreregistrationAuditor.PreregistrationAuditor.__is_plan_commit()`
def iter_embedded_json_objects(value, *, parse_root: bool=True, recursive: bool=True):
	return dfh_iter_embedded_json_objects(value, parse_root=parse_root, recursive=recursive)
# @used-by unused
def journal_data_dir_for(eff: Path) -> Path:
	return dfh_journal_data_dir_for(eff)
# @used-by :func:`Df.Harness.lib.browser.dfh_endpoint_lock()`
# @used-by :func:`Df.Harness.lib.research.dfh_observed_use()`
# @used-by :func:`Df.Harness.lib.text_sources.dfh_source_attempt()`
# @used-by :func:`Df.Harness.lib.text_workflow.dfh_write_candidate_output()`
# @used-by :func:`agent_tools.completion._completion_ops()`
# @used-by :meth:`Df.Apps.Magento.Deploy.ComposerBypassEvaluator.ComposerBypassEvaluator.record_deferred_lock_sync()`
# @used-by :meth:`Df.Harness.Analysis.Merger.Merger.__save_partial()`
# @used-by :meth:`Df.Harness.Analysis.OwnedPublisher.OwnedPublisher.publish()`
# @used-by :meth:`Df.Harness.Analysis.RedFlagSyncer.RedFlagSyncer.sync()`
# @used-by :meth:`Df.Harness.Analysis.Saver.Saver.__commit_locked()`
# @used-by :meth:`Df.Harness.Arch.ReviewIndexRepository.ReviewIndexRepository.locked_update()`
# @used-by :meth:`Df.Harness.Arch.WorktreeAuditPolicy.WorktreeAuditPolicy.record_allowed_worktree_edit()`
# @used-by :meth:`Df.Harness.Arch.WorktreePivotResetter.WorktreePivotResetter.__clear_worktree_tracker()`
# @used-by :meth:`Df.Harness.Deploy.DeployReceiptStore.DeployReceiptStore.__write_json()`
# @used-by :meth:`Df.Harness.Deploy.DualEnvironmentLease.DualEnvironmentLease.__try_acquire_locked()`
# @used-by :meth:`Df.Harness.Deploy.DualEnvironmentLease.DualEnvironmentLease.acquire()`
# @used-by :meth:`Df.Harness.Deploy.DualEnvironmentLease.DualEnvironmentLease.clear_quarantine()`
# @used-by :meth:`Df.Harness.Deploy.DualEnvironmentLease.DualEnvironmentLease.quarantine()`
# @used-by :meth:`Df.Harness.Deploy.DualEnvironmentLease.DualEnvironmentLease.release()`
# @used-by :meth:`Df.Harness.Deploy.PayloadWorkspace.PayloadWorkspace.save_rollback_blob()`
# @used-by :meth:`Df.Harness.Git.LandAttemptLedger.LandAttemptLedger.record()`
# @used-by :meth:`Df.Harness.Git.LandingLease.LandingLease.__try_once()`
# @used-by :meth:`Df.Harness.Git.LandingLease.LandingLease.__unqueue()`
# @used-by :meth:`Df.Harness.Git.LandingLease.LandingLease.release()`
# @used-by :meth:`Df.Harness.Git.LandingLease.LandingLease.renew()`
# @used-by :meth:`Df.Harness.Git.LandingQueue.LandingQueue.claim_batch()`
# @used-by :meth:`Df.Harness.Git.LandingQueue.LandingQueue.complete_ticket()`
# @used-by :meth:`Df.Harness.Git.LandingQueue.LandingQueue.enqueue()`
# @used-by :meth:`Df.Harness.Git.LandingQueue.LandingQueue.reconcile_running()`
# @used-by :meth:`Df.Harness.Git.MainCheckoutMutationSpecification.MainCheckoutMutationSpecification.__clear_lease_auth()`
# @used-by :meth:`Df.Harness.Git.MainCheckoutMutationSpecification.MainCheckoutMutationSpecification.__write_lease_auth()`
# @used-by :meth:`Df.Harness.Issue.EvidenceWorkspace.EvidenceWorkspace.__update_single_turn_locked()`
# @used-by :meth:`Df.Harness.Meta.MetricsSummarizer.MetricsSummarizer.__append_executor_receipt()`
# @used-by :meth:`Df.Harness.Project.CardSyncer.CardSyncer.sync()`
# @used-by :meth:`Df.Harness.Project.Context.ContextGenerator.ContextGenerator.generate()`
# @used-by :meth:`Df.Harness.Project.Intake.CaptureCommitter.CaptureCommitter.__run_commit()`
# @used-by :meth:`Df.Harness.Project.RegistrationAttemptStarter.RegistrationAttemptStarter.begin()`
# @used-by :meth:`Df.Harness.Project.RegistrationStore.RegistrationStore.save()`
# @used-by :meth:`Df.Harness.Project.Rename.ProjectRenamer.ProjectRenamer.__sync_antigravity_native_files()`
# @used-by :meth:`Df.Harness.Project.Rename.ProjectRenamer.ProjectRenamer.update_projects_index()`
# @used-by :meth:`Df.Harness.Project.WebsiteCardSyncer.WebsiteCardSyncer.__sync_bare_urls()`
# @used-by :meth:`Df.Harness.Research.Collector.Collector.__persist_fresh()`
# @used-by :meth:`Df.Harness.Research.Collector.Collector.collect()`
# @used-by :meth:`Df.Harness.Tdd.MechanicalExemption.MechanicalExemption.record_exemption()`
# @used-by :meth:`Df.Harness.Tdd.RatchetTurnScope.RatchetTurnScope.prune_wildcard_receipts()`
# @used-by :meth:`Df.Harness.TestRunner.WorkerSemaphore.WorkerSemaphore.__canary_mutex()`
# @used-by :meth:`Df.Harness.TestRunner.WorkerSemaphore.WorkerSemaphore.__release_browser_lease()`
# @used-by :meth:`Df.Harness.TestRunner.WorkerSemaphore.WorkerSemaphore.__renew_browser_lease()`
# @used-by :meth:`Df.Harness.TestRunner.WorkerSemaphore.WorkerSemaphore.__try_reserve_browser()`
# @used-by :meth:`Df.Harness.TestRunner.WorkerSemaphore.WorkerSemaphore.release()`
# @used-by :meth:`Df.Harness.TestRunner.WorkerSemaphore.WorkerSemaphore.renew()`
# @used-by :meth:`Df.Harness.TestRunner.WorkerSlotQueue.WorkerSlotQueue.__enqueue_waiter()`
# @used-by :meth:`Df.Harness.TestRunner.WorkerSlotQueue.WorkerSlotQueue.__remove_waiter_locked()`
# @used-by :meth:`Df.Harness.TestRunner.WorkerSlotQueue.WorkerSlotQueue.__try_claim_barrier()`
# @used-by :meth:`Df.Harness.TestRunner.WorkerSlotQueue.WorkerSlotQueue.__try_claim_full_suite()`
# @used-by :meth:`Df.Harness.TestRunner.WorkerSlotQueue.WorkerSlotQueue.__try_reserve_slots()`
# @used-by :meth:`Df.Harness.TestRunner.WorkerSlotQueue.WorkerSlotQueue.__wait_barrier_drain()`
# @used-by :meth:`Df.Harness.TestRunner.WorkerSlotQueue.WorkerSlotQueue.release_named()`
# @used-by :meth:`Df.Harness.TestRunner.WorkerSlotQueue.WorkerSlotQueue.renew_named()`
# @used-by :meth:`Df.Harness.Text.ClaimRegistryStore.ClaimRegistryStore.save()`
# @used-by :meth:`Df.Harness.Text.IntegrityVerifier.IntegrityVerifier.verify()`
# @used-by :meth:`Df.Harness.Text.ReviewRecorder.ReviewRecorder.record()`
# @used-by :meth:`Df.Harness.Text.Workspace.Workspace.apply()`
# @used-by :meth:`Df.Harness.Text.Workspace.Workspace.begin()`
# @used-by :meth:`Df.Harness.Upwork.ProjectDirResolver.ProjectDirResolver.resolve_or_create()`
# @used-by :meth:`Df.Harness.Upwork.ProjectInitializer.ProjectInitializer.initialize()`
# @used-by :meth:`Df.Harness.Workflow.StateUpdater.StateUpdater.update()`
def locked(path: Path, timeout: float=15, *, create=True):
	return dfh_locked(path, timeout=timeout, create=create)
# @used-by :meth:`Df.Harness.Review.PackageEnvelopeReader.PackageEnvelopeReader.read_envelope()`
# @used-by :meth:`Df.Harness.Review.PackageReader.PackageReader.read_package()`
# @used-by :meth:`Df.Harness.Text.IntegrityVerifier.IntegrityVerifier.__collect_applied()`
# @used-by :meth:`Df.Harness.Text.IntegrityVerifier.IntegrityVerifier.reconciled_integrity()`
# @used-by :meth:`Df.Harness.Text.IntegrityVerifier.IntegrityVerifier.verify_applied_successor()`
# @used-by :meth:`Df.Harness.Text.SourceEvaluator.SourceEvaluator.__verify_dom_identity()`
# @used-by :meth:`Df.Harness.Text.SourceIntegrityChecker.SourceIntegrityChecker.check()`
# @used-by :meth:`Df.Harness.Text.SourceReceiptReader.SourceReceiptReader.read()`
# @used-by :meth:`Df.Harness.Text.Workspace.Workspace.__gate_target()`
# @used-by :meth:`Df.Harness.Text.Workspace.Workspace.read_check()`
# @used-by :meth:`Df.Harness.Text.WorkspaceCheckRunner.WorkspaceCheckRunner.__check_replay()`
def read_addressed_json(path: Path, *, suffix: str='', stem_match: bool=False, error_msg: str='Invalid immutable artifact') -> tuple[bytes, dict]:
	return dfh_read_addressed_json(path, suffix=suffix, stem_match=stem_match, error_msg=error_msg)
# @used-by :func:`Df.Harness.lib.research.dfh_observed_use()`
# @used-by :func:`Df.Harness.lib.text_sources._write_attempt_if_newer()`
# @used-by :func:`Df.Harness.lib.text_workflow.dfh_write_candidate_output()`
# @used-by :func:`agent_tools.analysis.publish_owned()`
# @used-by :func:`agent_tools.cleanup._finish_pending()`
# @used-by :func:`agent_tools.cleanup.remove_antigravity()`
# @used-by :func:`agent_tools.cleanup.restore_antigravity()`
# @used-by :func:`agent_tools.native_profiles._facade_ops()`
# @used-by :meth:`Df.Apps.Magento.Deploy.ComposerBypassEvaluator.ComposerBypassEvaluator.record_deferred_lock_sync()`
# @used-by :meth:`Df.Harness.Analysis.Merger.Merger.__save_partial()`
# @used-by :meth:`Df.Harness.Analysis.OwnedPublisher.OwnedPublisher.__init__()`
# @used-by :meth:`Df.Harness.Analysis.RedFlagSyncer.RedFlagSyncer.__write_card()`
# @used-by :meth:`Df.Harness.Analysis.Saver.Saver.__commit_locked()`
# @used-by :meth:`Df.Harness.Arch.ReviewIndexRepository.ReviewIndexRepository.locked_update()`
# @used-by :meth:`Df.Harness.Arch.WorktreeAuditPolicy.WorktreeAuditPolicy.record_allowed_worktree_edit()`
# @used-by :meth:`Df.Harness.Arch.WorktreePivotResetter.WorktreePivotResetter.__clear_worktree_tracker()`
# @used-by :meth:`Df.Harness.Deploy.DeployReceiptStore.DeployReceiptStore.__write_json()`
# @used-by :meth:`Df.Harness.Deploy.DualEnvironmentLease.DualEnvironmentLease.quarantine()`
# @used-by :meth:`Df.Harness.Deploy.PayloadWorkspace.PayloadWorkspace.build_rollback_payload()`
# @used-by :meth:`Df.Harness.Deploy.PayloadWorkspace.PayloadWorkspace.save_rollback_blob()`
# @used-by :meth:`Df.Harness.Deploy.PayloadWorkspace.PayloadWorkspace.stage_files()`
# @used-by :meth:`Df.Harness.Git.GitHubReleaseService.GitHubReleaseService.__persist_evidence()`
# @used-by :meth:`Df.Harness.Git.GlobalIgnoreSyncer.GlobalIgnoreSyncer.__write_verified()`
# @used-by :meth:`Df.Harness.Git.LandAttemptLedger.LandAttemptLedger.record()`
# @used-by :meth:`Df.Harness.Git.LandingLease.LandingLease.__save()`
# @used-by :meth:`Df.Harness.Git.LandingQueue.LandingQueue.__write_ticket_unlocked()`
# @used-by :meth:`Df.Harness.Git.MainCheckoutMutationSpecification.MainCheckoutMutationSpecification.__write_lease_auth()`
# @used-by :meth:`Df.Harness.Git.WorktreeExcludeManager.WorktreeExcludeManager.__append_pattern()`
# @used-by :meth:`Df.Harness.Issue.EvidenceWorkspace.EvidenceWorkspace.__update_single_turn_locked()`
# @used-by :meth:`Df.Harness.Issue.EvidenceWorkspace.EvidenceWorkspace.__write_evidence_files()`
# @used-by :meth:`Df.Harness.Issue.EvidenceWorkspace.EvidenceWorkspace.persist_repo_transfer_evidence()`
# @used-by :meth:`Df.Harness.Meta.MetricsSummarizer.MetricsSummarizer.__append_executor_receipt()`
# @used-by :meth:`Df.Harness.Project.AttachmentKbSyncer.AttachmentKbSyncer.sync()`
# @used-by :meth:`Df.Harness.Project.CardSyncer.CardSyncer.__write_files()`
# @used-by :meth:`Df.Harness.Project.Context.ContextGenerator.ContextGenerator.__build()`
# @used-by :meth:`Df.Harness.Project.ExtraSourceBuilder.ExtraSourceBuilder.__resolve_loom_body()`
# @used-by :meth:`Df.Harness.Project.ExtraSourceBuilder.ExtraSourceBuilder.load_media_descriptions()`
# @used-by :meth:`Df.Harness.Project.Intake.CaptureCommitter.CaptureCommitter.__unlink_and_mark_drained()`
# @used-by :meth:`Df.Harness.Project.RegistrationAttemptStarter.RegistrationAttemptStarter.begin()`
# @used-by :meth:`Df.Harness.Project.RegistrationStore.RegistrationStore.save()`
# @used-by :meth:`Df.Harness.Project.Rename.ProjectRenamer.ProjectRenamer.__rollback()`
# @used-by :meth:`Df.Harness.Project.Rename.ProjectRenamer.ProjectRenamer.__sync_antigravity_native_files()`
# @used-by :meth:`Df.Harness.Project.Rename.ProjectRenamer.ProjectRenamer.update_projects_index()`
# @used-by :meth:`Df.Harness.Project.Rename.StateRewriter.StateRewriter.__rewrite_json_file()`
# @used-by :meth:`Df.Harness.Project.Rename.StateRewriter.StateRewriter.__update_folder_rule()`
# @used-by :meth:`Df.Harness.Project.Rename.StateRewriter.StateRewriter.__update_project_json()`
# @used-by :meth:`Df.Harness.Project.Rename.StateRewriter.StateRewriter.rewrite()`
# @used-by :meth:`Df.Harness.Project.Rename.StateRewriter.StateRewriter.rewrite_launcher_handoffs()`
# @used-by :meth:`Df.Harness.Project.WebsiteCardSyncer.WebsiteCardSyncer.__write_render_files()`
# @used-by :meth:`Df.Harness.Research.Collector.Collector.__persist_fresh()`
# @used-by :meth:`Df.Harness.Research.Extractor.Extractor.__write_cached()`
# @used-by :meth:`Df.Harness.Review.MerkleCacheUpdater.MerkleCacheUpdater.update()`
# @used-by :meth:`Df.Harness.Tdd.MechanicalExemption.MechanicalExemption.record_exemption()`
# @used-by :meth:`Df.Harness.Tdd.RatchetTurnScope.RatchetTurnScope.prune_wildcard_receipts()`
# @used-by :meth:`Df.Harness.TestRunner.WorkerSemaphore.WorkerSemaphore.__renew_browser_lease()`
# @used-by :meth:`Df.Harness.TestRunner.WorkerSemaphore.WorkerSemaphore.__try_reserve_browser()`
# @used-by :meth:`Df.Harness.TestRunner.WorkerSemaphore.WorkerSemaphore.renew()`
# @used-by :meth:`Df.Harness.TestRunner.WorkerSlotQueue.WorkerSlotQueue.__enqueue_waiter()`
# @used-by :meth:`Df.Harness.TestRunner.WorkerSlotQueue.WorkerSlotQueue.__renew_owned_unlocked()`
# @used-by :meth:`Df.Harness.TestRunner.WorkerSlotQueue.WorkerSlotQueue.__try_claim_barrier()`
# @used-by :meth:`Df.Harness.TestRunner.WorkerSlotQueue.WorkerSlotQueue.__try_claim_full_suite()`
# @used-by :meth:`Df.Harness.TestRunner.WorkerSlotQueue.WorkerSlotQueue.__try_reserve_slots()`
# @used-by :meth:`Df.Harness.Text.ClaimRegistryStore.ClaimRegistryStore.__persist()`
# @used-by :meth:`Df.Harness.Text.ReviewRecorder.ReviewRecorder.record()`
# @used-by :meth:`Df.Harness.Text.Workspace.Workspace.__write_applied_target()`
# @used-by :meth:`Df.Harness.Text.Workspace.Workspace.save_index()`
# @used-by :meth:`Df.Harness.Upwork.ProjectConfigurator.ProjectConfigurator.__sync_context_config()`
# @used-by :meth:`Df.Harness.Upwork.ProjectDirResolver.ProjectDirResolver.__resolve_or_make_new()`
# @used-by :meth:`Df.Harness.Upwork.ProjectInitializer.ProjectInitializer.__init_locked_state()`
# @used-by :meth:`Df.Harness.Upwork.ProjectInitializer.ProjectInitializer.__load_and_prepare_fs()`
# @used-by :meth:`Df.Harness.Upwork.ProjectInitializer.ProjectInitializer.__prepare_v3_contours()`
# @used-by :meth:`Df.Harness.Workflow.StateUpdater.StateUpdater.update()`
# @used-by tests/21–40/27.py::T27::t1
def replace_bytes(path: Path, data: bytes):
	dfh_replace_bytes(path, data)
# @used-by :func:`Df.Harness.lib.browser.dfh_save_cdp_identity()`
# @used-by :func:`Df.Harness.lib.text_workflow.dfh_immutable_text()`
# @used-by :meth:`Df.Harness.Analysis.OwnedPublisher.OwnedPublisher.__commit_locked()`
# @used-by :meth:`Df.Harness.Analysis.OwnedPublisher.OwnedPublisher.__write_new()`
# @used-by :meth:`Df.Harness.Analysis.Saver.Saver.__commit_locked()`
# @used-by :meth:`Df.Harness.Arch.ModuleBlobStore.ModuleBlobStore.store_blob()`
# @used-by :meth:`Df.Harness.Arch.ReviewLedgerWriter.ReviewLedgerWriter.register_package_index()`
# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.record_review()`
# @used-by :meth:`Df.Harness.Arch.StrategicPivotPackager.StrategicPivotPackager.__freeze_pivot_payload()`
# @used-by :meth:`Df.Harness.Arch.StrategicPivotStore.StrategicPivotStore.__persist_report_bytes()`
# @used-by :meth:`Df.Harness.Arch.WorktreePivotResetter.WorktreePivotResetter.__archive_and_reset()`
# @used-by :meth:`Df.Harness.Meta.MetricsSummarizer.MetricsSummarizer.__save_executor_metadata()`
# @used-by :meth:`Df.Harness.Review.DispositionRecorder.DispositionRecorder.record()`
# @used-by :meth:`Df.Harness.Review.PackagePreparer.PackagePreparer.__persist_package()`
# @used-by :meth:`Df.Harness.Review.PackagePreparer.PackagePreparer.__write_candidate()`
# @used-by :meth:`Df.Harness.Review.PackagePreparer.PackagePreparer.__write_reviewer_prompt()`
# @used-by :meth:`Df.Harness.Review.VerdictPreparer.VerdictPreparer.__write_artifacts()`
# @used-by :meth:`Df.Harness.Text.ReviewPreparer.ReviewPreparer.prepare()`
# @used-by :meth:`Df.Harness.Text.SourceProber.SourceProber.probe()`
# @used-by :meth:`Df.Harness.Text.SourceReceiptStore.SourceReceiptStore.save()`
def write_immutable_bytes(path: Path, payload: bytes, *, diff_error: str='Immutable artifact differs') -> Path:
	return dfh_write_immutable_bytes(path, payload, diff_error=diff_error)
