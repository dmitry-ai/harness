# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.Completion.AnswerCheckReceipt import AnswerCheckReceipt
from Df.Harness.Completion.AnswerPreparer import AnswerPreparer
# 2026-12-27
# "Enforce fail-closed StopGate with corrupt-transcript blocked-report fallback":
# https://github.com/dmitry-ai/harness/issues/1109
from Df.Harness.Completion.CorruptTranscriptFallbackState import CorruptTranscriptFallbackState
from Df.Harness.Completion.JournalReconciler import JournalReconciler
# 2026-12-06 "Inject answer-prepare command in PreInvocation and resolve conversation via TurnReceiptRepository": https://github.com/dmitry-ai/harness/issues/555
from Df.Harness.Completion.TurnReceiptRepository import TurnReceiptRepository
from Df.Harness.Journal.OpenTurnSyncer import OpenTurnSyncer
from Df.Harness.lib.blocked_report_ops import dfh_evaluate_check_workflow_errors
from Df.Harness.lib.cli_input import dfh_consume_scratch_input, dfh_load_operation_input
from Df.Harness.lib.completion_checks import dfh_call_turn_status, dfh_factual_kb_note_issues, dfh_hook_crash_status, dfh_intermediate_or_language_issues, dfh_is_client_deliverable_path, dfh_issue_first_status, dfh_tdd_status
# 2026-12-06 "Implement lazy initialization across Harness hooks and CLI startup": https://github.com/dmitry-ai/harness/issues/556
from Df.Harness.lib.completion_cli_defs import COMMAND_ARG_SPECS as _COMMAND_ARG_SPECS, NO_JOURNAL_COMMANDS as _NO_JOURNAL_COMMANDS, dfh_add_completion_parser_arguments
from Df.Harness.lib.completion_compaction import dfh_compact_compaction_check, dfh_find_evicted_cited_files, dfh_write_compaction_index_file
from Df.Harness.lib.completion_core import dfh_active_native_capture, dfh_active_turn, dfh_env_conversation_id, dfh_hash, dfh_is_default_native_ops, dfh_journal_dir, dfh_json, dfh_native_stat_fingerprint, dfh_now, dfh_persist, dfh_prepare_native_scope, dfh_read_meta, dfh_recorded, dfh_sync_antigravity_conversation_title, dfh_turn_key, dfh_turn_lock, dfh_turns_folder
from Df.Harness.lib.completion_links import dfh_response_link_issues
from Df.Harness.lib.completion_recovery import dfh_handoff_launcher_turn, dfh_issue_first_check_turn, dfh_ratchet_ok, dfh_recover_checkpoint, dfh_recover_turn_violation, dfh_similar_project_exempt, dfh_sync_conversation_title, dfh_tdd_check_turn
from Df.Harness.lib.completion_state import dfh_load_turn_state
from Df.Harness.lib.journal_integrity_ops import dfh_sync_begin_turn_state
from Df.Harness.lib.journal_reservations import dfh_reserve_turn_steps
# 2027-01-01
# "Isolate current-turn PreInvocation initialization before foreign reconciliation":
# https://github.com/dmitry-ai/harness/issues/1615
from Df.Harness.lib.journal_sync_ops import dfh_reconcile_current_before_begin, dfh_reconcile_foreign_open_reservations
from Df.Harness.lib.path_resolve import dfh_load_registry, dfh_project_paths, dfh_same_project_root
from Df.Harness.lib.path_schema import dfh_canonicalize_root_dir
from Df.Harness.lib.request_binding import dfh_native_project_id
from Df.Harness.lib.runtime_context import dfh_platform_name
# 2026-12-06 "Inject answer-prepare command in PreInvocation and resolve conversation via TurnReceiptRepository": https://github.com/dmitry-ai/harness/issues/555
from Df.Harness.lib.runtime_instances import dfh_platform_adapter_name
from Df.Harness.lib.storage import dfh_locked
import re
# 2026-12-06 "Inject answer-prepare command in PreInvocation and resolve conversation via TurnReceiptRepository": https://github.com/dmitry-ai/harness/issues/555
_SCRATCH_ANSWER_RE = re.compile(r'^answer-([0-9a-f]{40})\.md$', re.I)
# @used-by :func:`_attach_begin_extras()`
def _apply_reconcile_and_title(result: dict[str, Any], root: Path, native: dict[str, Any], value: dict[str, Any], native_rec: dict | None, ops: dict[str, Any]) -> None:
	if None is not native_rec:
		result['native_reconciliation'] = native_rec
		current = next((item for item in (native_rec.get('turns') or ()) if item.get('turn_key') == value['key']), None)
		if current:
			result['status'] = current['status']
	title_sync = None if 'handed_off' == value.get('status') else dfh_sync_antigravity_conversation_title(root, native, value['journal'], ops=ops)
	if None is not title_sync:
		result['conversation_title_sync'] = title_sync
# 2026-12-06 "Inject answer-prepare command in PreInvocation and resolve conversation via TurnReceiptRepository": https://github.com/dmitry-ai/harness/issues/555
# @used-by :func:`_prepare_once_full()`
# @used-by :func:`dfh_check_answer()`
def _assert_expected_turn_key(expected_turn_key: str | None, actual_turn_key: Any) -> None:
	if None is not expected_turn_key:
		actual = str(actual_turn_key or '').strip().lower()
		if actual != expected_turn_key.strip().lower():
			raise ValueError(f'Resolved turn_key={expected_turn_key} does not match active native turn {actual_turn_key!r}')
