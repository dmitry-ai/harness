# 2026-11-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.Runtime.SnapshotPromoter import SnapshotPromoter
from Df.Harness.lib.runtime_launcher_templates import GIT_HOOK_LAUNCHER_HEADER, HOOK_RUNNER_HEADER, dfh_git_hook_shell_wrapper as git_hook_shell_wrapper
# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
from Df.Harness.lib.runtime_snapshot_ops import ARCHIVE_TARGETS as _ARCHIVE_TARGETS, DEFAULT_KEEP_RELEASES, GIT_HOOK_NAMES, NO_WINDOW as _NO_WINDOW, REQUIRED_ENTRYPOINTS, dfh_check_runtime_snapshot as check_runtime_snapshot, dfh_deploy_git_hooks as _deploy_git_hooks, dfh_effective_git_hooks_dir as effective_git_hooks_dir, dfh_ensure_repo_git_hooks as ensure_repo_git_hooks, dfh_export_git_archive as _export_git_archive, dfh_finalize_native_install, dfh_git_read as _git_read, dfh_has_git_head as _has_git_head, dfh_is_harness_code_repo as is_harness_code_repo, dfh_read_pointer as _read_pointer, dfh_rotate_releases as _rotate_releases, dfh_runtime_store_dir as runtime_store_dir, dfh_safe_extract_tar as _safe_extract_tar, dfh_set_local_hooks_path as _set_local_hooks_path, dfh_validate_staged_release
from .runtime_launchers import git_hook_launcher_source, harness_hook_runner_source
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
# 2026-12-24 "Remove default canary barrier lock and inject hang timeout overrides": https://github.com/dmitry-ai/harness/issues/880
# @used-by :func:`_validate_staged_release()`
# @used-by :func:`promote_runtime_snapshot()`
# @used-by :meth:`Df.Harness.Git.WorktreeMerger.WorktreeMerger.__make_promoter()`
def _canary_via_facade(staging: Path, *, hang_timeout_seconds: float | None=None) -> tuple[bool, str]:
	from .snapshot_canary import run_pre_tool_use_canary
	return run_pre_tool_use_canary(staging) if None is hang_timeout_seconds else run_pre_tool_use_canary(staging, hang_timeout_seconds=hang_timeout_seconds)
# @used-by unused
def _validate_staged_release(staging: Path, canonical_primary: Path, entrypoints: tuple[str, ...], *, run_canary: bool=True) -> tuple[bool, str]:
	return dfh_validate_staged_release(staging, canonical_primary, entrypoints, run_canary=run_canary, canary_fn=_canary_via_facade)
# @used-by :func:`agent_tools.git_ignore.finalize_install_result()`
# @used-by :mod:`agent_tools.runtime_snapshot`
def finalize_native_install(result: dict, primary: Path, *, check: bool) -> dict:
	return dfh_finalize_native_install(result, primary, check=check, promote_fn=promote_runtime_snapshot)
# 2026-12-24 "Remove default canary barrier lock and inject hang timeout overrides": https://github.com/dmitry-ai/harness/issues/880
# @used-by :func:`finalize_native_install()`
# @used-by :mod:`agent_tools.runtime_snapshot`
def promote_runtime_snapshot(primary: str | Path, *, store_dir: str | Path | None=None, keep: int=DEFAULT_KEEP_RELEASES, entrypoints: tuple[str, ...]=REQUIRED_ENTRYPOINTS, configure_repo_hooks: bool=True, fail_on_fallback_spike: bool=False, base_ref: str | None=None, canary_fn: Any=None, hang_timeout_seconds: float | None=None) -> dict:
	resolved_canary = canary_fn if None is not canary_fn else (_canary_via_facade if None is hang_timeout_seconds else (lambda p: _canary_via_facade(p, hang_timeout_seconds=hang_timeout_seconds)))
	return SnapshotPromoter(primary, store_dir=store_dir, keep=keep, entrypoints=entrypoints, configure_repo_hooks=configure_repo_hooks, fail_on_fallback_spike=fail_on_fallback_spike, base_ref=base_ref, canary_fn=resolved_canary).run()
__all__ = ['DEFAULT_KEEP_RELEASES', 'GIT_HOOK_LAUNCHER_HEADER', 'GIT_HOOK_NAMES', 'HOOK_RUNNER_HEADER', 'REQUIRED_ENTRYPOINTS', 'check_runtime_snapshot', 'effective_git_hooks_dir', 'ensure_repo_git_hooks', 'finalize_native_install', 'git_hook_launcher_source', 'git_hook_shell_wrapper', 'harness_hook_runner_source', 'is_harness_code_repo', 'promote_runtime_snapshot', 'runtime_store_dir']
