# 2026-11-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Core.lib.text.starts_ends import df_starts_with
from Df.Harness.Issue.IssueFirstEvaluator import IssueFirstEvaluator
from Df.Harness.Issue.IssueFirstPreToolEvaluator import IssueFirstPreToolEvaluator
from Df.Harness.Issue.RepoInitExtractor import RepoInitExtractor
from Df.Harness.lib.issue import dfh_is_df_issue_command_text, dfh_is_excluded_meta_rel
# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
import hashlib
# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
# @used-by :func:`resolve_unmapped_code_writes()`
def _build_unmapped_event(item: dict, inits: list[dict]) -> dict | None:
	ev = build_code_write_issue_first_event(item['step'], item['raw_path'], cwd=item['cwd'], content=item['content'], sub_step=item['sub_step'], cmd_outputs=item['cmd_outputs'], subagent_id=item['subagent_id'], repo_inits=inits)
	if None is not ev and item.get('cmd_sha256'):
		ev['cmd_sha256'] = item['cmd_sha256']
	return ev
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
# @used-by unused
def _is_excluded_meta_rel(rel_posix: str) -> bool:
	return dfh_is_excluded_meta_rel(rel_posix, starts_with_fn=df_starts_with)
# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
# @used-by :func:`record_shell_issue_first_events()`
def _tag_cmd_sha(events: list[dict], start: int, eff_cmd: str, acc: dict | list | None=None) -> None:
	if eff_cmd:
		cmd_sha = hashlib.sha256(eff_cmd.encode('utf-8')).hexdigest()
		for ev in events[start:]:
			if 'code_write' == ev.get('kind'):
				ev['cmd_sha256'] = cmd_sha
		if isinstance(acc, dict):
			for item in acc.get('unmapped_code_writes') or ():
				if isinstance(item, dict) and (not item.get('cmd_sha256')) and item.get('_from_shell'):
					item['cmd_sha256'] = cmd_sha
					item.pop('_from_shell', None)
# 2026-12-07 "Add ExecutionReceiptRepository and migrate Issue-First gate off command regexes": https://github.com/dmitry-ai/harness/issues/565
# @used-by :func:`_build_unmapped_event()`
# @used-by :func:`record_code_write_issue_first_event()`
# @used-by :func:`record_shell_issue_first_events()`
def build_code_write_issue_first_event(step: int, raw_path: str | Path, *, cwd: Path | None=None, content: str | None=None, sub_step: int | None=None, cmd_outputs=None, subagent_id: str | None=None, repo_inits=()) -> dict | None:
	return IssueFirstPreToolEvaluator.build_code_write_event(step, raw_path, cwd=cwd, content=content, sub_step=sub_step, cmd_outputs=cmd_outputs, subagent_id=subagent_id, repo_inits=repo_inits)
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
# @used-by :meth:`Df.Harness.Platform.OpenCode.TurnScanner.TurnScanner.__handle_bg_shell_synthetic()`
def build_turn_shell_issue_events(step: int, cmd: str, outputs: list[str] | tuple[str, ...] | str, *, cwd: Path | None=None, sub_step: int | None=None, subagent_id: str | None=None) -> list[dict]:
	return build_issue_action_events(step, cmd, outputs, sub_step=sub_step, subagent_id=subagent_id) + build_repo_init_events(step, cmd, outputs, cwd=cwd, sub_step=sub_step, subagent_id=subagent_id, require_success=True)
# @used-by :func:`Df.Harness.lib.completion_checks.dfh_issue_first_status()`
# @used-by tests/21–40/35.py::T35::_run_bg_issue
def evaluate_issue_first_events(events: list[dict] | tuple[dict, ...] | None, *, requests: list | tuple | None=None, project_root: Path | None=None) -> dict:
	return IssueFirstEvaluator(events, requests=requests, project_root=project_root).evaluate()
# @used-by :meth:`Df.Harness.Gate.IssueFirstPreToolGate.IssueFirstPreToolGate.check()`
def evaluate_pre_tool_use_issue_first(name: str, args: dict, payload: dict) -> str | None:
	return IssueFirstPreToolEvaluator(name, args, payload).evaluate()
# @used-by unused
def extract_antigravity_issue_first_events(transcript_path: Path, *, cwd: Path | None=None, payload: dict | None=None, turn_key: str | None=None, turns_dir: Path | None=None) -> tuple[list[dict], list[dict]]:
	return IssueFirstPreToolEvaluator.extract_antigravity_events(transcript_path, cwd=cwd, payload=payload, turn_key=turn_key, turns_dir=turns_dir)
# @used-by :func:`is_turn_issue_shell_command()`
def is_df_github_issue_command(cmd: str) -> bool:
	return dfh_is_df_issue_command_text(cmd)
# 2026-12-12 "Exempt initial empty-repository scaffold writes in IssueFirstEvaluator": https://github.com/dmitry-ai/harness/issues/681
# @used-by :func:`Df.Harness.lib.completion_child_trace._handle_child_call_item()`
# @used-by :meth:`Df.Harness.Platform.Codex.TurnScanner.TurnScanner.__handle_subagent_call()`
# @used-by :meth:`Df.Harness.Platform.Codex.TurnScanner.TurnScanner.__handle_tool_call_row()`
def is_turn_issue_shell_command(cmd: str) -> bool:
	return is_df_github_issue_command(cmd) or bool(RepoInitExtractor(0, cmd, (), require_success=False).extract())
