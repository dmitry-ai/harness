# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-31
# "Preserve turn step bindings and idle grace in LivenessProbe reservation pruning":
# https://github.com/dmitry-ai/harness/issues/1586
from __future__ import annotations
from collections.abc import Mapping, Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from Df.Core.lib.json_io import df_json_dict_load
import time
# 2026-12-31
# "Preserve turn step bindings and idle grace in LivenessProbe reservation pruning":
# https://github.com/dmitry-ai/harness/issues/1586
class ReservationPreservationPolicy:
	IDLE_ABANDON_GRACE_SECONDS = 21600.0
	__GRACE_GATED_REASONS = frozenset({'idle_no_completed_turns', 'idle_pending_uncompleted'})
	# 2026-12-31
	# "Preserve turn step bindings and idle grace in LivenessProbe reservation pruning":
	# https://github.com/dmitry-ai/harness/issues/1586
	# @used-by :meth:`ReservationPreservationPolicy.__latest_activity_ts()`
	@staticmethod
	def __parse_iso_ts(raw: Any) -> float | None:
		r: float | None = None
		if isinstance(raw, str) and raw.strip():
			norm = raw.strip().replace('Z', '+00:00')
			try:
				dt = datetime.fromisoformat(norm)
				r = (dt.replace(tzinfo=timezone.utc) if None is dt.tzinfo else dt).timestamp()
			except ValueError:
				r = None
		return r
	# 2026-12-31
	# "Preserve turn step bindings and idle grace in LivenessProbe reservation pruning":
	# https://github.com/dmitry-ai/harness/issues/1586
	# @used-by :meth:`ReservationPreservationPolicy.is_idle_abandon_eligible()`
	@classmethod
	def __latest_activity_ts(cls, turns_dir: Path, tk: str, st: Mapping[str, Any] | None) -> float | None:
		vals: list[float] = []
		if isinstance(st, Mapping):
			for key in ('updated_at', 'started_at', 'created_at'):
				if None is not (ts := cls.__parse_iso_ts(st.get(key))):
					vals.append(ts)
			vals.extend(cls.__transcript_mtimes(st))
		fp = turns_dir / f'{tk}.json'
		try:
			if fp.is_file():
				vals.append(fp.stat().st_mtime)
		except OSError:
			pass
		return max(vals) if vals else None
	# 2026-12-31
	# "Preserve turn step bindings and idle grace in LivenessProbe reservation pruning":
	# https://github.com/dmitry-ai/harness/issues/1586
	# @used-by :meth:`ReservationPreservationPolicy.__latest_activity_ts()`
	@staticmethod
	def __transcript_mtimes(st: Mapping[str, Any]) -> list[float]:
		out: list[float] = []
		be, cid = (str(st.get('native_backend') or '').strip(), str(st.get('conversation_id') or '').strip())
		if be and cid:
			logs = Path(be) / 'brain' / cid / '.system_generated/logs'
			for name in ('transcript_full.jsonl', 'transcript.jsonl'):
				try:
					if (p := logs / name).is_file():
						out.append(p.stat().st_mtime)
				except OSError:
					pass
		return out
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
	# 2026-12-31
	# "Preserve turn step bindings and idle grace in LivenessProbe reservation pruning":
	# https://github.com/dmitry-ai/harness/issues/1586
	# @used-by :meth:`Df.Harness.Journal.LivenessProbe.LivenessProbe.__collect_stale_open_candidates()`
	# @used-by :meth:`Df.Harness.Journal.LivenessProbe.LivenessProbe.__collect_unreserved_abandon_skips()`
	@classmethod
	def is_idle_abandon_eligible(cls, turns_dir: Path, tk: str, st: Mapping[str, Any] | None, reason: str | None) -> bool:
		if reason not in cls.__GRACE_GATED_REASONS:
			r = True
		else:
			ts = cls.__latest_activity_ts(turns_dir, tk, st)
			r = True if None is ts else cls.IDLE_ABANDON_GRACE_SECONDS <= time.time() - ts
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