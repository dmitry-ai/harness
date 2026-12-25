# 2026-12-12 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
# 2026-12-13 "Eliminate redundant OpenCode PreToolUse scanning and outcome regex overhead": https://github.com/dmitry-ai/harness/issues/698
from Df.Harness.Platform.OpenCode.PreToolSnapshotCache import PreToolSnapshotCache
from Df.Harness.lib.oc_turn_window import dfh_oc_collect_or_empty
# 2026-12-12 "Support OpenCode sessions in Harness lifecycle and PreToolUse hooks": https://github.com/dmitry-ai/harness/issues/692
# @used-by :func:`_collect_oc_issue_first_from_parts()`
# @used-by :func:`_collect_oc_tdd_from_parts()`
def _ms_to_iso(raw_ms: Any) -> str | None:
	r: str | None = None
	if isinstance(raw_ms, (int, float)) and (not isinstance(raw_ms, bool)) and 0 < raw_ms:
		r = datetime.fromtimestamp(float(raw_ms) / 1000.0, tz=timezone.utc).isoformat()
	return r
# @used-by :func:`dfh_oc_extract_issue_first_events()`
# @used-by :func:`dfh_oc_extract_tdd_events()`
def _resolve_scanner_root(sess_dir: str, cwd: Path | None, data_dir: Path) -> Path:
	if sess_dir and Path(sess_dir).is_dir():
		r = Path(sess_dir).resolve()
	elif None is not cwd and cwd.exists():
		from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
		r = HookWorkspaceLocator.unwrap_project_root(cwd)
	else:
		r = data_dir
	return r
# 2026-12-12 "Harden live OpenCode self-hosting latency and worker isolation": https://github.com/dmitry-ai/harness/issues/695
_SHELL_TOOLS = frozenset({'exec', 'exec_command', 'run_command', 'shell'})
_SUBAGENT_TOOLS = frozenset({'invoke_subagent', 'spawn_agent', 'subagent'})
_WRITE_TOOLS = frozenset({'edit', 'edit_file', 'multi_replace_file_content', 'replace_file_content', 'write', 'write_file', 'write_to_file'})
# @used-by :func:`_append_oc_issue_first_shell()`
# @used-by :func:`_append_oc_tdd_shell()`
def _cached_shell_writes(cmd: str, eff_cwd: Path, cache: dict[tuple[str, str], list[Path]], *, code_only: bool) -> list[Path]:
	key = (cmd, str(eff_cwd))
	if key not in cache:
		from agent_tools.tdd_gate import shell_write_targets
		cache[key] = shell_write_targets(cmd, cwd=eff_cwd)
	raw = cache[key]
	if not code_only:
		r = raw
	else:
		from Df.Harness.Tdd.CodeClassifier import CodeClassifier
		r = [p for p in raw if 'production' == CodeClassifier(p).classify()]
	return r
# @used-by :func:`_collect_oc_issue_first_from_parts()`
def _append_oc_issue_first_shell(seq: int, ordinal: int | None, name: str, args: dict[str, Any], pdata: dict[str, Any], eff_root: Path, events: list[dict[str, Any]], shell_writes: dict[tuple[str, str], list[Path]]) -> None:
	from Df.Harness.Issue.IssueFirstPreToolEvaluator import IssueFirstPreToolEvaluator
	from Df.Harness.Issue.RepoInitExtractor import RepoInitExtractor
	from Df.Harness.lib.oc_db import dfh_oc_part_output_text
	cmd, eff_cwd = _oc_shell_cmd_and_cwd(name, args, eff_root)
	out_full = dfh_oc_part_output_text(pdata)
	outs = [out_full] if out_full else []
	inits = [ev for ev in events if 'repo_init' == ev.get('kind')]
	for wt in _cached_shell_writes(cmd, eff_cwd, shell_writes, code_only=False):
		ev = IssueFirstPreToolEvaluator.build_code_write_event(seq, wt, cwd=eff_cwd, sub_step=ordinal, cmd_outputs=outs, repo_inits=inits)
		if None is not ev:
			events.append(ev)
	if outs:
		events.extend(IssueFirstPreToolEvaluator.build_issue_action_events(seq, cmd, outs, sub_step=ordinal))
		events.extend(RepoInitExtractor(seq, cmd, outs, cwd=eff_cwd, sub_step=ordinal, require_success=True).extract())