# @used-by :func:`_begin_live()`
def _attach_begin_extras(result: dict[str, Any], root: Path, native: dict[str, Any], value: dict[str, Any], launcher_handoff: list[dict], foreign_rec: list[dict], native_rec: dict | None, ops: dict[str, Any], *, policy_digest: dict[str, Any] | None=None) -> dict[str, Any]:
	# 2026-12-23 "Integrate PolicyCompilerService into turn-begin and O(1) GateEngine projection": https://github.com/dmitry-ai/harness/issues/853
	optional = (('aspect_policy_digest', policy_digest), ('reserved_journal_steps', list(value['reserved_journal_steps']) if value.get('reserved_journal_steps') else None), ('handed_off_to', value.get('handed_off_to')), ('launcher_handoff', launcher_handoff), ('foreign_reconciliation', foreign_rec))
	for field, item in optional:
		if item:
			result[field] = item
	_apply_reconcile_and_title(result, root, native, value, native_rec, ops)
	return result
# 2027-01-01
# "Isolate current-turn PreInvocation initialization before foreign reconciliation":
# https://github.com/dmitry-ai/harness/issues/1615
# @used-by :func:`_begin_live()`
def _attach_begin_foreign(result: dict[str, Any], root: Path, native: dict[str, Any], ctx: tuple[bool, dict[str, Any], dict[str, Any]]) -> dict[str, Any]:
	is_fb, ops, rec = ctx
	if (not is_fb) and (not ops.get('defer_foreign_reconcile')):
		foreign_rec = dfh_reconcile_foreign_open_reservations(root, native['conversation_id'], journal_directory=rec['journal_directory'], folder_fn=rec['folder_fn'], dir_fn=rec['dir_fn'], read_fn=rec['read_fn'], sync_fn=rec['sync_fn'])
		if foreign_rec:
			result['foreign_reconciliation'] = foreign_rec
	return result
# @used-by :func:`dfh_begin()`
def _begin_live(root: Path, native: dict[str, Any], turn: dict[str, Any], journal_directory: Any, ops: dict[str, Any]) -> dict[str, Any]:
	# 2027-01-02
	# "Remove dfh_ensure_project_journal_upgraded call sites across completion and workflow modules (Slice A2)":
	# https://github.com/dmitry-ai/harness/issues/1704
	launcher_handoff = _try_launcher_handoff(root, native, ops)
	key_fn, folder_fn, dir_fn, read_fn = (ops.get('key') or dfh_turn_key, ops.get('folder') or dfh_turns_folder, ops.get('directory') or dfh_journal_dir, ops.get('read') or dfh_read_meta)
	sync_fn = ops.get('sync') or (lambda r, c=None, **kw: dfh_sync(r, c, ops=ops, **kw))
	key = key_fn(native, turn)
	# 2026-12-27
	# "Enforce fail-closed StopGate with corrupt-transcript blocked-report fallback":
	# https://github.com/dmitry-ai/harness/issues/1109
	# 2027-01-01
	# "Isolate current-turn PreInvocation initialization before foreign reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1615
	is_fb = CorruptTranscriptFallbackState.is_fallback_turn(native, turn)
	rec_ctx = {'dir_fn': dir_fn, 'folder_fn': folder_fn, 'journal_directory': journal_directory, 'key': key, 'key_fn': key_fn, 'read_fn': read_fn, 'sync_fn': sync_fn}
	native_rec = None if is_fb else dfh_reconcile_current_before_begin(root, native, turn, rec_ctx)
	with (ops.get('locked') or dfh_locked)(dfh_turn_lock(root, key, ops=ops)):
		path, value = (ops.get('state') or (lambda r, n, t, **kw: dfh_load_turn_state(r, n, t, ops=ops, **kw)))(root, native, turn, journal_directory=journal_directory, strict_journal=True)
		policy_digest: dict[str, Any] | None = None
		if 'handed_off' != value.get('status'):
			dfh_sync_begin_turn_state(root, value, native, turn, native_rec, dir_fn=dir_fn, recorded_fn=dfh_recorded, reserve_fn=dfh_reserve_turn_steps)
			if value['compaction_check'].get('occurred') and (not turn.get('completed')) and value.get('status') not in ('delivered', 'conflict'):
				value['compaction_check']['index_file'] = dfh_write_compaction_index_file(root, value['key'], turn, value['compaction_check'], folder_fn=folder_fn, now_fn=ops.get('now') or dfh_now, json_fn=ops.get('json') or dfh_json, hash_fn=ops.get('hash') or dfh_hash)
			# 2026-12-21 "Implement two-phase TelemetryDigestWriter under telemetry directory": https://github.com/dmitry-ai/harness/issues/812
			_capture_begin_quota(native, value, ops)
			# 2026-12-23 "Integrate PolicyCompilerService into turn-begin and O(1) GateEngine projection": https://github.com/dmitry-ai/harness/issues/853
			policy_digest = _persist_begin_state(root, path, native, turn, value, launcher_handoff, folder_fn, ops)
	result = _attach_begin_extras(_build_begin_result(root, path, value, turn, dry_run=False, ops=ops), root, native, value, launcher_handoff, [], native_rec, ops, policy_digest=policy_digest)
	return _attach_begin_foreign(result, root, native, (is_fb, ops, rec_ctx))
# 2026-12-06 "Inject answer-prepare command in PreInvocation and resolve conversation via TurnReceiptRepository": https://github.com/dmitry-ai/harness/issues/555
# @used-by :func:`_resolve_cli_turn_context()`
def _bind_cli_turn_receipt(repo: TurnReceiptRepository, command: str, cand: tuple[str | None, str, str], is_explicit: bool) -> tuple[str | None, str | None]:
	eff_conv, eff_plat, cand_tk = cand
	if (not is_explicit) and (not repo.exists(cand_tk)) and (None is not eff_conv or 'answer-check' == command):
		r: tuple[str | None, str | None] = (eff_conv, None)
	else:
		resolved = repo.resolve_conversation_id(cand_tk, expected_platform=eff_plat)
		if None is not eff_conv and resolved.lower() != eff_conv.lower():
			raise ValueError(f'Conflicting conversation {eff_conv} and turn_key {cand_tk} receipt conversation_id {resolved}')
		r = (resolved, cand_tk)
	return r
