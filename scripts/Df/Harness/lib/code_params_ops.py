# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-26 "Enforce Python four-parameter limit and exception taxonomy in CODE-4": https://github.com/dmitry-ai/harness/issues/996
from __future__ import annotations
from pathlib import Path
from typing import Any
import ast
PROD_FUNC_PARAMS_LIMIT = 4
TEST_FUNC_PARAMS_LIMIT = 4
# 2026-12-27
# "Harden Python CODE-4 parameter taxonomy for overload, unittest patch, and override":
# https://github.com/dmitry-ai/harness/issues/1080
_FROM_IMPORT_MAP: dict[str, tuple[tuple[str, str], ...]] = {
	# 2026-12-28
	# "Harden Python CODE-4 parameter taxonomy in code_params_ops":
	# https://github.com/dmitry-ai/harness/issues/1136
	'builtins': (('object', 'obj_names'),),
	'pytest': (('mark', 'mark_objs'),),
	'typing': (('overload', 'ovl_fns'), ('override', 'ov_fns')),
	'typing_extensions': (('overload', 'ovl_fns'), ('override', 'ov_fns')),
	'unittest': (('mock', 'mock_mods'),),
	'unittest.mock': (('patch', 'patch_fns'),),
}
# 2026-12-28
# "Harden Python CODE-4 parameter taxonomy in code_params_ops":
# https://github.com/dmitry-ai/harness/issues/1136
_IMPORT_MAP: dict[str, str] = {
	'builtins': 'bi_mods',
	'pytest': 'pt_mods',
	'typing': 'ov_mods',
	'typing_extensions': 'ov_mods',
	'unittest': 'ut_mods',
}
_RECEIVER_NAMES = frozenset({'cls', 'mcs', 'self'})
# 2026-12-28
# "Harden Python CODE-4 parameter taxonomy in code_params_ops":
# https://github.com/dmitry-ai/harness/issues/1136
# @used-by :func:`_collect_import_ctx()`
def _add_import(node: ast.Import, ctx: dict[str, set[str]]) -> None:
	for al in node.names:
		if None is not (dst := _IMPORT_MAP.get(al.name)):
			ctx[dst].add(al.asname or al.name)
		elif 'unittest.mock' == al.name:
			ctx['mock_mods' if al.asname else 'ut_mods'].add(al.asname or 'unittest')
# 2026-12-26 "Enforce Python four-parameter limit and exception taxonomy in CODE-4": https://github.com/dmitry-ai/harness/issues/996
# @used-by :func:`_collect_import_ctx()`
def _add_import_from(node: ast.ImportFrom, ctx: dict[str, set[str]]) -> None:
	# 2026-12-27
	# "Harden Python CODE-4 parameter taxonomy for overload, unittest patch, and override":
	# https://github.com/dmitry-ai/harness/issues/1080
	if 0 == (node.level or 0) and None is not (rules := _FROM_IMPORT_MAP.get(node.module or '')):
		for src_name, dst_key in rules:
			ctx[dst_key].update((al.asname or al.name for al in node.names if src_name == al.name))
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
# 2026-12-27
# "Harden Python CODE-4 parameter taxonomy for overload, unittest patch, and override":
# https://github.com/dmitry-ai/harness/issues/1080
# @used-by :func:`_record_function()`
def _collect_decs_info(fn_node: ast.FunctionDef | ast.AsyncFunctionDef, inside_class: bool, state: dict[str, Any]) -> tuple[bool, bool, bool, set[str], int]:
	# 2026-12-28
	# "Harden Python CODE-4 parameter taxonomy in code_params_ops":
	# https://github.com/dmitry-ai/harness/issues/1136
	cls_patch = state['cls_patch_cnt'] if inside_class and fn_node.name.startswith('test') else 0
	is_ov, is_ovl, is_st, param_names, patch_cnt = (False, False, False, set(state['cls_param_excl']) if inside_class else set(), cls_patch)
	ctx = state['ctx']
	can_ov = inside_class and state['cls_has_bases'] and (not _is_mangled_private(fn_node.name))
	for dec in fn_node.decorator_list:
		is_ov = is_ov or (can_ov and _is_typing_dec(dec, ctx, 'override', 'ov_fns'))
		is_ovl = is_ovl or _is_typing_dec(dec, ctx, 'overload', 'ovl_fns')
		is_st = is_st or _is_staticmethod_dec(dec)
		if state['is_test']:
			_add_parametrize_names(dec, ctx, param_names)
			patch_cnt += 1 if _is_injecting_patch_dec(dec, ctx) else 0
	return (is_ov, is_ovl, is_st, param_names, patch_cnt)
