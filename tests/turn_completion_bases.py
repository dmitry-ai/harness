# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Enforce 300-SLOC test module budget and decompose top slow test monoliths": https://github.com/dmitry-ai/harness/issues/868
from __future__ import annotations
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from typing import override
from unittest.mock import patch
import json
import os
import sqlite3
import sys
import tempfile
import time
import unittest
import uuid
SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
TESTS = Path(__file__).resolve().parent
for _p in (SCRIPTS, TESTS):
	if str(_p) not in sys.path:
		sys.path.insert(0, str(_p))
from git_fixture_cache import clone_template_bare_repo, clone_template_committed_pair, clone_template_git_repo, run_harness_inprocess
from agent_tools import completion, journal, metadata, repo_tags, storage, workflow, text_workflow
from agent_tools.causal_checks import unsupported_probability_claims
from agent_tools.env_isolation_contracts import isolated_host_env
from agent_tools.platforms import codex, antigravity
# @used-by :meth:`test_turn_completion_ag_a.TurnCompletionAgATests.test_idle_and_native_terminal_status_are_both_required()`
# @used-by :meth:`test_turn_completion_auditors.TurnJournalReconcilerTests.test_compacted_status5_steps_single_pass_authorize_and_group_helpers()`
# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_prepare_readback_is_exact_but_delivery_requires_native_completion()`
# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_recorded_receipt_identity_tampering_is_a_preserved_conflict()`
# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_sync_respects_the_custom_journal_of_an_unprepared_turn()`
# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_begin_reconciles_previous_delivery_in_the_same_foreground_call()`
# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_changed_delivery_preserves_prepared_journal_and_native_conflict_bytes()`
# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_changed_prepared_bytes_and_new_uncovered_request_do_not_overwrite()`
# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_foreground_integrity_check_detects_changed_journal_without_native_changes()`
# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_foreground_integrity_check_preserves_a_deleted_completed_journal_file()`
# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_missing_completed_group_receipt_cannot_create_a_duplicate_exchange()`
# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_steering_during_journal_write_preserves_history_without_granting_readiness()`
# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_temporary_permission_failure_reading_actual_journal_retries_next_pass()`
def assert_journal_response_body(case, raw, expected):
	text = raw.decode('utf-8') if isinstance(raw, (bytes, bytearray)) else raw
	expected_text = expected.decode('utf-8') if isinstance(expected, (bytes, bytearray)) else expected
	case.assertTrue(text.startswith('```json\n{\n\t"Time":'), text[:120])
	parsed_meta, body = metadata.extract_leading_metadata_header(text)
	case.assertIsNotNone(parsed_meta)
	case.assertEqual(body, expected_text)
	return parsed_meta
# @used-by :meth:`AntigravityCompletionBase.setUp()`
# @used-by :meth:`historical_admission_base.HistoricalAdmissionBase.fixture()`
# @used-by :meth:`test_path_registry.PathRegistryTests.test_redirected_userprofile_separates_os_user_home_preserves_sandboxes_and_auto_detects_a6()`
# @used-by :meth:`test_turn_completion.AntigravityAddonsIntegrationTests.test_answer_check_detects_link5_doc4_verify1_and_exec5_without_disk_side_effects()`
# @used-by :meth:`test_turn_completion.AntigravityAddonsIntegrationTests.test_antigravity_journal_conversation_auto_titling_and_comma_append()`
# @used-by :meth:`test_turn_completion.AntigravityAddonsIntegrationTests.test_compaction_index_offload_stdout_bounds_delivery_cleanup_and_dry_run_non_bypass()`
# @used-by :meth:`test_turn_completion.AntigravityAddonsIntegrationTests.test_pre_invocation_hook_idempotent_turn_begin_child_skip_terminate_and_dry_run()`
# @used-by :meth:`test_turn_completion.AntigravityAddonsIntegrationTests.test_registered_empty_launcher_project_tracks_pre_init_failures_and_hands_off_to_daily_project()`
# @used-by :meth:`test_turn_completion.AntigravityAddonsIntegrationTests.test_similar_projects_parity_gate_stop_hook_pre_invocation_and_exemption()`
# @used-by :meth:`test_turn_completion_ag_b.TurnCompletionAgBTests.test_unfinished_parallel_subagent_turn_merges_with_next_request_and_blocks_english_stub_on_russian_request()`
# @used-by :meth:`test_turn_completion_auditors.TurnJournalReconcilerTests.test_compacted_status5_steps_single_pass_authorize_and_group_helpers()`
def wire(field, payload):
	# @used-by :func:`wire()`
	def varint(value):
		out = bytearray()
		while value >= 128:
			out.append(value & 127 | 128)
			value >>= 7
		out.append(value)
		r = bytes(out)
		return r
	return varint(field << 3 | 2) + varint(len(payload)) + payload
