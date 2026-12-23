# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Register markdown_slop builtin gate and remove embedded RulesServerGate hook": https://github.com/dmitry-ai/harness/issues/859
from __future__ import annotations
NAME = 'DOC-4 / VERIFY-1 Anti-Slop Hook'
PRIORITY = 140
TOOLS = frozenset({'edit_file', 'write_file'})
# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__load_builtin_entry()`
# @used-by :meth:`test_markdown_slop_builtin_gate.MarkdownSlopBuiltinGateTests.test_02_markdown_slop_builtin_check_lazy_on_non_md_and_enforced_via_rules_server_gate()`
def check(name: str, args: dict, payload: dict | None=None) -> str | None:
	raw_p = str((args or {}).get('Path') or '').strip()
	if raw_p.lower().endswith('.md'):
		from Df.Harness.Hook.MarkdownSlopGate import MarkdownSlopGate
		eff = {**(payload if isinstance(payload, dict) else {}), 'toolCall': {'args': args, 'name': name}}
		r = MarkdownSlopGate(eff).check_violation()
	else:
		r = None
	return r