# 2026-12-26 "Enforce Python four-parameter limit and exception taxonomy in CODE-4": https://github.com/dmitry-ai/harness/issues/996
# @used-by :func:`dfh_analyze_python_params()`
def _collect_import_ctx(tree: ast.Module) -> dict[str, set[str]]:
	# 2026-12-27
	# "Harden Python CODE-4 parameter taxonomy for overload, unittest patch, and override":
	# https://github.com/dmitry-ai/harness/issues/1080
	# 2026-12-28
	# "Harden Python CODE-4 parameter taxonomy in code_params_ops":
	# https://github.com/dmitry-ai/harness/issues/1136
	ctx: dict[str, set[str]] = {'bi_mods': set(), 'mark_objs': set(), 'mock_mods': set(), 'obj_names': {'object'}, 'ov_fns': set(), 'ov_mods': set(), 'ovl_fns': set(), 'patch_fns': set(), 'pt_mods': set(), 'ut_mods': set()}
	for node in ast.walk(tree):
		if isinstance(node, ast.Import):
			_add_import(node, ctx)
		elif isinstance(node, ast.ImportFrom):
			_add_import_from(node, ctx)
	return ctx
# 2026-12-26 "Enforce Python four-parameter limit and exception taxonomy in CODE-4": https://github.com/dmitry-ai/harness/issues/996
# 2026-12-27
# "Harden Python CODE-4 parameter taxonomy for overload, unittest patch, and override":
# https://github.com/dmitry-ai/harness/issues/1080
# @used-by :func:`_record_function()`
# @used-by :func:`_scan_expr_lambdas()`
def _count_args(args: ast.arguments, *, strip_receiver: bool=False, excluded_names: set[str] | None=None, patch_count: int=0) -> int:
	pos = [*args.posonlyargs, *args.args]
	if strip_receiver and pos and pos[0].arg in _RECEIVER_NAMES:
		pos = pos[1:]
	excl = excluded_names or set()
	pos_cnt = sum((1 for a in pos if a.arg not in excl)) + (1 if None is not args.vararg else 0)
	kw_cnt = sum((1 for a in args.kwonlyargs if a.arg not in excl)) + (1 if None is not args.kwarg else 0)
	return max(0, pos_cnt - patch_count) + kw_cnt
# 2026-12-26 "Enforce Python four-parameter limit and exception taxonomy in CODE-4": https://github.com/dmitry-ai/harness/issues/996
# @used-by :func:`dfh_check_python_params()`
def _has_over_limit(cur: dict[str, Any], limit: int) -> bool:
	fn_over = any(((not info['exempt']) and info['params'] > limit for info in cur['functions'].values()))
	lam_over = any((c > limit for items in cur['lambdas'].values() for c, _ in items))
	return fn_over or lam_over
# 2026-12-28
# "Harden Python CODE-4 parameter taxonomy in code_params_ops":
# https://github.com/dmitry-ai/harness/issues/1136
# @used-by :func:`_is_injecting_patch_dec()`
def _has_patch_new_arg(dec: ast.Call, new_pos: int) -> bool:
	has_star = any((isinstance(a, ast.Starred) for a in dec.args))
	has_kw = any((None is kw.arg or 'new' == kw.arg for kw in dec.keywords))
	return has_star or has_kw or (0 < new_pos <= len(dec.args))
# 2026-12-27
# "Harden Python CODE-4 parameter taxonomy for overload, unittest patch, and override":
# https://github.com/dmitry-ai/harness/issues/1080
# @used-by :func:`_walk_class_def()`
def _has_real_base(stmt: ast.ClassDef, ctx: dict[str, set[str]]) -> bool:
	# 2026-12-28
	# "Harden Python CODE-4 parameter taxonomy in code_params_ops":
	# https://github.com/dmitry-ai/harness/issues/1136
	return any((not _is_object_base(b, ctx) for b in stmt.bases))
# 2026-12-27
# "Harden Python CODE-4 parameter taxonomy for overload, unittest patch, and override":
# https://github.com/dmitry-ai/harness/issues/1080
# @used-by :func:`_collect_decs_info()`
# @used-by :func:`_walk_class_def()`
def _is_injecting_patch_dec(dec: ast.AST, ctx: dict[str, Any]) -> bool:
	new_pos = 0
	if isinstance(dec, ast.Call):
		if _is_patch_ref(dec.func, ctx):
			new_pos = 2
		elif isinstance(dec.func, ast.Attribute) and 'object' == dec.func.attr and _is_patch_ref(dec.func.value, ctx):
			new_pos = 3
	# 2026-12-28
	# "Harden Python CODE-4 parameter taxonomy in code_params_ops":
	# https://github.com/dmitry-ai/harness/issues/1136
	return 0 < new_pos and isinstance(dec, ast.Call) and (not _has_patch_new_arg(dec, new_pos))