# @used-by :func:`_begin_live()`
# @used-by :func:`dfh_begin()`
# @used-by :func:`dfh_prepare_once()`
def _build_begin_result(root: Path, path: Path, value: dict[str, Any], turn: dict[str, Any], *, dry_run: bool, ops: dict[str, Any]) -> dict[str, Any]:
	hash_fn, json_fn = (ops.get('hash') or dfh_hash, ops.get('json') or dfh_json)
	state_rel = path.relative_to(root).as_posix() if path.is_relative_to(root) else str(path)
	r: dict[str, Any] = {'ok': True, 'turn_key': value['key'], 'state': state_rel, 'role': 'primary', 'journal_required': True, 'status': value['status'], 'native_requests_sha256': hash_fn(json_fn(turn['requests'])), 'applicable_rules': value['applicable_rules'], 'git_optional_locks_env': value['git_optional_locks_env'], 'exec5_check': value['exec5_check'], 'http_fetch_check': value['http_fetch_check'], 'compaction_check': dfh_compact_compaction_check(value['compaction_check']), 'delegation_check': value['delegation_check'], 'budget_check': value['budget_check'], 'issue_first_check': value.get('issue_first_check', {'verified': True, 'repos': {}, 'violations': []}), 'code_lifecycle_check': value['code_lifecycle_check'], 'tdd_check': value.get('tdd_check', {'verified': True, 'scopes': {}, 'violations': []}), 'rule_comprehension_verified': False, 'required_completion': value['required_completion'], 'execution_mode': 'foreground-only'}
	if dry_run:
		r['dry_run'] = True
	# 2026-12-06 "Inject answer-prepare command in PreInvocation and resolve conversation via TurnReceiptRepository": https://github.com/dmitry-ai/harness/issues/555
	if value.get('conversation_id'):
		r['conversation_id'] = value['conversation_id']
	for field in ('similar_projects', 'similar_project_repos'):
		if value.get(field):
			r[field] = list(value[field])
	return r
# 2026-12-26 "Seal closed primary deliverables during auxiliary EXEC-1 self-repair": https://github.com/dmitry-ai/harness/issues/978
# @used-by :func:`dfh_check_answer()`
# @used-by tests/21–40/33.py::T33::t11
# @used-by tests/21–40/33.py::T33::t8
def _build_check_result(role: str, turn_key: str | None, sha: str, all_issues: list[str], checks: dict[str, bool], payload: dict[str, Any], response: str) -> dict[str, Any]:
	from Df.Harness.Completion.BlockedReportScopeSpecification import BlockedReportScopeSpecification
	r: dict[str, Any] = {'valid': not all_issues, 'read_only': True, 'role': role, 'turn_key': turn_key, 'response_sha256': sha, 'issue_count': len(all_issues), 'issues': all_issues, 'checks': checks}
	if payload.get('lite_deferred_diagnostics'):
		r['lite_deferred_diagnostics'] = payload['lite_deferred_diagnostics']
	# 2026-12-27
	# "Close orphan open issue blind spot in touched repositories":
	# https://github.com/dmitry-ai/harness/issues/1081
	if 'primary' == role and (sealed := BlockedReportScopeSpecification.sealed_primary_summary(payload.get('value'), payload.get('turn'), response=str(payload.get('response') or response), lifecycle_chk=payload.get('lifecycle_chk')))['has_sealed_primary']:
		r['sealed_primary_summary'] = sealed
	return r
# 2026-12-06 "Implement lazy initialization across Harness hooks and CLI startup": https://github.com/dmitry-ai/harness/issues/556
# @used-by :func:`dfh_begin()`
def _capture_begin_native(native: dict[str, Any], result: dict[str, Any], ops: dict[str, Any], pre_fp: tuple[tuple[str, int, int], ...] | None=None) -> None:
	cap = dfh_active_native_capture()
	if None is not cap and None is not pre_fp and dfh_is_default_native_ops(ops) and (not result.get('native_reconciliation')) and (not result.get('launcher_handoff')) and dfh_native_stat_fingerprint(native, ops=ops) == pre_fp:
		cap.update({'fingerprint': pre_fp, 'native': native})
# 2026-12-21 "Implement two-phase TelemetryDigestWriter under telemetry directory": https://github.com/dmitry-ai/harness/issues/812
# @used-by :func:`_begin_live()`
def _capture_begin_quota(native: dict[str, Any], value: dict[str, Any], ops: dict[str, Any]) -> None:
	if 'open' == value.get('status') and 'quota_start' not in value:
		from Df.Harness.Perf.TelemetryDigestWriter import TelemetryDigestWriter
		TelemetryDigestWriter.capture_begin_quota(native, value, ops=ops)
