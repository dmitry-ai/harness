# 2026-12-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-02 "Implement StallCircuitState and StallCircuitGate zero-progress loop detector": https://github.com/dmitry-ai/harness/issues/537
from __future__ import annotations
from Df.Harness.Gate.StallCircuitGate import StallCircuitGate
NAME = StallCircuitGate.NAME
PRIORITY = StallCircuitGate.PRIORITY
TOOLS = StallCircuitGate.TOOLS
# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__load_builtin_entry()`
def check(name: str, args: dict, payload: dict | None=None) -> str | None:
	return StallCircuitGate().check(name, args, payload)
