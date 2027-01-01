# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from Df.Harness.Runtime.SettingsLoader import SettingsLoader
# 2026-12-06 "Implement lazy initialization across Harness hooks and CLI startup": https://github.com/dmitry-ai/harness/issues/556
from Df.Harness.lib.completion_cli_defs import COMPLETION_COMMANDS as COMMANDS
# 2026-12-02 "Implement one-shot lite lease store and user-authorized CLI commands": https://github.com/dmitry-ai/harness/issues/524
from Df.Harness.lib.hook_runtime_ops import AUX_TURN_SUFFIXES
from Df.Harness.lib.journal_core import dfh_resolve_journal_dir, dfh_same_journal_identity
from Df.Harness.lib.journal_integrity_ops import dfh_collect_conversation_journal_steps
from Df.Harness.lib.journal_records import dfh_iter_answer_group_records
from Df.Harness.lib.journal_reservations import dfh_iter_turn_reservations
from Df.Harness.lib.journal_sync_ops import dfh_persist_turn_state
from Df.Harness.lib.path_resolve import dfh_load_registry, dfh_project_paths, dfh_var_value
from Df.Harness.lib.path_schema import dfh_canonicalize_root_dir
from Df.Harness.lib.request_binding import dfh_format_binding_diagnostic
from Df.Harness.lib.runtime_context import dfh_platform_name
from Df.Harness.lib.runtime_instances import dfh_platform_adapter_name
import hashlib
import json
import os
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
# 2026-12-08 "Disable client volume ceilings and prohibit rotation or compaction blocked-report exits": https://github.com/dmitry-ai/harness/issues/629
BUDGET_MAX_CHECKPOINTS: int | None = None
BUDGET_MAX_TOOL_STEPS: int | None = None
BUDGET_WINDOW_5H_MAX_STEPS: int | None = None
DEL_MAX_ISSUE_ACTIONS_WITHOUT_SUBAGENTS = 3
DEL_MAX_TOTAL_STEPS_WITHOUT_SUBAGENTS = 60
DEL_MAX_UNPERSISTED_SOURCE_READS = 10
DEL_MAX_UNPERSISTED_STEPS = 40
# 2026-12-02 "Implement TurnBudgetPreToolGate with TurnBudgetCounter and code-workspace ceilings": https://github.com/dmitry-ai/harness/issues/521
# 2026-12-02 "Implement one-shot lite lease store and user-authorized CLI commands": https://github.com/dmitry-ai/harness/issues/524
NON_TURN_STATE_SUFFIXES = AUX_TURN_SUFFIXES
RULE_REQUIREMENTS = {'FILE-3': 'Before publication, the primary agent saves the exact request and complete final response via answer-prepare.', 'EXEC-5': 'Run read-only Git checks with `--no-optional-locks` to avoid updating the index as a side effect.', 'DOC-2': 'Frame any unknown or unproven explanation as a hypothesis with arguments for/against and an expert score in %.'}
RULES = {'FILE-3': ('rules/01-file-boundaries.md', 'file-3'), 'EXEC-5': ('rules/08-execution-and-tools.md', 'exec-5'), 'DOC-2': ('rules/04-statement-structure.md', 'doc-2')}
# 2026-12-06 "Implement lazy initialization across Harness hooks and CLI startup": https://github.com/dmitry-ai/harness/issues/556
_PREPARE_NATIVE_CAPTURE: ContextVar[dict[str, Any] | None] = ContextVar('dfh_prepare_native_capture', default=None)
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
# 2026-12-06 "Implement lazy initialization across Harness hooks and CLI startup": https://github.com/dmitry-ai/harness/issues/556
# @used-by :func:`dfh_native_stat_fingerprint()`
def _native_companion_dbs(native: dict[str, Any], *, settings_fn: Any=None) -> list[Path] | None:
	backend_raw, cid, plat, inst = (str(native.get('native_backend') or '').strip(), str(native.get('conversation_id') or '').strip(), str(native.get('platform') or '').strip().lower(), native.get('instance'))
	r: list[Path] | None = None
	try:
		if 'antigravity' == plat and backend_raw and cid:
			from Df.Harness.lib.ag_inputs import dfh_antigravity_paths
			paths = dfh_antigravity_paths(backend=backend_raw, instance=inst, conversation_id=cid, settings_fn=settings_fn)
			r = [Path(paths['conversations_db']), Path(paths['conversations_dir']) / f'{cid}.db']
		elif 'codex' == plat and backend_raw and False is native.get('has_subagent_threads'):
			from Df.Harness.lib.codex_trace import dfh_codex_paths, dfh_state_db_files
			dbs = list(dfh_state_db_files(dfh_codex_paths(backend_raw, profile=inst, conversation_id=cid or None, settings_fn=settings_fn)))
			r = dbs or None
		# 2026-12-12 "Wire OpenCode into Harness turn completion lifecycle and liveness probing": https://github.com/dmitry-ai/harness/issues/690
		elif 'opencode' == plat and backend_raw:
			from Df.Harness.lib.oc_db import dfh_oc_paths
			r = [Path(dfh_oc_paths(backend=backend_raw, instance=inst, conversation_id=cid or None, settings_fn=settings_fn)['db_path'])]
	except (OSError, ValueError):
		r = None
	return r
# 2026-12-06 "Implement lazy initialization across Harness hooks and CLI startup": https://github.com/dmitry-ai/harness/issues/556
# @used-by :func:`dfh_native_stat_fingerprint()`
def _native_source_sig(native: dict[str, Any], src_raw: str) -> tuple[tuple[str, int, int], ...] | None:
	src_p = Path(src_raw)
	try:
		src_st = src_p.stat()
	except OSError:
		r: tuple[tuple[str, int, int], ...] | None = None
	else:
		is_ag_short = 'antigravity' == str(native.get('platform') or '').strip().lower() and 'transcript.jsonl' == src_p.name
		extra = (_stat_optional_file(src_p.with_name('transcript_full.jsonl')),) if is_ag_short else ()
		r = ((src_p.as_posix(), src_st.st_mtime_ns, src_st.st_size), *extra)
	return r
# @used-by :func:`dfh_sync_antigravity_conversation_title()`
def _run_ag_title_sync(cid: str, title: str, steps: list[int], backend: Any, ops: dict[str, Any], *, adapter_kind: str='antigravity', instance: Any=None) -> dict[str, Any]:
	try:
		# 2026-12-12 "Wire OpenCode into Harness turn completion lifecycle and liveness probing": https://github.com/dmitry-ai/harness/issues/690
		if 'opencode' == adapter_kind:
			from Df.Harness.Platform.OpenCode.TitleSyncer import TitleSyncer as OcTitleSyncer
			oc_ops = {'settings': ops['settings']} if ops.get('settings') else None
			res = OcTitleSyncer(cid, title, backend=backend, instance=instance, _ops=oc_ops).run()
		elif None is not ops.get('title_sync_fn'):
			res = ops['title_sync_fn'](cid, title, backend=backend)
		else:
			from Df.Harness.Platform.Antigravity.TitleSyncer import TitleSyncer
			res = TitleSyncer(cid, title, backend=backend).run()
		r = {**res, 'steps': steps}
	except Exception as exc:
		r = {'synced': False, 'changed': False, 'title': title, 'steps': steps, 'conversation_id': cid, 'reason': 'sync_error', 'error': str(exc)}
	return r
