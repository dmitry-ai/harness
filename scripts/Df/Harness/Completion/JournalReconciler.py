# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
# 2027-01-02
# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
# https://github.com/dmitry-ai/harness/issues/1683
from Df.Harness.Gc.RecyclableGcService import RecyclableGcService
# 2027-01-01
# "Preserve active-wait turn boundaries on retryable preparation failures":
# https://github.com/dmitry-ai/harness/issues/1605
from Df.Harness.Hook.SegmentDeferralSpecification import SegmentDeferralSpecification
# 2026-12-27
# "Guard unprepared intermediate segments from conflict release in JournalReconciler":
# https://github.com/dmitry-ai/harness/issues/1073
from Df.Harness.Hook.SubagentChecker import SubagentChecker
# 2026-12-27 "Preserve released conflict steps in titles and delivered partial groups in JournalReconciler": https://github.com/dmitry-ai/harness/issues/1014
from Df.Harness.Journal.ConflictReconcileCompatibility import ConflictReconcileCompatibility
# 2027-01-01
# "Quarantine crash-prone foreign turns via ForeignSyncQuarantine":
# https://github.com/dmitry-ai/harness/issues/1630
from Df.Harness.Journal.ForeignSyncQuarantine import ForeignSyncQuarantine
# 2027-01-01
# "Bound Antigravity TurnScanner foreign sync via IncrementalScanPolicy":
# https://github.com/dmitry-ai/harness/issues/1617
from Df.Harness.Platform.Antigravity.IncrementalScanPolicy import IncrementalScanPolicy
from Df.Harness.lib.completion_core import dfh_hash, dfh_is_default_native_ops, dfh_journal_dir, dfh_journal_lock, dfh_native_scan, dfh_now, dfh_persist, dfh_read_meta, dfh_recorded, dfh_sync_antigravity_conversation_title, dfh_turn_key, dfh_turn_lock, dfh_turns_folder
from Df.Harness.lib.completion_record import dfh_record
from Df.Harness.lib.completion_state import dfh_conflict, dfh_load_turn_state
from Df.Harness.lib.journal_core import dfh_norm_journal_response_text, dfh_resolve_migrated_step_file
from Df.Harness.lib.journal_records import dfh_matching_group_response
from Df.Harness.lib.journal_reservations import dfh_release_turn_steps
from Df.Harness.lib.journal_sync_ops import dfh_resolve_sync_provenance
from Df.Harness.lib.path_resolve import dfh_load_registry
from Df.Harness.lib.path_schema import dfh_canonicalize_root_dir
from Df.Harness.lib.storage import dfh_locked
# 2026-12-27
# "Guard unprepared intermediate segments from conflict release in JournalReconciler":
# https://github.com/dmitry-ai/harness/issues/1073
import json
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
class JournalReconciler:
	# @used-by :func:`Df.Harness.lib.completion_commands.dfh_sync()`
	# @used-by tests/141–160/155.py::T155::t10
	# @used-by tests/221–240/230.py::T230::t11
	# @used-by tests/241–260/243.py::T243::t7
	# @used-by tests/241–260/244.py::T244::t5
	# @used-by tests/241–260/245.py::T245::t4
	# @used-by tests/241–260/247.py::T247::t3
	# @used-by tests/241–260/254.py::T254::t10
	# @used-by tests/41–60/51.py::T51::t16
	# @used-by tests/41–60/51.py::T51::t17
	# @used-by tests/41–60/51.py::T51::t5
	# @used-by tests/41–60/54.py::T54::_run_rec
	# @used-by tests/61–80/64.py::T64::_run_jr
	def __init__(self, root: str | Path, conversation: str | None=None, *, platform: str | None=None, backend: Any=None, from_step: int=0, journal_directory: Any=None, adopt_conflict: bool=False, preloaded_native: dict | None=None, _ops: dict[str, Any] | None=None) -> None:
		if int is not type(from_step) or 0 > from_step:
			raise ValueError('Native from-step must be a nonnegative integer')
		self.__ops = _ops or {}
		self.root = dfh_canonicalize_root_dir(root, dfh_load_registry())
		# 2027-01-01
		# "Bound Antigravity TurnScanner foreign sync via IncrementalScanPolicy":
		# https://github.com/dmitry-ai/harness/issues/1617
		# 2027-01-01
		# "Accelerate TurnScanner delivery scans via runtime memoization":
		# https://github.com/dmitry-ai/harness/issues/1635
		scan_opts = IncrementalScanPolicy.reconciler_scan_options(from_step, self.__ops.get('scan_options'), skip_audits_for_prepared=True)
		scan_ops = {**self.__ops, 'scan_options': scan_opts} if scan_opts else self.__ops
		native_fn = self.__ops.get('native') if (None is not self.__ops.get('native') and (not dfh_is_default_native_ops(self.__ops))) else (lambda r, c, **kw: dfh_native_scan(r, c, ops=scan_ops, **kw))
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
	# 2026-12-27
	# "Guard unprepared intermediate segments from conflict release in JournalReconciler":
	# https://github.com/dmitry-ai/harness/issues/1073
	# @used-by :meth:`JournalReconciler.__reconcile_turn()`
	def __defer_unprepared_segment(self, value: dict, turn: dict) -> bool:
		# 2027-01-01
		# "Preserve active-wait turn boundaries on retryable preparation failures":
		# https://github.com/dmitry-ai/harness/issues/1605
		eligible = 'antigravity' == self.native.get('platform') and (not self.adopt_conflict) and (not value.get('recovered_after_delivery')) and SubagentChecker.is_open_unprepared_turn_state(value) and None is dfh_matching_group_response((self.__ops.get('directory') or dfh_journal_dir)(self.root, value['journal']), [req['id'] for req in turn['requests']], turn['response'])
		return eligible and ConflictReconcileCompatibility.should_defer_unprepared_segment(self.native, value, turn, lambda: self.__has_intra_turn_steps_after(turn))
	# 2026-12-24 "Resolve interim-wait FILE-3 conflict and stale scope_deferral_check entries on interrupted turns": https://github.com/dmitry-ai/harness/issues/900
	# @used-by :meth:`JournalReconciler.__precheck_reconcile_state()`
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
	# 2026-12-27
	# "Guard unprepared intermediate segments from conflict release in JournalReconciler":
	# https://github.com/dmitry-ai/harness/issues/1073
	# @used-by :meth:`JournalReconciler.__defer_unprepared_segment()`
	def __has_intra_turn_steps_after(self, turn: dict) -> bool:
		bound, src, saw, done = (turn.get('final_step') if int is type(turn.get('final_step')) else turn.get('completion_step'), Path(s) if (s := str(self.native.get('source_file') or '').strip()) else None, False, False)
		if None is not src and '.jsonl' == src.suffix.lower() and int is type(bound):
			try:
				with src.open('rb') as fh:
					pos, rem, scanned = (fh.seek(0, 2), b'', 0)
					while 0 < pos and (not done) and 2097152 > scanned:
						nxt = max(0, pos - 16384)
						fh.seek(nxt)
						lines = (fh.read(pos - nxt) + rem).split(b'\n')
						pos, scanned, rem = (nxt, scanned + pos - nxt, lines[0] if 0 < nxt else b'')
						saw, done = self.__scan_tail_chunk(lines[1:] if 0 < nxt else lines, bound, saw)
			except OSError:
				saw = False
		return saw
	# 2026-12-24 "Resolve interim-wait FILE-3 conflict and stale scope_deferral_check entries on interrupted turns": https://github.com/dmitry-ai/harness/issues/900
	# @used-by :meth:`JournalReconciler.__reconcile_turn()`
	def __precheck_reconcile_state(self, path: Path, value: dict, turn: dict, response: str, sha: str) -> dict[str, Any] | None:
		if 'handed_off' == value.get('status'):
			r: dict[str, Any] | None = {'turn_key': value['key'], 'status': 'handed_off', 'handed_off_to': value.get('handed_off_to'), 'delivery_verified': False, 'journal_steps': [], 'recovered_after_delivery': False}
		elif value.get('uncovered_requests') and (not self.adopt_conflict):
			r = self.__record_conflict(path, value, turn, response, 'Prepared answer does not cover newly received native requests')
		# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
		elif ConflictReconcileCompatibility.is_restored_conflict_turn(value):
			r = self.__verify_restored_conflict(path, value, turn, response)
		elif None is not (existing := self.__existing_terminal_conflict(value, turn, sha)):
			r = existing
		else:
			r = None
		return r
	# 2026-12-21 "Implement turn sidecar cleanup with trace dedup and daemon quota client": https://github.com/dmitry-ai/harness/issues/809
	# @used-by :meth:`JournalReconciler.__finalize_delivered_sidecars()`
	def __prune_delivered_checkpoint_recovery(self, key: str) -> None:
		# 2027-01-01
		# "Quarantine crash-prone foreign turns via ForeignSyncQuarantine":
		# https://github.com/dmitry-ai/harness/issues/1630
		# 2027-01-02
		# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
		# https://github.com/dmitry-ai/harness/issues/1683
		folder = (self.__ops.get('folder') or dfh_turns_folder)(self.root)
		RecyclableGcService.dispose_delivered_turn(folder, key)
		ForeignSyncQuarantine.clear(folder, key)
	# 2026-12-27 "Preserve released conflict steps in titles and delivered partial groups in JournalReconciler": https://github.com/dmitry-ai/harness/issues/1014
	# @used-by :meth:`JournalReconciler.run()`
	def __reconcile_eligible(self, eligible: list[dict]) -> tuple[list[dict], list[str]]:
		results, deferred = ([], [])
		lock_fn, key_fn = (self.__ops.get('locked') or dfh_locked, self.__ops.get('key') or dfh_turn_key)
		ctx = {'journal_directory': self.journal_directory, 'ops': self.__ops}
		with lock_fn(dfh_journal_lock(self.root, ops=self.__ops)):
			for turn in eligible:
				eff_turn, suffix_err = ConflictReconcileCompatibility.resolve_delivered_suffix_turn(self.root, self.native, turn, ctx)
				with lock_fn(dfh_turn_lock(self.root, key_fn(self.native, eff_turn), ops=self.__ops)):
					# 2026-12-27
					# "Guard unprepared intermediate segments from conflict release in JournalReconciler":
					# https://github.com/dmitry-ai/harness/issues/1073
					rec = self.__reconcile_turn(eff_turn, suffix_conflict=suffix_err)
					(deferred.append(str(eff_turn.get('turn_id') or '')) if None is rec else results.append(rec))
		return (results, deferred)
	# 2026-12-24 "Resolve interim-wait FILE-3 conflict and stale scope_deferral_check entries on interrupted turns": https://github.com/dmitry-ai/harness/issues/900
	# @used-by :meth:`JournalReconciler.__reconcile_eligible()`
	def __reconcile_turn(self, turn: dict, *, suffix_conflict: str | None=None) -> dict[str, Any] | None:
		state_fn = self.__ops.get('state') or (lambda r, n, t, **kw: dfh_load_turn_state(r, n, t, ops=self.__ops, **kw))
		path, value = state_fn(self.root, self.native, turn, recovered=True, allow_extended=True, journal_directory=self.journal_directory)
		response = turn['response']
		sha = (self.__ops.get('hash') or dfh_hash)(response.encode('utf-8'))
		pre = self.__precheck_reconcile_state(path, value, turn, response, sha)
		# 2026-12-27 "Preserve released conflict steps in titles and delivered partial groups in JournalReconciler": https://github.com/dmitry-ai/harness/issues/1014
		# 2026-12-27
		# "Guard unprepared intermediate segments from conflict release in JournalReconciler":
		# https://github.com/dmitry-ai/harness/issues/1073
		# 2027-01-01
		# "Preserve active-wait turn boundaries on retryable preparation failures":
		# https://github.com/dmitry-ai/harness/issues/1605
		r = pre if None is not pre else (self.__record_conflict(path, value, turn, response, suffix_conflict) if None is not suffix_conflict else None)
		if None is r and (not self.__defer_unprepared_segment(value, turn)):
			r = self.__record_conflict(path, value, turn, response, 'A prior preparation/admission gate failed; recovery cannot grant publication approval') if SegmentDeferralSpecification.is_retryable_prepare_conflict(value, bool(dfh_recorded(value)), self.adopt_conflict) else self.__try_record_turn(path, value, turn, response, sha)
		return r
	# @used-by :meth:`JournalReconciler.__precheck_reconcile_state()`
	# @used-by :meth:`JournalReconciler.__reconcile_turn()`
	# @used-by :meth:`JournalReconciler.__try_record_turn()`
	# @used-by :meth:`JournalReconciler.__verify_restored_conflict()`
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
			# 2027-01-02
			# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
			# https://github.com/dmitry-ai/harness/issues/1683
			RecyclableGcService.prune_expired_turn_sidecars((self.__ops.get('folder') or dfh_turns_folder)(self.root))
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
	# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
	# @used-by :meth:`JournalReconciler.__precheck_reconcile_state()`
	def __verify_restored_conflict(self, path: Path, value: dict, turn: dict, response: str) -> dict[str, Any]:
		ctx = {'journal_directory': self.journal_directory, 'ops': self.__ops}
		try:
			r = ConflictReconcileCompatibility.verify_restored_conflict_turn(self.root, value, turn, ctx)
		except (OSError, UnicodeDecodeError, ValueError) as exc:
			r = self.__record_conflict(path, value, turn, response, str(exc), retryable=isinstance(exc, OSError) and (not isinstance(exc, FileNotFoundError)))
		return r
	# @used-by :func:`Df.Harness.lib.completion_commands.dfh_sync()`
	# @used-by tests/141–160/155.py::T155::t10
	# @used-by tests/221–240/230.py::T230::t11
	# @used-by tests/241–260/243.py::T243::t7
	# @used-by tests/241–260/245.py::T245::t4
	# @used-by tests/241–260/254.py::T254::t10
	# @used-by tests/41–60/51.py::T51::t16
	# @used-by tests/41–60/51.py::T51::t17
	# @used-by tests/41–60/51.py::T51::t5
	# @used-by tests/41–60/54.py::T54::_run_rec
	# @used-by tests/61–80/64.py::T64::_run_jr
	def run(self) -> dict[str, Any]:
		if not self.native['primary']:
			raise ValueError('A child executor has no primary user journal to synchronize')
		# 2027-01-02
		# "Remove dfh_ensure_project_journal_upgraded call sites across completion and workflow modules (Slice A2)":
		# https://github.com/dmitry-ai/harness/issues/1704
		if not any((turn['owned'] for turn in self.native['turns'])):
			raise ValueError('Native conversation has no user turns owned by this project')
		# 2027-01-01
		# "Bound Antigravity TurnScanner foreign sync via IncrementalScanPolicy":
		# https://github.com/dmitry-ai/harness/issues/1617
		eligible = [turn for turn in self.native['turns'] if turn['owned'] and turn['completed'] and (not turn['aborted']) and IncrementalScanPolicy.turn_meets_from_step(turn, self.from_step)]
		if not eligible:
			r = {'valid': True, 'conversation_id': self.native['conversation_id'], 'source_file': self.native['source_file'], 'turns': [], 'pending_native_turn': self.native['active_turn_id'], 'private_reasoning_retained': False}
		else:
			# 2026-12-27 "Preserve released conflict steps in titles and delivered partial groups in JournalReconciler": https://github.com/dmitry-ai/harness/issues/1014
			# 2026-12-27
			# "Guard unprepared intermediate segments from conflict release in JournalReconciler":
			# https://github.com/dmitry-ai/harness/issues/1073
			results, deferred = self.__reconcile_eligible(eligible)
			self.__sync_delivered_title(results)
			pending = self.native['active_turn_id'] or (deferred[-1] if deferred else None)
			r = {'valid': not any(('conflict' == item['status'] for item in results)), 'conversation_id': self.native['conversation_id'], 'source_file': self.native['source_file'], 'turns': results, 'retryable': any((item.get('retryable') for item in results)), 'pending_native_turn': pending, 'private_reasoning_retained': False, **({'deferred_unprepared_turns': deferred} if deferred else {})}
		return r
	# 2026-12-07 "Implement hook timing log repository and SQLite millisecond timeline adapter": https://github.com/dmitry-ai/harness/issues/562
	# @used-by :meth:`JournalReconciler.__complete_turn_delivery()`
	# @used-by :meth:`JournalReconciler.__try_record_turn()`
	@staticmethod
	def __delivery_timing_fields(delivery: dict | None) -> dict[str, Any]:
		d = delivery if isinstance(delivery, dict) else {}
		return {k: d[k] for k in ('delivered_completed_at', 'delivered_duration_s') if None is not d.get(k)}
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
	# 2026-12-27
	# "Guard unprepared intermediate segments from conflict release in JournalReconciler":
	# https://github.com/dmitry-ai/harness/issues/1073
	# @used-by :meth:`JournalReconciler.__has_intra_turn_steps_after()`
	@staticmethod
	def __scan_tail_chunk(chunk: list[bytes], bound: int, saw: bool) -> tuple[bool, bool]:
		done = False
		for raw in reversed(chunk):
			try:
				obj = json.loads(raw.decode('utf-8')) if raw.lstrip().startswith(b'{') else None
			except (UnicodeDecodeError, ValueError):
				continue
			if isinstance(obj, dict) and int is type(obj.get('step_index')):
				if obj['step_index'] <= bound or 'USER_INPUT' == obj.get('type'):
					saw, done = (saw and 'USER_INPUT' != obj.get('type'), True)
					break
				saw = True
		return (saw, done)