# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Enforce 300-SLOC test module budget and decompose top slow test monoliths": https://github.com/dmitry-ai/harness/issues/868
from __future__ import annotations
from contextlib import closing
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import override
from unittest.mock import patch
import json
import os
import shutil
import sqlite3
import time
import unittest
import uuid
import test_text_integration as text_fixtures
import test_turn_completion as native_fixtures
from agent_tools import completion, path_registry, runtime, text_claims, text_review, text_sources, text_workflow
from agent_tools.env_isolation_contracts import isolated_host_env
# @used-by :meth:`test_historical_admission.HistoricalAdmissionTests.test_proof_evidence_review_document_and_journal_changes_remain_conflicts()`
def restore_tree_in_place(snapshot_dir: Path, work_dir: Path) -> None:
	for attempt in range(10):
		try:
			if work_dir.exists():
				shutil.rmtree(work_dir)
			break
		except PermissionError:
			if 9 == attempt:
				raise
			time.sleep(0.025)
	shutil.copytree(snapshot_dir, work_dir)
	path_registry.clear_registry_cache()
# @used-by :meth:`test_historical_admission_legacy.HistoricalAdmissionLegacyTests.test_real_pre_change_legacy_conflict_remains_conflict_permanently()`
# @used-by :meth:`test_historical_admission_legacy.HistoricalAdmissionLegacyTests.test_real_pre_change_legacy_record_reports_legacy_proof_gap_and_remains_stable()`
def build_legacy_state(case, platform: str, state: dict, recorded: dict, *, status: str, delivery: dict) -> dict:
	prep = deepcopy(state.get('prepared'))
	if prep:
		prep.pop('admission', None)
		prep.pop('group_sha256', None)
	return {'schema_version': 1, 'key': state['key'], 'project_root': str(case.project), 'platform': platform, 'native_backend': str(case.kwargs['backend']), 'conversation_id': case.cid, 'native_turn_id': state['native_turn_id'], 'native_start_step': state['native_start_step'], 'requests': state['requests'], 'role': 'primary', 'journal_required': True, 'journal': state['journal'], 'status': status, 'prepared': prep, 'delivery': delivery, 'journal_record': {'journal_steps': recorded['journal_steps'], 'response_sha256': recorded['response_sha256'], 'response_file': recorded['response_file'], 'recorded_at': recorded.get('recorded_at', '2026-10-24T05:54:00+00:00'), 'group_file': recorded['group_file'], 'reused_complete_journal_group': True}, 'exec5_check': state.get('exec5_check', {'verified': True}), 'recovered_after_delivery': False}
