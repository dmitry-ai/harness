# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from typing import Any
import re
from Df.Harness.Command.CommandParser import CommandParser
# 2026-12-30
# "Harden read-only journal and turn-state shell and Python AST inspection":
# https://github.com/dmitry-ai/harness/issues/1407
from Df.Harness.Command.ShellLexer import ShellLexer
from Df.Harness.Gate.ReadOnlyPythonAstSpecification import ReadOnlyPythonAstSpecification
# 2026-12-30
# "Extract ProtectedPathMutationSpecification to admit read-only shell and Python inspection on
# protected paths":
# https://github.com/dmitry-ai/harness/issues/1364
class ProtectedPathMutationSpecification:
	__AWK_BANNED_FLAGS = frozenset({'-E', '-d', '-f', '-i', '-l', '-o', '-p'})
	__AWK_BANNED_PREFIXES = ('-E', '-d', '-f', '-i', '-l', '-o', '-p', '--dump-variables', '--exec', '--file', '--include', '--load', '--pretty-print', '--profile')
	__AWK_EXES = frozenset({'awk', 'gawk', 'mawk', 'nawk'})
	__AWK_MUTATE_RE = re.compile(r'\bsystem\s*\(|\bgetline\b|\bclose\s*\(|[|>]', re.IGNORECASE)
	# 2026-12-30
	# "Harden read-only journal and turn-state shell and Python AST inspection":
	# https://github.com/dmitry-ai/harness/issues/1407
	__BASH_EXES = frozenset({'bash', 'dash', 'sh', 'zsh'})
	__BASH_SAFE_FLAGS = frozenset({'--login', '--noprofile', '--norc', '-e', '-l', '-u'})
	__CMD_SUBST_RE = re.compile(r'\$\(|\$\{|`|@\(|@\{|[{}]')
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
	# 2026-12-30
	# "Harden read-only journal and turn-state shell and Python AST inspection":
	# https://github.com/dmitry-ai/harness/issues/1407
	__PS_EXES = frozenset({'powershell', 'pwsh'})
	__PS_PROP_RE = re.compile(r'^\$(?:_|psitem)(?:\.[a-z_][a-z0-9_]*)*$', re.IGNORECASE)
	__PS_SAFE_FLAGS = frozenset({'-noninteractive', '-nologo', '-noprofile'})
	__PS_UTF8_LHS_RE = re.compile(r'^(?:\[(?:system\.)?console\]::(?:input|output)encoding|\$outputencoding)$', re.IGNORECASE)
	__PS_UTF8_RHS_RE = re.compile(r'^\[(?:system\.)?text\.(?:encoding\]::utf8|utf8encoding\]::new\((?:\$false|\$true)?\))$', re.IGNORECASE)
	__PS_VAL_RE = re.compile(r'^(?:-?\d+(?:\.\d+)?|\$true|\$false|\$null|[\w.*?/\\:+-]+)$', re.IGNORECASE)
	# 2026-12-30
	# "Harden read-only journal and turn-state shell and Python AST inspection":
	# https://github.com/dmitry-ai/harness/issues/1407
	__PY_INLINE_SUBST_RE = re.compile(r'\$\(|\$\{|`|@\(|@\{')
	__PY_NON_EXEC_FLAGS = frozenset({'--help', '--help-all', '--help-env', '--help-xoptions', '--version', '-?', '-V', '-h'})
	__RO_EXES = frozenset({'?', 'basename', 'cat', 'cd', 'chdir', 'column', 'comm', 'compare-object', 'cut', 'diff', 'dir', 'dirname', 'echo', 'egrep', 'fgrep', 'file', 'format-list', 'format-table', 'gc', 'gci', 'get-childitem', 'get-content', 'get-filehash', 'get-item', 'get-itemproperty', 'get-location', 'grep', 'group-object', 'head', 'join-path', 'jq', 'ls', 'md5sum', 'measure-object', 'nl', 'push-location', 'pushd', 'pwd', 'readlink', 'realpath', 'resolve-path', 'select', 'select-object', 'select-string', 'set-location', 'sha256sum', 'sl', 'sls', 'sort-object', 'split-path', 'stat', 'strings', 'tail', 'test', 'test-path', 'tr', 'type', 'wc', 'where', 'where-object', 'write-host', 'write-output', 'zcat', 'zgrep'})
	__SAFE_ENV_KEYS = frozenset({'LANG', 'LC_ALL', 'NO_COLOR', 'PYTHONIOENCODING', 'PYTHONUTF8', 'TERM'})
	# 2026-12-30
	# "Harden read-only journal and turn-state shell and Python AST inspection":
	# https://github.com/dmitry-ai/harness/issues/1407
	__SINGLE_PIPE_RE = re.compile(r'(?<!\|)\|(?!\|)')
	__UNIQ_VAL_FLAGS = frozenset({'-f', '-s', '-w', '--check-chars', '--skip-chars', '--skip-fields'})
	# 2026-12-30
	# "Extract ProtectedPathMutationSpecification to admit read-only shell and Python inspection on
	# protected paths":
	# https://github.com/dmitry-ai/harness/issues/1364
	# @used-by :meth:`ProtectedPathMutationSpecification.is_readonly_invocation()`
	@staticmethod
	def __dispatch_exe(inv: Any, allow_git_write: bool, depth: int, heredocs: tuple[str, ...]) -> bool:
		exe = str(getattr(inv, 'executable', '') or '').lower()
		args = tuple((str(a) for a in (getattr(inv, 'args', ()) or ())))
		if bool(getattr(inv, 'is_python', False)):
			r = ProtectedPathMutationSpecification.__is_python_inv_readonly(inv, heredocs)
		elif 'git' == exe:
			r = ProtectedPathMutationSpecification.__is_git_readonly(args, allow_git_write)
		# 2026-12-30
		# "Harden read-only journal and turn-state shell and Python AST inspection":
		# https://github.com/dmitry-ai/harness/issues/1407
		elif exe in ProtectedPathMutationSpecification.__RO_EXES or ProtectedPathMutationSpecification.__is_ps_var_expr(inv) or ProtectedPathMutationSpecification.__is_ps_utf8_prologue(inv):
			r = True
		else:
			r = ProtectedPathMutationSpecification.__dispatch_guarded_exe(exe, args, allow_git_write, depth)
		return r
	# 2026-12-30
	# "Extract ProtectedPathMutationSpecification to admit read-only shell and Python inspection on
	# protected paths":
	# https://github.com/dmitry-ai/harness/issues/1364
	# @used-by :meth:`ProtectedPathMutationSpecification.__dispatch_exe()`
	@staticmethod
	def __dispatch_guarded_exe(exe: str, args: tuple[str, ...], allow_git_write: bool, depth: int) -> bool:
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
		# 2026-12-30
		# "Harden read-only journal and turn-state shell and Python AST inspection":
		# https://github.com/dmitry-ai/harness/issues/1407
		elif exe in ProtectedPathMutationSpecification.__BASH_EXES:
			r = ProtectedPathMutationSpecification.__is_bash_readonly(args, allow_git_write, depth)
		elif exe in ProtectedPathMutationSpecification.__PS_EXES:
			r = ProtectedPathMutationSpecification.__is_ps_subshell_readonly(args, allow_git_write, depth)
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
		# 2026-12-30
		# "Harden read-only journal and turn-state shell and Python AST inspection":
		# https://github.com/dmitry-ai/harness/issues/1407
		return any(('>' in str(op) and (not ProtectedPathMutationSpecification.__is_safe_redir(str(op), str(tgt))) for op, tgt in (getattr(inv, 'redirects', ()) or ())))
	# 2026-12-30
	# "Extract ProtectedPathMutationSpecification to admit read-only shell and Python inspection on
	# protected paths":
	# https://github.com/dmitry-ai/harness/issues/1364
	# @used-by :meth:`ProtectedPathMutationSpecification.has_unsafe_shell_meta()`
	@staticmethod
	def __has_unsafe_tok(inv: Any, allow_git_write: bool, depth: int) -> bool:
		# 2026-12-30
		# "Harden read-only journal and turn-state shell and Python AST inspection":
		# https://github.com/dmitry-ai/harness/issues/1407
		is_py_c = bool(getattr(inv, 'is_python', False)) and 'inline_code' == getattr(inv, 'python_target_kind', '')
		py_code = str(getattr(inv, 'python_target', '') or '') if is_py_c else ''
		return any((ProtectedPathMutationSpecification.__is_tok_unsafe(tok, (is_py_c, py_code), allow_git_write, depth) for tok in (getattr(inv, 'tokens', ()) or ())))
	# 2026-12-30
	# "Harden read-only journal and turn-state shell and Python AST inspection":
	# https://github.com/dmitry-ai/harness/issues/1407
	# @used-by :meth:`ProtectedPathMutationSpecification.__dispatch_guarded_exe()`
	@staticmethod
	def __is_bash_readonly(args: tuple[str, ...], allow_git_write: bool, depth: int) -> bool:
		r, idx, n = (False, 0, len(args))
		while idx < n:
			a = args[idx]
			if a in ProtectedPathMutationSpecification.__BASH_SAFE_FLAGS:
				idx += 1
			elif a.startswith('-') and (not a.startswith('--')) and a.endswith('c') and set(a[1:-1]).issubset({'e', 'l', 'u'}):
				r = idx + 2 == n and ProtectedPathMutationSpecification.__is_readonly_scriptblock(args[idx + 1], allow_git_write, depth)
				break
			else:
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
	# "Harden read-only journal and turn-state shell and Python AST inspection":
	# https://github.com/dmitry-ai/harness/issues/1407
	# @used-by :meth:`ProtectedPathMutationSpecification.group_pipelines()`
	@staticmethod
	def __is_piped_gap(gap: str) -> bool:
		m = ProtectedPathMutationSpecification.__SINGLE_PIPE_RE.search(gap)
		return None is not m and (not any((s in gap[:m.start()] for s in (';', '\n', '&&', '||')))) and (not any((s in gap[m.end():] for s in (';', '&&', '||'))))
	# 2026-12-30
	# "Harden read-only journal and turn-state shell and Python AST inspection":
	# https://github.com/dmitry-ai/harness/issues/1407
	# @used-by :meth:`ProtectedPathMutationSpecification.__dispatch_guarded_exe()`
	@staticmethod
	def __is_ps_subshell_readonly(args: tuple[str, ...], allow_git_write: bool, depth: int) -> bool:
		r, idx, n = (False, 0, len(args))
		while idx < n:
			low = args[idx].lower()
			if low in ProtectedPathMutationSpecification.__PS_SAFE_FLAGS:
				idx += 1
			elif '-executionpolicy' == low and idx + 1 < n:
				idx += 2
			elif low in ('-c', '-command'):
				r = idx + 2 == n and ProtectedPathMutationSpecification.__is_readonly_scriptblock(args[idx + 1], allow_git_write, depth)
				break
			else:
				break
		return r
	# 2026-12-30
	# "Harden read-only journal and turn-state shell and Python AST inspection":
	# https://github.com/dmitry-ai/harness/issues/1407
	# @used-by :meth:`ProtectedPathMutationSpecification.__dispatch_exe()`
	@staticmethod
	def __is_ps_utf8_prologue(inv: Any) -> bool:
		argv = tuple((str(a) for a in (getattr(inv, 'argv', ()) or ())))
		lhs_re, rhs_re = (ProtectedPathMutationSpecification.__PS_UTF8_LHS_RE, ProtectedPathMutationSpecification.__PS_UTF8_RHS_RE)
		is_chcp = 'chcp' == str(getattr(inv, 'executable', '') or '').lower() and ('65001',) == tuple((str(a) for a in (getattr(inv, 'args', ()) or ())))
		is_assign = bool(argv) and 1 == len(argv) % 2 and bool(rhs_re.match(argv[-1])) and all((bool(lhs_re.match(argv[i])) and '=' == argv[i + 1] for i in range(0, len(argv) - 1, 2)))
		return is_chcp or is_assign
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
	# "Harden read-only journal and turn-state shell and Python AST inspection":
	# https://github.com/dmitry-ai/harness/issues/1407
	# @used-by :meth:`ProtectedPathMutationSpecification.__is_python_inv_readonly()`
	# @used-by :meth:`ProtectedPathMutationSpecification.has_unsafe_shell_meta()`
	@staticmethod
	def __is_python_heredoc_readonly(inv: Any, heredocs: tuple[str, ...]) -> bool:
		kind = str(getattr(inv, 'python_target_kind', '') or '')
		return bool(getattr(inv, 'is_python', False)) and bool(heredocs) and kind in ('interactive', 'stdin') and all((ProtectedPathMutationSpecification.is_readonly_python_code(b) for b in heredocs))
	# 2026-12-30
	# "Extract ProtectedPathMutationSpecification to admit read-only shell and Python inspection on
	# protected paths":
	# https://github.com/dmitry-ai/harness/issues/1364
	# @used-by :meth:`ProtectedPathMutationSpecification.__dispatch_exe()`
	@staticmethod
	def __is_python_inv_readonly(inv: Any, heredocs: tuple[str, ...]) -> bool:
		argv = tuple((str(a) for a in (getattr(inv, 'argv', ()) or ())))
		strict_non_exec = 2 == len(argv) and argv[1] in ProtectedPathMutationSpecification.__PY_NON_EXEC_FLAGS
		inline_ok = 'inline_code' == getattr(inv, 'python_target_kind', '') and bool(getattr(inv, 'python_target', '')) and ProtectedPathMutationSpecification.is_readonly_python_code(str(inv.python_target))
		# 2026-12-30
		# "Harden read-only journal and turn-state shell and Python AST inspection":
		# https://github.com/dmitry-ai/harness/issues/1407
		hdoc_ok = bool(getattr(inv, 'has_heredoc', False)) and ProtectedPathMutationSpecification.__is_python_heredoc_readonly(inv, heredocs)
		return strict_non_exec or inline_ok or hdoc_ok
	# 2026-12-30
	# "Extract ProtectedPathMutationSpecification to admit read-only shell and Python inspection on
	# protected paths":
	# https://github.com/dmitry-ai/harness/issues/1364
	# @used-by :meth:`ProtectedPathMutationSpecification.__is_bash_readonly()`
	# @used-by :meth:`ProtectedPathMutationSpecification.__is_ps_subshell_readonly()`
	# @used-by :meth:`ProtectedPathMutationSpecification.__is_tok_unsafe()`
	@staticmethod
	def __is_readonly_scriptblock(body: str, allow_git_write: bool, depth: int) -> bool:
		# 2026-12-30
		# "Harden read-only journal and turn-state shell and Python AST inspection":
		# https://github.com/dmitry-ai/harness/issues/1407
		invs = () if ProtectedPathMutationSpecification.__MAX_DEPTH <= depth or ProtectedPathMutationSpecification.has_unsafe_raw_redirect(body) else CommandParser.parse_all(body)
		hdocs = ProtectedPathMutationSpecification.extract_heredocs(body) if invs else ()
		return bool(invs) and all((ProtectedPathMutationSpecification.is_readonly_invocation(sub, allow_git_write=allow_git_write, depth=depth + 1, heredocs=hdocs) for sub in invs))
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
	# "Harden read-only journal and turn-state shell and Python AST inspection":
	# https://github.com/dmitry-ai/harness/issues/1407
	# @used-by :meth:`ProtectedPathMutationSpecification.__has_unsafe_redirect()`
	# @used-by :meth:`ProtectedPathMutationSpecification.has_unsafe_raw_redirect()`
	@staticmethod
	def __is_safe_redir(op_s: str, tgt_s: str) -> bool:
		return op_s in ('2>&1', '1>&2') or (op_s.endswith('>&') and tgt_s in ('1', '2')) or tgt_s.lower() in ('&1', '&2', '/dev/null', '$null')
	# 2026-12-30
	# "Harden read-only journal and turn-state shell and Python AST inspection":
	# https://github.com/dmitry-ai/harness/issues/1407
	# @used-by :meth:`ProtectedPathMutationSpecification.__has_unsafe_tok()`
	@staticmethod
	def __is_tok_unsafe(tok: Any, py_ctx: tuple[bool, str], allow_git_write: bool, depth: int) -> bool:
		if 'subshell' == tok.kind:
			r = True
		elif 'scriptblock' == tok.kind:
			r = not ProtectedPathMutationSpecification.__is_readonly_scriptblock(str(tok.value), allow_git_write, depth)
		elif 'single' == tok.quote:
			r = False
		else:
			pat = ProtectedPathMutationSpecification.__PY_INLINE_SUBST_RE if py_ctx[0] and tok.value == py_ctx[1] else ProtectedPathMutationSpecification.__CMD_SUBST_RE
			r = bool(pat.search(str(getattr(tok, 'raw', '') or '')) or pat.search(str(tok.value)))
		return r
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
	# "Harden read-only journal and turn-state shell and Python AST inspection":
	# https://github.com/dmitry-ai/harness/issues/1407
	# @used-by :meth:`ProtectedPathMutationSpecification.extract_heredocs()`
	@staticmethod
	def __quoted_heredoc_delim(cmd: str, pos: int) -> str:
		tail = cmd[pos:].lstrip(' \t')
		end = tail.find("'", 1) if tail.startswith("'") else -1
		cand = tail[1:end] if -1 != end else ''
		return cand if cand and all((c.isalnum() or c in '_-' for c in cand)) else ''
	# 2026-12-30
	# "Harden read-only journal and turn-state shell and Python AST inspection":
	# https://github.com/dmitry-ai/harness/issues/1407
	# @used-by :meth:`ProtectedPathMutationSpecification.extract_heredocs()`
	@staticmethod
	def __strip_heredoc_delim(body: str, delim: str) -> str | None:
		lines = body.splitlines()
		return '\n'.join(lines[:-1]) if lines and delim == lines[-1].lstrip('\t') else None
	# 2026-12-30
	# "Harden read-only journal and turn-state shell and Python AST inspection":
	# https://github.com/dmitry-ai/harness/issues/1407
	# @used-by :meth:`Df.Harness.Aspect.Checks.TurnStatePerimeterCheck.TurnStatePerimeterCheck.__invs_violate()`
	# @used-by :meth:`Df.Harness.Gate.JournalWriteGate.JournalWriteGate.__pipelines_mutate_journal()`
	# @used-by :meth:`ProtectedPathMutationSpecification.__is_readonly_scriptblock()`
	@staticmethod
	def extract_heredocs(cmd: str) -> tuple[str, ...]:
		toks = ShellLexer(cmd).tokenize()
		delims = [ProtectedPathMutationSpecification.__quoted_heredoc_delim(cmd, t.span.end) for t in toks if 'redirect' == t.kind and t.value in ('<<', '<<-')]
		bodies = [str(t.value) for t in toks if 'heredoc' == t.kind]
		r: tuple[str, ...] = ()
		if delims and len(delims) == len(bodies) and all(delims):
			out = [ProtectedPathMutationSpecification.__strip_heredoc_delim(b, d) for b, d in zip(bodies, delims)]
			r = tuple((x for x in out if None is not x)) if all((None is not x for x in out)) else ()
		return r
	# 2026-12-30
	# "Harden read-only journal and turn-state shell and Python AST inspection":
	# https://github.com/dmitry-ai/harness/issues/1407
	# @used-by :meth:`Df.Harness.Aspect.Checks.TurnStatePerimeterCheck.TurnStatePerimeterCheck.__invs_violate()`
	# @used-by :meth:`Df.Harness.Gate.JournalWriteGate.JournalWriteGate.__pipelines_mutate_journal()`
	@staticmethod
	def group_pipelines(cmd: str, invs: tuple[Any, ...]) -> tuple[tuple[Any, ...], ...]:
		groups: list[list[Any]] = []
		for inv in invs:
			if not groups:
				groups.append([inv])
			else:
				prev = groups[-1][-1]
				p_end = int(getattr(getattr(prev, 'span', None), 'end', 0) or 0)
				c_start = int(getattr(getattr(inv, 'span', None), 'start', 0) or 0)
				gap = cmd[p_end:c_start] if c_start >= p_end else ''
				if c_start < p_end or ProtectedPathMutationSpecification.__is_piped_gap(gap) or (bool(getattr(inv, 'is_inside_loop', False)) and '}' not in gap):
					groups[-1].append(inv)
				else:
					groups.append([inv])
		return tuple((tuple(g) for g in groups))
	# 2026-12-30
	# "Harden read-only journal and turn-state shell and Python AST inspection":
	# https://github.com/dmitry-ai/harness/issues/1407
	# @used-by :meth:`ProtectedPathMutationSpecification.__is_readonly_scriptblock()`
	@staticmethod
	def has_unsafe_raw_redirect(cmd: str) -> bool:
		toks = ShellLexer(cmd).tokenize()
		return any((not ProtectedPathMutationSpecification.__is_safe_redir(str(t.value), str(toks[i + 1].value) if i + 1 < len(toks) and toks[i + 1].kind not in ('op', 'redirect') else '') for i, t in enumerate(toks) if t.kind in ('op', 'redirect') and '>' in t.value))
	# 2026-12-30
	# "Extract ProtectedPathMutationSpecification to admit read-only shell and Python inspection on
	# protected paths":
	# https://github.com/dmitry-ai/harness/issues/1364
	# @used-by :meth:`Df.Harness.Aspect.Checks.TurnStatePerimeterCheck.TurnStatePerimeterCheck.__is_safe_inv()`
	# @used-by :meth:`Df.Harness.Gate.JournalWriteGate.JournalWriteGate.__is_safe_journal_inv()`
	# @used-by :meth:`ProtectedPathMutationSpecification.is_readonly_invocation()`
	@staticmethod
	def has_unsafe_shell_meta(inv: Any, allow_git_write: bool = False, depth: int = 0, heredocs: tuple[str, ...] = ()) -> bool:
		# 2026-12-30
		# "Harden read-only journal and turn-state shell and Python AST inspection":
		# https://github.com/dmitry-ai/harness/issues/1407
		unsafe_hd = bool(getattr(inv, 'has_heredoc', False)) and (not ProtectedPathMutationSpecification.__is_python_heredoc_readonly(inv, heredocs))
		return ProtectedPathMutationSpecification.__MAX_DEPTH < depth or unsafe_hd or ProtectedPathMutationSpecification.__has_unsafe_env_or_wrapper(inv) or ProtectedPathMutationSpecification.__has_unsafe_redirect(inv) or ProtectedPathMutationSpecification.__has_unsafe_tok(inv, allow_git_write, depth)
	# 2026-12-30
	# "Extract ProtectedPathMutationSpecification to admit read-only shell and Python inspection on
	# protected paths":
	# https://github.com/dmitry-ai/harness/issues/1364
	# @used-by :meth:`Df.Harness.Aspect.Checks.TurnStatePerimeterCheck.TurnStatePerimeterCheck.__is_safe_inv()`
	# @used-by :meth:`Df.Harness.Gate.JournalWriteGate.JournalWriteGate.__is_safe_journal_inv()`
	# @used-by :meth:`ProtectedPathMutationSpecification.__is_readonly_scriptblock()`
	# @used-by tests/161–180/177.py::T177::t3
	@staticmethod
	def is_readonly_invocation(inv: Any, allow_git_write: bool = False, depth: int = 0, heredocs: tuple[str, ...] = ()) -> bool:
		# 2026-12-30
		# "Harden read-only journal and turn-state shell and Python AST inspection":
		# https://github.com/dmitry-ai/harness/issues/1407
		return (not ProtectedPathMutationSpecification.has_unsafe_shell_meta(inv, allow_git_write=allow_git_write, depth=depth, heredocs=heredocs)) and ProtectedPathMutationSpecification.__dispatch_exe(inv, allow_git_write, depth, heredocs)
	# 2026-12-30
	# "Extract ProtectedPathMutationSpecification to admit read-only shell and Python inspection on
	# protected paths":
	# https://github.com/dmitry-ai/harness/issues/1364
	# @used-by :meth:`ProtectedPathMutationSpecification.__is_python_heredoc_readonly()`
	# @used-by :meth:`ProtectedPathMutationSpecification.__is_python_inv_readonly()`
	# @used-by tests/161–180/177.py::T177::t3
	# @used-by tests/161–180/177.py::T177::t5
	# @used-by tests/161–180/177.py::T177::t7
	# @used-by tests/181–200/183.py::T183::t5
	@staticmethod
	def is_readonly_python_code(code: str) -> bool:
		# 2026-12-30
		# "Harden read-only journal and turn-state shell and Python AST inspection":
		# https://github.com/dmitry-ai/harness/issues/1407
		return ReadOnlyPythonAstSpecification.is_readonly(code)