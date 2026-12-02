# 2026-12-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-02 "Implement ThrashCircuitState and ArchThrashGate anti-thrashing circuit breaker": https://github.com/dmitry-ai/harness/issues/520
from __future__ import annotations
from Df.Harness.Gate.ArchThrashGate import ArchThrashGate
NAME = ArchThrashGate.NAME
PRIORITY = ArchThrashGate.PRIORITY
TOOLS = ArchThrashGate.TOOLS
# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__load_builtin_entry()`
def check(name: str, args: dict, payload: dict | None=None) -> str | None:
	return ArchThrashGate().check(name, args, payload)
