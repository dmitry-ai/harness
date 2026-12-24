# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Implement Python CODE-1 and test-sleep budget checks in AspectCatalog": https://github.com/dmitry-ai/harness/issues/888
from __future__ import annotations
from collections.abc import Sequence
from pathlib import Path
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
import ast
import re
class TestSleepBudgetCheck:
	ASPECT_ID = 'code4.test_sleep_budget'
	MAX_SLEEP_SECONDS = 0.5
	RULE_REF = 'CODE-4'
	__CANARY_FUNCS = frozenset({'CanaryProbe', 'dfh_run_large_transcript_latency_canary', 'promote_runtime_snapshot'})
	__SETUP_METHODS = frozenset({'setUp', 'setUpClass'})
	__STUB_SLEEP_RE = re.compile(r'\bsleep\s*\(\s*([0-9]+(?:\.[0-9]+)?)\s*\)')
	__SUBPROC_CALLS = frozenset({'Popen', 'check_call', 'check_output', 'run'})
	__WATCHDOG_ENV_KEY = 'HARNESS_HOOK_WATCHDOG_SECONDS'
	# @used-by :meth:`TestSleepBudgetCheck.__check_canary_call()`
	# @used-by :meth:`TestSleepBudgetCheck.__check_direct_sleep()`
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
	# @used-by :meth:`TestSleepBudgetCheck.__check_scope_nodes()`
	@classmethod
	def __check_canary_call(cls, node: ast.Call, rel: str, stub_line: int | None) -> list[Violation]:
		name = cls.__call_name(node)
		out: list[Violation] = []
		if name in cls.__CANARY_FUNCS:
			val = cls.__kw_number(node, 'hang_timeout_seconds')
			if None is not val and cls.MAX_SLEEP_SECONDS < val:
				out.append(Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=f'CODE-4 ({rel}:{node.lineno}): {name}(hang_timeout_seconds={val}) exceeds 0.5s Tier-1 budget', line=node.lineno, fingerprint=f'hang_timeout_hi:{name}:{val}'))
			elif None is val and None is not stub_line and stub_line <= int(getattr(node, 'lineno', 0)):
				out.append(Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=f'CODE-4 ({rel}:{node.lineno}): {name}() with sleeping stub must set hang_timeout_seconds <= 0.5', line=node.lineno, fingerprint=f'hang_timeout_missing:{name}'))
		return out
	# @used-by :meth:`TestSleepBudgetCheck.evaluate()`
	@classmethod
	def __check_direct_sleep(cls, node: ast.Call, rel: str) -> list[Violation]:
		out: list[Violation] = []
		if 'sleep' == cls.__call_name(node):
			arg = node.args[0] if node.args else cls.__kw_node(node, ('secs', 'seconds'))
			val = cls.__const_number(arg, allow_str=False)
			if None is not val and cls.MAX_SLEEP_SECONDS <= val:
				out.append(Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=f'CODE-4 ({rel}:{node.lineno}): Tier-1 test sleep({val}) exceeds 0.5s budget; accelerate/mock waits or move to tests/live/', line=node.lineno, fingerprint=f'sleep:{val}'))
		return out
	# @used-by :meth:`TestSleepBudgetCheck.__walk_scope()`
	@classmethod
	def __check_scope_nodes(cls, nodes: Sequence[ast.AST], rel: str, stub_line: int | None, wd_ok: bool, scope_line: int) -> list[Violation]:
		out: list[Violation] = []
		for sub in nodes:
			if isinstance(sub, ast.Call):
				out.extend(cls.__check_canary_call(sub, rel, stub_line))
		if None is not stub_line and cls.__uses_hook_runner_subprocess(nodes) and (not wd_ok):
			out.append(Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=f'CODE-4 ({rel}:{scope_line}): harness_hook_runner test with sleeping stub must set HARNESS_HOOK_WATCHDOG_SECONDS <= 0.5', line=scope_line, fingerprint='watchdog_env_missing:harness_hook_runner'))
		return out
	# @used-by :meth:`TestSleepBudgetCheck.evaluate()`
	@classmethod
	def __check_watchdog_env_values(cls, nodes: Sequence[ast.AST], rel: str) -> list[Violation]:
		out: list[Violation] = []
		for ln, val in cls.__iter_watchdog_env_values(nodes):
			if cls.MAX_SLEEP_SECONDS < val:
				out.append(Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=f'CODE-4 ({rel}:{ln}): HARNESS_HOOK_WATCHDOG_SECONDS={val} exceeds 0.5s Tier-1 budget', line=ln, fingerprint=f'watchdog_env_hi:{val}'))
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
				if 'while True:' in sub.value or any((cls.MAX_SLEEP_SECONDS <= float(m.group(1)) for m in cls.__STUB_SLEEP_RE.finditer(sub.value))):
					ln = int(getattr(sub, 'lineno', 1))
					best = ln if None is best or ln < best else best
		return best
	# @used-by :meth:`TestSleepBudgetCheck.__class_setup_wd_ok()`
	# @used-by :meth:`TestSleepBudgetCheck.__walk_scope()`
	@classmethod
	def __has_valid_watchdog_env(cls, nodes: Sequence[ast.AST]) -> bool:
		return any((0.0 < val <= cls.MAX_SLEEP_SECONDS for _, val in cls.__iter_watchdog_env_values(nodes)))
	# @used-by :meth:`TestSleepBudgetCheck.evaluate()`
	@staticmethod
	def __is_tier1_test(raw_path: str) -> bool:
		norm = raw_path.replace('\\', '/').lstrip('./')
		fname = Path(norm).name
		in_tests = norm.startswith('tests/') or '/tests/' in norm
		in_live = norm.startswith('tests/live/') or '/tests/live/' in norm
		return in_tests and (not in_live) and fname.startswith('test_') and fname.endswith('.py')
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
	# @used-by :meth:`TestSleepBudgetCheck.evaluate()`
	@classmethod
	def __walk_scope(cls, stmts: Sequence[ast.stmt], rel: str, inherited_wd_ok: bool, inherited_stub: int | None, scope_line: int) -> list[Violation]:
		nodes, children = cls.__iter_direct_nodes(stmts)
		wd_ok = inherited_wd_ok or cls.__has_valid_watchdog_env(nodes)
		stub_ln = cls.__merge_stub_line(inherited_stub, cls.__first_stub_line(nodes))
		out = cls.__check_scope_nodes(nodes, rel, stub_ln, wd_ok, scope_line)
		for child in children:
			if isinstance(child, ast.ClassDef):
				cls_wd = wd_ok or cls.__class_setup_wd_ok(child)
				out.extend(cls.__walk_scope(child.body, rel, cls_wd, stub_ln, int(getattr(child, 'lineno', 1))))
			elif isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
				out.extend(cls.__walk_scope(child.body, rel, wd_ok, stub_ln, int(getattr(child, 'lineno', 1))))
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
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.__python_code_style_specs()`
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		out: list[Violation] = []
		if self.__is_tier1_test(ctx.target.path):
			tree = ctx.py_ast()
			if None is not tree:
				rel = Path(ctx.target.path).as_posix()
				all_nodes = list(ast.walk(tree))
				out.extend(self.__check_watchdog_env_values(all_nodes, rel))
				for node in all_nodes:
					if isinstance(node, ast.Call):
						out.extend(self.__check_direct_sleep(node, rel))
				out.extend(self.__walk_scope(tree.body, rel, False, None, 1))
		return tuple(out)