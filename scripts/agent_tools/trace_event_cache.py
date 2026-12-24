# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
from Df.Harness.Hook.TraceEventCache import TraceEventCache
from Df.Harness.lib.hook_trace_cache import MEM_CACHE as _MEM_CACHE, MEM_LOCK as _MEM_LOCK, dfh_clear_in_process_trace_cache as clear_in_process_trace_cache, dfh_load_disk_index as _load_disk_index, dfh_parse_jsonl_bytes as _parse_jsonl_bytes, dfh_read_from_disk as _read_from_disk, dfh_resolve_effective_transcript as resolve_effective_transcript, dfh_resolve_index_path as _resolve_index_path, dfh_store_mem_cache as _store_mem_cache
# 2026-12-01 "Use LazyTranscriptRowProxy with byte-range content loading for trace-index": https://github.com/dmitry-ai/harness/issues/490
# @used-by :meth:`Df.Harness.Issue.IssueFirstCheckpointStore.IssueFirstCheckpointStore.extract_incremental_with_stats()`
# @used-by :meth:`Df.Harness.Tdd.EventsExtractor.EventsExtractor.__load_transcript_rows()`
# @used-by :meth:`test_execution_receipts_issue_first.TestExecutionReceiptsIssueFirst.test_hook_trace_cache_preserves_optional_timestamps_and_key_count()`
# @used-by :meth:`test_hook_trace_cache_and_watchdog.HookTraceCacheAndWatchdogTests.test_concurrent_save_disk_index_balks_when_sidecar_lock_busy()`
# @used-by :meth:`test_hook_trace_cache_and_watchdog.HookTraceCacheAndWatchdogTests.test_incremental_disk_cache_appends_and_invalidation()`
# @used-by :meth:`test_hook_trace_cache_and_watchdog.HookTraceCacheAndWatchdogTests.test_large_multi_megabyte_transcript_bounded_index_and_fast_append()`
# @used-by :meth:`test_hook_trace_cache_and_watchdog.HookTraceCacheAndWatchdogTests.test_lazy_proxy_clients_accept_mapping_and_skip_read_file_hydration()`
# @used-by :meth:`test_hook_trace_cache_and_watchdog.HookTraceCacheAndWatchdogTests.test_lazy_proxy_truncation_safety_and_legacy_v1_invalidation()`
# @used-by :meth:`test_hook_trace_cache_and_watchdog.HookTraceCacheAndWatchdogTests.test_lazy_proxy_v2_index_memoization_and_null_content()`
# @used-by :meth:`test_hook_trace_cache_and_watchdog.HookTraceCacheAndWatchdogTests.test_untracked_dir_skips_disk_index_and_stays_in_process_only()`
# @used-by :mod:`agent_tools.trace_event_cache`
def load_transcript_rows_cached(transcript_path: Path, *, cwd: Path | None=None, return_stats: bool=False) -> list[Mapping[str, Any]] | tuple[list[Mapping[str, Any]], dict[str, Any]]:
	return TraceEventCache(transcript_path, cwd=cwd, return_stats=return_stats).run()
__all__ = ['_MEM_CACHE', '_MEM_LOCK', '_load_disk_index', '_parse_jsonl_bytes', '_read_from_disk', '_resolve_index_path', '_store_mem_cache', 'clear_in_process_trace_cache', 'load_transcript_rows_cached', 'resolve_effective_transcript']