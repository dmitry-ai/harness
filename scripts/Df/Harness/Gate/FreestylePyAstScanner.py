# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.Gate.AnalyticalToolCallSpecification import AnalyticalToolCallSpecification
import ast
# 2026-12-31
# "Short-circuit workflow CLI gates in O(1) for freestyle and emergency sessions":
# https://github.com/dmitry-ai/harness/issues/1474
class FreestylePyAstScanner:
	__PY_MUTATE_FUNCS = frozenset({'chmod', 'chown', 'copy', 'copy2', 'copyfile', 'copytree', 'hardlink_to', 'link', 'makedirs', 'mkdir', 'move', 'remove', 'rename', 'replace', 'rmdir', 'rmtree', 'symlink', 'symlink_to', 'touch', 'truncate', 'unlink', 'write_bytes', 'write_text'})
	# 2026-12-31
	# "Short-circuit workflow CLI gates in O(1) for freestyle and emergency sessions":
	# https://github.com/dmitry-ai/harness/issues/1474
	# @used-by :meth:`FreestylePyAstScanner.__call_writes_non_temp()`
	# @used-by :meth:`FreestylePyAstScanner.__open_writes_non_temp()`
	@classmethod
	def __arg_is_temp(cls, expr: ast.AST | None, pvars: dict[str, tuple[bool, str | None]], ctx: tuple[Path | None, Path | None, bool]) -> bool:
		cwd_p, proj, allow_temp = ctx
		is_tmp, lit = cls.__eval_path_expr(expr, pvars) if allow_temp else (False, None)
		cand = None if None is lit else (Path(lit) if Path(lit).is_absolute() else ((cwd_p / lit) if None is not cwd_p else None))
		return allow_temp and (is_tmp or (None is not cand and AnalyticalToolCallSpecification.is_system_temp_path(cand, proj)))
	# 2026-12-31
	# "Short-circuit workflow CLI gates in O(1) for freestyle and emergency sessions":
	# https://github.com/dmitry-ai/harness/issues/1474
	# @used-by :meth:`FreestylePyAstScanner.__scan_py_node()`
	@classmethod
	def __bind_py_node(cls, node: Any, state: tuple[dict[str, tuple[bool, str | None]], set[str], set[str]], ctx: tuple[Path | None, Path | None, bool]) -> bool:
		val = getattr(node, 'context_expr', getattr(node, 'value', None))
		tgt = getattr(node, 'optional_vars', getattr(node, 'target', node.targets[0] if 1 == len(getattr(node, 'targets', ())) else None))
		r = cls.__scan_py_node(val, state, ctx)
		if (not r) and isinstance(tgt, ast.Name) and None is not val:
			state[0][tgt.id] = cls.__eval_path_expr(val, state[0])
		return r
	# 2026-12-31
	# "Short-circuit workflow CLI gates in O(1) for freestyle and emergency sessions":
	# https://github.com/dmitry-ai/harness/issues/1474
	# @used-by :meth:`FreestylePyAstScanner.__scan_py_node()`
	@classmethod
	def __call_writes_non_temp(cls, node: Any, state: tuple[dict[str, tuple[bool, str | None]], set[str], set[str]], ctx: tuple[Path | None, Path | None, bool]) -> bool:
		fn = node.func
		fname = fn.attr if isinstance(fn, ast.Attribute) else (fn.id if isinstance(fn, ast.Name) else '')
		return cls.__open_writes_non_temp(node, state[0], ctx) if 'open' == fname or (isinstance(fn, ast.Name) and fn.id in state[2]) else (bool(fname in cls.__PY_MUTATE_FUNCS and (isinstance(fn, ast.Attribute) or fname in state[1])) and ((not (tgts := cls.__mut_targets(node, fname))) or any((not cls.__arg_is_temp(t, state[0], ctx) for t in tgts))))
	# 2026-12-31
	# "Short-circuit workflow CLI gates in O(1) for freestyle and emergency sessions":
	# https://github.com/dmitry-ai/harness/issues/1474
	# @used-by :meth:`FreestylePyAstScanner.__eval_path_expr()`
	@classmethod
	def __eval_path_call(cls, expr: ast.Call, pvars: dict[str, tuple[bool, str | None]]) -> tuple[bool, str | None]:
		fn = getattr(expr.func, 'id', '') or getattr(expr.func, 'attr', '')
		return (True, None) if fn in ('NamedTemporaryFile', 'SpooledTemporaryFile', 'TemporaryDirectory', 'TemporaryFile', 'gettempdir', 'mkdtemp', 'mkstemp') else (cls.__eval_path_expr(expr.args[0], pvars) if fn in ('Path', 'PosixPath', 'WindowsPath') and expr.args else ((True, None) if 'join' == fn and 2 <= len(expr.args) and cls.__eval_path_expr(expr.args[0], pvars)[0] and all((cls.__is_safe_rel_part(cls.__eval_path_expr(a, pvars)[1]) for a in expr.args[1:])) else (False, None)))
	# 2026-12-31
	# "Short-circuit workflow CLI gates in O(1) for freestyle and emergency sessions":
	# https://github.com/dmitry-ai/harness/issues/1474
	# @used-by :meth:`FreestylePyAstScanner.__arg_is_temp()`
	# @used-by :meth:`FreestylePyAstScanner.__bind_py_node()`
	# @used-by :meth:`FreestylePyAstScanner.__eval_path_call()`
	@classmethod
	def __eval_path_expr(cls, expr: Any, pvars: dict[str, tuple[bool, str | None]]) -> tuple[bool, str | None]:
		if not (isinstance(expr, ast.BinOp) and isinstance(expr.op, ast.Div)):
			r: tuple[bool, str | None] = (False, expr.value) if isinstance(expr, ast.Constant) and isinstance(expr.value, str) else (pvars.get(expr.id, (False, None)) if isinstance(expr, ast.Name) else (cls.__eval_path_call(expr, pvars) if isinstance(expr, ast.Call) else (False, None)))
		else:
			(lt, ll), (_, rl) = (cls.__eval_path_expr(expr.left, pvars), cls.__eval_path_expr(expr.right, pvars))
			r = (True, None) if lt and cls.__is_safe_rel_part(rl) else ((False, f'{ll}/{rl}') if (not lt) and None is not ll and None is not rl else (False, None))
		return r
	# 2026-12-31
	# "Short-circuit workflow CLI gates in O(1) for freestyle and emergency sessions":
	# https://github.com/dmitry-ai/harness/issues/1474
	# @used-by :meth:`FreestylePyAstScanner.__eval_path_call()`
	# @used-by :meth:`FreestylePyAstScanner.__eval_path_expr()`
	@staticmethod
	def __is_safe_rel_part(raw: str | None) -> bool:
		return bool(n := str(raw or '').replace('\\', '/')) and (not n.startswith('/')) and (not (2 <= len(n) and ':' == n[1])) and ('..' not in n.split('/'))
	# 2026-12-31
	# "Short-circuit workflow CLI gates in O(1) for freestyle and emergency sessions":
	# https://github.com/dmitry-ai/harness/issues/1474
	# @used-by :meth:`FreestylePyAstScanner.__call_writes_non_temp()`
	@classmethod
	def __mut_targets(cls, node: Any, fname: str) -> list[Any]:
		fn = node.func
		return [node.args[1] if 2 <= len(node.args) else {k.arg: k.value for k in node.keywords}.get('dst')] if fname in ('copy', 'copy2', 'copyfile', 'copytree') else ((tgts if 2 == len(tgts := ([fn.value, *node.args[:1]] if isinstance(fn, ast.Attribute) and 1 == len(node.args) else list(node.args[:2]))) else []) if fname in ('hardlink_to', 'link', 'move', 'rename', 'replace', 'symlink', 'symlink_to') else ([node.args[0] if node.args else None] if isinstance(fn, ast.Name) or (isinstance(fn, ast.Attribute) and isinstance(fn.value, ast.Name) and fn.value.id in ('nt', 'os', 'posix', 'shutil')) else [fn.value]))
	# 2026-12-31
	# "Short-circuit workflow CLI gates in O(1) for freestyle and emergency sessions":
	# https://github.com/dmitry-ai/harness/issues/1474
	# @used-by :meth:`FreestylePyAstScanner.__call_writes_non_temp()`
	@classmethod
	def __open_writes_non_temp(cls, node: Any, pvars: dict[str, tuple[bool, str | None]], ctx: tuple[Path | None, Path | None, bool]) -> bool:
		fn, kws = (node.func, {k.arg: k.value for k in node.keywords})
		is_mod = isinstance(fn, ast.Attribute) and isinstance(fn.value, ast.Name) and fn.value.id in ('builtins', 'codecs', 'io', 'os')
		is_pm = isinstance(fn, ast.Attribute) and (not is_mod)
		path_e, m_node = (fn.value if is_pm else (node.args[0] if node.args else (kws.get('file') or kws.get('path'))), node.args[0 if is_pm else 1] if (0 if is_pm else 1) < len(node.args) else kws.get('mode'))
		return ((is_mod and 'os' == fn.value.id) or (isinstance(m_node, ast.Constant) and isinstance(m_node.value, str) and any((ch in m_node.value for ch in ('+', 'a', 'w', 'x')))) or (None is not m_node and (not isinstance(m_node, ast.Constant)))) and (not cls.__arg_is_temp(path_e, pvars, ctx))
	# 2026-12-31
	# "Short-circuit workflow CLI gates in O(1) for freestyle and emergency sessions":
	# https://github.com/dmitry-ai/harness/issues/1474
	# @used-by :meth:`FreestylePyAstScanner.__bind_py_node()`
	# @used-by :meth:`FreestylePyAstScanner.check_py_ast()`
	@classmethod
	def __scan_py_node(cls, node: Any, state: tuple[dict[str, tuple[bool, str | None]], set[str], set[str]], ctx: tuple[Path | None, Path | None, bool]) -> bool:
		if None is node:
			r = False
		elif isinstance(node, ast.ImportFrom):
			state[2].update((al.asname or al.name for al in node.names if 'open' == al.name))
			state[1].update((al.asname or al.name for al in node.names if al.name in cls.__PY_MUTATE_FUNCS))
			r = False
		elif isinstance(node, (ast.Assign, ast.AnnAssign, ast.withitem)):
			r = cls.__bind_py_node(node, state, ctx)
		else:
			r = (isinstance(node, ast.Call) and cls.__call_writes_non_temp(node, state, ctx)) or any((cls.__scan_py_node(ch, state, ctx) for ch in ast.iter_child_nodes(node)))
		return r
	# 2026-12-31
	# "Short-circuit workflow CLI gates in O(1) for freestyle and emergency sessions":
	# https://github.com/dmitry-ai/harness/issues/1474
	# @used-by :meth:`Df.Harness.Gate.FreestyleReadOnlyGuard.FreestyleReadOnlyGuard.__inv_mutates_non_temp()`
	# @used-by tests/201–220/206.py::T206::t1
	@classmethod
	def check_py_ast(cls, code: str, ctx: tuple[Path | None, Path | None, bool]) -> bool:
		try:
			r = cls.__scan_py_node(ast.parse(code), ({}, set(), set()), ctx)
		except SyntaxError:
			r = any((tok in code.lower() for tok in ('.open(', '.unlink(', '.write_bytes(', '.write_text(', 'open(', 'rmtree(')))
		return r
	# 2026-12-31
	# "Short-circuit workflow CLI gates in O(1) for freestyle and emergency sessions":
	# https://github.com/dmitry-ai/harness/issues/1474
	# @used-by :meth:`Df.Harness.Gate.FreestyleReadOnlyGuard.FreestyleReadOnlyGuard.check_agent_freestyle_enable()`
	# @used-by tests/201–220/206.py::T206::t1
	@staticmethod
	def py_invokes_freestyle_enable(code: str) -> bool:
		try:
			toks = {t for n in ast.walk(ast.parse(code)) for t in ((n.id.lower(),) if isinstance(n, ast.Name) else ((n.attr.lower(),) if isinstance(n, ast.Attribute) else ((n.value.lower(),) if isinstance(n, ast.Constant) and isinstance(n.value, str) else (tuple(((a.name or '').lower().rsplit('.', 1)[-1] for a in n.names)) if isinstance(n, (ast.Import, ast.ImportFrom)) else ()))))}
			r = any(('freestyle-enable' in t for t in toks)) or (any((t in toks for t in ('freestyleoverridecli', 'freestyleoverridestore'))) and any((t in toks for t in ('enable', 'exec_enable', 'getattr', 'trigger_source'))))
		except SyntaxError:
			r = 'freestyle-enable' in (low := code.lower()) or (('freestyleoverridestore' in low or 'freestyleoverridecli' in low) and any((k in low for k in ('enable', 'exec_enable', 'getattr', 'trigger_source'))))
		return r