# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Iterable, Mapping, Sequence
from typing import Any
from Df.Harness.lib.ag_inputs import dfh_extract_subagent_step_anchors
from Df.Harness.lib.codex_trace import dfh_extract_codex_spawn_output_uuids
# 2026-12-26 "Anchor subagent trace events to per-child interaction steps across TurnScanners": https://github.com/dmitry-ai/harness/issues/981
class SubagentAnchorResolver:
	# 2026-12-26 "Anchor subagent trace events to per-child interaction steps across TurnScanners": https://github.com/dmitry-ai/harness/issues/981
	# @used-by :meth:`SubagentAnchorResolver.codex_seeds_and_anchors()`
	@staticmethod
	def __codex_record_ids(parent_low: str, rec: Mapping[str, Any]) -> list[str]:
		ids = [uid for uid in rec.get('target_subagents', ()) if uid and str(uid).strip().lower() != parent_low]
		if any((str(tool).endswith(('spawn_agent', 'invoke_subagent')) for tool in rec.get('tools', ()))):
			ids.extend((uid for out in rec.get('outputs', ()) for uid in dfh_extract_codex_spawn_output_uuids(str(out)) if uid and str(uid).strip().lower() != parent_low))
		return ids
	# 2026-12-26 "Anchor subagent trace events to per-child interaction steps across TurnScanners": https://github.com/dmitry-ai/harness/issues/981
	# @used-by :meth:`SubagentAnchorResolver.sort_issue_first_events()`
	@staticmethod
	def __issue_first_sort_key(item: Any) -> tuple[int, int, int]:
		if not isinstance(item, Mapping):
			r = (0, -1, 2)
		else:
			raw_st, raw_sub, kind = (item.get('step', 0), item.get('sub_step'), item.get('kind'))
			st = raw_st if int is type(raw_st) else 0
			sub = raw_sub if int is type(raw_sub) else -1
			k_ord = 0 if 'issue_action' == kind else (1 if 'repo_init' == kind else 2)
			r = (st, sub, k_ord)
		return r
	# 2026-12-26 "Anchor subagent trace events to per-child interaction steps across TurnScanners": https://github.com/dmitry-ai/harness/issues/981
	# @used-by :meth:`Df.Harness.Platform.Antigravity.IncrementalScanPolicy.IncrementalScanPolicy.skipped_visited_cids()`
	# @used-by :meth:`Df.Harness.Platform.Antigravity.TurnScanner.TurnScanner.__collect_subagent_bfs()`
	# @used-by tests/21–40/35.py::T35::t1
	# @used-by tests/21–40/35.py::T35::t7
	@staticmethod
	def antigravity_anchors(segment: list, parent_id: str='') -> dict[str, int | None]:
		p_low = str(parent_id or '').strip().lower()
		return {cid_low: step for cid, step in dfh_extract_subagent_step_anchors(segment).items() if (cid_low := cid.strip().lower()) and cid_low != p_low}
	# 2026-12-26 "Anchor subagent trace events to per-child interaction steps across TurnScanners": https://github.com/dmitry-ai/harness/issues/981
	# @used-by :meth:`Df.Harness.Platform.Codex.TurnScanner.TurnScanner.__collect_subagent_bfs()`
	# @used-by tests/21–40/35.py::T35::t3
	# @used-by tests/21–40/35.py::T35::t7
	@classmethod
	def codex_seeds_and_anchors(cls, parent_id: str, tool_records: Sequence[Mapping[str, Any]], unclaimed: Iterable[str]=()) -> tuple[list[tuple[str, bool, str]], dict[str, int | None]]:
		p_low = str(parent_id or '').strip().lower()
		seeds: list[tuple[str, bool, str]] = [(cid, False, parent_id) for cid in unclaimed if cid and str(cid).strip().lower() != p_low]
		anchors: dict[str, int | None] = {}
		for rec in tool_records:
			raw_step = rec.get('step')
			step = raw_step if int is type(raw_step) else None
			for uid in cls.__codex_record_ids(p_low, rec):
				seeds.append((uid, False, parent_id))
				cls.record(anchors, uid, step)
		return (seeds, anchors)
	# 2026-12-26 "Anchor subagent trace events to per-child interaction steps across TurnScanners": https://github.com/dmitry-ai/harness/issues/981
	# @used-by :meth:`Df.Harness.Platform.Antigravity.TurnScanner.TurnScanner.__resolve_subagent_child()`
	# @used-by :meth:`Df.Harness.Platform.Codex.TurnScanner.TurnScanner.__resolve_subagent_child()`
	# @used-by :meth:`Df.Harness.Platform.OpenCode.TurnScanner.TurnScanner.__handle_synthetic_msg()`
	# @used-by :meth:`Df.Harness.Platform.OpenCode.TurnScanner.TurnScanner.__record_subagent_spawns()`
	# @used-by :meth:`Df.Harness.Platform.OpenCode.TurnScanner.TurnScanner.__resolve_subagent_child()`
	# @used-by :meth:`SubagentAnchorResolver.codex_seeds_and_anchors()`
	# @used-by tests/21–40/35.py::T35::t1
	@staticmethod
	def record(anchors: dict[str, int | None], cid: str, step: int | None, ids: list[str] | None=None) -> None:
		clean = str(cid or '').strip()
		if clean:
			if None is not ids and clean not in ids:
				ids.append(clean)
			key = clean.lower()
			if int is type(step):
				prev = anchors.get(key)
				if None is prev or step > prev:
					anchors[key] = step
	# 2026-12-26 "Anchor subagent trace events to per-child interaction steps across TurnScanners": https://github.com/dmitry-ai/harness/issues/981
	# @used-by :meth:`Df.Harness.Platform.Antigravity.TurnScanner.TurnScanner.__resolve_subagent_child()`
	# @used-by :meth:`Df.Harness.Platform.Codex.TurnScanner.TurnScanner.__resolve_subagent_child()`
	# @used-by :meth:`Df.Harness.Platform.OpenCode.TurnScanner.TurnScanner.__resolve_subagent_child()`
	# @used-by tests/21–40/35.py::T35::t1
	# @used-by tests/21–40/35.py::T35::t7
	@staticmethod
	def resolve(anchors: Mapping[str, int | None], cid: str, parent_id: str, fallback: int) -> int:
		c_val = anchors.get(str(cid or '').strip().lower())
		if int is type(c_val):
			r = c_val
		else:
			p_val = anchors.get(str(parent_id or '').strip().lower())
			r = p_val if int is type(p_val) else int(fallback)
		return r
	# 2026-12-26 "Anchor subagent trace events to per-child interaction steps across TurnScanners": https://github.com/dmitry-ai/harness/issues/981
	# @used-by :meth:`Df.Harness.Platform.Antigravity.TurnScanner.TurnScanner.__collect_subagent_bfs()`
	# @used-by :meth:`Df.Harness.Platform.Codex.TurnScanner.TurnScanner.__collect_subagent_bfs()`
	# @used-by :meth:`Df.Harness.Platform.OpenCode.TurnScanner.TurnScanner.__collect_subagent_bfs()`
	# @used-by tests/21–40/35.py::T35::t7
	@classmethod
	def sort_issue_first_events(cls, events: list[Any]) -> None:
		if 1 < len(events):
			events.sort(key=cls.__issue_first_sort_key)