# 2026-12-27
# "Harden Python CODE-4 parameter taxonomy for overload, unittest patch, and override":
# https://github.com/dmitry-ai/harness/issues/1080
# @used-by :func:`_collect_decs_info()`
def _is_mangled_private(name: str) -> bool:
	return name.startswith('__') and (not name.endswith('__'))
# 2026-12-27
# "Harden Python CODE-4 parameter taxonomy for overload, unittest patch, and override":
# https://github.com/dmitry-ai/harness/issues/1080
# @used-by :func:`_is_patch_ref()`
def _is_mock_ref(node: ast.AST, ctx: dict[str, Any]) -> bool:
	by_name = isinstance(node, ast.Name) and node.id in ctx['mock_mods']
	by_attr = isinstance(node, ast.Attribute) and 'mock' == node.attr and isinstance(node.value, ast.Name) and node.value.id in ctx['ut_mods']
	return by_name or by_attr
# 2026-12-28
# "Harden Python CODE-4 parameter taxonomy in code_params_ops":
# https://github.com/dmitry-ai/harness/issues/1136
# @used-by :func:`_has_real_base()`
def _is_object_base(base: ast.expr, ctx: dict[str, set[str]]) -> bool:
	by_name = isinstance(base, ast.Name) and base.id in ctx['obj_names']
	by_attr = isinstance(base, ast.Attribute) and 'object' == base.attr and isinstance(base.value, ast.Name) and base.value.id in (ctx['bi_mods'] | {'builtins'})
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
# 2026-12-27
# "Harden Python CODE-4 parameter taxonomy for overload, unittest patch, and override":
# https://github.com/dmitry-ai/harness/issues/1080
# @used-by :func:`_is_injecting_patch_dec()`
def _is_patch_ref(node: ast.AST, ctx: dict[str, Any]) -> bool:
	by_name = isinstance(node, ast.Name) and node.id in ctx['patch_fns']
	by_attr = isinstance(node, ast.Attribute) and 'patch' == node.attr and _is_mock_ref(node.value, ctx)
	return by_name or by_attr
# 2026-12-26 "Enforce Python four-parameter limit and exception taxonomy in CODE-4": https://github.com/dmitry-ai/harness/issues/996
# @used-by :func:`_collect_decs_info()`
def _is_staticmethod_dec(dec: ast.AST) -> bool:
	return (isinstance(dec, ast.Name) and 'staticmethod' == dec.id) or (isinstance(dec, ast.Attribute) and 'staticmethod' == dec.attr and isinstance(dec.value, ast.Name) and 'builtins' == dec.value.id)
# 2026-12-27
# "Harden Python CODE-4 parameter taxonomy for overload, unittest patch, and override":
# https://github.com/dmitry-ai/harness/issues/1080
# @used-by :func:`_collect_decs_info()`
def _is_typing_dec(dec: ast.AST, ctx: dict[str, Any], attr_name: str, fn_key: str) -> bool:
	by_name = isinstance(dec, ast.Name) and dec.id in ctx[fn_key]
	by_attr = isinstance(dec, ast.Attribute) and attr_name == dec.attr and isinstance(dec.value, ast.Name) and dec.value.id in ctx['ov_mods']
	return by_name or by_attr
# 2026-12-27
# "Harden Python CODE-4 parameter taxonomy for overload, unittest patch, and override":
# https://github.com/dmitry-ai/harness/issues/1080
# @used-by :func:`dfh_analyze_python_params()`
def _merge_overloads(state: dict[str, Any]) -> None:
	funcs = state['functions']
	for qname, stubs in state['overloads'].items():
		# 2026-12-28
		# "Harden Python CODE-4 parameter taxonomy in code_params_ops":
		# https://github.com/dmitry-ai/harness/issues/1136
		if qname not in funcs:
			funcs[qname] = {'exempt': stubs[0]['exempt'], 'lineno': stubs[0]['lineno'], 'params': max((s['params'] for s in stubs))}
		else:
			impl = funcs[qname]
			if not impl['exempt']:
				impl['params'] = max(impl['params'], max((s['params'] for s in stubs), default=0))
