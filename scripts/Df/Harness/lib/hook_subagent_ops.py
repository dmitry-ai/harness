# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
# 2026-12-28
# "Migrate hook and ledger JSONL readers to JsonlLineCodec":
# https://github.com/dmitry-ai/harness/issues/1139
from Df.Harness.Codec.JsonlLineCodec import JsonlLineCodec
import json
import re
import sqlite3
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
_CHILD_MSG_RE = re.compile(r'(?im)^\[Message\]\s+timestamp=[^\n]*?\bsender=([a-f0-9-]{36})(?!/)\b')
_DENIED_CALL_RE = re.compile(r'(?i)(?:tool\s+call\s+denied\s+by\s+pre-tool\s+hook:|Encountered\s+error\s+in\s+(?:tool|step)\s+execution:|\bREJECTED\s*\()')
_INVOKE_UUID_RE = re.compile(r'"(?:conversationId|agent_id|subagent_id)"\s*:\s*"([a-f0-9-]{36})"', re.I)
_LEGACY_DONE_RE = re.compile(r'<SYSTEM_MESSAGE>.*\bSubagent\b.*\bcompleted\b', re.S)
_OPTIONAL_COLS = (('status', "''"), ('not_fully_idle', '0'), ('killed', '0'), ('last_modified_time', "''"))
_SYSTEM_IDLE_RE = re.compile(r'(?im)^\[Message\]\s+timestamp=[^\n]*?\bsender=system\b[^\n]*?\bcontent=Subagent\s+([a-f0-9-]{36})\s+has\s+gone\s+idle\b')
_TERMINAL_STATUSES = frozenset({'CASCADE_RUN_STATUS_IDLE', 'IDLE', 'COMPLETED', 'FAILED', 'ERROR', 'CANCELED', 'CANCELLED', 'KILLED'})
_UUID_RE = re.compile(r'^[a-f0-9-]{36}$', re.I)
# @used-by :func:`_process_row_calls()`
def _apply_call(row: Mapping, call: Mapping, matched: list[str], state: dict) -> None:
	cname = str(call.get('name') or '')
	# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
	args = dfh_parse_tool_call_args(call.get('args'))
	if 'invoke_subagent' == cname:
		_record_invoke(row, args, matched, state)
	elif 'manage_subagents' == cname:
		_process_manage_subagents(args, state)
	elif 'send_message' == cname:
		# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
		_record_send_message(args, matched, state)
# @used-by :func:`dfh_query_summary_children()`
def _fetch_summary_rows(conn: sqlite3.Connection, session_id: str) -> list[dict] | None:
	cols = {row[1] for row in conn.execute('PRAGMA table_info(conversation_summaries)')}
	r: list[dict] | None = None
	if {'conversation_id', 'parent_conversation_id'}.issubset(cols):
		sel = ['conversation_id', *(c if c in cols else d for c, d in _OPTIONAL_COLS)]
		cols_sql = ','.join(sel)
		raw = conn.execute(f'SELECT {cols_sql} FROM conversation_summaries WHERE lower(parent_conversation_id)=?', (session_id.strip().lower(),)).fetchall()
		r = [{'conversation_id': str(x[0] or '').strip().lower(), 'killed': x[3], 'last_modified_time': x[4], 'not_fully_idle': x[2], 'status': x[1]} for x in raw if x[0]]
	return r
# @used-by :func:`dfh_evaluate_schedule_subagent_block()`
def _find_summary_db(t_path: Path) -> Path | None:
	r: Path | None = None
	for parent in t_path.parents:
		if 'brain' == parent.name.lower():
			cand = parent.parent / 'conversation_summaries.db'
			if cand.is_file():
				r = cand
			break
	return r
# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
# @used-by :func:`_record_invoke()`
# @used-by :func:`_record_send_message()`
def _is_denied_call_output(matched: list[str]) -> bool:
	return bool(matched) and all((bool(_DENIED_CALL_RE.search(txt)) for txt in matched))
