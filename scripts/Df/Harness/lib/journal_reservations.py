# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any
from Df.Harness.lib.journal_core import TURN_RESERVATIONS_FILE, dfh_state_dir
from Df.Harness.lib.storage import dfh_locked, dfh_replace_bytes
import json
# 2026-12-01 "Retain terminal conflict step reservations as released_conflict for journal-sync adoption": https://github.com/dmitry-ai/harness/issues/501
RELEASED_CONFLICT_STATUS = 'released_conflict'
# 2026-12-01 "Retain terminal conflict step reservations as released_conflict for journal-sync adoption": https://github.com/dmitry-ai/harness/issues/501
# @used-by :func:`dfh_reserve_turn_steps()`
# @used-by :func:`dfh_reserved_step_ids()`
# @used-by :func:`dfh_resolve_turn_step_candidates()`
def _active_reserved_steps(reservations: dict[str, dict], *, exclude_key: str | None=None) -> set[int]:
	return {st for k, e in reservations.items() if k != exclude_key and (not dfh_is_released_conflict(e)) for st in (e.get('steps') or ()) if int is type(st) and 1 <= st}
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
# @used-by :func:`dfh_reserve_turn_steps()`
def _assign_reserved_steps(request_ids: list[str], committed_index: dict[str, tuple[dict, int]], existing_ids: set[int], old_map: dict[str, int], other_reserved: set[int]) -> tuple[list[int], bool]:
	assigned: list[int] = []
	assigned_set: set[int] = set()
	all_committed = True
	for rid in request_ids:
		if rid in committed_index:
			st = int(committed_index[rid][1])
		else:
			all_committed = False
			prev = old_map.get(rid)
			if None is not prev and prev not in existing_ids and prev not in other_reserved and prev not in assigned_set:
				st = prev
			else:
				st = max(existing_ids | other_reserved | assigned_set, default=0) + 1
		assigned.append(st)
		assigned_set.add(st)
	return (assigned, all_committed)
# 2026-12-01 "Retain terminal conflict step reservations as released_conflict for journal-sync adoption": https://github.com/dmitry-ai/harness/issues/501
# @used-by :func:`dfh_resolve_turn_step_candidates()`
def _find_candidate_entry(reservations: dict[str, dict], turn_key: str, request_ids: list[str] | None, *, allow_released_conflict: bool) -> tuple[str | None, dict | None]:
	entry = reservations.get(turn_key)
	if isinstance(entry, dict) and (allow_released_conflict or (not dfh_is_released_conflict(entry))):
		r: tuple[str | None, dict | None] = (turn_key, entry)
	elif None is not request_ids:
		hit = next(((k, e) for k, e in reservations.items() if (not dfh_is_released_conflict(e)) and e.get('request_ids') == request_ids), None)
		if None is hit and allow_released_conflict:
			hit = next(((k, e) for k, e in reservations.items() if dfh_is_released_conflict(e) and e.get('request_ids') == request_ids), None)
		r = hit if None is not hit else (None, None)
	else:
		r = (None, None)
	return r
# 2026-12-01 "Retain terminal conflict step reservations as released_conflict for journal-sync adoption": https://github.com/dmitry-ai/harness/issues/501
# @used-by :func:`dfh_mark_conflict_reservation_released()`
def _mark_conflict_in_map(reservations: dict[str, dict], turn_key: str, request_ids: list[str] | None) -> bool:
	req_list = [rid for rid in (request_ids or ()) if isinstance(rid, str) and rid]
	target = turn_key if turn_key in reservations else next((k for k, e in reservations.items() if req_list and (not dfh_is_released_conflict(e)) and e.get('request_ids') == req_list), None)
	changed = False
	if None is not target and (not dfh_is_released_conflict(reservations[target])):
		reservations[target] = {**reservations[target], 'status': RELEASED_CONFLICT_STATUS}
		changed = True
	if req_list and _prune_other_request_overlaps(reservations, target, set(req_list)):
		changed = True
	return changed
