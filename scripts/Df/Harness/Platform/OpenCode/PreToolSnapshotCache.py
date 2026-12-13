# 2026-12-13 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-13 "Eliminate redundant OpenCode PreToolUse scanning and outcome regex overhead": https://github.com/dmitry-ai/harness/issues/698
from __future__ import annotations
from collections.abc import Iterator, Mapping
from contextlib import closing, contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from Df.Harness.lib.oc_turn_window import dfh_oc_current_turn_user_rows, dfh_oc_user_text
import json
import sqlite3
class PreToolSnapshotCache:
	__META_CACHE: ContextVar[dict[tuple[str, str], tuple[str, str | None, str, str | None]] | None] = ContextVar('df_oc_pretool_meta_cache', default=None)
	__SCOPED_CACHE: ContextVar[dict[tuple[str, str], dict[str, Any]] | None] = ContextVar('df_oc_pretool_snapshot_cache', default=None)
	# @used-by :meth:`PreToolSnapshotCache.__load_from_conn()`
	# @used-by :meth:`PreToolSnapshotCache.__query_session_meta()`
	@staticmethod
	def __ms_to_iso(raw_ms: Any) -> str | None:
		r: str | None = None
		if isinstance(raw_ms, (int, float)) and (not isinstance(raw_ms, bool)) and 0 < raw_ms:
			r = datetime.fromtimestamp(float(raw_ms) / 1000.0, tz=timezone.utc).isoformat()
		return r
	# @used-by :meth:`PreToolSnapshotCache.__load_from_conn()`
	@staticmethod
	def __parse_json_obj(raw: Any) -> dict[str, Any]:
		r: dict[str, Any] = {}
		if isinstance(raw, str) and raw.strip():
			try:
				obj = json.loads(raw)
				if isinstance(obj, dict):
					r = obj
			except ValueError:
				r = {}
		return r
	# @used-by :meth:`PreToolSnapshotCache.__load_from_conn()`
	# @used-by :meth:`PreToolSnapshotCache.__load_meta_from_conn()`
	@classmethod
	def __query_session_meta(cls, conn: sqlite3.Connection, cid: str) -> tuple[str, str | None, str, str | None] | None:
		row = conn.execute('SELECT id, parent_id, directory FROM session_v2 WHERE id=?', (cid,)).fetchone()
		if None is row:
			row = conn.execute('SELECT id, parent_id, directory FROM session_v2 WHERE LOWER(id)=LOWER(?) LIMIT 1', (cid,)).fetchone()
		r: tuple[str, str | None, str, str | None] | None = None
		if None is not row:
			real_id = str(row[0])
			root_p = cls.__walk_root_parent(conn, str(row[1] or '').strip() or None, real_id) if row[1] else None
			p_ts = None
			if None is not root_p:
				ts_row = conn.execute("SELECT MAX(time_created) FROM session_message WHERE session_id=? AND type='user'", (root_p,)).fetchone()
				p_ts = cls.__ms_to_iso(ts_row[0]) if ts_row and None is not ts_row[0] else None
			r = (real_id, root_p, str(row[2] or '').strip(), p_ts)
		return r
	# @used-by :meth:`PreToolSnapshotCache.__query_session_meta()`
	@staticmethod
	def __walk_root_parent(conn: sqlite3.Connection, start_parent: str | None, self_id: str) -> str | None:
		cur, root_p = (str(start_parent or '').strip(), None)
		seen: set[str] = {self_id.strip().lower()} if self_id.strip() else set()
		for _ in range(8):
			if not cur:
				break
			if cur.lower() in seen:
				root_p = None
				break
			seen.add(cur.lower())
			row = conn.execute('SELECT id, parent_id FROM session_v2 WHERE id=?', (cur,)).fetchone()
			if None is row:
				row = conn.execute('SELECT id, parent_id FROM session_v2 WHERE LOWER(id)=LOWER(?) LIMIT 1', (cur,)).fetchone()
			if None is row:
				root_p = cur
				break
			root_p, cur = (str(row[0]), str(row[1] or '').strip())
		return root_p
	# @used-by :meth:`PreToolSnapshotCache.load_session_meta()`
	@classmethod
	def __lookup_cached_meta(cls, ckey: tuple[str, str]) -> tuple[bool, tuple[str, str | None, str, str | None] | None]:
		scache, mcache = (cls.__SCOPED_CACHE.get(), cls.__META_CACHE.get())
		if None is not scache and ckey in scache:
			s = scache[ckey]
			r: tuple[bool, tuple[str, str | None, str, str | None] | None] = (True, (s['real_id'], s['root_parent'], s['sess_dir'], s['parent_ts']))
		elif None is not mcache and ckey in mcache:
			r = (True, mcache[ckey])
		else:
			r = (False, None)
		return r
	# @used-by :meth:`PreToolSnapshotCache.load_session_meta()`
	@classmethod
	def __load_meta_from_conn(cls, db_p: Path, cid: str) -> tuple[str, str | None, str, str | None] | None:
		r: tuple[str, str | None, str, str | None] | None = None
		try:
			with closing(sqlite3.connect(db_p.resolve().as_uri() + '?mode=ro', uri=True, timeout=5)) as conn:
				r = cls.__query_session_meta(conn, cid)
		except (OSError, sqlite3.Error):
			r = None
		return r
	# @used-by :meth:`PreToolSnapshotCache.load()`
	@classmethod
	def __load_from_conn(cls, data_dir: Path, db_p: Path, cid: str) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		try:
			with closing(sqlite3.connect(db_p.resolve().as_uri() + '?mode=ro', uri=True, timeout=5)) as conn:
				meta = cls.__query_session_meta(conn, cid)
				if None is not meta:
					real_id, root_p, sess_dir, parent_ts = meta
					u_rows = dfh_oc_current_turn_user_rows(conn, real_id)
					start_iso, reqs, parts = (None, [], [])
					if u_rows:
						last_u, start_iso = (u_rows[0][0], cls.__ms_to_iso(u_rows[0][1]))
						reqs = [{'text': t} for t in (dfh_oc_user_text(row[2]) for row in u_rows) if t.strip()]
						p_rows = conn.execute("SELECT m.seq, p.ordinal, p.data, m.time_created FROM session_message m JOIN session_part p ON p.message_id=m.id WHERE m.session_id=? AND m.seq>=? AND p.type='tool' ORDER BY m.seq ASC, p.ordinal ASC", (real_id, last_u)).fetchall()
						parts = [(int(s or 0), o if int is type(o) else None, cls.__parse_json_obj(d), ts) for s, o, d, ts in p_rows]
					r = {'data_dir': data_dir, 'db_path': db_p, 'loaded_ok': bool(u_rows), 'parent_ts': parent_ts, 'parts': parts, 'real_id': real_id, 'requests': reqs, 'root_parent': root_p, 'sess_dir': sess_dir, 'start_iso': start_iso}
		except (OSError, sqlite3.Error):
			r = None
		return r
	# @used-by :func:`Df.Harness.lib.hook_opencode_pretool_ops.dfh_oc_extract_issue_first_events()`
	# @used-by :func:`Df.Harness.lib.hook_opencode_pretool_ops.dfh_oc_extract_tdd_events()`
	@classmethod
	def load(cls, payload: Mapping[str, Any], raw_cid: str | None=None, *, backend_override: Path | None=None, settings_fn: Any=None) -> dict[str, Any] | None:
		from Df.Harness.lib.hook_opencode_ops import dfh_extract_opencode_session_id, dfh_resolve_opencode_hook_db
		cid = str(raw_cid or '').strip() or dfh_extract_opencode_session_id(payload)
		r: dict[str, Any] | None = None
		if cid:
			data_dir, db_p = dfh_resolve_opencode_hook_db(payload, backend_override=backend_override, settings_fn=settings_fn)
			if None is not data_dir and None is not db_p and db_p.is_file():
				cache = cls.__SCOPED_CACHE.get()
				ckey = (str(db_p.resolve()), cid.lower())
				if None is not cache and ckey in cache:
					r = cache[ckey]
				else:
					r = cls.__load_from_conn(data_dir, db_p, cid)
					if None is not cache and None is not r:
						cache[ckey] = r
		return r
	# @used-by :func:`Df.Harness.lib.hook_opencode_pretool_ops.dfh_oc_root_parent_cid()`
	@classmethod
	def load_session_meta(cls, payload: Mapping[str, Any], raw_cid: str | None=None, *, backend_override: Path | None=None, settings_fn: Any=None) -> tuple[str, str | None, str, str | None] | None:
		from Df.Harness.lib.hook_opencode_ops import dfh_extract_opencode_session_id, dfh_resolve_opencode_hook_db
		cid = str(raw_cid or '').strip() or dfh_extract_opencode_session_id(payload)
		r: tuple[str, str | None, str, str | None] | None = None
		if cid:
			data_dir, db_p = dfh_resolve_opencode_hook_db(payload, backend_override=backend_override, settings_fn=settings_fn)
			if None is not data_dir and None is not db_p and db_p.is_file():
				ckey = (str(db_p.resolve()), cid.lower())
				hit, val = cls.__lookup_cached_meta(ckey)
				if hit:
					r = val
				else:
					r = cls.__load_meta_from_conn(db_p, cid)
					mcache = cls.__META_CACHE.get()
					if None is not mcache and None is not r:
						mcache[ckey] = r
		return r
	# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.run()`
	# @used-by :meth:`test_opencode_pretool_latency_and_cache.OpenCodePreToolLatencyAndCacheTests.test_01_scoped_snapshot_opens_sqlite_once_across_issue_first_and_tdd()`
	# @used-by :meth:`test_opencode_pretool_latency_and_cache.OpenCodePreToolLatencyAndCacheTests.test_05_f1_root_parent_uses_metadata_only_and_reuses_cached_snapshot()`
	@classmethod
	@contextmanager
	def scoped_cache(cls) -> Iterator[None]:
		s_tok = cls.__SCOPED_CACHE.set({}) if None is cls.__SCOPED_CACHE.get() else None
		m_tok = cls.__META_CACHE.set({}) if None is cls.__META_CACHE.get() else None
		try:
			yield
		finally:
			if None is not m_tok:
				cls.__META_CACHE.reset(m_tok)
			if None is not s_tok:
				cls.__SCOPED_CACHE.reset(s_tok)