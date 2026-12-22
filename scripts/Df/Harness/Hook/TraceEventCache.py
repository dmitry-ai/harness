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
	# @used-by :meth:`Df.Harness.Grounding.MarkdownTablePermissionSpecification.MarkdownTablePermissionSpecification.__extract_user_requests_indexed()`
	# @used-by :meth:`test_df_harness_s11_wave2d_hook_cov.DfHarnessS11Wave2dHookCovTests.test_trace_event_cache_full_incremental_and_clear()`
	# @used-by :meth:`test_pretool_trace_o1_journal.PretoolTraceO1JournalTests.test_02_cold_code_call_uses_shared_span_reader_append_journal_and_segment_cache()`
	# @used-by :meth:`test_pretool_trace_o1_journal.PretoolTraceO1JournalTests.test_03_trace_step_journal_compacts_at_threshold_and_recovers_truncated_tail()`
	# @used-by :meth:`test_pretool_trace_o1_journal.PretoolTraceO1JournalTests.test_06_journal_prevents_concurrent_overlap_and_heals_corrupt_tail()`
	# @used-by :meth:`test_sidecar_gc_and_quota_client.SidecarGcAndQuotaClientTests.test_05_hook_trace_cache_preserves_model_and_token_meta_without_inflating_plain_rows()`
	# @used-by :meth:`test_sidecar_gc_and_quota_client.SidecarGcAndQuotaClientTests.test_06_hook_trace_cache_dedups_only_git_committed_blobs_and_retains_bounded_diff()`
	# @used-by :meth:`test_sidecar_gc_and_quota_client.SidecarGcAndQuotaClientTests.test_09_hook_trace_cache_cold_vs_warm_consumer_parity_timeout_fail_open_and_target_dedup()`
	# @used-by :meth:`test_table_permission_o1_lazy_consumers.TablePermissionO1LazyConsumersTests.test_02_rules_server_gate_tabled_md_uses_ou_span_reads_and_single_doc4_scan()`
	# @used-by :meth:`test_turn_budget_pretool_gate.TurnBudgetPreToolGateTests.test_pre_tool_gate_latency_stays_fast_on_multi_megabyte_transcript()`
	# @used-by :meth:`test_turn_budget_pretool_gate.TurnBudgetPreToolGateTests.test_pre_tool_gate_multi_job_launcher_with_lazy_proxy_binds_open_turn_not_stale_handoff()`
	# @used-by :meth:`test_turn_budget_pretool_gate.TurnBudgetPreToolGateTests.test_turn_budget_counter_o1_persistence_and_trace_event_cache_checkpoints()`
	def __init__(self, transcript_path: Path, *, cwd: Path | None=None, return_stats: bool=False) -> None:
		self.__transcript_path = transcript_path
		self.__cwd = cwd
		self.__return_stats = return_stats
	# 2026-12-01 "Use LazyTranscriptRowProxy with byte-range content loading for trace-index": https://github.com/dmitry-ai/harness/issues/490
	# @used-by :func:`agent_tools.trace_event_cache.load_transcript_rows_cached()`
	# @used-by :meth:`Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.__resolve_fallback()`
	# @used-by :meth:`Df.Harness.Gate.TurnBudgetCounter.TurnBudgetCounter.__checkpoint_steps()`
	# @used-by :meth:`Df.Harness.Grounding.MarkdownTablePermissionSpecification.MarkdownTablePermissionSpecification.__extract_user_requests_indexed()`
	# @used-by :meth:`test_df_harness_s11_wave2d_hook_cov.DfHarnessS11Wave2dHookCovTests.test_trace_event_cache_full_incremental_and_clear()`
	# @used-by :meth:`test_pretool_trace_o1_journal.PretoolTraceO1JournalTests.test_02_cold_code_call_uses_shared_span_reader_append_journal_and_segment_cache()`
	# @used-by :meth:`test_pretool_trace_o1_journal.PretoolTraceO1JournalTests.test_03_trace_step_journal_compacts_at_threshold_and_recovers_truncated_tail()`
	# @used-by :meth:`test_pretool_trace_o1_journal.PretoolTraceO1JournalTests.test_06_journal_prevents_concurrent_overlap_and_heals_corrupt_tail()`
	# @used-by :meth:`test_sidecar_gc_and_quota_client.SidecarGcAndQuotaClientTests.test_05_hook_trace_cache_preserves_model_and_token_meta_without_inflating_plain_rows()`
	# @used-by :meth:`test_sidecar_gc_and_quota_client.SidecarGcAndQuotaClientTests.test_06_hook_trace_cache_dedups_only_git_committed_blobs_and_retains_bounded_diff()`
	# @used-by :meth:`test_sidecar_gc_and_quota_client.SidecarGcAndQuotaClientTests.test_09_hook_trace_cache_cold_vs_warm_consumer_parity_timeout_fail_open_and_target_dedup()`
	# @used-by :meth:`test_table_permission_o1_lazy_consumers.TablePermissionO1LazyConsumersTests.test_02_rules_server_gate_tabled_md_uses_ou_span_reads_and_single_doc4_scan()`
	# @used-by :meth:`test_turn_budget_pretool_gate.TurnBudgetPreToolGateTests.test_pre_tool_gate_latency_stays_fast_on_multi_megabyte_transcript()`
	# @used-by :meth:`test_turn_budget_pretool_gate.TurnBudgetPreToolGateTests.test_pre_tool_gate_multi_job_launcher_with_lazy_proxy_binds_open_turn_not_stale_handoff()`
	# @used-by :meth:`test_turn_budget_pretool_gate.TurnBudgetPreToolGateTests.test_turn_budget_counter_o1_persistence_and_trace_event_cache_checkpoints()`
	def run(self) -> list[Mapping[str, Any]] | tuple[list[Mapping[str, Any]], dict[str, Any]]:
		t_path = dfh_resolve_effective_transcript(self.__transcript_path)
		rows: list[Mapping[str, Any]] = []
		stats: dict[str, Any] = {'cache_hit': False, 'in_process_hit': False, 'index_path': None, 'parsed_bytes': 0, 'total_bytes': 0}
		if t_path.is_file():
			resolved = t_path.resolve()
			st = resolved.stat()
			mem_key = (str(resolved), st.st_size, st.st_mtime_ns)
			idx_path = dfh_resolve_index_path(resolved, self.__cwd)
			stats.update(index_path=idx_path.as_posix() if None is not idx_path else None, total_bytes=st.st_size)
			with MEM_LOCK:
				cached = MEM_CACHE.get(mem_key)
			if None is not cached:
				rows = list(cached)
				stats.update(cache_hit=True, in_process_hit=True)
			else:
				rows, hit, parsed_bytes = dfh_read_from_disk(resolved, str(resolved), st.st_size, idx_path)
				stats.update(cache_hit=hit, parsed_bytes=parsed_bytes)
				dfh_store_mem_cache(mem_key, rows)
		return (rows, stats) if self.__return_stats else rows