# @used-by :func:`dfh_evaluate_schedule_subagent_block()`
def _live_running_db_children(conversations_db: Path | None, session_id: str, killed_uuids: set[str]) -> list[str]:
	db_rows = dfh_query_summary_children(conversations_db, session_id) if session_id else None
	return sorted({row['conversation_id'] for row in (db_rows or ()) if row['conversation_id'] not in killed_uuids and dfh_is_row_running(row)})
# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
# @used-by :func:`_process_row_calls()`
def _match_call_outputs(outs: list[str], c_pos: int, call_count: int) -> list[str]:
	if c_pos < len(outs):
		r = [outs[c_pos]]
	else:
		r = outs if 1 == call_count else []
	return r
# @used-by :func:`dfh_filter_turn_db_rows()`
def _norm_ts(value) -> str:
	raw = str(value or '').strip()
	return raw.replace('T', ' ').rstrip('Z')[:19] if 19 <= len(raw) else ''
# @used-by :func:`_apply_call()`
def _process_manage_subagents(args: dict, state: dict) -> None:
	action = str(args.get('Action') or '').strip().lower()
	if 'kill_all' == action:
		state['killed_all'] = True
		# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
		state['pending_uuids'].clear()
		state['anon_pending'] = 0
	elif 'kill' == action:
		for raw_id in args.get('ConversationIds') or ():
			cid = str(raw_id or '').strip().lower()
			if _UUID_RE.fullmatch(cid):
				state['killed_uuids'].add(cid)
				state['pending_uuids'].discard(cid)
# @used-by :func:`dfh_extract_segment_subagent_state()`
def _process_row_calls(segment: Sequence[Mapping], pos: int, row: Mapping, state: dict) -> None:
	# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
	calls = [c for c in (row.get('tool_calls') or ()) if isinstance(c, Mapping)]
	outs = dfh_collect_generic_outputs(segment[pos + 1:]) if calls else []
	for c_pos, call in enumerate(calls):
		_apply_call(row, call, _match_call_outputs(outs, c_pos, len(calls)), state)
	if 'PLANNER_RESPONSE' == row.get('type'):
		_update_planner_text(row, bool(calls), state)
# @used-by :func:`dfh_extract_segment_subagent_state()`
def _process_row_message(row: Mapping, state: dict) -> None:
	rtype = row.get('type')
	if rtype in ('EPHEMERAL_MESSAGE', 'SYSTEM_MESSAGE'):
		content = str(row.get('content') or '')
		# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
		senders = [u.lower() for u in _CHILD_MSG_RE.findall(content)]
		senders.extend((u.lower() for u in _SYSTEM_IDLE_RE.findall(content)))
		if senders:
			_record_completed_senders(senders, state)
		elif 'EPHEMERAL_MESSAGE' == rtype and _LEGACY_DONE_RE.search(content):
			state['legacy_completed'] += 1
			state['anon_pending'] = max(0, state['anon_pending'] - 1)
# @used-by :func:`dfh_evaluate_schedule_subagent_block()`
def _read_turn_segment(t_path: Path) -> list[dict]:
	# 2026-12-28
	# "Migrate hook and ledger JSONL readers to JsonlLineCodec":
	# https://github.com/dmitry-ai/harness/issues/1139
	rows = JsonlLineCodec.read_file_dicts(t_path, skip_invalid=False)
	last_user = -1
	for idx, row in enumerate(rows):
		# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
		if isinstance(row, Mapping) and 'USER_INPUT' == row.get('type'):
			last_user = idx
	return rows[last_user + 1:] if 0 <= last_user else rows
# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
# @used-by :func:`_process_row_message()`
def _record_completed_senders(senders: list[str], state: dict) -> None:
	for uid in senders:
		was_done = uid in state['completed_uuids']
		state['completed_uuids'].add(uid)
		if uid in state['pending_uuids']:
			state['pending_uuids'].discard(uid)
		elif (not was_done) and 0 < state['anon_pending']:
			state['anon_pending'] -= 1
