# 2026-11-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
import ast
import re
# 2026-12-02 "Tighten TriggerClassifier significance for non-architectural read-only responses": https://github.com/dmitry-ai/harness/issues/522
from Df.Harness.Arch.MarkdownArchProposalSpecification import MarkdownArchProposalSpecification
from Df.Harness.Arch.StructureVisitor import StructureVisitor
# 2026-12-02 "Scope TriggerClassifier and TurnAuditor to workspace repos and guard RepoLinkResolver OSError": https://github.com/dmitry-ai/harness/issues/443
from Df.Harness.Issue.RepoLocator import V2_CODE_RELS
# 2026-12-30
# "Strip comments before generic class regex in TriggerClassifier.extract_symbols":
# https://github.com/dmitry-ai/harness/issues/1339
from Df.Harness.Tdd.CommentDiff import CommentDiff
# 2026-12-10 "Fix pure-triage boundary regressions F-5 and F-6 blocking #657 at HARD_MAX_ROUNDS": https://github.com/dmitry-ai/harness/issues/659
from Df.Harness.lib.grounding_md import dfh_mask_fenced_lines
from Df.Harness.lib.markdown import FILE_URI_RE, dfh_decode_file_uri, dfh_extract_markdown_section_list
from agent_tools.tdd.classifier import classify_code_path
# 2026-12-10 "Fix pure-triage boundary regressions F-5 and F-6 blocking #657 at HARD_MAX_ROUNDS": https://github.com/dmitry-ai/harness/issues/659
_M_TOKEN = r'(?:\*\*|__)?(?:(?:\u0441\u043f\u043e\u0441\u043e\u0431|\u043c\u0435\u0442\u043e\u0434|method)\s+)?M-(?:[A-Za-z0-9]+-)*\d+[A-Za-z]?(?![A-Za-z0-9-])'
_WS_CODE_PFX = '|'.join((re.escape(f'{p}/') for p in ('code', *V2_CODE_RELS)))
# 2026-11-27 "Reorganize Harness scripts into single-class Mage2Pro modules": https://github.com/dmitry-ai/harness/issues/338
class TriggerClassifier:
	# 2026-12-10 "Fix pure-triage boundary regressions F-5 and F-6 blocking #657 at HARD_MAX_ROUNDS": https://github.com/dmitry-ai/harness/issues/659
	M_LINE_RE = re.compile(rf'(?im)^(?:#{{1,6}}\s+{_M_TOKEN}|(?:\s*(?:[-*+]|\d+[.)])\s+)?{_M_TOKEN}(?:\*\*|__)?(?:\s*[:.\u2014\u2013]|\s+-\s+))')
	M_TITLE_RE = re.compile(rf'(?i)^{_M_TOKEN}')
	REGISTRY_PATH_HINTS = (
		'gates/__init__.py',
		'gates/answer_checks.py',
		'gates/stop_checks.py',
		'staged_gates.py',
		'cli_registry.py',
		'cli_domains.py',
		'platforms/antigravity/hooks.json',
	)
	__ARCH_HEADING_RE = re.compile(r'(?im)^#{1,4}\s+[^\n]*(?:\barchitecture\b|\btarget\s+architecture\b|\bsystem\s+design\b|\b\u0430\u0440\u0445\u0438\u0442\u0435\u043a\u0442\u0443\u0440|\b\u0446\u0435\u043b\u0435\u0432\u0430\u044f\s+\u0441\u0445\u0435\u043c\u0430)')
	# 2026-12-30
	# "Strip comments before generic class regex in TriggerClassifier.extract_symbols":
	# https://github.com/dmitry-ai/harness/issues/1339
	__CLASS_KW = frozenset({'class', 'interface', 'protocol', 'trait', 'struct'})
	__DESIGN_VERB_RE = re.compile(r'(?i)\b(?:create|implement|introduce|refactor|redesign|decompose|build|architect|\u0441\u043e\u0437\u0434\u0430\u0442\u044c|\u0440\u0435\u0430\u043b\u0438\u0437\u043e\u0432\u0430\u0442\u044c|\u0432\u043d\u0435\u0434\u0440\u0438\u0442\u044c|\u043f\u0435\u0440\u0435\u043f\u0440\u043e\u0435\u043a\u0442\u0438\u0440\u043e\u0432\u0430\u0442\u044c)\b')
	__FUNC_KW = frozenset({'def', 'fn', 'func', 'function'})
	__GENERIC_CLASS_RE = re.compile(r'\b(?:class|interface|protocol|trait|struct)\s+([A-Za-z_][A-Za-z0-9_]*)')
	__GENERIC_FUNC_RE = re.compile(r'\b(?:function|def|func)\s+([A-Za-z_][A-Za-z0-9_]*)')
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	__GENERIC_SECTION_HEADINGS = frozenset({'background', 'context', 'description', 'details', 'goal', 'notes', 'overview', 'problem', 'problem statement', 'scope', 'summary'})
	# 2026-12-30
	# "Strip comments before generic class regex in TriggerClassifier.extract_symbols":
	# https://github.com/dmitry-ai/harness/issues/1339
	__IDENT_RE = re.compile(r'^[A-Za-z_][A-Za-z0-9_]*$')
	# 2026-12-02 "Tighten TriggerClassifier significance for non-architectural read-only responses": https://github.com/dmitry-ai/harness/issues/522
	# 2026-12-07 "Implement HeadingNumberingSpecification with CommonMark parser fixes and consumer parity": https://github.com/dmitry-ai/harness/issues/585
	__ATX_LINE_RE = re.compile(r'^ {0,3}(#{1,6})[ \t]+(.+?)[ \t]*$')
	__MIN_NEW_MODULE_SLOC = 10
	__MIN_SLOC_DELTA = 30
	__STRUCT_TOKEN_PATS = (
		# 2026-12-02 "Scope TriggerClassifier and TurnAuditor to workspace repos and guard RepoLinkResolver OSError": https://github.com/dmitry-ai/harness/issues/443
		('code_file', re.compile(rf'(?:https://github\.com/[^/\s]+/[^/\s]+/blob/[^/\s]+/(?:[^/\s]+/)*|(?<![A-Za-z0-9_./\\:\u2c0f\u227b\u2655\u26ef\ua616-])(?:\./|\ua616/data/worktrees/[^/\s]+/|{_WS_CODE_PFX})?)(?:scripts/|src/|app/|lib/)[A-Za-z0-9_./-]+\.(?:py|js|ts|java|php|go|rs)\b')),
		('class_decl', re.compile(r'\b(?:class|Protocol|ABC|interface)\s+`?[A-Z][A-Za-z0-9_]*`?')),
		('hook_registry', re.compile(r'\b(?:PreToolUse|ANSWER_GATES|STOP_GATES|cli_registry|staged_gates|gates/__init__|hooks\.json)\b')),
		('subagent_role', re.compile(r'\b(?:subagent|arch-auditor|invoke_subagent|spawn_agent|\u0441\u0443\u0431\u0430\u0433\u0435\u043d\u0442)\b', re.I)),
		('subsystem_noun', re.compile(r'\b(?:subsystem|plugin\s+registry|pipeline|middleware|dispatcher|router|layer(?:ed)?|\u043f\u043e\u0434\u0441\u0438\u0441\u0442\u0435\u043c|\u0440\u0435\u0435\u0441\u0442\u0440|\u043c\u043e\u0434\u0443\u043b|\u0433\u0435\u0439\u0442|\u0445\u0443\u043a)\b', re.I)),
	)
	__WORKTREE_PFX_RE = re.compile(r'^\ua616/data/worktrees/[^/]+/')
	# 2026-12-07 "Implement triage split and zero-subprocess regression genealogy": https://github.com/dmitry-ai/harness/issues/579
	# @used-by :func:`agent_tools.arch.triggers.classify_code_change_trigger()`
	# @used-by :meth:`Df.Harness.Arch.Enforcement.Enforcement.__build_staged_entry()`
	# @used-by :meth:`Df.Harness.Arch.Enforcement.Enforcement.evaluate_pre_tool_use()`
	# @used-by :meth:`Df.Harness.Arch.IssueSpecHydrator.IssueSpecHydrator.__module_trigger()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__collect_modules()`
	# @used-by tests/121–140/131.py::T131::t7
	# @used-by tests/201–220/214.py::T214::t5
	def classify_code_change(self, rel_path: str, old_text: str | None, new_text: str | None, *, changed_prod_files: list[str] | tuple[str, ...]=(), repo_root: Path | None=None, workspace_root: Path | None=None) -> dict:
		norm = Path(rel_path).as_posix()
		is_reg = TriggerClassifier.__is_registry_path(norm, old_text, new_text)
		cls = classify_code_path(Path(norm), content=new_text)
		# 2026-12-29
		# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
		# https://github.com/dmitry-ai/harness/issues/1247
		# 2026-12-31
		# "Add LiteralUnicodeRefactorSpecification for verified literal-Unicode diff routing":
		# https://github.com/dmitry-ai/harness/issues/1503
		from Df.Harness.Tdd.LiteralUnicodeRefactorSpecification import LiteralUnicodeRefactorSpecification
		if ('production' != cls and (not is_reg)) or LiteralUnicodeRefactorSpecification.is_pure_refactor(norm, old_text, new_text):
			r = {'triggered': False, 'reasons': [], 'added_classes': [], 'added_cross_imports': [], 'added_sloc': 0, 'symbols': [], 'regression_escalated': False}
		else:
			old_sym = TriggerClassifier.extract_symbols(old_text or '', rel_path=norm)
			new_sym = TriggerClassifier.extract_symbols(new_text or '', rel_path=norm)
			reasons, added_classes, added_cross, added_sloc = TriggerClassifier.__collect_code_trigger_reasons(norm, old_text, new_text, old_sym, new_sym, changed_prod_files)
			from Df.Harness.Arch.RegressionGenealogySpecification import RegressionGenealogySpecification
			gen = RegressionGenealogySpecification.evaluate_code_change(norm, old_text, new_text, repo_root=repo_root, workspace_root=workspace_root)
			reasons.extend(gen['reasons'])
			r = {'triggered': bool(reasons), 'reasons': reasons, 'added_classes': added_classes, 'added_cross_imports': added_cross, 'added_sloc': added_sloc, 'symbols': sorted(new_sym['classes'] | new_sym['functions']), 'regression_escalated': bool(gen['escalated'])}
		return r
	# @used-by :meth:`TriggerClassifier.__collect_code_trigger_reasons()`
	@staticmethod
	def __append_scale_reasons(reasons: list[str], added_sloc: int, changed_prod_files: list[str] | tuple[str, ...]) -> None:
		prod_set = {Path(p).as_posix() for p in changed_prod_files if p and 'production' == classify_code_path(Path(p))}
		if 2 <= len(prod_set):
			reasons.append(f'multi_file_production_change:{len(prod_set)}')
		if TriggerClassifier.__MIN_SLOC_DELTA <= added_sloc:
			reasons.append(f'large_sloc_delta:{added_sloc}')
	# 2026-12-07 "Scope regression genealogy triggers and test paths in response proxy": https://github.com/dmitry-ai/harness/issues/582
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`TriggerClassifier.classify_markdown()`
	@staticmethod
	def __classify_markdown_sections(prose: str, arch_sections: list[str], m_sections: list[str], arch_hits: list[str], all_hits: list[str], *, has_flag: bool, is_issue: bool, is_parent_issue: bool, repo: str | None=None, workspace_root: Path | None) -> tuple[list[str], bool, bool]:
		if (not is_issue) and (not has_flag):
			arch_esc, m_flags, reg_reasons = TriggerClassifier.__eval_non_issue_genealogy(arch_sections, m_sections, workspace_root, repo=repo)
			m_trig, m_sig = MarkdownArchProposalSpecification.evaluate_sections(m_sections, TriggerClassifier.__scan_signals, is_issue=False, regression_escalated_sections=m_flags)
			base_reasons = TriggerClassifier.__collect_markdown_reasons(prose, has_flag, arch_hits, m_trig, all_hits, is_parent_issue)
			eff_esc = bool(arch_esc or any(m_flags))
			reasons = [*base_reasons, *(reg_reasons if eff_esc else ())]
			significant = (2 <= len(arch_hits)) or arch_esc or m_sig
		else:
			reg_esc, reg_reasons = TriggerClassifier.__eval_markdown_genealogy(prose, workspace_root, repo=repo)
			bare_tokens = bool(reg_reasons) and all((r.startswith('sibling_defect_cluster:domain_tokens:') for r in reg_reasons))
			allow_reg = reg_esc and ((not bare_tokens) or TriggerClassifier.__is_defect_markdown(prose))
			m_trig, m_sig = MarkdownArchProposalSpecification.evaluate_sections(m_sections, TriggerClassifier.__scan_signals, is_issue=is_issue, regression_escalated=allow_reg)
			base_reasons = TriggerClassifier.__collect_markdown_reasons(prose, has_flag, arch_hits, m_trig, all_hits, is_parent_issue)
			eff_esc = bool(reg_esc and (base_reasons or (is_issue and allow_reg)))
			reasons = [*base_reasons, *(reg_reasons if eff_esc else ())]
			significant = has_flag or eff_esc or (2 <= len(arch_hits)) or m_sig or (is_issue and bool(reasons))
		return (reasons, significant, eff_esc)
	# @used-by :meth:`TriggerClassifier.classify_code_change()`
	@staticmethod
	def __collect_code_trigger_reasons(rel_posix: str, old_text: str | None, new_text: str | None, old_sym: dict, new_sym: dict, changed_prod_files: list[str] | tuple[str, ...]) -> tuple[list[str], list[str], list[str], int]:
		reasons: list[str] = []
		added_classes = sorted(new_sym['classes'] - old_sym['classes'])
		added_cross = sorted(new_sym['cross_imports'] - old_sym['cross_imports'])
		added_sloc = max(0, int(new_sym['sloc']) - int(old_sym['sloc']))
		if TriggerClassifier.__is_registry_path(rel_posix, old_text, new_text):
			reasons.append(f'registry_or_hook_modified:{rel_posix}')
		if TriggerClassifier.__is_new_structural_module(old_text, new_sym):
			reasons.append(f'new_production_module:{rel_posix}')
		if added_classes:
			reasons.append(f"new_classes:{','.join(added_classes[:5])}")
		if added_cross:
			reasons.append(f"new_cross_module_imports:{','.join(added_cross[:5])}")
		TriggerClassifier.__append_scale_reasons(reasons, added_sloc, changed_prod_files)
		return (reasons, added_classes, added_cross, added_sloc)
	# 2026-12-02 "Scope TriggerClassifier and TurnAuditor to workspace repos and guard RepoLinkResolver OSError": https://github.com/dmitry-ai/harness/issues/443
	# 2026-12-02 "Tighten TriggerClassifier significance for non-architectural read-only responses": https://github.com/dmitry-ai/harness/issues/522
	# @used-by :meth:`TriggerClassifier.__classify_markdown_sections()`
	@staticmethod
	def __collect_markdown_reasons(prose: str, has_flag: bool, arch_hits: list[str], m_trig: bool, all_hits: list[str], is_parent_issue: bool) -> list[str]:
		reasons: list[str] = []
		if has_flag:
			reasons.append('explicit_architecture_change_flag')
		if 1 <= len(arch_hits):
			reasons.append('architecture_section_with_components')
		if m_trig:
			reasons.append('method_proposal_with_software_components')
		if is_parent_issue and (not reasons) and bool(TriggerClassifier.__DESIGN_VERB_RE.search(prose)) and 3 <= len(all_hits):
			reasons.append('structural_parent_issue_proposal')
		return reasons
	# @used-by :meth:`TriggerClassifier.__extract_python_symbols()`
	# @used-by :meth:`TriggerClassifier.extract_symbols()`
	@staticmethod
	def __count_sloc(source: str) -> int:
		return sum((1 for ln in (source or '').splitlines() if ln.strip() and (not ln.strip().startswith(('#', '//', '/*', '*')))))
	# 2026-12-07 "Scope regression genealogy triggers and test paths in response proxy": https://github.com/dmitry-ai/harness/issues/582
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`TriggerClassifier.__eval_non_issue_genealogy()`
	@staticmethod
	def __eval_arch_sections_genealogy(arch_sections: list[str], workspace_root: Path | None, issue_cache: dict[tuple[tuple[Path, ...], str], list[dict[str, Any]]], *, repo: str | None=None) -> tuple[bool, list[str]]:
		esc, reasons = (False, [])
		for asec in arch_sections:
			if not TriggerClassifier.__scan_signals(asec):
				continue
			a_esc, a_reasons = TriggerClassifier.__eval_markdown_genealogy(asec, workspace_root, issue_cache=issue_cache, repo=repo)
			if a_esc:
				esc = True
				reasons.extend(a_reasons)
		return (esc, reasons)
	# 2026-12-07 "Scope regression genealogy triggers and test paths in response proxy": https://github.com/dmitry-ai/harness/issues/582
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`TriggerClassifier.__eval_non_issue_genealogy()`
	@staticmethod
	def __eval_m_sections_genealogy(m_sections: list[str], workspace_root: Path | None, issue_cache: dict[tuple[tuple[Path, ...], str], list[dict[str, Any]]], *, repo: str | None=None) -> tuple[list[bool], list[str]]:
		spec = MarkdownArchProposalSpecification()
		flags: list[bool] = []
		reasons: list[str] = []
		for sec in m_sections:
			hits = TriggerClassifier.__scan_signals(sec)
			if hits and (spec.is_satisfied_by(sec, hits) or spec.is_affirmative_code_fix(sec)):
				s_esc, s_reasons = TriggerClassifier.__eval_markdown_genealogy(sec, workspace_root, issue_cache=issue_cache, repo=repo)
			else:
				s_esc, s_reasons = (False, [])
			flags.append(s_esc)
			if s_esc:
				reasons.extend(s_reasons)
		return (flags, reasons)
	# 2026-12-07 "Implement triage split and zero-subprocess regression genealogy": https://github.com/dmitry-ai/harness/issues/579
	# 2026-12-07 "Scope regression genealogy triggers and test paths in response proxy": https://github.com/dmitry-ai/harness/issues/582
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`TriggerClassifier.__classify_markdown_sections()`
	# @used-by :meth:`TriggerClassifier.__eval_arch_sections_genealogy()`
	# @used-by :meth:`TriggerClassifier.__eval_m_sections_genealogy()`
	@staticmethod
	def __eval_markdown_genealogy(prose: str, workspace_root: Path | None, *, issue_cache: dict[tuple[tuple[Path, ...], str], list[dict[str, Any]]] | None=None, repo: str | None=None) -> tuple[bool, list[str]]:
		if None is workspace_root:
			r: tuple[bool, list[str]] = (False, [])
		else:
			from Df.Harness.Arch.RegressionGenealogySpecification import RegressionGenealogySpecification
			gen = RegressionGenealogySpecification.evaluate_markdown(prose, workspace_root=workspace_root, issue_cache=issue_cache, repo=repo)
			r = (bool(gen['escalated']), list(gen['reasons']))
		return r
	# 2026-12-07 "Scope regression genealogy triggers and test paths in response proxy": https://github.com/dmitry-ai/harness/issues/582
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`TriggerClassifier.__classify_markdown_sections()`
	@staticmethod
	def __eval_non_issue_genealogy(arch_sections: list[str], m_sections: list[str], workspace_root: Path | None, *, repo: str | None=None) -> tuple[bool, list[bool], list[str]]:
		issue_cache: dict[tuple[tuple[Path, ...], str], list[dict[str, Any]]] = {}
		arch_esc, arch_reasons = TriggerClassifier.__eval_arch_sections_genealogy(arch_sections, workspace_root, issue_cache, repo=repo)
		m_flags, m_reasons = TriggerClassifier.__eval_m_sections_genealogy(m_sections, workspace_root, issue_cache, repo=repo)
		return (arch_esc, m_flags, list(dict.fromkeys((*arch_reasons, *m_reasons))))
	# 2026-12-30
	# "Strip comments before generic class regex in TriggerClassifier.extract_symbols":
	# https://github.com/dmitry-ai/harness/issues/1339
	# @used-by :meth:`TriggerClassifier.extract_symbols()`
	@staticmethod
	def __extract_lexed_symbols(tokens: tuple[str, ...]) -> tuple[set[str], set[str]]:
		classes, funcs, n = (set(), set(), len(tokens))
		for i, tok in enumerate(tokens):
			is_cls = tok in TriggerClassifier.__CLASS_KW
			if (is_cls or tok in TriggerClassifier.__FUNC_KW) and (not TriggerClassifier.__is_member_access(tokens, i)):
				skip = ('\n',) if is_cls else ('\n', '*', '&')
				nxt = next((tokens[j] for j in range(i + 1, n) if tokens[j] not in skip), '')
				if TriggerClassifier.__IDENT_RE.fullmatch(nxt) and nxt not in ('extends', 'implements'):
					(classes if is_cls else funcs).add(nxt)
		return (classes, funcs)
	# @used-by :meth:`TriggerClassifier.extract_symbols()`
	# @uses :meth:`Df.Harness.Arch.StructureVisitor.StructureVisitor.visit_AsyncFunctionDef()`
	# @uses :meth:`Df.Harness.Arch.StructureVisitor.StructureVisitor.visit_ClassDef()`
	# @uses :meth:`Df.Harness.Arch.StructureVisitor.StructureVisitor.visit_FunctionDef()`
	# @uses :meth:`Df.Harness.Arch.StructureVisitor.StructureVisitor.visit_Import()`
	# @uses :meth:`Df.Harness.Arch.StructureVisitor.StructureVisitor.visit_ImportFrom()`
	@staticmethod
	def __extract_python_symbols(source: str) -> dict:
		sloc = TriggerClassifier.__count_sloc(source)
		# 2026-12-27
		# "Allow declared single-class path modules in DesignProxyEvaluator":
		# https://github.com/dmitry-ai/harness/issues/1113
		try:
			tree = ast.parse(source or '')
		except SyntaxError:
			r = {'classes': set(), 'top_classes': set(), 'interfaces': set(), 'functions': set(), 'imports': set(), 'cross_imports': set(), 'sloc': sloc}
		else:
			vis = StructureVisitor()
			vis.visit(tree)
			r = {'classes': vis.classes, 'top_classes': {n.name for n in tree.body if isinstance(n, ast.ClassDef)}, 'interfaces': vis.interfaces, 'functions': vis.functions, 'imports': vis.imports, 'cross_imports': vis.cross_imports, 'sloc': sloc}
		return r
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`TriggerClassifier.__classify_markdown_sections()`
	@staticmethod
	def __is_defect_markdown(prose: str) -> bool:
		from Df.Harness.Arch.RegressionGenealogySpecification import RegressionGenealogySpecification
		lead = ''
		for raw in (prose or '').splitlines():
			cand = re.sub(r'^(?:#{1,6}\s+|[-*+]\s+|\d+[.)]\s+)', '', raw.strip()).strip('*_` ')
			if cand and cand.lower().rstrip(':') not in TriggerClassifier.__GENERIC_SECTION_HEADINGS:
				lead = cand
				break
		return 'defect' == RegressionGenealogySpecification.classify_issue_kind(f'{lead}\n{prose}' if lead else prose)
	# 2026-12-30
	# "Strip comments before generic class regex in TriggerClassifier.extract_symbols":
	# https://github.com/dmitry-ai/harness/issues/1339
	# @used-by :meth:`TriggerClassifier.__extract_lexed_symbols()`
	@staticmethod
	def __is_member_access(tokens: tuple[str, ...], i: int) -> bool:
		j = next((idx for idx in range(i - 1, -1, -1) if '\n' != tokens[idx]), -1)
		if 0 > j:
			r = False
		elif '.' == tokens[j]:
			r = True
		else:
			k = next((idx for idx in range(j - 1, -1, -1) if '\n' != tokens[idx]), -1)
			r = 0 <= k and ((':' == tokens[k] and ':' == tokens[j]) or ('-' == tokens[k] and '>' == tokens[j]))
		return r
	# @used-by :meth:`TriggerClassifier.__collect_code_trigger_reasons()`
	@staticmethod
	def __is_new_structural_module(old_text: str | None, new_sym: dict) -> bool:
		pub_funcs = [f for f in new_sym['functions'] if not f.startswith('_')]
		return None is old_text and (TriggerClassifier.__MIN_NEW_MODULE_SLOC <= new_sym['sloc'] or bool(new_sym['classes']) or 2 <= len(pub_funcs))
	# @used-by :meth:`TriggerClassifier.__collect_code_trigger_reasons()`
	# @used-by :meth:`TriggerClassifier.classify_code_change()`
	@staticmethod
	def __is_registry_path(rel_posix: str, old_text: str | None, new_text: str | None) -> bool:
		norm = rel_posix.replace('\\', '/').lower()
		if any((norm.endswith(hint) for hint in TriggerClassifier.REGISTRY_PATH_HINTS)):
			r = True
		elif norm.endswith('runtime.json'):
			r = '"roles"' in (new_text or '') and (old_text or '') != (new_text or '')
		else:
			r = False
		return r
	# 2026-12-02 "Scope TriggerClassifier and TurnAuditor to workspace repos and guard RepoLinkResolver OSError": https://github.com/dmitry-ai/harness/issues/443
	# @used-by :meth:`TriggerClassifier.__strip_external_uris()`
	@staticmethod
	def __resolve_workspace_uri(raw_uri: str, ws_base: Path) -> str:
		raw_p = dfh_decode_file_uri(raw_uri.strip('<>'))
		try:
			resolved = Path(raw_p).resolve()
			rel = resolved.relative_to(ws_base).as_posix() if resolved.is_relative_to(ws_base) else ''
			r = TriggerClassifier.__WORKTREE_PFX_RE.sub('', rel) if rel else ''
		except (OSError, ValueError):
			r = ''
		return r
	# 2026-12-02 "Scope TriggerClassifier and TurnAuditor to workspace repos and guard RepoLinkResolver OSError": https://github.com/dmitry-ai/harness/issues/443
	# 2026-12-07 "Implement HeadingNumberingSpecification with CommonMark parser fixes and consumer parity": https://github.com/dmitry-ai/harness/issues/585
	# @used-by :meth:`TriggerClassifier.classify_markdown()`
	@classmethod
	def __extract_m_sections(cls, prose: str) -> list[str]:
		from Df.Harness.Grounding.HeadingNumberingSpecification import HeadingNumberingSpecification
		sections: list[list[str]] = []
		active_lvl = 0
		for line in (prose or '').splitlines():
			m_hd = cls.__ATX_LINE_RE.match(line)
			lvl = len(m_hd.group(1)) if None is not m_hd else 0
			is_m = bool(cls.M_TITLE_RE.match(HeadingNumberingSpecification.strip_heading_prefix(m_hd.group(2))[1])) if None is not m_hd else bool(cls.M_LINE_RE.search(line))
			if 1 <= active_lvl <= 6 and 0 == lvl:
				sections[-1].append(line)
			elif is_m:
				active_lvl = lvl or 7
				sections.append([line])
			elif active_lvl:
				if lvl and lvl <= active_lvl:
					active_lvl = 0
				else:
					sections[-1].append(line)
		return ['\n'.join(chunk) for chunk in sections]
	# @used-by :meth:`TriggerClassifier.__classify_markdown_sections()`
	# @used-by :meth:`TriggerClassifier.__eval_arch_sections_genealogy()`
	# @used-by :meth:`TriggerClassifier.__eval_m_sections_genealogy()`
	# @used-by :meth:`TriggerClassifier.classify_markdown()`
	@staticmethod
	def __scan_signals(text: str) -> list[str]:
		return [label for label, pat in TriggerClassifier.__STRUCT_TOKEN_PATS if pat.search(text)] if text else []
	# 2026-12-02 "Scope TriggerClassifier and TurnAuditor to workspace repos and guard RepoLinkResolver OSError": https://github.com/dmitry-ai/harness/issues/443
	# @used-by :meth:`TriggerClassifier.normalize_markdown_prose()`
	@staticmethod
	def __strip_external_uris(prose: str, workspace_root: Path | None) -> str:
		if None is workspace_root:
			r = prose
		else:
			ws = Path(workspace_root).resolve()
			base = ws.parent if '_' == ws.name else ws
			r = FILE_URI_RE.sub(lambda m: TriggerClassifier.__resolve_workspace_uri(m.group(0), base), prose)
		return r
	# 2026-12-02 "Scope TriggerClassifier and TurnAuditor to workspace repos and guard RepoLinkResolver OSError": https://github.com/dmitry-ai/harness/issues/443
	# 2026-12-02 "Tighten TriggerClassifier significance for non-architectural read-only responses": https://github.com/dmitry-ai/harness/issues/522
	# 2026-12-07 "Implement triage split and zero-subprocess regression genealogy": https://github.com/dmitry-ai/harness/issues/579
	# 2026-12-07 "Scope regression genealogy triggers and test paths in response proxy": https://github.com/dmitry-ai/harness/issues/582
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :func:`agent_tools.arch.triggers.classify_markdown_arch_trigger()`
	# @used-by :meth:`Df.Harness.Arch.AuditReportReceiptLedger.AuditReportReceiptLedger.__has_proposal_prose()`
	# @used-by :meth:`Df.Harness.Arch.Evaluator.Evaluator.evaluate_response()`
	# @used-by :meth:`Df.Harness.Arch.ResponseUnitDigestSpecification.ResponseUnitDigestSpecification.__ancestor_slice_triggers()`
	# @used-by :meth:`Df.Harness.Arch.ResponseUnitDigestSpecification.ResponseUnitDigestSpecification.__has_affirmative_m_line()`
	# @used-by :meth:`Df.Harness.Arch.ResponseUnitDigestSpecification.ResponseUnitDigestSpecification.__is_candidate()`
	# @used-by :meth:`Df.Harness.Arch.ResponseUnitDigestSpecification.ResponseUnitDigestSpecification.__matches_unit_pred()`
	# @used-by :meth:`Df.Harness.Grounding.EpistemicRegimeSpecification.EpistemicRegimeSpecification.__validate_single_canonical()`
	# @used-by :meth:`Df.Harness.Issue.ChildCreatePolicySpecification.ChildCreatePolicySpecification.__is_architectural_parent()`
	# @used-by :meth:`Df.Harness.Issue.Linter.Linter.check_arch_policy()`
	# @used-by tests/101–120/110.py
	# @used-by tests/21–40/29.py::T29::t10
	@staticmethod
	def classify_markdown(text: str, *, is_issue: bool=False, is_parent_issue: bool=False, repo: str | None=None, workspace_root: Path | None=None) -> dict:
		raw = text or ''
		if (not is_issue) and 'triage_only' in raw.lower():
			from Df.Harness.Arch.TriageIssuePolicy import TriageIssuePolicy
			raw = TriageIssuePolicy.strip_triage_only_problem_blocks(raw)
		prose = TriggerClassifier.normalize_markdown_prose(raw, workspace_root)
		has_flag = '"architecture_change"' in raw
		arch_sections = dfh_extract_markdown_section_list(prose, TriggerClassifier.__ARCH_HEADING_RE)
		arch_hits = TriggerClassifier.__scan_signals('\n'.join(arch_sections))
		m_sections = TriggerClassifier.__extract_m_sections(prose)
		all_hits = TriggerClassifier.__scan_signals(prose)
		reasons, significant, eff_esc = TriggerClassifier.__classify_markdown_sections(prose, arch_sections, m_sections, arch_hits, all_hits, has_flag=has_flag, is_issue=is_issue, is_parent_issue=is_parent_issue, repo=repo, workspace_root=workspace_root)
		return {'triggered': bool(reasons), 'significant': bool(reasons and significant), 'reasons': reasons, 'signals': all_hits, 'regression_escalated': eff_esc}
	# @used-by :func:`agent_tools.arch.triggers.extract_code_symbols()`
	# @used-by :meth:`Df.Harness.Arch.DesignProxyEvaluator.DesignProxyEvaluator.__build_pre_tool_entry()`
	# @used-by :meth:`Df.Harness.Arch.DesignProxyEvaluator.DesignProxyEvaluator.conflict_head_imports()`
	# @used-by :meth:`Df.Harness.Arch.Enforcement.Enforcement.__build_staged_entry()`
	# @used-by :meth:`Df.Harness.Arch.ImpactManifestBuilder.ImpactManifestBuilder.derive_allowed_cross_imports()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__collect_modules()`
	# @used-by :meth:`TriggerClassifier.classify_code_change()`
	# @used-by tests/121–140/131.py::T131::t13
	# @used-by tests/121–140/131.py::T131::t14
	@staticmethod
	def extract_symbols(source: str, *, rel_path: str='') -> dict:
		src = source or ''
		low = rel_path.replace('\\', '/').lower()
		if low.endswith('.py') or '.py' == Path(low).name:
			r = TriggerClassifier.__extract_python_symbols(src)
		else:
			# 2026-12-27
			# "Allow declared single-class path modules in DesignProxyEvaluator":
			# https://github.com/dmitry-ai/harness/issues/1113
			# 2026-12-30
			# "Strip comments before generic class regex in TriggerClassifier.extract_symbols":
			# https://github.com/dmitry-ai/harness/issues/1339
			lang = CommentDiff.detect_language(rel_path, content=src) if rel_path else None
			lexed = CommentDiff.lex_language(lang, src) if None is not lang else None
			if None is not lexed:
				classes, funcs = TriggerClassifier.__extract_lexed_symbols(lexed[0])
			else:
				classes = set(TriggerClassifier.__GENERIC_CLASS_RE.findall(src))
				funcs = set(TriggerClassifier.__GENERIC_FUNC_RE.findall(src))
			r = {'classes': classes, 'top_classes': set(classes), 'interfaces': set(), 'functions': funcs, 'imports': set(), 'cross_imports': set(), 'sloc': TriggerClassifier.__count_sloc(src)}
		return r
	# 2026-12-02 "Tighten TriggerClassifier significance for non-architectural read-only responses": https://github.com/dmitry-ai/harness/issues/522
	# 2026-12-10 "Fix pure-triage boundary regressions F-5 and F-6 blocking #657 at HARD_MAX_ROUNDS": https://github.com/dmitry-ai/harness/issues/659
	# @used-by :meth:`Df.Harness.Arch.ResponseUnitDigestSpecification.ResponseUnitDigestSpecification.__has_affirmative_m_line()`
	# @used-by :meth:`Df.Harness.Arch.ResponseUnitDigestSpecification.ResponseUnitDigestSpecification.__matches_unit_pred()`
	# @used-by :meth:`TriggerClassifier.classify_markdown()`
	@staticmethod
	def normalize_markdown_prose(text: str, workspace_root: Path | None=None) -> str:
		unmasked = '\n'.join(('' if fenced else raw for _, raw, fenced in dfh_mask_fenced_lines(text or '')))
		return TriggerClassifier.__strip_external_uris(unmasked, workspace_root)