# 2026-12-09 "Implement TurnTelemetryRepository and four-state Antigravity stale reservation pruning": https://github.com/dmitry-ai/harness/issues/641
# @used-by :func:`dfh_prune_stale_reservations_batch()`
def _matches_expected_reservation(cur: Any, expected: Any) -> bool:
	return isinstance(cur, dict) and (not dfh_is_released_conflict(cur)) and ((not isinstance(expected, dict)) or (cur.get('steps') == expected.get('steps') and cur.get('conversation_id') == expected.get('conversation_id')))
# 2026-12-01 "Retain terminal conflict step reservations as released_conflict for journal-sync adoption": https://github.com/dmitry-ai/harness/issues/501
# @used-by :func:`dfh_read_turn_reservations()`
def _parse_reservation_map(raw: dict) -> dict[str, dict]:
	out: dict[str, dict] = {}
	for key, entry in raw['reservations'].items():
		if isinstance(key, str) and key.strip() and isinstance(entry, dict):
			steps = [st for st in (entry.get('steps') or ()) if int is type(st) and 1 <= st]
			if steps:
				rids = [str(rid) for rid in (entry.get('request_ids') or ()) if isinstance(rid, str) and rid]
				rec: dict[str, Any] = {'conversation_id': str(entry.get('conversation_id') or ''), 'request_ids': rids, 'steps': steps}
				if RELEASED_CONFLICT_STATUS == entry.get('status'):
					rec['status'] = RELEASED_CONFLICT_STATUS
				out[key] = rec
	return out
# @used-by :func:`dfh_reserve_turn_steps()`
def _persist_reservation_update(eff: Path, reservations: dict[str, dict], turn_key: str, conversation_id: str, request_ids: list[str], assigned: list[int], all_committed: bool, old_entry: dict) -> None:
	if all_committed:
		if turn_key in reservations:
			del reservations[turn_key]
			dfh_write_turn_reservations(eff, reservations)
	else:
		new_entry = {'conversation_id': str(conversation_id or ''), 'request_ids': list(request_ids), 'steps': list(assigned)}
		if old_entry != new_entry:
			reservations[turn_key] = new_entry
			dfh_write_turn_reservations(eff, reservations)
# 2026-12-01 "Retain terminal conflict step reservations as released_conflict for journal-sync adoption": https://github.com/dmitry-ai/harness/issues/501
# @used-by :func:`_mark_conflict_in_map()`
def _prune_other_request_overlaps(reservations: dict[str, dict], keep_key: str | None, req_set: set[str]) -> bool:
	from Df.Harness.lib.journal_integrity_ops import dfh_prune_overlapping_reservations
	others = {k: v for k, v in reservations.items() if k != keep_key}
	r = dfh_prune_overlapping_reservations(others, None, req_set, set())
	if r:
		kept = {keep_key: reservations[keep_key]} if None is not keep_key and keep_key in reservations else {}
		reservations.clear()
		reservations.update(others)
		reservations.update(kept)
	return r
# 2026-12-01 "Retain terminal conflict step reservations as released_conflict for journal-sync adoption": https://github.com/dmitry-ai/harness/issues/501
# @used-by :func:`dfh_resolve_turn_step_candidates()`
def _valid_candidate_steps(directory: Path, cand_entry: dict, request_ids: list[str] | None, req_count: int, blocked_ids: set[int]) -> bool:
	cand_steps = list(cand_entry.get('steps') or ())
	cand_rids = cand_entry.get('request_ids')
	ok_base = bool(cand_steps) and len(cand_steps) == req_count and len(set(cand_steps)) == len(cand_steps) and all((int is type(x) and 1 <= x and x not in blocked_ids for x in cand_steps)) and (None is request_ids or cand_rids == request_ids)
	if ok_base and dfh_is_released_conflict(cand_entry):
		from Df.Harness.lib.journal_integrity_ops import dfh_acknowledged_sequence_gaps
		from Df.Harness.lib.journal_records import dfh_completed_request_group_index
		ack_gaps = dfh_acknowledged_sequence_gaps(directory)
		committed = set(dfh_completed_request_group_index(directory))
		r = not (set(cand_steps) & ack_gaps) and (not (set(cand_rids or ()) & committed))
	else:
		r = ok_base
	return r
