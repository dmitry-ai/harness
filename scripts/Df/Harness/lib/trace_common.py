# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from contextlib import contextmanager
from pathlib import Path
from typing import Any
# 2026-12-08 "Migrate remaining codec consumers and replace ConditionAuditor string unescaping": https://github.com/dmitry-ai/harness/issues/624
from Df.Core.Codec.FileUriCodec import FileUriCodec
# 2026-12-27
# "Introduce RFC 8259 LF-only JsonlLineCodec across core trace readers":
# https://github.com/dmitry-ai/harness/issues/1102
from Df.Harness.Codec.JsonlLineCodec import JsonlLineCodec
import json
import os
# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
import sqlite3
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
PRE_FLUSH_READER_HOOK: list[Any] = [None]
UUID_PATTERN = '[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}'
# 2026-12-08 "Migrate remaining codec consumers and replace ConditionAuditor string unescaping": https://github.com/dmitry-ai/harness/issues/624
# @used-by :func:`dfh_local_uri_to_path()`
def _strip_win_extended_prefix(text: str) -> str:
	return FileUriCodec.strip_win_extended_prefix(text)
# @used-by :func:`Df.Harness.lib.ag_daemon.dfh_project_item_matches_root()`
# @used-by :func:`Df.Harness.lib.ag_inputs.dfh_project_roots()`
# @used-by :func:`Df.Harness.lib.cleanup_store_ops._match_ag_project_file()`
# @used-by :func:`Df.Harness.lib.cleanup_store_ops._parse_pending_ag_entry()`
# @used-by :meth:`Df.Harness.Migrate.V3ProjectAuditor.V3ProjectAuditor.__extract_project_file_paths()`
# @used-by :meth:`Df.Harness.Project.RegistrationValidator.RegistrationValidator.__check_antigravity()`
def dfh_extract_resource_uri(res) -> str | None:
	r = None
	if isinstance(res, dict):
		cand = res.get('folderUri') or (res.get('gitFolder') or {}).get('folderUri') or (res.get('folder') or {}).get('folderUri')
		if isinstance(cand, str) and cand.strip():
			r = cand
	return r
# @used-by :func:`Df.Harness.lib.ag_inputs._match_event_subagents()`
# @used-by :func:`Df.Harness.lib.trace_effects._track_invoke_subagent()`
# @used-by :func:`Df.Harness.lib.trace_inspection.dfh_is_investigation_subagent()`
def dfh_iter_antigravity_subagents(call) -> list[dict]:
	r: list[dict] = []
	if isinstance(call, dict) and 'invoke_subagent' == call.get('name'):
		args = dfh_parse_tool_args(call.get('args', {}))
		if args:
			raw_subs = args.get('Subagents', [])
			invalid_subs = False
			if not isinstance(raw_subs, str):
				subs = raw_subs
			else:
				try:
					subs = json.loads(raw_subs)
				except ValueError:
					subs, invalid_subs = ([], True)
			if not subs and (not invalid_subs):
				subs = [args]
			if isinstance(subs, list):
				r = [sub for sub in subs if isinstance(sub, dict)]
	return r
# 2026-12-08 "Migrate remaining codec consumers and replace ConditionAuditor string unescaping": https://github.com/dmitry-ai/harness/issues/624
# @used-by :func:`Df.Harness.lib.ag_daemon.dfh_project_item_matches_root()`
# @used-by :func:`Df.Harness.lib.ag_inputs._resolve_ws_context_entry()`
# @used-by :func:`Df.Harness.lib.ag_inputs.dfh_project_roots()`
# @used-by :func:`Df.Harness.lib.cleanup_store_ops.dfh_path_key()`
# @used-by :func:`Df.Harness.lib.codex_trace._collect_codex_user_inputs()`
# @used-by :func:`Df.Harness.lib.codex_trace.dfh_codex_request_scope()`
# @used-by :func:`Df.Harness.lib.codex_trace.dfh_codex_trace()`
# @used-by :func:`Df.Harness.lib.codex_trace.dfh_state_db_files()`
# @used-by :func:`Df.Harness.lib.hook_pre_invocation_ops.dfh_resolve_hook_root()`
# @used-by :func:`Df.Harness.lib.oc_db.dfh_oc_request_scope()`
# @used-by :meth:`Df.Harness.Platform.Codex.TurnScanner.TurnScanner.__index_db_threads()`
# @used-by :meth:`Df.Harness.Project.RegistrationValidator.RegistrationValidator.__check_antigravity()`
def dfh_local_uri_to_path(value, *, require_absolute: bool=False) -> Path:
	raw = os.fspath(value) if isinstance(value, os.PathLike) else value
	if not isinstance(raw, str) or (not raw):
		raise ValueError('Missing workspace path')
	if raw.lower().startswith('file:'):
		raw = FileUriCodec.decode_file_uri(raw)
	raw = _strip_win_extended_prefix(raw)
	if require_absolute and (not Path(raw).is_absolute()):
		raise ValueError('Workspace path must be absolute')
	return Path(_strip_win_extended_prefix(str(Path(raw).resolve())))
