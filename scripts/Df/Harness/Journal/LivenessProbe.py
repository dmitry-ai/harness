# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Iterable, Mapping, Sequence
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
# 2026-12-12 "Wire OpenCode into Harness turn completion lifecycle and liveness probing": https://github.com/dmitry-ai/harness/issues/690
from Df.Harness.Journal.OpenCodeLiveness import OpenCodeLiveness
# 2026-12-31
# "Preserve turn step bindings and idle grace in LivenessProbe reservation pruning":
# https://github.com/dmitry-ai/harness/issues/1586
from Df.Harness.Journal.ReservationPreservationPolicy import ReservationPreservationPolicy
from Df.Harness.lib.journal_records import dfh_completed_request_group_index
from Df.Harness.lib.journal_reservations import dfh_iter_turn_reservations, dfh_prune_stale_reservations_batch
from Df.Harness.lib.runtime_instances import dfh_platform_adapter_name
from Df.Harness.lib.runtime_resolve import dfh_resolve_antigravity_paths
from Df.Harness.lib.storage import dfh_locked, dfh_replace_bytes
import json
import os
import sqlite3
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
# 2026-12-09 "Implement TurnTelemetryRepository and four-state Antigravity stale reservation pruning": https://github.com/dmitry-ai/harness/issues/641
# 2026-12-12 "Align LivenessProbe tail completion with TurnScanner and transition abandoned turns": https://github.com/dmitry-ai/harness/issues/684
class LivenessProbe:
	STATE_IDLE_HAS_COMPLETED = 'idle_has_completed_turns'
	STATE_IDLE_NO_COMPLETED = 'idle_no_completed_turns'
	STATE_MISSING_OR_KILLED = 'conversation_missing_or_killed'
	STATE_NOT_IDLE = 'not_idle'
	STATE_RUNNING_LIVE = 'running_live'
	STATE_SUMMARY_DB_UNAVAILABLE = 'summary_db_unavailable'
	# 2027-01-01 "Preserve idle conversation reservations until terminal session deletion":
	# https://github.com/dmitry-ai/harness/issues/1602
	__ABANDONED_STATES = frozenset({STATE_MISSING_OR_KILLED})
	# 2026-12-12 "Wire OpenCode into Harness turn completion lifecycle and liveness probing": https://github.com/dmitry-ai/harness/issues/690
	__LIVENESS_PLATFORMS = frozenset({'antigravity', 'opencode'})
	# 2026-12-12 "Retire superseded and unowned committed prepared turns from pending-sync": https://github.com/dmitry-ai/harness/issues/685
	__PREPARED_ABANDON_REASONS = frozenset({'superseded_prepared_committed', 'unowned_historical_committed'})
	__ABANDONED_SKIP_REASONS = frozenset({STATE_MISSING_OR_KILLED, 'idle_superseded_uncompleted', 'superseded_prepared_committed', 'unowned_historical_committed'})
	__PROTECTED_SKIP_REASONS = frozenset({'capped', 'conversation_not_idle', 'current_conversation', 'idle_pending_uncompleted', STATE_IDLE_NO_COMPLETED, STATE_SUMMARY_DB_UNAVAILABLE, 'sync_error'})
	# @used-by :func:`agent_tools.journal_integrity._reservation_orphan_reason()`
	# @used-by :func:`agent_tools.journal_liveness.classify_reservation_entry()`
	# @used-by :meth:`Df.Harness.Journal.IntegrityAuditor.IntegrityAuditor.run()`
	def __init__(self, r_key: str, entry: dict[str, Any], max_existing: int, committed_rids: set[str], by_key: dict[str, dict[str, Any]], max_start_by_cid: dict[str, int], *, require_empty: bool, turn_reason_fn: Any) -> None:
		# 2027-01-01
		# "Isolate current-turn PreInvocation initialization before foreign reconciliation":
		# https://github.com/dmitry-ai/harness/issues/1615
		self.__r_key, self.__entry, self.__max_existing, self.__committed_rids = (r_key, entry, max_existing, committed_rids)
		self.__by_key, self.__max_start_by_cid, self.__require_empty, self.__turn_reason_fn = (by_key, max_start_by_cid, require_empty, turn_reason_fn)
	# @used-by :meth:`LivenessProbe.run()`
	def __classify_le_step_entry(self, cid: str, e_steps: list[int], st: dict[str, Any] | None) -> tuple[str | None, dict[str, Any] | None]:
		err, live = (f'orphaned reservation {self.__r_key} holds steps {e_steps} <= committed max step {self.__max_existing}', None)
		# 2027-01-01 "Preserve idle conversation reservations until terminal session deletion":
		# https://github.com/dmitry-ai/harness/issues/1602
		if None is not (cls_name := ReservationPreservationPolicy.parallel_classification(st, cid, self.classify_platform_liveness)):
			err, live = (None, {'classification': cls_name, 'conversation_id': cid, 'steps': e_steps, 'turn_key': self.__r_key})
		return (err, live)
	# @used-by :func:`agent_tools.journal_integrity._reservation_orphan_reason()`
	# @used-by :func:`agent_tools.journal_liveness.classify_reservation_entry()`
	# @used-by :meth:`Df.Harness.Journal.IntegrityAuditor.IntegrityAuditor.run()`
	def run(self) -> tuple[str | None, dict[str, Any] | None]:
		# 2026-12-12 "Wire OpenCode into Harness turn completion lifecycle and liveness probing": https://github.com/dmitry-ai/harness/issues/690
		cid_raw = str(self.__entry.get('conversation_id') or '').strip()
		cid = cid_raw.lower()
		e_steps = [s for s in (self.__entry.get('steps') or ()) if int is type(s) and 1 <= s]
		e_reqs = [rid for rid in (self.__entry.get('request_ids') or ()) if isinstance(rid, str) and rid]
		st = self.__by_key.get(self.__r_key)
		err, live = (None, None)
		if self.__require_empty:
			err = f'dangling reservation {self.__r_key} (steps={e_steps}) remains for finalized conversation'
		elif any((rid in self.__committed_rids for rid in e_reqs)):
			err = f'orphaned reservation {self.__r_key} references already-committed request_ids'
		elif isinstance(st, dict) and None is not self.__turn_reason_fn(self.__r_key, st, cid, self.__max_start_by_cid):
			err = self.__turn_reason_fn(self.__r_key, st, cid, self.__max_start_by_cid)
		elif any((s <= self.__max_existing for s in e_steps)):
			err, live = self.__classify_le_step_entry(cid_raw, e_steps, st)
		return (err, live)
	# @used-by :meth:`LivenessProbe.__stale_open_kind()`
	@classmethod
	def __abandoned_open_reason(cls, st: dict[str, Any] | None, cid: str, skip_reason: str | None) -> str | None:
		r: str | None = None
		# 2026-12-12 "Wire OpenCode into Harness turn completion lifecycle and liveness probing": https://github.com/dmitry-ai/harness/issues/690
		if isinstance(st, dict) and 'open' == st.get('status') and dfh_platform_adapter_name(st.get('platform')) in cls.__LIVENESS_PLATFORMS:
			# 2027-01-01 "Preserve idle conversation reservations until terminal session deletion":
			# https://github.com/dmitry-ai/harness/issues/1602
			if 'idle_superseded_uncompleted' == skip_reason:
				r = skip_reason
			elif cid:
				lv = cls.classify_platform_liveness(st, cid)
				r = lv if lv in cls.__ABANDONED_STATES else None
		return r
	# @used-by :meth:`LivenessProbe.prune_stale_open_reservations()`
	@staticmethod
	def __candidate_skip_map(candidate_skips: Sequence[Mapping[str, Any]] | Mapping[str, str] | None) -> dict[str, str] | None:
		if isinstance(candidate_skips, Mapping):
			r: dict[str, str] | None = {str(k): str(v or '') for k, v in candidate_skips.items() if str(k)}
		elif None is not candidate_skips:
			r = {str(it['turn_key']): str(it.get('reason') or '') for it in candidate_skips if isinstance(it, Mapping) and str(it.get('turn_key') or '')}
		else:
			r = None
		return r
	# @used-by :meth:`LivenessProbe.classify_antigravity_liveness()`
	@classmethod
	def __classify_idle_completion(cls, db_path: Path, st: Mapping[str, Any], cid: str) -> str:
		conv_db = db_path.parent / 'conversations' / f'{cid}.db'
		if not conv_db.is_file():
			r = cls.STATE_IDLE_NO_COMPLETED
		else:
			ok, row = cls.__query_tail_step(conv_db)
			if not ok:
				r = cls.STATE_SUMMARY_DB_UNAVAILABLE
			elif None is row or row[0] <= cls.__effective_start_step(st) or 15 != row[1] or row[2] not in (3, 5):
				r = cls.STATE_IDLE_NO_COMPLETED
			else:
				r = cls.__verify_tail_transcript(db_path.parent, cid, int(row[0]))
		return r
	# @used-by :meth:`LivenessProbe.prune_stale_open_reservations()`
	@classmethod
	def __collect_stale_open_candidates(cls, active: Mapping[str, dict[str, Any]], turns_dir: Path, committed_rids: set[str], skip_map: dict[str, str] | None, excl: set[str], read_fn: Any) -> tuple[dict[str, dict[str, Any]], dict[str, str]]:
		to_prune: dict[str, dict[str, Any]] = {}
		abandon_reasons: dict[str, str] = {}
		for tk, entry in sorted(active.items()):
			cid_low = str(entry.get('conversation_id') or '').strip().lower()
			if cid_low in excl or (None is not skip_map and (tk not in skip_map or skip_map[tk] in cls.__PROTECTED_SKIP_REASONS)):
				continue
			st = cls.__safe_load_turn(turns_dir, tk, read_fn)
			kind, reason = cls.__stale_open_kind(entry, st, committed_rids, skip_map.get(tk) if None is not skip_map else None)
			# 2027-01-01 "Preserve idle conversation reservations until terminal session deletion":
			# https://github.com/dmitry-ai/harness/issues/1602
			if None is not kind:
				to_prune[tk] = entry
				if 'abandoned' == kind and None is not reason:
					abandon_reasons[tk] = reason
		return (to_prune, abandon_reasons)
	# @used-by :meth:`LivenessProbe.prune_stale_open_reservations()`
	@classmethod
	def __collect_unreserved_abandon_skips(cls, turns_dir: Path, skip_map: dict[str, str] | None, excl: set[str], read_fn: Any, abandon_reasons: dict[str, str]) -> None:
		for tk, skip_reason in sorted((skip_map or {}).items()):
			if tk in abandon_reasons or skip_reason not in cls.__ABANDONED_SKIP_REASONS:
				continue
			st = cls.__safe_load_turn(turns_dir, tk, read_fn)
			allowed_st = ('open', 'prepared') if skip_reason in cls.__PREPARED_ABANDON_REASONS else ('open',)
			# 2026-12-12 "Wire OpenCode into Harness turn completion lifecycle and liveness probing": https://github.com/dmitry-ai/harness/issues/690
			if isinstance(st, dict) and st.get('status') in allowed_st and dfh_platform_adapter_name(st.get('platform')) in cls.__LIVENESS_PLATFORMS:
				cid_low = str(st.get('conversation_id') or '').strip().lower()
				# 2027-01-01 "Preserve idle conversation reservations until terminal session deletion":
				# https://github.com/dmitry-ai/harness/issues/1602
				if cid_low not in excl:
					abandon_reasons[tk] = skip_reason
	# @used-by :meth:`LivenessProbe.__classify_idle_completion()`
	# @used-by :meth:`LivenessProbe.classify_opencode_liveness()`
	@staticmethod
	def __effective_start_step(st: Mapping[str, Any]) -> int:
		raw_start = st.get('native_start_step')
		starts = [raw_start if int is type(raw_start) else -1]
		for req in st.get('requests') or ():
			if isinstance(req, Mapping) and int is type(req.get('native_step')):
				starts.append(req['native_step'])
		return max(starts)
	# 2027-01-01
	# "Isolate current-turn PreInvocation initialization before foreign reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1615
	# @used-by :meth:`LivenessProbe.prune_dead_open_reservations_fast()`
	@classmethod
	def __is_dead_fast(cls, st: Mapping[str, Any] | None, cid: str) -> bool:
		kind = dfh_platform_adapter_name(st.get('platform')) if isinstance(st, Mapping) and 'open' == st.get('status') and cid else ''
		if 'antigravity' == kind:
			db_p = cls.resolve_ag_summary_db(st, cid)
			ok, row = cls.__query_summary_row(db_p, cid) if None is not db_p and db_p.is_file() else (False, None)
			r = bool(ok and (None is row or bool(row[2])))
		else:
			r = 'opencode' == kind and cls.STATE_MISSING_OR_KILLED == cls.classify_opencode_liveness(st, cid)
		return r
	# @used-by :meth:`LivenessProbe.__mark_turns_abandoned()`
	@classmethod
	def __mark_one_turn_abandoned(cls, turns_dir: Path, tk: str, spec: str | tuple[str, Mapping[str, Any] | None], read_fn: Any) -> None:
		reason, entry = spec if isinstance(spec, tuple) else (spec, None)
		if (fp := turns_dir / f'{tk}.json').is_file():
			with dfh_locked(turns_dir / f'turn-{tk}.lock'):
				cur = cls.__safe_load_turn(turns_dir, tk, read_fn)
				allowed_st = ('open', 'prepared') if reason in cls.__PREPARED_ABANDON_REASONS else ('open',)
				# 2026-12-12 "Wire OpenCode into Harness turn completion lifecycle and liveness probing": https://github.com/dmitry-ai/harness/issues/690
				if isinstance(cur, dict) and cur.get('status') in allowed_st and dfh_platform_adapter_name(cur.get('platform')) in cls.__LIVENESS_PLATFORMS:
					# 2026-12-13 "Clear ActiveTurnPointer on abandoned transitions and fix OpenCode adapter doc path": https://github.com/dmitry-ai/harness/issues/699
					cur.update({'abandoned_at': datetime.now(timezone.utc).isoformat(), 'abandoned_reason': reason, 'status': 'abandoned'})
					# 2026-12-31
					# "Preserve turn step bindings and idle grace in LivenessProbe reservation pruning":
					# https://github.com/dmitry-ai/harness/issues/1586
					ReservationPreservationPolicy.preserve_on_abandon(cur, entry)
					dfh_replace_bytes(fp, (json.dumps(cur, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
					# 2027-01-02
					# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
					# https://github.com/dmitry-ai/harness/issues/1683
					from Df.Harness.Gc.RecyclableGcService import RecyclableGcService
					RecyclableGcService.on_turn_abandoned(turns_dir, str(cur.get('conversation_id') or '').strip(), tk)
	# @used-by :meth:`LivenessProbe.prune_stale_open_reservations()`
	@classmethod
	def __mark_turns_abandoned(cls, turns_dir: Path, abandon_reasons: Mapping[str, Any], read_fn: Any) -> None:
		for tk, reason in sorted(abandon_reasons.items()):
			try:
				cls.__mark_one_turn_abandoned(turns_dir, tk, reason, read_fn)
			except OSError:
				pass
	# 2027-01-01
	# "Isolate current-turn PreInvocation initialization before foreign reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1615
	# @used-by :meth:`LivenessProbe.__query_summary_row()`
	# @used-by :meth:`LivenessProbe.__query_tail_step()`
	@staticmethod
	def __query_ro_one(db_path: Path, sql: str, params: tuple[Any, ...]=()) -> tuple[bool, tuple[Any, ...] | None]:
		try:
			with closing(sqlite3.connect(db_path.resolve().as_uri() + '?mode=ro', uri=True, timeout=5)) as conn:
				row = conn.execute(sql, params).fetchone()
			r: tuple[bool, tuple[Any, ...] | None] = (True, row)
		except (OSError, sqlite3.Error):
			r = (False, None)
		return r
	# @used-by :meth:`LivenessProbe.__is_dead_fast()`
	# @used-by :meth:`LivenessProbe.classify_antigravity_liveness()`
	@staticmethod
	def __query_summary_row(db_path: Path, cid: str) -> tuple[bool, tuple[Any, ...] | None]:
		return LivenessProbe.__query_ro_one(db_path, 'SELECT status, not_fully_idle, killed FROM conversation_summaries WHERE conversation_id=?', (cid,))
	# @used-by :meth:`LivenessProbe.__classify_idle_completion()`
	@staticmethod
	def __query_tail_step(conv_db: Path) -> tuple[bool, tuple[Any, ...] | None]:
		return LivenessProbe.__query_ro_one(conv_db, 'SELECT idx, step_type, status FROM steps ORDER BY idx DESC LIMIT 1')
	# @used-by :meth:`LivenessProbe.__verify_tail_transcript()`
	@staticmethod
	def __read_last_jsonl_obj(tx_path: Path) -> tuple[bool, dict[str, Any] | None]:
		try:
			with open(tx_path, 'rb') as fh:
				pos, buf = (fh.seek(0, os.SEEK_END), bytearray())
				while 0 < pos:
					take = min(8192, pos)
					pos -= take
					fh.seek(pos)
					buf[:0] = fh.read(take)
					trimmed = bytes(buf).rstrip(b' \t\r\n')
					if trimmed and b'\n' in trimmed:
						break
			last_bytes = bytes(buf).rstrip(b' \t\r\n').rsplit(b'\n', 1)[-1]
			obj = json.loads(last_bytes.decode('utf-8')) if last_bytes else None
			r: tuple[bool, dict[str, Any] | None] = (True, obj if isinstance(obj, dict) else None)
		except (OSError, UnicodeDecodeError, ValueError):
			r = (False, None)
		return r
	# @used-by :meth:`LivenessProbe.__collect_stale_open_candidates()`
	# @used-by :meth:`LivenessProbe.__collect_unreserved_abandon_skips()`
	# @used-by :meth:`LivenessProbe.__mark_one_turn_abandoned()`
	# @used-by :meth:`LivenessProbe.prune_dead_open_reservations_fast()`
	@staticmethod
	def __safe_load_turn(turns_dir: Path, turn_key: str, read_fn: Any) -> dict[str, Any] | None:
		fp = turns_dir / f'{turn_key}.json'
		try:
			data = read_fn(fp) if fp.is_file() else None
		except (OSError, ValueError):
			data = None
		return data if isinstance(data, dict) else None
	# @used-by :meth:`LivenessProbe.__collect_stale_open_candidates()`
	@classmethod
	def __stale_open_kind(cls, entry: Mapping[str, Any], st: dict[str, Any] | None, committed_rids: set[str], skip_reason: str | None) -> tuple[str | None, str | None]:
		e_reqs = [rid for rid in (entry.get('request_ids') or ()) if isinstance(rid, str) and rid]
		if any((rid in committed_rids for rid in e_reqs)) or (isinstance(st, dict) and st.get('status') in ('delivered', 'handed_off')):
			r: tuple[str | None, str | None] = ('stale', None)
		else:
			cid = str(entry.get('conversation_id') or (st.get('conversation_id') if isinstance(st, Mapping) else '') or '').strip()
			reason = cls.__abandoned_open_reason(st, cid, skip_reason)
			r = ('abandoned', reason) if None is not reason else (None, None)
		return r
	# @used-by :meth:`LivenessProbe.__classify_idle_completion()`
	@classmethod
	def __verify_tail_transcript(cls, backend_dir: Path, cid: str, tail_idx: int) -> str:
		logs = backend_dir / 'brain' / cid / '.system_generated/logs'
		full_t, comp_t = (logs / 'transcript_full.jsonl', logs / 'transcript.jsonl')
		tx = full_t if full_t.is_file() else (comp_t if comp_t.is_file() else None)
		if None is tx:
			r = cls.STATE_IDLE_HAS_COMPLETED
		else:
			ok, obj = cls.__read_last_jsonl_obj(tx)
			if not ok:
				r = cls.STATE_SUMMARY_DB_UNAVAILABLE
			elif isinstance(obj, dict) and tail_idx == obj.get('step_index') and 'PLANNER_RESPONSE' == obj.get('type') and (not obj.get('tool_calls')) and bool(str(obj.get('content') or '').strip()):
				r = cls.STATE_IDLE_HAS_COMPLETED
			else:
				r = cls.STATE_IDLE_NO_COMPLETED
		return r
	# @used-by :func:`Df.Harness.lib.journal_integrity_ops.dfh_classify_ag_liveness()`
	# @used-by :func:`Df.Harness.lib.journal_sync_ops._antigravity_summary_is_idle()`
	# @used-by :meth:`Df.Harness.Journal.ConflictReconcileCompatibility.ConflictReconcileCompatibility.should_defer_unprepared_segment()`
	# @used-by :meth:`LivenessProbe.classify_platform_liveness()`
	# @used-by :meth:`LivenessProbe.is_ag_turn_abandoned()`
	@classmethod
	def classify_antigravity_liveness(cls, st: Mapping[str, Any], cid: str) -> str:
		db_path = cls.resolve_ag_summary_db(st, cid)
		if None is db_path or (not db_path.is_file()):
			r = cls.STATE_SUMMARY_DB_UNAVAILABLE
		else:
			ok, row = cls.__query_summary_row(db_path, cid)
			if not ok:
				r = cls.STATE_SUMMARY_DB_UNAVAILABLE
			elif None is row or bool(row[2]):
				r = cls.STATE_MISSING_OR_KILLED
			elif 'CASCADE_RUN_STATUS_RUNNING' == row[0]:
				r = cls.STATE_RUNNING_LIVE
			elif 'CASCADE_RUN_STATUS_IDLE' == row[0] and 0 == row[1]:
				r = cls.__classify_idle_completion(db_path, st, cid)
			else:
				r = cls.STATE_NOT_IDLE
		return r
	# 2026-12-12 "Wire OpenCode into Harness turn completion lifecycle and liveness probing": https://github.com/dmitry-ai/harness/issues/690
	# @used-by :meth:`Df.Harness.Arch.OpenCodeCrashVerifier.OpenCodeCrashVerifier.verify_crashed()`
	# @used-by :meth:`LivenessProbe.__is_dead_fast()`
	# @used-by :meth:`LivenessProbe.classify_platform_liveness()`
	@classmethod
	def classify_opencode_liveness(cls, st: Mapping[str, Any], cid: str) -> str:
		return OpenCodeLiveness.classify(st, cid, cls.__effective_start_step(st))
	# 2026-12-12 "Wire OpenCode into Harness turn completion lifecycle and liveness probing": https://github.com/dmitry-ai/harness/issues/690
	# @used-by :func:`Df.Harness.lib.journal_sync_ops._is_native_idle_for_sync()`
	# @used-by :func:`Df.Harness.lib.journal_sync_ops._native_sync_skip_reason()`
	# @used-by :meth:`Df.Harness.Gate.WorktreeIsolationGate.WorktreeIsolationGate.__active_turn_entry()`
	# @used-by :meth:`Df.Harness.Gc.RecyclableGcService.RecyclableGcService.__owner_doc_pinned()`
	# @used-by :meth:`Df.Harness.Git.LandTimeoutEscalationSpecification.LandTimeoutEscalationSpecification.__sibling_owner_is_live()`
	# @used-by :meth:`Df.Harness.Journal.TurnSanitizer.TurnSanitizer.__child_sidecar_stale()`
	# @used-by :meth:`Df.Harness.Journal.TurnSanitizer.TurnSanitizer.__liveness_stale_reason()`
	# @used-by :meth:`LivenessProbe.__abandoned_open_reason()`
	# @used-by :meth:`LivenessProbe.__classify_le_step_entry()`
	# @used-by :meth:`LivenessProbe.is_conversation_running_live()`
	# @used-by :meth:`LivenessProbe.route_sync_outcome()`
	@classmethod
	def classify_platform_liveness(cls, st: Mapping[str, Any], cid: str) -> str:
		fn = {'antigravity': cls.classify_antigravity_liveness, 'opencode': cls.classify_opencode_liveness}.get(dfh_platform_adapter_name(st.get('platform')))
		return fn(st, cid) if None is not fn else cls.STATE_NOT_IDLE
	# @used-by :func:`Df.Harness.lib.journal_integrity_ops.dfh_is_ag_turn_abandoned()`
	@classmethod
	def is_ag_turn_abandoned(cls, st: Mapping[str, Any], cid: str) -> bool:
		return cls.classify_antigravity_liveness(st, cid) in cls.__ABANDONED_STATES
	# @used-by :func:`Df.Harness.lib.journal_integrity_ops.dfh_is_conversation_running_live()`
	@classmethod
	def is_conversation_running_live(cls, r_key: str, entry: Mapping[str, Any], by_key: Mapping[str, Mapping[str, Any]]) -> bool:
		st = by_key.get(r_key)
		cid = str(entry.get('conversation_id') or (st.get('conversation_id') if isinstance(st, Mapping) else '') or '').strip()
		rec = st.get('native_reconciliation') if isinstance(st, Mapping) else None
		ok = isinstance(st, Mapping) and bool(cid) and 'open' == st.get('status') and (not (isinstance(rec, Mapping) and False is rec.get('valid'))) and dfh_platform_adapter_name(st.get('platform')) in cls.__LIVENESS_PLATFORMS
		return ok and cls.STATE_RUNNING_LIVE == cls.classify_platform_liveness(st, cid)
	# 2027-01-01
	# "Isolate current-turn PreInvocation initialization before foreign reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1615
	# @used-by :func:`Df.Harness.lib.journal_sync_ops.dfh_reconcile_current_before_begin()`
	# @used-by tests/221–240/236.py::T236::t16
	@classmethod
	def prune_dead_open_reservations_fast(cls, root: Path, jdir: Path, ctx: Mapping[str, Any]) -> list[str]:
		folder_fn, read_fn, excl = (ctx['folder_fn'], ctx['read_fn'], {str(c or '').strip().lower() for c in (ctx.get('exclude_cids') or ()) if str(c or '').strip()})
		dead = {tk: cls.STATE_MISSING_OR_KILLED for tk, e in sorted(dfh_iter_turn_reservations(jdir).items()) if (cid := str(e.get('conversation_id') or '').strip()) and cid.lower() not in excl and cls.__is_dead_fast(cls.__safe_load_turn(Path(folder_fn(root)), tk, read_fn), cid)}
		return cls.prune_stale_open_reservations(root, jdir, folder_fn=folder_fn, read_fn=read_fn, candidate_skips=dead, exclude_cids=excl) if dead else []
	# @used-by :func:`Df.Harness.lib.journal_integrity_ops.dfh_prune_stale_open_reservations()`
	# @used-by :meth:`LivenessProbe.prune_dead_open_reservations_fast()`
	# @used-by tests/221–240/236.py::T236::t1
	# @used-by tests/221–240/236.py::T236::t12
	# @used-by tests/221–240/236.py::T236::t14
	# @used-by tests/221–240/236.py::T236::t5
	# @used-by tests/221–240/236.py::T236::t6
	# @used-by tests/221–240/236.py::T236::t7
	@classmethod
	def prune_stale_open_reservations(cls, root: Path, jdir: Path, *, folder_fn: Any, read_fn: Any, candidate_skips: Sequence[Mapping[str, Any]] | Mapping[str, str] | None=None, exclude_cids: Iterable[str] | None=None) -> list[str]:
		turns_dir = Path(folder_fn(root))
		skip_map = cls.__candidate_skip_map(candidate_skips)
		excl = {str(c or '').strip().lower() for c in (exclude_cids or ()) if str(c or '').strip()}
		active = dfh_iter_turn_reservations(jdir)
		r: list[str] = []
		abandon_reasons: dict[str, str] = {}
		if active:
			to_prune, abandon_reasons = cls.__collect_stale_open_candidates(active, turns_dir, set(dfh_completed_request_group_index(jdir)), skip_map, excl, read_fn)
			if to_prune:
				r = dfh_prune_stale_reservations_batch(jdir, to_prune)
				# 2027-01-01 "Preserve idle conversation reservations until terminal session deletion":
				# https://github.com/dmitry-ai/harness/issues/1602
				ReservationPreservationPolicy.acknowledge_pruned_turns(jdir, (tk for tk in r if cls.STATE_MISSING_OR_KILLED == abandon_reasons.get(tk)), to_prune, 'Auto-acknowledged interior steps from deleted or killed conversations')
				# 2026-12-31
				# "Preserve turn step bindings and idle grace in LivenessProbe reservation pruning":
				# https://github.com/dmitry-ai/harness/issues/1586
				abandon_reasons = {tk: (reason, to_prune.get(tk)) for tk, reason in abandon_reasons.items() if tk in r}
		cls.__collect_unreserved_abandon_skips(turns_dir, skip_map, excl, read_fn, abandon_reasons)
		if abandon_reasons:
			cls.__mark_turns_abandoned(turns_dir, abandon_reasons, read_fn)
		return r
	# @used-by :func:`Df.Harness.lib.journal_integrity_ops.dfh_resolve_ag_summary_db()`
	# @used-by :meth:`LivenessProbe.__is_dead_fast()`
	# @used-by :meth:`LivenessProbe.classify_antigravity_liveness()`
	@staticmethod
	def resolve_ag_summary_db(st: Mapping[str, Any], cid: str) -> Path | None:
		backend_raw = str(st.get('native_backend') or '').strip()
		cand = Path(backend_raw) / 'conversation_summaries.db' if backend_raw else None
		r: Path | None = cand if None is not cand and cand.is_file() else None
		if None is r:
			try:
				cand2 = Path(dfh_resolve_antigravity_paths(backend=backend_raw or None, conversation_id=cid)['conversations_db'])
				r = cand2 if cand2.is_file() else None
			except (OSError, ValueError, KeyError):
				r = None
		return r
	# 2026-12-12 "Align LivenessProbe tail completion with TurnScanner and transition abandoned turns": https://github.com/dmitry-ai/harness/issues/684
	# @used-by :func:`Df.Harness.lib.journal_integrity_ops.dfh_route_foreign_sync_outcome()`
	@classmethod
	def route_sync_outcome(cls, turn_key: str, cid: str, st: Mapping[str, Any], res: Any, *, adopt_conflict: bool=False) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
		r: tuple[dict[str, Any] | None, dict[str, Any] | None] = ({'conversation_id': cid, 'result': res, 'turn_key': turn_key}, None)
		if isinstance(res, Mapping) and (not res.get('turns')) and res.get('pending_native_turn') and (not adopt_conflict) and 'open' == st.get('status') and dfh_platform_adapter_name(st.get('platform')) in cls.__LIVENESS_PLATFORMS:
			lv = cls.classify_platform_liveness(st, cid)
			if lv in (cls.STATE_IDLE_HAS_COMPLETED, cls.STATE_IDLE_NO_COMPLETED, cls.STATE_MISSING_OR_KILLED):
				same_turn = (not st.get('native_turn_id')) or res.get('pending_native_turn') == st.get('native_turn_id')
				why = 'idle_pending_uncompleted' if same_turn else 'idle_superseded_uncompleted'
				r = (None, {'conversation_id': cid, 'pending_native_turn': res.get('pending_native_turn'), 'reason': why, 'turn_key': turn_key})
		return r