# 2026-12-12 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Mapping
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from Df.Harness.lib.oc_turn_window import dfh_oc_collect_or_empty, dfh_oc_current_turn_user_rows, dfh_oc_user_text
import json
import sqlite3
# 2026-12-12 "Support OpenCode sessions in Harness lifecycle and PreToolUse hooks": https://github.com/dmitry-ai/harness/issues/692
# @used-by :func:`_collect_oc_issue_first_from_parts()`
# @used-by :func:`_collect_oc_tdd_from_parts()`
# @used-by :func:`_load_oc_current_turn_tool_parts()`
# @used-by :func:`_query_session_meta()`
def _ms_to_iso(raw_ms: Any) -> str | None:
	r: str | None = None
	if isinstance(raw_ms, (int, float)) and (not isinstance(raw_ms, bool)) and 0 < raw_ms:
		r = datetime.fromtimestamp(float(raw_ms) / 1000.0, tz=timezone.utc).isoformat()
	return r
# @used-by :func:`_query_session_meta()`
def _walk_oc_root_parent(conn: sqlite3.Connection, start_parent: str | None, self_id: str) -> str | None:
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
# @used-by :func:`_resolve_oc_session_and_db()`
def _query_session_meta(conn: sqlite3.Connection, cid: str) -> tuple[str, str | None, str, str | None] | None:
	row = conn.execute('SELECT id, parent_id, directory FROM session_v2 WHERE id=?', (cid,)).fetchone()
	if None is row:
		row = conn.execute('SELECT id, parent_id, directory FROM session_v2 WHERE LOWER(id)=LOWER(?) LIMIT 1', (cid,)).fetchone()
	r: tuple[str, str | None, str, str | None] | None = None
	if None is not row:
		real_id = str(row[0])
		root_p = _walk_oc_root_parent(conn, str(row[1] or '').strip() or None, real_id) if row[1] else None
		p_ts = None
		if None is not root_p:
			ts_row = conn.execute("SELECT MAX(time_created) FROM session_message WHERE session_id=? AND type='user'", (root_p,)).fetchone()
			p_ts = _ms_to_iso(ts_row[0]) if ts_row and None is not ts_row[0] else None
		r = (real_id, root_p, str(row[2] or '').strip(), p_ts)
	return r
# @used-by :func:`dfh_oc_extract_issue_first_events()`
# @used-by :func:`dfh_oc_extract_tdd_events()`
# @used-by :func:`dfh_oc_root_parent_cid()`
def _resolve_oc_session_and_db(payload: Mapping[str, Any], raw_cid: str | None=None, *, backend_override: Path | None=None, settings_fn: Any=None) -> tuple[Path | None, Path | None, str, str | None, str, str | None]:
	from Df.Harness.lib.hook_opencode_ops import dfh_extract_opencode_session_id, dfh_resolve_opencode_hook_db
	cid = str(raw_cid or '').strip() or dfh_extract_opencode_session_id(payload)
	r: tuple[Path | None, Path | None, str, str | None, str, str | None] = (None, None, '', None, '', None)
	if cid:
		data_dir, db_p = dfh_resolve_opencode_hook_db(payload, backend_override=backend_override, settings_fn=settings_fn)
		if None is not data_dir and None is not db_p and db_p.is_file():
			try:
				with closing(sqlite3.connect(db_p.resolve().as_uri() + '?mode=ro', uri=True, timeout=5)) as conn:
					meta = _query_session_meta(conn, cid)
					if None is not meta:
						r = (data_dir, db_p, meta[0], meta[1], meta[2], meta[3])
			except (OSError, sqlite3.Error):
				r = (None, None, '', None, '', None)
	return r
# @used-by :func:`dfh_oc_extract_issue_first_events()`
# @used-by :func:`dfh_oc_extract_tdd_events()`
def _resolve_scanner_root(sess_dir: str, cwd: Path | None, data_dir: Path) -> Path:
	if sess_dir and Path(sess_dir).is_dir():
		r = Path(sess_dir).resolve()
	elif None is not cwd and cwd.exists():
		from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
		r = HookWorkspaceLocator.unwrap_project_root(cwd)
	else:
		r = data_dir
	return r
