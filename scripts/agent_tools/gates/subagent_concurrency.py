# 2026-12-21 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-21 "Enforce subagent concurrency cap and quota pacing guard": https://github.com/dmitry-ai/harness/issues/810
from __future__ import annotations
NAME = 'SUBAGENT-CONCURRENCY-GATE'
PRIORITY = 47
# 2026-12-22 "Implement cross-platform code-worker role and quota-gated flat orchestration": https://github.com/dmitry-ai/harness/issues/820
TOOLS = frozenset({'invoke_subagent', 'subagent'})
# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__load_builtin_entry()`
def check(name: str, args: dict, payload: dict | None=None) -> str | None:
	if name not in TOOLS:
		r: str | None = None
	else:
		from Df.Harness.Gate.SubagentConcurrencyPreToolGate import SubagentConcurrencyPreToolGate
		r = SubagentConcurrencyPreToolGate().check(name, args, payload)
	return r