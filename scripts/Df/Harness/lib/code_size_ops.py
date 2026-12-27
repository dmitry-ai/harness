# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Extract acyclic code_size_ops and hook_budget_ops with Tier-0 AST manifest": https://github.com/dmitry-ai/harness/issues/612
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
# 2026-12-26 "Enforce Python four-parameter limit and exception taxonomy in CODE-4": https://github.com/dmitry-ai/harness/issues/996
from Df.Harness.lib.code_params_ops import PROD_FUNC_PARAMS_LIMIT, TEST_FUNC_PARAMS_LIMIT, dfh_check_python_params
import ast
import difflib
import functools
import io
import tokenize
PROD_FILE_SLOC_LIMIT = 300
PROD_FUNC_SLOC_LIMIT = 20
PROD_MCCABE_LIMIT = 8
# 2026-12-24 "Enforce 300-SLOC test module budget and decompose top slow test monoliths": https://github.com/dmitry-ai/harness/issues/868
TEST_FILE_SLOC_LIMIT = 300
# 2026-12-26 "Enforce strict method issue-comment placement and 20-SLOC test limit": https://github.com/dmitry-ai/harness/issues/945
TEST_FUNC_SLOC_LIMIT = 20
TEST_MCCABE_LIMIT = 8
_BRANCH_NODES = (ast.If, ast.IfExp, ast.For, ast.AsyncFor, ast.While, ast.ExceptHandler)
_TRIVIAL_TOKENS = frozenset({tokenize.NL, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT, tokenize.COMMENT, tokenize.ENDMARKER, tokenize.ENCODING})
# @used-by :func:`_collect_excluded_lines()`
def _add_override_decorator_lines(node: ast.AST, excluded: set[int]) -> None:
	for dec in getattr(node, 'decorator_list', ()):
		if (isinstance(dec, ast.Name) and 'override' == dec.id) or (isinstance(dec, ast.Attribute) and 'override' == dec.attr and isinstance(dec.value, ast.Name) and 'typing' == dec.value.id):
			excluded.update(range(dec.lineno, (getattr(dec, 'end_lineno', None) or dec.lineno) + 1))
# @used-by :func:`dfh_check_python_size()`
def _check_file_and_semis(rel_label: str, cur: dict[str, Any], base: dict[str, Any] | None, file_lim: int) -> list[str]:
	errs: list[str] = []
	base_sloc = base['file_sloc'] if base else 0
	eff_file = max(file_lim, base_sloc) if base_sloc > file_lim else file_lim
	cur_sloc = cur['file_sloc']
	if cur_sloc > eff_file:
		kind = 'legacy ratchet' if eff_file > file_lim else 'limit'
		errs.append(f'CODE-4: File {rel_label} has {cur_sloc} executable SLOC, exceeding {kind} ({eff_file}); split new logic into a separate module')
	base_semi = len(base['semicolon_lines']) if base else 0
	semis = cur['semicolon_lines']
	if len(semis) > base_semi:
		errs.append(f'CODE-4: Anti-gaming semicolon multi-statement line(s) detected in {rel_label} at line(s) {semis[:5]}; write one statement per line')
	return errs
# @used-by :func:`dfh_check_python_size()`
def _check_function_limits(rel_label: str, cur_funcs: dict[str, Any], base_funcs: dict[str, Any], func_lim: int, mccabe_lim: int) -> list[str]:
	errs: list[str] = []
	for qname, info in cur_funcs.items():
		binfo = base_funcs.get(qname)
		eff_sloc = max(func_lim, binfo['sloc']) if binfo and binfo['sloc'] > func_lim else func_lim
		eff_mc = max(mccabe_lim, binfo['mccabe']) if binfo and binfo['mccabe'] > mccabe_lim else mccabe_lim
		f_sloc, f_mc = (info['sloc'], info['mccabe'])
		if f_sloc > eff_sloc:
			kind = 'legacy ratchet' if eff_sloc > func_lim else 'limit'
			errs.append(f'CODE-4: Function {rel_label}:{qname} has {f_sloc} executable SLOC, exceeding {kind} ({eff_sloc}); decompose into compact helpers')
		if f_mc > eff_mc:
			kind = 'legacy ratchet' if eff_mc > mccabe_lim else 'limit'
			errs.append(f'CODE-4: Function {rel_label}:{qname} has McCabe complexity {f_mc}, exceeding {kind} ({eff_mc}); simplify branching')
	return errs
