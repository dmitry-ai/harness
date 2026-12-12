# 2026-11-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Core.lib.text.starts_ends import df_starts_with
from Df.Harness.Issue.IssueFirstEvaluator import IssueFirstEvaluator
from Df.Harness.Issue.IssueFirstPreToolEvaluator import IssueFirstPreToolEvaluator
from Df.Harness.Issue.RepoInitExtractor import RepoInitExtractor
from Df.Harness.lib.issue import dfh_is_df_issue_command_text, dfh_is_excluded_meta_rel
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
# @used-by :meth:`test_df_harness_dedup_s8.DfHarnessDedupS8Tests.test_first_last_starts_with_and_is_windows_delegation_to_df()`
def _is_excluded_meta_rel(rel_posix: str) -> bool:
	return dfh_is_excluded_meta_rel(rel_posix, starts_with_fn=df_starts_with)
# 2026-12-07 "Add ExecutionReceiptRepository and migrate Issue-First gate off command regexes": https://github.com/dmitry-ai/harness/issues/565
# @used-by :func:`Df.Harness.lib.trace_effects._record_file_tool_effects()`
# @used-by :func:`Df.Harness.lib.trace_effects._record_patch_effects()`
# @used-by :func:`record_shell_issue_first_events()`
def build_code_write_issue_first_event(step: int, raw_path: str | Path, *, cwd: Path | None=None, content: str | None=None, sub_step: int | None=None, cmd_outputs=None, subagent_id: str | None=None) -> dict | None:
	return IssueFirstPreToolEvaluator.build_code_write_event(step, raw_path, cwd=cwd, content=content, sub_step=sub_step, cmd_outputs=cmd_outputs, subagent_id=subagent_id)
# @used-by :func:`build_turn_shell_issue_events()`
# @used-by :func:`record_shell_issue_first_events()`
def build_issue_action_events(step: int, cmd: str, outputs: list[str] | tuple[str, ...] | str, *, sub_step: int | None=None, subagent_id: str | None=None) -> list[dict]:
	return IssueFirstPreToolEvaluator.build_issue_action_events(step, cmd, outputs, sub_step=sub_step, subagent_id=subagent_id)
# 2026-12-12 "Exempt initial empty-repository scaffold writes in IssueFirstEvaluator": https://github.com/dmitry-ai/harness/issues/681
# @used-by :func:`build_turn_shell_issue_events()`
# @used-by :func:`record_shell_issue_first_events()`
# @used-by :meth:`Df.Harness.Issue.BgTaskRecorder.BgTaskRecorder.__record_seg_issues()`
def build_repo_init_events(step: int, cmd: str, outputs: list[str] | tuple[str, ...] | str=(), *, cwd: Path | None=None, sub_step: int | None=None, subagent_id: str | None=None, require_success: bool=True) -> list[dict]:
	return RepoInitExtractor(step, cmd, outputs, cwd=cwd, sub_step=sub_step, subagent_id=subagent_id, require_success=require_success).extract()
# 2026-12-12 "Exempt initial empty-repository scaffold writes in IssueFirstEvaluator": https://github.com/dmitry-ai/harness/issues/681
# @used-by :func:`Df.Harness.lib.completion_child_trace._handle_child_output_item()`
# @used-by :meth:`Df.Harness.Platform.Codex.TurnScanner.TurnScanner.__handle_output_row()`
# @used-by :meth:`Df.Harness.Platform.Codex.TurnScanner.TurnScanner.__handle_subagent_output()`
# @used-by :meth:`test_issue_first_initial_scaffold.IssueFirstInitialScaffoldTests.test_04_issue_first_gate_shell_and_turn_helpers()`
def build_turn_shell_issue_events(step: int, cmd: str, outputs: list[str] | tuple[str, ...] | str, *, cwd: Path | None=None, sub_step: int | None=None, subagent_id: str | None=None) -> list[dict]:
	return build_issue_action_events(step, cmd, outputs, sub_step=sub_step, subagent_id=subagent_id) + build_repo_init_events(step, cmd, outputs, cwd=cwd, sub_step=sub_step, subagent_id=subagent_id, require_success=True)
# @used-by :func:`Df.Harness.lib.completion_checks.dfh_issue_first_status()`
# @used-by :meth:`test_comment_exemption_and_denied_writes.CommentExemptionAndDeniedWritesTests.test_issue_first_skips_denied_writes_and_reads_background_task_issue_actions()`
# @used-by :meth:`test_issue_first_gate.IssueFirstGateCoreTests.test_chronological_state_machine_enforces_parent_issue_before_tests_and_code()`
# @used-by :meth:`test_issue_first_gate.IssueFirstGateCoreTests.test_user_input_seeding_accepts_referenced_open_evidence_and_rejects_closed_or_unreferenced()`
def evaluate_issue_first_events(events: list[dict] | tuple[dict, ...] | None, *, requests: list | tuple | None=None, project_root: Path | None=None) -> dict:
	return IssueFirstEvaluator(events, requests=requests, project_root=project_root).evaluate()
