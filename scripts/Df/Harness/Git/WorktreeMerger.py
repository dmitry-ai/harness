# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Sequence
from pathlib import Path
from Df.Harness.Git.CommitTagger import CommitTagger
# 2026-12-25 "Add targeted_bootstrap landing mode for sub-100ms suite migration": https://github.com/dmitry-ai/harness/issues/932
from Df.Harness.Git.LandBootstrapPolicy import LandBootstrapPolicy
# 2026-12-23 "Enforce dual-layer main-checkout Git mutation guard with lease-bound WorktreeMerger token": https://github.com/dmitry-ai/harness/issues/840
from Df.Harness.Git.MainCheckoutMutationSpecification import MainCheckoutMutationSpecification
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.Git.RepoHealthChecker import RepoHealthChecker
from Df.Harness.Git.WorktreeCleaner import WorktreeCleaner
from Df.Harness.lib.worktree import dfh_attach_land_telemetry, dfh_fail_land, dfh_git_exec
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
# 2026-12-21 "Stage runtime snapshot before ff-merge and unify launcher watchdog": https://github.com/dmitry-ai/harness/issues/801
class WorktreeMerger:
	# 2026-12-21 "Implement CommentDiff-aware BatchWorktreeLander for parallel DAG worktrees": https://github.com/dmitry-ai/harness/issues/799
	# @used-by :func:`agent_tools.worktree_flow._merge_and_finalize()`
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.__merge_under_lease()`
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__land_under_lease()`
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__phase2_commit()`
	# @used-by :meth:`test_main_checkout_git_mutation_guard.MainCheckoutGitMutationGuardTests.test_03_spoofed_lease_token_rejected_while_worktree_merger_succeeds()`
	# @used-by :meth:`test_snapshot_promote_incident_observability.SnapshotPromoteIncidentObservabilityTests.test_02_fallback_spike_surfaces_warning_without_blocking_merge_and_turn_timeouts_surface()`
	# @used-by :meth:`test_snapshot_promote_incident_observability.SnapshotPromoteIncidentObservabilityTests.test_04_worktree_merger_e2e_fallback_spike_warns_without_blocking_and_row_window_works()`
	# @used-by :meth:`test_tdd_worktree_land_green.TddWorktreeLandGreenTests.test_targeted_bootstrap_zero_test_receipt_and_merger_health_skip()`
	# @used-by :meth:`test_wt1_1_atomic_snapshot_and_watchdog.AtomicSnapshotAndWatchdogTests.test_01_worktree_merger_preserves_main_head_on_canary_failure()`
	def __init__(self, main_repo: Path, wt_path: Path, branch: str, target_branch: str, *, run_tests: bool=True, push: bool, remove: bool, test_runs: int, test_res: dict | None, post_merge_fn, promote_snapshot: bool | None=None, snapshot_store: Path | None=None, tag: bool=False, plan: dict | None=None, git_exec_fn=None, cleanup_fn=None, health_fn=None, extra_tag_commits: Sequence[str]=()) -> None:
		self.__main_repo, self.__wt_path = (main_repo, wt_path)
		self.__branch, self.__target_branch = (branch, target_branch)
		self.__run_tests, self.__push, self.__remove = (run_tests, push, remove)
		self.__test_runs, self.__test_res = (test_runs, test_res)
		self.__post_merge_fn = post_merge_fn
		self.__promote_snapshot, self.__snapshot_store = (promote_snapshot, snapshot_store)
		self.__tag, self.__plan = (tag, plan)
		self.__git_exec = git_exec_fn if None is not git_exec_fn else dfh_git_exec
		self.__cleanup = cleanup_fn
		self.__health = health_fn
		self.__extra_tag_commits = tuple((str(c).strip() for c in extra_tag_commits if str(c).strip()))
	# 2026-12-21 "Stage runtime snapshot before ff-merge and unify launcher watchdog": https://github.com/dmitry-ai/harness/issues/801
	# @used-by :meth:`WorktreeMerger.__post_merge_checks()`
	# @uses :meth:`Df.Harness.Runtime.SnapshotPromoter.SnapshotPromoter.activate_staged()`
	def __activate_staged_snapshot(self, staged: dict | None, base_ref: str | None) -> dict | None:
		if None is staged:
			r: dict | None = None
		elif staged.get('staged'):
			r = self.__make_promoter(base_ref).activate_staged(staged)
		else:
			r = staged
		return r
	# @used-by :meth:`WorktreeMerger.__push_and_finish()`
	def __cleanup_worktree(self) -> dict | None:
		if not self.__remove:
			r = None
		else:
			# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
			with WorktreeCleaner.merged_cleanup_context():
				r = self.__cleanup(self.__main_repo, self.__wt_path, force=True) if None is not self.__cleanup else WorktreeCleaner(self.__main_repo, self.__wt_path, force=True, merged=True, git_exec_fn=self.__git_exec).cleanup()
			# 2026-12-22 "Implement M-92 compact review input projection and ModuleBlobStore": https://github.com/dmitry-ai/harness/issues/815
			if isinstance(r, dict) and r.get('valid'):
				from Df.Harness.Arch.ModuleBlobStore import ModuleBlobStore
				ModuleBlobStore.gc_for_worktree(self.__main_repo, self.__wt_path)
		return r
	# 2026-12-21 "Implement CommentDiff-aware BatchWorktreeLander for parallel DAG worktrees": https://github.com/dmitry-ai/harness/issues/799
	# @used-by :meth:`WorktreeMerger.__push_and_finish()`
	def __ensure_tags(self, head: str) -> list[str]:
		r: list[str] = []
		if self.__tag:
			commits = list(dict.fromkeys((*self.__extra_tag_commits, head)))
			r = [CommitTagger(self.__main_repo, commit=c, push=self.__push).ensure()['tag'] for c in commits]
		return r
	# 2026-12-21 "Stage runtime snapshot before ff-merge and unify launcher watchdog": https://github.com/dmitry-ai/harness/issues/801
	# 2026-12-23 "Add observability for snapshot_promote failures and timeout_fallback/timeout_deny spikes (WT-6)": https://github.com/dmitry-ai/harness/issues/842
	# @used-by :meth:`WorktreeMerger.__activate_staged_snapshot()`
	# @used-by :meth:`WorktreeMerger.__stage_snapshot_before_merge()`
	def __make_promoter(self, base_ref: str | None):
		from Df.Harness.Runtime.SnapshotPromoter import SnapshotPromoter
		from agent_tools.runtime_snapshot import _canary_via_facade
		return SnapshotPromoter(self.__main_repo, store_dir=self.__snapshot_store, fail_on_fallback_spike=False, base_ref=base_ref, canary_fn=_canary_via_facade)
	# 2026-12-23 "Enforce dual-layer main-checkout Git mutation guard with lease-bound WorktreeMerger token": https://github.com/dmitry-ai/harness/issues/840
	# @used-by :meth:`WorktreeMerger.merge()`
	def __merge_with_lease_token(self, staged: dict | None, prev_head: str) -> dict:
		try:
			branch_sha = RepoGate(self.__main_repo).git('rev-parse', '--verify', self.__branch).decode('utf-8', errors='replace').strip()
		except RuntimeError:
			branch_sha = ''
		with MainCheckoutMutationSpecification.merger_lease_scope(self.__main_repo, branch_sha):
			ff = self.__git_exec(self.__main_repo, 'merge', '--ff-only', self.__branch)
			if 0 != ff.returncode:
				r = dfh_fail_land(self.__main_repo, self.__wt_path, self.__branch, 'ff_merge', ff.stderr.strip() or ff.stdout.strip(), test_runs=self.__test_runs, test_result=self.__test_res, plan=self.__plan)
			else:
				if self.__post_merge_fn:
					self.__post_merge_fn(self.__main_repo)
				snap, err_stage, err_msg = self.__post_merge_checks(staged, prev_head)
				r = dfh_fail_land(self.__main_repo, self.__wt_path, self.__branch, err_stage, err_msg or 'Post-merge verification failed', test_runs=self.__test_runs, test_result=self.__test_res, plan=self.__plan) if None is not err_stage else self.__push_and_finish(snap)
		return r
	# @used-by :meth:`WorktreeMerger.__merge_with_lease_token()`
	# @used-by :meth:`test_tdd_worktree_land_green.TddWorktreeLandGreenTests.test_targeted_bootstrap_zero_test_receipt_and_merger_health_skip()`
	def __post_merge_checks(self, staged: dict | None, base_ref: str | None) -> tuple[dict | None, str | None, str | None]:
		snap = self.__activate_staged_snapshot(staged, base_ref)
		if None is not snap and (not snap.get('valid')):
			r = (snap, 'snapshot_promote', str(snap.get('error') or 'Runtime snapshot promotion failed'))
		# 2026-12-25 "Add targeted_bootstrap landing mode for sub-100ms suite migration": https://github.com/dmitry-ai/harness/issues/932
		elif self.__run_tests and (not LandBootstrapPolicy.is_active(self.__main_repo)):
			health = self.__health(self.__main_repo) if None is not self.__health else RepoHealthChecker(self.__main_repo).check()
			r = (snap, None, None) if health.get('ok') else (snap, 'post_land_health', str(health.get('error') or 'Post-land repository health check failed'))
		else:
			r = (snap, None, None)
		return r
	# @used-by :meth:`WorktreeMerger.__merge_with_lease_token()`
	# @used-by :meth:`test_snapshot_promote_incident_observability.SnapshotPromoteIncidentObservabilityTests.test_02_fallback_spike_surfaces_warning_without_blocking_merge_and_turn_timeouts_surface()`
	def __push_and_finish(self, snap: dict | None) -> dict:
		p_err = ''
		if self.__push:
			p_proc = self.__git_exec(self.__main_repo, 'push')
			p_err = '' if 0 == p_proc.returncode else (p_proc.stderr.strip() or p_proc.stdout.strip())
		if p_err:
			r = dfh_fail_land(self.__main_repo, self.__wt_path, self.__branch, 'push', p_err, test_runs=self.__test_runs, test_result=self.__test_res, plan=self.__plan)
		else:
			head = RepoGate(self.__main_repo).git('rev-parse', 'HEAD').decode('utf-8', errors='replace').strip()
			# 2026-12-21 "Implement CommentDiff-aware BatchWorktreeLander for parallel DAG worktrees": https://github.com/dmitry-ai/harness/issues/799
			tags = self.__ensure_tags(head)
			tag_name = tags[-1] if tags else None
			cleanup = self.__cleanup_worktree()
			removed = bool(cleanup['valid']) if None is not cleanup else False
			ok_land = None is cleanup or removed
			r = dfh_attach_land_telemetry({'valid': ok_land, 'landed': True, 'main_repo': self.__main_repo.as_posix(), 'worktree': self.__wt_path.as_posix(), 'branch': self.__branch, 'target_branch': self.__target_branch, 'head': head, 'tag': tag_name, 'tags': tags, 'test_runs': self.__test_runs, 'test_result': self.__test_res, 'pushed': self.__push, 'removed': removed, 'runtime_snapshot': snap}, self.__plan)
			if (not ok_land) and None is not cleanup:
				r.update(stage='worktree_cleanup', error=str(cleanup.get('error') or 'Worktree cleanup failed'), cleanup=cleanup)
		return r
	# 2026-12-21 "Stage runtime snapshot before ff-merge and unify launcher watchdog": https://github.com/dmitry-ai/harness/issues/801
	# @used-by :meth:`WorktreeMerger.merge()`
	# @uses :meth:`Df.Harness.Runtime.SnapshotPromoter.SnapshotPromoter.stage_and_validate()`
	def __stage_snapshot_before_merge(self, base_ref: str | None) -> dict | None:
		from agent_tools.runtime_snapshot import is_harness_code_repo
		should = self.__promote_snapshot if None is not self.__promote_snapshot else is_harness_code_repo(self.__main_repo)
		return self.__make_promoter(base_ref).stage_and_validate(self.__branch) if should else None
	# @used-by :func:`agent_tools.worktree_flow._merge_and_finalize()`
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.__merge_under_lease()`
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__land_under_lease()`
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__phase2_commit()`
	# @used-by :meth:`test_main_checkout_git_mutation_guard.MainCheckoutGitMutationGuardTests.test_03_spoofed_lease_token_rejected_while_worktree_merger_succeeds()`
	# @used-by :meth:`test_snapshot_promote_incident_observability.SnapshotPromoteIncidentObservabilityTests.test_04_worktree_merger_e2e_fallback_spike_warns_without_blocking_and_row_window_works()`
	# @used-by :meth:`test_wt1_1_atomic_snapshot_and_watchdog.AtomicSnapshotAndWatchdogTests.test_01_worktree_merger_preserves_main_head_on_canary_failure()`
	def merge(self) -> dict:
		from Df.Harness.Runtime.SnapshotPromoter import SnapshotPromoter
		prev_head = RepoGate(self.__main_repo).git('rev-parse', 'HEAD').decode('utf-8', errors='replace').strip()
		staged = self.__stage_snapshot_before_merge(prev_head)
		if None is not staged and (not staged.get('valid')):
			r = dfh_fail_land(self.__main_repo, self.__wt_path, self.__branch, 'snapshot_promote', str(staged.get('error') or 'Runtime snapshot promotion failed'), test_runs=self.__test_runs, test_result=self.__test_res, plan=self.__plan)
		else:
			try:
				# 2026-12-23 "Enforce dual-layer main-checkout Git mutation guard with lease-bound WorktreeMerger token": https://github.com/dmitry-ai/harness/issues/840
				r = self.__merge_with_lease_token(staged, prev_head)
			finally:
				SnapshotPromoter.cleanup_staged(staged)
		return r