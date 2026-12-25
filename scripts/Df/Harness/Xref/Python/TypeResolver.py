# 2026-12-25 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-25 "Implement Sound Lexical Xref AST type resolver and Tier-0 comment-drift guard": https://github.com/dmitry-ai/harness/issues/922
from __future__ import annotations
from collections.abc import Callable
from typing import Any
from Df.Harness.Xref.Python.Model import Model
from Df.Harness.Xref.Python.TypeLattice import TypeLattice
import ast
class TypeResolver:
	__ANY = frozenset({'Any', 'object', 'typing.Any'})
	__CM_W = frozenset({'AbstractContextManager', 'AsyncContextManager', 'ContextManager'})
	__ELEM_W = frozenset({'AbstractSet', 'AsyncIterable', 'AsyncIterator', 'Collection', 'FrozenSet', 'Generator', 'Iterable', 'Iterator', 'KeysView', 'List', 'MutableSequence', 'MutableSet', 'Sequence', 'Set', 'ValuesView', 'deque', 'frozenset', 'list', 'set'})
	__ITER_B = frozenset({'frozenset', 'iter', 'list', 'reversed', 'set', 'sorted', 'tuple'})
	__MAP_W = frozenset({'DefaultDict', 'Dict', 'Mapping', 'MutableMapping', 'OrderedDict', 'defaultdict', 'dict'})
	__PASS_W = frozenset({'Annotated', 'Awaitable', 'ClassVar', 'Final', 'NotRequired', 'Optional', 'ReadOnly', 'Required'})
	__PROP_DECS = frozenset({'cached_property', 'functools.cached_property', 'property'})
	__SELF = frozenset({'Self', 'typing.Self', 'typing_extensions.Self'})
	# @used-by :meth:`Df.Harness.Xref.Python.Graph.Graph.__init__()`
	def __init__(self, repo_index: dict) -> None:
		self.__idx, self.__mro, self.__rcache, self.__mcache = (repo_index, {}, {}, {})
		self.__caches: dict[str, tuple[dict, set]] = {'attr': ({}, set()), 'call': ({}, set()), 'field': ({}, set()), 'ret': ({}, set()), 'top': ({}, set())}
		self.__eval: tuple[Callable[..., TypeLattice], Callable[..., TypeLattice]] | None = None
	# @used-by :meth:`Df.Harness.Xref.Python.ScopeEnv.ScopeEnv.__init__()`
	def bind_evaluator(self, eval_expr: Callable[..., TypeLattice], eval_ret: Callable[..., TypeLattice]) -> None:
		self.__eval = (eval_expr, eval_ret)
	# @used-by :meth:`TypeResolver.__compute_class_field()`
	# @used-by :meth:`TypeResolver.find_method()`
	# @used-by :meth:`TypeResolver.has_known_attr()`
	def class_ancestors(self, class_key: str) -> tuple[str, ...]:
		if class_key not in self.__mro:
			order, seen, queue = ([], set(), [class_key])
			while queue:
				if (cur := queue.pop(0)) not in seen and cur in self.__idx['classes']:
					seen.add(cur)
					order.append(cur)
					queue.extend(self.direct_bases(cur))
			self.__mro[class_key] = tuple(order)
		return self.__mro[class_key]
	# @used-by :meth:`TypeResolver.__special_call_ret()`
	# @used-by :meth:`TypeResolver.class_ancestors()`
	def direct_bases(self, class_key: str) -> tuple[str, ...]:
		ci = self.__idx['classes'].get(class_key)
		return tuple((bk for b in ci['bases'] if (bk := self.resolve_class_key(b, cf := self.__idx['by_module'][ci['module']], cf['imports'])) and bk != class_key)) if ci else ()
	# @used-by :meth:`Df.Harness.Xref.Python.ScopeEnv.ScopeEnv.__join_narrow()`
	# @used-by :meth:`Df.Harness.Xref.Python.ScopeEnv.ScopeEnv.__walk_boolop()`
	# @used-by :meth:`Df.Harness.Xref.Python.ScopeEnv.ScopeEnv.__walk_comp()`
	# @used-by :meth:`Df.Harness.Xref.Python.ScopeEnv.ScopeEnv.__walk_expr_ext()`
	# @used-by :meth:`Df.Harness.Xref.Python.ScopeEnv.ScopeEnv.__walk_if()`
	def extract_narrowing(self, test: ast.AST, finfo: dict, imp: dict[str, str], env: dict[str, TypeLattice], *, allow_assert: bool=False) -> tuple[dict[str, TypeLattice], dict[str, TypeLattice]]:
		pos, neg = ({}, {})
		if isinstance(test, ast.Call) and 2 <= len(test.args) and isinstance(test.args[0], ast.Name):
			fn = getattr(test.func, 'attr', None) or getattr(test.func, 'id', '')
			if ('assertIsInstance' == fn if allow_assert else isinstance(test.func, ast.Name) and 'isinstance' == fn and fn not in env) and (cks := self.resolve_class_arg(test.args[1], finfo, imp, env)):
				pos[test.args[0].id] = TypeLattice.of_instances(cks)
		elif (not allow_assert) and isinstance(test, ast.UnaryOp) and isinstance(test.op, ast.Not):
			neg, pos = self.extract_narrowing(test.operand, finfo, imp, env)
		elif (not allow_assert) and isinstance(test, ast.BoolOp) and isinstance(test.op, ast.And):
			for v in test.values:
				pos.update(self.extract_narrowing(v, finfo, imp, env)[0])
		return (pos, neg)
	# @used-by :meth:`Df.Harness.Xref.Python.Graph.Graph.__emit_attr()`
	# @used-by :meth:`Df.Harness.Xref.Python.Graph.Graph.__hint_targets()`
	# @used-by :meth:`Df.Harness.Xref.Python.Graph.Graph.__link_many()`
	# @used-by :meth:`TypeResolver.__compute_member_attr()`
	# @used-by :meth:`TypeResolver.__compute_recv_call()`
	# @used-by :meth:`TypeResolver.__dunder_ret()`
	# @used-by :meth:`TypeResolver.resolve_iter_elem()`
	def find_method(self, class_key: str, attr: str) -> str | None:
		key = (class_key, attr)
		if key not in self.__mcache:
			syms = self.__idx['symbols']
			self.__mcache[key] = next((c for ck in self.class_ancestors(class_key) for p in (f"_{ck.rsplit('.', 1)[-1]}__",) for c in (f'{ck}.{attr}', f'{ck}.__{attr[len(p):]}' if attr.startswith(p) else '') if c and c in syms), None)
		return self.__mcache[key]
	# @used-by :meth:`Df.Harness.Xref.Python.Graph.Graph.__emit_attr()`
	def has_known_attr(self, class_key: str, attr: str) -> bool:
		return any((attr in ci['field_nodes'] or attr in ci['attrs'] or attr in ci['desc_attrs'] or attr in ci['methods'] for ck in self.class_ancestors(class_key) for ci in (self.__idx['classes'][ck],)))
	# @used-by :meth:`Df.Harness.Xref.Python.ScopeEnv.ScopeEnv.__walk_assign()`
	# @used-by :meth:`TypeResolver.__compute_class_field()`
	# @used-by :meth:`TypeResolver.__compute_sym_return()`
	# @used-by :meth:`TypeResolver.__eval_binding_list()`
	# @used-by :meth:`TypeResolver.__resolve_container_ann()`
	# @used-by :meth:`TypeResolver.__resolve_sub_ann()`
	# @used-by :meth:`TypeResolver.seed_fn_env()`
	def resolve_annotation(self, ann: ast.AST | None, finfo: dict, imp: dict[str, str], *, self_ck: str | None=None) -> TypeLattice:
		r = TypeLattice.UNKNOWN
		if isinstance(ann, ast.Constant) and isinstance(ann.value, str):
			try:
				r = self.resolve_annotation(ast.parse(ann.value, mode='eval').body, finfo, imp, self_ck=self_ck)
			except SyntaxError:
				pass
		elif isinstance(ann, ast.BinOp) and isinstance(ann.op, ast.BitOr):
			r = self.resolve_annotation(ann.left, finfo, imp, self_ck=self_ck).join(self.resolve_annotation(ann.right, finfo, imp, self_ck=self_ck))
		elif isinstance(ann, ast.Subscript):
			r = self.__resolve_sub_ann(ann, finfo, imp, self_ck)
		elif (d := Model.pure_dotted(ann)) and d not in TypeResolver.__ANY and 'None' != d:
			r = TypeLattice.of_instance((self_ck or '') if d in TypeResolver.__SELF else (self.resolve_class_key(d, finfo, imp) or ''))
		return r
	# @used-by :meth:`Df.Harness.Xref.Python.ScopeEnv.ScopeEnv.__walk_attr()`
	def resolve_attr(self, expr: ast.Attribute, bl: TypeLattice, finfo: dict, imp: dict[str, str], env: dict[str, TypeLattice]) -> TypeLattice:
		r = TypeLattice.UNKNOWN
		if 'exception' == expr.attr and bl.raises_exc:
			r = TypeLattice.of_instances(bl.raises_exc)
		elif bl.instances or bl.classes:
			r = self.__resolve_member_attr(bl.instances | bl.classes, expr.attr)
		elif (dotted := Model.pure_dotted(expr)) and dotted.split('.')[0] not in env:
			r = TypeLattice.of_class(ck) if (ck := self.resolve_class_key(dotted, finfo, imp)) else self.resolve_module_var(dotted, finfo, imp)
		return r
	# @used-by :meth:`Df.Harness.Xref.Python.ScopeEnv.ScopeEnv.__walk_call()`
	def resolve_call_return(self, expr: ast.Call, func_lat: TypeLattice, recv_lat: TypeLattice, arg_lats: list[TypeLattice], finfo: dict, imp: dict[str, str], env: dict[str, TypeLattice], self_ck: str | None) -> TypeLattice:
		if None is not (sp := self.__special_call_ret(expr, arg_lats, finfo, imp, env, self_ck)):
			r = sp
		elif ast.Attribute is type(expr.func):
			r = self.__attr_call_ret(expr.func, recv_lat, finfo, imp, env)
		else:
			r = TypeLattice.of_instances(func_lat.classes).join(self.__dunder_ret(func_lat.instances, '__call__'))
			if r.is_empty() and ast.Name is type(expr.func) and expr.func.id not in env and (sk := self.resolve_dotted_symbol(expr.func.id, finfo, imp)):
				r = self.resolve_symbol_return(sk, receiver_ck=None)
		return r
	# @used-by :meth:`Df.Harness.Xref.Python.ScopeEnv.ScopeEnv.__walk_handler()`
	# @used-by :meth:`TypeResolver.__special_call_ret()`
	# @used-by :meth:`TypeResolver.extract_narrowing()`
	def resolve_class_arg(self, arg: ast.AST, finfo: dict, imp: dict[str, str], env: dict[str, TypeLattice]) -> frozenset[str]:
		if isinstance(arg, ast.Tuple):
			r = frozenset().union(*(self.resolve_class_arg(el, finfo, imp, env) for el in arg.elts))
		elif isinstance(arg, ast.BinOp) and isinstance(arg.op, ast.BitOr):
			r = self.resolve_class_arg(arg.left, finfo, imp, env) | self.resolve_class_arg(arg.right, finfo, imp, env)
		elif isinstance(arg, ast.Name) and arg.id in env:
			r = env[arg.id].classes
		elif (d := Model.pure_dotted(arg)) and d.split('.')[0] not in env:
			r = frozenset((ck,)) if (ck := self.resolve_class_key(d, finfo, imp)) else frozenset()
		else:
			r = self.__eval[0](self, finfo, imp, arg, env, None).classes if self.__eval else frozenset()
		return r
	# @used-by :meth:`Df.Harness.Xref.Python.Graph.Graph.__link_descriptor_owners()`
	# @used-by :meth:`TypeResolver.__attr_call_ret()`
	# @used-by :meth:`TypeResolver.__resolve_container_ann()`
	# @used-by :meth:`TypeResolver.direct_bases()`
	# @used-by :meth:`TypeResolver.resolve_annotation()`
	# @used-by :meth:`TypeResolver.resolve_attr()`
	# @used-by :meth:`TypeResolver.resolve_class_arg()`
	# @used-by :meth:`TypeResolver.resolve_free_name()`
	def resolve_class_key(self, dotted: str, finfo: dict, imp: dict[str, str], *, cls_qn: str | None=None) -> str | None:
		return self.__resolve_in_map(dotted, finfo, imp, self.__idx['classes'], cls_qn=cls_qn)
	# @used-by :meth:`Df.Harness.Xref.Python.Graph.Graph.__emit_attr()`
	# @used-by :meth:`Df.Harness.Xref.Python.Graph.Graph.__emit_name()`
	# @used-by :meth:`Df.Harness.Xref.Python.Graph.Graph.__hint_targets()`
	# @used-by :meth:`Df.Harness.Xref.Python.Graph.Graph.__record_all_exports()`
	# @used-by :meth:`TypeResolver.__attr_call_ret()`
	# @used-by :meth:`TypeResolver.resolve_call_return()`
	def resolve_dotted_symbol(self, dotted: str, finfo: dict, imp: dict[str, str]) -> str | None:
		return self.__resolve_in_map(dotted, finfo, imp, self.__idx['symbols'])
	# @used-by :meth:`Df.Harness.Xref.Python.ScopeEnv.ScopeEnv.walk_expr()`
	def resolve_free_name(self, name: str, finfo: dict, imp: dict[str, str]) -> TypeLattice:
		r = TypeLattice.UNKNOWN
		if name in imp or name in finfo['top_names'] or name in finfo['aliases']:
			r = TypeLattice.of_class(ck) if (ck := self.resolve_class_key(name, finfo, imp)) else self.resolve_module_var(name, finfo, imp)
		return r
	# @used-by :meth:`Df.Harness.Xref.Python.ScopeEnv.ScopeEnv.__walk_comp()`
	# @used-by :meth:`Df.Harness.Xref.Python.ScopeEnv.ScopeEnv.__walk_expr_rest()`
	# @used-by :meth:`Df.Harness.Xref.Python.ScopeEnv.ScopeEnv.__walk_loop()`
	# @used-by :meth:`Df.Harness.Xref.Python.ScopeEnv.ScopeEnv.__walk_mapper()`
	# @used-by :meth:`TypeResolver.__special_call_ret()`
	def resolve_iter_elem(self, lat: TypeLattice) -> frozenset[str]:
		return frozenset(lat.iter_elem()).union(*(self.resolve_symbol_return(sk, receiver_ck=ck).iter_elem() for ck in lat.instances if (sk := self.find_method(ck, '__iter__'))))
	# @used-by :meth:`TypeResolver.resolve_attr()`
	# @used-by :meth:`TypeResolver.resolve_free_name()`
	def resolve_module_var(self, dotted: str, finfo: dict, imp: dict[str, str]) -> TypeLattice:
		head, _, rest = dotted.partition('.')
		exp = f'{imp[head]}.{rest}' if head in imp and rest else imp.get(head, dotted)
		mp, ap = exp.rsplit('.', 1) if '.' in exp else (finfo['module'], exp)
		return self.__cached('top', (mp, ap), lambda: self.__eval_binding_list(self.__idx['by_module'][mp]['top_nodes'].get(ap, ()), self.__idx['by_module'][mp], self.__idx['by_module'][mp]['imports'], {}, None)) if mp in self.__idx['by_module'] else TypeLattice.UNKNOWN
	# @used-by :meth:`Df.Harness.Xref.Python.ScopeEnv.ScopeEnv.__walk_expr_ext()`
	def resolve_subscript(self, sl: ast.AST, bl: TypeLattice) -> TypeLattice:
		if ast.Slice is type(sl):
			r = bl.slice_val()
		else:
			neg = ast.UnaryOp is type(sl) and ast.USub is type(sl.op)
			c = sl.operand if neg else sl
			seq_r = bl.index_val(-c.value if neg else c.value) if ast.Constant is type(c) and int is type(c.value) else TypeLattice.of_instances(bl.seq_elem())
			r = seq_r.join(TypeLattice.of_instances(bl.map_kv[1])) if None is not bl.map_kv else seq_r
		return r.join(self.__dunder_ret(bl.instances, '__getitem__'))
	# @used-by :meth:`TypeResolver.__attr_call_ret()`
	# @used-by :meth:`TypeResolver.__compute_member_attr()`
	# @used-by :meth:`TypeResolver.__compute_recv_call()`
	# @used-by :meth:`TypeResolver.__dunder_ret()`
	# @used-by :meth:`TypeResolver.resolve_call_return()`
	# @used-by :meth:`TypeResolver.resolve_iter_elem()`
	def resolve_symbol_return(self, sym_key: str, *, receiver_ck: str | None=None) -> TypeLattice:
		return self.__cached('ret', (sym_key, receiver_ck), lambda: self.__compute_sym_return(sym_key, receiver_ck))
	# @used-by :meth:`Df.Harness.Xref.Python.ScopeEnv.ScopeEnv.__walk_with()`
	def resolve_with_as(self, cm: TypeLattice, enter_m: str) -> TypeLattice:
		return (cm if cm.raises_exc else TypeLattice.of_instances(cm.cm_yield)).join(self.__dunder_ret(cm.instances, enter_m))
	# @used-by :meth:`Df.Harness.Xref.Python.ScopeEnv.ScopeEnv.__walk_nested_def()`
	# @used-by :meth:`Df.Harness.Xref.Python.ScopeEnv.ScopeEnv.walk_function()`
	# @used-by :meth:`TypeResolver.__compute_sym_return()`
	def seed_fn_env(self, node: ast.FunctionDef | ast.AsyncFunctionDef, dinfo: dict, finfo: dict, imp: dict[str, str], self_ck: str | None) -> dict[str, TypeLattice]:
		env = {**dict.fromkeys(Model.fn_param_names(node), TypeLattice.UNKNOWN), **{a.arg: self.resolve_annotation(a.annotation, finfo, imp, self_ck=self_ck) for a in (*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs) if None is not a.annotation}}
		if dinfo['recv_param'] and self_ck:
			env[dinfo['recv_param']] = (TypeLattice.of_class if 'class' == dinfo['recv_kind'] else TypeLattice.of_instance)(self_ck)
		return env
	# @used-by :meth:`TypeResolver.resolve_call_return()`
	def __attr_call_ret(self, func: ast.Attribute, recv_lat: TypeLattice, finfo: dict, imp: dict[str, str], env: dict[str, TypeLattice]) -> TypeLattice:
		r = TypeLattice.UNKNOWN
		if recv_lat.instances or recv_lat.classes:
			r = self.__recv_call_ret(recv_lat.instances | recv_lat.classes, func.attr)
		elif None is not recv_lat.map_kv or recv_lat.elem:
			r = recv_lat.map_method(func.attr)
		elif (dotted := Model.pure_dotted(func)) and dotted.split('.')[0] not in env:
			if (ck := self.resolve_class_key(dotted, finfo, imp)):
				r = TypeLattice.of_instance(ck)
			elif (sk := self.resolve_dotted_symbol(dotted, finfo, imp)):
				r = self.resolve_symbol_return(sk, receiver_ck=None)
		return r
	# @used-by :meth:`TypeResolver.__compute_member_attr()`
	# @used-by :meth:`TypeResolver.__compute_recv_call()`
	# @used-by :meth:`TypeResolver.__recv_call_ret()`
	# @used-by :meth:`TypeResolver.__resolve_member_attr()`
	# @used-by :meth:`TypeResolver.resolve_module_var()`
	# @used-by :meth:`TypeResolver.resolve_symbol_return()`
	def __cached(self, bucket: str, key: Any, compute: Callable[[], TypeLattice]) -> TypeLattice:
		cache, active = self.__caches[bucket]
		if key not in cache and key not in active:
			active.add(key)
			cache[key] = compute()
			active.discard(key)
		return cache.get(key, TypeLattice.UNKNOWN)
	# @used-by :meth:`TypeResolver.__compute_member_attr()`
	# @used-by :meth:`TypeResolver.__compute_recv_call()`
	def __compute_class_field(self, class_key: str, attr: str) -> TypeLattice:
		r = TypeLattice.UNKNOWN
		for ck in self.class_ancestors(class_key):
			if (entries := (ci := self.__idx['classes'][ck])['field_nodes'].get(attr)):
				cf = self.__idx['by_module'][ci['module']]
				imp = {**cf['imports'], **ci['init_imports']}
				ienv = {p: self.resolve_annotation(a, cf, imp, self_ck=ck) for p, a in ci['init_params'].items()}
				ienv[ci.get('init_recv') or 'self'] = TypeLattice.of_instance(ck)
				for ln, le in ci['init_locals'].items():
					if ln not in ienv:
						ienv[ln] = self.__eval_binding_list(le, cf, imp, ienv, ck)
				if not (r := self.__eval_binding_list(entries, cf, imp, ienv, ck)).is_empty():
					break
		return r
	# @used-by :meth:`TypeResolver.__resolve_member_attr()`
	def __compute_member_attr(self, ck: str, attr: str) -> TypeLattice:
		sk, r = (self.find_method(ck, attr), TypeLattice.UNKNOWN)
		if (not sk) or TypeResolver.__PROP_DECS.intersection(self.__idx['symbols'][sk]['decorators']):
			r = TypeLattice.join_all((self.resolve_symbol_return(sk, receiver_ck=ck) if sk else TypeLattice.UNKNOWN, self.__cached('field', (ck, attr), lambda: self.__compute_class_field(ck, attr)), TypeLattice.of_class(f'{ck}.{attr}') if f'{ck}.{attr}' in self.__idx['classes'] else TypeLattice.UNKNOWN))
		return r
	# @used-by :meth:`TypeResolver.__recv_call_ret()`
	def __compute_recv_call(self, ck: str, attr: str) -> TypeLattice:
		if (sk := self.find_method(ck, attr)):
			ret = self.resolve_symbol_return(sk, receiver_ck=ck)
			r = TypeLattice.of_instances(ret.classes).join(self.__dunder_ret(ret.instances, '__call__')) if TypeResolver.__PROP_DECS.intersection(self.__idx['symbols'][sk]['decorators']) else ret
		elif f'{ck}.{attr}' in self.__idx['classes']:
			r = TypeLattice.of_instance(f'{ck}.{attr}')
		else:
			fld = self.__cached('field', (ck, attr), lambda: self.__compute_class_field(ck, attr))
			r = TypeLattice.of_instances(fld.classes).join(self.__dunder_ret(fld.instances, '__call__'))
		return r
	# @used-by :meth:`TypeResolver.resolve_symbol_return()`
	def __compute_sym_return(self, sym_key: str, receiver_ck: str | None) -> TypeLattice:
		r = TypeLattice.UNKNOWN
		if None is not (sym := self.__idx['symbols'].get(sym_key)):
			sf = self.__idx['files'][sym['rel_path']]
			imp = {**sf['imports'], **sym['local_imports']}
			base_ck = f"{sym['module']}.{sym['class_qualname']}" if sym['class_qualname'] else None
			eff_ck = (receiver_ck or base_ck) if sym['recv_kind'] in ('class', 'instance') else None
			rn = sym['node'].returns
			r = self.resolve_annotation(rn, sf, imp, self_ck=eff_ck)
			ok_inf = None is rn or Model.pure_dotted(rn) in TypeResolver.__ANY or (isinstance(rn, ast.Subscript) and any((Model.pure_dotted(n) in TypeResolver.__ANY for n in ast.walk(rn.slice))))
			if r.is_empty() and ok_inf and None is not self.__eval:
				r = self.__eval[1](self, sf, imp, sym['node'].body, self.seed_fn_env(sym['node'], sym, sf, imp, eff_ck), eff_ck)
		return r
	# @used-by :meth:`TypeResolver.__compute_recv_call()`
	# @used-by :meth:`TypeResolver.resolve_call_return()`
	# @used-by :meth:`TypeResolver.resolve_subscript()`
	# @used-by :meth:`TypeResolver.resolve_with_as()`
	def __dunder_ret(self, cks: frozenset[str], dunder: str) -> TypeLattice:
		return TypeLattice.join_all((self.resolve_symbol_return(sk, receiver_ck=ck) for ck in cks if (sk := self.find_method(ck, dunder))))
	# @used-by :meth:`TypeResolver.__compute_class_field()`
	# @used-by :meth:`TypeResolver.resolve_module_var()`
	def __eval_binding_list(self, entries: list[tuple[str, ast.AST, int]] | tuple, finfo: dict, imp: dict[str, str], env: dict[str, TypeLattice], self_ck: str | None) -> TypeLattice:
		r = TypeLattice.UNKNOWN
		for kind, node, idx in entries:
			if 'ann' == kind:
				r = r.join(self.resolve_annotation(node, finfo, imp, self_ck=self_ck))
			elif None is not self.__eval:
				ev = self.__eval[0](self, finfo, imp, node, env, self_ck)
				r = r.join(ev if 'val' == kind else ev.index_val(idx))
		return r
	# @used-by :meth:`TypeResolver.__lookup_cands()`
	def __follow_reexport(self, cand: str, target_map: dict) -> str | None:
		ckey = (cand, target_map is self.__idx['classes'])
		if ckey not in self.__rcache:
			cur, hit, mods = (cand, None, self.__idx['by_module'])
			for _ in range(5):
				if cur in target_map:
					hit = cur
					break
				parts = cur.split('.')
				if not (nxt := next((f"{m}.{'.'.join(parts[s + 1:])}" if s + 1 < len(parts) else m for s in range(len(parts) - 1, 0, -1) if (mf := mods.get('.'.join(parts[:s]))) and (m := mf['imports'].get(parts[s]) or mf['aliases'].get(parts[s]))), None)) or nxt == cur:
					break
				cur = nxt
			self.__rcache[ckey] = hit
		return self.__rcache[ckey]
	# @used-by :meth:`TypeResolver.__resolve_in_map()`
	def __lookup_cands(self, dotted: str, head: str, finfo: dict, cls_qn: str | None, alias: str | None, target_map: dict) -> str | None:
		mod, rest = (finfo['module'], dotted[len(head):])
		cands = [*([] if not (cls_qn and mod) else [f'{mod}.{cls_qn}.{dotted}']), *([alias + rest] if alias else []), *([f'{mod}.{dotted}'] if mod and head in finfo['top_names'] else []), dotted]
		return next((h for c in cands if (h := self.__follow_reexport(c, target_map))), None)
	# @used-by :meth:`TypeResolver.__attr_call_ret()`
	def __recv_call_ret(self, cks: frozenset[str], attr: str) -> TypeLattice:
		return TypeLattice.join_all((self.__cached('call', (ck, attr), lambda c=ck: self.__compute_recv_call(c, attr)) for ck in cks))
	# @used-by :meth:`TypeResolver.__resolve_sub_ann()`
	def __resolve_container_ann(self, outer: str, elts: list[ast.expr], raw_val: ast.AST, finfo: dict, imp: dict[str, str], self_ck: str | None) -> TypeLattice:
		if outer in TypeResolver.__ELEM_W:
			r = TypeLattice.of_elem(self.resolve_annotation(elts[0], finfo, imp, self_ck=self_ck).instances)
		elif outer in TypeResolver.__MAP_W and 1 < len(elts):
			r = TypeLattice.of_map(self.resolve_annotation(elts[0], finfo, imp, self_ck=self_ck).instances, self.resolve_annotation(elts[1], finfo, imp, self_ck=self_ck).instances)
		elif 'Coroutine' == outer and 2 < len(elts):
			r = self.resolve_annotation(elts[2], finfo, imp, self_ck=self_ck)
		else:
			r = TypeLattice.of_instance(self.resolve_class_key(Model.pure_dotted(raw_val), finfo, imp) or '')
		return r
	# @used-by :meth:`TypeResolver.resolve_class_key()`
	# @used-by :meth:`TypeResolver.resolve_dotted_symbol()`
	def __resolve_in_map(self, dotted: str, finfo: dict, imp: dict[str, str], target_map: dict, *, cls_qn: str | None=None) -> str | None:
		r: str | None = None
		if dotted:
			head = dotted.split('.', 1)[0]
			alias = imp.get(head) or finfo['aliases'].get(head)
			r = self.__lookup_cands(dotted, head, finfo, cls_qn, alias, target_map) if alias or cls_qn or head in finfo['top_names'] else (dotted if dotted in target_map else None)
		return r
	# @used-by :meth:`TypeResolver.resolve_attr()`
	def __resolve_member_attr(self, cks: frozenset[str], attr: str) -> TypeLattice:
		return TypeLattice.join_all((self.__cached('attr', (ck, attr), lambda c=ck: self.__compute_member_attr(c, attr)) for ck in cks))
	# @used-by :meth:`TypeResolver.resolve_annotation()`
	def __resolve_sub_ann(self, ann: ast.Subscript, finfo: dict, imp: dict[str, str], self_ck: str | None) -> TypeLattice:
		outer = Model.pure_dotted(ann.value).rsplit('.', 1)[-1]
		elts = list(ann.slice.elts) if isinstance(ann.slice, ast.Tuple) else [ann.slice]
		if outer in TypeResolver.__PASS_W:
			r = self.resolve_annotation(elts[0], finfo, imp, self_ck=self_ck)
		elif outer in TypeResolver.__CM_W:
			r = TypeLattice.of_cm(self.resolve_annotation(elts[0], finfo, imp, self_ck=self_ck).instances)
		elif 'Union' == outer:
			r = TypeLattice.join_all((self.resolve_annotation(el, finfo, imp, self_ck=self_ck) for el in elts))
		elif outer in ('Type', 'type'):
			r = TypeLattice.of_classes(self.resolve_annotation(elts[0], finfo, imp, self_ck=self_ck).instances)
		elif outer in ('Tuple', 'tuple'):
			r = TypeLattice.of_elem(self.resolve_annotation(elts[0], finfo, imp, self_ck=self_ck).instances) if 2 == len(elts) and isinstance(elts[1], ast.Constant) and Ellipsis is elts[1].value else TypeLattice.of_tuple([self.resolve_annotation(el, finfo, imp, self_ck=self_ck).instances for el in elts])
		else:
			r = self.__resolve_container_ann(outer, elts, ann.value, finfo, imp, self_ck)
		return r
	# @used-by :meth:`TypeResolver.resolve_call_return()`
	def __special_call_ret(self, expr: ast.Call, arg_lats: list[TypeLattice], finfo: dict, imp: dict[str, str], env: dict[str, TypeLattice], self_ck: str | None) -> TypeLattice | None:
		r: TypeLattice | None = None
		if isinstance(expr.func, ast.Attribute) and expr.func.attr in ('assertRaises', 'assertRaisesRegex', 'raises') and expr.args:
			r = TypeLattice.of_raises(self.resolve_class_arg(expr.args[0], finfo, imp, env))
		elif isinstance(expr.func, ast.Name) and expr.func.id not in env:
			fn = expr.func.id
			if 'super' == fn and self_ck:
				r = TypeLattice.of_instances(self.direct_bases(self_ck))
			elif fn in TypeResolver.__ITER_B and arg_lats:
				r = arg_lats[0] if ('tuple' == fn and None is not arg_lats[0].tuple_slots) else TypeLattice.of_elem(self.resolve_iter_elem(arg_lats[0]))
			elif 'next' == fn and arg_lats:
				r = TypeLattice.of_instances(self.resolve_iter_elem(arg_lats[0])).join(arg_lats[1] if 1 < len(arg_lats) else TypeLattice.UNKNOWN)
		return r
