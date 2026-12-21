# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from Df.Core.lib.json_io import df_json_dict_load
# 2026-12-09 "Implement TurnTelemetryRepository and four-state Antigravity stale reservation pruning": https://github.com/dmitry-ai/harness/issues/641
from Df.Harness.Journal.LivenessProbe import LivenessProbe
# 2026-12-02 "Implement one-shot lite lease store and user-authorized CLI commands": https://github.com/dmitry-ai/harness/issues/524
from Df.Harness.lib.hook_runtime_ops import AUX_TURN_SUFFIXES as _TURN_AUX_SUFFIXES
from Df.Harness.lib.journal_core import TURN_RESERVATIONS_FILE, dfh_resolve_journal_dir, dfh_state_dir
# 2026-12-01 "Retain terminal conflict step reservations as released_conflict for journal-sync adoption": https://github.com/dmitry-ai/harness/issues/501
from Df.Harness.lib.journal_records import dfh_completed_request_group_index, dfh_get_existing_step_ids, dfh_step_errors
from Df.Harness.lib.journal_reservations import dfh_is_released_conflict, dfh_iter_turn_reservations, dfh_mark_conflict_reservation_released, dfh_release_turn_steps
import re
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
SEQUENCE_RECOVERY_FILE = 'sequence-recovery.json'
_OTHER_JOB_RE = re.compile('~(\\d{10,})')
# @used-by :func:`dfh_validate_finalize_journal()`
# @used-by :meth:`test_df_harness_s11_wave2d_journal_path_cov.DfHarnessS11Wave2dJournalPathCovTests.test_journal_integrity_and_records()`
def _check_reconciliation_failures(root: Path, cids: set[str]) -> None:
	by_key, _ = dfh_turn_index_for_project(root)
	for st in by_key.values():
		cid = str(st.get('conversation_id') or '').strip().lower()
		rec = st.get('native_reconciliation')
		if (not cids or cid in cids) and isinstance(rec, dict) and False is rec.get('valid'):
			err_text = rec.get('error') or 'unknown'
			raise ValueError(f'Unresolved native_reconciliation error before finalizing: {err_text}')
# @used-by :func:`_eligible_active_turn_keys()`
# @used-by :func:`_is_stale_released_conflict()`
# @used-by :func:`dfh_collect_conversation_journal_steps()`
# @used-by :func:`dfh_finalize_conflict_turn()`
def _committed_turn_steps(st_obj: dict) -> list[int]:
	r: list[int] = []
	for slot in ('prepared', 'journal_record', 'delivery'):
		rec = st_obj.get(slot)
		if isinstance(rec, dict) and isinstance(rec.get('journal_steps'), list):
			r.extend((s for s in rec['journal_steps'] if int is type(s) and 1 <= s))
	return r
# @used-by :func:`dfh_collect_conversation_journal_steps()`
def _eligible_active_turn_keys(cid_turns: list[tuple[str, dict]]) -> tuple[set[str], set[int]]:
	max_start = max((st['native_start_step'] for _, st in cid_turns if isinstance(st.get('native_start_step'), int)), default=-1)
	keys: set[str] = set()
	steps: set[int] = set()
	for t_key, st in cid_turns:
		rec = st.get('native_reconciliation')
		st_start = st['native_start_step'] if isinstance(st.get('native_start_step'), int) else max_start
		if (not _committed_turn_steps(st)) and 'open' == st.get('status') and (not (isinstance(rec, dict) and False is rec.get('valid'))) and st_start >= max_start:
			keys.add(t_key)
			if isinstance(st.get('reserved_journal_steps'), list):
				steps.update((s for s in st['reserved_journal_steps'] if int is type(s) and 1 <= s))
	return (keys, steps)
# @used-by :func:`dfh_collect_conversation_journal_steps()`
# @used-by :meth:`test_opencode_lifecycle_and_liveness.OpenCodeLifecycleAndLivenessTests.test_02_turn_receipt_repository_and_group_steps_for_cid()`
# @used-by :meth:`test_opencode_lifecycle_and_liveness.OpenCodeLifecycleAndLivenessTests.test_07_running_shell_job_mixed_case_steps_unknown_platform_and_scanner_settings()`
def _group_steps_for_cid(jdir: Path, cid: str, iter_groups_fn: Any) -> set[int]:
	steps: set[int] = set()
	# 2026-12-12 "Wire OpenCode into Harness turn completion lifecycle and liveness probing": https://github.com/dmitry-ai/harness/issues/690
	cid_low = str(cid or '').strip().lower()
	req_prefixes, turn_prefixes = ((cid_low + '-', f'opencode:{cid_low}:'), (f'ag-{cid_low}-', f'oc-{cid_low}-'))
	for _, group in iter_groups_fn(jdir, ignore_errors=True):
		rids = group.get('request_ids') or ()
		t_name = str(group.get('turn') or '').lower()
		if any((isinstance(rid, str) and rid.lower().startswith(req_prefixes) for rid in rids)) or t_name.startswith(turn_prefixes):
			steps.update((st for st in (group.get('steps') or ()) if int is type(st) and 1 <= st))
	return steps