# 2026-11-28 "Wire ProblemReportEvaluator into answer-check, answer-prepare, Stop Gate, TurnAuditor, and CrashAuditor": https://github.com/dmitry-ai/harness/issues/430
# 2026-12-07 "Add ExecutionReceiptRepository and migrate Issue-First gate off command regexes": https://github.com/dmitry-ai/harness/issues/565
# 2026-12-07 "Add PytestReceiptPlugin, TDD/worktree receipts, and migrate remaining consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
# 2026-12-23 "Switch completion and grounding consumers atomically to composite GateEngine": https://github.com/dmitry-ai/harness/issues/869
# @used-by :func:`dfh_check_answer()`
def _collect_check_payload(root_p: Path, pp: Any, role: str, turn_key: str | None, native: dict | None, turn_obj: dict[str, Any], value_obj: dict[str, Any], response: str, response_path: Any, journal_directory: Any, blocked_report: bool, ops: dict[str, Any]) -> dict[str, Any]:
	from Df.Harness.Aspect.AspectCatalog import AspectCatalog
	from Df.Harness.Gate.PlanDeliverableSpecification import PlanDeliverableSpecification
	from Df.Harness.Grounding.AnswerAuditContext import AnswerAuditContext
	from Df.Harness.Grounding.ProblemReportEvaluator import ProblemReportEvaluator
	from agent_tools.causal_checks import unsupported_probability_claims
	from agent_tools.issue_lifecycle import code_and_issue_lifecycle_status
	from agent_tools.response_grounding import response_source_and_kb_issues
	requests_list, has_trace = (list(turn_obj.get('requests') or []) if 'primary' == role else [], role in ('primary', 'child'))
	lang_fn = ops.get('lang_issues') or (lambda reqs, resp: dfh_intermediate_or_language_issues(reqs, resp, ops=ops))
	if_fn, lc_fn, tdd_fn = (ops.get('issue_first_status') or dfh_issue_first_status, ops.get('code_lifecycle_status') or code_and_issue_lifecycle_status, ops.get('tdd_status') or dfh_tdd_status)
	comp_chk, del_chk = (value_obj['compaction_check'], value_obj['delegation_check'])
	# 2026-12-08 "Add BlockedReportInputSpecification and thread response_path across completion": https://github.com/dmitry-ai/harness/issues/635
	wf_errs = dfh_evaluate_check_workflow_errors(root_p, pp, role, response, requests_list, turn_obj, value_obj, del_chk, blocked_report=bool(blocked_report), journal_directory=journal_directory, factual_kb_fn=dfh_factual_kb_note_issues, is_deliv_fn=dfh_is_client_deliverable_path, dir_fn=ops.get('directory') or dfh_journal_dir, response_path=response_path)
	# 2026-12-05 "Allow continuation blocked reports and progress-aware ThrashCircuitState": https://github.com/dmitry-ai/harness/issues/548
	# 2026-12-27 "Defer PreTool policy loading and inject AnswerAuditContext across completion": https://github.com/dmitry-ai/harness/issues/1038
	pol, cid = (_resolve_answer_policy(root_p, turn_obj, native, value_obj), native.get('conversation_id') if isinstance(native, dict) else value_obj.get('conversation_id'))
	audit_ctx = AnswerAuditContext(root_p, doc4_checked=True, native=native, policy=pol, requests=requests_list, skip_df_analysis=True, touched_files=turn_obj.get('touched_files'), turn=turn_obj, turn_state=value_obj)
	prob_rep_chk = ProblemReportEvaluator.from_context(response, audit_ctx, blocked_report=bool(blocked_report)).evaluate()
	# 2026-12-07 "Wire heading_numbering gate across Harness completion pipelines with fixture migration": https://github.com/dmitry-ai/harness/issues/586
	# 2026-12-23 "Switch completion and grounding consumers atomically to composite GateEngine": https://github.com/dmitry-ai/harness/issues/869
	# 2026-12-27 "Wire unconditional unfinished-work refusal banner across completion and stop gates": https://github.com/dmitry-ai/harness/issues/1033
	return {'aspect_policy': pol, 'ops': ops, 'root': root_p, 'native': native, 'turn': turn_obj, 'turn_key': turn_key, 'value': value_obj, 'response': response, 'role': role, 'blocked_report': bool(blocked_report), 'doc4_errs': PlanDeliverableSpecification.evaluate_answer_aspects(response, AspectCatalog.ANSWER_DOC4_ASPECT_IDS, policy=pol), 'heading_numbering_chk': _eval_heading_numbering(response), 'link_errs': dfh_response_link_issues(root_p, response, response_path=response_path, scratch_dir=pp.scratch_dir, policy=pol), 'prob_errs': [f'DOC-2: Unsupported causal probability basis: {item}' for item in unsupported_probability_claims(response)], 'source_errs': response_source_and_kb_issues(audit_ctx, response), 'problem_report_chk': prob_rep_chk, 'lang_errs': lang_fn(requests_list, response), 'exec5_chk': value_obj['exec5_check'], 'hook_crash_chk': dfh_hook_crash_status(root_p, native, turn_obj, value_obj, response), 'http_chk': value_obj['http_fetch_check'], 'comp_chk': comp_chk, 'evicted_cited': dfh_find_evicted_cited_files(root_p, pp, turn_key, comp_chk, response) if has_trace else [], 'del_chk': del_chk, 'issue_first_chk': dfh_call_turn_status(if_fn, root_p, turn_obj, conversation_id=cid, turn_key=turn_key) if has_trace else {'verified': True, 'repos': {}, 'violations': []}, 'lifecycle_chk': lc_fn(root_p, turn_obj, value_obj if 'primary' == role else None, response=response), 'tdd_chk': dfh_call_turn_status(tdd_fn, root_p, turn_obj, conversation_id=cid, turn_key=turn_key) if has_trace else {'verified': True, 'scopes': {}, 'violations': []}, 'wf_errs': wf_errs}