# 2026-12-13 "Eliminate redundant OpenCode PreToolUse scanning and outcome regex overhead": https://github.com/dmitry-ai/harness/issues/698
# @used-by :func:`_append_oc_issue_first_writes()`
def _build_oc_write_event(seq: int, ordinal: int | None, raw_p: str, content: str | None, eff_root: Path, inits: list[dict[str, Any]], write_cache: dict[tuple[str, str], dict[str, Any] | None]) -> dict[str, Any] | None:
	from Df.Harness.Issue.IssueFirstPreToolEvaluator import IssueFirstPreToolEvaluator
	if inits or None is not content:
		r = IssueFirstPreToolEvaluator.build_code_write_event(seq, raw_p, cwd=eff_root, content=content, sub_step=ordinal, repo_inits=inits)
	else:
		ckey = (raw_p, str(eff_root))
		if ckey not in write_cache:
			write_cache[ckey] = IssueFirstPreToolEvaluator.build_code_write_event(0, raw_p, cwd=eff_root)
		tmpl = write_cache[ckey]
		r = {**tmpl, 'step': int(seq), **({'sub_step': int(ordinal)} if None is not ordinal else {})} if None is not tmpl else None
	return r
# @used-by :func:`_collect_oc_issue_first_from_parts()`
def _append_oc_issue_first_writes(seq: int, ordinal: int | None, name: str, args: dict[str, Any], eff_root: Path, events: list[dict[str, Any]], write_cache: dict[tuple[str, str], dict[str, Any] | None]) -> None:
	targets = _oc_part_write_targets(name, args)
	if targets:
		inits = [ev for ev in events if 'repo_init' == ev.get('kind')]
		for raw_p, content in targets:
			ev = _build_oc_write_event(seq, ordinal, raw_p, content, eff_root, inits, write_cache)
			if None is not ev:
				events.append(ev)
# 2026-12-13 "Eliminate redundant OpenCode PreToolUse scanning and outcome regex overhead": https://github.com/dmitry-ai/harness/issues/698
# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
# @used-by :func:`_append_oc_tdd_shell()`
# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_17_r8_subagent_steps_opencode_isolation_and_child_trace_generic_skip()`
# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_18_r9_standard_runners_compound_wrapper_and_classify_invocation()`
# @used-by :meth:`test_tdd_write_classification_and_retired_worktree.TddWriteClassificationAndRetiredWorktreeTests.test_07_opencode_write_only_cleanup_anchor_mixed_case_subagent_and_skip_lookup()`
def _build_oc_tdd_cmd_event(seq: int, ordinal: int | None, cmd: str, outs: list[str], eff_cwd: Path, *, pdata: Mapping[str, Any] | None=None) -> dict[str, Any] | None:
	from Df.Harness.Command.CommandParser import CommandParser
	from Df.Harness.Tdd.CommandInspector import CommandInspector
	from Df.Harness.Tdd.EventsExtractor import EventsExtractor
	from Df.Harness.Tdd.OutcomeParser import OutcomeParser
	r, res_cwd = (None, Path(eff_cwd).resolve())
	is_commit, commit_repo = EventsExtractor.is_git_commit_command(cmd, cwd=res_cwd)
	rebase_act, rebase_repo = EventsExtractor.is_git_rebase_command(cmd, cwd=res_cwd)
	test_info = CommandInspector(cmd).classify_test_command()
	is_heavy = is_commit or None is not rebase_act or bool(test_info.get('is_test_cmd'))
	invs = () if is_heavy else CommandParser.parse_all(cmd)
	# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
	keep_light = bool(invs) and any(('git' != inv.executable and ('harness' != (cls_ := CommandParser.classify_invocation(inv) or ('', ''))[0] or 'worktree-cleanup' == cls_[1]) for inv in invs))
	if is_heavy or keep_light:
		out_d = OutcomeParser(outs).parse() if is_heavy else _oc_light_outcome(pdata)
		r = {'cmd': cmd, 'commit_scope': str(commit_repo) if None is not commit_repo else None, 'cwd': str(res_cwd), 'is_git_commit': is_commit, 'kind': 'command', 'outcome': out_d, 'step': int(seq), 'test_info': test_info, **({'git_rebase_action': rebase_act, 'rebase_scope': str(rebase_repo) if None is not rebase_repo else None} if None is not rebase_act else {}), **({'sub_step': int(ordinal)} if None is not ordinal else {})}
	return r