# 2026-12-12 "Harden live OpenCode self-hosting latency and worker isolation": https://github.com/dmitry-ai/harness/issues/695
_SHELL_TOOLS = frozenset({'exec', 'exec_command', 'run_command', 'shell'})
_SUBAGENT_TOOLS = frozenset({'invoke_subagent', 'spawn_agent', 'subagent'})
_WRITE_TOOLS = frozenset({'edit', 'edit_file', 'multi_replace_file_content', 'replace_file_content', 'write', 'write_file', 'write_to_file'})
# @used-by :func:`_collect_oc_issue_first_from_parts()`
def _append_oc_issue_first_shell(seq: int, ordinal: int | None, name: str, args: dict[str, Any], pdata: dict[str, Any], eff_root: Path, events: list[dict[str, Any]]) -> None:
	from Df.Harness.Issue.IssueFirstPreToolEvaluator import IssueFirstPreToolEvaluator
	from Df.Harness.Issue.RepoInitExtractor import RepoInitExtractor
	from Df.Harness.lib.oc_db import dfh_oc_part_output_text
	from agent_tools.tdd_gate import shell_write_targets
	cmd, eff_cwd = _oc_shell_cmd_and_cwd(name, args, eff_root)
	out_full = dfh_oc_part_output_text(pdata)
	outs = [out_full] if out_full else []
	inits = [ev for ev in events if 'repo_init' == ev.get('kind')]
	for wt in shell_write_targets(cmd, cwd=eff_cwd):
		ev = IssueFirstPreToolEvaluator.build_code_write_event(seq, wt, cwd=eff_cwd, sub_step=ordinal, cmd_outputs=outs, repo_inits=inits)
		if None is not ev:
			events.append(ev)
	if outs:
		events.extend(IssueFirstPreToolEvaluator.build_issue_action_events(seq, cmd, outs, sub_step=ordinal))
		events.extend(RepoInitExtractor(seq, cmd, outs, cwd=eff_cwd, sub_step=ordinal, require_success=True).extract())
# @used-by :func:`_collect_oc_issue_first_from_parts()`
def _append_oc_issue_first_writes(seq: int, ordinal: int | None, name: str, args: dict[str, Any], eff_root: Path, events: list[dict[str, Any]]) -> None:
	targets = _oc_part_write_targets(name, args)
	if targets:
		from Df.Harness.Issue.IssueFirstPreToolEvaluator import IssueFirstPreToolEvaluator
		inits = [ev for ev in events if 'repo_init' == ev.get('kind')]
		for raw_p, content in targets:
			ev = IssueFirstPreToolEvaluator.build_code_write_event(seq, raw_p, cwd=eff_root, content=content, sub_step=ordinal, repo_inits=inits)
			if None is not ev:
				events.append(ev)
# @used-by :func:`_collect_oc_tdd_from_parts()`
def _append_oc_tdd_shell(seq: int, ordinal: int | None, name: str, args: dict[str, Any], pdata: dict[str, Any], eff_root: Path, acc: dict[str, list[dict[str, Any]]]) -> None:
	from Df.Harness.lib.oc_db import dfh_oc_part_output_text
	from agent_tools.tdd.events import build_command_tdd_event, record_tdd_tool_write_event
	from agent_tools.tdd_gate import shell_code_write_targets
	cmd, eff_cwd = _oc_shell_cmd_and_cwd(name, args, eff_root)
	out_full = dfh_oc_part_output_text(pdata)
	outs = [out_full] if out_full else []
	for wt in shell_code_write_targets(cmd, cwd=eff_cwd):
		record_tdd_tool_write_event(acc, seq, wt, cwd=eff_cwd, cmd_outputs=outs, sub_step=ordinal)
	if cmd.strip():
		acc['tdd_events'].append(build_command_tdd_event(seq, cmd, outs, cwd=eff_cwd, sub_step=ordinal))
# @used-by :func:`_collect_oc_tdd_from_parts()`
def _append_oc_tdd_writes(seq: int, ordinal: int | None, name: str, args: dict[str, Any], eff_root: Path, acc: dict[str, list[dict[str, Any]]]) -> None:
	targets = _oc_part_write_targets(name, args)
	if targets:
		from agent_tools.tdd.events import record_tdd_tool_write_event
		for raw_p, content in targets:
			record_tdd_tool_write_event(acc, seq, raw_p, cwd=eff_root, content=content, sub_step=ordinal)