# @used-by :func:`dfh_execute_completion()`
def _dispatch_completion_table(args: Any, ops: dict[str, Any]) -> dict[str, Any]:
	begin_fn = ops.get('begin') or (lambda r, c=None, **kw: dfh_begin(r, c, ops=ops, **kw))
	sync_fn = ops.get('sync') or (lambda r, c=None, **kw: dfh_sync(r, c, ops=ops, **kw))
	# 2026-12-21 "Implement two-phase TelemetryDigestWriter under telemetry directory": https://github.com/dmitry-ai/harness/issues/812
	return {'answer-check': lambda: _execute_prepare_or_check(args, ops), 'answer-prepare': lambda: _execute_prepare_or_check(args, ops), 'issue-first-check': lambda: dfh_issue_first_check_turn(args.project, args.conversation, ops=ops), 'journal-sync': lambda: sync_fn(args.project, args.conversation, from_step=args.from_step, journal_directory=args.journal, adopt_conflict=getattr(args, 'adopt_conflict', False), all_open=bool(getattr(args, 'all_open', False))), 'ratchet-ok': lambda: dfh_ratchet_ok(args.project, args.file, args.reason, args.conversation, ops=ops), 'reconcile-unprepared-delivery': lambda: dfh_reconcile_unprepared_delivery(args.project, args.conversation, from_step=args.from_step, journal_directory=args.journal, ops=ops), 'recover-checkpoint': lambda: dfh_recover_checkpoint(args.project, args.conversation, dry_run=bool(getattr(args, 'dry_run', False)), ops=ops), 'recover-turn-violation': lambda: dfh_recover_turn_violation(args.project, args.conversation, reason=args.reason, ops=ops), 'similar-project-exempt': lambda: dfh_similar_project_exempt(args.project, args.peer, args.reason, args.conversation, ops=ops), 'sync-conversation-title': lambda: dfh_sync_conversation_title(args.project, args.conversation, journal_directory=args.journal, dry_run=bool(getattr(args, 'dry_run', False)), ops=ops), 'tdd-check': lambda: dfh_tdd_check_turn(args.project, args.conversation, ops=ops), 'turn-begin': lambda: begin_fn(args.project, args.conversation, watch=not args.no_watch, journal_directory=args.journal, dry_run=bool(getattr(args, 'dry_run', False)))}
# 2026-12-07 "Wire heading_numbering gate across Harness completion pipelines with fixture migration": https://github.com/dmitry-ai/harness/issues/586
# @used-by :func:`_collect_check_payload()`
def _eval_heading_numbering(response: str) -> dict[str, Any]:
	from Df.Harness.Grounding.HeadingNumberingEvaluator import HeadingNumberingEvaluator
	return HeadingNumberingEvaluator(response).evaluate()
# @used-by :func:`_dispatch_completion_table()`
def _execute_prepare_or_check(args: Any, ops: dict[str, Any]) -> dict[str, Any]:
	payload = dfh_load_operation_input(args, args.response_file)
	# 2026-12-06 "Inject answer-prepare command in PreInvocation and resolve conversation via TurnReceiptRepository": https://github.com/dmitry-ai/harness/issues/555
	eff_conv, exp_key = _resolve_cli_turn_context(args, ops)
	extra = {'expected_turn_key': exp_key} if None is not exp_key else {}
	if 'answer-check' == args.command:
		check_fn = ops.get('check_answer') or (lambda r, resp, conv, **kw: dfh_check_answer(r, resp, conv, ops=ops, **kw))
		r = check_fn(args.project, payload.decode('utf-8'), eff_conv, response_path=args.response_file, journal_directory=args.journal, blocked_report=bool(getattr(args, 'blocked_report', False)), **extra)
	else:
		prep_fn = ops.get('prepare') or (lambda r, resp, conv, **kw: dfh_prepare(r, resp, conv, ops=ops, **kw))
		# 2026-12-08 "Add BlockedReportInputSpecification and thread response_path across completion": https://github.com/dmitry-ai/harness/issues/635
		result = prep_fn(args.project, payload.decode('utf-8'), eff_conv, response_path=args.response_file, watch=not args.no_watch, journal_directory=args.journal, wait_timeout=float(getattr(args, 'wait_timeout', 180.0)), blocked_report=bool(getattr(args, 'blocked_report', False)), **extra)
		r = dfh_consume_scratch_input(args, args.response_file, payload, result)
	return r
# 2026-12-06 "Inject answer-prepare command in PreInvocation and resolve conversation via TurnReceiptRepository": https://github.com/dmitry-ai/harness/issues/555
# @used-by :func:`_resolve_cli_turn_context()`
def _extract_scratch_turn_key(response_file: Any) -> str | None:
	r: str | None = None
	if None is not response_file and '-' != str(response_file):
		m = _SCRATCH_ANSWER_RE.fullmatch(Path(response_file).name)
		if None is not m:
			r = m.group(1).lower()
	return r
# 2026-12-23 "Integrate PolicyCompilerService into turn-begin and O(1) GateEngine projection": https://github.com/dmitry-ai/harness/issues/853
# @used-by :func:`_begin_live()`
def _persist_begin_state(root: Path, path: Path, native: dict[str, Any], turn: dict[str, Any], value: dict[str, Any], launcher_handoff: list[dict], folder_fn: Any, ops: dict[str, Any]) -> dict[str, Any] | None:
	from Df.Harness.Policy.PolicyCompilerService import PolicyCompilerService
	persist_fn = ops.get('persist') or (lambda p, v: dfh_persist(p, v, ops=ops))
	return PolicyCompilerService.finalize_begin_locked(root, path, native, turn, value, launcher_handoff=launcher_handoff, folder_fn=folder_fn, persist_fn=persist_fn, ops=ops)