# @used-by :func:`_collect_oc_tdd_from_parts()`
def _append_oc_tdd_shell(seq: int, ordinal: int | None, name: str, args: dict[str, Any], pdata: dict[str, Any], eff_root: Path, acc: dict[str, list[dict[str, Any]]], shell_writes: dict[tuple[str, str], list[Path]]) -> None:
	from Df.Harness.lib.oc_db import dfh_oc_part_output_text
	from agent_tools.tdd.events import record_tdd_tool_write_event
	cmd, eff_cwd = _oc_shell_cmd_and_cwd(name, args, eff_root)
	out_full = dfh_oc_part_output_text(pdata)
	outs = [out_full] if out_full else []
	for wt in _cached_shell_writes(cmd, eff_cwd, shell_writes, code_only=True):
		record_tdd_tool_write_event(acc, seq, wt, cwd=eff_cwd, cmd_outputs=outs, sub_step=ordinal, tool='shell')
	# 2026-12-13 "Eliminate redundant OpenCode PreToolUse scanning and outcome regex overhead": https://github.com/dmitry-ai/harness/issues/698
	# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
	if cmd.strip() and None is not (ev := _build_oc_tdd_cmd_event(seq, ordinal, cmd, outs, eff_cwd, pdata=pdata)):
		acc['tdd_events'].append(ev)
# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
# @used-by :func:`_collect_oc_tdd_from_parts()`
def _append_oc_tdd_writes(seq: int, ordinal: int | None, name: str, args: dict[str, Any], eff_root: Path, acc: dict[str, list[dict[str, Any]]]) -> None:
	targets = _oc_part_write_targets(name, args)
	if targets:
		from agent_tools.tdd.events import record_tdd_tool_write_event
		is_new = name.endswith(('write_file', 'write_to_file')) and (not bool(args.get('Overwrite'))) and (not bool(args.get('Append')))
		eff_tool = 'apply_patch' if 'patch' == name or 'apply_patch' in name else name
		for raw_p, content in targets:
			non_exec = False if is_new and None is not content else None
			record_tdd_tool_write_event(acc, seq, raw_p, cwd=eff_root, content=content, sub_step=ordinal, non_executable=non_exec, non_executable_source='heuristic' if False is non_exec else None, tool=eff_tool)
# @used-by :func:`dfh_oc_extract_issue_first_events()`
def _collect_oc_issue_first_from_parts(parts: list[tuple[int, int | None, dict[str, Any], Any]], eff_root: Path, shell_writes: dict[tuple[str, str], list[Path]] | None=None) -> tuple[list[dict[str, Any]], dict[int, str], bool, bool]:
	events, step_ts, sw_cache, write_cache = ([], {}, {} if None is shell_writes else shell_writes, {})
	has_shell, has_sub = (False, False)
	for seq, ordinal, pdata, m_ts in parts:
		if seq not in step_ts and None is not (iso := _ms_to_iso(m_ts)):
			step_ts[seq] = iso
		unpacked = _unpack_oc_tool_part(pdata)
		if None is unpacked:
			continue
		name, args = unpacked
		if name in _SHELL_TOOLS or name.endswith(('exec_command', 'run_command')):
			has_shell = True
			_append_oc_issue_first_shell(seq, ordinal, name, args, pdata, eff_root, events, sw_cache)
		elif name in _SUBAGENT_TOOLS or name.endswith(('invoke_subagent', 'spawn_agent')):
			has_sub = True
		else:
			_append_oc_issue_first_writes(seq, ordinal, name, args, eff_root, events, write_cache)
	return (events, step_ts, has_shell, has_sub)
# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
# @used-by :func:`dfh_oc_extract_tdd_events()`
def _collect_oc_tdd_from_parts(parts: list[tuple[int, int | None, dict[str, Any], Any]], eff_root: Path, shell_writes: dict[tuple[str, str], list[Path]] | None=None, *, sub_steps: set[int] | None=None, denied_writes: list[tuple[int, str, str]] | None=None) -> tuple[list[dict[str, Any]], dict[int, str], bool, bool]:
	acc: dict[str, list[dict[str, Any]]] = {'tdd_events': []}
	step_ts, sw_cache, has_shell, has_sub = ({}, {} if None is shell_writes else shell_writes, False, False)
	for seq, ordinal, pdata, m_ts in parts:
		if seq not in step_ts and None is not (iso := _ms_to_iso(m_ts)):
			step_ts[seq] = iso
		if None is (unpacked := _unpack_oc_tool_part(pdata)):
			_record_oc_denied_write(seq, pdata, eff_root, denied_writes)
		else:
			name, args = unpacked
			if name in _SHELL_TOOLS or name.endswith(('exec_command', 'run_command')):
				has_shell = True
				_append_oc_tdd_shell(seq, ordinal, name, args, pdata, eff_root, acc, sw_cache)
			elif name in _SUBAGENT_TOOLS or name.endswith(('invoke_subagent', 'spawn_agent')):
				has_sub = True
				sub_steps.add(seq) if None is not sub_steps else None
			else:
				_append_oc_tdd_writes(seq, ordinal, name, args, eff_root, acc)
	return (acc['tdd_events'], step_ts, has_shell, has_sub)
# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
# @used-by :func:`dfh_oc_extract_issue_first_events()`
# @used-by :func:`dfh_oc_extract_tdd_events()`
def _merge_oc_receipts(kind: str, events: list[dict], payload: Mapping[str, Any], cwd: Path | None, root_p: str | None, real_id: str, parent_ts: str | None, start_iso: str | None, step_ts: dict[int, str], *, subagent_steps: set[int] | None=None, has_run_command: bool=True, denied_writes: Any=None) -> list[dict]:
	from Df.Harness.Receipt.ReceiptEventAdapter import ReceiptEventAdapter
	eff_tk = str(payload.get('turn_key') or payload.get('turnKey') or '').strip() or None
	if 'issue' == kind:
		recs = ReceiptEventAdapter.load_issue_receipts(target_path=cwd, conversation_id=root_p or real_id, turn_key=eff_tk, start_ts=parent_ts if None is not root_p else start_iso)
		r = ReceiptEventAdapter.merge_issue_first_events(events, recs, step_timestamps=step_ts, has_run_command=True) if recs else events
	else:
		q_kw = {'actor_conversation_id': real_id, 'start_ts': start_iso} if None is not root_p else {'conversation_id': real_id, 'start_ts': start_iso}
		recs = ReceiptEventAdapter.load_tdd_receipts(target_path=cwd, turn_key=eff_tk, **q_kw)
		r = ReceiptEventAdapter.merge_tdd_events(events, recs, step_timestamps=step_ts, has_run_command=has_run_command, self_actor_id=real_id, subagent_steps=subagent_steps, denied_writes=denied_writes) if recs else events
	return r
# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
# @used-by :func:`_build_oc_tdd_cmd_event()`
def _oc_light_outcome(pdata: Mapping[str, Any] | None) -> dict[str, Any]:
	state = pdata.get('state') if isinstance(pdata, Mapping) and isinstance(pdata.get('state'), Mapping) else {}
	meta = state.get('metadata') if isinstance(state.get('metadata'), Mapping) else {}
	rc = meta.get('exit')
	if int is type(rc):
		r = {'exit_code': rc, 'has_fail_log': 0 != rc, 'is_failure': 0 != rc, 'is_pass': 0 == rc, 'status': 'pass' if 0 == rc else 'fail'}
	else:
		r = {'exit_code': None, 'has_fail_log': False, 'is_failure': False, 'is_pass': False, 'status': 'unknown'}
	return r
