# 2026-11-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
# 2026-12-07 "Implement PytestReceiptPlugin and migrate remaining command consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
from Df.Harness.Command.AnchorSpan import AnchorSpan
from Df.Harness.Gate.FailfastGate import FailfastGate
from Df.Harness.Gate.ScheduleGate import ScheduleGate
# @used-by :mod:`agent_tools.failfast_gate`
def evaluate_pre_tool_use_schedule(name: str, args: dict, payload: dict) -> str | None:
	return ScheduleGate().check(name, args, payload)
# 2026-12-20 "Support Python data-model Xref edges and linked-worktree full-suite guard": https://github.com/dmitry-ai/harness/issues/796
# @used-by :meth:`Df.Harness.Aspect.FailfastMutator.FailfastMutator.mutate()`
# @used-by :meth:`Df.Harness.Hook.RulesServerGate.RulesServerGate.__apply_failfast()`
# @used-by :mod:`agent_tools.failfast_gate`
# @used-by tests/21–40/36.py
def evaluate_pre_tool_use_test_failfast(name: str, args: dict, *, cwd=None) -> tuple[str | None, dict | None]:
	return FailfastGate().evaluate(name, args, cwd=cwd)
# @used-by :mod:`agent_tools.failfast_gate`
def missing_failfast_flag(seg: str) -> tuple[str, str, AnchorSpan] | None:
	return FailfastGate.missing_failfast_flag(seg)
# @used-by :mod:`agent_tools.failfast_gate`
def missing_timeout_guard(seg: str) -> tuple[str, str] | None:
	return FailfastGate.missing_timeout_guard(seg)
__all__ = ['evaluate_pre_tool_use_schedule', 'evaluate_pre_tool_use_test_failfast', 'missing_failfast_flag', 'missing_timeout_guard']
