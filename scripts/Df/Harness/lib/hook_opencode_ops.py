# 2026-12-12 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from contextlib import closing
from pathlib import Path
from typing import Any
import json
import re
import sqlite3
# 2026-12-12 "Support OpenCode sessions in Harness lifecycle and PreToolUse hooks": https://github.com/dmitry-ai/harness/issues/692
OPENCODE_SESSION_RE = re.compile(r'^ses_[A-Za-z0-9_-]+$')
_FINAL_FINISH_VALUES = frozenset({'end_turn', 'length', 'stop'})
# @used-by :func:`dfh_oc_load_stop_segment()`
def _has_active_work_on_conn(conn: sqlite3.Connection, sid: str) -> bool:
	child_sql = 'WITH RECURSIVE tree(id) AS (SELECT id FROM session_v2 WHERE parent_id=? UNION SELECT s.id FROM session_v2 s JOIN tree t ON s.parent_id=t.id) SELECT 1 FROM session_v2 WHERE id IN (SELECT id FROM tree) AND time_busy IS NOT NULL AND (time_idle IS NULL OR time_busy > time_idle) LIMIT 1'
	has_child = None is not conn.execute(child_sql, (sid,)).fetchone()
	if has_child:
		r = True
	else:
		job_sql = "WITH RECURSIVE tree(id) AS (SELECT id FROM session_v2 WHERE parent_id=? UNION SELECT s.id FROM session_v2 s JOIN tree t ON s.parent_id=t.id) SELECT 1 FROM job WHERE session_id IN (SELECT id FROM tree UNION SELECT ?) AND status='running' LIMIT 1"
		try:
			r = None is not conn.execute(job_sql, (sid, sid)).fetchone()
		except sqlite3.OperationalError:
			r = False
	return r
# @used-by :func:`_scan_assistant_parts()`
def _is_bg_shell_part(tname: str, pdata: dict[str, Any]) -> bool:
	r = False
	if 'shell' == tname:
		state = pdata.get('state') if isinstance(pdata.get('state'), dict) else {}
		inp = state.get('input') if isinstance(state.get('input'), dict) else {}
		meta = state.get('metadata') if isinstance(state.get('metadata'), dict) else {}
		r = bool(inp.get('background')) or (bool(meta.get('shellID') or meta.get('jobID')) and None is meta.get('exit'))
	return r
# @used-by :func:`_scan_stop_messages()`
def _is_final_stop_assistant(mdata: dict[str, Any], has_tool: bool, has_bg: bool) -> bool:
	finish = str(mdata.get('finish') or '').strip().lower()
	return (not mdata.get('error')) and (not has_bg) and finish in _FINAL_FINISH_VALUES and ((not has_tool) or 'stop' == finish)
# @used-by :func:`_scan_assistant_parts()`
# @used-by :func:`_scan_stop_messages()`
# @used-by :func:`dfh_oc_latest_user_turn()`
def _parse_json_dict(raw: Any) -> dict[str, Any]:
	r: dict[str, Any] = {}
	if isinstance(raw, str) and raw.strip():
		try:
			obj = json.loads(raw)
			if isinstance(obj, dict):
				r = obj
		except ValueError:
			r = {}
	return r
# @used-by :func:`dfh_oc_latest_user_turn()`
# @used-by :func:`dfh_oc_load_stop_segment()`
# @used-by :func:`dfh_oc_session_primary_status()`
def _query_canonical_session(conn: sqlite3.Connection, sid: str) -> tuple[str, str | None] | None:
	row = conn.execute('SELECT id, parent_id FROM session_v2 WHERE id=?', (sid,)).fetchone()
	if None is row:
		row = conn.execute('SELECT id, parent_id FROM session_v2 WHERE LOWER(id)=LOWER(?) LIMIT 1', (sid,)).fetchone()
	return (str(row[0]), str(row[1]) if row[1] else None) if None is not row else None
# @used-by :func:`dfh_resolve_opencode_hook_db()`
def _resolve_db_pair(raw: Path) -> tuple[Path, Path]:
	cand = raw.resolve()
	if cand.is_file() or 'opencode.db' == cand.name.lower() or cand.suffix.lower() in ('.db', '.sqlite', '.sqlite3'):
		r = (cand.parent, cand)
	elif (cand / 'opencode.db').is_file():
		r = (cand, cand / 'opencode.db')
	elif (cand / 'data/opencode/opencode.db').is_file():
		r = (cand / 'data/opencode', cand / 'data/opencode/opencode.db')
	else:
		r = (cand, cand / 'opencode.db')
	return r
