# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
from Df.Harness.Git.WorktreeLander import WorktreeLander
# 2026-12-24 "Fix full-anchor 900s timeout ceiling and cold-subprocess bottleneck in worktree-land": https://github.com/dmitry-ai/harness/issues/897
# @used-by :func:`agent_tools.worktree_flow.worktree_land()`
def execute_optimistic_worktree_land(main_repo: Path, wt_path: Path, branch: str, *, target_branch: str='main', run_tests: bool=True, push: bool=False, remove: bool=True, owner: str | None=None, wait_timeout: float=600.0, leases_dir: Path | None=None, workers: int | None=None, post_merge_fn=None, promote_snapshot: bool | None=None, snapshot_store: Path | None=None, tag: bool=False, max_optimistic_retries: int=2, no_tests_reason: str | None=None, git_exec_fn=None, cleanup_fn=None, health_fn=None, polyglot_test_fn=None, record_impact: bool=False, suite_timeout: float | None=None) -> dict:
	cfg = {'cleanup_fn': cleanup_fn, 'git_exec_fn': git_exec_fn, 'health_fn': health_fn, 'leases_dir': leases_dir, 'no_tests_reason': no_tests_reason, 'owner': owner, 'polyglot_test_fn': polyglot_test_fn, 'post_merge_fn': post_merge_fn, 'promote_snapshot': promote_snapshot, 'push': push, 'record_impact': bool(record_impact), 'remove': remove, 'run_tests': run_tests, 'snapshot_store': snapshot_store, 'suite_timeout': suite_timeout, 'tag': tag, 'target_branch': target_branch, 'wait_timeout': wait_timeout, 'workers': workers}
	return WorktreeLander(main_repo, wt_path, branch, cfg, max_optimistic_retries=max_optimistic_retries).land()
# 2026-12-29
# "Expose resumable cooperative worktree-land CLI ticket options":
# https://github.com/dmitry-ai/harness/issues/1273
# @used-by :func:`agent_tools.worktree_flow.dispatch_worktree_land()`
def execute_wait_ticket(main_repo: Path, ticket_id: str, opts: Mapping[str, Any] | None=None) -> dict:
	return WorktreeLander.wait_for_ticket(main_repo, ticket_id, dict(opts or {}))
# 2026-12-29
# "Expose resumable cooperative worktree-land CLI ticket options":
# https://github.com/dmitry-ai/harness/issues/1273
# @used-by :func:`agent_tools.worktree_flow._dispatch_single_with_budget()`
def execute_worktree_land_opts(main_repo: Path, wt_path: Path, branch: str, opts: Mapping[str, Any]) -> dict:
	return WorktreeLander(main_repo, wt_path, branch, dict(opts)).land()
