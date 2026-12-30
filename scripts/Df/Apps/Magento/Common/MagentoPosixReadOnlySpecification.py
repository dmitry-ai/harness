# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Sequence
import re
# 2026-12-30
# "Extract MagentoPosixReadOnlySpecification to admit benign stream redirects and read-only POSIX
# SSH diagnostics":
# https://github.com/dmitry-ai/harness/issues/1373
class MagentoPosixReadOnlySpecification:
	__AWK_BOOL_OPTS = frozenset({'--non-decimal-data', '--posix', '--re-interval', '--sandbox', '--traditional', '-P', '-c'})
	__AWK_EXES = frozenset({'awk', 'gawk', 'mawk', 'nawk'})
	__AWK_MUTATE_RE = re.compile(r'@\s*(?:include|load)\b|\bsystem\b|\bgetline\b|\bclose\b|[|>]', re.IGNORECASE)
	__AWK_VAL_OPTS = frozenset({'--assign', '--field-separator', '--source', '-F', '-e', '-v'})
	__AWK_VAL_PREFIXES = ('--assign=', '--field-separator=', '--source=', '-F', '-e', '-v')
	__DATE_BOOL_OPTS = frozenset({'--iso-8601', '--rfc-2822', '--rfc-3339', '--rfc-email', '--universal', '--utc', '-I', '-R', '-u'})
	__DATE_VAL_OPTS = frozenset({'--date', '--reference', '-d', '-r'})
	__DATE_VAL_PREFIXES = ('--date=', '--iso-8601=', '--reference=', '--rfc-3339=', '-I', '-d', '-r')
	__HOSTNAME_RO_FLAGS = frozenset({'--all-fqdns', '--all-ip-addresses', '--domain', '--fqdn', '--ip-address', '--long', '--short', '-A', '-I', '-a', '-d', '-f', '-i', '-s'})
	__POSIX_RO = frozenset({'[', 'basename', 'cat', 'cd', 'cut', 'df', 'dirname', 'du', 'echo', 'free', 'grep', 'head', 'id', 'jq', 'ls', 'md5sum', 'printf', 'ps', 'pwd', 'readlink', 'realpath', 'sha256sum', 'stat', 'tail', 'test', 'tr', 'true', 'uname', 'uptime', 'wc', 'which', 'whoami', 'zcat', 'zgrep'})
	__SORT_LONG_OPTS = frozenset({'--buffer-size', '--check', '--dictionary-order', '--field-separator', '--general-numeric-sort', '--human-numeric-sort', '--ignore-case', '--ignore-leading-blanks', '--ignore-nonprinting', '--key', '--month-sort', '--numeric-sort', '--reverse', '--stable', '--unique', '--version-sort', '--zero-terminated'})
	__SORT_SHORT_CHARS = frozenset('MSVbdfghikmnrtuz')
	__SORT_VAL_OPTS = frozenset({'--buffer-size', '--field-separator', '--key', '-S', '-k', '-t'})
	__UNIQ_VAL_FLAGS = frozenset({'--check-chars', '--skip-chars', '--skip-fields', '-f', '-s', '-w'})
	# 2026-12-30
	# "Extract MagentoPosixReadOnlySpecification to admit benign stream redirects and read-only POSIX
	# SSH diagnostics":
	# https://github.com/dmitry-ai/harness/issues/1373
	# @used-by :meth:`MagentoPosixReadOnlySpecification.__is_awk_readonly()`
	@classmethod
	def __awk_opt_state(cls, a: str) -> int:
		if a in cls.__AWK_VAL_OPTS:
			r = 1
		elif a in cls.__AWK_BOOL_OPTS or a.startswith(cls.__AWK_VAL_PREFIXES):
			r = 0
		else:
			r = -1
		return r
	# 2026-12-30
	# "Extract MagentoPosixReadOnlySpecification to admit benign stream redirects and read-only POSIX
	# SSH diagnostics":
	# https://github.com/dmitry-ai/harness/issues/1373
	# @used-by :meth:`MagentoPosixReadOnlySpecification.__is_date_readonly()`
	@classmethod
	def __date_opt_state(cls, a: str) -> int:
		if a in cls.__DATE_VAL_OPTS:
			r = 1
		elif a in cls.__DATE_BOOL_OPTS or a.startswith(cls.__DATE_VAL_PREFIXES):
			r = 0
		else:
			r = -1
		return r
	# 2026-12-30
	# "Extract MagentoPosixReadOnlySpecification to admit benign stream redirects and read-only POSIX
	# SSH diagnostics":
	# https://github.com/dmitry-ai/harness/issues/1373
	# @used-by :meth:`MagentoPosixReadOnlySpecification.is_posix_readonly()`
	@classmethod
	def __dispatch_guarded(cls, exe: str, args_t: tuple[str, ...]) -> bool:
		if exe in cls.__AWK_EXES:
			r = cls.__is_awk_readonly(args_t)
		elif 'date' == exe:
			r = cls.__is_date_readonly(args_t)
		elif 'uniq' == exe:
			r = cls.__is_uniq_readonly(args_t)
		elif 'sort' == exe:
			r = cls.__is_sort_readonly(args_t)
		else:
			r = 'rg' == exe and (not any(('--pre' == a or a.startswith('--pre=') for a in args_t)))
		return r
	# 2026-12-30
	# "Extract MagentoPosixReadOnlySpecification to admit benign stream redirects and read-only POSIX
	# SSH diagnostics":
	# https://github.com/dmitry-ai/harness/issues/1373
	# @used-by :meth:`MagentoPosixReadOnlySpecification.__dispatch_guarded()`
	@classmethod
	def __is_awk_readonly(cls, args: tuple[str, ...]) -> bool:
		ok, skip, end_opts = (True, False, False)
		for a in args:
			if cls.__AWK_MUTATE_RE.search(a):
				ok = False
				break
			if skip:
				skip = False
			elif end_opts or (not a.startswith('-')) or '-' == a:
				continue
			elif '--' == a:
				end_opts = True
			elif 0 > (st := cls.__awk_opt_state(a)):
				ok = False
				break
			else:
				skip = 1 == st
		return ok
	# 2026-12-30
	# "Extract MagentoPosixReadOnlySpecification to admit benign stream redirects and read-only POSIX
	# SSH diagnostics":
	# https://github.com/dmitry-ai/harness/issues/1373
	# @used-by :meth:`MagentoPosixReadOnlySpecification.__dispatch_guarded()`
	@classmethod
	def __is_date_readonly(cls, args: tuple[str, ...]) -> bool:
		ok, skip, end_opts = (True, False, False)
		for a in args:
			if skip:
				skip = False
			elif end_opts or (not a.startswith('-')):
				if not a.startswith('+'):
					ok = False
					break
			elif '--' == a:
				end_opts = True
			elif 0 > (st := cls.__date_opt_state(a)):
				ok = False
				break
			else:
				skip = 1 == st
		return ok
	# 2026-12-30
	# "Extract MagentoPosixReadOnlySpecification to admit benign stream redirects and read-only POSIX
	# SSH diagnostics":
	# https://github.com/dmitry-ai/harness/issues/1373
	# @used-by :meth:`MagentoPosixReadOnlySpecification.__dispatch_guarded()`
	@classmethod
	def __is_sort_readonly(cls, args: tuple[str, ...]) -> bool:
		ok, skip, end_opts = (True, False, False)
		for a in args:
			if skip:
				skip = False
			elif end_opts or (not a.startswith('-')) or '-' == a:
				continue
			elif '--' == a:
				end_opts = True
			elif a in cls.__SORT_VAL_OPTS:
				skip = True
			elif not cls.__sort_opt_ok(a):
				ok = False
				break
		return ok
	# 2026-12-30
	# "Extract MagentoPosixReadOnlySpecification to admit benign stream redirects and read-only POSIX
	# SSH diagnostics":
	# https://github.com/dmitry-ai/harness/issues/1373
	# @used-by :meth:`MagentoPosixReadOnlySpecification.__dispatch_guarded()`
	@classmethod
	def __is_uniq_readonly(cls, args: tuple[str, ...]) -> bool:
		pos, skip, end_opts = (0, False, False)
		for a in args:
			if skip:
				skip = False
			elif end_opts or (not a.startswith('-')) or '-' == a:
				pos += 1
			elif '--' == a:
				end_opts = True
			elif a in cls.__UNIQ_VAL_FLAGS:
				skip = True
		return 1 >= pos
	# 2026-12-30
	# "Extract MagentoPosixReadOnlySpecification to admit benign stream redirects and read-only POSIX
	# SSH diagnostics":
	# https://github.com/dmitry-ai/harness/issues/1373
	# @used-by :meth:`MagentoPosixReadOnlySpecification.__is_sort_readonly()`
	@classmethod
	def __sort_opt_ok(cls, a: str) -> bool:
		if a.startswith('--'):
			r = a.split('=', 1)[0] in cls.__SORT_LONG_OPTS
		else:
			r = bool(a[1:])
			for ch in a[1:]:
				if ch in ('S', 'k', 't'):
					break
				if ch not in cls.__SORT_SHORT_CHARS:
					r = False
					break
		return r
	# 2026-12-30
	# "Extract MagentoPosixReadOnlySpecification to admit benign stream redirects and read-only POSIX
	# SSH diagnostics":
	# https://github.com/dmitry-ai/harness/issues/1373
	# @used-by :meth:`Df.Apps.Magento.Common.MagentoCommandClassifier.MagentoCommandClassifier.__is_posix_readonly()`
	# @used-by tests/161–180/178.py::T178::t4
	@classmethod
	def is_posix_readonly(cls, exe: str, args: Sequence[str]) -> bool:
		args_t = tuple((str(a) for a in args))
		if exe in cls.__POSIX_RO:
			r = True
		elif 'crontab' == exe:
			r = ('-l',) == args_t
		elif 'hostname' == exe:
			r = all((a in cls.__HOSTNAME_RO_FLAGS for a in args_t))
		elif 'env' == exe:
			r = not args_t
		else:
			r = cls.__dispatch_guarded(exe, args_t)
		return r
	# 2026-12-30
	# "Extract MagentoPosixReadOnlySpecification to admit benign stream redirects and read-only POSIX
	# SSH diagnostics":
	# https://github.com/dmitry-ai/harness/issues/1373
	# @used-by :meth:`Df.Apps.Magento.Common.MagentoCommandClassifier.MagentoCommandClassifier.__eval_ssh()`
	# @used-by :meth:`Df.Apps.Magento.Common.MagentoCommandClassifier.MagentoCommandClassifier.__has_unsafe_inv_meta()`
	# @used-by tests/161–180/178.py::T178::t4
	@staticmethod
	def is_safe_ro_redirect(op: str, tgt: str) -> bool:
		op_s, tgt_s = (str(op or ''), str(tgt or ''))
		is_fd_dup = (op_s in ('2>&1', '1>&2') and '' == tgt_s) or (op_s.endswith('>&') and '<' not in op_s and tgt_s in ('1', '2'))
		return is_fd_dup or ('>' in op_s and '<' not in op_s and '/dev/null' == tgt_s)