# @used-by :func:`Df.Harness.lib.ag_daemon._read_db_title()`
# @used-by :func:`Df.Harness.lib.ag_inputs.dfh_native_inputs()`
# @used-by :func:`Df.Harness.lib.ag_inputs.dfh_workspace_context()`
# @used-by :func:`Df.Harness.lib.ag_metadata.dfh_model_metadata()`
# @used-by :func:`Df.Harness.lib.ag_metadata.dfh_native_invocation()`
# @used-by :func:`Df.Harness.lib.ag_metadata.dfh_query_step_model_ids()`
# @used-by :func:`Df.Harness.lib.ag_review_wait._is_reviewer_in_flight()`
# @used-by :func:`Df.Harness.lib.ag_review_wait._probe_expected_final()`
# @used-by :func:`Df.Harness.lib.ag_review_wait._probe_latest_final()`
# @used-by :func:`Df.Harness.lib.cleanup_lifecycle_ops.dfh_load_codex_history_rows()`
# @used-by :func:`Df.Harness.lib.cleanup_store_ops._read_ag_rows()`
# @used-by :func:`Df.Harness.lib.codex_trace._find_codex_thread_row()`
# @used-by :func:`Df.Harness.lib.oc_db._query_session_bundle()`
# @used-by :func:`Df.Harness.lib.oc_db.dfh_oc_child_sessions()`
# @used-by :func:`Df.Harness.lib.oc_db.dfh_oc_session_exists_ci()`
# @used-by :meth:`Df.Harness.Arch.DeadDispatchReaper.DeadDispatchReaper.__find_ag_reviewer_id()`
# @used-by :meth:`Df.Harness.Arch.DispatchAborter.DispatchAborter.__opencode_sliced_texts()`
# @used-by :meth:`Df.Harness.Arch.DispatchAborter.DispatchAborter.__verify_crashed_antigravity()`
# @used-by :meth:`Df.Harness.Arch.OpenCodeCrashVerifier.OpenCodeCrashVerifier.__resolve_canonical_sid()`
# @used-by :meth:`Df.Harness.Arch.OpenCodeCrashVerifier.OpenCodeCrashVerifier.extract_response_texts()`
# @used-by :meth:`Df.Harness.Issue.TurnScopeResolver.TurnScopeResolver.__read_codex_rollout_map()`
# @used-by :meth:`Df.Harness.Issue.TurnScopeResolver.TurnScopeResolver.__walk_opencode_parent()`
# @used-by :meth:`Df.Harness.Meta.MetricsSummarizer.MetricsSummarizer.__verify_opencode_sqlite()`
# @used-by :meth:`Df.Harness.Meta.OpenCodeContextReader.OpenCodeContextReader.collect_issue_ctx()`
# @used-by :meth:`Df.Harness.Meta.OpenCodeContextReader.OpenCodeContextReader.extract_info()`
# @used-by :meth:`Df.Harness.Meta.OpenCodeContextReader.OpenCodeContextReader.resolve_journal_platform()`
# @used-by :meth:`Df.Harness.Meta.TranscriptReader.TranscriptReader.read_ag_summary_row()`
# @used-by :meth:`Df.Harness.Perf.AntigravitySqliteTimelineAdapter.AntigravitySqliteTimelineAdapter.read_steps()`
# @used-by :meth:`Df.Harness.Perf.TimesheetCommon.TimesheetCommon.read_summary_timestamps()`
# @used-by :meth:`Df.Harness.Platform.Antigravity.ParentBindingSpecification.ParentBindingSpecification.__parent_row()`
# @used-by :meth:`Df.Harness.Platform.Antigravity.ReviewProver.ReviewProver.__verify_child_summary()`
# @used-by :meth:`Df.Harness.Platform.Antigravity.ToolTraceReader.ToolTraceReader.run()`
# @used-by :meth:`Df.Harness.Platform.Antigravity.TurnScanner.TurnScanner.__db_child_seeds()`
# @used-by :meth:`Df.Harness.Platform.Antigravity.TurnScanner.TurnScanner.__load_context()`
# @used-by :meth:`Df.Harness.Platform.Antigravity.TurnScanner.TurnScanner.__load_statuses_and_journal()`
# @used-by :meth:`Df.Harness.Platform.Antigravity.TurnScanner.TurnScanner.__query_child_summary()`
# @used-by :meth:`Df.Harness.Platform.Codex.TurnScanner.TurnScanner.__index_db_threads()`
# @used-by :meth:`Df.Harness.Platform.OpenCode.SessionLivenessHelper.SessionLivenessHelper.idle_outcome_if_ready()`
# @used-by :meth:`Df.Harness.Platform.OpenCode.TitleSyncer.TitleSyncer.__read_db_title()`
# @used-by :meth:`Df.Harness.Platform.OpenCode.TokenSummarizer.TokenSummarizer.__scan_db()`
# @used-by :meth:`Df.Harness.Platform.OpenCode.TurnTelemetryReader.TurnTelemetryReader.load_rows()`
@contextmanager
def dfh_open_readonly_sqlite(db_path, *, guard=None, query_only: bool=False, row_factory=None, timeout=None):
	path = Path(db_path)
	if None is not guard:
		guard(path)
	kw: dict[str, Any] = {'uri': True}
	if None is not timeout:
		kw['timeout'] = timeout
	conn = sqlite3.connect(path.resolve().as_uri() + '?mode=ro', **kw)
	try:
		if None is not row_factory:
			conn.row_factory = row_factory
		if query_only:
			conn.execute('PRAGMA query_only=ON')
		yield conn
	finally:
		conn.close()
