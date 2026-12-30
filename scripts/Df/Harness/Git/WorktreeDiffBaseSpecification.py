# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.lib.worktree import dfh_git_exec
import re
# 2026-12-27
# "Resolve upstream origin diff base in WorktreeRebaseVerifier":
# https://github.com/dmitry-ai/harness/issues/1129
class WorktreeDiffBaseSpecification:
	# 2026-12-30
	# "Implement atomic TestModuleRelocator replay across worktree landings":
	# https://github.com/dmitry-ai/harness/issues/1394
	__CONFLICT_LINE_RE = re.compile(r'^CONFLICT \(([^)]+)\):.*? in (.+)$')
	__STAGE_LINE_RE = re.compile(r'^\d{6} [0-9a-f]{40} ([123])\t(.+)$')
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
	# @used-by tests/181–200/181.py::T181::t3
	# @used-by tests/61–80/78.py::T78::t6
	# @used-by tests/61–80/78.py::T78::t7
	# @used-by tests/61–80/78.py::T78::t8
	# @used-by tests/61–80/78.py::T78::t9
	def __init__(self, wt_path: Path, target_branch: str, *, head_ref: str='HEAD', git_exec_fn=None) -> None:
		self.__wt = Path(wt_path).resolve()
		self.__target = str(target_branch or '').strip()
		self.__head = str(head_ref or 'HEAD').strip() or 'HEAD'
		self.__git = git_exec_fn
	# 2026-12-30
	# "Implement atomic TestModuleRelocator replay across worktree landings":
	# https://github.com/dmitry-ai/harness/issues/1394
	# @used-by :meth:`WorktreeDiffBaseSpecification.probe_merge_tree()`
	def __auto_reconcilable_summary(self, eff_base: str, eff_head: str, out: str) -> str | None:
		conflicts = WorktreeDiffBaseSpecification.__parse_merge_tree_conflicts(out)
		mb_box: list[str | None] = [None]
		if conflicts and all((self.__is_auto_reconcilable(p, k, (eff_base, eff_head), mb_box) for p, k in conflicts.items())):
			r: str | None = f"auto_reconcilable:{','.join(sorted(conflicts))}"
		else:
			r = None
		return r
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
	# 2026-12-30
	# "Implement atomic TestModuleRelocator replay across worktree landings":
	# https://github.com/dmitry-ai/harness/issues/1394
	# @used-by :meth:`WorktreeDiffBaseSpecification.__auto_reconcilable_summary()`
	def __is_auto_reconcilable(self, path: str, kind: str, refs: tuple[str, str], mb_box: list[str | None]) -> bool:
		from Df.Harness.Config.SharedNativeWorktreeSyncer import SharedNativeWorktreeSyncer
		from Df.Harness.Git.BatchReplayEngine import BatchReplayEngine
		from Df.Harness.Git.TestModuleRelocator import TestModuleRelocator
		if ('add/add' == kind and TestModuleRelocator.is_relocatable_test_rel(path)) or (SharedNativeWorktreeSyncer.is_harness_code_repo(self.__wt) and SharedNativeWorktreeSyncer.is_managed_projection_rel(path)):
			r = True
		else:
			if None is mb_box[0]:
				rc_mb, out_mb = self.__run_git('merge-base', refs[0], refs[1])
				mb_box[0] = out_mb.splitlines()[0].strip() if 0 == rc_mb and out_mb.strip() else ''
			r = bool(mb_box[0]) and BatchReplayEngine.is_xref_comment_only(self.__wt, (mb_box[0], refs[1]), path)
		return r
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
	# @used-by :meth:`WorktreeDiffBaseSpecification.__is_auto_reconcilable()`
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
	# @used-by tests/181–200/181.py::T181::t3
	# @used-by tests/61–80/78.py::T78::t9
	def probe_merge_tree(self, head_ref: str | None=None) -> tuple[bool, str]:
		eff_head = str(head_ref).strip() if None is not head_ref and str(head_ref).strip() else self.__head
		eff_base = f'origin/{self.__target}' if self.is_satisfied_by(eff_head) else self.__target
		rc, out = self.__run_git('merge-tree', '--write-tree', eff_base, eff_head)
		# 2026-12-30
		# "Implement atomic TestModuleRelocator replay across worktree landings":
		# https://github.com/dmitry-ai/harness/issues/1394
		if 0 == rc:
			r = (True, out)
		elif 1 == rc and None is not (auto := self.__auto_reconcilable_summary(eff_base, eff_head, out)):
			r = (True, auto)
		else:
			r = (False, out if out else f'git merge-tree failed (exit {rc})')
		return r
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
	# 2026-12-30
	# "Implement atomic TestModuleRelocator replay across worktree landings":
	# https://github.com/dmitry-ai/harness/issues/1394
	# @used-by :meth:`WorktreeDiffBaseSpecification.__auto_reconcilable_summary()`
	@classmethod
	def __parse_merge_tree_conflicts(cls, out: str) -> dict[str, str]:
		stages: dict[str, set[int]] = {}
		kinds: dict[str, str] = {}
		for raw in (out or '').splitlines():
			if None is not (ms := cls.__STAGE_LINE_RE.match(raw)):
				stages.setdefault(ms.group(2).strip().replace('\\', '/'), set()).add(int(ms.group(1)))
			elif None is not (mc := cls.__CONFLICT_LINE_RE.match(raw.strip())):
				kinds[mc.group(2).strip().replace('\\', '/')] = mc.group(1).strip().lower()
		for p, st_set in stages.items():
			if p not in kinds:
				kinds[p] = 'add/add' if {2, 3} == st_set else 'content'
		return kinds