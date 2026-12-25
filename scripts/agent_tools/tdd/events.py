# 2026-11-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
from Df.Harness.Tdd.EventsExtractor import EventsExtractor
# @used-by :mod:`agent_tools.tdd.events`
def _antigravity_segment_is_interrupted(seg_rows: list[dict]) -> bool:
	return EventsExtractor.antigravity_segment_is_interrupted(seg_rows)
# @used-by :mod:`agent_tools.tdd.events`
def _is_git_commit_command(cmd: str, *, cwd: Path | None=None) -> tuple[bool, Path | None]:
	return EventsExtractor.is_git_commit_command(cmd, cwd=cwd)
# @used-by :meth:`Df.Harness.Issue.IssueFirstBgScanner.IssueFirstBgScanner.__dispatch_single_call()`
# @used-by :mod:`agent_tools.tdd.events`
def _normalize_args_dict(raw_args) -> dict:
	return EventsExtractor.normalize_args_dict(raw_args)
# @used-by :mod:`agent_tools.tdd.events`
def _unwrap_arg_value(val):
	return EventsExtractor.unwrap_arg_value(val)
# @used-by :func:`Df.Harness.lib.trace_effects._record_shell_tdd()`
# @used-by :mod:`agent_tools.tdd.events`
# @used-by :mod:`agent_tools.tdd_gate`
# @used-by :mod:`agent_tools.tdd`
def build_command_tdd_event(step: int, cmd: str, outputs: list[str] | tuple[str, ...] | str, *, cwd: Path | None=None, scope_hint: Path | None=None, sub_step: int | None=None, subagent_id: str | None=None) -> dict:
	return EventsExtractor.build_command_event(step, cmd, outputs, cwd=cwd, scope_hint=scope_hint, sub_step=sub_step, subagent_id=subagent_id)
# @used-by :mod:`agent_tools.tdd.events`
# @used-by :mod:`agent_tools.tdd_gate`
# @used-by :mod:`agent_tools.tdd`
def build_file_write_tdd_event(step: int, raw_path: str | Path, *, cwd: Path | None=None, content: str | None=None, sub_step: int | None=None, subagent_id: str | None=None) -> dict:
	return EventsExtractor.build_file_write_event(step, raw_path, cwd=cwd, content=content, sub_step=sub_step, subagent_id=subagent_id)
# 2026-12-07 "Add PytestReceiptPlugin, TDD/worktree receipts, and migrate remaining consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
# @used-by :func:`agent_tools.tdd.enforcement.evaluate_pre_tool_use_tdd()`
# @used-by :meth:`Df.Harness.Tdd.Enforcement.Enforcement.__load_pre_tool_tdd_state()`
# @used-by :mod:`agent_tools.tdd.events`
# @used-by :mod:`agent_tools.tdd_gate`
# @used-by :mod:`agent_tools.tdd`
def extract_antigravity_tdd_events(transcript_path: Path, *, cwd: Path | None=None, payload: dict | None=None, turn_key: str | None=None, turns_dir: Path | None=None) -> list[dict]:
	return EventsExtractor(transcript_path, cwd=cwd, payload=payload, turn_key=turn_key, turns_dir=turns_dir).extract()
# @used-by :func:`agent_tools.issue_first_gate.record_code_write_issue_first_event()`
# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.build_code_write_event()`
# @used-by :mod:`agent_tools.tdd.events`
def is_denied_write_output(outputs) -> bool:
	return EventsExtractor.is_denied_write_output(outputs)
# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
# @used-by :func:`Df.Harness.lib.hook_opencode_pretool_ops._append_oc_tdd_shell()`
# @used-by :func:`Df.Harness.lib.hook_opencode_pretool_ops._append_oc_tdd_writes()`
# @used-by :mod:`agent_tools.tdd.events`
def record_tdd_tool_write_event(acc: dict, step: int, raw_path: str | Path, *, cwd: Path | None=None, content: str | None=None, cmd_outputs=None, sub_step: int | None=None, subagent_id: str | None=None, non_executable: bool | None=None, non_executable_source: str | None=None, tool: str | None=None) -> dict | None:
	return EventsExtractor.record_tool_write_event(acc, step, raw_path, cwd=cwd, content=content, cmd_outputs=cmd_outputs, sub_step=sub_step, subagent_id=subagent_id, non_executable=non_executable, non_executable_source=non_executable_source, tool=tool)
__all__ = ['_antigravity_segment_is_interrupted', '_is_git_commit_command', '_normalize_args_dict', '_unwrap_arg_value', 'build_command_tdd_event', 'build_file_write_tdd_event', 'extract_antigravity_tdd_events', 'is_denied_write_output', 'record_tdd_tool_write_event']
