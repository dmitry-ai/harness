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
	# @used-by :func:`Df.Core.lib.array.other.unshift_assoc.dfa_unshift_assoc()`
	# @used-by :func:`Df.Harness.lib.cli_registry_defs.dfh_ensure_builtin_plugins()`
	# @used-by :func:`Df.Harness.lib.completion_commands._resolve_prepare_native()`
	# @used-by :func:`Df.Harness.lib.hook_trace_cache.dfh_clear_in_process_trace_cache()`
	# @used-by :func:`Df.Harness.lib.hook_trace_cache.dfh_store_mem_cache()`
	# @used-by :func:`Df.Harness.lib.journal_reservations._prune_other_request_overlaps()`
	# @used-by :func:`Df.Harness.lib.path_resolve.dfh_load_registry()`
	# @used-by :func:`Df.Harness.lib.path_state.dfh_clear_path_cache()`
	# @used-by :func:`Df.Harness.lib.path_state.dfh_clear_registry_cache()`
	# @used-by :func:`Df.Harness.lib.runtime_cache._put_derived()`
	# @used-by :func:`Df.Harness.lib.runtime_cache.dfh_clear_runtime_cache()`
	# @used-by :func:`Df.Harness.lib.runtime_cache.dfh_load_cached_settings_readonly()`
	# @used-by :func:`Df.Harness.lib.trace_effects._compute_unpersisted_streaks()`
	# @used-by :func:`agent_tools.evidence_loader.clear_observation_cache()`
	# @used-by :func:`git_fixture_cache._cleanup_templates()`
	# @used-by :func:`git_fixture_cache.run_harness_inprocess()`
	# @used-by :meth:`ActiveSegmentCache.select_antigravity_segment()`
	# @used-by :meth:`Df.Harness.Command.ShellLexer.ShellLexer.__consume_heredocs()`
	# @used-by :meth:`Df.Harness.Gate.AskQuestionGate.AskQuestionGate.clear_semantic_cache()`
	# @used-by :meth:`Df.Harness.Gate.BulkSourceReadGate.BulkSourceReadGate.__update_streak()`
	# @used-by :meth:`Df.Harness.Hook.TranscriptSpanReader.TranscriptSpanReader.session()`
	# @used-by :meth:`Df.Harness.Meta.ProjectIdentity.ProjectIdentity.load_projects_dir_items()`
	# @used-by :meth:`Df.Harness.Platform.Antigravity.DaemonPolicyAdapter.DaemonPolicyAdapter.clear_model_cache()`
	# @used-by :meth:`Df.Harness.Platform.Codex.TurnScanner.TurnScanner.__index_profile_subagents()`
	# @used-by :meth:`Df.Harness.Tdd.Enforcement.Enforcement.git_head_text()`
	# @used-by :meth:`Df.Harness.Text.Browser.GuardedCdp.GuardedCdp.__batch_capture()`
	# @used-by :meth:`Df.Harness.Upwork.DocxExtractor.DocxExtractor.__handle_fld_char()`
	# @used-by :meth:`helpers.ShimSubprocessHarness.ShimSubprocessHarness.__cleanup_templates()`
	# @used-by :meth:`live.test_live_chrome_extension_installer.LiveChromeExtensionInstallerTests._assert_persisted()`
	# @used-by :meth:`live.test_live_chrome_ua_extension.LiveChromeUaExtensionTests.test_02_dynamic_feed_update_propagates_to_http_and_js()`
	# @used-by :meth:`test_github_issue.TestGitHubIssueTool.test_create_prepends_tab_indented_json_metadata_header_and_supports_opt_out()`
	# @used-by :meth:`test_historical_admission_revisions.HistoricalAdmissionRevisionsTests.test_selected_review_entry_mutation_or_deletion_remains_conflict()`
	# @used-by :meth:`test_lazy_startup_and_native_reuse.LazyStartupAndNativeReuseTests.test_begin_live_window_mutation_invalidates_cached_native_and_blocks_superseded_prepare()`
	# @used-by :meth:`test_lazy_startup_and_native_reuse.LazyStartupAndNativeReuseTests.test_prepare_once_reuses_begin_native_scan_and_invalidates_on_mutation()`
	# @used-by :meth:`test_sidecar_gc_and_quota_client.SidecarGcAndQuotaClientTests.test_07_daemon_quota_client_reuses_daemon_queries_both_rpcs_and_fails_open()`
	# @used-by :meth:`test_text_browser.TextBrowserTests.test_collect_browser_never_hijacks_open_user_tab_without_tab_id_and_uses_hidden_target()`
	# @used-by :meth:`test_turn_completion.CodexTurnScannerTests.test_service_steps_parity_subagent_cache_and_bfs_depth_cap()`
	# @used-by :meth:`test_turn_completion_auditors.ResponseEvidenceAuditorTests.test_stage_isolation_extracts_refs_and_validates_observation_bundle()`
	# @used-by :meth:`test_w1a_narrow_flags_and_browser_slot.W1aNarrowFlagsAndBrowserSlotTests.test_05_headless_shell_uses_normal_priority_skips_mocked_slot_and_releases_on_error()`
	@classmethod
	def clear(cls) -> None:
		store = cls.__STORE.get()
		if None is not store:
			store.clear()
	# @used-by :meth:`Df.Harness.Issue.IssueFirstCheckpointStore.IssueFirstCheckpointStore.extract_incremental_with_stats()`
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