# @used-by :func:`dfh_native_scan()`
def _scan_native_for_platform(root_p: Path, platform: str, conversation: str, backend: Any, ops: dict[str, Any]) -> dict[str, Any]:
	# 2027-01-01
	# "Bound Antigravity TurnScanner foreign sync via IncrementalScanPolicy":
	# https://github.com/dmitry-ai/harness/issues/1617
	adapter_fn, scan_opts = (ops.get('adapter'), ops.get('scan_options'))
	if None is not adapter_fn:
		adp = adapter_fn(platform)
		r = adp.native_answers_with_options(root_p, conversation, {'backend': backend, 'scan_options': scan_opts}) if scan_opts and hasattr(adp, 'native_answers_with_options') else adp.native_answers(root_p, conversation, backend=backend)
	else:
		settings_fn = ops.get('settings') or (lambda: SettingsLoader().run())
		plat_cfg = (settings_fn().get('platforms') or {}).get(platform)
		kind = dfh_platform_adapter_name(platform, plat_cfg, settings_fn=settings_fn)
		if 'codex' == kind:
			from Df.Harness.Platform.Codex.TurnScanner import TurnScanner as CxScanner
			r = CxScanner(root_p, conversation, backend=backend).scan()
		# 2026-12-12 "Wire OpenCode into Harness turn completion lifecycle and liveness probing": https://github.com/dmitry-ai/harness/issues/690
		elif 'opencode' == kind:
			from Df.Harness.Platform.OpenCode.TurnScanner import TurnScanner as OcScanner
			oc_ops = {'settings': ops['settings']} if ops.get('settings') else None
			r = OcScanner(root_p, conversation, backend=backend, _ops=oc_ops).scan()
		else:
			from Df.Harness.Platform.Antigravity.TurnScanner import TurnScanner as AgScanner
			r = AgScanner(root_p, conversation, backend=backend).scan(scan_options=scan_opts)
	return r
# 2026-12-06 "Implement lazy initialization across Harness hooks and CLI startup": https://github.com/dmitry-ai/harness/issues/556
# @used-by :func:`_native_source_sig()`
# @used-by :func:`_stat_sig_with_wal()`
def _stat_optional_file(path: Path) -> tuple[str, int, int]:
	try:
		st = path.stat()
		r = (path.as_posix(), st.st_mtime_ns, st.st_size)
	except OSError:
		r = (path.as_posix(), 0, 0)
	return r
# 2026-12-06 "Implement lazy initialization across Harness hooks and CLI startup": https://github.com/dmitry-ai/harness/issues/556
# @used-by :func:`dfh_native_stat_fingerprint()`
def _stat_sig_with_wal(paths: list[Path]) -> tuple[tuple[str, int, int], ...] | None:
	out: list[tuple[str, int, int]] = []
	ok = True
	for p in paths:
		try:
			pst = p.stat()
		except OSError:
			ok = False
			break
		out.append((p.as_posix(), pst.st_mtime_ns, pst.st_size))
		out.append(_stat_optional_file(Path(f'{p}-wal')))
		out.append(_stat_optional_file(Path(f'{p}-shm')))
	return tuple(out) if ok else None
# 2026-12-06 "Implement lazy initialization across Harness hooks and CLI startup": https://github.com/dmitry-ai/harness/issues/556
# @used-by :func:`Df.Harness.lib.completion_commands._capture_begin_native()`
# @used-by :func:`Df.Harness.lib.completion_commands.dfh_begin()`
# @used-by :func:`Df.Harness.lib.completion_state.dfh_unchanged()`
def dfh_active_native_capture() -> dict[str, Any] | None:
	return _PREPARE_NATIVE_CAPTURE.get()
# @used-by :func:`Df.Harness.lib.completion_commands._prepare_once_full()`
# @used-by :func:`Df.Harness.lib.completion_commands.dfh_begin()`
# @used-by :func:`Df.Harness.lib.completion_recovery._load_active_turn()`
# @used-by :func:`Df.Harness.lib.completion_recovery._scan_readonly_turn()`
# @used-by :func:`Df.Harness.lib.completion_state.dfh_persist_turn_recovery()`
# @used-by :func:`Df.Harness.lib.completion_state.dfh_unchanged()`
# @used-by :meth:`Df.Harness.Arch.AdrPrecedentStore.AdrPrecedentStore.resolve_active_turn_consent()`
# @used-by :meth:`Df.Harness.Completion.CorruptTranscriptFallbackState.CorruptTranscriptFallbackState.load_check_context()`
# @used-by :meth:`Df.Harness.Gate.LiteOverrideCli.LiteOverrideCli.__resolve_active_context()`
# @used-by :meth:`Df.Harness.Tdd.MechanicalExemption.MechanicalExemption.__resolve_turn_key()`
# @used-by :meth:`Df.Harness.Tdd.WorktreeLandParityChecker.WorktreeLandParityChecker.__select_turn()`
def dfh_active_turn(native: dict[str, Any]) -> dict[str, Any] | None:
	if not native['primary']:
		r: dict[str, Any] | None = None
	else:
		turn = next((t for t in native['turns'] if t['turn_id'] == native['active_turn_id']), None)
		if None is turn or not turn['owned'] or turn['aborted']:
			diag = native.get('binding_diagnostic') if isinstance(native.get('binding_diagnostic'), dict) else {}
			detail = dfh_format_binding_diagnostic(diag.get('expected_root'), diag.get('binding'), expected_job_id=diag.get('expected_job_id'))
			suffix = f' ({detail})' if detail else ''
			raise ValueError(f'No active native user turn belonging entirely to this project{suffix}')
		r = turn
	return r
# @used-by :func:`Df.Harness.lib.completion_record._maybe_prepend_journal_metadata()`
# @used-by :func:`Df.Harness.lib.completion_recovery.dfh_sync_conversation_title()`
# @used-by :func:`Df.Harness.lib.hook_stop_ops._record_emergency_files()`
# @used-by :func:`agent_tools.completion.conversation_journal_steps()`
# @used-by :func:`dfh_sync_antigravity_conversation_title()`
# @used-by :meth:`Df.Harness.Hook.FreestyleCapturer.FreestyleCapturer.__publish_files()`
# @used-by :meth:`Df.Harness.Journal.ConflictStepRestorer.ConflictStepRestorer.__build_plan()`
# @used-by :meth:`Df.Harness.Journal.JournalSplitReuniter.JournalSplitReuniter.__build_unified_header()`
def dfh_conversation_journal_steps(root: str | Path, journal_directory: Any, conversation_id: str, *, ops: dict[str, Any] | None=None) -> list[int]:
	eff_ops = ops or {}
	cid = str(conversation_id or '').strip().lower()
	if not cid:
		r: list[int] = []
	else:
		root_p = dfh_canonicalize_root_dir(root, dfh_load_registry())
		folder_fn = eff_ops.get('folder') or dfh_turns_folder
		dir_fn = eff_ops.get('directory') or dfh_journal_dir
		read_fn = eff_ops.get('read') or dfh_read_meta
		r = dfh_collect_conversation_journal_steps(folder_fn(root_p), dir_fn(root_p, journal_directory), cid, iter_groups_fn=dfh_iter_answer_group_records, iter_res_fn=dfh_iter_turn_reservations, read_fn=read_fn, same_j_fn=dfh_same_journal_identity)
	return r
# 2026-12-12 "Wire OpenCode into Harness turn completion lifecycle and liveness probing": https://github.com/dmitry-ai/harness/issues/690
# @used-by :func:`Df.Harness.lib.completion_commands._resolve_cli_turn_context()`
# @used-by :func:`Df.Harness.lib.completion_commands.dfh_check_answer()`
# @used-by :func:`Df.Harness.lib.completion_recovery._scan_readonly_turn()`
# @used-by :func:`dfh_native_scan()`
# @used-by :meth:`Df.Harness.Completion.AnswerCheckReceipt.AnswerCheckReceipt.try_fast_prepare()`
# @used-by :meth:`Df.Harness.Completion.CorruptTranscriptFallbackState.CorruptTranscriptFallbackState.__resolve_fallback_cid()`
# @used-by :meth:`Df.Harness.Gate.EmergencyOverrideCli.EmergencyOverrideCli.__resolve_cid_and_adapter()`
# @used-by :meth:`Df.Harness.Gate.FreestyleOverrideCli.FreestyleOverrideCli.__resolve_cid_and_adapter()`
def dfh_env_conversation_id(eff_adapter: str) -> str:
	env_key = {'codex': 'CODEX_THREAD_ID', 'opencode': 'OPENCODE_SESSION_ID'}.get(eff_adapter)
	return str(os.environ.get(env_key) or '').strip() if env_key else ''
