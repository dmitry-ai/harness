# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Sequence
from pathlib import Path
from Df.Core.Git.SystemGitResolver import SystemGitResolver
import os
import subprocess
import tempfile
_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
# 2026-12-30
# "Flush Git working-tree files after merges and checkouts via WorktreeFsyncer":
# https://github.com/dmitry-ai/harness/issues/1427
class WorktreeFsyncer:
	# 2026-12-30
	# "Configure global Git core.fsync durability settings during host install-global":
	# https://github.com/dmitry-ai/harness/issues/1430
	GLOBAL_FSYNC_SETTINGS: tuple[tuple[str, str], ...] = (('core.fsync', 'all'), ('core.fsyncMethod', 'fsync'))
	# 2026-12-30
	# "Configure global Git core.fsync durability settings during host install-global":
	# https://github.com/dmitry-ai/harness/issues/1430
	# @used-by :meth:`WorktreeFsyncer.__sync_global_key()`
	# @used-by :meth:`WorktreeFsyncer.__write_global_key()`
	@staticmethod
	def __git_global_config(args: Sequence[str]) -> tuple[int, str, str]:
		git_bin = SystemGitResolver.resolve() or 'git'
		try:
			proc = subprocess.run([git_bin, 'config', '--global', *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=15, check=False, creationflags=_NO_WINDOW)
			r = (proc.returncode, (proc.stdout or '').strip(), (proc.stderr or '').strip())
		except (OSError, subprocess.SubprocessError) as exc:
			r = (-1, '', str(exc))
		return r
	# 2026-12-30
	# "Flush Git working-tree files after merges and checkouts via WorktreeFsyncer":
	# https://github.com/dmitry-ai/harness/issues/1427
	# @used-by :meth:`WorktreeFsyncer.fsync_post_hook()`
	@staticmethod
	def __is_valid_ref(ref: str) -> bool:
		txt = str(ref or '').strip()
		return bool(txt) and (not set(txt) <= {'0'})
	# 2026-12-30
	# "Flush Git working-tree files after merges and checkouts via WorktreeFsyncer":
	# https://github.com/dmitry-ai/harness/issues/1427
	# @used-by :meth:`WorktreeFsyncer.fsync_file()`
	@staticmethod
	def __should_skip_fsync(path: Path) -> bool:
		r = False
		if '1' == os.environ.get('HARNESS_TEST_NO_FSYNC'):
			try:
				r = path.resolve().is_relative_to(Path(tempfile.gettempdir()).resolve())
			except (OSError, ValueError):
				r = False
		return r
	# 2026-12-30
	# "Configure global Git core.fsync durability settings during host install-global":
	# https://github.com/dmitry-ai/harness/issues/1430
	# @used-by :meth:`WorktreeFsyncer.ensure_global_git_fsync()`
	@classmethod
	def __sync_global_key(cls, key: str, expected: str, *, check: bool) -> tuple[bool, str, dict | None]:
		rc, cur, err = cls.__git_global_config(('--get', key))
		if 0 == rc and expected.lower() == cur.lower():
			r = (False, cur, None)
		elif rc not in (0, 1):
			detail = err if err else str(rc)
			r = (False, '', {'file': '~/.gitconfig', 'message': f'Failed to read global Git config {key}: {detail}'})
		elif check:
			shown = cur if cur else '<unset>'
			r = (False, cur, {'file': '~/.gitconfig', 'message': f'Global Git config {key} is {shown!r}; expected {expected!r}'})
		else:
			r = cls.__write_global_key(key, expected, cur)
		return r
	# 2026-12-30
	# "Configure global Git core.fsync durability settings during host install-global":
	# https://github.com/dmitry-ai/harness/issues/1430
	# @used-by :meth:`WorktreeFsyncer.__sync_global_key()`
	@classmethod
	def __write_global_key(cls, key: str, expected: str, cur: str) -> tuple[bool, str, dict | None]:
		wrc, _wout, werr = cls.__git_global_config(('--replace-all', key, expected))
		detail = werr if werr else str(wrc)
		return (False, cur, {'file': '~/.gitconfig', 'message': f'Failed to set global Git config {key}={expected}: {detail}'}) if 0 != wrc else (True, expected, None)
	# 2026-12-30
	# "Flush Git working-tree files after merges and checkouts via WorktreeFsyncer":
	# https://github.com/dmitry-ai/harness/issues/1427
	# @used-by :meth:`WorktreeFsyncer.fsync_diff_range()`
	# @used-by tests/181–200/192.py::T192::t7
	@staticmethod
	def _git_diff_names(repo: Path, old_ref: str, new_ref: str) -> bytes:
		env = {**os.environ, 'GIT_OPTIONAL_LOCKS': '0'}
		git_bin = SystemGitResolver.resolve() or 'git'
		try:
			proc = subprocess.run([git_bin, '--no-optional-locks', '-C', str(repo), 'diff', '--name-only', '--diff-filter=ACMR', '-z', old_ref, new_ref], stdin=subprocess.DEVNULL, capture_output=True, env=env, timeout=30, check=False, creationflags=_NO_WINDOW)
			r = proc.stdout if 0 == proc.returncode else b''
		except (OSError, subprocess.SubprocessError):
			r = b''
		return r
	# 2026-12-30
	# "Configure global Git core.fsync durability settings during host install-global":
	# https://github.com/dmitry-ai/harness/issues/1430
	# @used-by :func:`agent_tools.git_ignore._sync_global_git_fsync()`
	# @used-by tests/181–200/192.py::T192::t10
	# @used-by tests/181–200/192.py::T192::t11
	# @used-by tests/181–200/192.py::T192::t8
	@classmethod
	def ensure_global_git_fsync(cls, *, check: bool=False) -> dict:
		changed = False
		issues: list[str] = []
		settings: dict[str, str] = {}
		for key, expected in cls.GLOBAL_FSYNC_SETTINGS:
			did_change, val, err = cls.__sync_global_key(key, expected, check=check)
			changed = changed or did_change
			if val:
				settings[key] = val
			if err:
				issues.append(err)
		return {'changed': changed, 'issues': issues, 'settings': settings, 'skipped': False, 'valid': not issues}
	# 2026-12-30
	# "Flush Git working-tree files after merges and checkouts via WorktreeFsyncer":
	# https://github.com/dmitry-ai/harness/issues/1427
	# @used-by :meth:`Df.Harness.Git.WorktreeMerger.WorktreeMerger.__merge_with_lease_token()`
	# @used-by :meth:`WorktreeFsyncer.fsync_post_hook()`
	# @used-by tests/181–200/192.py::T192::t2
	@classmethod
	def fsync_diff_range(cls, repo: Path, old_ref: str, new_ref: str) -> int:
		base = Path(repo).resolve()
		raw = cls._git_diff_names(base, old_ref, new_ref)
		count = 0
		for token in raw.split(b'\x00'):
			if token:
				rel = token.decode('utf-8', errors='surrogateescape')
				cand = (base / rel).resolve()
				if cand.is_relative_to(base) and cand.is_file() and (not cand.is_symlink()) and cls.fsync_file(cand):
					count += 1
		return count
	# 2026-12-30
	# "Flush Git working-tree files after merges and checkouts via WorktreeFsyncer":
	# https://github.com/dmitry-ai/harness/issues/1427
	# @used-by :meth:`Df.Harness.Git.MainGeneratedManifestCleaner.MainGeneratedManifestCleaner.clean_dirty_generated()`
	# @used-by :meth:`WorktreeFsyncer.fsync_diff_range()`
	# @used-by tests/181–200/192.py::T192::t1
	@classmethod
	def fsync_file(cls, path: Path | str) -> bool:
		p = Path(path)
		if (not p.is_file()) or p.is_symlink():
			r = False
		elif cls.__should_skip_fsync(p):
			r = True
		else:
			flags = (os.O_RDWR if 'nt' == os.name else os.O_RDONLY) | getattr(os, 'O_BINARY', 0)
			try:
				fd = os.open(str(p), flags)
				try:
					os.fsync(fd)
					r = True
				finally:
					os.close(fd)
			except OSError:
				r = False
		return r
	# 2026-12-30
	# "Flush Git working-tree files after merges and checkouts via WorktreeFsyncer":
	# https://github.com/dmitry-ai/harness/issues/1427
	# @used-by :meth:`Df.Harness.Git.HookRunner.HookRunner.__run_post_sync()`
	# @used-by tests/181–200/192.py::T192::t3
	@classmethod
	def fsync_post_hook(cls, repo: Path, hook_name: str, argv: Sequence[str]=()) -> int:
		if 'post-merge' == hook_name:
			r = cls.fsync_diff_range(repo, 'ORIG_HEAD', 'HEAD')
		elif 'post-checkout' == hook_name and 3 <= len(argv) and '1' == str(argv[2]).strip() and cls.__is_valid_ref(argv[0]) and cls.__is_valid_ref(argv[1]):
			r = cls.fsync_diff_range(repo, str(argv[0]).strip(), str(argv[1]).strip())
		else:
			r = 0
		return r