class Later(datetime):
	# @used-by :func:`Df.Core.lib.date.df_date()`
	# @used-by :func:`Df.Core.lib.date.df_date_from_timestamp_14()`
	# @used-by :func:`Df.Core.lib.date.df_now()`
	# @used-by :func:`Df.Core.lib.time.df_utc_iso()`
	# @used-by :func:`Df.Harness.lib.cleanup_audit_ops.dfh_istanbul_stamp()`
	# @used-by :func:`Df.Harness.lib.cleanup_audit_ops.dfh_record_cleanup_answer_log()`
	# @used-by :func:`Df.Harness.lib.completion_core.dfh_now()`
	# @used-by :func:`Df.Harness.lib.research.dfh_observed_use()`
	# @used-by :func:`Df.Harness.lib.runtime_context.dfh_request_day()`
	# @used-by :func:`Df.Harness.lib.text_sources._write_attempt_if_newer()`
	# @used-by :func:`test_worktree_isolation_gate._write_turn()`
	# @used-by :meth:`Df.Harness.Arch.AdrPrecedentStore.AdrPrecedentStore.record_precedent()`
	# @used-by :meth:`Df.Harness.Arch.ConvergenceLedger.ConvergenceLedger.__warm_ttl_expired()`
	# @used-by :meth:`Df.Harness.Arch.ConvergenceLedger.ConvergenceLedger.record_verdict()`
	# @used-by :meth:`Df.Harness.Arch.DispatchAborter.DispatchAborter.__commit_abort()`
	# @used-by :meth:`Df.Harness.Arch.NotPlannedArchiver.NotPlannedArchiver.__commit_archive()`
	# @used-by :meth:`Df.Harness.Arch.ReviewPackageState.ReviewPackageState.__utc_now()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.record_review()`
	# @used-by :meth:`Df.Harness.Arch.ScopedBoundaryRulingSpecification.ScopedBoundaryRulingSpecification.__normalize_ruling()`
	# @used-by :meth:`Df.Harness.Arch.StrategicPivotPackager.StrategicPivotPackager.__register_pivot_package()`
	# @used-by :meth:`Df.Harness.Arch.StrategicPivotStore.StrategicPivotStore.record_pivot()`
	# @used-by :meth:`Df.Harness.Cleanup.Scanner.Scanner.__init__()`
	# @used-by :meth:`Df.Harness.Completion.BudgetEvaluator.BudgetEvaluator.__active_window_5h_steps()`
	# @used-by :meth:`Df.Harness.Completion.TurnTelemetryRepository.TurnTelemetryRepository.__merge_into_target()`
	# @used-by :meth:`Df.Harness.Experiment.PlanPreparer.PlanPreparer.prepare_plan()`
	# @used-by :meth:`Df.Harness.Experiment.RunRecorder.RunRecorder.__init_run()`
	# @used-by :meth:`Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.write()`
	# @used-by :meth:`Df.Harness.Gate.StallCircuitState.StallCircuitState.__apply_denial()`
	# @used-by :meth:`Df.Harness.Gate.StallCircuitState.StallCircuitState.__write_state()`
	# @used-by :meth:`Df.Harness.Gate.TurnBudgetCounter.TurnBudgetCounter.__update_sidecar()`
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.land()`
	# @used-by :meth:`Df.Harness.Git.LandAttemptLedger.LandAttemptLedger.__build_entry()`
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.land()`
	# @used-by :meth:`Df.Harness.Journal.LivenessProbe.LivenessProbe.__mark_one_turn_abandoned()`
	# @used-by :meth:`Df.Harness.Magento.DeployStateStore.DeployStateStore.record_hold()`
	# @used-by :meth:`Df.Harness.Magento.DeployStateStore.DeployStateStore.save_local_verify_receipt()`
	# @used-by :meth:`Df.Harness.Magento.DeployStateStore.DeployStateStore.save_remote_deploy_receipt()`
	# @used-by :meth:`Df.Harness.Meta.Builders.Builders.build_journal()`
	# @used-by :meth:`Df.Harness.Meta.TimestampFormatter.TimestampFormatter.format_local()`
	# @used-by :meth:`Df.Harness.Perf.TelemetryDigestWriter.TelemetryDigestWriter.normalize_quota_snapshot()`
	# @used-by :meth:`Df.Harness.Project.Context.ContextAssembler.ContextAssembler.assemble()`
	# @used-by :meth:`Df.Harness.Project.KbPopulator.KbPopulator.__write_kb_pages()`
	# @used-by :meth:`Df.Harness.Project.RegistrationAttemptStarter.RegistrationAttemptStarter.__build_entry()`
	# @used-by :meth:`Df.Harness.Project.RegistrationStore.RegistrationStore.__build_entry()`
	# @used-by :meth:`Df.Harness.Project.Rename.StateRewriter.StateRewriter.__update_project_json()`
	# @used-by :meth:`Df.Harness.Receipt.ExecutionReceiptRepository.ExecutionReceiptRepository.record()`
	# @used-by :meth:`Df.Harness.Research.Collector.Collector.__persist_fresh()`
	# @used-by :meth:`Df.Harness.Research.DomCapturer.DomCapturer.capture()`
	# @used-by :meth:`Df.Harness.Runtime.SnapshotPromoter.SnapshotPromoter.__activate_release()`
	# @used-by :meth:`Df.Harness.Runtime.SnapshotPromoter.SnapshotPromoter.__stage_and_check()`
	# @used-by :meth:`Df.Harness.Tdd.MechanicalExemption.MechanicalExemption.record_exemption()`
	# @used-by :meth:`Df.Harness.Tdd.ModuleSubgraphCache.ModuleSubgraphCache.record_passed()`
	# @used-by :meth:`Df.Harness.Tdd.TestImpactIndex.TestImpactIndex.increment_selective_commits()`
	# @used-by :meth:`Df.Harness.Tdd.TestImpactIndex.TestImpactIndex.merge_incremental_shards()`
	# @used-by :meth:`Df.Harness.Tdd.TestImpactIndex.TestImpactIndex.merge_shards()`
	# @used-by :meth:`Df.Harness.TestRunner.WatchdogRunner.WatchdogRunner.run()`
	# @used-by :meth:`Df.Harness.Text.Browser.CdpDomCollector.CdpDomCollector.__collect_direct_port()`
	# @used-by :meth:`Df.Harness.Text.Browser.GuardedCdp.GuardedCdp.__capture_record()`
	# @used-by :meth:`Df.Harness.Text.Browser.HeadlessDomCollector.HeadlessDomCollector.collect()`
	# @used-by :meth:`Df.Harness.Text.SourceEvaluator.SourceEvaluator.__check_freshness()`
	# @used-by :meth:`Df.Harness.Upwork.JobExtractor.JobExtractor.__build_result()`
	# @used-by :meth:`Df.Harness.Upwork.ProjectInitializer.ProjectInitializer.__load_and_prepare_fs()`
	# @used-by :meth:`Df.Harness.Workflow.HashCollector.HashCollector.utc_now()`
	# @used-by :meth:`test_active_worktrees_diagnostics.ActiveWorktreesDiagnosticsTests.test_03_turn_begin_message_and_worktree_isolation_gate_surface_active_worktrees()`
	# @used-by :meth:`test_cleanup.CleanupTests.test_legacy_conflicting_job_or_unowned_manifests_never_authorize_deletion()`
	# @used-by :meth:`test_cleanup.CleanupTests.test_legacy_historical_ids_are_compared_in_full_instead_of_their_numeric_prefix()`
	# @used-by :meth:`test_cleanup.CleanupTests.test_legacy_init_without_marker_is_discovered_and_old_file_uri_matches_native_registration()`
	# @used-by :meth:`test_cleanup.CleanupTests.test_legacy_native_id_conversation_preserves_project_with_unrelated_cwd()`
	# @used-by :meth:`test_experiments.ExperimentTests.native_fixture()`
	# @used-by :meth:`test_source_admission.SourceAdmissionTests.test_m4_collect_browser_public_and_authenticated_cdp_identity_provenance()`
	# @used-by :meth:`test_source_admission.SourceAdmissionTests.test_m5_intake_job_snapshot_source_check_provenance_and_attempt_isolation()`
	# @used-by :meth:`test_source_admission.SourceAdmissionTests.test_old_current_sources_expire_but_explicit_historical_editions_are_distinct()`
	# @used-by :meth:`test_source_admission.SourceAdmissionTests.test_valid_dom_capture_identity_can_resolve_the_http_channel_failure()`
	@classmethod
	def now(cls, tz=None):
		return datetime.now(timezone.utc) + timedelta(days=2)
