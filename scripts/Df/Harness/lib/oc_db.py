# 2026-12-12 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from Df.Harness.Runtime.SettingsLoader import SettingsLoader
from Df.Harness.lib.request_binding import dfh_format_binding_diagnostic, dfh_native_project_id, dfh_review_project_id, dfh_scoped_inputs
from Df.Harness.lib.runtime_conversations import OPENCODE_SESSION_RE
from Df.Harness.lib.runtime_opencode import dfh_resolve_opencode_paths
from Df.Harness.lib.trace_common import dfh_local_uri_to_path, dfh_open_readonly_sqlite
from Df.Harness.lib.trace_review import dfh_current_turn_requests, dfh_require_turn_binding
import json
import re
import sqlite3
# 2026-12-12 "Implement OpenCode SQLite TurnScanner and platform adapter core": https://github.com/dmitry-ai/harness/issues/688
_EXIT_CODE_RE = re.compile(r'(?im)^\s*Exit\s+code\s*:\s*-?\d+\b')
_OC_SESSION_ID_FIND_RE = re.compile(r'\b(ses_[A-Za-z0-9_-]{4,})\b')
# @used-by :func:`dfh_oc_part_output_text()`
def _extract_content_chunks(content: Any) -> list[str]:
	if isinstance(content, str):
		r = [content] if content else []
	elif not isinstance(content, list):
		r = []
	else:
		r = [blk['text'] if isinstance(blk, dict) else blk for blk in content if (isinstance(blk, dict) and isinstance(blk.get('text'), str) and blk['text']) or (isinstance(blk, str) and blk)]
	return r
# @used-by :func:`dfh_oc_part_output_text()`
def _extract_error_chunk(raw_err: Any) -> str:
	if not isinstance(raw_err, dict):
		r = raw_err if isinstance(raw_err, str) else ''
	else:
		msg = raw_err.get('message')
		r = str(msg) if msg else json.dumps(raw_err, ensure_ascii=False)
	return r
# @used-by :func:`dfh_oc_part_output_text()`
def _extract_output_chunk(raw_out: Any) -> str:
	if isinstance(raw_out, str):
		r = raw_out
	elif isinstance(raw_out, (dict, list)):
		r = json.dumps(raw_out, ensure_ascii=False)
	else:
		r = ''
	return r
# @used-by :func:`dfh_oc_format_model()`
# @used-by :func:`dfh_oc_session_messages_and_parts()`
def _parse_json_obj(raw: Any) -> dict[str, Any]:
	r: dict[str, Any] = {}
	if isinstance(raw, dict):
		r = raw
	elif isinstance(raw, str) and raw.strip():
		try:
			parsed = json.loads(raw)
			if isinstance(parsed, dict):
				r = parsed
		except ValueError:
			r = {}
	return r
# @used-by :func:`dfh_oc_session_messages_and_parts()`
def _query_session_bundle(db_path: Path, sid: str) -> tuple[dict[str, Any], list[Any], list[Any]]:
	try:
		with dfh_open_readonly_sqlite(db_path, row_factory=sqlite3.Row) as conn:
			s_row = conn.execute('SELECT * FROM session_v2 WHERE id=?', (sid,)).fetchone()
			if None is s_row:
				raise ValueError(f'Native OpenCode session {sid} not found in {db_path}')
			m_rows = conn.execute('SELECT id, session_id, type, seq, time_created, time_updated, data FROM session_message WHERE session_id=? ORDER BY seq ASC, time_created ASC', (sid,)).fetchall()
			p_rows = conn.execute('SELECT message_id, session_id, ordinal, type, call_id, time_created, time_updated, data FROM session_part WHERE session_id=? ORDER BY message_id ASC, ordinal ASC', (sid,)).fetchall()
			r = (dict(s_row), m_rows, p_rows)
	except sqlite3.Error as exc:
		raise ValueError(f'Failed to read native OpenCode database {db_path}: {exc}') from exc
	return r
# @used-by :func:`dfh_oc_request_scope()`
def _user_message_text(msg: dict[str, Any]) -> str:
	data = msg.get('data') if isinstance(msg.get('data'), dict) else {}
	raw = data.get('text')
	if not isinstance(raw, str) or not raw.strip():
		meta = data.get('metadata') if isinstance(data.get('metadata'), dict) else {}
		raw = meta.get('displayText')
	return raw if isinstance(raw, str) else ''
