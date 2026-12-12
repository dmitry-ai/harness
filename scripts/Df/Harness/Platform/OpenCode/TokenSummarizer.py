# 2026-12-12 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections import Counter
from pathlib import Path
from typing import Any
from Df.Harness.lib.trace_common import dfh_open_readonly_sqlite
from Df.Harness.lib.trace_effects import dfh_summarize_token_records
import json
import sqlite3
# 2026-12-12 "Implement OpenCode review provenance and platform adapter modules": https://github.com/dmitry-ai/harness/issues/689
class TokenSummarizer:
	# @used-by :func:`agent_tools.platforms.opencode.summarize()`
	def __init__(self, paths, bindings=None, *, session_ids=None) -> None:
		self.__paths = paths
		self.__bindings = bindings
		self.__session_ids = {str(s).strip() for s in session_ids if str(s).strip()} if session_ids else None
	# @used-by :meth:`TokenSummarizer.__scan_db()`
	@staticmethod
	def __parse_usage(raw_data: Any) -> dict[str, Any]:
		r: dict[str, Any] = {}
		if isinstance(raw_data, str) and raw_data.strip():
			try:
				parsed = json.loads(raw_data)
			except ValueError:
				parsed = None
			toks = parsed.get('tokens') if isinstance(parsed, dict) and isinstance(parsed.get('tokens'), dict) else {}
			cache = toks.get('cache') if isinstance(toks.get('cache'), dict) else {}
			r = {'cache_read_tokens': cache.get('read'), 'input_tokens': toks.get('input'), 'output_tokens': toks.get('output')}
		return r
	# @used-by :meth:`TokenSummarizer.run()`
	def __scan_db(self, db_path: Path, tools: Counter, events: list, seen_msgs: set, seen_parts: set) -> None:
		with dfh_open_readonly_sqlite(db_path, row_factory=sqlite3.Row) as conn:
			for row in conn.execute("SELECT id, session_id, seq, data FROM session_message WHERE type='assistant' ORDER BY session_id ASC, seq ASC"):
				sid = str(row['session_id'])
				if None is not self.__session_ids and sid not in self.__session_ids:
					continue
				key = (sid, str(row['id']))
				if key in seen_msgs:
					events.append(('duplicate',))
				else:
					seen_msgs.add(key)
					events.append(('generation', sid, int(row['seq'] or 0), self.__parse_usage(row['data'])))
			self.__scan_parts(conn, tools, seen_parts)
	# @used-by :meth:`TokenSummarizer.__scan_db()`
	def __scan_parts(self, conn: sqlite3.Connection, tools: Counter, seen_parts: set) -> None:
		for prow in conn.execute("SELECT session_id, message_id, ordinal, data FROM session_part WHERE type='tool'"):
			sid = str(prow['session_id'])
			pkey = (sid, str(prow['message_id']), int(prow['ordinal'] or 0))
			if (None is not self.__session_ids and sid not in self.__session_ids) or pkey in seen_parts:
				continue
			seen_parts.add(pkey)
			try:
				pdata = json.loads(prow['data']) if isinstance(prow['data'], str) else {}
			except ValueError:
				pdata = {}
			if isinstance(pdata, dict):
				tools[str(pdata.get('name') or 'unknown')] += 1
	# @used-by :func:`agent_tools.platforms.opencode.summarize()`
	def run(self) -> dict[str, Any]:
		tools, events, seen_msgs, seen_parts = (Counter(), [], set(), set())
		for path in self.__paths:
			self.__scan_db(Path(path), tools, events, seen_msgs, seen_parts)
		return dfh_summarize_token_records(events, self.__bindings, prefix={'surface': 'opencode-ui'}, tools=tools, extra={'interpretation': 'Observed native OpenCode session_message token counters; not quota percentage, currency or proof of quality'})