# 2026-12-01 "Retain terminal conflict step reservations as released_conflict for journal-sync adoption": https://github.com/dmitry-ai/harness/issues/501
# @used-by :func:`dfh_finalize_conflict_turn()`
# @used-by :func:`dfh_prune_terminal_conflict_reservations()`
def _is_stale_released_conflict(st: dict | None, entry: dict, existing_ids: set[int], committed_rids: set[str], ack_gaps: set[int]) -> bool:
	return (not isinstance(st, dict)) or 'conflict' != st.get('status') or bool(_committed_turn_steps(st)) or bool(set(entry.get('request_ids') or ()) & committed_rids) or bool(set(entry.get('steps') or ()) & (existing_ids | ack_gaps))
# @used-by :func:`_prune_one_conflict_reservation()`
# @used-by :meth:`test_df_harness_s11_wave2d_journal_path_cov.DfHarnessS11Wave2dJournalPathCovTests.test_journal_integrity_and_records()`
def _is_terminal_conflict(st: dict | None, entry: dict, max_existing: int) -> bool:
	r = False
	if isinstance(st, dict) and 'conflict' == st.get('status'):
		delivery = st.get('delivery') if isinstance(st.get('delivery'), dict) else {}
		e_steps = [s for s in (entry.get('steps') or ()) if int is type(s) and 1 <= s]
		r = False is delivery.get('retryable') or bool(delivery.get('conflict_evidence')) or any((s <= max_existing for s in e_steps))
	return r
# @used-by :func:`dfh_collect_conversation_journal_steps()`
# @used-by :func:`dfh_collect_handed_off_conversations()`
# @used-by :func:`dfh_turn_index_for_project()`
def _iter_turn_states(turns_dir: Path, read_fn: Any) -> list[tuple[Path, dict]]:
	r: list[tuple[Path, dict]] = []
	if turns_dir.is_dir():
		for sf in sorted(turns_dir.glob('*.json')):
			if not sf.name.endswith(_TURN_AUX_SUFFIXES):
				try:
					obj = read_fn(sf)
					if isinstance(obj, dict):
						r.append((sf, obj))
				except (OSError, ValueError):
					pass
	return r
# @used-by :func:`dfh_turn_matches_handoff()`
# @used-by :meth:`test_df_harness_s11_wave2d_journal_path_cov.DfHarnessS11Wave2dJournalPathCovTests.test_journal_integrity_and_records()`
def _mentioned_other_job(reqs: list[dict], job_str: str) -> bool:
	target_num = str(job_str or '').lstrip('~').strip()
	r = False
	if target_num:
		for req in reqs:
			if any((num != target_num for num in _OTHER_JOB_RE.findall(str(req.get('text') or '')))):
				r = True
				break
	return r
# 2026-12-01 "Retain terminal conflict step reservations as released_conflict for journal-sync adoption": https://github.com/dmitry-ai/harness/issues/501
# @used-by :func:`dfh_prune_terminal_conflict_reservations()`
def _prune_one_conflict_reservation(jdir: Path, turn_key: str, entry: dict, st: dict | None, max_existing: int, stale: bool) -> bool:
	if dfh_is_released_conflict(entry):
		r = stale and dfh_release_turn_steps(jdir, turn_key)
	else:
		r = _is_terminal_conflict(st, entry, max_existing) and (dfh_release_turn_steps if stale else dfh_mark_conflict_reservation_released)(jdir, turn_key, request_ids=list(entry.get('request_ids') or ()))
	return r