# 2026-12-01 "Retain terminal conflict step reservations as released_conflict for journal-sync adoption": https://github.com/dmitry-ai/harness/issues/501
# @used-by :func:`Df.Harness.lib.journal_integrity_ops._prune_one_conflict_reservation()`
# @used-by :func:`Df.Harness.lib.journal_integrity_ops._subtract_entry_overlap()`
# @used-by :func:`_active_reserved_steps()`
# @used-by :func:`_find_candidate_entry()`
# @used-by :func:`_mark_conflict_in_map()`
# @used-by :func:`_matches_expected_reservation()`
# @used-by :func:`_valid_candidate_steps()`
# @used-by :func:`dfh_read_turn_reservations()`
# @used-by :func:`dfh_reserve_turn_steps()`
# @used-by :func:`dfh_trim_turn_reservation()`
def dfh_is_released_conflict(entry: Any) -> bool:
	return isinstance(entry, dict) and RELEASED_CONFLICT_STATUS == entry.get('status')
# 2026-12-01 "Retain terminal conflict step reservations as released_conflict for journal-sync adoption": https://github.com/dmitry-ai/harness/issues/501
# @used-by :func:`Df.Harness.lib.completion_core.dfh_conversation_journal_steps()`
# @used-by :func:`Df.Harness.lib.journal_integrity_ops.dfh_finalize_conflict_turn()`
# @used-by :func:`Df.Harness.lib.journal_integrity_ops.dfh_prune_terminal_conflict_reservations()`
# @used-by :func:`Df.Harness.lib.journal_sync_ops._collect_all_open_candidates()`
# @used-by :func:`Df.Harness.lib.journal_sync_ops.dfh_reconcile_foreign_open_reservations()`
# @used-by :meth:`Df.Harness.Journal.IntegrityAuditor.IntegrityAuditor.run()`
# @used-by :meth:`Df.Harness.Journal.LivenessProbe.LivenessProbe.prune_stale_open_reservations()`
# @used-by :meth:`test_addon_observability.AddonObservabilityTests.test_conflict_recording_and_reconciliation_prune_terminal_reservations()`
# @used-by :meth:`test_conflict_reservation_adopt.ConflictReservationAdoptTests.test_all_open_prune_then_all_open_adopt_conflict_reuses_reserved_steps()`
# @used-by :meth:`test_conflict_reservation_adopt.ConflictReservationAdoptTests.test_cli_journal_sync_conflict_then_adopt_restores_reserved_steps()`
# @used-by :meth:`test_conflict_reservation_adopt.ConflictReservationAdoptTests.test_concurrent_mutators_preserve_unrelated_released_conflict_and_drop_overlapping_wholesale()`
# @used-by :meth:`test_conflict_reservation_adopt.ConflictReservationAdoptTests.test_conflict_sync_prune_and_adopt_conflict_preserves_multi_step_reservation()`
# @used-by :meth:`test_conflict_reservation_adopt.ConflictReservationAdoptTests.test_publisher_and_record_answer_reuse_released_conflict_only_when_free_and_adopting()`
# @used-by :meth:`test_conflict_reservation_adopt.ConflictReservationAdoptTests.test_stale_released_conflict_pruning_and_acknowledged_gap_rejection()`
# @used-by :meth:`test_journal_integrity.JournalIntegrityM4Tests.test_handoff_launcher_turn_cascades_followup_without_job_url_and_clears_reservation()`
# @used-by :meth:`test_journal_integrity.JournalIntegrityM4Tests.test_record_answer_subtracts_overlapping_request_ids_and_excludes_stale_steps_from_title()`
# @used-by :meth:`test_liveness_tail_and_abandoned_turns.LivenessTailAndAbandonedTurnsTests.test_02_foreign_batch_routes_idle_pending_uncompleted_to_pruning_without_starving_later_completed()`
# @used-by :meth:`test_liveness_tail_and_abandoned_turns.LivenessTailAndAbandonedTurnsTests.test_03_open_turn_syncer_transitions_unreserved_and_reserved_abandoned_open_files_preserving_codex_and_prepared()`
# @used-by :meth:`test_service_finalization_exempt_and_sync_all_open.ServiceFinalizationAndSyncAllOpenTests.test_journal_sync_all_open_reconciles_idle_turns_and_honors_adopt_conflict()`
# @used-by :meth:`test_stop_emergency_capture_and_foreign_sync.StopEmergencyCaptureAndForeignSyncTests.test_begin_syncs_idle_open_foreign_reservation_and_skips_conflict_failed_and_running()`
# @used-by :meth:`test_stop_emergency_capture_and_foreign_sync.StopEmergencyCaptureAndForeignSyncTests.test_stop_gate_fail_open_persists_emergency_capture_and_sync_avoids_duplicate()`
# @used-by :meth:`test_turn_telemetry_and_stale_open_pruning.TurnTelemetryAndStaleOpenPruningTests.test_04_prune_stale_open_reservations_handles_gt_max_existing_custom_folder_fn_and_codex_protection()`
# @used-by :meth:`test_turn_telemetry_and_stale_open_pruning.TurnTelemetryAndStaleOpenPruningTests.test_05_foreign_sync_batch_skip_exclusions_and_open_turn_syncer_post_sync_pruning()`
def dfh_iter_turn_reservations(directory: Path, *, include_released: bool=False) -> dict[str, dict]:
	return dfh_read_turn_reservations(directory, include_released=include_released)
