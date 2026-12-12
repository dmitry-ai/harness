# 2026-12-12 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from contextlib import closing
from pathlib import Path
from typing import Any
from Df.Harness.lib.runtime_opencode import dfh_resolve_opencode_paths
import json
import sqlite3
# 2026-12-12 "Wire OpenCode into Harness turn completion lifecycle and liveness probing": https://github.com/dmitry-ai/harness/issues/690
class OpenCodeLiveness:
	__DEFAULT_STATES = {'done': 'idle_has_completed_turns', 'missing': 'conversation_missing_or_killed', 'none': 'idle_no_completed_turns', 'not_idle': 'not_idle', 'running': 'running_live', 'unavail': 'summary_db_unavailable'}
	__FINAL_FINISH = frozenset({'end_turn', 'length', 'stop'})
	# @used-by :meth:`OpenCodeLiveness.__turn_has_final_completion()`
	@classmethod
	def __apply_non_user_msg(cls, conn: sqlite3.Connection, mid: str, mtype: str, raw_data: Any, state: tuple[bool, bool, bool]) -> tuple[bool, bool, bool]:
		has_resp, idle_seen, completed = state
		if 'idle' == mtype:
			out_raw = cls.__safe_json_dict(raw_data).get('outcome')
			out_s = str(out_raw).strip().lower() if out_raw else 'succeeded'
			r = (has_resp, True, has_resp and 'succeeded' == out_s)
		elif mtype in ('assistant', 'compaction', 'synthetic'):
			if idle_seen:
				has_resp, idle_seen, completed = (False, False, False)
			if 'assistant' == mtype and cls.__assistant_is_final(conn, mid, cls.__safe_json_dict(raw_data)):
				has_resp = True
			r = (has_resp, idle_seen, completed)
		else:
			r = state
		return r
	# @used-by :meth:`OpenCodeLiveness.__apply_non_user_msg()`
	@classmethod
	def __assistant_is_final(cls, conn: sqlite3.Connection, msg_id: str, data: dict[str, Any]) -> bool:
		finish = str(data.get('finish') or '').strip().lower()
		r = False
		if finish in cls.__FINAL_FINISH and (not data.get('error')):
			p_rows = conn.execute("SELECT type, data FROM session_part WHERE message_id=? AND type IN ('text', 'tool')", (msg_id,)).fetchall()
			has_tool = any(('tool' == p[0] for p in p_rows))
			if not has_tool or 'stop' == finish:
				r = any(('text' == p[0] and bool(str(cls.__safe_json_dict(p[1]).get('text') or '').strip()) for p in p_rows))
		return r
	# @used-by :meth:`OpenCodeLiveness.classify()`
	@classmethod
	def __classify_on_conn(cls, conn: sqlite3.Connection, start_step: int, row: tuple[Any, ...], eff: dict[str, str]) -> str:
		real_sid, t_busy, t_idle, outcome = (str(row[0]), row[1], row[2], row[3])
		out_low = str(outcome or '').strip().lower()
		if (None is not t_busy and (None is t_idle or t_idle < t_busy)) or cls.__has_active_child(conn, real_sid) or cls.__has_running_job(conn, real_sid):
			r = eff['running']
		elif cls.__turn_has_final_completion(conn, real_sid, start_step):
			r = eff['done']
		else:
			r = eff['none'] if None is not t_idle and out_low in ('failed', 'interrupted', 'succeeded') else eff['not_idle']
		return r
	# @used-by :meth:`OpenCodeLiveness.__classify_on_conn()`
	@staticmethod
	def __has_active_child(conn: sqlite3.Connection, real_sid: str) -> bool:
		row = conn.execute('WITH RECURSIVE tree(id) AS (SELECT id FROM session_v2 WHERE parent_id=? UNION SELECT s.id FROM session_v2 s JOIN tree t ON s.parent_id=t.id) SELECT 1 FROM session_v2 WHERE id IN (SELECT id FROM tree) AND time_busy IS NOT NULL AND (time_idle IS NULL OR time_idle < time_busy) LIMIT 1', (real_sid,)).fetchone()
		return None is not row
	# @used-by :meth:`OpenCodeLiveness.__classify_on_conn()`
	@staticmethod
	def __has_running_job(conn: sqlite3.Connection, real_sid: str) -> bool:
		try:
			row = conn.execute("WITH RECURSIVE tree(id) AS (SELECT id FROM session_v2 WHERE parent_id=? UNION SELECT s.id FROM session_v2 s JOIN tree t ON s.parent_id=t.id) SELECT 1 FROM job WHERE session_id IN (SELECT id FROM tree UNION SELECT ?) AND status='running' LIMIT 1", (real_sid, real_sid)).fetchone()
			r = None is not row
		except sqlite3.OperationalError:
			r = False
		return r
	# @used-by :meth:`OpenCodeLiveness.classify()`
	@staticmethod
	def __query_session_row(conn: sqlite3.Connection, cid: str) -> tuple[Any, ...] | None:
		row = conn.execute('SELECT id, time_busy, time_idle, idle_outcome FROM session_v2 WHERE id=?', (cid,)).fetchone()
		return row if None is not row else conn.execute('SELECT id, time_busy, time_idle, idle_outcome FROM session_v2 WHERE lower(id)=? LIMIT 1', (cid.lower(),)).fetchone()
	# @used-by :meth:`OpenCodeLiveness.__apply_non_user_msg()`
	# @used-by :meth:`OpenCodeLiveness.__assistant_is_final()`
	@staticmethod
	def __safe_json_dict(raw: Any) -> dict[str, Any]:
		r: dict[str, Any] = {}
		if isinstance(raw, str) and raw.strip():
			try:
				parsed = json.loads(raw)
				if isinstance(parsed, dict):
					r = parsed
			except ValueError:
				r = {}
		return r
	# @used-by :meth:`OpenCodeLiveness.__classify_on_conn()`
	@classmethod
	def __turn_has_final_completion(cls, conn: sqlite3.Connection, real_sid: str, start_step: int) -> bool:
		rows = conn.execute("SELECT id, type, data FROM session_message WHERE session_id=? AND seq>? AND type!='system' ORDER BY seq ASC", (real_sid, start_step)).fetchall()
		has_resp, idle_seen, completed = (False, False, False)
		for mid, mtype, raw_data in rows:
			if 'user' == mtype:
				if idle_seen or has_resp:
					completed = completed or (not idle_seen)
					break
			else:
				has_resp, idle_seen, completed = cls.__apply_non_user_msg(conn, str(mid), str(mtype or ''), raw_data, (has_resp, idle_seen, completed))
		return completed
	# @used-by :meth:`Df.Harness.Journal.LivenessProbe.LivenessProbe.classify_opencode_liveness()`
	@classmethod
	def classify(cls, st: Mapping[str, Any], cid: str, start_step: int, states: dict[str, str] | None=None) -> str:
		eff = cls.__DEFAULT_STATES if None is states else states
		db_path = cls.resolve_db(st, cid)
		if None is db_path or (not db_path.is_file()):
			r = eff['unavail']
		else:
			try:
				with closing(sqlite3.connect(db_path.resolve().as_uri() + '?mode=ro', uri=True, timeout=5)) as conn:
					row = cls.__query_session_row(conn, cid)
					r = eff['missing'] if None is row else cls.__classify_on_conn(conn, start_step, row, eff)
			except (OSError, ValueError, sqlite3.Error):
				r = eff['unavail']
		return r
	# @used-by :meth:`OpenCodeLiveness.classify()`
	@staticmethod
	def resolve_db(st: Mapping[str, Any], cid: str) -> Path | None:
		backend_raw = str(st.get('native_backend') or '').strip()
		r: Path | None = None
		if backend_raw:
			bp = Path(backend_raw)
			cand = bp if bp.is_file() else bp / 'opencode.db'
			r = cand if cand.is_file() else None
		if None is r:
			try:
				cand2 = Path(dfh_resolve_opencode_paths(backend=backend_raw or None, conversation_id=cid)['db_path'])
				r = cand2 if cand2.is_file() else None
			except (OSError, ValueError, KeyError):
				r = None
		return r