# @used-by :func:`Df.Harness.lib.completion_recovery.dfh_sync_conversation_title()`
# @used-by :func:`dfh_sync_antigravity_conversation_title()`
# @used-by :meth:`Df.Harness.Journal.ConflictStepRestorer.ConflictStepRestorer.__build_header()`
# @used-by :meth:`Df.Harness.Journal.JournalSplitReuniter.JournalSplitReuniter.__build_unified_header()`
# @used-by :meth:`Df.Harness.Meta.Blocks.Blocks.conversation_label()`
def dfh_format_conversation_journal_title(steps: Any) -> str:
	ordered = sorted({st for st in (steps or ()) if int is type(st) and 1 <= st})
	return ', '.join((str(st) for st in ordered))
# @used-by :func:`Df.Harness.lib.completion_checks.dfh_instruction_snapshot()`
# @used-by :func:`Df.Harness.lib.completion_commands._begin_live()`
# @used-by :func:`Df.Harness.lib.completion_commands._build_begin_result()`
# @used-by :func:`Df.Harness.lib.completion_commands._prepare_once_full()`
# @used-by :func:`Df.Harness.lib.completion_commands.dfh_check_answer()`
# @used-by :func:`Df.Harness.lib.completion_record._build_record_receipt()`
# @used-by :func:`Df.Harness.lib.completion_record._resolve_existing_group_payload()`
# @used-by :func:`Df.Harness.lib.completion_record.dfh_group()`
# @used-by :func:`Df.Harness.lib.completion_record.dfh_matches_recorded_response()`
# @used-by :func:`Df.Harness.lib.completion_record.dfh_record()`
# @used-by :func:`Df.Harness.lib.completion_recovery._build_dry_run_checkpoint()`
# @used-by :func:`Df.Harness.lib.completion_recovery._execute_checkpoint_recovery()`
# @used-by :func:`Df.Harness.lib.completion_state.dfh_conflict()`
# @used-by :func:`agent_tools.completion._build_compaction_file_index()`
# @used-by :func:`agent_tools.completion._completion_ops()`
# @used-by :func:`agent_tools.completion._write_compaction_index_file()`
# @used-by :func:`dfh_policy()`
# @used-by :func:`dfh_turn_key()`
# @used-by :meth:`Df.Harness.Completion.AnswerPreparer.AnswerPreparer.__clean_body_sha()`
# @used-by :meth:`Df.Harness.Completion.AnswerPreparer.AnswerPreparer.__finalize_prepared_state()`
# @used-by :meth:`Df.Harness.Completion.AnswerPreparer.AnswerPreparer.__init_composite()`
# @used-by :meth:`Df.Harness.Completion.AnswerPreparer.AnswerPreparer.__verify_delivered_fast_path()`
# @used-by :meth:`Df.Harness.Completion.JournalReconciler.JournalReconciler.__existing_terminal_conflict()`
# @used-by :meth:`Df.Harness.Completion.JournalReconciler.JournalReconciler.__reconcile_turn()`
# @used-by :meth:`Df.Harness.Completion.JournalReconciler.JournalReconciler.__resolve_effective_response()`
# @used-by :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__resolve_lite_lease()`
# @used-by :meth:`Df.Harness.Journal.ArtifactBackfillReconciler.ArtifactBackfillReconciler.__update_turn_state()`
# @used-by :meth:`Df.Harness.Journal.ConflictReconcileCompatibility.ConflictReconcileCompatibility.resolve_delivered_suffix_turn()`
# @used-by :meth:`Df.Harness.Journal.ConflictReconcileCompatibility.ConflictReconcileCompatibility.verify_restored_conflict_turn()`
# @used-by :meth:`Df.Harness.Journal.ConflictStepRestorer.ConflictStepRestorer.__build_plan()`
# @used-by :meth:`Df.Harness.Journal.ConflictStepRestorer.ConflictStepRestorer.__write_sibling_state()`
# @used-by :meth:`Df.Harness.Journal.ConflictStepRestorer.ConflictStepRestorer.__write_target_state()`
# @used-by :meth:`Df.Harness.Journal.JournalSplitReuniter.JournalSplitReuniter.__build_plan()`
# @used-by :meth:`Df.Harness.Journal.JournalSplitReuniter.JournalSplitReuniter.__write_target_state()`
# @used-by tests/141–160/156.py::T156::_base_ops
# @used-by tests/221–240/239.py::T239::t5
# @used-by tests/241–260/243.py::T243::_build_frag
# @used-by tests/41–60/54.py::T54::_seed_delivered_suffix
# @used-by tests/41–60/54.py::T54::_write_group
# @used-by tests/61–80/64.py::T64::_seed_delivered_group
# @used-by tests/61–80/64.py::T64::t10
# @used-by tests/61–80/64.py::T64::t12
# @used-by tests/61–80/64.py::T64::t2
def dfh_hash(value: bytes) -> str:
	return hashlib.sha256(value).hexdigest()
# 2026-12-06 "Implement lazy initialization across Harness hooks and CLI startup": https://github.com/dmitry-ai/harness/issues/556
# @used-by :func:`Df.Harness.lib.completion_commands._capture_begin_native()`
# @used-by :func:`Df.Harness.lib.completion_commands.dfh_begin()`
# @used-by :func:`Df.Harness.lib.completion_state.dfh_unchanged()`
# @used-by :meth:`Df.Harness.Completion.CorruptTranscriptFallbackState.CorruptTranscriptFallbackState.resolve_prepare_native()`
# @used-by :meth:`Df.Harness.Completion.JournalReconciler.JournalReconciler.__init__()`
def dfh_is_default_native_ops(ops: dict[str, Any]) -> bool:
	native_fn, adapter_fn = (ops.get('native'), ops.get('adapter'))
	nat_ok = None is native_fn or native_fn is dfh_native_scan or ('function' == type(native_fn).__name__ and 'agent_tools.completion' == getattr(native_fn, '__module__', '') and '_native' == getattr(native_fn, '__name__', ''))
	adp_ok = None is adapter_fn or ('function' == type(adapter_fn).__name__ and 'agent_tools.platforms' == getattr(adapter_fn, '__module__', '') and 'adapter' == getattr(adapter_fn, '__name__', ''))
	return nat_ok and adp_ok