# 2026-12-01 "Retain terminal conflict step reservations as released_conflict for journal-sync adoption": https://github.com/dmitry-ai/harness/issues/501
# @used-by :func:`Df.Harness.lib.journal_integrity_ops._prune_one_conflict_reservation()`
# @used-by :func:`Df.Harness.lib.journal_integrity_ops.dfh_finalize_conflict_turn()`
# @used-by :meth:`test_conflict_reservation_adopt.ConflictReservationAdoptTests.test_concurrent_mutators_preserve_unrelated_released_conflict_and_drop_overlapping_wholesale()`
# @used-by :meth:`test_conflict_reservation_adopt.ConflictReservationAdoptTests.test_publisher_and_record_answer_reuse_released_conflict_only_when_free_and_adopting()`
# @used-by :meth:`test_conflict_reservation_adopt.ConflictReservationAdoptTests.test_stale_released_conflict_pruning_and_acknowledged_gap_rejection()`
def dfh_mark_conflict_reservation_released(directory: Path, turn_key: str, *, request_ids: list[str] | None=None) -> bool:
	eff = Path(directory).resolve()
	journal_state = dfh_state_dir(eff)
	r = False
	if (journal_state / TURN_RESERVATIONS_FILE).is_file():
		with dfh_locked(journal_state / 'writer.lock'):
			reservations = dfh_read_turn_reservations(eff, include_released=True)
			r = _mark_conflict_in_map(reservations, turn_key, request_ids)
			if r:
				dfh_write_turn_reservations(eff, reservations)
	return r
# 2026-12-09 "Implement TurnTelemetryRepository and four-state Antigravity stale reservation pruning": https://github.com/dmitry-ai/harness/issues/641
# @used-by :meth:`Df.Harness.Journal.LivenessProbe.LivenessProbe.prune_stale_open_reservations()`
def dfh_prune_stale_reservations_batch(directory: Path, candidates: Mapping[str, dict[str, Any]] | Iterable[str]) -> list[str]:
	eff = Path(directory).resolve()
	journal_state = dfh_state_dir(eff)
	pruned: list[str] = []
	is_map = isinstance(candidates, Mapping)
	keys = list(candidates.keys()) if is_map else [str(k) for k in candidates if k]
	if keys and (journal_state / TURN_RESERVATIONS_FILE).is_file():
		with dfh_locked(journal_state / 'writer.lock'):
			reservations = dfh_read_turn_reservations(eff, include_released=True)
			for tk in keys:
				if _matches_expected_reservation(reservations.get(tk), candidates[tk] if is_map else None):
					del reservations[tk]
					pruned.append(tk)
			if pruned:
				dfh_write_turn_reservations(eff, reservations)
	return sorted(pruned)
# 2026-12-01 "Retain terminal conflict step reservations as released_conflict for journal-sync adoption": https://github.com/dmitry-ai/harness/issues/501
# @used-by :func:`dfh_release_turn_steps()`
# @used-by :meth:`Df.Harness.Journal.Publisher.Publisher.__prune_reservations()`
def dfh_prune_turn_reservations_locked(directory: Path, turn_key: str | None, request_ids: set[str], committed_steps: set[int]) -> bool:
	from Df.Harness.lib.journal_integrity_ops import dfh_prune_overlapping_reservations
	eff = Path(directory).resolve()
	r = False
	if (dfh_state_dir(eff) / TURN_RESERVATIONS_FILE).is_file():
		reservations = dfh_read_turn_reservations(eff, include_released=True)
		r = dfh_prune_overlapping_reservations(reservations, turn_key, request_ids, committed_steps)
		if r:
			dfh_write_turn_reservations(eff, reservations)
	return r
