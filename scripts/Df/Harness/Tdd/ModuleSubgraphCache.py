# 2026-12-25 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-25 "Implement per-module subgraph verification cache and test duration ratchet": https://github.com/dmitry-ai/harness/issues/910
from __future__ import annotations
from collections.abc import Iterable, Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from Df.Harness.Git.WorktreeExcludeManager import WorktreeExcludeManager
from Df.Harness.Tdd.AstSymbolHasher import AstSymbolHasher
from Df.Harness.Tdd.TestImpactIndex import TestImpactIndex
from agent_tools.path_registry import project_paths
from agent_tools.runtime import PRIMARY
from agent_tools.storage import replace_bytes
import ast
import hashlib
import json
import sys
class ModuleSubgraphCache:
	AST_CACHE_FILENAME = 'ast-graph-cache.json'
	SCHEMA_VERSION = 1
	__PARSE_CACHE: dict[str, tuple[str, dict[str, str], tuple[str, ...], int]] = {}
	# 2026-12-25 "Eliminate ModuleSubgraphCache global invalidation traps and TestDurationRatchet baseline poisoning": https://github.com/dmitry-ai/harness/issues/914
	__ROOT_CONFIGS = ('paths.json', 'pyproject.toml', 'pytest.ini', 'runtime.json')
	__SKIP_PARTS = frozenset({'.git', '.pytest_cache', '.venv', '__pycache__', 'node_modules', 'venv'})
	# @used-by :meth:`ModuleSubgraphCache.__parse_file_cached()`
	@staticmethod
	def __analyze_source(source: str, rel_posix: str, raw_sha: str) -> tuple[str, dict[str, str], tuple[str, ...], int]:
		try:
			tree = ast.parse(source)
		except SyntaxError:
			tree = None
		if None is tree:
			r: tuple[str, dict[str, str], tuple[str, ...], int] = (raw_sha, {}, (), 0)
		else:
			sym_parts, mod_parts = ({}, [])
			ModuleSubgraphCache.__collect_defs(tree.body, rel_posix, '', sym_parts, mod_parts)
			sym_map = {k: ModuleSubgraphCache.__sha('\n'.join(v)) for k, v in sym_parts.items()}
			if mod_parts:
				sym_map[f'{rel_posix}::<module>'] = ModuleSubgraphCache.__sha('\n'.join(mod_parts))
			ast_sha = ModuleSubgraphCache.__sha('\n'.join((f'{k}={v}' for k, v in sorted(sym_map.items())))) if sym_map else raw_sha
			t_defs = sum((1 for k in sym_parts if k.split('::', 1)[-1].rsplit('.', 1)[-1].startswith('test_')))
			r = (ast_sha, sym_map, ModuleSubgraphCache.__extract_import_candidates(tree, rel_posix), t_defs)
		return r
	# 2026-12-25 "Eliminate ModuleSubgraphCache global invalidation traps and TestDurationRatchet baseline poisoning": https://github.com/dmitry-ai/harness/issues/914
	# @used-by :meth:`ModuleSubgraphCache.partition_modules()`
	@staticmethod
	def __aspect_digests_by_module(index: dict[str, Any] | None, sym_hashes: dict[str, str], cfg_hashes: dict[str, str], repo_root: Path) -> dict[str, str]:
		table = index.get('aspect_to_tests') if isinstance(index, dict) else None
		if not isinstance(table, dict):
			r: dict[str, str] = {}
		else:
			unindexed = ModuleSubgraphCache.__unindexed_file_digests(sym_hashes, table)
			raw_pool = index.get('modules') if isinstance(index.get('modules'), list) else ()
			pool_stems = [Path(str(m).split('::', 1)[0]).stem for m in raw_pool]
			per_mod: dict[str, list[str]] = {}
			for aspect in sorted(table):
				entry = ModuleSubgraphCache.__aspect_entry(str(aspect), sym_hashes, cfg_hashes, unindexed, repo_root)
				for stem in ModuleSubgraphCache.__decode_entry_stems(table.get(aspect), pool_stems):
					per_mod.setdefault(stem, []).append(entry)
			r = {stem: ModuleSubgraphCache.__sha('\n'.join(parts)) for stem, parts in per_mod.items() if parts}
		return r
	# 2026-12-25 "Eliminate ModuleSubgraphCache global invalidation traps and TestDurationRatchet baseline poisoning": https://github.com/dmitry-ai/harness/issues/914
	# @used-by :meth:`ModuleSubgraphCache.__aspect_digests_by_module()`
	@staticmethod
	def __aspect_entry(asp: str, sym_hashes: dict[str, str], cfg_hashes: dict[str, str], unindexed: dict[str, str], repo_root: Path) -> str:
		dig = ModuleSubgraphCache.__resolve_aspect_digest(asp, sym_hashes, cfg_hashes, repo_root)
		sfx = unindexed.get(asp[4:].split('::', 1)[0], '') if asp.startswith('sym:') else ''
		return f'{asp}={dig}:{sfx}'
	# @used-by :meth:`ModuleSubgraphCache.__scan_workspace()`
	@staticmethod
	def __build_mod_map(py_files: list[tuple[str, Path]]) -> dict[str, str]:
		return {key: rel for rel, _fp in py_files for key in ModuleSubgraphCache.__mod_keys(rel)}
	# @used-by :meth:`ModuleSubgraphCache.__compute_module_key()`
	@staticmethod
	def __closure_digest(start_rel: str, file_shas: dict[str, str], edges: dict[str, tuple[str, ...]], memo: dict[str, str]) -> str:
		if start_rel not in memo:
			seen, stack, empty = ({start_rel}, [start_rel], '')
			while stack:
				for nxt in edges.get(stack.pop(), ()):
					if nxt not in seen:
						seen.add(nxt)
						stack.append(nxt)
			memo[start_rel] = ModuleSubgraphCache.__sha('\n'.join((f'{k}={file_shas.get(k, empty)}' for k in sorted(seen))))
		return memo[start_rel]
	# @used-by :meth:`ModuleSubgraphCache.__analyze_source()`
	@staticmethod
	def __collect_defs(body: list[ast.stmt], rel: str, prefix: str, sym_parts: dict[str, list[str]], mod_parts: list[str]) -> None:
		for node in body:
			if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
				sym_parts.setdefault(f'{rel}::{prefix}{node.name}', []).append(ast.dump(node, include_attributes=False))
			elif isinstance(node, ast.ClassDef):
				hdr = ast.ClassDef(name=node.name, bases=node.bases, keywords=node.keywords, body=[], decorator_list=node.decorator_list, type_params=getattr(node, 'type_params', []))
				mod_parts.append(ast.dump(hdr, include_attributes=False))
				ModuleSubgraphCache.__collect_defs(node.body, rel, f'{prefix}{node.name}.', sym_parts, mod_parts)
			else:
				mod_parts.append(ast.dump(node, include_attributes=False))
	# 2026-12-25 "Eliminate ModuleSubgraphCache global invalidation traps and TestDurationRatchet baseline poisoning": https://github.com/dmitry-ai/harness/issues/914
	# @used-by :meth:`ModuleSubgraphCache.__scan_workspace()`
	@staticmethod
	def __collect_files(repo_root: Path, tests_dir: Path) -> list[tuple[str, Path]]:
		out: dict[str, Path] = {}
		for base, pfx in ((repo_root / 'scripts', 'scripts'), (tests_dir, 'tests')):
			for fp in (sorted(base.rglob('*.py')) if base.is_dir() else ()):
				if ModuleSubgraphCache.__is_trackable_file(fp, py_only=True):
					out.setdefault(fp.relative_to(repo_root).as_posix() if fp.is_relative_to(repo_root) else f'{pfx}/{fp.relative_to(base).as_posix()}', fp)
		return list(out.items())
	# 2026-12-25 "Eliminate ModuleSubgraphCache global invalidation traps and TestDurationRatchet baseline poisoning": https://github.com/dmitry-ai/harness/issues/914
	# @used-by :meth:`ModuleSubgraphCache.__global_runner_sha()`
	@staticmethod
	def __collect_non_py_hashes(repo_root: Path, tests_dir: Path) -> list[str]:
		files = sorted(tests_dir.rglob('*')) if tests_dir.is_dir() else ()
		rt = [f'rt:{rel}={AstSymbolHasher.hash_config_bytes(fp.read_bytes())}' for rel, fp in AstSymbolHasher.iter_runtime_script_assets(repo_root)]
		return [*rt, *(f'asset:tests/{fp.relative_to(tests_dir).as_posix()}={AstSymbolHasher.hash_config_bytes(fp.read_bytes())}' for fp in files if ModuleSubgraphCache.__is_trackable_file(fp, py_only=False))]
	# 2026-12-25 "Eliminate ModuleSubgraphCache global invalidation traps and TestDurationRatchet baseline poisoning": https://github.com/dmitry-ai/harness/issues/914
	# @used-by :meth:`ModuleSubgraphCache.partition_modules()`
	@staticmethod
	def __compute_module_key(rel: str, asp_dig: str | None, glob_sha: str, file_shas: dict[str, str], edges: dict[str, tuple[str, ...]], memo: dict[str, str]) -> str | None:
		return ModuleSubgraphCache.__sha(f'{glob_sha}\n{ModuleSubgraphCache.__closure_digest(rel, file_shas, edges, memo)}\n{asp_dig}') if None is not asp_dig and rel in file_shas else None
	# @used-by :meth:`ModuleSubgraphCache.__aspect_digests_by_module()`
	@staticmethod
	def __decode_entry_stems(val: Any, pool_stems: list[str]) -> set[str]:
		if isinstance(val, str):
			r = {pool_stems[idx] for tok in val.split(',') for idx in ModuleSubgraphCache.__span_range(tok.strip(), len(pool_stems))}
		elif isinstance(val, list):
			r = {s for it in val if (s := (pool_stems[it] if int is type(it) and 0 <= it < len(pool_stems) else Path(str(it or '').split('::', 1)[0]).stem))}
		else:
			r = set()
		return r
	# @used-by :meth:`ModuleSubgraphCache.__save_disk_ast_cache()`
	# @used-by :meth:`ModuleSubgraphCache.record_passed()`
	@staticmethod
	def __ensure_parent_excluded(parent: Path) -> None:
		if 'test-impact' == parent.name and ((not parent.is_dir()) or (not any(parent.iterdir()))):
			try:
				WorktreeExcludeManager(parent).ensure()
			except (OSError, RuntimeError, ValueError):
				pass
	# @used-by :meth:`ModuleSubgraphCache.__analyze_source()`
	@staticmethod
	def __extract_import_candidates(tree: ast.AST, rel_posix: str) -> tuple[str, ...]:
		raw_sub = rel_posix[8:] if rel_posix.startswith('scripts/') else (rel_posix[6:] if rel_posix.startswith('tests/') else rel_posix)
		cur_pkg, cands = ([p for p in Path(raw_sub).parts[:-1] if p], [])
		for node in ast.walk(tree):
			if isinstance(node, ast.Import):
				cands.extend((a.name for a in node.names if a.name))
			elif isinstance(node, ast.ImportFrom):
				cands.extend(ModuleSubgraphCache.__import_from_targets(node, cur_pkg))
		return tuple(dict.fromkeys(cands))
	# 2026-12-25 "Eliminate ModuleSubgraphCache global invalidation traps and TestDurationRatchet baseline poisoning": https://github.com/dmitry-ai/harness/issues/914
	# @used-by :meth:`ModuleSubgraphCache.__global_runner_sha()`
	@staticmethod
	def __global_py_parts(file_shas: dict[str, str]) -> list[str]:
		return [f'pyfile:{rel}={sha}' for rel, sha in sorted(file_shas.items()) if rel.startswith('scripts/Df/Harness/TestRunner/') or (rel.startswith('tests/') and 'conftest.py' == Path(rel).name)]
	# 2026-12-25 "Eliminate ModuleSubgraphCache global invalidation traps and TestDurationRatchet baseline poisoning": https://github.com/dmitry-ai/harness/issues/914
	# @used-by :meth:`ModuleSubgraphCache.partition_modules()`
	@staticmethod
	def __global_runner_sha(repo_root: Path, tests_dir: Path, file_shas: dict[str, str], cfg_hashes: dict[str, str]) -> str:
		cfgs = [f'cfg:{n}={cfg_hashes[n] if n in cfg_hashes else (AstSymbolHasher.hash_config_bytes(fp.read_bytes()) if (fp := (repo_root / n)).is_file() else '<missing>')}' for n in ModuleSubgraphCache.__ROOT_CONFIGS]
		parts = [f'py:{sys.version_info[0]}.{sys.version_info[1]}', *cfgs, *ModuleSubgraphCache.__global_py_parts(file_shas), *ModuleSubgraphCache.__collect_non_py_hashes(repo_root, tests_dir)]
		return ModuleSubgraphCache.__sha('\n'.join(parts))
	# @used-by :meth:`ModuleSubgraphCache.__extract_import_candidates()`
	@staticmethod
	def __import_from_targets(node: ast.ImportFrom, cur_pkg: list[str]) -> list[str]:
		anchor = cur_pkg[:max(0, len(cur_pkg) - node.level + 1)] if 0 < node.level else []
		base = '.'.join([*anchor, *(node.module.split('.') if node.module else ())]) if 0 < node.level else str(node.module or '')
		subs = [a.name for a in node.names if a.name and '*' != a.name]
		return [base, *(f'{base}.{n}' for n in subs)] if base else subs
	# 2026-12-25 "Eliminate ModuleSubgraphCache global invalidation traps and TestDurationRatchet baseline poisoning": https://github.com/dmitry-ai/harness/issues/914
	# @used-by :meth:`ModuleSubgraphCache.__collect_files()`
	# @used-by :meth:`ModuleSubgraphCache.__collect_non_py_hashes()`
	@staticmethod
	def __is_trackable_file(fp: Path, *, py_only: bool) -> bool:
		return fp.is_file() and (py_only or '.py' != fp.suffix.lower()) and (not any((p in ModuleSubgraphCache.__SKIP_PARTS for p in fp.parts)))
	# @used-by :meth:`ModuleSubgraphCache.__scan_workspace()`
	# @used-by :meth:`ModuleSubgraphCache.count_test_defs()`
	@staticmethod
	def __load_disk_ast_cache(ast_cache_path: Path | None) -> dict[str, dict[str, Any]]:
		raw = ModuleSubgraphCache.__read_json_dict(ast_cache_path)
		return {str(k): v for k, v in raw['files'].items() if isinstance(v, dict)} if 1 == raw.get('schema_version') and isinstance(raw.get('files'), dict) else {}
	# @used-by :meth:`ModuleSubgraphCache.__build_mod_map()`
	@staticmethod
	def __mod_keys(rel: str) -> tuple[str, ...]:
		pfx = 'scripts' if rel.startswith('scripts/') else ('tests' if rel.startswith('tests/') else '')
		sub = rel[len(pfx) + 1:-3] if pfx and rel.endswith('.py') else ''
		mod = '' if sub in ('', '__init__') else (sub[:-9] if sub.endswith('/__init__') else sub).replace('/', '.')
		return ((f'{pfx}.{mod}', mod) if mod else (pfx,)) if (pfx and rel.endswith('.py')) else ()
	# @used-by :meth:`ModuleSubgraphCache.__scan_workspace()`
	# @used-by :meth:`ModuleSubgraphCache.count_test_defs()`
	@staticmethod
	def __parse_file_cached(fp: Path, rel_posix: str, disk_files: dict[str, dict[str, Any]]) -> tuple[tuple[str, dict[str, str], tuple[str, ...], int], str, bool]:
		raw = fp.read_bytes() if fp.is_file() else b''
		raw_sha = hashlib.sha256(raw).hexdigest()
		ck = f'{rel_posix}:{raw_sha}'
		hit, dirty = (ModuleSubgraphCache.__PARSE_CACHE.get(ck), False)
		if None is hit:
			d_ent = disk_files.get(rel_posix)
			if isinstance(d_ent, dict) and d_ent.get('raw') == raw_sha and isinstance(d_ent.get('syms'), dict) and isinstance(d_ent.get('imps'), list):
				hit = (str(d_ent.get('ast') or raw_sha), {str(k): str(v) for k, v in d_ent['syms'].items()}, tuple((str(x) for x in d_ent['imps'])), int(d_ent.get('tests') or 0))
			else:
				hit, dirty = (ModuleSubgraphCache.__analyze_source(raw.decode('utf-8', errors='replace'), rel_posix, raw_sha), True)
			if 4096 <= len(ModuleSubgraphCache.__PARSE_CACHE):
				ModuleSubgraphCache.__PARSE_CACHE.clear()
			ModuleSubgraphCache.__PARSE_CACHE[ck] = hit
		return (hit, raw_sha, dirty)
	# 2026-12-25 "Eliminate ModuleSubgraphCache global invalidation traps and TestDurationRatchet baseline poisoning": https://github.com/dmitry-ai/harness/issues/914
	# @used-by :meth:`ModuleSubgraphCache.__load_disk_ast_cache()`
	# @used-by :meth:`ModuleSubgraphCache.load()`
	# @used-by :meth:`ModuleSubgraphCache.record_passed()`
	@staticmethod
	def __read_json_dict(path: Path | None) -> dict[str, Any]:
		r: dict[str, Any] = {}
		if None is not path and path.is_file():
			try:
				raw = json.loads(path.read_text(encoding='utf-8'))
				r = raw if isinstance(raw, dict) else {}
			except (OSError, ValueError):
				r = {}
		return r
	# @used-by :meth:`ModuleSubgraphCache.partition_modules()`
	@staticmethod
	def __rel_for_mod(mod: Path, repo_root: Path, tests_dir: Path) -> str:
		mp = mod.resolve()
		return mp.relative_to(repo_root).as_posix() if mp.is_relative_to(repo_root) else (f'tests/{mp.relative_to(tests_dir).as_posix()}' if mp.is_relative_to(tests_dir) else f'tests/{mp.name}')
	# @used-by :meth:`ModuleSubgraphCache.__aspect_entry()`
	@staticmethod
	def __resolve_aspect_digest(aspect: str, sym_hashes: dict[str, str], cfg_hashes: dict[str, str], repo_root: Path) -> str:
		if aspect.startswith(('cfg:', 'sym:')):
			r = (cfg_hashes if aspect.startswith('cfg:') else sym_hashes).get(aspect[4:], '<missing>')
		else:
			r = (AstSymbolHasher.hash_config_bytes(fp.read_bytes()) if (fp := (repo_root / aspect[5:])).is_file() else '<missing>') if aspect.startswith('file:') else '<unknown>'
		return r
	# @used-by :meth:`ModuleSubgraphCache.__scan_workspace()`
	@staticmethod
	def __resolve_edges(raw_imports: dict[str, tuple[str, ...]], mod_map: dict[str, str]) -> dict[str, tuple[str, ...]]:
		edges: dict[str, tuple[str, ...]] = {}
		for rel, cands in raw_imports.items():
			targets: set[str] = set()
			for cand in cands:
				parts = [p for p in cand.split('.') if p]
				best_k = next((k for k in range(len(parts), 0, -1) if '.'.join(parts[:k]) in mod_map), 0)
				targets.update((hit for idx in range(1, best_k + 1) if None is not (hit := mod_map.get('.'.join(parts[:idx]))) and hit != rel))
			edges[rel] = tuple(sorted(targets))
		return edges
	# @used-by :meth:`ModuleSubgraphCache.__scan_workspace()`
	@staticmethod
	def __save_disk_ast_cache(ast_cache_path: Path | None, next_disk: dict[str, dict[str, Any]]) -> None:
		if None is not ast_cache_path and ModuleSubgraphCache.can_persist(ast_cache_path):
			try:
				ModuleSubgraphCache.__ensure_parent_excluded(ast_cache_path.parent)
				ast_cache_path.parent.mkdir(parents=True, exist_ok=True)
				replace_bytes(ast_cache_path, json.dumps({'files': next_disk, 'schema_version': 1}, ensure_ascii=False, separators=(',', ':'), sort_keys=True).encode('utf-8'))
			except OSError:
				pass
	# @used-by :meth:`ModuleSubgraphCache.partition_modules()`
	@staticmethod
	def __scan_workspace(repo_root: Path, tests_dir: Path, ast_cache_path: Path | None) -> tuple[dict[str, str], dict[str, str], dict[str, tuple[str, ...]], dict[str, str]]:
		py_files = ModuleSubgraphCache.__collect_files(repo_root, tests_dir)
		disk_in = ModuleSubgraphCache.__load_disk_ast_cache(ast_cache_path)
		file_shas, sym_hashes, raw_imports, next_disk, any_dirty = ({}, {}, {}, {}, False)
		for rel, fp in py_files:
			(ast_sha, sym_map, imps, t_cnt), raw_sha, dirty = ModuleSubgraphCache.__parse_file_cached(fp, rel, disk_in)
			any_dirty = any_dirty or dirty
			file_shas[rel], raw_imports[rel] = (ast_sha, imps)
			next_disk[rel] = {'ast': ast_sha, 'imps': list(imps), 'raw': raw_sha, 'syms': sym_map, 'tests': t_cnt}
			if rel.startswith('scripts/'):
				sym_hashes.update(sym_map)
		if any_dirty or len(next_disk) != len(disk_in):
			ModuleSubgraphCache.__save_disk_ast_cache(ast_cache_path, next_disk)
		cfg_hashes = {rel: AstSymbolHasher.hash_config_bytes(fp.read_bytes()) for rel, fp in AstSymbolHasher.iter_tracked_config_files(repo_root)}
		return (file_shas, sym_hashes, ModuleSubgraphCache.__resolve_edges(raw_imports, ModuleSubgraphCache.__build_mod_map(py_files)), cfg_hashes)
	# @used-by :meth:`ModuleSubgraphCache.__analyze_source()`
	# @used-by :meth:`ModuleSubgraphCache.__aspect_digests_by_module()`
	# @used-by :meth:`ModuleSubgraphCache.__closure_digest()`
	# @used-by :meth:`ModuleSubgraphCache.__compute_module_key()`
	# @used-by :meth:`ModuleSubgraphCache.__global_runner_sha()`
	# @used-by :meth:`ModuleSubgraphCache.__unindexed_file_digests()`
	@staticmethod
	def __sha(text: str) -> str:
		return hashlib.sha256(text.encode('utf-8')).hexdigest()
	# @used-by :meth:`ModuleSubgraphCache.__decode_entry_stems()`
	@staticmethod
	def __span_range(tok: str, count: int) -> range:
		lo_s, sep, hi_s = tok.partition('-')
		ok = bool(tok) and lo_s.isdigit() and ((not sep) or hi_s.isdigit())
		lo, hi = ((int(lo_s), int(hi_s) if sep else int(lo_s)) if ok else (-1, -1))
		return range(lo, hi + 1) if ok and 0 <= lo <= hi < count else range(0)
	# 2026-12-25 "Eliminate ModuleSubgraphCache global invalidation traps and TestDurationRatchet baseline poisoning": https://github.com/dmitry-ai/harness/issues/914
	# @used-by :meth:`ModuleSubgraphCache.__aspect_digests_by_module()`
	@staticmethod
	def __unindexed_file_digests(sym_hashes: dict[str, str], table: dict[str, Any]) -> dict[str, str]:
		by_file: dict[str, list[str]] = {}
		for sym_k, sha in sorted(sym_hashes.items()):
			if f'sym:{sym_k}' not in table:
				by_file.setdefault(sym_k.split('::', 1)[0], []).append(f'{sym_k}={sha}')
		return {rel: ModuleSubgraphCache.__sha('\n'.join(parts)) for rel, parts in by_file.items()}
	# @used-by :meth:`Df.Harness.TestRunner.SuiteRunner.SuiteRunner.__persist_suite_cache()`
	# @used-by :meth:`ModuleSubgraphCache.__save_disk_ast_cache()`
	@staticmethod
	def can_persist(cache_path: Path) -> bool:
		return cache_path.parent.is_dir() or cache_path.parent.parent.is_dir()
	# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.__run_cached_or_full_anchor()`
	# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.__run_recorded_anchor()`
	# @used-by :meth:`Df.Harness.TestRunner.SuiteRunner.SuiteRunner.__all_cached_report()`
	@staticmethod
	def count_test_defs(modules: Sequence[Path], *, cache_path: Path | None=None) -> int:
		disk_in = ModuleSubgraphCache.__load_disk_ast_cache((cache_path.parent / ModuleSubgraphCache.AST_CACHE_FILENAME) if None is not cache_path else None)
		return max(len(modules), sum((max(1, ModuleSubgraphCache.__parse_file_cached(m, f'tests/{m.name}', disk_in)[0][3]) for m in modules)))
	# @used-by :meth:`Df.Harness.TestRunner.SuiteRunner.SuiteRunner.__resolve_storage_paths()`
	# @used-by :meth:`ModuleSubgraphCache.partition_modules()`
	# @used-by :meth:`test_test_impact_index_isolation_and_packing.TestImpactIndexIsolationAndPackingTests.test_05_module_subgraph_cache_skips_unchanged_in_full_anchor_and_invalidates_precisely()`
	@staticmethod
	def default_path(project_root: Path | None=None) -> Path:
		return project_paths(PRIMARY if None is project_root else project_root).data_dir / 'test-impact' / 'module-verify-cache.json'
	# @used-by :meth:`ModuleSubgraphCache.partition_modules()`
	@staticmethod
	def load(path: Path) -> dict[str, str]:
		raw = ModuleSubgraphCache.__read_json_dict(path)
		return {str(k): str(v['key']) for k, v in raw['entries'].items() if isinstance(v, dict) and isinstance(v.get('key'), str)} if ModuleSubgraphCache.SCHEMA_VERSION == raw.get('schema_version') and isinstance(raw.get('entries'), dict) else {}
	# 2026-12-25 "Eliminate ModuleSubgraphCache global invalidation traps and TestDurationRatchet baseline poisoning": https://github.com/dmitry-ai/harness/issues/914
	# @used-by :func:`test_test_impact_index_isolation_and_packing._assert_drift_incremental_refresh()`
	# @used-by :func:`test_test_impact_index_isolation_and_packing._assert_f8_f9_unmapped_guards()`
	# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.__finalize_recorded_anchor()`
	# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.__run_cached_or_full_anchor()`
	# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.__run_recorded_anchor()`
	# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.__run_uncached_anchor()`
	# @used-by :meth:`Df.Harness.TestRunner.SuiteRunner.SuiteRunner.__partition_for_suite()`
	# @used-by :meth:`Df.Harness.TestRunner.SuiteRunner.SuiteRunner.__persist_suite_cache()`
	# @used-by :meth:`test_test_impact_index_isolation_and_packing.TestImpactIndexIsolationAndPackingTests.test_05_module_subgraph_cache_skips_unchanged_in_full_anchor_and_invalidates_precisely()`
	@staticmethod
	def partition_modules(repo_root: Path, tests_dir: Path, modules: Sequence[Path], *, index_path: Path | None=None, index_data: dict[str, Any] | None=None, cache_path: Path | None=None) -> tuple[list[Path], dict[str, str], int]:
		root, tdir = (Path(repo_root).resolve(), Path(tests_dir).resolve())
		eff_cache = cache_path if None is not cache_path else ModuleSubgraphCache.default_path(root)
		idx = index_data if None is not index_data else TestImpactIndex.load(index_path or TestImpactIndex.default_path(root))
		saved = ModuleSubgraphCache.load(eff_cache)
		file_shas, sym_hashes, edges, cfg_hashes = ModuleSubgraphCache.__scan_workspace(root, tdir, eff_cache.parent / ModuleSubgraphCache.AST_CACHE_FILENAME)
		glob_sha = ModuleSubgraphCache.__global_runner_sha(root, tdir, file_shas, cfg_hashes)
		asp_by_mod = ModuleSubgraphCache.__aspect_digests_by_module(idx, sym_hashes, cfg_hashes, root)
		memo, uncached, computed, hits = ({}, [], {}, 0)
		for mod in modules:
			key = ModuleSubgraphCache.__compute_module_key(ModuleSubgraphCache.__rel_for_mod(mod, root, tdir), asp_by_mod.get(mod.stem), glob_sha, file_shas, edges, memo)
			if None is key:
				uncached.append(mod)
			else:
				computed[mod.stem] = key
				if saved.get(mod.stem) != key:
					uncached.append(mod)
				else:
					hits += 1
		return (uncached, computed, hits)
	# @used-by :func:`test_test_impact_index_isolation_and_packing._assert_drift_incremental_refresh()`
	# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.run_suite()`
	# @used-by :meth:`Df.Harness.TestRunner.SuiteRunner.SuiteRunner.__persist_suite_cache()`
	# @used-by :meth:`test_test_impact_index_isolation_and_packing.TestImpactIndexIsolationAndPackingTests.test_05_module_subgraph_cache_skips_unchanged_in_full_anchor_and_invalidates_precisely()`
	@staticmethod
	def record_passed(cache_path: Path, passed_stems: Iterable[str], computed_keys: dict[str, str]) -> Path:
		raw, now_iso = (ModuleSubgraphCache.__read_json_dict(cache_path), datetime.now(timezone.utc).isoformat())
		raw_ent = raw.get('entries') if ModuleSubgraphCache.SCHEMA_VERSION == raw.get('schema_version') and isinstance(raw.get('entries'), dict) else {}
		existing_entries = {str(k): {'key': str(v['key']), 'verified_at': str(v.get('verified_at') or '')} for k, v in raw_ent.items() if isinstance(v, dict) and isinstance(v.get('key'), str)}
		for stem in passed_stems:
			if None is not (key := computed_keys.get(str(stem))):
				existing_entries[str(stem)] = {'key': key, 'verified_at': now_iso}
		ModuleSubgraphCache.__ensure_parent_excluded(cache_path.parent)
		cache_path.parent.mkdir(parents=True, exist_ok=True)
		replace_bytes(cache_path, (json.dumps({'entries': existing_entries, 'schema_version': ModuleSubgraphCache.SCHEMA_VERSION, 'updated_at': now_iso}, ensure_ascii=False, indent='\t', sort_keys=True) + '\n').encode('utf-8'))
		return cache_path