# 2026-12-26 "Enforce Python four-parameter limit and exception taxonomy in CODE-4": https://github.com/dmitry-ai/harness/issues/996
# @used-by :func:`_walk_stmt()`
def _record_function(stmt: ast.FunctionDef | ast.AsyncFunctionDef, prefix: str, inside_class: bool, state: dict[str, Any]) -> None:
	qname = f'{prefix}.{stmt.name}' if prefix else stmt.name
	# 2026-12-27
	# "Harden Python CODE-4 parameter taxonomy for overload, unittest patch, and override":
	# https://github.com/dmitry-ai/harness/issues/1080
	is_ov, is_ovl, is_st, p_excl, patch_cnt = _collect_decs_info(stmt, inside_class, state)
	cnt = _count_args(stmt.args, strip_receiver=inside_class and (not is_st), excluded_names=p_excl, patch_count=patch_cnt)
	if is_ovl:
		state['overloads'].setdefault(qname, []).append({'exempt': is_ov, 'lineno': int(stmt.lineno), 'params': cnt})
		key = qname
	else:
		idx = state['seen'].get(qname, 0) + 1
		state['seen'][qname] = idx
		key = qname if 1 == idx else f'{qname}#{idx}'
		state['functions'][key] = {'exempt': is_ov, 'lineno': int(stmt.lineno), 'params': cnt}
	for expr in (*stmt.decorator_list, *stmt.args.defaults, *(d for d in stmt.args.kw_defaults if None is not d)):
		_scan_expr_lambdas(expr, prefix or '<module>', state)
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
# @used-by :func:`_walk_stmt()`
def _walk_class_def(stmt: ast.ClassDef, prefix: str, state: dict[str, Any]) -> None:
	cname = f'{prefix}.{stmt.name}' if prefix else stmt.name
	scope = prefix or '<module>'
	for expr in (*stmt.decorator_list, *stmt.bases, *(kw.value for kw in stmt.keywords)):
		_scan_expr_lambdas(expr, scope, state)
	# 2026-12-28
	# "Harden Python CODE-4 parameter taxonomy in code_params_ops":
	# https://github.com/dmitry-ai/harness/issues/1136
	cls_excl, cls_patch = (set(), 0)
	if state['is_test']:
		for dec in stmt.decorator_list:
			_add_parametrize_names(dec, state['ctx'], cls_excl)
			cls_patch += 1 if _is_injecting_patch_dec(dec, state['ctx']) else 0
	# 2026-12-27
	# "Harden Python CODE-4 parameter taxonomy for overload, unittest patch, and override":
	# https://github.com/dmitry-ai/harness/issues/1080
	prev = (state['cls_param_excl'], state['cls_has_bases'], state['cls_patch_cnt'])
	state['cls_param_excl'], state['cls_has_bases'], state['cls_patch_cnt'] = (frozenset(cls_excl), _has_real_base(stmt, state['ctx']), cls_patch)
	_walk_stmts(stmt.body, cname, True, state)
	state['cls_param_excl'], state['cls_has_bases'], state['cls_patch_cnt'] = prev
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
		# 2026-12-27
		# "Harden Python CODE-4 parameter taxonomy for overload, unittest patch, and override":
		# https://github.com/dmitry-ai/harness/issues/1080
		# 2026-12-28
		# "Harden Python CODE-4 parameter taxonomy in code_params_ops":
		# https://github.com/dmitry-ai/harness/issues/1136
		state: dict[str, Any] = {'cls_has_bases': False, 'cls_param_excl': frozenset(), 'cls_patch_cnt': 0, 'ctx': _collect_import_ctx(tree), 'functions': {}, 'is_test': is_test, 'lambdas': {}, 'overloads': {}, 'seen': {}}
		_walk_stmts(tree.body, '', False, state)
		_merge_overloads(state)
		r = {'functions': state['functions'], 'lambdas': state['lambdas'], 'syntax_error': None}
	return r
# 2026-12-26 "Enforce Python four-parameter limit and exception taxonomy in CODE-4": https://github.com/dmitry-ai/harness/issues/996
# @used-by :func:`Df.Harness.lib.code_size_ops.dfh_check_python_budget()`
# @used-by :meth:`Df.Harness.Gate.CodeSizeChecker.CodeSizeChecker.check_params()`
# @used-by tests/41–60/44.py::T44::t1
# @used-by tests/41–60/44.py::T44::t10
# @used-by tests/41–60/44.py::T44::t11
# @used-by tests/41–60/44.py::T44::t12
# @used-by tests/41–60/44.py::T44::t13
# @used-by tests/41–60/44.py::T44::t14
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
