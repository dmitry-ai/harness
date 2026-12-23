# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Enforce dual-layer main-checkout Git mutation guard with lease-bound WorktreeMerger token":
# https://github.com/dmitry-ai/harness/issues/840
from __future__ import annotations
from Df.Harness.Gate.MainCheckoutGitMutationGate import MainCheckoutGitMutationGate
NAME = MainCheckoutGitMutationGate.NAME
PRIORITY = MainCheckoutGitMutationGate.PRIORITY
TOOLS = MainCheckoutGitMutationGate.TOOLS
# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__load_builtin_entry()`
def check(name: str, args: dict, payload: dict | None=None) -> str | None:
	return MainCheckoutGitMutationGate().check(name, args, payload)
