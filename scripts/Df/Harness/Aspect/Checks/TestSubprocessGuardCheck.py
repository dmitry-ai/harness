# 2026-12-25 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-25 "Enforce non-waivable static AST guards for numbered tests": https://github.com/dmitry-ai/harness/issues/943
from __future__ import annotations
from pathlib import Path
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.Tdd.TestLayoutSpecification import TestLayoutSpecification
import ast
class TestSubprocessGuardCheck:
	ASPECT_ID = 'code4.test_subprocess_guard'
	RULE_REF = 'CODE-4'
	__BANNED_ASYNCIO = frozenset({'create_subprocess_exec', 'create_subprocess_shell', 'subprocess'})
	__BANNED_MODS = frozenset({'multiprocessing', 'pty', 'subprocess'})
	__BANNED_OS_EXACT = frozenset({'fork', 'forkpty', 'popen', 'system'})
	__BANNED_OS_PFX = ('exec', 'posix_spawn', 'spawn')
	__BANNED_SUBMODS = ('asyncio.subprocess', 'concurrent.futures.process')
	__FROM_EXACT_MAP = {'builtins': ('import_fns', frozenset({'__import__'})), 'concurrent': ('futures', frozenset({'futures'})), 'importlib': ('import_fns', frozenset({'import_module'}))}
	# @used-by :meth:`TestSubprocessGuardCheck.__check_call()`
	# @used-by :meth:`TestSubprocessGuardCheck.__dynamic_import_target()`
	@staticmethod
	def __attr_chain(expr: ast.expr) -> tuple[str, ...]:
		parts: list[str] = []
		cur: ast.expr | None = expr
		while isinstance(cur, ast.Attribute):
			parts.append(cur.attr)
			cur = cur.value
		return tuple(reversed((*parts, cur.id))) if isinstance(cur, ast.Name) else ()
	# @used-by :meth:`TestSubprocessGuardCheck.__check_call()`
	@classmethod
	def __chain_violation(cls, chain: tuple[str, ...], lineno: int, rel: str, env: dict[str, set[str]]) -> Violation | None:
		head, attr = (chain[0], chain[-1])
		is_bad = head in env['banned_mods'] or head in env['asyncio_sub'] or (head in env['os'] and cls.__is_banned_os_attr(attr)) or (head in env['asyncio'] and ('subprocess' in chain[1:] or attr in cls.__BANNED_ASYNCIO)) or ((head in env['futures'] or (head in env['concurrent'] and 'futures' in chain[1:])) and ('ProcessPoolExecutor' == attr or 'process' in chain[1:]))
		return Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=f"CODE-4 ({rel}:{lineno}): process spawn call {'.'.join(chain)}() prohibited in tests; mock instead", line=lineno, fingerprint=f'subproc_attr:{attr}') if is_bad else None
	# @used-by :meth:`TestSubprocessGuardCheck.evaluate()`
	@classmethod
	def __check_call(cls, node: ast.Call, rel: str, env: dict[str, set[str]]) -> Violation | None:
		r = cls.__check_dynamic_import(node, rel, env) or cls.__check_dynamic_chained(node, rel, env)
		if None is r:
			fn = node.func
			if isinstance(fn, ast.Name) and (fn.id in env['direct'] or fn.id in ('Popen', 'ProcessPoolExecutor') or (env['os_star'] and cls.__is_banned_os_attr(fn.id))):
				r = Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=f'CODE-4 ({rel}:{node.lineno}): process spawn call {fn.id}() prohibited in tests; mock instead', line=node.lineno, fingerprint=f'subproc_call:{fn.id}')
			elif 2 <= len((chain := cls.__attr_chain(fn))):
				r = cls.__chain_violation(chain, node.lineno, rel, env)
		return r
	# @used-by :meth:`TestSubprocessGuardCheck.__check_call()`
	@classmethod
	def __check_dynamic_chained(cls, node: ast.Call, rel: str, env: dict[str, set[str]]) -> Violation | None:
		r: Violation | None = None
		if isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Call):
			mod = cls.__dynamic_import_target(node.func.value, env)
			attr = node.func.attr
			is_bad = None is not mod and (cls.__is_banned_mod(mod) or ('os' == mod and cls.__is_banned_os_attr(attr)) or ('asyncio' == mod and attr in cls.__BANNED_ASYNCIO) or ('concurrent.futures' == mod and attr in ('ProcessPoolExecutor', 'process')))
			if is_bad:
				r = Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=f'CODE-4 ({rel}:{node.lineno}): dynamic process spawn {mod}.{attr}() prohibited in tests', line=node.lineno, fingerprint=f'subproc_dyn_call:{attr}')
		return r
	# @used-by :meth:`TestSubprocessGuardCheck.__check_call()`
	@classmethod
	def __check_dynamic_import(cls, node: ast.Call, rel: str, env: dict[str, set[str]]) -> Violation | None:
		val = cls.__dynamic_import_target(node, env)
		return Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=f'CODE-4 ({rel}:{node.lineno}): dynamic import of {val!r} prohibited in tests', line=node.lineno, fingerprint=f"subproc_dyn:{val.split('.', 1)[0]}") if None is not val and cls.__is_banned_mod(val) else None
	# @used-by :meth:`TestSubprocessGuardCheck.evaluate()`
	@classmethod
	def __check_import(cls, node: ast.Import, rel: str) -> list[Violation]:
		return [Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=f'CODE-4 ({rel}:{node.lineno}): importing {a.name!r} prohibited in tests; use pure in-process mocks', line=node.lineno, fingerprint=f"subproc_imp:{a.name.split('.', 1)[0]}") for a in node.names if cls.__is_banned_mod(a.name)]
	# @used-by :meth:`TestSubprocessGuardCheck.evaluate()`
	@classmethod
	def __check_import_from(cls, node: ast.ImportFrom, rel: str) -> list[Violation]:
		mod = str(node.module or '')
		if cls.__is_banned_mod(mod):
			r = [Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=f'CODE-4 ({rel}:{node.lineno}): importing from {mod!r} prohibited in tests; use pure in-process mocks', line=node.lineno, fingerprint=f"subproc_from:{mod.split('.', 1)[0]}")]
		elif 'os' == mod:
			r = [Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=f'CODE-4 ({rel}:{node.lineno}): importing os.{a.name} prohibited in tests', line=node.lineno, fingerprint=f'subproc_os:{a.name}') for a in node.names if cls.__is_banned_os_attr(a.name)]
		elif 'asyncio' == mod:
			r = [Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=f'CODE-4 ({rel}:{node.lineno}): importing asyncio.{a.name} prohibited in tests', line=node.lineno, fingerprint=f'subproc_aio:{a.name}') for a in node.names if a.name in cls.__BANNED_ASYNCIO]
		elif 'concurrent.futures' == mod:
			r = [Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=f'CODE-4 ({rel}:{node.lineno}): importing concurrent.futures.{a.name} prohibited in tests', line=node.lineno, fingerprint=f'subproc_ppe:{a.name}') for a in node.names if a.name in ('ProcessPoolExecutor', 'process')]
		else:
			r = []
		return r
	# @used-by :meth:`TestSubprocessGuardCheck.evaluate()`
	@classmethod
	def __collect_aliases(cls, tree: ast.Module) -> dict[str, set[str]]:
		env: dict[str, set[str]] = {'asyncio': set(), 'asyncio_sub': set(), 'banned_mods': set(), 'concurrent': {'concurrent'}, 'direct': set(), 'futures': set(), 'import_fns': set(), 'os': set(), 'os_star': set()}
		for node in ast.walk(tree):
			if isinstance(node, ast.Import):
				cls.__record_import_aliases(node, env)
			elif isinstance(node, ast.ImportFrom):
				cls.__record_from_aliases(node, env)
		return env
	# @used-by :meth:`TestSubprocessGuardCheck.__check_dynamic_chained()`
	# @used-by :meth:`TestSubprocessGuardCheck.__check_dynamic_import()`
	@classmethod
	def __dynamic_import_target(cls, node: ast.Call, env: dict[str, set[str]]) -> str | None:
		fn = node.func
		chain = cls.__attr_chain(fn)
		is_dyn = (isinstance(fn, ast.Name) and (fn.id in env['import_fns'] or '__import__' == fn.id)) or (2 <= len(chain) and chain[-1] in ('__import__', 'import_module'))
		arg = node.args[0] if node.args else next((kw.value for kw in node.keywords if 'name' == kw.arg), None)
		return arg.value.strip() if is_dyn and isinstance(arg, ast.Constant) and isinstance(arg.value, str) else None
	# @used-by :meth:`TestSubprocessGuardCheck.__check_dynamic_chained()`
	# @used-by :meth:`TestSubprocessGuardCheck.__check_dynamic_import()`
	# @used-by :meth:`TestSubprocessGuardCheck.__check_import()`
	# @used-by :meth:`TestSubprocessGuardCheck.__check_import_from()`
	# @used-by :meth:`TestSubprocessGuardCheck.__record_from_aliases()`
	# @used-by :meth:`TestSubprocessGuardCheck.__record_import_aliases()`
	@classmethod
	def __is_banned_mod(cls, mod: str) -> bool:
		root = mod.split('.', 1)[0]
		return root in cls.__BANNED_MODS or any((mod == s or mod.startswith(f'{s}.') for s in cls.__BANNED_SUBMODS))
	# @used-by :meth:`TestSubprocessGuardCheck.__chain_violation()`
	# @used-by :meth:`TestSubprocessGuardCheck.__check_call()`
	# @used-by :meth:`TestSubprocessGuardCheck.__check_dynamic_chained()`
	# @used-by :meth:`TestSubprocessGuardCheck.__check_import_from()`
	# @used-by :meth:`TestSubprocessGuardCheck.__record_from_os()`
	@classmethod
	def __is_banned_os_attr(cls, name: str) -> bool:
		return name in cls.__BANNED_OS_EXACT or name.startswith(cls.__BANNED_OS_PFX)
	# @used-by :meth:`TestSubprocessGuardCheck.__collect_aliases()`
	@classmethod
	def __record_from_aliases(cls, node: ast.ImportFrom, env: dict[str, set[str]]) -> None:
		mod = str(node.module or '')
		exact = cls.__FROM_EXACT_MAP.get(mod)
		if None is not exact:
			env[exact[0]].update((a.asname or a.name for a in node.names if a.name in exact[1]))
		elif 'os' == mod:
			cls.__record_from_os(node, env)
		elif 'asyncio' == mod:
			cls.__record_from_asyncio(node, env)
		elif 'concurrent.futures' == mod:
			cls.__record_from_futures(node, env)
		elif cls.__is_banned_mod(mod):
			env['direct'].update((a.asname or a.name for a in node.names if '*' != a.name))
	# @used-by :meth:`TestSubprocessGuardCheck.__record_from_aliases()`
	@classmethod
	def __record_from_asyncio(cls, node: ast.ImportFrom, env: dict[str, set[str]]) -> None:
		for a in node.names:
			if '*' == a.name:
				env['direct'].update(('create_subprocess_exec', 'create_subprocess_shell'))
				env['asyncio_sub'].add('subprocess')
			elif 'subprocess' == a.name:
				env['asyncio_sub'].add(a.asname or a.name)
			elif a.name in cls.__BANNED_ASYNCIO:
				env['direct'].add(a.asname or a.name)
	# @used-by :meth:`TestSubprocessGuardCheck.__record_from_aliases()`
	@classmethod
	def __record_from_futures(cls, node: ast.ImportFrom, env: dict[str, set[str]]) -> None:
		for a in node.names:
			if '*' == a.name:
				env['direct'].add('ProcessPoolExecutor')
				env['banned_mods'].add('process')
			elif 'ProcessPoolExecutor' == a.name:
				env['direct'].add(a.asname or a.name)
			elif 'process' == a.name:
				env['banned_mods'].add(a.asname or a.name)
	# @used-by :meth:`TestSubprocessGuardCheck.__record_from_aliases()`
	@classmethod
	def __record_from_os(cls, node: ast.ImportFrom, env: dict[str, set[str]]) -> None:
		for a in node.names:
			if '*' == a.name:
				env['os_star'].add('*')
			elif cls.__is_banned_os_attr(a.name):
				env['direct'].add(a.asname or a.name)
	# @used-by :meth:`TestSubprocessGuardCheck.__collect_aliases()`
	@classmethod
	def __record_import_aliases(cls, node: ast.Import, env: dict[str, set[str]]) -> None:
		for a in node.names:
			alias, root = (a.asname or a.name.split('.', 1)[0], a.name.split('.', 1)[0])
			if 'os' == root:
				env['os'].add(alias)
			elif 'asyncio' == root:
				env['asyncio'].add(alias)
				if a.name.startswith('asyncio.subprocess'):
					env['asyncio_sub'].add(a.asname or 'asyncio')
			elif 'concurrent' == root:
				env['concurrent'].add(alias)
				if 'concurrent.futures' == a.name and a.asname:
					env['futures'].add(a.asname)
			elif cls.__is_banned_mod(a.name):
				env['banned_mods'].add(alias)
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.__python_code_style_specs()`
	# @used-by tests/1–20/2.py::T2::t2
	# @used-by tests/1–20/2.py::T2::t6
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		tail = TestLayoutSpecification.test_tail(ctx.target.path, repo_root=getattr(ctx.target, 'repo_root', None))
		out: list[Violation] = []
		if None is not tail and tail.endswith('.py') and (not TestLayoutSpecification.is_infra_test_tail(tail)):
			tree = ctx.py_ast()
			if None is not tree:
				rel = Path(ctx.target.path).as_posix()
				env = self.__collect_aliases(tree)
				for node in ast.walk(tree):
					if isinstance(node, ast.Import):
						out.extend(self.__check_import(node, rel))
					elif isinstance(node, ast.ImportFrom):
						out.extend(self.__check_import_from(node, rel))
					elif isinstance(node, ast.Call):
						hit = self.__check_call(node, rel, env)
						if None is not hit:
							out.append(hit)
		return tuple(out)