# @used-by :func:`_scan_stop_messages()`
def _scan_assistant_parts(conn: sqlite3.Connection, mid: str) -> tuple[str, bool, bool]:
	parts = conn.execute('SELECT type, data FROM session_part WHERE message_id=? ORDER BY ordinal ASC', (mid,)).fetchall()
	chunks: list[str] = []
	has_tool, has_bg = (False, False)
	for ptype, raw_p in parts:
		pdata = _parse_json_dict(raw_p)
		if 'text' == ptype and isinstance(pdata.get('text'), str):
			chunks.append(pdata['text'])
		elif 'tool' == ptype:
			has_tool = True
			tname = str(pdata.get('name') or '')
			if 'subagent' == tname or _is_bg_shell_part(tname, pdata):
				has_bg = True
	return (''.join(chunks), has_tool, has_bg)
# @used-by :func:`dfh_oc_load_stop_segment()`
def _scan_stop_messages(conn: sqlite3.Connection, real_id: str, last_user: int) -> tuple[list[dict[str, Any]], list[dict[str, Any]], str, str]:
	m_rows = conn.execute('SELECT id, type, seq, data FROM session_message WHERE session_id=? AND seq>=? ORDER BY seq ASC, time_created ASC', (real_id, last_user)).fetchall()
	rows, segment = ([], [])
	last_text, post_sub_text = ('', '')
	for mid, mtype, seq, raw_d in m_rows:
		s_int, mdata = (int(seq or 0), _parse_json_dict(raw_d))
		segment.append({'step_index': s_int, 'type': str(mtype or '')})
		if 'user' == mtype:
			rows.append({'content': str(mdata.get('text') or (mdata.get('metadata') or {}).get('displayText') or ''), 'step_index': s_int, 'type': 'USER_INPUT'})
		elif 'assistant' == mtype:
			txt, has_tool, has_bg = _scan_assistant_parts(conn, str(mid))
			if has_bg:
				post_sub_text = ''
			if _is_final_stop_assistant(mdata, has_tool, has_bg) and txt.strip():
				last_text, post_sub_text = (txt, txt)
	return (rows, segment, last_text, post_sub_text)
# @used-by :func:`dfh_resolve_opencode_hook_db()`
# @used-by :meth:`Df.Harness.Hook.WorkspaceContextFacade.WorkspaceContextFacade.__resolve_opencode_context()`
# @used-by :meth:`Df.Harness.Platform.OpenCode.PreToolSnapshotCache.PreToolSnapshotCache.load()`
# @used-by :meth:`Df.Harness.Platform.OpenCode.PreToolSnapshotCache.PreToolSnapshotCache.load_session_meta()`
def dfh_extract_opencode_session_id(payload: Mapping[str, Any]) -> str:
	raw = str(payload.get('conversationId') or payload.get('sessionId') or '').strip()
	return raw if OPENCODE_SESSION_RE.fullmatch(raw) else ''
# @used-by :func:`Df.Harness.lib.hook_opencode_pretool_ops.dfh_oc_extract_tdd_events()`
# @used-by :meth:`Df.Harness.Hook.WorkspaceContextFacade.WorkspaceContextFacade.resolve_hook_context()`
# @used-by :meth:`Df.Harness.Hook.WorkspaceContextFacade.WorkspaceContextFacade.resolve_pre_invocation()`
# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.evaluate()`
def dfh_is_opencode_payload(payload: Any) -> bool:
	r = False
	if isinstance(payload, Mapping):
		plat = str(payload.get('platform') or '').strip().lower()
		if 'opencode' == plat:
			r = True
		elif not str(payload.get('transcriptPath') or '').strip():
			cid = str(payload.get('conversationId') or payload.get('sessionId') or '').strip()
			r = bool(OPENCODE_SESSION_RE.fullmatch(cid)) and bool(str(payload.get('dbPath') or '').strip())
	return r
