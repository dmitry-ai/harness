# 2026-11-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
from Df.Core.lib.array.other.unique_fast import dfa_unique_fast
from Df.Harness.Tdd.CommandInspector import CommandInspector
# @used-by :mod:`agent_tools.tdd.commands`
def _extract_cmd_paths(seg: str) -> list[str]:
	return CommandInspector.extract_cmd_paths(seg)
# @used-by :mod:`agent_tools.tdd.commands`
def _mask_quoted(seg: str) -> str:
	return CommandInspector.mask_quoted(seg)
# @used-by :mod:`agent_tools.tdd.commands`
def _single_test_file_in_args(seg: str) -> bool:
	return CommandInspector.single_test_file_in_args(seg)
# @used-by :mod:`agent_tools.tdd.commands`
# @used-by :mod:`agent_tools.tdd_gate`
# @used-by :mod:`agent_tools.tdd`
def classify_test_command(cmd: str, *, scope_root: Path | None=None) -> dict:
	return CommandInspector(cmd, scope_root=scope_root, unique_fn=dfa_unique_fast).classify_test_command()
# @used-by :func:`Df.Harness.lib.trace_effects._record_shell_tdd()`
# @used-by :mod:`agent_tools.tdd.commands`
# @used-by :mod:`agent_tools.tdd_gate`
# @used-by :mod:`agent_tools.tdd`
# @used-by tests/21–40/27.py::T27::t3
def shell_code_write_targets(cmd: str, *, cwd: Path | None=None) -> list[Path]:
	return CommandInspector.shell_code_write_targets(cmd, cwd=cwd)
# @used-by :mod:`agent_tools.tdd.commands`
# @used-by :mod:`agent_tools.tdd_gate`
# @used-by :mod:`agent_tools.tdd`
def shell_test_delete_targets(cmd: str, *, cwd: Path | None=None) -> list[Path]:
	return CommandInspector.shell_test_delete_targets(cmd, cwd=cwd)
# @used-by :func:`Df.Harness.lib.hook_opencode_pretool_ops._cached_shell_writes()`
# @used-by :func:`agent_tools.issue_first_gate.record_shell_issue_first_events()`
# @used-by :meth:`Df.Harness.Issue.IssueFirstBgScanner.IssueFirstBgScanner.__handle_run_command()`
# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.__can_skip_without_transcript()`
# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.__collect_pending_targets()`
# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.__evaluate_opencode()`
# @used-by :mod:`agent_tools.tdd.commands`
# @used-by :mod:`agent_tools.tdd_gate`
# @used-by :mod:`agent_tools.tdd`
# @used-by tests/21–40/27.py::T27::t3
def shell_write_targets(cmd: str, *, cwd: Path | None=None, classifications: tuple[str, ...] | None=None) -> list[Path]:
	return CommandInspector.shell_write_targets(cmd, cwd=cwd, classifications=classifications)
# @used-by :mod:`agent_tools.tdd.commands`
def unwrap_watchdog_prefix(seg: str) -> str:
	return CommandInspector.unwrap_watchdog_prefix(seg)
# 2026-12-07 "Implement PytestReceiptPlugin and migrate remaining command consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
__all__ = ['_extract_cmd_paths', '_mask_quoted', '_single_test_file_in_args', 'classify_test_command', 'shell_code_write_targets', 'shell_test_delete_targets', 'shell_write_targets', 'unwrap_watchdog_prefix']
