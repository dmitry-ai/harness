# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
# 2026-12-26 "Replace per-file git show loops with batch cat-file blob reader": https://github.com/dmitry-ai/harness/issues/947
from Df.Core.Git.GitBatchBlobReader import GitBatchBlobReader
from Df.Core.lib.git import df_git_read_text
import ast
import builtins
# 2026-12-26 "Replace per-file git show loops with batch cat-file blob reader": https://github.com/dmitry-ai/harness/issues/947
import importlib.util
import symtable
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
class PythonIntegrity:
	# 2026-11-28 "Allow Python 3.15 PEP 649 annotation globals in PythonIntegrity": https://github.com/dmitry-ai/harness/issues/432
	__BUILTIN_NAMES = frozenset(dir(builtins)) | frozenset({'__all__', '__annotate__', '__annotate_func__', '__annotations__', '__builtins__', '__cached__', '__class__', '__conditional_annotations__', '__doc__', '__file__', '__loader__', '__module__', '__name__', '__package__', '__path__', '__qualname__', '__spec__', '__warningregistry__'})
	__SKIP_PARTS = frozenset({'.git', '__pycache__', 'node_modules', '\ua616', '\ua66e'})
	# 2026-12-27
	# "Unify code4.func_params policy enforcement across Python gates and Tier-0 preflight":
	# https://github.com/dmitry-ai/harness/issues/1074
	# @used-by :meth:`PythonIntegrity.verify_touched()`
	# @used-by :meth:`PythonIntegrity.verify_worktree()`
	@staticmethod
	def __code_size_flags(repo: Path, policy: Any=None) -> tuple[bool, bool]:
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		pol = policy if None is not policy else StageAdapter.resolve_live_policy(repo)
		size_waived = pol.grants_aspect('gate.code_size', 'code_file')
		return (not size_waived, not (size_waived or pol.grants_aspect('code4.func_params', 'code_file')))
	# @used-by :meth:`PythonIntegrity.__defined_in_source()`
	# @used-by :meth:`PythonIntegrity.__undefined_in_source()`
	# @used-by :meth:`PythonIntegrity.check()`
	@staticmethod
	def __collect_defined_globals(tree: ast.AST, top_table: symtable.SymbolTable) -> set[str]:
		defined = set(PythonIntegrity.__BUILTIN_NAMES)
		for sym in top_table.get_symbols():
			if sym.is_assigned() or sym.is_imported() or sym.is_namespace() or sym.is_parameter() or sym.is_annotated():
				defined.add(sym.get_name())
		for node in ast.walk(tree):
			if isinstance(node, ast.Global):
				defined.update(node.names)
		for node in PythonIntegrity.__iter_module_level_imports(tree):
			for alias in node.names:
				if '*' != alias.name:
					defined.add(alias.asname or alias.name.split('.')[0])
		return defined
	# @used-by :meth:`PythonIntegrity.__undefined_in_source()`
	# @used-by :meth:`PythonIntegrity.check()`
	@staticmethod
	def __collect_undefined_globals(table: symtable.SymbolTable, defined: set[str], out: set[str]) -> None:
		for sym in table.get_symbols():
			if sym.is_referenced() and sym.is_global() and (not sym.is_local()) and (sym.get_name() not in defined):
				out.add(sym.get_name())
		for child in table.get_children():
			PythonIntegrity.__collect_undefined_globals(child, defined, out)
	# 2026-12-27 "Harden PreTool edit_file size checks and static AST meta-gates": https://github.com/dmitry-ai/harness/issues/1043
	# @used-by :meth:`PythonIntegrity.__filter_undefined()`
	@staticmethod
	def __defined_in_source(label: str, source: str | None) -> set[str]:
		r: set[str] = set()
		if None is not source:
			try:
				tree = ast.parse(source, filename=label)
				top_table = symtable.symtable(source, label, 'exec')
			except (SyntaxError, ValueError):
				tree, top_table = (None, None)
			if None is not tree and None is not top_table:
				r = PythonIntegrity.__collect_defined_globals(tree, top_table)
		return r
	# 2026-12-27 "Harden PreTool edit_file size checks and static AST meta-gates": https://github.com/dmitry-ai/harness/issues/1043
	# @used-by :meth:`PythonIntegrity.check()`
	@staticmethod
	def __filter_undefined(rel_label: str, undef: set[str], baseline_source: str | None, prior_source: str | None) -> set[str]:
		r = set(undef)
		if r and None is not baseline_source:
			r -= PythonIntegrity.__undefined_in_source(rel_label, baseline_source)
		if r and None is not prior_source:
			r -= PythonIntegrity.__defined_in_source(rel_label, prior_source) | PythonIntegrity.__undefined_in_source(rel_label, prior_source)
		return r
	# @used-by :meth:`PythonIntegrity.__undefined_in_source()`
	# @used-by :meth:`PythonIntegrity.check()`
	@staticmethod
	def __has_wildcard_import(tree: ast.AST) -> bool:
		return any((isinstance(node, ast.ImportFrom) and any(('*' == a.name for a in node.names)) for node in PythonIntegrity.__iter_module_level_imports(tree)))
	# @used-by :meth:`PythonIntegrity.__collect_defined_globals()`
	# @used-by :meth:`PythonIntegrity.__has_wildcard_import()`
	@staticmethod
	def __iter_module_level_imports(node: ast.AST) -> list[ast.Import | ast.ImportFrom]:
		out: list[ast.Import | ast.ImportFrom] = []
		for child in ast.iter_child_nodes(node):
			if isinstance(child, (ast.Import, ast.ImportFrom)):
				out.append(child)
			elif isinstance(child, (ast.If, ast.Try, ast.With, ast.AsyncWith)) or (hasattr(ast, 'TryStar') and isinstance(child, ast.TryStar)):
				out.extend(PythonIntegrity.__iter_module_level_imports(child))
		return out
	# 2026-12-27 "Harden PreTool edit_file size checks and static AST meta-gates": https://github.com/dmitry-ai/harness/issues/1043
	# @used-by :meth:`PythonIntegrity.__filter_undefined()`
	@staticmethod
	def __undefined_in_source(label: str, source: str | None) -> set[str]:
		r: set[str] = set()
		if None is not source:
			try:
				tree = ast.parse(source, filename=label)
				top_table = symtable.symtable(source, label, 'exec')
			except (SyntaxError, ValueError):
				tree, top_table = (None, None)
			if None is not tree and None is not top_table and (not PythonIntegrity.__has_wildcard_import(tree)):
				defined = PythonIntegrity.__collect_defined_globals(tree, top_table)
				PythonIntegrity.__collect_undefined_globals(top_table, defined, r)
		return r
	# @used-by :func:`agent_tools.python_integrity.check_python_integrity()`
	# @used-by :meth:`Df.Harness.Gate.CodeSizePreToolGate.CodeSizePreToolGate.__evaluate_content()`
	# @used-by :meth:`Df.Harness.Gate.CodeSizeStagedGate.CodeSizeStagedGate.verify()`
	# @used-by :meth:`PythonIntegrity.verify_directory()`
	# @used-by :meth:`PythonIntegrity.verify_file()`
	# @used-by tests/21–40/21.py::T21::t13
	@staticmethod
	def check(path: str | Path, source: str, *, baseline_source: str | None=None, prior_source: str | None=None) -> list[str]:
		rel_label = Path(path).as_posix()
		text = source or ''
		errs: list[str] = []
		try:
			tree = ast.parse(text, filename=rel_label)
			compile(tree, rel_label, 'exec')
			top_table = symtable.symtable(text, rel_label, 'exec')
		except (SyntaxError, ValueError) as exc:
			errs.append(f'CODE-4: Python syntax/compile error in {rel_label}: {exc}')
		else:
			if not PythonIntegrity.__has_wildcard_import(tree):
				defined = PythonIntegrity.__collect_defined_globals(tree, top_table)
				undef: set[str] = set()
				PythonIntegrity.__collect_undefined_globals(top_table, defined, undef)
				# 2026-12-27 "Harden PreTool edit_file size checks and static AST meta-gates": https://github.com/dmitry-ai/harness/issues/1043
				if (rem := PythonIntegrity.__filter_undefined(rel_label, undef, baseline_source, prior_source)):
					errs.append(f"CODE-4: Undefined global symbol(s) in {rel_label}: {', '.join(sorted(rem)[:8])}")
		return errs
	# @used-by :func:`agent_tools.python_integrity.verify_directory_python_integrity()`
	@staticmethod
	def verify_directory(root_dir: Path) -> list[str]:
		base = Path(root_dir).resolve()
		errs: list[str] = []
		for pyf in sorted(base.rglob('*.py')):
			rel_parts = pyf.relative_to(base).parts
			if any((p in PythonIntegrity.__SKIP_PARTS for p in rel_parts)):
				continue
			rel = Path(*rel_parts).as_posix()
			errs.extend(PythonIntegrity.check(rel, pyf.read_text(encoding='utf-8', errors='replace')))
		return errs
	# @used-by :func:`agent_tools.python_integrity.verify_python_file_integrity()`
	# @used-by :meth:`PythonIntegrity.verify_touched()`
	# @used-by :meth:`PythonIntegrity.verify_worktree()`
	# @used-by tests/1–20/6.py::T6::t7
	@staticmethod
	def verify_file(path: Path, *, rel_label: str | None=None) -> list[str]:
		fpath = Path(path).resolve()
		label = rel_label if None is not rel_label else fpath.as_posix()
		# 2026-12-26 "Replace per-file git show loops with batch cat-file blob reader": https://github.com/dmitry-ai/harness/issues/947
		try:
			text = importlib.util.decode_source(fpath.read_bytes())
		except (OSError, SyntaxError, UnicodeDecodeError, ValueError) as exc:
			r = [f'CODE-4: Python syntax/compile error in {label}: {exc}']
		else:
			r = PythonIntegrity.check(label, text)
		return r
	# 2026-12-27
	# "Unify code4.func_params policy enforcement across Python gates and Tier-0 preflight":
	# https://github.com/dmitry-ai/harness/issues/1074
	# @used-by :func:`agent_tools.python_integrity.verify_touched_python_files()`
	# @used-by tests/81–100/89.py::T89::t4
	@staticmethod
	def verify_touched(repo_root: Path, rel_paths: list[str] | set[str], *, policy: Any=None) -> list[str]:
		from Df.Harness.Gate.CodeSizeChecker import CodeSizeChecker
		from Df.Harness.Tdd.Enforcement import Enforcement
		repo = Path(repo_root).resolve()
		chk_size, chk_params = PythonIntegrity.__code_size_flags(repo, policy)
		# 2026-12-26 "Replace per-file git show loops with batch cat-file blob reader": https://github.com/dmitry-ai/harness/issues/947
		py_rels = [rel for rel in sorted(rel_paths or ()) if rel.lower().endswith('.py') and (not rel.casefold().startswith(('\ua616/', '\ua66e/', '.git/')))]
		Enforcement.prewarm_staged(repo, py_rels, use_index=False)
		errs: list[str] = []
		for rel in py_rels:
			fpath = repo / rel
			if fpath.is_file():
				errs.extend(PythonIntegrity.verify_file(fpath, rel_label=rel))
				errs.extend(CodeSizeChecker(rel, fpath.read_text(encoding='utf-8', errors='replace'), baseline_source=Enforcement.git_head_text(repo, rel)).check(check_size=chk_size, check_params=chk_params))
		return errs
	# 2026-12-27
	# "Unify code4.func_params policy enforcement across Python gates and Tier-0 preflight":
	# https://github.com/dmitry-ai/harness/issues/1074
	# @used-by :func:`agent_tools.python_integrity.verify_worktree_python_changes()`
	# @used-by tests/1–20/19.py::T19::t4
	# @used-by tests/1–20/6.py::T6::t4
	# @used-by tests/81–100/89.py::T89::t4
	@staticmethod
	def verify_worktree(wt_path: Path, target_branch: str, *, policy: Any=None) -> list[str]:
		from Df.Harness.Gate.CodeSizeChecker import CodeSizeChecker
		wt = Path(wt_path).resolve()
		chk_size, chk_params = PythonIntegrity.__code_size_flags(wt, policy)
		# 2026-12-26 "Replace per-file git show loops with batch cat-file blob reader": https://github.com/dmitry-ai/harness/issues/947
		raw = df_git_read_text(wt, 'diff', '--name-only', '--diff-filter=ACMR', '-z', f'{target_branch}..HEAD') or ''
		py_rels = sorted({ln.strip() for ln in raw.split('\x00') if ln.strip() and ln.strip().lower().endswith('.py') and (not ln.strip().casefold().startswith(('\ua616/', '\ua66e/', '.git/')))})
		base_map = GitBatchBlobReader.read_batch_text(wt, [f'{target_branch}:{rel}' for rel in py_rels]) if py_rels else {}
		errs: list[str] = []
		for rel in py_rels:
			fpath = wt / rel
			if fpath.is_file():
				errs.extend(PythonIntegrity.verify_file(fpath, rel_label=rel))
				errs.extend(CodeSizeChecker(rel, fpath.read_text(encoding='utf-8', errors='replace'), baseline_source=base_map.get(f'{target_branch}:{rel}')).check(check_size=chk_size, check_params=chk_params))
		return errs
