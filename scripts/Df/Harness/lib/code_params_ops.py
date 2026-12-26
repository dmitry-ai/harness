# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-26 "Enforce Python four-parameter limit and exception taxonomy in CODE-4": https://github.com/dmitry-ai/harness/issues/996
from __future__ import annotations
from pathlib import Path
from typing import Any
import ast
PROD_FUNC_PARAMS_LIMIT = 4
TEST_FUNC_PARAMS_LIMIT = 4
_OVERRIDE_MODS = frozenset({'typing', 'typing_extensions'})
_RECEIVER_NAMES = frozenset({'cls', 'mcs', 'self'})
# 2026-12-26 "Enforce Python four-parameter limit and exception taxonomy in CODE-4": https://github.com/dmitry-ai/harness/issues/996
# @used-by :func:`_collect_import_ctx()`
def _add_import_from(node: ast.ImportFrom, ctx: dict[str, set[str]]) -> None:
	if 0 == (node.level or 0):
		if node.module in _OVERRIDE_MODS:
			ctx['ov_fns'].update((al.asname or al.name for al in node.names if 'override' == al.name))
		elif 'pytest' == node.module:
			ctx['mark_objs'].update((al.asname or al.name for al in node.names if 'mark' == al.name))
# 2026-12-26 "Enforce Python four-parameter limit and exception taxonomy in CODE-4": https://github.com/dmitry-ai/harness/issues/996
# @used-by :func:`_collect_decs_info()`
# @used-by :func:`_walk_class_def()`
def _add_parametrize_names(dec: ast.AST, ctx: dict[str, Any], out: set[str]) -> None:
	if isinstance(dec, ast.Call) and _is_parametrize_call(dec.func, ctx):
		arg = dec.args[0] if dec.args else next((kw.value for kw in dec.keywords if 'argnames' == kw.arg), None)
		if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
			out.update((p.strip() for p in arg.value.split(',') if p.strip()))
		elif isinstance(arg, (ast.List, ast.Set, ast.Tuple)):
			out.update((el.value.strip() for el in arg.elts if isinstance(el, ast.Constant) and isinstance(el.value, str) and el.value.strip()))
# 2026-12-26 "Enforce Python four-parameter limit and exception taxonomy in CODE-4": https://github.com/dmitry-ai/harness/issues/996
# @used-by :func:`dfh_check_python_params()`
def _check_fn_params(rel_label: str, cur_funcs: dict[str, dict[str, Any]], base_funcs: dict[str, dict[str, Any]], limit: int) -> list[str]:
	errs: list[str] = []
	for qname, info in cur_funcs.items():
		if info['exempt']:
			continue
		binfo = base_funcs.get(qname)
		eff = max(limit, binfo['params']) if (None is not binfo and (not binfo['exempt']) and binfo['params'] > limit) else limit
		cnt = info['params']
		if cnt > eff:
			kind = 'legacy ratchet' if eff > limit else 'limit'
			errs.append(f'CODE-4: Function {rel_label}:{qname} has {cnt} parameters, exceeding {kind} ({eff}); group arguments into a Value Object or Parameter Object')
	return errs
# 2026-12-26 "Enforce Python four-parameter limit and exception taxonomy in CODE-4": https://github.com/dmitry-ai/harness/issues/996
# @used-by :func:`dfh_check_python_params()`
def _check_lambda_params(rel_label: str, cur_lams: dict[str, list[tuple[int, int]]], base_lams: dict[str, list[tuple[int, int]]], limit: int) -> list[str]:
	errs: list[str] = []
	for scope, items in cur_lams.items():
		over = sorted(((c, ln) for c, ln in items if c > limit), key=lambda x: (-x[0], x[1]))
		b_over = sorted((c for c, _ in base_lams.get(scope, ()) if c > limit), reverse=True)
		for idx, (cnt, ln) in enumerate(over):
			eff = b_over[idx] if idx < len(b_over) else limit
			if cnt > eff:
				kind = 'legacy ratchet' if eff > limit else 'limit'
				errs.append(f'CODE-4: Lambda in {rel_label}:{scope} (line {ln}) has {cnt} parameters, exceeding {kind} ({eff}); pass a structured Parameter Object')
	return errs