# @used-by :func:`_append_oc_issue_first_writes()`
# @used-by :func:`_append_oc_tdd_writes()`
def _oc_part_write_targets(name: str, args: dict[str, Any]) -> list[tuple[str, str | None]]:
	if name in _WRITE_TOOLS or name.endswith(('edit_file', 'multi_replace_file_content', 'replace_file_content', 'write_file', 'write_to_file')):
		raw_p, content = _oc_write_target_and_content(name, args)
		r = [(raw_p, content)] if raw_p else []
	elif 'patch' == name or 'apply_patch' in name:
		from Df.Harness.lib.trace_effects import _extract_patch_paths
		r = [(pt, None) for pt in _extract_patch_paths(name, args, '') if pt]
	else:
		r = []
	return r
# @used-by :func:`_append_oc_issue_first_shell()`
# @used-by :func:`_append_oc_tdd_shell()`
def _oc_shell_cmd_and_cwd(name: str, args: dict[str, Any], eff_root: Path) -> tuple[str, Path]:
	cmd = str(args.get('CommandLine') or '') if name.endswith('run_command') else str(args.get('cmd') or args.get('command') or '')
	raw_cwd = args.get('workdir') or args.get('Cwd')
	eff_cwd = Path(raw_cwd) if isinstance(raw_cwd, str) and raw_cwd.strip() else eff_root
	return (cmd, eff_cwd)
# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
# @used-by :func:`_oc_part_write_targets()`
# @used-by :func:`_record_oc_denied_write()`
def _oc_write_target_and_content(name: str, args: dict[str, Any]) -> tuple[str, str | None]:
	raw_p = str(args.get('Path') or args.get('TargetFile') or args.get('AbsolutePath') or args.get('path') or '').strip()
	raw_c = args.get('CodeContent') if name.endswith('write_to_file') and isinstance(args.get('CodeContent'), str) else (args.get('Content') if name.endswith(('write_file', 'write_to_file')) else (args.get('content') if 'write' == name else None))
	return (raw_p, raw_c if isinstance(raw_c, str) else None)
# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
# @used-by :func:`_collect_oc_tdd_from_parts()`
def _record_oc_denied_write(seq: int, pdata: dict[str, Any], eff_root: Path, denied_writes: list[tuple[int, str, str]] | None) -> None:
	if None is not denied_writes:
		state = pdata.get('state') if isinstance(pdata.get('state'), dict) else {}
		if 'error' == state.get('status'):
			name = str(pdata.get('name') or '')
			args = state.get('input') if isinstance(state.get('input'), dict) else {}
			if name in _WRITE_TOOLS or name.endswith(('edit_file', 'multi_replace_file_content', 'replace_file_content', 'write_file', 'write_to_file')):
				raw_p, _ = _oc_write_target_and_content(name, args)
				if raw_p:
					from agent_tools.shell_audit import normalize_host_path
					cand = normalize_host_path(raw_p)
					full = cand.resolve() if cand.is_absolute() else (eff_root / cand).resolve()
					denied_writes.append((int(seq), full.as_posix().lower(), ''))
# @used-by :func:`_collect_oc_issue_first_from_parts()`
# @used-by :func:`_collect_oc_tdd_from_parts()`
def _unpack_oc_tool_part(pdata: dict[str, Any]) -> tuple[str, dict[str, Any]] | None:
	state = pdata.get('state') if isinstance(pdata.get('state'), dict) else {}
	r: tuple[str, dict[str, Any]] | None = None
	if 'error' != state.get('status'):
		args = state.get('input') if isinstance(state.get('input'), dict) else {}
		r = (str(pdata.get('name') or ''), args)
	return r