# @used-by :meth:`test_turn_completion_ag_a.TurnCompletionAgATests.test_prepared_completed_antigravity_tail_is_monotonic_and_read_only()`
# @used-by :meth:`test_turn_completion_ag_a.TurnCompletionAgATests.test_recovered_completed_antigravity_tail_is_not_retroactively_prepared()`
# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_prepared_completed_codex_tail_is_monotonic_and_read_only()`
# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_recovered_completed_codex_tail_is_not_retroactively_prepared()`
def completed_tail_is_immutable(case, *, platform, backend, prepared):
	kwargs = {'conversation': case.cid, 'platform': platform, 'backend': backend, 'watch': True}
	response = 'Immutable completed tail'
	if prepared:
		completion.prepare(case.project, response, **kwargs)
	case.finish(response)
	case.sync()
	before = case.project_snapshot()
	native = completion._native(case.project, case.cid, platform=platform, backend=backend)
	with patch.object(completion, '_now', return_value='2099-01-01T00:00:00+00:00'), patch.object(completion, '_policy', return_value={'future_policy': 'preserve completed tail'}), patch.object(storage.os, 'replace', side_effect=AssertionError('A completed tail must not be rewritten')):
		with case.assertRaisesRegex(ValueError, 'No active native user turn'):
			completion.begin(case.project, **kwargs)
		with case.assertRaisesRegex(ValueError, 'No active native user turn'):
			completion.prepare(case.project, response, **kwargs)
		case.assertEqual(case.project_snapshot(), before)
		tail = {**native, 'active_turn_id': native['turns'][-1]['turn_id']}
		with patch.object(completion, '_native', return_value=tail):
			begun = completion.begin(case.project, **kwargs)
			again = completion.prepare(case.project, response, **kwargs)
			with case.assertRaisesRegex(ValueError, 'Delivered response bytes are immutable'):
				completion.prepare(case.project, 'A different proposed response', **kwargs)
	case.assertEqual(begun['status'], 'delivered')
	case.assertEqual(again['status'], 'delivered')
	case.assertTrue(again['delivery_verified'])
	case.assertEqual(again['preparation_verified'], prepared)
	case.assertEqual(case.project_snapshot(), before)
	state_file = next((case.project / 'ꘖ/data/turns').glob('*.json'))
	state = json.loads(state_file.read_text(encoding='utf-8'))
	case.assertEqual(state['status'], 'delivered')
	case.assertEqual(None is not state['prepared'], prepared)
# @used-by :meth:`test_turn_completion_ag_a.TurnCompletionAgATests.test_explicit_sync_preserves_real_antigravity_admission_scope()`
# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_explicit_once_preserves_real_admission_scope_and_binding()`
def foreground_sync_preserves_admitted_delivery(case, *, platform, backend):
	case.finish('Foreground admission result')
	first = completion.sync(case.project, case.cid, platform=platform, backend=backend)
	case.assertTrue(first['valid'], first)
	case.assertEqual(first['turns'][0]['admission_verification']['scope'], 'original_publication_admission')
	before = {path.relative_to(case.root).as_posix(): (path.read_bytes(), path.stat().st_mtime_ns) for path in case.root.rglob('*') if path.is_file()}
	with patch.object(completion, '_now', return_value='2099-01-01T00:00:00+00:00'), patch.object(storage.os, 'replace', side_effect=AssertionError('Repeated explicit scans must preserve admission and turn bytes')):
		case.assertEqual(completion.sync(case.project, case.cid, platform=platform, backend=backend), first)
	after = {path.relative_to(case.root).as_posix(): (path.read_bytes(), path.stat().st_mtime_ns) for path in case.root.rglob('*') if path.is_file()}
	case.assertEqual(after, before)
