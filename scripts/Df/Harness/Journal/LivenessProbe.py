# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Iterable, Mapping, Sequence
from contextlib import closing
from pathlib import Path
from typing import Any
from Df.Harness.lib.journal_records import dfh_completed_request_group_index
from Df.Harness.lib.journal_reservations import dfh_iter_turn_reservations, dfh_prune_stale_reservations_batch
from Df.Harness.lib.runtime_instances import dfh_platform_adapter_name
from Df.Harness.lib.runtime_resolve import dfh_resolve_antigravity_paths
import sqlite3
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
# 2026-12-09 "Implement TurnTelemetryRepository and four-state Antigravity stale reservation pruning": https://github.com/dmitry-ai/harness/issues/641
class LivenessProbe:
	STATE_IDLE_HAS_COMPLETED = 'idle_has_completed_turns'
	STATE_IDLE_NO_COMPLETED = 'idle_no_completed_turns'
	STATE_MISSING_OR_KILLED = 'conversation_missing_or_killed'
	STATE_NOT_IDLE = 'not_idle'
	STATE_RUNNING_LIVE = 'running_live'
	STATE_SUMMARY_DB_UNAVAILABLE = 'summary_db_unavailable'
	__ABANDONED_STATES = frozenset({STATE_IDLE_NO_COMPLETED, STATE_MISSING_OR_KILLED})
	__PROTECTED_SKIP_REASONS = frozenset({'capped', 'conversation_not_idle', 'current_conversation', STATE_SUMMARY_DB_UNAVAILABLE, 'sync_error'})
	# @used-by :func:`agent_tools.journal_integrity._reservation_orphan_reason()`
	# @used-by :func:`agent_tools.journal_liveness.classify_reservation_entry()`
	# @used-by :meth:`Df.Harness.Journal.IntegrityAuditor.IntegrityAuditor.run()`
	# @used-by :meth:`test_df_harness_s11_wave2d_journal_path_cov.DfHarnessS11Wave2dJournalPathCovTests.test_journal_integrity_and_records()`
	# @used-by :meth:`test_turn_telemetry_and_stale_open_pruning.TurnTelemetryAndStaleOpenPruningTests.test_03_four_state_antigravity_liveness_and_is_ag_turn_abandoned_with_liveness_probe()`
	def __init__(self, r_key: str, entry: dict[str, Any], max_existing: int, committed_rids: set[str], by_key: dict[str, dict[str, Any]], max_start_by_cid: dict[str, int], *, require_empty: bool, turn_reason_fn: Any) -> None:
		self.__r_key = r_key
		self.__entry = entry
		self.__max_existing = max_existing
		self.__committed_rids = committed_rids
		self.__by_key = by_key
		self.__max_start_by_cid = max_start_by_cid
		self.__require_empty = require_empty
		self.__turn_reason_fn = turn_reason_fn
	# @used-by :meth:`LivenessProbe.prune_stale_open_reservations()`
	@staticmethod
	def __candidate_skip_map(candidate_skips: Sequence[Mapping[str, Any]] | Mapping[str, str] | None) -> dict[str, str] | None:
		r: dict[str, str] | None = None
		if isinstance(candidate_skips, Mapping):
			r = {str(k): str(v or '') for k, v in candidate_skips.items() if str(k)}
		elif None is not candidate_skips:
			r = {}
			for item in candidate_skips:
				if isinstance(item, Mapping) and str(item.get('turn_key') or ''):
					r[str(item['turn_key'])] = str(item.get('reason') or '')
		return r
	# @used-by :meth:`LivenessProbe.run()`
	def __classify_le_step_entry(self, cid: str, e_steps: list[int], st: dict[str, Any] | None) -> tuple[str | None, dict[str, Any] | None]:
		err, live = (None, None)
		if isinstance(st, dict) and cid and 'open' == st.get('status') and 'antigravity' == dfh_platform_adapter_name(st.get('platform')):
			rec = st.get('native_reconciliation')
			state = self.classify_antigravity_liveness(st, cid) if not (isinstance(rec, dict) and False is rec.get('valid')) else self.STATE_NOT_IDLE
			if self.STATE_RUNNING_LIVE == state:
				live = {'classification': 'active_parallel_reservation', 'conversation_id': cid, 'steps': e_steps, 'turn_key': self.__r_key}
			elif self.STATE_SUMMARY_DB_UNAVAILABLE == state:
				live = {'classification': self.STATE_SUMMARY_DB_UNAVAILABLE, 'conversation_id': cid, 'steps': e_steps, 'turn_key': self.__r_key}
			else:
				err = f'orphaned reservation {self.__r_key} holds steps {e_steps} <= committed max step {self.__max_existing}'
		else:
			err = f'orphaned reservation {self.__r_key} holds steps {e_steps} <= committed max step {self.__max_existing}'
		return (err, live)
	# @used-by :meth:`LivenessProbe.classify_antigravity_liveness()`
	@classmethod
	def __classify_idle_completion(cls, db_path: Path, st: Mapping[str, Any], cid: str) -> str:
		conv_db = db_path.parent / 'conversations' / f'{cid}.db'
		if not conv_db.is_file():
			r = cls.STATE_IDLE_NO_COMPLETED
		else:
			raw_start = st.get('native_start_step')
			start = raw_start if isinstance(raw_start, int) and (not isinstance(raw_start, bool)) else -1
			try:
				with closing(sqlite3.connect(conv_db.resolve().as_uri() + '?mode=ro', uri=True, timeout=5)) as conn:
					hit = conn.execute('SELECT 1 FROM steps WHERE step_type=15 AND status IN (3,5) AND idx>? LIMIT 1', (start,)).fetchone()
				r = cls.STATE_IDLE_HAS_COMPLETED if None is not hit else cls.STATE_IDLE_NO_COMPLETED
			except (OSError, sqlite3.Error):
				r = cls.STATE_SUMMARY_DB_UNAVAILABLE
		return r
	# @used-by :meth:`LivenessProbe.prune_stale_open_reservations()`
	@classmethod
	def __is_stale_open_candidate(cls, entry: Mapping[str, Any], st: dict[str, Any] | None, committed_rids: set[str]) -> bool:
		e_reqs = [rid for rid in (entry.get('request_ids') or ()) if isinstance(rid, str) and rid]
		if any((rid in committed_rids for rid in e_reqs)):
			r = True
		elif isinstance(st, dict) and st.get('status') in ('delivered', 'handed_off'):
			r = True
		elif isinstance(st, dict) and 'open' == st.get('status') and 'antigravity' == dfh_platform_adapter_name(st.get('platform')):
			cid = str(entry.get('conversation_id') or st.get('conversation_id') or '').strip()
			r = bool(cid) and cls.is_ag_turn_abandoned(st, cid)
		else:
			r = False
		return r
	# @used-by :meth:`LivenessProbe.classify_antigravity_liveness()`
	@staticmethod
	def __query_summary_row(db_path: Path, cid: str) -> tuple[bool, tuple[Any, ...] | None]:
		try:
			with closing(sqlite3.connect(db_path.resolve().as_uri() + '?mode=ro', uri=True, timeout=5)) as conn:
				row = conn.execute('SELECT status, not_fully_idle, killed FROM conversation_summaries WHERE conversation_id=?', (cid,)).fetchone()
			r: tuple[bool, tuple[Any, ...] | None] = (True, row)
		except (OSError, sqlite3.Error):
			r = (False, None)
		return r
	# @used-by :meth:`LivenessProbe.prune_stale_open_reservations()`
	@staticmethod
	def __safe_load_turn(turns_dir: Path, turn_key: str, read_fn: Any) -> dict[str, Any] | None:
		fp = turns_dir / f'{turn_key}.json'
		r: dict[str, Any] | None = None
		if fp.is_file():
			try:
				data = read_fn(fp)
				if isinstance(data, dict):
					r = data
			except (OSError, ValueError):
				r = None
		return r
	# @used-by :func:`Df.Harness.lib.journal_integrity_ops.dfh_classify_ag_liveness()`
	# @used-by :func:`Df.Harness.lib.journal_sync_ops._antigravity_summary_is_idle()`
	# @used-by :func:`Df.Harness.lib.journal_sync_ops._native_sync_skip_reason()`
	# @used-by :meth:`LivenessProbe.__classify_le_step_entry()`
	# @used-by :meth:`LivenessProbe.is_ag_turn_abandoned()`
	# @used-by :meth:`LivenessProbe.is_conversation_running_live()`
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
	# @used-by :func:`Df.Harness.lib.journal_integrity_ops.dfh_is_ag_turn_abandoned()`
	# @used-by :meth:`LivenessProbe.__is_stale_open_candidate()`
	@classmethod
	def is_ag_turn_abandoned(cls, st: Mapping[str, Any], cid: str) -> bool:
		return cls.classify_antigravity_liveness(st, cid) in cls.__ABANDONED_STATES
	# @used-by :func:`Df.Harness.lib.journal_integrity_ops.dfh_is_conversation_running_live()`
	@classmethod
	def is_conversation_running_live(cls, r_key: str, entry: Mapping[str, Any], by_key: Mapping[str, Mapping[str, Any]]) -> bool:
		st = by_key.get(r_key)
		cid = str(entry.get('conversation_id') or (st.get('conversation_id') if isinstance(st, Mapping) else '') or '').strip()
		r = False
		if isinstance(st, Mapping) and cid and 'open' == st.get('status'):
			rec = st.get('native_reconciliation')
			if not (isinstance(rec, Mapping) and False is rec.get('valid')) and 'antigravity' == dfh_platform_adapter_name(st.get('platform')):
				r = cls.STATE_RUNNING_LIVE == cls.classify_antigravity_liveness(st, cid)
		return r
	# @used-by :func:`Df.Harness.lib.journal_integrity_ops.dfh_prune_stale_open_reservations()`
	@classmethod
	def prune_stale_open_reservations(cls, root: Path, jdir: Path, *, folder_fn: Any, read_fn: Any, candidate_skips: Sequence[Mapping[str, Any]] | Mapping[str, str] | None=None, exclude_cids: Iterable[str] | None=None) -> list[str]:
		active = dfh_iter_turn_reservations(jdir)
		r: list[str] = []
		if active:
			turns_dir = Path(folder_fn(root))
			committed_rids = set(dfh_completed_request_group_index(jdir))
			skip_map = cls.__candidate_skip_map(candidate_skips)
			excl = {str(c or '').strip().lower() for c in (exclude_cids or ()) if str(c or '').strip()}
			to_prune: dict[str, dict[str, Any]] = {}
			for tk, entry in sorted(active.items()):
				cid_low = str(entry.get('conversation_id') or '').strip().lower()
				if cid_low in excl or (None is not skip_map and (tk not in skip_map or skip_map[tk] in cls.__PROTECTED_SKIP_REASONS)):
					continue
				if cls.__is_stale_open_candidate(entry, cls.__safe_load_turn(turns_dir, tk, read_fn), committed_rids):
					to_prune[tk] = entry
			if to_prune:
				r = dfh_prune_stale_reservations_batch(jdir, to_prune)
		return r
	# @used-by :func:`Df.Harness.lib.journal_integrity_ops.dfh_resolve_ag_summary_db()`
	# @used-by :meth:`LivenessProbe.classify_antigravity_liveness()`
	@staticmethod
	def resolve_ag_summary_db(st: Mapping[str, Any], cid: str) -> Path | None:
		backend_raw = str(st.get('native_backend') or '').strip()
		r: Path | None = None
		if backend_raw:
			cand = Path(backend_raw) / 'conversation_summaries.db'
			r = cand if cand.is_file() else None
		if None is r:
			try:
				cand2 = Path(dfh_resolve_antigravity_paths(backend=backend_raw or None, conversation_id=cid)['conversations_db'])
				r = cand2 if cand2.is_file() else None
			except (OSError, ValueError, KeyError):
				r = None
		return r
	# @used-by :func:`agent_tools.journal_integrity._reservation_orphan_reason()`
	# @used-by :func:`agent_tools.journal_liveness.classify_reservation_entry()`
	# @used-by :meth:`Df.Harness.Journal.IntegrityAuditor.IntegrityAuditor.run()`
	# @used-by :meth:`test_df_harness_s11_wave2d_journal_path_cov.DfHarnessS11Wave2dJournalPathCovTests.test_journal_integrity_and_records()`
	# @used-by :meth:`test_turn_telemetry_and_stale_open_pruning.TurnTelemetryAndStaleOpenPruningTests.test_03_four_state_antigravity_liveness_and_is_ag_turn_abandoned_with_liveness_probe()`
	def run(self) -> tuple[str | None, dict[str, Any] | None]:
		cid = str(self.__entry.get('conversation_id') or '').strip().lower()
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
			err, live = self.__classify_le_step_entry(cid, e_steps, st)
		return (err, live)