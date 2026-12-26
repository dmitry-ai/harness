# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
import re
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
class RulesBudgetGate:
	NAME = 'RULES-BUDGET-GATE'
	PRIORITY = 10
	TOOLS = frozenset({'write_file', 'edit_file'})
	# @used-by :meth:`RulesBudgetGate.check()`
	@staticmethod
	def __check_local_rule(name: str, args: dict, path: str, normalized: str) -> str | None:
		r = None
		# 2026-12-27 "Implement trigger-aware RulesBudgetPolicy for always_on and model_decision rules": https://github.com/dmitry-ai/harness/issues/1002
		content = RulesBudgetGate.__prospective_local_text(name, args, path)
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
					r = f"Size of rule module {path} ({byte_len} bytes) exceeds the {limit:,}-byte limit for trigger {trig or 'always_on'}. Split it into smaller topical modules."
		return r
	# 2026-12-27 "Implement trigger-aware RulesBudgetPolicy for always_on and model_decision rules": https://github.com/dmitry-ai/harness/issues/1002
	# @used-by :meth:`RulesBudgetGate.__check_local_rule()`
	@staticmethod
	def __prospective_local_text(name: str, args: dict, path: str) -> str | None:
		r: str | None = None
		if 'write_file' == name:
			raw = args.get('Content')
			r = raw if isinstance(raw, str) else None
		elif 'edit_file' == name:
			from pathlib import Path
			tgt, repl = (args.get('Target'), args.get('Replacement'))
			target = Path(path) if path else None
			if isinstance(tgt, str) and isinstance(repl, str) and None is not target and target.is_file():
				old = target.read_text(encoding='utf-8-sig', errors='replace')
				r = old.replace(tgt, repl) if tgt in old else repl
			elif isinstance(repl, str):
				r = repl
		return r
	# @used-by :func:`agent_tools.gates.rules_budget.check()`
	# @used-by tests/41–60/47.py::T47::t5
	# @used-by tests/41–60/47.py::T47::t8
	def check(self, name: str, args: dict, payload: dict | None=None) -> str | None:
		path = str(args.get('Path') or '')
		normalized = path.replace('\\', '/').lower() if path else ''
		if '/.agents/rules/' in normalized:
			r = RulesBudgetGate.__check_local_rule(name, args, path, normalized)
		elif re.search('/rules/[^/]+\\.md$', normalized):
			from Df.Harness.Gate.RulesAuditor import RulesAuditor
			r = RulesAuditor.check_shared_rule_edit(name, args)
		else:
			r = None
		return r
