# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
from Df.Harness.Hook.ActiveSegmentCache import ActiveSegmentCache
from Df.Harness.Hook.TranscriptSpanReader import TranscriptSpanReader
from Df.Harness.Tdd.CodeClassifier import CodeClassifier
from Df.Harness.Tdd.CommandInspector import CommandInspector
from Df.Harness.Tdd.OutcomeParser import OutcomeParser
from Df.Harness.Tdd.WorktreeScope import WorktreeScope
from agent_tools.shell_audit import classify_git_argv, normalize_host_path
import json
import re
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
# @used-by :mod:`agent_tools.tdd.events`
class EventsExtractor:
	__BG_ENDED_RE = re.compile(r'Task\s+id\s+"([^"]+)"\s+(?:finished|canceled|cancelled|terminated|killed)\b', re.IGNORECASE)
	__BG_SENDER_RE = re.compile(r'\bsender=([A-Za-z0-9_./:-]+/task-\d+)\b', re.IGNORECASE)
	__DENIED_WRITE_OUT_RE = re.compile(r'Encountered error in (?:tool|step) execution:|tool call denied by pre-tool hook:', re.IGNORECASE)
	__SUBAGENT_DONE_RE = re.compile(r'<SYSTEM_MESSAGE>.*(?:\bSubagent\b.*\bcompleted\b|\[Message\]\s+timestamp=[^\n]+\bsender=[0-9a-f]{8}-[0-9a-f]{4}-)', re.S | re.I)
	__WRITE_TOOL_NAMES = frozenset({'edit_file', 'multi_replace_file_content', 'replace_file_content', 'write_file', 'write_to_file'})
	# 2026-12-07 "Add PytestReceiptPlugin, TDD/worktree receipts, and migrate remaining consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
	# @used-by :func:`agent_tools.tdd.events.extract_antigravity_tdd_events()`
	# @used-by :func:`test_tdd_same_step_and_retired_worktree._scan_both_paths()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tdd_cov2.DfHarnessS11Wave2bTddCov2Tests.test_evaluator_and_events_extractor_with_bg_tasks()`
	# @used-by :meth:`test_pretool_incremental_projection.PreToolIncrementalProjectionTests.test_02_tdd_checkpoint_delta_bg_task_safety_and_truncation_invalidation()`
	# @used-by :meth:`test_pretool_incremental_projection.PreToolIncrementalProjectionTests.test_07_tdd_partial_commit_preserves_write_classification_and_tail_receipts()`
	# @used-by :meth:`test_pretool_trace_o1_journal.PretoolTraceO1JournalTests.test_02_cold_code_call_uses_shared_span_reader_append_journal_and_segment_cache()`
	# @used-by :meth:`test_sidecar_gc_and_quota_client.SidecarGcAndQuotaClientTests.test_09_hook_trace_cache_cold_vs_warm_consumer_parity_timeout_fail_open_and_target_dedup()`
	# @used-by :meth:`test_tdd_commit_reset_and_rebase.TddCommitResetAndRebaseTests.test_git_rebase_conflict_before_any_write_and_with_ps_var_in_pretool_enforcement()`
	# @used-by :meth:`test_tdd_receipts_and_command_consumers.TestTddReceiptsAndCommandConsumers.test_tdd_receipt_adapter_enforces_red_green_and_enforcement_mock_compat()`
	# @used-by :meth:`test_tdd_same_step_ordering.TddSameStepOrderingTests.test_01_same_step_parallel_test_edit_and_run_command_rejected_while_next_step_verifies_red()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_12_r4_subagent_anchor_step_and_events_extractor_skips_generic_timestamps()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_14_r6_local_subagent_actor_nontest_guard_and_watchdog_single_file_promotion()`
	# @used-by :meth:`test_tdd_write_classification_and_retired_worktree.TddWriteClassificationAndRetiredWorktreeTests.test_02_post_green_comment_edit_and_new_test_file_survive_retroactive_used_by_commit()`
	# @used-by :meth:`test_tdd_write_classification_and_retired_worktree.TddWriteClassificationAndRetiredWorktreeTests.test_04_write_only_turn_merges_write_classification_receipts()`
	# @used-by :meth:`test_tdd_write_classification_and_retired_worktree.TddWriteClassificationAndRetiredWorktreeTests.test_06_causal_window_1s_ties_denied_write_barriers_and_heuristic_override()`
	def __init__(self, transcript_path: Path, *, cwd: Path | None=None, payload: Mapping[str, Any] | None=None, turn_key: str | None=None, turns_dir: Path | None=None) -> None:
		self.__transcript_path, self.__cwd, self.__payload = (transcript_path, cwd, payload)
		self.__turn_key, self.__turns_dir = (turn_key, turns_dir)
	# 2026-12-01 "Use LazyTranscriptRowProxy with byte-range content loading for trace-index": https://github.com/dmitry-ai/harness/issues/490
	# 2026-12-07 "Add PytestReceiptPlugin, TDD/worktree receipts, and migrate remaining consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
	# 2026-12-22 "Eliminate quadratic PreToolUse trace indexing via append-only journal and shared span reader": https://github.com/dmitry-ai/harness/issues/835
	# @used-by :func:`agent_tools.tdd.events.extract_antigravity_tdd_events()`
	# @used-by :func:`test_tdd_same_step_and_retired_worktree._scan_both_paths()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tdd_cov2.DfHarnessS11Wave2bTddCov2Tests.test_evaluator_and_events_extractor_with_bg_tasks()`
	# @used-by :meth:`test_pretool_incremental_projection.PreToolIncrementalProjectionTests.test_02_tdd_checkpoint_delta_bg_task_safety_and_truncation_invalidation()`
	# @used-by :meth:`test_pretool_incremental_projection.PreToolIncrementalProjectionTests.test_07_tdd_partial_commit_preserves_write_classification_and_tail_receipts()`
	# @used-by :meth:`test_pretool_trace_o1_journal.PretoolTraceO1JournalTests.test_02_cold_code_call_uses_shared_span_reader_append_journal_and_segment_cache()`
	# @used-by :meth:`test_sidecar_gc_and_quota_client.SidecarGcAndQuotaClientTests.test_09_hook_trace_cache_cold_vs_warm_consumer_parity_timeout_fail_open_and_target_dedup()`
	# @used-by :meth:`test_tdd_commit_reset_and_rebase.TddCommitResetAndRebaseTests.test_git_rebase_conflict_before_any_write_and_with_ps_var_in_pretool_enforcement()`
	# @used-by :meth:`test_tdd_receipts_and_command_consumers.TestTddReceiptsAndCommandConsumers.test_tdd_receipt_adapter_enforces_red_green_and_enforcement_mock_compat()`
	# @used-by :meth:`test_tdd_same_step_ordering.TddSameStepOrderingTests.test_01_same_step_parallel_test_edit_and_run_command_rejected_while_next_step_verifies_red()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_12_r4_subagent_anchor_step_and_events_extractor_skips_generic_timestamps()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_14_r6_local_subagent_actor_nontest_guard_and_watchdog_single_file_promotion()`
	# @used-by :meth:`test_tdd_write_classification_and_retired_worktree.TddWriteClassificationAndRetiredWorktreeTests.test_02_post_green_comment_edit_and_new_test_file_survive_retroactive_used_by_commit()`
	# @used-by :meth:`test_tdd_write_classification_and_retired_worktree.TddWriteClassificationAndRetiredWorktreeTests.test_04_write_only_turn_merges_write_classification_receipts()`
	# @used-by :meth:`test_tdd_write_classification_and_retired_worktree.TddWriteClassificationAndRetiredWorktreeTests.test_06_causal_window_1s_ties_denied_write_barriers_and_heuristic_override()`
	def extract(self) -> list[dict]:
		# 2026-12-24 "Memoize WorktreeScope extraction and scope caches in PreToolUse TDD path": https://github.com/dmitry-ai/harness/issues/877
		with TranscriptSpanReader.session(), CodeClassifier.scoped_scope_cache():
			segment, start_ts = EventsExtractor.load_segment(self.__transcript_path, cwd=self.__cwd)
			events, bg_task_index, step_ts = ([], {}, {})
			sub_steps, denied_writes, has_cmd = (set(), [], False)
			for pos, row in enumerate(segment):
				if isinstance(row, Mapping):
					has_cmd = EventsExtractor.extract_row_into(segment, pos, row, self.__cwd, events, bg_task_index, step_ts, sub_steps, denied_writes) or has_cmd
			r = self.__merge_receipts(events, step_ts, has_cmd, start_ts, sub_steps, denied_writes)
		return r
	# 2026-12-13 "Set sub_step call ordinal on Antigravity TDD events in EventsExtractor": https://github.com/dmitry-ai/harness/issues/708
	# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
	# @used-by :meth:`EventsExtractor.__extract_row_call_events()`
	@staticmethod
	def __append_command_tool_event(step_idx: int, c_pos: int, cargs: dict, outputs: list[str], cwd: Path | None, events: list[dict], bg_task_index: dict[str, int]) -> None:
		cmd = str(cargs.get('CommandLine') or '').strip()
		if cmd:
			matched = [outputs[c_pos]] if c_pos < len(outputs) else outputs
			ev = EventsExtractor.build_command_event(step_idx, cmd, matched, cwd=cwd, sub_step=0)
			bg_tid = ev['outcome'].get('background_task_id')
			if bg_tid:
				bg_task_index[bg_tid] = len(events)
			events.append(ev)
	# 2026-12-13 "Set sub_step call ordinal on Antigravity TDD events in EventsExtractor": https://github.com/dmitry-ai/harness/issues/708
	# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
	# @used-by :meth:`EventsExtractor.__extract_row_call_events()`
	@staticmethod
	def __append_write_tool_event(step_idx: int, c_pos: int, cname: str, cargs: dict, cwd: Path | None, events: list[dict]) -> None:
		raw_p = str(cargs.get('Path') or cargs.get('TargetFile') or cargs.get('AbsolutePath') or cargs.get('path') or '').strip()
		if raw_p:
			# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
			content_hint = cargs.get('CodeContent') if 'write_to_file' == cname and isinstance(cargs.get('CodeContent'), str) else (cargs.get('Content') if cname in ('write_file', 'write_to_file') else None)
			non_exec = False if cname in ('write_file', 'write_to_file') and (not bool(cargs.get('Overwrite'))) and (not bool(cargs.get('Append'))) and isinstance(content_hint, str) else None
			ev = EventsExtractor.build_file_write_event(step_idx, raw_p, cwd=cwd, content=content_hint if isinstance(content_hint, str) else None, sub_step=0, non_executable=non_exec, non_executable_source='heuristic' if False is non_exec else None, tool=cname)
			if 'non_code' != ev['classification']:
				events.append(ev)
	# 2026-12-01 "Use LazyTranscriptRowProxy with byte-range content loading for trace-index": https://github.com/dmitry-ai/harness/issues/490
	# @used-by :meth:`EventsExtractor.antigravity_segment_is_interrupted()`
	@staticmethod
	def __collect_command_outputs(rows: Sequence[Mapping[str, Any]], pos: int, calls: list[dict]) -> list[str]:
		return EventsExtractor.__collect_following_outputs(rows, pos) if any(('run_command' == c.get('name') for c in calls)) else []
	# 2026-12-01 "Use LazyTranscriptRowProxy with byte-range content loading for trace-index": https://github.com/dmitry-ai/harness/issues/490
	# @used-by :meth:`EventsExtractor.__collect_command_outputs()`
	# @used-by :meth:`EventsExtractor.__process_segment_calls()`
	@staticmethod
	def __collect_following_outputs(rows: Sequence[Mapping[str, Any]], pos: int) -> list[str]:
		r: list[str] = []
		for nxt in rows[pos + 1:]:
			if isinstance(nxt, Mapping):
				if nxt.get('type') in ('PLANNER_RESPONSE', 'USER_INPUT', 'CHECKPOINT'):
					break
				if 'GENERIC' == nxt.get('type') and nxt.get('content'):
					r.append(str(nxt.get('content')))
		return r
	# @used-by :meth:`EventsExtractor.__process_segment_calls()`
	@staticmethod
	def __extract_row_call_events(step_idx: int, calls: list[dict], outputs: list[str], cwd: Path | None, events: list[dict], bg_task_index: dict[str, int], denied_writes: list[tuple[int, str, str]] | None=None) -> None:
		for c_pos, call in enumerate(calls):
			cname, cargs = (str(call.get('name') or ''), EventsExtractor.normalize_args_dict(call.get('args', {})))
			if cname in EventsExtractor.__WRITE_TOOL_NAMES:
				matched = [outputs[c_pos]] if c_pos < len(outputs) else outputs
				if EventsExtractor.is_denied_write_output(matched):
					EventsExtractor.__record_denied_call(step_idx, cargs, cwd, denied_writes)
				else:
					EventsExtractor.__append_write_tool_event(step_idx, c_pos, cname, cargs, cwd, events)
			elif 'run_command' == cname:
				EventsExtractor.__append_command_tool_event(step_idx, c_pos, cargs, outputs, cwd, events, bg_task_index)
	# 2026-12-01 "Use LazyTranscriptRowProxy with byte-range content loading for trace-index": https://github.com/dmitry-ai/harness/issues/490
	# @used-by :meth:`EventsExtractor.load_segment()`
	@staticmethod
	def __load_transcript_rows(transcript_path: Path, *, cwd: Path | None=None) -> list[Mapping[str, Any]]:
		from agent_tools.trace_event_cache import load_transcript_rows_cached
		return load_transcript_rows_cached(transcript_path, cwd=cwd)
	# 2026-12-07 "Add PytestReceiptPlugin, TDD/worktree receipts, and migrate remaining consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
	# @used-by :meth:`EventsExtractor.extract()`
	def __merge_receipts(self, events: list[dict], step_ts: dict[int, str], has_cmd: bool, start_ts: str | None, sub_steps: set[int] | None=None, denied_writes: Sequence[tuple[int, str, str]] | None=None) -> list[dict]:
		r = events
		cid = str((self.__payload or {}).get('conversationId') or (self.__payload or {}).get('conversation_id') or '').strip() or next((p for p in reversed(self.__transcript_path.parts[:-1]) if 36 == len(p) and 4 == p.count('-')), '')
		eff_tk = self.__turn_key or (str((self.__payload or {}).get('turn_key') or (self.__payload or {}).get('turnKey') or '').strip() or None)
		# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
		if (has_cmd or any(('file_write' == e.get('kind') for e in events))) and (cid or eff_tk):
			from Df.Harness.Receipt.ReceiptEventAdapter import ReceiptEventAdapter
			recs = ReceiptEventAdapter.load_tdd_receipts(target_path=self.__cwd, turns_dir=self.__turns_dir, conversation_id=cid or None, turn_key=eff_tk, start_ts=start_ts)
			if recs:
				# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
				r = ReceiptEventAdapter.merge_tdd_events(events, recs, step_timestamps=step_ts, has_run_command=has_cmd, self_actor_id=cid or None, subagent_steps=sub_steps, denied_writes=denied_writes)
		return r
	# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
	# @used-by :meth:`EventsExtractor.build_file_write_event()`
	@staticmethod
	def __optional_write_fields(sub_step: int | None, subagent_id: str | None, non_executable: bool | None, non_executable_source: str | None, tool: str | None) -> dict[str, Any]:
		out: dict[str, Any] = {k: str(v) for k, v in (('subagent_id', subagent_id), ('non_executable_source', non_executable_source), ('tool', tool)) if v}
		if None is not sub_step:
			out['sub_step'] = int(sub_step)
		if None is not non_executable:
			out['non_executable'] = bool(non_executable)
		return out
	# 2026-12-01 "Use LazyTranscriptRowProxy with byte-range content loading for trace-index": https://github.com/dmitry-ai/harness/issues/490
	# @used-by :meth:`EventsExtractor.extract_row_into()`
	@staticmethod
	def __process_segment_calls(segment: Sequence[Mapping[str, Any]], pos: int, step_idx: int, row: Mapping[str, Any], cwd: Path | None, events: list[dict], bg_task_index: dict[str, int], sub_steps: set[int] | None=None, denied_writes: list[tuple[int, str, str]] | None=None) -> bool:
		calls = [c for c in (row.get('tool_calls') or ()) if isinstance(c, dict)]
		has_sub = any(('invoke_subagent' == c.get('name') for c in calls))
		if has_sub and None is not sub_steps:
			sub_steps.add(step_idx)
		has_cmd = has_sub or any(('run_command' == c.get('name') for c in calls))
		if calls and any((c.get('name') in EventsExtractor.__WRITE_TOOL_NAMES or 'run_command' == c.get('name') for c in calls)):
			outputs = EventsExtractor.__collect_following_outputs(segment, pos)
			EventsExtractor.__extract_row_call_events(step_idx, calls, outputs, cwd, events, bg_task_index, denied_writes)
		return has_cmd
	# 2026-12-01 "Use LazyTranscriptRowProxy with byte-range content loading for trace-index": https://github.com/dmitry-ai/harness/issues/490
	# @used-by :meth:`EventsExtractor.extract_row_into()`
	@staticmethod
	def __record_bg_task_completion(row: Mapping[str, Any], events: list[dict], bg_task_index: dict[str, int]) -> None:
		if bg_task_index and row.get('type') in ('SYSTEM_MESSAGE', 'EPHEMERAL_MESSAGE', 'GENERIC') and row.get('content'):
			m_fin = OutcomeParser.BG_TASK_FINISHED_RE.search(str(row.get('content')))
			if m_fin:
				fin_tid = m_fin.group(1).strip()
				if fin_tid in bg_task_index:
					events[bg_task_index[fin_tid]]['outcome'] = OutcomeParser(m_fin.group(2)).parse()
	# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
	# @used-by :meth:`EventsExtractor.__extract_row_call_events()`
	@staticmethod
	def __record_denied_call(step_idx: int, cargs: dict, cwd: Path | None, denied_writes: list[tuple[int, str, str]] | None) -> None:
		raw_p = str(cargs.get('Path') or cargs.get('TargetFile') or cargs.get('AbsolutePath') or cargs.get('path') or '').strip()
		if None is not denied_writes and raw_p:
			cand = normalize_host_path(raw_p)
			full = cand.resolve() if cand.is_absolute() else ((Path(cwd).resolve() / cand).resolve() if None is not cwd else cand.resolve())
			denied_writes.append((int(step_idx), full.as_posix().lower(), ''))
	# @used-by :meth:`EventsExtractor.antigravity_segment_is_interrupted()`
	@staticmethod
	def __scan_segment_calls(calls: list[dict], outs: list[str], active_bg: set[str]) -> tuple[int, bool]:
		spawned, prepared = (0, False)
		for c_pos, call in enumerate(calls):
			cname = str(call.get('name') or '')
			cargs = EventsExtractor.normalize_args_dict(call.get('args', {}))
			if 'invoke_subagent' == cname:
				spawned += 1
			elif 'run_command' == cname:
				from Df.Harness.Command.CommandParser import CommandParser
				hit = CommandParser.classify_harness_tool(str(cargs.get('CommandLine') or ''))
				if None is not hit and 'answer-prepare' == hit[1]:
					prepared = True
				EventsExtractor.__track_bg_command_outputs(c_pos, outs, active_bg)
			elif 'manage_task' == cname and 'kill' == str(cargs.get('Action') or '').strip().lower():
				kill_tid = str(cargs.get('TaskId') or '').strip()
				if kill_tid:
					active_bg.discard(kill_tid)
		return (spawned, prepared)
	# 2026-12-01 "Use LazyTranscriptRowProxy with byte-range content loading for trace-index": https://github.com/dmitry-ai/harness/issues/490
	# @used-by :meth:`EventsExtractor.antigravity_segment_is_interrupted()`
	@staticmethod
	def __scan_segment_status_row(row: Mapping[str, Any], active_bg: set[str], pending_subs: bool) -> int:
		r = 0
		if (active_bg or pending_subs) and row.get('type') in ('SYSTEM_MESSAGE', 'EPHEMERAL_MESSAGE', 'GENERIC') and row.get('content'):
			c_str = str(row.get('content'))
			if EventsExtractor.__SUBAGENT_DONE_RE.search(c_str):
				r = 1
			for m_e in EventsExtractor.__BG_ENDED_RE.finditer(c_str):
				active_bg.discard(m_e.group(1).strip())
			for m_s in EventsExtractor.__BG_SENDER_RE.finditer(c_str):
				active_bg.discard(m_s.group(1).strip())
		return r
	# @used-by :meth:`EventsExtractor.__scan_segment_calls()`
	@staticmethod
	def __track_bg_command_outputs(c_pos: int, outs: list[str], active_bg: set[str]) -> None:
		matched = [outs[c_pos]] if c_pos < len(outs) else outs
		for out_s in matched:
			active_bg.update(OutcomeParser.extract_bg_task_ids(out_s))
	# 2026-12-01 "Use LazyTranscriptRowProxy with byte-range content loading for trace-index": https://github.com/dmitry-ai/harness/issues/490
	# @used-by :func:`agent_tools.tdd.events._antigravity_segment_is_interrupted()`
	# @used-by :meth:`Df.Harness.Hook.ActiveSegmentCache.ActiveSegmentCache.__compute_segment()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tdd_cov2.DfHarnessS11Wave2bTddCov2Tests.test_evaluator_and_events_extractor_with_bg_tasks()`
	# @used-by :meth:`test_pretool_trace_o1_journal.PretoolTraceO1JournalTests.test_02_cold_code_call_uses_shared_span_reader_append_journal_and_segment_cache()`
	@staticmethod
	def antigravity_segment_is_interrupted(seg_rows: Sequence[Mapping[str, Any]]) -> bool:
		from agent_tools.platforms.trace_common import is_waiting_status_stub
		active_bg: set[str] = set()
		spawned_subs, completed_subs, prepared = (0, 0, False)
		for pos, row in enumerate(seg_rows):
			if isinstance(row, Mapping):
				completed_subs += EventsExtractor.__scan_segment_status_row(row, active_bg, completed_subs < spawned_subs)
				calls = [c for c in (row.get('tool_calls') or ()) if isinstance(c, dict)]
				if calls:
					outs = EventsExtractor.__collect_command_outputs(seg_rows, pos, calls)
					sub_delta, saw_prep = EventsExtractor.__scan_segment_calls(calls, outs, active_bg)
					spawned_subs += sub_delta
					prepared = prepared or saw_prep
		last = seg_rows[-1] if seg_rows else {}
		has_final_text = isinstance(last, Mapping) and 'PLANNER_RESPONSE' == last.get('type') and (not last.get('tool_calls')) and bool(str(last.get('content') or '').strip())
		last_text = str(last.get('content') or '') if isinstance(last, Mapping) else ''
		return (not prepared) and (bool(active_bg) or completed_subs < spawned_subs or (not has_final_text) or is_waiting_status_stub(last_text))
	# 2026-11-28 "Reset TDD cycle on variable worktree commits and support rebase conflict state": https://github.com/dmitry-ai/harness/issues/441
	# @used-by :func:`agent_tools.tdd.events.build_command_tdd_event()`
	# @used-by :meth:`EventsExtractor.__append_command_tool_event()`
	# @used-by :meth:`test_code_fanout_gates.CodeFanoutGatesTests.test_antigravity_ps_deleted_worktree_commit_rebase_and_land_green()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tdd.DfHarnessS11Wave2bTddTests.test_tdd_enforcement_evaluator_events_and_guards()`
	# @used-by :meth:`test_tdd_commit_reset_and_rebase.TddCommitResetAndRebaseTests.test_git_rebase_conflict_allows_resolution_and_enforces_full_green()`
	# @used-by :meth:`test_tdd_commit_reset_and_rebase.TddCommitResetAndRebaseTests.test_variable_wt_commit_resets_scope_and_blocks_untested_second_commit()`
	# @used-by :meth:`test_tdd_compound_rebase_conflict.TddCompoundRebaseConflictTests.test_02_evaluator_enters_rebase_conflict_on_compound_ps_rebase_exit_zero_and_clears_on_continue()`
	# @used-by :meth:`test_tdd_compound_rebase_conflict.TddCompoundRebaseConflictTests.test_03_compound_abort_clears_or_prevents_rebase_conflict_and_preserves_red_gate()`
	# @used-by :meth:`test_tdd_compound_rebase_conflict.TddCompoundRebaseConflictTests.test_04_readonly_rebase_inspection_and_unresolved_continue_keep_rebase_conflict()`
	# @used-by :meth:`test_tdd_php_runner.TddPhpRunnerTests.test_evaluator_full_green_after_php_vendor_bin_phpunit()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_02_receipt_adapter_preserves_subsecond_step_boundary_and_blocks_same_step_race()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_04_same_second_non_test_command_does_not_capture_test_receipt()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_06_f2_f3_f4_wrapper_opencode_subagent_race_and_same_second_tie_break()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_07_r2_opencode_pretool_start_ts_subagent_multirow_and_dirty_tail()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_08_r2_same_second_attribute_matching_without_blind_bijection()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_09_r3_opencode_creation_ts_consumed_cmds_worktree_land_anchor_and_scoring()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_10_r3_target_stem_and_exit_code_contradiction_scoring()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_11_r4_generic_rows_full_suite_targets_and_multi_receipt_land_dirty_tail()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_12_r4_subagent_anchor_step_and_events_extractor_skips_generic_timestamps()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_13_r5_pretool_subagent_spawn_run_tests_argv_and_custom_wrapper_penalty()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_14_r6_local_subagent_actor_nontest_guard_and_watchdog_single_file_promotion()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_15_r7_dir_argv_opencode_primary_subagent_and_custom_wrapper_compat()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_16_r8_command_parser_wrappers_and_receipt_enrichment()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_17_r8_subagent_steps_opencode_isolation_and_child_trace_generic_skip()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_18_r9_standard_runners_compound_wrapper_and_classify_invocation()`
	# @used-by :meth:`test_tdd_worktree_cmd_scope.TddWorktreeCmdScopeTests.test_deleted_worktree_set_location_red_run_remains_verified()`
	# @used-by :meth:`test_tdd_worktree_cmd_scope.TddWorktreeCmdScopeTests.test_runner_script_worktree_ignored_while_var_assignment_and_cd_extracted()`
	# @used-by :meth:`test_tdd_worktree_land_green.TddWorktreeLandGreenTests.test_evaluator_worktree_land_green_and_compound_soundness()`
	# @used-by :meth:`test_tdd_worktree_land_green.TddWorktreeLandGreenTests.test_targeted_bootstrap_zero_test_receipt_and_merger_health_skip()`
	# @used-by :meth:`test_tdd_write_classification_and_retired_worktree.TddWriteClassificationAndRetiredWorktreeTests.test_05_live_worktree_land_suppresses_cleanup_receipt_and_retire_resets_scope_and_main_repo()`
	# @used-by :meth:`test_tdd_write_classification_and_retired_worktree.TddWriteClassificationAndRetiredWorktreeTests.test_09_r2_f1_f2_f3_denied_steal_cleanup_future_and_handoff_turns_dir()`
	# @used-by :meth:`test_tdd_write_classification_and_retired_worktree.TddWriteClassificationAndRetiredWorktreeTests.test_12_opencode_denied_write_scanner_and_cleanup_main_repo_fallback()`
	@staticmethod
	def build_command_event(step: int, cmd: str, outputs: list[str] | tuple[str, ...] | str, *, cwd: Path | None=None, scope_hint: Path | None=None, sub_step: int | None=None, subagent_id: str | None=None) -> dict:
		eff_cwd = Path(cwd).resolve() if None is not cwd else None
		is_commit, commit_repo = EventsExtractor.is_git_commit_command(cmd, cwd=eff_cwd)
		rebase_act, rebase_repo = EventsExtractor.is_git_rebase_command(cmd, cwd=eff_cwd)
		test_info = CommandInspector(cmd, scope_root=scope_hint).classify_test_command()
		outcome = OutcomeParser(outputs).parse()
		ev = {'cmd': str(cmd or ''), 'commit_scope': str(commit_repo) if None is not commit_repo else None, 'cwd': str(eff_cwd) if None is not eff_cwd else '', 'is_git_commit': is_commit, 'kind': 'command', 'outcome': outcome, 'step': int(step), 'test_info': test_info}
		if None is not rebase_act:
			ev['git_rebase_action'] = rebase_act
			ev['rebase_scope'] = str(rebase_repo) if None is not rebase_repo else None
		if None is not sub_step:
			ev['sub_step'] = int(sub_step)
		if subagent_id:
			ev['subagent_id'] = str(subagent_id)
		return ev
	# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
	# @used-by :func:`agent_tools.tdd.events.build_file_write_tdd_event()`
	# @used-by :meth:`EventsExtractor.__append_write_tool_event()`
	# @used-by :meth:`EventsExtractor.record_tool_write_event()`
	# @used-by :meth:`test_code_fanout_gates.CodeFanoutGatesTests.test_antigravity_ps_deleted_worktree_commit_rebase_and_land_green()`
	# @used-by :meth:`test_tdd_commit_reset_and_rebase.TddCommitResetAndRebaseTests.test_git_rebase_conflict_allows_resolution_and_enforces_full_green()`
	# @used-by :meth:`test_tdd_commit_reset_and_rebase.TddCommitResetAndRebaseTests.test_variable_wt_commit_resets_scope_and_blocks_untested_second_commit()`
	# @used-by :meth:`test_tdd_compound_rebase_conflict.TddCompoundRebaseConflictTests.test_02_evaluator_enters_rebase_conflict_on_compound_ps_rebase_exit_zero_and_clears_on_continue()`
	# @used-by :meth:`test_tdd_compound_rebase_conflict.TddCompoundRebaseConflictTests.test_03_compound_abort_clears_or_prevents_rebase_conflict_and_preserves_red_gate()`
	# @used-by :meth:`test_tdd_compound_rebase_conflict.TddCompoundRebaseConflictTests.test_04_readonly_rebase_inspection_and_unresolved_continue_keep_rebase_conflict()`
	# @used-by :meth:`test_tdd_php_runner.TddPhpRunnerTests.test_evaluator_full_green_after_php_vendor_bin_phpunit()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_02_receipt_adapter_preserves_subsecond_step_boundary_and_blocks_same_step_race()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_04_same_second_non_test_command_does_not_capture_test_receipt()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_06_f2_f3_f4_wrapper_opencode_subagent_race_and_same_second_tie_break()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_07_r2_opencode_pretool_start_ts_subagent_multirow_and_dirty_tail()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_08_r2_same_second_attribute_matching_without_blind_bijection()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_09_r3_opencode_creation_ts_consumed_cmds_worktree_land_anchor_and_scoring()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_10_r3_target_stem_and_exit_code_contradiction_scoring()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_11_r4_generic_rows_full_suite_targets_and_multi_receipt_land_dirty_tail()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_12_r4_subagent_anchor_step_and_events_extractor_skips_generic_timestamps()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_13_r5_pretool_subagent_spawn_run_tests_argv_and_custom_wrapper_penalty()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_14_r6_local_subagent_actor_nontest_guard_and_watchdog_single_file_promotion()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_15_r7_dir_argv_opencode_primary_subagent_and_custom_wrapper_compat()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_16_r8_command_parser_wrappers_and_receipt_enrichment()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_17_r8_subagent_steps_opencode_isolation_and_child_trace_generic_skip()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_18_r9_standard_runners_compound_wrapper_and_classify_invocation()`
	# @used-by :meth:`test_tdd_worktree_cmd_scope.TddWorktreeCmdScopeTests.test_deleted_worktree_set_location_red_run_remains_verified()`
	# @used-by :meth:`test_tdd_worktree_land_green.TddWorktreeLandGreenTests.test_evaluator_worktree_land_green_and_compound_soundness()`
	# @used-by :meth:`test_tdd_worktree_land_green.TddWorktreeLandGreenTests.test_targeted_bootstrap_zero_test_receipt_and_merger_health_skip()`
	# @used-by :meth:`test_tdd_write_classification_and_retired_worktree.TddWriteClassificationAndRetiredWorktreeTests.test_03_worktree_cleanup_retires_unmerged_scope_while_merged_land_does_not_retire()`
	# @used-by :meth:`test_tdd_write_classification_and_retired_worktree.TddWriteClassificationAndRetiredWorktreeTests.test_05_live_worktree_land_suppresses_cleanup_receipt_and_retire_resets_scope_and_main_repo()`
	# @used-by :meth:`test_tdd_write_classification_and_retired_worktree.TddWriteClassificationAndRetiredWorktreeTests.test_06_causal_window_1s_ties_denied_write_barriers_and_heuristic_override()`
	# @used-by :meth:`test_tdd_write_classification_and_retired_worktree.TddWriteClassificationAndRetiredWorktreeTests.test_07_opencode_write_only_cleanup_anchor_mixed_case_subagent_and_skip_lookup()`
	# @used-by :meth:`test_tdd_write_classification_and_retired_worktree.TddWriteClassificationAndRetiredWorktreeTests.test_09_r2_f1_f2_f3_denied_steal_cleanup_future_and_handoff_turns_dir()`
	# @used-by :meth:`test_tdd_write_classification_and_retired_worktree.TddWriteClassificationAndRetiredWorktreeTests.test_10_r3_f1_f2_opencode_failed_cleanup_exit_and_unmapped_future_denied()`
	# @used-by :meth:`test_tdd_write_classification_and_retired_worktree.TddWriteClassificationAndRetiredWorktreeTests.test_11_r5_f1_f2_long_earlier_denied_step_and_write_only_cleanup_fallback()`
	@staticmethod
	def build_file_write_event(step: int, raw_path: str | Path, *, cwd: Path | None=None, content: str | None=None, sub_step: int | None=None, subagent_id: str | None=None, non_executable: bool | None=None, non_executable_source: str | None=None, tool: str | None=None) -> dict:
		cand = normalize_host_path(raw_path)
		full = cand.resolve() if cand.is_absolute() else ((Path(cwd).resolve() / cand).resolve() if None is not cwd else cand.resolve())
		cls = CodeClassifier(full, content=content).classify()
		scope = CodeClassifier.resolve_code_scope(full) if 'non_code' != cls else full.parent
		return {'classification': cls, 'kind': 'file_write', 'path': str(full), 'scope': str(scope), 'step': int(step), **EventsExtractor.__optional_write_fields(sub_step, subagent_id, non_executable, non_executable_source, tool)}
	# 2026-12-24 "Memoize WorktreeScope extraction and scope caches in PreToolUse TDD path": https://github.com/dmitry-ai/harness/issues/877
	# @used-by :meth:`Df.Harness.Tdd.TddCheckpointProjection.TddCheckpointProjection.__extract_delta()`
	# @used-by :meth:`EventsExtractor.extract()`
	@staticmethod
	def extract_row_into(segment: Sequence[Mapping[str, Any]], pos: int, row: Mapping[str, Any], cwd: Path | None, events: list[dict], bg_task_index: dict[str, int], step_ts: dict[int, str], sub_steps: set[int], denied_writes: list[tuple[int, str, str]]) -> bool:
		step_idx = row.get('step_index') if isinstance(row.get('step_index'), int) else pos
		ts_v = row.get('created_at') or row.get('timestamp')
		if isinstance(ts_v, str) and ts_v.strip() and row.get('type') not in ('EPHEMERAL_MESSAGE', 'GENERIC', 'SYSTEM_MESSAGE'):
			step_ts[step_idx] = ts_v.strip()
		EventsExtractor.__record_bg_task_completion(row, events, bg_task_index)
		return EventsExtractor.__process_segment_calls(segment, pos, step_idx, row, cwd, events, bg_task_index, sub_steps, denied_writes)
	# @used-by :func:`agent_tools.tdd.events.is_denied_write_output()`
	# @used-by :meth:`EventsExtractor.__extract_row_call_events()`
	# @used-by :meth:`EventsExtractor.record_tool_write_event()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tdd_cov2.DfHarnessS11Wave2bTddCov2Tests.test_evaluator_and_events_extractor_with_bg_tasks()`
	@staticmethod
	def is_denied_write_output(outputs) -> bool:
		items = [outputs] if isinstance(outputs, str) else [str(item) for item in (outputs or ()) if item]
		return bool(items) and all((bool(EventsExtractor.__DENIED_WRITE_OUT_RE.search(item)) for item in items))
	# 2026-12-07 "Add PytestReceiptPlugin, TDD/worktree receipts, and migrate remaining consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
	# @used-by :meth:`EventsExtractor.is_git_commit_command()`
	@staticmethod
	def __safe_commit_repo(cmd: str, cwd: Path | None) -> Path | None:
		from Df.Harness.Command.CommandParser import CommandParser
		r: Path | None = None
		for inv in CommandParser.parse_all(cmd):
			tgt = inv.python_target if inv.is_python and 'script' == inv.python_target_kind else inv.raw_executable
			if (not inv.is_non_exec) and 'safe_commit.py' == Path(tgt.replace('\\', '/')).name.lower() and '--execute' in inv.args:
				raw_r = next((inv.args[i + 1] for i, a in enumerate(inv.args) if '--repo' == a and i + 1 < len(inv.args)), None)
				r = normalize_host_path(raw_r).resolve() if raw_r else (Path(cwd).resolve() if cwd else None)
				break
		return r
	# @used-by :func:`Df.Harness.lib.hook_opencode_pretool_ops._build_oc_tdd_cmd_event()`
	# @used-by :func:`agent_tools.tdd.events._is_git_commit_command()`
	# @used-by :meth:`EventsExtractor.build_command_event()`
	# @used-by :meth:`test_tdd_receipts_and_command_consumers.TestTddReceiptsAndCommandConsumers.test_remaining_consumer_helpers_and_trace_tracking()`
	@staticmethod
	def is_git_commit_command(cmd: str, *, cwd: Path | None=None) -> tuple[bool, Path | None]:
		r: tuple[bool, Path | None] = (False, None)
		if isinstance(cmd, str) and ('git' in cmd.lower() or 'safe_commit.py' in cmd.lower()):
			from agent_tools.git_gate import resolve_git_repo_from_argv
			from agent_tools.shell_audit import _iter_shell_git_segments
			for _, tokens in _iter_shell_git_segments(cmd):
				if 'commit' == classify_git_argv(tokens)[0]:
					r = (True, resolve_git_repo_from_argv(tokens, cwd=cwd))
					break
			if (not r[0]) and 'safe_commit.py' in cmd.lower():
				sc_repo = EventsExtractor.__safe_commit_repo(cmd, cwd)
				if None is not sc_repo or '--execute' in cmd:
					r = (True, sc_repo) if None is not sc_repo else (False, None)
		return r
	# 2026-11-28 "Reset TDD cycle on variable worktree commits and support rebase conflict state": https://github.com/dmitry-ai/harness/issues/441
	# 2026-12-14 "Detect git rebase conflicts in compound PowerShell commands with exit code 0 in OutcomeParser": https://github.com/dmitry-ai/harness/issues/727
	# @used-by :func:`Df.Harness.lib.hook_opencode_pretool_ops._build_oc_tdd_cmd_event()`
	# @used-by :meth:`EventsExtractor.build_command_event()`
	# @used-by :meth:`test_tdd_compound_rebase_conflict.TddCompoundRebaseConflictTests.test_03_compound_abort_clears_or_prevents_rebase_conflict_and_preserves_red_gate()`
	@staticmethod
	def is_git_rebase_command(cmd: str, *, cwd: Path | None=None) -> tuple[str | None, Path | None]:
		r: tuple[str | None, Path | None] = (None, None)
		if isinstance(cmd, str) and 'git' in cmd.lower() and 'rebase' in cmd.lower():
			from agent_tools.git_gate import resolve_git_repo_from_argv
			from agent_tools.shell_audit import _iter_shell_git_segments
			expanded = WorktreeScope.expand_ps_var_paths(cmd)
			for _, tokens in _iter_shell_git_segments(expanded):
				sub, _ = classify_git_argv(tokens)
				if 'rebase' == sub:
					act = 'abort' if '--abort' in tokens else ('continue' if '--continue' in tokens else ('skip' if '--skip' in tokens else 'start'))
					r = (act, resolve_git_repo_from_argv(tokens, cwd=cwd))
		return r
	# 2026-12-24 "Memoize WorktreeScope extraction and scope caches in PreToolUse TDD path": https://github.com/dmitry-ai/harness/issues/877
	# @used-by :meth:`Df.Harness.Tdd.TddCheckpointProjection.TddCheckpointProjection.evaluate_pre_tool_with_stats()`
	# @used-by :meth:`EventsExtractor.extract()`
	@staticmethod
	def load_segment(transcript_path: Path, *, cwd: Path | None=None) -> tuple[Sequence[Mapping[str, Any]], str | None]:
		rows = EventsExtractor.__load_transcript_rows(transcript_path, cwd=cwd)
		segment, _, start_ts = ActiveSegmentCache.select_antigravity_segment(transcript_path, rows) if rows else ([], [], None)
		return (segment, start_ts)
	# @used-by :func:`agent_tools.tdd.events._normalize_args_dict()`
	# @used-by :meth:`EventsExtractor.__extract_row_call_events()`
	# @used-by :meth:`EventsExtractor.__scan_segment_calls()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tdd_cov2.DfHarnessS11Wave2bTddCov2Tests.test_evaluator_and_events_extractor_with_bg_tasks()`
	@staticmethod
	def normalize_args_dict(raw_args) -> dict:
		parsed = raw_args
		if isinstance(parsed, str):
			try:
				parsed = json.loads(parsed)
			except ValueError:
				parsed = None
		return {k: EventsExtractor.unwrap_arg_value(v) for k, v in parsed.items()} if isinstance(parsed, dict) else {}
	# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
	# @used-by :func:`Df.Harness.lib.trace_effects._record_file_tool_effects()`
	# @used-by :func:`Df.Harness.lib.trace_effects._record_patch_effects()`
	# @used-by :func:`Df.Harness.lib.trace_effects._record_shell_tdd()`
	# @used-by :func:`agent_tools.tdd.events.record_tdd_tool_write_event()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tail_cov.DfHarnessS11Wave2bTailCovTests.test_tdd_enforcement_evaluator_events_and_worktree()`
	@staticmethod
	def record_tool_write_event(acc: dict, step: int, raw_path: str | Path, *, cwd: Path | None=None, content: str | None=None, cmd_outputs=None, sub_step: int | None=None, subagent_id: str | None=None, non_executable: bool | None=None, non_executable_source: str | None=None, tool: str | None=None) -> dict | None:
		r = None
		if 'tdd_events' in acc:
			if EventsExtractor.is_denied_write_output(cmd_outputs):
				cand = normalize_host_path(raw_path)
				full = cand.resolve() if cand.is_absolute() else ((Path(cwd).resolve() / cand).resolve() if None is not cwd else cand.resolve())
				acc.setdefault('denied_writes', []).append((int(step), full.as_posix().lower(), str(subagent_id or '').strip().lower()))
			else:
				wev = EventsExtractor.build_file_write_event(step, raw_path, cwd=cwd, content=content, sub_step=sub_step, subagent_id=subagent_id, non_executable=non_executable, non_executable_source=non_executable_source, tool=tool)
				if 'non_code' != wev['classification']:
					acc['tdd_events'].append(wev)
					r = wev
		return r
	# @used-by :func:`agent_tools.tdd.events._unwrap_arg_value()`
	# @used-by :meth:`EventsExtractor.normalize_args_dict()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tdd_cov2.DfHarnessS11Wave2bTddCov2Tests.test_evaluator_and_events_extractor_with_bg_tasks()`
	@staticmethod
	def unwrap_arg_value(val):
		r = val
		if isinstance(val, str) and 2 <= len(val) and '"' == val[0] and '"' == val[-1]:
			try:
				parsed = json.loads(val)
				if isinstance(parsed, str):
					r = parsed
			except ValueError:
				pass
		return r
