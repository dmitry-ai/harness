# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
import ast
import re
from typing import Any
from Df.Harness.Command.CommandParser import CommandParser
# 2026-12-30
# "Extract ProtectedPathMutationSpecification to admit read-only shell and Python inspection on
# protected paths":
# https://github.com/dmitry-ai/harness/issues/1364
class ProtectedPathMutationSpecification:
	__AWK_BANNED_FLAGS = frozenset({'-E', '-d', '-f', '-i', '-l', '-o', '-p'})
	__AWK_BANNED_PREFIXES = ('-E', '-d', '-f', '-i', '-l', '-o', '-p', '--dump-variables', '--exec', '--file', '--include', '--load', '--pretty-print', '--profile')
	__AWK_EXES = frozenset({'awk', 'gawk', 'mawk', 'nawk'})
	__AWK_MUTATE_RE = re.compile(r'\bsystem\s*\(|\bgetline\b|\bclose\s*\(|[|>]', re.IGNORECASE)
	__CMD_SUBST_RE = re.compile(r'\$\(|`|@\(|@\{|[{}]')
	__FIND_MUTATE_FLAGS = frozenset({'-delete', '-exec', '-execdir', '-fls', '-fprint', '-fprint0', '-fprintf', '-ok', '-okdir'})
	__GIT_BRANCH_RO_FLAGS = frozenset({'--all', '--contains', '--list', '--merged', '--no-contains', '--no-merged', '--points-at', '--remotes', '--show-current', '--sort', '--verbose', '-a', '-l', '-r', '-v', '-vv'})
	__GIT_PATH_FLAGS = frozenset({'-C', '--git-dir', '--work-tree'})
	__GIT_RO_SUBS = frozenset({'blame', 'branch', 'cat-file', 'check-ignore', 'describe', 'diff', 'grep', 'log', 'ls-files', 'ls-tree', 'merge-base', 'rev-list', 'rev-parse', 'shortlog', 'show', 'show-ref', 'status', 'symbolic-ref', 'tag'})
	__GIT_SAFE_CFG_KEYS = frozenset({'color.ui', 'core.quotepath', 'i18n.commitencoding', 'i18n.logoutputencoding'})
	__GIT_SAFE_FLAGS = frozenset({'--bare', '--glob-pathspecs', '--icase-pathspecs', '--literal-pathspecs', '--no-optional-locks', '--no-pager', '--noglob-pathspecs'})
	__GIT_TAG_RO_FLAGS = frozenset({'--contains', '--list', '--merged', '--no-contains', '--no-merged', '--points-at', '--sort', '-l', '-n'})
	__GIT_WRITE_SUBS = frozenset({'add', 'commit', 'push', 'stage'})
	__MAX_DEPTH = 4
	__PS_CMP_OPS = frozenset({'-and', '-cgt', '-clike', '-clt', '-cmatch', '-contains', '-eq', '-ge', '-gt', '-in', '-le', '-like', '-lt', '-match', '-ne', '-not', '-notcontains', '-notin', '-notlike', '-notmatch', '-or'})
	__PS_PROP_RE = re.compile(r'^\$(?:_|psitem)(?:\.[a-z_][a-z0-9_]*)*$', re.IGNORECASE)
	__PS_VAL_RE = re.compile(r'^(?:-?\d+(?:\.\d+)?|\$true|\$false|\$null|[\w.*?/\\:+-]+)$', re.IGNORECASE)
	__PY_ALLOWED_MODULES = frozenset({'ast', 'base64', 'bisect', 'calendar', 'collections', 'csv', 'dataclasses', 'datetime', 'decimal', 'difflib', 'enum', 'fnmatch', 'fractions', 'functools', 'glob', 'hashlib', 'heapq', 'html', 'itertools', 'json', 'math', 'pathlib', 'posixpath', 'pprint', 're', 'statistics', 'string', 'textwrap', 'time', 'tomllib', 'typing', 'unicodedata', 'urllib.parse', 'uuid'})
	__PY_BANNED_NAMES = frozenset({'__import__', 'breakpoint', 'compile', 'delattr', 'eval', 'exec', 'getattr', 'globals', 'input', 'locals', 'setattr', 'vars'})
	__PY_NON_EXEC_FLAGS = frozenset({'--help', '--help-all', '--help-env', '--help-xoptions', '--version', '-?', '-V', '-h'})
	__PY_RO_MODES = frozenset({'r', 'rb', 'rt'})
	__PY_SAFE_ATTRS = frozenset({'Counter', 'DictReader', 'OrderedDict', 'Path', 'PurePath', 'PurePosixPath', 'SequenceMatcher', 'add', 'append', 'as_posix', 'b64decode', 'b64encode', 'basename', 'casefold', 'ceil', 'chain', 'close', 'combinations', 'compile', 'count', 'date', 'datetime', 'decode', 'dedent', 'defaultdict', 'deque', 'difference', 'digest', 'dirname', 'dumps', 'encode', 'end', 'endswith', 'exists', 'extend', 'filter', 'find', 'findall', 'finditer', 'floor', 'fnmatch', 'format', 'fromtimestamp', 'fullmatch', 'get', 'glob', 'group', 'groupby', 'groupdict', 'groups', 'hexdigest', 'index', 'intersection', 'is_absolute', 'is_dir', 'is_file', 'is_symlink', 'isalnum', 'isalpha', 'isdigit', 'islice', 'islower', 'isoformat', 'isspace', 'isupper', 'items', 'iterdir', 'join', 'joinpath', 'keys', 'load', 'loads', 'log', 'lower', 'lstat', 'lstrip', 'match', 'md5', 'mean', 'median', 'most_common', 'name', 'ndiff', 'normpath', 'now', 'parent', 'parents', 'parse', 'parse_qs', 'partial', 'partition', 'parts', 'pformat', 'pprint', 'product', 'read', 'read_bytes', 'read_text', 'reader', 'readline', 'readlines', 'reduce', 'relative_to', 'removeprefix', 'removesuffix', 'resolve', 'reverse', 'rfind', 'rglob', 'rpartition', 'rsplit', 'rstrip', 'samefile', 'search', 'sha1', 'sha256', 'shorten', 'sort', 'span', 'split', 'splitext', 'splitlines', 'sqrt', 'st_mtime', 'st_mtime_ns', 'st_size', 'start', 'startswith', 'stat', 'stdev', 'stem', 'strftime', 'strip', 'strptime', 'sub', 'suffix', 'suffixes', 'timedelta', 'timezone', 'title', 'unified_diff', 'union', 'unquote', 'update', 'upper', 'urlparse', 'urlsplit', 'utc', 'values', 'walk', 'with_name', 'with_suffix', 'zfill'})
	__PY_SAFE_BUILTINS = frozenset({'abs', 'all', 'any', 'ascii', 'bin', 'bool', 'bytearray', 'bytes', 'callable', 'chr', 'complex', 'dict', 'divmod', 'enumerate', 'filter', 'float', 'format', 'frozenset', 'hash', 'hex', 'id', 'int', 'isinstance', 'issubclass', 'iter', 'len', 'list', 'map', 'max', 'min', 'next', 'oct', 'ord', 'pow', 'print', 'range', 'repr', 'reversed', 'round', 'set', 'slice', 'sorted', 'str', 'sum', 'tuple', 'zip'})
	__RO_EXES = frozenset({'?', 'basename', 'cat', 'cd', 'chdir', 'column', 'comm', 'compare-object', 'cut', 'diff', 'dir', 'dirname', 'echo', 'egrep', 'fgrep', 'file', 'format-list', 'format-table', 'gc', 'gci', 'get-childitem', 'get-content', 'get-filehash', 'get-item', 'get-itemproperty', 'get-location', 'grep', 'group-object', 'head', 'join-path', 'jq', 'ls', 'md5sum', 'measure-object', 'nl', 'push-location', 'pushd', 'pwd', 'readlink', 'realpath', 'resolve-path', 'select', 'select-object', 'select-string', 'set-location', 'sha256sum', 'sl', 'sls', 'sort-object', 'split-path', 'stat', 'strings', 'tail', 'test', 'test-path', 'tr', 'type', 'wc', 'where', 'where-object', 'write-host', 'write-output', 'zcat', 'zgrep'})
	__SAFE_ENV_KEYS = frozenset({'LANG', 'LC_ALL', 'NO_COLOR', 'PYTHONIOENCODING', 'PYTHONUTF8', 'TERM'})
	__UNIQ_VAL_FLAGS = frozenset({'-f', '-s', '-w', '--check-chars', '--skip-chars', '--skip-fields'})
	# 2026-12-30
	# "Extract ProtectedPathMutationSpecification to admit read-only shell and Python inspection on
	# protected paths":
	# https://github.com/dmitry-ai/harness/issues/1364
	# @used-by :meth:`ProtectedPathMutationSpecification.is_readonly_invocation()`
	@staticmethod
	def __dispatch_exe(inv: Any, allow_git_write: bool) -> bool:
		exe = str(getattr(inv, 'executable', '') or '').lower()
		args = tuple((str(a) for a in (getattr(inv, 'args', ()) or ())))
		if bool(getattr(inv, 'is_python', False)):
			r = ProtectedPathMutationSpecification.__is_python_inv_readonly(inv)
		elif 'git' == exe:
			r = ProtectedPathMutationSpecification.__is_git_readonly(args, allow_git_write)
		elif exe in ProtectedPathMutationSpecification.__RO_EXES or ProtectedPathMutationSpecification.__is_ps_var_expr(inv):
			r = True
		else:
			r = ProtectedPathMutationSpecification.__dispatch_guarded_exe(exe, args)
		return r
	# 2026-12-30
	# "Extract ProtectedPathMutationSpecification to admit read-only shell and Python inspection on
	# protected paths":
	# https://github.com/dmitry-ai/harness/issues/1364
	# @used-by :meth:`ProtectedPathMutationSpecification.__dispatch_exe()`
	@staticmethod
	def __dispatch_guarded_exe(exe: str, args: tuple[str, ...]) -> bool:
		if exe in ProtectedPathMutationSpecification.__AWK_EXES:
			r = not any((a in ProtectedPathMutationSpecification.__AWK_BANNED_FLAGS or a.startswith(ProtectedPathMutationSpecification.__AWK_BANNED_PREFIXES) or ProtectedPathMutationSpecification.__AWK_MUTATE_RE.search(a) for a in args))
		elif 'find' == exe:
			r = not any((a.lower() in ProtectedPathMutationSpecification.__FIND_MUTATE_FLAGS for a in args))
		elif 'rg' == exe or 'ripgrep' == exe:
			r = not any(('--pre' == a or a.startswith('--pre=') for a in args))
		elif 'sort' == exe:
			r = not any((a in ('--compress-program', '--output') or a.startswith(('--compress-program=', '--output=')) or ('-' == a[:1] and (not a.startswith('--')) and 'o' in a[1:]) for a in args))
		elif 'uniq' == exe:
			r = ProtectedPathMutationSpecification.__is_uniq_readonly(args)
		else:
			r = False
		return r
	# 2026-12-30
	# "Extract ProtectedPathMutationSpecification to admit read-only shell and Python inspection on
	# protected paths":
	# https://github.com/dmitry-ai/harness/issues/1364
	# @used-by :meth:`ProtectedPathMutationSpecification.has_unsafe_shell_meta()`
	@staticmethod
	def __has_unsafe_env_or_wrapper(inv: Any) -> bool:
		keys = ProtectedPathMutationSpecification.__SAFE_ENV_KEYS
		bad_env = any((str(k).upper() not in keys for k, _ in (getattr(inv, 'env_overrides', ()) or ())))
		return bad_env or any((not ProtectedPathMutationSpecification.__is_safe_env_wrapper(w, keys) for w in (getattr(inv, 'wrappers', ()) or ())))
	# 2026-12-30
	# "Extract ProtectedPathMutationSpecification to admit read-only shell and Python inspection on
	# protected paths":
	# https://github.com/dmitry-ai/harness/issues/1364
	# @used-by :meth:`ProtectedPathMutationSpecification.has_unsafe_shell_meta()`
	@staticmethod
	def __has_unsafe_redirect(inv: Any) -> bool:
		r = False
		for op, tgt in getattr(inv, 'redirects', ()) or ():
			op_s, tgt_s = (str(op), str(tgt))
			ok = (op_s in ('2>&1', '1>&2') and '' == tgt_s) or (op_s.endswith('>&') and tgt_s in ('1', '2')) or tgt_s.lower() in ('&1', '&2', '/dev/null', '$null')
			if '>' in op_s and (not ok):
				r = True
				break
		return r
	# 2026-12-30
	# "Extract ProtectedPathMutationSpecification to admit read-only shell and Python inspection on
	# protected paths":
	# https://github.com/dmitry-ai/harness/issues/1364
	# @used-by :meth:`ProtectedPathMutationSpecification.has_unsafe_shell_meta()`
	@staticmethod
	def __has_unsafe_tok(inv: Any, allow_git_write: bool, depth: int) -> bool:
		r, pat = (False, ProtectedPathMutationSpecification.__CMD_SUBST_RE)
		for tok in getattr(inv, 'tokens', ()) or ():
			if 'subshell' == tok.kind:
				r = True
				break
			if 'scriptblock' == tok.kind:
				if not ProtectedPathMutationSpecification.__is_readonly_scriptblock(str(tok.value), allow_git_write, depth):
					r = True
					break
			elif 'single' != tok.quote and (pat.search(str(getattr(tok, 'raw', '') or '')) or pat.search(str(tok.value))):
				r = True
				break
		return r
	# 2026-12-30
	# "Extract ProtectedPathMutationSpecification to admit read-only shell and Python inspection on
	# protected paths":
	# https://github.com/dmitry-ai/harness/issues/1364
	# @used-by :meth:`ProtectedPathMutationSpecification.__is_git_readonly()`
	@staticmethod
	def __is_git_flag_ok(args: tuple[str, ...], idx: int) -> tuple[bool, int]:
		a, keys = (args[idx], ProtectedPathMutationSpecification.__GIT_SAFE_CFG_KEYS)
		if a in ProtectedPathMutationSpecification.__GIT_SAFE_FLAGS:
			r = (True, idx + 1)
		elif a in ProtectedPathMutationSpecification.__GIT_PATH_FLAGS:
			r = (idx + 1 < len(args), idx + 2)
		elif a.startswith(('-C', '--git-dir=', '--work-tree=')):
			r = (True, idx + 1)
		elif '-c' == a:
			r = (idx + 1 < len(args) and args[idx + 1].split('=', 1)[0].strip().lower() in keys, idx + 2)
		elif a.startswith('-c'):
			r = (a[2:].split('=', 1)[0].strip().lower() in keys, idx + 1)
		else:
			r = (False, idx + 1)
		return r
	# 2026-12-30
	# "Extract ProtectedPathMutationSpecification to admit read-only shell and Python inspection on
	# protected paths":
	# https://github.com/dmitry-ai/harness/issues/1364
	# @used-by :meth:`ProtectedPathMutationSpecification.__is_git_sub_readonly()`
	@staticmethod
	def __is_git_list_only(sub: str, rest: tuple[str, ...]) -> bool:
		allowed = ProtectedPathMutationSpecification.__GIT_BRANCH_RO_FLAGS if 'branch' == sub else ProtectedPathMutationSpecification.__GIT_TAG_RO_FLAGS
		has_list, pos, bad = (False, 0, False)
		for a in rest:
			if a.startswith('-'):
				key = a.lower().split('=', 1)[0]
				if key not in allowed:
					bad = True
					break
				has_list = has_list or key in ('-l', '--list')
			else:
				pos += 1
		return (not bad) and (0 == pos or has_list)
	# 2026-12-30
	# "Extract ProtectedPathMutationSpecification to admit read-only shell and Python inspection on
	# protected paths":
	# https://github.com/dmitry-ai/harness/issues/1364
	# @used-by :meth:`ProtectedPathMutationSpecification.__dispatch_exe()`
	@staticmethod
	def __is_git_readonly(args: tuple[str, ...], allow_git_write: bool) -> bool:
		idx, ok = (0, True)
		while idx < len(args) and args[idx].startswith('-'):
			ok, idx = ProtectedPathMutationSpecification.__is_git_flag_ok(args, idx)
			if not ok:
				break
		r = False
		if ok and idx < len(args):
			sub, rest = (args[idx].lower(), args[idx + 1:])
			if allow_git_write and sub in ProtectedPathMutationSpecification.__GIT_WRITE_SUBS:
				r = True
			elif sub in ProtectedPathMutationSpecification.__GIT_RO_SUBS:
				r = ProtectedPathMutationSpecification.__is_git_sub_readonly(sub, rest)
		return r
	# 2026-12-30
	# "Extract ProtectedPathMutationSpecification to admit read-only shell and Python inspection on
	# protected paths":
	# https://github.com/dmitry-ai/harness/issues/1364
	# @used-by :meth:`ProtectedPathMutationSpecification.__is_git_readonly()`
	@staticmethod
	def __is_git_sub_readonly(sub: str, rest: tuple[str, ...]) -> bool:
		if any(('--output' == x or x.startswith('--output=') for x in rest)):
			r = False
		elif sub in ('branch', 'tag'):
			r = ProtectedPathMutationSpecification.__is_git_list_only(sub, rest)
		elif 'grep' == sub:
			r = not any(('--open-files-in-pager' == a or a.startswith('--open-files-in-pager=') or ('-' == a[:1] and (not a.startswith('--')) and 'O' in a[1:]) for a in rest))
		elif 'symbolic-ref' == sub:
			r = ProtectedPathMutationSpecification.__is_git_symref_readonly(rest)
		else:
			r = True
		return r
	# 2026-12-30
	# "Extract ProtectedPathMutationSpecification to admit read-only shell and Python inspection on
	# protected paths":
	# https://github.com/dmitry-ai/harness/issues/1364
	# @used-by :meth:`ProtectedPathMutationSpecification.__is_git_sub_readonly()`
	@staticmethod
	def __is_git_symref_readonly(rest: tuple[str, ...]) -> bool:
		pos = sum((1 for a in rest if not a.startswith('-')))
		bad = any((a.startswith('-') and a.lower() not in ('-q', '--quiet', '--short') for a in rest))
		return (not bad) and 1 >= pos
	# 2026-12-30
	# "Extract ProtectedPathMutationSpecification to admit read-only shell and Python inspection on
	# protected paths":
	# https://github.com/dmitry-ai/harness/issues/1364
	# @used-by :meth:`ProtectedPathMutationSpecification.__dispatch_exe()`
	@staticmethod
	def __is_ps_var_expr(inv: Any) -> bool:
		toks = tuple((getattr(inv, 'tokens', ()) or ()))
		prop_re, val_re, ops = (ProtectedPathMutationSpecification.__PS_PROP_RE, ProtectedPathMutationSpecification.__PS_VAL_RE, ProtectedPathMutationSpecification.__PS_CMP_OPS)
		return bool(toks) and bool(prop_re.match(str(toks[0].value))) and all(('single' == t.quote or bool(prop_re.match(str(t.value))) or str(t.value).lower() in ops or bool(val_re.match(str(t.value))) for t in toks[1:]))
	# 2026-12-30
	# "Extract ProtectedPathMutationSpecification to admit read-only shell and Python inspection on
	# protected paths":
	# https://github.com/dmitry-ai/harness/issues/1364
	# @used-by :meth:`ProtectedPathMutationSpecification.__py_ast_ok()`
	@staticmethod
	def __is_py_call_ok(node: ast.Call, allowed_names: frozenset[str], call_funcs: set[int]) -> bool:
		call_funcs.add(id(node.func))
		if isinstance(node.func, ast.Name):
			nm = node.func.id
			r = ProtectedPathMutationSpecification.__is_py_open_ro(node, 1) if 'open' == nm else ((nm in ProtectedPathMutationSpecification.__PY_SAFE_BUILTINS or nm in allowed_names) and (not nm.startswith('__')))
		elif isinstance(node.func, ast.Attribute):
			attr = node.func.attr
			r = ProtectedPathMutationSpecification.__is_py_open_ro(node, 0) if 'open' == attr else attr in ProtectedPathMutationSpecification.__PY_SAFE_ATTRS
		else:
			r = False
		return r
	# 2026-12-30
	# "Extract ProtectedPathMutationSpecification to admit read-only shell and Python inspection on
	# protected paths":
	# https://github.com/dmitry-ai/harness/issues/1364
	# @used-by :meth:`ProtectedPathMutationSpecification.__is_py_call_ok()`
	@staticmethod
	def __is_py_open_ro(node: ast.Call, mode_idx: int) -> bool:
		if any((isinstance(a, ast.Starred) for a in node.args)) or any((None is k.arg for k in node.keywords)):
			r = False
		else:
			kw_mode = next((k.value for k in node.keywords if 'mode' == k.arg), None)
			mode_node = kw_mode if None is not kw_mode else (node.args[mode_idx] if mode_idx < len(node.args) else None)
			r = None is mode_node or (isinstance(mode_node, ast.Constant) and isinstance(mode_node.value, str) and mode_node.value in ProtectedPathMutationSpecification.__PY_RO_MODES)
		return r
	# 2026-12-30
	# "Extract ProtectedPathMutationSpecification to admit read-only shell and Python inspection on
	# protected paths":
	# https://github.com/dmitry-ai/harness/issues/1364
	# @used-by :meth:`ProtectedPathMutationSpecification.__dispatch_exe()`
	@staticmethod
	def __is_python_inv_readonly(inv: Any) -> bool:
		argv = tuple((str(a) for a in (getattr(inv, 'argv', ()) or ())))
		strict_non_exec = 2 == len(argv) and argv[1] in ProtectedPathMutationSpecification.__PY_NON_EXEC_FLAGS
		return strict_non_exec or ('inline_code' == getattr(inv, 'python_target_kind', '') and bool(getattr(inv, 'python_target', '')) and ProtectedPathMutationSpecification.is_readonly_python_code(str(inv.python_target)))
	# 2026-12-30
	# "Extract ProtectedPathMutationSpecification to admit read-only shell and Python inspection on
	# protected paths":
	# https://github.com/dmitry-ai/harness/issues/1364
	# @used-by :meth:`ProtectedPathMutationSpecification.__has_unsafe_tok()`
	@staticmethod
	def __is_readonly_scriptblock(body: str, allow_git_write: bool, depth: int) -> bool:
		invs = () if ProtectedPathMutationSpecification.__MAX_DEPTH <= depth else CommandParser.parse_all(body)
		return bool(invs) and all((ProtectedPathMutationSpecification.is_readonly_invocation(sub, allow_git_write=allow_git_write, depth=depth + 1) for sub in invs))
	# 2026-12-30
	# "Extract ProtectedPathMutationSpecification to admit read-only shell and Python inspection on
	# protected paths":
	# https://github.com/dmitry-ai/harness/issues/1364
	# @used-by :meth:`ProtectedPathMutationSpecification.__has_unsafe_env_or_wrapper()`
	@staticmethod
	def __is_safe_env_wrapper(w: Any, safe_keys: frozenset[str]) -> bool:
		raw = tuple((str(t) for t in (getattr(w, 'raw_tokens', ()) or ())))
		return 'env' == getattr(w, 'kind', '') and bool(raw) and all(('=' in t and (not t.startswith('-')) and t.split('=', 1)[0].upper() in safe_keys for t in raw))
	# 2026-12-30
	# "Extract ProtectedPathMutationSpecification to admit read-only shell and Python inspection on
	# protected paths":
	# https://github.com/dmitry-ai/harness/issues/1364
	# @used-by :meth:`ProtectedPathMutationSpecification.__dispatch_guarded_exe()`
	@staticmethod
	def __is_uniq_readonly(args: tuple[str, ...]) -> bool:
		pos, skip, end_opts = (0, False, False)
		for a in args:
			if skip:
				skip = False
			elif end_opts or (not a.startswith('-')) or '-' == a:
				pos += 1
			elif '--' == a:
				end_opts = True
			elif a in ProtectedPathMutationSpecification.__UNIQ_VAL_FLAGS:
				skip = True
		return 1 >= pos
	# 2026-12-30
	# "Extract ProtectedPathMutationSpecification to admit read-only shell and Python inspection on
	# protected paths":
	# https://github.com/dmitry-ai/harness/issues/1364
	# @used-by :meth:`ProtectedPathMutationSpecification.__py_collect_allowed()`
	@staticmethod
	def __py_add_from_import(node: ast.ImportFrom, allowed_names: set[str]) -> bool:
		r = 0 == (node.level or 0) and (node.module or '') in ProtectedPathMutationSpecification.__PY_ALLOWED_MODULES
		if r:
			for alias in node.names:
				nm = alias.name
				if nm not in ProtectedPathMutationSpecification.__PY_SAFE_ATTRS:
					r = False
					break
				allowed_names.add(alias.asname or nm)
		return r
	# 2026-12-30
	# "Extract ProtectedPathMutationSpecification to admit read-only shell and Python inspection on
	# protected paths":
	# https://github.com/dmitry-ai/harness/issues/1364
	# @used-by :meth:`ProtectedPathMutationSpecification.__py_collect_allowed()`
	@staticmethod
	def __py_add_import(node: ast.Import, allowed_names: set[str]) -> bool:
		r = True
		for alias in node.names:
			if alias.name not in ProtectedPathMutationSpecification.__PY_ALLOWED_MODULES:
				r = False
				break
			allowed_names.add(alias.asname or alias.name.split('.', 1)[0])
		return r
	# 2026-12-30
	# "Extract ProtectedPathMutationSpecification to admit read-only shell and Python inspection on
	# protected paths":
	# https://github.com/dmitry-ai/harness/issues/1364
	# @used-by :meth:`ProtectedPathMutationSpecification.is_readonly_python_code()`
	@staticmethod
	def __py_ast_ok(tree: ast.AST, allowed_names: frozenset[str]) -> bool:
		nodes, call_funcs = (list(ast.walk(tree)), set())
		return all((ProtectedPathMutationSpecification.__is_py_call_ok(n, allowed_names, call_funcs) for n in nodes if isinstance(n, ast.Call))) and all((ProtectedPathMutationSpecification.__py_ref_ok(n, call_funcs) for n in nodes))
	# 2026-12-30
	# "Extract ProtectedPathMutationSpecification to admit read-only shell and Python inspection on
	# protected paths":
	# https://github.com/dmitry-ai/harness/issues/1364
	# @used-by :meth:`ProtectedPathMutationSpecification.is_readonly_python_code()`
	@staticmethod
	def __py_collect_allowed(tree: ast.AST) -> tuple[bool, frozenset[str]]:
		ok, allowed = (True, set())
		for node in ast.walk(tree):
			if isinstance(node, ast.Import) and (not ProtectedPathMutationSpecification.__py_add_import(node, allowed)):
				ok = False
				break
			if isinstance(node, ast.ImportFrom) and (not ProtectedPathMutationSpecification.__py_add_from_import(node, allowed)):
				ok = False
				break
			if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
				allowed.add(node.name)
		return (ok, frozenset(allowed))
	# 2026-12-30
	# "Extract ProtectedPathMutationSpecification to admit read-only shell and Python inspection on
	# protected paths":
	# https://github.com/dmitry-ai/harness/issues/1364
	# @used-by :meth:`ProtectedPathMutationSpecification.__py_ast_ok()`
	@staticmethod
	def __py_ref_ok(node: ast.AST, call_funcs: set[int]) -> bool:
		if isinstance(node, ast.Name) and id(node) not in call_funcs:
			nm = node.id
			r = (not nm.startswith('__')) and 'open' != nm and nm not in ProtectedPathMutationSpecification.__PY_BANNED_NAMES
		elif isinstance(node, ast.Attribute):
			at = node.attr
			r = ('open' == at and id(node) in call_funcs) or at in ProtectedPathMutationSpecification.__PY_SAFE_ATTRS
		else:
			r = True
		return r
	# 2026-12-30
	# "Extract ProtectedPathMutationSpecification to admit read-only shell and Python inspection on
	# protected paths":
	# https://github.com/dmitry-ai/harness/issues/1364
	# @used-by :meth:`Df.Harness.Aspect.Checks.TurnStatePerimeterCheck.TurnStatePerimeterCheck.__is_safe_inv()`
	# @used-by :meth:`Df.Harness.Gate.JournalWriteGate.JournalWriteGate.__is_safe_journal_inv()`
	# @used-by :meth:`ProtectedPathMutationSpecification.is_readonly_invocation()`
	@staticmethod
	def has_unsafe_shell_meta(inv: Any, allow_git_write: bool = False, depth: int = 0) -> bool:
		return ProtectedPathMutationSpecification.__MAX_DEPTH < depth or bool(getattr(inv, 'has_heredoc', False)) or ProtectedPathMutationSpecification.__has_unsafe_env_or_wrapper(inv) or ProtectedPathMutationSpecification.__has_unsafe_redirect(inv) or ProtectedPathMutationSpecification.__has_unsafe_tok(inv, allow_git_write, depth)
	# 2026-12-30
	# "Extract ProtectedPathMutationSpecification to admit read-only shell and Python inspection on
	# protected paths":
	# https://github.com/dmitry-ai/harness/issues/1364
	# @used-by :meth:`Df.Harness.Aspect.Checks.TurnStatePerimeterCheck.TurnStatePerimeterCheck.__is_safe_inv()`
	# @used-by :meth:`Df.Harness.Gate.JournalWriteGate.JournalWriteGate.__is_safe_journal_inv()`
	# @used-by :meth:`ProtectedPathMutationSpecification.__is_readonly_scriptblock()`
	# @used-by tests/161–180/177.py::T177::t3
	@staticmethod
	def is_readonly_invocation(inv: Any, allow_git_write: bool = False, depth: int = 0) -> bool:
		return (not ProtectedPathMutationSpecification.has_unsafe_shell_meta(inv, allow_git_write=allow_git_write, depth=depth)) and ProtectedPathMutationSpecification.__dispatch_exe(inv, allow_git_write)
	# 2026-12-30
	# "Extract ProtectedPathMutationSpecification to admit read-only shell and Python inspection on
	# protected paths":
	# https://github.com/dmitry-ai/harness/issues/1364
	# @used-by :meth:`ProtectedPathMutationSpecification.__is_python_inv_readonly()`
	# @used-by tests/161–180/177.py::T177::t3
	# @used-by tests/161–180/177.py::T177::t5
	# @used-by tests/161–180/177.py::T177::t7
	@staticmethod
	def is_readonly_python_code(code: str) -> bool:
		try:
			tree = ast.parse(code)
		except SyntaxError:
			r = False
		else:
			ok, allowed_names = ProtectedPathMutationSpecification.__py_collect_allowed(tree)
			r = ok and ProtectedPathMutationSpecification.__py_ast_ok(tree, allowed_names)
		return r