# 2026-12-01 "Retain terminal conflict step reservations as released_conflict for journal-sync adoption": https://github.com/dmitry-ai/harness/issues/501
# @used-by :func:`dfh_iter_turn_reservations()`
# @used-by :func:`dfh_mark_conflict_reservation_released()`
# @used-by :func:`dfh_prune_stale_reservations_batch()`
# @used-by :func:`dfh_prune_turn_reservations_locked()`
# @used-by :func:`dfh_reserve_turn_steps()`
# @used-by :func:`dfh_reserved_step_ids()`
# @used-by :func:`dfh_resolve_turn_step_candidates()`
# @used-by :func:`dfh_trim_turn_reservation()`
# @used-by :func:`test_turn_telemetry_and_stale_open_pruning._write_state_and_res()`
def dfh_read_turn_reservations(directory: Path, *, include_released: bool=False) -> dict[str, dict]:
	res_file = dfh_state_dir(Path(directory).resolve()) / TURN_RESERVATIONS_FILE
	r: dict[str, dict] = {}
	if res_file.is_file():
		try:
			raw = json.loads(res_file.read_bytes().decode('utf-8'))
		except (OSError, UnicodeDecodeError, ValueError):
			raw = None
		if isinstance(raw, dict) and isinstance(raw.get('reservations'), dict):
			parsed = _parse_reservation_map(raw)
			r = parsed if include_released else {k: v for k, v in parsed.items() if not dfh_is_released_conflict(v)}
	return r
# 2026-12-01 "Retain terminal conflict step reservations as released_conflict for journal-sync adoption": https://github.com/dmitry-ai/harness/issues/501
# @used-by :func:`Df.Harness.lib.completion_record._commit_or_verify_journal_group()`
# @used-by :func:`Df.Harness.lib.completion_recovery._handoff_single_turn()`
# @used-by :func:`Df.Harness.lib.hook_stop_ops._persist_emergency_state()`
# @used-by :func:`Df.Harness.lib.journal_integrity_ops._prune_one_conflict_reservation()`
# @used-by :func:`Df.Harness.lib.journal_integrity_ops.dfh_finalize_conflict_turn()`
# @used-by :meth:`Df.Harness.Completion.JournalReconciler.JournalReconciler.__complete_turn_delivery()`
# @used-by :meth:`test_conflict_reservation_adopt.ConflictReservationAdoptTests.test_concurrent_mutators_preserve_unrelated_released_conflict_and_drop_overlapping_wholesale()`
# @used-by :meth:`test_liveness_tail_and_abandoned_turns.LivenessTailAndAbandonedTurnsTests.test_02_foreign_batch_routes_idle_pending_uncompleted_to_pruning_without_starving_later_completed()`
# @used-by :meth:`test_turn_telemetry_and_stale_open_pruning.TurnTelemetryAndStaleOpenPruningTests.test_05_foreign_sync_batch_skip_exclusions_and_open_turn_syncer_post_sync_pruning()`
def dfh_release_turn_steps(directory: Path, turn_key: str, *, request_ids: list[str] | None=None) -> bool:
	eff = Path(directory).resolve()
	journal_state = dfh_state_dir(eff)
	r = False
	if (journal_state / TURN_RESERVATIONS_FILE).is_file():
		with dfh_locked(journal_state / 'writer.lock'):
			r = dfh_prune_turn_reservations_locked(eff, turn_key, set(request_ids or ()), set())
	return r
