# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from typing import Any
# 2026-12-25 "Enforce Journal-mirrored numbered test layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/942
from Df.Harness.Tdd.TestLayoutSpecification import TestLayoutSpecification
# 2026-12-31 "Add SQLite WAL CallGraphCache for Python Xref indexing":
# https://github.com/dmitry-ai/harness/issues/1568
from Df.Harness.Xref.Python.CallGraphCache import CallGraphCache
from Df.Harness.Xref.Python.Model import Model
from Df.Harness.Xref.Python.Overrides import Overrides
from Df.Harness.Xref.Python.ScopeEnv import ScopeEnv
from Df.Harness.Xref.Python.Tags import Tags
from Df.Harness.Xref.Python.TypeLattice import TypeLattice
from Df.Harness.Xref.Python.TypeResolver import TypeResolver
import ast
import gc
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
# 2026-12-25 "Implement Sound Lexical Xref AST type resolver and Tier-0 comment-drift guard": https://github.com/dmitry-ai/harness/issues/922
class Graph:
	__BUILTIN_DUNDER = {'len': '__len__', 'next': '__next__'}
	__ITER_CALLS = frozenset({'all', 'any', 'dict', 'enumerate', 'frozenset', 'iter', 'list', 'max', 'min', 'reversed', 'set', 'sorted', 'sum', 'tuple', 'zip'})
	__PATCH_FNS = frozenset({'mock.patch', 'mock.patch.object', 'unittest.mock.patch', 'unittest.mock.patch.object'})
	__SUB_DUNDER = {ast.Del: '__delitem__', ast.Load: '__getitem__', ast.Store: '__setitem__'}
	__UNITTEST_HOOKS = frozenset({'setUp', 'setUpClass', 'tearDown', 'tearDownClass'})
	# @used-by :func:`agent_tools.xref.python_graph.build_python_call_graph()`
	# @used-by :meth:`Df.Harness.Xref.Python.Syncer.Syncer.check_repo()`
	# @used-by :meth:`Df.Harness.Xref.Python.Syncer.Syncer.sync()`
	# @used-by tests/1–20/1.py::T1::t10
	# @used-by tests/81–100/87.py::T87::t10
	# @used-by tests/81–100/87.py::T87::t11
	# @used-by tests/81–100/87.py::T87::t12
	# @used-by tests/81–100/87.py::T87::t8
	# @used-by tests/81–100/87.py::T87::t9
	def __init__(self, repo_index: dict) -> None:
		self.__repo_index, self.__res = (repo_index, TypeResolver(repo_index))
	# @used-by :func:`agent_tools.xref.python_graph.build_python_call_graph()`
	# @used-by :meth:`Df.Harness.Xref.Python.Syncer.Syncer.check_repo()`
	# @used-by :meth:`Df.Harness.Xref.Python.Syncer.Syncer.sync()`
	# @used-by tests/1–20/1.py::T1::t10
	# @used-by tests/81–100/87.py::T87::t10
	# @used-by tests/81–100/87.py::T87::t11
	# @used-by tests/81–100/87.py::T87::t12
	# @used-by tests/81–100/87.py::T87::t8
	# @used-by tests/81–100/87.py::T87::t9
	def build(self, *, use_cache: bool=True) -> dict[str, set[tuple[str, str]]]:
		used_by: dict[str, set[tuple[str, str]]] = {}
		was_gc = gc.isenabled()
		gc.disable()
		try:
			# 2026-12-31 "Add SQLite WAL CallGraphCache for Python Xref indexing":
			# https://github.com/dmitry-ai/harness/issues/1568
			cache = self.__repo_index.get('cache') if use_cache else None
			if None is not cache:
				self.__scan_cached_files(cache, used_by)
			else:
				unh = [f for f in self.__repo_index['files'].values() if None is f['tree'] and None is f['syntax_error']]
				if unh:
					CallGraphCache.hydrate_closure(self.__repo_index, unh, Model.index_file)
				for finfo in self.__repo_index['files'].values():
					self.__scan_file_calls(finfo, used_by)
			Graph.__add_uses_edges(self.__repo_index, used_by)
			self.__add_override_and_test_edges(used_by)
		finally:
			if was_gc:
				gc.enable()
		return used_by
	# 2026-12-20 "Support Python data-model Xref edges and linked-worktree full-suite guard": https://github.com/dmitry-ai/harness/issues/796
	# 2026-12-25 "Implement Sound Lexical Xref AST type resolver and Tier-0 comment-drift guard": https://github.com/dmitry-ai/harness/issues/922
	# @used-by :meth:`Graph.__add_method_framework_edges()`
	def __add_datamodel_edges(self, finfo: dict, cinfo: dict, dinfo: dict, skey: str, used_by: dict[str, set[tuple[str, str]]]) -> None:
		mod, name = (finfo['module'], dinfo['name'])
		if '__post_init__' == name and any((d in ('dataclass', 'dataclasses.dataclass') for d in cinfo.get('decorators') or ())):
			Graph.__add_edge(used_by, skey, 'dataclasses', 'mod')
		elif '__init_subclass__' == name:
			Graph.__add_edge(used_by, skey, mod, 'mod')
		elif '__set_name__' == name:
			self.__link_descriptor_owners(f"{mod}.{dinfo['class_qualname']}", skey, used_by)
		elif 'find_spec' == name and Graph.__inherits_meta_path_finder(finfo, cinfo):
			Graph.__add_edge(used_by, skey, 'importlib.abc', 'mod')
	# @used-by :meth:`Graph.__add_override_and_test_edges()`
	def __add_def_framework_edge(self, finfo: dict, dinfo: dict, is_test_mod: bool, used_by: dict[str, set[tuple[str, str]]]) -> None:
		mod, skey = (finfo['module'], dinfo.get('symbol_key') or f"{finfo['module']}.{dinfo['qualname']}")
		if dinfo['is_nested'] and dinfo['parent_resolvable']:
			p_key = f"{mod}.{dinfo['parent_resolvable']}"
			Graph.__add_edge(used_by, skey, p_key, self.__repo_index['symbols'].get(p_key, {}).get('kind', 'func'))
		elif dinfo['is_method'] and dinfo['class_qualname']:
			self.__add_method_framework_edges(finfo, dinfo, skey, used_by)
		elif is_test_mod and dinfo['name'].startswith(('pytest_', 'test_')):
			Graph.__add_edge(used_by, skey, 'pytest', 'external')
		elif '__getattr__' == dinfo['name']:
			Graph.__add_edge(used_by, skey, mod, 'mod')
	# @used-by :meth:`Graph.__add_def_framework_edge()`
	def __add_method_framework_edges(self, finfo: dict, dinfo: dict, skey: str, used_by: dict[str, set[tuple[str, str]]]) -> None:
		if None is not (cinfo := finfo['classes'].get(dinfo['class_qualname'])):
			# 2026-12-25 "Enforce Journal-mirrored numbered test layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/942
			is_ut_meth = dinfo['name'].startswith('test_') or dinfo['name'] in Graph.__UNITTEST_HOOKS or TestLayoutSpecification.is_numbered_test_method(cinfo['name'], dinfo['name'], finfo['rel_path'])
			if Overrides.is_unittest_testcase_subclass(finfo, cinfo, self.__repo_index) and is_ut_meth:
				Graph.__add_edge(used_by, skey, 'unittest', 'mod')
			if None is not (ov := Overrides(finfo, cinfo, self.__repo_index).find_overridden_method(dinfo['name'])) and ov not in self.__repo_index['symbols'] and (not dinfo['name'].startswith('__')):
				Graph.__add_edge(used_by, skey, ov, 'meth')
			self.__add_datamodel_edges(finfo, cinfo, dinfo, skey, used_by)
	# @used-by :meth:`Graph.build()`
	def __add_override_and_test_edges(self, used_by: dict[str, set[tuple[str, str]]]) -> None:
		for finfo in self.__repo_index['files'].values():
			for dinfo in finfo['defs']:
				self.__add_def_framework_edge(finfo, dinfo, finfo['rel_path'].startswith('tests/'), used_by)
		for base_key, acc_keys in (self.__repo_index.get('property_accessors') or {}).items():
			for acc_key in acc_keys:
				used_by.setdefault(acc_key, set()).update({c for c in used_by.get(base_key, ()) if c[0] != acc_key})
	# @used-by :meth:`Graph.__emit_node()`
	def __emit_attr(self, node: ast.Attribute, base_lat: TypeLattice, env: dict[str, TypeLattice], imp: dict[str, str], ctx: dict) -> None:
		if base_lat.instances or base_lat.classes:
			for ck in base_lat.instances | base_lat.classes:
				if (sk := self.__res.find_method(ck, node.attr)):
					Graph.__add_edge(ctx['used_by'], sk, ctx['caller'][0], ctx['caller'][1])
				elif isinstance(node.ctx, ast.Load) and ck in base_lat.instances and (not self.__res.has_known_attr(ck, node.attr)) and (ga := self.__res.find_method(ck, '__getattr__')):
					Graph.__add_edge(ctx['used_by'], ga, ctx['caller'][0], ctx['caller'][1])
		elif (dotted := Model.pure_dotted(node)) and dotted.split('.')[0] not in env and (hit := self.__res.resolve_dotted_symbol(dotted, ctx['finfo'], imp)):
			Graph.__add_edge(ctx['used_by'], hit, ctx['caller'][0], ctx['caller'][1])
	# @used-by :meth:`Graph.__emit_protocol()`
	def __emit_block_protocol(self, node: ast.AST, payload: Any, ctx: dict) -> None:
		if isinstance(node, (ast.For, ast.AsyncFor, ast.comprehension)):
			self.__link_many(payload.instances, ('__aiter__' if isinstance(node, ast.AsyncFor) or getattr(node, 'is_async', 0) else '__iter__',), ctx)
		elif isinstance(node, (ast.With, ast.AsyncWith)):
			for cm in payload:
				self.__link_many(cm.instances, ('__aenter__', '__aexit__') if isinstance(node, ast.AsyncWith) else ('__enter__', '__exit__'), ctx)
	# @used-by :meth:`Graph.__emit_call()`
	def __emit_builtin_dunder(self, node: ast.Call, arg_lats: list[TypeLattice], env: dict[str, TypeLattice], ctx: dict) -> None:
		if ast.Name is type(node.func) and arg_lats and node.func.id not in env and (dunder := Graph.__BUILTIN_DUNDER.get(fn := node.func.id) or ('__iter__' if fn in Graph.__ITER_CALLS else '')):
			for al in (arg_lats if 'zip' == fn else arg_lats[:1]):
				self.__link_many(al.instances, (dunder,), ctx)
	# @used-by :meth:`Graph.__emit_node()`
	def __emit_call(self, node: ast.Call, payload: tuple, env: dict[str, TypeLattice], imp: dict[str, str], ctx: dict) -> None:
		func_lat, recv_lat, arg_lats, kw_lats = payload
		self.__link_many(func_lat.classes, ('__init__',), ctx)
		self.__link_many(func_lat.instances, ('__call__',), ctx)
		self.__emit_builtin_dunder(node, arg_lats, env, ctx)
		if not (recv_lat.instances or recv_lat.classes):
			self.__emit_patch_cls(node, arg_lats, kw_lats, env, imp, ctx)
		if None is not ctx['hints']:
			self.__record_hints(node, recv_lat, arg_lats, kw_lats, env, imp, ctx)
	# @used-by :meth:`Graph.__emit_node()`
	def __emit_name(self, node: ast.Name, env: dict[str, TypeLattice], imp: dict[str, str], ctx: dict) -> None:
		if node.id not in env:
			cls_hit = f"{ctx['finfo']['module']}.{ctx['cls_qn']}.{node.id}" if ctx['cls_qn'] and ctx['in_cls_body'] else ''
			if None is not (hit := cls_hit if cls_hit in self.__repo_index['symbols'] else self.__res.resolve_dotted_symbol(node.id, ctx['finfo'], imp)):
				Graph.__add_edge(ctx['used_by'], hit, ctx['caller'][0], ctx['caller'][1])
	# @used-by :meth:`Graph.__scan_module_top()`
	# @used-by :meth:`Graph.__walk_class_body()`
	# @used-by :meth:`Graph.__walk_def()`
	def __emit_node(self, node: ast.AST, payload: Any, env: dict[str, TypeLattice], imp: dict[str, str], ctx: dict) -> None:
		t = type(node)
		if ast.Attribute is t:
			self.__emit_attr(node, payload, env, imp, ctx)
		elif ast.Name is t:
			self.__emit_name(node, env, imp, ctx)
		elif ast.Call is t:
			self.__emit_call(node, payload, env, imp, ctx)
		else:
			self.__emit_protocol(node, payload, ctx)
	# @used-by :meth:`Graph.__emit_call()`
	def __emit_patch_cls(self, node: ast.Call, arg_lats: list[TypeLattice], kw_lats: dict[str, TypeLattice], env: dict[str, TypeLattice], imp: dict[str, str], ctx: dict) -> None:
		if (dotted := Model.pure_dotted(node.func)) and (head := dotted.split('.')[0]) not in env:
			exp = imp[head] + dotted[len(head):] if head in imp else dotted
			if exp in Graph.__PATCH_FNS:
				idx = 2 if exp.endswith('.object') else 1
				rep = kw_lats.get('new') or (arg_lats[idx] if idx < len(arg_lats) else TypeLattice.UNKNOWN)
				for ck in rep.classes:
					self.__link_many(frozenset((ck,)), tuple(self.__repo_index['classes'].get(ck, {}).get('methods', ())), ctx)
	# @used-by :meth:`Graph.__emit_node()`
	def __emit_protocol(self, node: ast.AST, payload: Any, ctx: dict) -> None:
		if ast.Subscript is type(node):
			self.__link_many(payload.instances, (Graph.__SUB_DUNDER.get(type(node.ctx), '__getitem__'),), ctx)
		elif ast.Compare is type(node):
			for op, r_lat in payload:
				if isinstance(op, (ast.In, ast.NotIn)):
					self.__link_many(r_lat.instances, ('__contains__',), ctx)
		else:
			self.__emit_block_protocol(node, payload, ctx)
	# @used-by :meth:`Graph.__record_hints()`
	def __hint_targets(self, node: ast.Call, recv_lat: TypeLattice, env: dict[str, TypeLattice], imp: dict[str, str], ctx: dict) -> list[str]:
		local_syms, r = (ctx['local_syms'], [])
		if ast.Name is type(node.func) and node.func.id not in env and (sk := self.__res.resolve_dotted_symbol(node.func.id, ctx['finfo'], imp)) and sk in local_syms:
			r = [sk]
		elif ast.Attribute is type(node.func) and (recv_lat.instances or recv_lat.classes):
			r = [sk for ck in recv_lat.instances | recv_lat.classes if (sk := self.__res.find_method(ck, node.func.attr)) and sk in local_syms]
		return r
	# @used-by :meth:`Graph.__add_datamodel_edges()`
	def __link_descriptor_owners(self, desc_ckey: str, skey: str, used_by: dict[str, set[tuple[str, str]]]) -> None:
		for oc in self.__repo_index['classes'].values():
			of = self.__repo_index['by_module'][oc['module']]
			if any((desc_ckey == self.__res.resolve_class_key(rc, of, of['imports']) for rc in (oc.get('desc_attrs') or {}).values())):
				Graph.__add_edge(used_by, skey, oc['module'], 'mod')
	# @used-by :meth:`Graph.__emit_block_protocol()`
	# @used-by :meth:`Graph.__emit_builtin_dunder()`
	# @used-by :meth:`Graph.__emit_call()`
	# @used-by :meth:`Graph.__emit_patch_cls()`
	# @used-by :meth:`Graph.__emit_protocol()`
	def __link_many(self, cks: frozenset[str], attrs: tuple[str, ...], ctx: dict) -> None:
		for ck in cks:
			for attr in attrs:
				if (sk := self.__res.find_method(ck, attr)):
					Graph.__add_edge(ctx['used_by'], sk, ctx['caller'][0], ctx['caller'][1])
	# @used-by :meth:`Graph.__scan_module_top()`
	def __record_all_exports(self, stmt: ast.Assign, finfo: dict, caller: tuple[str, str], used_by: dict[str, set[tuple[str, str]]]) -> None:
		if any((isinstance(t, ast.Name) and '__all__' == t.id for t in stmt.targets)) and isinstance(stmt.value, (ast.List, ast.Tuple, ast.Set)):
			for elt in stmt.value.elts:
				if isinstance(elt, ast.Constant) and isinstance(elt.value, str) and (hit := self.__res.resolve_dotted_symbol(elt.value, finfo, finfo['imports'])):
					Graph.__add_edge(used_by, hit, caller[0], caller[1])
	# @used-by :meth:`Graph.__emit_call()`
	def __record_hints(self, node: ast.Call, recv_lat: TypeLattice, arg_lats: list[TypeLattice], kw_lats: dict[str, TypeLattice], env: dict[str, TypeLattice], imp: dict[str, str], ctx: dict) -> None:
		for sk in self.__hint_targets(node, recv_lat, env, imp, ctx):
			td = ctx['local_syms'][sk]
			off = 1 if 'class' == td['recv_kind'] or ('instance' == td['recv_kind'] and bool(recv_lat.instances)) else 0
			args = (*td['node'].args.posonlyargs, *td['node'].args.args)[off:]
			unann = {a.arg for a in (*args, *td['node'].args.kwonlyargs) if None is a.annotation}
			if unann:
				for pname, alat in (*zip((a.arg for a in args), arg_lats), *((k, v) for k, v in kw_lats.items() if k)):
					if pname in unann and (not alat.is_empty()):
						hm = ctx['hints'].setdefault(sk, {})
						hm[pname] = hm.get(pname, TypeLattice.UNKNOWN).join(alat)
	# 2026-12-31 "Add SQLite WAL CallGraphCache for Python Xref indexing":
	# https://github.com/dmitry-ai/harness/issues/1568
	# @used-by :meth:`Graph.build()`
	def __scan_cached_files(self, cache: CallGraphCache, used_by: dict[str, set[tuple[str, str]]]) -> None:
		mod_sigs = {m: f.get('_export_sig', '') for m, f in self.__repo_index['by_module'].items()}
		dirty: list[dict] = []
		for finfo in self.__repo_index['files'].values():
			cached = cache.get_edges(finfo, mod_sigs)
			if None is cached:
				dirty.append(finfo)
			else:
				for tgt, ck, kd in cached:
					Graph.__add_edge(used_by, tgt, ck, kd)
		if dirty:
			CallGraphCache.hydrate_closure(self.__repo_index, dirty, Model.index_file)
			for finfo in dirty:
				local_used: dict[str, set[tuple[str, str]]] = {}
				self.__scan_file_calls(finfo, local_used)
				for tgt, callers in local_used.items():
					used_by.setdefault(tgt, set()).update(callers)
				dep_mods = CallGraphCache.collect_dep_modules(finfo, self.__repo_index, local_used)
				cache.put_edges(finfo, (dep_mods, CallGraphCache.compute_dep_sig(dep_mods, mod_sigs)), local_used)
		cache.flush()
	# @used-by :meth:`Graph.__scan_cached_files()`
	# @used-by :meth:`Graph.build()`
	def __scan_file_calls(self, finfo: dict, used_by: dict[str, set[tuple[str, str]]]) -> None:
		if None is not finfo['tree']:
			local_syms, hints = ({d['symbol_key']: d for d in finfo['defs'] if not d['is_nested']}, {})
			self.__scan_module_top(finfo['tree'], finfo, local_syms, hints, used_by)
			for dinfo in local_syms.values():
				self.__walk_def(dinfo, finfo, local_syms, hints, used_by)
			for sk, ph in hints.items():
				self.__walk_def(local_syms[sk], finfo, local_syms, None, used_by, param_hints=ph)
	# @used-by :meth:`Graph.__scan_file_calls()`
	def __scan_module_top(self, tree: ast.Module, finfo: dict, local_syms: dict, hints: dict, used_by: dict[str, set[tuple[str, str]]]) -> None:
		m_ctx = {'caller': (finfo['module'], 'mod'), 'cls_qn': None, 'finfo': finfo, 'hints': hints, 'in_cls_body': False, 'local_syms': local_syms, 'used_by': used_by}
		m_se, m_env = (ScopeEnv(self.__res, finfo, emit=lambda n, p, e, i: self.__emit_node(n, p, e, i, m_ctx)), {})
		for stmt in tree.body:
			if isinstance(stmt, ast.Assign):
				self.__record_all_exports(stmt, finfo, m_ctx['caller'], used_by)
			if isinstance(stmt, ast.ClassDef):
				self.__walk_class_body(stmt, '', finfo, m_ctx, m_se, m_env)
			elif not isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
				m_se.walk_stmts([stmt], m_env, skip_defs=True)
	# @used-by :meth:`Graph.__scan_module_top()`
	def __walk_class_body(self, cls_node: ast.ClassDef, prefix: str, finfo: dict, m_ctx: dict, m_se: ScopeEnv, m_env: dict) -> None:
		for expr in (*cls_node.decorator_list, *cls_node.bases):
			m_se.walk_expr(expr, m_env)
		cqn = f'{prefix}.{cls_node.name}' if prefix else cls_node.name
		c_ctx = {**m_ctx, 'cls_qn': cqn, 'in_cls_body': True}
		c_se, c_env = (ScopeEnv(self.__res, finfo, cls_qn=cqn, emit=lambda n, p, e, i, c=c_ctx: self.__emit_node(n, p, e, i, c), in_cls_body=True), {})
		for sub in cls_node.body:
			if isinstance(sub, ast.ClassDef):
				self.__walk_class_body(sub, cqn, finfo, m_ctx, c_se, c_env)
			elif not isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)):
				c_se.walk_stmts([sub], c_env, skip_defs=True)
	# @used-by :meth:`Graph.__scan_file_calls()`
	def __walk_def(self, dinfo: dict, finfo: dict, local_syms: dict, hints: dict | None, used_by: dict[str, set[tuple[str, str]]], *, param_hints: dict[str, TypeLattice] | None=None) -> None:
		ctx = {'caller': (f"{finfo['module']}.{dinfo['qualname']}", dinfo['kind']), 'cls_qn': dinfo['class_qualname'], 'finfo': finfo, 'hints': hints, 'in_cls_body': False, 'local_syms': local_syms, 'used_by': used_by}
		ScopeEnv(self.__res, finfo, cls_qn=dinfo['class_qualname'], emit=lambda n, p, e, i: self.__emit_node(n, p, e, i, ctx)).walk_function(dinfo['node'], dinfo, param_hints=param_hints)
	# @used-by :meth:`Graph.__add_datamodel_edges()`
	# @used-by :meth:`Graph.__add_def_framework_edge()`
	# @used-by :meth:`Graph.__add_method_framework_edges()`
	# @used-by :meth:`Graph.__add_uses_edges()`
	# @used-by :meth:`Graph.__emit_attr()`
	# @used-by :meth:`Graph.__emit_name()`
	# @used-by :meth:`Graph.__link_descriptor_owners()`
	# @used-by :meth:`Graph.__link_many()`
	# @used-by :meth:`Graph.__record_all_exports()`
	# @used-by :meth:`Graph.__scan_cached_files()`
	@staticmethod
	def __add_edge(used_by: dict[str, set[tuple[str, str]]], target_key: str, caller_key: str, caller_kind: str) -> None:
		if target_key != caller_key:
			used_by.setdefault(target_key, set()).add((caller_key, caller_kind))
	# @used-by :meth:`Graph.build()`
	@staticmethod
	def __add_uses_edges(repo_index: dict, used_by: dict[str, set[tuple[str, str]]]) -> None:
		for finfo in repo_index['files'].values():
			for item in Tags.collect_file_uses(finfo):
				# 2026-12-25 "Emit repo-relative nodeids instead of invalid Sphinx roles for numbered tests": https://github.com/dmitry-ai/harness/issues/944
				res = Tags.resolve_sphinx_target(item['sphinx_target'], finfo['module'], repo_index) if item['sphinx_target'] else Tags.resolve_py_nodeid(item['raw_value'], repo_index)
				if res[0] and res[1] in repo_index['symbols']:
					Graph.__add_edge(used_by, res[1], item['caller_key'], item['caller_kind'])
	# @used-by :meth:`Graph.__add_datamodel_edges()`
	@staticmethod
	def __inherits_meta_path_finder(finfo: dict, cinfo: dict) -> bool:
		imp = finfo['imports']
		return any((('importlib.abc.MetaPathFinder' == (imp[b.split('.')[0]] + b[len(b.split('.')[0]):] if b.split('.')[0] in imp else b)) for b in cinfo.get('bases') or ()))
