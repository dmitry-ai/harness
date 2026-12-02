# 2026-12-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-02 "Implement TurnBudgetPreToolGate with TurnBudgetCounter and code-workspace ceilings": https://github.com/dmitry-ai/harness/issues/521
from __future__ import annotations
from Df.Harness.Gate.TurnBudgetPreToolGate import TurnBudgetPreToolGate
NAME = TurnBudgetPreToolGate.NAME
PRIORITY = TurnBudgetPreToolGate.PRIORITY
TOOLS = TurnBudgetPreToolGate.TOOLS
# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__load_builtin_entry()`
def check(name: str, args: dict, payload: dict | None=None) -> str | None:
	return TurnBudgetPreToolGate().check(name, args, payload)
