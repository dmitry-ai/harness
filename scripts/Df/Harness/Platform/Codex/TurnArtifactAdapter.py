# 2026-12-20 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-20 "Implement platform turn artifact replay adapters across Antigravity Codex and OpenCode": https://github.com/dmitry-ai/harness/issues/790
from __future__ import annotations
from typing import Any
from Df.Harness.Artifact.TurnArtifactDescriptor import TurnArtifactDescriptor
from Df.Harness.lib.artifact_envelope_ops import dfh_split_inline_code
from Df.Harness.lib.grounding_md import dfh_mask_fenced_lines
import re
_PROPOSED_PLAN_RE = re.compile(r'<proposed_plan>([\s\S]*?)</proposed_plan>', re.IGNORECASE)
class TurnArtifactAdapter:
	# @used-by :meth:`TurnArtifactAdapter.extract_turn_artifacts()`
	@classmethod
	def __collect_row_plans(cls, rows: list | None, start_step: int | None, end_step: int | None) -> list[str]:
		r: list[str] = []
		for entry in rows or ():
			if not (isinstance(entry, tuple) and 2 == len(entry) and isinstance(entry[0], int) and isinstance(entry[1], dict)):
				continue
			idx, item = entry
			if (None is not start_step and idx <= start_step) or (None is not end_step and idx > end_step):
				continue
			pay = item.get('payload') if isinstance(item.get('payload'), dict) else {}
			if 'response_item' == item.get('type') and 'message' == pay.get('type') and 'assistant' == pay.get('role'):
				text = ''.join((str(p.get('text') or '') for p in pay.get('content') or () if isinstance(p, dict) and 'output_text' == p.get('type')))
				r.extend(cls.__extract_unmasked_plans(text))
		return r
	# @used-by :meth:`TurnArtifactAdapter.__collect_row_plans()`
	# @used-by :meth:`TurnArtifactAdapter.extract_turn_artifacts()`
	@classmethod
	def __extract_unmasked_plans(cls, text: str) -> list[str]:
		src = text or ''
		masked = cls.__mask_code_preserving_offsets(src)
		return [src[m.start(1):m.end(1)].strip() for m in _PROPOSED_PLAN_RE.finditer(masked) if src[m.start(1):m.end(1)].strip()]
	# @used-by :meth:`TurnArtifactAdapter.extract_turn_artifacts()`
	@staticmethod
	def __is_inline(plan_text: str, chat_body: str) -> bool:
		norm_plan = re.sub(r'\s+', ' ', (plan_text or '').strip())
		norm_chat = re.sub(r'\s+', ' ', (chat_body or '').strip())
		return bool(norm_plan) and bool(norm_chat) and norm_plan in norm_chat
	# @used-by :meth:`TurnArtifactAdapter.__extract_unmasked_plans()`
	@staticmethod
	def __mask_code_preserving_offsets(text: str) -> str:
		raw_lines = text.splitlines(keepends=True)
		masked_flags = [fenced for _, _, fenced in dfh_mask_fenced_lines(text)]
		out: list[str] = []
		for idx, raw_line in enumerate(raw_lines):
			eol = '\r\n' if raw_line.endswith('\r\n') else ('\n' if raw_line.endswith('\n') else ('\r' if raw_line.endswith('\r') else ''))
			body = raw_line[:-len(eol)] if eol else raw_line
			if idx < len(masked_flags) and masked_flags[idx]:
				out.append(' ' * len(body) + eol)
			else:
				parts = [' ' * len(seg) if is_code else seg for seg, is_code in dfh_split_inline_code(body)]
				out.append(''.join(parts) + eol)
		return ''.join(out)
	# @used-by :meth:`Df.Harness.Platform.Codex.TurnScanner.TurnScanner.scan()`
	# @used-by :meth:`test_turn_artifact_adapters.TurnArtifactAdapterTests.test_05_attach_turns_active_turn_codex_row_fallback_and_opencode_scope()`
	@classmethod
	def attach_turns(cls, turns: list[dict[str, Any]], rows: list | None, *, conversation_id: str='') -> list[dict[str, Any]]:
		for idx, turn in enumerate(turns):
			next_start = turns[idx + 1]['start_step'] if idx + 1 < len(turns) else None
			end_s = turn.get('final_step') if None is not turn.get('final_step') else turn.get('completion_step')
			end_bound = end_s if None is not end_s else (next_start - 1 if None is not next_start else None)
			resp = str(turn.get('response') or '')
			turn['turn_artifacts'] = cls.extract_turn_artifacts(resp, chat_body=resp, conversation_id=conversation_id, end_step=end_bound, rows=rows, start_step=turn.get('start_step'))
		return turns
	# @used-by :meth:`Df.Harness.Journal.ArtifactBackfillReconciler.ArtifactBackfillReconciler.__codex_jsonl_artifacts()`
	# @used-by :meth:`TurnArtifactAdapter.attach_turns()`
	# @used-by :meth:`test_turn_artifact_adapters.TurnArtifactAdapterTests.test_04_codex_inline_dedup_and_opencode_step_bounded_replay()`
	# @used-by :meth:`test_turn_artifact_adapters.TurnArtifactAdapterTests.test_08_codex_masks_fenced_and_inline_proposed_plan_and_numbers_after_dedup()`
	@classmethod
	def extract_turn_artifacts(cls, response_text: str, *, chat_body: str | None=None, conversation_id: str='', end_step: int | None=None, rows: list | None=None, start_step: int | None=None) -> list[dict[str, Any]]:
		plans = cls.__extract_unmasked_plans(response_text)
		if not plans and rows:
			plans = cls.__collect_row_plans(rows, start_step, end_step)
		eff_chat = response_text if None is chat_body else chat_body
		r: list[dict[str, Any]] = []
		seen: set[str] = set()
		for body in plans:
			if body in seen:
				continue
			seen.add(body)
			num = len(r) + 1
			aid = 'proposed_plan.md' if 1 == num else f'proposed_plan_{num}.md'
			title = 'Implementation Plan' if 1 == num else f'Implementation Plan {num}'
			r.append(TurnArtifactDescriptor(aid, body, already_inline=cls.__is_inline(body, eff_chat), end_step=end_step, platform='codex', request_feedback=True, start_step=start_step, title=title, user_facing=True).to_dict())
		return r