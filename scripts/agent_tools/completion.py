# 2026-10-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
from pathlib import Path
from typing import Any
from Df.Harness.Completion.AnswerPreparer import AnswerPreparer as AnswerPreparationRunner
from Df.Harness.Completion.JournalReconciler import JournalReconciler as TurnJournalReconciler
from Df.Harness.lib.completion_checks import GATE_SPECS, VERIFIED_CHECK_KEYS, dfh_budget_status, dfh_delegation_status as _delegation_status, dfh_exec5_status, dfh_factual_kb_note_issues as _factual_kb_note_issues, dfh_gate_resolved as _gate_resolved, dfh_hook_crash_status as _hook_crash_status, dfh_http_fetch_status, dfh_instruction_snapshot, dfh_intermediate_or_language_issues, dfh_is_client_deliverable_path as _is_client_deliverable_path, dfh_issue_first_status as _issue_first_status, dfh_recoverable_step_status, dfh_similar_projects_metadata as _similar_projects_metadata, dfh_tdd_status as _tdd_status, dfh_violation_recovery, dfh_workflow_gate_resolved as _workflow_gate_resolved
from Df.Harness.lib.completion_child_trace import dfh_scan_child_trace_turn as _scan_child_trace_turn
from Df.Harness.lib.completion_commands import dfh_add_completion_parser_arguments as add_parser_arguments, dfh_begin, dfh_check_answer, dfh_execute_completion, dfh_prepare, dfh_prepare_once, dfh_reconcile_unprepared_delivery, dfh_sync
from Df.Harness.lib.completion_compaction import dfh_build_compaction_file_index, dfh_compact_compaction_check as _compact_compaction_check, dfh_compaction_status, dfh_find_evicted_cited_files as _find_evicted_cited_files, dfh_write_compaction_index_file
from Df.Harness.lib.completion_core import BUDGET_MAX_CHECKPOINTS, BUDGET_MAX_TOOL_STEPS, BUDGET_WINDOW_5H_MAX_STEPS, COMMANDS, DEL_MAX_ISSUE_ACTIONS_WITHOUT_SUBAGENTS, DEL_MAX_TOTAL_STEPS_WITHOUT_SUBAGENTS, DEL_MAX_UNPERSISTED_SOURCE_READS, DEL_MAX_UNPERSISTED_STEPS, RULE_REQUIREMENTS, RULES, dfh_active_turn as _active, dfh_conversation_journal_steps, dfh_format_conversation_journal_title as format_conversation_journal_title, dfh_hash as _hash, dfh_journal_lock, dfh_json as _json, dfh_native_scan, dfh_now as _now, dfh_persist, dfh_policy, dfh_read_meta as _read, dfh_recorded as _recorded, dfh_sync_antigravity_conversation_title, dfh_turn_key as _key, dfh_turn_lock, dfh_turns_folder as _folder
from Df.Harness.lib.completion_links import dfh_authored_nonquote_hrefs as _authored_nonquote_hrefs, dfh_response_link_issues as _response_link_issues
from Df.Harness.lib.completion_record import dfh_group, dfh_matches_recorded_response, dfh_record, dfh_same_turn_artifact_path as _same_turn_artifact_path
from Df.Harness.lib.completion_recovery import dfh_handoff_launcher_turn, dfh_issue_first_check_turn, dfh_ratchet_ok, dfh_recover_checkpoint, dfh_recover_turn_violation, dfh_similar_project_exempt, dfh_sync_conversation_title, dfh_tdd_check_turn
from Df.Harness.lib.completion_state import dfh_conflict, dfh_load_turn_state, dfh_new_turn_state, dfh_persist_turn_recovery, dfh_same_saved_request as _same_saved_request, dfh_unchanged
from . import journal
from .issue_lifecycle import code_and_issue_lifecycle_status as _code_and_issue_lifecycle_status, evidence_issue_files as _evidence_issue_files, evidence_issue_state as _evidence_issue_state, origin_repo_slug as _origin_repo_slug
from .journal_sync_all import finalize_conflict_turn, persist_turn_state, reconcile_before_begin, resolve_sync_provenance, sync_all_open
from .platforms import adapter
from .response_grounding import ResponseEvidenceAuditor, response_source_and_kb_issues
from .runtime import PRIMARY, platform_adapter_name, platform_name, settings, skip_shell_violations
from .storage import create_bytes, data_dir_for, locked, replace_bytes, write_immutable_bytes
_find_orphan_or_overwritten_steps = journal.find_orphan_or_overwritten_steps
_norm_journal_response_text = journal.norm_journal_response_text
_norm_journal_text = journal.norm_journal_text
_strip_local_file_scheme = journal.strip_local_file_scheme
# @used-by :func:`_completion_ops()`
def _ag_title_sync(cid: str, title: str, *, backend: Any=None) -> dict[str, Any]:
	from .platforms import antigravity as ag_mod
	return ag_mod.update_conversation_title(cid, title, backend=backend)