# @used-by :func:`dfh_oc_extract_issue_first_events()`
def _collect_oc_issue_first_from_parts(parts: list[tuple[int, int | None, dict[str, Any], Any]], eff_root: Path) -> tuple[list[dict[str, Any]], dict[int, str], bool, bool]:
	events: list[dict[str, Any]] = []
	step_ts: dict[int, str] = {}
	has_shell, has_sub = (False, False)
	for seq, ordinal, pdata, m_ts in parts:
		if seq not in step_ts and None is not (iso := _ms_to_iso(m_ts)):
			step_ts[seq] = iso
		unpacked = _unpack_oc_tool_part(pdata)
		if None is unpacked:
			continue
		name, args = unpacked
		if name in _SHELL_TOOLS or name.endswith(('exec_command', 'run_command')):
			has_shell = True
			_append_oc_issue_first_shell(seq, ordinal, name, args, pdata, eff_root, events)
		elif name in _SUBAGENT_TOOLS or name.endswith(('invoke_subagent', 'spawn_agent')):
			has_sub = True
		else:
			_append_oc_issue_first_writes(seq, ordinal, name, args, eff_root, events)
	return (events, step_ts, has_shell, has_sub)
# @used-by :func:`dfh_oc_extract_tdd_events()`
def _collect_oc_tdd_from_parts(parts: list[tuple[int, int | None, dict[str, Any], Any]], eff_root: Path) -> tuple[list[dict[str, Any]], dict[int, str], bool, bool]:
	acc: dict[str, list[dict[str, Any]]] = {'tdd_events': []}
	step_ts: dict[int, str] = {}
	has_shell, has_sub = (False, False)
	for seq, ordinal, pdata, m_ts in parts:
		if seq not in step_ts and None is not (iso := _ms_to_iso(m_ts)):
			step_ts[seq] = iso
		unpacked = _unpack_oc_tool_part(pdata)
		if None is unpacked:
			continue
		name, args = unpacked
		if name in _SHELL_TOOLS or name.endswith(('exec_command', 'run_command')):
			has_shell = True
			_append_oc_tdd_shell(seq, ordinal, name, args, pdata, eff_root, acc)
		elif name in _SUBAGENT_TOOLS or name.endswith(('invoke_subagent', 'spawn_agent')):
			has_sub = True
		else:
			_append_oc_tdd_writes(seq, ordinal, name, args, eff_root, acc)
	return (acc['tdd_events'], step_ts, has_shell, has_sub)
# @used-by :func:`dfh_oc_extract_issue_first_events()`
# @used-by :func:`dfh_oc_extract_tdd_events()`
def _load_oc_current_turn_tool_parts(db_p: Path, real_id: str) -> tuple[bool, str | None, list[dict[str, str]], list[tuple[int, int | None, dict[str, Any], Any]]]:
	r: tuple[bool, str | None, list[dict[str, str]], list[tuple[int, int | None, dict[str, Any], Any]]] = (False, None, [], [])
	try:
		with closing(sqlite3.connect(db_p.resolve().as_uri() + '?mode=ro', uri=True, timeout=5)) as conn:
			u_rows = dfh_oc_current_turn_user_rows(conn, real_id)
			if u_rows:
				last_u, start_iso = (u_rows[0][0], _ms_to_iso(u_rows[0][1]))
				reqs = [{'text': t} for t in (dfh_oc_user_text(row[2]) for row in u_rows) if t.strip()]
				p_rows = conn.execute("SELECT m.seq, p.ordinal, p.data, m.time_created FROM session_message m JOIN session_part p ON p.message_id=m.id WHERE m.session_id=? AND m.seq>=? AND p.type='tool' ORDER BY m.seq ASC, p.ordinal ASC", (real_id, last_u)).fetchall()
				parts = [(int(s or 0), o if int is type(o) else None, _parse_json_obj(d), ts) for s, o, d, ts in p_rows]
				r = (True, start_iso, reqs, parts)
	except (OSError, sqlite3.Error):
		r = (False, None, [], [])
	return r