# @used-by :func:`_apply_call()`
def _record_invoke(row: Mapping, args: dict, matched: list[str], state: dict) -> None:
	out_uuids = {u.lower() for txt in matched for u in _INVOKE_UUID_RE.findall(txt)}
	# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
	if out_uuids or (not _is_denied_call_output(matched)):
		sub_list = args.get('Subagents')
		expected = len(sub_list) if isinstance(sub_list, list) and sub_list else 1
		state['spawned'] += max(expected, len(out_uuids))
		state['spawned_uuids'].update(out_uuids)
		state['pending_uuids'].update(out_uuids)
		state['completed_uuids'].difference_update(out_uuids)
		state['killed_uuids'].difference_update(out_uuids)
		state['anon_pending'] += max(0, expected - len(out_uuids))
		state['killed_all'] = False
		# 2026-12-02 "Guard TurnScanner fallback and add PostSubagentProseSpecification in StopGate": https://github.com/dmitry-ai/harness/issues/518
		state['subagent_activated'] = True
		state['post_subagent_planner_text'] = ''
		if not state['first_spawn_ts'] and row.get('created_at'):
			state['first_spawn_ts'] = str(row.get('created_at'))
# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
# @used-by :func:`_apply_call()`
def _record_send_message(args: dict, matched: list[str], state: dict) -> None:
	recip = str(args.get('Recipient') or '').strip().lower()
	if _UUID_RE.fullmatch(recip) and (not _is_denied_call_output(matched)):
		if recip not in state['spawned_uuids']:
			state['spawned'] += 1
		state['spawned_uuids'].add(recip)
		state['pending_uuids'].add(recip)
		state['completed_uuids'].discard(recip)
		state['killed_uuids'].discard(recip)
		state['killed_all'] = False
		state['subagent_activated'] = True
		state['post_subagent_planner_text'] = ''
# @used-by :func:`dfh_evaluate_schedule_subagent_block()`
def _resolve_transcript_file(transcript_path: str) -> Path | None:
	r = Path(transcript_path) if transcript_path else None
	if None is not r and 'transcript.jsonl' == r.name:
		full = r.parent / 'transcript_full.jsonl'
		if full.is_file():
			r = full
	return r if None is not r and r.is_file() else None
# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
# @used-by :func:`dfh_parse_tool_call_args()`
def _unwrap_arg(val: Any) -> Any:
	r = val
	if isinstance(val, str) and 2 <= len(val) and '"' == val[0] and '"' == val[-1]:
		try:
			parsed = json.loads(val)
			if isinstance(parsed, str):
				r = parsed
		except ValueError:
			pass
	return r
# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
# @used-by :func:`_process_row_calls()`
def _update_planner_text(row: Mapping, has_calls: bool, state: dict) -> None:
	text = '' if has_calls else str(row.get('content') or '')
	if not text.strip():
		state['post_subagent_planner_text'] = ''
	else:
		state['last_planner_text'] = text
		# 2026-12-02 "Guard TurnScanner fallback and add PostSubagentProseSpecification in StopGate": https://github.com/dmitry-ai/harness/issues/518
		if state.get('subagent_activated'):
			state['post_subagent_planner_text'] = text
# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
# @used-by :func:`_process_row_calls()`
# @used-by :meth:`Df.Harness.Hook.ActiveWaitStopGuard.ActiveWaitStopGuard.extract_active_bg_labels()`
# @used-by :meth:`Df.Harness.Hook.ActiveWaitStopGuard.ActiveWaitStopGuard.extract_active_subagent_labels()`
# @used-by :meth:`Df.Harness.Hook.SubagentChecker.SubagentChecker.__resolve_cli_turn_begin_state()`
# @used-by :meth:`Df.Harness.Hook.SubagentChecker.SubagentChecker.__row_has_passing_prepare()`
# @used-by :meth:`Df.Harness.Hook.SubagentChecker.SubagentChecker.extract_bg_task_sets()`
def dfh_collect_generic_outputs(tail: Sequence[Mapping]) -> list[str]:
	out: list[str] = []
	for nxt in tail:
		if not isinstance(nxt, Mapping):
			continue
		if nxt.get('type') in ('PLANNER_RESPONSE', 'USER_INPUT', 'CHECKPOINT'):
			break
		if 'GENERIC' == nxt.get('type') and nxt.get('content'):
			out.append(str(nxt.get('content')))
	return out
