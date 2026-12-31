# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Gate.AsyncPollingPreToolGate import AsyncPollingPreToolGate
NAME = AsyncPollingPreToolGate.NAME
PRIORITY = AsyncPollingPreToolGate.PRIORITY
TOOLS = AsyncPollingPreToolGate.TOOLS
# 2026-12-31
# "Add AsyncPollingPreToolGate with 3-read diagnostic window":
# https://github.com/dmitry-ai/harness/issues/1566
# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__load_builtin_entry()`
def check(name: str, args: dict, payload: dict | None=None) -> str | None:
	return AsyncPollingPreToolGate().check(name, args, payload)