# 2026-12-26 "Enforce Python four-parameter limit and exception taxonomy in CODE-4": https://github.com/dmitry-ai/harness/issues/996
# @used-by :func:`_record_function()`
def _collect_decs_info(fn_node: ast.FunctionDef | ast.AsyncFunctionDef, inside_class: bool, state: dict[str, Any]) -> tuple[bool, bool, set[str]]:
	is_override, is_static, param_names = (False, False, set())
	ctx = state['ctx']
	for dec in fn_node.decorator_list:
		if inside_class and _is_override_dec(dec, ctx):
			is_override = True
		if _is_staticmethod_dec(dec):
			is_static = True
		if state['is_test']:
			_add_parametrize_names(dec, ctx, param_names)
	return (is_override, is_static, param_names)
# 2026-12-26 "Enforce Python four-parameter limit and exception taxonomy in CODE-4": https://github.com/dmitry-ai/harness/issues/996
# @used-by :func:`dfh_analyze_python_params()`
def _collect_import_ctx(tree: ast.Module) -> dict[str, set[str]]:
	ctx: dict[str, set[str]] = {'mark_objs': set(), 'ov_fns': set(), 'ov_mods': set(), 'pt_mods': set()}
	for node in ast.walk(tree):
		if isinstance(node, ast.Import):
			ctx['ov_mods'].update((al.asname or al.name for al in node.names if al.name in _OVERRIDE_MODS))
			ctx['pt_mods'].update((al.asname or 'pytest' for al in node.names if 'pytest' == al.name))
		elif isinstance(node, ast.ImportFrom):
			_add_import_from(node, ctx)
	return ctx
# 2026-12-26 "Enforce Python four-parameter limit and exception taxonomy in CODE-4": https://github.com/dmitry-ai/harness/issues/996
# @used-by :func:`_record_function()`
# @used-by :func:`_scan_expr_lambdas()`
def _count_args(args: ast.arguments, *, strip_receiver: bool=False, excluded_names: set[str] | None=None) -> int:
	pos = [*args.posonlyargs, *args.args]
	if strip_receiver and pos and pos[0].arg in _RECEIVER_NAMES:
		pos = pos[1:]
	excl = excluded_names or set()
	named = sum((1 for a in (*pos, *args.kwonlyargs) if a.arg not in excl))
	extra = (1 if None is not args.vararg else 0) + (1 if None is not args.kwarg else 0)
	return named + extra
# 2026-12-26 "Enforce Python four-parameter limit and exception taxonomy in CODE-4": https://github.com/dmitry-ai/harness/issues/996
# @used-by :func:`dfh_check_python_params()`
def _has_over_limit(cur: dict[str, Any], limit: int) -> bool:
	fn_over = any(((not info['exempt']) and info['params'] > limit for info in cur['functions'].values()))
	lam_over = any((c > limit for items in cur['lambdas'].values() for c, _ in items))
	return fn_over or lam_over
# 2026-12-26 "Enforce Python four-parameter limit and exception taxonomy in CODE-4": https://github.com/dmitry-ai/harness/issues/996
# @used-by :func:`_collect_decs_info()`
def _is_override_dec(dec: ast.AST, ctx: dict[str, Any]) -> bool:
	by_name = isinstance(dec, ast.Name) and dec.id in ctx['ov_fns']
	by_attr = isinstance(dec, ast.Attribute) and 'override' == dec.attr and isinstance(dec.value, ast.Name) and dec.value.id in ctx['ov_mods']
	return by_name or by_attr
# 2026-12-26 "Enforce Python four-parameter limit and exception taxonomy in CODE-4": https://github.com/dmitry-ai/harness/issues/996
# @used-by :func:`_add_parametrize_names()`
def _is_parametrize_call(fn: ast.AST, ctx: dict[str, Any]) -> bool:
	r = False
	if isinstance(fn, ast.Attribute) and 'parametrize' == fn.attr:
		val = fn.value
		if isinstance(val, ast.Name) and val.id in ctx['mark_objs']:
			r = True
		elif isinstance(val, ast.Attribute) and 'mark' == val.attr and isinstance(val.value, ast.Name) and val.value.id in ctx['pt_mods']:
			r = True
	return r
