# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.lib.worktree import dfh_git_exec
# 2026-12-27
# "Resolve upstream origin diff base in WorktreeRebaseVerifier":
# https://github.com/dmitry-ai/harness/issues/1129
class WorktreeDiffBaseSpecification:
	# 2026-12-27
	# "Resolve upstream origin diff base in WorktreeRebaseVerifier":
	# https://github.com/dmitry-ai/harness/issues/1129
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.__inspect_commits()`
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.__stage_and_verify()`
	# @used-by :meth:`Df.Harness.Git.CooperativeBatchCoordinator.CooperativeBatchCoordinator.__default_probe_merge()`
	# @used-by :meth:`Df.Harness.Git.CooperativeBatchCoordinator.CooperativeBatchCoordinator.__default_semantic_files()`
	# @used-by :meth:`Df.Harness.Git.LandTimeoutEscalationSpecification.LandTimeoutEscalationSpecification.__changed_paths()`
	# @used-by :meth:`Df.Harness.Git.LandTimeoutEscalationSpecification.LandTimeoutEscalationSpecification.__related_test_stems()`
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__preflight()`
	# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.verify()`
	# @used-by :meth:`Df.Harness.Tdd.WorktreeLandParityChecker.WorktreeLandParityChecker.__merge_base_ref()`
	# @used-by tests/61–80/78.py::T78::t6
	# @used-by tests/61–80/78.py::T78::t7
	# @used-by tests/61–80/78.py::T78::t8
	# @used-by tests/61–80/78.py::T78::t9
	def __init__(self, wt_path: Path, target_branch: str, *, head_ref: str='HEAD', git_exec_fn=None) -> None:
		self.__wt = Path(wt_path).resolve()
		self.__target = str(target_branch or '').strip()
		self.__head = str(head_ref or 'HEAD').strip() or 'HEAD'
		self.__git = git_exec_fn
	# 2026-12-27
	# "Resolve upstream origin diff base in WorktreeRebaseVerifier":
	# https://github.com/dmitry-ai/harness/issues/1129
	# @used-by :meth:`WorktreeDiffBaseSpecification.is_satisfied_by()`
	def __commit_sha(self, ref: str) -> str:
		rc, out = self.__run_git('rev-parse', '--verify', '--quiet', f'{ref}^{{commit}}')
		return out if 0 == rc else ''
	# 2026-12-27
	# "Resolve upstream origin diff base in WorktreeRebaseVerifier":
	# https://github.com/dmitry-ai/harness/issues/1129
	# @used-by :meth:`WorktreeDiffBaseSpecification.is_satisfied_by()`
	def __is_ancestor(self, anc_sha: str, desc_sha: str) -> bool:
		return 0 == self.__run_git('merge-base', '--is-ancestor', anc_sha, desc_sha)[0]
	# 2026-12-27
	# "Resolve upstream origin diff base in WorktreeRebaseVerifier":
	# https://github.com/dmitry-ai/harness/issues/1129
	# @used-by :meth:`WorktreeDiffBaseSpecification.is_satisfied_by()`
	def __is_plain_local_branch(self) -> bool:
		t = self.__target
		return bool(t) and (not t.startswith(('refs/', 'origin/')))
	# 2026-12-27
	# "Resolve upstream origin diff base in WorktreeRebaseVerifier":
	# https://github.com/dmitry-ai/harness/issues/1129
	# @used-by :meth:`WorktreeDiffBaseSpecification.__commit_sha()`
	# @used-by :meth:`WorktreeDiffBaseSpecification.__is_ancestor()`
	# @used-by :meth:`WorktreeDiffBaseSpecification.probe_merge_tree()`
	def __run_git(self, *args: str) -> tuple[int, str]:
		is_flow = 'agent_tools.worktree_flow' == getattr(self.__git, '__module__', '') and '_git_exec' == getattr(self.__git, '__name__', '')
		use_read = None is self.__git or dfh_git_exec is self.__git or is_flow
		if use_read and (not (self.__wt / '.git').exists()):
			r = (1, '')
		else:
			proc = RepoGate(self.__wt).run_read(list(args), check=False) if use_read else self.__git(self.__wt, *args)
			# 2026-12-29
			# "Optimize worktree-land verification with single-pass PEP 669 coverage and merge-tree probing":
			# https://github.com/dmitry-ai/harness/issues/1270
			raw_out = proc.stdout.decode('utf-8', errors='replace') if isinstance(proc.stdout, bytes) else str(proc.stdout or '')
			raw_err = proc.stderr.decode('utf-8', errors='replace') if isinstance(getattr(proc, 'stderr', None), bytes) else str(getattr(proc, 'stderr', None) or '')
			r = (int(proc.returncode), raw_out.strip() or raw_err.strip())
		return r
	# 2026-12-27
	# "Resolve upstream origin diff base in WorktreeRebaseVerifier":
	# https://github.com/dmitry-ai/harness/issues/1129
	# @used-by :meth:`WorktreeDiffBaseSpecification.probe_merge_tree()`
	# @used-by :meth:`WorktreeDiffBaseSpecification.resolve()`
	# @used-by tests/61–80/78.py::T78::t7
	# @used-by tests/61–80/78.py::T78::t8
	def is_satisfied_by(self, candidate: str | None=None) -> bool:
		head_ref = str(candidate).strip() if None is not candidate and str(candidate).strip() else self.__head
		r = False
		if self.__is_plain_local_branch():
			tgt_sha = self.__commit_sha(f'refs/heads/{self.__target}')
			rem_sha = self.__commit_sha(f'refs/remotes/origin/{self.__target}') if tgt_sha else ''
			head_sha = self.__commit_sha(head_ref) if rem_sha and rem_sha != tgt_sha else ''
			if head_sha:
				r = self.__is_ancestor(tgt_sha, rem_sha) and self.__is_ancestor(rem_sha, head_sha)
		return r
	# 2026-12-29
	# "Optimize worktree-land verification with single-pass PEP 669 coverage and merge-tree probing":
	# https://github.com/dmitry-ai/harness/issues/1270
	# @used-by :meth:`Df.Harness.Git.CooperativeBatchCoordinator.CooperativeBatchCoordinator.__default_probe_merge()`
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__preflight()`
	# @used-by tests/61–80/78.py::T78::t9
	def probe_merge_tree(self, head_ref: str | None=None) -> tuple[bool, str]:
		eff_head = str(head_ref).strip() if None is not head_ref and str(head_ref).strip() else self.__head
		eff_base = f'origin/{self.__target}' if self.is_satisfied_by(eff_head) else self.__target
		rc, out = self.__run_git('merge-tree', '--write-tree', eff_base, eff_head)
		return (0 == rc, out if out else ('' if 0 == rc else f'git merge-tree failed (exit {rc})'))
	# 2026-12-27
	# "Resolve upstream origin diff base in WorktreeRebaseVerifier":
	# https://github.com/dmitry-ai/harness/issues/1129
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.__inspect_commits()`
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.__stage_and_verify()`
	# @used-by :meth:`Df.Harness.Git.CooperativeBatchCoordinator.CooperativeBatchCoordinator.__default_semantic_files()`
	# @used-by :meth:`Df.Harness.Git.LandTimeoutEscalationSpecification.LandTimeoutEscalationSpecification.__changed_paths()`
	# @used-by :meth:`Df.Harness.Git.LandTimeoutEscalationSpecification.LandTimeoutEscalationSpecification.__related_test_stems()`
	# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.verify()`
	# @used-by :meth:`Df.Harness.Tdd.WorktreeLandParityChecker.WorktreeLandParityChecker.__merge_base_ref()`
	# @used-by tests/61–80/78.py::T78::t6
	# @used-by tests/61–80/78.py::T78::t8
	def resolve(self) -> str:
		return f'origin/{self.__target}' if self.is_satisfied_by() else self.__target