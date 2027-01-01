# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
# 2026-12-31 "Add SQLite WAL CallGraphCache for Python Xref indexing":
# https://github.com/dmitry-ai/harness/issues/1568
from Df.Harness.Xref.Python.CallGraphCache import CallGraphCache
import ast
import gc
import os
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
class Model:
	__COMPOUND_T = frozenset({ast.AsyncFor, ast.AsyncWith, ast.For, ast.If, ast.Try, ast.While, ast.With, getattr(ast, 'Match', ast.If), getattr(ast, 'TryStar', ast.Try)})
	SKIP_PARTS = frozenset({'.git', '.venv', '__pycache__', 'build', 'dist', 'node_modules', 'venv', 'ꘖ', 'ꙮ'})
	# @used-by :func:`agent_tools.xref.python_model.build_python_repo_index()`
	# @used-by :meth:`Df.Harness.Xref.Python.Syncer.Syncer.check_repo()`
	# @used-by :meth:`Df.Harness.Xref.Python.Syncer.Syncer.sync()`
	# @used-by tests/1–20/1.py::T1::t10
	# @used-by tests/1–20/1.py::T1::t7
	# @used-by tests/81–100/87.py::T87::t10
	# @used-by tests/81–100/87.py::T87::t11
	# @used-by tests/81–100/87.py::T87::t12
	# @used-by tests/81–100/87.py::T87::t8
	# @used-by tests/81–100/87.py::T87::t9
	def __init__(self, repo_root: Path, *, overrides_map: dict[str, str] | None=None) -> None:
		self.__repo_root, self.__overrides_map = (Path(repo_root).resolve(), overrides_map)
	# @used-by :func:`agent_tools.xref.python_model.build_python_repo_index()`
	# @used-by :meth:`Df.Harness.Xref.Python.Syncer.Syncer.check_repo()`
	# @used-by :meth:`Df.Harness.Xref.Python.Syncer.Syncer.sync()`
	# @used-by tests/1–20/1.py::T1::t10
	# @used-by tests/1–20/1.py::T1::t7
	# @used-by tests/81–100/87.py::T87::t10
	# @used-by tests/81–100/87.py::T87::t11
	# @used-by tests/81–100/87.py::T87::t12
	# @used-by tests/81–100/87.py::T87::t8
	# @used-by tests/81–100/87.py::T87::t9
	def build_repo_index(self, *, use_cache: bool=True) -> dict:
		# 2026-12-31 "Add SQLite WAL CallGraphCache for Python Xref indexing":
		# https://github.com/dmitry-ai/harness/issues/1568
		cache = CallGraphCache(self.__repo_root) if use_cache else None
		idx = {'by_module': {}, 'cache': cache, 'classes': {}, 'files': {}, 'methods_by_name': {}, 'property_accessors': {}, 'repo_root': self.__repo_root, 'symbols': {}}
		was_gc = gc.isenabled()
		gc.disable()
		try:
			for rel, mod, src in Model.discover_files(self.__repo_root, overrides_map=self.__overrides_map):
				finfo = cache.load_or_index((rel, mod), src, self.__stat_if_disk(rel), Model.index_file) if None is not cache else Model.index_file(rel, mod, src)
				Model.__register_file(finfo, idx)
		finally:
			if was_gc:
				gc.enable()
		return idx
	# 2026-12-31 "Add SQLite WAL CallGraphCache for Python Xref indexing":
	# https://github.com/dmitry-ai/harness/issues/1568
	# @used-by :meth:`Model.build_repo_index()`
	def __stat_if_disk(self, rel: str) -> tuple[int, int] | None:
		r: tuple[int, int] | None = None
		if not (self.__overrides_map and rel in {Path(k).as_posix() for k in self.__overrides_map}):
			try:
				st = (self.__repo_root / rel).stat()
				r = (st.st_mtime_ns, st.st_size)
			except OSError:
				r = None
		return r
	# 2026-12-25 "Implement Sound Lexical Xref AST type resolver and Tier-0 comment-drift guard": https://github.com/dmitry-ai/harness/issues/922
	# @used-by :meth:`Model.__walk_class()`
	@staticmethod
	def __collect_class_members(cls_node: ast.ClassDef, module_name: str, is_pkg: bool) -> dict:
		attrs, desc_attrs, field_nodes, init_params, init_imports, init_locals, init_recv = ({}, {}, {}, {}, {}, {}, 'self')
		for item in cls_node.body:
			if isinstance(item, ast.AnnAssign):
				Model.__record_ann_binding(item, field_nodes, attrs=desc_attrs)
			elif isinstance(item, ast.Assign):
				Model.__record_assign_binding(item, field_nodes, attrs=desc_attrs)
			elif isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and '__init__' == item.name:
				init_recv = Model.__scan_init(item, module_name, is_pkg, attrs, field_nodes, init_params, init_imports, init_locals)
		return {'attrs': attrs, 'desc_attrs': desc_attrs, 'field_nodes': field_nodes, 'init_imports': init_imports, 'init_locals': init_locals, 'init_params': init_params, 'init_recv': init_recv}
	# 2026-12-25 "Implement Sound Lexical Xref AST type resolver and Tier-0 comment-drift guard": https://github.com/dmitry-ai/harness/issues/922
	# @used-by :meth:`Model.index_file()`
	@staticmethod
	def __collect_file_ast(tree: ast.Module, module_name: str, is_pkg: bool, lines: list[str]) -> tuple[dict[str, str], dict[str, dict], list[dict], set[str], dict[str, str], dict]:
		imports, classes, defs, top_names, aliases, top_nodes = ({}, {}, [], set(), {}, {})
		for stmt in tree.body:
			if isinstance(stmt, (ast.Assign, ast.AnnAssign)):
				Model.__record_top_stmt(stmt, top_names, aliases, top_nodes)
			elif type(stmt) in Model.__COMPOUND_T or isinstance(stmt, (ast.Import, ast.ImportFrom)):
				for sub in Model.__iter_own_stmts([stmt]):
					Model.add_import_node(sub, module_name, is_pkg, imports)
		ctx = {'classes': classes, 'defs': defs, 'imports': imports, 'is_pkg': is_pkg, 'lines': lines, 'module': module_name}
		Model.__walk_body(tree.body, '', None, None, top_names, ctx)
		return (imports, classes, defs, top_names, aliases, top_nodes)
	# 2026-12-25 "Implement Sound Lexical Xref AST type resolver and Tier-0 comment-drift guard": https://github.com/dmitry-ai/harness/issues/922
	# @used-by :meth:`Model.__collect_file_ast()`
	# @used-by :meth:`Model.__scan_init()`
	@staticmethod
	def __iter_own_stmts(stmts: list[ast.stmt]) -> list[ast.stmt]:
		out, stack = ([], list(reversed(stmts)))
		while stack:
			cur = stack.pop()
			if not isinstance(cur, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
				out.append(cur)
				Model.__push_child_stmts(cur, stack)
		return out
	# 2026-12-25 "Implement Sound Lexical Xref AST type resolver and Tier-0 comment-drift guard": https://github.com/dmitry-ai/harness/issues/922
	# @used-by :meth:`Model.__walk_func()`
	@staticmethod
	def __make_def_dict(node: ast.FunctionDef | ast.AsyncFunctionDef, prefix: str, class_qn: str | None, parent_res: str | None, ctx: dict, loc_imp: dict[str, str]) -> dict:
		dec_line = min((int(d.lineno) for d in node.decorator_list), default=int(node.lineno))
		dec_names = [Model.expr_dotted(d) for d in node.decorator_list]
		ov_idx = [i for i, n in enumerate(dec_names) if n in ('override', 'typing.override')]
		raw_line = ctx['lines'][dec_line - 1] if 1 <= dec_line <= len(ctx['lines']) else ''
		is_method = None is not class_qn and None is parent_res
		recv_kind, recv_param = Model.__receiver_meta(node, dec_names, is_method)
		return {'accessor': next((s for n in dec_names for s in ('deleter', 'setter') if n.endswith(f'.{s}')), None) if is_method else None, 'class_qualname': class_qn, 'dec_lineno': dec_line, 'decorators': dec_names, 'end_lineno': int(getattr(node, 'end_lineno', node.lineno) or node.lineno), 'has_override': bool(ov_idx), 'indent': raw_line[:len(raw_line) - len(raw_line.lstrip(' \t'))], 'is_method': is_method, 'is_nested': None is not parent_res, 'kind': 'meth' if is_method else 'func', 'lineno': int(node.lineno), 'local_imports': loc_imp, 'name': node.name, 'node': node, 'override_valid_pos': (not ov_idx) or (len(dec_names) - 1 == ov_idx[-1]), 'parent_resolvable': parent_res, 'qualname': f'{prefix}.{node.name}' if prefix else node.name, 'recv_kind': recv_kind, 'recv_param': recv_param}
	# 2026-12-25 "Implement Sound Lexical Xref AST type resolver and Tier-0 comment-drift guard": https://github.com/dmitry-ai/harness/issues/922
	# @used-by :meth:`Model.__iter_own_stmts()`
	# @used-by :meth:`Model.__walk_func()`
	@staticmethod
	def __push_child_stmts(cur: ast.AST, stack: list[ast.stmt]) -> None:
		if type(cur) in Model.__COMPOUND_T:
			for attr in ('finalbody', 'orelse', 'body'):
				stack.extend(reversed(getattr(cur, attr, ())))
			for item in (*reversed(getattr(cur, 'cases', ())), *reversed(getattr(cur, 'handlers', ()))):
				stack.extend(reversed(item.body))
	# 2026-12-25 "Implement Sound Lexical Xref AST type resolver and Tier-0 comment-drift guard": https://github.com/dmitry-ai/harness/issues/922
	# @used-by :meth:`Model.__make_def_dict()`
	@staticmethod
	def __receiver_meta(node: ast.FunctionDef | ast.AsyncFunctionDef, dec_names: list[str], is_method: bool) -> tuple[str, str | None]:
		r: tuple[str, str | None] = ('none', None)
		if is_method and (not any(('staticmethod' == d or d.endswith('.staticmethod') for d in dec_names))):
			is_cls = node.name in ('__new__', '__init_subclass__') or any(('classmethod' == d or d.endswith('.classmethod') for d in dec_names))
			pos = (*node.args.posonlyargs, *node.args.args)
			r = ('class' if is_cls else 'instance', pos[0].arg if pos else None)
		return r
	# 2026-12-25 "Implement Sound Lexical Xref AST type resolver and Tier-0 comment-drift guard": https://github.com/dmitry-ai/harness/issues/922
	# @used-by :meth:`Model.__collect_class_members()`
	# @used-by :meth:`Model.__record_top_stmt()`
	# @used-by :meth:`Model.__scan_init()`
	@staticmethod
	def __record_ann_binding(stmt: ast.AnnAssign, out: dict, *, recv: str | None=None, attrs: dict[str, str] | None=None) -> None:
		if (key := Model.__target_key(stmt.target, recv)):
			out.setdefault(key, []).append(('ann', stmt.annotation, -1))
			if None is not stmt.value:
				out[key].append(('val', stmt.value, -1))
			if None is not attrs and isinstance(stmt.value, ast.Call) and (cn := Model.expr_dotted(stmt.value.func)):
				attrs[key] = cn
	# 2026-12-25 "Implement Sound Lexical Xref AST type resolver and Tier-0 comment-drift guard": https://github.com/dmitry-ai/harness/issues/922
	# @used-by :meth:`Model.__collect_class_members()`
	# @used-by :meth:`Model.__record_top_stmt()`
	# @used-by :meth:`Model.__scan_init()`
	@staticmethod
	def __record_assign_binding(stmt: ast.Assign, out: dict, *, recv: str | None=None, attrs: dict[str, str] | None=None) -> None:
		cn = Model.expr_dotted(stmt.value.func) if None is not attrs and isinstance(stmt.value, ast.Call) else ''
		for tgt in stmt.targets:
			if isinstance(tgt, (ast.Tuple, ast.List)):
				Model.__record_tuple_bindings(tgt.elts, stmt.value, recv, out)
			elif (key := Model.__target_key(tgt, recv)):
				out.setdefault(key, []).append(('val', stmt.value, -1))
				if None is not attrs and cn:
					attrs[key] = cn
	# 2026-12-25 "Implement Sound Lexical Xref AST type resolver and Tier-0 comment-drift guard": https://github.com/dmitry-ai/harness/issues/922
	# @used-by :meth:`Model.__collect_file_ast()`
	@staticmethod
	def __record_top_stmt(stmt: ast.Assign | ast.AnnAssign, top_names: set[str], aliases: dict[str, str], top_nodes: dict) -> None:
		if isinstance(stmt, ast.AnnAssign):
			Model.__record_ann_binding(stmt, top_nodes)
			tgts, rhs = ([stmt.target], '')
		else:
			Model.__record_assign_binding(stmt, top_nodes)
			tgts, rhs = (stmt.targets, Model.pure_dotted(stmt.value))
		for tgt in tgts:
			if isinstance(tgt, ast.Name):
				top_names.add(tgt.id)
				if rhs:
					aliases[tgt.id] = rhs
	# 2026-12-25 "Implement Sound Lexical Xref AST type resolver and Tier-0 comment-drift guard": https://github.com/dmitry-ai/harness/issues/922
	# @used-by :meth:`Model.__record_assign_binding()`
	@staticmethod
	def __record_tuple_bindings(elts: list[ast.expr], rhs: ast.expr, recv: str | None, out: dict) -> None:
		rhs_elts = rhs.elts if isinstance(rhs, (ast.Tuple, ast.List)) and len(rhs.elts) == len(elts) else None
		for idx, el in enumerate(elts):
			if (key := Model.__target_key(el, recv)):
				out.setdefault(key, []).append(('val', rhs_elts[idx], -1) if None is not rhs_elts else ('slot', rhs, idx))
	# 2026-12-25 "Implement Sound Lexical Xref AST type resolver and Tier-0 comment-drift guard": https://github.com/dmitry-ai/harness/issues/922
	# @used-by :meth:`Model.build_repo_index()`
	@staticmethod
	def __register_file(finfo: dict, idx: dict) -> None:
		# 2026-12-31 "Add SQLite WAL CallGraphCache for Python Xref indexing":
		# https://github.com/dmitry-ai/harness/issues/1568
		rel, mod = (finfo['rel_path'], finfo['module'])
		idx['files'][rel] = idx['by_module'][mod] = finfo
		idx['classes'].update({f'{mod}.{cqn}': {**ci, 'module': mod, 'rel_path': rel} for cqn, ci in finfo['classes'].items()})
		for dinfo in finfo['defs']:
			base_key, acc = (f"{mod}.{dinfo['qualname']}", dinfo.get('accessor'))
			dinfo['symbol_key'] = skey = f'{base_key}#{acc}' if acc else base_key
			idx['symbols'][skey] = {**dinfo, 'module': mod, 'rel_path': rel}
			if acc:
				idx['property_accessors'].setdefault(base_key, []).append(skey)
			elif dinfo['is_method']:
				idx['methods_by_name'].setdefault(dinfo['name'], []).append(skey)
	# @used-by :meth:`Model.add_import_node()`
	@staticmethod
	def __resolve_relative_module(module_name: str, is_pkg: bool, level: int, sub: str) -> str:
		r = sub
		if 0 < level:
			parts = module_name.split('.') if module_name else []
			base = parts if is_pkg else parts[:-1]
			prefix = '.'.join(base[:-(level - 1)] if 1 < level else base)
			r = f'{prefix}.{sub}' if prefix and sub else (prefix or sub)
		return r
	# 2026-12-25 "Implement Sound Lexical Xref AST type resolver and Tier-0 comment-drift guard": https://github.com/dmitry-ai/harness/issues/922
	# @used-by :meth:`Model.__collect_class_members()`
	@staticmethod
	def __scan_init(init_node: ast.FunctionDef | ast.AsyncFunctionDef, module_name: str, is_pkg: bool, attrs: dict[str, str], field_nodes: dict, init_params: dict[str, ast.AST | None], init_imports: dict[str, str], init_locals: dict) -> str:
		pos = [*init_node.args.posonlyargs, *init_node.args.args]
		recv = pos[0].arg if pos else 'self'
		init_params.update({**dict.fromkeys(Model.fn_param_names(init_node), None), **{a.arg: a.annotation for a in (*pos, *init_node.args.kwonlyargs) if None is not a.annotation}})
		for cur in Model.__iter_own_stmts(init_node.body):
			if isinstance(cur, (ast.Import, ast.ImportFrom)):
				Model.add_import_node(cur, module_name, is_pkg, init_imports)
			elif isinstance(cur, (ast.AnnAssign, ast.Assign)):
				fn = Model.__record_ann_binding if isinstance(cur, ast.AnnAssign) else Model.__record_assign_binding
				fn(cur, field_nodes, recv=recv, attrs=attrs)
				fn(cur, init_locals)
		return recv
	# 2026-12-25 "Implement Sound Lexical Xref AST type resolver and Tier-0 comment-drift guard": https://github.com/dmitry-ai/harness/issues/922
	# @used-by :meth:`Model.__record_ann_binding()`
	# @used-by :meth:`Model.__record_assign_binding()`
	# @used-by :meth:`Model.__record_tuple_bindings()`
	@staticmethod
	def __target_key(tgt: ast.AST, recv: str | None) -> str:
		if None is recv:
			r = tgt.id if isinstance(tgt, ast.Name) else ''
		else:
			r = tgt.attr if isinstance(tgt, ast.Attribute) and isinstance(tgt.value, ast.Name) and recv == tgt.value.id else ''
		return r
	# @used-by :meth:`Model.__collect_file_ast()`
	# @used-by :meth:`Model.__walk_class()`
	@staticmethod
	def __walk_body(stmts: list[ast.stmt], prefix: str, class_qn: str | None, parent_res: str | None, top_names: set[str], ctx: dict) -> None:
		for stmt in stmts:
			if (not prefix) and isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
				top_names.add(stmt.name)
			if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
				Model.__walk_func(stmt, prefix, class_qn, parent_res, ctx)
			elif isinstance(stmt, ast.ClassDef):
				Model.__walk_class(stmt, prefix, parent_res, ctx)
	# @used-by :meth:`Model.__walk_body()`
	# @used-by :meth:`Model.__walk_func()`
	@staticmethod
	def __walk_class(stmt: ast.ClassDef, prefix: str, parent_res: str | None, ctx: dict) -> None:
		cqn, imp = (f'{prefix}.{stmt.name}' if prefix else stmt.name, ctx['imports'])
		decs = [imp[h] + d[len(h):] if (h := d.split('.', 1)[0]) in imp else d for raw in stmt.decorator_list if (d := Model.expr_dotted(raw))]
		ctx['classes'][cqn] = {**Model.__collect_class_members(stmt, ctx['module'], ctx['is_pkg']), 'bases': [b for raw in stmt.bases if (b := Model.expr_dotted(raw))], 'decorators': decs, 'is_nested': None is not parent_res, 'lineno': int(stmt.lineno), 'methods': {m.name for m in stmt.body if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))}, 'name': stmt.name, 'qualname': cqn}
		Model.__walk_body(stmt.body, cqn, cqn, parent_res, set(), ctx)
	# 2026-12-25 "Implement Sound Lexical Xref AST type resolver and Tier-0 comment-drift guard": https://github.com/dmitry-ai/harness/issues/922
	# @used-by :meth:`Model.__walk_body()`
	@staticmethod
	def __walk_func(node: ast.FunctionDef | ast.AsyncFunctionDef, prefix: str, class_qn: str | None, parent_res: str | None, ctx: dict) -> None:
		loc_imp: dict[str, str] = {}
		info = Model.__make_def_dict(node, prefix, class_qn, parent_res, ctx, loc_imp)
		ctx['defs'].append(info)
		qname = info['qualname']
		n_parent, stack = (parent_res if None is not parent_res else qname, list(reversed(node.body)))
		while stack:
			cur = stack.pop()
			if isinstance(cur, (ast.Import, ast.ImportFrom)):
				Model.add_import_node(cur, ctx['module'], ctx['is_pkg'], loc_imp)
			elif isinstance(cur, (ast.FunctionDef, ast.AsyncFunctionDef)):
				Model.__walk_func(cur, qname, None, n_parent, ctx)
			elif isinstance(cur, ast.ClassDef):
				Model.__walk_class(cur, qname, n_parent, ctx)
			else:
				Model.__push_child_stmts(cur, stack)
	# @used-by :func:`agent_tools.xref.python_model._add_import_node()`
	# @used-by :meth:`Df.Harness.Xref.Python.ScopeEnv.ScopeEnv.__walk_simple_stmt()`
	# @used-by :meth:`Model.__collect_file_ast()`
	# @used-by :meth:`Model.__scan_init()`
	# @used-by :meth:`Model.__walk_func()`
	@staticmethod
	def add_import_node(node: ast.AST, module_name: str, is_pkg: bool, out: dict[str, str]) -> None:
		if isinstance(node, ast.Import):
			out.update({(al.asname or al.name.split('.')[0]): (al.name if al.asname else al.name.split('.')[0]) for al in node.names})
		elif isinstance(node, ast.ImportFrom):
			base = Model.__resolve_relative_module(module_name, is_pkg, node.level, node.module or '')
			out.update({(al.asname or al.name): (f'{base}.{al.name}' if base else al.name) for al in node.names if '*' != al.name})
	# @used-by :func:`agent_tools.xref.python_model.discover_python_files()`
	# @used-by :meth:`Model.build_repo_index()`
	@staticmethod
	def discover_files(repo_root: Path, *, overrides_map: dict[str, str] | None=None) -> list[tuple[str, str, str]]:
		root, ov = (Path(repo_root).resolve(), {Path(k).as_posix(): v for k, v in (overrides_map or {}).items()})
		rels = set(ov)
		for dp, dirs, fns in os.walk(root):
			dirs[:] = [d for d in dirs if d not in Model.SKIP_PARTS]
			pre = '' if root == Path(dp) else f'{Path(dp).relative_to(root).as_posix()}/'
			rels.update((f'{pre}{fn}' for fn in fns if fn.endswith('.py')))
		srels = sorted(rels)
		sroots = tuple((c for c in ('scripts', 'src', 'tests') if (root / c).is_dir() or any((p.startswith(f'{c}/') for p in srels))))
		return [(rel, Model.module_name_for_rel(rel, sroots), ov[rel] if rel in ov else (root / rel).read_text(encoding='utf-8', errors='replace')) for rel in srels if rel in ov or (root / rel).is_file()]
	# @used-by :func:`agent_tools.xref.python_model._expr_dotted()`
	# @used-by :meth:`Model.__make_def_dict()`
	# @used-by :meth:`Model.__record_ann_binding()`
	# @used-by :meth:`Model.__record_assign_binding()`
	# @used-by :meth:`Model.__walk_class()`
	@staticmethod
	def expr_dotted(expr: ast.AST) -> str:
		r = ''
		if isinstance(expr, ast.Name):
			r = expr.id
		elif isinstance(expr, ast.Attribute) and (base := Model.expr_dotted(expr.value)):
			r = f'{base}.{expr.attr}'
		elif isinstance(expr, (ast.Subscript, ast.Call)):
			r = Model.expr_dotted(expr.value if isinstance(expr, ast.Subscript) else expr.func)
		return r
	# 2026-12-25 "Implement Sound Lexical Xref AST type resolver and Tier-0 comment-drift guard": https://github.com/dmitry-ai/harness/issues/922
	# @used-by :meth:`Df.Harness.Xref.Python.ScopeEnv.ScopeEnv.__walk_expr_rest()`
	# @used-by :meth:`Df.Harness.Xref.Python.ScopeEnv.ScopeEnv.__walk_mapper()`
	# @used-by :meth:`Df.Harness.Xref.Python.TypeResolver.TypeResolver.seed_fn_env()`
	# @used-by :meth:`Model.__scan_init()`
	@staticmethod
	def fn_param_names(node: ast.AST) -> set[str]:
		args = getattr(node, 'args', None)
		return {a.arg for a in (*args.posonlyargs, *args.args, *args.kwonlyargs, *(x for x in (args.vararg, args.kwarg) if x))} if isinstance(args, ast.arguments) else set()
	# @used-by :func:`agent_tools.xref.python_model.index_python_file()`
	# @used-by :meth:`Df.Harness.Xref.Python.Graph.Graph.__scan_cached_files()`
	# @used-by :meth:`Df.Harness.Xref.Python.Graph.Graph.build()`
	# @used-by :meth:`Df.Harness.Xref.Python.Syncer.Syncer.__build_baseline_slices()`
	# @used-by :meth:`Df.Harness.Xref.Python.Syncer.Syncer.check_file_local()`
	# @used-by :meth:`Model.build_repo_index()`
	# @used-by tests/81–100/87.py::T87::t11
	# @used-by tests/81–100/87.py::T87::t12
	@staticmethod
	def index_file(rel_posix: str, module_name: str, source: str) -> dict:
		src, is_pkg = (source or '', rel_posix.endswith(('/__init__.py', '/.py')) or rel_posix in ('__init__.py', '.py'))
		r: dict = {'aliases': {}, 'classes': {}, 'defs': [], 'imports': {}, 'is_pkg': is_pkg, 'lines': src.splitlines(), 'module': module_name, 'rel_path': rel_posix, 'source': src, 'syntax_error': None, 'top_names': set(), 'top_nodes': {}, 'tree': None}
		try:
			tree = ast.parse(src, filename=rel_posix)
		except SyntaxError as exc:
			r['syntax_error'] = str(exc)
		else:
			r.update(dict(zip(('imports', 'classes', 'defs', 'top_names', 'aliases', 'top_nodes'), Model.__collect_file_ast(tree, module_name, is_pkg, r['lines']))), tree=tree)
		return r
	# @used-by :func:`agent_tools.xref.python_model.module_name_for_rel()`
	# @used-by :meth:`Model.discover_files()`
	@staticmethod
	def module_name_for_rel(rel_posix: str, source_roots: tuple[str, ...]) -> str:
		t = next((rel_posix[len(sr) + 1:] for sr in source_roots if rel_posix.startswith(f'{sr}/')), rel_posix)
		t = t[:-len(s)] if (s := next((x for x in ('/__init__.py', '/.py', '.py') if t.endswith(x)), '')) else t
		return ('' if t in ('__init__', '.') else t).replace('/', '.')
	# 2026-12-25 "Implement Sound Lexical Xref AST type resolver and Tier-0 comment-drift guard": https://github.com/dmitry-ai/harness/issues/922
	# @used-by :meth:`Df.Harness.Xref.Python.Graph.Graph.__emit_attr()`
	# @used-by :meth:`Df.Harness.Xref.Python.Graph.Graph.__emit_patch_cls()`
	# @used-by :meth:`Df.Harness.Xref.Python.TypeResolver.TypeResolver.__attr_call_ret()`
	# @used-by :meth:`Df.Harness.Xref.Python.TypeResolver.TypeResolver.__compute_sym_return()`
	# @used-by :meth:`Df.Harness.Xref.Python.TypeResolver.TypeResolver.__resolve_container_ann()`
	# @used-by :meth:`Df.Harness.Xref.Python.TypeResolver.TypeResolver.__resolve_sub_ann()`
	# @used-by :meth:`Df.Harness.Xref.Python.TypeResolver.TypeResolver.resolve_annotation()`
	# @used-by :meth:`Df.Harness.Xref.Python.TypeResolver.TypeResolver.resolve_attr()`
	# @used-by :meth:`Df.Harness.Xref.Python.TypeResolver.TypeResolver.resolve_class_arg()`
	# @used-by :meth:`Model.__record_top_stmt()`
	@staticmethod
	def pure_dotted(expr: ast.AST | None) -> str:
		r = ''
		if ast.Name is type(expr):
			r = expr.id
		elif ast.Attribute is type(expr) and (b := Model.pure_dotted(expr.value)):
			r = f'{b}.{expr.attr}'
		return r
