# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
# 2026-12-08 "Remove runtime.py PATH shim side-effect and isolate CanaryProbe temp-repo git from shim": https://github.com/dmitry-ai/harness/issues/627
from Df.Core.Git.SystemGitResolver import SystemGitResolver
from Df.Harness.Git.BlobSizeValidator import BlobSizeValidator
from Df.Harness.Git.CommitVerifier import CommitVerifier
from Df.Harness.Git.HookInstaller import HookInstaller
from Df.Harness.Git.HookRunner import HookRunner
from Df.Harness.Git.HostPathNormalizer import HostPathNormalizer
from Df.Harness.Git.IssueCloseVerifier import IssueCloseVerifier
from Df.Harness.Git.IssueWorkflowVerifier import IssueWorkflowVerifier
from Df.Harness.Git.PushValidator import PushValidator
# 2026-12-31
# "Add StagedGateReceiptCache for deterministic per-file pre-commit checks":
# https://github.com/dmitry-ai/harness/issues/1578
from Df.Harness.Git.StagedGateReceiptCache import StagedGateReceiptCache
from Df.Harness.Git.WorktreeTransaction import WorktreeTransaction
from Df.Harness.lib.shell import READ_SUBCOMMANDS, dfh_extract_comment_issue_urls
import os
import subprocess
_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
class RepoGate:
	# @used-by :func:`Df.Harness.lib.worktree.dfh_git_config_file()`
	# @used-by :func:`Df.Harness.lib.worktree.dfh_has_origin_remote()`
	# @used-by :func:`agent_tools.git_gate._check_blob_size_limits()`
	# @used-by :func:`agent_tools.git_gate._extract_added_diff_urls()`
	# @used-by :func:`agent_tools.git_gate._main_repo_for_worktree()`
	# @used-by :func:`agent_tools.git_gate._normalize_repo_paths()`
	# @used-by :func:`agent_tools.git_gate.check_commit()`
	# @used-by :func:`agent_tools.git_gate.commit()`
	# @used-by :func:`agent_tools.git_gate.commit_in_worktree()`
	# @used-by :func:`agent_tools.git_gate.create_isolated_worktree()`
	# @used-by :func:`agent_tools.git_gate.ensure_repo_hooks()`
	# @used-by :func:`agent_tools.git_gate.git()`
	# @used-by :func:`agent_tools.git_gate.is_issue_tracked_code_repo()`
	# @used-by :func:`agent_tools.git_gate.read_git()`
	# @used-by :func:`agent_tools.git_gate.remove_isolated_worktree()`
	# @used-by :func:`agent_tools.git_gate.run_git_hook()`
	# @used-by :func:`agent_tools.git_gate.verify_git_write_invocation()`
	# @used-by :func:`agent_tools.git_gate.verify_issue_workflow()`
	# @used-by :func:`agent_tools.git_gate.verify_push_blob_sizes()`
	# @used-by :func:`agent_tools.git_gate.verify_repo_issue_ready_for_close()`
	# @used-by :func:`agent_tools.git_gate.verify_staged_blob_sizes()`
	# @used-by :func:`agent_tools.worktree_flow._current_branch()`
	# @used-by :func:`agent_tools.worktree_flow._dispatch_single_with_budget()`
	# @used-by :func:`agent_tools.worktree_flow._resolve_wait_ticket_repo()`
	# @used-by :func:`agent_tools.worktree_flow.worktree_land()`
	# @used-by :func:`agent_tools.worktree_flow.worktree_land_batch()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.StagedIssueCommentCheck.StagedIssueCommentCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Config.SharedNativeWorktreeSyncer.SharedNativeWorktreeSyncer.__amend_changes()`
	# @used-by :meth:`Df.Harness.Config.SharedNativeWorktreeSyncer.SharedNativeWorktreeSyncer.__changed_files()`
	# @used-by :meth:`Df.Harness.Gate.CdpBypassGate.CdpBypassGate.is_inside_harness_code()`
	# @used-by :meth:`Df.Harness.Gate.IssueCommentPreToolGate.IssueCommentPreToolGate.__eval_resolved()`
	# @used-by :meth:`Df.Harness.Gate.IssueCommentStagedGate.IssueCommentStagedGate.verify()`
	# @used-by :meth:`Df.Harness.Gate.V3ContourStagedSpecification.V3ContourStagedSpecification.__filter_present_paths()`
	# @used-by :meth:`Df.Harness.Gc.RecyclableGcService.RecyclableGcService.__backup_worktree()`
	# @used-by :meth:`Df.Harness.Gc.RecyclableGcService.RecyclableGcService.__remove_worktree()`
	# @used-by :meth:`Df.Harness.Git.BatchReplayEngine.BatchReplayEngine.__cherry_pick_three_way()`
	# @used-by :meth:`Df.Harness.Git.BatchReplayEngine.BatchReplayEngine.__replay_single_commit()`
	# @used-by :meth:`Df.Harness.Git.BatchReplayEngine.BatchReplayEngine.__sync_combined_xref()`
	# @used-by :meth:`Df.Harness.Git.BatchReplayEngine.BatchReplayEngine.diff_entries()`
	# @used-by :meth:`Df.Harness.Git.BatchReplayEngine.BatchReplayEngine.resolve_tip_shas()`
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.__branch_sha()`
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.__inspect_commits()`
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.__inspect_worktree()`
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.land()`
	# @used-by :meth:`Df.Harness.Git.BlobUrlBuilder.BlobUrlBuilder.__validate_blob_fragment()`
	# @used-by :meth:`Df.Harness.Git.BlobUrlBuilder.BlobUrlBuilder.__validate_tree_path()`
	# @used-by :meth:`Df.Harness.Git.CommitTagger.CommitTagger.__commit_sha_and_day()`
	# @used-by :meth:`Df.Harness.Git.CommitTagger.CommitTagger.__read_tag_refs()`
	# @used-by :meth:`Df.Harness.Git.CooperativeBatchCoordinator.CooperativeBatchCoordinator.__default_semantic_files()`
	# @used-by :meth:`Df.Harness.Git.DirtyMainChecker.DirtyMainChecker.__branch_touched()`
	# @used-by :meth:`Df.Harness.Git.DirtyMainChecker.DirtyMainChecker.find_blocking()`
	# @used-by :meth:`Df.Harness.Git.LandTimeoutEscalationSpecification.LandTimeoutEscalationSpecification.__changed_paths()`
	# @used-by :meth:`Df.Harness.Git.LandTimeoutEscalationSpecification.LandTimeoutEscalationSpecification.__diff_commit_range()`
	# @used-by :meth:`Df.Harness.Git.LandTimeoutEscalationSpecification.LandTimeoutEscalationSpecification.__git_rev()`
	# @used-by :meth:`Df.Harness.Git.LandTimeoutEscalationSpecification.LandTimeoutEscalationSpecification.__list_linked_worktrees()`
	# @used-by :meth:`Df.Harness.Git.LandTimeoutEscalationSpecification.LandTimeoutEscalationSpecification.__sibling_changed_paths()`
	# @used-by :meth:`Df.Harness.Git.LandingLease.LandingLease.__init__()`
	# @used-by :meth:`Df.Harness.Git.LandingQueue.LandingQueue.__init__()`
	# @used-by :meth:`Df.Harness.Git.LandingQueue.LandingQueue.__is_ancestor()`
	# @used-by :meth:`Df.Harness.Git.MainCheckoutCleanRestoreSpecification.MainCheckoutCleanRestoreSpecification.__has_clean_index()`
	# @used-by :meth:`Df.Harness.Git.MainCheckoutCleanRestoreSpecification.MainCheckoutCleanRestoreSpecification.__is_generated_agents_head()`
	# @used-by :meth:`Df.Harness.Git.MainCheckoutMutationSpecification.MainCheckoutMutationSpecification.__are_unchecked_out_branches()`
	# @used-by :meth:`Df.Harness.Git.MainCheckoutMutationSpecification.MainCheckoutMutationSpecification.__matches_target_sha()`
	# @used-by :meth:`Df.Harness.Git.MainCheckoutMutationSpecification.MainCheckoutMutationSpecification.merger_lease_scope()`
	# @used-by :meth:`Df.Harness.Git.MainGeneratedManifestCleaner.MainGeneratedManifestCleaner.__head_blob()`
	# @used-by :meth:`Df.Harness.Git.MainGeneratedManifestCleaner.MainGeneratedManifestCleaner.__restorable_candidates()`
	# @used-by :meth:`Df.Harness.Git.RepoWaiter.RepoWaiter.__dirty_files()`
	# @used-by :meth:`Df.Harness.Git.RepoWaiter.RepoWaiter.__init__()`
	# @used-by :meth:`Df.Harness.Git.RetroTagger.RetroTagger.__plan()`
	# @used-by :meth:`Df.Harness.Git.RetroTagger.RetroTagger.__read_tag_refs()`
	# @used-by :meth:`Df.Harness.Git.RetroTagger.RetroTagger.__resolve_sha()`
	# @used-by :meth:`Df.Harness.Git.TransientWaitRunner.TransientWaitRunner.__map_path_to_repo()`
	# @used-by :meth:`Df.Harness.Git.WorktreeCleaner.WorktreeCleaner.__current_branch()`
	# @used-by :meth:`Df.Harness.Git.WorktreeCleaner.WorktreeCleaner.cleanup()`
	# @used-by :meth:`Df.Harness.Git.WorktreeCreator.WorktreeCreator.__current_branch()`
	# @used-by :meth:`Df.Harness.Git.WorktreeCreator.WorktreeCreator.begin()`
	# @used-by :meth:`Df.Harness.Git.WorktreeDiffBaseSpecification.WorktreeDiffBaseSpecification.__run_git()`
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__enqueue_ticket()`
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__land_under_lease()`
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__preflight()`
	# @used-by :meth:`Df.Harness.Git.WorktreeMerger.WorktreeMerger.__merge_with_lease_token()`
	# @used-by :meth:`Df.Harness.Git.WorktreeMerger.WorktreeMerger.__push_and_finish()`
	# @used-by :meth:`Df.Harness.Git.WorktreeMerger.WorktreeMerger.merge()`
	# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__check_parent_requirement()`
	# @used-by :meth:`Df.Harness.Git.WorktreeRegistryLock.WorktreeRegistryLock.lock_path()`
	# @used-by :meth:`Df.Harness.Git.WorktreeStatusInspector.WorktreeStatusInspector.__current_branch()`
	# @used-by :meth:`Df.Harness.Git.WorktreeStatusInspector.WorktreeStatusInspector.__enrich_entry()`
	# @used-by :meth:`Df.Harness.Git.WorktreeStatusInspector.WorktreeStatusInspector.__rev_distance()`
	# @used-by :meth:`Df.Harness.Git.WorktreeStatusInspector.WorktreeStatusInspector.inspect()`
	# @used-by :meth:`Df.Harness.Git.WorktreeTransaction.WorktreeTransaction.__commit_in_wt()`
	# @used-by :meth:`Df.Harness.Issue.AcceptanceGate.AcceptanceGate.__verify_repo_close()`
	# @used-by :meth:`Df.Harness.Issue.AcceptanceGate.AcceptanceGate.check_readiness()`
	# @used-by :meth:`Df.Harness.Issue.DirtyIssueFirstScanner.DirtyIssueFirstScanner.__parse_dirty_porcelain()`
	# @used-by :meth:`Df.Harness.Issue.DirtyIssueFirstScanner.DirtyIssueFirstScanner.scan()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPostToolReceipt.IssueFirstPostToolReceipt.__diff_repo_entries()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPostToolReceipt.IssueFirstPostToolReceipt.__expand_status_pairs()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.__is_non_governed_repo_write()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.__resolve_target_tuple()`
	# @used-by :meth:`Df.Harness.Issue.OrphanTurnIssueSpecification.OrphanTurnIssueSpecification.__is_governed_repo()`
	# @used-by :meth:`Df.Harness.Issue.ParityAuditor.ParityAuditor.peer_code_repo_candidates()`
	# @used-by :meth:`Df.Harness.Issue.ProblemBlockTargetResolver.ProblemBlockTargetResolver.__normalize_touched_repos()`
	# @used-by :meth:`Df.Harness.Issue.RepoLocator.RepoLocator.origin_repo_slug()`
	# @used-by :meth:`Df.Harness.Issue.Service.Service.__check_close_commit_readiness()`
	# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.__append_missing_issue_repos()`
	# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.__collect_repos_and_issues()`
	# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.__collect_touched_repos()`
	# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.__verify_close_ready()`
	# @used-by :meth:`Df.Harness.Migrate.V3ProjectAuditor.V3ProjectAuditor.__check_git_contours()`
	# @used-by :meth:`Df.Harness.Migrate.V3ProjectAuditor.V3ProjectAuditor.__is_git_root()`
	# @used-by :meth:`Df.Harness.Migrate.V3ProjectMigrator.V3ProjectMigrator.__detect_git_root()`
	# @used-by :meth:`Df.Harness.Migrate.V3ProjectMigrator.V3ProjectMigrator.__is_tracked()`
	# @used-by :meth:`Df.Harness.Tdd.PerTestDurationGate.PerTestDurationGate.__changed_files()`
	# @used-by :meth:`Df.Harness.Tdd.WorktreeLandParityChecker.WorktreeLandParityChecker.__merge_base_ref()`
	# @used-by tests/101–120/109.py
	# @used-by tests/101–120/111.py
	# @used-by tests/101–120/117.py::T117::t1
	# @used-by tests/101–120/117.py::T117::t10
	# @used-by tests/101–120/117.py::T117::t2
	# @used-by tests/101–120/117.py::T117::t6
	# @used-by tests/101–120/117.py::T117::t7
	# @used-by tests/201–220/213.py::T213::t12
	# @used-by tests/21–40/37.py::T37::t14
	# @used-by tests/21–40/37.py::T37::t15
	# @used-by tests/21–40/37.py::T37::t16
	# @used-by tests/21–40/37.py::T37::t17
	# @used-by tests/21–40/37.py::T37::t18
	# @used-by tests/221–240/223.py::T223::t7
	# @used-by tests/61–80/71.py::T71::t2
	# @used-by tests/61–80/76.py::T76::t9
	# @used-by tests/81–100/89.py::T89::t8
	def __init__(self, root: Path, *, strict: bool=False) -> None:
		self.root = HostPathNormalizer(root).normalize().resolve(strict=strict)
	# @used-by :meth:`Df.Harness.Git.IssueWorkflowVerifier.IssueWorkflowVerifier.verify()`
	def __getattr__(self, name: str):
		if '_extract_added_diff_urls' == name:
			r = self.extract_added_diff_urls
		else:
			raise AttributeError(f"'{type(self).__name__}' object has no attribute '{name}'")
		return r
	# @used-by :meth:`Df.Harness.Git.CommitVerifier.CommitVerifier.verify()`
	def assert_toplevel(self) -> Path:
		actual = HostPathNormalizer(self.git('rev-parse', '--show-toplevel').decode('utf-8').strip()).normalize().resolve()
		if actual != self.root:
			raise ValueError(f'Expected repository root {self.root}, found {actual}')
		return self.root
	# @used-by :func:`agent_tools.git_gate.check_commit()`
	# @used-by :meth:`Df.Harness.Git.WorktreeTransaction.WorktreeTransaction.__commit_in_wt()`
	# @used-by :meth:`RepoGate.commit()`
	def check_commit(self, paths: list[str], *, message: str | None=None) -> list[str]:
		return CommitVerifier(self).verify(paths, message=message)
	# @used-by :func:`agent_tools.git_gate.commit()`
	def commit(self, paths: list[str], message: str, execute: bool=False, *, worktree: bool=False) -> list[str]:
		if worktree and execute:
			r = WorktreeTransaction(self).commit(paths, message)
		else:
			r = self.check_commit(paths, message=message)
			if execute:
				self.git('commit', '--only', '-m', message, '--', *[f':(literal){p}' for p in r])
		return r
	# @used-by :func:`agent_tools.git_gate.ensure_repo_hooks()`
	def ensure_hooks(self, *, hooks_dir: Path | None=None) -> Path | None:
		return HookInstaller(self, hooks_dir=hooks_dir).install()
	# @used-by :func:`agent_tools.git_gate._extract_added_diff_urls()`
	# @used-by :meth:`RepoGate.__getattr__()`
	def extract_added_diff_urls(self, rel_name: str) -> tuple[set[str], set[str]]:
		added_urls: set[str] = set()
		head_urls: set[str] = set()
		if (self.root / '.git').exists():
			diff_proc = self.run_read(['diff', '--cached', '-U0', '--', f':(literal){rel_name}'], check=False)
			if 0 == diff_proc.returncode and diff_proc.stdout:
				lines = [ln[1:] for ln in diff_proc.stdout.decode('utf-8', errors='replace').splitlines() if ln.startswith('+') and (not ln.startswith('+++'))]
				added_urls.update(dfh_extract_comment_issue_urls('\n'.join(lines)))
			if added_urls:
				show_proc = self.run_read(['show', f'HEAD:{rel_name}'], check=False)
				if 0 == show_proc.returncode and show_proc.stdout:
					head_urls.update(dfh_extract_comment_issue_urls(show_proc.stdout.decode('utf-8', errors='replace')))
		return (added_urls, head_urls)
	# @used-by :func:`agent_tools.git_gate.git()`
	# @used-by :meth:`Df.Harness.Config.SharedNativeWorktreeSyncer.SharedNativeWorktreeSyncer.__amend_changes()`
	# @used-by :meth:`Df.Harness.Git.BatchReplayEngine.BatchReplayEngine.__cherry_pick_three_way()`
	# @used-by :meth:`Df.Harness.Git.BatchReplayEngine.BatchReplayEngine.__replay_single_commit()`
	# @used-by :meth:`Df.Harness.Git.BatchReplayEngine.BatchReplayEngine.__sync_combined_xref()`
	# @used-by :meth:`Df.Harness.Git.BatchReplayEngine.BatchReplayEngine.resolve_tip_shas()`
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.__branch_sha()`
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.__inspect_commits()`
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.__inspect_worktree()`
	# @used-by :meth:`Df.Harness.Git.CooperativeBatchCoordinator.CooperativeBatchCoordinator.__default_semantic_files()`
	# @used-by :meth:`Df.Harness.Git.DirtyMainChecker.DirtyMainChecker.find_blocking()`
	# @used-by :meth:`Df.Harness.Git.MainCheckoutMutationSpecification.MainCheckoutMutationSpecification.__matches_target_sha()`
	# @used-by :meth:`Df.Harness.Git.WorktreeCreator.WorktreeCreator.begin()`
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__enqueue_ticket()`
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__land_under_lease()`
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__preflight()`
	# @used-by :meth:`Df.Harness.Git.WorktreeMerger.WorktreeMerger.__merge_with_lease_token()`
	# @used-by :meth:`Df.Harness.Git.WorktreeMerger.WorktreeMerger.__push_and_finish()`
	# @used-by :meth:`Df.Harness.Git.WorktreeMerger.WorktreeMerger.merge()`
	# @used-by :meth:`Df.Harness.Git.WorktreeTransaction.WorktreeTransaction.__commit_in_wt()`
	# @used-by :meth:`RepoGate.assert_toplevel()`
	# @used-by :meth:`RepoGate.commit()`
	# @used-by :meth:`RepoGate.read_git()`
	# @used-by :meth:`RepoGate.staged_paths()`
	def git(self, *args) -> bytes:
		result = self.run_read(list(args), check=False)
		if 0 != result.returncode:
			raise RuntimeError(result.stderr.decode('utf-8', errors='replace').strip())
		return result.stdout
	# @used-by :func:`agent_tools.git_gate.is_issue_tracked_code_repo()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.StagedIssueCommentCheck.StagedIssueCommentCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Gate.IssueCommentPreToolGate.IssueCommentPreToolGate.__eval_resolved()`
	# @used-by :meth:`Df.Harness.Gate.IssueCommentStagedGate.IssueCommentStagedGate.verify()`
	# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__check_parent_requirement()`
	# @used-by :meth:`Df.Harness.Issue.AcceptanceGate.AcceptanceGate.check_readiness()`
	# @used-by :meth:`Df.Harness.Issue.DirtyIssueFirstScanner.DirtyIssueFirstScanner.__parse_dirty_porcelain()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPostToolReceipt.IssueFirstPostToolReceipt.__diff_repo_entries()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPostToolReceipt.IssueFirstPostToolReceipt.__expand_status_pairs()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.__is_non_governed_repo_write()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.__resolve_target_tuple()`
	# @used-by :meth:`Df.Harness.Issue.OrphanTurnIssueSpecification.OrphanTurnIssueSpecification.__is_governed_repo()`
	# @used-by :meth:`Df.Harness.Issue.ParityAuditor.ParityAuditor.peer_code_repo_candidates()`
	# @used-by :meth:`Df.Harness.Issue.Service.Service.__check_close_commit_readiness()`
	# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.__append_missing_issue_repos()`
	# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.__collect_repos_and_issues()`
	# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.__collect_touched_repos()`
	# @used-by tests/101–120/109.py
	# @used-by tests/101–120/111.py
	# @used-by tests/61–80/71.py::T71::t2
	def is_issue_tracked(self) -> bool:
		from agent_tools.path_registry import canonicalize_root_dir, project_paths
		resolved = self.main_repo()
		r = False
		if (resolved / '.git').exists():
			try:
				pp = project_paths(resolved)
				r = any((resolved == cr for cr in pp.code_repos)) or (canonicalize_root_dir(resolved) != resolved and 2 <= pp.fs_version)
			except (OSError, ValueError):
				r = False
			if not r:
				v2_tail = resolved.parts[-4:] in (('Ⰿ', '≻', '♕', '⛯'), ('Artifacts', '≻', 'Deliverables', '⛯')) and any(((resolved.parents[3] / d).is_dir() for d in ('ꘖ', '🕮', '.agents')))
				r = v2_tail or ('code' == resolved.name and ((resolved.parent / '_').is_dir() or (resolved.parent / '.agents').is_dir()))
			# 2026-12-27 "Unblock canonical Magento Windows adaptations in upstream read-only repositories and client stores": https://github.com/dmitry-ai/harness/issues/1039
			if r:
				from Df.Harness.Gate.RepoOwnershipSpecification import RepoOwnershipSpecification
				from Df.Harness.Issue.RepoLocator import RepoLocator
				if RepoOwnershipSpecification.is_upstream_readonly_repo(RepoLocator().origin_repo_slug(resolved)):
					r = False
		return r
	# @used-by :func:`Df.Harness.lib.worktree.dfh_git_config_file()`
	# @used-by :func:`agent_tools.git_gate._main_repo_for_worktree()`
	# @used-by :func:`agent_tools.worktree_flow._dispatch_single_with_budget()`
	# @used-by :func:`agent_tools.worktree_flow._resolve_wait_ticket_repo()`
	# @used-by :func:`agent_tools.worktree_flow.worktree_land()`
	# @used-by :func:`agent_tools.worktree_flow.worktree_land_batch()`
	# @used-by :meth:`Df.Harness.Gate.CdpBypassGate.CdpBypassGate.is_inside_harness_code()`
	# @used-by :meth:`Df.Harness.Gc.RecyclableGcService.RecyclableGcService.__remove_worktree()`
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.__inspect_worktree()`
	# @used-by :meth:`Df.Harness.Git.LandingLease.LandingLease.__init__()`
	# @used-by :meth:`Df.Harness.Git.LandingQueue.LandingQueue.__init__()`
	# @used-by :meth:`Df.Harness.Git.MainCheckoutMutationSpecification.MainCheckoutMutationSpecification.merger_lease_scope()`
	# @used-by :meth:`Df.Harness.Git.RepoWaiter.RepoWaiter.__init__()`
	# @used-by :meth:`Df.Harness.Git.TransientWaitRunner.TransientWaitRunner.__map_path_to_repo()`
	# @used-by :meth:`Df.Harness.Git.WorktreeCleaner.WorktreeCleaner.cleanup()`
	# @used-by :meth:`Df.Harness.Git.WorktreeCreator.WorktreeCreator.begin()`
	# @used-by :meth:`Df.Harness.Git.WorktreeRegistryLock.WorktreeRegistryLock.lock_path()`
	# @used-by :meth:`Df.Harness.Git.WorktreeStatusInspector.WorktreeStatusInspector.inspect()`
	# @used-by :meth:`Df.Harness.Issue.ProblemBlockTargetResolver.ProblemBlockTargetResolver.__normalize_touched_repos()`
	# @used-by :meth:`RepoGate.is_issue_tracked()`
	# @used-by :meth:`RepoGate.tdd_project_root()`
	def main_repo(self) -> Path:
		r = self.root
		dot_git = self.root / '.git'
		if dot_git.is_file():
			try:
				txt = dot_git.read_text(encoding='utf-8', errors='replace').strip()
				if txt.lower().startswith('gitdir:'):
					gitdir = HostPathNormalizer(txt.split(':', 1)[1].strip()).normalize()
					gitdir = gitdir if gitdir.is_absolute() else (self.root / gitdir).resolve()
					if 'worktrees' == gitdir.parent.name and '.git' == gitdir.parent.parent.name:
						r = gitdir.parent.parent.parent.resolve()
			except OSError:
				pass
		return r
	# @used-by :func:`agent_tools.git_gate._normalize_repo_paths()`
	def normalize_paths(self, paths: list[str]) -> list[str]:
		if not paths:
			raise ValueError('An explicit file list is required')
		r: list[str] = []
		for name in paths:
			path = (self.root / name).resolve()
			if (not path.is_relative_to(self.root)) or path == self.root or path.is_dir():
				raise ValueError(f'Not a repository file: {name}')
			r.append(path.relative_to(self.root).as_posix())
		if len(r) != len(set(r)):
			raise ValueError('Duplicate file paths')
		return r
	# @used-by :func:`agent_tools.git_gate.read_git()`
	def read_git(self, subcommand: str='status', args: tuple[str, ...] | list[str]=()) -> dict:
		if subcommand not in READ_SUBCOMMANDS:
			raise ValueError(f'Unsupported read-only Git subcommand: {subcommand}')
		extra = [str(a) for a in args]
		output = self.git(subcommand, *extra)
		return {'valid': True, 'repo': str(self.root), 'subcommand': subcommand, 'args': extra, 'command': ['git', '--no-optional-locks', '-C', str(self.root), subcommand, *extra], 'git_optional_locks': '0', 'stdout': output.decode('utf-8', errors='replace')}
	# @used-by :func:`agent_tools.git_gate.run_git_hook()`
	def run_hook(self, hook_name: str, argv: list[str] | tuple[str, ...]=(), *, stdin_text: str | None=None, agent_context: bool | None=None) -> int:
		return HookRunner(self).run(hook_name, argv, stdin_text=stdin_text, agent_context=agent_context)
	# @used-by :func:`Df.Harness.lib.worktree.dfh_has_origin_remote()`
	# @used-by :func:`agent_tools.worktree_flow._current_branch()`
	# @used-by :meth:`Df.Harness.Config.SharedNativeWorktreeSyncer.SharedNativeWorktreeSyncer.__changed_files()`
	# @used-by :meth:`Df.Harness.Gate.V3ContourStagedSpecification.V3ContourStagedSpecification.__filter_present_paths()`
	# @used-by :meth:`Df.Harness.Gc.RecyclableGcService.RecyclableGcService.__backup_worktree()`
	# @used-by :meth:`Df.Harness.Git.BatchReplayEngine.BatchReplayEngine.diff_entries()`
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.land()`
	# @used-by :meth:`Df.Harness.Git.BlobUrlBuilder.BlobUrlBuilder.__validate_blob_fragment()`
	# @used-by :meth:`Df.Harness.Git.BlobUrlBuilder.BlobUrlBuilder.__validate_tree_path()`
	# @used-by :meth:`Df.Harness.Git.CommitTagger.CommitTagger.__commit_sha_and_day()`
	# @used-by :meth:`Df.Harness.Git.CommitTagger.CommitTagger.__read_tag_refs()`
	# @used-by :meth:`Df.Harness.Git.DirtyMainChecker.DirtyMainChecker.__branch_touched()`
	# @used-by :meth:`Df.Harness.Git.LandTimeoutEscalationSpecification.LandTimeoutEscalationSpecification.__changed_paths()`
	# @used-by :meth:`Df.Harness.Git.LandTimeoutEscalationSpecification.LandTimeoutEscalationSpecification.__diff_commit_range()`
	# @used-by :meth:`Df.Harness.Git.LandTimeoutEscalationSpecification.LandTimeoutEscalationSpecification.__git_rev()`
	# @used-by :meth:`Df.Harness.Git.LandTimeoutEscalationSpecification.LandTimeoutEscalationSpecification.__list_linked_worktrees()`
	# @used-by :meth:`Df.Harness.Git.LandTimeoutEscalationSpecification.LandTimeoutEscalationSpecification.__sibling_changed_paths()`
	# @used-by :meth:`Df.Harness.Git.LandingQueue.LandingQueue.__is_ancestor()`
	# @used-by :meth:`Df.Harness.Git.MainCheckoutCleanRestoreSpecification.MainCheckoutCleanRestoreSpecification.__has_clean_index()`
	# @used-by :meth:`Df.Harness.Git.MainCheckoutCleanRestoreSpecification.MainCheckoutCleanRestoreSpecification.__is_generated_agents_head()`
	# @used-by :meth:`Df.Harness.Git.MainCheckoutMutationSpecification.MainCheckoutMutationSpecification.__are_unchecked_out_branches()`
	# @used-by :meth:`Df.Harness.Git.MainGeneratedManifestCleaner.MainGeneratedManifestCleaner.__head_blob()`
	# @used-by :meth:`Df.Harness.Git.MainGeneratedManifestCleaner.MainGeneratedManifestCleaner.__restorable_candidates()`
	# @used-by :meth:`Df.Harness.Git.RepoWaiter.RepoWaiter.__dirty_files()`
	# @used-by :meth:`Df.Harness.Git.RetroTagger.RetroTagger.__plan()`
	# @used-by :meth:`Df.Harness.Git.RetroTagger.RetroTagger.__read_tag_refs()`
	# @used-by :meth:`Df.Harness.Git.RetroTagger.RetroTagger.__resolve_sha()`
	# @used-by :meth:`Df.Harness.Git.WorktreeCleaner.WorktreeCleaner.__current_branch()`
	# @used-by :meth:`Df.Harness.Git.WorktreeCreator.WorktreeCreator.__current_branch()`
	# @used-by :meth:`Df.Harness.Git.WorktreeDiffBaseSpecification.WorktreeDiffBaseSpecification.__run_git()`
	# @used-by :meth:`Df.Harness.Git.WorktreeStatusInspector.WorktreeStatusInspector.__current_branch()`
	# @used-by :meth:`Df.Harness.Git.WorktreeStatusInspector.WorktreeStatusInspector.__enrich_entry()`
	# @used-by :meth:`Df.Harness.Git.WorktreeStatusInspector.WorktreeStatusInspector.__rev_distance()`
	# @used-by :meth:`Df.Harness.Git.WorktreeStatusInspector.WorktreeStatusInspector.inspect()`
	# @used-by :meth:`Df.Harness.Issue.DirtyIssueFirstScanner.DirtyIssueFirstScanner.scan()`
	# @used-by :meth:`Df.Harness.Issue.RepoLocator.RepoLocator.origin_repo_slug()`
	# @used-by :meth:`Df.Harness.Migrate.V3ProjectAuditor.V3ProjectAuditor.__check_git_contours()`
	# @used-by :meth:`Df.Harness.Migrate.V3ProjectAuditor.V3ProjectAuditor.__is_git_root()`
	# @used-by :meth:`Df.Harness.Migrate.V3ProjectMigrator.V3ProjectMigrator.__detect_git_root()`
	# @used-by :meth:`Df.Harness.Migrate.V3ProjectMigrator.V3ProjectMigrator.__is_tracked()`
	# @used-by :meth:`Df.Harness.Tdd.PerTestDurationGate.PerTestDurationGate.__changed_files()`
	# @used-by :meth:`Df.Harness.Tdd.WorktreeLandParityChecker.WorktreeLandParityChecker.__merge_base_ref()`
	# @used-by :meth:`RepoGate.extract_added_diff_urls()`
	# @used-by :meth:`RepoGate.git()`
	def run_read(self, args: list[str] | tuple[str, ...], *, check: bool=True, input_bytes: bytes | None=None):
		env = {**os.environ, 'GIT_OPTIONAL_LOCKS': '0'}
		git_bin = SystemGitResolver.resolve() or 'git'
		return subprocess.run([git_bin, '--no-optional-locks', '-C', str(self.root), *args], **({'input': input_bytes} if None is not input_bytes else {'stdin': subprocess.DEVNULL}), capture_output=True, env=env, check=check, creationflags=_NO_WINDOW)
	# @used-by :meth:`Df.Harness.Git.CommitVerifier.CommitVerifier.__check_staged_diff()`
	def staged_paths(self) -> list[str]:
		return [x.decode('utf-8') for x in self.git('diff', '--cached', '--name-only', '--no-renames', '-z').split(b'\x00') if x]
	# @used-by :meth:`RepoGate.verify_tdd_commit()`
	def tdd_project_root(self) -> Path:
		from agent_tools.path_registry import project_paths
		main_r = self.main_repo()
		r = main_r
		try:
			pp = project_paths(main_r)
			if pp.root != main_r and (pp.root / 'ꘖ').is_dir():
				r = pp.root
		except (OSError, ValueError):
			pass
		if r == main_r:
			for anc in (main_r, *main_r.parents[:4]):
				if (anc / 'ꘖ').is_dir():
					r = anc
					break
		return r
	# 2026-12-26 "Wire SCOPE-1 policy overrides into Git hook drivers": https://github.com/dmitry-ai/harness/issues/985
	# @used-by :meth:`Df.Harness.Git.CommitVerifier.CommitVerifier.verify()`
	# @used-by tests/101–120/117.py::T117::t10
	# @used-by tests/201–220/213.py::T213::t12
	# @used-by tests/21–40/37.py::T37::t14
	# @used-by tests/21–40/37.py::T37::t17
	# @used-by tests/81–100/89.py::T89::t8
	# @uses :func:`agent_tools.staged_gates.verify_staged_extra_gates()`
	def verify_agent_staged(self, relative: list[str], *, message: str | None=None, use_index: bool=True, policy=None) -> None:
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		# 2026-12-31
		# "Unify unrestricted CLI policy across Git hooks, shim, and test firewall":
		# https://github.com/dmitry-ai/harness/issues/1487
		raw_pol = policy if None is not policy else StageAdapter.resolve_live_policy(self.root)
		pol = raw_pol.without_intrinsic_freestyle() if None is not raw_pol and hasattr(raw_pol, 'without_intrinsic_freestyle') else raw_pol
		if not (None is not pol and pol.is_unrestricted_cli()):
			unw_issue = self.filter_unwaived_paths(pol, 'issue_first', relative, extra_surfaces=('shell',))
			if unw_issue:
				self.verify_issue_workflow(unw_issue, message=message, agent_context=True)
			unw_tdd = self.filter_unwaived_paths(pol, 'tdd', relative, extra_surfaces=('shell',))
			if unw_tdd:
				self.verify_tdd_commit(unw_tdd, message=message, agent_context=True, use_index=use_index)
			unw_size = self.filter_unwaived_paths(pol, 'code_size', relative)
			if unw_size:
				# 2026-12-27
				# "Forward explicit TurnAspectPolicy from RepoGate into CodeSizeStagedGate":
				# https://github.com/dmitry-ai/harness/issues/1086
				self.verify_code_size_ratchet(unw_size, agent_context=True, use_index=use_index, policy=pol)
			self.__run_staged_gate('staged_gates', 'verify_staged_extra_gates', self.root, relative, use_index=use_index, policy=pol)
	# @used-by :meth:`RepoGate.verify_agent_staged()`
	# @uses :func:`agent_tools.code_size_gate.verify_staged_code_size_ratchet()`
	def verify_code_size_ratchet(self, relative: list[str], *, agent_context: bool=True, use_index: bool=True, policy=None) -> None:
		if agent_context and relative:
			# 2026-12-27
			# "Forward explicit TurnAspectPolicy from RepoGate into CodeSizeStagedGate":
			# https://github.com/dmitry-ai/harness/issues/1086
			# 2026-12-31
			# "Add StagedGateReceiptCache for deterministic per-file pre-commit checks":
			# https://github.com/dmitry-ai/harness/issues/1578
			pol_sha = str(getattr(policy, 'policy_sha256', '') or '')
			fp = StagedGateReceiptCache.compute_fingerprint(self.root, 'code_size', relative, pol_sha) if use_index else None
			if not StagedGateReceiptCache.has_valid_receipt(self.root, fp):
				self.__run_staged_gate('code_size_gate', 'verify_staged_code_size_ratchet', self.root, relative, use_index=use_index, policy=policy)
				StagedGateReceiptCache.record_pass(self.root, fp)
	# @used-by :func:`agent_tools.git_gate.verify_repo_issue_ready_for_close()`
	# @used-by :meth:`Df.Harness.Issue.AcceptanceGate.AcceptanceGate.__verify_repo_close()`
	# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.__verify_close_ready()`
	def verify_issue_ready_for_close(self, repo: str, number: int, *, project_root: str | Path | None=None, _visiting: set[int] | None=None, git_cache=None) -> dict:
		return IssueCloseVerifier(self).verify(repo, number, project_root=project_root, visiting=_visiting, git_cache=git_cache)
	# @used-by :func:`agent_tools.git_gate.verify_issue_workflow()`
	# @used-by :meth:`RepoGate.verify_agent_staged()`
	def verify_issue_workflow(self, relative: list[str], message: str | None=None, *, agent_context: bool=True) -> None:
		IssueWorkflowVerifier(self).verify(relative, message=message, agent_context=agent_context)
	# @used-by :func:`agent_tools.git_gate.verify_push_blob_sizes()`
	def verify_push_blob_sizes(self, stdin_lines: list[str] | None=None, *, extracted_max: int | None=None, github_max: int | None=None) -> None:
		BlobSizeValidator(self, extracted_max=extracted_max, github_max=github_max).validate(mode='push', stdin_lines=stdin_lines)
	# @used-by :func:`agent_tools.git_gate.verify_staged_blob_sizes()`
	def verify_staged_blob_sizes(self, staged_paths: list[str] | None=None, *, extracted_max: int | None=None, github_max: int | None=None) -> None:
		BlobSizeValidator(self, extracted_max=extracted_max, github_max=github_max).validate(mode='staged', staged_paths=staged_paths)
	# @used-by unused
	# @uses :func:`agent_tools.subprocess_hygiene_gate.verify_staged_subprocess_hygiene()`
	def verify_subprocess_hygiene(self, relative: list[str], *, agent_context: bool=True, use_index: bool=True) -> None:
		if agent_context and relative:
			self.__run_staged_gate('subprocess_hygiene_gate', 'verify_staged_subprocess_hygiene', self.root, relative, use_index=use_index)
	# @used-by :meth:`RepoGate.verify_agent_staged()`
	# @uses :func:`agent_tools.tdd.enforcement.verify_staged_tdd_diff()`
	def verify_tdd_commit(self, relative: list[str], message: str | None=None, *, agent_context: bool=True, use_index: bool=True) -> None:
		if agent_context and relative:
			self.__run_staged_gate('tdd_gate', 'verify_staged_tdd_diff', self.root, relative, message=message, project_root=self.tdd_project_root(), use_index=use_index)
	# @used-by :func:`agent_tools.git_gate.verify_git_write_invocation()`
	# @used-by tests/21–40/37.py::T37::t16
	# @used-by tests/21–40/37.py::T37::t18
	def verify_write_invocation(self, argv: list[str] | tuple[str, ...], *, subcommand: str | None=None, cwd: Path | None=None, agent_context: bool | None=None, policy=None) -> None:
		# 2026-12-26 "Wire SCOPE-1 policy overrides into Git hook drivers": https://github.com/dmitry-ai/harness/issues/985
		PushValidator(self).validate(argv, subcommand=subcommand, cwd=cwd, agent_context=agent_context, policy=policy)
	# 2026-12-26 "Wire SCOPE-1 policy overrides into Git hook drivers": https://github.com/dmitry-ai/harness/issues/985
	# @used-by :meth:`RepoGate.verify_agent_staged()`
	# @used-by tests/101–120/117.py::T117::t10
	# @used-by tests/241–260/251.py::T251::_stub_gate
	@staticmethod
	def filter_unwaived_paths(pol, mod_key: str, relative: list[str] | tuple[str, ...], *, extra_surfaces: tuple[str, ...]=()) -> list[str]:
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
		# 2026-12-31
		# "Unify unrestricted CLI policy across Git hooks, shim, and test firewall":
		# https://github.com/dmitry-ai/harness/issues/1487
		eff = pol.without_intrinsic_freestyle() if None is not pol and hasattr(pol, 'without_intrinsic_freestyle') else pol
		if None is eff:
			r = list(relative)
		elif eff.is_unrestricted() or any((GateEnforcementPolicy.allows_pre_tool_module(mod_key, eff, surface=s) for s in extra_surfaces)):
			r = []
		else:
			r = [p for p in relative if not GateEnforcementPolicy.allows_pre_tool_module(mod_key, eff, surface=StageAdapter.infer_surface(p))]
		return r
	# 2026-12-26 "Wire SCOPE-1 policy overrides into Git hook drivers": https://github.com/dmitry-ai/harness/issues/985
	# @used-by :meth:`Df.Harness.Git.MainCheckoutMutationSpecification.MainCheckoutMutationSpecification.__is_policy_waived()`
	# @used-by tests/101–120/117.py::T117::t10
	# @used-by tests/241–260/251.py::T251::_stub_gate
	@staticmethod
	def hook_policy_allows(pol, mod_key: str, relative: list[str] | tuple[str, ...]=(), *, extra_surfaces: tuple[str, ...]=()) -> bool:
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
		# 2026-12-31
		# "Unify unrestricted CLI policy across Git hooks, shim, and test firewall":
		# https://github.com/dmitry-ai/harness/issues/1487
		eff = pol.without_intrinsic_freestyle() if None is not pol and hasattr(pol, 'without_intrinsic_freestyle') else pol
		if None is eff:
			r = False
		elif eff.is_unrestricted() or any((GateEnforcementPolicy.allows_pre_tool_module(mod_key, eff, surface=s) for s in extra_surfaces)):
			r = True
		else:
			surfs = {StageAdapter.infer_surface(p) for p in (relative or ('',))}
			r = all((GateEnforcementPolicy.allows_pre_tool_module(mod_key, eff, surface=s) for s in surfs))
		return r
	# @used-by :meth:`RepoGate.verify_agent_staged()`
	# @used-by :meth:`RepoGate.verify_code_size_ratchet()`
	# @used-by :meth:`RepoGate.verify_subprocess_hygiene()`
	# @used-by :meth:`RepoGate.verify_tdd_commit()`
	@staticmethod
	def __run_staged_gate(mod_name: str, fn_name: str, *args, **kwargs) -> None:
		from agent_tools.subprocess_hygiene_gate import run_staged_gate
		run_staged_gate(mod_name, fn_name, *args, **kwargs)
