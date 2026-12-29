# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
# 2026-12-27
# "Consolidate cross-platform rule-edit projection in AppWriteContentProjector":
# https://github.com/dmitry-ai/harness/issues/1071
from Df.Harness.App.AppWriteContentProjector import AppWriteContentProjector
import re
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
class RulesBudgetGate:
	NAME = 'RULES-BUDGET-GATE'
	PRIORITY = 10
	# 2026-12-27
	# "Consolidate cross-platform rule-edit projection in AppWriteContentProjector":
	# https://github.com/dmitry-ai/harness/issues/1071
	TOOLS = AppWriteContentProjector.RULE_EDIT_TOOLS
	# @used-by :func:`agent_tools.gates.rules_budget.check()`
	# @used-by tests/41–60/47.py::T47::t10
	# @used-by tests/41–60/47.py::T47::t13
	# @used-by tests/41–60/47.py::T47::t14
	# @used-by tests/41–60/47.py::T47::t5
	# @used-by tests/41–60/47.py::T47::t8
	# @used-by tests/41–60/47.py::T47::t9
	def check(self, name: str, args: dict, payload: dict | None=None) -> str | None:
		# 2026-12-27
		# "Consolidate cross-platform rule-edit projection in AppWriteContentProjector":
		# https://github.com/dmitry-ai/harness/issues/1071
		edits = AppWriteContentProjector.project_tool_edits(name, args or {}, payload, strict=True)
		overrides = {t.resolve(): txt for t, txt, ok in edits if ok and None is not txt}
		r: str | None = None
		for target, content, matched in edits:
			if (not matched) or None is content:
				continue
			norm = f"/{target.as_posix().lower().lstrip('/')}"
			if '/.agents/rules/' in norm:
				err = RulesBudgetGate.__check_local_content(target, content, norm)
			elif re.search('/rules/[^/]+\\.md$', norm):
				from Df.Harness.Gate.RulesAuditor import RulesAuditor
				err = RulesAuditor.check_projected_shared_rule(target, content, overrides=overrides)
			else:
				err = None
			if None is not err:
				r = err
				break
		return r
	# 2026-12-27
	# "Consolidate cross-platform rule-edit projection in AppWriteContentProjector":
	# https://github.com/dmitry-ai/harness/issues/1071
	# @used-by :meth:`RulesBudgetGate.check()`
	@staticmethod
	def __check_local_content(target: Path, content: str, normalized: str) -> str | None:
		r: str | None = None
		if content:
			from Df.Harness.Gate.RulesBudgetPolicy import RulesBudgetPolicy
			from Df.Harness.Gate.RulesManifest import RulesManifest
			pol = RulesBudgetPolicy()
			byte_len = len(content.encode('utf-8'))
			if normalized.endswith('90-project.md') and pol.max_local_map_bytes < byte_len:
				from agent_tools.runtime import PRIMARY
				r = f"Size of 90-project.md ({byte_len} bytes) exceeds the {pol.max_local_map_bytes:,}-byte limit to avoid dropping out of the Antigravity system prompt. Run 'python {(PRIMARY / 'scripts/split_project_rules.py').as_posix()}' for automatic splitting or move the new section into a separate module .agents/rules/9X-<topic>.md."
			elif re.search('/9[1-9]-[^/]+\\.md$', normalized):
				trig = str(RulesManifest.parse_frontmatter(content).get('trigger') or '').strip()
				limit = pol.max_local_module_bytes if 'model_decision' == trig else pol.max_local_map_bytes
				if limit < byte_len:
					r = f"Size of rule module {target} ({byte_len} bytes) exceeds the {limit:,}-byte limit for trigger {trig or 'always_on'}. Split it into smaller topical modules."
		return r