# @used-by :meth:`Df.Harness.Platform.OpenCode.ToolTraceReader.ToolTraceReader.__build_event()`
# @used-by :meth:`Df.Harness.Platform.OpenCode.TurnScanner.TurnScanner.__scan_assistant_msg()`
# @used-by :meth:`Df.Harness.Platform.OpenCode.TurnScanner.TurnScanner.__scan_messages()`
def dfh_ms_to_iso(value: Any) -> str | None:
	r: str | None = None
	if isinstance(value, (int, float)) and (not isinstance(value, bool)) and 0 < value:
		try:
			dt = datetime.fromtimestamp(float(value) / 1000.0, tz=timezone.utc)
			r = dt.strftime('%Y-%m-%dT%H:%M:%S.%f')[:-3] + 'Z'
		except (OSError, OverflowError, ValueError):
			r = None
	return r
# @used-by :func:`dfh_oc_part_output_text()`
# @used-by :meth:`Df.Harness.Platform.OpenCode.TurnScanner.TurnScanner.__handle_bg_shell_synthetic()`
def dfh_oc_append_exit_code(text: str, meta: Any) -> str:
	exit_val = meta.get('exit') if isinstance(meta, dict) else None
	if int is type(exit_val) and (not _EXIT_CODE_RE.search(text)):
		r = f'{text}\nExit code: {exit_val}' if text else f'Exit code: {exit_val}'
	else:
		r = text
	return r
# @used-by :meth:`Df.Harness.Platform.OpenCode.TurnScanner.TurnScanner.__load_context()`
# @used-by :meth:`Df.Harness.Platform.OpenCode.TurnScanner.TurnScanner.__resolve_subagent_child()`
def dfh_oc_child_sessions(db_path: Path, parent_id: str) -> list[dict[str, Any]]:
	r: list[dict[str, Any]] = []
	if OPENCODE_SESSION_RE.fullmatch(str(parent_id or '').strip()) and db_path.is_file():
		try:
			with dfh_open_readonly_sqlite(db_path, row_factory=sqlite3.Row) as conn:
				rows = conn.execute('SELECT * FROM session_v2 WHERE parent_id=? ORDER BY time_created ASC', (parent_id.strip(),)).fetchall()
				r = [dict(row) for row in rows]
		except sqlite3.Error:
			r = []
	return r
# @used-by :meth:`Df.Harness.Arch.OpenCodeCrashVerifier.OpenCodeCrashVerifier.__match_spawn_part()`
# @used-by :meth:`Df.Harness.Platform.OpenCode.ExecutorMetadataReader.ExecutorMetadataReader.__match_spawn_part()`
# @used-by :meth:`Df.Harness.Platform.OpenCode.ReviewProver.ReviewProver.__match_spawn_prompt()`
# @used-by :meth:`Df.Harness.Platform.OpenCode.TurnScanner.TurnScanner.__extract_child_grand_ids()`
# @used-by :meth:`Df.Harness.Platform.OpenCode.TurnScanner.TurnScanner.__record_subagent_spawns()`
def dfh_oc_extract_subagent_session_ids(text: str, *, exclude: str | None=None) -> list[str]:
	if not isinstance(text, str) or not text:
		r: list[str] = []
	else:
		r = list(dict.fromkeys((sid for sid in _OC_SESSION_ID_FIND_RE.findall(text) if sid != exclude)))
	return r
# @used-by :meth:`Df.Harness.Platform.OpenCode.ExecutorMetadataReader.ExecutorMetadataReader.__extract_history_and_sources()`
# @used-by :meth:`Df.Harness.Platform.OpenCode.ExecutorMetadataReader.ExecutorMetadataReader.__parent_model_before()`
# @used-by :meth:`Df.Harness.Platform.OpenCode.ExecutorMetadataReader.ExecutorMetadataReader.__resolve_primary_requested()`
# @used-by :meth:`Df.Harness.Platform.OpenCode.TurnScanner.TurnScanner.__scan_assistant_msg()`
# @used-by :meth:`Df.Harness.Platform.OpenCode.TurnScanner.TurnScanner.__start_turn()`
def dfh_oc_format_model(raw_model: Any) -> tuple[str | None, str | None]:
	obj = _parse_json_obj(raw_model)
	mid = str(obj.get('id') or obj.get('modelID') or '').strip()
	pid = str(obj.get('providerID') or '').strip()
	var = str(obj.get('variant') or '').strip()
	model_s = f'{pid}/{mid}' if pid and mid else (mid or None)
	return (model_s, var or None)