# @used-by :func:`Df.Harness.lib.completion_commands._begin_live()`
# @used-by :func:`Df.Harness.lib.completion_commands._collect_check_payload()`
# @used-by :func:`Df.Harness.lib.completion_commands.dfh_sync()`
# @used-by :func:`Df.Harness.lib.completion_record.dfh_record()`
# @used-by :func:`Df.Harness.lib.completion_recovery._handoff_single_turn()`
# @used-by :func:`Df.Harness.lib.completion_recovery.dfh_sync_conversation_title()`
# @used-by :func:`Df.Harness.lib.completion_state._merge_turn_requests()`
# @used-by :func:`Df.Harness.lib.completion_state._verify_turn_owner_and_journal()`
# @used-by :func:`Df.Harness.lib.completion_state.dfh_conflict()`
# @used-by :func:`Df.Harness.lib.completion_state.dfh_new_turn_state()`
# @used-by :func:`Df.Harness.lib.hook_stop_ops.dfh_record_emergency_locked()`
# @used-by :func:`dfh_conversation_journal_steps()`
# @used-by :meth:`Df.Harness.Completion.AnswerCheckReceipt.AnswerCheckReceipt.__fast_preconditions_ok()`
# @used-by :meth:`Df.Harness.Completion.JournalReconciler.JournalReconciler.__complete_turn_delivery()`
# @used-by :meth:`Df.Harness.Completion.JournalReconciler.JournalReconciler.__defer_unprepared_segment()`
# @used-by :meth:`Df.Harness.Completion.JournalReconciler.JournalReconciler.__resolve_unprepared_response()`
# @used-by :meth:`Df.Harness.Hook.FreestyleCapturer.FreestyleCapturer.__capture_locked()`
# @used-by :meth:`Df.Harness.Hook.PreInvocationGate.PreInvocationGate.__reconcile_foreign_best_effort()`
# @used-by :meth:`Df.Harness.Journal.ArtifactBackfillReconciler.ArtifactBackfillReconciler.run()`
# @used-by :meth:`Df.Harness.Journal.ConflictReconcileCompatibility.ConflictReconcileCompatibility.resolve_delivered_suffix_turn()`
# @used-by :meth:`Df.Harness.Journal.ConflictReconcileCompatibility.ConflictReconcileCompatibility.verify_restored_conflict_turn()`
# @used-by :meth:`Df.Harness.Journal.ConflictStepRestorer.ConflictStepRestorer.__validate_reservation()`
# @used-by :meth:`Df.Harness.Journal.JournalSplitReuniter.JournalSplitReuniter.__commit_locked()`
# @used-by :meth:`Df.Harness.Journal.JournalSplitReuniter.JournalSplitReuniter.__validate_target()`
def dfh_journal_dir(root: str | Path, selected: Any=None) -> Path:
	return dfh_resolve_journal_dir(root, selected)
# @used-by :func:`agent_tools.completion._journal_lock()`
# @used-by :meth:`Df.Harness.Completion.JournalReconciler.JournalReconciler.__reconcile_eligible()`
# @used-by :meth:`Df.Harness.Journal.ConflictStepRestorer.ConflictStepRestorer.__commit_locked()`
# @used-by :meth:`Df.Harness.Journal.JournalSplitReuniter.JournalSplitReuniter.__commit_locked()`
def dfh_journal_lock(root: str | Path, *, ops: dict[str, Any] | None=None) -> Path:
	folder_fn = (ops or {}).get('folder') or dfh_turns_folder
	return folder_fn(root) / 'journal.lock'
# @used-by :func:`Df.Harness.lib.completion_commands._begin_live()`
# @used-by :func:`Df.Harness.lib.completion_commands._build_begin_result()`
# @used-by :func:`Df.Harness.lib.completion_commands._prepare_once_full()`
# @used-by :func:`Df.Harness.lib.completion_recovery._execute_checkpoint_recovery()`
# @used-by :func:`Df.Harness.lib.completion_recovery._persist_similar_exemption()`
# @used-by :func:`Df.Harness.lib.completion_recovery.dfh_ratchet_ok()`
# @used-by :func:`Df.Harness.lib.completion_state.dfh_persist_turn_recovery()`
# @used-by :func:`agent_tools.completion._completion_ops()`
# @used-by :func:`agent_tools.completion._write_compaction_index_file()`
# @used-by :func:`dfh_persist()`
# @used-by :func:`dfh_turn_key()`
# @used-by :meth:`Df.Harness.Completion.AnswerPreparer.AnswerPreparer.__finalize_prepared_state()`
# @used-by :meth:`Df.Harness.Journal.ConflictStepRestorer.ConflictStepRestorer.__write_sibling_state()`
# @used-by :meth:`Df.Harness.Journal.ConflictStepRestorer.ConflictStepRestorer.__write_target_state()`
# @used-by :meth:`Df.Harness.Journal.JournalSplitReuniter.JournalSplitReuniter.__write_target_state()`
# @used-by tests/221–240/239.py::T239::t5
def dfh_json(value: Any) -> bytes:
	return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
# @used-by :func:`Df.Harness.lib.completion_recovery._load_active_turn()`
# @used-by :func:`Df.Harness.lib.completion_recovery._scan_readonly_turn()`
# @used-by :func:`Df.Harness.lib.completion_recovery.dfh_sync_conversation_title()`
# @used-by :func:`Df.Harness.lib.completion_state.dfh_persist_turn_recovery()`
# @used-by :func:`Df.Harness.lib.completion_state.dfh_unchanged()`
# @used-by :func:`agent_tools.completion._native()`
# @used-by :func:`dfh_is_default_native_ops()`
# @used-by :meth:`Df.Harness.Arch.AdrPrecedentStore.AdrPrecedentStore.resolve_active_turn_consent()`
# @used-by :meth:`Df.Harness.Completion.CorruptTranscriptFallbackState.CorruptTranscriptFallbackState.scan_or_fallback()`
# @used-by :meth:`Df.Harness.Completion.JournalReconciler.JournalReconciler.__init__()`
# @used-by :meth:`Df.Harness.Gate.LiteOverrideCli.LiteOverrideCli.__resolve_active_context()`
# @used-by :meth:`Df.Harness.Hook.EmergencyCapturer.EmergencyCapturer.run()`
# @used-by :meth:`Df.Harness.Hook.FreestyleCapturer.FreestyleCapturer.run()`
# @used-by :meth:`Df.Harness.Journal.ArtifactBackfillReconciler.ArtifactBackfillReconciler.__scan_native_artifacts()`
# @used-by :meth:`Df.Harness.Tdd.WorktreeLandParityChecker.WorktreeLandParityChecker.__extract_events()`
# @used-by tests/241–260/244.py::T244::t5
def dfh_native_scan(root: str | Path, conversation: str | None=None, *, platform: str | None=None, backend: Any=None, ops: dict[str, Any] | None=None) -> dict[str, Any]:
	eff_ops = ops or {}
	settings_fn = eff_ops.get('settings')
	plat_fn = eff_ops.get('platform_name') or (lambda p: dfh_platform_name(p, settings_fn=settings_fn))
	eff_plat = plat_fn(platform)
	# 2026-12-12 "Wire OpenCode into Harness turn completion lifecycle and liveness probing": https://github.com/dmitry-ai/harness/issues/690
	eff_conv = conversation or dfh_env_conversation_id(dfh_platform_adapter_name(eff_plat, settings_fn=settings_fn)) or None
	if not eff_conv:
		# 2026-12-06 "Inject answer-prepare command in PreInvocation and resolve conversation via TurnReceiptRepository": https://github.com/dmitry-ai/harness/issues/555
		raise ValueError('Select the actual current native conversation; no summary or neighbouring chat fallback. Pass --conversation <native-uuid> (for answer-prepare and answer-check, --turn-key <40-hex> or a scratch answer-<turn_key>.md file is also accepted)')
	return _scan_native_for_platform(Path(root).resolve(), eff_plat, eff_conv, backend, eff_ops)
