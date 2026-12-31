# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from typing import Any
import ast
# 2026-12-31
# "Implement polyglot operational atomicity gate and AspectCatalog registration":
# https://github.com/dmitry-ai/harness/issues/1470
class PythonAtomicitySpecification:
	__BARE_WITH_ATTRS = {('sqlite3', 'connect'): 'ATOMICITY_BARE_SQLITE_WITH', ('subprocess', 'Popen'): 'ATOMICITY_BARE_POPEN_WITH'}
	__EXEMPT_SUFFIXES = ('arch/polyglotatomicityspecification.py', 'arch/pythonatomicityspecification.py', 'arch/resourceatomicityspecification.py', 'config/atomicwriter.py', 'lib/storage.py')
	__FSYNC_HINTS = frozenset({'AtomicWriter', 'dfh_replace_bytes', 'dfh_replace_stream', 'dfh_replace_text', 'fdatasync', 'flush_and_fsync', 'fsync'})
	__GUARDED_ATTRS = frozenset({('sqlite3', 'connect'), ('subprocess', 'Popen'), ('tempfile', 'NamedTemporaryFile'), ('tempfile', 'mkdtemp')})
	__GUARDED_FUNCS = frozenset({'open'})
	__MARKER = 'ATOMICITY-OK:'
	__REPLACE_ATTRS = frozenset({'rename', 'replace'})
	__WRITE_ATTRS = frozenset({'write_bytes', 'write_text'})
	__WRITE_MODES = frozenset({'a', 'a+', 'ab', 'ab+', 'at', 'at+', 'r+', 'rb+', 'rt+', 'w', 'w+', 'wb', 'wb+', 'wt', 'wt+', 'x', 'x+', 'xb', 'xb+', 'xt', 'xt+'})
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :meth:`PythonAtomicitySpecification.__next_try_guards()`
	@staticmethod
	def __assigned_names(stmt: ast.stmt) -> set[str]:
		names: set[str] = set()
		targets = stmt.targets if isinstance(stmt, ast.Assign) else ([stmt.target] if isinstance(stmt, ast.AnnAssign) else [])
		for tgt in targets:
			for sub in ast.walk(tgt):
				if isinstance(sub, ast.Name):
					names.add(sub.id)
		return names
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :meth:`PythonAtomicitySpecification.__scan_with()`
	@classmethod
	def __bare_with_issue(cls, rel: str, fn_name: str, item: ast.withitem, lines: list[str]) -> str | None:
		r: str | None = None
		expr = item.context_expr
		if isinstance(expr, ast.Call) and (not cls.__has_marker(lines, expr.lineno)):
			pair = cls.__call_attr_pair(expr)
			if None is not pair and pair in cls.__BARE_WITH_ATTRS:
				code = cls.__BARE_WITH_ATTRS[pair]
				r = f'{code}: {rel}:{expr.lineno} {fn_name} uses bare `with {pair[0]}.{pair[1]}()` without closing/cleanup wrapper'
		return r
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :meth:`PythonAtomicitySpecification.__bare_with_issue()`
	# @used-by :meth:`PythonAtomicitySpecification.__call_label()`
	# @used-by :meth:`PythonAtomicitySpecification.__extract_node_surface()`
	@staticmethod
	def __call_attr_pair(node: ast.Call) -> tuple[str, str] | None:
		fn = node.func
		return (fn.value.id, fn.attr) if isinstance(fn, ast.Attribute) and isinstance(fn.value, ast.Name) else None
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :meth:`PythonAtomicitySpecification.__check_stmt_calls()`
	@classmethod
	def __call_label(cls, node: ast.Call) -> str | None:
		fn = node.func
		pair = cls.__call_attr_pair(node)
		if isinstance(fn, ast.Name) and fn.id in cls.__GUARDED_FUNCS:
			r: str | None = f'{fn.id}()'
		elif None is not pair and pair in cls.__GUARDED_ATTRS:
			r = f'{pair[0]}.{pair[1]}()'
		else:
			r = None
		return r
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :meth:`PythonAtomicitySpecification.check_source()`
	@classmethod
	def __check_func(cls, rel: str, fn: ast.FunctionDef | ast.AsyncFunctionDef, lines: list[str], exempt: bool) -> list[str]:
		has_fsync = cls.__fn_has_fsync(fn)
		is_cm = cls.__is_contextmanager_with_finally(fn)
		ctx = (rel, fn.name, lines, exempt, has_fsync)
		errs: list[str] = []
		cls.__scan_block(fn.body, ctx, is_cm, errs)
		return errs
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :meth:`PythonAtomicitySpecification.check_source()`
	@staticmethod
	def __check_maintenance_trap(rel: str, tree: ast.AST) -> list[str]:
		lits = [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
		r: list[str] = []
		if any(('maintenance:enable' in s for s in lits)):
			has_dis = any(('maintenance:disable' in s for s in lits))
			has_trap = any(('trap ' in s for s in lits)) or any((isinstance(n, ast.Try) and bool(n.finalbody) for n in ast.walk(tree)))
			if (not has_dis) or (not has_trap):
				r.append(f'ATOMICITY_MAINTENANCE_NO_TRAP: {rel} enables maintenance mode without paired `maintenance:disable` and cleanup trap/finally')
		return r
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :meth:`PythonAtomicitySpecification.__scan_stmt()`
	@classmethod
	def __check_stmt_calls(cls, stmt: ast.stmt, ctx: tuple[Any, ...], guarded: bool, errs: list[str]) -> None:
		rel, fn_name, lines, exempt, _ = ctx
		safe_ids = cls.__stmt_safe_call_ids(stmt)
		for node in cls.__iter_stmt_expr_calls(stmt):
			if cls.__has_marker(lines, node.lineno):
				continue
			if (not guarded) and id(node) not in safe_ids and None is not (lbl := cls.__call_label(node)):
				errs.append(f'ATOMICITY_UNGUARDED_RESOURCE: {rel}:{node.lineno} {fn_name} calls {lbl} without `with` or `try..finally` cleanup')
			if not exempt:
				cls.__check_write_or_replace(node, ctx, errs)
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :meth:`PythonAtomicitySpecification.__check_stmt_calls()`
	@classmethod
	def __check_write_or_replace(cls, node: ast.Call, ctx: tuple[Any, ...], errs: list[str]) -> None:
		rel, fn_name, _, _, has_fsync = ctx
		fn = node.func
		if isinstance(fn, ast.Attribute) and fn.attr in cls.__WRITE_ATTRS:
			errs.append(f'ATOMICITY_DIRECT_WRITE: {rel}:{node.lineno} {fn_name} calls .{fn.attr}() instead of atomic fsync writer')
		elif isinstance(fn, ast.Name) and 'open' == fn.id and cls.__open_is_write(node):
			errs.append(f'ATOMICITY_DIRECT_WRITE: {rel}:{node.lineno} {fn_name} opens file in write mode instead of atomic fsync writer')
		elif (not has_fsync) and isinstance(fn, ast.Attribute) and fn.attr in cls.__REPLACE_ATTRS and cls.__is_fs_replace(node, fn):
			errs.append(f'ATOMICITY_UNFSYNCED_REPLACE: {rel}:{node.lineno} {fn_name} calls .{fn.attr}() without fsync durability')
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :meth:`PythonAtomicitySpecification.extract_surface()`
	@classmethod
	def __extract_func_surface(cls, rel: str, fn: ast.FunctionDef | ast.AsyncFunctionDef, lines: list[str]) -> list[dict[str, Any]]:
		return [item for sub in ast.walk(fn) if isinstance(sub, ast.Call) and None is not (item := cls.__extract_node_surface(rel, fn.name, sub, lines))]
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :meth:`PythonAtomicitySpecification.__extract_func_surface()`
	@classmethod
	def __extract_node_surface(cls, rel: str, fn_name: str, node: ast.Call, lines: list[str]) -> dict[str, Any] | None:
		fn, pair, kind = (node.func, cls.__call_attr_pair(node), '')
		if isinstance(fn, ast.Attribute) and fn.attr in cls.__WRITE_ATTRS:
			kind = 'file_write'
		elif isinstance(fn, ast.Name) and 'open' == fn.id and cls.__open_is_write(node):
			kind = 'file_write'
		elif isinstance(fn, ast.Attribute) and fn.attr in cls.__REPLACE_ATTRS and cls.__is_fs_replace(node, fn):
			kind = 'file_replace'
		elif ('sqlite3', 'connect') == pair:
			kind = 'db_connect'
		elif ('subprocess', 'Popen') == pair:
			kind = 'subprocess_popen'
		snip = lines[node.lineno - 1].strip()[:120] if 0 < node.lineno <= len(lines) else ''
		return {'file': rel, 'kind': kind, 'line': node.lineno, 'snippet': snip, 'symbol': fn_name} if kind else None
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :meth:`PythonAtomicitySpecification.__check_func()`
	@classmethod
	def __fn_has_fsync(cls, fn: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
		r = False
		for node in ast.walk(fn):
			if isinstance(node, ast.Call):
				f = node.func
				name = f.id if isinstance(f, ast.Name) else (f.attr if isinstance(f, ast.Attribute) else '')
				if name in cls.__FSYNC_HINTS:
					r = True
					break
		return r
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :meth:`PythonAtomicitySpecification.__bare_with_issue()`
	# @used-by :meth:`PythonAtomicitySpecification.__check_stmt_calls()`
	@classmethod
	def __has_marker(cls, lines: list[str], lineno: int) -> bool:
		cands = [lines[idx] for idx in (lineno - 1, lineno - 2) if 0 <= idx < len(lines)]
		return any(('#' in ln and cls.__MARKER in ln.split('#', 1)[1] for ln in cands))
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :meth:`PythonAtomicitySpecification.__check_func()`
	@staticmethod
	def __is_contextmanager_with_finally(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
		has_cm = any(((isinstance(d, ast.Name) and 'contextmanager' == d.id) or (isinstance(d, ast.Attribute) and 'contextmanager' == d.attr) for d in fn.decorator_list))
		return has_cm and any((isinstance(n, ast.Try) and bool(n.finalbody) for n in ast.walk(fn)))
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :meth:`PythonAtomicitySpecification.check_source()`
	@classmethod
	def __is_exempt_path(cls, rel: str) -> bool:
		norm = rel.replace('\\', '/').lower()
		return any((norm.endswith(s) for s in cls.__EXEMPT_SUFFIXES))
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :meth:`PythonAtomicitySpecification.__check_write_or_replace()`
	# @used-by :meth:`PythonAtomicitySpecification.__extract_node_surface()`
	@staticmethod
	def __is_fs_replace(node: ast.Call, fn: ast.Attribute) -> bool:
		val = fn.value
		return (isinstance(val, ast.Name) and 'os' == val.id) or (1 == len(node.args) and (not node.keywords) and (not isinstance(val, ast.Constant)))
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :meth:`PythonAtomicitySpecification.__check_stmt_calls()`
	@staticmethod
	def __iter_stmt_expr_calls(stmt: ast.stmt) -> list[ast.Call]:
		calls: list[ast.Call] = []
		skip = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
		queue: list[ast.AST] = PythonAtomicitySpecification.__stmt_header_roots(stmt)
		while queue:
			cur = queue.pop(0)
			if isinstance(cur, skip):
				continue
			if isinstance(cur, ast.Call):
				calls.append(cur)
			queue.extend(ast.iter_child_nodes(cur))
		return calls
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :meth:`PythonAtomicitySpecification.extract_surface()`
	@classmethod
	def __marker_surface(cls, rel: str, lines: list[str]) -> list[dict[str, Any]]:
		return [{'file': rel, 'kind': 'atomicity_ok', 'line': i, 'snippet': ln.strip()[:120], 'symbol': ''} for i, ln in enumerate(lines, 1) if '#' in ln and cls.__MARKER in ln.split('#', 1)[1]]
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :meth:`PythonAtomicitySpecification.__scan_block()`
	@staticmethod
	def __next_try_guards(stmt: ast.stmt, nxt: ast.stmt | None) -> bool:
		r = False
		if isinstance(nxt, ast.Try) and bool(nxt.finalbody):
			assigned = PythonAtomicitySpecification.__assigned_names(stmt)
			if assigned:
				fin_names = {n.id for st in nxt.finalbody for n in ast.walk(st) if isinstance(n, ast.Name)}
				r = bool(assigned & fin_names)
		return r
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :meth:`PythonAtomicitySpecification.__check_write_or_replace()`
	# @used-by :meth:`PythonAtomicitySpecification.__extract_node_surface()`
	@classmethod
	def __open_is_write(cls, node: ast.Call) -> bool:
		mode_node = node.args[1] if 2 <= len(node.args) else next((kw.value for kw in node.keywords if 'mode' == kw.arg), None)
		return isinstance(mode_node, ast.Constant) and isinstance(mode_node.value, str) and mode_node.value in cls.__WRITE_MODES
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :meth:`PythonAtomicitySpecification.__check_func()`
	# @used-by :meth:`PythonAtomicitySpecification.__scan_stmt()`
	# @used-by :meth:`PythonAtomicitySpecification.__scan_try()`
	# @used-by :meth:`PythonAtomicitySpecification.__scan_with()`
	@classmethod
	def __scan_block(cls, stmts: list[ast.stmt], ctx: tuple[Any, ...], in_finally: bool, errs: list[str]) -> None:
		for idx, stmt in enumerate(stmts):
			nxt = stmts[idx + 1] if idx + 1 < len(stmts) else None
			guarded = in_finally or cls.__next_try_guards(stmt, nxt)
			cls.__scan_stmt(stmt, ctx, (guarded, in_finally), errs)
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :meth:`PythonAtomicitySpecification.__scan_block()`
	@classmethod
	def __scan_stmt(cls, stmt: ast.stmt, ctx: tuple[Any, ...], flags: tuple[bool, bool], errs: list[str]) -> None:
		guarded, in_finally = flags
		if not isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
			cls.__check_stmt_calls(stmt, ctx, guarded, errs)
			if isinstance(stmt, (ast.Try, ast.TryStar)):
				cls.__scan_try(stmt, ctx, in_finally, errs)
			elif isinstance(stmt, (ast.With, ast.AsyncWith)):
				cls.__scan_with(stmt, ctx, in_finally, errs)
			elif isinstance(stmt, ast.Match):
				for case in stmt.cases:
					cls.__scan_block(case.body, ctx, in_finally, errs)
			elif isinstance(stmt, (ast.If, ast.For, ast.AsyncFor, ast.While)):
				cls.__scan_block(stmt.body, ctx, in_finally, errs)
				cls.__scan_block(stmt.orelse, ctx, in_finally, errs)
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :meth:`PythonAtomicitySpecification.__scan_stmt()`
	@classmethod
	def __scan_try(cls, stmt: ast.Try | ast.TryStar, ctx: tuple[Any, ...], in_finally: bool, errs: list[str]) -> None:
		inner = in_finally or bool(stmt.finalbody)
		cls.__scan_block(stmt.body, ctx, inner, errs)
		for h in stmt.handlers:
			cls.__scan_block(h.body, ctx, inner, errs)
		cls.__scan_block(stmt.orelse, ctx, inner, errs)
		cls.__scan_block(stmt.finalbody, ctx, in_finally, errs)
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :meth:`PythonAtomicitySpecification.__scan_stmt()`
	@classmethod
	def __scan_with(cls, stmt: ast.With | ast.AsyncWith, ctx: tuple[Any, ...], in_finally: bool, errs: list[str]) -> None:
		for item in stmt.items:
			if None is not (err := cls.__bare_with_issue(ctx[0], ctx[1], item, ctx[2])):
				errs.append(err)
		cls.__scan_block(stmt.body, ctx, in_finally, errs)
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :meth:`PythonAtomicitySpecification.__iter_stmt_expr_calls()`
	@staticmethod
	def __stmt_header_roots(stmt: ast.stmt) -> list[ast.AST]:
		if isinstance(stmt, (ast.Try, ast.TryStar)):
			r: list[ast.AST] = []
		elif isinstance(stmt, (ast.If, ast.While)):
			r = [stmt.test]
		elif isinstance(stmt, (ast.For, ast.AsyncFor)):
			r = [stmt.target, stmt.iter]
		elif isinstance(stmt, (ast.With, ast.AsyncWith)):
			r = [item.context_expr for item in stmt.items]
		elif isinstance(stmt, ast.Match):
			r = [stmt.subject]
		else:
			r = list(ast.iter_child_nodes(stmt))
		return r
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :meth:`PythonAtomicitySpecification.__check_stmt_calls()`
	@staticmethod
	def __stmt_safe_call_ids(stmt: ast.stmt) -> set[int]:
		safe: set[int] = set()
		if isinstance(stmt, (ast.With, ast.AsyncWith)):
			for item in stmt.items:
				for sub in ast.walk(item.context_expr):
					if isinstance(sub, ast.Call):
						safe.add(id(sub))
		elif isinstance(stmt, ast.Return) and isinstance(stmt.value, ast.Call):
			safe.add(id(stmt.value))
		elif isinstance(stmt, ast.Assign) and isinstance(stmt.value, ast.Call) and any((isinstance(t, (ast.Attribute, ast.Subscript)) for t in stmt.targets)):
			safe.add(id(stmt.value))
		return safe
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :meth:`Df.Harness.Arch.ResourceAtomicitySpecification.ResourceAtomicitySpecification.check_source()`
	# @used-by tests/201–220/205.py::T205::t1
	# @used-by tests/201–220/205.py::T205::t2
	# @used-by tests/201–220/205.py::T205::t3
	# @used-by tests/201–220/205.py::T205::t8
	# @used-by tests/201–220/205.py::T205::t9
	@classmethod
	def check_source(cls, rel: str, text: str, *, tree: ast.AST | None=None) -> list[str]:
		try:
			parsed = ast.parse(text, filename=rel) if None is tree else tree
		except SyntaxError:
			r: list[str] = []
		else:
			lines, exempt = (text.splitlines(), cls.__is_exempt_path(rel))
			r = cls.__check_maintenance_trap(rel, parsed)
			for node in ast.walk(parsed):
				if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
					r.extend(cls.__check_func(rel, node, lines, exempt))
		return r
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :meth:`Df.Harness.Arch.ResourceAtomicitySpecification.ResourceAtomicitySpecification.extract_mutation_surface()`
	@classmethod
	def extract_surface(cls, rel: str, text: str, *, tree: ast.AST | None=None) -> list[dict[str, Any]]:
		try:
			parsed = ast.parse(text, filename=rel) if None is tree else tree
		except SyntaxError:
			r: list[dict[str, Any]] = []
		else:
			lines, r = (text.splitlines(), [])
			for node in ast.walk(parsed):
				if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
					r.extend(cls.__extract_func_surface(rel, node, lines))
			r.extend(cls.__marker_surface(rel, lines))
		return r