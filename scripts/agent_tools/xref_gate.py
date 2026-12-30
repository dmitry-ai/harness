# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Core.lib.fs import df_path_suffix
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
from Df.Harness.Gate.XrefChecker import XrefChecker
from Df.Harness.Gate.XrefPreToolGate import XrefPreToolGate
from Df.Harness.Gate.XrefStagedGate import XrefStagedGate
from Df.Harness.Gate.XrefWorktreeGate import XrefWorktreeGate
# @used-by unused
def _path_suffix(path: str | Path) -> str:
	return df_path_suffix(path)
# @used-by :mod:`agent_tools.xref_gate`
def check_file_xref_violations(path: str | Path, source: str, *, baseline_source: str | None=None) -> list[str]:
	return XrefChecker(path, source, baseline_source=baseline_source).check()
# @used-by :mod:`agent_tools.xref_gate`
def evaluate_pre_tool_use_xref(name: str, args: dict, payload: dict) -> str | None:
	return XrefPreToolGate().check(name, args, payload)
# @used-by :mod:`agent_tools.xref_gate`
def is_xref_governed_repo(repo_root: Path, staged_paths: list[str] | tuple[str, ...]=(), *, overrides_map: dict[str, str | None] | None=None) -> bool:
	return XrefChecker.is_governed_repo(repo_root, staged_paths, overrides_map=overrides_map)
# @used-by :mod:`agent_tools.xref_gate`
def verify_staged_xref(repo_root: Path, staged_paths: list[str], *, use_index: bool=True, strict: bool=False) -> list[str]:
	return XrefStagedGate(repo_root, staged_paths, use_index=use_index, strict=strict).verify()
# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__verify_rebased()`
# @used-by :mod:`agent_tools.xref_gate`
def verify_worktree_xref_changes(wt_path: Path, target_branch: str, *, strict: bool=False) -> list[str]:
	return XrefWorktreeGate(wt_path, target_branch, strict=strict).verify()
__all__ = ['check_file_xref_violations', 'evaluate_pre_tool_use_xref', 'is_xref_governed_repo', 'verify_staged_xref', 'verify_worktree_xref_changes']
