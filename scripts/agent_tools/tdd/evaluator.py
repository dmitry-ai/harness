# 2026-11-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
from Df.Harness.Tdd.Evaluator import Evaluator
from .exemption import is_write_event_exempt
# @used-by :mod:`agent_tools.tdd.evaluator`
def _command_matches_scope(event: dict, scope_str: str, written_test_files: set[str]) -> bool:
	return Evaluator.command_matches_scope(event, scope_str, written_test_files)
# @used-by :mod:`agent_tools.tdd.evaluator`
def _git_main_repo_root(repo: Path) -> Path:
	return Evaluator.git_main_repo_root(repo)
# @used-by :func:`Df.Harness.lib.completion_checks.dfh_tdd_status()`
# @used-by :mod:`agent_tools.tdd.evaluator`
# @used-by :mod:`agent_tools.tdd_gate`
# @used-by :mod:`agent_tools.tdd`
def evaluate_tdd_events(events: list[dict], *, require_final_full_green: bool=True, project_root: Path | None=None) -> dict:
	return Evaluator(events, require_final_full_green=require_final_full_green, project_root=project_root, is_exempt_fn=is_write_event_exempt).evaluate()
__all__ = ['_command_matches_scope', '_git_main_repo_root', 'evaluate_tdd_events']