# @used-by :func:`_effective_exec_lines()`
# @used-by :func:`_extract_module_manifest_entry()`
# @used-by :func:`dfh_analyze_python_source()`
def _code_lines_and_semicolons(source: str) -> tuple[set[int], list[int]]:
	code_lines: set[int] = set()
	per_line: dict[int, list[tuple[int, str]]] = {}
	try:
		for tok in tokenize.generate_tokens(io.StringIO(source).readline):
			if tok.type not in _TRIVIAL_TOKENS and tok.string.strip():
				ln = tok.start[0]
				code_lines.add(ln)
				per_line.setdefault(ln, []).append((tok.type, tok.string))
	except (tokenize.TokenError, IndentationError):
		pass
	semis = [ln for ln, toks in sorted(per_line.items()) if any((tokenize.OP == t and ';' == s and idx + 1 < len(toks) for idx, (t, s) in enumerate(toks)))]
	return (code_lines, semis)
# @used-by :func:`_effective_exec_lines()`
# @used-by :func:`_extract_module_manifest_entry()`
# @used-by :func:`dfh_analyze_python_source()`
def _collect_excluded_lines(tree: ast.AST) -> set[int]:
	excluded: set[int] = set()
	for node in ast.walk(tree):
		if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
			if node.body and isinstance(node.body[0], ast.Expr) and isinstance(node.body[0].value, ast.Constant) and isinstance(node.body[0].value.value, str):
				excluded.update(range(node.body[0].lineno, (node.body[0].end_lineno or node.body[0].lineno) + 1))
			_add_override_decorator_lines(node, excluded)
		elif _is_override_import(node):
			excluded.update(range(node.lineno, (getattr(node, 'end_lineno', None) or node.lineno) + 1))
		elif isinstance(node, (ast.Dict, ast.List, ast.Tuple, ast.Set)):
			end_ln = getattr(node, 'end_lineno', None) or node.lineno
			if end_ln > node.lineno and _is_constant_expr(node):
				excluded.update(range(node.lineno + 1, end_ln + 1))
	return excluded
# 2026-12-26 "Normalize Lyapunov SLOC divergence metric by diff and guard strict convergence": https://github.com/dmitry-ai/harness/issues/975
# @used-by :func:`_function_metrics()`
def _collect_nested_def_lines(stmts: Sequence[ast.AST], out: set[int]) -> None:
	stack = list(stmts)
	while stack:
		st = stack.pop()
		if isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
			out.update(range(st.lineno, (getattr(st, 'end_lineno', None) or st.lineno) + 1))
		else:
			for attr in ('body', 'orelse', 'finalbody', 'handlers', 'cases'):
				sub = getattr(st, attr, None)
				if sub:
					stack.extend(sub)
# @used-by :func:`_function_metrics()`
def _count_mccabe_in_node(node: ast.AST) -> int:
	count = 1 if isinstance(node, _BRANCH_NODES) else 0
	if isinstance(node, ast.comprehension):
		count += len(node.ifs)
	elif hasattr(ast, 'match_case') and isinstance(node, ast.match_case):
		pat = getattr(node, 'pattern', None)
		if not (hasattr(ast, 'MatchAs') and isinstance(pat, ast.MatchAs) and None is pat.pattern and None is pat.name):
			count += 1
	for child in ast.iter_child_nodes(node):
		if not isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
			count += _count_mccabe_in_node(child)
	return count
# 2026-12-26 "Normalize Lyapunov SLOC divergence metric by diff and guard strict convergence": https://github.com/dmitry-ai/harness/issues/975
# @used-by :func:`_executable_diff_sloc()`
@functools.lru_cache(maxsize=64)
def _effective_exec_lines(source: str) -> tuple[str, ...] | None:
	r: tuple[str, ...] | None = None
	try:
		tree = ast.parse(source)
	except SyntaxError:
		tree = None
	if None is not tree:
		code_lines, _ = _code_lines_and_semicolons(source)
		r = tuple(_lines_from_set(source, code_lines - _collect_excluded_lines(tree)))
	return r
