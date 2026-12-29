# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from Df.Harness.Git.RepoGate import RepoGate
# 2026-12-29
# "Serialize git worktree registry mutations with WorktreeRegistryLock":
# https://github.com/dmitry-ai/harness/issues/1267
from Df.Harness.Git.WorktreeRegistryLock import WorktreeRegistryLock
from Df.Harness.Git.WorktreeRemovalGuard import WorktreeRemovalGuard
from Df.Harness.lib.worktree import dfh_git_exec
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
class WorktreeCleaner:
	# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
	__IN_MERGED_CLEANUP: ContextVar[bool] = ContextVar('dfh_in_merged_cleanup', default=False)
	# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
	# @used-by :func:`agent_tools.worktree_flow.worktree_cleanup()`
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.__cleanup_originals()`
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.__cleanup_staging()`
	# @used-by :meth:`Df.Harness.Git.WorktreeMerger.WorktreeMerger.__cleanup_worktree()`
	# @used-by tests/41–60/55.py::T55::t13
	def __init__(self, repo: Path | str, target: Path | str, *, force: bool=False, merged: bool=False, git_exec_fn=None, lock_finder_fn=None) -> None:
		self.__repo = Path(repo).resolve()
		self.__target = Path(target).resolve()
		self.__force = force
		self.__merged = merged
		self.__git_exec = git_exec_fn if None is not git_exec_fn else dfh_git_exec
		self.__lock_finder = lock_finder_fn
	# 2026-12-29
	# "Serialize git worktree registry mutations with WorktreeRegistryLock":
	# https://github.com/dmitry-ai/harness/issues/1267
	# @used-by :meth:`WorktreeCleaner.__remove_locked()`
	def __relock_best_effort(self, main_repo: Path) -> None:
		try:
			self.__git_exec(main_repo, 'worktree', 'lock', '--reason', f'harness:{self.__target.name}', str(self.__target))
		except Exception:
			pass
	# 2026-12-29
	# "Serialize git worktree registry mutations with WorktreeRegistryLock":
	# https://github.com/dmitry-ai/harness/issues/1267
	# @used-by :meth:`WorktreeCleaner.cleanup()`
	def __remove_locked(self, main_repo: Path) -> dict:
		with WorktreeRegistryLock(main_repo).hold():
			unlocked = 0 == self.__git_exec(main_repo, 'worktree', 'unlock', str(self.__target)).returncode
			try:
				outcome = WorktreeRemovalGuard(main_repo, self.__target, force=self.__force, git_exec_fn=self.__git_exec, lock_finder_fn=self.__lock_finder).remove()
			except BaseException:
				if unlocked:
					self.__relock_best_effort(main_repo)
				raise
			if outcome['ok']:
				self.__git_exec(main_repo, 'worktree', 'prune')
			elif unlocked:
				self.__relock_best_effort(main_repo)
		return outcome
	# @used-by :func:`agent_tools.worktree_flow.worktree_cleanup()`
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.__cleanup_originals()`
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.__cleanup_staging()`
	# @used-by :meth:`Df.Harness.Git.WorktreeMerger.WorktreeMerger.__cleanup_worktree()`
	# @used-by tests/41–60/55.py::T55::t13
	def cleanup(self) -> dict:
		main_repo = RepoGate(self.__repo).main_repo()
		branch = self.__current_branch(self.__target) if (self.__target / '.git').exists() else ''
		# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
		from Df.Harness.Tdd.WorktreeScope import WorktreeScope
		scope_key = WorktreeScope.resolve_key(self.__target, main_repo)
		# 2026-12-29
		# "Serialize git worktree registry mutations with WorktreeRegistryLock":
		# https://github.com/dmitry-ai/harness/issues/1267
		outcome = self.__remove_locked(main_repo)
		branch_deleted = False
		if outcome['ok'] and branch and branch.startswith('task/'):
			branch_deleted = 0 == self.__git_exec(main_repo, 'branch', '-D' if self.__force else '-d', branch).returncode
		if outcome['ok'] and (not self.__merged) and (not WorktreeCleaner.__IN_MERGED_CLEANUP.get()):
			from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
			t_p = self.__target if self.__target.parent.exists() else main_repo
			ExecutionReceiptRepository.record('worktree_cleanup', {'branch': branch, 'main_repo': main_repo.as_posix(), 'merged': False, 'ok': True, 'scope_key': scope_key, 'worktree_path': self.__target.as_posix()}, target_path=t_p, from_runner=True)
		return {'valid': outcome['ok'], 'main_repo': main_repo.as_posix(), 'worktree': self.__target.as_posix(), 'branch': branch, 'branch_deleted': branch_deleted, 'error': outcome['error'], 'removal_errors': outcome['removal_errors'], 'locking_processes': outcome['locking_processes']}
	# @used-by :meth:`WorktreeCleaner.cleanup()`
	@staticmethod
	def __current_branch(repo: Path) -> str:
		proc = RepoGate(repo).run_read(['rev-parse', '--abbrev-ref', 'HEAD'], check=False)
		return proc.stdout.decode('utf-8', errors='replace').strip() if 0 == proc.returncode else ''
	# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.__cleanup_originals()`
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.__cleanup_staging()`
	# @used-by :meth:`Df.Harness.Git.WorktreeMerger.WorktreeMerger.__cleanup_worktree()`
	@classmethod
	@contextmanager
	def merged_cleanup_context(cls) -> Iterator[None]:
		tok = cls.__IN_MERGED_CLEANUP.set(True)
		try:
			yield
		finally:
			cls.__IN_MERGED_CLEANUP.reset(tok)