# @used-by :func:`dfh_oc_extract_issue_first_events()`
# @used-by :func:`dfh_oc_extract_tdd_events()`
def _merge_oc_receipts(kind: str, events: list[dict], payload: Mapping[str, Any], cwd: Path | None, root_p: str | None, real_id: str, parent_ts: str | None, start_iso: str | None, step_ts: dict[int, str]) -> list[dict]:
	from Df.Harness.Receipt.ReceiptEventAdapter import ReceiptEventAdapter
	eff_tk = str(payload.get('turn_key') or payload.get('turnKey') or '').strip() or None
	start_ts = parent_ts if None is not root_p else start_iso
	cid = root_p or real_id
	if 'issue' == kind:
		recs = ReceiptEventAdapter.load_issue_receipts(target_path=cwd, conversation_id=cid, turn_key=eff_tk, start_ts=start_ts)
		r = ReceiptEventAdapter.merge_issue_first_events(events, recs, step_timestamps=step_ts, has_run_command=True) if recs else events
	else:
		recs = ReceiptEventAdapter.load_tdd_receipts(target_path=cwd, conversation_id=cid, turn_key=eff_tk, start_ts=start_ts)
		r = ReceiptEventAdapter.merge_tdd_events(events, recs, step_timestamps=step_ts, has_run_command=True) if recs else events
	return r
# @used-by :func:`_append_oc_issue_first_writes()`
# @used-by :func:`_append_oc_tdd_writes()`
def _oc_part_write_targets(name: str, args: dict[str, Any]) -> list[tuple[str, str | None]]:
	if name in _WRITE_TOOLS or name.endswith(('edit_file', 'multi_replace_file_content', 'replace_file_content', 'write_file', 'write_to_file')):
		raw_p, content = _oc_write_target_and_content(name, args)
		r = [(raw_p, content)] if raw_p else []
	elif 'patch' == name or 'apply_patch' in name:
		from Df.Harness.lib.trace_effects import _extract_patch_paths
		r = [(pt, None) for pt in _extract_patch_paths(name, args, '') if pt]
	else:
		r = []
	return r
# @used-by :func:`_append_oc_issue_first_shell()`
# @used-by :func:`_append_oc_tdd_shell()`
def _oc_shell_cmd_and_cwd(name: str, args: dict[str, Any], eff_root: Path) -> tuple[str, Path]:
	cmd = str(args.get('CommandLine') or '') if name.endswith('run_command') else str(args.get('cmd') or args.get('command') or '')
	raw_cwd = args.get('workdir') or args.get('Cwd')
	eff_cwd = Path(raw_cwd) if isinstance(raw_cwd, str) and raw_cwd.strip() else eff_root
	return (cmd, eff_cwd)
# @used-by :func:`_oc_part_write_targets()`
def _oc_write_target_and_content(name: str, args: dict[str, Any]) -> tuple[str, str | None]:
	raw_p = str(args.get('Path') or args.get('TargetFile') or args.get('AbsolutePath') or args.get('path') or '').strip()
	raw_c = args.get('Content') if name.endswith(('write_file', 'write_to_file')) else (args.get('content') if 'write' == name else None)
	return (raw_p, raw_c if isinstance(raw_c, str) else None)
# @used-by :func:`_load_oc_current_turn_tool_parts()`
def _parse_json_obj(raw: Any) -> dict[str, Any]:
	r: dict[str, Any] = {}
	if isinstance(raw, str) and raw.strip():
		try:
			obj = json.loads(raw)
			if isinstance(obj, dict):
				r = obj
		except ValueError:
			r = {}
	return r
# @used-by :func:`_collect_oc_issue_first_from_parts()`
# @used-by :func:`_collect_oc_tdd_from_parts()`
def _unpack_oc_tool_part(pdata: dict[str, Any]) -> tuple[str, dict[str, Any]] | None:
	state = pdata.get('state') if isinstance(pdata.get('state'), dict) else {}
	r: tuple[str, dict[str, Any]] | None = None
	if 'error' != state.get('status'):
		args = state.get('input') if isinstance(state.get('input'), dict) else {}
		r = (str(pdata.get('name') or ''), args)
	return r
