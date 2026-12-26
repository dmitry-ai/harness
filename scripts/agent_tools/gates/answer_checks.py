# 2026-11-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
from Df.Harness.Gate.AnswerChecksGate import AnswerChecksGate
ANSWER_GATES = AnswerChecksGate.ANSWER_GATES
# @used-by :func:`Df.Harness.lib.completion_commands.dfh_check_answer()`
# @used-by :mod:`agent_tools.gates.answer_checks`
# @used-by :mod:`agent_tools.gates`
# @used-by tests/21–40/24.py::T24::t9
def run_answer_gates(ctx: dict) -> tuple[list[dict], dict[str, bool]]:
	return AnswerChecksGate().run(ctx)
__all__ = ['ANSWER_GATES', 'run_answer_gates']