# 2026-12-01 "Retain terminal conflict step reservations as released_conflict for journal-sync adoption": https://github.com/dmitry-ai/harness/issues/501
# @used-by :func:`dfh_prune_overlapping_reservations()`
# @used-by :meth:`test_df_harness_s11_wave2d_journal_path_cov.DfHarnessS11Wave2dJournalPathCovTests.test_journal_integrity_and_records()`
def _subtract_entry_overlap(entry: dict, req_set: set[str], committed_steps: set[int]) -> tuple[dict | None, bool]:
	e_reqs, e_steps = (list(entry.get('request_ids') or ()), list(entry.get('steps') or ()))
	if dfh_is_released_conflict(entry):
		r: tuple[dict | None, bool] = _subtract_released_overlap(entry, e_reqs, e_steps, req_set, committed_steps)
	elif e_reqs and len(e_reqs) == len(e_steps):
		kept = [(rid, st) for rid, st in zip(e_reqs, e_steps) if rid not in req_set and st not in committed_steps]
		r = ({**entry, 'request_ids': [p[0] for p in kept], 'steps': [p[1] for p in kept]} if kept else None, len(kept) != len(e_reqs))
	else:
		kept_reqs, kept_steps = ([rid for rid in e_reqs if rid not in req_set], [st for st in e_steps if st not in committed_steps])
		drop = (not kept_steps) or (bool(e_reqs) and not kept_reqs)
		r = (None if drop else {**entry, 'request_ids': kept_reqs, 'steps': kept_steps}, kept_reqs != e_reqs or kept_steps != e_steps)
	return r
# 2026-12-01 "Retain terminal conflict step reservations as released_conflict for journal-sync adoption": https://github.com/dmitry-ai/harness/issues/501
# @used-by :func:`_subtract_entry_overlap()`
def _subtract_released_overlap(entry: dict, e_reqs: list, e_steps: list, req_set: set[str], committed_steps: set[int]) -> tuple[dict | None, bool]:
	hit = bool((set(e_reqs) & req_set) or (set(e_steps) & committed_steps))
	return (None, True) if hit else (entry, False)
# @used-by :func:`Df.Harness.lib.journal_reservations._valid_candidate_steps()`
# @used-by :func:`dfh_finalize_conflict_turn()`
# @used-by :func:`dfh_missing_contiguous_steps()`
# @used-by :func:`dfh_prune_terminal_conflict_reservations()`
def dfh_acknowledged_sequence_gaps(jdir: Path) -> set[int]:
	data = df_json_dict_load(dfh_state_dir(Path(jdir).resolve()) / SEQUENCE_RECOVERY_FILE)
	r: set[int] = set()
	if isinstance(data, dict) and str(data.get('reason') or data.get('note') or '').strip():
		r = {s for s in (data.get('acknowledged_gaps') or ()) if int is type(s) and 1 <= s}
	return r
# @used-by :func:`dfh_finalize_project_check()`
def dfh_check_project_journal_problems(pp: Any) -> list[dict]:
	from agent_tools.diagnostics import problem
	r: list[dict] = []
	jdir = pp.journal_dir
	if jdir.is_dir():
		missing = dfh_missing_contiguous_steps(jdir, dfh_get_existing_step_ids(jdir))
		if missing:
			nums = ', '.join((str(s) for s in missing))
			r.append(problem('journal.step_gap', pp.rel_to_root(jdir), f'Missing contiguous journal steps: {nums} (recover missing pairs or document {SEQUENCE_RECOVERY_FILE})', file=jdir))
		res_file = dfh_state_dir(jdir) / TURN_RESERVATIONS_FILE
		for msg in dfh_orphaned_reservation_issues(jdir, project_root=pp.root):
			r.append(problem('journal.orphaned_reservation', pp.rel_to_root(res_file), msg, file=res_file))
	return r
# 2026-12-09 "Implement TurnTelemetryRepository and four-state Antigravity stale reservation pruning": https://github.com/dmitry-ai/harness/issues/641
# @used-by :meth:`test_turn_telemetry_and_stale_open_pruning.TurnTelemetryAndStaleOpenPruningTests.test_03_four_state_antigravity_liveness_and_is_ag_turn_abandoned_with_liveness_probe()`
def dfh_classify_ag_liveness(st: dict[str, Any], cid: str) -> str:
	return LivenessProbe.classify_antigravity_liveness(st, cid)