# @used-by :func:`_budget_status()`
# @used-by :func:`_conflict()`
# @used-by :func:`_exec5_status()`
# @used-by :func:`_group()`
# @used-by :func:`_http_fetch_status()`
# @used-by :func:`_instruction_snapshot()`
# @used-by :func:`_intermediate_or_language_issues()`
# @used-by :func:`_journal_lock()`
# @used-by :func:`_matches_recorded_response()`
# @used-by :func:`_native()`
# @used-by :func:`_new()`
# @used-by :func:`_persist()`
# @used-by :func:`_persist_turn_recovery()`
# @used-by :func:`_policy()`
# @used-by :func:`_prepare_once()`
# @used-by :func:`_record()`
# @used-by :func:`_recoverable_step_status()`
# @used-by :func:`_state()`
# @used-by :func:`_sync_antigravity_conversation_title()`
# @used-by :func:`_turn_lock()`
# @used-by :func:`_unchanged()`
# @used-by :func:`_violation_recovery()`
# @used-by :func:`begin()`
# @used-by :func:`check_answer()`
# @used-by :func:`conversation_journal_steps()`
# @used-by :func:`execute()`
# @used-by :func:`handoff_launcher_turn()`
# @used-by :func:`issue_first_check_turn()`
# @used-by :func:`prepare()`
# @used-by :func:`ratchet_ok()`
# @used-by :func:`reconcile_unprepared_delivery()`
# @used-by :func:`recover_checkpoint()`
# @used-by :func:`recover_turn_violation()`
# @used-by :func:`similar_project_exempt()`
# @used-by :func:`sync()`
# @used-by :func:`sync_conversation_title()`
# @used-by :func:`tdd_check_turn()`
def _completion_ops() -> dict[str, Any]:
	return {'adapter': adapter, 'begin': begin, 'budget_status': _budget_status, 'check_answer': check_answer, 'code_lifecycle_status': _code_and_issue_lifecycle_status, 'compaction_status': _compaction_status, 'conflict': _conflict, 'directory': _directory, 'folder': _folder, 'group': _group, 'handoff': handoff_launcher_turn, 'hash': _hash, 'issue_first_status': _issue_first_status, 'json': _json, 'key': _key, 'lang_issues': _intermediate_or_language_issues, 'locked': locked, 'native': _native, 'new': _new, 'now': _now, 'persist': _persist, 'platform_name': platform_name, 'policy': _policy, 'prepare': prepare, 'prepare_once': _prepare_once, 'primary': PRIMARY, 'read': _read, 'record': _record, 'settings': settings, 'state': _state, 'sync': sync, 'tdd_status': _tdd_status, 'title_sync_fn': _ag_title_sync}
# @used-by :func:`_completion_ops()`
def _budget_status(root, turn):
	return dfh_budget_status(root, turn, ops=_completion_ops())
