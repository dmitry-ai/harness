# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from Df.Harness.lib.path_resolve import dfh_project_paths
import json
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
# 2026-12-12 "Align LivenessProbe tail completion with TurnScanner and transition abandoned turns": https://github.com/dmitry-ai/harness/issues/684
_TERMINAL_STATUSES = frozenset({'abandoned', 'conflict', 'delivered', 'handed_off'})
_WINDOW_5H_SECONDS = 18000
class BudgetEvaluator:
	# 2026-12-02 "Implement TurnBudgetPreToolGate with TurnBudgetCounter and code-workspace ceilings": https://github.com/dmitry-ai/harness/issues/521
	# 2026-12-02 "Disable hard code-workspace volume ceilings in BudgetEvaluator and TurnBudgetPreToolGate": https://github.com/dmitry-ai/harness/issues/535
	# 2026-12-08 "Disable client volume ceilings and prohibit rotation or compaction blocked-report exits": https://github.com/dmitry-ai/harness/issues/629
	# @used-by :func:`Df.Harness.lib.completion_checks.dfh_budget_status()`
	# @used-by :func:`agent_tools.budget.compute_budget_status()`
	# @used-by :meth:`test_df_harness_s11_wave2d.DfHarnessS11Wave2DTests.test_completion_subsystem_classes()`
	# @used-by :meth:`test_liveness_tail_and_abandoned_turns.LivenessTailAndAbandonedTurnsTests.test_04_abandoned_turn_terminal_in_budget_and_reopenable_on_live_begin()`
	# @used-by :meth:`test_turn_budget_pretool_gate.TurnBudgetPreToolGateTests.test_budget_evaluator_disables_code_workspace_ceilings_while_preserving_client_scoping()`
	# @used-by :meth:`test_upwork_workflow_roundtrip_and_cold_budget.UpworkWorkflowRoundtripAndColdBudgetTests.test_03_upwork_150_plus_calls_rework_round_and_probe_error_hydration_e2e()`
	def __init__(self, root: str | Path, turn: dict[str, Any], *, turns_dir: Path | None=None, read_fn=None, max_checkpoints: int | None=None, max_tool_steps: int | None=None, max_window_5h_steps: int | None=None) -> None:
		self.__root = Path(root)
		self.__turn = turn
		self.__turns_dir = turns_dir
		self.__read_fn = read_fn or (lambda p: json.loads(p.read_bytes().decode('utf-8')))
	# @used-by :meth:`BudgetEvaluator.run()`
	def __active_window_5h_steps(self, turns_dir: Path, cur_tid: Any, tool_steps: int) -> int:
		now_ts = datetime.now(timezone.utc).timestamp()
		total = tool_steps
		if turns_dir.is_dir():
			for tf in turns_dir.glob('*.json'):
				if '-' in tf.stem:
					continue
				try:
					if _WINDOW_5H_SECONDS >= now_ts - tf.stat().st_mtime:
						td = self.__read_fn(tf)
						if td.get('native_turn_id') != cur_tid and td.get('status') not in _TERMINAL_STATUSES:
							total += int((td.get('delegation_check') or {}).get('tool_step_count') or 0)
				except (OSError, ValueError):
					pass
		return total
	# 2026-12-02 "Disable hard code-workspace volume ceilings in BudgetEvaluator and TurnBudgetPreToolGate": https://github.com/dmitry-ai/harness/issues/535
	# @used-by :func:`Df.Harness.lib.completion_checks.dfh_budget_status()`
	# @used-by :func:`agent_tools.budget.compute_budget_status()`
	# @used-by :meth:`test_df_harness_s11_wave2d.DfHarnessS11Wave2DTests.test_completion_subsystem_classes()`
	# @used-by :meth:`test_liveness_tail_and_abandoned_turns.LivenessTailAndAbandonedTurnsTests.test_04_abandoned_turn_terminal_in_budget_and_reopenable_on_live_begin()`
	# @used-by :meth:`test_turn_budget_pretool_gate.TurnBudgetPreToolGateTests.test_budget_evaluator_disables_code_workspace_ceilings_while_preserving_client_scoping()`
	# @used-by :meth:`test_upwork_workflow_roundtrip_and_cold_budget.UpworkWorkflowRoundtripAndColdBudgetTests.test_03_upwork_150_plus_calls_rework_round_and_probe_error_hydration_e2e()`
	def run(self) -> dict[str, Any]:
		pp = dfh_project_paths(self.__root, exact_root=True)
		turns_dir = self.__turns_dir if None is not self.__turns_dir else (pp.turns_dir if pp.has_explicit_path('turns_dir') else pp.data_dir / 'turns')
		is_client_proj = pp.project_json.is_file()
		cp_count = len((self.__turn.get('compaction') or {}).get('checkpoint_steps') or ())
		tool_steps = int((self.__turn.get('delegation') or {}).get('tool_step_count') or 0)
		window_5h_steps = self.__active_window_5h_steps(turns_dir, self.__turn.get('turn_id'), tool_steps) if is_client_proj else tool_steps
		cont_low = pp.continuation_md.as_posix().lower()
		kb_prefix = pp.kb_dir.as_posix().lower().rstrip('/') + '/'
		touched = [str(x).replace('\\', '/').lower() for x in (self.__turn.get('touched_files') or ())]
		continuation_saved = any((x.endswith('/data/continuation.md') or x.endswith('\ua616/data/continuation.md') or x == cont_low for x in touched))
		kb_saved = any(('/\ua616/kb/' in x or x.endswith('/kb/analysis.md') or x.endswith('/kb/analysis.json') or x.startswith(kb_prefix) for x in touched))
		# 2026-12-08 "Disable client volume ceilings and prohibit rotation or compaction blocked-report exits": https://github.com/dmitry-ai/harness/issues/629
		return {'verified': True, 'checkpoint_count': cp_count, 'max_checkpoints': None, 'tool_step_count': tool_steps, 'max_tool_steps': None, 'window_5h_tool_steps': window_5h_steps, 'max_window_5h_tool_steps': None, 'client_artifacts_scoped': is_client_proj, 'graceful_checkpoint_required': False, 'continuation_saved': continuation_saved, 'kb_saved': kb_saved}
