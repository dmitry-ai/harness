# 2026-12-12 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable
from typing import Any
import json
import sqlite3
# 2026-12-12 "Harden live OpenCode self-hosting latency and worker isolation": https://github.com/dmitry-ai/harness/issues/695
_FINAL_FINISH_VALUES = frozenset({'end_turn', 'length', 'stop'})
# 2026-12-12 "Harden live OpenCode self-hosting latency and worker isolation": https://github.com/dmitry-ai/harness/issues/695
# @used-by :func:`Df.Harness.lib.hook_opencode_pretool_ops.dfh_oc_extract_issue_first_events()`
# @used-by :func:`Df.Harness.lib.hook_opencode_pretool_ops.dfh_oc_extract_tdd_events()`
def dfh_oc_collect_or_empty(collector: Callable[[list, Any], tuple[list[dict[str, Any]], dict[int, str], bool, bool]], parts: list, eff_root: Any) -> tuple[list[dict[str, Any]], dict[int, str], bool, bool]:
	try:
		r = collector(parts, eff_root)
	except Exception:
		r = ([], {}, False, False)
	return r
# 2026-12-12 "Harden live OpenCode self-hosting latency and worker isolation": https://github.com/dmitry-ai/harness/issues/695
# @used-by :meth:`Df.Harness.Platform.OpenCode.PreToolSnapshotCache.PreToolSnapshotCache.__load_from_conn()`
def dfh_oc_current_turn_user_rows(conn: sqlite3.Connection, session_id: str) -> list[tuple[int, Any, Any]]:
	rows = conn.execute("SELECT seq, type, time_created, CASE WHEN type='user' THEN data END, CASE WHEN type='assistant' THEN json_extract(data, '$.finish') END FROM session_message WHERE session_id=? AND type IN ('user', 'idle', 'assistant') ORDER BY seq ASC", (session_id,)).fetchall()
	turn: list[tuple[int, Any, Any]] = []
	for seq, mtype, created, udata, finish in reversed(rows):
		if 'user' == mtype:
			turn.append((int(seq), created, udata))
		elif turn and ('idle' == mtype or str(finish or '').strip().lower() in _FINAL_FINISH_VALUES):
			break
	return turn[::-1]
# 2026-12-12 "Harden live OpenCode self-hosting latency and worker isolation": https://github.com/dmitry-ai/harness/issues/695
# @used-by :meth:`Df.Harness.Platform.OpenCode.PreToolSnapshotCache.PreToolSnapshotCache.__load_from_conn()`
def dfh_oc_user_text(raw: Any) -> str:
	try:
		obj = json.loads(raw) if isinstance(raw, str) and raw.strip() else {}
	except ValueError:
		obj = {}
	obj = obj if isinstance(obj, dict) else {}
	meta = obj.get('metadata') if isinstance(obj.get('metadata'), dict) else {}
	return str(obj.get('text') or meta.get('displayText') or '')