# 2026-12-06 "Implement lazy initialization across Harness hooks and CLI startup": https://github.com/dmitry-ai/harness/issues/556
# @used-by :func:`Df.Harness.lib.completion_commands._capture_begin_native()`
# @used-by :func:`Df.Harness.lib.completion_commands.dfh_begin()`
# @used-by :func:`Df.Harness.lib.completion_state.dfh_unchanged()`
# @used-by :meth:`Df.Harness.Completion.CorruptTranscriptFallbackState.CorruptTranscriptFallbackState.resolve_prepare_native()`
def dfh_native_stat_fingerprint(native: dict[str, Any] | None, *, ops: dict[str, Any] | None=None) -> tuple[tuple[str, int, int], ...] | None:
	r: tuple[tuple[str, int, int], ...] | None = None
	if isinstance(native, dict) and native.get('primary'):
		src_raw = str(native.get('source_file') or '').strip()
		active_id = native.get('active_turn_id')
		active = next((t for t in (native.get('turns') or ()) if isinstance(t, dict) and t.get('turn_id') == active_id), None)
		del_d = active.get('delegation') if isinstance(active, dict) and isinstance(active.get('delegation'), dict) else {}
		settings_fn = (ops or {}).get('settings')
		dbs = _native_companion_dbs(native, settings_fn=settings_fn) if src_raw and None is not active and 0 == int(del_d.get('subagent_step_count') or 0) else None
		db_sig = _stat_sig_with_wal(dbs) if None is not dbs else None
		src_sig = _native_source_sig(native, src_raw) if None is not db_sig else None
		if None is not src_sig and None is not db_sig:
			r = (*src_sig, *db_sig)
	return r
# @used-by :func:`Df.Harness.lib.completion_checks.dfh_instruction_snapshot()`
# @used-by :func:`Df.Harness.lib.completion_commands._begin_live()`
# @used-by :func:`Df.Harness.lib.completion_record._build_record_receipt()`
# @used-by :func:`Df.Harness.lib.completion_recovery._execute_checkpoint_recovery()`
# @used-by :func:`Df.Harness.lib.completion_recovery._handoff_single_turn()`
# @used-by :func:`Df.Harness.lib.completion_recovery.dfh_ratchet_ok()`
# @used-by :func:`Df.Harness.lib.completion_recovery.dfh_recover_turn_violation()`
# @used-by :func:`Df.Harness.lib.completion_recovery.dfh_similar_project_exempt()`
# @used-by :func:`Df.Harness.lib.completion_state.dfh_new_turn_state()`
# @used-by :func:`Df.Harness.lib.hook_stop_ops._record_emergency_files()`
# @used-by :func:`agent_tools.completion._completion_ops()`
# @used-by :func:`agent_tools.completion._write_compaction_index_file()`
# @used-by :func:`dfh_persist()`
# @used-by :meth:`Df.Harness.Completion.AnswerPreparer.AnswerPreparer.__authorize_and_sync_workflow()`
# @used-by :meth:`Df.Harness.Completion.AnswerPreparer.AnswerPreparer.__finalize_prepared_state()`
# @used-by :meth:`Df.Harness.Completion.AnswerPreparer.AnswerPreparer.__record_and_raise_gate_failure()`
# @used-by :meth:`Df.Harness.Completion.AnswerPreparer.AnswerPreparer.__seal_primary_deliverables()`
# @used-by :meth:`Df.Harness.Completion.FreestyleCompletionFastPath.FreestyleCompletionFastPath.__finalize()`
# @used-by :meth:`Df.Harness.Completion.JournalReconciler.JournalReconciler.__build_delivery()`
# @used-by :meth:`Df.Harness.Completion.JournalReconciler.JournalReconciler.__complete_turn_delivery()`
# @used-by :meth:`Df.Harness.Gate.EmergencyOverrideStore.EmergencyOverrideStore.enable()`
# @used-by :meth:`Df.Harness.Gate.EmergencyOverrideStore.EmergencyOverrideStore.record_bypassed_gate()`
# @used-by :meth:`Df.Harness.Gate.EmergencyOverrideStore.EmergencyOverrideStore.revoke()`
# @used-by :meth:`Df.Harness.Gate.FreestyleOverrideStore.FreestyleOverrideStore.enable()`
# @used-by :meth:`Df.Harness.Gate.FreestyleOverrideStore.FreestyleOverrideStore.revoke()`
# @used-by :meth:`Df.Harness.Gate.LiteOverrideStore.LiteOverrideStore.enable()`
# @used-by :meth:`Df.Harness.Gate.LiteOverrideStore.LiteOverrideStore.mark_consumed()`
# @used-by :meth:`Df.Harness.Gate.LiteOverrideStore.LiteOverrideStore.mark_prepared()`
# @used-by :meth:`Df.Harness.Gate.LiteOverrideStore.LiteOverrideStore.record_deferred_gates()`
# @used-by :meth:`Df.Harness.Gate.LiteOverrideStore.LiteOverrideStore.revoke()`
# @used-by :meth:`Df.Harness.Hook.FreestyleCapturer.FreestyleCapturer.__complete_delivered()`
# @used-by :meth:`Df.Harness.Journal.ConflictStepRestorer.ConflictStepRestorer.__write_sibling_state()`
# @used-by :meth:`Df.Harness.Journal.ConflictStepRestorer.ConflictStepRestorer.__write_target_state()`
# @used-by :meth:`Df.Harness.Journal.JournalSplitReuniter.JournalSplitReuniter.__write_target_state()`
# @used-by tests/141–160/153.py
def dfh_now() -> str:
	return datetime.now(timezone.utc).isoformat()
# @used-by :func:`Df.Harness.lib.completion_commands._persist_begin_state()`
# @used-by :func:`Df.Harness.lib.completion_recovery._execute_checkpoint_recovery()`
# @used-by :func:`Df.Harness.lib.completion_recovery._handoff_single_turn()`
# @used-by :func:`Df.Harness.lib.completion_recovery._persist_similar_exemption()`
# @used-by :func:`Df.Harness.lib.completion_recovery.dfh_ratchet_ok()`
# @used-by :func:`Df.Harness.lib.completion_state.dfh_conflict()`
# @used-by :func:`Df.Harness.lib.completion_state.dfh_persist_turn_recovery()`
# @used-by :func:`Df.Harness.lib.hook_stop_ops._persist_emergency_state()`
# @used-by :func:`agent_tools.completion._persist()`
# @used-by :meth:`Df.Harness.Completion.AnswerCheckReceipt.AnswerCheckReceipt.persist()`
# @used-by :meth:`Df.Harness.Completion.AnswerPreparer.AnswerPreparer.__finalize_prepared_state()`
# @used-by :meth:`Df.Harness.Completion.AnswerPreparer.AnswerPreparer.__persist_lite_diagnostics()`
# @used-by :meth:`Df.Harness.Completion.AnswerPreparer.AnswerPreparer.__record_and_raise_gate_failure()`
# @used-by :meth:`Df.Harness.Completion.FreestyleCompletionFastPath.FreestyleCompletionFastPath.__finalize()`
# @used-by :meth:`Df.Harness.Completion.JournalReconciler.JournalReconciler.__complete_turn_delivery()`
# @used-by :meth:`Df.Harness.Hook.FreestyleCapturer.FreestyleCapturer.__complete_delivered()`
def dfh_persist(path: Path, value: dict[str, Any], *, ops: dict[str, Any] | None=None) -> None:
	eff_ops = ops or {}
	read_fn = eff_ops.get('read') or dfh_read_meta
	now_fn = eff_ops.get('now') or dfh_now
	json_fn = eff_ops.get('json') or dfh_json
	if not (path.exists() and read_fn(path) == value):
		value['updated_at'] = now_fn()
		dfh_persist_turn_state(path, json_fn(value), value)
# @used-by :func:`Df.Harness.lib.completion_state._upgrade_turn_defaults()`
# @used-by :func:`Df.Harness.lib.completion_state.dfh_new_turn_state()`
# @used-by :func:`agent_tools.completion._policy()`
def dfh_policy(*, ops: dict[str, Any] | None=None) -> dict[str, Any]:
	eff_ops = ops or {}
	primary = Path(eff_ops.get('primary') or dfh_var_value('HARNESS_CODE')).resolve()
	hash_fn = eff_ops.get('hash') or dfh_hash
	return {ident: {'source': rel, 'anchor': anchor, 'sha256': hash_fn((primary / rel).read_bytes()), 'requirement': RULE_REQUIREMENTS[ident]} for ident, (rel, anchor) in RULES.items()}