# @used-by :func:`Df.Harness.lib.completion_core.dfh_conversation_journal_steps()`
# @used-by :meth:`test_opencode_lifecycle_and_liveness.OpenCodeLifecycleAndLivenessTests.test_07_running_shell_job_mixed_case_steps_unknown_platform_and_scanner_settings()`
def dfh_collect_conversation_journal_steps(t_dir: Path, jdir: Path, cid: str, *, iter_groups_fn: Any, iter_res_fn: Any, read_fn: Any, same_j_fn: Any) -> list[int]:
	# 2026-12-12 "Wire OpenCode into Harness turn completion lifecycle and liveness probing": https://github.com/dmitry-ai/harness/issues/690
	cid_low = str(cid or '').strip().lower()
	steps = _group_steps_for_cid(jdir, cid_low, iter_groups_fn)
	cid_turns: list[tuple[str, dict]] = []
	for sf, st_obj in _iter_turn_states(t_dir, read_fn):
		if str(st_obj.get('conversation_id') or '').strip().lower() == cid_low and (not st_obj.get('journal') or same_j_fn(st_obj.get('journal'), jdir)):
			cid_turns.append((str(st_obj.get('key') or sf.stem), st_obj))
			steps.update(_committed_turn_steps(st_obj))
	eligible_keys, active_res = _eligible_active_turn_keys(cid_turns)
	steps.update(active_res)
	for r_key, entry in iter_res_fn(jdir).items():
		if str(entry.get('conversation_id') or '').strip().lower() == cid_low and (r_key in eligible_keys or not cid_turns):
			steps.update((s for s in (entry.get('steps') or ()) if int is type(s) and 1 <= s))
	return sorted(steps)
# @used-by :func:`Df.Harness.lib.completion_recovery.dfh_handoff_launcher_turn()`
def dfh_collect_handed_off_conversations(turns_dir: Path, target_p: Path, *, read_fn: Any, same_root_fn: Any) -> set[str]:
	r: set[str] = set()
	for _, st in _iter_turn_states(turns_dir, read_fn):
		if 'handed_off' == st.get('status'):
			dest = st.get('handed_off_to') if isinstance(st.get('handed_off_to'), dict) else {}
			cid = str(st.get('conversation_id') or '').strip().lower()
			if cid and same_root_fn(dest.get('project_root'), target_p):
				r.add(cid)
	return r
# 2026-12-01 "Retain terminal conflict step reservations as released_conflict for journal-sync adoption": https://github.com/dmitry-ai/harness/issues/501
# @used-by :func:`Df.Harness.lib.completion_state.dfh_conflict()`
# @used-by :mod:`agent_tools.journal_sync_all`
def dfh_finalize_conflict_turn(root_p: Path, path: Path, value: dict, turn: dict, *, dir_fn: Any, persist_fn: Any) -> None:
	value.pop('reserved_journal_steps', None)
	persist_fn(path, value)
	if value.get('journal') and value.get('key'):
		jdir, req_ids = (dir_fn(root_p, value['journal']), [req['id'] for req in (turn.get('requests') or ()) if isinstance(req, dict) and req.get('id')])
		entry = dfh_iter_turn_reservations(jdir, include_released=True).get(value['key'])
		stale = bool(_committed_turn_steps(value)) or (None is not entry and _is_stale_released_conflict(value, entry, dfh_get_existing_step_ids(jdir), set(dfh_completed_request_group_index(jdir)), dfh_acknowledged_sequence_gaps(jdir)))
		(dfh_release_turn_steps if stale else dfh_mark_conflict_reservation_released)(jdir, value['key'], request_ids=req_ids)
# @used-by :meth:`Df.Harness.Workflow.HealthAuditor.HealthAuditor.check_project()`
# @used-by :meth:`test_df_harness_s11_wave2d_journal_path_cov.DfHarnessS11Wave2dJournalPathCovTests.test_journal_integrity_and_records()`
def dfh_finalize_project_check(pp: Any, issues: list[dict], default_file: Path) -> dict:
	issues.extend(dfh_check_project_journal_problems(pp))
	for issue in issues:
		if not issue.get('file'):
			issue['file'] = str(default_file)
	return {'issues': issues, 'semantic_truth_verified': False, 'valid': not issues}
# 2026-12-09 "Implement TurnTelemetryRepository and four-state Antigravity stale reservation pruning": https://github.com/dmitry-ai/harness/issues/641
# @used-by :meth:`test_turn_telemetry_and_stale_open_pruning.TurnTelemetryAndStaleOpenPruningTests.test_03_four_state_antigravity_liveness_and_is_ag_turn_abandoned_with_liveness_probe()`
def dfh_is_ag_turn_abandoned(st: dict[str, Any], cid: str) -> bool:
	return LivenessProbe.is_ag_turn_abandoned(st, cid)
