# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-12-07 "Encapsulate CLI lazy_imports and add CommandRegexBanSpecification": https://github.com/dmitry-ai/harness/issues/567
NAME = 'COMMAND-REGEX-BAN-GATE'
PRIORITY = 72
TOOLS = frozenset({'edit_file', 'write_file'})
# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__load_builtin_entry()`
# @used-by tests/41–60/43.py::T43::t10
def check(name: str, args: dict, payload: dict | None=None) -> str | None:
	raw_p = str((args or {}).get('Path') or '').replace('\\', '/').lower()
	# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
	cwd_p = str((payload or {}).get('cwd') or '').replace('\\', '/').lower().rstrip('/')
	combined = f'{cwd_p}/{raw_p}' if cwd_p and (not raw_p.startswith('/')) else raw_p
	if not (name in TOOLS and raw_p.endswith('.py') and ('/scripts/' in combined or combined.startswith('scripts/'))):
		r: str | None = None
	else:
		from Df.Harness.Gate.CommandRegexBanPreToolGate import CommandRegexBanPreToolGate
		r = CommandRegexBanPreToolGate().check(name, args, payload)
	return r
