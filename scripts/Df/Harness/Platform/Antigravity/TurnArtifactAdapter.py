# 2026-12-20 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-20 "Implement platform turn artifact replay adapters across Antigravity Codex and OpenCode": https://github.com/dmitry-ai/harness/issues/790
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from Df.Harness.Artifact.TurnArtifactDescriptor import TurnArtifactDescriptor
from Df.Harness.lib.trace_common import dfh_parse_tool_args
import json
import re
_DEFAULT_USER_FACING = frozenset({'implementation_plan.md', 'walkthrough.md'})
_DENIED_TOKENS = ('encountered error', 'failed to edit', 'file already exists', 'rejected (', 'tool call denied')
_EDIT_TOOLS = frozenset({'edit_file', 'multi_replace_file_content', 'replace_file_content'})
_IGNORED_NAMES = frozenset({'task.md'})
_IGNORED_SEGMENTS = frozenset({'.system_generated', '.user_uploaded', 'browser_sandbox', 'scratch'})
_WRITE_TOOLS = frozenset({'write_file', 'write_to_file'})
class TurnArtifactAdapter:
	# @used-by :meth:`TurnArtifactAdapter.__apply_edit()`
	@classmethod
	def __apply_atomic_edits(cls, text: str, chunks: list[tuple[str, str, Any, Any, bool]]) -> tuple[str, bool]:
		spans = cls.__collect_edit_spans(text, chunks)
		r, applied = (text, False)
		if spans:
			ordered = sorted(spans, key=lambda item: (item[0], item[1]))
			if all((ordered[i][1] <= ordered[i + 1][0] for i in range(len(ordered) - 1))):
				for start, end, repl in reversed(ordered):
					r = r[:start] + repl + r[end:]
				applied = True
		return (r, applied)
	# @used-by :meth:`TurnArtifactAdapter.__apply_mutation()`
	@classmethod
	def __apply_edit(cls, state: dict[str, Any], cname: str, args: Mapping[str, Any]) -> bool:
		cur = state['content']
		applied = False
		if isinstance(cur, str):
			chunks = cls.__extract_edit_chunks(cname, args)
			if chunks:
				new_text, applied = cls.__apply_atomic_edits(cur, chunks)
				if applied:
					state['content'] = new_text
		return applied
	# @used-by :meth:`TurnArtifactAdapter.__record_mutation()`
	@classmethod
	def __apply_mutation(cls, state: dict[str, Any], cname: str, args: Mapping[str, Any]) -> bool:
		applied = False
		if cname in _WRITE_TOOLS:
			raw = args.get('CodeContent') if 'write_to_file' == cname and isinstance(args.get('CodeContent'), str) else args.get('Content')
			if isinstance(raw, str):
				if bool(args.get('Append')):
					state['content'], applied = ((state['content'] or '') + raw, True)
				elif None is state['content'] or bool(args.get('Overwrite')):
					state['content'], applied = (raw, True)
		elif cname in _EDIT_TOOLS:
			applied = cls.__apply_edit(state, cname, args)
		if applied and isinstance(args.get('ArtifactMetadata'), Mapping):
			state['meta'].update(args['ArtifactMetadata'])
		return applied
	# @used-by :meth:`TurnArtifactAdapter.__visit_call()`
	@staticmethod
	def __brain_rel_path(raw_path: str, conversation_id: str) -> tuple[str, str] | None:
		posix = str(raw_path or '').strip().replace('\\', '/')
		marker = f'/brain/{conversation_id}/'
		pos = posix.lower().find(marker.lower())
		r: tuple[str, str] | None = None
		if 0 <= pos:
			rel = posix[pos + len(marker):].lstrip('/')
			parts = [p for p in rel.split('/') if p]
			name_low = parts[-1].lower() if parts else ''
			if parts and name_low.endswith('.md') and name_low not in _IGNORED_NAMES and '.resolved' not in name_low and all((seg.lower() not in _IGNORED_SEGMENTS for seg in parts[:-1])):
				r = (rel, posix)
		return r
	# @used-by :meth:`TurnArtifactAdapter.__extract_from_ordered()`
	@classmethod
	def __build_descriptor(cls, state: dict[str, Any], chat_body: str, brain_dir: Path | str | None, conversation_id: str) -> dict[str, Any] | None:
		sidecar = cls.__read_sidecar(brain_dir, conversation_id, state['artifact_id']) if not state['has_later'] else {}
		content = state['content']
		if None is content and (not state['has_later']) and None is not brain_dir:
			cand = Path(brain_dir) / conversation_id / state['artifact_id']
			content = cand.read_text(encoding='utf-8', errors='replace') if cand.is_file() else None
		uf = cls.__resolve_user_facing(state['artifact_id'], state['meta'], sidecar)
		r: dict[str, Any] | None = None
		if uf and isinstance(content, str) and content.strip():
			summary = str(state['meta'].get('Summary') or sidecar.get('summary') or '').strip()
			req_fb = bool(state['meta'].get('RequestFeedback', False))
			src_uri = 'file:///' + state['source_path'].lstrip('/')
			r = TurnArtifactDescriptor(state['artifact_id'], content, already_inline=cls.__is_inline(content, chat_body), end_step=state['end_step'], platform='antigravity', request_feedback=req_fb, source_path=state['source_path'], source_uri=src_uri, start_step=state['start_step'], summary=summary, user_facing=True).to_dict()
		return r
	# @used-by :meth:`TurnArtifactAdapter.__apply_atomic_edits()`
	@classmethod
	def __collect_edit_spans(cls, text: str, chunks: list[tuple[str, str, Any, Any, bool]]) -> list[tuple[int, int, str]]:
		spans: list[tuple[int, int, str]] = []
		ok = bool(chunks)
		for chunk in chunks:
			hits = cls.__find_chunk_spans(text, chunk)
			if not hits:
				ok = False
				break
			spans.extend(hits)
		return spans if ok else []
	# @used-by :meth:`TurnArtifactAdapter.__apply_edit()`
	@staticmethod
	def __extract_edit_chunks(cname: str, args: Mapping[str, Any]) -> list[tuple[str, str, Any, Any, bool]]:
		r: list[tuple[str, str, Any, Any, bool]] = []
		if 'edit_file' == cname and isinstance(args.get('Edits'), list):
			r = [(str(e.get('Target') or ''), str(e.get('Replacement') or ''), None, None, True) for e in args['Edits'] if isinstance(e, Mapping)]
		elif 'edit_file' == cname and isinstance(args.get('Target'), str):
			r = [(args['Target'], str(args.get('Replacement') or ''), None, None, True)]
		elif 'replace_file_content' == cname and isinstance(args.get('TargetContent'), str):
			r = [(args['TargetContent'], str(args.get('ReplacementContent') or ''), args.get('StartLine'), args.get('EndLine'), bool(args.get('AllowMultiple', False)))]
		elif 'multi_replace_file_content' == cname and isinstance(args.get('ReplacementChunks'), list):
			r = [(str(c.get('TargetContent') or ''), str(c.get('ReplacementContent') or ''), c.get('StartLine'), c.get('EndLine'), bool(c.get('AllowMultiple', False))) for c in args['ReplacementChunks'] if isinstance(c, Mapping)]
		return r
	# 2027-01-01
	# "Bound Antigravity TurnScanner foreign sync via IncrementalScanPolicy":
	# https://github.com/dmitry-ai/harness/issues/1617
	# @used-by :meth:`TurnArtifactAdapter.attach_turns_bounded()`
	# @used-by :meth:`TurnArtifactAdapter.extract_turn_artifacts()`
	@classmethod
	def __extract_from_ordered(cls, ordered_rows: list[Mapping[str, Any]], ctx: Mapping[str, Any]) -> list[dict[str, Any]]:
		states, order = ({}, [])
		cid, s_step, e_step = (ctx['conversation_id'], ctx['start_step'], ctx['end_step'])
		for pos, row in enumerate(ordered_rows):
			cls.__visit_row(ordered_rows, pos, row, cid, s_step, e_step, states, order)
		return [built for key in order if None is not (built := cls.__build_descriptor(states[key], ctx['chat_body'], ctx['brain_dir'], cid))]
	# @used-by :meth:`TurnArtifactAdapter.__collect_edit_spans()`
	@classmethod
	def __find_chunk_spans(cls, text: str, chunk: tuple[str, str, Any, Any, bool]) -> list[tuple[int, int, str]]:
		tgt, repl, start_line, end_line, allow_multi = chunk
		r: list[tuple[int, int, str]] = []
		if tgt:
			win = cls.__line_window(text, start_line, end_line)
			if None is not win:
				lo, hi = win
				hits: list[tuple[int, int, str]] = []
				pos = text.find(tgt, lo, hi)
				while 0 <= pos:
					hits.append((pos, pos + len(tgt), repl))
					pos = text.find(tgt, pos + len(tgt), hi)
				if hits and (allow_multi or 1 == len(hits)):
					r = hits
		return r
	# @used-by :meth:`TurnArtifactAdapter.__visit_call()`
	@staticmethod
	def __is_failed_output(text: str) -> bool:
		low = str(text or '').strip().lower()
		return bool(low) and any((tok in low for tok in _DENIED_TOKENS))
	# @used-by :meth:`TurnArtifactAdapter.__build_descriptor()`
	@staticmethod
	def __is_inline(content: str, chat_body: str) -> bool:
		norm_art = re.sub(r'\s+', ' ', (content or '').strip())
		norm_chat = re.sub(r'\s+', ' ', (chat_body or '').strip())
		return bool(norm_art) and bool(norm_chat) and norm_art in norm_chat
	# @used-by :meth:`TurnArtifactAdapter.__find_chunk_spans()`
	@staticmethod
	def __line_window(text: str, start_line: Any, end_line: Any) -> tuple[int, int] | None:
		r: tuple[int, int] | None = None
		if None is start_line and None is end_line:
			r = (0, len(text))
		elif int is type(start_line) and int is type(end_line) and 1 <= start_line <= end_line:
			lines = text.splitlines(keepends=True)
			lo = sum((len(ln) for ln in lines[:start_line - 1]))
			hi = sum((len(ln) for ln in lines[:min(end_line, len(lines))]))
			if lo < hi:
				r = (lo, hi)
		return r
	# @used-by :meth:`TurnArtifactAdapter.__build_descriptor()`
	@staticmethod
	def __read_sidecar(brain_dir: Path | str | None, conversation_id: str, rel_path: str) -> dict[str, Any]:
		r: dict[str, Any] = {}
		if None is not brain_dir:
			meta_p = Path(brain_dir) / conversation_id / f'{rel_path}.metadata.json'
			if meta_p.is_file():
				try:
					loaded = json.loads(meta_p.read_text(encoding='utf-8'))
					r = loaded if isinstance(loaded, dict) else {}
				except (OSError, ValueError):
					r = {}
		return r
	# @used-by :meth:`TurnArtifactAdapter.__visit_call()`
	@classmethod
	def __record_mutation(cls, step_idx: int, cname: str, args: Mapping[str, Any], rel: str, posix: str, start_step: int, end_step: int | None, states: dict[str, dict[str, Any]], order: list[str]) -> None:
		key = rel.lower()
		state = states.setdefault(key, {'artifact_id': rel, 'content': None, 'end_step': None, 'has_later': False, 'meta': {}, 'modified_in_turn': False, 'source_path': posix, 'start_step': None})
		if None is not end_step and step_idx > end_step:
			probe = {'content': state['post_content'] if 'post_content' in state else state['content'], 'meta': {}}
			if cls.__apply_mutation(probe, cname, args):
				state['post_content'] = probe['content']
				state['has_later'] = True
		elif cls.__apply_mutation(state, cname, args) and step_idx > start_step:
			state['modified_in_turn'] = True
			state['start_step'] = step_idx if None is state['start_step'] else state['start_step']
			state['end_step'] = step_idx
			if key not in order:
				order.append(key)
	# @used-by :meth:`TurnArtifactAdapter.__build_descriptor()`
	@staticmethod
	def __resolve_user_facing(artifact_id: str, meta: dict[str, Any], sidecar: dict[str, Any]) -> bool:
		if isinstance(meta.get('UserFacing'), bool):
			r = meta['UserFacing']
		elif isinstance(sidecar.get('userFacing'), bool):
			r = sidecar['userFacing']
		else:
			r = Path(artifact_id).name.lower() in _DEFAULT_USER_FACING
		return r
	# @used-by :meth:`TurnArtifactAdapter.__visit_row()`
	@staticmethod
	def __row_outputs(rows: list[Mapping[str, Any]], pos: int) -> list[str]:
		r: list[str] = []
		for cand in rows[pos + 1:]:
			if not isinstance(cand, Mapping):
				continue
			if cand.get('type') in ('CHECKPOINT', 'PLANNER_RESPONSE', 'USER_INPUT'):
				break
			if 'GENERIC' == cand.get('type'):
				r.append(str(cand.get('content') or ''))
		return r
	# @used-by :meth:`TurnArtifactAdapter.__visit_row()`
	@classmethod
	def __visit_call(cls, step_idx: int, call: Mapping[str, Any], out_text: str, conversation_id: str, start_step: int, end_step: int | None, states: dict[str, dict[str, Any]], order: list[str]) -> None:
		cname = str(call.get('name') or '').strip()
		if (cname in _WRITE_TOOLS or cname in _EDIT_TOOLS) and (not cls.__is_failed_output(out_text)):
			args = dfh_parse_tool_args(call.get('args', {}))
			raw_p = str(args.get('Path') or args.get('TargetFile') or args.get('AbsolutePath') or '').strip()
			matched = cls.__brain_rel_path(raw_p, conversation_id)
			if None is not matched:
				cls.__record_mutation(step_idx, cname, args, matched[0], matched[1], start_step, end_step, states, order)
	# @used-by :meth:`TurnArtifactAdapter.__extract_from_ordered()`
	@classmethod
	def __visit_row(cls, rows: list[Mapping[str, Any]], pos: int, row: Mapping[str, Any], conversation_id: str, start_step: int, end_step: int | None, states: dict[str, dict[str, Any]], order: list[str]) -> None:
		step_idx = row.get('step_index')
		calls = [c for c in row.get('tool_calls') or () if isinstance(c, Mapping)]
		if isinstance(step_idx, int) and calls:
			outs = cls.__row_outputs(rows, pos)
			for c_idx, call in enumerate(calls):
				out_s = outs[c_idx] if c_idx < len(outs) else ''
				cls.__visit_call(step_idx, call, out_s, conversation_id, start_step, end_step, states, order)
	# @used-by unused
	@classmethod
	def attach_turns(cls, turns: list[dict[str, Any]], rows: list[Any], *, conversation_id: str, brain_dir: Path | str | None=None) -> list[dict[str, Any]]:
		# 2027-01-01
		# "Bound Antigravity TurnScanner foreign sync via IncrementalScanPolicy":
		# https://github.com/dmitry-ai/harness/issues/1617
		return cls.attach_turns_bounded(turns, rows, {'brain_dir': brain_dir, 'conversation_id': conversation_id, 'skipped_starts': frozenset()})
	# 2027-01-01
	# "Bound Antigravity TurnScanner foreign sync via IncrementalScanPolicy":
	# https://github.com/dmitry-ai/harness/issues/1617
	# @used-by :meth:`Df.Harness.Platform.Antigravity.TurnScanner.TurnScanner.__group_segments()`
	# @used-by :meth:`TurnArtifactAdapter.attach_turns()`
	# @used-by tests/241–260/244.py::T244::t3
	@classmethod
	def attach_turns_bounded(cls, turns: list[dict[str, Any]], rows: list[Any], ctx: Mapping[str, Any]) -> list[dict[str, Any]]:
		ordered_rows = sorted((r for r in rows or () if isinstance(r, Mapping)), key=lambda item: item.get('step_index', -1))
		skipped = frozenset((s for s in (ctx.get('skipped_starts') or ()) if int is type(s)))
		for idx, turn in enumerate(turns):
			start_s = int(turn.get('start_step') or 0)
			if start_s in skipped:
				turn['turn_artifacts'] = []
			else:
				next_start = turns[idx + 1]['start_step'] if idx + 1 < len(turns) else None
				final_s = turn.get('final_step')
				end_bound = final_s if None is not final_s else (next_start - 1 if None is not next_start else None)
				turn['turn_artifacts'] = cls.__extract_from_ordered(ordered_rows, {'brain_dir': ctx.get('brain_dir'), 'chat_body': str(turn.get('response') or ''), 'conversation_id': ctx['conversation_id'], 'end_step': end_bound, 'start_step': start_s})
		return turns
	# @used-by :meth:`Df.Harness.Journal.ArtifactBackfillReconciler.ArtifactBackfillReconciler.__reconstruct_artifacts()`
	@classmethod
	def extract_turn_artifacts(cls, rows: list[Any], *, conversation_id: str, start_step: int=0, end_step: int | None=None, chat_body: str='', brain_dir: Path | str | None=None) -> list[dict[str, Any]]:
		ordered_rows = sorted((r for r in rows or () if isinstance(r, Mapping)), key=lambda item: item.get('step_index', -1))
		# 2027-01-01
		# "Bound Antigravity TurnScanner foreign sync via IncrementalScanPolicy":
		# https://github.com/dmitry-ai/harness/issues/1617
		return cls.__extract_from_ordered(ordered_rows, {'brain_dir': brain_dir, 'chat_body': chat_body, 'conversation_id': conversation_id, 'end_step': end_step, 'start_step': start_step})