# @used-by :func:`dfh_oc_fallback_turn_binding()`
# @used-by :func:`dfh_oc_resolve_pre_tool_turn_binding()`
def _route_oc_turn_state(ctx: dict[str, Any], rows: list[Mapping[str, Any]], last_user: int, u_text: str | None) -> tuple[Path, Path, Path, dict | None, Path | None, Path | None, bool]:
	from Df.Harness.lib import journal as dfh_journal
	from Df.Harness.lib.turn_routing_ops import dfh_resolve_active_turn_state, dfh_resolve_handoff_target_root
	canon_root, sid = (ctx['canon_root'], ctx['session_id'])
	orig_turns = dfh_journal.dfh_turns_dir(canon_root)
	turns_dir, h_root, l_turns = (orig_turns, None, None)
	cand_h = dfh_resolve_handoff_target_root(orig_turns, sid, last_user, rows=rows, user_text=u_text)
	if None is not cand_h and cand_h != canon_root:
		canon_root, turns_dir, h_root, l_turns = (cand_h, dfh_journal.dfh_turns_dir(cand_h), cand_h, orig_turns)
	matched = dfh_resolve_active_turn_state(turns_dir, sid, last_user, rows=rows, user_text=u_text)
	unresolvable_handoff = isinstance(matched, dict) and 'handed_off' == matched.get('status')
	if unresolvable_handoff:
		matched = None
	return (orig_turns, canon_root, turns_dir, matched, h_root, l_turns, unresolvable_handoff)
# 2026-12-12 "Harden live OpenCode self-hosting latency and worker isolation": https://github.com/dmitry-ai/harness/issues/695
# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.__evaluate_opencode()`
# @used-by :meth:`test_opencode_pretool_hooks.OpenCodePreToolHooksTests.test_07_r2_custom_db_worktree_cycle_handoff_o1_and_readonly_fastpath()`
# @used-by :meth:`test_opencode_pretool_latency_and_cache.OpenCodePreToolLatencyAndCacheTests.test_01_scoped_snapshot_opens_sqlite_once_across_issue_first_and_tdd()`
# @used-by :meth:`test_opencode_pretool_latency_and_cache.OpenCodePreToolLatencyAndCacheTests.test_05_f1_root_parent_uses_metadata_only_and_reuses_cached_snapshot()`
# @used-by :meth:`test_opencode_turn_scanner_and_runner_env.OpenCodeTurnScannerAndRunnerEnvTests.test_02_pretool_fast_sqlite_scanner_avoids_turn_scanner_and_preserves_sub_step_and_subagent_isolation()`
# @used-by :meth:`test_opencode_turn_scanner_and_runner_env.OpenCodeTurnScannerAndRunnerEnvTests.test_04_pretool_fast_path_follows_steered_turn_boundary_and_resets_after_idle()`
# @used-by :meth:`test_opencode_turn_scanner_and_runner_env.OpenCodeTurnScannerAndRunnerEnvTests.test_06_pretool_fast_path_degrades_to_empty_events_when_event_builder_raises()`
def dfh_oc_extract_issue_first_events(payload: Mapping[str, Any], *, cwd: Path | None=None) -> tuple[list[dict], list[dict], str | None]:
	# 2026-12-13 "Eliminate redundant OpenCode PreToolUse scanning and outcome regex overhead": https://github.com/dmitry-ai/harness/issues/698
	snap = PreToolSnapshotCache.load(payload)
	events, requests, root_p = ([], [], snap['root_parent'] if None is not snap else None)
	if None is not snap and snap['loaded_ok']:
		requests = snap['requests']
		eff_root = _resolve_scanner_root(snap['sess_dir'], cwd, snap['data_dir'])
		events, step_ts, has_shell, has_sub = dfh_oc_collect_or_empty(lambda p, r: _collect_oc_issue_first_from_parts(p, r, snap.setdefault('shell_writes', {})), snap['parts'], eff_root)
		if has_shell or has_sub:
			events = _merge_oc_receipts('issue', events, payload, cwd, root_p, snap['real_id'], snap['parent_ts'], snap['start_iso'], step_ts)
	return (events, requests, root_p)
