# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from typing import Any
import ast
# 2026-12-27
# "Decompose NlParserBanSpecification with pure AST NlPatternResolver":
# https://github.com/dmitry-ai/harness/issues/1085
class NlPatternResolver:
	RE_FUNCS = frozenset({'compile', 'findall', 'finditer', 'fullmatch', 'match', 'search', 'split', 'sub'})
	RE_MODULES = frozenset({'re', 'regex'})
	# 2026-12-27
	# "Decompose NlParserBanSpecification with pure AST NlPatternResolver":
	# https://github.com/dmitry-ai/harness/issues/1085
	# @used-by :meth:`NlPatternResolver.__bind_single()`
	@staticmethod
	def __attr_owner(node: ast.Attribute, scope: dict[str, Any]) -> str:
		return (scope['cur_cls'] if node.value.id in ('cls', 'self') else (node.value.id if node.value.id in scope['cls_strs'] else '')) if isinstance(node.value, ast.Name) else ''
	# 2026-12-27
	# "Decompose NlParserBanSpecification with pure AST NlPatternResolver":
	# https://github.com/dmitry-ai/harness/issues/1085
	# @used-by :meth:`NlPatternResolver.__walk_stmt()`
	@classmethod
	def __bind_assign(cls, stmt: ast.Assign | ast.AnnAssign, scope: dict[str, Any], *, in_class: bool=False) -> None:
		targets = [stmt.target] if isinstance(stmt, ast.AnnAssign) else list(stmt.targets)
		if 1 == len(targets):
			cls.__bind_pair(targets[0], stmt.value, scope, in_class=in_class)
		elif targets:
			syms = tuple((s for t in targets if (s := cls.__target_name(t))))
			cls.__scan_expr(stmt.value, scope, assign_syms=syms)
			for tgt in targets:
				cls.__bind_target(tgt, stmt.value, scope, in_class=in_class)
			if syms and None is not stmt.value and (items := cls.extract_str_items(stmt.value, scope)):
				for s in syms:
					scope['events']['named_seqs'].append((int(stmt.lineno), s, items))
	# 2026-12-27
	# "Decompose NlParserBanSpecification with pure AST NlPatternResolver":
	# https://github.com/dmitry-ai/harness/issues/1085
	# @used-by :meth:`NlPatternResolver.__bind_assign()`
	@classmethod
	def __bind_pair(cls, tgt: ast.AST, val: ast.AST | None, scope: dict[str, Any], *, in_class: bool=False) -> None:
		if isinstance(tgt, (ast.Tuple, ast.List)) and isinstance(val, (ast.Tuple, ast.List)) and len(tgt.elts) == len(val.elts):
			for sub_t, sub_v in zip(tgt.elts, val.elts):
				cls.__bind_pair(sub_t, sub_v, scope, in_class=in_class)
		else:
			sym = cls.__target_name(tgt)
			cls.__scan_expr(val, scope, assign_syms=(sym,) if sym else ())
			cls.__bind_target(tgt, val, scope, in_class=in_class)
			if sym and None is not val and (items := cls.extract_str_items(val, scope)):
				scope['events']['named_seqs'].append((int(getattr(tgt, 'lineno', 1)), sym, items))
	# 2026-12-27
	# "Decompose NlParserBanSpecification with pure AST NlPatternResolver":
	# https://github.com/dmitry-ai/harness/issues/1085
	# @used-by :meth:`NlPatternResolver.__bind_target()`
	@classmethod
	def __bind_single(cls, tgt: ast.AST, val: ast.AST | None, scope: dict[str, Any], *, in_class: bool=False) -> None:
		sval = cls.resolve_str(val, scope) if None is not val else None
		qval = cls.extract_str_items(val, scope) if None is not val else []
		if isinstance(tgt, ast.Name):
			scope['strs'][tgt.id] = sval
			scope['seqs'][tgt.id] = qval
			# 2026-12-29
			# "Harden NlPatternResolver AST coverage in NlParserBanSpecification":
			# https://github.com/dmitry-ai/harness/issues/1215
			if None is not val and cls.__is_re_ref(val, scope):
				scope['fn_names'].add(tgt.id)
			else:
				scope['fn_names'].discard(tgt.id)
			if in_class and scope['cur_cls']:
				cls.__store_cls_attr(scope, (scope['cur_cls'], tgt.id), sval, qval)
		elif isinstance(tgt, ast.Attribute) and (owner := cls.__attr_owner(tgt, scope)):
			cls.__store_cls_attr(scope, (owner, tgt.attr), sval, qval)
	# 2026-12-27
	# "Decompose NlParserBanSpecification with pure AST NlPatternResolver":
	# https://github.com/dmitry-ai/harness/issues/1085
	# @used-by :meth:`NlPatternResolver.__bind_assign()`
	# @used-by :meth:`NlPatternResolver.__bind_pair()`
	# @used-by :meth:`NlPatternResolver.__prescan_stmt()`
	@classmethod
	def __bind_target(cls, tgt: ast.AST, val: ast.AST | None, scope: dict[str, Any], *, in_class: bool=False) -> None:
		if isinstance(tgt, (ast.Tuple, ast.List)) and isinstance(val, (ast.Tuple, ast.List)) and len(tgt.elts) == len(val.elts):
			for sub_t, sub_v in zip(tgt.elts, val.elts):
				cls.__bind_target(sub_t, sub_v, scope, in_class=in_class)
		else:
			cls.__bind_single(tgt, val, scope, in_class=in_class)
	# 2026-12-27
	# "Decompose NlParserBanSpecification with pure AST NlPatternResolver":
	# https://github.com/dmitry-ai/harness/issues/1085
	# @used-by :meth:`NlPatternResolver.__prescan_stmt()`
	# @used-by :meth:`NlPatternResolver.__walk_fn_or_cls()`
	@classmethod
	def __build_fn_scope(cls, fn_node: ast.FunctionDef | ast.AsyncFunctionDef, outer: dict[str, Any], def_scope: dict[str, Any]) -> dict[str, Any]:
		args = fn_node.args
		pos = [*args.posonlyargs, *args.args]
		all_names = {a.arg for a in (*pos, *args.kwonlyargs)} | {a.arg for a in (args.vararg, args.kwarg) if None is not a}
		strs = {**outer['strs'], **{p: None for p in all_names}}
		seqs = {**outer['seqs'], **{p: [] for p in all_names}}
		for param, dval in zip(pos[len(pos) - len(args.defaults):], args.defaults):
			strs[param.arg] = cls.resolve_str(dval, def_scope)
			seqs[param.arg] = cls.extract_str_items(dval, def_scope)
		for param, dval in zip(args.kwonlyargs, args.kw_defaults):
			if None is not dval:
				strs[param.arg] = cls.resolve_str(dval, def_scope)
				seqs[param.arg] = cls.extract_str_items(dval, def_scope)
		return {**outer, 'fn_names': set(outer['fn_names']) - all_names, 'seqs': seqs, 'strs': strs}
	# 2026-12-27
	# "Decompose NlParserBanSpecification with pure AST NlPatternResolver":
	# https://github.com/dmitry-ai/harness/issues/1085
	# @used-by :meth:`NlPatternResolver.__prescan_stmt()`
	# @used-by :meth:`NlPatternResolver.__walk_compound()`
	@staticmethod
	def __child_blocks(stmt: ast.stmt) -> list[list[ast.stmt]]:
		blocks = [blk for a in ('body', 'orelse', 'finalbody') if (blk := getattr(stmt, a, None))]
		blocks.extend((sub.body for sub in (*getattr(stmt, 'handlers', ()), *getattr(stmt, 'cases', ())) if getattr(sub, 'body', None)))
		return blocks
	# 2026-12-29
	# "Harden NlPatternResolver AST coverage in NlParserBanSpecification":
	# https://github.com/dmitry-ai/harness/issues/1215
	# @used-by :meth:`NlPatternResolver.__bind_single()`
	# @used-by :meth:`NlPatternResolver.__scan_call()`
	@classmethod
	def __is_re_ref(cls, node: ast.AST, scope: dict[str, Any]) -> bool:
		by_mod = isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id in scope['mod_names'] and node.attr in cls.RE_FUNCS
		return by_mod or (isinstance(node, ast.Name) and node.id in scope['fn_names'])
	# 2026-12-27
	# "Decompose NlParserBanSpecification with pure AST NlPatternResolver":
	# https://github.com/dmitry-ai/harness/issues/1085
	# @used-by :meth:`NlPatternResolver.__prescan_classes()`
	# @used-by :meth:`NlPatternResolver.__prescan_stmt()`
	@classmethod
	def __prescan_body(cls, stmts: list[ast.stmt], tmp: dict[str, Any], *, in_class: bool) -> None:
		for sub in stmts:
			cls.__prescan_stmt(sub, tmp, in_class=in_class)
	# 2026-12-27
	# "Decompose NlParserBanSpecification with pure AST NlPatternResolver":
	# https://github.com/dmitry-ai/harness/issues/1085
	# @used-by :meth:`NlPatternResolver.collect_events()`
	@classmethod
	def __prescan_classes(cls, tree: ast.Module) -> tuple[dict[str, dict[str, str | None]], dict[str, dict[str, list[str]]], dict[str, list[str]]]:
		cdefs = [n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)]
		cls_strs: dict[str, dict[str, str | None]] = {n.name: {} for n in cdefs}
		cls_seqs: dict[str, dict[str, list[str]]] = {n.name: {} for n in cdefs}
		# 2026-12-29
		# "Harden NlPatternResolver AST coverage in NlParserBanSpecification":
		# https://github.com/dmitry-ai/harness/issues/1215
		cls_bases: dict[str, list[str]] = {n.name: [b.id for b in n.bases if isinstance(b, ast.Name)] for n in cdefs}
		for node in cdefs:
			tmp: dict[str, Any] = {'cls_bases': cls_bases, 'cls_seqs': cls_seqs, 'cls_strs': cls_strs, 'cur_cls': node.name, 'fn_names': set(), 'mod_names': set(), 'seqs': {}, 'strs': {}}
			cls.__prescan_body(node.body, tmp, in_class=True)
		return (cls_strs, cls_seqs, cls_bases)
	# 2026-12-27
	# "Decompose NlParserBanSpecification with pure AST NlPatternResolver":
	# https://github.com/dmitry-ai/harness/issues/1085
	# @used-by :meth:`NlPatternResolver.__prescan_body()`
	@classmethod
	def __prescan_stmt(cls, sub: ast.stmt, tmp: dict[str, Any], *, in_class: bool) -> None:
		if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)):
			if in_class:
				m_tmp = cls.__build_fn_scope(sub, {**tmp, 'seqs': {}, 'strs': {}}, tmp)
				cls.__prescan_body(sub.body, m_tmp, in_class=False)
		elif isinstance(sub, (ast.Assign, ast.AnnAssign)):
			for tgt in ([sub.target] if isinstance(sub, ast.AnnAssign) else sub.targets):
				cls.__bind_target(tgt, sub.value, tmp, in_class=in_class)
		elif not isinstance(sub, ast.ClassDef):
			for blk in cls.__child_blocks(sub):
				cls.__prescan_body(blk, tmp, in_class=in_class)
	# 2026-12-27
	# "Decompose NlParserBanSpecification with pure AST NlPatternResolver":
	# https://github.com/dmitry-ai/harness/issues/1085
	# @used-by :meth:`NlPatternResolver.extract_str_items()`
	# @used-by :meth:`NlPatternResolver.resolve_str()`
	@staticmethod
	def __resolve_attr(node: ast.Attribute, scope: dict[str, Any], table_key: str) -> Any:
		# 2026-12-29
		# "Harden NlPatternResolver AST coverage in NlParserBanSpecification":
		# https://github.com/dmitry-ai/harness/issues/1215
		r = None
		if isinstance(node.value, ast.Name):
			owner = scope['cur_cls'] if node.value.id in ('cls', 'self') else node.value.id
			queue, seen, bases = ([owner], set(), scope.get('cls_bases') or {})
			while queue:
				cur = queue.pop(0)
				if cur and cur not in seen:
					seen.add(cur)
					if node.attr in (tbl := scope[table_key].get(cur, {})):
						r = tbl[node.attr]
						break
					queue.extend(bases.get(cur, ()))
		return r
	# 2026-12-29
	# "Harden NlPatternResolver AST coverage in NlParserBanSpecification":
	# https://github.com/dmitry-ai/harness/issues/1215
	# @used-by :meth:`NlPatternResolver.resolve_str()`
	@classmethod
	def __resolve_binop_str(cls, node: ast.BinOp, scope: dict[str, Any]) -> str | None:
		r: str | None = None
		if isinstance(node.op, ast.Add):
			left, right = (cls.resolve_str(node.left, scope), cls.resolve_str(node.right, scope))
			r = left + right if None is not left and None is not right else None
		elif isinstance(node.op, ast.Mod):
			r = cls.__resolve_mod_str(node, scope)
		return r
	# 2026-12-29
	# "Harden NlPatternResolver AST coverage in NlParserBanSpecification":
	# https://github.com/dmitry-ai/harness/issues/1215
	# @used-by :meth:`NlPatternResolver.resolve_str()`
	@classmethod
	def __resolve_call_str(cls, node: ast.Call, scope: dict[str, Any]) -> str | None:
		r: str | None = None
		if isinstance(node.func, ast.Attribute) and None is not (base := cls.resolve_str(node.func.value, scope)):
			if 'join' == node.func.attr and 1 == len(node.args):
				items = cls.extract_str_items(node.args[0], scope)
				r = base.join(items) if items else None
			elif 'format' == node.func.attr:
				f_args = [cls.resolve_str(a, scope) or '' for a in node.args]
				f_kw = {kw.arg: cls.resolve_str(kw.value, scope) or '' for kw in node.keywords if kw.arg}
				try:
					r = base.format(*f_args, **f_kw)
				except (AttributeError, IndexError, KeyError, TypeError, ValueError):
					r = None
		return r
	# 2026-12-27
	# "Decompose NlParserBanSpecification with pure AST NlPatternResolver":
	# https://github.com/dmitry-ai/harness/issues/1085
	# @used-by :meth:`NlPatternResolver.resolve_str()`
	@classmethod
	def __resolve_joined_str(cls, node: ast.JoinedStr, scope: dict[str, Any]) -> str | None:
		parts = [v.value if isinstance(v, ast.Constant) and isinstance(v.value, str) else (cls.resolve_str(v.value, scope) or '' if isinstance(v, ast.FormattedValue) else '') for v in node.values]
		joined = ''.join(parts)
		return joined if joined else None
	# 2026-12-29
	# "Harden NlPatternResolver AST coverage in NlParserBanSpecification":
	# https://github.com/dmitry-ai/harness/issues/1215
	# @used-by :meth:`NlPatternResolver.__resolve_binop_str()`
	@classmethod
	def __resolve_mod_str(cls, node: ast.BinOp, scope: dict[str, Any]) -> str | None:
		r: str | None = None
		if None is not (tmpl := cls.resolve_str(node.left, scope)):
			if isinstance(node.right, ast.Tuple):
				rhs: Any = tuple((cls.resolve_str(el, scope) or '' for el in node.right.elts))
			elif isinstance(node.right, ast.Dict):
				rhs = {k: cls.resolve_str(v, scope) or '' for kn, v in zip(node.right.keys, node.right.values) if None is not kn and None is not (k := cls.resolve_str(kn, scope))}
			else:
				rhs = cls.resolve_str(node.right, scope) or ''
			try:
				r = tmpl % rhs
			except (KeyError, TypeError, ValueError):
				r = None
		return r
	# 2026-12-27
	# "Decompose NlParserBanSpecification with pure AST NlPatternResolver":
	# https://github.com/dmitry-ai/harness/issues/1085
	# @used-by :meth:`NlPatternResolver.__scan_expr()`
	@classmethod
	def __scan_call(cls, node: ast.Call, syms: tuple[str, ...], scope: dict[str, Any]) -> None:
		events = scope['events']
		# 2026-12-29
		# "Harden NlPatternResolver AST coverage in NlParserBanSpecification":
		# https://github.com/dmitry-ai/harness/issues/1215
		if cls.__is_re_ref(node.func, scope):
			pat_node = cls.call_arg(node, 0, 'pattern')
			pat = cls.resolve_str(pat_node, scope) or '' if None is not pat_node else ''
			for sym in (syms or ('',)):
				events['re_calls'].append((int(node.lineno), sym, pat))
		elif isinstance(node.func, ast.Attribute) and node.func.attr in ('endswith', 'startswith') and node.args:
			items = cls.extract_str_items(node.args[0], scope)
			if items:
				events['affix_calls'].append((int(node.lineno), items))
	# 2026-12-29
	# "Harden NlPatternResolver AST coverage in NlParserBanSpecification":
	# https://github.com/dmitry-ai/harness/issues/1215
	# @used-by :meth:`NlPatternResolver.__scan_expr()`
	@classmethod
	def __scan_compare(cls, node: ast.Compare, scope: dict[str, Any]) -> None:
		for op, comp in zip(node.ops, node.comparators):
			if isinstance(op, (ast.In, ast.NotIn)) and (items := cls.extract_str_items(comp, scope)):
				scope['events']['iter_seqs'].append((int(getattr(comp, 'lineno', node.lineno)), items))
	# 2026-12-27
	# "Decompose NlParserBanSpecification with pure AST NlPatternResolver":
	# https://github.com/dmitry-ai/harness/issues/1085
	# @used-by :meth:`NlPatternResolver.__bind_assign()`
	# @used-by :meth:`NlPatternResolver.__bind_pair()`
	# @used-by :meth:`NlPatternResolver.__walk_compound()`
	# @used-by :meth:`NlPatternResolver.__walk_fn_or_cls()`
	# @used-by :meth:`NlPatternResolver.__walk_stmt()`
	@classmethod
	def __scan_expr(cls, root: ast.AST | None, scope: dict[str, Any], assign_syms: tuple[str, ...]=()) -> None:
		if None is not root:
			for node in ast.walk(root):
				if isinstance(node, ast.Call):
					cls.__scan_call(node, assign_syms if node is root else (), scope)
				elif isinstance(node, ast.comprehension):
					items = cls.extract_str_items(node.iter, scope)
					if items:
						scope['events']['iter_seqs'].append((int(getattr(node.iter, 'lineno', 1)), items))
				# 2026-12-29
				# "Harden NlPatternResolver AST coverage in NlParserBanSpecification":
				# https://github.com/dmitry-ai/harness/issues/1215
				elif isinstance(node, ast.Compare):
					cls.__scan_compare(node, scope)
	# 2026-12-27
	# "Decompose NlParserBanSpecification with pure AST NlPatternResolver":
	# https://github.com/dmitry-ai/harness/issues/1085
	# @used-by :meth:`NlPatternResolver.__bind_single()`
	@staticmethod
	def __store_cls_attr(scope: dict[str, Any], key: tuple[str, str], sval: str | None, qval: list[str]) -> None:
		owner, attr = key
		if None is not sval:
			scope['cls_strs'].setdefault(owner, {})[attr] = sval
		if qval:
			scope['cls_seqs'].setdefault(owner, {})[attr] = qval
	# 2026-12-27
	# "Decompose NlParserBanSpecification with pure AST NlPatternResolver":
	# https://github.com/dmitry-ai/harness/issues/1085
	# @used-by :meth:`NlPatternResolver.__bind_assign()`
	# @used-by :meth:`NlPatternResolver.__bind_pair()`
	@staticmethod
	def __target_name(tgt: ast.AST | None) -> str:
		return tgt.id if isinstance(tgt, ast.Name) else (tgt.attr if isinstance(tgt, ast.Attribute) else '')
	# 2026-12-27
	# "Decompose NlParserBanSpecification with pure AST NlPatternResolver":
	# https://github.com/dmitry-ai/harness/issues/1085
	# @used-by :meth:`NlPatternResolver.__walk_stmt()`
	@classmethod
	def __walk_compound(cls, stmt: ast.stmt, scope: dict[str, Any], outer: dict[str, Any], *, in_class: bool=False) -> None:
		# 2026-12-29
		# "Harden NlPatternResolver AST coverage in NlParserBanSpecification":
		# https://github.com/dmitry-ai/harness/issues/1215
		if isinstance(stmt, (ast.For, ast.AsyncFor)) and (items := cls.extract_str_items(stmt.iter, scope)):
			scope['events']['iter_seqs'].append((int(getattr(stmt.iter, 'lineno', stmt.lineno)), items))
		for attr in ('test', 'iter', 'subject'):
			cls.__scan_expr(getattr(stmt, attr, None), scope)
		for item in getattr(stmt, 'items', ()):
			cls.__scan_expr(getattr(item, 'context_expr', None), scope)
		for blk in cls.__child_blocks(stmt):
			b_scope = {**scope, 'fn_names': set(scope['fn_names']), 'seqs': dict(scope['seqs']), 'strs': dict(scope['strs'])}
			b_outer = outer if in_class else b_scope
			for sub_stmt in blk:
				cls.__walk_stmt(sub_stmt, b_scope, b_outer, in_class=in_class)
	# 2026-12-27
	# "Decompose NlParserBanSpecification with pure AST NlPatternResolver":
	# https://github.com/dmitry-ai/harness/issues/1085
	# @used-by :meth:`NlPatternResolver.__walk_stmt()`
	@classmethod
	def __walk_fn_or_cls(cls, stmt: ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef, scope: dict[str, Any], outer: dict[str, Any]) -> None:
		for expr in stmt.decorator_list:
			cls.__scan_expr(expr, scope)
		if isinstance(stmt, ast.ClassDef):
			for expr in (*stmt.bases, *(kw.value for kw in stmt.keywords)):
				cls.__scan_expr(expr, scope)
			c_scope = {**scope, 'cur_cls': stmt.name, 'fn_names': set(scope['fn_names']), 'seqs': dict(scope['seqs']), 'strs': dict(scope['strs'])}
			c_outer = {**outer, 'cur_cls': stmt.name}
			for sub in stmt.body:
				cls.__walk_stmt(sub, c_scope, c_outer, in_class=True)
		else:
			for dval in (*stmt.args.defaults, *(d for d in stmt.args.kw_defaults if None is not d)):
				cls.__scan_expr(dval, scope)
			f_scope = cls.__build_fn_scope(stmt, outer, scope)
			for sub in stmt.body:
				cls.__walk_stmt(sub, f_scope, f_scope)
	# 2026-12-27
	# "Decompose NlParserBanSpecification with pure AST NlPatternResolver":
	# https://github.com/dmitry-ai/harness/issues/1085
	# @used-by :meth:`NlPatternResolver.__walk_compound()`
	# @used-by :meth:`NlPatternResolver.__walk_fn_or_cls()`
	# @used-by :meth:`NlPatternResolver.collect_events()`
	@classmethod
	def __walk_stmt(cls, stmt: ast.stmt, scope: dict[str, Any], outer: dict[str, Any], *, in_class: bool=False) -> None:
		if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
			cls.__walk_fn_or_cls(stmt, scope, outer)
		elif isinstance(stmt, (ast.Assign, ast.AnnAssign)):
			cls.__bind_assign(stmt, scope, in_class=in_class)
		elif any((hasattr(stmt, a) for a in ('body', 'orelse', 'finalbody', 'handlers', 'cases'))):
			cls.__walk_compound(stmt, scope, outer, in_class=in_class)
		else:
			cls.__scan_expr(stmt, scope)
	# 2026-12-27
	# "Decompose NlParserBanSpecification with pure AST NlPatternResolver":
	# https://github.com/dmitry-ai/harness/issues/1085
	# @used-by :meth:`Df.Harness.Gate.NlParserBanSpecification.NlParserBanSpecification.__dynamic_lib_target()`
	# @used-by :meth:`NlPatternResolver.__scan_call()`
	@staticmethod
	def call_arg(call: ast.Call, pos: int, kw_name: str) -> ast.AST | None:
		return call.args[pos] if pos < len(call.args) else next((kw.value for kw in call.keywords if kw_name == kw.arg), None)
	# 2026-12-27
	# "Decompose NlParserBanSpecification with pure AST NlPatternResolver":
	# https://github.com/dmitry-ai/harness/issues/1085
	# @used-by :meth:`Df.Harness.Gate.NlParserBanSpecification.NlParserBanSpecification.__find_nlp_imports()`
	# @used-by :meth:`NlPatternResolver.collect_events()`
	@staticmethod
	def collect_aliases(tree: ast.Module, mod_targets: frozenset[str], allowed_fns: frozenset[str]) -> tuple[set[str], set[str]]:
		mod_names, fn_names = (set(), set())
		for node in ast.walk(tree):
			if isinstance(node, ast.Import):
				mod_names.update((al.asname or al.name for al in node.names if al.name in mod_targets))
			elif isinstance(node, ast.ImportFrom) and 0 == (node.level or 0) and node.module in mod_targets:
				fn_names.update((al.asname or al.name for al in node.names if al.name in allowed_fns))
		return (mod_names, fn_names)
	# 2026-12-27
	# "Decompose NlParserBanSpecification with pure AST NlPatternResolver":
	# https://github.com/dmitry-ai/harness/issues/1085
	# @used-by :meth:`Df.Harness.Gate.NlParserBanSpecification.NlParserBanSpecification.__scan_nl_findings()`
	@classmethod
	def collect_events(cls, tree: ast.Module) -> dict[str, Any]:
		mod_names, fn_names = cls.collect_aliases(tree, cls.RE_MODULES, cls.RE_FUNCS)
		# 2026-12-29
		# "Harden NlPatternResolver AST coverage in NlParserBanSpecification":
		# https://github.com/dmitry-ai/harness/issues/1215
		cls_strs, cls_seqs, cls_bases = cls.__prescan_classes(tree)
		events: dict[str, Any] = {'affix_calls': [], 'iter_seqs': [], 'named_seqs': [], 're_calls': []}
		scope: dict[str, Any] = {'cls_bases': cls_bases, 'cls_seqs': cls_seqs, 'cls_strs': cls_strs, 'cur_cls': '', 'events': events, 'fn_names': fn_names, 'mod_names': mod_names, 'seqs': {}, 'strs': {}}
		for stmt in tree.body:
			cls.__walk_stmt(stmt, scope, scope)
		return events
	# 2026-12-27
	# "Decompose NlParserBanSpecification with pure AST NlPatternResolver":
	# https://github.com/dmitry-ai/harness/issues/1085
	# @used-by :meth:`NlPatternResolver.__bind_assign()`
	# @used-by :meth:`NlPatternResolver.__bind_pair()`
	# @used-by :meth:`NlPatternResolver.__bind_single()`
	# @used-by :meth:`NlPatternResolver.__build_fn_scope()`
	# @used-by :meth:`NlPatternResolver.__resolve_call_str()`
	# @used-by :meth:`NlPatternResolver.__scan_call()`
	# @used-by :meth:`NlPatternResolver.__scan_compare()`
	# @used-by :meth:`NlPatternResolver.__scan_expr()`
	# @used-by :meth:`NlPatternResolver.__walk_compound()`
	@classmethod
	def extract_str_items(cls, node: ast.AST, scope: dict[str, Any]) -> list[str]:
		if isinstance(node, (ast.Tuple, ast.List, ast.Set)):
			r = [s for el in node.elts if None is not (s := cls.resolve_str(el, scope))]
		elif isinstance(node, ast.Dict):
			r = [s for k in node.keys if None is not k and None is not (s := cls.resolve_str(k, scope))]
		elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ('frozenset', 'list', 'set', 'tuple') and node.args:
			r = cls.extract_str_items(node.args[0], scope)
		elif isinstance(node, ast.Name):
			r = list(scope['seqs'].get(node.id, ()))
		elif isinstance(node, ast.Attribute):
			r = list(cls.__resolve_attr(node, scope, 'cls_seqs') or ())
		else:
			r = []
		return r
	# 2026-12-27
	# "Decompose NlParserBanSpecification with pure AST NlPatternResolver":
	# https://github.com/dmitry-ai/harness/issues/1085
	# @used-by :meth:`NlPatternResolver.__bind_single()`
	# @used-by :meth:`NlPatternResolver.__build_fn_scope()`
	# @used-by :meth:`NlPatternResolver.__resolve_binop_str()`
	# @used-by :meth:`NlPatternResolver.__resolve_call_str()`
	# @used-by :meth:`NlPatternResolver.__resolve_joined_str()`
	# @used-by :meth:`NlPatternResolver.__resolve_mod_str()`
	# @used-by :meth:`NlPatternResolver.__scan_call()`
	# @used-by :meth:`NlPatternResolver.extract_str_items()`
	@classmethod
	def resolve_str(cls, node: ast.AST, scope: dict[str, Any]) -> str | None:
		if isinstance(node, ast.Constant) and isinstance(node.value, str):
			r: str | None = node.value
		elif isinstance(node, ast.Name):
			r = scope['strs'].get(node.id)
		elif isinstance(node, ast.Attribute):
			r = cls.__resolve_attr(node, scope, 'cls_strs')
		# 2026-12-29
		# "Harden NlPatternResolver AST coverage in NlParserBanSpecification":
		# https://github.com/dmitry-ai/harness/issues/1215
		elif isinstance(node, ast.BinOp):
			r = cls.__resolve_binop_str(node, scope)
		elif isinstance(node, ast.JoinedStr):
			r = cls.__resolve_joined_str(node, scope)
		elif isinstance(node, ast.Call):
			r = cls.__resolve_call_str(node, scope)
		else:
			r = None
		return r