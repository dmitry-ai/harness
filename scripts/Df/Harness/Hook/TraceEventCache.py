# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from Df.Harness.lib.hook_trace_cache import MEM_CACHE, MEM_LOCK, dfh_read_from_disk, dfh_resolve_effective_transcript, dfh_resolve_index_path, dfh_store_mem_cache
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
class TraceEventCache:
	# @used-by :func:`agent_tools.trace_event_cache.load_transcript_rows_cached()`
	# @used-by :meth:`Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.__resolve_fallback()`
	# @used-by :meth:`Df.Harness.Gate.TurnBudgetCounter.TurnBudgetCounter.__checkpoint_steps()`
	# @used-by tests/81–100/99.py::T99::t4
	# @used-by tests/81–100/99.py::T99::t5
	def __init__(self, transcript_path: Path, *, cwd: Path | None=None, return_stats: bool=False) -> None:
		self.__transcript_path = transcript_path
		self.__cwd = cwd
		self.__return_stats = return_stats
	# 2026-12-01 "Use LazyTranscriptRowProxy with byte-range content loading for trace-index": https://github.com/dmitry-ai/harness/issues/490
	# @used-by :func:`agent_tools.trace_event_cache.load_transcript_rows_cached()`
	# @used-by :meth:`Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.__resolve_fallback()`
	# @used-by :meth:`Df.Harness.Gate.TurnBudgetCounter.TurnBudgetCounter.__checkpoint_steps()`
	# @used-by tests/81–100/99.py::T99::t4
	# @used-by tests/81–100/99.py::T99::t5
	def run(self) -> list[Mapping[str, Any]] | tuple[list[Mapping[str, Any]], dict[str, Any]]:
		t_path = dfh_resolve_effective_transcript(self.__transcript_path)
		rows: list[Mapping[str, Any]] = []
		stats: dict[str, Any] = {'cache_hit': False, 'in_process_hit': False, 'index_path': None, 'parsed_bytes': 0, 'total_bytes': 0}
		if t_path.is_file():
			resolved = t_path.resolve()
			st, idx_path = (resolved.stat(), dfh_resolve_index_path(resolved, self.__cwd))
			mem_key = (str(resolved), st.st_size, st.st_mtime_ns)
			stats.update(index_path=idx_path.as_posix() if None is not idx_path else None, total_bytes=st.st_size)
			with MEM_LOCK:
				cached = MEM_CACHE.get(mem_key)
			if None is not cached:
				rows = list(cached)
				stats.update(cache_hit=True, in_process_hit=True)
			else:
				# 2026-12-27
				# "Introduce RFC 8259 LF-only JsonlLineCodec across core trace readers":
				# https://github.com/dmitry-ai/harness/issues/1102
				rows, hit, parsed_bytes, truncated_tail = dfh_read_from_disk(resolved, str(resolved), st.st_size, idx_path)
				stats.update(cache_hit=hit, parsed_bytes=parsed_bytes)
				if not truncated_tail:
					dfh_store_mem_cache(mem_key, rows)
		return (rows, stats) if self.__return_stats else rows