# @used-by :meth:`Df.Harness.Gate.ScheduleGate.ScheduleGate.__schedule_block_reason()`
# @used-by :mod:`agent_tools.stop_subagent_check`
# @used-by tests/81–100/99.py::T99::t8
def dfh_evaluate_schedule_subagent_block(transcript_path: str, args: dict, payload: dict) -> str | None:
	from Df.Harness.Hook.SubagentChecker import SubagentChecker
	t_path = _resolve_transcript_file(transcript_path)
	r: str | None = None
	if None is not t_path:
		state = dfh_extract_segment_subagent_state(_read_turn_segment(t_path))
		cond = str(args.get('TimerCondition') or '').strip().lower()
		sid = str(payload.get('conversationId') or payload.get('conversation_id') or '').strip()
		db_path = _find_summary_db(t_path)
		live_running = _live_running_db_children(db_path, sid, state['killed_uuids'])
		if cond and cond in state['spawned_uuids']:
			r = f'EXEC-4-SCHEDULE-GATE: Do not attach a schedule timer to invoke_subagent worker "{cond}"; invoke_subagent already delivers reactive completion notifications.'
		elif live_running or SubagentChecker(state, sid, db_path).run():
			# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
			pending = live_running or sorted(state['pending_uuids'] - state['killed_uuids'])
			spawned = state['spawned']
			label = ', '.join(pending) if pending else f'{spawned} active'
			r = f'EXEC-4-SCHEDULE-GATE: Active invoke_subagent worker(s) ({label}) already deliver reactive completion notifications; do not attach a one-shot schedule timer over active subagents.'
	return r
# @used-by :func:`dfh_evaluate_schedule_subagent_block()`
# @used-by :meth:`Df.Harness.Hook.StopGate.StopGate.__build_ag_state_context()`
# @used-by :meth:`Df.Harness.Hook.SubagentChecker.SubagentChecker.__is_unrecorded_deferred()`
# @used-by :meth:`Df.Harness.Journal.ConflictReconcileCompatibility.ConflictReconcileCompatibility.__has_segment_active_wait()`
# @used-by :mod:`agent_tools.stop_subagent_check`
# @used-by tests/41–60/51.py::T51::t14
# @used-by tests/41–60/51.py::T51::t3
# @used-by tests/41–60/51.py::T51::t9
def dfh_extract_segment_subagent_state(segment: Sequence[Mapping]) -> dict:
	# 2026-12-02 "Guard TurnScanner fallback and add PostSubagentProseSpecification in StopGate": https://github.com/dmitry-ai/harness/issues/518
	# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
	state = {'anon_pending': 0, 'completed_uuids': set(), 'first_spawn_ts': '', 'killed_all': False, 'killed_uuids': set(), 'last_planner_text': '', 'legacy_completed': 0, 'pending_uuids': set(), 'post_subagent_planner_text': '', 'spawned': 0, 'spawned_uuids': set(), 'subagent_activated': False}
	for pos, row in enumerate(segment or ()):
		if isinstance(row, Mapping):
			_process_row_message(row, state)
			_process_row_calls(segment, pos, row, state)
	return state
