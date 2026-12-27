# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
NAME = 'RULES-SEMANTIC-RATCHET-GATE'
PRIORITY = 11
TOOLS = frozenset({'edit_file', 'write_file'})
# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__load_builtin_entry()`
# @used-by tests/41–60/50.py::T50::t12
def check(name: str, args: dict, payload: dict | None=None) -> str | None:
	raw = str((args or {}).get('Path') or '').strip()
	norm = f"/{raw.replace('\\', '/').lower().lstrip('/')}" if raw else ''
	if (not norm) or ('/.agents/rules/' in norm) or (not norm.endswith('.md')) or ('/rules/' not in norm):
		r: str | None = None
	else:
		from Df.Harness.Gate.RuleSemanticRatchet import RuleSemanticRatchet
		r = RuleSemanticRatchet.check_pre_tool(name, args, payload)
	return r