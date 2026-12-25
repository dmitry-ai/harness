# 2026-12-25 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-25 "Implement Sound Lexical Xref AST type resolver and Tier-0 comment-drift guard": https://github.com/dmitry-ai/harness/issues/922
from __future__ import annotations
from collections.abc import Callable, Iterable
from typing import Any
from Df.Harness.Xref.Python.Model import Model
from Df.Harness.Xref.Python.TypeLattice import TypeLattice
from Df.Harness.Xref.Python.TypeResolver import TypeResolver
import ast
class ScopeEnv:
	__MAPPERS = frozenset({'df_map', 'df_map_k', 'filter', 'map'})
	__TRY_T: tuple[type, ...] = (ast.Try, getattr(ast, 'TryStar', ast.Try))
	# @used-by :meth:`Df.Harness.Xref.Python.Graph.Graph.__scan_module_top()`
	# @used-by :meth:`Df.Harness.Xref.Python.Graph.Graph.__walk_class_body()`
	# @used-by :meth:`Df.Harness.Xref.Python.Graph.Graph.__walk_def()`
	# @used-by :meth:`ScopeEnv.__walk_nested_def()`
	# @used-by :meth:`ScopeEnv.eval_body_returns()`
	# @used-by :meth:`ScopeEnv.eval_expr()`
	def __init__(self, res: TypeResolver, finfo: dict, *, cls_qn: str | None=None, emit: Callable[..., None] | None=None, imp: dict[str, str] | None=None, in_cls_body: bool=False, self_ck: str | None=None) -> None:
		self.__res, self.__finfo, self.__emit, self.__in_cls_body, self.__rets = (res, finfo, emit, in_cls_body, TypeLattice.UNKNOWN)
		self.__imp, self.__self_ck = (dict(finfo['imports'] if None is imp else imp), self_ck or (f"{finfo['module']}.{cls_qn}" if cls_qn else None))
		res.bind_evaluator(ScopeEnv.eval_expr, ScopeEnv.eval_body_returns)
	# @used-by :meth:`Df.Harness.Xref.Python.Graph.Graph.__walk_class_body()`
	# @used-by :meth:`ScopeEnv.__bind_target()`
	# @used-by :meth:`ScopeEnv.__walk_all()`
	# @used-by :meth:`ScopeEnv.__walk_assign()`
	# @used-by :meth:`ScopeEnv.__walk_attr()`
	# @used-by :meth:`ScopeEnv.__walk_boolop()`
	# @used-by :meth:`ScopeEnv.__walk_call()`
	# @used-by :meth:`ScopeEnv.__walk_coll()`
	# @used-by :meth:`ScopeEnv.__walk_comp()`
	# @used-by :meth:`ScopeEnv.__walk_expr_ext()`
	# @used-by :meth:`ScopeEnv.__walk_expr_rest()`
	# @used-by :meth:`ScopeEnv.__walk_if()`
	# @used-by :meth:`ScopeEnv.__walk_jump_or_def()`
	# @used-by :meth:`ScopeEnv.__walk_loop()`
	# @used-by :meth:`ScopeEnv.__walk_mapper()`
	# @used-by :meth:`ScopeEnv.__walk_match()`
	# @used-by :meth:`ScopeEnv.__walk_simple_stmt()`
	# @used-by :meth:`ScopeEnv.__walk_with()`
	# @used-by :meth:`ScopeEnv.eval_expr()`
	def walk_expr(self, expr: ast.AST, env: dict[str, TypeLattice]) -> TypeLattice:
		t, r = (type(expr), TypeLattice.UNKNOWN)
		if ast.Name is t:
			if expr.id in env:
				r = env[expr.id]
			elif self.__in_cls_body or expr.id in self.__imp or expr.id in self.__finfo['top_names'] or expr.id in self.__finfo['aliases']:
				if ast.Load is type(expr.ctx):
					self.__fire(expr, None, env)
				r = self.__res.resolve_free_name(expr.id, self.__finfo, self.__imp)
		elif ast.Attribute is t:
			r = self.__walk_attr(expr, env)[1]
		elif ast.Call is t:
			r = self.__walk_call(expr, env)
		elif ast.Constant is not t:
			r = self.__walk_expr_ext(expr, env)
		return r
	# @used-by :meth:`Df.Harness.Xref.Python.Graph.Graph.__walk_def()`
	def walk_function(self, node: ast.FunctionDef | ast.AsyncFunctionDef, dinfo: dict, *, param_hints: dict[str, TypeLattice] | None=None) -> None:
		self.__walk_all((*node.decorator_list, *node.args.defaults, *node.args.kw_defaults), {})
		env = self.__res.seed_fn_env(node, dinfo, self.__finfo, self.__imp, self.__self_ck)
		env.update({k: v for k, v in (param_hints or {}).items() if k in env and env[k].is_empty()})
		self.walk_stmts(node.body, env)
	# @used-by :meth:`Df.Harness.Xref.Python.Graph.Graph.__scan_module_top()`
	# @used-by :meth:`Df.Harness.Xref.Python.Graph.Graph.__walk_class_body()`
	# @used-by :meth:`ScopeEnv.__walk_handler()`
	# @used-by :meth:`ScopeEnv.__walk_if()`
	# @used-by :meth:`ScopeEnv.__walk_loop()`
	# @used-by :meth:`ScopeEnv.__walk_match()`
	# @used-by :meth:`ScopeEnv.__walk_nested_def()`
	# @used-by :meth:`ScopeEnv.__walk_try()`
	# @used-by :meth:`ScopeEnv.__walk_with()`
	# @used-by :meth:`ScopeEnv.eval_body_returns()`
	# @used-by :meth:`ScopeEnv.walk_function()`
	def walk_stmts(self, stmts: list[ast.stmt], env: dict[str, TypeLattice], *, skip_defs: bool=False) -> bool:
		return any([self.__walk_stmt(s, env, skip_defs) for s in stmts])
	# @used-by :meth:`ScopeEnv.__walk_match()`
	def __bind_pattern(self, pat: ast.pattern, env: dict[str, TypeLattice]) -> None:
		env.update({nm: TypeLattice.UNKNOWN for a in ('name', 'rest') if (nm := getattr(pat, a, None))})
		self.__walk_all((getattr(pat, 'value', None) if isinstance(pat, ast.MatchValue) else getattr(pat, 'cls', None),), env)
		for ch in ast.iter_child_nodes(pat):
			if isinstance(ch, ast.pattern):
				self.__bind_pattern(ch, env)
	# @used-by :meth:`ScopeEnv.__walk_assign()`
	# @used-by :meth:`ScopeEnv.__walk_comp()`
	# @used-by :meth:`ScopeEnv.__walk_loop()`
	# @used-by :meth:`ScopeEnv.__walk_simple_stmt()`
	# @used-by :meth:`ScopeEnv.__walk_with()`
	def __bind_target(self, tgt: ast.AST, val: TypeLattice, env: dict[str, TypeLattice]) -> None:
		if isinstance(tgt, ast.Name):
			env[tgt.id] = val
		elif isinstance(tgt, (ast.Tuple, ast.List)):
			for el, sl in zip(tgt.elts, val.unpack_slots(len(tgt.elts))):
				self.__bind_target(el, sl, env)
		elif isinstance(tgt, ast.Starred):
			self.__bind_target(tgt.value, TypeLattice.of_elem(val.instances or val.elem), env)
		elif isinstance(tgt, (ast.Subscript, ast.Attribute)):
			bl = self.walk_expr(tgt.value, env)
			if isinstance(tgt, ast.Subscript):
				self.walk_expr(tgt.slice, env)
			self.__fire(tgt, bl, env)
	# @used-by :meth:`ScopeEnv.__bind_target()`
	# @used-by :meth:`ScopeEnv.__walk_attr()`
	# @used-by :meth:`ScopeEnv.__walk_call()`
	# @used-by :meth:`ScopeEnv.__walk_comp()`
	# @used-by :meth:`ScopeEnv.__walk_expr_ext()`
	# @used-by :meth:`ScopeEnv.__walk_expr_rest()`
	# @used-by :meth:`ScopeEnv.__walk_loop()`
	# @used-by :meth:`ScopeEnv.__walk_mapper()`
	# @used-by :meth:`ScopeEnv.__walk_with()`
	# @used-by :meth:`ScopeEnv.walk_expr()`
	def __fire(self, node: ast.AST, payload: Any, env: dict[str, TypeLattice]) -> None:
		if None is not self.__emit:
			self.__emit(node, payload, env, self.__imp)
	# @used-by :meth:`ScopeEnv.__walk_simple_stmt()`
	def __join_narrow(self, test: ast.AST, env: dict[str, TypeLattice], *, allow_assert: bool=False) -> None:
		for k, v in self.__res.extract_narrowing(test, self.__finfo, self.__imp, env, allow_assert=allow_assert)[0].items():
			env[k] = env[k].join(v) if k in env else v
	# @used-by :meth:`ScopeEnv.__bind_pattern()`
	# @used-by :meth:`ScopeEnv.__walk_expr_rest()`
	# @used-by :meth:`ScopeEnv.__walk_handler()`
	# @used-by :meth:`ScopeEnv.__walk_jump_or_def()`
	# @used-by :meth:`ScopeEnv.__walk_mapper()`
	# @used-by :meth:`ScopeEnv.__walk_match()`
	# @used-by :meth:`ScopeEnv.__walk_nested_def()`
	# @used-by :meth:`ScopeEnv.__walk_simple_stmt()`
	# @used-by :meth:`ScopeEnv.walk_function()`
	def __walk_all(self, nodes: Iterable[ast.AST | None], env: dict[str, TypeLattice]) -> None:
		for n in nodes:
			if isinstance(n, ast.expr):
				self.walk_expr(n, env)
	# @used-by :meth:`ScopeEnv.__walk_stmt()`
	def __walk_assign(self, stmt: ast.stmt, env: dict[str, TypeLattice]) -> None:
		val = self.walk_expr(stmt.value, env) if None is not stmt.value else TypeLattice.UNKNOWN
		if isinstance(stmt, ast.AnnAssign):
			self.__bind_target(stmt.target, val if (ann := self.__res.resolve_annotation(stmt.annotation, self.__finfo, self.__imp, self_ck=self.__self_ck)).is_empty() else ann, env)
		else:
			for t in (stmt.targets if isinstance(stmt, ast.Assign) else (stmt.target,)):
				self.__bind_target(t, val if isinstance(stmt, ast.Assign) else TypeLattice.UNKNOWN, env)
	# @used-by :meth:`ScopeEnv.__walk_call()`
	# @used-by :meth:`ScopeEnv.walk_expr()`
	def __walk_attr(self, expr: ast.Attribute, env: dict[str, TypeLattice]) -> tuple[TypeLattice, TypeLattice]:
		bl = self.walk_expr(expr.value, env)
		if (not bl.is_empty()) or ast.Attribute is type(expr.value) or (ast.Name is type(expr.value) and expr.value.id not in env):
			self.__fire(expr, bl, env)
		return (bl, self.__res.resolve_attr(expr, bl, self.__finfo, self.__imp, env))
	# @used-by :meth:`ScopeEnv.__walk_expr_ext()`
	def __walk_boolop(self, expr: ast.BoolOp, env: dict[str, TypeLattice]) -> TypeLattice:
		r, pre, is_and, nar = (TypeLattice.UNKNOWN, dict(env), isinstance(expr.op, ast.And), {})
		for i, v in enumerate(expr.values):
			r = r.join(self.walk_expr(v, env if is_and or 0 == i else dict(pre)))
			if is_and and (pos := self.__res.extract_narrowing(v, self.__finfo, self.__imp, env)[0]):
				nar.update(pos)
				env.update(pos)
		TypeLattice.revert_narrowed(env, pre, nar)
		return r
	# @used-by :meth:`ScopeEnv.walk_expr()`
	def __walk_call(self, expr: ast.Call, env: dict[str, TypeLattice]) -> TypeLattice:
		recv_lat, func_lat = self.__walk_attr(expr.func, env) if ast.Attribute is type(expr.func) else (TypeLattice.UNKNOWN, self.walk_expr(expr.func, env))
		if ast.Name is type(expr.func) and expr.func.id in ScopeEnv.__MAPPERS and expr.func.id not in env and 2 <= len(expr.args):
			r = self.__walk_mapper(expr, func_lat, env)
		else:
			arg_lats = [self.walk_expr(a, env) for a in expr.args]
			self.__fire(expr, (func_lat, recv_lat, arg_lats, {kw.arg or '': self.walk_expr(kw.value, env) for kw in expr.keywords}), env)
			r = self.__res.resolve_call_return(expr, func_lat, recv_lat, arg_lats, self.__finfo, self.__imp, env, self.__self_ck)
		return r
	# @used-by :meth:`ScopeEnv.__walk_expr_rest()`
	def __walk_coll(self, expr: ast.List | ast.Set | ast.Tuple | ast.Dict, env: dict[str, TypeLattice]) -> TypeLattice:
		if isinstance(expr, ast.Dict):
			r = TypeLattice.of_map(frozenset().union(*(self.walk_expr(k, env).instances for k in filter(None, expr.keys))), frozenset().union(*(self.walk_expr(v, env).instances for v in expr.values)))
		else:
			elts = [self.walk_expr(e, env).instances for e in expr.elts]
			r = TypeLattice.of_tuple(elts) if isinstance(expr, ast.Tuple) else TypeLattice.of_elem(frozenset().union(*elts))
		return r
	# @used-by :meth:`ScopeEnv.__walk_expr_ext()`
	def __walk_comp(self, expr: ast.ListComp | ast.SetComp | ast.GeneratorExp | ast.DictComp, env: dict[str, TypeLattice]) -> TypeLattice:
		c_env = dict(env)
		for gen in expr.generators:
			it_lat = self.walk_expr(gen.iter, c_env)
			self.__fire(gen, it_lat, c_env)
			self.__bind_target(gen.target, TypeLattice.of_instances(self.__res.resolve_iter_elem(it_lat)), c_env)
			for cond in gen.ifs:
				self.walk_expr(cond, c_env)
				c_env.update(self.__res.extract_narrowing(cond, self.__finfo, self.__imp, c_env)[0])
		return TypeLattice.of_map(self.walk_expr(expr.key, c_env).instances, self.walk_expr(expr.value, c_env).instances) if isinstance(expr, ast.DictComp) else TypeLattice.of_elem(self.walk_expr(expr.elt, c_env).instances)
	# @used-by :meth:`ScopeEnv.walk_expr()`
	def __walk_expr_ext(self, expr: ast.AST, env: dict[str, TypeLattice]) -> TypeLattice:
		if isinstance(expr, ast.Subscript):
			bl = self.walk_expr(expr.value, env)
			self.walk_expr(expr.slice, env)
			self.__fire(expr, bl, env)
			r = self.__res.resolve_subscript(expr.slice, bl)
		elif isinstance(expr, ast.NamedExpr):
			env[expr.target.id] = r = self.walk_expr(expr.value, env)
		elif isinstance(expr, ast.IfExp):
			self.walk_expr(expr.test, env)
			pos, neg = self.__res.extract_narrowing(expr.test, self.__finfo, self.__imp, env)
			r = self.walk_expr(expr.body, {**env, **pos}).join(self.walk_expr(expr.orelse, {**env, **neg}))
		elif isinstance(expr, ast.BoolOp):
			r = self.__walk_boolop(expr, env)
		elif isinstance(expr, (ast.ListComp, ast.SetComp, ast.GeneratorExp, ast.DictComp)):
			r = self.__walk_comp(expr, env)
		else:
			r = self.__walk_expr_rest(expr, env)
		return r
	# @used-by :meth:`ScopeEnv.__walk_expr_ext()`
	def __walk_expr_rest(self, expr: ast.AST, env: dict[str, TypeLattice]) -> TypeLattice:
		r = TypeLattice.UNKNOWN
		if isinstance(expr, ast.Compare):
			self.walk_expr(expr.left, env)
			self.__fire(expr, [(op, self.walk_expr(c, env)) for op, c in zip(expr.ops, expr.comparators)], env)
		elif isinstance(expr, (ast.List, ast.Set, ast.Tuple, ast.Dict)):
			r = self.__walk_coll(expr, env)
		elif isinstance(expr, (ast.Await, ast.Starred)):
			vl = self.walk_expr(expr.value, env)
			r = vl if isinstance(expr, ast.Await) else TypeLattice.of_instances(self.__res.resolve_iter_elem(vl))
		elif isinstance(expr, ast.Lambda):
			self.__walk_all((*expr.args.defaults, *expr.args.kw_defaults), env)
			self.walk_expr(expr.body, {**env, **dict.fromkeys(Model.fn_param_names(expr), TypeLattice.UNKNOWN)})
		else:
			self.__walk_all(ast.iter_child_nodes(expr), env)
		return r
	# @used-by :meth:`ScopeEnv.__walk_try()`
	def __walk_handler(self, h: ast.ExceptHandler, pre: dict[str, TypeLattice], surv: list[dict[str, TypeLattice]]) -> None:
		h_env = dict(pre)
		self.__walk_all((h.type,), h_env)
		if h.name:
			h_env[h.name] = TypeLattice.of_instances(self.__res.resolve_class_arg(h.type, self.__finfo, self.__imp, pre)) if None is not h.type else TypeLattice.UNKNOWN
		if not self.walk_stmts(h.body, h_env):
			if h.name:
				h_env[h.name] = TypeLattice.UNKNOWN
			surv.append(h_env)
	# @used-by :meth:`ScopeEnv.__walk_stmt()`
	def __walk_if(self, stmt: ast.If, env: dict[str, TypeLattice]) -> bool:
		self.walk_expr(stmt.test, env)
		pos, neg = self.__res.extract_narrowing(stmt.test, self.__finfo, self.__imp, env)
		pre, t_env, e_env = (dict(env), {**env, **pos}, {**env, **neg})
		te, ee = (self.walk_stmts(stmt.body, t_env), self.walk_stmts(stmt.orelse, e_env))
		TypeLattice.replace_env(env, TypeLattice.merge_branches(pre, t_env, e_env, pos, neg, te, ee))
		return te and ee
	# @used-by :meth:`ScopeEnv.__walk_simple_stmt()`
	def __walk_jump_or_def(self, stmt: ast.stmt, env: dict[str, TypeLattice], skip_defs: bool) -> bool:
		exits = False
		if isinstance(stmt, ast.Return):
			if None is not stmt.value:
				self.__rets = self.__rets.join(self.walk_expr(stmt.value, env))
			exits = True
		elif isinstance(stmt, ast.Raise):
			self.__walk_all((stmt.exc, stmt.cause), env)
			exits = True
		elif (not skip_defs) and isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
			self.__walk_nested_def(stmt, env)
		return exits
	# @used-by :meth:`ScopeEnv.__walk_jump_or_def()`
	def __walk_nested_def(self, stmt: ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef, env: dict[str, TypeLattice]) -> None:
		is_cls = isinstance(stmt, ast.ClassDef)
		self.__walk_all((*stmt.decorator_list, *stmt.bases) if is_cls else (*stmt.decorator_list, *stmt.args.defaults, *stmt.args.kw_defaults), env)
		env[stmt.name] = TypeLattice.UNKNOWN
		if None is not self.__emit:
			ScopeEnv(self.__res, self.__finfo, emit=self.__emit, imp=self.__imp, self_ck=self.__self_ck).walk_stmts(stmt.body, dict(env) if is_cls else {**env, **self.__res.seed_fn_env(stmt, {'recv_kind': 'none', 'recv_param': None}, self.__finfo, self.__imp, self.__self_ck)})
	# @used-by :meth:`ScopeEnv.__walk_stmt()`
	def __walk_loop(self, stmt: ast.For | ast.AsyncFor | ast.While, env: dict[str, TypeLattice]) -> None:
		it_lat = self.walk_expr(stmt.test if isinstance(stmt, ast.While) else stmt.iter, env)
		pre, b_env, e_env = (dict(env), dict(env), dict(env))
		if not isinstance(stmt, ast.While):
			self.__fire(stmt, it_lat, env)
			self.__bind_target(stmt.target, TypeLattice.of_instances(self.__res.resolve_iter_elem(it_lat)), b_env)
		self.walk_stmts(stmt.body, b_env)
		self.walk_stmts(stmt.orelse, e_env)
		TypeLattice.replace_env(env, TypeLattice.join_envs((pre, b_env, e_env)))
	# @used-by :meth:`ScopeEnv.__walk_call()`
	def __walk_mapper(self, expr: ast.Call, func_lat: TypeLattice, env: dict[str, TypeLattice]) -> TypeLattice:
		fn, (it_i, fn_i) = (expr.func.id, (0, 1) if expr.func.id in ('df_map', 'df_map_k') else (1, 0))
		it_lat = self.walk_expr(expr.args[it_i], env)
		el, lam, r = (self.__res.resolve_iter_elem(it_lat), expr.args[fn_i], TypeLattice.UNKNOWN)
		if isinstance(lam, ast.Lambda):
			self.__walk_all((*lam.args.defaults, *lam.args.kw_defaults), env)
			l_env = {**env, **dict.fromkeys(Model.fn_param_names(lam), TypeLattice.UNKNOWN)}
			if (idx := 1 if 'df_map_k' == fn and 1 < len(lam.args.args) else 0) < len(lam.args.args):
				l_env[lam.args.args[idx].arg] = TypeLattice.of_instances(el)
			r = TypeLattice.of_elem(self.walk_expr(lam.body, l_env).instances)
		else:
			self.walk_expr(lam, env)
		self.__walk_all(expr.args[2:], env)
		self.__fire(expr, (func_lat, TypeLattice.UNKNOWN, [it_lat, TypeLattice.UNKNOWN] if 0 == it_i else [TypeLattice.UNKNOWN, it_lat], {kw.arg or '': self.walk_expr(kw.value, env) for kw in expr.keywords}), env)
		return TypeLattice.of_elem(el) if 'filter' == fn else r
	# @used-by :meth:`ScopeEnv.__walk_stmt()`
	def __walk_match(self, stmt: ast.Match, env: dict[str, TypeLattice]) -> None:
		self.walk_expr(stmt.subject, env)
		pre, surv = (dict(env), [dict(env)])
		for case in stmt.cases:
			c_env = dict(pre)
			self.__bind_pattern(case.pattern, c_env)
			self.__walk_all((case.guard,), c_env)
			if not self.walk_stmts(case.body, c_env):
				surv.append(c_env)
		TypeLattice.replace_env(env, TypeLattice.join_envs(surv))
	# @used-by :meth:`ScopeEnv.__walk_stmt()`
	def __walk_simple_stmt(self, stmt: ast.stmt, env: dict[str, TypeLattice], skip_defs: bool) -> bool:
		exits = False
		if isinstance(stmt, ast.Expr):
			self.walk_expr(stmt.value, env)
			self.__join_narrow(stmt.value, env, allow_assert=True)
		elif isinstance(stmt, ast.Assert):
			self.__walk_all((stmt.test, stmt.msg), env)
			self.__join_narrow(stmt.test, env)
		elif isinstance(stmt, ast.Delete):
			for t in stmt.targets:
				self.__bind_target(t, TypeLattice.UNKNOWN, env)
		elif isinstance(stmt, (ast.Import, ast.ImportFrom)):
			Model.add_import_node(stmt, self.__finfo['module'], self.__finfo['is_pkg'], self.__imp)
		else:
			exits = self.__walk_jump_or_def(stmt, env, skip_defs)
		return exits
	# @used-by :meth:`ScopeEnv.walk_stmts()`
	def __walk_stmt(self, stmt: ast.stmt, env: dict[str, TypeLattice], skip_defs: bool) -> bool:
		t, exits = (type(stmt), False)
		if t in (ast.Assign, ast.AnnAssign, ast.AugAssign):
			self.__walk_assign(stmt, env)
		elif ast.If is t:
			exits = self.__walk_if(stmt, env)
		elif t in (ast.For, ast.AsyncFor, ast.While):
			self.__walk_loop(stmt, env)
		elif t in (ast.With, ast.AsyncWith):
			exits = self.__walk_with(stmt, env)
		elif t in ScopeEnv.__TRY_T:
			exits = self.__walk_try(stmt, env)
		elif hasattr(ast, 'Match') and ast.Match is t:
			self.__walk_match(stmt, env)
		else:
			exits = self.__walk_simple_stmt(stmt, env, skip_defs)
		return exits
	# @used-by :meth:`ScopeEnv.__walk_stmt()`
	def __walk_try(self, stmt: Any, env: dict[str, TypeLattice]) -> bool:
		pre, t_env, surv = (dict(env), dict(env), [])
		if (not self.walk_stmts(stmt.body, t_env)) and (not self.walk_stmts(stmt.orelse, t_env)):
			surv.append(t_env)
		for h in stmt.handlers:
			self.__walk_handler(h, pre, surv)
		fin_in = TypeLattice.join_envs((*surv, t_env))
		fin_pre = dict(fin_in)
		f_exits = self.walk_stmts(stmt.finalbody, fin_in)
		TypeLattice.replace_env(env, {**(TypeLattice.join_envs(surv) if surv else pre), **{k: v for k, v in fin_in.items() if fin_pre.get(k) != v}})
		return (not surv) or f_exits
	# @used-by :meth:`ScopeEnv.__walk_stmt()`
	def __walk_with(self, stmt: ast.With | ast.AsyncWith, env: dict[str, TypeLattice]) -> bool:
		enter_m, cms = ('__aenter__' if isinstance(stmt, ast.AsyncWith) else '__enter__', [])
		for item in stmt.items:
			cm = self.walk_expr(item.context_expr, env)
			cms.append(cm)
			if None is not item.optional_vars:
				self.__bind_target(item.optional_vars, self.__res.resolve_with_as(cm, enter_m), env)
		self.__fire(stmt, cms, env)
		self.walk_stmts(stmt.body, env)
		return any((isinstance(s, ast.Return) for s in stmt.body))
	# @used-by :meth:`ScopeEnv.__init__()`
	@staticmethod
	def eval_body_returns(res: TypeResolver, finfo: dict, imp: dict[str, str], body: list[ast.stmt], p_env: dict[str, TypeLattice], self_ck: str | None) -> TypeLattice:
		se = ScopeEnv(res, finfo, imp=imp, self_ck=self_ck)
		se.walk_stmts(body, dict(p_env))
		return se.__rets
	# @used-by :meth:`ScopeEnv.__init__()`
	@staticmethod
	def eval_expr(res: TypeResolver, finfo: dict, imp: dict[str, str], expr: ast.AST, env: dict[str, TypeLattice], self_ck: str | None) -> TypeLattice:
		return ScopeEnv(res, finfo, imp=imp, self_ck=self_ck).walk_expr(expr, dict(env))