# 2026-12-26 "Normalize Lyapunov SLOC divergence metric by diff and guard strict convergence": https://github.com/dmitry-ai/harness/issues/975
# @used-by :func:`_extract_module_manifest_entry()`
def _executable_diff_sloc(source: str, cur_effective: set[int], base_source: str | None) -> tuple[int, int]:
	if None is base_source:
		r = (0, len(cur_effective))
	elif base_source == source:
		r = (len(cur_effective), 0)
	else:
		base_lines = _effective_exec_lines(base_source)
		if None is base_lines:
			r = (0, len(cur_effective))
		else:
			sm = difflib.SequenceMatcher(None, base_lines, _lines_from_set(source, cur_effective), autojunk=False)
			changed = sum((j2 - j1 for tag, _, _, j1, j2 in sm.get_opcodes() if tag in ('insert', 'replace')))
			r = (len(base_lines), changed)
	return r
# 2026-12-26 "Normalize Lyapunov SLOC divergence metric by diff and guard strict convergence": https://github.com/dmitry-ai/harness/issues/975
# @used-by :func:`dfh_build_ast_module_manifest()`
def _extract_module_manifest_entry(source: str, *, base_source: str | None=None, include_diff: bool=False) -> dict[str, Any] | None:
	r: dict[str, Any] | None = None
	try:
		tree = ast.parse(source)
	except SyntaxError:
		tree = None
	if None is not tree:
		code_lines, _ = _code_lines_and_semicolons(source)
		effective = code_lines - _collect_excluded_lines(tree)
		funcs = _unique_fn_map(dfh_iter_python_functions(tree), effective)
		classes = sorted({n.name for n in tree.body if isinstance(n, ast.ClassDef)})
		imports = sorted(_extract_top_imports(tree))
		r = {'file_sloc': len(effective), 'max_func_sloc': max((f['sloc'] for f in funcs.values()), default=0), 'max_mccabe': max((f['mccabe'] for f in funcs.values()), default=0), 'classes': classes, 'functions': sorted(funcs.keys())[:40], 'imports': imports[:40]}
		if include_diff:
			base_sloc, diff_sloc = _executable_diff_sloc(source, effective, base_source)
			r['base_file_sloc'] = base_sloc
			r['diff_sloc'] = diff_sloc
	return r
# @used-by :func:`_extract_module_manifest_entry()`
def _extract_top_imports(tree: ast.AST) -> set[str]:
	out: set[str] = set()
	# 2026-12-26 "Normalize Lyapunov SLOC divergence metric by diff and guard strict convergence": https://github.com/dmitry-ai/harness/issues/975
	stack = list(getattr(tree, 'body', ()))
	while stack:
		node = stack.pop()
		if isinstance(node, ast.Import):
			out.update((al.name for al in node.names if al.name))
		elif isinstance(node, ast.ImportFrom) and node.module:
			out.add(node.module)
		else:
			for attr in ('body', 'orelse', 'finalbody', 'handlers', 'cases'):
				sub = getattr(node, attr, None)
				if sub:
					stack.extend(sub)
	return out
# @used-by :func:`_unique_fn_map()`
def _function_metrics(fn_node: ast.AST, effective_lines: set[int]) -> dict[str, int]:
	start = fn_node.lineno
	end = getattr(fn_node, 'end_lineno', None) or start
	nested_lines: set[int] = set()
	# 2026-12-26 "Normalize Lyapunov SLOC divergence metric by diff and guard strict convergence": https://github.com/dmitry-ai/harness/issues/975
	_collect_nested_def_lines(getattr(fn_node, 'body', ()), nested_lines)
	own_count = sum((1 for ln in range(start, end + 1) if ln in effective_lines and ln not in nested_lines))
	complexity = 1 + sum((_count_mccabe_in_node(stmt) for stmt in getattr(fn_node, 'body', ())))
	return {'sloc': own_count, 'mccabe': complexity, 'lineno': start}
