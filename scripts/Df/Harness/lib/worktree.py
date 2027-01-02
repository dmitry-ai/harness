# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Git.HostPathNormalizer import HostPathNormalizer
import subprocess
_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
# 2026-12-23 "Add observability for snapshot_promote failures and timeout_fallback/timeout_deny spikes (WT-6)": https://github.com/dmitry-ai/harness/issues/842
# @used-by :func:`agent_tools.worktree_flow._attach_land_telemetry()`
# @used-by :func:`dfh_fail_land()`
# @used-by :meth:`Df.Harness.Git.WorktreeMerger.WorktreeMerger.__push_and_finish()`
def dfh_attach_land_telemetry(result: dict, plan: dict | None) -> dict:
	if None is not plan:
		from agent_tools.tdd.diff_executability import format_land_diff_telemetry
		result.update(format_land_diff_telemetry(plan))
	snap_warns = dfh_collect_snapshot_warnings(result.get('runtime_snapshot'))
	if snap_warns:
		warns = list(result.get('warnings') or ())
		for msg in snap_warns:
			if msg not in warns:
				warns.append(msg)
		result['warnings'] = warns
	return result
# 2026-12-23 "Add observability for snapshot_promote failures and timeout_fallback/timeout_deny spikes (WT-6)": https://github.com/dmitry-ai/harness/issues/842
# @used-by :func:`dfh_attach_land_telemetry()`
def dfh_collect_snapshot_warnings(snap: dict | None) -> list[str]:
	r: list[str] = []
	fb = snap.get('fallback_audit') if isinstance(snap, dict) else None
	if isinstance(fb, dict) and bool(fb.get('spike_detected')):
		cnt, thr = (fb.get('new_timeout_count', 0), fb.get('threshold', 0))
		since = fb.get('since') or 'start'
		r.append(f'Runtime snapshot fallback TimeoutError spike detected ({cnt} >= {thr} since {since}); hotfix landing allowed because fail_on_fallback_spike=False')
	return r
# @used-by :func:`agent_tools.worktree_flow._fail_land()`
# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.__fail()`
# @used-by :meth:`Df.Harness.Git.LandTimeoutEscalationSpecification.LandTimeoutEscalationSpecification.__evaluate_unrelated()`
# @used-by :meth:`Df.Harness.Git.LandTimeoutEscalationSpecification.LandTimeoutEscalationSpecification.__sibling_wait_or_err()`
# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__land_under_lease()`
# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__pending_or_timeout()`
# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__preflight()`
# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__terminal_payload()`
# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.wait_for_ticket()`
# @used-by :meth:`Df.Harness.Git.WorktreeMerger.WorktreeMerger.__merge_with_lease_token()`
# @used-by :meth:`Df.Harness.Git.WorktreeMerger.WorktreeMerger.__push_and_finish()`
# @used-by :meth:`Df.Harness.Git.WorktreeMerger.WorktreeMerger.merge()`
# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__fail_land()`
def dfh_fail_land(main_repo: Path, wt_path: Path, branch: str, stage: str, error: str, *, test_runs: int=0, test_result: dict | None=None, plan: dict | None=None) -> dict:
	return dfh_attach_land_telemetry({'valid': False, 'landed': False, 'stage': stage, 'error': error, 'main_repo': main_repo.as_posix(), 'worktree': wt_path.as_posix(), 'branch': branch, 'test_runs': test_runs, 'test_result': test_result}, plan)
