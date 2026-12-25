# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
# 2026-12-21 "Implement turn sidecar cleanup with trace dedup and daemon quota client": https://github.com/dmitry-ai/harness/issues/809
from Df.Harness.Completion.TurnSidecarCleaner import TurnSidecarCleaner
from Df.Harness.lib.completion_core import dfh_hash, dfh_journal_dir, dfh_journal_lock, dfh_native_scan, dfh_now, dfh_persist, dfh_read_meta, dfh_recorded, dfh_sync_antigravity_conversation_title, dfh_turn_key, dfh_turn_lock, dfh_turns_folder
from Df.Harness.lib.completion_record import dfh_record
from Df.Harness.lib.completion_state import dfh_conflict, dfh_load_turn_state
from Df.Harness.lib.journal_core import dfh_norm_journal_response_text, dfh_resolve_migrated_step_file
from Df.Harness.lib.journal_records import dfh_matching_group_response
from Df.Harness.lib.journal_reservations import dfh_release_turn_steps
from Df.Harness.lib.journal_sync_ops import dfh_resolve_sync_provenance
from Df.Harness.lib.journal_upgrade import dfh_ensure_project_journal_upgraded
from Df.Harness.lib.path_resolve import dfh_load_registry
from Df.Harness.lib.path_schema import dfh_canonicalize_root_dir
from Df.Harness.lib.storage import dfh_locked
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
class JournalReconciler:
	# @used-by :func:`Df.Harness.lib.completion_commands.dfh_sync()`
	# @used-by :meth:`test_active_turn_pointer.ActiveTurnPointerTests.test_08_turn_budget_counter_lazy_trace_event_cache_and_reconciler_cleanup()`
	# @used-by :meth:`test_active_turn_pointer.ActiveTurnPointerTests.test_11_r2_same_step_handoff_invalidates_stale_launcher_pointer_and_cleans_on_delivery()`
	# @used-by :meth:`test_active_turn_pointer.ActiveTurnPointerTests.test_12_r3_handed_off_delivered_no_resurrect_and_missing_target_pointer_backfill()`
	# @used-by :meth:`test_artifact_backfill_reconciler.ArtifactBackfillReconcilerTests.test_01_dry_run_and_live_backfill_prepared_turn_then_journal_sync_delivers()`
	# @used-by :meth:`test_artifact_backfill_reconciler.ArtifactBackfillReconcilerTests.test_03_unprepared_journal_reconciler_packages_turn_artifacts_policy_and_cli_registry()`
	# @used-by :meth:`test_atomic_prepare_and_narrowed_reconcile_m7.AtomicPrepareAndNarrowedReconcileM7Tests.test_narrowed_open_turn_reconciles_safely_and_trims_stale_reservation()`
	# @used-by :meth:`test_deliverable_reconciliation_parity.DeliverableReconciliationParityTests.test_03_journal_reconciler_transitions_prepared_composite_to_delivered_and_detects_tamper()`
	# @used-by :meth:`test_df_harness_s11_wave2d_tail_cov.DfHarnessS11Wave2dTailCovTests.test_completion_tail()`
	# @used-by :meth:`test_perf_sqlite_and_hook_telemetry.PerfSqliteAndHookTelemetryTests.test_05_journal_reconciler_records_delivery_timing_without_mutating_journal_markdown()`
	# @used-by :meth:`test_perf_sqlite_and_hook_telemetry.PerfSqliteAndHookTelemetryTests.test_07_journal_reconciler_omits_none_delivery_timing_keys_when_timestamps_absent()`
	# @used-by :meth:`test_scope_deferral_dedup_and_terminal_conflict.ScopeDeferralDedupAndTerminalConflictTests.test_02_journal_reconciler_short_circuits_non_retryable_terminal_conflict_idempotently()`
	# @used-by :meth:`test_scope_deferral_dedup_and_terminal_conflict.ScopeDeferralDedupAndTerminalConflictTests.test_03_r2_unclosed_parent_dedup_peer_evidence_and_altered_conflict_bytes()`
	# @used-by :meth:`test_scope_deferral_dedup_and_terminal_conflict.ScopeDeferralDedupAndTerminalConflictTests.test_04_r3_recorded_or_post_precheck_conflict_re_enters_try_record_turn()`
	# @used-by :meth:`test_sidecar_gc_and_quota_client.SidecarGcAndQuotaClientTests.test_04_journal_reconciler_delivery_cleans_recovery_checkpoint_and_tmp_sidecars()`
	# @used-by :meth:`test_sidecar_gc_and_quota_client.SidecarGcAndQuotaClientTests.test_10_daemon_quota_client_http_exception_and_sidecar_cleaner_delimiter_and_reconciler_ttl()`
	# @used-by :meth:`test_telemetry_digest_writer.TelemetryDigestWriterTests.test_04_two_phase_answer_preparer_and_journal_reconciler_preserve_journal_sha_and_capture_final_planner()`
	# @used-by :meth:`test_turn_completion_auditors.TurnJournalReconcilerTests.test_compacted_status5_steps_single_pass_authorize_and_group_helpers()`
	def __init__(self, root: str | Path, conversation: str | None=None, *, platform: str | None=None, backend: Any=None, from_step: int=0, journal_directory: Any=None, adopt_conflict: bool=False, preloaded_native: dict | None=None, _ops: dict[str, Any] | None=None) -> None:
		if int is not type(from_step) or 0 > from_step:
			raise ValueError('Native from-step must be a nonnegative integer')
		self.__ops = _ops or {}
		self.root = dfh_canonicalize_root_dir(root, dfh_load_registry())
		native_fn = self.__ops.get('native') or (lambda r, c, **kw: dfh_native_scan(r, c, ops=self.__ops, **kw))
		self.native = preloaded_native if None is not preloaded_native else native_fn(self.root, conversation, platform=platform, backend=backend)
		self.from_step = from_step
		self.journal_directory = journal_directory
		self.adopt_conflict = adopt_conflict
	# @used-by :meth:`JournalReconciler.__complete_turn_delivery()`
	def __build_delivery(self, value: dict, turn: dict, recorded: dict, sha: str, provenance: str, preparation_verified: bool) -> dict[str, Any]:
		now_fn = self.__ops.get('now') or dfh_now
		delivery: dict[str, Any] = {**recorded, 'verified': True, 'source_file': self.native['source_file'], 'final_step': turn['final_step'], 'completion_step': turn['completion_step'], 'native_response_sha256': sha, 'completion_provenance': provenance, 'preparation_verified': preparation_verified, 'exec5_check': value['exec5_check']}
		# 2026-12-07 "Implement hook timing log repository and SQLite millisecond timeline adapter": https://github.com/dmitry-ai/harness/issues/562
		deliv_at, deliv_dur = self.__resolve_delivery_timing(turn)
		if None is not deliv_at:
			delivery['delivered_completed_at'] = deliv_at
		if None is not deliv_dur:
			delivery['delivered_duration_s'] = deliv_dur
		previous_delivery = value.get('delivery') or {}
		prior_verified = value.get('prior_verified_delivery') or {}
		if 'delivered' == value['status'] and all((previous_delivery.get(name) == expected for name, expected in delivery.items())):
			r = previous_delivery
		elif prior_verified and all((prior_verified.get(name) == expected for name, expected in delivery.items() if 'verified_at' != name)):
			r = prior_verified
		else:
			delivery['verified_at'] = now_fn()
			r = delivery
		return r
	# @used-by :meth:`JournalReconciler.__complete_turn_delivery()`
	# @used-by :meth:`test_df_harness_s11_wave2d_tail_cov.DfHarnessS11Wave2dTailCovTests.test_completion_tail()`
	def __cleanup_adopted_conflict(self, value: dict) -> None:
		value.pop('admission_failure', None)
		if (value.get('delivery') or {}).get('conflict_evidence'):
			raw_ce = Path(value['delivery']['conflict_evidence'])
			conflict_file = raw_ce if raw_ce.is_absolute() else (self.root / raw_ce)
			if conflict_file.is_file():
				try:
					conflict_file.unlink()
				except OSError:
					pass
	# @used-by :meth:`JournalReconciler.__try_record_turn()`
	def __complete_turn_delivery(self, path: Path, value: dict, turn: dict, recorded: dict, sha: str, admission_check: dict) -> dict[str, Any]:
		if self.adopt_conflict:
			self.__cleanup_adopted_conflict(value)
		if not dfh_recorded(value):
			value['recovered_after_delivery'] = not bool(value['prepared']) and (not recorded['reused_complete_journal_group'])
		if self.adopt_conflict:
			value['recovered_after_delivery'] = True
		provenance = dfh_resolve_sync_provenance(value, adopt_conflict=self.adopt_conflict)
		prep_verified = bool(value['prepared']) and value.get('readiness_check', {}).get('verified', True) and (not self.adopt_conflict)
		value['journal_record'] = recorded
		value['delivery'] = self.__build_delivery(value, turn, recorded, sha, provenance, prep_verified)
		value.pop('prior_verified_delivery', None)
		value.pop('reserved_journal_steps', None)
		# 2026-12-21 "Implement two-phase TelemetryDigestWriter under telemetry directory": https://github.com/dmitry-ai/harness/issues/812
		was_delivered, value['status'] = ('delivered' == value.get('status'), 'delivered')
		if self.adopt_conflict:
			value['readiness_check'] = {'verified': True, 'checked_at': (self.__ops.get('now') or dfh_now)(), 'detail': 'Adopted into journal via --adopt-conflict'}
		(self.__ops.get('persist') or (lambda p, v: dfh_persist(p, v, ops=self.__ops)))(path, value)
		dfh_release_turn_steps((self.__ops.get('directory') or dfh_journal_dir)(self.root, value['journal']), value['key'], request_ids=[req['id'] for req in turn['requests']])
		# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
		# 2026-12-21 "Implement two-phase TelemetryDigestWriter under telemetry directory": https://github.com/dmitry-ai/harness/issues/812
		self.__finalize_delivered_sidecars(value, turn, skip_telemetry=was_delivered)
		# 2026-12-07 "Implement hook timing log repository and SQLite millisecond timeline adapter": https://github.com/dmitry-ai/harness/issues/562
		return {'turn_key': value['key'], 'status': 'delivered', 'delivery_verified': True, 'journal_steps': recorded['journal_steps'], 'completion_provenance': provenance, 'preparation_verified': prep_verified, 'recovered_after_delivery': value['recovered_after_delivery'], 'exec5_check': value['exec5_check'], 'admission_verification': admission_check, **JournalReconciler.__delivery_timing_fields(value.get('delivery'))}
	# 2026-12-07 "Implement hook timing log repository and SQLite millisecond timeline adapter": https://github.com/dmitry-ai/harness/issues/562
	# @used-by :meth:`JournalReconciler.__complete_turn_delivery()`
	# @used-by :meth:`JournalReconciler.__try_record_turn()`
	@staticmethod
	def __delivery_timing_fields(delivery: dict | None) -> dict[str, Any]:
		d = delivery if isinstance(delivery, dict) else {}
		return {k: d[k] for k in ('delivered_completed_at', 'delivered_duration_s') if None is not d.get(k)}
	# 2026-12-24 "Resolve interim-wait FILE-3 conflict and stale scope_deferral_check entries on interrupted turns": https://github.com/dmitry-ai/harness/issues/900
	# @used-by :meth:`JournalReconciler.__precheck_reconcile_state()`
	# @used-by :meth:`test_scope_deferral_dedup_and_terminal_conflict.ScopeDeferralDedupAndTerminalConflictTests.test_04_r3_recorded_or_post_precheck_conflict_re_enters_try_record_turn()`
	def __existing_terminal_conflict(self, value: dict, turn: dict, sha: str) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		deliv = value.get('delivery') if isinstance(value.get('delivery'), dict) else None
		ce_raw = str((deliv or {}).get('conflict_evidence') or '').strip()
		if (not self.adopt_conflict) and ce_raw and self.__is_unrecorded_precheck_conflict(value, deliv, turn, sha):
			ce_path = Path(ce_raw) if Path(ce_raw).is_absolute() else (self.root / ce_raw)
			if ce_path.is_file() and (self.__ops.get('hash') or dfh_hash)(ce_path.read_bytes()) == sha:
				r = {'turn_key': value['key'], 'status': 'conflict', 'detail': str(deliv.get('detail') or ''), 'evidence': ce_raw, 'retryable': False}
		return r
	# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
	# 2026-12-08 "Implement stdlib ActiveTurnPointer and hook sidecar lifecycle": https://github.com/dmitry-ai/harness/issues/631
	# 2026-12-21 "Implement two-phase TelemetryDigestWriter under telemetry directory": https://github.com/dmitry-ai/harness/issues/812
	# @used-by :meth:`JournalReconciler.__complete_turn_delivery()`
	# @used-by :meth:`test_active_turn_pointer.ActiveTurnPointerTests.test_08_turn_budget_counter_lazy_trace_event_cache_and_reconciler_cleanup()`
	# @used-by :meth:`test_active_turn_pointer.ActiveTurnPointerTests.test_11_r2_same_step_handoff_invalidates_stale_launcher_pointer_and_cleans_on_delivery()`
	# @used-by :meth:`test_active_turn_pointer.ActiveTurnPointerTests.test_12_r3_handed_off_delivered_no_resurrect_and_missing_target_pointer_backfill()`
	# @used-by :meth:`test_telemetry_digest_writer.TelemetryDigestWriterTests.test_04_two_phase_answer_preparer_and_journal_reconciler_preserve_journal_sha_and_capture_final_planner()`
	def __finalize_delivered_sidecars(self, value: dict, turn: dict | None=None, *, skip_telemetry: bool=False) -> None:
		if (not skip_telemetry) and None is not turn:
			self.__record_delivered_telemetry(turn, value)
		self.__prune_delivered_checkpoint_recovery(value['key'])
		cid = str(self.native.get('conversation_id') or value.get('conversation_id') or '').strip()
		tk = str(value.get('key') or '').strip()
		if cid and tk:
			from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
			from Df.Harness.Gate.LiteOverrideStore import LiteOverrideStore
			folder = (self.__ops.get('folder') or dfh_turns_folder)(self.root)
			try:
				has_lease = LiteOverrideStore.lease_path(folder, tk).is_file()
			except ValueError:
				has_lease = False
			if has_lease:
				LiteOverrideStore.mark_consumed(folder, cid, tk)
			ActiveTurnPointer.clear_if_turn_key(folder, cid, tk)
	# 2026-12-24 "Resolve interim-wait FILE-3 conflict and stale scope_deferral_check entries on interrupted turns": https://github.com/dmitry-ai/harness/issues/900
	# @used-by :meth:`JournalReconciler.__existing_terminal_conflict()`
	@staticmethod
	def __is_unrecorded_precheck_conflict(value: dict, deliv: dict | None, turn: dict, sha: str) -> bool:
		rc = value.get('readiness_check') if isinstance(value.get('readiness_check'), dict) else {}
		pre_fail = (not dfh_recorded(value)) and bool(value.get('admission_failure') or False is rc.get('verified'))
		rec_sha = str(deliv.get('native_response_sha256') or '').strip() if None is not deliv else ''
		expected = (bool, False, turn.get('final_step'), list, list(turn.get('requests') or ()), 64, sha)
		actual = (type(deliv.get('retryable')), deliv.get('retryable'), deliv.get('final_step'), type(deliv.get('native_requests')), deliv.get('native_requests'), len(rec_sha), rec_sha) if None is not deliv else ()
		return 'conflict' == value.get('status') and pre_fail and expected == actual
	# 2026-12-24 "Resolve interim-wait FILE-3 conflict and stale scope_deferral_check entries on interrupted turns": https://github.com/dmitry-ai/harness/issues/900
	# @used-by :meth:`JournalReconciler.__reconcile_turn()`
	def __precheck_reconcile_state(self, path: Path, value: dict, turn: dict, response: str, sha: str) -> dict[str, Any] | None:
		if 'handed_off' == value.get('status'):
			r: dict[str, Any] | None = {'turn_key': value['key'], 'status': 'handed_off', 'handed_off_to': value.get('handed_off_to'), 'delivery_verified': False, 'journal_steps': [], 'recovered_after_delivery': False}
		elif value.get('uncovered_requests') and (not self.adopt_conflict):
			r = self.__record_conflict(path, value, turn, response, 'Prepared answer does not cover newly received native requests')
		elif None is not (existing := self.__existing_terminal_conflict(value, turn, sha)):
			r = existing
		elif not dfh_recorded(value) and (value.get('admission_failure') or False is value.get('readiness_check', {}).get('verified')) and (not self.adopt_conflict):
			r = self.__record_conflict(path, value, turn, response, 'A prior preparation/admission gate failed; recovery cannot grant publication approval')
		else:
			r = None
		return r
	# 2026-12-21 "Implement turn sidecar cleanup with trace dedup and daemon quota client": https://github.com/dmitry-ai/harness/issues/809
	# @used-by :meth:`JournalReconciler.__finalize_delivered_sidecars()`
	# @used-by :meth:`test_sidecar_gc_and_quota_client.SidecarGcAndQuotaClientTests.test_04_journal_reconciler_delivery_cleans_recovery_checkpoint_and_tmp_sidecars()`
	def __prune_delivered_checkpoint_recovery(self, key: str) -> None:
		TurnSidecarCleaner.cleanup_turn_sidecars((self.__ops.get('folder') or dfh_turns_folder)(self.root), key)
	# 2026-12-24 "Resolve interim-wait FILE-3 conflict and stale scope_deferral_check entries on interrupted turns": https://github.com/dmitry-ai/harness/issues/900
	# @used-by :meth:`JournalReconciler.run()`
	def __reconcile_turn(self, turn: dict) -> dict[str, Any]:
		state_fn = self.__ops.get('state') or (lambda r, n, t, **kw: dfh_load_turn_state(r, n, t, ops=self.__ops, **kw))
		path, value = state_fn(self.root, self.native, turn, recovered=True, allow_extended=True, journal_directory=self.journal_directory)
		response = turn['response']
		sha = (self.__ops.get('hash') or dfh_hash)(response.encode('utf-8'))
		pre = self.__precheck_reconcile_state(path, value, turn, response, sha)
		return pre if None is not pre else self.__try_record_turn(path, value, turn, response, sha)
	# @used-by :meth:`JournalReconciler.__precheck_reconcile_state()`
	# @used-by :meth:`JournalReconciler.__try_record_turn()`
	def __record_conflict(self, path: Path, value: dict, turn: dict, response: str, detail: str, *, retryable: bool=False) -> dict[str, Any]:
		conflict_fn = self.__ops.get('conflict') or (lambda r_p, p, v, n, t, resp, d, **kw: dfh_conflict(r_p, p, v, n, t, resp, d, ops=self.__ops, **kw))
		return conflict_fn(self.root, path, value, self.native, turn, response, detail, retryable=retryable)
	# 2026-12-21 "Implement two-phase TelemetryDigestWriter under telemetry directory": https://github.com/dmitry-ai/harness/issues/812
	# @used-by :meth:`JournalReconciler.__finalize_delivered_sidecars()`
	def __record_delivered_telemetry(self, turn: dict, value: dict) -> None:
		from Df.Harness.Perf.TelemetryDigestWriter import TelemetryDigestWriter
		TelemetryDigestWriter.record_delivered(self.root, self.native, turn, value, ops=self.__ops)
	# 2026-12-07 "Implement hook timing log repository and SQLite millisecond timeline adapter": https://github.com/dmitry-ai/harness/issues/562
	# @used-by :meth:`JournalReconciler.__build_delivery()`
	def __resolve_delivery_timing(self, turn: dict) -> tuple[str | None, float | None]:
		deliv_at, deliv_dur = self.__resolve_sqlite_delivery_timing(turn)
		raw_resp = turn.get('response_timestamp')
		if None is deliv_at and isinstance(raw_resp, str) and raw_resp.strip():
			from Df.Harness.Perf.TimesheetCommon import TimesheetCommon
			deliv_at = raw_resp.strip()
			t0, t1 = (TimesheetCommon.parse_iso_ts(turn.get('request_timestamp')), TimesheetCommon.parse_iso_ts(deliv_at))
			deliv_dur = round(max(0.0, t1 - t0), 3) if None is not t0 and None is not t1 else None
		return (deliv_at, deliv_dur)
	# @used-by :meth:`JournalReconciler.__try_record_turn()`
	def __resolve_effective_response(self, value: dict, turn: dict, response: str, sha: str) -> tuple[str, str | None]:
		effective_response, conflict_detail = (response, None)
		if not value['prepared']:
			effective_response = self.__resolve_unprepared_response(value, turn, response)
		elif value['prepared']['response_sha256'] != sha:
			# 2026-12-20 "Wire composite deliverable envelope parity across delivery reconcilers": https://github.com/dmitry-ai/harness/issues/789
			hash_fn = self.__ops.get('hash') or dfh_hash
			raw_prep = value['prepared'].get('response_file') or ''
			prep_file = dfh_resolve_migrated_step_file(raw_prep) if raw_prep else Path()
			prep_text = prep_file.read_bytes().decode('utf-8') if prep_file.is_file() else ''
			prep_sha_ok = bool(prep_text) and hash_fn(prep_text.encode('utf-8')) == value['prepared']['response_sha256']
			if prep_sha_ok and dfh_norm_journal_response_text(prep_text) == dfh_norm_journal_response_text(response):
				effective_response = prep_text
			elif not self.adopt_conflict:
				conflict_detail = 'Prepared and delivered response bytes differ'
		return (effective_response, conflict_detail)
	# 2026-12-07 "Implement hook timing log repository and SQLite millisecond timeline adapter": https://github.com/dmitry-ai/harness/issues/562
	# @used-by :meth:`JournalReconciler.__resolve_delivery_timing()`
	def __resolve_sqlite_delivery_timing(self, turn: dict) -> tuple[str | None, float | None]:
		r: tuple[str | None, float | None] = (None, None)
		s_step, c_step = (turn.get('start_step'), turn.get('completion_step'))
		if 'antigravity' == self.native.get('platform') and isinstance(s_step, int) and isinstance(c_step, int):
			from Df.Harness.Perf.AntigravitySqliteTimelineAdapter import AntigravitySqliteTimelineAdapter
			conv_db = AntigravitySqliteTimelineAdapter.resolve_conversation_db(Path(self.native['source_file']) if self.native.get('source_file') else None, self.native.get('conversation_id'), backend_dir=Path(self.native['native_backend']) if self.native.get('native_backend') else None)
			bounds = AntigravitySqliteTimelineAdapter(conv_db).turn_bounds(s_step, c_step) if None is not conv_db else None
			if None is not bounds:
				r = (bounds.get('completed_utc'), bounds.get('duration_s'))
		return r
	# 2026-12-20 "Implement transactional ArtifactBackfillReconciler and journal-backfill-artifacts CLI": https://github.com/dmitry-ai/harness/issues/792
	# @used-by :meth:`JournalReconciler.__resolve_effective_response()`
	def __resolve_unprepared_response(self, value: dict, turn: dict, response: str) -> str:
		dir_fn = self.__ops.get('directory') or dfh_journal_dir
		matched = dfh_matching_group_response(dir_fn(self.root, value['journal']), [req['id'] for req in turn['requests']], response)
		if None is not matched:
			r = matched
		elif turn.get('turn_artifacts'):
			from Df.Harness.Gate.PlanDeliverableSpecification import PlanDeliverableSpecification
			r, emb = PlanDeliverableSpecification.assemble_for_turn(response, turn)
			if emb:
				turn['embedded_artifacts'] = emb
		else:
			r = response
		return r
	# @used-by :meth:`JournalReconciler.run()`
	def __sync_delivered_title(self, results: list[dict]) -> None:
		if any(('delivered' == item.get('status') for item in results)):
			# 2026-12-21 "Implement turn sidecar cleanup with trace dedup and daemon quota client": https://github.com/dmitry-ai/harness/issues/809
			TurnSidecarCleaner.prune_expired_sidecars((self.__ops.get('folder') or dfh_turns_folder)(self.root))
			j_hint = self.journal_directory
			if None is j_hint:
				folder = (self.__ops.get('folder') or dfh_turns_folder)(self.root)
				read_fn = self.__ops.get('read') or dfh_read_meta
				for item in reversed(results):
					st_p = folder / (item['turn_key'] + '.json')
					if st_p.is_file():
						try:
							j_hint = read_fn(st_p).get('journal')
							if j_hint:
								break
						except (OSError, ValueError):
							pass
			dfh_sync_antigravity_conversation_title(self.root, self.native, j_hint, ops=self.__ops)
	# @used-by :meth:`JournalReconciler.__reconcile_turn()`
	def __try_record_turn(self, path: Path, value: dict, turn: dict, response: str, sha: str) -> dict[str, Any]:
		record_fn = self.__ops.get('record') or (lambda r_p, n, t, resp, d, **kw: dfh_record(r_p, n, t, resp, d, ops=self.__ops, **kw))
		conflict_res, recorded, admission_check = (None, None, None)
		try:
			eff_resp, conflict_detail = self.__resolve_effective_response(value, turn, response, sha)
			if None is not conflict_detail:
				conflict_res = self.__record_conflict(path, value, turn, response, conflict_detail)
			else:
				# 2026-12-01 "Retain terminal conflict step reservations as released_conflict for journal-sync adoption": https://github.com/dmitry-ai/harness/issues/501
				extra = {'adopt_conflict': True} if self.adopt_conflict else {}
				recorded, admission_check = record_fn(self.root, self.native, turn, eff_resp, value['journal'], existing=dfh_recorded(value), purpose='observation', **extra)
		except (OSError, ValueError) as exc:
			conflict_res = self.__record_conflict(path, value, turn, response, str(exc), retryable=isinstance(exc, OSError) and (not isinstance(exc, FileNotFoundError)))
		if None is not conflict_res:
			r = conflict_res
		elif 'legacy_proof_gap' == admission_check['status'] and value['status'] in ('delivered', 'conflict'):
			# 2026-12-07 "Implement hook timing log repository and SQLite millisecond timeline adapter": https://github.com/dmitry-ai/harness/issues/562
			r = {'turn_key': value['key'], 'status': value['status'], 'delivery_verified': bool(value.get('delivery', {}).get('verified')), 'journal_steps': recorded['journal_steps'], 'completion_provenance': value.get('delivery', {}).get('completion_provenance'), 'preparation_verified': value.get('delivery', {}).get('preparation_verified', False), 'recovered_after_delivery': value['recovered_after_delivery'], 'exec5_check': value['exec5_check'], 'admission_verification': admission_check, **JournalReconciler.__delivery_timing_fields(value.get('delivery'))}
		else:
			r = self.__complete_turn_delivery(path, value, turn, recorded, sha, admission_check)
		return r
	# @used-by :func:`Df.Harness.lib.completion_commands.dfh_sync()`
	# @used-by :meth:`test_artifact_backfill_reconciler.ArtifactBackfillReconcilerTests.test_01_dry_run_and_live_backfill_prepared_turn_then_journal_sync_delivers()`
	# @used-by :meth:`test_artifact_backfill_reconciler.ArtifactBackfillReconcilerTests.test_03_unprepared_journal_reconciler_packages_turn_artifacts_policy_and_cli_registry()`
	# @used-by :meth:`test_atomic_prepare_and_narrowed_reconcile_m7.AtomicPrepareAndNarrowedReconcileM7Tests.test_narrowed_open_turn_reconciles_safely_and_trims_stale_reservation()`
	# @used-by :meth:`test_deliverable_reconciliation_parity.DeliverableReconciliationParityTests.test_03_journal_reconciler_transitions_prepared_composite_to_delivered_and_detects_tamper()`
	# @used-by :meth:`test_perf_sqlite_and_hook_telemetry.PerfSqliteAndHookTelemetryTests.test_05_journal_reconciler_records_delivery_timing_without_mutating_journal_markdown()`
	# @used-by :meth:`test_perf_sqlite_and_hook_telemetry.PerfSqliteAndHookTelemetryTests.test_07_journal_reconciler_omits_none_delivery_timing_keys_when_timestamps_absent()`
	# @used-by :meth:`test_scope_deferral_dedup_and_terminal_conflict.ScopeDeferralDedupAndTerminalConflictTests.test_02_journal_reconciler_short_circuits_non_retryable_terminal_conflict_idempotently()`
	# @used-by :meth:`test_scope_deferral_dedup_and_terminal_conflict.ScopeDeferralDedupAndTerminalConflictTests.test_03_r2_unclosed_parent_dedup_peer_evidence_and_altered_conflict_bytes()`
	# @used-by :meth:`test_sidecar_gc_and_quota_client.SidecarGcAndQuotaClientTests.test_10_daemon_quota_client_http_exception_and_sidecar_cleaner_delimiter_and_reconciler_ttl()`
	# @used-by :meth:`test_telemetry_digest_writer.TelemetryDigestWriterTests.test_04_two_phase_answer_preparer_and_journal_reconciler_preserve_journal_sha_and_capture_final_planner()`
	# @used-by :meth:`test_turn_completion_auditors.TurnJournalReconcilerTests.test_compacted_status5_steps_single_pass_authorize_and_group_helpers()`
	def run(self) -> dict[str, Any]:
		if not self.native['primary']:
			raise ValueError('A child executor has no primary user journal to synchronize')
		if not any((turn['owned'] for turn in self.native['turns'])):
			raise ValueError('Native conversation has no user turns owned by this project')
		dfh_ensure_project_journal_upgraded(self.root, selected=self.journal_directory)
		eligible = [turn for turn in self.native['turns'] if turn['owned'] and turn['completed'] and (not turn['aborted']) and turn['start_step'] >= self.from_step]
		if not eligible:
			r = {'valid': True, 'conversation_id': self.native['conversation_id'], 'source_file': self.native['source_file'], 'turns': [], 'pending_native_turn': self.native['active_turn_id'], 'private_reasoning_retained': False}
		else:
			results: list[dict] = []
			lock_fn = self.__ops.get('locked') or dfh_locked
			key_fn = self.__ops.get('key') or dfh_turn_key
			with lock_fn(dfh_journal_lock(self.root, ops=self.__ops)):
				for turn in eligible:
					with lock_fn(dfh_turn_lock(self.root, key_fn(self.native, turn), ops=self.__ops)):
						results.append(self.__reconcile_turn(turn))
			self.__sync_delivered_title(results)
			r = {'valid': not any(('conflict' == item['status'] for item in results)), 'conversation_id': self.native['conversation_id'], 'source_file': self.native['source_file'], 'turns': results, 'retryable': any((item.get('retryable') for item in results)), 'pending_native_turn': self.native['active_turn_id'], 'private_reasoning_retained': False}
		return r