class CompletionCaseBase(unittest.TestCase):
	# @used-by :meth:`historical_admission_base.HistoricalAdmissionBase.fixture()`
	# @used-by :meth:`unittest.TestCase.setUp()`
	# @used-by :mod:`unittest`
	# @see :meth:`unittest.TestCase.setUp()`
	@override
	def setUp(self):
		self.temp = tempfile.TemporaryDirectory()
		self.addCleanup(self.temp.cleanup)
		self.enterContext(patch.dict(os.environ, {**isolated_host_env(), 'HARNESS_TEST_NO_FSYNC': '1'}, clear=False))
		self.root = Path(self.temp.name)
		self.project = self.root / 'ordinary analysis'
		self.project.mkdir()
		self.home = self.root / 'codex'
		(self.home / 'sessions').mkdir(parents=True)
		self.cid, self.turn = (str(uuid.uuid4()), str(uuid.uuid4()))
		self.path = self.home / 'sessions' / (self.cid + '.jsonl')
		self.rows = [self.meta(), *self.turn_rows(self.turn, 'Check .agents.  \nExact.')]
		self.write()
	# @used-by :meth:`CompletionCaseBase.setUp()`
	# @used-by :meth:`historical_admission_base.HistoricalAdmissionBase.fixture()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_child_foreign_root_and_foreign_profile_never_create_user_pairs()`
	def meta(self, *, root=None, child=False):
		return {'type': 'session_meta', 'payload': {'id': self.cid, 'cwd': str(root or self.project), 'source': {'subagent': {'thread_spawn': {'parent_thread_id': str(uuid.uuid4())}}} if child else 'vscode'}}
	# @used-by :meth:`CompletionCaseBase.setUp()`
	# @used-by :meth:`historical_admission_base.HistoricalAdmissionBase.fixture()`
	# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_switching_active_native_turn_during_prepare_records_no_answer()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_begin_reconciles_previous_delivery_in_the_same_foreground_call()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_changed_prepared_bytes_and_new_uncovered_request_do_not_overwrite()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_child_foreign_root_and_foreign_profile_never_create_user_pairs()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_injected_user_context_is_excluded_and_steered_requests_are_both_saved()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_same_words_in_two_native_turns_are_two_exchanges()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_steering_during_begin_invalidates_the_prepared_request_snapshot()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_steering_during_journal_write_preserves_history_without_granting_readiness()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_waiting_for_writer_lock_does_not_allow_a_stale_ready_result()`
	def turn_rows(self, turn, text):
		return [{'type': 'event_msg', 'payload': {'type': 'task_started', 'turn_id': turn}}, {'type': 'turn_context', 'payload': {'turn_id': turn, 'cwd': str(self.project)}}, {'type': 'response_item', 'payload': {'type': 'message', 'role': 'user', 'internal_chat_message_metadata_passthrough': {'content_item_kinds': ['user.text'], 'turn_id': turn}, 'content': [{'type': 'input_text', 'text': text}]}}]
	# @used-by :meth:`CompletionCaseBase.finish()`
	# @used-by :meth:`CompletionCaseBase.setUp()`
	# @used-by :meth:`historical_admission_base.HistoricalAdmissionBase.fixture()`
	# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_codex_compaction_and_adhoc_http_fetch_gates()`
	# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_switching_active_native_turn_during_prepare_records_no_answer()`
	# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_unflagged_git_read_in_active_turn_blocks_answer_prepare()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_begin_reconciles_previous_delivery_in_the_same_foreground_call()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_changed_prepared_bytes_and_new_uncovered_request_do_not_overwrite()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_child_foreign_root_and_foreign_profile_never_create_user_pairs()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_partial_final_aborted_turn_and_commentary_are_not_delivery()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_steering_during_begin_invalidates_the_prepared_request_snapshot()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_steering_during_journal_write_preserves_history_without_granting_readiness()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_waiting_for_writer_lock_does_not_allow_a_stale_ready_result()`
	def write(self):
		self.path.write_text(''.join((json.dumps(row, ensure_ascii=False) + '\n' for row in self.rows)), encoding='utf-8')
		connection = sqlite3.connect(self.home / 'state_5.sqlite')
		connection.execute('CREATE TABLE IF NOT EXISTS threads(id TEXT PRIMARY KEY,rollout_path TEXT,agent_path TEXT)')
		connection.execute('INSERT OR REPLACE INTO threads VALUES(?,?,NULL)', (self.cid, str(self.path)))
		connection.commit()
		connection.close()
	# @used-by :meth:`CompletionCaseBase.assert_repeated_delivery_is_read_only()`
	# @used-by :meth:`CompletionCaseBase.registered_delivery()`
	# @used-by :meth:`test_historical_admission.HistoricalAdmissionTests.test_new_admission_still_rejects_aged_sources_and_cannot_recover_failed_gate()`
	# @used-by :meth:`test_historical_admission_revisions.HistoricalAdmissionRevisionsTests.test_failed_semantic_admission_is_not_granted_by_a_later_valid_apply()`
	# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_complete_group_metadata_tamper_does_not_pass_historical_identity()`
	# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_concurrent_native_reconciliation_creates_one_pair()`
	# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_explicit_external_journal_binding_is_preserved_during_native_sync()`
	# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_legacy_complete_group_without_turn_state_exposes_proof_gap_without_readmission()`
	# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_native_sync_recovers_a_completely_skipped_prepare_once()`
	# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_prepare_readback_is_exact_but_delivery_requires_native_completion()`
	# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_recorded_receipt_identity_tampering_is_a_preserved_conflict()`
	# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_repeated_conflict_preserves_all_domain_bytes_and_mtimes()`
	# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_sync_respects_the_custom_journal_of_an_unprepared_turn()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_begin_reconciles_previous_delivery_in_the_same_foreground_call()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_begun_but_unprepared_turn_is_reported_as_late_recovery()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_changed_delivery_preserves_prepared_journal_and_native_conflict_bytes()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_changed_prepared_bytes_and_new_uncovered_request_do_not_overwrite()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_injected_user_context_is_excluded_and_steered_requests_are_both_saved()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_matching_native_request_ids_reuse_an_existing_record_answer_group()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_old_exact_native_turn_receipts_are_not_duplicated()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_partial_final_aborted_turn_and_commentary_are_not_delivery()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_partial_jsonl_and_disagreeing_native_final_are_not_verified()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_same_words_in_two_native_turns_are_two_exchanges()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_steering_during_journal_write_preserves_history_without_granting_readiness()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_tracked_prepare_preserves_finalizer_receipt_without_duplicate_pair()`
	def finish(self, text, *, turn=None, completed=True, event_text=None):
		self.rows.append({'type': 'response_item', 'payload': {'type': 'message', 'role': 'assistant', 'status': 'completed', 'phase': 'final_answer', 'content': [{'type': 'output_text', 'text': text}]}})
		if completed:
			self.rows.append({'type': 'event_msg', 'payload': {'type': 'task_complete', 'turn_id': turn or self.turn, 'last_agent_message': text if None is event_text else event_text}})
		self.write()
	# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_instruction_snapshot_inventories_sources_without_claiming_model_delivery()`
	# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_ordinary_analysis_needs_no_article_or_fabricated_intake()`
	# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_snapshot_upgrade_is_not_misreported_as_capture_at_the_turn_start()`
	# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_sync_respects_the_custom_journal_of_an_unprepared_turn()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_begun_but_unprepared_turn_is_reported_as_late_recovery()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_child_foreign_root_and_foreign_profile_never_create_user_pairs()`
	def begin(self, **kw):
		return completion.begin(self.project, self.cid, platform='codex', backend=self.home, watch=False, **kw)
	# @used-by :meth:`CompletionCaseBase.assert_repeated_delivery_is_read_only()`
	# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_codex_compaction_and_adhoc_http_fetch_gates()`
	# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_complete_group_metadata_tamper_does_not_pass_historical_identity()`
	# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_explicit_external_journal_binding_is_preserved_during_native_sync()`
	# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_external_journal_cannot_bypass_the_current_client_document_gate()`
	# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_malformed_local_rule_registration_is_retained_as_an_inventory_error()`
	# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_prepare_readback_is_exact_but_delivery_requires_native_completion()`
	# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_repeated_answer_preparation_preserves_original_recording_time()`
	# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_repeated_conflict_preserves_all_domain_bytes_and_mtimes()`
	# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_switching_active_native_turn_during_prepare_records_no_answer()`
	# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_unflagged_git_read_in_active_turn_blocks_answer_prepare()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_changed_delivery_preserves_prepared_journal_and_native_conflict_bytes()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_changed_prepared_bytes_and_new_uncovered_request_do_not_overwrite()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_child_foreign_root_and_foreign_profile_never_create_user_pairs()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_steering_during_begin_invalidates_the_prepared_request_snapshot()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_steering_during_journal_write_preserves_history_without_granting_readiness()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_tracked_initial_analysis_still_requires_answer_bound_approval()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_tracked_prepare_preserves_finalizer_receipt_without_duplicate_pair()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_waiting_for_writer_lock_does_not_allow_a_stale_ready_result()`
	def prepare(self, text, **kw):
		return completion.prepare(self.project, text, self.cid, platform='codex', backend=self.home, watch=False, **kw)
	# @used-by :meth:`CompletionCaseBase.assert_repeated_delivery_is_read_only()`
	# @used-by :meth:`CompletionCaseBase.registered_delivery()`
	# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_complete_group_metadata_tamper_does_not_pass_historical_identity()`
	# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_concurrent_native_reconciliation_creates_one_pair()`
	# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_explicit_external_journal_binding_is_preserved_during_native_sync()`
	# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_legacy_complete_group_without_turn_state_exposes_proof_gap_without_readmission()`
	# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_native_sync_recovers_a_completely_skipped_prepare_once()`
	# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_prepare_readback_is_exact_but_delivery_requires_native_completion()`
	# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_recorded_receipt_identity_tampering_is_a_preserved_conflict()`
	# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_repeated_conflict_preserves_all_domain_bytes_and_mtimes()`
	# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_sync_respects_the_custom_journal_of_an_unprepared_turn()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_begun_but_unprepared_turn_is_reported_as_late_recovery()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_changed_delivery_preserves_prepared_journal_and_native_conflict_bytes()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_changed_prepared_bytes_and_new_uncovered_request_do_not_overwrite()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_child_foreign_root_and_foreign_profile_never_create_user_pairs()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_foreground_integrity_check_detects_changed_journal_without_native_changes()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_foreground_integrity_check_preserves_a_deleted_completed_journal_file()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_injected_user_context_is_excluded_and_steered_requests_are_both_saved()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_matching_native_request_ids_reuse_an_existing_record_answer_group()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_missing_completed_group_receipt_cannot_create_a_duplicate_exchange()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_old_exact_native_turn_receipts_are_not_duplicated()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_partial_final_aborted_turn_and_commentary_are_not_delivery()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_partial_jsonl_and_disagreeing_native_final_are_not_verified()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_same_words_in_two_native_turns_are_two_exchanges()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_steering_during_journal_write_preserves_history_without_granting_readiness()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_temporary_permission_failure_reading_actual_journal_retries_next_pass()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_tracked_prepare_preserves_finalizer_receipt_without_duplicate_pair()`
	def sync(self, **kw):
		return completion.sync(self.project, self.cid, platform='codex', backend=self.home, **kw)
	# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_prepare_readback_is_exact_but_delivery_requires_native_completion()`
	# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_recorded_receipt_identity_tampering_is_a_preserved_conflict()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_begin_reconciles_previous_delivery_in_the_same_foreground_call()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_changed_delivery_preserves_prepared_journal_and_native_conflict_bytes()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_changed_prepared_bytes_and_new_uncovered_request_do_not_overwrite()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_foreground_integrity_check_preserves_a_deleted_completed_journal_file()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_injected_user_context_is_excluded_and_steered_requests_are_both_saved()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_missing_completed_group_receipt_cannot_create_a_duplicate_exchange()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_steering_during_journal_write_preserves_history_without_granting_readiness()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_tracked_prepare_preserves_finalizer_receipt_without_duplicate_pair()`
	def saved(self, sub, step=1):
		side = '≻' if sub in ('req', '≻') else '≺'
		return journal.step_file(self.project / 'ꙮ' / side, step).read_bytes()
	# @used-by :meth:`CompletionCaseBase.assert_repeated_delivery_is_read_only()`
	# @used-by :meth:`test_historical_admission.HistoricalAdmissionTests.test_legacy_record_has_visible_proof_gap_and_unchanged_history()`
	# @used-by :meth:`test_historical_admission_legacy.HistoricalAdmissionLegacyTests.test_real_pre_change_legacy_conflict_remains_conflict_permanently()`
	# @used-by :meth:`test_historical_admission_legacy.HistoricalAdmissionLegacyTests.test_real_pre_change_legacy_record_reports_legacy_proof_gap_and_remains_stable()`
	# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_legacy_complete_group_without_turn_state_exposes_proof_gap_without_readmission()`
	# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_repeated_answer_preparation_preserves_original_recording_time()`
	# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_repeated_conflict_preserves_all_domain_bytes_and_mtimes()`
	def project_snapshot(self):
		return {path.relative_to(self.project).as_posix(): (path.read_bytes(), path.stat().st_mtime_ns) for path in self.project.rglob('*') if path.is_file()}
	# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_repeated_prepared_delivery_preserves_all_domain_bytes_and_mtimes()`
	# @used-by :meth:`test_turn_completion_codex_a.TurnCompletionCodexATests.test_repeated_recovered_delivery_preserves_all_domain_bytes_and_mtimes()`
	def assert_repeated_delivery_is_read_only(self, *, prepared):
		if prepared:
			self.prepare('Stable native response')
		self.finish('Stable native response')
		first = self.sync()
		before = self.project_snapshot()
		with patch.object(completion, '_now', return_value='2099-01-01T00:00:00+00:00'), patch.object(completion, '_policy', return_value={'future_policy': 'must not replace historical grounds'}), patch.object(storage.os, 'replace', side_effect=AssertionError('An unchanged domain state must not be replaced')):
			self.assertEqual(self.sync(), first)
		self.assertEqual(self.project_snapshot(), before)
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_tracked_initial_analysis_still_requires_answer_bound_approval()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_tracked_prepare_preserves_finalizer_receipt_without_duplicate_pair()`
	def tracked(self):
		native = codex.native_answers(self.project, self.cid, backend=self.home)
		request = native['turns'][0]['requests'][0]
		marker = self.project / 'ꘖ/project.json'
		marker.parent.mkdir(parents=True, exist_ok=True)
		marker.write_text(json.dumps({'job_id': '~1234567890123456789'}), encoding='utf-8')
		state = workflow.load(self.project)
		state['requests'] = [request]
		path = workflow.state_path(self.project)
		path.parent.mkdir(parents=True, exist_ok=True)
		path.write_text(json.dumps(state), encoding='utf-8')
		r = path
		return r
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_foreground_integrity_check_detects_changed_journal_without_native_changes()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_foreground_integrity_check_preserves_a_deleted_completed_journal_file()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_missing_completed_group_receipt_cannot_create_a_duplicate_exchange()`
	# @used-by :meth:`test_turn_completion_codex_b.TurnCompletionCodexBTests.test_temporary_permission_failure_reading_actual_journal_retries_next_pass()`
	def registered_delivery(self):
		self.finish('Original native final')
		self.assertTrue(self.sync()['valid'])