# 2026-12-09 "Implement TurnTelemetryRepository and four-state Antigravity stale reservation pruning": https://github.com/dmitry-ai/harness/issues/641
# @used-by :meth:`test_df_harness_s11_wave2d_journal_path_cov.DfHarnessS11Wave2dJournalPathCovTests.test_journal_sync_and_upgrade()`
# @used-by :meth:`test_turn_telemetry_and_stale_open_pruning.TurnTelemetryAndStaleOpenPruningTests.test_03_four_state_antigravity_liveness_and_is_ag_turn_abandoned_with_liveness_probe()`
# @used-by :mod:`agent_tools.journal_liveness`
def dfh_is_conversation_running_live(r_key: str, entry: dict[str, Any], by_key: dict[str, dict[str, Any]]) -> bool:
	return LivenessProbe.is_conversation_running_live(r_key, entry, by_key)
# @used-by :func:`dfh_validate_step_cli()`
# @used-by :meth:`Df.Harness.Project.Rename.PostRenameVerifier.PostRenameVerifier.__collect_journal_errors()`
# @used-by :meth:`test_df_harness_s11_wave2d_journal_path_cov.DfHarnessS11Wave2dJournalPathCovTests.test_journal_integrity_and_records()`
def dfh_journal_validation_errors(jdir: Path, *, project_root: Path | None=None, strict_sequence: bool=False) -> list[str]:
	eff = Path(jdir).resolve()
	r: list[str] = []
	if strict_sequence:
		missing = dfh_missing_contiguous_steps(eff, dfh_get_existing_step_ids(eff))
		if missing:
			nums = ', '.join((str(s) for s in missing))
			r.append(f'Missing contiguous journal steps: {nums} (recover missing pairs or document {SEQUENCE_RECOVERY_FILE})')
		inferred = project_root if None is not project_root else (eff.parent if (eff.parent / '\ua616/data/turns').is_dir() else None)
		r.extend(dfh_orphaned_reservation_issues(eff, project_root=inferred))
	return r
# @used-by :func:`dfh_check_project_journal_problems()`
# @used-by :func:`dfh_journal_validation_errors()`
# @used-by :func:`dfh_validate_finalize_journal()`
# @used-by :meth:`test_df_harness_s11_wave2d_journal_path_cov.DfHarnessS11Wave2dJournalPathCovTests.test_journal_integrity_and_records()`
def dfh_missing_contiguous_steps(jdir: Path, ids: set[int]) -> list[int]:
	return sorted((set(range(1, max(ids) + 1)) - set(ids)) - dfh_acknowledged_sequence_gaps(jdir)) if ids else []
# @used-by :func:`dfh_check_project_journal_problems()`
# @used-by :func:`dfh_journal_validation_errors()`
# @used-by :func:`dfh_validate_finalize_journal()`
# @used-by :meth:`test_conflict_reservation_adopt.ConflictReservationAdoptTests.test_conflict_sync_prune_and_adopt_conflict_preserves_multi_step_reservation()`
def dfh_orphaned_reservation_issues(jdir: Path, *, project_root: Path | None=None, conversation_ids: set[str] | None=None, require_empty_for_cids: bool=False) -> list[str]:
	from Df.Harness.Journal.IntegrityAuditor import IntegrityAuditor
	return IntegrityAuditor(jdir, project_root=project_root, conversation_ids=conversation_ids, require_empty_for_cids=require_empty_for_cids).run()['orphaned']
# 2026-12-12 "Retire superseded and unowned committed prepared turns from pending-sync": https://github.com/dmitry-ai/harness/issues/685
# @used-by :func:`dfh_route_foreign_sync_error()`
# @used-by :func:`dfh_route_foreign_sync_outcome()`
def dfh_prepared_rids_committed(root: Path, st: Mapping[str, Any], journal_directory: Any, turn_key: str, *, require_other_turn: bool) -> bool:
	rids = [req['id'] for req in (st.get('requests') or ()) if isinstance(req, Mapping) and req.get('id')]
	if not rids:
		r = False
	else:
		jdir = dfh_resolve_journal_dir(root, st.get('journal') or journal_directory)
		committed = dfh_completed_request_group_index(jdir)
		r = all((rid in committed and ((not require_other_turn) or committed[rid][0].get('turn') != f'native-{turn_key}') for rid in rids))
	return r
