# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from Df.Harness.Gate.RulesAuditChecker import RulesAuditChecker
# 2026-12-27 "Implement trigger-aware RulesBudgetPolicy for always_on and model_decision rules": https://github.com/dmitry-ai/harness/issues/1002
from Df.Harness.Gate.RulesBudgetPolicy import RulesBudgetPolicy
from Df.Harness.Gate.RulesManifest import RulesManifest
import re
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
class RulesAuditor:
	__SEMANTIC_AUDIT_CHECKLIST = (
		'Read every listed shared rule file and skill file in full before issuing findings.  ',
		'Evaluate the four arXiv:2606.15828 §V-B configuration smells plus /doctor prompt-audit hygiene criteria:  ',
		'1. Skill Leakage — rare or domain-specific multi-step workflows remaining in always_on rules instead of skills or model_decision modules.  ',
		'1. Lint Leakage — mechanically enforceable style or formatting instructions that duplicate pre-commit or PreToolUse gates.  ',
		'1. Blind References — file or tool paths mentioned without stating their purpose and activation condition.  ',
		'1. Conflicting Instructions — contradictory, outdated, or cross-platform directives (advisory report only; verify every candidate with exact quotes because LLM precision on conflicts was 57% in arXiv:2606.15828).  ',
		'1. /doctor prompt-audit — obsolete clauses, duplicated rules, and concrete extraction candidates into skills or deterministic hooks.  ',
		'Report each finding neutrally with file path, line range, verbatim quote, smell category, and verdict (confirmed_defect, advisory_candidate, or no_defect_found).  ',
	)
	__SHARED_RULE_PATH_RE = re.compile(r'/rules/[^/]+\.md$', re.I)
	# 2026-12-27 "Implement trigger-aware RulesBudgetPolicy for always_on and model_decision rules": https://github.com/dmitry-ai/harness/issues/1002
	# @used-by :func:`agent_tools.rules_audit.audit_rules()`
	# @used-by :meth:`Df.Harness.Gate.RulesManifest.RulesManifest.__build_doctor_rule_meta()`
	# @used-by :meth:`RulesAuditor.verify_staged()`
	# @used-by tests/41–60/41.py::T41::t5
	# @used-by tests/41–60/41.py::T41::t6
	# @used-by tests/41–60/47.py::T47::t2
	# @used-by tests/41–60/47.py::T47::t3
	# @used-by tests/41–60/58.py::T58::t7
	# @used-by tests/41–60/60.py::T60::t1
	# @used-by tests/41–60/60.py::T60::t2
	# @used-by tests/41–60/60.py::T60::t4
	def __init__(self, primary: str | Path, *, workspace: str | Path | None=None, max_file_bytes: int | None=None, max_always_on_bytes: int=RulesAuditChecker.MAX_ALWAYS_ON_BYTES, max_always_on_tokens: int=RulesAuditChecker.MAX_ALWAYS_ON_TOKENS, overrides: dict[Path, bytes] | None=None) -> None:
		self.__primary = Path(primary).resolve()
		self.__workspace = Path(workspace).resolve() if None is not workspace else None
		self.__policy = RulesBudgetPolicy.from_overrides(max_file_bytes=max_file_bytes, max_always_on_bytes=max_always_on_bytes, max_always_on_tokens=max_always_on_tokens)
		self.__overrides = overrides
	# @used-by :func:`agent_tools.rules_audit.audit_rules()`
	# @used-by :meth:`Df.Harness.Gate.RulesManifest.RulesManifest.__build_doctor_rule_meta()`
	# @used-by :meth:`RulesAuditor.verify_staged()`
	# @used-by tests/41–60/41.py::T41::t5
	# @used-by tests/41–60/41.py::T41::t6
	# @used-by tests/41–60/47.py::T47::t2
	# @used-by tests/41–60/47.py::T47::t3
	# @used-by tests/41–60/58.py::T58::t7
	# @used-by tests/41–60/60.py::T60::t1
	# @used-by tests/41–60/60.py::T60::t2
	# @used-by tests/41–60/60.py::T60::t4
	def audit(self) -> dict:
		# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
		entries = RulesAuditor.__load_rule_entries(self.__primary, workspace=self.__workspace, overrides=self.__overrides)
		ws_files = RulesAuditor.__inspect_workspace_auto_files(self.__primary, self.__workspace)
		# 2026-12-27 "Implement trigger-aware RulesBudgetPolicy for always_on and model_decision rules": https://github.com/dmitry-ai/harness/issues/1002
		issues = RulesAuditChecker(entries, ws_files, self.__primary, max_file_bytes=self.__policy.file_bytes_override, max_always_on_bytes=self.__policy.max_always_on_bytes, max_always_on_tokens=self.__policy.max_always_on_tokens).check()
		always = [e for e in entries if 'always_on' == e['trigger']]
		always_bytes = sum((e['bytes'] for e in always))
		always_tokens = sum((e['estimated_tokens'] for e in always))
		ws_bytes = sum((w['bytes'] for w in ws_files))
		ws_tokens = sum((w['estimated_tokens'] for w in ws_files))
		return {'valid': not issues, 'primary': self.__primary.as_posix(), 'workspace': self.__workspace.as_posix() if None is not self.__workspace else None, 'rule_count': len(entries), 'app_rule_count': sum((1 for e in entries if 'app' == e.get('source_kind'))), 'workspace_rule_count': sum((1 for e in entries if 'workspace' == e.get('source_kind'))), 'always_on_count': len(always), 'model_decision_count': sum((1 for e in entries if 'model_decision' == e['trigger'])), 'always_on_bytes': always_bytes, 'always_on_estimated_tokens': always_tokens, 'workspace_auto_bytes': ws_bytes, 'total_always_on_bytes': always_bytes + ws_bytes, 'total_always_on_tokens': always_tokens + ws_tokens, 'limits': self.__policy.to_dict(), 'issue_count': len(issues), 'issues': issues}
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :meth:`RulesAuditor.__load_rule_entries()`
	@staticmethod
	def __build_rule_entry(path: Path, label: str, source_kind: str, ov: dict[Path, bytes]) -> dict:
		resolved = path.resolve()
		if resolved in ov:
			raw = ov[resolved]
			txt = raw.decode('utf-8-sig', errors='replace')
			meta = RulesManifest.parse_frontmatter(txt)
			r = {'path': resolved, 'name': path.name, 'label': label, 'source_kind': source_kind, 'bytes': len(raw), 'lines': len(txt.splitlines()), 'words': len(txt.split()), 'estimated_tokens': RulesManifest.estimate_tokens(txt), 'trigger': str(meta.get('trigger') or '').strip(), 'description': str(meta.get('description') or '').strip(), 'text': txt}
		else:
			item = RulesManifest.inspect_rule(path)
			item['label'] = label
			item['source_kind'] = source_kind
			item['text'] = path.read_text(encoding='utf-8-sig', errors='replace')
			r = item
		return r
	# 2026-12-27 "Implement trigger-aware RulesBudgetPolicy for always_on and model_decision rules": https://github.com/dmitry-ai/harness/issues/1002
	# @used-by :meth:`RulesAuditor.__check_shared_rule_content()`
	@staticmethod
	def __check_always_on_totals(target: Path, new_text: str, pol: RulesBudgetPolicy, overrides: Mapping[Path, str] | None=None) -> str | None:
		# 2026-12-27
		# "Consolidate cross-platform rule-edit projection in AppWriteContentProjector":
		# https://github.com/dmitry-ai/harness/issues/1071
		agg_bytes, agg_tokens = RulesAuditor.__prospective_always_on_totals(target, new_text, overrides=overrides)
		if pol.max_always_on_bytes < agg_bytes:
			r: str | None = f'RULES-BUDGET-GATE (AGGREGATE_ALWAYS_ON_BYTES): Aggregate always_on rules ({agg_bytes:,} bytes) would exceed the {pol.max_always_on_bytes:,}-byte budget.'
		elif pol.max_always_on_tokens < agg_tokens:
			r = f'RULES-BUDGET-GATE (AGGREGATE_ALWAYS_ON_TOKENS): Aggregate always_on rules ({agg_tokens:,} estimated tokens) would exceed the {pol.max_always_on_tokens:,}-token budget.'
		else:
			r = None
		return r
	# @used-by :meth:`RulesAuditor.check_projected_shared_rule()`
	@staticmethod
	def __check_shared_rule_content(target: Path, new_text: str, *, overrides: Mapping[Path, str] | None=None) -> str | None:
		# 2026-12-27 "Implement trigger-aware RulesBudgetPolicy for always_on and model_decision rules": https://github.com/dmitry-ai/harness/issues/1002
		pol = RulesBudgetPolicy()
		trig = str(RulesManifest.parse_frontmatter(new_text).get('trigger') or '').strip()
		limit, byte_len = (pol.limit_for_trigger(trig), len(new_text.encode('utf-8')))
		if limit < byte_len:
			r: str | None = f"RULES-BUDGET-GATE (PER_FILE_BUDGET): Shared rule {target.name} ({byte_len:,} bytes) exceeds the {limit:,}-byte per-file limit for trigger {trig or 'always_on'}."
		elif RulesAuditChecker.HTML_COMMENT_RE.search(RulesAuditChecker.FENCE_RE.sub('', new_text)):
			r = f'RULES-BUDGET-GATE (NON_STRIPPED_HTML_COMMENT): Shared rule {target.name} contains HTML comment(s) outside code fences; strip HTML comments from rules/*.md.'
		# 2026-12-17 "Codify PowerShell 5.1 prohibition in shared rules and enforce addon parity": https://github.com/dmitry-ai/harness/issues/778
		elif (unsafe := RulesAuditChecker.find_unsafe_templates(new_text)):
			r = f'RULES-BUDGET-GATE (UNSAFE_RULE_TEMPLATE): Shared rule {target.name}: {unsafe[0]}'
		else:
			# 2026-12-27
			# "Consolidate cross-platform rule-edit projection in AppWriteContentProjector":
			# https://github.com/dmitry-ai/harness/issues/1071
			r = RulesAuditor.__check_always_on_totals(target, new_text, pol, overrides=overrides) if 'always_on' == trig else None
		return r
	# @used-by :meth:`RulesAuditor.audit()`
	@staticmethod
	def __inspect_workspace_auto_files(primary: Path, workspace: Path | None) -> list[dict]:
		# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
		roots = RulesAuditor.__unique_roots(primary, workspace)
		r: list[dict] = []
		for root in roots:
			for name in RulesAuditChecker.WORKSPACE_AUTO_FILES:
				fp = root / name
				if fp.is_file():
					raw = fp.read_bytes()
					txt = raw.decode('utf-8-sig', errors='replace')
					if not RulesAuditChecker.is_generated_codex_adapter(name, txt):
						r.append({'path': fp, 'label': name if root == roots[0] else fp.as_posix(), 'bytes': len(raw), 'estimated_tokens': RulesManifest.estimate_tokens(txt), 'text': txt})
		return r
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :meth:`RulesAuditor.__read_staged_overrides()`
	# @used-by :meth:`RulesAuditor.__touches_audit_surface()`
	# @used-by :meth:`RulesAuditor.verify_staged_semantic_ratchet()`
	@staticmethod
	def __is_staged_rule_path(norm: str) -> bool:
		return norm.endswith('.md') and (norm.startswith('rules/') or (norm.startswith('apps/') and '/rules/' in norm))
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :meth:`RulesAuditor.__load_rule_entries()`
	@staticmethod
	def __iter_workspace_rule_specs(primary: Path, workspace: Path) -> list[tuple[Path, str, str]]:
		from Df.Harness.App.AppRegistry import AppRegistry
		prim_p, ws_p = (Path(primary).resolve(), Path(workspace).resolve())
		out: list[tuple[Path, str, str]] = []
		for fp in AppRegistry.rule_files_for_root(ws_p, primary=prim_p):
			rel = fp.resolve().relative_to(prim_p).as_posix() if fp.resolve().is_relative_to(prim_p) else fp.name
			out.append((fp, rel, 'app'))
		ws_rules = ws_p / '.agents/rules'
		if ws_rules.is_dir():
			for fp in sorted(ws_rules.glob('*.md')):
				out.append((fp, f'.agents/rules/{fp.name}', 'workspace'))
		return out
	# @used-by :meth:`RulesAuditor.audit()`
	@staticmethod
	def __load_rule_entries(primary: Path, workspace: Path | None=None, overrides: dict[Path, bytes] | None=None) -> list[dict]:
		prim_p = Path(primary).resolve()
		ov = {Path(k).resolve(): v for k, v in (overrides or {}).items()}
		# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
		specs = [(p, f'rules/{p.name}', 'primary') for p in sorted((prim_p / 'rules').glob('*.md'))]
		if None is not workspace:
			specs.extend(RulesAuditor.__iter_workspace_rule_specs(prim_p, workspace))
		specs.extend(RulesAuditor.__override_app_rule_specs(prim_p, ov))
		r, seen = ([], set())
		for path, label, kind in specs:
			key = path.resolve()
			if key not in seen:
				seen.add(key)
				r.append(RulesAuditor.__build_rule_entry(path, label, kind, ov))
		return r
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :meth:`RulesAuditor.__load_rule_entries()`
	@staticmethod
	def __override_app_rule_specs(prim_p: Path, ov: dict[Path, bytes]) -> list[tuple[Path, str, str]]:
		out: list[tuple[Path, str, str]] = []
		for fp in sorted(ov):
			if fp.is_relative_to(prim_p):
				rel = fp.relative_to(prim_p).as_posix()
				if rel.startswith('apps/') and '/rules/' in rel and rel.endswith('.md'):
					out.append((fp, rel, 'app'))
		return out
	# 2026-12-27 "Implement trigger-aware RulesBudgetPolicy for always_on and model_decision rules": https://github.com/dmitry-ai/harness/issues/1002
	# @used-by :meth:`RulesAuditor.check_projected_shared_rule()`
	# @used-by :meth:`RulesAuditor.check_shared_rule_semantic_ratchet()`
	@staticmethod
	def __is_managed_rule_target(target: Path) -> bool:
		parent = target.parent.parent
		is_shared = (parent / 'paths.json').is_file() or (parent / 'runtime.json').is_file()
		is_app = (parent / 'app.json').is_file() and 'apps' == parent.parent.name.lower()
		return is_shared or is_app
	# @used-by :meth:`RulesAuditor.__check_always_on_totals()`
	@staticmethod
	def __prospective_always_on_totals(target: Path, new_text: str, *, overrides: Mapping[Path, str] | None=None) -> tuple[int, int]:
		# 2026-12-27 "Implement trigger-aware RulesBudgetPolicy for always_on and model_decision rules": https://github.com/dmitry-ai/harness/issues/1002
		# 2026-12-27
		# "Consolidate cross-platform rule-edit projection in AppWriteContentProjector":
		# https://github.com/dmitry-ai/harness/issues/1071
		ov = {Path(k).resolve(): v for k, v in (overrides or {}).items()}
		ov[target.resolve()] = new_text
		total_bytes, total_tokens = (0, 0)
		for fp in RulesAuditor.__sibling_rule_candidates(target, ov):
			if fp in ov:
				txt = ov[fp]
				trig, n_b, n_t = (RulesManifest.parse_frontmatter(txt).get('trigger'), len(txt.encode('utf-8')), RulesManifest.estimate_tokens(txt))
			else:
				info = RulesManifest.inspect_rule(fp)
				trig, n_b, n_t = (info['trigger'], info['bytes'], info['estimated_tokens'])
			if 'always_on' == trig:
				total_bytes += n_b
				total_tokens += n_t
		return (total_bytes, total_tokens)
	# 2026-12-27 "Implement trigger-aware RulesBudgetPolicy for always_on and model_decision rules": https://github.com/dmitry-ai/harness/issues/1002
	# @used-by :meth:`RulesAuditor.__prospective_always_on_totals()`
	@staticmethod
	def __sibling_rule_candidates(target: Path, ov: Mapping[Path, str]) -> list[Path]:
		# 2026-12-27
		# "Consolidate cross-platform rule-edit projection in AppWriteContentProjector":
		# https://github.com/dmitry-ai/harness/issues/1071
		dirs = [target.parent.resolve()]
		if (target.parent.parent / 'app.json').is_file() and 'apps' == target.parent.parent.parent.name.lower():
			shared_dir = target.parent.parent.parent.parent / 'rules'
			if shared_dir.is_dir():
				dirs.append(shared_dir.resolve())
		dir_set = set(dirs)
		disk = {sib.resolve() for rdir in dirs if rdir.is_dir() for sib in rdir.glob('*.md')}
		extra = {p for p in ov if p.parent in dir_set and p.name.endswith('.md')}
		return sorted(disk | extra)
	# @used-by :meth:`RulesAuditor.verify_staged()`
	@staticmethod
	def __read_staged_overrides(repo_root: Path, staged_paths: list[str], use_index: bool) -> dict[Path, bytes]:
		from Df.Harness.Tdd.Enforcement import Enforcement
		r: dict[Path, bytes] = {}
		# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
		for rel in staged_paths:
			norm = rel.replace('\\', '/')
			if RulesAuditor.__is_staged_rule_path(norm):
				fp = (repo_root / norm).resolve()
				raw = (txt.encode('utf-8') if None is not (txt := Enforcement.git_index_text(repo_root, norm)) else None) if use_index else (fp.read_bytes() if fp.is_file() else None)
				if None is not raw:
					r[fp] = raw
		return r
	# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
	# @used-by :meth:`RulesAuditor.check_shared_rule_semantic_ratchet()`
	@staticmethod
	def __resolve_ratchet_baseline(target: Path) -> tuple[Path | None, str | None]:
		from Df.Core.lib.git import df_git_root
		res_t = target.resolve()
		parent = res_t.parent.parent
		is_app = (parent / 'app.json').is_file() and 'apps' == parent.parent.name.lower()
		repo = df_git_root(res_t.parent) or (parent.parent.parent if is_app else parent)
		if None is not repo and (repo / '.git').exists() and res_t.is_relative_to(repo):
			from Df.Harness.Tdd.Enforcement import Enforcement
			base = Enforcement.git_head_text(repo, res_t.relative_to(repo).as_posix())
		else:
			base = res_t.read_text(encoding='utf-8-sig', errors='replace') if res_t.is_file() else None
		return (repo, base)
	# @used-by :meth:`RulesAuditor.verify_staged()`
	@staticmethod
	def __touches_audit_surface(staged_paths: list[str]) -> bool:
		r = False
		for rel in staged_paths:
			norm = rel.replace('\\', '/')
			# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
			if norm.startswith(('rules/', 'skills/', 'platforms/')) or RulesAuditor.__is_staged_rule_path(norm) or norm in RulesAuditChecker.WORKSPACE_AUTO_FILES:
				r = True
				break
		return r
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :meth:`RulesAuditor.__inspect_workspace_auto_files()`
	@staticmethod
	def __unique_roots(primary: Path, workspace: Path | None) -> list[Path]:
		out: list[Path] = []
		for cand in (workspace, primary):
			if None is not cand:
				resolved = Path(cand).resolve()
				if resolved not in out:
					out.append(resolved)
		return out
	# @used-by :func:`agent_tools.rules_audit.build_semantic_audit_brief()`
	@staticmethod
	def build_semantic_brief(primary: str | Path, *, workspace: str | Path | None=None) -> str:
		prim = Path(primary).resolve()
		ws_label = Path(workspace).resolve().as_posix() if None is not workspace else prim.as_posix()
		rules = [f'- `{p.as_posix()}`' for p in sorted((prim / 'rules').glob('*.md'))]
		skills = [f'- `{p.as_posix()}`' for p in sorted((prim / 'skills').glob('*/SKILL.md'))]
		lines = ['# Neutral Read-Only A.A Semantic Rules Audit Brief', '', 'Role: independent read-only A.A auditor (REVIEW-1 / REVIEW-4; do not modify files or invoke hidden model sessions).  ', f'Primary Harness root: `{prim.as_posix()}`.  ', f'Workspace root: `{ws_label}`.  ', *RulesAuditor.__SEMANTIC_AUDIT_CHECKLIST, 'Shared rules to read in full:  ', *rules, 'Skills to cross-check for leakage or duplication:  ', *skills]
		return '\n'.join(lines) + '\n'
	# 2026-12-27
	# "Consolidate cross-platform rule-edit projection in AppWriteContentProjector":
	# https://github.com/dmitry-ai/harness/issues/1071
	# @used-by :meth:`Df.Harness.Gate.RulesBudgetGate.RulesBudgetGate.check()`
	# @used-by :meth:`RulesAuditor.check_shared_rule_edit()`
	@staticmethod
	def check_projected_shared_rule(target: Path, new_text: str, *, overrides: Mapping[Path, str] | None=None) -> str | None:
		r: str | None = None
		norm = f"/{target.as_posix().lstrip('/')}"
		if ('/.agents/rules/' not in norm.lower()) and RulesAuditor.__SHARED_RULE_PATH_RE.search(norm):
			if RulesAuditor.__is_managed_rule_target(target) or bool(RulesManifest.parse_frontmatter(new_text).get('trigger')):
				r = RulesAuditor.__check_shared_rule_content(target, new_text, overrides=overrides)
		return r
	# @used-by :func:`agent_tools.rules_audit.check_shared_rule_edit()`
	@staticmethod
	def check_shared_rule_edit(name: str, args: dict, *, payload: dict | None=None) -> str | None:
		# 2026-12-27
		# "Consolidate cross-platform rule-edit projection in AppWriteContentProjector":
		# https://github.com/dmitry-ai/harness/issues/1071
		from Df.Harness.App.AppWriteContentProjector import AppWriteContentProjector
		edits = AppWriteContentProjector.project_tool_edits(name, args or {}, payload, strict=True)
		overrides = {t.resolve(): txt for t, txt, ok in edits if ok and None is not txt}
		r: str | None = None
		for target, new_text, matched in edits:
			if matched and None is not new_text:
				err = RulesAuditor.check_projected_shared_rule(target, new_text, overrides=overrides)
				if None is not err:
					r = err
					break
		return r
	# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
	# @used-by :meth:`Df.Harness.Gate.RuleSemanticRatchet.RuleSemanticRatchet.check_pre_tool()`
	@staticmethod
	def check_shared_rule_semantic_ratchet(name: str, args: dict, *, payload: dict | None=None) -> str | None:
		# 2026-12-27
		# "Consolidate cross-platform rule-edit projection in AppWriteContentProjector":
		# https://github.com/dmitry-ai/harness/issues/1071
		from Df.Harness.App.AppWriteContentProjector import AppWriteContentProjector
		r: str | None = None
		for target, new_text, matched in AppWriteContentProjector.project_tool_edits(name, args or {}, payload, strict=True):
			norm = f"/{target.as_posix().lstrip('/')}"
			if matched and None is not new_text and ('/.agents/rules/' not in norm.lower()) and RulesAuditor.__SHARED_RULE_PATH_RE.search(norm):
				if RulesAuditor.__is_managed_rule_target(target) or bool(RulesManifest.parse_frontmatter(new_text).get('trigger')):
					repo, base = RulesAuditor.__resolve_ratchet_baseline(target)
					if None is not base:
						from Df.Harness.Gate.RuleSemanticRatchet import RuleSemanticRatchet
						res = RuleSemanticRatchet(target, base, new_text, repo_root=repo).evaluate(use_index=False)
						if not res['valid']:
							r = res['message']
							break
		return r
	# @used-by :func:`agent_tools.rules_audit.format_rules_audit_text()`
	@staticmethod
	def format_text(report: dict) -> str:
		if report.get('semantic_brief'):
			r = str(report['semantic_brief'])
		else:
			status = 'PASS' if report.get('valid') else 'FAIL'
			lines = [f"rules-audit {status}: rules={report['rule_count']} always_on={report['always_on_count']} model_decision={report['model_decision_count']} total_always_on_bytes={report['total_always_on_bytes']} total_always_on_tokens={report['total_always_on_tokens']} issues={report['issue_count']}"]
			for item in report.get('issues') or ():
				lines.append(f"- [{item['code']}] {item['file']}: {item['detail']}")
			r = '\n'.join(lines) + '\n'
		return r
	# @used-by :func:`agent_tools.rules_audit.verify_staged_rules_audit()`
	# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.verify()`
	# @used-by tests/41–60/41.py::T41::t9
	@staticmethod
	def verify_staged(repo_root: Path, staged_paths: list[str], *, use_index: bool=True) -> list[str]:
		r: list[str] = []
		repo = Path(repo_root).resolve()
		if (repo / 'rules').is_dir() and RulesAuditor.__touches_audit_surface(staged_paths):
			overrides = RulesAuditor.__read_staged_overrides(repo, staged_paths, use_index)
			rep = RulesAuditor(repo, workspace=repo, overrides=overrides).audit()
			r = [f"RULES-AUDIT ({item['code']}): {item['file']} — {item['detail']}" for item in rep['issues']]
		return r
	# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
	# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.verify()`
	# @used-by tests/41–60/50.py::T50::t11
	# @used-by tests/41–60/50.py::T50::t8
	# @used-by tests/41–60/60.py::T60::t3
	@staticmethod
	def verify_staged_semantic_ratchet(repo_root: Path, staged_paths: list[str], *, use_index: bool=True) -> list[str]:
		r: list[str] = []
		repo = Path(repo_root).resolve()
		rels = sorted({norm for raw in staged_paths if RulesAuditor.__is_staged_rule_path(norm := raw.replace('\\', '/'))})
		if rels and (repo / 'rules').is_dir():
			from Df.Harness.Gate.RuleSemanticRatchet import RuleSemanticRatchet
			from Df.Harness.Tdd.Enforcement import Enforcement
			if (repo / '.git').exists():
				Enforcement.prewarm_staged(repo, rels, use_index=use_index)
			candidates: dict[Path, str] = {}
			for rel in rels:
				fp = (repo / rel).resolve()
				txt = Enforcement.git_index_text(repo, rel) if use_index else (fp.read_text(encoding='utf-8-sig', errors='replace') if fp.is_file() else None)
				candidates[fp] = txt if None is not txt else ''
			r = RuleSemanticRatchet.evaluate_staged(repo, candidates, use_index=use_index)
		return r
