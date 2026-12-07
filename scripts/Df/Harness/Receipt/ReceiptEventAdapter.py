# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
# 2026-12-07 "Add ExecutionReceiptRepository and migrate Issue-First gate off command regexes": https://github.com/dmitry-ai/harness/issues/565
class ReceiptEventAdapter:
	# @used-by :meth:`ReceiptEventAdapter.merge_issue_first_events()`
	@staticmethod
	def __issue_action_key(ev: Mapping[str, Any]) -> tuple[str, str, int | None, str]:
		num = ev.get('number')
		num_i = int(num) if isinstance(num, int) and (not isinstance(num, bool)) else None
		return (str(ev.get('action') or '').strip().lower(), str(ev.get('repo') or '').strip().lower(), num_i, str(ev.get('state') or '').strip().lower())
	# @used-by :meth:`ReceiptEventAdapter.merge_issue_first_events()`
	@staticmethod
	def __project_issue_receipt(rec: Mapping[str, Any], step: int, sub_step: int | None=None) -> dict[str, Any] | None:
		act, repo, num = (str(rec.get('action') or '').strip().lower(), str(rec.get('repo') or '').strip(), rec.get('number'))
		r: dict[str, Any] | None = None
		if act and repo and isinstance(num, int) and (not isinstance(num, bool)) and 0 == int(rec.get('exit_code', 0)):
			ev: dict[str, Any] = {'kind': 'issue_action', 'step': int(step), 'action': act, 'repo': repo, 'number': int(num), 'url': str(rec.get('url') or f'https://github.com/{repo}/issues/{int(num)}'), 'state': rec.get('state'), 'from_receipt': True}
			pnum = rec.get('parent_number')
			if isinstance(pnum, int) and (not isinstance(pnum, bool)):
				ev['parent_number'] = int(pnum)
			if None is not sub_step:
				ev['sub_step'] = int(sub_step)
			actor = str(rec.get('actor_conversation_id') or '').strip()
			prim = str(rec.get('conversation_id') or '').strip()
			if actor and prim and actor.lower() != prim.lower():
				ev['subagent_id'] = actor
			r = ev
		return r
	# @used-by :meth:`ReceiptEventAdapter.merge_issue_first_events()`
	@staticmethod
	def __resolve_step_for_receipt(rec_ts: float | None, step_ts_pairs: list[tuple[int, float]], default_step: int) -> int:
		r = default_step
		if None is not rec_ts and step_ts_pairs:
			earlier = [st for st, ts in step_ts_pairs if ts <= rec_ts]
			if earlier:
				r = earlier[-1]
			else:
				r = max(0, step_ts_pairs[0][0] - 1)
		return r
	# @used-by :meth:`ReceiptEventAdapter.merge_issue_first_events()`
	@staticmethod
	def __sorted_step_ts(step_timestamps: Mapping[Any, Any] | None) -> list[tuple[int, float]]:
		pairs: list[tuple[int, float]] = []
		for k, v in (step_timestamps or {}).items():
			ts = ExecutionReceiptRepository.parse_iso_ts(v)
			if None is not ts:
				try:
					pairs.append((int(k), ts))
				except (TypeError, ValueError):
					continue
		pairs.sort(key=lambda item: (item[1], item[0]))
		return pairs
	# @used-by :func:`Df.Harness.lib.completion_checks.dfh_issue_first_status()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.extract_antigravity_events()`
	@staticmethod
	def load_issue_receipts(*, target_path: Path | None=None, turns_dir: Path | None=None, conversation_id: str | None=None, actor_conversation_id: str | None=None, turn_key: str | None=None, start_ts: str | float | None=None, end_ts: str | float | None=None) -> list[dict[str, Any]]:
		if not (conversation_id or actor_conversation_id or turn_key):
			r: list[dict[str, Any]] = []
		else:
			r = ExecutionReceiptRepository.query(turns_dir=turns_dir, target_path=target_path, kind='issue_action', conversation_id=conversation_id, actor_conversation_id=actor_conversation_id, turn_key=turn_key, start_ts=start_ts, end_ts=end_ts)
		return r
	# @used-by :func:`Df.Harness.lib.completion_checks.dfh_issue_first_status()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.extract_antigravity_events()`
	@classmethod
	def merge_issue_first_events(cls, events: Sequence[dict[str, Any]], receipts: Sequence[Mapping[str, Any]], *, step_timestamps: Mapping[Any, Any] | None=None, has_run_command: bool=True, default_step: int=0) -> list[dict[str, Any]]:
		merged = list(events or ())
		if receipts and has_run_command:
			seen = {cls.__issue_action_key(ev) for ev in merged if 'issue_action' == ev.get('kind')}
			ts_pairs = cls.__sorted_step_ts(step_timestamps)
			for rec in receipts:
				key = cls.__issue_action_key(rec)
				if key not in seen:
					rec_ts = ExecutionReceiptRepository.parse_iso_ts(rec.get('ts'))
					step = cls.__resolve_step_for_receipt(rec_ts, ts_pairs, default_step)
					ev = cls.__project_issue_receipt(rec, step)
					if None is not ev:
						seen.add(key)
						merged.append(ev)
			merged.sort(key=lambda item: (int(item.get('step', 0)), int(item.get('sub_step', -1)), 0 if 'issue_action' == item.get('kind') else 1))
		return merged