# 2027-01-01
# "Validate benign Antigravity byte-tails in AnswerCheckReceipt before dfh_begin":
# https://github.com/dmitry-ai/harness/issues/1612
# @used-by :func:`dfh_prepare_once()`
def _prepare_once_full(root: Any, response: Any, cfg: dict[str, Any], ops: dict[str, Any]) -> dict[str, Any]:
	begin_fn = ops.get('begin') or (lambda r, c=None, **kw: dfh_begin(r, c, ops=ops, **kw))
	with dfh_prepare_native_scope() as capture:
		result = begin_fn(root, cfg['conversation'], platform=cfg['platform'], backend=cfg['backend'], watch=cfg['watch'], watch_dir=cfg['watch_dir'], journal_directory=cfg['journal_directory'], **({'blocked_report': True} if cfg['blocked_report'] else {}))
		if not result['journal_required']:
			raise ValueError('A child executor cannot prepare the primary user journal')
		result['_begin_hygiene_fresh'] = True
		_assert_expected_turn_key(cfg['expected_turn_key'], result.get('turn_key'))
		root_p = dfh_canonicalize_root_dir(root, dfh_load_registry())
		key_fn, hash_fn, json_fn = (ops.get('key') or dfh_turn_key, ops.get('hash') or dfh_hash, ops.get('json') or dfh_json)
		with (ops.get('locked') or dfh_locked)(dfh_turn_lock(root_p, result['turn_key'], ops=ops)):
			native = CorruptTranscriptFallbackState.resolve_prepare_native(root_p, {'backend': cfg['backend'], 'blocked_report': cfg['blocked_report'], 'conversation': cfg['conversation'], 'platform': cfg['platform']}, capture, ops)
			turn = dfh_active_turn(native)
			if None is turn or key_fn(native, turn) != result['turn_key'] or hash_fn(json_fn(turn['requests'])) != result['native_requests_sha256']:
				raise ValueError('The active native turn changed during preparation; no answer was recorded')
			r = AnswerPreparer(root_p, response, result, native, turn, blocked_report=cfg['blocked_report'], response_path=cfg['response_path'], _ops=ops).run()
	return r
# 2026-12-23 "Switch completion and grounding consumers atomically to composite GateEngine": https://github.com/dmitry-ai/harness/issues/869
# @used-by :func:`_collect_check_payload()`
def _resolve_answer_policy(root_p: Path, turn_obj: dict[str, Any], native: dict | None, value_obj: dict[str, Any]) -> Any:
	from Df.Harness.Gate.PlanDeliverableSpecification import PlanDeliverableSpecification
	return PlanDeliverableSpecification.resolve_answer_policy(root=root_p, turn=turn_obj, native=native, turn_state=value_obj)
# 2026-12-06 "Inject answer-prepare command in PreInvocation and resolve conversation via TurnReceiptRepository": https://github.com/dmitry-ai/harness/issues/555
# @used-by :func:`_execute_prepare_or_check()`
# @used-by tests/81–100/97.py::T97::t6
def _resolve_cli_turn_context(args: Any, ops: dict[str, Any]) -> tuple[str | None, str | None]:
	settings_fn = ops.get('settings')
	plat_fn = ops.get('platform_name') or (lambda p: dfh_platform_name(p, settings_fn=settings_fn))
	eff_plat = plat_fn(getattr(args, 'platform', None))
	eff_adapter = dfh_platform_adapter_name(eff_plat, settings_fn=settings_fn)
	raw_conv = str(getattr(args, 'conversation', None) or '').strip()
	eff_conv = raw_conv or dfh_env_conversation_id(eff_adapter) or None
	explicit_tk = str(getattr(args, 'turn_key', None) or '').strip().lower() or None
	scratch_tk = _extract_scratch_turn_key(args.response_file)
	if None is not explicit_tk and None is not scratch_tk and explicit_tk != scratch_tk:
		raise ValueError(f'Conflicting turn keys: --turn-key={explicit_tk} disagrees with scratch file answer-{scratch_tk}.md')
	cand_tk = explicit_tk if None is not explicit_tk else scratch_tk
	if None is cand_tk:
		r: tuple[str | None, str | None] = (eff_conv, None)
	else:
		repo = TurnReceiptRepository(args.project, folder_fn=ops.get('folder'), read_fn=ops.get('read'), settings_fn=settings_fn)
		r = _bind_cli_turn_receipt(repo, args.command, (eff_conv, eff_plat, cand_tk), None is not explicit_tk)
	return r
# @used-by :func:`_begin_live()`
def _try_launcher_handoff(root: Path, native: dict[str, Any], ops: dict[str, Any]) -> list[dict[str, Any]]:
	r: list[dict[str, Any]] = []
	ws_origin = native.get('workspace_root')
	if ws_origin and (not dfh_same_project_root(ws_origin, root)) and dfh_project_paths(root, exact_root=True).project_json.is_file():
		handoff_fn = ops.get('handoff') or (lambda lr, tr, jid, **kw: dfh_handoff_launcher_turn(lr, tr, jid, ops=ops, **kw))
		try:
			r = handoff_fn(ws_origin, root, dfh_native_project_id(root), conversation_id=native['conversation_id'])
		except (OSError, ValueError):
			r = []
	return r
# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
# @used-by :func:`dfh_prepare_once()`
def _validate_prepare_response(response: Any) -> None:
	if not isinstance(response, str) or (not response.strip()):
		raise ValueError('An exact nonempty UTF-8 final response is required')