# @used-by unused
def _build_compaction_file_index(root: Path, pre_reads: list[str], post_reads: list[str], evicted_unreread: list[str]) -> list[dict]:
	return dfh_build_compaction_file_index(root, pre_reads, post_reads, evicted_unreread, hash_fn=_hash)
# @used-by :func:`_completion_ops()`
def _compaction_status(root, key, turn):
	return dfh_compaction_status(root, key, turn, folder_fn=_folder, read_fn=_read, is_deliv_fn=_is_client_deliverable_path)
# @used-by :func:`_completion_ops()`
def _conflict(root, path, value, native, turn, response, detail, *, retryable=False):
	return dfh_conflict(root, path, value, native, turn, response, detail, retryable=retryable, ops=_completion_ops())
# @used-by :func:`_completion_ops()`
def _directory(root, selected=None):
	return journal.resolve_journal_dir(root, selected)
# @used-by unused
def _exec5_status(turn, root=None, key=None):
	return dfh_exec5_status(turn, root, key, ops=_completion_ops())
# @used-by :func:`_completion_ops()`
def _group(root, native, turn, response, directory, *, allow_reprepare=False):
	return dfh_group(root, native, turn, response, directory, allow_reprepare=allow_reprepare, ops=_completion_ops())
# @used-by unused
def _http_fetch_status(turn, root=None, key=None):
	return dfh_http_fetch_status(turn, root, key, ops=_completion_ops())
# @used-by unused
def _instruction_snapshot(root, native, *, stage):
	return dfh_instruction_snapshot(root, native, stage=stage, ops=_completion_ops())
# @used-by :func:`_completion_ops()`
def _intermediate_or_language_issues(requests, response: str) -> list[str]:
	return dfh_intermediate_or_language_issues(requests, response, ops=_completion_ops())
# @used-by unused
def _journal_lock(root):
	return dfh_journal_lock(root, ops=_completion_ops())
# @used-by unused
def _matches_recorded_response(recorded, raw_response: str, raw_sha: str) -> bool:
	return dfh_matches_recorded_response(recorded, raw_response, raw_sha, ops=_completion_ops())
# @used-by :func:`_completion_ops()`
# @used-by :meth:`Df.Harness.Tdd.MechanicalExemption.MechanicalExemption.__resolve_turn_key()`
def _native(root, conversation=None, *, platform=None, backend=None):
	return dfh_native_scan(root, conversation, platform=platform, backend=backend, ops=_completion_ops())
# @used-by :func:`_completion_ops()`
def _new(root, native, turn, *, recovered=False, journal_directory=None):
	return dfh_new_turn_state(root, native, turn, recovered=recovered, journal_directory=journal_directory, ops=_completion_ops())
# @used-by :func:`_completion_ops()`
def _persist(path, value):
	return dfh_persist(path, value, ops=_completion_ops())
# @used-by unused
def _persist_turn_recovery(root, conversation, suffix, build_receipt, *, platform=None, backend=None, clear_admission=False):
	return dfh_persist_turn_recovery(root, conversation, suffix, build_receipt, platform=platform, backend=backend, clear_admission=clear_admission, ops=_completion_ops())
# @used-by :func:`_completion_ops()`
def _policy():
	return dfh_policy(ops=_completion_ops())
# 2026-12-06 "Inject answer-prepare command in PreInvocation and resolve conversation via TurnReceiptRepository": https://github.com/dmitry-ai/harness/issues/555
# 2026-12-08 "Add BlockedReportInputSpecification and thread response_path across completion": https://github.com/dmitry-ai/harness/issues/635
# @used-by :func:`_completion_ops()`
def _prepare_once(root, response, conversation=None, *, response_path=None, platform=None, backend=None, watch=False, watch_dir=None, journal_directory=None, blocked_report=False, expected_turn_key=None):
	return dfh_prepare_once(root, response, conversation, response_path=response_path, platform=platform, backend=backend, watch=watch, watch_dir=watch_dir, journal_directory=journal_directory, blocked_report=blocked_report, expected_turn_key=expected_turn_key, ops=_completion_ops())
