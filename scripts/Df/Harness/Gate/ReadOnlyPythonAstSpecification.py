# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from typing import Any
from urllib.parse import parse_qsl, urlsplit
import ast
import re
# 2026-12-30
# "Harden read-only journal and turn-state shell and Python AST inspection":
# https://github.com/dmitry-ai/harness/issues/1407
class ReadOnlyPythonAstSpecification:
	__BANNED_ATTRS = frozenset({'FileHandler', 'FileIO', 'InteractiveInterpreter', 'NamedTemporaryFile', 'Popen', 'SpooledTemporaryFile', 'TarFile', 'TemporaryDirectory', 'TemporaryFile', 'ZipFile', 'attrgetter', 'backup', 'chmod', 'chown', 'copy2', 'copy_into', 'copyfile', 'copyfileobj', 'copytree', 'create_function', 'create_subprocess_exec', 'create_subprocess_shell', 'exec', 'execl', 'execle', 'execlp', 'execlpe', 'executescript', 'execv', 'execve', 'execvp', 'execvpe', 'hardlink_to', 'import_module', 'lchmod', 'link', 'load_extension', 'make_archive', 'makedirs', 'methodcaller', 'mkdir', 'mkdtemp', 'mkstemp', 'modules', 'move', 'move_into', 'popen', 'remove', 'removedirs', 'rename', 'renames', 'rmdir', 'rmtree', 'run_module', 'run_path', 'spawnl', 'spawnle', 'spawnlp', 'spawnlpe', 'spawnv', 'spawnve', 'spawnvp', 'spawnvpe', 'symlink', 'symlink_to', 'system', 'touch', 'truncate', 'unlink', 'unpack_archive', 'write_bytes', 'write_text'})
	__BANNED_MOD_ATTRS = frozenset({'annotationlib', 'bltns', 'builtins', 'codecs', 'contextlib', 'copyreg', 'ctypes', 'genericpath', 'importlib', 'io', 'nt', 'ntpath', 'operator', 'os', 'posix', 'shutil', 'sqlite3', 'subprocess', 'sys', 'tempfile', 'types', 'warnings', 'zipfile'})
	__BANNED_NAMES = frozenset({'__import__', 'breakpoint', 'compile', 'delattr', 'eval', 'exec', 'getattr', 'globals', 'import_module', 'input', 'locals', 'object', 'setattr', 'super', 'type', 'vars'})
	__CALL_ONLY_ATTRS = frozenset({'connect', 'copy', 'execute', 'executemany', 'open', 'replace'})
	__PATH_CHAIN_ATTRS = frozenset({'absolute', 'expanduser', 'joinpath', 'parent', 'resolve', 'with_name', 'with_stem', 'with_suffix'})
	__PATH_CTORS = frozenset({'Path', 'PosixPath', 'PurePath', 'PurePosixPath', 'PureWindowsPath', 'WindowsPath'})
	__PURE_RO_MODULES = frozenset({'ast', 'base64', 'bisect', 'calendar', 'collections', 'csv', 'dataclasses', 'datetime', 'decimal', 'difflib', 'fnmatch', 'fractions', 'functools', 'glob', 'hashlib', 'heapq', 'html', 'itertools', 'json', 'math', 'posixpath', 'pprint', 're', 'statistics', 'string', 'textwrap', 'time', 'tomllib', 'typing', 'unicodedata', 'urllib.parse', 'uuid'})
	__RO_MODES = frozenset({'r', 'rb', 'rt'})
	__RO_SQL_START_RE = re.compile(r'^\s*(?:explain|pragma|select|with)\b', re.IGNORECASE)
	__SCOPED_MODULES: dict[str, frozenset[str]] = {
		'codecs': frozenset({'BOM_UTF8', 'decode', 'encode', 'lookup', 'open'}),
		'enum': frozenset({'Enum', 'Flag', 'IntEnum', 'IntFlag', 'StrEnum', 'auto'}),
		'io': frozenset({'BytesIO', 'StringIO', 'TextIOWrapper', 'open'}),
		'os': frozenset({'altsep', 'curdir', 'environ', 'extsep', 'fspath', 'getcwd', 'getenv', 'linesep', 'listdir', 'lstat', 'name', 'pardir', 'path', 'pathsep', 'readlink', 'scandir', 'sep', 'stat', 'walk'}),
		'os.path': frozenset({'abspath', 'altsep', 'basename', 'commonpath', 'commonprefix', 'dirname', 'exists', 'expanduser', 'expandvars', 'extsep', 'getatime', 'getctime', 'getmtime', 'getsize', 'isabs', 'isdir', 'isfile', 'islink', 'ismount', 'join', 'lexists', 'normcase', 'normpath', 'pathsep', 'realpath', 'relpath', 'samefile', 'sep', 'split', 'splitdrive', 'splitext'}),
		'pathlib': frozenset({'Path', 'PosixPath', 'PurePath', 'PurePosixPath', 'PureWindowsPath', 'WindowsPath'}),
		'sqlite3': frozenset({'DatabaseError', 'Error', 'OperationalError', 'Row', 'connect'}),
		'sys': frozenset({'argv', 'byteorder', 'executable', 'exit', 'getdefaultencoding', 'getfilesystemencoding', 'maxsize', 'path', 'platform', 'prefix', 'stderr', 'stdin', 'stdout', 'version', 'version_info'}),
	}
	__SQL_WRITE_RE = re.compile(r'\b(?:alter|attach|create|delete|detach|drop|insert|reindex|replace|savepoint|update|vacuum)\b|pragma\s+\w+\s*=', re.IGNORECASE)
	# 2026-12-30
	# "Harden read-only journal and turn-state shell and Python AST inspection":
	# https://github.com/dmitry-ai/harness/issues/1407
	# @used-by :meth:`ReadOnlyPythonAstSpecification.__collect_imports()`
	@classmethod
	def __add_from_import(cls, node: ast.ImportFrom, state: dict[str, Any]) -> bool:
		mod = node.module or ''
		r = 0 == (node.level or 0) and (mod in cls.__PURE_RO_MODULES or mod in cls.__SCOPED_MODULES)
		if r:
			scoped = cls.__SCOPED_MODULES.get(mod)
			if 'sqlite3' == mod:
				state['has_sqlite'] = True
			for al in node.names:
				nm, local = (al.name, al.asname or al.name)
				if '*' == nm or nm.startswith('_') or nm in cls.__BANNED_NAMES or nm in cls.__BANNED_ATTRS or nm in cls.__BANNED_MOD_ATTRS or (None is not scoped and nm not in scoped):
					r = False
					break
				cls.__record_from_alias(mod, nm, local, state)
		return r
	# 2026-12-30
	# "Harden read-only journal and turn-state shell and Python AST inspection":
	# https://github.com/dmitry-ai/harness/issues/1407
	# @used-by :meth:`ReadOnlyPythonAstSpecification.__collect_imports()`
	@classmethod
	def __add_import(cls, node: ast.Import, state: dict[str, Any]) -> bool:
		mods: dict[str, str] = state['mods']
		r = True
		for al in node.names:
			nm = al.name
			if nm not in cls.__PURE_RO_MODULES and nm not in cls.__SCOPED_MODULES:
				r = False
				break
			if 'sqlite3' == nm:
				state['has_sqlite'] = True
			local = al.asname or nm.split('.', 1)[0]
			mods[local] = nm if al.asname else nm.split('.', 1)[0]
		return r
	# 2026-12-30
	# "Harden read-only journal and turn-state shell and Python AST inspection":
	# https://github.com/dmitry-ai/harness/issues/1407
	# @used-by :meth:`ReadOnlyPythonAstSpecification.__call_ok()`
	@classmethod
	def __attr_call_ok(cls, node: ast.Call, fn: ast.Attribute, state: dict[str, Any]) -> bool:
		at, mods, pvars = (fn.attr, state['mods'], state['pvars'])
		is_mod_recv = isinstance(fn.value, ast.Name) and fn.value.id in mods
		if 'open' == at:
			r = cls.__open_ok(node, 1 if is_mod_recv else 0)
		elif 'connect' == at and is_mod_recv and 'sqlite3' == mods.get(fn.value.id):
			r = cls.__sqlite_connect_ok(node)
		elif at in ('execute', 'executemany') and state['has_sqlite']:
			r = cls.__sqlite_exec_ok(node)
		elif 'replace' == at:
			r = (not is_mod_recv) and (not cls.__is_path_expr(fn.value, pvars)) and 2 <= len(node.args) and (not node.keywords) and (not any((isinstance(a, ast.Starred) or cls.__is_path_expr(a, pvars) for a in node.args)))
		elif 'copy' == at:
			r = (not is_mod_recv) and (not cls.__is_path_expr(fn.value, pvars)) and (not node.args) and (not node.keywords)
		else:
			r = True
		return r
	# 2026-12-30
	# "Harden read-only journal and turn-state shell and Python AST inspection":
	# https://github.com/dmitry-ai/harness/issues/1407
	# @used-by :meth:`ReadOnlyPythonAstSpecification.__check_nodes()`
	@classmethod
	def __attr_ok(cls, node: ast.Attribute, state: dict[str, Any], ok_ids: tuple[set[int], set[int]]) -> bool:
		at, mods, (call_fns, pctor_ok) = (node.attr, state['mods'], ok_ids)
		if at.startswith('_') or at in cls.__BANNED_ATTRS or at in cls.__BANNED_NAMES or at in cls.__BANNED_MOD_ATTRS:
			r = False
		elif (at in cls.__CALL_ONLY_ATTRS and id(node) not in call_fns) or (at in cls.__PATH_CTORS and id(node) not in pctor_ok):
			r = False
		elif isinstance(node.value, ast.Name) and node.value.id in mods:
			scoped = cls.__SCOPED_MODULES.get(mods[node.value.id])
			r = True if None is scoped else at in scoped
		elif isinstance(node.value, ast.Attribute) and 'path' == node.value.attr and isinstance(node.value.value, ast.Name) and 'os' == mods.get(node.value.value.id):
			r = at in cls.__SCOPED_MODULES['os.path']
		else:
			r = True
		return r
	# 2026-12-30
	# "Harden read-only journal and turn-state shell and Python AST inspection":
	# https://github.com/dmitry-ai/harness/issues/1407
	# @used-by :meth:`ReadOnlyPythonAstSpecification.__check_nodes()`
	@classmethod
	def __call_ok(cls, node: ast.Call, state: dict[str, Any]) -> bool:
		fn = node.func
		if isinstance(fn, ast.Name):
			r = cls.__open_ok(node, 1) if fn.id in state['opens'] else (cls.__sqlite_connect_ok(node) if fn.id in state['conns'] else (not fn.id.startswith('_') and fn.id not in cls.__BANNED_NAMES))
		elif isinstance(fn, ast.Attribute):
			r = cls.__attr_call_ok(node, fn, state)
		else:
			r = False
		return r
	# 2026-12-30
	# "Harden read-only journal and turn-state shell and Python AST inspection":
	# https://github.com/dmitry-ai/harness/issues/1407
	# @used-by :meth:`ReadOnlyPythonAstSpecification.is_readonly()`
	@classmethod
	def __check_nodes(cls, tree: ast.AST, state: dict[str, Any]) -> bool:
		nodes = list(ast.walk(tree))
		attr_vals = {id(n.value) for n in nodes if isinstance(n, ast.Attribute)}
		call_fns = {id(n.func) for n in nodes if isinstance(n, ast.Call)}
		pctor_ok = call_fns | {id(n.value) for n in nodes if isinstance(n, ast.Attribute) and n.attr in ('cwd', 'from_uri', 'home') and id(n) in call_fns}
		r = True
		for n in nodes:
			if isinstance(n, ast.Call) and (not cls.__call_ok(n, state)):
				r = False
				break
			if isinstance(n, ast.Attribute) and (not cls.__attr_ok(n, state, (call_fns, pctor_ok))):
				r = False
				break
			if isinstance(n, ast.Name) and (not cls.__name_ok(n, state, (attr_vals, call_fns, pctor_ok))):
				r = False
				break
		return r
	# 2026-12-30
	# "Harden read-only journal and turn-state shell and Python AST inspection":
	# https://github.com/dmitry-ai/harness/issues/1407
	# @used-by :meth:`ReadOnlyPythonAstSpecification.is_readonly()`
	@classmethod
	def __collect_imports(cls, tree: ast.AST) -> tuple[bool, dict[str, Any]]:
		state: dict[str, Any] = {'conns': set(), 'has_sqlite': False, 'mods': {}, 'opens': {'open'}, 'pctors': set(cls.__PATH_CTORS), 'pvars': set()}
		ok = True
		for node in ast.walk(tree):
			if isinstance(node, ast.Import) and (not cls.__add_import(node, state)):
				ok = False
				break
			if isinstance(node, ast.ImportFrom) and (not cls.__add_from_import(node, state)):
				ok = False
				break
			if isinstance(node, (ast.Assign, ast.AnnAssign)):
				cls.__track_path_assign(node, state['pvars'])
		return (ok, state)
	# 2026-12-30
	# "Harden read-only journal and turn-state shell and Python AST inspection":
	# https://github.com/dmitry-ai/harness/issues/1407
	# @used-by :meth:`ReadOnlyPythonAstSpecification.__attr_call_ok()`
	# @used-by :meth:`ReadOnlyPythonAstSpecification.__track_path_assign()`
	@classmethod
	def __is_path_expr(cls, expr: ast.AST | None, pvars: set[str]) -> bool:
		if isinstance(expr, ast.Name):
			r = expr.id in pvars or expr.id in cls.__PATH_CTORS
		elif isinstance(expr, ast.BinOp) and isinstance(expr.op, ast.Div):
			r = cls.__is_path_expr(expr.left, pvars)
		elif isinstance(expr, ast.Attribute):
			r = expr.attr in cls.__PATH_CTORS or (expr.attr in cls.__PATH_CHAIN_ATTRS and cls.__is_path_expr(expr.value, pvars))
		elif isinstance(expr, ast.Call):
			fn = expr.func
			nm = fn.id if isinstance(fn, ast.Name) else (fn.attr if isinstance(fn, ast.Attribute) else '')
			r = nm in cls.__PATH_CTORS or (isinstance(fn, ast.Attribute) and nm in cls.__PATH_CHAIN_ATTRS and cls.__is_path_expr(fn.value, pvars))
		else:
			r = False
		return r
	# 2026-12-30
	# "Harden read-only journal and turn-state shell and Python AST inspection":
	# https://github.com/dmitry-ai/harness/issues/1407
	# @used-by :meth:`ReadOnlyPythonAstSpecification.__check_nodes()`
	@classmethod
	def __name_ok(cls, node: ast.Name, state: dict[str, Any], ok_ids: tuple[set[int], set[int], set[int]]) -> bool:
		nm, (attr_vals, call_fns, pctor_ok) = (node.id, ok_ids)
		if (nm.startswith('_') and '_' != nm) or nm in cls.__BANNED_NAMES:
			r = False
		elif nm in state['mods']:
			r = id(node) in attr_vals
		elif nm in state['opens'] or nm in state['conns']:
			r = id(node) in call_fns
		elif nm in state['pctors']:
			r = id(node) in pctor_ok
		else:
			r = True
		return r
	# 2026-12-30
	# "Harden read-only journal and turn-state shell and Python AST inspection":
	# https://github.com/dmitry-ai/harness/issues/1407
	# @used-by :meth:`ReadOnlyPythonAstSpecification.__attr_call_ok()`
	# @used-by :meth:`ReadOnlyPythonAstSpecification.__call_ok()`
	@classmethod
	def __open_ok(cls, node: ast.Call, mode_idx: int) -> bool:
		if any((isinstance(a, ast.Starred) for a in node.args)) or any((None is k.arg for k in node.keywords)):
			r = False
		else:
			kw_mode = next((k.value for k in node.keywords if 'mode' == k.arg), None)
			m_node = kw_mode if None is not kw_mode else (node.args[mode_idx] if mode_idx < len(node.args) else None)
			r = None is m_node or (isinstance(m_node, ast.Constant) and isinstance(m_node.value, str) and m_node.value in cls.__RO_MODES)
		return r
	# 2026-12-30
	# "Harden read-only journal and turn-state shell and Python AST inspection":
	# https://github.com/dmitry-ai/harness/issues/1407
	# @used-by :meth:`ReadOnlyPythonAstSpecification.__add_from_import()`
	@classmethod
	def __record_from_alias(cls, mod: str, nm: str, local: str, state: dict[str, Any]) -> None:
		if 'open' == nm and mod in ('codecs', 'io'):
			state['opens'].add(local)
		elif 'connect' == nm and 'sqlite3' == mod:
			state['conns'].add(local)
		elif 'path' == nm and 'os' == mod:
			state['mods'][local] = 'os.path'
		elif 'pathlib' == mod and nm in cls.__PATH_CTORS:
			state['pctors'].add(local)
			state['pvars'].add(local)
	# 2026-12-30
	# "Harden read-only journal and turn-state shell and Python AST inspection":
	# https://github.com/dmitry-ai/harness/issues/1407
	# @used-by :meth:`ReadOnlyPythonAstSpecification.__attr_call_ok()`
	# @used-by :meth:`ReadOnlyPythonAstSpecification.__call_ok()`
	@staticmethod
	def __sqlite_connect_ok(node: ast.Call) -> bool:
		if any((isinstance(a, ast.Starred) for a in node.args)) or any((None is k.arg for k in node.keywords)):
			r = False
		else:
			kws = {k.arg: k.value for k in node.keywords if None is not k.arg}
			db_n, uri_n = (node.args[0] if node.args else kws.get('database'), kws.get('uri'))
			db_s = str(db_n.value) if isinstance(db_n, ast.Constant) and isinstance(db_n.value, str) else ''
			if ':memory:' == db_s:
				r = True
			elif bool(db_s) and isinstance(uri_n, ast.Constant) and True is uri_n.value:
				sp = urlsplit(db_s)
				modes = [v for k, v in parse_qsl(sp.query, keep_blank_values=True) if 'mode' == k]
				r = 'file' == sp.scheme and (not sp.fragment) and ['ro'] == modes
			else:
				r = False
		return r
	# 2026-12-30
	# "Harden read-only journal and turn-state shell and Python AST inspection":
	# https://github.com/dmitry-ai/harness/issues/1407
	# @used-by :meth:`ReadOnlyPythonAstSpecification.__attr_call_ok()`
	@classmethod
	def __sqlite_exec_ok(cls, node: ast.Call) -> bool:
		if any((isinstance(a, ast.Starred) for a in node.args)) or any((None is k.arg for k in node.keywords)):
			r = False
		else:
			sql_n = node.args[0] if node.args else next((k.value for k in node.keywords if 'sql' == k.arg), None)
			sql_s = str(sql_n.value).strip().rstrip(';').strip() if isinstance(sql_n, ast.Constant) and isinstance(sql_n.value, str) else ''
			r = bool(sql_s) and ';' not in sql_s and bool(cls.__RO_SQL_START_RE.match(sql_s)) and (not cls.__SQL_WRITE_RE.search(sql_s))
		return r
	# 2026-12-30
	# "Harden read-only journal and turn-state shell and Python AST inspection":
	# https://github.com/dmitry-ai/harness/issues/1407
	# @used-by :meth:`ReadOnlyPythonAstSpecification.__collect_imports()`
	@classmethod
	def __track_path_assign(cls, node: ast.Assign | ast.AnnAssign, pvars: set[str]) -> None:
		val = node.value
		tgts = node.targets if isinstance(node, ast.Assign) else [node.target]
		if None is not val and cls.__is_path_expr(val, pvars):
			for t in tgts:
				if isinstance(t, ast.Name):
					pvars.add(t.id)
	# 2026-12-30
	# "Harden read-only journal and turn-state shell and Python AST inspection":
	# https://github.com/dmitry-ai/harness/issues/1407
	# @used-by :meth:`Df.Harness.Gate.ProtectedPathMutationSpecification.ProtectedPathMutationSpecification.is_readonly_python_code()`
	@classmethod
	def is_readonly(cls, code: str) -> bool:
		try:
			tree = ast.parse(code)
		except SyntaxError:
			r = False
		else:
			ok, state = cls.__collect_imports(tree)
			r = ok and cls.__check_nodes(tree, state)
		return r