# @used-by :func:`Df.Harness.lib.journal_reservations._prune_other_request_overlaps()`
# @used-by :func:`Df.Harness.lib.journal_reservations.dfh_prune_turn_reservations_locked()`
def dfh_prune_overlapping_reservations(reservations: dict[str, dict], turn_key: str | None, req_set: set[str], committed_steps: set[int]) -> bool:
	changed = False
	if turn_key and turn_key in reservations:
		del reservations[turn_key]
		changed = True
	if req_set or committed_steps:
		for r_key in list(reservations):
			updated, hit = _subtract_entry_overlap(reservations[r_key], req_set, committed_steps)
			if hit:
				changed = True
				if None is updated:
					del reservations[r_key]
				else:
					reservations[r_key] = updated
	return changed
# 2026-12-09 "Implement TurnTelemetryRepository and four-state Antigravity stale reservation pruning": https://github.com/dmitry-ai/harness/issues/641
# @used-by :func:`Df.Harness.lib.journal_sync_ops.dfh_reconcile_foreign_open_reservations()`
# @used-by :meth:`Df.Harness.Journal.OpenTurnSyncer.OpenTurnSyncer.run()`
# @used-by :meth:`test_turn_telemetry_and_stale_open_pruning.TurnTelemetryAndStaleOpenPruningTests.test_04_prune_stale_open_reservations_handles_gt_max_existing_custom_folder_fn_and_codex_protection()`
def dfh_prune_stale_open_reservations(root: Path, jdir: Path, *, folder_fn: Any, read_fn: Any, candidate_skips: Any=None, exclude_cids: Any=None) -> list[str]:
	return LivenessProbe.prune_stale_open_reservations(root, jdir, folder_fn=folder_fn, read_fn=read_fn, candidate_skips=candidate_skips, exclude_cids=exclude_cids)
# 2026-12-01 "Retain terminal conflict step reservations as released_conflict for journal-sync adoption": https://github.com/dmitry-ai/harness/issues/501
# @used-by :func:`Df.Harness.lib.journal_sync_ops.dfh_reconcile_foreign_open_reservations()`
# @used-by :meth:`Df.Harness.Journal.OpenTurnSyncer.OpenTurnSyncer.run()`
# @used-by :meth:`test_addon_observability.AddonObservabilityTests.test_conflict_recording_and_reconciliation_prune_terminal_reservations()`
# @used-by :meth:`test_conflict_reservation_adopt.ConflictReservationAdoptTests.test_conflict_sync_prune_and_adopt_conflict_preserves_multi_step_reservation()`
# @used-by :meth:`test_conflict_reservation_adopt.ConflictReservationAdoptTests.test_stale_released_conflict_pruning_and_acknowledged_gap_rejection()`
def dfh_prune_terminal_conflict_reservations(root: Path, jdir: Path, *, folder_fn: Any, read_fn: Any) -> list[str]:
	pruned: list[str] = []
	all_res = dfh_iter_turn_reservations(jdir, include_released=True)
	if all_res:
		turns_dir, existing_ids = (folder_fn(root), dfh_get_existing_step_ids(jdir))
		max_existing, committed_rids, ack_gaps = (max(existing_ids, default=0), set(dfh_completed_request_group_index(jdir)), dfh_acknowledged_sequence_gaps(jdir))
		for turn_key, entry in sorted(all_res.items()):
			st = df_json_dict_load(turns_dir / f'{turn_key}.json') if (turns_dir / f'{turn_key}.json').is_file() else None
			if _prune_one_conflict_reservation(jdir, turn_key, entry, st, max_existing, _is_stale_released_conflict(st, entry, existing_ids, committed_rids, ack_gaps)):
				pruned.append(turn_key)
	return pruned
# 2026-12-09 "Implement TurnTelemetryRepository and four-state Antigravity stale reservation pruning": https://github.com/dmitry-ai/harness/issues/641
# @used-by :meth:`test_turn_telemetry_and_stale_open_pruning.TurnTelemetryAndStaleOpenPruningTests.test_03_four_state_antigravity_liveness_and_is_ag_turn_abandoned_with_liveness_probe()`
def dfh_resolve_ag_summary_db(st: dict[str, Any], cid: str) -> Path | None:
	return LivenessProbe.resolve_ag_summary_db(st, cid)