class HistoricalAdmissionBase(unittest.TestCase):
	# @used-by :meth:`unittest.TestCase.setUp()`
	# @used-by :mod:`unittest`
	# @see :meth:`unittest.TestCase.setUp()`
	@override
	def setUp(self):
		cached_settings = runtime.settings()
		self.enterContext(patch.dict(os.environ, {**isolated_host_env(), 'HARNESS_TEST_NO_FSYNC': '1'}, clear=False))
		self.enterContext(patch.object(runtime, 'settings', return_value=cached_settings))
		self.enterContext(patch('agent_tools.metrics.verify_native_proof', side_effect=lambda root, native, package=None: native))
	# @used-by :meth:`test_historical_admission.HistoricalAdmissionTests.test_aged_real_source_and_nested_semantic_approval_preserve_both_platforms()`
	# @used-by :meth:`test_historical_admission.HistoricalAdmissionTests.test_unrelated_registry_revision_and_target_do_not_invalidate_selected_history()`
	# @used-by :meth:`test_historical_admission_legacy.HistoricalAdmissionLegacyTests.test_explicit_reconciled_baseline_preserves_history_without_granting_publication()`
	# @used-by :meth:`test_historical_admission_legacy.HistoricalAdmissionLegacyTests.test_historical_successor_lineage_preserves_history_when_later_reviewer_trace_is_unverified()`
	# @used-by :meth:`test_historical_admission_revisions.HistoricalAdmissionRevisionsTests.test_later_conflicting_probe_rejects_new_publication_but_preserves_history()`
	# @used-by :meth:`test_historical_admission_revisions.HistoricalAdmissionRevisionsTests.test_later_legitimate_applied_revision_does_not_invalidate_old_answer()`
	# @used-by :meth:`test_historical_admission_revisions.HistoricalAdmissionRevisionsTests.test_unrelated_review_entry_does_not_reapprove_or_invalidate_history()`
	def assert_stable(self, case):
		before = case.project_snapshot()
		with patch('agent_tools.text_sources.datetime', Later):
			for _ in range(2):
				result = completion.sync(case.project, **case.kwargs)
				self.assertTrue(result['valid'], result)
				self.assertEqual(result['turns'][0]['status'], 'delivered')
				self.assertTrue(result['turns'][0]['delivery_verified'])
		self.assertEqual(case.project_snapshot(), before)
	# @used-by :meth:`HistoricalAdmissionBase.fixture()`
	# @used-by :meth:`test_historical_admission_legacy.HistoricalAdmissionLegacyTests.test_explicit_reconciled_baseline_preserves_history_without_granting_publication()`
	# @used-by :meth:`test_historical_admission_legacy.HistoricalAdmissionLegacyTests.test_historical_successor_lineage_preserves_history_when_later_reviewer_trace_is_unverified()`
	# @used-by :meth:`test_historical_admission_revisions.HistoricalAdmissionRevisionsTests.test_later_legitimate_applied_revision_does_not_invalidate_old_answer()`
	# @used-by :meth:`test_historical_admission_revisions.HistoricalAdmissionRevisionsTests.test_replaying_an_older_applied_target_is_not_a_later_legitimate_revision()`
	def check_and_review(self, text):
		registry = json.loads((text.project / 'ꘖ/KB/TextClaims.json').read_text(encoding='utf-8'))
		ref = deepcopy(registry['facts'][0]['evidence'][0])
		ref['documentation'] = False
		source = text_sources.save_source_check(text.project, text.candidate, {'url': ref['source'], 'currency': 'current', 'currency_basis': 'Current synthetic capture for the publication/history integration test.', 'evidence': ref})
		self.assertTrue(source['valid'], source)
		manifest = text.manifest(text.candidate)
		manifest['source_checks'] = [source['source_check']]
		text.checked = text_workflow.check(text.project, text.op['id'], text.candidate, manifest)
		self.assertTrue(text.checked['valid'], text.checked['issues'])
		self.assertEqual(text.checked['coverage'], 'semantic')
		package = text.package()
		report = text.report(package)
		report['source_reviews'] = [{'url': ref['source'], 'receipt': source['source_check'], 'assessment': 'The saved literal page supports this one captured-page assertion.', 'outcome': 'supported'}]
		reviewer = str(uuid.uuid4())
		final = json.dumps(report, ensure_ascii=False)
		native = {'surface': 'codex-ui', 'status': 'completed', 'parent_id': text.parent, 'reviewer_id': reviewer, 'final_response': final, 'final_response_sha256': text_claims.digest(final.encode())}
		proof = text.project_file('ꘖ/KB/Evidence/Reviews/' + reviewer + '-fixture.json', json.dumps(native))
		text.review = text_review.record(text.project, final.encode(), parent_id=text.parent, reviewer_id=reviewer, native_evidence=proof.relative_to(text.project).as_posix())
		text.source = source
	# @used-by :meth:`test_historical_admission.HistoricalAdmissionTests.test_aged_real_source_and_nested_semantic_approval_preserve_both_platforms()`
	# @used-by :meth:`test_historical_admission.HistoricalAdmissionTests.test_legacy_record_has_visible_proof_gap_and_unchanged_history()`
	# @used-by :meth:`test_historical_admission.HistoricalAdmissionTests.test_proof_evidence_review_document_and_journal_changes_remain_conflicts()`
	# @used-by :meth:`test_historical_admission.HistoricalAdmissionTests.test_unrelated_registry_revision_and_target_do_not_invalidate_selected_history()`
	# @used-by :meth:`test_historical_admission_legacy.HistoricalAdmissionLegacyTests.test_explicit_reconciled_baseline_preserves_history_without_granting_publication()`
	# @used-by :meth:`test_historical_admission_legacy.HistoricalAdmissionLegacyTests.test_historical_successor_lineage_preserves_history_when_later_reviewer_trace_is_unverified()`
	# @used-by :meth:`test_historical_admission_legacy.HistoricalAdmissionLegacyTests.test_real_pre_change_legacy_conflict_remains_conflict_permanently()`
	# @used-by :meth:`test_historical_admission_legacy.HistoricalAdmissionLegacyTests.test_real_pre_change_legacy_record_reports_legacy_proof_gap_and_remains_stable()`
	# @used-by :meth:`test_historical_admission_legacy.HistoricalAdmissionLegacyTests.test_reconciliation_receipt_tampering_or_deletion_remains_conflict()`
	# @used-by :meth:`test_historical_admission_legacy.HistoricalAdmissionLegacyTests.test_unreconciled_target_edit_temporary_conflict_preserves_original_delivery_provenance()`
	# @used-by :meth:`test_historical_admission_revisions.HistoricalAdmissionRevisionsTests.test_later_conflicting_probe_rejects_new_publication_but_preserves_history()`
	# @used-by :meth:`test_historical_admission_revisions.HistoricalAdmissionRevisionsTests.test_later_legitimate_applied_revision_does_not_invalidate_old_answer()`
	# @used-by :meth:`test_historical_admission_revisions.HistoricalAdmissionRevisionsTests.test_replaying_an_older_applied_target_is_not_a_later_legitimate_revision()`
	# @used-by :meth:`test_historical_admission_revisions.HistoricalAdmissionRevisionsTests.test_selected_review_entry_mutation_or_deletion_remains_conflict()`
	# @used-by :meth:`test_historical_admission_revisions.HistoricalAdmissionRevisionsTests.test_unrelated_review_entry_does_not_reapprove_or_invalidate_history()`
	def deliver(self, case):
		prepared = completion.prepare(case.project, case.response, **case.kwargs)
		self.assertTrue(prepared['ready'])
		case.finish(case.response)
		first = completion.sync(case.project, **case.kwargs)
		self.assertTrue(first['valid'], first)
		self.assertEqual(first['turns'][0]['status'], 'delivered')
		self.assertTrue(first['turns'][0]['preparation_verified'])
		return first
	# @used-by :meth:`test_historical_admission.HistoricalAdmissionTests.test_aged_real_source_and_nested_semantic_approval_preserve_both_platforms()`
	# @used-by :meth:`test_historical_admission.HistoricalAdmissionTests.test_legacy_record_has_visible_proof_gap_and_unchanged_history()`
	# @used-by :meth:`test_historical_admission.HistoricalAdmissionTests.test_new_admission_still_rejects_aged_sources_and_cannot_recover_failed_gate()`
	# @used-by :meth:`test_historical_admission.HistoricalAdmissionTests.test_proof_evidence_review_document_and_journal_changes_remain_conflicts()`
	# @used-by :meth:`test_historical_admission.HistoricalAdmissionTests.test_unrelated_registry_revision_and_target_do_not_invalidate_selected_history()`
	# @used-by :meth:`test_historical_admission_legacy.HistoricalAdmissionLegacyTests.test_explicit_reconciled_baseline_preserves_history_without_granting_publication()`
	# @used-by :meth:`test_historical_admission_legacy.HistoricalAdmissionLegacyTests.test_historical_successor_lineage_preserves_history_when_later_reviewer_trace_is_unverified()`
	# @used-by :meth:`test_historical_admission_legacy.HistoricalAdmissionLegacyTests.test_real_pre_change_legacy_conflict_remains_conflict_permanently()`
	# @used-by :meth:`test_historical_admission_legacy.HistoricalAdmissionLegacyTests.test_real_pre_change_legacy_record_reports_legacy_proof_gap_and_remains_stable()`
	# @used-by :meth:`test_historical_admission_legacy.HistoricalAdmissionLegacyTests.test_reconciliation_receipt_tampering_or_deletion_remains_conflict()`
	# @used-by :meth:`test_historical_admission_legacy.HistoricalAdmissionLegacyTests.test_unreconciled_target_edit_temporary_conflict_preserves_original_delivery_provenance()`
	# @used-by :meth:`test_historical_admission_revisions.HistoricalAdmissionRevisionsTests.test_failed_semantic_admission_is_not_granted_by_a_later_valid_apply()`
	# @used-by :meth:`test_historical_admission_revisions.HistoricalAdmissionRevisionsTests.test_later_conflicting_probe_rejects_new_publication_but_preserves_history()`
	# @used-by :meth:`test_historical_admission_revisions.HistoricalAdmissionRevisionsTests.test_later_legitimate_applied_revision_does_not_invalidate_old_answer()`
	# @used-by :meth:`test_historical_admission_revisions.HistoricalAdmissionRevisionsTests.test_replaying_an_older_applied_target_is_not_a_later_legitimate_revision()`
	# @used-by :meth:`test_historical_admission_revisions.HistoricalAdmissionRevisionsTests.test_selected_review_entry_mutation_or_deletion_remains_conflict()`
	# @used-by :meth:`test_historical_admission_revisions.HistoricalAdmissionRevisionsTests.test_unrelated_review_entry_does_not_reapprove_or_invalidate_history()`
	def fixture(self, platform='codex', *, applied=True):
		text = text_fixtures.TextReviewTests()
		text.setUp()
		self.addCleanup(text.doCleanups)
		text.candidate = '1. The captured page contains Alternative: https://example.org/source.\n'
		self.check_and_review(text)
		if applied:
			self.assertEqual(text_workflow.apply(text.project, text.checked['check'])['status'], 'applied')
		case = native_fixtures.CompletionCase() if 'codex' == platform else native_fixtures.AntigravityCompletionTests()
		case.setUp()
		self.addCleanup(case.doCleanups)
		case.project = text.project
		request = text.op['requests'][0]
		if 'codex' == platform:
			case.rows = [case.meta(), *case.turn_rows(case.turn, request)]
			case.write()
			backend = case.home
		else:
			case.rows = [{'step_index': 0, 'type': 'USER_INPUT', 'content': request}]
			case.write()
			with closing(sqlite3.connect(case.backend / 'conversation_summaries.db')) as connection:
				connection.execute('UPDATE conversation_summaries SET workspace_uris=?', (json.dumps([case.project.as_uri()]),))
				connection.commit()
			with closing(sqlite3.connect(case.backend / 'conversations' / (case.cid + '.db'))) as connection:
				connection.execute('UPDATE steps SET step_payload=? WHERE idx=0', (native_fixtures.wire(19, native_fixtures.wire(2, request.encode())),))
				connection.commit()
			backend = case.backend
		case.kwargs = {'conversation': case.cid, 'platform': platform, 'backend': backend}
		case.text = text
		case.response = 'Updated the proposal.\n'
		return case
	# @used-by :meth:`test_historical_admission_legacy.HistoricalAdmissionLegacyTests.test_explicit_reconciled_baseline_preserves_history_without_granting_publication()`
	# @used-by :meth:`test_historical_admission_legacy.HistoricalAdmissionLegacyTests.test_reconciliation_receipt_tampering_or_deletion_remains_conflict()`
	def reconcile_manual_baseline(self, case):
		text = case.text
		manual = b'1. The captured page contains the concern: https://example.org/source.\n'
		text.target.write_bytes(manual)
		text.op = text_workflow.begin(text.project, {'kind': 'proposal', 'mode': 'edit', 'changes': 'prose', 'target': text.op['target'], 'goal': 'Reconcile the manual baseline, then review a new revision.', 'requests': ['Reconcile this exact edited baseline.'], 'reconcile_sha256': text_claims.digest(manual)})
		return json.loads((case.project / 'ꘖ/data/texts/index.json').read_text(encoding='utf-8'))['targets'][text.op['target']]
	# @used-by :meth:`Df.Harness.Issue.Service.Service.__execute_edit()`
	# @used-by :meth:`Df.Harness.Issue.Service.Service.__parse_edit_inputs()`
	# @used-by :meth:`Df.Harness.Issue.Service.Service.cmd_edit()`
	# @used-by :meth:`test_historical_admission.HistoricalAdmissionTests.test_legacy_record_has_visible_proof_gap_and_unchanged_history()`
	# @used-by :meth:`test_historical_admission.HistoricalAdmissionTests.test_proof_evidence_review_document_and_journal_changes_remain_conflicts()`
	# @used-by :meth:`test_historical_admission_legacy.HistoricalAdmissionLegacyTests.test_real_pre_change_legacy_conflict_remains_conflict_permanently()`
	# @used-by :meth:`test_historical_admission_legacy.HistoricalAdmissionLegacyTests.test_real_pre_change_legacy_record_reports_legacy_proof_gap_and_remains_stable()`
	# @used-by :meth:`test_historical_admission_legacy.HistoricalAdmissionLegacyTests.test_unreconciled_target_edit_temporary_conflict_preserves_original_delivery_provenance()`
	def state(self, case):
		path = next((case.project / 'ꘖ/data/turns').glob('*.json'))
		return (path, json.loads(path.read_text(encoding='utf-8')))