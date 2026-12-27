# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-12-27
# "Consolidate cross-platform rule-edit projection in AppWriteContentProjector":
# https://github.com/dmitry-ai/harness/issues/1071
from Df.Harness.App.AppWriteContentProjector import AppWriteContentProjector
NAME = 'RULES-SEMANTIC-RATCHET-GATE'
PRIORITY = 11
# 2026-12-27
# "Consolidate cross-platform rule-edit projection in AppWriteContentProjector":
# https://github.com/dmitry-ai/harness/issues/1071
TOOLS = AppWriteContentProjector.RULE_EDIT_TOOLS
# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__load_builtin_entry()`
# @used-by tests/41–60/47.py::T47::t11
# @used-by tests/41–60/50.py::T50::t12
def check(name: str, args: dict, payload: dict | None=None) -> str | None:
	# 2026-12-27
	# "Consolidate cross-platform rule-edit projection in AppWriteContentProjector":
	# https://github.com/dmitry-ai/harness/issues/1071
	if not AppWriteContentProjector.might_touch_shared_rule(name, args or {}, payload):
		r: str | None = None
	else:
		from Df.Harness.Gate.RuleSemanticRatchet import RuleSemanticRatchet
		r = RuleSemanticRatchet.check_pre_tool(name, args, payload)
	return r