# @used-by :func:`Df.Harness.lib.hook_opencode_pretool_ops.dfh_oc_fallback_turn_binding()`
# @used-by :func:`Df.Harness.lib.hook_opencode_pretool_ops.dfh_oc_resolve_pre_tool_turn_binding()`
# @used-by :meth:`Df.Harness.Hook.PreInvocationGate.PreInvocationGate.__resolve_step_and_target()`
def dfh_oc_latest_user_turn(db_path: Path | None, session_id: str) -> tuple[int | None, str | None]:
	r: tuple[int | None, str | None] = (None, None)
	sid = str(session_id or '').strip()
	if None is not db_path and db_path.is_file() and sid:
		try:
			with closing(sqlite3.connect(db_path.resolve().as_uri() + '?mode=ro', uri=True, timeout=5)) as conn:
				hit = _query_canonical_session(conn, sid)
				if None is not hit:
					row = conn.execute("SELECT seq, data FROM session_message WHERE session_id=? AND type='user' ORDER BY seq DESC, time_created DESC LIMIT 1", (hit[0],)).fetchone()
					if row and None is not row[0]:
						mdata = _parse_json_dict(row[1])
						r = (int(row[0]), str(mdata.get('text') or (mdata.get('metadata') or {}).get('displayText') or ''))
		except (OSError, sqlite3.Error):
			r = (None, None)
	return r
# @used-by :meth:`Df.Harness.Hook.StopGate.StopGate.__load_opencode_state_context()`
# @used-by :meth:`test_opencode_hooks.OpenCodeLifecycleHooksTests.test_06_stop_gate_lingering_job_finish_parity_and_instance_fallback()`
def dfh_oc_load_stop_segment(db_path: Path | None, session_id: str) -> dict[str, Any] | None:
	r: dict[str, Any] | None = None
	sid = str(session_id or '').strip()
	if None is not db_path and db_path.is_file() and sid:
		try:
			with closing(sqlite3.connect(db_path.resolve().as_uri() + '?mode=ro', uri=True, timeout=5)) as conn:
				hit = _query_canonical_session(conn, sid)
				if None is not hit:
					real_id = hit[0]
					u_row = conn.execute("SELECT MAX(seq) FROM session_message WHERE session_id=? AND type='user'", (real_id,)).fetchone()
					if u_row and None is not u_row[0]:
						last_user = int(u_row[0])
						rows, segment, last_text, post_sub = _scan_stop_messages(conn, real_id, last_user)
						r = {'has_active_work': _has_active_work_on_conn(conn, real_id), 'last_planner_text': last_text, 'last_user_step': last_user, 'post_subagent_planner_text': post_sub, 'rows': rows, 'segment': segment}
		except (OSError, sqlite3.Error):
			r = None
	return r
# @used-by :meth:`Df.Harness.Hook.WorkspaceContextFacade.WorkspaceContextFacade.__resolve_opencode_context()`
def dfh_oc_session_primary_status(db_path: Path | None, session_id: str) -> tuple[str, str]:
	r = ('unavailable', '')
	sid = str(session_id or '').strip()
	if None is not db_path and db_path.is_file() and sid:
		try:
			with closing(sqlite3.connect(db_path.resolve().as_uri() + '?mode=ro', uri=True, timeout=5)) as conn:
				hit = _query_canonical_session(conn, sid)
				if None is not hit:
					r = ('child' if bool(hit[1]) else 'primary', hit[0])
		except (OSError, sqlite3.Error):
			r = ('unavailable', '')
	return r
# @used-by :meth:`Df.Harness.Hook.WorkspaceContextFacade.WorkspaceContextFacade.__resolve_opencode_context()`
# @used-by :meth:`Df.Harness.Platform.OpenCode.PreToolSnapshotCache.PreToolSnapshotCache.load()`
# @used-by :meth:`Df.Harness.Platform.OpenCode.PreToolSnapshotCache.PreToolSnapshotCache.load_session_meta()`
# @used-by :meth:`test_opencode_hooks.OpenCodeLifecycleHooksTests.test_06_stop_gate_lingering_job_finish_parity_and_instance_fallback()`
def dfh_resolve_opencode_hook_db(payload: Mapping[str, Any], *, backend_override: Path | None=None, settings_fn: Any=None) -> tuple[Path | None, Path | None]:
	r: tuple[Path | None, Path | None] = (None, None)
	raw_db = str(payload.get('dbPath') or '').strip()
	if None is not backend_override:
		r = _resolve_db_pair(Path(backend_override))
	elif raw_db:
		r = _resolve_db_pair(Path(raw_db))
	else:
		cid = dfh_extract_opencode_session_id(payload)
		if cid:
			try:
				from Df.Harness.lib.runtime_opencode import dfh_resolve_opencode_paths
				inst = str(payload.get('instance') or '').strip() or None
				info = dfh_resolve_opencode_paths(conversation_id=cid, instance=inst, settings_fn=settings_fn)
				r = (Path(info['data_dir']).resolve(), Path(info['db_path']).resolve())
			except Exception:
				r = (None, None)
	return r
