# 2026-12-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-02 "Implement TurnBudgetPreToolGate with TurnBudgetCounter and code-workspace ceilings": https://github.com/dmitry-ai/harness/issues/521
from __future__ import annotations
from collections.abc import Callable, Mapping, Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from Df.Harness.lib.storage import dfh_locked, dfh_replace_bytes
import json
import re
_SAFE_KEY_RE = re.compile(r'[^A-Za-z0-9_.-]+')
class TurnBudgetCounter:
	# @used-by :meth:`Df.Harness.Gate.TurnTelemetryRecorder.TurnTelemetryRecorder.record_allowed_step_telemetry()`
	# @used-by :meth:`Df.Harness.Gate.TurnTelemetryRecorder.TurnTelemetryRecorder.record_allowed_write_telemetry()`
	# @used-by :meth:`test_arch_readonly_and_design_draft.ArchReadOnlyAndDesignDraftTests.test_03_turn_budget_counter_atomic_sidecar_preserves_telemetry()`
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
		self.__lock_path = self.__turns_dir / f'{safe}-budget.lock'
	# @used-by :meth:`TurnBudgetCounter.__checkpoint_steps()`
	@staticmethod
	def __active_slice(rows: Sequence[Mapping[str, Any]]) -> Sequence[Mapping[str, Any]]:
		last_idx = -1
		for idx, row in enumerate(rows):
			if isinstance(row, Mapping) and 'USER_INPUT' == row.get('type'):
				last_idx = idx
		return rows[last_idx + 1:] if 0 <= last_idx else rows
	# 2026-12-08 "Implement stdlib ActiveTurnPointer and hook sidecar lifecycle": https://github.com/dmitry-ai/harness/issues/631
	# @used-by :meth:`TurnBudgetCounter.build_turn_dict()`
	def __checkpoint_steps(self, rows: Sequence[Mapping[str, Any]] | None) -> list[int]:
		if None is not rows:
			eff_rows: Sequence[Mapping[str, Any]] = rows
		elif None is self.__transcript_path:
			eff_rows = ()
		else:
			from Df.Harness.Hook.TraceEventCache import TraceEventCache
			eff_rows = TraceEventCache(self.__transcript_path, cwd=self.__root).run()
		steps: list[int] = []
		for idx, row in enumerate(TurnBudgetCounter.__active_slice(eff_rows)):
			if isinstance(row, Mapping) and 'CHECKPOINT' == row.get('type'):
				raw_step = row.get('step_index')
				steps.append(raw_step if isinstance(raw_step, int) and (not isinstance(raw_step, bool)) else idx)
		return steps
	# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
	# @used-by :meth:`TurnBudgetCounter.__update_sidecar()`
	# @used-by :meth:`TurnBudgetCounter.increment()`
	# @used-by :meth:`TurnBudgetCounter.record_write_telemetry()`
	def __read_sidecar(self) -> dict[str, Any]:
		r: dict[str, Any] = {}
		if self.__budget_path.is_file():
			try:
				data = json.loads(self.__budget_path.read_text(encoding='utf-8'))
			except (OSError, ValueError):
				data = None
			if isinstance(data, dict) and self.__turn_key == str(data.get('turn_key') or '').strip():
				r = dict(data)
		return r
	# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
	# @used-by :meth:`TurnBudgetCounter.increment()`
	# @used-by :meth:`TurnBudgetCounter.record_write_telemetry()`
	def __update_sidecar(self, updater: Callable[[dict[str, Any]], None]) -> dict[str, Any]:
		payload: dict[str, Any] = {}
		try:
			with dfh_locked(self.__lock_path):
				payload = self.__read_sidecar()
				payload.setdefault('conversation_id', self.__conversation_id)
				payload['turn_key'] = self.__turn_key
				updater(payload)
				payload['updated_at'] = datetime.now(timezone.utc).isoformat()
				dfh_replace_bytes(self.__budget_path, (json.dumps(payload, ensure_ascii=False, indent='\t', sort_keys=True) + '\n').encode('utf-8'))
		except OSError:
			pass
		return payload
	# @used-by :meth:`test_arch_readonly_and_design_draft.ArchReadOnlyAndDesignDraftTests.test_03_turn_budget_counter_atomic_sidecar_preserves_telemetry()`
	# @used-by :meth:`test_turn_budget_pretool_gate.TurnBudgetPreToolGateTests.test_turn_budget_counter_o1_persistence_and_trace_event_cache_checkpoints()`
	@property
	def budget_path(self) -> Path:
		return self.__budget_path
	# @used-by :meth:`TurnBudgetCounter.increment()`
	def build_turn_dict(self, tool_step_count: int, *, checkpoint_steps: Sequence[int] | None=None, rows: Sequence[Mapping[str, Any]] | None=None, touched_files: Sequence[str]=()) -> dict[str, Any]:
		cps = list(checkpoint_steps) if None is not checkpoint_steps else self.__checkpoint_steps(rows)
		return {'compaction': {'checkpoint_steps': cps}, 'delegation': {'tool_step_count': int(tool_step_count)}, 'touched_files': list(touched_files), 'turn_id': self.__turn_id or self.__turn_key}
	# @used-by :meth:`Df.Harness.Gate.TurnTelemetryRecorder.TurnTelemetryRecorder.record_allowed_step_telemetry()`
	# @used-by :meth:`test_arch_readonly_and_design_draft.ArchReadOnlyAndDesignDraftTests.test_03_turn_budget_counter_atomic_sidecar_preserves_telemetry()`
	# @used-by :meth:`test_turn_budget_pretool_gate.TurnBudgetPreToolGateTests.test_turn_budget_counter_o1_persistence_and_trace_event_cache_checkpoints()`
	def increment(self, *, count_step: bool=True, rows: Sequence[Mapping[str, Any]] | None=None, touched_files: Sequence[str]=()) -> dict[str, Any]:
		if count_step:
			# @used-by :meth:`TurnBudgetCounter.increment()`
			def _bump(data: dict[str, Any]) -> None:
				raw = data.get('tool_step_count')
				cur = raw if isinstance(raw, int) and (not isinstance(raw, bool)) and 0 <= raw else 0
				data['tool_step_count'] = cur + 1
			count = int(self.__update_sidecar(_bump).get('tool_step_count') or 0)
		else:
			raw = self.__read_sidecar().get('tool_step_count')
			count = raw if isinstance(raw, int) and (not isinstance(raw, bool)) and 0 <= raw else 0
		return self.build_turn_dict(count, rows=rows, touched_files=touched_files)
	# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
	# @used-by :meth:`Df.Harness.Gate.TurnTelemetryRecorder.TurnTelemetryRecorder.record_allowed_write_telemetry()`
	# @used-by :meth:`test_arch_readonly_and_design_draft.ArchReadOnlyAndDesignDraftTests.test_03_turn_budget_counter_atomic_sidecar_preserves_telemetry()`
	def record_write_telemetry(self, rel_path: str, *, is_production: bool, is_tracked: bool) -> dict[str, Any]:
		norm = str(rel_path or '').strip().replace('\\', '/')
		# @used-by :meth:`TurnBudgetCounter.record_write_telemetry()`
		def _record(data: dict[str, Any]) -> None:
			if is_production:
				cur_p = data.get('production_write_count')
				data['production_write_count'] = (cur_p if isinstance(cur_p, int) and (not isinstance(cur_p, bool)) else 0) + 1
				touched = [str(p) for p in (data.get('production_touched_files') or ()) if isinstance(p, str)]
				if norm and norm not in touched:
					touched.append(norm)
				data['production_touched_files'] = touched
			if is_tracked:
				cur_t = data.get('tracked_code_write_count')
				data['tracked_code_write_count'] = (cur_t if isinstance(cur_t, int) and (not isinstance(cur_t, bool)) else 0) + 1
		return self.__update_sidecar(_record) if is_production or is_tracked else self.__read_sidecar()
