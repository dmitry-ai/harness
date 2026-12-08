# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-07 "Implement Tier-0 static symbol contract compiler for arch-prepare": https://github.com/dmitry-ai/harness/issues/575
from __future__ import annotations
from collections.abc import Sequence
from pathlib import Path
from typing import Any
import ast
import re
from Df.Harness.Arch.SpecValidator import SpecValidator
from Df.Harness.Xref.Python.Graph import Graph
from Df.Harness.Xref.Python.Model import Model
class SymbolContractVerifier:
	__BACKTICK_IDENT_RE = re.compile(r'`([A-Z][A-Za-z0-9_]*)`')
	__DOTTED_MEMBER_RE = re.compile(r'\b([A-Z][A-Za-z0-9_]*)\.([A-Za-z_][A-Za-z0-9_]*)\b')
	__FILE_EXTS = frozenset({'go', 'java', 'js', 'json', 'md', 'php', 'py', 'rs', 'ts', 'txt', 'yaml', 'yml'})
	__MAX_CALL_FILES = 32
	__MIN_COLLISION_HITS = 5
	__PAREN_AFTER_PATH_RE = re.compile(r'(?:`([^`\r\n]+\.py)`|\[[^\]\r\n]+\]\(<?https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/blob/[^/\s#)]+/([^#\s)>]+\.py)(?:#[^)\s>]*)?>?\))\s*\(([^)\r\n]+)\)', re.I)
	__PY_TOKEN_RE = re.compile(r'`([^`\r\n]+\.py)`')
	# @used-by :meth:`SymbolContractVerifier.__probe_method_collision()`
	@staticmethod
	def __build_mini_index(repo: Path, probe_entry: tuple[str, str, str], call_files: Sequence[tuple[str, str, str]]) -> dict[str, Any]:
		files, by_module, symbols, classes, methods_by_name = ({}, {}, {}, {}, {})
		for rel, mod, src in (probe_entry, *call_files):
			finfo = Model.index_file(rel, mod, src)
			files[rel] = by_module[mod] = finfo
			for cqn, cinfo in finfo['classes'].items():
				classes[f'{mod}.{cqn}'] = {**cinfo, 'module': mod, 'rel_path': rel}
			for dinfo in finfo['defs']:
				skey = f"{mod}.{dinfo['qualname']}"
				symbols[skey] = {**dinfo, 'module': mod, 'rel_path': rel, 'symbol_key': skey}
				if dinfo['is_method']:
					methods_by_name.setdefault(dinfo['name'], []).append(skey)
		return {'by_module': by_module, 'classes': classes, 'files': files, 'methods_by_name': methods_by_name, 'repo_root': repo, 'symbols': symbols}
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
	# @used-by :meth:`SymbolContractVerifier.__planned_method_probes()`
	@staticmethod
	def __collect_planned_stems(repo: Path, specs: Sequence[dict[str, Any]]) -> set[str]:
		stems: set[str] = set()
		for spec in specs:
			for rel in SymbolContractVerifier.extract_code_paths(str(spec.get('participants') or '')):
				if not (repo / rel).is_file():
					stems.add(Path(rel).stem)
		return stems
	# @used-by :meth:`SymbolContractVerifier.__xref_collision_errors()`
	@staticmethod
	def __has_existing_method_def(meth: str, def_files: Sequence[tuple[str, str, str]]) -> bool:
		r = False
		for rel, mod, src in def_files:
			finfo = Model.index_file(rel, mod, src)
			if any((d['is_method'] and meth == d['name'] for d in finfo['defs'])):
				r = True
				break
		return r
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
	@staticmethod
	def __norm_rel(raw: str) -> str:
		return raw.strip().replace('\\', '/').lstrip('./')
	# @used-by :meth:`SymbolContractVerifier.verify()`
	@staticmethod
	def __planned_method_probes(repo: Path, specs: Sequence[dict[str, Any]]) -> list[tuple[str, str]]:
		stems = SymbolContractVerifier.__collect_planned_stems(repo, specs)
		probes: list[tuple[str, str]] = []
		for spec in specs:
			blob = f"{spec.get('participants') or ''}\n{spec.get('collaboration') or ''}"
			for cls_name, mem in SymbolContractVerifier.__DOTTED_MEMBER_RE.findall(blob):
				if cls_name in stems and mem[:1].islower() and mem.lower() not in SymbolContractVerifier.__FILE_EXTS and (not mem.startswith('_')):
					pair = (cls_name, mem)
					if pair not in probes:
						probes.append(pair)
		return probes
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
	# @used-by :meth:`SymbolContractVerifier.__xref_collision_errors()`
	@staticmethod
	def __probe_method_collision(repo: Path, cls_name: str, meth: str, call_files: Sequence[tuple[str, str, str]]) -> str | None:
		rel = f'scripts/Df/Harness/_Probe/{cls_name}.py'
		mod = Model.module_name_for_rel(rel, ('scripts',))
		src = f'class {cls_name}:\n\tdef {meth}(self, *args, **kwargs):\n\t\treturn None\n'
		mini = SymbolContractVerifier.__build_mini_index(repo, (rel, mod, src), call_files)
		used_by = Graph(mini).build()
		hits = used_by.get(f'{mod}.{cls_name}.{meth}', set())
		return f"XREF_METHOD_COLLISION: Planned method {cls_name}.{meth} collides with {len(hits)}+ untyped '.{meth}()' calls via Graph.__link_unique_or_typed_attr (0 existing repo class definitions); rename to a domain-specific method name" if SymbolContractVerifier.__MIN_COLLISION_HITS <= len(hits) else None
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
	# @used-by :meth:`SymbolContractVerifier.__planned_multiclass_errors()`
	@staticmethod
	def __requires_single_class(rel: str) -> bool:
		parts = Path(rel).parts
		return rel.startswith(('scripts/Df/Harness/', 'Df/Harness/')) and 'lib' not in parts and '__init__.py' != Path(rel).name
	# @used-by :meth:`SymbolContractVerifier.__xref_collision_errors()`
	@staticmethod
	def __scan_probe_candidates(repo: Path, methods: set[str]) -> tuple[dict[str, list[tuple[str, str, str]]], dict[str, list[tuple[str, str, str]]]]:
		def_files: dict[str, list[tuple[str, str, str]]] = {m: [] for m in methods}
		call_files: dict[str, list[tuple[str, str, str]]] = {m: [] for m in methods}
		for rel, mod, src in Model.discover_files(repo):
			if rel.startswith('tests/'):
				continue
			for meth in methods:
				if f'def {meth}(' in src:
					def_files[meth].append((rel, mod, src))
				if SymbolContractVerifier.__MAX_CALL_FILES > len(call_files[meth]) and f'.{meth}(' in src:
					call_files[meth].append((rel, mod, src))
		return (def_files, call_files)
	# @used-by :meth:`SymbolContractVerifier.verify()`
	@staticmethod
	def __xref_collision_errors(repo: Path, probes: Sequence[tuple[str, str]]) -> list[str]:
		errs: list[str] = []
		if probes:
			methods = {m for _, m in probes}
			def_files, call_files = SymbolContractVerifier.__scan_probe_candidates(repo, methods)
			checked_defs = {m: SymbolContractVerifier.__has_existing_method_def(m, def_files[m]) for m in methods}
			for cls_name, meth in probes:
				if (not checked_defs[meth]) and SymbolContractVerifier.__MIN_COLLISION_HITS <= len(call_files[meth]):
					hit = SymbolContractVerifier.__probe_method_collision(repo, cls_name, meth, call_files[meth])
					if None is not hit:
						errs.append(hit)
		return errs
	# @used-by :meth:`Df.Harness.Arch.DesignProxyEvaluator.DesignProxyEvaluator.response_unit_satisfied_by_design()`
	# @used-by :meth:`Df.Harness.Arch.ParadigmInvariantSpecification.ParadigmInvariantSpecification.__collect_prod_modules()`
	# @used-by :meth:`Df.Harness.Arch.PrePrepareStaticGate.PrePrepareStaticGate.__effective_targets()`
	# @used-by :meth:`SymbolContractVerifier.__collect_planned_stems()`
	@staticmethod
	def extract_code_paths(text: str) -> list[str]:
		found: list[str] = []
		for raw in (*SpecValidator.extract_link_paths(text or ''), *SymbolContractVerifier.__PY_TOKEN_RE.findall(text or '')):
			rel = raw.strip().replace('\\', '/').lstrip('./')
			if rel.endswith('.py') and rel not in found:
				found.append(rel)
		return found
	# 2026-12-08 "Implement worktree single-pass audit, factual claim verifier, and ADR precedent store": https://github.com/dmitry-ai/harness/issues/613
	# @used-by :meth:`Df.Harness.Arch.PrePrepareStaticGate.PrePrepareStaticGate.check()`
	# @used-by :meth:`test_paradigm_invariants_and_contract_locks.ParadigmInvariantsAndContractLocksTests.test_04_executable_contract_locks_roundtrip_subtasks_1_to_4()`
	# @used-by :meth:`test_tier0_code_budget_and_ast_manifest.Tier0CodeBudgetAndAstManifestTests.test_02_selected_spec_markdown_and_symbol_contract_active_filtering()`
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
			probes = SymbolContractVerifier.__planned_method_probes(repo_p, specs)
			errs.extend(SymbolContractVerifier.__xref_collision_errors(repo_p, probes))
		return errs