# 2026-12-12 "Retire superseded and unowned committed prepared turns from pending-sync": https://github.com/dmitry-ai/harness/issues/685
# @used-by :func:`Df.Harness.lib.journal_sync_ops._try_sync_foreign_entry()`
def dfh_route_foreign_sync_error(root: Path, turn_key: str, cid: str, st: Mapping[str, Any], journal_directory: Any, exc: Exception) -> dict[str, Any]:
	unowned = 'prepared' == st.get('status') and None is st.get('delivery') and 'no user turns owned by this project' in str(exc) and dfh_prepared_rids_committed(root, st, journal_directory, turn_key, require_other_turn=False)
	return {'conversation_id': cid, 'error': str(exc), 'reason': 'unowned_historical_committed' if unowned else 'sync_error', 'turn_key': turn_key}
# 2026-12-12 "Retire superseded and unowned committed prepared turns from pending-sync": https://github.com/dmitry-ai/harness/issues/685
# @used-by :func:`Df.Harness.lib.journal_sync_ops._try_sync_foreign_entry()`
def dfh_route_foreign_sync_outcome(root: Path, turn_key: str, cid: str, st: Mapping[str, Any], journal_directory: Any, res: Any, *, adopt_conflict: bool=False) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
	turns = res.get('turns') or () if isinstance(res, Mapping) else ()
	missing_tk = not any((isinstance(t, Mapping) and turn_key == t.get('turn_key') for t in turns))
	if (not adopt_conflict) and 'prepared' == st.get('status') and None is st.get('delivery') and missing_tk and dfh_prepared_rids_committed(root, st, journal_directory, turn_key, require_other_turn=True):
		r: tuple[dict[str, Any] | None, dict[str, Any] | None] = (None, {'conversation_id': cid, 'reason': 'superseded_prepared_committed', 'turn_key': turn_key})
	else:
		r = LivenessProbe.route_sync_outcome(turn_key, cid, st, res, adopt_conflict=adopt_conflict)
	return r
# @used-by :func:`Df.Harness.lib.completion_commands._begin_live()`
def dfh_sync_begin_turn_state(root: Path, value: dict, native: dict, turn: dict, native_reconciliation: dict | None, *, dir_fn: Any, recorded_fn: Any, reserve_fn: Any) -> None:
	if 'open' == value.get('status') and (not recorded_fn(value)) and (not turn.get('completed')):
		req_ids = [req['id'] for req in (turn.get('requests') or ()) if isinstance(req, dict) and req.get('id')]
		if req_ids:
			value['reserved_journal_steps'] = reserve_fn(dir_fn(root, value['journal']), value['key'], native['conversation_id'], req_ids)
	elif 'reserved_journal_steps' in value and recorded_fn(value):
		value.pop('reserved_journal_steps', None)
	if isinstance(native_reconciliation, dict):
		if False is native_reconciliation.get('valid'):
			value['native_reconciliation'] = native_reconciliation
		elif True is native_reconciliation.get('valid'):
			value.pop('native_reconciliation', None)
# @used-by :func:`_check_reconciliation_failures()`
# @used-by :meth:`Df.Harness.Journal.IntegrityAuditor.IntegrityAuditor.run()`
# @used-by :meth:`test_active_turn_pointer.ActiveTurnPointerTests.test_01_aux_turn_suffixes_and_non_turn_state_suffixes_exclude_active_context()`
# @used-by :meth:`test_compaction_sha256_recovery.CompactionSha256RecoveryTests.test_05_r2_post_allow_digest_isolation_subdir_scanner_exclusion_multi_cp_and_v1_root()`
# @used-by :meth:`test_lite_override_store_and_cli.LiteOverrideStoreAndCliTests.test_all_seven_turn_state_scanners_ignore_lite_and_budget_sidecars()`
# @used-by :meth:`test_stall_circuit_breaker.StallCircuitBreakerTests.test_aux_turn_suffixes_excludes_stall_sidecar_from_turn_scanners()`
# @used-by :meth:`test_turn_budget_pretool_gate.TurnBudgetPreToolGateTests.test_aux_turn_suffixes_excludes_budget_sidecar_from_turn_state_iteration()`
def dfh_turn_index_for_project(project_root: Path | None) -> tuple[dict[str, dict], dict[str, int]]:
	by_key: dict[str, dict] = {}
	max_start: dict[str, int] = {}
	if None is not project_root:
		for sf, obj in _iter_turn_states(Path(project_root) / '\ua616/data/turns', df_json_dict_load):
			t_key = str(obj.get('key') or sf.stem)
			by_key[t_key] = obj
			cid = str(obj.get('conversation_id') or '').strip().lower()
			start = obj.get('native_start_step')
			if cid and isinstance(start, int):
				max_start[cid] = max(start, max_start.get(cid, -1))
	return (by_key, max_start)
