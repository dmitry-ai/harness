# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
from Df.Harness.Gate.IssueCommentChecker import IssueCommentChecker
from Df.Harness.Gate.IssueCommentPreToolGate import IssueCommentPreToolGate
from Df.Harness.Gate.IssueCommentStagedGate import IssueCommentStagedGate
# @used-by :mod:`agent_tools.issue_comment_gate`
def check_issue_comment_violations(path: str | Path, source: str, *, baseline_source: str | None=None) -> list[str]:
	return IssueCommentChecker(path, source, baseline_source=baseline_source).check()
# @used-by :mod:`agent_tools.issue_comment_gate`
def evaluate_pre_tool_use_issue_comment(name: str, args: dict, payload: dict) -> str | None:
	return IssueCommentPreToolGate().check(name, args, payload)
# @used-by :mod:`agent_tools.issue_comment_gate`
def verify_staged_issue_comment_placement(repo_root: Path, staged_paths: list[str], *, use_index: bool=True) -> list[str]:
	return IssueCommentStagedGate(repo_root, staged_paths, use_index=use_index).verify()
__all__ = ['check_issue_comment_violations', 'evaluate_pre_tool_use_issue_comment', 'verify_staged_issue_comment_placement']