# @used-by :func:`agent_tools.platforms.opencode.native_requests()`
def dfh_oc_native_requests(root, conversation_id: str, *, backend=None, instance=None, settings_fn=None) -> list[dict]:
	paths = dfh_oc_paths(backend, instance=instance, conversation_id=conversation_id, settings_fn=settings_fn)
	db_path = Path(paths['db_path']).resolve()
	session, messages, _ = dfh_oc_session_messages_and_parts(db_path, conversation_id)
	selected, _, _ = dfh_oc_request_scope(root, session, messages)
	return dfh_current_turn_requests(selected, conversation_id, 'opencode-ui', 'Native OpenCode requests do not identify this project; open the session in the exact project directory or pass its /upwork-init URL', id_fmt='opencode:{cid}:{idx}', extra={'native_db_path': str(db_path)})
# @used-by :meth:`Df.Harness.Arch.OpenCodeCrashVerifier.OpenCodeCrashVerifier.__match_spawn_part()`
# @used-by :meth:`Df.Harness.Platform.OpenCode.ExecutorMetadataReader.ExecutorMetadataReader.__match_spawn_part()`
# @used-by :meth:`Df.Harness.Platform.OpenCode.ReviewProver.ReviewProver.__extract_part_receipts()`
# @used-by :meth:`Df.Harness.Platform.OpenCode.ReviewProver.ReviewProver.__match_spawn_prompt()`
# @used-by :meth:`Df.Harness.Platform.OpenCode.ToolTraceReader.ToolTraceReader.__build_event()`
# @used-by :meth:`Df.Harness.Platform.OpenCode.TurnScanner.TurnScanner.__record_tool_part()`
# @used-by :meth:`Df.Harness.Platform.OpenCode.TurnScanner.TurnScanner.__visit_one_subagent_part()`
def dfh_oc_part_output_text(part_data: dict[str, Any]) -> str:
	state = part_data.get('state') if isinstance(part_data.get('state'), dict) else {}
	chunks = _extract_content_chunks(state.get('content'))
	out_s = _extract_output_chunk(state.get('output'))
	if out_s:
		chunks.append(out_s)
	err_s = _extract_error_chunk(state.get('error'))
	if err_s or 'error' == state.get('status'):
		chunks.append(f'Encountered error in tool execution: {err_s}' if err_s else 'Encountered error in tool execution:')
	return dfh_oc_append_exit_code('\n'.join(chunks), state.get('metadata'))
# @used-by :func:`Df.Harness.lib.completion_core._native_companion_dbs()`
# @used-by :func:`dfh_oc_native_requests()`
# @used-by :func:`dfh_oc_require_current_binding()`
# @used-by :meth:`Df.Harness.Arch.OpenCodeCrashVerifier.OpenCodeCrashVerifier.verify_crashed()`
# @used-by :meth:`Df.Harness.Platform.OpenCode.ExecutorMetadataReader.ExecutorMetadataReader.run()`
# @used-by :meth:`Df.Harness.Platform.OpenCode.ReviewProver.ReviewProver.run()`
# @used-by :meth:`Df.Harness.Platform.OpenCode.TitleSyncer.TitleSyncer.__sync_live()`
# @used-by :meth:`Df.Harness.Platform.OpenCode.ToolTraceReader.ToolTraceReader.run()`
# @used-by :meth:`Df.Harness.Platform.OpenCode.TurnScanner.TurnScanner.__init__()`
def dfh_oc_paths(backend=None, *, instance=None, conversation_id=None, settings_fn=None) -> dict[str, Any]:
	load_cfg = settings_fn if None is not settings_fn else (lambda: SettingsLoader().run())
	return dfh_resolve_opencode_paths(backend, instance=instance, conversation_id=conversation_id, settings_fn=load_cfg)