# @used-by :func:`Df.Harness.lib.completion_recovery._is_handoff_candidate()`
def dfh_turn_matches_handoff(st: dict, st_cid: str, job_str: str | None, prior_cids: set[str], explicit_fn: Any) -> bool:
	reqs = [x for x in (st.get('requests') or ()) if isinstance(x, dict)]
	if None is job_str or any((explicit_fn(str(x.get('text') or ''), job_str)[0] for x in reqs)):
		r = True
	else:
		r = bool(st_cid and st_cid in prior_cids and (not _mentioned_other_job(reqs, job_str)))
	return r
# @used-by :func:`agent_tools.journal_integrity._reservation_orphan_reason()`
# @used-by :meth:`Df.Harness.Journal.IntegrityAuditor.IntegrityAuditor.run()`
# @used-by :meth:`test_df_harness_s11_wave2d_journal_path_cov.DfHarnessS11Wave2dJournalPathCovTests.test_journal_integrity_and_records()`
# @used-by :meth:`test_turn_telemetry_and_stale_open_pruning.TurnTelemetryAndStaleOpenPruningTests.test_03_four_state_antigravity_liveness_and_is_ag_turn_abandoned_with_liveness_probe()`
def dfh_turn_state_orphan_reason(r_key: str, st: dict, cid: str, max_start_by_cid: dict[str, int]) -> str | None:
	rec, start, st_val = (st.get('native_reconciliation'), st.get('native_start_step'), st.get('status'))
	if 'open' != st_val:
		r: str | None = f'orphaned reservation {r_key} belongs to non-open turn (status={st_val})'
	elif isinstance(rec, dict) and False is rec.get('valid'):
		r = f'orphaned reservation {r_key} belongs to turn with failed native_reconciliation'
	elif cid and isinstance(start, int) and start < max_start_by_cid.get(cid, start):
		r = f'orphaned reservation {r_key} belongs to superseded turn (start_step={start})'
	else:
		r = None
	return r
# @used-by :meth:`Df.Harness.Workflow.FinalizeStageRunner.FinalizeStageRunner.__load_latest_reply()`
# @used-by :meth:`test_df_harness_s11_wave2d_journal_path_cov.DfHarnessS11Wave2dJournalPathCovTests.test_journal_integrity_and_records()`
def dfh_validate_finalize_journal(root: Path, jdir: Path, state: dict) -> set[int]:
	ids = dfh_get_existing_step_ids(jdir)
	if not ids or any((dfh_step_errors(jdir, ident) for ident in ids)):
		raise ValueError('Complete exact req/res journal pairs before finalizing')
	missing = dfh_missing_contiguous_steps(jdir, ids)
	if missing:
		nums = ', '.join((str(s) for s in missing))
		raise ValueError(f'Missing contiguous journal steps before finalizing: {nums} (recover missing pairs or document {SEQUENCE_RECOVERY_FILE})')
	cids = {str(req.get('native_conversation_id') or '').strip().lower() for req in (state.get('requests') or ()) if isinstance(req, dict) and req.get('native_conversation_id')}
	orphans = dfh_orphaned_reservation_issues(jdir, project_root=root, conversation_ids=cids or None, require_empty_for_cids=bool(cids))
	if orphans:
		raise ValueError('; '.join(orphans))
	_check_reconciliation_failures(root, cids)
	return ids
# @used-by :meth:`Df.Harness.Cli.Dispatcher.Dispatcher.__dispatch()`
# @used-by :meth:`test_df_harness_s11_wave2d_journal_path_cov.DfHarnessS11Wave2dJournalPathCovTests.test_journal_integrity_and_records()`
def dfh_validate_step_cli(args: Any) -> str:
	steps = sorted(dfh_get_existing_step_ids(args.dir)) if args.all else [args.step]
	if not steps:
		raise ValueError('No journal steps found')
	errors = [error for step in steps for error in dfh_step_errors(args.dir, step)]
	if args.all and getattr(args, 'strict_sequence', False):
		errors.extend(dfh_journal_validation_errors(args.dir, strict_sequence=True))
	if args.file:
		from agent_tools.links import validate_file
		errors += [e for path in args.file for e in validate_file(path)]
	if errors:
		raise ValueError('\n'.join(errors))
	return f'Checked {len(steps)} journal pairs and {len(args.file)} explicit files; content truth and authorization require review'
