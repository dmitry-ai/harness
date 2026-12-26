# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Add software design pattern specification validator and trigger checks":
# https://github.com/dmitry-ai/harness/issues/349
from __future__ import annotations
from pathlib import Path
from typing import Any
# 2026-11-27 "Reorganize Harness scripts into single-class Mage2Pro modules": https://github.com/dmitry-ai/harness/issues/338
from Df.Harness.Arch.Evaluator import Evaluator
# @used-by :func:`Df.Harness.lib.blocked_report_ops._run_runner_audits()`
# @used-by :mod:`agent_tools.arch.evaluator`
# @used-by :mod:`agent_tools.arch`
# @used-by tests/21–40/24.py::T24::t9
def check_runner_architecture(runner) -> None:
	Evaluator.check_runner(runner)
# 2026-12-01 "Scope open arch-auditor findings to owning conversation and targets": https://github.com/dmitry-ai/harness/issues/419
# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
# @used-by :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__architecture_messages()`
# @used-by :meth:`Df.Harness.Journal.ArtifactBackfillReconciler.ArtifactBackfillReconciler.__audit_composite()`
# @used-by :mod:`agent_tools.arch.evaluator`
# @used-by :mod:`agent_tools.arch`
def evaluate_response_architecture(root: Path | None, turn: dict[str, Any] | None, response: str | None, *, blocked_report: bool=False, conversation_id: str | None=None, turn_state: dict[str, Any] | None=None) -> dict[str, Any]:
	return Evaluator().evaluate_response(root, turn, response, blocked_report=blocked_report, conversation_id=conversation_id, turn_state=turn_state)
__all__ = ['check_runner_architecture', 'evaluate_response_architecture']