# @used-by :func:`dfh_oc_native_requests()`
# @used-by :func:`dfh_oc_require_current_binding()`
# @used-by :meth:`Df.Harness.Platform.OpenCode.TurnScanner.TurnScanner.__load_context()`
def dfh_oc_request_scope(root, session: dict[str, Any], messages: list[dict[str, Any]], *, until=None, identifier=None):
	job_id = identifier if None is not identifier else dfh_native_project_id(root)
	raw_dir = str(session.get('directory') or '').strip()
	roots = [(0, str(dfh_local_uri_to_path(raw_dir)), 'opencode-session-dir')] if raw_dir else []
	inputs = [(int(m.get('seq') or 0), txt) for m in messages if 'user' == m.get('type') and (None is until or int(m.get('seq') or 0) <= until) for txt in (_user_message_text(m),) if txt.strip()]
	return dfh_scoped_inputs(root, job_id, inputs, roots, until=until)
# @used-by :func:`agent_tools.platforms.opencode.require_current_binding()`
# @used-by :meth:`Df.Harness.Platform.OpenCode.ReviewProver.ReviewProver.run()`
def dfh_oc_require_current_binding(root, conversation_id: str, *, backend=None, instance=None, session=None, messages=None, until=None, role: str='AA', settings_fn=None):
	if None is not session and None is not messages:
		sess_val, msgs_val = (session, messages)
	else:
		paths = dfh_oc_paths(backend, instance=instance, conversation_id=conversation_id, settings_fn=settings_fn)
		sess_val, msgs_val, _ = dfh_oc_session_messages_and_parts(Path(paths['db_path']).resolve(), conversation_id)
	job_id = dfh_review_project_id(root, role=role)
	selected, active, binding = dfh_oc_request_scope(root, sess_val, msgs_val, until=until, identifier=job_id)
	diag = dfh_format_binding_diagnostic(str(Path(root).resolve()), binding, expected_job_id=job_id)
	return dfh_require_turn_binding(selected, active, binding, f'Native OpenCode session is currently bound to another project or no exact project root ({diag})')
# @used-by :func:`dfh_oc_native_requests()`
# @used-by :func:`dfh_oc_require_current_binding()`
# @used-by :meth:`Df.Harness.Arch.OpenCodeCrashVerifier.OpenCodeCrashVerifier.verify_crashed()`
# @used-by :meth:`Df.Harness.Platform.OpenCode.ExecutorMetadataReader.ExecutorMetadataReader.__resolve_child_requested()`
# @used-by :meth:`Df.Harness.Platform.OpenCode.ExecutorMetadataReader.ExecutorMetadataReader.run()`
# @used-by :meth:`Df.Harness.Platform.OpenCode.ReviewProver.ReviewProver.run()`
# @used-by :meth:`Df.Harness.Platform.OpenCode.ToolTraceReader.ToolTraceReader.run()`
# @used-by :meth:`Df.Harness.Platform.OpenCode.TurnScanner.TurnScanner.__load_context()`
# @used-by :meth:`Df.Harness.Platform.OpenCode.TurnScanner.TurnScanner.__resolve_subagent_child()`
def dfh_oc_session_messages_and_parts(db_path: Path, session_id: str) -> tuple[dict[str, Any], list[dict[str, Any]], dict[str, list[dict[str, Any]]]]:
	sid = str(session_id or '').strip()
	if not OPENCODE_SESSION_RE.fullmatch(sid):
		raise ValueError('Exact native OpenCode session ID (ses_*) required')
	if not db_path.is_file():
		raise ValueError(f'Native OpenCode database not found: {db_path}')
	session, m_rows, p_rows = _query_session_bundle(db_path, sid)
	messages = [{**dict(row), 'data': _parse_json_obj(row['data'])} for row in m_rows]
	parts_by_msg: dict[str, list[dict[str, Any]]] = {}
	for row in p_rows:
		parts_by_msg.setdefault(str(row['message_id']), []).append({**dict(row), 'data': _parse_json_obj(row['data'])})
	return (session, messages, parts_by_msg)
