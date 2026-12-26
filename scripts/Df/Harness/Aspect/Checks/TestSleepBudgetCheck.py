# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Implement Python CODE-1 and test-sleep budget checks in AspectCatalog": https://github.com/dmitry-ai/harness/issues/888
from __future__ import annotations
from collections.abc import Sequence
from pathlib import Path
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
# 2026-12-25 "Enforce non-waivable static AST guards for numbered tests": https://github.com/dmitry-ai/harness/issues/943
from Df.Harness.Tdd.TestLayoutSpecification import TestLayoutSpecification
import ast
import re
class TestSleepBudgetCheck:
	ASPECT_ID = 'code4.test_sleep_budget'
	# 2026-12-25 "Enforce non-waivable static AST guards for numbered tests": https://github.com/dmitry-ai/harness/issues/943
	# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
	MAX_SLEEP_SECONDS = 0.0
	MAX_WATCHDOG_SECONDS = 0.02
	RULE_REF = 'CODE-4'
	__CANARY_FUNCS = frozenset({'CanaryProbe', 'dfh_run_large_transcript_latency_canary', 'promote_runtime_snapshot'})
	__SETUP_METHODS = frozenset({'setUp', 'setUpClass'})
	__STUB_SLEEP_RE = re.compile(r'\bsleep\s*\(\s*([0-9]+(?:\.[0-9]+)?)\s*\)')
	__SUBPROC_CALLS = frozenset({'Popen', 'check_call', 'check_output', 'run'})
	__WATCHDOG_ENV_KEY = 'HARNESS_HOOK_WATCHDOG_SECONDS'
	# @used-by :meth:`TestSleepBudgetCheck.__check_canary_call()`
	# @used-by :meth:`TestSleepBudgetCheck.__uses_hook_runner_subprocess()`
	@staticmethod
	def __call_name(node: ast.Call) -> str:
		if isinstance(node.func, ast.Name):
			r = node.func.id
		elif isinstance(node.func, ast.Attribute):
			r = node.func.attr
		else:
			r = ''
		return r
	# 2026-12-25 "Enforce non-waivable static AST guards for numbered tests": https://github.com/dmitry-ai/harness/issues/943
	# @used-by :meth:`TestSleepBudgetCheck.__check_scope_nodes()`
	@classmethod
	def __check_canary_call(cls, node: ast.Call, rel: str, stub_line: int | None) -> list[Violation]:
		name = cls.__call_name(node)
		out: list[Violation] = []
		if name in cls.__CANARY_FUNCS:
			val = cls.__kw_number(node, 'hang_timeout_seconds')
			# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
			if None is not val and (0.0 >= val or cls.MAX_WATCHDOG_SECONDS < val):
				out.append(Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=f'CODE-4 ({rel}:{node.lineno}): {name}(hang_timeout_seconds={val}) must be in (0, {cls.MAX_WATCHDOG_SECONDS}s] test budget', line=node.lineno, fingerprint=f'hang_timeout_hi:{name}:{val}'))
			elif None is val and None is not stub_line and stub_line <= int(getattr(node, 'lineno', 0)):
				out.append(Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=f'CODE-4 ({rel}:{node.lineno}): {name}() with sleeping stub must set hang_timeout_seconds in (0, {cls.MAX_WATCHDOG_SECONDS}]', line=node.lineno, fingerprint=f'hang_timeout_missing:{name}'))
		return out
	# 2026-12-25 "Enforce non-waivable static AST guards for numbered tests": https://github.com/dmitry-ai/harness/issues/943
	# @used-by :meth:`TestSleepBudgetCheck.__check_scope_nodes()`
	@classmethod
	def __check_direct_sleep(cls, node: ast.Call, rel: str, sleep_mods: set[str], direct_sleeps: set[str]) -> tuple[list[Violation], float]:
		out: list[Violation] = []
		dur = 0.0
		if cls.__is_real_sleep_call(node, sleep_mods, direct_sleeps):
			arg = node.args[0] if node.args else cls.__kw_node(node, ('delay', 'secs', 'seconds'))
			val = cls.__const_number(arg, allow_str=False)
			if None is val:
				out.append(Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=f'CODE-4 ({rel}:{node.lineno}): non-constant sleep() prohibited in tests; use FakeClock or literal <= {cls.MAX_SLEEP_SECONDS}s', line=node.lineno, fingerprint=f'sleep_nonconst:{node.lineno}'))
			elif cls.MAX_SLEEP_SECONDS < val:
				out.append(Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=f'CODE-4 ({rel}:{node.lineno}): test sleep({val}) exceeds {cls.MAX_SLEEP_SECONDS}s hard budget; use FakeClock', line=node.lineno, fingerprint=f'sleep:{val}'))
				dur = max(0.0, val)
			else:
				dur = max(0.0, val)
		return (out, dur)
	# 2026-12-25 "Enforce non-waivable static AST guards for numbered tests": https://github.com/dmitry-ai/harness/issues/943
	# @used-by :meth:`TestSleepBudgetCheck.__walk_scope()`
	@classmethod
	def __check_scope_nodes(cls, nodes: Sequence[ast.AST], rel: str, stub_line: int | None, wd_ok: bool, scope_line: int, *, is_func: bool=False, sleep_mods: set[str], direct_sleeps: set[str]) -> list[Violation]:
		out: list[Violation] = []
		total_sleep = 0.0
		for sub in nodes:
			if isinstance(sub, ast.Call):
				out.extend(cls.__check_canary_call(sub, rel, stub_line))
				s_viol, s_dur = cls.__check_direct_sleep(sub, rel, sleep_mods, direct_sleeps)
				out.extend(s_viol)
				total_sleep += s_dur
		if is_func and cls.MAX_SLEEP_SECONDS < round(total_sleep, 6) and (not any((v.fingerprint.startswith('sleep:') for v in out))):
			out.append(Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=f'CODE-4 ({rel}:{scope_line}): cumulative test sleep {total_sleep:.4f}s exceeds {cls.MAX_SLEEP_SECONDS}s hard budget', line=scope_line, fingerprint=f'sleep_sum:{total_sleep:.4f}'))
		if None is not stub_line and cls.__uses_hook_runner_subprocess(nodes) and (not wd_ok):
			# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
			out.append(Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=f'CODE-4 ({rel}:{scope_line}): harness_hook_runner test with sleeping stub must set HARNESS_HOOK_WATCHDOG_SECONDS in (0, {cls.MAX_WATCHDOG_SECONDS}]', line=scope_line, fingerprint='watchdog_env_missing:harness_hook_runner'))
		return out
	# 2026-12-25 "Enforce non-waivable static AST guards for numbered tests": https://github.com/dmitry-ai/harness/issues/943
	# @used-by :meth:`TestSleepBudgetCheck.evaluate()`
	@classmethod
	def __check_watchdog_env_values(cls, nodes: Sequence[ast.AST], rel: str) -> list[Violation]:
		out: list[Violation] = []
		for ln, val in cls.__iter_watchdog_env_values(nodes):
			# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
			if 0.0 >= val or cls.MAX_WATCHDOG_SECONDS < val:
				out.append(Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=f'CODE-4 ({rel}:{ln}): HARNESS_HOOK_WATCHDOG_SECONDS={val} must be in (0, {cls.MAX_WATCHDOG_SECONDS}s] test budget', line=ln, fingerprint=f'watchdog_env_hi:{val}'))
		return out
	# @used-by :meth:`TestSleepBudgetCheck.__walk_scope()`
	@classmethod
	def __class_setup_wd_ok(cls, cls_node: ast.ClassDef) -> bool:
		r = False
		for stmt in cls_node.body:
			if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)) and stmt.name in cls.__SETUP_METHODS:
				setup_nodes, _ = cls.__iter_direct_nodes(stmt.body)
				if cls.__has_valid_watchdog_env(setup_nodes):
					r = True
					break
		return r
	# 2026-12-25 "Enforce non-waivable static AST guards for numbered tests": https://github.com/dmitry-ai/harness/issues/943
	# @used-by :meth:`TestSleepBudgetCheck.__collect_sleep_aliases()`
	@staticmethod
	def __collect_from_sleep_aliases(node: ast.ImportFrom, mods: set[str], direct: set[str]) -> None:
		for a in node.names:
			if 'sleep' == a.name:
				direct.add(a.asname or a.name)
			elif '*' == a.name:
				direct.add('sleep')
			elif 'asyncio' == node.module and 'tasks' == a.name:
				mods.add(a.asname or a.name)
	# 2026-12-25 "Enforce non-waivable static AST guards for numbered tests": https://github.com/dmitry-ai/harness/issues/943
	# @used-by :meth:`TestSleepBudgetCheck.evaluate()`
	@classmethod
	def __collect_sleep_aliases(cls, tree: ast.Module) -> tuple[set[str], set[str]]:
		mods, direct = (set(), set())
		for node in ast.walk(tree):
			if isinstance(node, ast.Import):
				for a in node.names:
					if a.name in ('asyncio', 'asyncio.tasks', 'time'):
						mods.add(a.asname or a.name.split('.', 1)[0])
			elif isinstance(node, ast.ImportFrom) and node.module in ('asyncio', 'asyncio.tasks', 'time'):
				cls.__collect_from_sleep_aliases(node, mods, direct)
		return (mods, direct)
	# @used-by :meth:`TestSleepBudgetCheck.__check_direct_sleep()`
	# @used-by :meth:`TestSleepBudgetCheck.__kw_number()`
	# @used-by :meth:`TestSleepBudgetCheck.__watchdog_assign_values()`
	# @used-by :meth:`TestSleepBudgetCheck.__watchdog_dict_values()`
	@classmethod
	def __const_number(cls, node: ast.AST | None, *, allow_str: bool) -> float | None:
		r: float | None = None
		if isinstance(node, ast.Constant):
			if isinstance(node.value, (int, float)) and (not isinstance(node.value, bool)):
				r = float(node.value)
			elif allow_str and isinstance(node.value, str):
				try:
					r = float(node.value.strip())
				except ValueError:
					pass
		elif isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
			inner = cls.__const_number(node.operand, allow_str=False)
			r = (-inner if isinstance(node.op, ast.USub) else inner) if None is not inner else None
		return r
	# @used-by :meth:`TestSleepBudgetCheck.__walk_scope()`
	@classmethod
	def __first_stub_line(cls, nodes: Sequence[ast.AST]) -> int | None:
		best: int | None = None
		for sub in nodes:
			if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
				if 'while True:' in sub.value or any((cls.MAX_SLEEP_SECONDS < float(m.group(1)) for m in cls.__STUB_SLEEP_RE.finditer(sub.value))):
					ln = int(getattr(sub, 'lineno', 1))
					best = ln if None is best or ln < best else best
		return best
	# @used-by :meth:`TestSleepBudgetCheck.__class_setup_wd_ok()`
	# @used-by :meth:`TestSleepBudgetCheck.__walk_scope()`
	@classmethod
	def __has_valid_watchdog_env(cls, nodes: Sequence[ast.AST]) -> bool:
		# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
		return any((0.0 < val <= cls.MAX_WATCHDOG_SECONDS for _, val in cls.__iter_watchdog_env_values(nodes)))
	# 2026-12-25 "Enforce non-waivable static AST guards for numbered tests": https://github.com/dmitry-ai/harness/issues/943
	# @used-by :meth:`TestSleepBudgetCheck.__is_real_sleep_call()`
	@staticmethod
	def __is_dyn_sleep_mod_call(expr: ast.expr) -> bool:
		r = False
		if isinstance(expr, ast.Call):
			fn = expr.func
			is_imp = (isinstance(fn, ast.Name) and fn.id in ('__import__', 'import_module')) or (isinstance(fn, ast.Attribute) and fn.attr in ('__import__', 'import_module'))
			arg = expr.args[0] if expr.args else next((kw.value for kw in expr.keywords if 'name' == kw.arg), None)
			r = is_imp and isinstance(arg, ast.Constant) and arg.value in ('asyncio', 'asyncio.tasks', 'time')
		return r
	# 2026-12-25 "Enforce non-waivable static AST guards for numbered tests": https://github.com/dmitry-ai/harness/issues/943
	# @used-by :meth:`TestSleepBudgetCheck.__check_direct_sleep()`
	@staticmethod
	def __is_real_sleep_call(node: ast.Call, sleep_mods: set[str], direct_sleeps: set[str]) -> bool:
		fn = node.func
		if isinstance(fn, ast.Name):
			r = fn.id in direct_sleeps
		elif isinstance(fn, ast.Attribute) and 'sleep' == fn.attr:
			val = fn.value
			r = (isinstance(val, ast.Name) and val.id in sleep_mods) or (isinstance(val, ast.Attribute) and 'tasks' == val.attr and isinstance(val.value, ast.Name) and val.value.id in sleep_mods) or TestSleepBudgetCheck.__is_dyn_sleep_mod_call(val)
		else:
			r = False
		return r
	# 2026-12-25 "Enforce non-waivable static AST guards for numbered tests": https://github.com/dmitry-ai/harness/issues/943
	# @used-by :meth:`TestSleepBudgetCheck.evaluate()`
	@staticmethod
	def __is_test_py(raw_path: str, repo_root: str | None=None) -> bool:
		tail = TestLayoutSpecification.test_tail(raw_path, repo_root=repo_root)
		return None is not tail and tail.endswith('.py')
	# @used-by :meth:`TestSleepBudgetCheck.__class_setup_wd_ok()`
	# @used-by :meth:`TestSleepBudgetCheck.__walk_scope()`
	@staticmethod
	def __iter_direct_nodes(stmts: Sequence[ast.stmt]) -> tuple[list[ast.AST], list[ast.AST]]:
		out: list[ast.AST] = []
		children: list[ast.AST] = []
		stack: list[ast.AST] = list(reversed(stmts))
		while stack:
			cur = stack.pop()
			if isinstance(cur, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
				children.append(cur)
				continue
			out.append(cur)
			stack.extend(reversed(list(ast.iter_child_nodes(cur))))
		return (out, children)
	# @used-by :meth:`TestSleepBudgetCheck.__check_watchdog_env_values()`
	# @used-by :meth:`TestSleepBudgetCheck.__has_valid_watchdog_env()`
	@classmethod
	def __iter_watchdog_env_values(cls, nodes: Sequence[ast.AST]) -> list[tuple[int, float]]:
		out: list[tuple[int, float]] = []
		for sub in nodes:
			if isinstance(sub, ast.Dict):
				out.extend(cls.__watchdog_dict_values(sub))
			elif isinstance(sub, ast.Assign):
				out.extend(cls.__watchdog_assign_values(sub))
		return out
	# @used-by :meth:`TestSleepBudgetCheck.__check_direct_sleep()`
	# @used-by :meth:`TestSleepBudgetCheck.__kw_number()`
	@staticmethod
	def __kw_node(node: ast.Call, names: tuple[str, ...]) -> ast.AST | None:
		r: ast.AST | None = None
		for kw in node.keywords:
			if kw.arg in names:
				r = kw.value
				break
		return r
	# @used-by :meth:`TestSleepBudgetCheck.__check_canary_call()`
	@classmethod
	def __kw_number(cls, node: ast.Call, kw_name: str) -> float | None:
		return cls.__const_number(cls.__kw_node(node, (kw_name,)), allow_str=False)
	# @used-by :meth:`TestSleepBudgetCheck.__walk_scope()`
	@staticmethod
	def __merge_stub_line(inherited: int | None, local: int | None) -> int | None:
		if None is inherited:
			r = local
		elif None is local:
			r = inherited
		else:
			r = min(inherited, local)
		return r
	# @used-by :meth:`TestSleepBudgetCheck.__check_scope_nodes()`
	@classmethod
	def __uses_hook_runner_subprocess(cls, nodes: Sequence[ast.AST]) -> bool:
		has_runner, has_sub = (False, False)
		for sub in nodes:
			if isinstance(sub, ast.Constant) and isinstance(sub.value, str) and 'harness_hook_runner' in sub.value:
				has_runner = True
			elif isinstance(sub, ast.Call) and cls.__call_name(sub) in cls.__SUBPROC_CALLS:
				has_sub = True
		return has_runner and has_sub
	# 2026-12-25 "Enforce non-waivable static AST guards for numbered tests": https://github.com/dmitry-ai/harness/issues/943
	# @used-by :meth:`TestSleepBudgetCheck.evaluate()`
	@classmethod
	def __walk_scope(cls, stmts: Sequence[ast.stmt], rel: str, inherited_wd_ok: bool, inherited_stub: int | None, scope_line: int, *, is_func: bool=False, sleep_mods: set[str], direct_sleeps: set[str]) -> list[Violation]:
		nodes, children = cls.__iter_direct_nodes(stmts)
		wd_ok = inherited_wd_ok or cls.__has_valid_watchdog_env(nodes)
		stub_ln = cls.__merge_stub_line(inherited_stub, cls.__first_stub_line(nodes))
		out = cls.__check_scope_nodes(nodes, rel, stub_ln, wd_ok, scope_line, is_func=is_func, sleep_mods=sleep_mods, direct_sleeps=direct_sleeps)
		for child in children:
			if isinstance(child, ast.ClassDef):
				cls_wd = wd_ok or cls.__class_setup_wd_ok(child)
				out.extend(cls.__walk_scope(child.body, rel, cls_wd, stub_ln, int(getattr(child, 'lineno', 1)), sleep_mods=sleep_mods, direct_sleeps=direct_sleeps))
			elif isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
				out.extend(cls.__walk_scope(child.body, rel, wd_ok, stub_ln, int(getattr(child, 'lineno', 1)), is_func=True, sleep_mods=sleep_mods, direct_sleeps=direct_sleeps))
		return out
	# @used-by :meth:`TestSleepBudgetCheck.__iter_watchdog_env_values()`
	@classmethod
	def __watchdog_assign_values(cls, node: ast.Assign) -> list[tuple[int, float]]:
		out: list[tuple[int, float]] = []
		if 1 == len(node.targets) and isinstance(node.targets[0], ast.Subscript):
			sl = node.targets[0].slice
			if isinstance(sl, ast.Constant) and cls.__WATCHDOG_ENV_KEY == sl.value:
				num = cls.__const_number(node.value, allow_str=True)
				if None is not num:
					out.append((int(getattr(node, 'lineno', 1)), num))
		return out
	# @used-by :meth:`TestSleepBudgetCheck.__iter_watchdog_env_values()`
	@classmethod
	def __watchdog_dict_values(cls, node: ast.Dict) -> list[tuple[int, float]]:
		out: list[tuple[int, float]] = []
		for k, v in zip(node.keys, node.values):
			if isinstance(k, ast.Constant) and cls.__WATCHDOG_ENV_KEY == k.value:
				num = cls.__const_number(v, allow_str=True)
				if None is not num:
					out.append((int(getattr(node, 'lineno', 1)), num))
		return out
	# 2026-12-25 "Enforce non-waivable static AST guards for numbered tests": https://github.com/dmitry-ai/harness/issues/943
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.__python_code_style_specs()`
	# @used-by tests/1–20/2.py::T2::t1
	# @used-by tests/1–20/2.py::T2::t12
	# @used-by tests/1–20/2.py::T2::t6
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		out: list[Violation] = []
		if self.__is_test_py(ctx.target.path, getattr(ctx.target, 'repo_root', None)):
			tree = ctx.py_ast()
			if None is not tree:
				rel = Path(ctx.target.path).as_posix()
				sleep_mods, direct_sleeps = self.__collect_sleep_aliases(tree)
				out.extend(self.__check_watchdog_env_values(list(ast.walk(tree)), rel))
				out.extend(self.__walk_scope(tree.body, rel, False, None, 1, sleep_mods=sleep_mods, direct_sleeps=direct_sleeps))
		return tuple(out)