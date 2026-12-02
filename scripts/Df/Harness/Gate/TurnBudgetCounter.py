# 2026-12-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-02 "Implement TurnBudgetPreToolGate with TurnBudgetCounter and code-workspace ceilings": https://github.com/dmitry-ai/harness/issues/521
from __future__ import annotations
from collections.abc import Mapping, Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from Df.Harness.Hook.TraceEventCache import TraceEventCache
from Df.Harness.lib.storage import dfh_replace_bytes
import json
import re
_SAFE_KEY_RE = re.compile(r'[^A-Za-z0-9_.-]+')
class TurnBudgetCounter:
	# @used-by :meth:`Df.Harness.Gate.TurnBudgetPreToolGate.TurnBudgetPreToolGate.check()`
	# @used-by :meth:`test_turn_budget_pretool_gate.TurnBudgetPreToolGateTests.test_turn_budget_counter_o1_persistence_and_trace_event_cache_checkpoints()`
	def __init__(self, root: str | Path, turns_dir: Path, turn_key: str, conversation_id: str, *, transcript_path: Path | None=None, turn_id: str | None=None) -> None:
		self.__root = Path(root)
		self.__turns_dir = Path(turns_dir)
		self.__turn_key = str(turn_key).strip()
		self.__conversation_id = str(conversation_id).strip().lower()
		self.__transcript_path = Path(transcript_path) if None is not transcript_path else None
		self.__turn_id = turn_id
		safe = _SAFE_KEY_RE.sub('_', self.__turn_key).strip('_') or 'turn'
		self.__budget_path = self.__turns_dir / f'{safe}-budget.json'
	# @used-by :meth:`TurnBudgetCounter.__checkpoint_steps()`
	@staticmethod
	def __active_slice(rows: Sequence[Mapping[str, Any]]) -> Sequence[Mapping[str, Any]]:
		last_idx = -1
		for idx, row in enumerate(rows):
			if isinstance(row, Mapping) and 'USER_INPUT' == row.get('type'):
				last_idx = idx
		return rows[last_idx + 1:] if 0 <= last_idx else rows
	# @used-by :meth:`TurnBudgetCounter.build_turn_dict()`
	def __checkpoint_steps(self, rows: Sequence[Mapping[str, Any]] | None) -> list[int]:
		eff_rows: Sequence[Mapping[str, Any]] = rows if None is not rows else (TraceEventCache(self.__transcript_path, cwd=self.__root).run() if None is not self.__transcript_path else ())
		steps: list[int] = []
		for idx, row in enumerate(TurnBudgetCounter.__active_slice(eff_rows)):
			if isinstance(row, Mapping) and 'CHECKPOINT' == row.get('type'):
				raw_step = row.get('step_index')
				steps.append(raw_step if isinstance(raw_step, int) and (not isinstance(raw_step, bool)) else idx)
		return steps
	# @used-by :meth:`TurnBudgetCounter.increment()`
	def __read_step_count(self) -> int:
		r = 0
		if self.__budget_path.is_file():
			try:
				data = json.loads(self.__budget_path.read_text(encoding='utf-8'))
			except (OSError, ValueError):
				data = None
			if isinstance(data, dict) and self.__turn_key == str(data.get('turn_key') or '').strip():
				raw = data.get('tool_step_count')
				if isinstance(raw, int) and (not isinstance(raw, bool)) and 0 <= raw:
					r = raw
		return r
	# @used-by :meth:`TurnBudgetCounter.increment()`
	def __write_step_count(self, count: int) -> None:
		payload = {'conversation_id': self.__conversation_id, 'tool_step_count': count, 'turn_key': self.__turn_key, 'updated_at': datetime.now(timezone.utc).isoformat()}
		try:
			dfh_replace_bytes(self.__budget_path, (json.dumps(payload, ensure_ascii=False, indent='\t', sort_keys=True) + '\n').encode('utf-8'))
		except OSError:
			pass
	# @used-by :meth:`test_turn_budget_pretool_gate.TurnBudgetPreToolGateTests.test_turn_budget_counter_o1_persistence_and_trace_event_cache_checkpoints()`
	@property
	def budget_path(self) -> Path:
		return self.__budget_path
	# @used-by :meth:`TurnBudgetCounter.increment()`
	def build_turn_dict(self, tool_step_count: int, *, checkpoint_steps: Sequence[int] | None=None, rows: Sequence[Mapping[str, Any]] | None=None, touched_files: Sequence[str]=()) -> dict[str, Any]:
		cps = list(checkpoint_steps) if None is not checkpoint_steps else self.__checkpoint_steps(rows)
		return {'compaction': {'checkpoint_steps': cps}, 'delegation': {'tool_step_count': int(tool_step_count)}, 'touched_files': list(touched_files), 'turn_id': self.__turn_id or self.__turn_key}
	# @used-by :meth:`Df.Harness.Gate.TurnBudgetPreToolGate.TurnBudgetPreToolGate.check()`
	# @used-by :meth:`test_turn_budget_pretool_gate.TurnBudgetPreToolGateTests.test_turn_budget_counter_o1_persistence_and_trace_event_cache_checkpoints()`
	def increment(self, *, count_step: bool=True, rows: Sequence[Mapping[str, Any]] | None=None, touched_files: Sequence[str]=()) -> dict[str, Any]:
		count = self.__read_step_count()
		if count_step:
			count += 1
			self.__write_step_count(count)
		return self.build_turn_dict(count, rows=rows, touched_files=touched_files)