# @used-by :func:`dfh_oc_fallback_turn_binding()`
# @used-by :func:`dfh_oc_resolve_pre_tool_turn_binding()`
def _route_oc_turn_state(ctx: dict[str, Any], rows: list[Mapping[str, Any]], last_user: int, u_text: str | None) -> tuple[Path, Path, Path, dict | None, Path | None, Path | None, bool]:
	from Df.Harness.lib import journal as dfh_journal
	from Df.Harness.lib.turn_routing_ops import dfh_resolve_active_turn_state, dfh_resolve_handoff_target_root
	canon_root, sid = (ctx['canon_root'], ctx['session_id'])
	orig_turns = dfh_journal.dfh_turns_dir(canon_root)
	turns_dir, h_root, l_turns = (orig_turns, None, None)
	cand_h = dfh_resolve_handoff_target_root(orig_turns, sid, last_user, rows=rows, user_text=u_text)
	if None is not cand_h and cand_h != canon_root:
		canon_root, turns_dir, h_root, l_turns = (cand_h, dfh_journal.dfh_turns_dir(cand_h), cand_h, orig_turns)
	matched = dfh_resolve_active_turn_state(turns_dir, sid, last_user, rows=rows, user_text=u_text)
	unresolvable_handoff = isinstance(matched, dict) and 'handed_off' == matched.get('status')
	if unresolvable_handoff:
		matched = None
	return (orig_turns, canon_root, turns_dir, matched, h_root, l_turns, unresolvable_handoff)
# 2026-12-12 "Harden live OpenCode self-hosting latency and worker isolation": https://github.com/dmitry-ai/harness/issues/695
# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.__evaluate_opencode()`
# @used-by :meth:`test_opencode_pretool_hooks.OpenCodePreToolHooksTests.test_07_r2_custom_db_worktree_cycle_handoff_o1_and_readonly_fastpath()`
# @used-by :meth:`test_opencode_turn_scanner_and_runner_env.OpenCodeTurnScannerAndRunnerEnvTests.test_02_pretool_fast_sqlite_scanner_avoids_turn_scanner_and_preserves_sub_step_and_subagent_isolation()`
# @used-by :meth:`test_opencode_turn_scanner_and_runner_env.OpenCodeTurnScannerAndRunnerEnvTests.test_04_pretool_fast_path_follows_steered_turn_boundary_and_resets_after_idle()`
# @used-by :meth:`test_opencode_turn_scanner_and_runner_env.OpenCodeTurnScannerAndRunnerEnvTests.test_06_pretool_fast_path_degrades_to_empty_events_when_event_builder_raises()`
def dfh_oc_extract_issue_first_events(payload: Mapping[str, Any], *, cwd: Path | None=None) -> tuple[list[dict], list[dict], str | None]:
	data_dir, db_p, real_id, root_p, sess_dir, parent_ts = _resolve_oc_session_and_db(payload)
	events, requests = ([], [])
	if None is not data_dir and None is not db_p and real_id:
		loaded_ok, start_iso, requests, parts = _load_oc_current_turn_tool_parts(db_p, real_id)
		if loaded_ok:
			eff_root = _resolve_scanner_root(sess_dir, cwd, data_dir)
			events, step_ts, has_shell, has_sub = dfh_oc_collect_or_empty(_collect_oc_issue_first_from_parts, parts, eff_root)
			if has_shell or has_sub:
				events = _merge_oc_receipts('issue', events, payload, cwd, root_p, real_id, parent_ts, start_iso, step_ts)
	return (events, requests, root_p)
# 2026-12-12 "Harden live OpenCode self-hosting latency and worker isolation": https://github.com/dmitry-ai/harness/issues/695
# @used-by :meth:`Df.Harness.Tdd.Enforcement.Enforcement.__load_pre_tool_tdd_state()`
# @used-by :meth:`test_opencode_turn_scanner_and_runner_env.OpenCodeTurnScannerAndRunnerEnvTests.test_02_pretool_fast_sqlite_scanner_avoids_turn_scanner_and_preserves_sub_step_and_subagent_isolation()`
# @used-by :meth:`test_opencode_turn_scanner_and_runner_env.OpenCodeTurnScannerAndRunnerEnvTests.test_04_pretool_fast_path_follows_steered_turn_boundary_and_resets_after_idle()`
# @used-by :meth:`test_opencode_turn_scanner_and_runner_env.OpenCodeTurnScannerAndRunnerEnvTests.test_06_pretool_fast_path_degrades_to_empty_events_when_event_builder_raises()`
def dfh_oc_extract_tdd_events(payload: Mapping[str, Any], cwd: Path | None) -> list[dict]:
	from Df.Harness.lib.hook_opencode_ops import dfh_is_opencode_payload
	r: list[dict] = []
	if dfh_is_opencode_payload(payload):
		data_dir, db_p, real_id, root_p, sess_dir, parent_ts = _resolve_oc_session_and_db(payload)
		if None is not data_dir and None is not db_p and real_id:
			loaded_ok, start_iso, _, parts = _load_oc_current_turn_tool_parts(db_p, real_id)
			if loaded_ok:
				eff_root = _resolve_scanner_root(sess_dir, cwd, data_dir)
				events, step_ts, has_shell, has_sub = dfh_oc_collect_or_empty(_collect_oc_tdd_from_parts, parts, eff_root)
				if has_shell or has_sub:
					events = _merge_oc_receipts('tdd', events, payload, cwd, root_p, real_id, parent_ts, start_iso, step_ts)
				r = events
	return r
