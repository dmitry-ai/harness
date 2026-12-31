# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-31
# "Preserve turn step bindings and idle grace in LivenessProbe reservation pruning":
# https://github.com/dmitry-ai/harness/issues/1586
from __future__ import annotations
from collections.abc import Iterable, Mapping, Sequence
from contextlib import closing
from pathlib import Path
from typing import Any
from Df.Core.lib.json_io import df_json_dict_load
from Df.Harness.lib.journal_core import dfh_state_dir
from Df.Harness.lib.runtime_instances import dfh_platform_adapter_name
from Df.Harness.lib.storage import dfh_locked, dfh_replace_bytes
import json
import sqlite3
# 2026-12-31
# "Preserve turn step bindings and idle grace in LivenessProbe reservation pruning":
# https://github.com/dmitry-ai/harness/issues/1586
# 2027-01-01 "Preserve idle conversation reservations until terminal session deletion":
# https://github.com/dmitry-ai/harness/issues/1602
class ReservationPreservationPolicy:
	__LIVENESS_PLATFORMS = frozenset({'antigravity', 'opencode'})
	__LIVE_PARALLEL_STATES = frozenset({'idle_has_completed_turns', 'idle_no_completed_turns', 'not_idle', 'running_live'})
	# 2027-01-01 "Preserve idle conversation reservations until terminal session deletion":
	# https://github.com/dmitry-ai/harness/issues/1602
	# @used-by :meth:`ReservationPreservationPolicy.is_codex_session_alive()`
	@staticmethod
	def __codex_db_has_rollout(be_p: Path, cid: str) -> bool | None:
		dbs = sorted(be_p.glob('state_*.sqlite'))
		r: bool | None = None
		if dbs:
			checked = False
			for db in dbs:
				try:
					with closing(sqlite3.connect(db.resolve().as_uri() + '?mode=ro', uri=True, timeout=5)) as conn:
						row = conn.execute('SELECT rollout_path FROM threads WHERE id=?', (cid,)).fetchone()
					checked = True
					if None is not row and row[0] and Path(str(row[0])).is_file():
						r = True
						break
				except (OSError, sqlite3.Error):
					continue
			if None is r and checked:
				r = False
		return r
	# 2027-01-01 "Preserve idle conversation reservations until terminal session deletion":
	# https://github.com/dmitry-ai/harness/issues/1602
	# @used-by :meth:`ReservationPreservationPolicy.parallel_classification()`
	@classmethod
	def __codex_parallel_class(cls, st: dict[str, Any], cid: str, rec_bad: bool) -> str | None:
		r: str | None = None
		if not rec_bad:
			alive = cls.is_codex_session_alive(st, cid)
			r = 'active_parallel_reservation' if True is alive else ('summary_db_unavailable' if None is alive else None)
		return r
	# 2027-01-01 "Preserve idle conversation reservations until terminal session deletion":
	# https://github.com/dmitry-ai/harness/issues/1602
	# @used-by :meth:`ReservationPreservationPolicy.parallel_classification()`
	@classmethod
	def __liveness_parallel_class(cls, st: dict[str, Any], cid: str, rec_bad: bool, liveness_fn: Any) -> str | None:
		r: str | None = None
		if not rec_bad:
			state = liveness_fn(st, cid)
			r = 'active_parallel_reservation' if state in cls.__LIVE_PARALLEL_STATES else ('summary_db_unavailable' if 'summary_db_unavailable' == state else None)
		return r
	# 2027-01-01 "Preserve idle conversation reservations until terminal session deletion":
	# https://github.com/dmitry-ai/harness/issues/1602
	# @used-by :meth:`ReservationPreservationPolicy.acknowledge_interior_gaps()`
	@staticmethod
	def __persist_gaps_locked(sdir: Path, interior: Sequence[int], reason: str) -> None:
		from Df.Harness.lib.journal_integrity_ops import SEQUENCE_RECOVERY_FILE
		fp = sdir / SEQUENCE_RECOVERY_FILE
		cur = df_json_dict_load(fp) if fp.is_file() else {}
		base = cur if isinstance(cur, dict) else {}
		cur_gaps = {s for s in (base.get('acknowledged_gaps') or ()) if int is type(s) and 1 <= s}
		doc = {**base, 'acknowledged_gaps': sorted(cur_gaps | set(interior)), 'reason': str(base.get('reason') or reason).strip() or reason}
		dfh_replace_bytes(fp, (json.dumps(doc, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
	# 2026-12-31
	# "Preserve turn step bindings and idle grace in LivenessProbe reservation pruning":
	# https://github.com/dmitry-ai/harness/issues/1586
	# @used-by :meth:`ReservationPreservationPolicy.extract_step_map()`
	# @used-by :meth:`ReservationPreservationPolicy.merge_step_map()`
	# @used-by :meth:`ReservationPreservationPolicy.preserve_on_abandon()`
	@staticmethod
	def __zip_valid_pairs(req_ids: Sequence[Any], steps: Sequence[Any]) -> dict[str, int]:
		r: dict[str, int] = {}
		if req_ids and len(req_ids) == len(steps):
			for rid, st in zip(req_ids, steps):
				if isinstance(rid, str) and rid.strip() and int is type(st) and 1 <= st:
					r[rid] = st
		return r
	# 2027-01-01 "Preserve idle conversation reservations until terminal session deletion":
	# https://github.com/dmitry-ai/harness/issues/1602
	# @used-by :meth:`ReservationPreservationPolicy.acknowledge_pruned_turns()`
	# @used-by tests/221–240/236.py::T236::t13
	@classmethod
	def acknowledge_interior_gaps(cls, jdir: Path, steps: Sequence[int], reason: str) -> list[int]:
		from Df.Harness.lib.journal_records import dfh_get_existing_step_ids
		from Df.Harness.lib.journal_reservations import dfh_reserved_step_ids
		eff = Path(jdir).resolve()
		cand = {s for s in steps if int is type(s) and 1 <= s}
		interior: list[int] = []
		if cand:
			sdir = dfh_state_dir(eff)
			sdir.mkdir(parents=True, exist_ok=True)
			with dfh_locked(sdir / 'writer.lock'):
				existing, active = (dfh_get_existing_step_ids(eff), dfh_reserved_step_ids(eff))
				max_bound = max(existing | active, default=0)
				interior = sorted({s for s in cand if s < max_bound and s not in existing and s not in active})
				if interior:
					cls.__persist_gaps_locked(sdir, interior, reason)
		return interior
	# 2027-01-01 "Preserve idle conversation reservations until terminal session deletion":
	# https://github.com/dmitry-ai/harness/issues/1602
	# @used-by :meth:`Df.Harness.Journal.LivenessProbe.LivenessProbe.prune_stale_open_reservations()`
	# @used-by :meth:`Df.Harness.Journal.TurnSanitizer.TurnSanitizer.__process_journal_reservations()`
	@classmethod
	def acknowledge_pruned_turns(cls, jdir: Path, pruned_keys: Iterable[str], to_prune: Mapping[str, Mapping[str, Any]], reason: str) -> list[int]:
		steps = [s for tk in pruned_keys for s in ((to_prune.get(tk) or {}).get('steps') or ())]
		return cls.acknowledge_interior_gaps(jdir, steps, reason) if steps else []
	# 2026-12-31
	# "Preserve turn step bindings and idle grace in LivenessProbe reservation pruning":
	# https://github.com/dmitry-ai/harness/issues/1586
	# @used-by :meth:`ReservationPreservationPolicy.merge_step_map()`
	# @used-by :meth:`ReservationPreservationPolicy.preserve_on_abandon()`
	# @used-by :meth:`ReservationPreservationPolicy.reserve_for_state_path()`
	# @used-by :meth:`ReservationPreservationPolicy.reserve_with_memory()`
	@classmethod
	def extract_step_map(cls, st: Mapping[str, Any] | None) -> dict[str, int]:
		out: dict[str, int] = {}
		if isinstance(st, Mapping):
			raw = st.get('reserved_step_map')
			if isinstance(raw, Mapping):
				for rid, num in raw.items():
					if isinstance(rid, str) and rid.strip() and int is type(num) and 1 <= num:
						out[rid] = num
			req_ids = [req['id'] for req in (st.get('requests') or ()) if isinstance(req, Mapping) and isinstance(req.get('id'), str) and req['id']]
			out.update(cls.__zip_valid_pairs(req_ids, list(st.get('reserved_journal_steps') or ())))
		return out
	# 2027-01-01 "Preserve idle conversation reservations until terminal session deletion":
	# https://github.com/dmitry-ai/harness/issues/1602
	# @used-by :func:`Df.Harness.lib.journal_integrity_ops.dfh_validate_finalize_journal()`
	@staticmethod
	def foreign_parallel_steps(root: Path, jdir: Path, exclude_cids: set[str]) -> set[int]:
		from Df.Harness.Journal.IntegrityAuditor import IntegrityAuditor
		audit = IntegrityAuditor(jdir, project_root=root).run()
		return {s for item in audit['active_parallel'] if 'active_parallel_reservation' == item.get('classification') and str(item.get('conversation_id') or '').strip().lower() not in exclude_cids for s in item.get('steps', ())}
	# 2027-01-01 "Preserve idle conversation reservations until terminal session deletion":
	# https://github.com/dmitry-ai/harness/issues/1602
	# @used-by :meth:`Df.Harness.Journal.TurnSanitizer.TurnSanitizer.__stale_turn_reason()`
	# @used-by :meth:`ReservationPreservationPolicy.__codex_parallel_class()`
	# @used-by tests/221–240/236.py::T236::t9
	@classmethod
	def is_codex_session_alive(cls, st: Mapping[str, Any], cid: str) -> bool | None:
		be = str(st.get('native_backend') or '').strip()
		if (not be) or (not cid) or (not (be_p := Path(be)).is_dir()):
			r: bool | None = None
		else:
			db_hit = cls.__codex_db_has_rollout(be_p, cid)
			if None is not db_hit:
				r = db_hit
			elif (sess := be_p / 'sessions').is_dir():
				r = any((p.is_file() for p in sess.rglob(f'*{cid}*.jsonl')))
			else:
				r = None
		return r
	# 2026-12-31
	# "Preserve turn step bindings and idle grace in LivenessProbe reservation pruning":
	# https://github.com/dmitry-ai/harness/issues/1586
	# @used-by :meth:`ReservationPreservationPolicy.reserve_with_memory()`
	@classmethod
	def merge_step_map(cls, st: dict[str, Any], req_ids: Sequence[str], steps: Sequence[int]) -> dict[str, int]:
		merged = cls.extract_step_map(st)
		merged.update(cls.__zip_valid_pairs(req_ids, steps))
		if merged:
			st['reserved_step_map'] = merged
		return merged
	# 2027-01-01 "Preserve idle conversation reservations until terminal session deletion":
	# https://github.com/dmitry-ai/harness/issues/1602
	# @used-by :meth:`Df.Harness.Journal.LivenessProbe.LivenessProbe.__classify_le_step_entry()`
	# @used-by tests/221–240/236.py::T236::t13
	# @used-by tests/221–240/236.py::T236::t9
	@classmethod
	def parallel_classification(cls, st: dict[str, Any] | None, cid: str, liveness_fn: Any) -> str | None:
		r: str | None = None
		if isinstance(st, dict) and cid and 'open' == st.get('status'):
			plat = dfh_platform_adapter_name(st.get('platform'))
			rec = st.get('native_reconciliation')
			rec_bad = isinstance(rec, dict) and False is rec.get('valid')
			if plat in cls.__LIVENESS_PLATFORMS:
				r = cls.__liveness_parallel_class(st, cid, rec_bad, liveness_fn)
			elif 'codex' == plat:
				r = cls.__codex_parallel_class(st, cid, rec_bad)
		return r
	# 2026-12-31
	# "Preserve turn step bindings and idle grace in LivenessProbe reservation pruning":
	# https://github.com/dmitry-ai/harness/issues/1586
	# @used-by :meth:`Df.Harness.Journal.LivenessProbe.LivenessProbe.__mark_one_turn_abandoned()`
	# @used-by :meth:`Df.Harness.Journal.TurnSanitizer.TurnSanitizer.__abandon_turn()`
	@classmethod
	def preserve_on_abandon(cls, st: dict[str, Any], entry: Mapping[str, Any] | None=None) -> None:
		merged = cls.extract_step_map(st)
		if isinstance(entry, Mapping):
			merged.update(cls.__zip_valid_pairs(list(entry.get('request_ids') or ()), list(entry.get('steps') or ())))
		if merged:
			st['reserved_step_map'] = merged
		st.pop('reserved_journal_steps', None)
	# 2026-12-31
	# "Preserve turn step bindings and idle grace in LivenessProbe reservation pruning":
	# https://github.com/dmitry-ai/harness/issues/1586
	# @used-by :func:`Df.Harness.lib.completion_record._maybe_prepend_journal_metadata()`
	# @used-by :func:`Df.Harness.lib.hook_stop_ops._record_emergency_files()`
	# @used-by :meth:`Df.Harness.Hook.FreestyleCapturer.FreestyleCapturer.__publish_files()`
	# @used-by tests/221–240/236.py::T236::t11
	# @used-by tests/221–240/236.py::T236::t6
	@classmethod
	def reserve_for_state_path(cls, jdir: Path, turn_key: str, state_path: Path, spec: Mapping[str, Any]) -> list[int]:
		from Df.Harness.lib.journal_reservations import dfh_reserve_turn_steps_with_prior
		st = df_json_dict_load(state_path) if state_path.is_file() else None
		prior = cls.extract_step_map(st)
		return dfh_reserve_turn_steps_with_prior(jdir, turn_key, {'conversation_id': str(spec['cid']), 'prior_step_map': prior, 'request_ids': list(spec['req_ids'])})
	# 2026-12-31
	# "Preserve turn step bindings and idle grace in LivenessProbe reservation pruning":
	# https://github.com/dmitry-ai/harness/issues/1586
	# @used-by :func:`Df.Harness.lib.journal_integrity_ops.dfh_sync_begin_turn_state()`
	@classmethod
	def reserve_with_memory(cls, jdir: Path, value: dict[str, Any], spec: Mapping[str, Any]) -> list[int]:
		from Df.Harness.lib.journal_reservations import dfh_reserve_turn_steps, dfh_reserve_turn_steps_with_prior
		cid, req_ids, reserve_fn = (str(spec['cid']), list(spec['req_ids']), spec['reserve_fn'])
		prior = cls.extract_step_map(value)
		if prior and reserve_fn is dfh_reserve_turn_steps:
			assigned = dfh_reserve_turn_steps_with_prior(jdir, value['key'], {'conversation_id': cid, 'prior_step_map': prior, 'request_ids': req_ids})
		else:
			assigned = reserve_fn(jdir, value['key'], cid, req_ids)
		cls.merge_step_map(value, req_ids, assigned)
		return assigned