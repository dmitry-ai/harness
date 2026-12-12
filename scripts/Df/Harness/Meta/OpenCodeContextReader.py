# 2026-12-12 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from Df.Harness.lib.oc_db import dfh_ms_to_iso, dfh_oc_format_model, dfh_oc_resolve_session_db, dfh_oc_walk_parent_on_conn
from Df.Harness.lib.trace_common import dfh_open_readonly_sqlite
import json
import sqlite3
# 2026-12-12 "Integrate OpenCode into Harness metadata and agent context resolution": https://github.com/dmitry-ai/harness/issues/691
class OpenCodeContextReader:
	__EMPTY_KEYS = ('request_timestamp', 'response_timestamp', 'model', 'effort', 'turn_index')
	# @used-by :meth:`OpenCodeContextReader.__extract_slice_fields()`
	@staticmethod
	def __apply_slice_msg(msg: dict[str, Any], info: dict[str, Any], state: dict[str, Any], eff_start: int | None, final_step: int | None, next_user: int | None) -> None:
		seq, mtype = (msg.get('seq'), msg.get('type'))
		if 'user' == mtype and None is not eff_start and seq == eff_start:
			info['request_timestamp'] = dfh_ms_to_iso(msg.get('time_created'))
		data = OpenCodeContextReader.__parse_json(msg.get('data')) if 'assistant' == mtype or (None is not final_step and seq == final_step) else {}
		if None is not final_step and seq == final_step:
			t_obj = data.get('time') if isinstance(data.get('time'), dict) else {}
			info['response_timestamp'] = dfh_ms_to_iso(t_obj.get('completed') or msg.get('time_updated') or msg.get('time_created'))
		if 'assistant' == mtype:
			me = dfh_oc_format_model(data.get('model'))
			if me[0] or me[1]:
				state['all'].append(me)
				if isinstance(seq, int) and (None is eff_start or seq > eff_start) and (None is next_user or seq < next_user):
					state['slice'].append(me)
	# @used-by :meth:`OpenCodeContextReader.collect_issue_ctx()`
	# @used-by :meth:`OpenCodeContextReader.extract_info()`
	@classmethod
	def __extract_on_conn(cls, conn: sqlite3.Connection, sid: str, *, start_step: int | None=None, final_step: int | None=None) -> tuple[dict[str, Any] | None, dict[str, Any]]:
		s_row = cls.__query_session_row(conn, sid)
		if None is s_row:
			r: tuple[dict[str, Any] | None, dict[str, Any]] = (None, dict.fromkeys(cls.__EMPTY_KEYS, None))
		else:
			m_rows = [dict(row) for row in conn.execute('SELECT id, type, seq, time_created, time_updated, data FROM session_message WHERE session_id=? ORDER BY seq ASC, time_created ASC', (s_row['id'],)).fetchall()]
			r = (s_row, cls.__extract_slice_fields(s_row, m_rows, start_step, final_step))
		return r
	# @used-by :meth:`OpenCodeContextReader.__extract_slice_fields()`
	@staticmethod
	def __resolve_turn_bounds(uniq: list[int], start_step: int | None) -> tuple[int | None, int | None]:
		if None is not start_step:
			r: tuple[int | None, int | None] = (uniq.index(start_step) + 1 if start_step in uniq else None, start_step)
		else:
			r = (len(uniq) if uniq else None, uniq[-1] if uniq else None)
		return r
	# @used-by :meth:`OpenCodeContextReader.__extract_on_conn()`
	@staticmethod
	def __extract_slice_fields(s_row: dict[str, Any], m_rows: list[dict[str, Any]], start_step: int | None, final_step: int | None) -> dict[str, Any]:
		info = dict.fromkeys(OpenCodeContextReader.__EMPTY_KEYS, None)
		uniq = sorted({int(m['seq']) for m in m_rows if 'user' == m.get('type') and isinstance(m.get('seq'), int)})
		info['turn_index'], eff_start = OpenCodeContextReader.__resolve_turn_bounds(uniq, start_step)
		next_user = next((s for s in uniq if None is not eff_start and s > eff_start), None)
		state: dict[str, list[tuple[str | None, str | None]]] = {'all': [], 'slice': []}
		for msg in m_rows:
			OpenCodeContextReader.__apply_slice_msg(msg, info, state, eff_start, final_step, next_user)
		chosen = state['slice'][-1] if state['slice'] else (state['all'][-1] if state['all'] else dfh_oc_format_model(s_row.get('model')))
		info['model'], info['effort'] = chosen
		return info
	# @used-by :meth:`OpenCodeContextReader.__apply_slice_msg()`
	@staticmethod
	def __parse_json(raw: Any) -> dict[str, Any]:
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
	# @used-by :meth:`OpenCodeContextReader.__extract_on_conn()`
	# @used-by :meth:`OpenCodeContextReader.resolve_journal_platform()`
	@staticmethod
	def __query_session_row(conn: sqlite3.Connection, sid: str) -> dict[str, Any] | None:
		row = conn.execute('SELECT id, parent_id, directory, title, model FROM session_v2 WHERE id=?', (sid,)).fetchone()
		if None is row:
			row = conn.execute('SELECT id, parent_id, directory, title, model FROM session_v2 WHERE LOWER(id)=LOWER(?) LIMIT 1', (sid,)).fetchone()
		return dict(row) if None is not row else None
	# @used-by :meth:`OpenCodeContextReader.collect_issue_ctx()`
	# @used-by :meth:`OpenCodeContextReader.resolve_journal_platform()`
	@staticmethod
	def __summary_from_session(row: dict[str, Any] | None) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if isinstance(row, dict):
			raw_dir = str(row.get('directory') or '').strip()
			uris: list[str] = []
			if raw_dir:
				try:
					uris = [Path(raw_dir).resolve().as_uri()]
				except (OSError, ValueError):
					uris = []
			r = {'directory': raw_dir, 'id': row.get('id'), 'model': row.get('model'), 'parent_id': row.get('parent_id'), 'title': row.get('title'), 'workspace_uris': uris}
		return r
	# @used-by :meth:`Df.Harness.Meta.Builders.Builders.__collect_issue_env_ctx()`
	# @used-by :meth:`test_opencode_metadata_and_arch.OpenCodeMetadataAndArchTests.test_06_r2_cross_instance_and_empty_platform_resolution()`
	# @used-by :meth:`test_opencode_metadata_and_arch.OpenCodeMetadataAndArchTests.test_07_r2_slice_timestamps_effort_single_conn_and_sqlite_guard()`
	@classmethod
	def collect_issue_ctx(cls, environ: Mapping[str, str], active_cid: str) -> dict[str, Any]:
		db_p, inst_id, canon_cid = dfh_oc_resolve_session_db(active_cid, env=environ)
		eff_active = canon_cid or active_cid
		prim_cid, active_info, prim_info, summary_row = (eff_active, dict.fromkeys(cls.__EMPTY_KEYS, None), dict.fromkeys(cls.__EMPTY_KEYS, None), None)
		if None is not db_p and db_p.is_file():
			try:
				with dfh_open_readonly_sqlite(db_p, row_factory=sqlite3.Row) as conn:
					prim_cid = dfh_oc_walk_parent_on_conn(conn, eff_active)
					a_row, active_info = cls.__extract_on_conn(conn, eff_active)
					p_row, prim_info = cls.__extract_on_conn(conn, prim_cid) if prim_cid.lower() != eff_active.lower() else (a_row, active_info)
					summary_row = cls.__summary_from_session(p_row or a_row)
			except (OSError, sqlite3.Error):
				pass
		is_sub = bool(prim_cid) and prim_cid.lower() != eff_active.lower()
		return {'ag_paths': None, 'effort': active_info.get('effort'), 'instance_id': inst_id, 'model': active_info.get('model'), 'primary_cid': prim_cid, 'subagent_cid': eff_active if is_sub else None, 'summary_row': summary_row, 'transcript_path': db_p, 'turn_index': prim_info.get('turn_index')}
	# @used-by :meth:`Df.Harness.Meta.Builders.Builders.__collect_journal_turn_state()`
	@classmethod
	def enrich_journal_state(cls, cid: str, native: dict[str, Any], state: dict[str, Any]) -> None:
		if None is state['req_ts'] or None is state['model'] or None is state['effort'] or None is state['turn_index']:
			src = native.get('source_file')
			db_p = Path(src).resolve() if src and Path(src).is_file() else dfh_oc_resolve_session_db(cid, backend=native.get('native_backend'), instance=native.get('instance'))[0]
			if None is not db_p:
				info = cls.extract_info(db_p, cid, start_step=state['start_step'], final_step=state['final_step'])
				for dst, key in (('req_ts', 'request_timestamp'), ('res_ts', 'response_timestamp'), ('turn_index', 'turn_index')):
					if None is state[dst]:
						state[dst] = info.get(key)
				if not state['model']:
					state['model'] = info.get('model')
					state['effort'] = state['effort'] or info.get('effort')
				elif None is state['effort'] and info.get('model') == state['model']:
					state['effort'] = info.get('effort')
	# @used-by :meth:`OpenCodeContextReader.enrich_journal_state()`
	# @used-by :meth:`OpenCodeContextReader.refine_issue_ctx()`
	# @used-by :meth:`test_opencode_metadata_and_arch.OpenCodeMetadataAndArchTests.test_07_r2_slice_timestamps_effort_single_conn_and_sqlite_guard()`
	@classmethod
	def extract_info(cls, db_path: str | Path | None, conversation_id: str, *, start_step: int | None=None, final_step: int | None=None) -> dict[str, Any]:
		info = dict.fromkeys(cls.__EMPTY_KEYS, None)
		db_p = Path(db_path) if db_path else None
		sid = str(conversation_id or '').strip()
		if None is not db_p and db_p.is_file() and sid:
			try:
				with dfh_open_readonly_sqlite(db_p, row_factory=sqlite3.Row) as conn:
					_, info = cls.__extract_on_conn(conn, sid, start_step=start_step, final_step=final_step)
			except (OSError, sqlite3.Error):
				pass
		return info
	# @used-by :meth:`Df.Harness.Meta.Builders.Builders.__refine_issue_ctx_from_state()`
	# @used-by :meth:`test_opencode_metadata_and_arch.OpenCodeMetadataAndArchTests.test_07_r2_slice_timestamps_effort_single_conn_and_sqlite_guard()`
	@classmethod
	def refine_issue_ctx(cls, ctx: dict[str, Any], start_step: int | None) -> None:
		db_p = ctx.get('transcript_path')
		prim_cid = str(ctx.get('primary_cid') or '').strip()
		if db_p and prim_cid and None is not start_step:
			p_info = cls.extract_info(db_p, prim_cid, start_step=start_step)
			if isinstance(p_info.get('turn_index'), int):
				ctx['turn_index'] = p_info['turn_index']
	# @used-by :meth:`Df.Harness.Meta.Builders.Builders.__resolve_journal_platform()`
	@classmethod
	def resolve_journal_platform(cls, native: dict[str, Any], cid: str) -> tuple[Any, dict[str, Any] | None]:
		backend_raw = native.get('native_backend') or native.get('source_file')
		inst = native.get('instance')
		db_p, res_inst, _ = dfh_oc_resolve_session_db(cid, backend=backend_raw, instance=inst)
		summary_row: dict[str, Any] | None = None
		if None is not db_p and db_p.is_file() and cid:
			try:
				with dfh_open_readonly_sqlite(db_p, row_factory=sqlite3.Row) as conn:
					summary_row = cls.__summary_from_session(cls.__query_session_row(conn, cid))
			except (OSError, sqlite3.Error):
				summary_row = None
		return (inst or res_inst, summary_row)