class AntigravityCompletionBase(unittest.TestCase):
	# @used-by :meth:`historical_admission_base.HistoricalAdmissionBase.fixture()`
	# @used-by :meth:`test_turn_completion_ag_b.TurnCompletionAgBTests.test_orphan_pair_adopted_without_duplicate_and_overwritten_claimed_pair_flags_conflict()`
	# @used-by :meth:`unittest.TestCase.setUp()`
	# @used-by :mod:`unittest`
	# @see :meth:`unittest.TestCase.setUp()`
	@override
	def setUp(self):
		self.temp = tempfile.TemporaryDirectory()
		self.addCleanup(self.temp.cleanup)
		self.enterContext(patch.dict(os.environ, {**isolated_host_env(), 'HARNESS_TEST_NO_FSYNC': '1'}, clear=False))
		self.root = Path(self.temp.name)
		self.project = self.root / 'project'
		self.project.mkdir()
		self.backend = self.root / 'ag'
		(self.backend / 'conversations').mkdir(parents=True)
		self.cid = str(uuid.uuid4())
		self.path = self.backend / 'brain' / self.cid / '.system_generated/logs/transcript_full.jsonl'
		self.path.parent.mkdir(parents=True)
		self.rows = [{'step_index': 0, 'type': 'USER_INPUT', 'content': 'Native user'}]
		c = sqlite3.connect(self.backend / 'conversation_summaries.db')
		c.execute('CREATE TABLE conversation_summaries(conversation_id TEXT,parent_conversation_id TEXT,workspace_uris TEXT,status TEXT,not_fully_idle INTEGER,killed INTEGER,last_user_input_step_index INTEGER)')
		c.execute('INSERT INTO conversation_summaries VALUES(?,?,?,?,?,?,?)', (self.cid, '', json.dumps([self.project.as_uri()]), 'CASCADE_RUN_STATUS_RUNNING', 1, 0, 0))
		c.commit()
		c.close()
		c = sqlite3.connect(self.backend / 'conversations' / (self.cid + '.db'))
		c.execute('CREATE TABLE steps(idx INTEGER,step_type INTEGER,status INTEGER,step_format INTEGER,step_payload BLOB)')
		c.execute('INSERT INTO steps VALUES(0,14,3,0,?)', (wire(19, wire(2, 'Native user'.encode())),))
		c.commit()
		c.close()
		self.write()
	# @used-by :meth:`AntigravityCompletionBase.finish()`
	# @used-by :meth:`AntigravityCompletionBase.setUp()`
	# @used-by :meth:`historical_admission_base.HistoricalAdmissionBase.fixture()`
	# @used-by :meth:`test_turn_completion.AntigravityCompletionTests.test_code_and_issue_lifecycle_gate_blocks_uncommitted_unpushed_and_open_issue_in_prepare()`
	# @used-by :meth:`test_turn_completion_ag_a.TurnCompletionAgATests.test_adhoc_http_fetch_in_shell_blocks_and_collect_http_persists()`
	# @used-by :meth:`test_turn_completion_ag_a.TurnCompletionAgATests.test_excessive_unpersisted_tool_steps_without_subagent_or_kb_write_blocks()`
	# @used-by :meth:`test_turn_completion_ag_a.TurnCompletionAgATests.test_kb_persistence_checks_target_path_not_scratch_content()`
	# @used-by :meth:`test_turn_completion_ag_a.TurnCompletionAgATests.test_mid_turn_checkpoint_blocks_until_recover_checkpoint()`
	# @used-by :meth:`test_turn_completion_ag_b.TurnCompletionAgBTests.test_post_checkpoint_unreread_source_blocks_analysis_and_response()`
	# @used-by :meth:`test_turn_completion_ag_b.TurnCompletionAgBTests.test_recover_turn_violation_unblocks_prepare_and_gate_blocks_direct_journal_writes()`
	# @used-by :meth:`test_turn_completion_ag_b.TurnCompletionAgBTests.test_unfinished_parallel_subagent_turn_merges_with_next_request_and_blocks_english_stub_on_russian_request()`
	# @used-by :meth:`test_turn_completion_ag_b.TurnCompletionAgBTests.test_unpersisted_source_reads_and_af_worker_cannot_bypass_substantive_review()`
	# @used-by :meth:`test_turn_completion_ag_c.TurnCompletionAgCTests.test_issue51_post_finalize_deliverable_decoupling_journal_persistence_and_grounding_cache()`
	def write(self):
		self.path.write_text(''.join((json.dumps(row) + '\n' for row in self.rows)), encoding='utf-8')
	# @used-by :meth:`AntigravityCompletionBase.assert_repeated_delivery_is_read_only()`
	# @used-by :meth:`test_historical_admission.HistoricalAdmissionTests.test_new_admission_still_rejects_aged_sources_and_cannot_recover_failed_gate()`
	# @used-by :meth:`test_historical_admission_revisions.HistoricalAdmissionRevisionsTests.test_failed_semantic_admission_is_not_granted_by_a_later_valid_apply()`
	# @used-by :meth:`test_turn_completion.AntigravityCompletionTests.test_git_blob_size_gates_cygwin_paths_and_stale_credential_locks()`
	# @used-by :meth:`test_turn_completion_ag_a.TurnCompletionAgATests.test_idle_and_native_terminal_status_are_both_required()`
	# @used-by :meth:`test_turn_completion_ag_a.TurnCompletionAgATests.test_mid_turn_checkpoint_blocks_until_recover_checkpoint()`
	# @used-by :meth:`test_turn_completion_ag_a.TurnCompletionAgATests.test_partial_step_and_child_are_not_completed_public_answers()`
	# @used-by :meth:`test_turn_completion_ag_a.TurnCompletionAgATests.test_repeated_conflict_preserves_all_domain_bytes_and_mtimes()`
	# @used-by :meth:`test_turn_completion_ag_a.TurnCompletionAgATests.test_single_turn_conversation_with_minus_one_last_user_index_syncs()`
	# @used-by :meth:`test_turn_completion_ag_a.TurnCompletionAgATests.test_sync_rechecks_native_step_status_without_a_transcript_or_summary_change()`
	# @used-by :meth:`test_turn_completion_ag_a.TurnCompletionAgATests.test_unencoded_file_uri_accepted_in_prepare_and_reconciled_in_sync()`
	# @used-by :meth:`test_turn_completion_ag_b.TurnCompletionAgBTests.test_crlf_prepared_journal_and_system_message_subagent_completion_do_not_conflict()`
	# @used-by :meth:`test_turn_completion_ag_b.TurnCompletionAgBTests.test_orphan_pair_adopted_without_duplicate_and_overwritten_claimed_pair_flags_conflict()`
	# @used-by :meth:`test_turn_completion_ag_c.TurnCompletionAgCTests.test_issue51_post_finalize_deliverable_decoupling_journal_persistence_and_grounding_cache()`
	# @used-by :meth:`test_turn_completion_ag_c.TurnCompletionAgCTests.test_journal_sync_adopt_conflict_recovers_failed_turn()`
	def finish(self, content='Final ꘖ', *, idle=True, partial=False):
		self.rows += [{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'content': content}]
		c = sqlite3.connect(self.backend / 'conversations' / (self.cid + '.db'))
		c.execute('INSERT INTO steps VALUES(1,15,?,0,NULL)', (1 if partial else 3,))
		c.commit()
		c.close()
		c = sqlite3.connect(self.backend / 'conversation_summaries.db')
		c.execute('UPDATE conversation_summaries SET status=?,not_fully_idle=?', ('CASCADE_RUN_STATUS_IDLE' if idle else 'CASCADE_RUN_STATUS_RUNNING', 0 if idle else 1))
		c.commit()
		c.close()
		self.write()
	# @used-by :meth:`AntigravityCompletionBase.assert_repeated_delivery_is_read_only()`
	# @used-by :meth:`test_turn_completion.AntigravityCompletionTests.test_git_blob_size_gates_cygwin_paths_and_stale_credential_locks()`
	# @used-by :meth:`test_turn_completion_ag_a.TurnCompletionAgATests.test_idle_and_native_terminal_status_are_both_required()`
	# @used-by :meth:`test_turn_completion_ag_a.TurnCompletionAgATests.test_mid_turn_checkpoint_blocks_until_recover_checkpoint()`
	# @used-by :meth:`test_turn_completion_ag_a.TurnCompletionAgATests.test_partial_step_and_child_are_not_completed_public_answers()`
	# @used-by :meth:`test_turn_completion_ag_a.TurnCompletionAgATests.test_repeated_conflict_preserves_all_domain_bytes_and_mtimes()`
	# @used-by :meth:`test_turn_completion_ag_a.TurnCompletionAgATests.test_single_turn_conversation_with_minus_one_last_user_index_syncs()`
	# @used-by :meth:`test_turn_completion_ag_a.TurnCompletionAgATests.test_sync_rechecks_native_step_status_without_a_transcript_or_summary_change()`
	# @used-by :meth:`test_turn_completion_ag_a.TurnCompletionAgATests.test_unencoded_file_uri_accepted_in_prepare_and_reconciled_in_sync()`
	# @used-by :meth:`test_turn_completion_ag_b.TurnCompletionAgBTests.test_crlf_prepared_journal_and_system_message_subagent_completion_do_not_conflict()`
	# @used-by :meth:`test_turn_completion_ag_b.TurnCompletionAgBTests.test_orphan_pair_adopted_without_duplicate_and_overwritten_claimed_pair_flags_conflict()`
	# @used-by :meth:`test_turn_completion_ag_c.TurnCompletionAgCTests.test_issue51_post_finalize_deliverable_decoupling_journal_persistence_and_grounding_cache()`
	# @used-by :meth:`test_turn_completion_ag_c.TurnCompletionAgCTests.test_journal_sync_adopt_conflict_recovers_failed_turn()`
	def sync(self):
		return completion.sync(self.project, self.cid, platform='antigravity', backend=self.backend)
	# @used-by :meth:`AntigravityCompletionBase.assert_repeated_delivery_is_read_only()`
	# @used-by :meth:`test_historical_admission.HistoricalAdmissionTests.test_legacy_record_has_visible_proof_gap_and_unchanged_history()`
	# @used-by :meth:`test_historical_admission_legacy.HistoricalAdmissionLegacyTests.test_real_pre_change_legacy_conflict_remains_conflict_permanently()`
	# @used-by :meth:`test_historical_admission_legacy.HistoricalAdmissionLegacyTests.test_real_pre_change_legacy_record_reports_legacy_proof_gap_and_remains_stable()`
	# @used-by :meth:`test_turn_completion_ag_a.TurnCompletionAgATests.test_repeated_antigravity_preparation_preserves_all_domain_bytes_and_mtimes()`
	# @used-by :meth:`test_turn_completion_ag_a.TurnCompletionAgATests.test_repeated_conflict_preserves_all_domain_bytes_and_mtimes()`
	def project_snapshot(self):
		return {path.relative_to(self.project).as_posix(): (path.read_bytes(), path.stat().st_mtime_ns) for path in self.project.rglob('*') if path.is_file()}
	# @used-by :meth:`test_turn_completion_ag_a.TurnCompletionAgATests.test_repeated_prepared_delivery_preserves_all_domain_bytes_and_mtimes()`
	# @used-by :meth:`test_turn_completion_ag_a.TurnCompletionAgATests.test_repeated_recovered_delivery_preserves_all_domain_bytes_and_mtimes()`
	def assert_repeated_delivery_is_read_only(self, *, prepared):
		if prepared:
			completion.prepare(self.project, 'Stable Antigravity response', self.cid, platform='antigravity', backend=self.backend)
		self.finish('Stable Antigravity response')
		first = self.sync()
		before = self.project_snapshot()
		with patch.object(completion, '_now', return_value='2099-01-01T00:00:00+00:00'), patch.object(completion, '_policy', return_value={'future_policy': 'preserve Antigravity grounds'}), patch.object(storage.os, 'replace', side_effect=AssertionError('An unchanged Antigravity delivery must not be replaced')):
			self.assertEqual(self.sync(), first)
		self.assertEqual(self.project_snapshot(), before)
