# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from Df.Harness.lib.oc_db import dfh_ms_to_iso, dfh_oc_extract_subagent_session_ids, dfh_oc_part_output_text
from Df.Harness.lib.trace_common import dfh_open_readonly_sqlite
import json
import sqlite3
# 2026-12-29
# "Add OpenCode TurnTelemetryReader for digest and backfill pipelines":
# https://github.com/dmitry-ai/harness/issues/1222
class TurnTelemetryReader:
	# 2026-12-29
	# "Add OpenCode TurnTelemetryReader for digest and backfill pipelines":
	# https://github.com/dmitry-ai/harness/issues/1222
	# @used-by :meth:`TurnTelemetryReader.__build_generic_row()`
	@staticmethod
	def __append_marker(text: str, marker: str) -> str:
		return f'{text}\n{marker}' if text else marker
	# 2026-12-29
	# "Add OpenCode TurnTelemetryReader for digest and backfill pipelines":
	# https://github.com/dmitry-ai/harness/issues/1222
	# @used-by :meth:`TurnTelemetryReader.__build_generic_row()`
	# @used-by :meth:`TurnTelemetryReader.__build_planner_row()`
	# @used-by :meth:`TurnTelemetryReader.__extract_tool_parts()`
	# @used-by :meth:`TurnTelemetryReader.__msg_ts_ms()`
	# @used-by :meth:`TurnTelemetryReader.__normalize_tool_call()`
	# @used-by :meth:`TurnTelemetryReader.__record_subagent_ids()`
	# @used-by :meth:`TurnTelemetryReader.__visit_message()`
	@staticmethod
	def __as_map(val: Any) -> Mapping[str, Any]:
		return val if isinstance(val, Mapping) else {}
	# 2026-12-29
	# "Add OpenCode TurnTelemetryReader for digest and backfill pipelines":
	# https://github.com/dmitry-ai/harness/issues/1222
	# @used-by :meth:`TurnTelemetryReader.__build_planner_row()`
	# @used-by :meth:`TurnTelemetryReader.__collect_session_rows()`
	@staticmethod
	def __bare_model_id(raw_model: Any, fallback: str) -> str:
		if isinstance(raw_model, Mapping):
			raw_id = str(raw_model.get('id') or raw_model.get('modelID') or '').strip()
		elif isinstance(raw_model, str):
			raw_id = raw_model.strip()
		else:
			raw_id = ''
		bare = raw_id.rsplit('/', 1)[-1].strip() if raw_id else ''
		return bare or fallback
	# 2026-12-29
	# "Add OpenCode TurnTelemetryReader for digest and backfill pipelines":
	# https://github.com/dmitry-ai/harness/issues/1222
	# @used-by :meth:`TurnTelemetryReader.__extract_tool_parts()`
	@classmethod
	def __build_generic_row(cls, step_key: str, part: Mapping[str, Any]) -> dict[str, Any]:
		pdata = cls.__as_map(part.get('data'))
		state = cls.__as_map(pdata.get('state'))
		meta, t_info = (cls.__as_map(state.get('metadata')), cls.__as_map(pdata.get('time')))
		text, exit_val = (dfh_oc_part_output_text(dict(pdata)), meta.get('exit'))
		if int is type(exit_val):
			text = cls.__append_marker(text, f'Command exited with code {exit_val}')
		if 'error' == state.get('status') and (not (int is type(exit_val) and 0 < exit_val)) and 'Encountered error in step execution' not in text:
			text = cls.__append_marker(text, 'Encountered error in step execution')
		return {'content': text, 'created_at': dfh_ms_to_iso(t_info.get('completed') or part.get('time_updated') or part.get('time_created')), 'step_index': step_key, 'type': 'GENERIC'}
	# 2026-12-29
	# "Add OpenCode TurnTelemetryReader for digest and backfill pipelines":
	# https://github.com/dmitry-ai/harness/issues/1222
	# @used-by :meth:`TurnTelemetryReader.__visit_message()`
	@classmethod
	def __build_planner_row(cls, step_key: int | str, msg: Mapping[str, Any], calls: list[dict[str, Any]], fallback: str) -> dict[str, Any]:
		data = cls.__as_map(msg.get('data'))
		t_info, toks = (cls.__as_map(data.get('time')), cls.__as_map(data.get('tokens')))
		cache = cls.__as_map(toks.get('cache'))
		row: dict[str, Any] = {'created_at': dfh_ms_to_iso(t_info.get('created') or msg.get('time_created')), 'model': cls.__bare_model_id(data.get('model'), fallback), 'step_index': step_key, 'tool_calls': calls, 'type': 'PLANNER_RESPONSE'}
		for key, val in (('input_tokens', toks.get('input')), ('cache_read_tokens', cache.get('read')), ('output_tokens', toks.get('output')), ('thinking_tokens', toks.get('reasoning'))):
			if int is type(val):
				row[key] = val
		return row
	# 2026-12-29
	# "Add OpenCode TurnTelemetryReader for digest and backfill pipelines":
	# https://github.com/dmitry-ai/harness/issues/1222
	# @used-by :meth:`TurnTelemetryReader.__walk_children()`
	# @used-by :meth:`TurnTelemetryReader.load_rows()`
	@classmethod
	def __collect_session_rows(cls, conn: sqlite3.Connection, sid: str, scope: tuple[tuple[int, int | None] | None, str | None], prefix: str) -> tuple[str | None, list[tuple[int, int, list[dict[str, Any]]]], list[str]]:
		bounds, exp_parent = scope
		s_row = conn.execute('SELECT id, model, parent_id FROM session_v2 WHERE id=?', (sid,)).fetchone() or conn.execute('SELECT id, model, parent_id FROM session_v2 WHERE LOWER(id)=LOWER(?) LIMIT 1', (sid,)).fetchone()
		real_sid: str | None = None
		blocks, spawned = ([], [])
		if None is not s_row and (None is exp_parent or str(s_row[2] or '').strip().lower() == exp_parent.lower()):
			real_sid, fb_model = (str(s_row[0]), cls.__bare_model_id(cls.__parse_json(s_row[1]), 'unknown'))
			parts_by_msg = cls.__load_tool_parts(conn, real_sid)
			for m_row in conn.execute('SELECT id, type, seq, time_created, data FROM session_message WHERE session_id=? ORDER BY seq ASC, time_created ASC', (real_sid,)).fetchall():
				seq = int(m_row[2] or 0)
				if None is not bounds and (seq < bounds[0] or (None is not bounds[1] and seq > bounds[1])):
					continue
				msg = {'data': cls.__parse_json(m_row[4]), 'id': str(m_row[0]), 'seq': seq, 'time_created': m_row[3], 'type': str(m_row[1] or '')}
				cls.__visit_message(msg, parts_by_msg.get(msg['id'], ()), (real_sid, fb_model, prefix), (blocks, spawned))
		return (real_sid, blocks, spawned)
	# 2026-12-29
	# "Add OpenCode TurnTelemetryReader for digest and backfill pipelines":
	# https://github.com/dmitry-ai/harness/issues/1222
	# @used-by :meth:`TurnTelemetryReader.__visit_message()`
	@classmethod
	def __extract_tool_parts(cls, step_base: str, parts: list[dict[str, Any]] | tuple[dict[str, Any], ...], own_sid: str, spawned: list[str]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
		calls, gen_rows = ([], [])
		for pos, part in enumerate(parts):
			pdata = cls.__as_map(part.get('data'))
			calls.append(cls.__normalize_tool_call(pdata))
			gen_rows.append(cls.__build_generic_row(f'{step_base}:t{pos}', part))
			if 'subagent' == pdata.get('name'):
				cls.__record_subagent_ids(pdata, own_sid, spawned)
		return (calls, gen_rows)
	# 2026-12-29
	# "Add OpenCode TurnTelemetryReader for digest and backfill pipelines":
	# https://github.com/dmitry-ai/harness/issues/1222
	# @used-by :meth:`TurnTelemetryReader.__collect_session_rows()`
	@classmethod
	def __load_tool_parts(cls, conn: sqlite3.Connection, real_sid: str) -> dict[str, list[dict[str, Any]]]:
		out: dict[str, list[dict[str, Any]]] = {}
		for row in conn.execute("SELECT message_id, ordinal, time_created, time_updated, data FROM session_part WHERE session_id=? AND type='tool' ORDER BY message_id ASC, ordinal ASC", (real_sid,)).fetchall():
			out.setdefault(str(row[0]), []).append({'data': cls.__parse_json(row[4]), 'ordinal': row[1], 'time_created': row[2], 'time_updated': row[3]})
		return out
	# 2026-12-29
	# "Add OpenCode TurnTelemetryReader for digest and backfill pipelines":
	# https://github.com/dmitry-ai/harness/issues/1222
	# @used-by :meth:`TurnTelemetryReader.__visit_message()`
	@classmethod
	def __msg_ts_ms(cls, msg: Mapping[str, Any]) -> int:
		t_info = cls.__as_map(cls.__as_map(msg.get('data')).get('time'))
		raw = t_info.get('created') or msg.get('time_created')
		return int(raw) if isinstance(raw, (int, float)) and (not isinstance(raw, bool)) else 0
	# 2026-12-29
	# "Add OpenCode TurnTelemetryReader for digest and backfill pipelines":
	# https://github.com/dmitry-ai/harness/issues/1222
	# @used-by :meth:`TurnTelemetryReader.__normalize_tool_call()`
	@staticmethod
	def __normalize_read_args(inp: Mapping[str, Any]) -> dict[str, Any]:
		args: dict[str, Any] = {'Path': str(inp.get('path') or inp.get('filePath') or '')}
		start = inp['offset'] if int is type(inp.get('offset')) and 0 < inp['offset'] else None
		lim = inp['limit'] if int is type(inp.get('limit')) and 0 < inp['limit'] else None
		if None is not lim:
			base = 1 if None is start else start
			args['StartLine'], args['EndLine'] = (base, base + lim - 1)
		elif None is not start:
			args['StartLine'] = start
		return args
	# 2026-12-29
	# "Add OpenCode TurnTelemetryReader for digest and backfill pipelines":
	# https://github.com/dmitry-ai/harness/issues/1222
	# @used-by :meth:`TurnTelemetryReader.__extract_tool_parts()`
	@classmethod
	def __normalize_tool_call(cls, pdata: Mapping[str, Any]) -> dict[str, Any]:
		name = str(pdata.get('name') or '').strip()
		inp = cls.__as_map(cls.__as_map(pdata.get('state')).get('input'))
		if 'shell' == name:
			r: dict[str, Any] = {'args': {'CommandLine': str(inp.get('command') or '')}, 'name': 'run_command'}
		elif 'read' == name:
			r = {'args': cls.__normalize_read_args(inp), 'name': 'read_file'}
		else:
			r = {'args': dict(inp), 'name': name}
		return r
	# 2026-12-29
	# "Add OpenCode TurnTelemetryReader for digest and backfill pipelines":
	# https://github.com/dmitry-ai/harness/issues/1222
	# @used-by :meth:`TurnTelemetryReader.__collect_session_rows()`
	# @used-by :meth:`TurnTelemetryReader.__load_tool_parts()`
	@staticmethod
	def __parse_json(raw: Any) -> dict[str, Any]:
		r: dict[str, Any] = {}
		if isinstance(raw, Mapping):
			r = dict(raw)
		elif isinstance(raw, str) and raw.strip():
			try:
				parsed = json.loads(raw)
				if isinstance(parsed, dict):
					r = parsed
			except ValueError:
				r = {}
		return r
	# 2026-12-29
	# "Add OpenCode TurnTelemetryReader for digest and backfill pipelines":
	# https://github.com/dmitry-ai/harness/issues/1222
	# @used-by :meth:`TurnTelemetryReader.__walk_children()`
	@staticmethod
	def __query_direct_children(conn: sqlite3.Connection, parent_sid: str) -> list[str]:
		return [str(r[0]) for r in conn.execute('SELECT id FROM session_v2 WHERE parent_id=? ORDER BY time_created ASC', (parent_sid,)).fetchall() if r[0]]
	# 2026-12-29
	# "Add OpenCode TurnTelemetryReader for digest and backfill pipelines":
	# https://github.com/dmitry-ai/harness/issues/1222
	# @used-by :meth:`TurnTelemetryReader.__extract_tool_parts()`
	@classmethod
	def __record_subagent_ids(cls, pdata: Mapping[str, Any], own_sid: str, spawned: list[str]) -> None:
		state = cls.__as_map(pdata.get('state'))
		if 'error' != state.get('status'):
			meta, inp = (cls.__as_map(state.get('metadata')), cls.__as_map(state.get('input')))
			blob = '\n'.join((str(meta.get('sessionID') or ''), str(inp.get('sessionID') or ''), dfh_oc_part_output_text(dict(pdata))))
			for child_id in dfh_oc_extract_subagent_session_ids(blob, exclude=own_sid):
				if child_id not in spawned:
					spawned.append(child_id)
	# 2026-12-29
	# "Add OpenCode TurnTelemetryReader for digest and backfill pipelines":
	# https://github.com/dmitry-ai/harness/issues/1222
	# @used-by :meth:`TurnTelemetryReader.__collect_session_rows()`
	@classmethod
	def __visit_message(cls, msg: Mapping[str, Any], parts: list[dict[str, Any]] | tuple[dict[str, Any], ...], ctx: tuple[str, str, str], out: tuple[list[tuple[int, int, list[dict[str, Any]]]], list[str]]) -> None:
		real_sid, fb_model, prefix = ctx
		blocks, spawned = out
		mtype, seq = (msg['type'], int(msg['seq']))
		if 'assistant' == mtype:
			step_key: int | str = f'{prefix}{seq}' if prefix else seq
			calls, gen_rows = cls.__extract_tool_parts(str(step_key), parts, real_sid, spawned)
			blocks.append((cls.__msg_ts_ms(msg), len(blocks), [cls.__build_planner_row(step_key, msg, calls, fb_model), *gen_rows]))
		elif 'synthetic' == mtype:
			meta = cls.__as_map(cls.__as_map(msg['data']).get('metadata'))
			if 'subagent' == str(meta.get('source') or '').strip().lower():
				for key in ('childID', 'sessionID'):
					cid = str(meta.get(key) or '').strip()
					if cid and cid != real_sid and cid not in spawned:
						spawned.append(cid)
	# 2026-12-29
	# "Add OpenCode TurnTelemetryReader for digest and backfill pipelines":
	# https://github.com/dmitry-ai/harness/issues/1222
	# @used-by :meth:`TurnTelemetryReader.load_rows()`
	@classmethod
	def __walk_children(cls, conn: sqlite3.Connection, root_sid: str, seeds: list[str], blocks: list[tuple[int, int, list[dict[str, Any]]]]) -> None:
		visited, queue = ({root_sid.lower()}, [(s, root_sid) for s in seeds])
		while queue:
			sub_id, exp_parent = queue.pop(0)
			if sub_id.lower() in visited:
				continue
			real_sub, sub_blocks, grand = cls.__collect_session_rows(conn, sub_id, (None, exp_parent), f'{sub_id}:')
			if None is real_sub:
				continue
			visited.update((real_sub.lower(), sub_id.lower()))
			base_ord = len(blocks)
			blocks.extend(((ts, base_ord + idx, grp) for idx, (ts, _, grp) in enumerate(sub_blocks)))
			queue.extend(((g, real_sub) for g in (*grand, *cls.__query_direct_children(conn, real_sub)) if g.lower() not in visited))
	# 2026-12-29
	# "Add OpenCode TurnTelemetryReader for digest and backfill pipelines":
	# https://github.com/dmitry-ai/harness/issues/1222
	# @used-by :meth:`Df.Harness.Perf.TelemetryBackfillCli.TelemetryBackfillCli.__load_rows_for_state()`
	# @used-by :meth:`Df.Harness.Perf.TelemetryDigestWriter.TelemetryDigestWriter.__load_turn_rows()`
	@classmethod
	def load_rows(cls, db_path: str | Path, conversation_id: str, *, start_step: int=0, end_step: int | None=None) -> list[dict[str, Any]]:
		cid, cand = (str(conversation_id or '').strip(), Path(db_path))
		eff_db = cand / 'opencode.db' if cand.is_dir() else cand
		rows: list[dict[str, Any]] = []
		if cid and eff_db.is_file():
			try:
				with dfh_open_readonly_sqlite(eff_db) as conn:
					real_cid, blocks, seeds = cls.__collect_session_rows(conn, cid, ((max(0, int(start_step)), end_step), None), '')
					if None is not real_cid:
						cls.__walk_children(conn, real_cid, seeds, blocks)
						blocks.sort(key=lambda item: (item[0], item[1]))
						rows = [row for _, _, grp in blocks for row in grp]
			except (OSError, ValueError, sqlite3.Error):
				rows = []
		return rows