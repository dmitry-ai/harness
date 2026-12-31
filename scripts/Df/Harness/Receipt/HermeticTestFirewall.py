# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Iterator, Sequence
from contextlib import contextmanager, nullcontext
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit
from Df.Core.Codec.FileUriCodec import FileUriCodec
# 2026-12-31
# "Unify unrestricted CLI policy across Git hooks, shim, and test firewall":
# https://github.com/dmitry-ai/harness/issues/1487
from Df.Harness.Receipt.HermeticFirewallPolicyGate import HermeticFirewallPolicyGate
from Df.Harness.Receipt.PerTestDurationPlugin import PerTestDurationPlugin
from Df.Harness.Tdd.TestLayoutSpecification import TestLayoutSpecification
import os
import stat
import sys
import tempfile
import unittest
# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
class HermeticTestFirewall:
	__BLOCKED_EVENTS = frozenset({'_winapi.CreateProcess', 'os.exec', 'os.fork', 'os.forkpty', 'os.posix_spawn', 'os.spawn', 'os.startfile', 'os.system', 'socket.bind', 'socket.connect', 'socket.sendmsg', 'socket.sendto', 'subprocess.Popen', 'webbrowser.open'})
	__DEVNULL = ''
	__ENV_KEYS = (PerTestDurationPlugin.SHARDS_DIR_ENV, 'HARNESS_DIFF_COV_DIR', 'HARNESS_TEST_ALLOWED_WRITE_ROOTS', 'HARNESS_CODE', 'HARNESS_META')
	__FW_CACHE: dict[tuple[str, tuple[str, ...]], HermeticTestFirewall] = {}
	__HARNESS_ROOTS: tuple[str, ...] | None = None
	__HOOK_INSTALLED = False
	__ORIG_REALPATH = os.path.realpath
	__OS_PATH_SPECS: dict[str, tuple[tuple[int, int | None, bool], ...]] = {'os.chmod': ((0, 2, True),), 'os.link': ((0, 2, True), (1, 3, False)), 'os.mkdir': ((0, 2, False),), 'os.remove': ((0, 1, False),), 'os.rename': ((0, 2, False), (1, 3, False)), 'os.rmdir': ((0, 1, False),), 'os.symlink': ((1, 2, False),), 'os.truncate': ((0, None, True),), 'os.utime': ((0, 3, True),)}
	__RP_CACHE: dict[str, str] = {}
	__STACK: list[HermeticTestFirewall] = []
	__UNITTEST_SCOPE_DEPTH = 0
	__UNITTEST_TESTS_DIR: Path | None = None
	__WATCHED_EVENTS = __BLOCKED_EVENTS | frozenset(__OS_PATH_SPECS) | frozenset({'open', 'sqlite3.connect', 'sqlite3.connect/handle'})
	__WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND | getattr(os, 'O_EXCL', 0) | getattr(os, 'O_TEMPORARY', 0)
	# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
	# @used-by :meth:`HermeticTestFirewall.__build_for_tests_dir()`
	# @used-by tests/1–20/18.py::T18::t12
	# @used-by tests/1–20/18.py::T18::t13
	# @used-by tests/1–20/18.py::T18::t14
	# @used-by tests/1–20/18.py::T18::t15
	# @used-by tests/1–20/18.py::T18::t16
	# @used-by tests/1–20/18.py::T18::t2
	# @used-by tests/1–20/18.py::T18::t3
	# @used-by tests/1–20/18.py::T18::t4
	# @used-by tests/1–20/18.py::T18::t5
	# @used-by tests/1–20/18.py::T18::t6
	# @used-by tests/1–20/18.py::T18::t7
	# @used-by tests/1–20/18.py::T18::t8
	def __init__(self, *, allowed_roots: Sequence[Path | str]=(), protected_roots: Sequence[Path | str]=()) -> None:
		type(self).__DEVNULL = type(self).__DEVNULL or self.__canon(os.devnull)
		self.__allowed = tuple(dict.fromkeys((self.__canon(p) for p in allowed_roots if str(p).strip())))
		self.__protected = tuple(dict.fromkeys((self.__canon(p) for p in protected_roots if str(p).strip())))
		self.__dwb_stack: list[bool] = []
	# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
	# @used-by :meth:`HermeticTestFirewall.__wrap_unittest_run()`
	# @used-by :meth:`HermeticTestFirewall.create_pytest_plugin()`
	# @used-by tests/1–20/18.py::T18::t12
	# @used-by tests/1–20/18.py::T18::t13
	# @used-by tests/1–20/18.py::T18::t14
	# @used-by tests/1–20/18.py::T18::t15
	# @used-by tests/1–20/18.py::T18::t16
	# @used-by tests/1–20/18.py::T18::t2
	# @used-by tests/1–20/18.py::T18::t3
	# @used-by tests/1–20/18.py::T18::t4
	# @used-by tests/1–20/18.py::T18::t5
	# @used-by tests/1–20/18.py::T18::t6
	# @used-by tests/1–20/18.py::T18::t7
	# @used-by tests/1–20/18.py::T18::t8
	# @used-by tests/1–20/18.py::T18::t9
	def __enter__(self) -> HermeticTestFirewall:
		if not HermeticTestFirewall.__HOOK_INSTALLED:
			HermeticTestFirewall.__HOOK_INSTALLED = True
			sys.addaudithook(HermeticTestFirewall.__audit)
		if not HermeticTestFirewall.__STACK:
			HermeticTestFirewall.__RP_CACHE.clear()
		self.__dwb_stack.append(sys.dont_write_bytecode)
		sys.dont_write_bytecode = True
		HermeticTestFirewall.__STACK.append(self)
		return self
	# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
	# @used-by :meth:`HermeticTestFirewall.__wrap_unittest_run()`
	# @used-by :meth:`HermeticTestFirewall.create_pytest_plugin()`
	# @used-by tests/1–20/18.py::T18::t12
	# @used-by tests/1–20/18.py::T18::t13
	# @used-by tests/1–20/18.py::T18::t14
	# @used-by tests/1–20/18.py::T18::t15
	# @used-by tests/1–20/18.py::T18::t16
	# @used-by tests/1–20/18.py::T18::t2
	# @used-by tests/1–20/18.py::T18::t3
	# @used-by tests/1–20/18.py::T18::t4
	# @used-by tests/1–20/18.py::T18::t5
	# @used-by tests/1–20/18.py::T18::t6
	# @used-by tests/1–20/18.py::T18::t7
	# @used-by tests/1–20/18.py::T18::t8
	# @used-by tests/1–20/18.py::T18::t9
	def __exit__(self, *_exc: Any) -> None:
		if self.__dwb_stack:
			stack = HermeticTestFirewall.__STACK
			if self in stack:
				stack.pop(len(stack) - 1 - stack[::-1].index(self))
			if not stack:
				HermeticTestFirewall.__RP_CACHE.clear()
			sys.dont_write_bytecode = self.__dwb_stack.pop()
	# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
	# @used-by :meth:`HermeticTestFirewall.__assert_path_allowed()`
	# @used-by :meth:`HermeticTestFirewall.__guard_sqlite_conn()`
	# @used-by :meth:`HermeticTestFirewall.__sqlite_target_allowed()`
	def allows_path(self, canon_path: str) -> bool:
		plen = lambda r: len(r) if canon_path == r or canon_path.startswith(r if r.endswith(os.sep) else r + os.sep) else 0
		return canon_path == self.__DEVNULL or max((plen(r) for r in self.__allowed), default=0) > max((plen(r) for r in self.__protected), default=0)
	# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
	# @used-by :meth:`HermeticTestFirewall.__check_open()`
	# @used-by :meth:`HermeticTestFirewall.__check_os_paths()`
	@classmethod
	def __assert_path_allowed(cls, frames: tuple[HermeticTestFirewall, ...], event: str, raw_target: Any, *, dir_fd: Any=None, follow_leaf: bool=True) -> None:
		raw = os.fsdecode(raw_target) if isinstance(raw_target, (str, bytes, os.PathLike)) else None
		if None is raw or '\x00' in raw or (None is not dir_fd and -1 != dir_fd and (not os.path.isabs(raw))):
			raise RuntimeError(f'HERMETIC_TEST_VIOLATION ({event}): invalid path or relative dir_fd={dir_fd!r}: {raw_target!r}')
		cand = cls.__canon(raw, follow_leaf=follow_leaf)
		if not all((f.allows_path(cand) for f in frames)):
			raise RuntimeError(f'HERMETIC_TEST_VIOLATION ({event}): write outside allowed_roots: {cand}')
	# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
	# @used-by :meth:`HermeticTestFirewall.__enter__()`
	# @used-by tests/1–20/18.py::T18::t13
	# @used-by tests/1–20/18.py::T18::t14
	@classmethod
	def __audit(cls, event: str, args: tuple[Any, ...]) -> None:
		if cls.__STACK and event in cls.__WATCHED_EVENTS:
			frames = tuple(cls.__STACK)
			if event in cls.__BLOCKED_EVENTS:
				raise RuntimeError(f'HERMETIC_TEST_VIOLATION ({event}): blocked during test execution')
			if event in cls.__OS_PATH_SPECS:
				cls.__check_os_paths(frames, event, args)
			else:
				{'open': cls.__check_open, 'sqlite3.connect': cls.__check_sqlite_connect, 'sqlite3.connect/handle': cls.__check_sqlite_handle}[event](frames, args)
	# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
	# @used-by :meth:`HermeticTestFirewall.for_tests_dir()`
	@classmethod
	def __build_for_tests_dir(cls, t_raw: str, env_vals: tuple[str, ...]) -> HermeticTestFirewall:
		return cls(allowed_roots=[env_vals[0], *filter(None, env_vals[1:3]), *filter(None, map(str.strip, env_vals[3].split(os.pathsep)))], protected_roots=[*cls.__harness_roots(), *filter(None, env_vals[4:6]), *(cls.__repo_ancestors(TestLayoutSpecification.resolve_repo_root(Path(t_raw).resolve())) if t_raw else ())])
	# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
	# @used-by :meth:`HermeticTestFirewall.__canon()`
	@classmethod
	def __cached_realpath(cls, raw_parent: str) -> str:
		use = bool(cls.__STACK and os.path.realpath is cls.__ORIG_REALPATH and os.path.isabs(raw_parent))
		if None is not (hit := cls.__walk_rp(raw_parent) if use else None):
			r = hit
		else:
			r = os.path.realpath(raw_parent)
			if use and ('~' not in raw_parent) and {'..', '.'}.isdisjoint(raw_parent.replace('\\', '/').split('/')) and os.path.isdir(r):
				if 1024 <= len(cls.__RP_CACHE):
					cls.__RP_CACHE.clear()
				cls.__RP_CACHE[cls.__trim_p(raw_parent)] = r
		return r
	# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
	# @used-by :meth:`HermeticTestFirewall.__canon()`
	# @used-by :meth:`HermeticTestFirewall.__evict_dir()`
	# @used-by :meth:`HermeticTestFirewall.__walk_rp()`
	@classmethod
	def __can_fast_leaf(cls, text: str, parent: str, leaf: str) -> bool:
		return bool(cls.__STACK and os.path.realpath is cls.__ORIG_REALPATH and os.path.isabs(text) and parent and leaf and leaf not in ('.', '..') and ('~' not in text) and (':' not in leaf) and (leaf[-1] not in ' .') and {'..', '.'}.isdisjoint(text.replace('\\', '/').split('/')))
	# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
	# @used-by :meth:`HermeticTestFirewall.__assert_path_allowed()`
	# @used-by :meth:`HermeticTestFirewall.__evict_dir()`
	# @used-by :meth:`HermeticTestFirewall.__guard_sqlite_conn()`
	# @used-by :meth:`HermeticTestFirewall.__init__()`
	# @used-by :meth:`HermeticTestFirewall.__sqlite_target_allowed()`
	@classmethod
	def __canon(cls, raw: Path | str, *, follow_leaf: bool=True) -> str:
		text = FileUriCodec.strip_win_extended_prefix(str(raw))
		if 'nt' == os.name and text.startswith(('\\\\', '//')):
			res = text
		else:
			trimmed = cls.__trim_p(text)
			parent, leaf = os.path.split(trimmed) if trimmed and (not (2 == len(trimmed) and ':' == trimmed[1])) else ('', '')
			nl = leaf.split(':', 1)[0].rstrip(' .') if 'nt' == os.name and leaf else leaf
			tgt = os.path.join(parent, nl) if 'nt' == os.name and leaf != nl and nl else text
			if follow_leaf:
				res = os.path.join(cls.__cached_realpath(parent), leaf) if cls.__can_fast_leaf(trimmed, parent, leaf) and cls.__plain_kind(trimmed) in ('dir', 'missing', 'reg') else os.path.realpath(tgt)
			else:
				win_a = 'nt' == os.name and bool(leaf) and ('~' in leaf or leaf != nl)
				res = os.path.realpath(tgt) if (not nl) or nl in ('.', '..') or (win_a and cls.__plain_kind(tgt) in ('dir', 'reg')) else os.path.join(cls.__cached_realpath(parent or '.'), nl)
		return os.path.normcase(os.path.normpath(FileUriCodec.strip_win_extended_prefix(res)))
	# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
	# @used-by :meth:`HermeticTestFirewall.__audit()`
	@classmethod
	def __check_open(cls, frames: tuple[HermeticTestFirewall, ...], args: tuple[Any, ...]) -> None:
		path, mode, flags = (args[0] if args else None, args[1] if 1 < len(args) else None, args[2] if 2 < len(args) else None)
		if ((isinstance(mode, str) and any((c in mode for c in 'wax+'))) or (isinstance(flags, int) and (not isinstance(flags, bool)) and bool(flags & cls.__WRITE_FLAGS))) and (not (isinstance(path, int) and (not isinstance(path, bool)))):
			cls.__assert_path_allowed(frames, 'open', path, follow_leaf=True)
	# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
	# @used-by :meth:`HermeticTestFirewall.__audit()`
	@classmethod
	def __check_os_paths(cls, frames: tuple[HermeticTestFirewall, ...], event: str, args: tuple[Any, ...]) -> None:
		for p_idx, fd_idx, follow in cls.__OS_PATH_SPECS[event]:
			target = args[p_idx] if p_idx < len(args) else None
			if not (isinstance(target, int) and (not isinstance(target, bool))):
				cls.__assert_path_allowed(frames, event, target, dir_fd=args[fd_idx] if None is not fd_idx and fd_idx < len(args) else None, follow_leaf=follow)
		cls.__invalidate_rp(event, args)
	# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
	# @used-by :meth:`HermeticTestFirewall.__audit()`
	@classmethod
	def __check_sqlite_connect(cls, frames: tuple[HermeticTestFirewall, ...], args: tuple[Any, ...]) -> None:
		raw = os.fsdecode(args[0]) if args and isinstance(args[0], (str, bytes, os.PathLike)) else None
		if None is raw or (not cls.__sqlite_target_allowed(frames, raw, allow_ro_uri=True)):
			raise RuntimeError(f'HERMETIC_TEST_VIOLATION (sqlite3.connect): target outside allowed_roots: {args[:1]!r}')
	# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
	# @used-by :meth:`HermeticTestFirewall.__audit()`
	@classmethod
	def __check_sqlite_handle(cls, frames: tuple[HermeticTestFirewall, ...], args: tuple[Any, ...]) -> None:
		conn = args[0] if args else None
		if None is not conn and hasattr(conn, 'execute') and hasattr(conn, 'set_authorizer') and (not cls.__guard_sqlite_conn(conn, frames)):
			prev = sys.getprofile()
			# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
			# @used-by :meth:`HermeticTestFirewall.__check_sqlite_handle()`
			def _guard_once(frame: Any, ev: str, arg: Any) -> Any:
				done = True
				try:
					done = cls.__guard_sqlite_conn(conn, frames) or 'c_exception' == ev
				finally:
					if done:
						sys.setprofile(prev)
				return prev(frame, ev, arg) if None is not prev else None
			sys.setprofile(_guard_once)
	# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
	# @used-by :meth:`HermeticTestFirewall.__invalidate_rp()`
	@classmethod
	def __evict_dir(cls, args: tuple[Any, ...]) -> None:
		trimmed = cls.__trim_p(os.fsdecode(args[0])) if 1 <= len(args) and 'dir' == cls.__plain_kind(args[0]) and args[1:2] in ((), (None,), (-1,)) else ''
		if not (trimmed and cls.__can_fast_leaf(trimmed, *os.path.split(trimmed))):
			cls.__RP_CACHE.clear()
		elif cls.__RP_CACHE:
			dk, dv = (os.path.normcase(trimmed), cls.__canon(trimmed, follow_leaf=False))
			ex, px = ((dk, dv), (dk + os.sep, dv + os.sep))
			for k in [k for k, v in cls.__RP_CACHE.items() if os.path.normcase(k) in ex or os.path.normcase(v) in ex or os.path.normcase(k).startswith(px) or os.path.normcase(v).startswith(px)]:
				cls.__RP_CACHE.pop(k, None)
	# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
	# @used-by :meth:`HermeticTestFirewall.__check_sqlite_handle()`
	@classmethod
	def __guard_sqlite_conn(cls, conn: Any, frames: tuple[HermeticTestFirewall, ...]) -> bool:
		import sqlite3
		r, init_ok = (True, False)
		try:
			rows = conn.execute('PRAGMA database_list').fetchall()
			init_ok = True
			ro = any((bool(row[2]) and (not all((f.allows_path(cls.__canon(str(row[2]))) for f in frames))) for row in rows if 2 < len(row)))
			if ro:
				conn.execute('PRAGMA query_only = ON')
			# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
			# @used-by :meth:`HermeticTestFirewall.__guard_sqlite_conn()`
			def _authorize(action: int, arg1: Any, arg2: Any, _db: Any, _trig: Any) -> int:
				return sqlite3.SQLITE_DENY if (sqlite3.SQLITE_ATTACH == action and (not (isinstance(arg1, str) and cls.__sqlite_target_allowed(frames, arg1, allow_ro_uri=False)))) or (ro and sqlite3.SQLITE_PRAGMA == action and 'query_only' == str(arg1 or '').lower() and None is not arg2) else sqlite3.SQLITE_OK
			conn.set_authorizer(_authorize)
		except Exception as exc:
			if (not init_ok) and isinstance(exc, sqlite3.ProgrammingError):
				r = False
			else:
				conn.set_authorizer(lambda *_a: sqlite3.SQLITE_DENY)
		return r
	# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
	# @used-by :meth:`HermeticTestFirewall.__build_for_tests_dir()`
	# @used-by :meth:`HermeticTestFirewall.create_pytest_plugin()`
	# @used-by :meth:`HermeticTestFirewall.install_unittest_hook()`
	@classmethod
	def __harness_roots(cls) -> tuple[str, ...]:
		if None is cls.__HARNESS_ROOTS:
			try:
				from Df.Harness.lib.path_resolve import dfh_var_value
				cls.__HARNESS_ROOTS = tuple((v for k in ('HARNESS_CODE', 'HARNESS_META') if (v := str(dfh_var_value(k) or '').strip())))
			except Exception:
				cls.__HARNESS_ROOTS = tuple(cls.__repo_ancestors(Path(__file__).resolve().parents[4]))
		return cls.__HARNESS_ROOTS
	# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
	# @used-by :meth:`HermeticTestFirewall.__check_os_paths()`
	@classmethod
	def __invalidate_rp(cls, event: str, args: tuple[Any, ...]) -> None:
		if 'os.rmdir' == event:
			cls.__evict_dir(args)
		elif event in ('os.link', 'os.symlink') or ('os.remove' == event and (not (1 <= len(args) and cls.__plain_kind(args[0]) in ('missing', 'reg') and args[1:2] in ((), (None,), (-1,))))) or ('os.rename' == event and (not (2 <= len(args) and 'reg' == cls.__plain_kind(args[0]) and cls.__plain_kind(args[1]) in ('missing', 'reg') and args[2:3] in ((), (None,), (-1,)) and args[3:4] in ((), (None,), (-1,))))):
			cls.__RP_CACHE.clear()
	# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
	# @used-by :meth:`HermeticTestFirewall.__sqlite_target_allowed()`
	@staticmethod
	def __is_ro_sqlite_query(query: str) -> bool:
		pairs = [tuple((unquote(x) for x in seg.partition('='))) for seg in query.split('&') if seg]
		modes = [v for k, _, v in pairs if 'mode' == k]
		return (not any(((not eq) or '\x00' in k or '\x00' in v for k, eq, v in pairs))) and bool(modes) and all(('ro' == m for m in modes))
	# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
	# @used-by :meth:`HermeticTestFirewall.__canon()`
	# @used-by :meth:`HermeticTestFirewall.__evict_dir()`
	# @used-by :meth:`HermeticTestFirewall.__invalidate_rp()`
	# @used-by :meth:`HermeticTestFirewall.__walk_rp()`
	@staticmethod
	def __plain_kind(raw: Any) -> str:
		try:
			st = os.lstat(raw) if isinstance(raw, (str, bytes, os.PathLike)) else None
			r = '' if None is st or 0 != getattr(st, 'st_reparse_tag', 0) else ('reg' if stat.S_ISREG(st.st_mode) else ('dir' if stat.S_ISDIR(st.st_mode) else ''))
		except FileNotFoundError:
			r = 'missing'
		except OSError:
			r = ''
		return r
	# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
	# @used-by :meth:`HermeticTestFirewall.__build_for_tests_dir()`
	# @used-by :meth:`HermeticTestFirewall.__harness_roots()`
	@staticmethod
	def __repo_ancestors(repo: Path) -> list[str]:
		roots, dot_git = ([repo], repo / '.git')
		first = dot_git.read_text(encoding='utf-8', errors='replace').splitlines()[:1] if dot_git.is_file() else []
		if first and first[0].strip().startswith('gitdir:'):
			gdir = (repo / first[0].strip()[7:].strip()).resolve()
			cfile = gdir / 'commondir'
			roots.append(((gdir / cfile.read_text(encoding='utf-8').strip()).resolve() if cfile.is_file() else gdir).parent)
		tags = (('\u2c0f', '\u227b', '\u2655', '\u26ef'), ('\ua616', 'data', 'worktrees'))
		return [str(p) for c in roots for p in ((c, c.parents[3]) if 4 <= len(c.parts) and (tags[0] == c.parts[-4:] or tags[1] == c.parts[-4:-1]) else (c,))]
	# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
	# @used-by :meth:`HermeticTestFirewall.__check_sqlite_connect()`
	# @used-by :meth:`HermeticTestFirewall.__guard_sqlite_conn()`
	@classmethod
	def __sqlite_target_allowed(cls, frames: tuple[HermeticTestFirewall, ...], raw: str, *, allow_ro_uri: bool) -> bool:
		if any((c in raw for c in '\x00\t\r\n')):
			r = False
		elif '' == raw or ':memory:' == raw:
			r = True
		elif not raw.startswith('file:'):
			r = all((f.allows_path(cls.__canon(raw)) for f in frames))
		else:
			parsed = urlsplit(raw)
			host, decoded = (unquote(parsed.netloc), FileUriCodec.decode_file_uri(raw))
			is_ro = allow_ro_uri and raw.startswith('file:/') and ('' == host or 'localhost' == host.casefold()) and cls.__is_ro_sqlite_query(parsed.query)
			r = (not ('\x00' in host or '\x00' in decoded)) and (is_ro or all((f.allows_path(cls.__canon(decoded)) for f in frames)))
		return r
	# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
	# @used-by :meth:`HermeticTestFirewall.__cached_realpath()`
	# @used-by :meth:`HermeticTestFirewall.__canon()`
	# @used-by :meth:`HermeticTestFirewall.__evict_dir()`
	# @used-by :meth:`HermeticTestFirewall.__walk_rp()`
	@staticmethod
	def __trim_p(path: str) -> str:
		t = path.rstrip('\\/')
		return t + os.sep if t != path and 2 == len(t) and ':' == t[1] else t or path
	# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
	# @used-by :meth:`HermeticTestFirewall.__cached_realpath()`
	@classmethod
	def __walk_rp(cls, raw_parent: str) -> str | None:
		cur, tail, hit = (cls.__trim_p(raw_parent), [], None)
		while cur and 16 > len(tail) and None is (hit := cls.__RP_CACHE.get(cur)):
			parent, leaf = os.path.split(cur)
			if (kind := cls.__plain_kind(cur) if cls.__can_fast_leaf(cur, parent, leaf) else '') not in ('dir', 'missing'):
				break
			tail.append((cur, leaf, 'dir' == kind))
			cur = cls.__trim_p(parent)
		for key, leaf, is_d in reversed(tail) if None is not hit else ():
			hit = os.path.join(hit, leaf)
			if is_d and 1024 > len(cls.__RP_CACHE):
				cls.__RP_CACHE[key] = hit
		return hit
	# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
	# @used-by :meth:`HermeticTestFirewall.install_unittest_hook()`
	@classmethod
	def __wrap_unittest_run(cls, orig: Any) -> Any:
		# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
		# @used-by :meth:`HermeticTestFirewall.__wrap_unittest_run()`
		def _hermetic_run(self_obj: Any, *args: Any, **kwargs: Any) -> Any:
			cur = cls.__UNITTEST_TESTS_DIR
			# 2026-12-31
			# "Unify unrestricted CLI policy across Git hooks, shim, and test firewall":
			# https://github.com/dmitry-ai/harness/issues/1487
			fw = None if None is cur or HermeticFirewallPolicyGate.is_unrestricted_cli(cur, is_armed=bool(cls.__STACK)) else cls.for_tests_dir(cur)
			with nullcontext() if None is fw or (cls.__STACK and cls.__STACK[-1] is fw) else fw:
				return orig(self_obj, *args, **kwargs)
		_hermetic_run._df_hermetic_wrapped = True
		return _hermetic_run
	# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
	# @used-by :func:`conftest.pytest_configure()`
	# @used-by tests/101–120/117.py::T117::_probe_fw_armed
	# @used-by tests/1–20/18.py::T18::t10
	@classmethod
	def create_pytest_plugin(cls, tests_dir: Path | str) -> Any:
		t_dir = Path(tests_dir).resolve()
		cls.__harness_roots()
		# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
		# @used-by :meth:`HermeticTestFirewall.create_pytest_plugin()`
		# @used-by pytest
		def pytest_runtest_protocol(self_pl: Any, item: Any, nextitem: Any) -> Iterator[None]:
			# 2026-12-31
			# "Unify unrestricted CLI policy across Git hooks, shim, and test firewall":
			# https://github.com/dmitry-ai/harness/issues/1487
			with nullcontext() if HermeticFirewallPolicyGate.is_unrestricted_cli(t_dir, is_armed=bool(cls.__STACK)) else cls.for_tests_dir(t_dir):
				yield
		pt = sys.modules.get('pytest')
		return type('_HermeticPytestPlugin', (), {'pytest_runtest_protocol': pt.hookimpl(hookwrapper=True)(pytest_runtest_protocol) if None is not pt else pytest_runtest_protocol})()
	# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
	# @used-by :meth:`HermeticTestFirewall.__wrap_unittest_run()`
	# @used-by :meth:`HermeticTestFirewall.create_pytest_plugin()`
	# @used-by tests/1–20/18.py::T18::t15
	# @used-by tests/1–20/18.py::T18::t9
	@classmethod
	def for_tests_dir(cls, tests_dir: Path | str | None=None) -> HermeticTestFirewall:
		t_raw = '' if None is tests_dir else (os.fspath(tests_dir) if os.path.isabs(os.fspath(tests_dir)) else str(Path(tests_dir).resolve()))
		env_vals = (tempfile.gettempdir(), *tuple((str(os.environ.get(k) or '').strip() for k in cls.__ENV_KEYS)))
		key, use = ((t_raw, env_vals), os.path.realpath is cls.__ORIG_REALPATH)
		if None is (r := cls.__FW_CACHE.get(key) if use else None):
			r = cls.__build_for_tests_dir(t_raw, env_vals)
			if use:
				cls.__FW_CACHE = {key: r} if 32 <= len(cls.__FW_CACHE) else {**cls.__FW_CACHE, key: r}
		return r
	# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
	# @used-by :func:`conftest.configure_test_environment()`
	# @used-by :meth:`HermeticTestFirewall.unittest_scope()`
	@classmethod
	def install_unittest_hook(cls, tests_dir: Path | str) -> None:
		cls.__harness_roots()
		if 0 == cls.__UNITTEST_SCOPE_DEPTH:
			cls.__UNITTEST_TESTS_DIR = Path(tests_dir).resolve()
		for owner in (unittest.TestCase, unittest.TestSuite):
			if not getattr(owner.run, '_df_hermetic_wrapped', False):
				owner.run = cls.__wrap_unittest_run(owner.run)
	# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
	# @used-by tests/101–120/117.py::T117::_probe_fw_armed
	# @used-by tests/101–120/117.py::T117::t9
	# @used-by tests/1–20/18.py::T18::t10
	# @used-by tests/1–20/18.py::T18::t11
	# @used-by tests/1–20/18.py::T18::t2
	@classmethod
	def is_armed(cls) -> bool:
		return bool(cls.__STACK)
	# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
	# @used-by tests/101–120/117.py::T117::t11
	# @used-by tests/101–120/117.py::T117::t8
	# @used-by tests/101–120/117.py::T117::t9
	# @used-by tests/1–20/18.py::T18::t10
	# @used-by tests/1–20/18.py::T18::t11
	# @used-by tests/1–20/18.py::T18::t12
	# @used-by tests/1–20/18.py::T18::t13
	# @used-by tests/1–20/18.py::T18::t14
	# @used-by tests/1–20/18.py::T18::t15
	# @used-by tests/1–20/18.py::T18::t16
	# @used-by tests/1–20/18.py::T18::t2
	# @used-by tests/1–20/18.py::T18::t3
	# @used-by tests/1–20/18.py::T18::t4
	# @used-by tests/1–20/18.py::T18::t5
	# @used-by tests/1–20/18.py::T18::t6
	# @used-by tests/1–20/18.py::T18::t7
	# @used-by tests/1–20/18.py::T18::t8
	# @used-by tests/1–20/18.py::T18::t9
	@classmethod
	@contextmanager
	def suspended(cls) -> Iterator[None]:
		saved, prev_dwb = (list(cls.__STACK), sys.dont_write_bytecode)
		cls.__STACK.clear()
		cls.__RP_CACHE.clear()
		try:
			yield
		finally:
			cls.__RP_CACHE.clear()
			cls.__STACK[:], sys.dont_write_bytecode = (saved, prev_dwb)
	# 2026-12-26 "Implement reversible HermeticTestFirewall for pytest and unittest": https://github.com/dmitry-ai/harness/issues/962
	# @used-by :meth:`Df.Harness.TestRunner.UnittestDurationRunner.UnittestDurationRunner.run_module()`
	# @used-by :meth:`Df.Harness.TestRunner.UnittestDurationRunner.UnittestDurationRunner.run_nodeids()`
	# @used-by tests/101–120/117.py::T117::t9
	@classmethod
	@contextmanager
	def unittest_scope(cls, tests_dir: Path | str) -> Iterator[None]:
		prev = cls.__UNITTEST_TESTS_DIR
		cls.install_unittest_hook(tests_dir)
		cls.__UNITTEST_TESTS_DIR, cls.__UNITTEST_SCOPE_DEPTH = (Path(tests_dir).resolve(), cls.__UNITTEST_SCOPE_DEPTH + 1)
		try:
			yield
		finally:
			cls.__UNITTEST_TESTS_DIR, cls.__UNITTEST_SCOPE_DEPTH = (prev, cls.__UNITTEST_SCOPE_DEPTH - 1)