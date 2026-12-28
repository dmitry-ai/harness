# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-07 "Implement Tier-0 static symbol contract compiler for arch-prepare": https://github.com/dmitry-ai/harness/issues/575
from __future__ import annotations
from Df.Harness.Arch.SpecValidator import SpecValidator
from collections.abc import Sequence
from pathlib import Path
from typing import Any
import ast
import re
class SymbolContractVerifier:
	__BACKTICK_IDENT_RE = re.compile(r'`([A-Z][A-Za-z0-9_]*)`')
	# 2026-12-27
	# "Allow declared single-class path modules in DesignProxyEvaluator":
	# https://github.com/dmitry-ai/harness/issues/1113
	__BACKTICK_SYM_RE = re.compile(r'`([A-Za-z_][A-Za-z0-9_.]*)(?:\(\))?`')
	__DOTTED_MEMBER_RE = re.compile(r'\b([A-Z][A-Za-z0-9_]*)\.([A-Za-z_][A-Za-z0-9_]*)\b')
	__FILE_EXTS = frozenset({'go', 'java', 'js', 'json', 'md', 'php', 'py', 'rs', 'ts', 'txt', 'yaml', 'yml'})
	__GOF_ROLE_LABELS = frozenset({'Adaptee', 'Adapter', 'Bridge', 'Builder', 'Client', 'Command', 'Component', 'Composite', 'ConcreteComponent', 'ConcreteDecorator', 'ConcreteHandler', 'ConcreteStrategy', 'Context', 'Decorator', 'Director', 'Facade', 'Factory', 'Flyweight', 'Handler', 'Interpreter', 'Invoker', 'Iterator', 'Mediator', 'Memento', 'Observer', 'Owner', 'Prototype', 'Proxy', 'RealSubject', 'Receiver', 'Repository', 'Singleton', 'Specification', 'State', 'Strategy', 'Subject', 'Subsystem', 'Target', 'Template', 'Visitor'})
	__PAREN_AFTER_PATH_RE = re.compile(r'(?:`([^`\r\n]+\.py)`|\[[^\]\r\n]+\]\(<?https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/blob/[^/\s#)]+/([^#\s)>]+\.py)(?:#[^)\s>]*)?>?\))\s*\(((?:`[^`\r\n]+`|[^()`\r\n]|\([^()\r\n]*\))+)\)', re.I)
	__PY_TOKEN_RE = re.compile(r'`([^`\r\n]+\.py)`')
	__SEP_ONLY_RE = re.compile(r'^(?:[\s,;/&+\u2013\u2014-]|\band\b|\bor\b)*$', re.I)
	# @used-by :meth:`SymbolContractVerifier.__readonly_class_map()`
	@staticmethod
	def __class_members_in_file(fpath: Path) -> dict[str, set[str]]:
		out: dict[str, set[str]] = {}
		try:
			tree = ast.parse(fpath.read_text(encoding='utf-8', errors='replace'))
		except (OSError, SyntaxError):
			tree = None
		if None is not tree:
			for node in tree.body:
				if isinstance(node, ast.ClassDef):
					out[node.name] = SymbolContractVerifier.__collect_class_members(node)
		return out
	# @used-by :meth:`SymbolContractVerifier.__class_members_in_file()`
	@staticmethod
	def __collect_class_members(cls_node: ast.ClassDef) -> set[str]:
		members: set[str] = set()
		for item in cls_node.body:
			if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
				members.add(item.name)
			elif isinstance(item, ast.Assign):
				for tgt in item.targets:
					if isinstance(tgt, ast.Name):
						members.add(tgt.id)
			elif isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name):
				members.add(item.target.id)
		return members
	# 2026-12-27
	# "Allow declared single-class path modules in DesignProxyEvaluator":
	# https://github.com/dmitry-ai/harness/issues/1113
	# @used-by :meth:`SymbolContractVerifier.extract_file_symbol_bindings()`
	@classmethod
	def __extract_paren_symbols(cls, paren: str, stem: str) -> list[str]:
		stripped = re.sub(r'`[^`\r\n]+`', '', paren)
		return [s for s in cls.__BACKTICK_SYM_RE.findall(paren) if cls.__is_bindable_symbol(s, stem)] if cls.__SEP_ONLY_RE.fullmatch(stripped) else []
	# 2026-12-27
	# "Allow declared single-class path modules in DesignProxyEvaluator":
	# https://github.com/dmitry-ai/harness/issues/1113
	# @used-by :meth:`SymbolContractVerifier.__extract_paren_symbols()`
	@classmethod
	def __is_bindable_symbol(cls, sym: str, stem: str) -> bool:
		parts = sym.rsplit('.', 1)
		leaf = parts[-1].lstrip('_')
		is_file = 2 == len(parts) and parts[1].lower() in cls.__FILE_EXTS
		is_foreign = 2 == len(parts) and parts[0] != stem
		is_const = bool(leaf) and leaf.isupper() and any((ch.isalpha() for ch in leaf))
		is_role = sym != stem and sym in cls.__GOF_ROLE_LABELS
		return not (is_file or is_foreign or is_const or is_role)
	# @used-by :meth:`SymbolContractVerifier.verify()`
	@staticmethod
	def __missing_symbol_errors(specs: Sequence[dict[str, Any]], readonly_map: dict[str, tuple[str, set[str]]]) -> list[str]:
		errs: list[str] = []
		seen: set[str] = set()
		for spec in specs:
			blob = f"{spec.get('participants') or ''}\n{spec.get('collaboration') or ''}"
			for cls_name, mem in SymbolContractVerifier.__DOTTED_MEMBER_RE.findall(blob):
				key = f'{cls_name}.{mem}'
				if cls_name in readonly_map and mem.lower() not in SymbolContractVerifier.__FILE_EXTS and (not mem.startswith('__')) and (key not in seen):
					rel, members = readonly_map[cls_name]
					if mem not in members:
						seen.add(key)
						errs.append(f'MISSING_SYMBOL_CONTRACT: {key} does not exist in read-only module {rel}')
		return errs
	# @used-by :meth:`SymbolContractVerifier.__planned_multiclass_errors()`
	# @used-by :meth:`SymbolContractVerifier.__readonly_class_map()`
	# @used-by :meth:`SymbolContractVerifier.extract_file_symbol_bindings()`
	@staticmethod
	def __norm_rel(raw: str) -> str:
		return raw.strip().replace('\\', '/').lstrip('./')
	# @used-by :meth:`SymbolContractVerifier.verify()`
	@staticmethod
	def __planned_multiclass_errors(repo: Path, specs: Sequence[dict[str, Any]]) -> list[str]:
		errs: list[str] = []
		for spec in specs:
			raw = str(spec.get('participants') or '')
			for bt_rel, lk_rel, paren in SymbolContractVerifier.__PAREN_AFTER_PATH_RE.findall(raw):
				rel = SymbolContractVerifier.__norm_rel(bt_rel or lk_rel)
				if (not rel) or (repo / rel).is_file() or (not SymbolContractVerifier.__requires_single_class(rel)):
					continue
				cands = list(dict.fromkeys(SymbolContractVerifier.__BACKTICK_IDENT_RE.findall(paren)))
				stem = Path(rel).stem
				if cands and (1 < len(cands) or [stem] != cands):
					errs.append(f'PLANNED_SINGLE_CLASS_VIOLATION: {rel} must define a single class named {stem}, found {cands}')
		return errs
	# @used-by :meth:`SymbolContractVerifier.verify()`
	@staticmethod
	def __readonly_class_map(repo: Path, specs: Sequence[dict[str, Any]]) -> dict[str, tuple[str, set[str]]]:
		ro_map: dict[str, tuple[str, set[str]]] = {}
		for spec in specs:
			raw = str(spec.get('participants') or '')
			for bt_rel, lk_rel, paren in SymbolContractVerifier.__PAREN_AFTER_PATH_RE.findall(raw):
				if 'read-only' not in paren.lower() and 'readonly' not in paren.lower():
					continue
				rel = SymbolContractVerifier.__norm_rel(bt_rel or lk_rel)
				fpath = repo / rel
				if fpath.is_file():
					for cname, mems in SymbolContractVerifier.__class_members_in_file(fpath).items():
						ro_map[cname] = (rel, mems)
		return ro_map
	# 2026-12-25 "Open Df.Apps architecture boundaries and implement AppRegistry microkernel loader": https://github.com/dmitry-ai/harness/issues/913
	# @used-by :meth:`SymbolContractVerifier.__planned_multiclass_errors()`
	@staticmethod
	def __requires_single_class(rel: str) -> bool:
		parts = Path(rel).parts
		return rel.startswith(('Df/Apps/', 'Df/Harness/', 'scripts/Df/Apps/', 'scripts/Df/Harness/')) and 'lib' not in parts and '__init__.py' != Path(rel).name
	# @used-by :meth:`Df.Harness.Arch.DesignProxyEvaluator.DesignProxyEvaluator.response_unit_satisfied_by_design()`
	# @used-by :meth:`Df.Harness.Arch.ParadigmInvariantSpecification.ParadigmInvariantSpecification.__collect_prod_modules()`
	# @used-by :meth:`Df.Harness.Arch.PrePrepareStaticGate.PrePrepareStaticGate.__effective_targets()`
	# @used-by :meth:`Df.Harness.Issue.ChildCreatePolicySpecification.ChildCreatePolicySpecification.__is_non_architectural_child()`
	@staticmethod
	def extract_code_paths(text: str) -> list[str]:
		found: list[str] = []
		for raw in (*SpecValidator.extract_link_paths(text or ''), *SymbolContractVerifier.__PY_TOKEN_RE.findall(text or '')):
			rel = raw.strip().replace('\\', '/').lstrip('./')
			if rel.endswith('.py') and rel not in found:
				found.append(rel)
		return found
	# 2026-12-27
	# "Allow declared single-class path modules in DesignProxyEvaluator":
	# https://github.com/dmitry-ai/harness/issues/1113
	# @used-by :meth:`Df.Harness.Arch.DesignProxyEvaluator.DesignProxyEvaluator.__entries_mismatch()`
	@classmethod
	def extract_file_symbol_bindings(cls, spec_text: str | None) -> dict[str, list[str]]:
		out: dict[str, list[str]] = {}
		for spec in (SpecValidator.extract_specs(spec_text or '') if spec_text else ()):
			if False is spec.get('selected', True):
				continue
			for bt_rel, lk_rel, paren in cls.__PAREN_AFTER_PATH_RE.findall(str(spec.get('participants') or '')):
				rel = cls.__norm_rel(bt_rel or lk_rel)
				syms = cls.__extract_paren_symbols(paren, Path(rel).stem) if rel else []
				if rel and syms:
					out[rel] = list(dict.fromkeys((*out.get(rel, ()), *syms)))
		return out
	# 2026-12-08 "Implement worktree single-pass audit, factual claim verifier, and ADR precedent store": https://github.com/dmitry-ai/harness/issues/613
	# 2026-12-25 "Remove XREF_METHOD_COLLISION from Tier-0 and route self-hosted Xref worktree gates": https://github.com/dmitry-ai/harness/issues/916
	# @used-by :meth:`Df.Harness.Arch.PrePrepareStaticGate.PrePrepareStaticGate.check()`
	@staticmethod
	def verify(repo: Path | None, spec_text: str | None, *, spec_validation: dict[str, Any] | None=None, kind: str='design', unified_design: bool=False) -> list[str]:
		errs: list[str] = []
		if ('design' == kind or unified_design) and None is not repo and Path(repo).is_dir() and bool(spec_text):
			repo_p = Path(repo).resolve()
			# 2026-12-08 "Extract acyclic code_size_ops and hook_budget_ops with Tier-0 AST manifest": https://github.com/dmitry-ai/harness/issues/612
			raw_specs = list((spec_validation or {}).get('specs') or ()) or SpecValidator.extract_specs(spec_text or '')
			specs = [s for s in raw_specs if False is not s.get('selected', True)]
			errs.extend(SymbolContractVerifier.__planned_multiclass_errors(repo_p, specs))
			ro_map = SymbolContractVerifier.__readonly_class_map(repo_p, specs)
			errs.extend(SymbolContractVerifier.__missing_symbol_errors(specs, ro_map))
		return errs