# @used-by :func:`_collect_excluded_lines()`
def _is_constant_expr(node: ast.AST) -> bool:
	if isinstance(node, ast.Constant):
		r = True
	elif isinstance(node, ast.UnaryOp):
		r = _is_constant_expr(node.operand)
	elif isinstance(node, (ast.List, ast.Tuple, ast.Set)):
		r = all((_is_constant_expr(el) for el in node.elts))
	elif isinstance(node, ast.Dict):
		r = all(((None is k or _is_constant_expr(k)) and _is_constant_expr(v) for k, v in zip(node.keys, node.values)))
	else:
		r = False
	return r
# @used-by :func:`_collect_excluded_lines()`
def _is_override_import(node: ast.AST) -> bool:
	return isinstance(node, ast.ImportFrom) and 'typing' == node.module and 1 == len(node.names) and 'override' == node.names[0].name and None is node.names[0].asname
# @used-by :func:`dfh_check_python_size()`
# @used-by :func:`dfh_is_legacy_oversized_baseline()`
def _limits(is_test: bool) -> tuple[int, int, int]:
	return (TEST_FILE_SLOC_LIMIT, TEST_FUNC_SLOC_LIMIT, TEST_MCCABE_LIMIT) if is_test else (PROD_FILE_SLOC_LIMIT, PROD_FUNC_SLOC_LIMIT, PROD_MCCABE_LIMIT)
# 2026-12-26 "Normalize Lyapunov SLOC divergence metric by diff and guard strict convergence": https://github.com/dmitry-ai/harness/issues/975
# @used-by :func:`_effective_exec_lines()`
# @used-by :func:`_executable_diff_sloc()`
def _lines_from_set(source: str, effective: set[int]) -> list[str]:
	raw_lines = source.splitlines()
	return [raw_lines[ln - 1].strip() for ln in sorted(effective) if 1 <= ln <= len(raw_lines)]
# @used-by :func:`_extract_module_manifest_entry()`
# @used-by :func:`dfh_analyze_python_source()`
def _unique_fn_map(pairs: list[tuple[str, ast.AST]], effective_lines: set[int]) -> dict[str, dict[str, int]]:
	seen: dict[str, int] = {}
	result: dict[str, dict[str, int]] = {}
	for qname, node in pairs:
		idx = seen.get(qname, 0) + 1
		seen[qname] = idx
		key = qname if 1 == idx else f'{qname}#{idx}'
		result[key] = _function_metrics(node, effective_lines)
	return result
# @used-by :func:`dfh_check_python_size()`
# @used-by :func:`dfh_is_legacy_oversized_baseline()`
# @used-by :meth:`Df.Harness.Analysis.CodeOutlineCli.CodeOutlineCli.code_outline()`
# @used-by :meth:`Df.Harness.Arch.FactualClaimVerifier.FactualClaimVerifier.__verify_sloc()`
# @used-by :meth:`Df.Harness.Arch.WorktreeAuditPolicy.WorktreeAuditPolicy.__is_thin_reexport()`
# @used-by :meth:`Df.Harness.Gate.CodeSizeAnalyzer.CodeSizeAnalyzer.analyze()`
def dfh_analyze_python_source(source: str) -> dict[str, Any]:
	src = source or ''
	try:
		tree = ast.parse(src)
	except SyntaxError as exc:
		r: dict[str, Any] = {'file_sloc': 0, 'functions': {}, 'semicolon_lines': [], 'syntax_error': str(exc)}
	else:
		code_lines, semis = _code_lines_and_semicolons(src)
		effective = code_lines - _collect_excluded_lines(tree)
		funcs = _unique_fn_map(dfh_iter_python_functions(tree), effective)
		r = {'file_sloc': len(effective), 'functions': funcs, 'semicolon_lines': semis, 'syntax_error': None}
	return r