# @used-by :meth:`Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.__resolve_fallback()`
def dfh_oc_fallback_turn_binding(ctx: dict[str, Any], payload: Mapping[str, Any], cache_fn: Callable[[Path, dict[str, Any]], None], build_fn: Callable[..., dict[str, Any]]) -> dict[str, Any] | None:
	from Df.Harness.lib.hook_opencode_ops import dfh_oc_latest_user_turn
	from Df.Harness.lib.hook_pre_invocation_ops import dfh_expected_turn_key
	db_p, sid, backend = (ctx.get('db_path'), ctx['session_id'], ctx['backend'])
	eff_u, u_text = dfh_oc_latest_user_turn(db_p, sid)
	r: dict[str, Any] | None = None
	if None is not eff_u:
		rows: list[Mapping[str, Any]] = [{'content': u_text or '', 'step_index': eff_u, 'type': 'USER_INPUT'}]
		orig_turns, canon_root, turns_dir, matched, h_root, l_turns, unres = _route_oc_turn_state(ctx, rows, eff_u, u_text)
		if not unres:
			matched_key = str((matched or {}).get('key') or '').strip()
			tk = matched_key or str(payload.get('turnKey') or payload.get('turn_key') or '').strip() or dfh_expected_turn_key(backend, sid, eff_u, platform='opencode')
			if tk:
				tid = str((matched or {}).get('native_turn_id') or '').strip() or f'oc-{sid}-{eff_u}'
				r = build_fn(canon_root, turns_dir, tk, sid, backend=backend, t_path=None, native_start_step=eff_u, handoff_target_root=h_root, launcher_turns_dir=l_turns, turn_id=tid, rows=rows)
				r['db_path'], r['log_file'], r['platform'] = (db_p, None, 'opencode')
				if matched_key and 'delivered' != (matched or {}).get('status'):
					cache_fn(orig_turns, r)
	return r
# @used-by :meth:`Df.Harness.Gate.GateEnforcementPolicy.GateEnforcementPolicy.resolve_pre_tool_turn_binding()`
def dfh_oc_resolve_pre_tool_turn_binding(ctx: dict[str, Any], payload: Mapping[str, Any]) -> tuple[Path, str, str] | None:
	from Df.Harness.lib.hook_opencode_ops import dfh_oc_latest_user_turn
	from Df.Harness.lib.hook_pre_invocation_ops import dfh_expected_turn_key
	last_u, u_text = dfh_oc_latest_user_turn(ctx.get('db_path'), ctx['session_id'])
	r: tuple[Path, str, str] | None = None
	if None is not last_u:
		rows: list[Mapping[str, Any]] = [{'content': u_text or '', 'step_index': last_u, 'type': 'USER_INPUT'}]
		_, _, turns_dir, matched, _, _, unres = _route_oc_turn_state(ctx, rows, last_u, u_text)
		if not unres:
			raw_key = str((matched or {}).get('key') or payload.get('turnKey') or payload.get('turn_key') or '').strip()
			tk = raw_key or dfh_expected_turn_key(ctx['backend'], ctx['session_id'], last_u, platform='opencode')
			if tk:
				r = (turns_dir, ctx['session_id'], tk)
	return r
# @used-by :meth:`Df.Harness.Gate.TurnTelemetryRecorder.TurnTelemetryRecorder.__resolve_child_parent_cid()`
# @used-by :meth:`test_opencode_pretool_hooks.OpenCodePreToolHooksTests.test_07_r2_custom_db_worktree_cycle_handoff_o1_and_readonly_fastpath()`
def dfh_oc_root_parent_cid(payload: Mapping[str, Any], raw_cid: str, *, backend_override: Path | None=None, settings_fn: Any=None) -> str | None:
	_, _, _, root_p, _, _ = _resolve_oc_session_and_db(payload, raw_cid, backend_override=backend_override, settings_fn=settings_fn)
	return root_p if root_p and root_p.lower() != raw_cid.strip().lower() else None
