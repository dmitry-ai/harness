# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Implement leaf review contracts and non-waivable ReviewPromptPreToolGate": https://github.com/dmitry-ai/harness/issues/632
from __future__ import annotations
NAME = 'REVIEW-PROMPT-GATE'
PRIORITY = 45
TOOLS = frozenset({'invoke_subagent'})
# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__load_builtin_entry()`
# @used-by :meth:`test_review_prompt_gate.ReviewPromptGateTests.test_03_pre_tool_gate_classifies_scopes_and_allows_non_review_subagents()`
def check(name: str, args: dict, payload: dict | None=None) -> str | None:
	has_subs = isinstance(args, dict) and bool(args.get('Subagents'))
	type_name = str(args.get('TypeName') or '').strip() if isinstance(args, dict) else ''
	if 'invoke_subagent' != name or ((not has_subs) and type_name in ('af-worker', 'browser', 'research')):
		r: str | None = None
	else:
		from Df.Harness.Gate.ReviewPromptPreToolGate import ReviewPromptPreToolGate
		r = ReviewPromptPreToolGate().check(name, args, payload)
	return r
