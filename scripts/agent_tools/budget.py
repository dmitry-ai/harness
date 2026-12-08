# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
from Df.Harness.Completion.BudgetEvaluator import BudgetEvaluator
# 2026-12-08 "Disable client volume ceilings and prohibit rotation or compaction blocked-report exits": https://github.com/dmitry-ai/harness/issues/629
# @used-by unused
def compute_budget_status(root: str | Path, turn: dict[str, Any], *, turns_dir: Path | None=None, read_fn=None, max_checkpoints: int | None=None, max_tool_steps: int | None=None, max_window_5h_steps: int | None=None) -> dict[str, Any]:
	return BudgetEvaluator(root, turn, turns_dir=turns_dir, read_fn=read_fn, max_checkpoints=max_checkpoints, max_tool_steps=max_tool_steps, max_window_5h_steps=max_window_5h_steps).run()