# @used-by :func:`Df.Harness.lib.ag_inputs._collect_extra_messages()`
# @used-by :func:`Df.Harness.lib.ag_inputs._extract_event_direct_uuids()`
# @used-by :func:`Df.Harness.lib.ag_review_wait._ag_review_input_cmds()`
# @used-by :func:`Df.Harness.lib.clarifications_ops._extract_question_texts()`
# @used-by :func:`Df.Harness.lib.codex_metadata.dfh_codex_spawn()`
# @used-by :func:`Df.Harness.lib.codex_trace.dfh_extract_codex_target_subagents()`
# @used-by :func:`Df.Harness.lib.completion_child_trace._handle_child_call_item()`
# @used-by :func:`Df.Harness.lib.completion_child_trace._process_tool_calls_row()`
# @used-by :func:`Df.Harness.lib.trace_effects._extract_shell_cmd()`
# @used-by :func:`Df.Harness.lib.trace_effects.dfh_record_normalized_tool_effects()`
# @used-by :func:`Df.Harness.lib.trace_inspection._has_non_inspection_role()`
# @used-by :func:`Df.Harness.lib.trace_review._ag_calls_from_row()`
# @used-by :func:`Df.Harness.lib.trace_review._codex_calls_from_row()`
# @used-by :func:`dfh_iter_antigravity_subagents()`
# @used-by :meth:`Df.Harness.Arch.DeadDispatchReaper.DeadDispatchReaper.__codex_item_reviewer_id()`
# @used-by :meth:`Df.Harness.Arch.DispatchAborter.DispatchAborter.__codex_plaintext_prompts()`
# @used-by :meth:`Df.Harness.Arch.DispatchAborter.DispatchAborter.__codex_spawn_by_call_id()`
# @used-by :meth:`Df.Harness.Completion.AnswerCheckReceipt.AnswerCheckReceipt.__is_benign_tool_call()`
# @used-by :meth:`Df.Harness.Git.IssueActionExtractor.IssueActionExtractor.__is_call_eligible()`
# @used-by :meth:`Df.Harness.Meta.MetricsSummarizer.MetricsSummarizer.__record_ag_tool_calls()`
# @used-by :meth:`Df.Harness.Perf.AntigravityTimesheetAnalyzer.AntigravityTimesheetAnalyzer.__record_tool_call()`
# @used-by :meth:`Df.Harness.Perf.CodexTimesheetAnalyzer.CodexTimesheetAnalyzer.__record_codex_call()`
# @used-by :meth:`Df.Harness.Platform.Antigravity.ToolTraceReader.ToolTraceReader.__extract_step_event()`
# @used-by :meth:`Df.Harness.Platform.Antigravity.TurnArtifactAdapter.TurnArtifactAdapter.__visit_call()`
# @used-by :meth:`Df.Harness.Platform.Antigravity.TurnScanner.TurnScanner.__record_one_tool_call()`
# @used-by :meth:`Df.Harness.Platform.Codex.ReviewProver.ReviewProver.__collect_matched_prompts()`
# @used-by :meth:`Df.Harness.Platform.Codex.TurnScanner.TurnScanner.__handle_subagent_call()`
# @used-by :meth:`Df.Harness.Platform.Codex.TurnScanner.TurnScanner.__handle_tool_call_row()`
def dfh_parse_tool_args(raw) -> dict:
	parsed = raw
	if isinstance(raw, str):
		try:
			parsed = json.loads(raw)
		except ValueError:
			parsed = {}
	return parsed if isinstance(parsed, dict) else {}
