# 2026-12-22 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-22 "Eliminate quadratic PreToolUse trace indexing via append-only journal and shared span reader": https://github.com/dmitry-ai/harness/issues/835
from __future__ import annotations
from collections.abc import Mapping, Sequence
from contextvars import ContextVar
from pathlib import Path
from typing import Any
import os
class ActiveSegmentCache:
	__MAX_ENTRIES = 64
	__STORE: ContextVar[dict[tuple[Any, ...], tuple[Sequence[Mapping[str, Any]], list[dict], str | None]] | None] = ContextVar('dfh_active_segment_cache', default=None)
	# @used-by :meth:`ActiveSegmentCache.select_antigravity_segment()`
	@staticmethod
	def __compute_segment(rows: Sequence[Mapping[str, Any]]) -> tuple[Sequence[Mapping[str, Any]], list[dict], str | None]:
		user_positions = [idx for idx, row in enumerate(rows) if isinstance(row, Mapping) and 'USER_INPUT' == row.get('type')]
		if not user_positions:
			r: tuple[Sequence[Mapping[str, Any]], list[dict], str | None] = (rows, [], None)
		else:
			from Df.Harness.Tdd.EventsExtractor import EventsExtractor
			k_start = len(user_positions) - 1
			for k in range(len(user_positions) - 2, -1, -1):
				if EventsExtractor.antigravity_segment_is_interrupted(rows[user_positions[k] + 1:user_positions[k + 1]]):
					k_start = k
				else:
					break
			first_u = rows[user_positions[k_start]]
			raw_ts = first_u.get('created_at') or first_u.get('timestamp')
			start_ts = raw_ts.strip() if isinstance(raw_ts, str) and raw_ts.strip() else None
			reqs = [{'text': str(rows[p].get('content') or '')} for p in user_positions[k_start:] if str(rows[p].get('content') or '').strip()]
			r = (rows[user_positions[k_start] + 1:], reqs, start_ts)
		return r
	# @used-by :meth:`ActiveSegmentCache.select_antigravity_segment()`
	@classmethod
	def __make_key(cls, t_path: Path, rows: Sequence[Mapping[str, Any]]) -> tuple[Any, ...]:
		first_sig = cls.__row_sig(rows[0]) if rows else None
		last_sig = cls.__row_sig(rows[-1]) if rows else None
		return (os.path.normcase(str(Path(t_path))), len(rows), first_sig, last_sig)
	# @used-by :meth:`ActiveSegmentCache.__make_key()`
	@staticmethod
	def __row_sig(row: Any) -> tuple[Any, ...]:
		from Df.Harness.Hook.LazyTranscriptRowProxy import LazyTranscriptRowProxy
		if isinstance(row, LazyTranscriptRowProxy):
			r: tuple[Any, ...] = ('proxy', row.get('step_index'), row.get('type'), row.get('created_at') or row.get('timestamp'), row.span)
		elif isinstance(row, Mapping):
			raw_c = row.get('content')
			c_sig = (len(raw_c), raw_c[:64]) if isinstance(raw_c, str) else (None if None is raw_c else type(raw_c).__name__)
			r = ('map', row.get('step_index'), row.get('type'), row.get('created_at') or row.get('timestamp'), c_sig)
		else:
			r = ('other', type(row).__name__)
		return r
	# @used-by :func:`Df.Harness.lib.hook_trace_cache.dfh_clear_in_process_trace_cache()`
	@classmethod
	def clear(cls) -> None:
		store = cls.__STORE.get()
		if None is not store:
			store.clear()
	# @used-by :meth:`Df.Harness.Issue.IssueFirstCheckpointStore.IssueFirstCheckpointStore.extract_incremental_with_stats()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.__antigravity_receipt_turn()`
	# @used-by :meth:`Df.Harness.Tdd.EventsExtractor.EventsExtractor.load_segment()`
	@classmethod
	def select_antigravity_segment(cls, t_path: Path, rows: Sequence[Mapping[str, Any]]) -> tuple[Sequence[Mapping[str, Any]], list[dict], str | None]:
		store = cls.__STORE.get()
		if None is store:
			store = {}
			cls.__STORE.set(store)
		key = cls.__make_key(t_path, rows)
		hit = store.get(key)
		if None is not hit:
			r = hit
		else:
			r = cls.__compute_segment(rows)
			if cls.__MAX_ENTRIES < len(store):
				store.clear()
			store[key] = r
		return r