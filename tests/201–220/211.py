# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from contextlib import redirect_stderr
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Core.Git.SystemGitResolver import SystemGitResolver
from Df.Harness.Cli.GitShim import GitShim
from Df.Harness.Git.WorktreeLockFinder import WorktreeLockFinder
from Df.Harness.Git.WorktreeRemovalGuard import WorktreeRemovalGuard
import atexit
import io
import os
import shutil
import tempfile
import unittest
# 2026-12-31
# "Route agent git worktree remove through WorktreeRemovalGuard in GitShim":
# https://github.com/dmitry-ai/harness/issues/1500
class T211(unittest.TestCase):
	_TMP = Path(tempfile.mkdtemp(prefix='df_t211_')).resolve()
	atexit.register(shutil.rmtree, _TMP, True)
	# 2026-12-31
	# "Route agent git worktree remove through WorktreeRemovalGuard in GitShim":
	# https://github.com/dmitry-ai/harness/issues/1500
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		repo, wt = self._make_worktree('t1')
		seen: list[tuple[str, ...]] = []
		# @used-by :meth:`T211.t1()`
		def _fake_git(_repo: Path, *args: str):
			seen.append(args)
			return SimpleNamespace(returncode=1, stdout='', stderr='busy')
		for force in (False, True, 2, 3):
			WorktreeRemovalGuard(repo, wt, force=force, git_exec_fn=_fake_git, lock_finder_fn=lambda _p: []).remove()
		self.assertEqual([
			('worktree', 'remove', str(wt)),
			('worktree', 'remove', '--force', str(wt)),
			('worktree', 'remove', '--force', '--force', str(wt)),
			('worktree', 'remove', '--force', '--force', str(wt)),
		], seen)
	# 2026-12-31
	# "Route agent git worktree remove through WorktreeRemovalGuard in GitShim":
	# https://github.com/dmitry-ai/harness/issues/1500
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		repo, wt = self._make_worktree('t2_ok')
		err = io.StringIO()
		# @used-by :meth:`T211.t2()`
		def _rm_ok(_cmd, **_kw):
			shutil.rmtree(wt)
			return SimpleNamespace(returncode=0, stdout='', stderr='')
		with patch('Df.Harness.Cli.GitShim.is_agent_git_context', return_value=True), patch('Df.Harness.Cli.GitShim.cleanup_stale_credential_locks'), patch.object(SystemGitResolver, 'resolve', return_value='C:/git/git.exe'), patch('Df.Harness.Cli.GitShim.subprocess.run', side_effect=_rm_ok) as run_m, redirect_stderr(err):
			rc = GitShim(['-C', str(repo), 'worktree', 'remove', '-f', '-f', str(wt)], mode='main', cwd=repo).run()
		self.assertEqual((0, ''), (rc, err.getvalue()))
		self.assertEqual(['C:/git/git.exe', '--no-optional-locks', '-C', str(repo), 'worktree', 'remove', '--force', '--force', str(wt)], run_m.call_args.args[0])
	# 2026-12-31
	# "Route agent git worktree remove through WorktreeRemovalGuard in GitShim":
	# https://github.com/dmitry-ai/harness/issues/1500
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		repo, wt = self._make_worktree('t3_fail')
		err = io.StringIO()
		fail_proc = SimpleNamespace(returncode=128, stdout='', stderr='fatal: failed to delete')
		with patch('Df.Harness.Cli.GitShim.is_agent_git_context', return_value=True), patch('Df.Harness.Cli.GitShim.cleanup_stale_credential_locks'), patch.object(SystemGitResolver, 'resolve', return_value='C:/git/git.exe'), patch('Df.Harness.Cli.GitShim.subprocess.run', return_value=fail_proc), patch.object(WorktreeLockFinder, 'find', return_value=[{'name': 'python.exe', 'pid': 4242}]), redirect_stderr(err):
			rc = GitShim(['-C', str(repo), 'worktree', 'remove', str(wt)], mode='main', cwd=repo).run()
		self.assertEqual(128, rc)
		self.assertIn('python.exe(PID 4242)', err.getvalue())
	# 2026-12-31
	# "Route agent git worktree remove through WorktreeRemovalGuard in GitShim":
	# https://github.com/dmitry-ai/harness/issues/1500
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		repo, wt = self._make_worktree('t4_human')
		err = io.StringIO()
		with patch('Df.Harness.Cli.GitShim.is_agent_git_context', return_value=False), patch('Df.Harness.Cli.GitShim.cleanup_stale_credential_locks'), patch.object(SystemGitResolver, 'resolve', return_value='C:/git/git.exe'), patch.object(WorktreeRemovalGuard, 'remove', side_effect=AssertionError('must not run')), patch('Df.Harness.Cli.GitShim.subprocess.run', return_value=SimpleNamespace(returncode=0)) as run_m, redirect_stderr(err):
			rc = GitShim(['-C', str(repo), 'worktree', 'remove', str(wt)], mode='main', cwd=repo).run()
		self.assertEqual((0, ''), (rc, err.getvalue()))
		self.assertEqual(['C:/git/git.exe', '-C', str(repo), 'worktree', 'remove', str(wt)], run_m.call_args.args[0])
	# 2026-12-31
	# "Route agent git worktree remove through WorktreeRemovalGuard in GitShim":
	# https://github.com/dmitry-ai/harness/issues/1500
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		repo, wt = self._make_worktree('t5_pass')
		plain = self._TMP / 't5_plain'
		plain.mkdir(parents=True, exist_ok=True)
		cases = (
			['-C', str(repo), 'worktree', 'remove', str(plain)],
			['-C', str(repo), 'worktree', 'remove', str(repo)],
			['-C', str(repo), 'worktree', 'remove', '--help'],
			['-C', str(repo), 'worktree', 'remove', '--unknown', str(wt)],
			['--git-dir', str(repo / '.git'), 'worktree', 'remove', str(wt)],
		)
		with patch('Df.Harness.Cli.GitShim.is_agent_git_context', return_value=True), patch('Df.Harness.Cli.GitShim.cleanup_stale_credential_locks'), patch.object(SystemGitResolver, 'resolve', return_value='C:/git/git.exe'), patch.object(WorktreeRemovalGuard, 'remove', side_effect=AssertionError('must not guard')), patch('Df.Harness.Cli.GitShim.subprocess.run', return_value=SimpleNamespace(returncode=0)) as run_m:
			for argv in cases:
				self.assertEqual(0, GitShim(argv, mode='main', cwd=repo).run())
		self.assertEqual(len(cases), run_m.call_count)
	# 2026-12-31
	# "Route agent git worktree remove through WorktreeRemovalGuard in GitShim":
	# https://github.com/dmitry-ai/harness/issues/1500
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		repo, wt = self._make_worktree('t6_timeout')
		err = io.StringIO()
		with patch('Df.Harness.Cli.GitShim.is_agent_git_context', return_value=True), patch('Df.Harness.Cli.GitShim.cleanup_stale_credential_locks'), patch.object(SystemGitResolver, 'resolve', return_value='C:/git/git.exe'), patch('Df.Harness.Cli.GitShim.subprocess.run', side_effect=TimeoutError('timed out')), patch.object(WorktreeLockFinder, 'find', return_value=[{'name': 'code.exe', 'pid': 77}]), redirect_stderr(err):
			rc = GitShim(['-C', str(repo), 'worktree', 'remove', '-ff', str(wt)], mode='main', cwd=repo).run()
		self.assertEqual(124, rc)
		self.assertIn('timed out', err.getvalue())
		self.assertIn('code.exe(PID 77)', err.getvalue())
	# 2026-12-31
	# "Route agent git worktree remove through WorktreeRemovalGuard in GitShim":
	# https://github.com/dmitry-ai/harness/issues/1500
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		repo, wt = self._make_worktree('t7_reentry')
		seen_env: list[str | None] = []
		# @used-by :meth:`T211.t7()`
		def _fake_git(_repo: Path, *_args: str):
			seen_env.append(os.environ.get(WorktreeRemovalGuard.GUARD_ACTIVE_ENV))
			return SimpleNamespace(returncode=1, stdout='', stderr='busy')
		with patch.dict(os.environ, {}, clear=False):
			os.environ.pop(WorktreeRemovalGuard.GUARD_ACTIVE_ENV, None)
			WorktreeRemovalGuard(repo, wt, force=1, git_exec_fn=_fake_git, lock_finder_fn=lambda _p: []).remove()
			self.assertEqual(['1'], seen_env)
			self.assertNotIn(WorktreeRemovalGuard.GUARD_ACTIVE_ENV, os.environ)
			os.environ[WorktreeRemovalGuard.GUARD_ACTIVE_ENV] = '1'
			with patch('Df.Harness.Cli.GitShim.is_agent_git_context', return_value=True), patch('Df.Harness.Cli.GitShim.cleanup_stale_credential_locks'), patch.object(SystemGitResolver, 'resolve', return_value='C:/git/git.exe'), patch.object(WorktreeRemovalGuard, 'remove', side_effect=AssertionError('nested guard')), patch('Df.Harness.Cli.GitShim.subprocess.run', return_value=SimpleNamespace(returncode=0)) as run_m:
				self.assertEqual(0, GitShim(['-C', str(repo), 'worktree', 'remove', str(wt)], mode='main', cwd=repo).run())
		self.assertEqual(1, run_m.call_count)
	# 2026-12-31
	# "Route agent git worktree remove through WorktreeRemovalGuard in GitShim":
	# https://github.com/dmitry-ai/harness/issues/1500
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		repo, wt = self._make_worktree('t8_posix')
		posix_repo = f'/cygdrive/{repo.drive[0].lower()}{repo.as_posix()[2:]}'
		# @used-by :meth:`T211.t8()`
		def _rm_ok(_cmd, **_kw):
			shutil.rmtree(wt)
			return SimpleNamespace(returncode=0, stdout='', stderr='')
		with patch('Df.Harness.Cli.GitShim.is_agent_git_context', return_value=True), patch('Df.Harness.Cli.GitShim.cleanup_stale_credential_locks'), patch.object(SystemGitResolver, 'resolve', return_value='C:/git/git.exe'), patch('Df.Harness.Cli.GitShim.subprocess.run', side_effect=_rm_ok) as run_m:
			rc = GitShim([f'-C{posix_repo}', 'worktree', 'remove', '../wt'], mode='main', cwd=self._TMP).run()
		self.assertEqual(0, rc)
		self.assertEqual(['C:/git/git.exe', '--no-optional-locks', '-C', str(repo), 'worktree', 'remove', str(wt)], run_m.call_args.args[0])
	# 2026-12-31
	# "Route agent git worktree remove through WorktreeRemovalGuard in GitShim":
	# https://github.com/dmitry-ai/harness/issues/1500
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		_repo, wt = self._make_worktree('t9_cwd_err')
		with patch('Df.Harness.Cli.GitShim.is_agent_git_context', return_value=True), patch('Df.Harness.Cli.GitShim.cleanup_stale_credential_locks'), patch.object(SystemGitResolver, 'resolve', return_value='C:/git/git.exe'), patch.object(Path, 'cwd', side_effect=OSError('gone')), patch.object(WorktreeRemovalGuard, 'remove', side_effect=AssertionError('must passthrough')), patch('Df.Harness.Cli.GitShim.subprocess.run', return_value=SimpleNamespace(returncode=0)) as run_m:
			self.assertEqual(0, GitShim(['worktree', 'remove', str(wt)], mode='main').run())
		self.assertEqual(1, run_m.call_count)
	# 2026-12-31
	# "Route agent git worktree remove through WorktreeRemovalGuard in GitShim":
	# https://github.com/dmitry-ai/harness/issues/1500
	# @used-by :meth:`T211.t1()`
	# @used-by :meth:`T211.t2()`
	# @used-by :meth:`T211.t3()`
	# @used-by :meth:`T211.t4()`
	# @used-by :meth:`T211.t5()`
	# @used-by :meth:`T211.t6()`
	# @used-by :meth:`T211.t7()`
	# @used-by :meth:`T211.t8()`
	# @used-by :meth:`T211.t9()`
	@classmethod
	def _make_worktree(cls, name: str) -> tuple[Path, Path]:
		base = cls._TMP / name
		repo, wt = (base / 'repo', base / 'wt')
		(repo / '.git/worktrees/wt').mkdir(parents=True, exist_ok=True)
		wt.mkdir(parents=True, exist_ok=True)
		(wt / '.git').write_text(f"gitdir: {(repo / '.git/worktrees/wt').as_posix()}\n", encoding='utf-8')
		return (repo, wt)