# 2026-12-12 "Unify pre-git-init target resolution across PreToolUse and IssueFirstEvaluator": https://github.com/dmitry-ai/harness/issues/682
# @used-by :func:`Df.Harness.lib.trace_effects._record_file_tool_effects()`
# @used-by :func:`Df.Harness.lib.trace_effects._record_patch_effects()`
# @used-by :func:`record_shell_issue_first_events()`
def record_code_write_issue_first_event(acc: dict, step_idx: int, raw_path: str | Path, *, cwd: Path | None=None, content: str | None=None, sub_step: int | None=None, cmd_outputs=None, subagent_id: str | None=None) -> None:
	from agent_tools.tdd.events import is_denied_write_output
	inits = [ev for ev in acc.get('issue_first_events') or () if 'repo_init' == ev.get('kind')]
	ifev = build_code_write_issue_first_event(step_idx, raw_path, cwd=cwd, content=content, sub_step=sub_step, cmd_outputs=cmd_outputs, subagent_id=subagent_id, repo_inits=inits)
	if None is not ifev:
		acc['issue_first_events'].append(ifev)
	elif not is_denied_write_output(cmd_outputs):
		acc.setdefault('unmapped_code_writes', []).append({'step': int(step_idx), 'raw_path': raw_path, 'cwd': cwd, 'content': content, 'sub_step': sub_step, 'cmd_outputs': cmd_outputs, 'subagent_id': subagent_id})
# 2026-12-12 "Exempt initial empty-repository scaffold writes in IssueFirstEvaluator": https://github.com/dmitry-ai/harness/issues/681
# 2026-12-12 "Unify pre-git-init target resolution across PreToolUse and IssueFirstEvaluator": https://github.com/dmitry-ai/harness/issues/682
# @used-by :func:`Df.Harness.lib.trace_effects._record_shell_issue_first()`
# @used-by tests/61–80/68.py::T68::t10
# @used-by tests/61–80/68.py::T68::t5
def record_shell_issue_first_events(acc_or_list, step_idx: int, eff_cmd: str, eff_cwd: Path, *, cmd_outputs=None, sub_step: int | None=None, subagent_id: str | None=None) -> None:
	from agent_tools.tdd_gate import shell_write_targets
	target = acc_or_list['issue_first_events'] if isinstance(acc_or_list, dict) else acc_or_list
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	start = len(target)
	for wt in shell_write_targets(eff_cmd, cwd=eff_cwd):
		if isinstance(acc_or_list, dict):
			u_before = len(acc_or_list.get('unmapped_code_writes') or ())
			record_code_write_issue_first_event(acc_or_list, step_idx, wt, cwd=eff_cwd, sub_step=sub_step, cmd_outputs=cmd_outputs, subagent_id=subagent_id)
			for item in (acc_or_list.get('unmapped_code_writes') or ())[u_before:]:
				item['_from_shell'] = True
		else:
			ifev = build_code_write_issue_first_event(step_idx, wt, cwd=eff_cwd, sub_step=sub_step, cmd_outputs=cmd_outputs, subagent_id=subagent_id)
			if None is not ifev:
				target.append(ifev)
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	_tag_cmd_sha(target, start, eff_cmd, acc_or_list)
	if cmd_outputs:
		target.extend(build_issue_action_events(step_idx, eff_cmd, cmd_outputs, sub_step=sub_step, subagent_id=subagent_id))
		target.extend(build_repo_init_events(step_idx, eff_cmd, cmd_outputs, cwd=eff_cwd, sub_step=sub_step, subagent_id=subagent_id, require_success=True))
# @used-by unused
def resolve_issue_first_target(path: str | Path, *, content: str | None=None) -> dict | None:
	return IssueFirstPreToolEvaluator.resolve_target(path, content=content)
# 2026-12-12 "Unify pre-git-init target resolution across PreToolUse and IssueFirstEvaluator": https://github.com/dmitry-ai/harness/issues/682
# @used-by :func:`Df.Harness.lib.trace_effects.dfh_merge_turn_accumulators()`
# @used-by :meth:`Df.Harness.Platform.Codex.TurnScanner.TurnScanner.__finalize_turn()`
# @used-by :meth:`Df.Harness.Platform.OpenCode.TurnScanner.TurnScanner.__finalize_turn()`
# @used-by tests/61–80/68.py::T68::t10
def resolve_unmapped_code_writes(acc: dict, extra_unmapped=None) -> None:
	events = acc.get('issue_first_events')
	pending = list(acc.pop('unmapped_code_writes', ()) or ()) + list(extra_unmapped or ())
	if isinstance(events, list) and pending:
		inits = [ev for ev in events if isinstance(ev, dict) and 'repo_init' == ev.get('kind')]
		if inits:
			added = [ev for item in pending if None is not (ev := _build_unmapped_event(item, inits))]
			if added:
				events.extend(added)
				events.sort(key=lambda e: (int(e.get('step', 0)), int(e.get('sub_step', -1)), 0 if 'issue_action' == e.get('kind') else 1))