# 2026-12-01 "Retain terminal conflict step reservations as released_conflict for journal-sync adoption": https://github.com/dmitry-ai/harness/issues/501
# @used-by :func:`Df.Harness.lib.completion_commands._begin_live()`
# @used-by :func:`Df.Harness.lib.completion_record._maybe_prepend_journal_metadata()`
# @used-by :func:`Df.Harness.lib.hook_stop_ops._record_emergency_files()`
# @used-by :meth:`test_addon_observability.AddonObservabilityTests.test_conflict_recording_and_reconciliation_prune_terminal_reservations()`
# @used-by :meth:`test_atomic_prepare_and_narrowed_reconcile_m7.AtomicPrepareAndNarrowedReconcileM7Tests.test_narrowed_open_turn_reconciles_safely_and_trims_stale_reservation()`
# @used-by :meth:`test_conflict_reservation_adopt.ConflictReservationAdoptTests.test_concurrent_mutators_preserve_unrelated_released_conflict_and_drop_overlapping_wholesale()`
# @used-by :meth:`test_conflict_reservation_adopt.ConflictReservationAdoptTests.test_publisher_and_record_answer_reuse_released_conflict_only_when_free_and_adopting()`
# @used-by :meth:`test_conflict_reservation_adopt.ConflictReservationAdoptTests.test_stale_released_conflict_pruning_and_acknowledged_gap_rejection()`
# @used-by :meth:`test_df_harness_s11_wave2d_tail_cov.DfHarnessS11Wave2dTailCovTests.test_narrow_reconciler_trim_tail()`
# @used-by :meth:`test_journal_idle_sync_and_liveness.JournalIdleSyncAndLivenessTests.test_live_running_parallel_reservation_not_orphaned_while_idle_stuck_is_orphaned()`
# @used-by :meth:`test_journal_integrity.JournalIntegrityM4Tests.test_handoff_launcher_turn_cascades_followup_without_job_url_and_clears_reservation()`
# @used-by :meth:`test_journal_integrity.JournalIntegrityM4Tests.test_record_answer_subtracts_overlapping_request_ids_and_excludes_stale_steps_from_title()`
# @used-by :meth:`test_journal_integrity.JournalIntegrityM4Tests.test_validate_step_strict_sequence_and_check_project_detect_gaps_and_orphans()`
# @used-by :meth:`test_opencode_lifecycle_and_liveness.OpenCodeLifecycleAndLivenessTests.test_04_prune_stale_open_reservations_and_mixed_case_run_probe()`
def dfh_reserve_turn_steps(directory: Path, turn_key: str, conversation_id: str, request_ids: list[str]) -> list[int]:
	from Df.Harness.lib.journal_records import dfh_completed_request_group_index, dfh_get_existing_step_ids
	if not isinstance(turn_key, str) or (not turn_key.strip()) or (not isinstance(request_ids, list)) or (not request_ids) or any((not isinstance(x, str) or (not x) for x in request_ids)):
		raise ValueError('Stable turn key and nonempty exact request ID list required for step reservation')
	eff = Path(directory).resolve()
	journal_state = dfh_state_dir(eff)
	journal_state.mkdir(parents=True, exist_ok=True)
	with dfh_locked(journal_state / 'writer.lock'):
		committed_index, existing_ids = (dfh_completed_request_group_index(eff), dfh_get_existing_step_ids(eff))
		reservations = dfh_read_turn_reservations(eff, include_released=True)
		raw_old = reservations.get(turn_key)
		is_rel = dfh_is_released_conflict(raw_old)
		old_entry = raw_old if isinstance(raw_old, dict) and (not is_rel) else {}
		old_map = {rid: st for rid, st in zip(old_entry.get('request_ids') or (), old_entry.get('steps') or ()) if isinstance(rid, str) and int is type(st) and 1 <= st}
		other_reserved = _active_reserved_steps(reservations, exclude_key=turn_key)
		assigned, all_committed = _assign_reserved_steps(request_ids, committed_index, existing_ids, old_map, other_reserved)
		if all_committed or (not is_rel):
			_persist_reservation_update(eff, reservations, turn_key, conversation_id, request_ids, assigned, all_committed, old_entry)
	return assigned
# 2026-12-01 "Retain terminal conflict step reservations as released_conflict for journal-sync adoption": https://github.com/dmitry-ai/harness/issues/501
# @used-by :func:`Df.Harness.lib.journal_records._reserve_and_publish_step()`
# @used-by :meth:`test_df_harness_s11_wave2d_journal_path_cov.DfHarnessS11Wave2dJournalPathCovTests.test_journal_integrity_and_records()`
def dfh_reserved_step_ids(directory: Path, *, exclude_turn: str | None=None) -> set[int]:
	return _active_reserved_steps(dfh_read_turn_reservations(directory), exclude_key=exclude_turn)