# 2026-12-06 "Implement lazy initialization across Harness hooks and CLI startup": https://github.com/dmitry-ai/harness/issues/556
# @used-by :func:`Df.Harness.lib.completion_commands._prepare_once_full()`
@contextmanager
def dfh_prepare_native_scope():
	capture: dict[str, Any] = {}
	tok = _PREPARE_NATIVE_CAPTURE.set(capture)
	try:
		yield capture
	finally:
		_PREPARE_NATIVE_CAPTURE.reset(tok)
# @used-by :func:`Df.Harness.lib.completion_checks.dfh_budget_status()`
# @used-by :func:`Df.Harness.lib.completion_checks.dfh_violation_recovery()`
# @used-by :func:`Df.Harness.lib.completion_commands._begin_live()`
# @used-by :func:`Df.Harness.lib.completion_commands.dfh_sync()`
# @used-by :func:`Df.Harness.lib.completion_record._commit_or_verify_journal_group()`
# @used-by :func:`Df.Harness.lib.completion_record._resolve_existing_group_payload()`
# @used-by :func:`Df.Harness.lib.completion_record._validate_record_preconditions()`
# @used-by :func:`Df.Harness.lib.completion_record.dfh_group()`
# @used-by :func:`Df.Harness.lib.completion_record.dfh_record()`
# @used-by :func:`Df.Harness.lib.completion_recovery._build_dry_run_checkpoint()`
# @used-by :func:`Df.Harness.lib.completion_recovery._execute_checkpoint_recovery()`
# @used-by :func:`Df.Harness.lib.completion_recovery._handoff_single_turn()`
# @used-by :func:`Df.Harness.lib.completion_recovery._persist_similar_exemption()`
# @used-by :func:`Df.Harness.lib.completion_recovery.dfh_handoff_launcher_turn()`
# @used-by :func:`Df.Harness.lib.completion_recovery.dfh_ratchet_ok()`
# @used-by :func:`Df.Harness.lib.completion_recovery.dfh_sync_conversation_title()`
# @used-by :func:`Df.Harness.lib.completion_state._load_turn_similar_exemptions()`
# @used-by :func:`Df.Harness.lib.completion_state._refresh_core_checks()`
# @used-by :func:`Df.Harness.lib.completion_state.dfh_load_turn_state()`
# @used-by :func:`Df.Harness.lib.completion_state.dfh_new_turn_state()`
# @used-by :func:`Df.Harness.lib.hook_stop_ops._record_emergency_files()`
# @used-by :func:`agent_tools.completion._compaction_status()`
# @used-by :func:`agent_tools.completion._completion_ops()`
# @used-by :func:`dfh_conversation_journal_steps()`
# @used-by :func:`dfh_persist()`
# @used-by :meth:`Df.Harness.Completion.AnswerCheckReceipt.AnswerCheckReceipt.__load_fast_bundle()`
# @used-by :meth:`Df.Harness.Completion.CorruptTranscriptFallbackState.CorruptTranscriptFallbackState.__child_check_value()`
# @used-by :meth:`Df.Harness.Completion.JournalReconciler.JournalReconciler.__sync_delivered_title()`
# @used-by :meth:`Df.Harness.Completion.TurnReceiptRepository.TurnReceiptRepository.__init__()`
# @used-by :meth:`Df.Harness.Hook.FreestyleCapturer.FreestyleCapturer.__publish_files()`
# @used-by :meth:`Df.Harness.Hook.PreInvocationGate.PreInvocationGate.__reconcile_foreign_best_effort()`
# @used-by :meth:`Df.Harness.Journal.ConflictReconcileCompatibility.ConflictReconcileCompatibility.resolve_delivered_suffix_turn()`
# @used-by :meth:`Df.Harness.Journal.ConflictReconcileCompatibility.ConflictReconcileCompatibility.verify_restored_conflict_turn()`
# @used-by :meth:`Df.Harness.Journal.ConflictStepRestorer.ConflictStepRestorer.__apply_writes()`
# @used-by :meth:`Df.Harness.Journal.ConflictStepRestorer.ConflictStepRestorer.__read_json_safe()`
# @used-by :meth:`Df.Harness.Journal.ConflictStepRestorer.ConflictStepRestorer.__rollback_locked()`
# @used-by :meth:`Df.Harness.Journal.ConflictStepRestorer.ConflictStepRestorer.__validate_turn_state()`
# @used-by :meth:`Df.Harness.Journal.JournalSplitReuniter.JournalSplitReuniter.__apply_writes()`
# @used-by :meth:`Df.Harness.Journal.JournalSplitReuniter.JournalSplitReuniter.__read_json_safe()`
# @used-by :meth:`Df.Harness.Journal.JournalSplitReuniter.JournalSplitReuniter.__rollback_locked()`
# @used-by :meth:`Df.Harness.Journal.JournalSplitReuniter.JournalSplitReuniter.__validate_absorbed_group()`
# @used-by :meth:`Df.Harness.Journal.JournalSplitReuniter.JournalSplitReuniter.__validate_turn_file()`
def dfh_read_meta(path: Path) -> dict[str, Any]:
	value = json.loads(path.read_bytes().decode('utf-8'))
	if not isinstance(value, dict):
		raise ValueError('Completion metadata must be a JSON object: ' + str(path))
	return value
# @used-by :func:`Df.Harness.lib.completion_commands._begin_live()`
# @used-by :func:`Df.Harness.lib.completion_recovery._safe_read_open_turn()`
# @used-by :func:`Df.Harness.lib.completion_state.dfh_conflict()`
# @used-by :func:`Df.Harness.lib.hook_stop_ops.dfh_record_emergency_locked()`
# @used-by :meth:`Df.Harness.Completion.AnswerPreparer.AnswerPreparer.__verify_delivered_fast_path()`
# @used-by :meth:`Df.Harness.Completion.AnswerPreparer.AnswerPreparer._record_journal_entry()`
# @used-by :meth:`Df.Harness.Completion.FreestyleCompletionFastPath.FreestyleCompletionFastPath.__record_entry()`
# @used-by :meth:`Df.Harness.Completion.JournalReconciler.JournalReconciler.__complete_turn_delivery()`
# @used-by :meth:`Df.Harness.Completion.JournalReconciler.JournalReconciler.__is_unrecorded_precheck_conflict()`
# @used-by :meth:`Df.Harness.Completion.JournalReconciler.JournalReconciler.__reconcile_turn()`
# @used-by :meth:`Df.Harness.Completion.JournalReconciler.JournalReconciler.__try_record_turn()`
# @used-by :meth:`Df.Harness.Hook.FreestyleCapturer.FreestyleCapturer.__capture_locked()`
# @used-by :meth:`Df.Harness.Journal.ConflictReconcileCompatibility.ConflictReconcileCompatibility.verify_restored_conflict_turn()`
# @used-by :meth:`Df.Harness.Journal.ConflictStepRestorer.ConflictStepRestorer.__build_sibling_entry()`
# @used-by :meth:`Df.Harness.Journal.ConflictStepRestorer.ConflictStepRestorer.__validate_turn_state()`
# @used-by :meth:`Df.Harness.Journal.JournalSplitReuniter.JournalSplitReuniter.__validate_target()`
def dfh_recorded(value: dict[str, Any]) -> dict[str, Any] | None:
	return next((rec for rec in (value.get('prepared'), value.get('journal_record'), value.get('delivery')) if isinstance(rec, dict) and 'journal_steps' in rec), None)