# 2026-12-26 "Enforce Python four-parameter limit and exception taxonomy in CODE-4": https://github.com/dmitry-ai/harness/issues/996
# @used-by :func:`_collect_decs_info()`
def _is_staticmethod_dec(dec: ast.AST) -> bool:
	return (isinstance(dec, ast.Name) and 'staticmethod' == dec.id) or (isinstance(dec, ast.Attribute) and 'staticmethod' == dec.attr and isinstance(dec.value, ast.Name) and 'builtins' == dec.value.id)
# 2026-12-26 "Enforce Python four-parameter limit and exception taxonomy in CODE-4": https://github.com/dmitry-ai/harness/issues/996
# @used-by :func:`_walk_stmt()`
def _record_function(stmt: ast.FunctionDef | ast.AsyncFunctionDef, prefix: str, inside_class: bool, state: dict[str, Any]) -> None:
	qname = f'{prefix}.{stmt.name}' if prefix else stmt.name
	idx = state['seen'].get(qname, 0) + 1
	state['seen'][qname] = idx
	key = qname if 1 == idx else f'{qname}#{idx}'
	is_ov, is_st, p_excl = _collect_decs_info(stmt, inside_class, state)
	if inside_class and state['cls_param_excl']:
		p_excl = p_excl | state['cls_param_excl']
	cnt = _count_args(stmt.args, strip_receiver=inside_class and (not is_st), excluded_names=p_excl)
	state['functions'][key] = {'exempt': is_ov, 'lineno': int(stmt.lineno), 'params': cnt}
	for dec in stmt.decorator_list:
		_scan_expr_lambdas(dec, prefix or '<module>', state)
	for dft in (*stmt.args.defaults, *(d for d in stmt.args.kw_defaults if None is not d)):
		_scan_expr_lambdas(dft, prefix or '<module>', state)
	_walk_stmts(stmt.body, key, False, state)
# 2026-12-26 "Enforce Python four-parameter limit and exception taxonomy in CODE-4": https://github.com/dmitry-ai/harness/issues/996
# @used-by :func:`_record_function()`
# @used-by :func:`_walk_class_def()`
# @used-by :func:`_walk_compound()`
# @used-by :func:`_walk_stmt()`
def _scan_expr_lambdas(root: ast.AST | None, scope: str, state: dict[str, Any]) -> None:
	if None is not root:
		for node in ast.walk(root):
			if isinstance(node, ast.Lambda):
				state['lambdas'].setdefault(scope, []).append((_count_args(node.args), int(node.lineno)))
# 2026-12-26 "Enforce Python four-parameter limit and exception taxonomy in CODE-4": https://github.com/dmitry-ai/harness/issues/996
# 2026-12-26 "Enforce Python four-parameter limit and exception taxonomy in CODE-4": https://github.com/dmitry-ai/harness/issues/996
# @used-by :func:`_walk_stmt()`
def _walk_class_def(stmt: ast.ClassDef, prefix: str, state: dict[str, Any]) -> None:
	cname = f'{prefix}.{stmt.name}' if prefix else stmt.name
	scope = prefix or '<module>'
	for expr in (*stmt.decorator_list, *stmt.bases, *(kw.value for kw in stmt.keywords)):
		_scan_expr_lambdas(expr, scope, state)
	cls_excl: set[str] = set()
	if state['is_test']:
		for dec in stmt.decorator_list:
			_add_parametrize_names(dec, state['ctx'], cls_excl)
	prev_excl = state['cls_param_excl']
	state['cls_param_excl'] = frozenset(cls_excl)
	_walk_stmts(stmt.body, cname, True, state)
	state['cls_param_excl'] = prev_excl
# 2026-12-26 "Enforce Python four-parameter limit and exception taxonomy in CODE-4": https://github.com/dmitry-ai/harness/issues/996
# @used-by :func:`_walk_stmt()`
def _walk_compound(stmt: ast.stmt, prefix: str, inside_class: bool, state: dict[str, Any]) -> None:
	scope = prefix or '<module>'
	for attr in ('test', 'iter', 'subject'):
		_scan_expr_lambdas(getattr(stmt, attr, None), scope, state)
	for item in getattr(stmt, 'items', ()):
		_scan_expr_lambdas(getattr(item, 'context_expr', None), scope, state)
	for h in getattr(stmt, 'handlers', ()):
		_scan_expr_lambdas(getattr(h, 'type', None), scope, state)
	for c in getattr(stmt, 'cases', ()):
		_scan_expr_lambdas(getattr(c, 'guard', None), scope, state)
	blocks = [getattr(stmt, a, None) for a in ('body', 'orelse', 'finalbody')]
	blocks.extend((getattr(sub, 'body', None) for sub in (*getattr(stmt, 'handlers', ()), *getattr(stmt, 'cases', ()))))
	for blk in blocks:
		if blk:
			_walk_stmts(blk, prefix, inside_class, state)