# @used-by :meth:`Df.Harness.Gate.IssueFirstPreToolGate.IssueFirstPreToolGate.check()`
# @used-by :meth:`test_code_fanout_gates.CodeFanoutGatesTests.test_child_subagent_blocked_when_parent_issue_closed_or_missing_evidence()`
# @used-by :meth:`test_code_fanout_gates.CodeFanoutGatesTests.test_child_subagent_inherits_verified_open_parent_from_turn_state_and_summary_db()`
# @used-by :meth:`test_code_fanout_gates.CodeFanoutGatesTests.test_missing_transcript_inheritance_and_plain_repo_commit_scope_reset()`
# @used-by :meth:`test_issue_first_gate.IssueFirstGateCoreTests.test_evaluate_pre_tool_use_issue_first_blocks_spoofing_and_enforces_live_order()`
def evaluate_pre_tool_use_issue_first(name: str, args: dict, payload: dict) -> str | None:
	return IssueFirstPreToolEvaluator(name, args, payload).evaluate()
# @used-by :meth:`test_comment_exemption_and_denied_writes.CommentExemptionAndDeniedWritesTests.test_issue_first_skips_denied_writes_and_reads_background_task_issue_actions()`
# @used-by :meth:`test_hook_trace_cache_and_watchdog.HookTraceCacheAndWatchdogTests.test_in_process_cache_shares_single_disk_read_across_pre_tool_gates()`
# @used-by :meth:`test_hook_trace_cache_and_watchdog.HookTraceCacheAndWatchdogTests.test_large_multi_megabyte_transcript_bounded_index_and_fast_append()`
# @used-by :meth:`test_hook_trace_cache_and_watchdog.HookTraceCacheAndWatchdogTests.test_lazy_proxy_clients_accept_mapping_and_skip_read_file_hydration()`
def extract_antigravity_issue_first_events(transcript_path: Path, *, cwd: Path | None=None, payload: dict | None=None, turn_key: str | None=None, turns_dir: Path | None=None) -> tuple[list[dict], list[dict]]:
	return IssueFirstPreToolEvaluator.extract_antigravity_events(transcript_path, cwd=cwd, payload=payload, turn_key=turn_key, turns_dir=turns_dir)
# @used-by :func:`is_turn_issue_shell_command()`
# @used-by :meth:`test_issue_first_gate.IssueFirstGateCoreTests.test_extract_issue_actions_recognizes_fetch_and_anti_spoofing_command_check()`
# @used-by :meth:`test_issue_preflight_and_batch.IssuePreflightAndBatchTests.test_batch_create_verifies_readback_and_action_extraction()`
def is_df_github_issue_command(cmd: str) -> bool:
	return dfh_is_df_issue_command_text(cmd)
# 2026-12-12 "Exempt initial empty-repository scaffold writes in IssueFirstEvaluator": https://github.com/dmitry-ai/harness/issues/681
# @used-by :func:`Df.Harness.lib.completion_child_trace._handle_child_call_item()`
# @used-by :meth:`Df.Harness.Platform.Codex.TurnScanner.TurnScanner.__handle_subagent_call()`
# @used-by :meth:`Df.Harness.Platform.Codex.TurnScanner.TurnScanner.__handle_tool_call_row()`
# @used-by :meth:`test_issue_first_initial_scaffold.IssueFirstInitialScaffoldTests.test_04_issue_first_gate_shell_and_turn_helpers()`
def is_turn_issue_shell_command(cmd: str) -> bool:
	return is_df_github_issue_command(cmd) or bool(RepoInitExtractor(0, cmd, (), require_success=False).extract())
# 2026-12-12 "Exempt initial empty-repository scaffold writes in IssueFirstEvaluator": https://github.com/dmitry-ai/harness/issues/681
# @used-by :func:`Df.Harness.lib.trace_effects._record_shell_issue_first()`
# @used-by :meth:`test_issue_first_initial_scaffold.IssueFirstInitialScaffoldTests.test_04_issue_first_gate_shell_and_turn_helpers()`
def record_shell_issue_first_events(target: list[dict], step_idx: int, eff_cmd: str, eff_cwd: Path, *, cmd_outputs=None, sub_step: int | None=None, subagent_id: str | None=None) -> None:
	from agent_tools.tdd_gate import shell_write_targets
	for wt in shell_write_targets(eff_cmd, cwd=eff_cwd):
		ifev = build_code_write_issue_first_event(step_idx, wt, cwd=eff_cwd, sub_step=sub_step, cmd_outputs=cmd_outputs, subagent_id=subagent_id)
		if None is not ifev:
			target.append(ifev)
	if cmd_outputs:
		target.extend(build_issue_action_events(step_idx, eff_cmd, cmd_outputs, sub_step=sub_step, subagent_id=subagent_id))
		target.extend(build_repo_init_events(step_idx, eff_cmd, cmd_outputs, cwd=eff_cwd, sub_step=sub_step, subagent_id=subagent_id, require_success=True))
# @used-by :meth:`test_issue_first_gate.IssueFirstGateCoreTests.test_resolve_issue_first_target_distinguishes_github_backed_local_and_metadata_paths()`
def resolve_issue_first_target(path: str | Path, *, content: str | None=None) -> dict | None:
	return IssueFirstPreToolEvaluator.resolve_target(path, content=content)