# 2026-12-12 "Harden live OpenCode self-hosting latency and worker isolation": https://github.com/dmitry-ai/harness/issues/695
# @used-by :meth:`Df.Harness.Tdd.Enforcement.Enforcement.__load_pre_tool_tdd_state()`
# @used-by :meth:`test_opencode_pretool_latency_and_cache.OpenCodePreToolLatencyAndCacheTests.test_01_scoped_snapshot_opens_sqlite_once_across_issue_first_and_tdd()`
# @used-by :meth:`test_opencode_pretool_latency_and_cache.OpenCodePreToolLatencyAndCacheTests.test_03_repo_init_and_tdd_shell_skip_outcome_parser_on_ordinary_commands()`
# @used-by :meth:`test_opencode_pretool_latency_and_cache.OpenCodePreToolLatencyAndCacheTests.test_07_f3_tdd_cmd_event_resolves_unnormalized_workdir()`
# @used-by :meth:`test_opencode_turn_scanner_and_runner_env.OpenCodeTurnScannerAndRunnerEnvTests.test_02_pretool_fast_sqlite_scanner_avoids_turn_scanner_and_preserves_sub_step_and_subagent_isolation()`
# @used-by :meth:`test_opencode_turn_scanner_and_runner_env.OpenCodeTurnScannerAndRunnerEnvTests.test_04_pretool_fast_path_follows_steered_turn_boundary_and_resets_after_idle()`
# @used-by :meth:`test_opencode_turn_scanner_and_runner_env.OpenCodeTurnScannerAndRunnerEnvTests.test_06_pretool_fast_path_degrades_to_empty_events_when_event_builder_raises()`
# @used-by :meth:`test_tdd_write_classification_and_retired_worktree.TddWriteClassificationAndRetiredWorktreeTests.test_10_r3_f1_f2_opencode_failed_cleanup_exit_and_unmapped_future_denied()`
# @used-by :meth:`test_tdd_write_classification_and_retired_worktree.TddWriteClassificationAndRetiredWorktreeTests.test_12_opencode_denied_write_scanner_and_cleanup_main_repo_fallback()`
def dfh_oc_extract_tdd_events(payload: Mapping[str, Any], cwd: Path | None) -> list[dict]:
	from Df.Harness.Tdd.CodeClassifier import CodeClassifier
	from Df.Harness.lib.hook_opencode_ops import dfh_is_opencode_payload
	r: list[dict] = []
	# 2026-12-13 "Eliminate redundant OpenCode PreToolUse scanning and outcome regex overhead": https://github.com/dmitry-ai/harness/issues/698
	if dfh_is_opencode_payload(payload):
		snap = PreToolSnapshotCache.load(payload)
		if None is not snap and snap['loaded_ok']:
			eff_root = _resolve_scanner_root(snap['sess_dir'], cwd, snap['data_dir'])
			sub_steps, denied_writes = (set(), [])
			with CodeClassifier.scoped_scope_cache():
				events, step_ts, has_shell, has_sub = dfh_oc_collect_or_empty(lambda p, r: _collect_oc_tdd_from_parts(p, r, snap.setdefault('shell_writes', {}), sub_steps=sub_steps, denied_writes=denied_writes), snap['parts'], eff_root)
			# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
			if has_shell or has_sub or any(('file_write' == e.get('kind') for e in events)):
				events = _merge_oc_receipts('tdd', events, payload, cwd, snap['root_parent'], snap['real_id'], snap['parent_ts'], snap['start_iso'], step_ts, subagent_steps=sub_steps, has_run_command=has_shell or has_sub, denied_writes=denied_writes)
			r = events
	return r