# @used-by :func:`agent_tools.worktree_flow.git_config_file()`
# @used-by :func:`dfh_has_origin_remote()`
# @used-by :meth:`Df.Apps.Magento.ModuleRelease.ModuleReleaseSpecification.ModuleReleaseSpecification.__read_origin_config()`
# @used-by :meth:`Df.Harness.Arch.RepoReceiptSpecification.RepoReceiptSpecification.repo_slug()`
# @used-by :meth:`Df.Harness.Git.ReleaseTagPublisher.ReleaseTagPublisher.read_origin_target()`
# @used-by :meth:`Df.Harness.Issue.PendingRepoResolver.PendingRepoResolver.__has_configured_remote()`
# @used-by :meth:`Df.Harness.Issue.RepoLocator.RepoLocator.__config_may_have_origin()`
# @used-by :meth:`Df.Harness.Issue.RepoLocator.RepoLocator.extract_config_slugs()`
def dfh_git_config_file(code_repo: Path) -> Path:
	from Df.Harness.Git.RepoGate import RepoGate
	resolved = Path(code_repo).resolve()
	dot_git = resolved / '.git'
	return (RepoGate(resolved).main_repo() / '.git/config') if dot_git.is_file() else (dot_git / 'config')
# @used-by :func:`agent_tools.worktree_flow._git_exec()`
# @used-by :meth:`Df.Harness.Config.SharedNativeWorktreeSyncer.SharedNativeWorktreeSyncer.sync_and_amend()`
# @used-by :meth:`Df.Harness.Git.BatchReplayEngine.BatchReplayEngine.__init__()`
# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.__init__()`
# @used-by :meth:`Df.Harness.Git.MainGeneratedManifestCleaner.MainGeneratedManifestCleaner.__init__()`
# @used-by :meth:`Df.Harness.Git.WorktreeCleaner.WorktreeCleaner.__init__()`
# @used-by :meth:`Df.Harness.Git.WorktreeCreator.WorktreeCreator.__init__()`
# @used-by :meth:`Df.Harness.Git.WorktreeDiffBaseSpecification.WorktreeDiffBaseSpecification.__run_git()`
# @used-by :meth:`Df.Harness.Git.WorktreeMerger.WorktreeMerger.__init__()`
# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__init__()`
# @used-by :meth:`Df.Harness.Migrate.V3ProjectMigrator.V3ProjectMigrator.__init__()`
# @used-by tests/61–80/78.py::T78::t7
# @used-by tests/61–80/78.py::T78::t8
def dfh_git_exec(repo: Path, *args: str, timeout: int=300) -> subprocess.CompletedProcess:
	return subprocess.run(['git', '-C', str(Path(repo).resolve()), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', check=False, timeout=timeout, creationflags=_NO_WINDOW)
# @used-by :func:`agent_tools.repo_tags.has_origin_remote()`
# @used-by :meth:`Df.Harness.Git.CommitTagger.CommitTagger.ensure()`
# @used-by :meth:`Df.Harness.Git.RetroTagger.RetroTagger.run()`
def dfh_has_origin_remote(repo: Path, *, remote: str='origin') -> bool:
	cfg = dfh_git_config_file(repo)
	if cfg.is_file():
		r = f'[remote "{remote}"]' in cfg.read_text(encoding='utf-8', errors='replace')
	else:
		from Df.Harness.Git.RepoGate import RepoGate
		r = 0 == RepoGate(repo).run_read(['remote', 'get-url', remote], check=False).returncode
	return r
# @used-by :func:`agent_tools.git_ignore.prepare_worktrees_base_dir()`
# @used-by :meth:`Df.Harness.Git.WorktreeCreator.WorktreeCreator.begin()`
# @used-by :meth:`Df.Harness.Git.WorktreeTransaction.WorktreeTransaction.create()`
def dfh_prepare_worktrees_base_dir(repo: Path | str, *, worktrees_dir: Path | str | None=None) -> tuple[Path, dict]:
	from Df.Harness.Git.WorktreeExcludeManager import WorktreeExcludeManager
	if None is not worktrees_dir:
		base = HostPathNormalizer(str(worktrees_dir)).normalize().resolve()
	else:
		from agent_tools.path_registry import project_paths
		base = project_paths(Path(repo).resolve()).worktrees_dir.resolve()
	return (base, WorktreeExcludeManager(base).ensure())
