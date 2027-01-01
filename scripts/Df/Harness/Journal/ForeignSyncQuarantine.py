# 2027-01-01 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from typing import Any
from Df.Core.lib.json_io import df_json_dict_load
from Df.Harness.lib.storage import dfh_replace_bytes
import json
import os
import re
import time
_INTERACTIVE_DEADLINE: ContextVar[float | None] = ContextVar('dfh_foreign_interactive_deadline', default=None)
# 2027-01-01
# "Quarantine crash-prone foreign turns via ForeignSyncQuarantine":
# https://github.com/dmitry-ai/harness/issues/1630
class ForeignSyncQuarantine:
	CACHE_SUBDIR = 'foreign-sync-quarantine'
	DEFAULT_INTERACTIVE_BUDGET_S = 25.0
	MIN_REMAINING_BUDGET_S = 5.0
	TTL_SECONDS = 300.0
	__SAFE_KEY_RE = re.compile(r'^[A-Za-z0-9_-]{1,128}$')
	# 2027-01-01
	# "Quarantine crash-prone foreign turns via ForeignSyncQuarantine":
	# https://github.com/dmitry-ai/harness/issues/1630
	# @used-by :meth:`ForeignSyncQuarantine.clear()`
	# @used-by :meth:`ForeignSyncQuarantine.enter()`
	# @used-by :meth:`ForeignSyncQuarantine.is_quarantined()`
	@classmethod
	def __marker_path(cls, turns_dir: Path, turn_key: str) -> Path | None:
		raw = str(turn_key or '').strip()
		return Path(turns_dir).parent / 'caches' / cls.CACHE_SUBDIR / f'{raw}.json' if cls.__SAFE_KEY_RE.fullmatch(raw) else None
	# 2027-01-01
	# "Quarantine crash-prone foreign turns via ForeignSyncQuarantine":
	# https://github.com/dmitry-ai/harness/issues/1630
	# @used-by :meth:`ForeignSyncQuarantine.active_quarantined_scope()`
	# @used-by :meth:`ForeignSyncQuarantine.is_quarantined()`
	@classmethod
	def __read_active_marker(cls, mp: Path, eff_now: float) -> dict[str, Any] | None:
		rec = df_json_dict_load(mp)
		raw_at = rec.get('in_flight_at') if isinstance(rec, dict) else None
		if isinstance(raw_at, (int, float)) and 0.0 <= eff_now - float(raw_at) < cls.TTL_SECONDS:
			r: dict[str, Any] | None = rec
		else:
			r = None
			try:
				mp.unlink(missing_ok=True)
			except OSError:
				pass
		return r
	# 2027-01-01
	# "Quarantine crash-prone foreign turns via ForeignSyncQuarantine":
	# https://github.com/dmitry-ai/harness/issues/1630
	# @used-by :func:`Df.Harness.lib.journal_sync_ops._sync_foreign_batch()`
	@classmethod
	def active_quarantined_scope(cls, turns_dir: Path, ordered: Sequence[tuple[str, Mapping[str, Any]]], *, now_ts: float | None=None) -> tuple[frozenset[str], frozenset[str]]:
		q_dir, q_keys, q_cids = (Path(turns_dir).parent / 'caches' / cls.CACHE_SUBDIR, set(), set())
		if q_dir.is_dir():
			eff_now = time.time() if None is now_ts else float(now_ts)
			for mp in q_dir.glob('*.json'):
				if None is not (rec := cls.__read_active_marker(mp, eff_now)):
					q_keys.add(mp.stem)
					q_cids.add(str(rec.get('conversation_id') or '').strip().lower())
			for tk, entry in ordered:
				if tk in q_keys:
					q_cids.add(str(entry.get('conversation_id') or '').strip().lower())
			q_cids.discard('')
		return (frozenset(q_keys), frozenset(q_cids))
	# 2027-01-01
	# "Quarantine crash-prone foreign turns via ForeignSyncQuarantine":
	# https://github.com/dmitry-ai/harness/issues/1630
	# @used-by :meth:`Df.Harness.Completion.JournalReconciler.JournalReconciler.__prune_delivered_checkpoint_recovery()`
	# @used-by :meth:`ForeignSyncQuarantine.guard()`
	@classmethod
	def clear(cls, turns_dir: Path, turn_key: str) -> None:
		mp = cls.__marker_path(turns_dir, turn_key)
		if None is not mp:
			try:
				mp.unlink(missing_ok=True)
			except OSError:
				pass
	# 2027-01-01
	# "Quarantine crash-prone foreign turns via ForeignSyncQuarantine":
	# https://github.com/dmitry-ai/harness/issues/1630
	# @used-by :meth:`ForeignSyncQuarantine.guard()`
	# @used-by tests/241–260/245.py::T245::t1
	# @used-by tests/241–260/245.py::T245::t2
	# @used-by tests/241–260/245.py::T245::t4
	# @used-by tests/241–260/245.py::T245::t5
	@classmethod
	def enter(cls, turns_dir: Path, turn_key: str, *, now_ts: float | None=None, conversation_id: str | None=None) -> Path | None:
		mp = cls.__marker_path(turns_dir, turn_key)
		r: Path | None = None
		if None is not mp and Path(turns_dir).is_dir():
			eff_now, cid_low = (time.time() if None is now_ts else float(now_ts), str(conversation_id or '').strip().lower())
			doc = {'in_flight_at': eff_now, 'turn_key': str(turn_key).strip(), 'version': 1, **({'conversation_id': cid_low} if cid_low else {})}
			raw = (json.dumps(doc, ensure_ascii=False, indent='\t', sort_keys=True) + '\n').encode('utf-8')
			try:
				mp.parent.mkdir(parents=True, exist_ok=True)
				dfh_replace_bytes(mp, raw)
				r = mp
			except OSError:
				r = None
		return r
	# 2027-01-01
	# "Quarantine crash-prone foreign turns via ForeignSyncQuarantine":
	# https://github.com/dmitry-ai/harness/issues/1630
	# @used-by :func:`Df.Harness.lib.journal_sync_ops._try_sync_foreign_entry()`
	# @used-by tests/241–260/245.py::T245::t1
	@classmethod
	@contextmanager
	def guard(cls, turns_dir: Path, turn_key: str, *, now_ts: float | None=None, conversation_id: str | None=None) -> Iterator[None]:
		cls.enter(turns_dir, turn_key, now_ts=now_ts, conversation_id=conversation_id)
		try:
			yield
		finally:
			cls.clear(turns_dir, turn_key)
	# 2027-01-01
	# "Quarantine crash-prone foreign turns via ForeignSyncQuarantine":
	# https://github.com/dmitry-ai/harness/issues/1630
	# @used-by :func:`Df.Harness.lib.journal_sync_ops._sync_foreign_batch()`
	# @used-by :func:`Df.Harness.lib.journal_sync_ops.dfh_reconcile_foreign_open_reservations()`
	# @used-by tests/241–260/245.py::T245::t3
	@classmethod
	def has_interactive_budget(cls, *, now_mono: float | None=None) -> bool:
		deadline = _INTERACTIVE_DEADLINE.get()
		if None is deadline:
			r = True
		else:
			eff_now = time.monotonic() if None is now_mono else float(now_mono)
			r = cls.MIN_REMAINING_BUDGET_S <= deadline - eff_now
		return r
	# 2027-01-01
	# "Quarantine crash-prone foreign turns via ForeignSyncQuarantine":
	# https://github.com/dmitry-ai/harness/issues/1630
	# @used-by :meth:`Df.Harness.Hook.PreInvocationGate.PreInvocationGate.__reconcile_foreign_best_effort()`
	# @used-by tests/241–260/245.py::T245::t3
	@classmethod
	@contextmanager
	def interactive_budget_scope(cls, deadline_mono: float | None) -> Iterator[None]:
		tok = _INTERACTIVE_DEADLINE.set(float(deadline_mono) if isinstance(deadline_mono, (int, float)) else None)
		try:
			yield
		finally:
			_INTERACTIVE_DEADLINE.reset(tok)
	# 2027-01-01
	# "Quarantine crash-prone foreign turns via ForeignSyncQuarantine":
	# https://github.com/dmitry-ai/harness/issues/1630
	# @used-by tests/241–260/245.py::T245::t1
	@classmethod
	def is_quarantined(cls, turns_dir: Path, turn_key: str, *, now_ts: float | None=None) -> bool:
		mp = cls.__marker_path(turns_dir, turn_key)
		eff_now = time.time() if None is now_ts else float(now_ts)
		return None is not mp and mp.is_file() and None is not cls.__read_active_marker(mp, eff_now)
	# 2027-01-01
	# "Quarantine crash-prone foreign turns via ForeignSyncQuarantine":
	# https://github.com/dmitry-ai/harness/issues/1630
	# @used-by :meth:`Df.Harness.Hook.PreInvocationGate.PreInvocationGate.__reconcile_foreign_best_effort()`
	@classmethod
	def resolve_interactive_deadline(cls, started_mono: float) -> float:
		budget = cls.DEFAULT_INTERACTIVE_BUDGET_S
		raw = str(os.environ.get('HARNESS_PRE_INVOCATION_BUDGET_S') or '').strip()
		if raw:
			try:
				parsed = float(raw)
				if 0.0 < parsed:
					budget = parsed
			except ValueError:
				pass
		return float(started_mono) + budget