# 2026-12-01 "Retain terminal conflict step reservations as released_conflict for journal-sync adoption": https://github.com/dmitry-ai/harness/issues/501
# @used-by :func:`_completion_ops()`
def _record(root, native, turn, response, directory, *, existing=None, purpose='publication', allow_reprepare=False, adopt_conflict=False):
	return dfh_record(root, native, turn, response, directory, existing=existing, purpose=purpose, allow_reprepare=allow_reprepare, adopt_conflict=adopt_conflict, ops=_completion_ops())
# @used-by unused
def _recoverable_step_status(turn, violations_key, covered_key, root=None, key=None):
	return dfh_recoverable_step_status(turn, violations_key, covered_key, root, key, ops=_completion_ops())
# @used-by :func:`_completion_ops()`
def _state(root, native, turn, *, recovered=False, allow_extended=False, journal_directory=None, strict_journal=False):
	return dfh_load_turn_state(root, native, turn, recovered=recovered, allow_extended=allow_extended, journal_directory=journal_directory, strict_journal=strict_journal, ops=_completion_ops())
# @used-by unused
def _sync_antigravity_conversation_title(root, native: dict, journal_directory=None, *, dry_run: bool=False) -> dict | None:
	return dfh_sync_antigravity_conversation_title(root, native, journal_directory, dry_run=dry_run, ops=_completion_ops())
# @used-by unused
def _turn_lock(root, key):
	return dfh_turn_lock(root, key, ops=_completion_ops())
# @used-by unused
def _unchanged(root, native, turn):
	return dfh_unchanged(root, native, turn, ops=_completion_ops())
# @used-by unused
def _violation_recovery(root, key):
	return dfh_violation_recovery(root, key, ops=_completion_ops())
# @used-by unused
def _write_compaction_index_file(root: Path, key: str, turn: dict, comp_check: dict, *, step_records: list[dict] | None=None) -> str:
	return dfh_write_compaction_index_file(root, key, turn, comp_check, folder_fn=_folder, now_fn=_now, json_fn=_json, hash_fn=_hash, step_records=step_records)
# 2026-12-27
# "Enforce fail-closed StopGate with corrupt-transcript blocked-report fallback":
# https://github.com/dmitry-ai/harness/issues/1109
# @used-by :func:`_completion_ops()`
# @used-by :func:`check_pre_invocation._lazy_begin()`
# @used-by tests/81–100/97.py::T97::t4
# @used-by tests/81–100/97.py::T97::t6
# @used-by tests/81–100/97.py::T97::t7
def begin(root, conversation=None, *, platform=None, backend=None, journal_directory=None, dry_run=False, blocked_report=False, **_legacy):
	return dfh_begin(root, conversation, platform=platform, backend=backend, journal_directory=journal_directory, dry_run=dry_run, blocked_report=blocked_report, ops=_completion_ops(), **_legacy)
# 2026-12-06 "Inject answer-prepare command in PreInvocation and resolve conversation via TurnReceiptRepository": https://github.com/dmitry-ai/harness/issues/555
# @used-by :func:`_completion_ops()`
def check_answer(root, response, conversation=None, *, response_path=None, platform=None, backend=None, journal_directory=None, blocked_report=False, expected_turn_key=None):
	return dfh_check_answer(root, response, conversation, response_path=response_path, platform=platform, backend=backend, journal_directory=journal_directory, blocked_report=blocked_report, expected_turn_key=expected_turn_key, ops=_completion_ops())
# @used-by :meth:`Df.Harness.Meta.Blocks.Blocks.resolve_conversation_steps()`
def conversation_journal_steps(root, journal_directory, conversation_id: str) -> list[int]:
	return dfh_conversation_journal_steps(root, journal_directory, conversation_id, ops=_completion_ops())
