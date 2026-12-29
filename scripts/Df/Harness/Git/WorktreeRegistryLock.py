# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.lib.storage import dfh_locked
import os
# 2026-12-29
# "Serialize git worktree registry mutations with WorktreeRegistryLock":
# https://github.com/dmitry-ai/harness/issues/1267
class WorktreeRegistryLock:
	DEFAULT_TIMEOUT = 30.0
	LOCK_FILENAME = 'harness-worktree-registry.lock'
	_HELD_LOCKS: ContextVar[tuple[str, ...]] = ContextVar('dfh_held_worktree_registry_locks', default=())
	# 2026-12-29
	# "Serialize git worktree registry mutations with WorktreeRegistryLock":
	# https://github.com/dmitry-ai/harness/issues/1267
	# @used-by :meth:`Df.Harness.Git.WorktreeCleaner.WorktreeCleaner.__remove_locked()`
	# @used-by :meth:`Df.Harness.Git.WorktreeCreator.WorktreeCreator.__create_and_lock()`
	# @used-by tests/41–60/55.py::T55::t11
	def __init__(self, repo: Path | str, *, timeout: float=DEFAULT_TIMEOUT, lock_fn: Callable[..., object] | None=None) -> None:
		self.__repo = Path(repo).resolve()
		self.__timeout = max(0.01, float(timeout))
		self.__lock_fn = dfh_locked if None is lock_fn else lock_fn
	# 2026-12-29
	# "Serialize git worktree registry mutations with WorktreeRegistryLock":
	# https://github.com/dmitry-ai/harness/issues/1267
	# @used-by :meth:`Df.Harness.Git.WorktreeCleaner.WorktreeCleaner.__remove_locked()`
	# @used-by :meth:`Df.Harness.Git.WorktreeCreator.WorktreeCreator.__create_and_lock()`
	# @used-by tests/41–60/55.py::T55::t11
	@contextmanager
	def hold(self) -> Iterator[Path]:
		lpath = self.lock_path()
		key, held = (lpath.as_posix().casefold(), WorktreeRegistryLock._HELD_LOCKS.get())
		if key in held:
			yield lpath
		else:
			tok = WorktreeRegistryLock._HELD_LOCKS.set(held + (key,))
			try:
				with self.__lock_fn(lpath, timeout=self.__timeout):
					yield lpath
			finally:
				WorktreeRegistryLock._HELD_LOCKS.reset(tok)
	# 2026-12-29
	# "Serialize git worktree registry mutations with WorktreeRegistryLock":
	# https://github.com/dmitry-ai/harness/issues/1267
	# @used-by :meth:`WorktreeRegistryLock.hold()`
	# @used-by tests/41–60/55.py::T55::t11
	def lock_path(self) -> Path:
		main_repo = RepoGate(self.__repo).main_repo()
		return (WorktreeRegistryLock.__resolve_git_common_dir(main_repo) / WorktreeRegistryLock.LOCK_FILENAME).resolve()
	# 2026-12-29
	# "Serialize git worktree registry mutations with WorktreeRegistryLock":
	# https://github.com/dmitry-ai/harness/issues/1267
	# @used-by :meth:`WorktreeRegistryLock.__normalize_git_path()`
	@staticmethod
	def __drive_prefix(parts: list[str]) -> tuple[str, list[str]] | None:
		r: tuple[str, list[str]] | None = None
		if 3 <= len(parts) and parts[1].lower() in ('cygdrive', 'mnt'):
			r = (parts[2], parts[3:])
		elif 'nt' == os.name and 2 <= len(parts):
			r = (parts[1], parts[2:])
		return r
	# 2026-12-29
	# "Serialize git worktree registry mutations with WorktreeRegistryLock":
	# https://github.com/dmitry-ai/harness/issues/1267
	# @used-by :meth:`WorktreeRegistryLock.__resolve_git_common_dir()`
	@staticmethod
	def __follow_commondir(gitdir: Path) -> Path:
		raw = WorktreeRegistryLock.__read_text_line(gitdir / 'commondir')
		cand = WorktreeRegistryLock.__normalize_git_path(raw) if raw else None
		return (cand if cand.is_absolute() else (gitdir / cand).resolve()) if None is not cand else gitdir
	# 2026-12-29
	# "Serialize git worktree registry mutations with WorktreeRegistryLock":
	# https://github.com/dmitry-ai/harness/issues/1267
	# @used-by :meth:`WorktreeRegistryLock.__follow_commondir()`
	# @used-by :meth:`WorktreeRegistryLock.__resolve_git_common_dir()`
	# @used-by tests/41–60/55.py::T55::t11
	@staticmethod
	def __normalize_git_path(raw: str) -> Path:
		clean = raw.strip('\r\n').replace('\\', '/')
		pair = WorktreeRegistryLock.__drive_prefix(clean.split('/')) if clean.startswith('/') else None
		return Path(f"{pair[0].upper()}:/{'/'.join(pair[1])}") if None is not pair and 1 == len(pair[0]) and pair[0].isalpha() else Path(raw.strip('\r\n'))
	# 2026-12-29
	# "Serialize git worktree registry mutations with WorktreeRegistryLock":
	# https://github.com/dmitry-ai/harness/issues/1267
	# @used-by :meth:`WorktreeRegistryLock.__follow_commondir()`
	# @used-by :meth:`WorktreeRegistryLock.__resolve_git_common_dir()`
	@staticmethod
	def __read_text_line(path: Path) -> str:
		r = ''
		if path.is_file():
			try:
				r = path.read_text(encoding='utf-8', errors='replace').strip()
			except OSError:
				r = ''
		return r
	# 2026-12-29
	# "Serialize git worktree registry mutations with WorktreeRegistryLock":
	# https://github.com/dmitry-ai/harness/issues/1267
	# @used-by :meth:`WorktreeRegistryLock.lock_path()`
	@staticmethod
	def __resolve_git_common_dir(main_repo: Path) -> Path:
		dot = main_repo / '.git'
		raw = WorktreeRegistryLock.__read_text_line(dot)
		if not raw.lower().startswith('gitdir:'):
			r = main_repo if (not dot.exists()) and (main_repo / 'HEAD').is_file() and (main_repo / 'objects').is_dir() else dot
		else:
			cand = WorktreeRegistryLock.__normalize_git_path(raw.split(':', 1)[1].strip())
			r = WorktreeRegistryLock.__follow_commondir(cand if cand.is_absolute() else (main_repo / cand).resolve())
		return r