# 2026-12-01 "Retain terminal conflict step reservations as released_conflict for journal-sync adoption": https://github.com/dmitry-ai/harness/issues/501
# @used-by :func:`Df.Harness.lib.completion_record._maybe_prepend_journal_metadata()`
# @used-by :meth:`Df.Harness.Journal.Publisher.Publisher.__resolve_steps()`
def dfh_resolve_turn_step_candidates(directory: Path, turn_key: str, request_ids: list[str] | None, *, request_count: int | None=None, allow_released_conflict: bool=False) -> list[int]:
	from Df.Harness.lib.journal_records import dfh_get_existing_step_ids
	eff = Path(directory).resolve()
	req_count = len(request_ids) if None is request_count and None is not request_ids else int(request_count or 0)
	existing_ids = dfh_get_existing_step_ids(eff)
	reservations = dfh_read_turn_reservations(eff, include_released=True)
	matched_key, cand_entry = _find_candidate_entry(reservations, turn_key, request_ids, allow_released_conflict=allow_released_conflict)
	other_active = _active_reserved_steps(reservations, exclude_key=matched_key if None is not matched_key else turn_key)
	blocked_ids = existing_ids | other_active
	if isinstance(cand_entry, dict) and _valid_candidate_steps(eff, cand_entry, request_ids, req_count, blocked_ids):
		r = list(cand_entry['steps'])
	else:
		start = max(blocked_ids, default=0) + 1
		r = list(range(start, start + req_count))
	return r
# 2026-12-01 "Retain terminal conflict step reservations as released_conflict for journal-sync adoption": https://github.com/dmitry-ai/harness/issues/501
# @used-by :meth:`Df.Harness.Completion.NarrowReconciler.NarrowReconciler.__trim_narrowed_reservation()`
def dfh_trim_turn_reservation(directory: Path, turn_key: str, keep_request_ids: list[str]) -> list[int] | None:
	eff = Path(directory).resolve()
	jstate = dfh_state_dir(eff)
	r: list[int] | None = None
	if turn_key and (jstate / TURN_RESERVATIONS_FILE).is_file():
		with dfh_locked(jstate / 'writer.lock'):
			reservations = dfh_read_turn_reservations(eff, include_released=True)
			entry = reservations.get(turn_key)
			if isinstance(entry, dict) and (not dfh_is_released_conflict(entry)):
				pairs = [(rid, st) for rid, st in zip(entry.get('request_ids') or (), entry.get('steps') or ()) if rid in keep_request_ids]
				if not pairs:
					reservations.pop(turn_key, None)
				else:
					reservations[turn_key] = {'conversation_id': entry.get('conversation_id', ''), 'request_ids': [p[0] for p in pairs], 'steps': [p[1] for p in pairs]}
				dfh_write_turn_reservations(eff, reservations)
				r = [p[1] for p in pairs]
	return r
# @used-by :func:`_persist_reservation_update()`
# @used-by :func:`dfh_mark_conflict_reservation_released()`
# @used-by :func:`dfh_prune_stale_reservations_batch()`
# @used-by :func:`dfh_prune_turn_reservations_locked()`
# @used-by :func:`dfh_trim_turn_reservation()`
# @used-by :func:`test_turn_telemetry_and_stale_open_pruning._write_state_and_res()`
def dfh_write_turn_reservations(directory: Path, reservations: dict[str, dict]) -> None:
	eff = Path(directory).resolve()
	res_file = dfh_state_dir(eff) / TURN_RESERVATIONS_FILE
	if not reservations:
		res_file.unlink(missing_ok=True)
	else:
		payload = (json.dumps({'journal': str(eff), 'reservations': reservations, 'version': 1}, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
		same = False
		if res_file.is_file():
			try:
				same = res_file.read_bytes() == payload
			except OSError:
				same = False
		if not same:
			res_file.parent.mkdir(parents=True, exist_ok=True)
			dfh_replace_bytes(res_file, payload)
