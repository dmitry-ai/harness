# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-12-07 "Encapsulate CLI lazy_imports and add CommandRegexBanSpecification": https://github.com/dmitry-ai/harness/issues/567
NAME = 'COMMAND-REGEX-BAN-GATE'
PRIORITY = 72
TOOLS = frozenset({'edit_file', 'write_file'})
# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__load_builtin_entry()`
# @used-by :meth:`test_command_regex_ban.TestCommandRegexBanAndCliLazyImports.test_pre_tool_gate_registry_policy_and_staged_gates()`
def check(name: str, args: dict, payload: dict | None=None) -> str | None:
	raw_p = str((args or {}).get('Path') or '').replace('\\', '/').lower()
	if not (name in TOOLS and raw_p.endswith('.py') and ('/scripts/' in raw_p or raw_p.startswith('scripts/'))):
		r: str | None = None
	else:
		from Df.Harness.Gate.CommandRegexBanPreToolGate import CommandRegexBanPreToolGate
		r = CommandRegexBanPreToolGate().check(name, args, payload)
	return r