# @used-by :func:`_dispatch_completion_table()`
# @used-by :func:`_prepare_once_full()`
# @used-by :func:`agent_tools.completion.begin()`
# @used-by :meth:`Df.Harness.Hook.PreInvocationGate.PreInvocationGate.__run_begin()`
# @used-by :meth:`Df.Harness.Shadow.ReplayPipeline.ReplayPipeline.__run_turn_begin()`
# @used-by tests/221–240/236.py::T236::_run_begin_case
# @used-by tests/81–100/97.py::T97::t3
def dfh_begin(root: Any, conversation: Any=None, *, platform: Any=None, backend: Any=None, journal_directory: Any=None, dry_run: bool=False, blocked_report: bool=False, ops: dict[str, Any] | None=None, **_legacy: Any) -> dict[str, Any]:
	# 2026-12-31
	# "Cap interactive PreInvocation PolicyCompilerService timeout to 4.0s":
	# https://github.com/dmitry-ai/harness/issues/1541
	# 2027-01-01
	# "Isolate current-turn PreInvocation initialization before foreign reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1615
	eff_ops = {**(ops or {}), **({'policy_timeout_s': _legacy['policy_timeout_s']} if None is not _legacy.get('policy_timeout_s') else {}), **({'defer_foreign_reconcile': True} if _legacy.get('defer_foreign_reconcile') else {})}
	root_p = dfh_canonicalize_root_dir(root, dfh_load_registry())
	# 2026-12-27
	# "Enforce fail-closed StopGate with corrupt-transcript blocked-report fallback":
	# https://github.com/dmitry-ai/harness/issues/1109
	native = CorruptTranscriptFallbackState.scan_or_fallback(root_p, {'backend': backend, 'blocked_report': blocked_report, 'conversation': conversation, 'platform': platform}, eff_ops)
	turn = dfh_active_turn(native)
	if None is turn:
		r: dict[str, Any] = {'ok': True, 'role': 'child', 'journal_required': False, 'reason': 'The primary conversation owns the user journal'}
		if dry_run:
			r['dry_run'] = True
	elif dry_run:
		from agent_tools.source_grounding import read_only_grounding
		with read_only_grounding():
			path, value = (eff_ops.get('state') or (lambda r, n, t, **kw: dfh_load_turn_state(r, n, t, ops=eff_ops, **kw)))(root_p, native, turn, journal_directory=journal_directory, strict_journal=True)
		r = _build_begin_result(root_p, path, value, turn, dry_run=True, ops=eff_ops)
	else:
		# 2026-12-06 "Implement lazy initialization across Harness hooks and CLI startup": https://github.com/dmitry-ai/harness/issues/556
		pre_fp = dfh_native_stat_fingerprint(native, ops=eff_ops) if None is not dfh_active_native_capture() and dfh_is_default_native_ops(eff_ops) else None
		r = _begin_live(root_p, native, turn, journal_directory, eff_ops)
		_capture_begin_native(native, r, eff_ops, pre_fp)
	return r
# 2026-12-06 "Inject answer-prepare command in PreInvocation and resolve conversation via TurnReceiptRepository": https://github.com/dmitry-ai/harness/issues/555
# @used-by :func:`_execute_prepare_or_check()`
# @used-by :func:`agent_tools.completion.check_answer()`
# @used-by :meth:`Df.Harness.Shadow.ReplayPipeline.ReplayPipeline.__run_answer_check()`
# @used-by tests/21–40/26.py
# @used-by tests/21–40/26.py::T26::t9
# @used-by tests/221–240/239.py::T239::t3
# @used-by tests/61–80/66.py
# @used-by tests/61–80/66.py::T66::t8
# @used-by tests/81–100/97.py
# @used-by tests/81–100/97.py::T97::t3
def dfh_check_answer(root: Any, response: Any, conversation: Any=None, *, response_path: Any=None, platform: Any=None, backend: Any=None, journal_directory: Any=None, blocked_report: bool=False, expected_turn_key: str | None=None, ops: dict[str, Any] | None=None) -> dict[str, Any]:
	if not isinstance(response, str) or (not response.strip()):
		raise ValueError('An exact nonempty UTF-8 candidate response is required')
	from agent_tools.gates import run_answer_gates
	from agent_tools.source_grounding import read_only_grounding
	eff_ops = ops or {}
	root_p = dfh_canonicalize_root_dir(root, dfh_load_registry())
	pp, sha = (dfh_project_paths(root_p, exact_root=True), (eff_ops.get('hash') or dfh_hash)(response.encode('utf-8')))
	eff_plat = (eff_ops.get('platform_name') or (lambda p: dfh_platform_name(p, settings_fn=eff_ops.get('settings'))))(platform)
	# 2026-12-12 "Wire OpenCode into Harness turn completion lifecycle and liveness probing": https://github.com/dmitry-ai/harness/issues/690
	eff_conv = conversation or dfh_env_conversation_id(dfh_platform_adapter_name(eff_plat, settings_fn=eff_ops.get('settings'))) or None
	with read_only_grounding():
		# 2026-12-27
		# "Enforce fail-closed StopGate with corrupt-transcript blocked-report fallback":
		# https://github.com/dmitry-ai/harness/issues/1109
		role, turn_key, native, turn_obj, value_obj = CorruptTranscriptFallbackState.load_check_context(root_p, {'backend': backend, 'blocked_report': blocked_report, 'conversation': eff_conv, 'journal_directory': journal_directory, 'platform': eff_plat}, eff_ops)
		_assert_expected_turn_key(expected_turn_key, turn_key)
		# 2026-12-20 "Integrate composite deliverable assembly and plan artifact specifications into completion gates": https://github.com/dmitry-ai/harness/issues/791
		from Df.Harness.Gate.PlanDeliverableSpecification import PlanDeliverableSpecification
		payload = PlanDeliverableSpecification.collect_check_payload(lambda text: _collect_check_payload(root_p, pp, role, turn_key, native, turn_obj, value_obj, text, response_path, journal_directory, blocked_report, eff_ops), response, turn_obj)
		all_issues, checks = run_answer_gates(payload)
	# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
	# 2026-12-26 "Seal closed primary deliverables during auxiliary EXEC-1 self-repair": https://github.com/dmitry-ai/harness/issues/978
	# 2026-12-31
	# "Add AnswerCheckReceipt for single-pass answer-prepare verification":
	# https://github.com/dmitry-ai/harness/issues/1590
	return AnswerCheckReceipt.persist_if_valid(root_p, _build_check_result(role, turn_key, sha, all_issues, checks, payload, response), payload, response)
# @used-by :func:`agent_tools.completion.execute()`
# @used-by :meth:`Df.Harness.Cli.DomainExecutor.DomainExecutor.run()`
def dfh_execute_completion(args: Any, *, ops: dict[str, Any] | None=None) -> Any:
	handler = _dispatch_completion_table(args, ops or {}).get(args.command)
	if None is handler:
		raise ValueError('Unknown completion operation')
	return handler()
