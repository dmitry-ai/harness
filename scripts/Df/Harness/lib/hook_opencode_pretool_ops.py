# 2026-12-12 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Mapping
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import sqlite3
# 2026-12-12 "Support OpenCode sessions in Harness lifecycle and PreToolUse hooks": https://github.com/dmitry-ai/harness/issues/692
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
# @used-by :func:`_scan_oc_current_turn()`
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
# @used-by :func:`_scan_oc_current_turn()`
def _resolve_scanner_root(sess_dir: str, cwd: Path | None, data_dir: Path) -> Path:
	if sess_dir and Path(sess_dir).is_dir():
		r = Path(sess_dir).resolve()
	elif None is not cwd and cwd.exists():
		from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
		r = HookWorkspaceLocator.unwrap_project_root(cwd)
	else:
		r = data_dir
	return r
# @used-by :func:`dfh_oc_extract_issue_first_events()`
# @used-by :func:`dfh_oc_extract_tdd_events()`
def _scan_oc_current_turn(payload: Mapping[str, Any], cwd: Path | None) -> tuple[dict[str, Any] | None, str, str | None, str | None]:
	data_dir, db_p, real_id, root_p, sess_dir, parent_ts = _resolve_oc_session_and_db(payload)
	r: tuple[dict[str, Any] | None, str, str | None, str | None] = (None, '', root_p, parent_ts)
	if None is not data_dir and None is not db_p and real_id:
		try:
			from Df.Harness.Platform.OpenCode.TurnScanner import TurnScanner
			eff_root = _resolve_scanner_root(sess_dir, cwd, data_dir)
			scanned = TurnScanner(eff_root, real_id, backend=db_p).scan()
			turns = scanned.get('turns') if isinstance(scanned, dict) else None
			cur_turn = turns[-1] if isinstance(turns, list) and turns else None
			r = (cur_turn, real_id, root_p, parent_ts)
		except Exception:
			r = (None, real_id, root_p, parent_ts)
	return r
# @used-by :func:`dfh_oc_extract_issue_first_events()`
# @used-by :func:`dfh_oc_extract_tdd_events()`
def _turn_has_shell_or_subagent(turn: Mapping[str, Any]) -> bool:
	deleg = turn.get('delegation') if isinstance(turn.get('delegation'), Mapping) else {}
	has_cmd = any(('command' == ev.get('kind') for ev in (turn.get('tdd_events') or ()) if isinstance(ev, Mapping)))
	return bool(has_cmd or deleg.get('subagent_step_count') or turn.get('issue_actions'))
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
# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.__evaluate_opencode()`
# @used-by :meth:`test_opencode_pretool_hooks.OpenCodePreToolHooksTests.test_07_r2_custom_db_worktree_cycle_handoff_o1_and_readonly_fastpath()`
def dfh_oc_extract_issue_first_events(payload: Mapping[str, Any], *, cwd: Path | None=None) -> tuple[list[dict], list[dict], str | None]:
	turn, real_id, root_p, parent_ts = _scan_oc_current_turn(payload, cwd)
	events = list((turn or {}).get('issue_first_events') or ())
	requests = list((turn or {}).get('requests') or ())
	if None is not turn and real_id and _turn_has_shell_or_subagent(turn):
		from Df.Harness.Receipt.ReceiptEventAdapter import ReceiptEventAdapter
		eff_tk = str(payload.get('turn_key') or payload.get('turnKey') or '').strip() or None
		step_ts = dict(turn.get('step_timestamps') or {})
		start_ts = parent_ts if None is not root_p else turn.get('request_timestamp')
		receipts = ReceiptEventAdapter.load_issue_receipts(target_path=cwd, conversation_id=root_p or real_id, turn_key=eff_tk, start_ts=start_ts)
		if receipts:
			events = ReceiptEventAdapter.merge_issue_first_events(events, receipts, step_timestamps=step_ts, has_run_command=True)
	return (events, requests, root_p)
# @used-by :meth:`Df.Harness.Tdd.Enforcement.Enforcement.__load_pre_tool_tdd_state()`
def dfh_oc_extract_tdd_events(payload: Mapping[str, Any], cwd: Path | None) -> list[dict]:
	from Df.Harness.lib.hook_opencode_ops import dfh_is_opencode_payload
	r: list[dict] = []
	if dfh_is_opencode_payload(payload):
		turn, real_id, root_p, parent_ts = _scan_oc_current_turn(payload, cwd)
		events = list((turn or {}).get('tdd_events') or ())
		if None is not turn and real_id and _turn_has_shell_or_subagent(turn):
			from Df.Harness.Receipt.ReceiptEventAdapter import ReceiptEventAdapter
			eff_tk = str(payload.get('turn_key') or payload.get('turnKey') or '').strip() or None
			step_ts = dict(turn.get('step_timestamps') or {})
			start_ts = parent_ts if None is not root_p else turn.get('request_timestamp')
			receipts = ReceiptEventAdapter.load_tdd_receipts(target_path=cwd, conversation_id=root_p or real_id, turn_key=eff_tk, start_ts=start_ts)
			if receipts:
				events = ReceiptEventAdapter.merge_tdd_events(events, receipts, step_timestamps=step_ts, has_run_command=True)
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