# @used-by :func:`Df.Harness.lib.completion_commands._apply_reconcile_and_title()`
# @used-by :func:`Df.Harness.lib.completion_recovery.dfh_sync_conversation_title()`
# @used-by :func:`agent_tools.completion._sync_antigravity_conversation_title()`
# @used-by :meth:`Df.Harness.Completion.AnswerPreparer.AnswerPreparer.__finalize_prepared_state()`
# @used-by :meth:`Df.Harness.Completion.FreestyleCompletionFastPath.FreestyleCompletionFastPath.__finalize()`
# @used-by :meth:`Df.Harness.Completion.JournalReconciler.JournalReconciler.__sync_delivered_title()`
# @used-by :meth:`Df.Harness.Hook.FreestyleCapturer.FreestyleCapturer.__complete_delivered()`
# @used-by :meth:`Df.Harness.Journal.ConflictStepRestorer.ConflictStepRestorer.run()`
# @used-by :meth:`Df.Harness.Journal.JournalSplitReuniter.JournalSplitReuniter.run()`
def dfh_sync_antigravity_conversation_title(root: str | Path, native: dict[str, Any], journal_directory: Any=None, *, dry_run: bool=False, ops: dict[str, Any] | None=None) -> dict[str, Any] | None:
	eff_ops = ops or {}
	settings_fn = eff_ops.get('settings')
	# 2026-12-12 "Wire OpenCode into Harness turn completion lifecycle and liveness probing": https://github.com/dmitry-ai/harness/issues/690
	adapter_kind = dfh_platform_adapter_name(native.get('platform'), settings_fn=settings_fn) if isinstance(native, dict) else ''
	cid_raw = str(native.get('conversation_id') or '').strip() if isinstance(native, dict) else ''
	cid = cid_raw if 'opencode' == adapter_kind else cid_raw.lower()
	if not isinstance(native, dict) or (not native.get('primary')) or adapter_kind not in ('antigravity', 'opencode') or (not cid):
		r: dict[str, Any] | None = None
	else:
		steps = dfh_conversation_journal_steps(root, journal_directory, cid, ops=eff_ops)
		title = dfh_format_conversation_journal_title(steps)
		if not title:
			r = {'synced': False, 'changed': False, 'title': '', 'steps': [], 'conversation_id': cid, 'reason': 'no_journal_steps'}
		elif dry_run:
			r = {'synced': False, 'changed': False, 'dry_run': True, 'title': title, 'steps': steps, 'conversation_id': cid}
		else:
			r = _run_ag_title_sync(cid, title, steps, native.get('native_backend'), eff_ops, adapter_kind=adapter_kind, instance=native.get('instance'))
	return r
# @used-by :func:`Df.Harness.lib.completion_commands._begin_live()`
# @used-by :func:`Df.Harness.lib.completion_commands._prepare_once_full()`
# @used-by :func:`Df.Harness.lib.completion_record._commit_or_verify_journal_group()`
# @used-by :func:`Df.Harness.lib.completion_record._maybe_prepend_journal_metadata()`
# @used-by :func:`Df.Harness.lib.completion_record.dfh_group()`
# @used-by :func:`Df.Harness.lib.completion_recovery._load_active_turn()`
# @used-by :func:`Df.Harness.lib.completion_recovery._scan_readonly_turn()`
# @used-by :func:`Df.Harness.lib.completion_state.dfh_load_turn_state()`
# @used-by :func:`Df.Harness.lib.completion_state.dfh_new_turn_state()`
# @used-by :func:`Df.Harness.lib.completion_state.dfh_persist_turn_recovery()`
# @used-by :func:`Df.Harness.lib.completion_state.dfh_unchanged()`
# @used-by :func:`agent_tools.completion._completion_ops()`
# @used-by :meth:`Df.Harness.Arch.AdrPrecedentStore.AdrPrecedentStore.resolve_active_turn_consent()`
# @used-by :meth:`Df.Harness.Completion.CorruptTranscriptFallbackState.CorruptTranscriptFallbackState.load_check_context()`
# @used-by :meth:`Df.Harness.Completion.JournalReconciler.JournalReconciler.__reconcile_eligible()`
# @used-by :meth:`Df.Harness.Gate.LiteOverrideCli.LiteOverrideCli.__resolve_active_context()`
# @used-by :meth:`Df.Harness.Hook.EmergencyCapturer.EmergencyCapturer.run()`
# @used-by :meth:`Df.Harness.Hook.FreestyleCapturer.FreestyleCapturer.run()`
# @used-by :meth:`Df.Harness.Journal.ConflictReconcileCompatibility.ConflictReconcileCompatibility.resolve_delivered_suffix_turn()`
# @used-by :meth:`Df.Harness.Tdd.MechanicalExemption.MechanicalExemption.__resolve_turn_key()`
# @used-by tests/141–160/155.py::T155::_run_capturer
# @used-by tests/141–160/155.py::T155::t1
# @used-by tests/241–260/243.py::T243::_seed_one
# @used-by tests/241–260/243.py::T243::t8
# @used-by tests/41–60/54.py::T54::_seed_delivered_suffix
# @used-by tests/61–80/64.py::T64::_seed_delivered_group
# @used-by tests/61–80/64.py::T64::_seed_scenario
# @used-by tests/81–100/97.py::T97::_seed_workspace
def dfh_turn_key(native: dict[str, Any], turn: dict[str, Any]) -> str:
	identity = [native['platform'], native['native_backend'], native['conversation_id'], turn['turn_id']]
	return dfh_hash(dfh_json(identity))[:40]
# @used-by :func:`Df.Harness.lib.completion_commands._begin_live()`
# @used-by :func:`Df.Harness.lib.completion_commands._prepare_once_full()`
# @used-by :func:`Df.Harness.lib.completion_recovery._execute_checkpoint_recovery()`
# @used-by :func:`Df.Harness.lib.completion_recovery._persist_similar_exemption()`
# @used-by :func:`Df.Harness.lib.completion_recovery.dfh_handoff_launcher_turn()`
# @used-by :func:`Df.Harness.lib.completion_recovery.dfh_ratchet_ok()`
# @used-by :func:`Df.Harness.lib.completion_state.dfh_persist_turn_recovery()`
# @used-by :func:`agent_tools.completion._turn_lock()`
# @used-by :meth:`Df.Harness.Completion.AnswerCheckReceipt.AnswerCheckReceipt.try_fast_prepare()`
# @used-by :meth:`Df.Harness.Completion.JournalReconciler.JournalReconciler.__reconcile_eligible()`
# @used-by :meth:`Df.Harness.Hook.EmergencyCapturer.EmergencyCapturer.run()`
# @used-by :meth:`Df.Harness.Hook.FreestyleCapturer.FreestyleCapturer.run()`
# @used-by :meth:`Df.Harness.Journal.ArtifactBackfillReconciler.ArtifactBackfillReconciler.__commit_step()`
# @used-by :meth:`Df.Harness.Journal.ConflictStepRestorer.ConflictStepRestorer.__commit_locked()`
# @used-by :meth:`Df.Harness.Journal.JournalSplitReuniter.JournalSplitReuniter.__commit_locked()`
def dfh_turn_lock(root: str | Path, key: str, *, ops: dict[str, Any] | None=None) -> Path:
	folder_fn = (ops or {}).get('folder') or dfh_turns_folder
	return folder_fn(root) / f'turn-{key}.lock'
