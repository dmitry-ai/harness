# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Gate.TagImmutabilityGate import TagImmutabilityGate
NAME = TagImmutabilityGate.NAME
PRIORITY = TagImmutabilityGate.PRIORITY
TOOLS = TagImmutabilityGate.TOOLS
# 2026-12-31 "Add isolated TagImmutabilityGate PreToolUse gate":
# https://github.com/dmitry-ai/harness/issues/1540
# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__load_builtin_entry()`
def check(name: str, args: dict, payload: dict | None=None) -> str | None:
	return TagImmutabilityGate().check(name, args, payload)