# 2026-12-30
# "Allow DispatchAborter to abort crashed Antigravity reviewers with NUL-corrupted transcripts":
# https://github.com/dmitry-ai/harness/issues/1419
# @used-by :meth:`Df.Harness.Arch.DeadDispatchReaper.DeadDispatchReaper.__find_ag_reviewer_id()`
# @used-by :meth:`Df.Harness.Arch.DispatchAborter.DispatchAborter.__verify_crashed_antigravity()`
# @used-by tests/181–200/189.py::T189::t3
def dfh_read_crashed_jsonl_objects(source: Path) -> tuple[list[Any], bool]:
	r: tuple[list[Any], bool] = ([], False)
	if source.is_file():
		try:
			r = (dfh_read_jsonl_objects(source), False)
		except ValueError:
			r = (JsonlLineCodec.read_file_dicts(source), True)
	return r
# @used-by :func:`Df.Harness.lib.ag_inputs.dfh_load_transcript_inputs()`
# @used-by :func:`Df.Harness.lib.ag_metadata.dfh_native_invocation()`
# @used-by :func:`Df.Harness.lib.ag_review_wait._probe_reviewer_final()`
# @used-by :func:`Df.Harness.lib.ag_review_wait.dfh_reviewer_assigned_package()`
# @used-by :func:`Df.Harness.lib.ag_review_wait.dfh_reviewer_incoming_prompts()`
# @used-by :func:`Df.Harness.lib.completion_child_trace.dfh_scan_child_trace_turn()`
# @used-by :func:`Df.Harness.lib.hook_pre_invocation_ops.dfh_pre_flush_begin_context()`
# @used-by :func:`agent_tools.platforms.antigravity._ag_ops()`
# @used-by :func:`dfh_read_crashed_jsonl_objects()`
# @used-by :meth:`Df.Harness.Arch.DispatchAborter.DispatchAborter.__codex_proof_spawn_args()`
# @used-by :meth:`Df.Harness.Arch.DispatchAborter.DispatchAborter.__trace_response_texts()`
# @used-by :meth:`Df.Harness.Journal.ArtifactBackfillReconciler.ArtifactBackfillReconciler.__load_ag_rows()`
# @used-by :meth:`Df.Harness.Meta.TranscriptReader.TranscriptReader.read_ag_rows()`
# @used-by :meth:`Df.Harness.Platform.Antigravity.ParentBindingSpecification.ParentBindingSpecification.__ancestor_inputs()`
# @used-by :meth:`Df.Harness.Platform.Antigravity.ParentBindingSpecification.ParentBindingSpecification.validate_if_present()`
# @used-by :meth:`Df.Harness.Platform.Antigravity.ReviewProver.ReviewProver.run()`
# @used-by :meth:`Df.Harness.Platform.Antigravity.ToolTraceReader.ToolTraceReader.run()`
# @used-by :meth:`Df.Harness.Platform.Antigravity.TurnScanner.TurnScanner.__load_context()`
# @used-by :meth:`Df.Harness.Platform.Antigravity.TurnScanner.TurnScanner.__resolve_subagent_child()`
# @used-by tests/81–100/93.py::T93::t1
# @used-by tests/81–100/93.py::T93::t2
# @used-by tests/81–100/93.py::T93::t3
# @used-by tests/81–100/99.py::T99::t3
def dfh_read_jsonl_objects(source, *, partial_error=None) -> list:
	hook = PRE_FLUSH_READER_HOOK[0]
	if None is not hook:
		r = hook(source, partial_error=partial_error)
	else:
		# 2026-12-27
		# "Split JSONL records strictly on LF in dfh_read_jsonl_objects":
		# https://github.com/dmitry-ai/harness/issues/1082
		# 2026-12-27
		# "Introduce RFC 8259 LF-only JsonlLineCodec across core trace readers":
		# https://github.com/dmitry-ai/harness/issues/1102
		r = JsonlLineCodec.parse_jsonl_objects(source, partial_error=partial_error)
	return r
