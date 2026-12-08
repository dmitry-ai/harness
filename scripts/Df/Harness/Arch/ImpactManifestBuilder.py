# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-07 "Add Tier-0 static preflight and transitive impact manifest to arch-prepare": https://github.com/dmitry-ai/harness/issues/571
from __future__ import annotations
from collections.abc import Sequence
from graphlib import CycleError, TopologicalSorter
from pathlib import Path
from typing import Any
import ast
import os
import re
from Df.Harness.Tdd.Enforcement import Enforcement as TddEnforcement
class ImpactManifestBuilder:
	# 2026-12-07 "Implement Tier-0 static symbol contract compiler for arch-prepare": https://github.com/dmitry-ai/harness/issues/575
	__ALLOWED_IMP_RE = re.compile(r'^\s*(?:[-*+]|\d+[.)])?\s*(?:\*\*|__)?Allowed Cross-Imports(?:\*\*|__)?\s*[:\u2014]\s*(.+?)\s*$', re.I | re.M)
	__DOTTED_TOK_RE = re.compile(r'`([A-Za-z_][A-Za-z0-9_.]*)`|\b([A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)+)\b')
	__SHARED_UTIL_ROOTS = ('Df.Core', 'Df.Harness.lib', 'agent_tools')
	__SKIP_DIRS = frozenset({'.agents', '.git', '.venv', '__pycache__', 'build', 'dist', 'node_modules', 'out', 'target', 'tests', 'venv', '\ua616', '\ua66e'})
	__USED_BY_RE = re.compile(r'#\s*@used-by\s+:(?:class|func|meth|mod):`([^`]+)`')
	# @used-by :meth:`Df.Harness.Arch.PrePrepareStaticGate.PrePrepareStaticGate.__filter_impact_consumers()`
	# @used-by :meth:`test_arch_bounded_delta_convergence.ArchBoundedDeltaConvergenceTests.test_03_target_neighbors_delta_verify_and_round2_advisory_promotion()`
	# @used-by :meth:`test_arch_pre_prepare_static_gate.PrePrepareStaticGateTests.test_04_transitive_consumers_used_by_and_cycles_in_impact_manifest()`
	# @used-by :meth:`test_tier0_symbol_contract_verifier.Tier0SymbolContractVerifierTests.test_04_impact_manifest_builder_derives_deterministic_allowed_cross_imports()`
	def __init__(self, repo: Path) -> None:
		self.__repo = Path(repo).resolve()
	# @used-by :meth:`ImpactManifestBuilder.__build_alias_map()`
	# @used-by :meth:`ImpactManifestBuilder.__is_mentioned()`
	# @used-by :meth:`ImpactManifestBuilder.derive_allowed_cross_imports()`
	@staticmethod
	def __aliases_for_rel(rel: str) -> tuple[str, ...]:
		no_ext = rel[:-3] if rel.endswith('.py') else rel
		no_init = no_ext[:-9] if no_ext.endswith('/__init__') else no_ext
		out: list[str] = []
		for base in (no_init, *(no_init[len(p):] for p in ('scripts/', 'src/') if no_init.startswith(p))):
			dotted = base.replace('/', '.').strip('.')
			if dotted and dotted not in out:
				out.append(dotted)
		return tuple(out)
	# @used-by :meth:`ImpactManifestBuilder.build()`
	@staticmethod
	def __breaking_changes(repo: Path, targets: list[str]) -> tuple[list[dict[str, str]], dict[str, set[str]]]:
		changes: list[dict[str, str]] = []
		by_file: dict[str, set[str]] = {}
		for rel in targets:
			fpath = repo / rel
			head_txt = TddEnforcement.git_head_text(repo, rel) if rel.endswith('.py') and fpath.is_file() else None
			if None is head_txt:
				continue
			old_exp = ImpactManifestBuilder.__extract_exports(head_txt)
			new_exp = ImpactManifestBuilder.__extract_exports(fpath.read_text(encoding='utf-8', errors='replace'))
			file_changes = ImpactManifestBuilder.__diff_exports(rel, old_exp, new_exp) if None is not old_exp and None is not new_exp else []
			if file_changes:
				changes.extend(file_changes)
				by_file[rel] = {item['symbol'] for item in file_changes}
		return (changes, by_file)
	# @used-by :meth:`ImpactManifestBuilder.build()`
	@staticmethod
	def __build_alias_map(repo_files: dict[str, Path]) -> dict[str, str]:
		amap: dict[str, str] = {}
		for rel in sorted(repo_files):
			for alias in ImpactManifestBuilder.__aliases_for_rel(rel):
				amap.setdefault(alias, rel)
		return amap
	# 2026-12-08 "Implement ReviewLedgerWriter and bounded Round 2 delta convergence": https://github.com/dmitry-ai/harness/issues/611
	# @used-by :meth:`ImpactManifestBuilder.build()`
	@staticmethod
	def __build_target_neighbors(targets: list[str], dep_graph: dict[str, set[str]]) -> dict[str, list[str]]:
		out: dict[str, list[str]] = {}
		for t in targets:
			fwd = {d for d in dep_graph.get(t, set()) if d != t}
			rev = {src for src, deps in dep_graph.items() if t in deps and src != t}
			out[t] = sorted(fwd | rev)
		return out
	# @used-by :meth:`ImpactManifestBuilder.__record_export_node()`
	@staticmethod
	def __class_method_exports(cls_node: ast.ClassDef) -> dict[str, int | None]:
		out: dict[str, int | None] = {cls_node.name: None}
		for item in cls_node.body:
			if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and (not ImpactManifestBuilder.__is_dunder(item.name)):
				out[f'{cls_node.name}.{item.name}'] = ImpactManifestBuilder.__req_pos_args(item)
		return out
	# @used-by :meth:`ImpactManifestBuilder.build()`
	@staticmethod
	def __collect_repo_files(repo: Path) -> dict[str, Path]:
		found: dict[str, Path] = {}
		for dirpath, dirnames, filenames in os.walk(repo):
			dirnames[:] = sorted((d for d in dirnames if d not in ImpactManifestBuilder.__SKIP_DIRS and d.lower() not in ImpactManifestBuilder.__SKIP_DIRS))
			rel_dir = Path(dirpath).relative_to(repo).as_posix()
			pfx = '' if '.' == rel_dir else f'{rel_dir}/'
			for fn in sorted(filenames):
				if fn.endswith('.py'):
					found[f'{pfx}{fn}'] = Path(dirpath) / fn
		return found
	# @used-by :meth:`ImpactManifestBuilder.__expand_imports()`
	@staticmethod
	def __consumer_imports_for_file(rel: str, fpath: Path, alias_map: dict[str, str], stems: set[str], raw_cache: dict[str, str], parsed: dict[str, tuple[set[str], set[str]]]) -> tuple[set[str], set[str]] | None:
		r: tuple[set[str], set[str]] | None = parsed.get(rel)
		if None is r:
			raw = raw_cache.get(rel)
			if None is raw:
				raw = fpath.read_text(encoding='utf-8', errors='replace')
				raw_cache[rel] = raw
			if any((st in raw for st in stems)):
				r = ImpactManifestBuilder.__parse_imports_and_refs(rel, raw, alias_map)
				parsed[rel] = r
		return r
	# @used-by :meth:`ImpactManifestBuilder.__breaking_changes()`
	@staticmethod
	def __diff_exports(rel: str, old_exp: dict[str, int | None], new_exp: dict[str, int | None]) -> list[dict[str, str]]:
		out: list[dict[str, str]] = []
		for sym, old_arity in sorted(old_exp.items()):
			if sym not in new_exp:
				out.append({'file': rel, 'symbol': sym, 'change': 'removed'})
			elif None is not old_arity and None is not new_exp[sym] and old_arity < new_exp[sym]:
				out.append({'file': rel, 'symbol': sym, 'change': 'signature_changed'})
		return out
	# @used-by :meth:`ImpactManifestBuilder.__scan_consumers()`
	@staticmethod
	def __expand_imports(repo_files: dict[str, Path], alias_map: dict[str, str], frontier: set[str], target_set: set[str], state: dict[str, Any]) -> set[str]:
		stems = {Path(f).stem for f in frontier if f}
		next_f: set[str] = set()
		for cand, fpath in repo_files.items():
			res = ImpactManifestBuilder.__consumer_imports_for_file(cand, fpath, alias_map, stems, state['raw'], state['parsed'])
			hits = res[0] & frontier if None is not res else set()
			if hits:
				ImpactManifestBuilder.__record_consumer_hits(cand, hits, target_set, state, next_f)
		return next_f
	# @used-by :meth:`ImpactManifestBuilder.__scan_consumers()`
	@staticmethod
	def __expand_used_by(repo_files: dict[str, Path], alias_map: dict[str, str], frontier: set[str], target_set: set[str], state: dict[str, Any]) -> set[str]:
		next_f: set[str] = set()
		for f in sorted(frontier):
			if f not in repo_files:
				continue
			raw_f = state['raw'].setdefault(f, repo_files[f].read_text(encoding='utf-8', errors='replace'))
			for ub in ImpactManifestBuilder.__used_by_rels(raw_f, alias_map):
				if ub != f:
					ImpactManifestBuilder.__record_consumer_hits(ub, {f}, target_set, state, next_f)
		return next_f
	# @used-by :meth:`ImpactManifestBuilder.__breaking_changes()`
	@staticmethod
	def __extract_exports(source: str) -> dict[str, int | None] | None:
		try:
			tree = ast.parse(source)
		except SyntaxError:
			r: dict[str, int | None] | None = None
		else:
			r = {}
			for node in tree.body:
				ImpactManifestBuilder.__record_export_node(node, r)
		return r
	# @used-by :meth:`ImpactManifestBuilder.__visit_import_node()`
	@staticmethod
	def __import_from_module(rel: str, node: ast.ImportFrom) -> str:
		if 0 < node.level:
			parts = Path(rel).with_suffix('').parts
			pkg_parts = parts[:-1] if 'scripts' != parts[0] else parts[1:-1]
			base = pkg_parts[:max(0, len(pkg_parts) - (node.level - 1))]
			r = '.'.join((*base, *(node.module.split('.') if node.module else ())))
		else:
			r = str(node.module or '')
		return r
	# @used-by :meth:`ImpactManifestBuilder.__class_method_exports()`
	# @used-by :meth:`ImpactManifestBuilder.__record_export_node()`
	@staticmethod
	def __is_dunder(name: str) -> bool:
		return name.startswith('__') and name.endswith('__')
	# @used-by :meth:`ImpactManifestBuilder.__omitted_breaking()`
	# @used-by :meth:`ImpactManifestBuilder.build()`
	@staticmethod
	def __is_mentioned(rel: str, spec_text: str | None, targets: set[str]) -> bool:
		if rel in targets:
			r = True
		elif not spec_text:
			r = False
		else:
			tokens = (rel, Path(rel).name, Path(rel).stem, *ImpactManifestBuilder.__aliases_for_rel(rel))
			r = any((tok in spec_text for tok in tokens if tok))
		return r
	# @used-by :meth:`ImpactManifestBuilder.build()`
	@staticmethod
	def __omitted_breaking(direct: set[str], dep_graph: dict[str, set[str]], changed_by_file: dict[str, set[str]], parsed: dict[str, tuple[set[str], set[str]]], spec_text: str | None, targets: set[str]) -> list[str]:
		out: list[str] = []
		for cons in sorted(direct):
			if ImpactManifestBuilder.__is_mentioned(cons, spec_text, targets):
				continue
			refs = parsed.get(cons, (set(), set()))[1]
			if any((any((s.split('.')[-1] in refs or s in refs for s in changed_by_file.get(dep, set()))) for dep in dep_graph.get(cons, set()))):
				out.append(cons)
		return out
	# @used-by :meth:`ImpactManifestBuilder.__consumer_imports_for_file()`
	# @used-by :meth:`ImpactManifestBuilder.__scan_consumers()`
	@staticmethod
	def __parse_imports_and_refs(rel: str, source: str, alias_map: dict[str, str]) -> tuple[set[str], set[str]]:
		deps: set[str] = set()
		refs: set[str] = set()
		try:
			tree = ast.parse(source)
		except SyntaxError:
			r = (deps, refs)
		else:
			for node in ast.walk(tree):
				ImpactManifestBuilder.__visit_import_node(rel, node, alias_map, deps, refs)
			r = (deps, refs)
		return r
	# @used-by :meth:`ImpactManifestBuilder.__expand_imports()`
	# @used-by :meth:`ImpactManifestBuilder.__expand_used_by()`
	@staticmethod
	def __record_consumer_hits(consumer: str, hits: set[str], target_set: set[str], state: dict[str, Any], next_f: set[str]) -> None:
		state['dep_graph'].setdefault(consumer, set()).update((h for h in hits if h != consumer))
		if hits & target_set and consumer not in target_set:
			state['direct'].add(consumer)
		if consumer not in state['visited']:
			state['visited'].add(consumer)
			next_f.add(consumer)
	# @used-by :meth:`ImpactManifestBuilder.__extract_exports()`
	@staticmethod
	def __record_export_node(node: ast.stmt, out: dict[str, int | None]) -> None:
		if isinstance(node, ast.ClassDef):
			out.update(ImpactManifestBuilder.__class_method_exports(node))
		elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
			out[node.name] = ImpactManifestBuilder.__req_pos_args(node)
		elif isinstance(node, ast.Assign):
			for tgt in node.targets:
				if isinstance(tgt, ast.Name) and (not ImpactManifestBuilder.__is_dunder(tgt.id)):
					out.setdefault(tgt.id, None)
		elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and (not ImpactManifestBuilder.__is_dunder(node.target.id)):
			out.setdefault(node.target.id, None)
	# @used-by :meth:`ImpactManifestBuilder.__class_method_exports()`
	# @used-by :meth:`ImpactManifestBuilder.__record_export_node()`
	@staticmethod
	def __req_pos_args(node: ast.FunctionDef | ast.AsyncFunctionDef) -> int:
		pos = len(node.args.posonlyargs) + len(node.args.args)
		return max(0, pos - len(node.args.defaults))
	# @used-by :meth:`ImpactManifestBuilder.__used_by_rels()`
	# @used-by :meth:`ImpactManifestBuilder.__visit_import_node()`
	@staticmethod
	def __resolve_dotted(dotted: str, alias_map: dict[str, str], out: set[str]) -> None:
		cur = dotted.strip().strip('.')
		while cur:
			hit = alias_map.get(cur)
			if None is not hit:
				out.add(hit)
				break
			cur = cur.rsplit('.', 1)[0] if '.' in cur else ''
	# @used-by :meth:`ImpactManifestBuilder.build()`
	@staticmethod
	def __scan_consumers(repo_files: dict[str, Path], alias_map: dict[str, str], targets: list[str]) -> tuple[set[str], set[str], dict[str, set[str]], dict[str, tuple[set[str], set[str]]]]:
		target_set = set(targets)
		state: dict[str, Any] = {'dep_graph': {t: set() for t in targets}, 'direct': set(), 'parsed': {}, 'raw': {}, 'visited': set(targets)}
		for t in targets:
			if t in repo_files:
				state['raw'][t] = repo_files[t].read_text(encoding='utf-8', errors='replace')
				state['parsed'][t] = ImpactManifestBuilder.__parse_imports_and_refs(t, state['raw'][t], alias_map)
				state['dep_graph'][t].update((d for d in state['parsed'][t][0] if d != t))
		frontier: set[str] = set(targets)
		while frontier:
			nf_ub = ImpactManifestBuilder.__expand_used_by(repo_files, alias_map, frontier, target_set, state)
			nf_imp = ImpactManifestBuilder.__expand_imports(repo_files, alias_map, frontier, target_set, state)
			frontier = nf_ub | nf_imp
		return (state['direct'], state['visited'] - target_set, state['dep_graph'], state['parsed'])
	# 2026-12-07 "Implement Tier-0 static symbol contract compiler for arch-prepare": https://github.com/dmitry-ai/harness/issues/575
	# @used-by :meth:`ImpactManifestBuilder.derive_allowed_cross_imports()`
	@staticmethod
	def __spec_allowed_imports(spec_text: str | None) -> set[str]:
		return {(g1 or g2).strip() for line in ImpactManifestBuilder.__ALLOWED_IMP_RE.findall(spec_text or '') for g1, g2 in ImpactManifestBuilder.__DOTTED_TOK_RE.findall(line) if (g1 or g2).strip()}
	# @used-by :meth:`ImpactManifestBuilder.build()`
	@staticmethod
	def __topo_order(nodes: set[str], dep_graph: dict[str, set[str]]) -> tuple[list[str], list[str]]:
		ts: TopologicalSorter[str] = TopologicalSorter()
		for node in sorted(nodes):
			deps = sorted((d for d in dep_graph.get(node, set()) if d in nodes and d != node))
			ts.add(node, *deps)
		try:
			r = (list(ts.static_order()), [])
		except CycleError as exc:
			cyc = sorted({str(x) for x in exc.args[1]}) if 1 < len(exc.args) else sorted(nodes)
			r = (sorted(nodes), cyc)
		return r
	# @used-by :meth:`ImpactManifestBuilder.__expand_used_by()`
	@staticmethod
	def __used_by_rels(raw_text: str, alias_map: dict[str, str]) -> set[str]:
		out: set[str] = set()
		for token in ImpactManifestBuilder.__USED_BY_RE.findall(raw_text):
			clean = token.split('(', 1)[0].strip()
			if not clean.startswith(('test_', 'tests.', 'unittest')):
				ImpactManifestBuilder.__resolve_dotted(clean, alias_map, out)
		return out
	# @used-by :meth:`ImpactManifestBuilder.__parse_imports_and_refs()`
	@staticmethod
	def __visit_import_node(rel: str, node: ast.AST, alias_map: dict[str, str], deps: set[str], refs: set[str]) -> None:
		if isinstance(node, ast.Import):
			for al in node.names:
				ImpactManifestBuilder.__resolve_dotted(al.name, alias_map, deps)
		elif isinstance(node, ast.ImportFrom):
			mod = ImpactManifestBuilder.__import_from_module(rel, node)
			ImpactManifestBuilder.__resolve_dotted(mod, alias_map, deps)
			for al in node.names:
				refs.add(al.name)
				ImpactManifestBuilder.__resolve_dotted(f'{mod}.{al.name}' if mod else al.name, alias_map, deps)
		elif isinstance(node, ast.Attribute):
			refs.add(node.attr)
		elif isinstance(node, ast.Name):
			refs.add(node.id)
	# 2026-12-07 "Implement Tier-0 static symbol contract compiler for arch-prepare": https://github.com/dmitry-ai/harness/issues/575
	# @used-by :meth:`Df.Harness.Arch.PrePrepareStaticGate.PrePrepareStaticGate.__filter_impact_consumers()`
	# @used-by :meth:`test_arch_bounded_delta_convergence.ArchBoundedDeltaConvergenceTests.test_03_target_neighbors_delta_verify_and_round2_advisory_promotion()`
	# @used-by :meth:`test_arch_pre_prepare_static_gate.PrePrepareStaticGateTests.test_04_transitive_consumers_used_by_and_cycles_in_impact_manifest()`
	# @used-by :meth:`test_tier0_symbol_contract_verifier.Tier0SymbolContractVerifierTests.test_04_impact_manifest_builder_derives_deterministic_allowed_cross_imports()`
	def build(self, target_rels: Sequence[str], *, spec_text: str | None=None, declared_participants: Sequence[str]=()) -> dict[str, Any]:
		targets = sorted({str(x).strip().replace('\\', '/').lstrip('./') for x in target_rels if str(x).strip()})
		allowed = ImpactManifestBuilder.derive_allowed_cross_imports(self.__repo, targets, declared_participants, spec_text) if self.__repo.is_dir() else []
		if (not targets) or (not self.__repo.is_dir()):
			r: dict[str, Any] = {'targets': targets, 'direct_consumers': [], 'transitive_consumers': [], 'dependency_order': targets, 'cycle_nodes': [], 'unmentioned_direct_consumers': [], 'breaking_symbol_changes': [], 'omitted_breaking_consumers': [], 'allowed_cross_imports': allowed, 'target_neighbors': {t: [] for t in targets}}
		else:
			repo_files = ImpactManifestBuilder.__collect_repo_files(self.__repo)
			alias_map = ImpactManifestBuilder.__build_alias_map(repo_files)
			direct, transitive, dep_graph, parsed = ImpactManifestBuilder.__scan_consumers(repo_files, alias_map, targets)
			order, cycles = ImpactManifestBuilder.__topo_order(set(targets) | transitive, dep_graph)
			changes, changed_by_file = ImpactManifestBuilder.__breaking_changes(self.__repo, targets)
			target_set = set(targets)
			unmentioned = [c for c in sorted(direct) if not ImpactManifestBuilder.__is_mentioned(c, spec_text, target_set)]
			omitted_breaking = ImpactManifestBuilder.__omitted_breaking(direct, dep_graph, changed_by_file, parsed, spec_text, target_set)
			# 2026-12-08 "Implement ReviewLedgerWriter and bounded Round 2 delta convergence": https://github.com/dmitry-ai/harness/issues/611
			neighbors = ImpactManifestBuilder.__build_target_neighbors(targets, dep_graph)
			r = {'targets': targets, 'direct_consumers': sorted(direct), 'transitive_consumers': sorted(transitive), 'dependency_order': order, 'cycle_nodes': cycles, 'unmentioned_direct_consumers': unmentioned, 'breaking_symbol_changes': changes, 'omitted_breaking_consumers': omitted_breaking, 'allowed_cross_imports': allowed, 'target_neighbors': neighbors}
		return r
	# 2026-12-07 "Implement Tier-0 static symbol contract compiler for arch-prepare": https://github.com/dmitry-ai/harness/issues/575
	# 2026-12-07 "Use lightweight derive_allowed_cross_imports in DesignProxyEvaluator fallback": https://github.com/dmitry-ai/harness/issues/580
	# @used-by :meth:`Df.Harness.Arch.DesignProxyEvaluator.DesignProxyEvaluator.__allowed_imports_for_pkg()`
	# @used-by :meth:`ImpactManifestBuilder.build()`
	# @used-by :meth:`test_paradigm_invariants_and_contract_locks.ParadigmInvariantsAndContractLocksTests.test_04_executable_contract_locks_roundtrip_subtasks_1_to_4()`
	@staticmethod
	def derive_allowed_cross_imports(repo: Path, targets: Sequence[str], declared_participants: Sequence[str], spec_text: str | None) -> list[str]:
		from Df.Harness.Arch.TriggerClassifier import TriggerClassifier
		allowed = ImpactManifestBuilder.__spec_allowed_imports(spec_text)
		rels = [*targets, *(p for p in declared_participants if isinstance(p, str) and p.endswith('.py'))]
		for raw in rels:
			norm = raw.strip().replace('\\', '/').lstrip('./')
			allowed.update(ImpactManifestBuilder.__aliases_for_rel(norm))
			fpath = repo / norm
			if norm.endswith('.py') and fpath.is_file():
				allowed.update(TriggerClassifier.extract_symbols(fpath.read_text(encoding='utf-8', errors='replace'), rel_path=norm).get('cross_imports') or ())
		allowed.update((u for u in ImpactManifestBuilder.__SHARED_UTIL_ROOTS if any((a == u or a.startswith(f'{u}.') for a in allowed))))
		return sorted(allowed)