# 2026-12-26 "Enforce Python four-parameter limit and exception taxonomy in CODE-4": https://github.com/dmitry-ai/harness/issues/996
# @used-by :func:`_walk_stmts()`
def _walk_stmt(stmt: ast.stmt, prefix: str, inside_class: bool, state: dict[str, Any]) -> None:
	if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
		_record_function(stmt, prefix, inside_class, state)
	elif isinstance(stmt, ast.ClassDef):
		_walk_class_def(stmt, prefix, state)
	elif any((hasattr(stmt, a) for a in ('body', 'orelse', 'finalbody', 'handlers', 'cases'))):
		_walk_compound(stmt, prefix, inside_class, state)
	else:
		_scan_expr_lambdas(stmt, prefix or '<module>', state)
# 2026-12-26 "Enforce Python four-parameter limit and exception taxonomy in CODE-4": https://github.com/dmitry-ai/harness/issues/996
# @used-by :func:`_record_function()`
# @used-by :func:`_walk_class_def()`
# @used-by :func:`_walk_compound()`
# @used-by :func:`dfh_analyze_python_params()`
def _walk_stmts(stmts: list[ast.stmt], prefix: str, inside_class: bool, state: dict[str, Any]) -> None:
	for stmt in stmts:
		_walk_stmt(stmt, prefix, inside_class, state)
# 2026-12-26 "Enforce Python four-parameter limit and exception taxonomy in CODE-4": https://github.com/dmitry-ai/harness/issues/996
# @used-by :func:`dfh_check_python_params()`
def dfh_analyze_python_params(source: str, *, is_test: bool=False) -> dict[str, Any]:
	src = source or ''
	try:
		tree = ast.parse(src)
	except SyntaxError as exc:
		r: dict[str, Any] = {'functions': {}, 'lambdas': {}, 'syntax_error': str(exc)}
	else:
		state: dict[str, Any] = {'cls_param_excl': frozenset(), 'ctx': _collect_import_ctx(tree), 'functions': {}, 'is_test': is_test, 'lambdas': {}, 'seen': {}}
		_walk_stmts(tree.body, '', False, state)
		r = {'functions': state['functions'], 'lambdas': state['lambdas'], 'syntax_error': None}
	return r
# 2026-12-26 "Enforce Python four-parameter limit and exception taxonomy in CODE-4": https://github.com/dmitry-ai/harness/issues/996
# @used-by :func:`Df.Harness.lib.code_size_ops.dfh_check_python_budget()`
# @used-by :meth:`Df.Harness.Gate.CodeSizeChecker.CodeSizeChecker.check_params()`
# @used-by tests/41–60/44.py::T44::t1
# @used-by tests/41–60/44.py::T44::t2
# @used-by tests/41–60/44.py::T44::t3
# @used-by tests/41–60/44.py::T44::t4
# @used-by tests/41–60/44.py::T44::t5
# @used-by tests/41–60/44.py::T44::t6
# @used-by tests/41–60/44.py::T44::t9
def dfh_check_python_params(path: str | Path, source: str, *, baseline_source: str | None=None, is_test: bool=False) -> list[str]:
	cur = dfh_analyze_python_params(source, is_test=is_test)
	limit = TEST_FUNC_PARAMS_LIMIT if is_test else PROD_FUNC_PARAMS_LIMIT
	if cur['syntax_error'] or (not _has_over_limit(cur, limit)):
		r: list[str] = []
	else:
		rel_label = Path(path).as_posix()
		raw_base = dfh_analyze_python_params(baseline_source, is_test=is_test) if None is not baseline_source else None
		base = raw_base if (None is not raw_base and None is raw_base['syntax_error']) else None
		r = _check_fn_params(rel_label, cur['functions'], base['functions'] if base else {}, limit) + _check_lambda_params(rel_label, cur['lambdas'], base['lambdas'] if base else {}, limit)
	return r