# @used-by :func:`agent_tools.operations.execute()`
def execute(args):
	return dfh_execute_completion(args, ops=_completion_ops())
# @used-by :func:`_completion_ops()`
# @used-by :meth:`Df.Harness.Upwork.ProjectInitializer.ProjectInitializer.__maybe_handoff()`
def handoff_launcher_turn(launcher_root, target_root, job_id, *, conversation_id=None) -> list[dict]:
	return dfh_handoff_launcher_turn(launcher_root, target_root, job_id, conversation_id=conversation_id, ops=_completion_ops())
# @used-by unused
def issue_first_check_turn(root, conversation=None, *, platform=None, backend=None):
	return dfh_issue_first_check_turn(root, conversation, platform=platform, backend=backend, ops=_completion_ops())
# 2026-12-06 "Inject answer-prepare command in PreInvocation and resolve conversation via TurnReceiptRepository": https://github.com/dmitry-ai/harness/issues/555
# 2026-12-08 "Add BlockedReportInputSpecification and thread response_path across completion": https://github.com/dmitry-ai/harness/issues/635
# @used-by :func:`_completion_ops()`
def prepare(root, response, conversation=None, *, response_path=None, platform=None, backend=None, watch=False, watch_dir=None, journal_directory=None, wait_timeout: float=0.0, wait_poll: float=1.0, blocked_report: bool=False, expected_turn_key=None):
	return dfh_prepare(root, response, conversation, response_path=response_path, platform=platform, backend=backend, watch=watch, watch_dir=watch_dir, journal_directory=journal_directory, wait_timeout=wait_timeout, wait_poll=wait_poll, blocked_report=blocked_report, expected_turn_key=expected_turn_key, ops=_completion_ops())
# @used-by unused
def ratchet_ok(root, file_path, reason, conversation=None, *, platform=None, backend=None):
	return dfh_ratchet_ok(root, file_path, reason, conversation, platform=platform, backend=backend, ops=_completion_ops())
# @used-by unused
def reconcile_unprepared_delivery(root, conversation=None, *, platform=None, backend=None, from_step=0, journal_directory=None):
	return dfh_reconcile_unprepared_delivery(root, conversation, platform=platform, backend=backend, from_step=from_step, journal_directory=journal_directory, ops=_completion_ops())
# @used-by unused
def recover_checkpoint(root, conversation=None, *, platform=None, backend=None, dry_run=False):
	return dfh_recover_checkpoint(root, conversation, platform=platform, backend=backend, dry_run=dry_run, ops=_completion_ops())
# @used-by unused
def recover_turn_violation(root, conversation=None, *, reason=None, platform=None, backend=None):
	return dfh_recover_turn_violation(root, conversation, reason=reason, platform=platform, backend=backend, ops=_completion_ops())
# @used-by unused
def similar_project_exempt(root, peer, reason, conversation=None, *, platform=None, backend=None):
	return dfh_similar_project_exempt(root, peer, reason, conversation, platform=platform, backend=backend, ops=_completion_ops())
# @used-by :func:`_completion_ops()`
def sync(root, conversation=None, *, platform=None, backend=None, from_step=0, journal_directory=None, adopt_conflict=False, all_open=False, _preloaded_native=None):
	return dfh_sync(root, conversation, platform=platform, backend=backend, from_step=from_step, journal_directory=journal_directory, adopt_conflict=adopt_conflict, all_open=all_open, _preloaded_native=_preloaded_native, ops=_completion_ops())
# @used-by unused
def sync_conversation_title(root, conversation=None, *, platform=None, backend=None, journal_directory=None, dry_run: bool=False) -> dict:
	return dfh_sync_conversation_title(root, conversation, platform=platform, backend=backend, journal_directory=journal_directory, dry_run=dry_run, ops=_completion_ops())
# @used-by unused
def tdd_check_turn(root, conversation=None, *, platform=None, backend=None):
	return dfh_tdd_check_turn(root, conversation, platform=platform, backend=backend, ops=_completion_ops())