# @used-by :meth:`Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.__resolve_fallback()`
def dfh_oc_fallback_turn_binding(ctx: dict[str, Any], payload: Mapping[str, Any], cache_fn: Callable[[Path, dict[str, Any]], None], build_fn: Callable[..., dict[str, Any]]) -> dict[str, Any] | None:
	from Df.Harness.lib.hook_opencode_ops import dfh_oc_latest_user_turn
	from Df.Harness.lib.hook_pre_invocation_ops import dfh_expected_turn_key
	db_p, sid, backend = (ctx.get('db_path'), ctx['session_id'], ctx['backend'])
	eff_u, u_text = dfh_oc_latest_user_turn(db_p, sid)
	r: dict[str, Any] | None = None
	if None is not eff_u:
		rows: list[Mapping[str, Any]] = [{'content': u_text or '', 'step_index': eff_u, 'type': 'USER_INPUT'}]
		orig_turns, canon_root, turns_dir, matched, h_root, l_turns, unres = _route_oc_turn_state(ctx, rows, eff_u, u_text)
		if not unres:
			matched_key = str((matched or {}).get('key') or '').strip()
			tk = matched_key or str(payload.get('turnKey') or payload.get('turn_key') or '').strip() or dfh_expected_turn_key(backend, sid, eff_u, platform='opencode')
			if tk:
				tid = str((matched or {}).get('native_turn_id') or '').strip() or f'oc-{sid}-{eff_u}'
				r = build_fn(canon_root, turns_dir, tk, sid, backend=backend, t_path=None, native_start_step=eff_u, handoff_target_root=h_root, launcher_turns_dir=l_turns, turn_id=tid, rows=rows)
				r['db_path'], r['log_file'], r['platform'] = (db_p, None, 'opencode')
				# 2026-12-13 "Clear ActiveTurnPointer on abandoned transitions and fix OpenCode adapter doc path": https://github.com/dmitry-ai/harness/issues/699
				if matched_key and (matched or {}).get('status') not in ('abandoned', 'delivered'):
					cache_fn(orig_turns, r)
	return r
# @used-by :meth:`Df.Harness.Gate.GateEnforcementPolicy.GateEnforcementPolicy.resolve_pre_tool_turn_binding()`
def dfh_oc_resolve_pre_tool_turn_binding(ctx: dict[str, Any], payload: Mapping[str, Any]) -> tuple[Path, str, str] | None:
	from Df.Harness.lib.hook_opencode_ops import dfh_oc_latest_user_turn
	from Df.Harness.lib.hook_pre_invocation_ops import dfh_expected_turn_key
	last_u, u_text = dfh_oc_latest_user_turn(ctx.get('db_path'), ctx['session_id'])
	r: tuple[Path, str, str] | None = None
	if None is not last_u:
		rows: list[Mapping[str, Any]] = [{'content': u_text or '', 'step_index': last_u, 'type': 'USER_INPUT'}]
		_, _, turns_dir, matched, _, _, unres = _route_oc_turn_state(ctx, rows, last_u, u_text)
		if not unres:
			raw_key = str((matched or {}).get('key') or payload.get('turnKey') or payload.get('turn_key') or '').strip()
			tk = raw_key or dfh_expected_turn_key(ctx['backend'], ctx['session_id'], last_u, platform='opencode')
			if tk:
				r = (turns_dir, ctx['session_id'], tk)
	return r
# @used-by :meth:`Df.Harness.Gate.TurnTelemetryRecorder.TurnTelemetryRecorder.__resolve_child_parent_cid()`
# @used-by :meth:`Df.Harness.Tdd.RatchetTurnScope.RatchetTurnScope.__resolve_parent_cid()`
# @used-by :meth:`Df.Harness.Tdd.WriteClassificationReceipt.WriteClassificationReceipt.__resolve_parent_for_platform()`
# @used-by :meth:`test_opencode_pretool_hooks.OpenCodePreToolHooksTests.test_07_r2_custom_db_worktree_cycle_handoff_o1_and_readonly_fastpath()`
# @used-by :meth:`test_opencode_pretool_latency_and_cache.OpenCodePreToolLatencyAndCacheTests.test_05_f1_root_parent_uses_metadata_only_and_reuses_cached_snapshot()`
def dfh_oc_root_parent_cid(payload: Mapping[str, Any], raw_cid: str, *, backend_override: Path | None=None, settings_fn: Any=None) -> str | None:
	# 2026-12-13 "Eliminate redundant OpenCode PreToolUse scanning and outcome regex overhead": https://github.com/dmitry-ai/harness/issues/698
	meta = PreToolSnapshotCache.load_session_meta(payload, raw_cid, backend_override=backend_override, settings_fn=settings_fn)
	root_p = meta[1] if None is not meta else None
	return root_p if root_p and root_p.lower() != raw_cid.strip().lower() else None
