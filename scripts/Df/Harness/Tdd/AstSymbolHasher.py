# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Implement PEP 669 dynamic test impact recording and atomic index persistence": https://github.com/dmitry-ai/harness/issues/864
from __future__ import annotations
from pathlib import Path
import ast
import hashlib
class AstSymbolHasher:
	__CONFIG_DIRS = ('agents', 'platforms', 'references', 'rules', 'skills')
	__CONFIG_FILES = frozenset({'paths.json', 'pyproject.toml', 'pytest.ini', 'runtime.json'})
	__CONFIG_PREFIXES = tuple((f'{d}/' for d in __CONFIG_DIRS))
	# @used-by :meth:`AstSymbolHasher.hash_source()`
	@staticmethod
	def __collect_defs(body: list[ast.stmt], rel: str, prefix: str, sym_parts: dict[str, list[str]], mod_parts: list[str]) -> None:
		for node in body:
			if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
				sym_parts.setdefault(f'{rel}::{prefix}{node.name}', []).append(ast.dump(node, include_attributes=False))
			elif isinstance(node, ast.ClassDef):
				hdr = ast.ClassDef(name=node.name, bases=node.bases, keywords=node.keywords, body=[], decorator_list=node.decorator_list, type_params=getattr(node, 'type_params', []))
				mod_parts.append(ast.dump(hdr, include_attributes=False))
				AstSymbolHasher.__collect_defs(node.body, rel, f'{prefix}{node.name}.', sym_parts, mod_parts)
			else:
				mod_parts.append(ast.dump(node, include_attributes=False))
	# @used-by :meth:`AstSymbolHasher.hash_source()`
	@staticmethod
	def __sha(text: str) -> str:
		return hashlib.sha256(text.encode('utf-8')).hexdigest()
	# @used-by :meth:`Df.Harness.Tdd.AstDiffImpactSelector.AstDiffImpactSelector.__eval_script_py()`
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_01_ast_symbol_hasher_ignores_comments_and_xref_tags_while_detecting_body_and_module_changes()`
	@staticmethod
	def diff_symbol_maps(before: dict[str, str], after: dict[str, str]) -> set[str]:
		return {k for k in (set(before) | set(after)) if before.get(k) != after.get(k)}
	# @used-by :meth:`Df.Harness.Tdd.ModuleSubgraphCache.ModuleSubgraphCache.__collect_non_py_hashes()`
	# @used-by :meth:`Df.Harness.Tdd.ModuleSubgraphCache.ModuleSubgraphCache.__global_runner_sha()`
	# @used-by :meth:`Df.Harness.Tdd.ModuleSubgraphCache.ModuleSubgraphCache.__resolve_aspect_digest()`
	# @used-by :meth:`Df.Harness.Tdd.ModuleSubgraphCache.ModuleSubgraphCache.__scan_workspace()`
	# @used-by :meth:`Df.Harness.Tdd.TestImpactIndex.TestImpactIndex.__collect_config_hashes()`
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_01_ast_symbol_hasher_ignores_comments_and_xref_tags_while_detecting_body_and_module_changes()`
	@staticmethod
	def hash_config_bytes(data: bytes) -> str:
		return hashlib.sha256(data).hexdigest()
	# @used-by :meth:`Df.Harness.Tdd.TestImpactIndex.TestImpactIndex.__collect_symbol_hashes()`
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_01_ast_symbol_hasher_ignores_comments_and_xref_tags_while_detecting_body_and_module_changes()`
	@staticmethod
	def hash_file(path: Path, rel_posix: str) -> dict[str, str]:
		try:
			src = path.read_text(encoding='utf-8', errors='replace')
		except OSError:
			src = ''
		return AstSymbolHasher.hash_source(src, rel_posix) if src else {}
	# @used-by :meth:`AstSymbolHasher.hash_file()`
	# @used-by :meth:`Df.Harness.Tdd.AstDiffImpactSelector.AstDiffImpactSelector.__eval_script_py()`
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_01_ast_symbol_hasher_ignores_comments_and_xref_tags_while_detecting_body_and_module_changes()`
	@staticmethod
	def hash_source(source: str, rel_posix: str) -> dict[str, str]:
		r: dict[str, str] = {}
		try:
			tree = ast.parse(source)
		except SyntaxError:
			tree = None
		if None is not tree:
			sym_parts, mod_parts = ({}, [])
			AstSymbolHasher.__collect_defs(tree.body, rel_posix, '', sym_parts, mod_parts)
			for key, parts in sym_parts.items():
				r[key] = AstSymbolHasher.__sha('\n'.join(parts))
			if mod_parts:
				r[f'{rel_posix}::<module>'] = AstSymbolHasher.__sha('\n'.join(mod_parts))
		return r
	# @used-by :meth:`Df.Harness.Tdd.AstDiffImpactSelector.AstDiffImpactSelector.__eval_entry()`
	# @used-by :meth:`Df.Harness.Tdd.TestImpactRecorder.TestImpactRecorder.__on_open()`
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_06_direct_callback_and_config_predicate_contracts()`
	@staticmethod
	def is_tracked_config_rel(rel_posix: str) -> bool:
		norm = str(rel_posix or '').replace('\\', '/').lstrip('./')
		return norm in AstSymbolHasher.__CONFIG_FILES or norm.startswith(AstSymbolHasher.__CONFIG_PREFIXES)
	# @used-by :meth:`Df.Harness.Tdd.ModuleSubgraphCache.ModuleSubgraphCache.__scan_workspace()`
	# @used-by :meth:`Df.Harness.Tdd.TestImpactIndex.TestImpactIndex.__collect_config_hashes()`
	@staticmethod
	def iter_tracked_config_files(repo_root: Path) -> list[tuple[str, Path]]:
		out: list[tuple[str, Path]] = []
		for name in sorted(AstSymbolHasher.__CONFIG_FILES):
			fp = repo_root / name
			if fp.is_file():
				out.append((name, fp))
		for dname in AstSymbolHasher.__CONFIG_DIRS:
			sub = repo_root / dname
			if sub.is_dir():
				out.extend(((fp.relative_to(repo_root).as_posix(), fp) for fp in sorted(sub.rglob('*')) if fp.is_file()))
		return out
