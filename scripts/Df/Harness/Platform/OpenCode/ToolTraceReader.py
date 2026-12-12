# 2026-12-12 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.Platform.OpenCode.ReviewProver import ReviewProver
from Df.Harness.Runtime.SettingsLoader import SettingsLoader
from Df.Harness.lib.oc_db import dfh_ms_to_iso, dfh_oc_part_output_text, dfh_oc_paths, dfh_oc_session_messages_and_parts
from Df.Harness.lib.runtime_context import dfh_platform_settings
from Df.Harness.lib.runtime_instances import dfh_extract_platform_instances
from Df.Harness.lib.trace_review import dfh_make_tool_trace_event
import hashlib
# 2026-12-12 "Implement OpenCode review provenance and platform adapter modules": https://github.com/dmitry-ai/harness/issues/689
class ToolTraceReader:
	# @used-by :func:`agent_tools.platforms.opencode.native_tool_trace()`
	def __init__(self, root, request: dict[str, Any], *, _ops: dict[str, Any] | None=None) -> None:
		self.__root = root
		self.__request = request
		self.__ops = _ops or {}
	# @used-by :meth:`ToolTraceReader.run()`
	def __allowed_db_paths(self) -> set[Path]:
		load_cfg = self.__ops.get('settings') or (lambda: SettingsLoader().run())
		ps_fn = self.__ops.get('platform_settings') or (lambda name: dfh_platform_settings(name, settings_fn=load_cfg))
		insts = dfh_extract_platform_instances(ps_fn('opencode'), platform='opencode', include_disabled=True)
		out: set[Path] = set()
		for item in insts.values():
			sp = item.get('system_paths') or {}
			raw = sp.get('db_path') or (str(Path(sp['data_dir']) / 'opencode.db') if sp.get('data_dir') else '')
			if raw:
				out.add(Path(raw).resolve())
		return out
	# @used-by :meth:`ToolTraceReader.run()`
	@staticmethod
	def __build_event(cid: str, seq: int, part: dict[str, Any]) -> dict[str, Any]:
		pdata = part.get('data') if isinstance(part.get('data'), dict) else {}
		state = pdata.get('state') if isinstance(pdata.get('state'), dict) else {}
		meta = state.get('metadata') if isinstance(state.get('metadata'), dict) else {}
		t_info = pdata.get('time') if isinstance(pdata.get('time'), dict) else {}
		created = dfh_ms_to_iso(t_info.get('created') or part.get('time_created'))
		completed = dfh_ms_to_iso(t_info.get('completed') or part.get('time_updated'))
		args = state.get('input') if isinstance(state.get('input'), dict) else {}
		exit_ok = not (int is type(meta.get('exit')) and 0 != meta['exit'])
		successful = 'completed' == state.get('status') and None is state.get('error') and exit_ok
		return dfh_make_tool_trace_event(cid, seq, seq, str(pdata.get('name') or ''), args, dfh_oc_part_output_text(pdata), successful, created, completed, pdata)
	# @used-by :meth:`ToolTraceReader.run()`
	@staticmethod
	def __index_tool_parts(messages: list[dict[str, Any]], parts_by_msg: dict[str, list[dict[str, Any]]], ids: list[str]) -> dict[str, tuple[int, dict[str, Any]]]:
		found: dict[str, tuple[int, dict[str, Any]]] = {}
		wanted = set(ids)
		for msg in messages:
			seq = int(msg.get('seq') or 0)
			for part in parts_by_msg.get(str(msg['id']), ()):
				cid = str(part.get('call_id') or '')
				if 'tool' != part.get('type') or cid not in wanted:
					continue
				state = (part.get('data') or {}).get('state') if isinstance(part.get('data'), dict) else {}
				if isinstance(state, dict) and state.get('status') in ('completed', 'error'):
					if cid in found:
						raise ValueError('Ambiguous OpenCode native tool invocation')
					found[cid] = (seq, part)
		if any((cid not in found for cid in ids)):
			raise ValueError('OpenCode native tool call has no matched completed part')
		return found
	# @used-by :func:`agent_tools.platforms.opencode.native_tool_trace()`
	def run(self) -> dict[str, Any]:
		conversation_id = str(self.__request.get('conversation_id') or '')
		raw_be = self.__request.get('native_db_path') or self.__request.get('native_profile_home')
		paths = dfh_oc_paths(raw_be, instance=self.__request.get('instance'), conversation_id=conversation_id, settings_fn=self.__ops.get('settings'))
		db_path = Path(paths['db_path']).resolve()
		if raw_be and db_path not in self.__allowed_db_paths():
			raise ValueError('Native tool trace names an unconfigured OpenCode profile')
		ids = self.__request.get('call_ids')
		if not isinstance(ids, list) or (not ids) or (not all((isinstance(x, str) and x.strip() for x in ids))) or len(set(ids)) != len(ids):
			raise ValueError('Exact unique OpenCode native tool call IDs required')
		session, messages, parts_by_msg = dfh_oc_session_messages_and_parts(db_path, conversation_id)
		found = self.__index_tool_parts(messages, parts_by_msg, ids)
		events = [self.__build_event(cid, found[cid][0], found[cid][1]) for cid in ids]
		raw = ReviewProver.canonical_trace_bytes(session, messages, parts_by_msg)
		return {'call_ids': ids, 'conversation_id': conversation_id, 'events': events, 'native_db_path': str(db_path), 'native_log': str(db_path), 'native_log_sha256': hashlib.sha256(raw).hexdigest(), 'native_profile_home': str(paths['home']), 'surface': 'opencode-ui'}
