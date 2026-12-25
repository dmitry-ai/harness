# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from typing import Any
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
from Df.Harness.Grounding.ScopeDeferralEvaluator import ScopeDeferralEvaluator
# @used-by :func:`Df.Harness.lib.blocked_report_ops.dfh_evaluate_runner_code_hygiene()`
def check_runner_scope_deferral(runner, lifecycle_chk: dict[str, Any]) -> None:
	ScopeDeferralEvaluator.check_runner(runner, lifecycle_chk)
# 2026-12-24 "Resolve interim-wait FILE-3 conflict and stale scope_deferral_check entries on interrupted turns": https://github.com/dmitry-ai/harness/issues/900
# @used-by :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__scope_deferral_messages()`
def evaluate_scope_deferral(turn: dict[str, Any] | None, turn_state: dict[str, Any] | None, lifecycle_chk: dict[str, Any] | None, response: str | None=None, *, blocked_report: bool=False, project_root: Any=None) -> dict[str, Any]:
	return ScopeDeferralEvaluator(turn, turn_state, lifecycle_chk, response, blocked_report=blocked_report, project_root=project_root).evaluate()
# @used-by unused
def find_explicit_stop_consent(turn: dict[str, Any] | None, turn_state: dict[str, Any] | None=None) -> dict[str, Any] | None:
	return ScopeDeferralEvaluator.find_explicit_stop_consent(turn, turn_state)