# 2026-12-06 "Inject answer-prepare command in PreInvocation and resolve conversation via TurnReceiptRepository": https://github.com/dmitry-ai/harness/issues/555
# 2026-12-08 "Add BlockedReportInputSpecification and thread response_path across completion": https://github.com/dmitry-ai/harness/issues/635
# @used-by :func:`_execute_prepare_or_check()`
# @used-by :func:`agent_tools.completion.prepare()`
# @used-by :meth:`Df.Harness.Shadow.ReplayPipeline.ReplayPipeline.__run_answer_prepare()`
def dfh_prepare(root: Any, response: Any, conversation: Any=None, *, response_path: Any=None, platform: Any=None, backend: Any=None, watch: bool=False, watch_dir: Any=None, journal_directory: Any=None, wait_timeout: float=0.0, wait_poll: float=1.0, blocked_report: bool=False, expected_turn_key: str | None=None, ops: dict[str, Any] | None=None) -> dict[str, Any]:
	from agent_tools.repo_wait import run_with_transient_wait
	eff_ops = ops or {}
	once_fn = eff_ops.get('prepare_once') or (lambda r, resp, conv, **kw: dfh_prepare_once(r, resp, conv, ops=eff_ops, **kw))
	extra: dict[str, Any] = {'expected_turn_key': expected_turn_key} if None is not expected_turn_key else {}
	if None is not response_path:
		extra['response_path'] = response_path
	return run_with_transient_wait(Path(root), lambda: once_fn(root, response, conversation, platform=platform, backend=backend, watch=watch, watch_dir=watch_dir, journal_directory=journal_directory, blocked_report=blocked_report, **extra), wait_timeout=wait_timeout, poll_interval=wait_poll, conversation=conversation, platform=platform, backend=backend)
# 2026-12-08 "Add BlockedReportInputSpecification and thread response_path across completion": https://github.com/dmitry-ai/harness/issues/635
# @used-by :func:`agent_tools.completion._prepare_once()`
# @used-by :func:`dfh_prepare()`
# @used-by tests/221–240/239.py::T239::t5
# @used-by tests/221–240/239.py::T239::t8
# @used-by tests/221–240/239.py::T239::t9
# @used-by tests/81–100/97.py::T97::t4
# @used-by tests/81–100/97.py::T97::t7
def dfh_prepare_once(root: Any, response: Any, conversation: Any=None, *, response_path: Any=None, platform: Any=None, backend: Any=None, watch: bool=False, watch_dir: Any=None, journal_directory: Any=None, blocked_report: bool=False, expected_turn_key: str | None=None, ops: dict[str, Any] | None=None) -> dict[str, Any]:
	_validate_prepare_response(response)
	eff_ops = ops or {}
	# 2027-01-01
	# "Validate benign Antigravity byte-tails in AnswerCheckReceipt before dfh_begin":
	# https://github.com/dmitry-ai/harness/issues/1612
	cfg = {'backend': backend, 'blocked_report': blocked_report, 'build_result': _build_begin_result, 'conversation': conversation, 'expected_turn_key': expected_turn_key, 'journal_directory': journal_directory, 'platform': platform, 'response_path': response_path, 'watch': watch, 'watch_dir': watch_dir}
	fast = AnswerCheckReceipt.try_fast_prepare(root, response, cfg, eff_ops)
	return fast if None is not fast else _prepare_once_full(root, response, cfg, eff_ops)
# @used-by :func:`_dispatch_completion_table()`
# @used-by :func:`agent_tools.completion.reconcile_unprepared_delivery()`
def dfh_reconcile_unprepared_delivery(root: Any, conversation: Any=None, *, platform: Any=None, backend: Any=None, from_step: int=0, journal_directory: Any=None, ops: dict[str, Any] | None=None) -> dict[str, Any]:
	eff_ops = ops or {}
	sync_fn = eff_ops.get('sync') or (lambda r, c=None, **kw: dfh_sync(r, c, ops=eff_ops, **kw))
	return sync_fn(root, conversation, platform=platform, backend=backend, from_step=from_step, journal_directory=journal_directory, adopt_conflict=True)
# @used-by :func:`_begin_live()`
# @used-by :func:`_dispatch_completion_table()`
# @used-by :func:`agent_tools.completion.sync()`
# @used-by :func:`dfh_reconcile_unprepared_delivery()`
# @used-by :meth:`Df.Harness.Hook.PreInvocationGate.PreInvocationGate.__reconcile_foreign_best_effort()`
def dfh_sync(root: Any, conversation: Any=None, *, platform: Any=None, backend: Any=None, from_step: int=0, journal_directory: Any=None, adopt_conflict: bool=False, all_open: bool=False, _preloaded_native: dict | None=None, ops: dict[str, Any] | None=None) -> dict[str, Any]:
	eff_ops = ops or {}
	if all_open:
		sync_fn = eff_ops.get('sync') or (lambda r, c=None, **kw: dfh_sync(r, c, ops=eff_ops, **kw))
		r = OpenTurnSyncer(root, journal_directory=journal_directory, adopt_conflict=adopt_conflict, from_step=from_step, folder_fn=eff_ops.get('folder') or dfh_turns_folder, dir_fn=eff_ops.get('directory') or dfh_journal_dir, read_fn=eff_ops.get('read') or dfh_read_meta, sync_fn=sync_fn).run()
	else:
		r = JournalReconciler(root, conversation, platform=platform, backend=backend, from_step=from_step, journal_directory=journal_directory, adopt_conflict=adopt_conflict, preloaded_native=_preloaded_native, _ops=eff_ops).run()
	return r