# 2026-12-26 "Normalize Lyapunov SLOC divergence metric by diff and guard strict convergence": https://github.com/dmitry-ai/harness/issues/975
# @used-by :meth:`Df.Harness.Arch.PrePrepareStaticGate.PrePrepareStaticGate.check()`
# @used-by tests/21–40/31.py::T31::t1
def dfh_build_ast_module_manifest(repo: Path | None, targets: Sequence[str], *, base_texts: Mapping[str, str | None] | None=None) -> dict[str, dict[str, Any]]:
	out: dict[str, dict[str, Any]] = {}
	if None is not repo:
		repo_p = Path(repo).resolve()
		for rel in sorted({str(t).strip().replace('\\', '/').lstrip('./') for t in targets or () if str(t).strip().endswith('.py')}):
			fp = repo_p / rel
			if fp.is_file():
				inc_diff = None is not base_texts and rel in base_texts
				entry = _extract_module_manifest_entry(fp.read_text(encoding='utf-8', errors='replace'), base_source=base_texts[rel] if inc_diff else None, include_diff=inc_diff)
				if None is not entry:
					out[rel] = entry
	return out
# @used-by :meth:`Df.Harness.Arch.FactualClaimVerifier.FactualClaimVerifier.__verify_sloc()`
# @used-by tests/81–100/89.py::T89::t1
def dfh_check_python_budget(path: str | Path, source: str, *, baseline_source: str | None=None, is_test: bool=False) -> list[str]:
	# 2026-12-27
	# "Unify code4.func_params policy enforcement across Python gates and Tier-0 preflight":
	# https://github.com/dmitry-ai/harness/issues/1074
	r = dfh_check_python_size(path, source, baseline_source=baseline_source, is_test=is_test)
	if not any(('syntax error' in e.lower() for e in r)):
		r = r + dfh_check_python_params(Path(path).as_posix(), source, baseline_source=baseline_source, is_test=is_test)
	return r
# 2026-12-27
# "Unify code4.func_params policy enforcement across Python gates and Tier-0 preflight":
# https://github.com/dmitry-ai/harness/issues/1074
# @used-by :func:`dfh_check_python_budget()`
# @used-by :meth:`Df.Harness.Gate.CodeSizeChecker.CodeSizeChecker.check()`
# @used-by tests/81–100/89.py::T89::t1
def dfh_check_python_size(path: str | Path, source: str, *, baseline_source: str | None=None, is_test: bool=False) -> list[str]:
	cur = dfh_analyze_python_source(source)
	rel_label = Path(path).as_posix()
	if cur['syntax_error']:
		r = [f"CODE-4: Python syntax error in {rel_label}: {cur['syntax_error']}"]
	else:
		raw_base = dfh_analyze_python_source(baseline_source) if None is not baseline_source else None
		base = raw_base if (None is not raw_base and None is raw_base['syntax_error']) else None
		file_lim, func_lim, mccabe_lim = _limits(is_test)
		r = _check_file_and_semis(rel_label, cur, base, file_lim) + _check_function_limits(rel_label, cur['functions'], base['functions'] if base else {}, func_lim, mccabe_lim)
	return r
# @used-by :meth:`Df.Harness.Gate.CodeSizeChecker.CodeSizeChecker.is_legacy_oversized_baseline()`
def dfh_is_legacy_oversized_baseline(baseline_source: str | None, *, is_test: bool=False) -> bool:
	r = False
	if None is not baseline_source:
		base = dfh_analyze_python_source(baseline_source)
		if None is base['syntax_error']:
			file_lim, func_lim, mccabe_lim = _limits(is_test)
			r = base['file_sloc'] > file_lim or any((f['sloc'] > func_lim or f['mccabe'] > mccabe_lim for f in base['functions'].values()))
	return r
# @used-by :func:`_extract_module_manifest_entry()`
# @used-by :func:`dfh_analyze_python_source()`
# @used-by :meth:`Df.Harness.Gate.CodeSizeAnalyzer.CodeSizeAnalyzer.iter_functions()`
def dfh_iter_python_functions(node: ast.AST, prefix: str='') -> list[tuple[str, ast.AST]]:
	out: list[tuple[str, ast.AST]] = []
	for child in ast.iter_child_nodes(node):
		if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
			qname = f'{prefix}.{child.name}' if prefix else child.name
			out.append((qname, child))
			out.extend(dfh_iter_python_functions(child, qname))
		elif isinstance(child, ast.ClassDef):
			cname = f'{prefix}.{child.name}' if prefix else child.name
			out.extend(dfh_iter_python_functions(child, cname))
	return out
