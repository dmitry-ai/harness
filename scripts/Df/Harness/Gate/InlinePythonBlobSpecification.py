# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections import Counter
from pathlib import Path
import ast
# 2026-12-27 "Harden PreTool edit_file size checks and static AST meta-gates": https://github.com/dmitry-ai/harness/issues/1043
class InlinePythonBlobSpecification:
	__BUILTIN_EXEC_ERR = 'InlinePythonBlobSpecification: prohibited exec() call in {rel}:{lineno}; use an isolated Python module instead'
	__DASH_C_ERR = 'InlinePythonBlobSpecification: prohibited Python -c inline code blob in {rel}:{lineno}; extract a standalone module and run python -I <script>'
	__PY_EXE_NAMES = frozenset({'py', 'py.exe', 'python', 'python.exe', 'python3', 'python3.exe', 'pythonw', 'pythonw.exe'})
	__SELF_PATH = 'scripts/Df/Harness/Gate/InlinePythonBlobSpecification.py'
	__SHORT_PY_FLAGS = frozenset('BEIOPQRSuvbdins')
	__TARGET_PREFIXES = ('apps/', 'platforms/', 'scripts/')
	# 2026-12-27 "Harden PreTool edit_file size checks and static AST meta-gates": https://github.com/dmitry-ai/harness/issues/1043
	# @used-by :meth:`InlinePythonBlobSpecification.__filter_ratchet()`
	@classmethod
	def __baseline_counts(cls, baseline_source: str | None, rel: str) -> Counter[str]:
		r: Counter[str] = Counter()
		if None is not baseline_source:
			try:
				btree = ast.parse(baseline_source)
			except SyntaxError:
				btree = None
			if None is not btree:
				r = Counter((sig for sig, _ in cls.__scan_findings(btree, rel)))
		return r
	# 2026-12-27 "Harden PreTool edit_file size checks and static AST meta-gates": https://github.com/dmitry-ai/harness/issues/1043
	# @used-by :meth:`InlinePythonBlobSpecification.__scan_findings()`
	@staticmethod
	def __collect_aliases(tree: ast.Module) -> tuple[set[str], set[str], set[str], set[str]]:
		sys_al, exe_al, bi_al, exec_al = ({'sys'}, set(), {'builtins'}, {'exec'})
		targets = {(None, 'builtins'): bi_al, (None, 'sys'): sys_al, ('builtins', 'exec'): exec_al, ('sys', 'executable'): exe_al}
		for node in ast.walk(tree):
			if isinstance(node, (ast.Import, ast.ImportFrom)):
				mod = node.module if isinstance(node, ast.ImportFrom) else None
				for al in node.names:
					if None is not (dst := targets.get((mod, al.name))):
						dst.add(al.asname or al.name)
		return (sys_al, exe_al, bi_al, exec_al)
	# 2026-12-27 "Harden PreTool edit_file size checks and static AST meta-gates": https://github.com/dmitry-ai/harness/issues/1043
	# @used-by :meth:`InlinePythonBlobSpecification.__scan_node()`
	@classmethod
	def __dash_c_code_arg(cls, seq: ast.List | ast.Tuple, sys_al: set[str], exe_al: set[str]) -> ast.AST | None:
		elts, r = (seq.elts, None)
		if 2 <= len(elts) and cls.__is_python_exe(elts[0], sys_al, exe_al):
			idx = 1
			while idx < len(elts) and isinstance(elts[idx], ast.Constant) and isinstance(elts[idx].value, str):
				val = elts[idx].value
				kind = cls.__match_dash_c_flag(val)
				if 'inline' == kind or ('next' == kind and idx + 1 < len(elts)):
					r = elts[idx] if 'inline' == kind else elts[idx + 1]
					break
				if val in ('-m', '--') or (not val.startswith('-')):
					break
				idx += 2 if val in ('-W', '-X') else 1
		return r
	# 2026-12-27 "Harden PreTool edit_file size checks and static AST meta-gates": https://github.com/dmitry-ai/harness/issues/1043
	# @used-by :meth:`InlinePythonBlobSpecification.evaluate_source()`
	@classmethod
	def __filter_ratchet(cls, findings: list[tuple[str, str]], baseline_source: str | None, rel: str) -> list[str]:
		out: list[str] = []
		if findings:
			base_counts, seen, emitted = (cls.__baseline_counts(baseline_source, rel), Counter(), set())
			for sig, msg in findings:
				seen[sig] += 1
				if seen[sig] > base_counts.get(sig, 0) and msg not in emitted:
					emitted.add(msg)
					out.append(msg)
		return out
	# 2026-12-27 "Harden PreTool edit_file size checks and static AST meta-gates": https://github.com/dmitry-ai/harness/issues/1043
	# @used-by :meth:`InlinePythonBlobSpecification.__scan_node()`
	@staticmethod
	def __is_exec_call(node: ast.Call, bi_al: set[str], exec_al: set[str]) -> bool:
		fn = node.func
		by_name = isinstance(fn, ast.Name) and fn.id in exec_al
		by_bi = isinstance(fn, ast.Attribute) and 'exec' == fn.attr and isinstance(fn.value, ast.Name) and fn.value.id in bi_al
		return by_name or by_bi
	# 2026-12-27 "Harden PreTool edit_file size checks and static AST meta-gates": https://github.com/dmitry-ai/harness/issues/1043
	# @used-by :meth:`InlinePythonBlobSpecification.__dash_c_code_arg()`
	@classmethod
	def __is_python_exe(cls, node: ast.AST, sys_al: set[str], exe_al: set[str]) -> bool:
		cur = node
		if isinstance(cur, ast.Call) and 1 == len(cur.args) and ((isinstance(cur.func, ast.Name) and 'str' == cur.func.id) or (isinstance(cur.func, ast.Attribute) and 'fspath' == cur.func.attr)):
			cur = cur.args[0]
		if isinstance(cur, ast.Attribute) and 'executable' == cur.attr and isinstance(cur.value, ast.Name) and cur.value.id in sys_al:
			r = True
		elif isinstance(cur, ast.Constant) and isinstance(cur.value, str):
			bn = Path(cur.value.replace('\\', '/')).name.lower()
			r = bn in cls.__PY_EXE_NAMES or bn.startswith('python3.')
		elif isinstance(cur, ast.Name):
			low = cur.id.lower()
			r = cur.id in exe_al or 'python' in low or low in ('py_bin', 'py_exe')
		else:
			r = False
		return r
	# 2026-12-27 "Harden PreTool edit_file size checks and static AST meta-gates": https://github.com/dmitry-ai/harness/issues/1043
	# @used-by :meth:`InlinePythonBlobSpecification.__dash_c_code_arg()`
	@classmethod
	def __match_dash_c_flag(cls, val: str) -> str:
		r = ''
		if val.startswith('-') and (not val.startswith('--')) and 2 <= len(val):
			c_idx = val.find('c', 1)
			if -1 != c_idx and all((ch in cls.__SHORT_PY_FLAGS for ch in val[1:c_idx])):
				r = 'next' if c_idx == len(val) - 1 else 'inline'
		return r
	# 2026-12-27 "Harden PreTool edit_file size checks and static AST meta-gates": https://github.com/dmitry-ai/harness/issues/1043
	# @used-by :meth:`InlinePythonBlobSpecification.evaluate_source()`
	# @used-by :meth:`InlinePythonBlobSpecification.is_target()`
	@staticmethod
	def __norm_rel(rel_path: str) -> str:
		r = str(rel_path or '').strip().replace('\\', '/')
		while r.startswith('./') or r.startswith('/'):
			r = r[2:] if r.startswith('./') else r[1:]
		return r
	# 2026-12-27 "Harden PreTool edit_file size checks and static AST meta-gates": https://github.com/dmitry-ai/harness/issues/1043
	# @used-by :meth:`InlinePythonBlobSpecification.__baseline_counts()`
	# @used-by :meth:`InlinePythonBlobSpecification.evaluate_source()`
	@classmethod
	def __scan_findings(cls, tree: ast.Module, rel: str) -> list[tuple[str, str]]:
		sys_al, exe_al, bi_al, exec_al = cls.__collect_aliases(tree)
		out: list[tuple[str, str]] = []
		cls.__walk_scope(tree.body, 'module', (sys_al, exe_al, bi_al, exec_al, rel, out))
		return out
	# 2026-12-27 "Harden PreTool edit_file size checks and static AST meta-gates": https://github.com/dmitry-ai/harness/issues/1043
	# @used-by :meth:`InlinePythonBlobSpecification.__walk_scope()`
	@classmethod
	def __scan_header(cls, stmt: ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef, scope: str, ctx: tuple) -> None:
		nodes: list[ast.AST | None] = list(stmt.decorator_list)
		if isinstance(stmt, ast.ClassDef):
			nodes.extend((*stmt.bases, *stmt.keywords))
		else:
			nodes.extend((*stmt.args.defaults, *stmt.args.kw_defaults, stmt.returns))
		for node in nodes:
			if None is not node:
				cls.__scan_node(node, scope, ctx)
	# 2026-12-27 "Harden PreTool edit_file size checks and static AST meta-gates": https://github.com/dmitry-ai/harness/issues/1043
	# @used-by :meth:`InlinePythonBlobSpecification.__scan_header()`
	# @used-by :meth:`InlinePythonBlobSpecification.__walk_scope()`
	@classmethod
	def __scan_node(cls, root: ast.AST, scope: str, ctx: tuple) -> None:
		sys_al, exe_al, bi_al, exec_al, rel, out = ctx
		for node in ast.walk(root):
			if isinstance(node, ast.Call) and cls.__is_exec_call(node, bi_al, exec_al):
				out.append((f'exec:{scope}', cls.__BUILTIN_EXEC_ERR.format(lineno=node.lineno, rel=rel)))
			elif isinstance(node, (ast.List, ast.Tuple)):
				code_arg = cls.__dash_c_code_arg(node, sys_al, exe_al)
				if None is not code_arg:
					sig = f'py_dash_c:{scope}:{ast.dump(code_arg)[:60]}'
					out.append((sig, cls.__DASH_C_ERR.format(lineno=node.lineno, rel=rel)))
	# 2026-12-27 "Harden PreTool edit_file size checks and static AST meta-gates": https://github.com/dmitry-ai/harness/issues/1043
	# @used-by :meth:`InlinePythonBlobSpecification.__scan_findings()`
	@classmethod
	def __walk_scope(cls, stmts: list[ast.stmt], scope: str, ctx: tuple) -> None:
		for stmt in stmts:
			if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
				cls.__scan_header(stmt, scope, ctx)
				cls.__walk_scope(stmt.body, f'{scope}.{stmt.name}', ctx)
			else:
				cls.__scan_node(stmt, scope, ctx)
	# 2026-12-27 "Harden PreTool edit_file size checks and static AST meta-gates": https://github.com/dmitry-ai/harness/issues/1043
	# @used-by :meth:`Df.Harness.Arch.PrePrepareStaticGate.PrePrepareStaticGate.__filter_code_budgets()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.StagedAstGuardsCheck.StagedAstGuardsCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Gate.CommandRegexBanPreToolGate.CommandRegexBanPreToolGate.__evaluate_inline_py()`
	# @used-by tests/21–40/21.py::T21::t14
	# @used-by tests/21–40/21.py::T21::t17
	@classmethod
	def evaluate_source(cls, source: str, *, rel_path: str, baseline_source: str | None=None) -> list[str]:
		rel = cls.__norm_rel(rel_path)
		if not cls.is_target(rel):
			r: list[str] = []
		else:
			try:
				tree = ast.parse(source or '')
			except SyntaxError:
				r = []
			else:
				r = cls.__filter_ratchet(cls.__scan_findings(tree, rel), baseline_source, rel)
		return r
	# 2026-12-27 "Harden PreTool edit_file size checks and static AST meta-gates": https://github.com/dmitry-ai/harness/issues/1043
	# @used-by :meth:`Df.Harness.Arch.PrePrepareStaticGate.PrePrepareStaticGate.__filter_code_budgets()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.StagedAstGuardsCheck.StagedAstGuardsCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Gate.CommandRegexBanPreToolGate.CommandRegexBanPreToolGate.__evaluate_all()`
	# @used-by :meth:`Df.Harness.Gate.CommandRegexBanPreToolGate.CommandRegexBanPreToolGate.__is_any_target()`
	# @used-by :meth:`InlinePythonBlobSpecification.evaluate_source()`
	# @used-by tests/21–40/21.py::T21::t14
	@classmethod
	def is_target(cls, rel_path: str) -> bool:
		low = cls.__norm_rel(rel_path).lower()
		return low.startswith(cls.__TARGET_PREFIXES) and low.endswith('.py') and cls.__SELF_PATH.lower() != low
