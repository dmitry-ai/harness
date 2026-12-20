# 2026-12-20 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-20 "Implement platform turn artifact replay adapters across Antigravity Codex and OpenCode": https://github.com/dmitry-ai/harness/issues/790
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.Artifact.TurnArtifactDescriptor import TurnArtifactDescriptor
import re
_DEFAULT_PLAN_NAMES = frozenset({'implementation_plan.md', 'plan.md', 'walkthrough.md'})
_EDIT_TOOLS = frozenset({'edit', 'edit_file'})
_IGNORED_SEGMENTS = frozenset({'.system_generated', '.user_uploaded', 'browser_sandbox', 'scratch'})
_PLAN_DIR_MARKERS = ('.opencode/artifacts/', '.opencode/plans/')
_WRITE_TOOLS = frozenset({'write', 'write_file'})
class TurnArtifactAdapter:
	# @used-by :meth:`TurnArtifactAdapter.__apply_mutation()`
	@staticmethod
	def __apply_edit(state: dict[str, Any], inp: dict[str, Any]) -> bool:
		old = inp.get('oldString') if isinstance(inp.get('oldString'), str) else inp.get('Target')
		new = inp.get('newString') if isinstance(inp.get('newString'), str) else inp.get('Replacement')
		applied = False
		if isinstance(state['content'], str) and isinstance(old, str) and old and isinstance(new, str) and old in state['content']:
			state['content'] = state['content'].replace(old, new, -1 if bool(inp.get('replaceAll')) else 1)
			applied = True
		return applied
	# @used-by :meth:`TurnArtifactAdapter.__visit_part()`
	@classmethod
	def __apply_mutation(cls, state: dict[str, Any], name: str, inp: dict[str, Any]) -> bool:
		applied = False
		if name in _WRITE_TOOLS:
			raw = inp.get('content') if isinstance(inp.get('content'), str) else inp.get('Content')
			if isinstance(raw, str):
				state['content'], applied = (raw, True)
		elif name in _EDIT_TOOLS:
			applied = cls.__apply_edit(state, inp)
		return applied
	# @used-by :meth:`TurnArtifactAdapter.extract_turn_artifacts()`
	@classmethod
	def __build_descriptor(cls, st: dict[str, Any], chat_body: str) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if isinstance(st['content'], str) and st['content'].strip():
			src_uri = 'file:///' + st['source_path'].lstrip('/') if cls.__is_abs_posix(st['source_path']) else ''
			r = TurnArtifactDescriptor(st['artifact_id'], st['content'], already_inline=cls.__is_inline(st['content'], chat_body), end_step=st['end_step'], platform='opencode', source_path=st['source_path'], source_uri=src_uri, start_step=st['start_step'], user_facing=True).to_dict()
		return r
	# @used-by :meth:`TurnArtifactAdapter.__plan_artifact_id()`
	@staticmethod
	def __extract_plan_rel(posix: str) -> str | None:
		low = posix.lower()
		r: str | None = None
		for marker in _PLAN_DIR_MARKERS:
			if low.startswith(marker):
				r = posix[len(marker):].lstrip('/')
				break
			pos = low.find('/' + marker)
			if 0 <= pos:
				r = posix[pos + len(marker) + 1:].lstrip('/')
				break
		if None is r:
			tail = posix[10:] if low.startswith('.opencode/') else (posix[low.find('/.opencode/') + 11:] if 0 <= low.find('/.opencode/') else '')
			if tail and '/' not in tail and tail.lower() in _DEFAULT_PLAN_NAMES:
				r = tail
		return r
	# @used-by :meth:`TurnArtifactAdapter.__visit_part()`
	@staticmethod
	def __extract_tool_call(part: dict[str, Any]) -> tuple[str, dict[str, Any]] | None:
		pdata = part.get('data') if 'tool' == part.get('type') and isinstance(part.get('data'), dict) else None
		state_obj = pdata.get('state') if isinstance(pdata, dict) and isinstance(pdata.get('state'), dict) else None
		r: tuple[str, dict[str, Any]] | None = None
		if None is not state_obj and 'error' != state_obj.get('status'):
			name = str(pdata.get('name') or '').strip()
			if name in _WRITE_TOOLS or name in _EDIT_TOOLS:
				inp = state_obj.get('input') if isinstance(state_obj.get('input'), dict) else {}
				r = (name, inp)
		return r
	# @used-by :meth:`TurnArtifactAdapter.__build_descriptor()`
	# @used-by :meth:`TurnArtifactAdapter.__resolve_posix()`
	@staticmethod
	def __is_abs_posix(posix: str) -> bool:
		return posix.startswith('/') or (2 <= len(posix) and ':' == posix[1])
	# @used-by :meth:`TurnArtifactAdapter.__build_descriptor()`
	@staticmethod
	def __is_inline(content: str, chat_body: str) -> bool:
		norm_art = re.sub(r'\s+', ' ', (content or '').strip())
		norm_chat = re.sub(r'\s+', ' ', (chat_body or '').strip())
		return bool(norm_art) and bool(norm_chat) and norm_art in norm_chat
	# @used-by :meth:`TurnArtifactAdapter.__visit_part()`
	@classmethod
	def __plan_artifact_id(cls, raw_path: str, session_dir: Path | str | None) -> tuple[str, str] | None:
		posix = cls.__resolve_posix(raw_path, session_dir)
		rel = cls.__extract_plan_rel(posix)
		r: tuple[str, str] | None = None
		if None is not rel:
			parts = [p for p in rel.split('/') if p]
			name_low = parts[-1].lower() if parts else ''
			if parts and name_low.endswith('.md') and 'task.md' != name_low and '.resolved' not in name_low and all((seg.lower() not in _IGNORED_SEGMENTS for seg in parts[:-1])):
				r = ('/'.join(parts), posix)
		return r
	# @used-by :meth:`TurnArtifactAdapter.__plan_artifact_id()`
	@classmethod
	def __resolve_posix(cls, raw_path: str, session_dir: Path | str | None) -> str:
		posix = str(raw_path or '').strip().replace('\\', '/')
		if posix and (not cls.__is_abs_posix(posix)) and None is not session_dir:
			posix = (Path(session_dir) / posix).resolve().as_posix()
		return posix
	# @used-by :meth:`TurnArtifactAdapter.extract_turn_artifacts()`
	@classmethod
	def __visit_part(cls, seq: int, part: dict[str, Any], start_step: int, session_dir: Path | str | None, states: dict[str, dict[str, Any]], order: list[str]) -> None:
		extracted = cls.__extract_tool_call(part)
		if None is not extracted:
			name, inp = extracted
			raw_p = str(inp.get('path') or inp.get('filePath') or inp.get('Path') or '').strip()
			matched = cls.__plan_artifact_id(raw_p, session_dir)
			if None is not matched:
				aid, posix = matched
				key = posix.lower()
				st = states.setdefault(key, {'artifact_id': aid, 'content': None, 'end_step': None, 'modified_in_turn': False, 'source_path': posix, 'start_step': None})
				if cls.__apply_mutation(st, name, inp) and seq > start_step:
					st['modified_in_turn'] = True
					st['start_step'] = seq if None is st['start_step'] else st['start_step']
					st['end_step'] = seq
					if key not in order:
						order.append(key)
	# @used-by :meth:`Df.Harness.Platform.OpenCode.TurnScanner.TurnScanner.scan()`
	# @used-by :meth:`test_turn_artifact_adapters.TurnArtifactAdapterTests.test_05_attach_turns_active_turn_codex_row_fallback_and_opencode_scope()`
	@classmethod
	def attach_turns(cls, turns: list[dict[str, Any]], messages: list[dict[str, Any]], parts_by_msg: dict[str, list[dict[str, Any]]], *, conversation_id: str='', session_dir: Path | str | None=None) -> list[dict[str, Any]]:
		for idx, turn in enumerate(turns):
			next_start = turns[idx + 1]['start_step'] if idx + 1 < len(turns) else None
			end_s = turn.get('final_step') if None is not turn.get('final_step') else turn.get('completion_step')
			end_bound = end_s if None is not end_s else (next_start - 1 if None is not next_start else None)
			turn['turn_artifacts'] = cls.extract_turn_artifacts(messages, parts_by_msg, chat_body=str(turn.get('response') or ''), conversation_id=conversation_id, end_step=end_bound, session_dir=session_dir, start_step=int(turn.get('start_step') or 0))
		return turns
	# @used-by :meth:`TurnArtifactAdapter.attach_turns()`
	# @used-by :meth:`test_turn_artifact_adapters.TurnArtifactAdapterTests.test_04_codex_inline_dedup_and_opencode_step_bounded_replay()`
	# @used-by :meth:`test_turn_artifact_adapters.TurnArtifactAdapterTests.test_07_opencode_relative_paths_nested_artifact_ids_and_noop_edit_guard()`
	@classmethod
	def extract_turn_artifacts(cls, messages: list[dict[str, Any]], parts_by_msg: dict[str, list[dict[str, Any]]], *, chat_body: str='', conversation_id: str='', end_step: int | None=None, session_dir: Path | str | None=None, start_step: int=0) -> list[dict[str, Any]]:
		ordered = sorted((m for m in messages or () if isinstance(m, dict)), key=lambda item: int(item.get('seq') or 0))
		states: dict[str, dict[str, Any]] = {}
		order: list[str] = []
		for msg in ordered:
			seq = int(msg.get('seq') or 0)
			if None is not end_step and seq > end_step:
				break
			for part in parts_by_msg.get(str(msg.get('id') or ''), ()):
				if isinstance(part, dict):
					cls.__visit_part(seq, part, start_step, session_dir, states, order)
		return [built for key in order for built in (cls.__build_descriptor(states[key], chat_body),) if None is not built]