# @used-by :func:`Df.Harness.lib.completion_checks.dfh_budget_status()`
# @used-by :func:`Df.Harness.lib.completion_checks.dfh_violation_recovery()`
# @used-by :func:`Df.Harness.lib.completion_commands._begin_live()`
# @used-by :func:`Df.Harness.lib.completion_commands.dfh_sync()`
# @used-by :func:`Df.Harness.lib.completion_record._maybe_prepend_journal_metadata()`
# @used-by :func:`Df.Harness.lib.completion_recovery._build_dry_run_checkpoint()`
# @used-by :func:`Df.Harness.lib.completion_recovery._execute_checkpoint_recovery()`
# @used-by :func:`Df.Harness.lib.completion_recovery._handoff_single_turn()`
# @used-by :func:`Df.Harness.lib.completion_recovery.dfh_handoff_launcher_turn()`
# @used-by :func:`Df.Harness.lib.completion_recovery.dfh_ratchet_ok()`
# @used-by :func:`Df.Harness.lib.completion_recovery.dfh_similar_project_exempt()`
# @used-by :func:`Df.Harness.lib.completion_recovery.dfh_sync_conversation_title()`
# @used-by :func:`Df.Harness.lib.completion_state._freestyle_revoked_step()`
# @used-by :func:`Df.Harness.lib.completion_state._load_turn_similar_exemptions()`
# @used-by :func:`Df.Harness.lib.completion_state._refresh_core_checks()`
# @used-by :func:`Df.Harness.lib.completion_state.dfh_conflict()`
# @used-by :func:`Df.Harness.lib.completion_state.dfh_load_turn_state()`
# @used-by :func:`Df.Harness.lib.completion_state.dfh_new_turn_state()`
# @used-by :func:`Df.Harness.lib.completion_state.dfh_persist_turn_recovery()`
# @used-by :func:`agent_tools.completion._compaction_status()`
# @used-by :func:`agent_tools.completion._completion_ops()`
# @used-by :func:`agent_tools.completion._write_compaction_index_file()`
# @used-by :func:`dfh_conversation_journal_steps()`
# @used-by :func:`dfh_journal_lock()`
# @used-by :func:`dfh_turn_lock()`
# @used-by :meth:`Df.Harness.Arch.AdrPrecedentStore.AdrPrecedentStore.resolve_active_turn_consent()`
# @used-by :meth:`Df.Harness.Completion.AnswerCheckReceipt.AnswerCheckReceipt.__compute_fields()`
# @used-by :meth:`Df.Harness.Completion.AnswerCheckReceipt.AnswerCheckReceipt.__load_fast_bundle()`
# @used-by :meth:`Df.Harness.Completion.AnswerCheckReceipt.AnswerCheckReceipt.receipt_path()`
# @used-by :meth:`Df.Harness.Completion.AnswerCheckReceipt.AnswerCheckReceipt.try_fast_prepare()`
# @used-by :meth:`Df.Harness.Completion.AnswerPreparer.AnswerPreparer.__active_lite_lease()`
# @used-by :meth:`Df.Harness.Completion.AnswerPreparer.AnswerPreparer.__check_unfinished_work_banner()`
# @used-by :meth:`Df.Harness.Completion.AnswerPreparer.AnswerPreparer.__finalize_prepared_state()`
# @used-by :meth:`Df.Harness.Completion.AnswerPreparer.AnswerPreparer.__mark_lite_prepared()`
# @used-by :meth:`Df.Harness.Completion.AnswerPreparer.AnswerPreparer.active_policy()`
# @used-by :meth:`Df.Harness.Completion.CorruptTranscriptFallbackState.CorruptTranscriptFallbackState.__child_check_value()`
# @used-by :meth:`Df.Harness.Completion.CorruptTranscriptFallbackState.CorruptTranscriptFallbackState.__find_matching_state()`
# @used-by :meth:`Df.Harness.Completion.FreestyleCompletionFastPath.FreestyleCompletionFastPath.__resolve_provenance()`
# @used-by :meth:`Df.Harness.Completion.JournalReconciler.JournalReconciler.__finalize_delivered_sidecars()`
# @used-by :meth:`Df.Harness.Completion.JournalReconciler.JournalReconciler.__prune_delivered_checkpoint_recovery()`
# @used-by :meth:`Df.Harness.Completion.JournalReconciler.JournalReconciler.__sync_delivered_title()`
# @used-by :meth:`Df.Harness.Completion.TurnReceiptRepository.TurnReceiptRepository.__init__()`
# @used-by :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__resolve_lite_lease()`
# @used-by :meth:`Df.Harness.Gate.EmergencyOverrideCli.EmergencyOverrideCli.__is_non_primary()`
# @used-by :meth:`Df.Harness.Gate.EmergencyOverrideCli.EmergencyOverrideCli.__resolve_context()`
# @used-by :meth:`Df.Harness.Gate.EmergencyReportSpecification.EmergencyReportSpecification.__ctx_identity()`
# @used-by :meth:`Df.Harness.Gate.EmergencyReportSpecification.EmergencyReportSpecification.check_runner()`
# @used-by :meth:`Df.Harness.Gate.FreestyleOverrideCli.FreestyleOverrideCli.__candidate_turns_dirs()`
# @used-by :meth:`Df.Harness.Gate.FreestyleOverrideCli.FreestyleOverrideCli.__is_non_primary()`
# @used-by :meth:`Df.Harness.Gate.FreestyleOverrideCli.FreestyleOverrideCli.__resolve_context()`
# @used-by :meth:`Df.Harness.Gate.LiteOverrideCli.LiteOverrideCli.__activate_if_consented()`
# @used-by :meth:`Df.Harness.Gate.LiteOverrideCli.LiteOverrideCli.__exec_lite_disable()`
# @used-by :meth:`Df.Harness.Gate.LiteOverrideCli.LiteOverrideCli.__exec_lite_status()`
# @used-by :meth:`Df.Harness.Gate.LiteOverrideCli.LiteOverrideCli.__read_turn_state_readonly()`
# @used-by :meth:`Df.Harness.Gate.LiteOverrideCli.LiteOverrideCli.__refresh_compiled_policy()`
# @used-by :meth:`Df.Harness.Gate.PlanDeliverableSpecification.PlanDeliverableSpecification.resolve_answer_policy()`
# @used-by :meth:`Df.Harness.Hook.PreInvocationGate.PreInvocationGate.__reconcile_foreign_best_effort()`
# @used-by :meth:`Df.Harness.Journal.ArtifactBackfillReconciler.ArtifactBackfillReconciler.__load_ag_rows()`
# @used-by :meth:`Df.Harness.Journal.ArtifactBackfillReconciler.ArtifactBackfillReconciler.__resolve_step_context()`
# @used-by :meth:`Df.Harness.Journal.ConflictReconcileCompatibility.ConflictReconcileCompatibility.resolve_delivered_suffix_turn()`
# @used-by :meth:`Df.Harness.Journal.ConflictStepRestorer.ConflictStepRestorer.__apply_writes()`
# @used-by :meth:`Df.Harness.Journal.ConflictStepRestorer.ConflictStepRestorer.__build_plan()`
# @used-by :meth:`Df.Harness.Journal.ConflictStepRestorer.ConflictStepRestorer.__commit_locked()`
# @used-by :meth:`Df.Harness.Journal.ConflictStepRestorer.ConflictStepRestorer.__rollback_locked()`
# @used-by :meth:`Df.Harness.Journal.JournalSplitReuniter.JournalSplitReuniter.__apply_writes()`
# @used-by :meth:`Df.Harness.Journal.JournalSplitReuniter.JournalSplitReuniter.__build_plan()`
# @used-by :meth:`Df.Harness.Journal.JournalSplitReuniter.JournalSplitReuniter.__commit_locked()`
# @used-by :meth:`Df.Harness.Journal.JournalSplitReuniter.JournalSplitReuniter.__rollback_locked()`
# @used-by :meth:`Df.Harness.Policy.PolicyCompilerService.PolicyCompilerService.compile_in_begin()`
# @used-by :meth:`Df.Harness.Policy.PolicyCompilerService.PolicyCompilerService.sync_begin_projection()`
def dfh_turns_folder(root: str | Path) -> Path:
	pp = dfh_project_paths(root, exact_root=True)
	return pp.turns_dir if pp.has_explicit_path('turns_dir') else (pp.data_dir / 'turns')