# @used-by :meth:`Df.Harness.Hook.SubagentChecker.SubagentChecker.run()`
# @used-by :mod:`agent_tools.stop_subagent_check`
# @used-by tests/41–60/51.py::T51::t14
def dfh_filter_turn_db_rows(db_rows: list[dict], state: dict) -> list[dict]:
	spawned_ids = state['spawned_uuids']
	first_ts = _norm_ts(state.get('first_spawn_ts'))
	# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
	has_anon = 0 < int(state.get('anon_pending') or 0) or len(spawned_ids) < int(state.get('spawned') or 0)
	if spawned_ids and (not has_anon):
		r = [row for row in db_rows if row['conversation_id'] in spawned_ids]
	elif first_ts:
		r = [row for row in db_rows if row['conversation_id'] in spawned_ids or (not _norm_ts(row.get('last_modified_time'))) or _norm_ts(row.get('last_modified_time')) >= first_ts]
	else:
		r = list(db_rows)
	return r
# @used-by :func:`_live_running_db_children()`
# @used-by :meth:`Df.Harness.Gate.SubagentConcurrencyPreToolGate.SubagentConcurrencyPreToolGate.__count_running()`
# @used-by :meth:`Df.Harness.Hook.SubagentChecker.SubagentChecker.run()`
# @used-by :mod:`agent_tools.stop_subagent_check`
def dfh_is_row_running(row: dict) -> bool:
	if 0 != int(row.get('killed') or 0):
		r = False
	else:
		status = str(row.get('status') or '').strip().upper()
		not_idle = 0 != int(row.get('not_fully_idle') or 0)
		r = not_idle or (bool(status) and status not in _TERMINAL_STATUSES)
	return r
# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
# @used-by :func:`_apply_call()`
# @used-by :meth:`Df.Harness.Hook.ActiveWaitStopGuard.ActiveWaitStopGuard.__collect_bg_row_labels()`
# @used-by :meth:`Df.Harness.Hook.ActiveWaitStopGuard.ActiveWaitStopGuard.__collect_call_labels()`
# @used-by :meth:`Df.Harness.Hook.SubagentChecker.SubagentChecker.__row_has_passing_prepare()`
# @used-by :meth:`Df.Harness.Hook.SubagentChecker.SubagentChecker.__scan_bg_calls()`
# @used-by :meth:`Df.Harness.Hook.SubagentChecker.SubagentChecker.__state_from_turn_begin_call()`
def dfh_parse_tool_call_args(raw: Any) -> dict[str, Any]:
	parsed = raw
	if isinstance(parsed, str) and parsed.strip():
		try:
			parsed = json.loads(parsed)
		except ValueError:
			parsed = None
	return {k: _unwrap_arg(v) for k, v in parsed.items()} if isinstance(parsed, dict) else {}
# @used-by :func:`_live_running_db_children()`
# @used-by :meth:`Df.Harness.Gate.SubagentConcurrencyPreToolGate.SubagentConcurrencyPreToolGate.__count_running()`
# @used-by :meth:`Df.Harness.Hook.SubagentChecker.SubagentChecker.run()`
# @used-by :mod:`agent_tools.stop_subagent_check`
def dfh_query_summary_children(conversations_db: Path | None, session_id: str) -> list[dict] | None:
	db_path = Path(conversations_db) if None is not conversations_db else None
	r: list[dict] | None = None
	if None is not db_path and db_path.is_file():
		conn = None
		try:
			conn = sqlite3.connect(db_path.resolve().as_uri() + '?mode=ro', uri=True)
			r = _fetch_summary_rows(conn, session_id)
		except sqlite3.Error:
			r = None
		finally:
			if None is not conn:
				conn.close()
	return r
# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
# @used-by :meth:`Df.Harness.Hook.SubagentChecker.SubagentChecker.is_silent_wait()`
def dfh_tail_planner_text(segment: Sequence[Mapping]) -> str:
	r = ''
	for row in reversed(segment or ()):
		if isinstance(row, Mapping) and 'PLANNER_RESPONSE' == row.get('type'):
			r = '' if row.get('tool_calls') else str(row.get('content') or '').strip()
			break
	return r