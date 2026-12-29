# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from Df.Harness.lib.oc_db import dfh_ms_to_iso
from Df.Harness.lib.trace_common import dfh_open_readonly_sqlite
import json
import sqlite3
# 2026-12-29
# "Extract OpenCode SessionLivenessHelper for single-turn completion":
# https://github.com/dmitry-ai/harness/issues/1220
class SessionLivenessHelper:
	__ACTIVE_CHILD_SQL = 'WITH RECURSIVE tree(id) AS (SELECT id FROM session_v2 WHERE parent_id=? UNION SELECT s.id FROM session_v2 s JOIN tree t ON s.parent_id=t.id) SELECT 1 FROM session_v2 WHERE id IN (SELECT id FROM tree) AND time_busy IS NOT NULL AND (time_idle IS NULL OR time_idle < time_busy) LIMIT 1'
	__RUNNING_JOB_SQL = "WITH RECURSIVE tree(id) AS (SELECT id FROM session_v2 WHERE parent_id=? UNION SELECT s.id FROM session_v2 s JOIN tree t ON s.parent_id=t.id) SELECT 1 FROM job WHERE session_id IN (SELECT id FROM tree UNION SELECT ?) AND status='running' LIMIT 1"
	# 2026-12-29
	# "Extract OpenCode SessionLivenessHelper for single-turn completion":
	# https://github.com/dmitry-ai/harness/issues/1220
	# @used-by :meth:`SessionLivenessHelper.__record_assistant_bg_shells()`
	# @used-by :meth:`SessionLivenessHelper.__visit_bg_msg()`
	@staticmethod
	def __parse_json_dict(raw: Any) -> dict[str, Any]:
		r: dict[str, Any] = {}
		if isinstance(raw, str) and raw.strip():
			try:
				parsed = json.loads(raw)
				if isinstance(parsed, dict):
					r = parsed
			except ValueError:
				r = {}
		return r
	# 2026-12-29
	# "Extract OpenCode SessionLivenessHelper for single-turn completion":
	# https://github.com/dmitry-ai/harness/issues/1220
	# @used-by :meth:`SessionLivenessHelper.__visit_bg_msg()`
	@classmethod
	def __record_assistant_bg_shells(cls, conn: sqlite3.Connection, mid: str, pending: set[str]) -> None:
		for (p_raw,) in conn.execute("SELECT data FROM session_part WHERE message_id=? AND type='tool'", (mid,)).fetchall():
			pdata = cls.__parse_json_dict(p_raw)
			state = pdata.get('state') if 'shell' == pdata.get('name') and isinstance(pdata.get('state'), Mapping) else None
			meta = state.get('metadata') if None is not state and 'error' != state.get('status') and isinstance(state.get('metadata'), Mapping) else None
			if None is not meta and None is meta.get('exit') and (sh_id := cls.__shell_id(meta)):
				pending.add(sh_id)
	# 2026-12-29
	# "Extract OpenCode SessionLivenessHelper for single-turn completion":
	# https://github.com/dmitry-ai/harness/issues/1220
	# @used-by :meth:`SessionLivenessHelper.__record_assistant_bg_shells()`
	# @used-by :meth:`SessionLivenessHelper.__visit_bg_msg()`
	@staticmethod
	def __shell_id(meta: Mapping[str, Any]) -> str:
		return str(meta.get('shellID') or meta.get('jobID') or '').strip()
	# 2026-12-29
	# "Extract OpenCode SessionLivenessHelper for single-turn completion":
	# https://github.com/dmitry-ai/harness/issues/1220
	# @used-by :meth:`SessionLivenessHelper.has_pending_bg_shell()`
	@classmethod
	def __visit_bg_msg(cls, conn: sqlite3.Connection, row: tuple[Any, ...], pending: set[str]) -> None:
		mid, mtype, raw_data = (str(row[0]), str(row[1] or ''), row[2])
		if 'assistant' == mtype:
			cls.__record_assistant_bg_shells(conn, mid, pending)
		elif 'synthetic' == mtype:
			meta = cls.__parse_json_dict(raw_data).get('metadata')
			if isinstance(meta, Mapping) and 'shell' == str(meta.get('source') or '').strip().lower() and (sh_id := cls.__shell_id(meta)):
				pending.discard(sh_id)
	# 2026-12-29
	# "Extract OpenCode SessionLivenessHelper for single-turn completion":
	# https://github.com/dmitry-ai/harness/issues/1220
	# @used-by :meth:`SessionLivenessHelper.idle_outcome_if_ready()`
	# @used-by :meth:`SessionLivenessHelper.is_session_busy_on_conn()`
	@classmethod
	def has_active_child(cls, conn: sqlite3.Connection, real_sid: str) -> bool:
		return None is not conn.execute(cls.__ACTIVE_CHILD_SQL, (real_sid,)).fetchone()
	# 2026-12-29
	# "Extract OpenCode SessionLivenessHelper for single-turn completion":
	# https://github.com/dmitry-ai/harness/issues/1220
	# @used-by :meth:`Df.Harness.Journal.OpenCodeLiveness.OpenCodeLiveness.__classify_on_conn()`
	@classmethod
	def has_pending_bg_shell(cls, conn: sqlite3.Connection, real_sid: str, start_step: int) -> bool:
		pending: set[str] = set()
		try:
			rows = conn.execute("SELECT id, type, data FROM session_message WHERE session_id=? AND seq>? AND type IN ('assistant', 'synthetic') ORDER BY seq ASC", (real_sid, start_step)).fetchall()
			for row in rows:
				cls.__visit_bg_msg(conn, row, pending)
		except sqlite3.OperationalError:
			pending.clear()
		return bool(pending)
	# 2026-12-29
	# "Extract OpenCode SessionLivenessHelper for single-turn completion":
	# https://github.com/dmitry-ai/harness/issues/1220
	# @used-by :meth:`SessionLivenessHelper.idle_outcome_if_ready()`
	# @used-by :meth:`SessionLivenessHelper.is_session_busy_on_conn()`
	@classmethod
	def has_running_job(cls, conn: sqlite3.Connection, real_sid: str) -> bool:
		try:
			r = None is not conn.execute(cls.__RUNNING_JOB_SQL, (real_sid, real_sid)).fetchone()
		except sqlite3.OperationalError:
			r = False
		return r
	# 2026-12-29
	# "Extract OpenCode SessionLivenessHelper for single-turn completion":
	# https://github.com/dmitry-ai/harness/issues/1220
	# @used-by :meth:`SessionLivenessHelper.resolve_idle_tail()`
	@classmethod
	def idle_outcome_if_ready(cls, db_path: Path, session: Mapping[str, Any]) -> str | None:
		sid = str(session.get('id') or '').strip()
		t_busy, t_idle = (session.get('time_busy'), session.get('time_idle'))
		r: str | None = None
		if sid and cls.is_session_idle_timestamps(t_busy, t_idle) and db_path.is_file():
			try:
				with dfh_open_readonly_sqlite(db_path) as conn:
					if (not cls.has_active_child(conn, sid)) and (not cls.has_running_job(conn, sid)):
						r = cls.normalize_idle_outcome(session.get('idle_outcome'))
			except (OSError, sqlite3.Error):
				r = None
		return r
	# 2026-12-29
	# "Extract OpenCode SessionLivenessHelper for single-turn completion":
	# https://github.com/dmitry-ai/harness/issues/1220
	# @used-by :meth:`SessionLivenessHelper.is_session_busy_on_conn()`
	# @used-by :meth:`SessionLivenessHelper.is_session_idle_timestamps()`
	@staticmethod
	def is_busy_timestamps(t_busy: Any, t_idle: Any) -> bool:
		return None is not t_busy and (None is t_idle or t_idle < t_busy)
	# 2026-12-29
	# "Extract OpenCode SessionLivenessHelper for single-turn completion":
	# https://github.com/dmitry-ai/harness/issues/1220
	# @used-by :meth:`Df.Harness.Journal.OpenCodeLiveness.OpenCodeLiveness.__classify_on_conn()`
	@classmethod
	def is_session_busy_on_conn(cls, conn: sqlite3.Connection, real_sid: str, t_busy: Any, t_idle: Any) -> bool:
		return cls.is_busy_timestamps(t_busy, t_idle) or cls.has_active_child(conn, real_sid) or cls.has_running_job(conn, real_sid)
	# 2026-12-29
	# "Extract OpenCode SessionLivenessHelper for single-turn completion":
	# https://github.com/dmitry-ai/harness/issues/1220
	# @used-by :meth:`Df.Harness.Journal.OpenCodeLiveness.OpenCodeLiveness.__classify_on_conn()`
	# @used-by :meth:`SessionLivenessHelper.idle_outcome_if_ready()`
	@classmethod
	def is_session_idle_timestamps(cls, t_busy: Any, t_idle: Any) -> bool:
		return None is not t_idle and (not cls.is_busy_timestamps(t_busy, t_idle))
	# 2026-12-29
	# "Extract OpenCode SessionLivenessHelper for single-turn completion":
	# https://github.com/dmitry-ai/harness/issues/1220
	# @used-by :meth:`Df.Harness.Journal.OpenCodeLiveness.OpenCodeLiveness.__classify_on_conn()`
	# @used-by :meth:`SessionLivenessHelper.idle_outcome_if_ready()`
	@staticmethod
	def normalize_idle_outcome(raw: Any) -> str:
		return str(raw or '').strip().lower() or 'succeeded'
	# 2026-12-29
	# "Extract OpenCode SessionLivenessHelper for single-turn completion":
	# https://github.com/dmitry-ai/harness/issues/1220
	# @used-by :meth:`Df.Harness.Platform.OpenCode.TurnScanner.TurnScanner.__scan_messages()`
	@classmethod
	def resolve_idle_tail(cls, db_path: Path, session: Mapping[str, Any], cur: Mapping[str, Any] | None, acc: Mapping[str, Any] | None) -> tuple[int, str, str | None] | None:
		r: tuple[int, str, str | None] | None = None
		if None is not cur and None is not acc and None is cur['completion_step'] and cur['response'] and None is not cur['final_step'] and (not acc['bg_shell_index']):
			outcome = cls.idle_outcome_if_ready(db_path, session)
			if None is not outcome:
				r = (int(cur['final_step']), outcome, cur['response_timestamp'] or dfh_ms_to_iso(session.get('time_idle')))
		return r