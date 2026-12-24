# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from contextlib import contextmanager
from pathlib import Path
from Df.Harness.lib import journal as dfh_journal
from Df.Harness.lib.path_resolve import dfh_project_paths, dfh_var_value
from Df.Harness.lib.runtime_context import dfh_default_user_locale
import hashlib
import json
import sqlite3
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
# 2026-12-12 "Support OpenCode sessions in Harness lifecycle and PreToolUse hooks": https://github.com/dmitry-ai/harness/issues/692
# @used-by :func:`dfh_binding_violation_message()`
def _diagnose_no_active_turn(msg: str, canon_root: Path, conversation_id: str, backend: Path, *, platform: str='antigravity') -> str | None:
	r: str | None = None
	try:
		from Df.Harness.lib.request_binding import dfh_format_binding_diagnostic
		if 'opencode' == platform:
			from Df.Harness.Platform.OpenCode.TurnScanner import TurnScanner as Scanner
		else:
			from Df.Harness.Platform.Antigravity.TurnScanner import TurnScanner as Scanner
		native = Scanner(canon_root, conversation_id, backend=backend).scan()
		if any((not t.get('completed') and (not t.get('aborted')) for t in native.get('turns') or [])):
			if '(binding=' not in msg:
				diag = native.get('binding_diagnostic') if isinstance(native.get('binding_diagnostic'), dict) else {}
				detail = dfh_format_binding_diagnostic(diag.get('expected_root') or str(canon_root), diag.get('binding'), expected_job_id=diag.get('expected_job_id'))
				r = f'{msg} ({detail})' if detail else msg
			else:
				r = msg
	except Exception:
		r = None
	return r
# 2026-12-21 "Implement SHA-256 COMPACT-1 verification and live active_worktrees diagnostics": https://github.com/dmitry-ai/harness/issues/806
# @used-by :func:`dfh_format_turn_begin_message()`
def _format_active_worktrees_part(canon_root: Path) -> str:
	from Df.Harness.Git.ActiveWorktreeLocator import ActiveWorktreeLocator
	wts = ActiveWorktreeLocator.list_active_worktrees(canon_root)
	items = [f"{wt['path']}@{wt['branch']}" if wt.get('branch') else wt['path'] for wt in wts]
	return f", active_worktrees={'; '.join(items)}" if items else ''
# 2026-12-06 "Inject answer-prepare command in PreInvocation and resolve conversation via TurnReceiptRepository": https://github.com/dmitry-ai/harness/issues/555
# 2026-12-06 "Enable Python 3.15 lazy_imports flag on hook and launcher boundaries": https://github.com/dmitry-ai/harness/issues/558
# 2026-12-07 "Encapsulate CLI lazy_imports and add CommandRegexBanSpecification": https://github.com/dmitry-ai/harness/issues/567
# @used-by :func:`dfh_format_turn_begin_message()`
def _format_answer_prepare_cmd(canon_root: Path, scratch_ans: str, turn_key: str, cid: str, *, platform: str='antigravity') -> str:
	try:
		cli_path = (Path(dfh_var_value('HARNESS_SCRIPTS_DIR')) / 'harness.py').as_posix()
	except Exception:
		cli_path = (Path(__file__).resolve().parents[3] / 'harness.py').as_posix()
	target_flag = f'--conversation {cid}' if cid else f'--turn-key {turn_key}'
	eff_plat = 'opencode' if 'opencode' == platform else 'antigravity'
	return f'python "{cli_path}" answer-prepare "{canon_root.as_posix()}" --response-file "{scratch_ans}" --consume-input {target_flag} --platform {eff_plat}'
# 2026-12-24 "Support lite preset in TurnAspectPolicy and project Aspect Policy metadata": https://github.com/dmitry-ai/harness/issues/873
# @used-by :func:`dfh_format_turn_begin_message()`
def _format_aspect_policy_part(res: dict) -> str:
	r = ''
	if isinstance(res.get('aspect_policy_digest'), dict):
		from Df.Harness.Aspect.AspectPolicyPresenter import AspectPolicyPresenter
		r = AspectPolicyPresenter.turn_begin_segment(res)
	return r
# @used-by :func:`dfh_pre_flush_begin_context()`
# @used-by :meth:`test_df_harness_s11_wave2d_hook_cov.DfHarnessS11Wave2dHookCovTests.test_verif_pre_invocation_and_crash_ops()`
def _has_planner_steps(conversations_dir: Path, conversation_id: str) -> bool:
	conv_db = conversations_dir / f'{conversation_id}.db'
	r = False
	if conv_db.is_file():
		conn = sqlite3.connect(conv_db.resolve().as_uri() + '?mode=ro', uri=True)
		try:
			r = None is not conn.execute('SELECT 1 FROM steps WHERE step_type=15 LIMIT 1').fetchone()
		except Exception:
			r = False
		finally:
			conn.close()
	return r
# @used-by :func:`check_pre_invocation._binding_violation_message()`
# @used-by :meth:`Df.Harness.Hook.PreInvocationGate.PreInvocationGate.__run_begin()`
def dfh_binding_violation_message(exc: ValueError, canon_root: Path, conversation_id: str, backend: Path, *, platform: str='antigravity') -> str | None:
	msg = str(exc)
	if any((tok in msg for tok in ('partial record', 'primary/child identity is unavailable', 'Exact current native conversation UUID required', 'Exact native Antigravity conversation UUID required', 'Exact native OpenCode session ID'))):
		r: str | None = None
	elif any((tok in msg for tok in ('do not identify', 'bound to another project', 'already has a different journal', 'different native owner', 'exists in multiple Antigravity instances', 'exists in multiple OpenCode instances', 'A prepared answer does not cover'))):
		r = msg
	elif 'No active native user turn belonging entirely to this project' in msg:
		r = _diagnose_no_active_turn(msg, canon_root, conversation_id, backend, platform=platform)
	else:
		r = None
	return r
# @used-by :func:`Df.Harness.lib.hook_opencode_pretool_ops.dfh_oc_fallback_turn_binding()`
# @used-by :func:`Df.Harness.lib.hook_opencode_pretool_ops.dfh_oc_resolve_pre_tool_turn_binding()`
# @used-by :func:`check_pre_invocation._expected_turn_key()`
# @used-by :meth:`Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.__derive_turn_key()`
# @used-by :meth:`Df.Harness.Gate.GateEnforcementPolicy.GateEnforcementPolicy.__resolve_routed_binding()`
# @used-by :meth:`test_abandoned_active_turn_pointer_cleanup.AbandonedActiveTurnPointerCleanupTests.test_02_active_turn_pointer_rejects_stale_pointer_to_abandoned_turn()`
# @used-by :meth:`test_abandoned_active_turn_pointer_cleanup.AbandonedActiveTurnPointerCleanupTests.test_03_unmocked_opencode_fallback_does_not_resurrect_abandoned_pointer()`
# @used-by :meth:`test_abandoned_active_turn_pointer_cleanup.AbandonedActiveTurnPointerCleanupTests.test_04_unmocked_antigravity_fallback_does_not_resurrect_abandoned_pointer()`
# @used-by :meth:`test_df_harness_s11_wave2d_hook_cov.DfHarnessS11Wave2dHookCovTests.test_verif_pre_invocation_and_crash_ops()`
# @used-by :meth:`test_lite_override_store_and_cli.LiteOverrideStoreAndCliTests.test_cli_lite_enable_status_disable_roundtrip()`
# @used-by :meth:`test_opencode_hooks.OpenCodeLifecycleHooksTests.test_02_pre_invocation_gate_opencode_turn_begin_pointer_and_dedup()`
# @used-by :meth:`test_opencode_hooks.OpenCodeLifecycleHooksTests.test_03_stop_gate_opencode_unprepared_prepared_silent_wait_and_opt_out()`
# @used-by :meth:`test_opencode_hooks.OpenCodeLifecycleHooksTests.test_05_opencode_handoff_routing_and_pre_tool_use_no_typeerror()`
# @used-by :meth:`test_opencode_pre_invocation_fast_exit.OpenCodePreInvocationFastExitTests._write_turn()`
# @used-by :meth:`test_opencode_pretool_hooks.OpenCodePreToolHooksTests.test_01_locator_and_active_turn_pointer_opencode_fast_bootstrap_and_case()`
# @used-by :meth:`test_opencode_pretool_hooks.OpenCodePreToolHooksTests.test_02_gate_enforcement_policy_opencode_turn_binding_and_lite_lease()`
# @used-by :meth:`test_opencode_pretool_hooks.OpenCodePreToolHooksTests.test_03_turn_telemetry_recorder_opencode_primary_and_child_attribution()`
# @used-by :meth:`test_opencode_pretool_hooks.OpenCodePreToolHooksTests.test_04_issue_first_pre_tool_opencode_blocks_allows_and_inherits_parent()`
# @used-by :meth:`test_opencode_pretool_hooks.OpenCodePreToolHooksTests.test_07_r2_custom_db_worktree_cycle_handoff_o1_and_readonly_fastpath()`
def dfh_expected_turn_key(backend: Path, conversation_id: str, start_step: int, *, platform: str='antigravity') -> str:
	eff_plat = 'opencode' if 'opencode' == platform else 'antigravity'
	prefix = 'oc' if 'opencode' == eff_plat else 'ag'
	identity = [eff_plat, str(backend.resolve()), conversation_id, f'{prefix}-{conversation_id}-{start_step}']
	raw = (json.dumps(identity, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
	return hashlib.sha256(raw).hexdigest()[:40]
# 2026-12-06 "Inject answer-prepare command in PreInvocation and resolve conversation via TurnReceiptRepository": https://github.com/dmitry-ai/harness/issues/555
# @used-by :func:`check_pre_invocation._format_turn_begin_message()`
# @used-by :meth:`Df.Harness.Hook.PreInvocationGate.PreInvocationGate.__run_begin()`
# @used-by :meth:`test_active_worktrees_diagnostics.ActiveWorktreesDiagnosticsTests.test_03_turn_begin_message_and_worktree_isolation_gate_surface_active_worktrees()`
# @used-by :meth:`test_aspect_policy_lite_and_meta.AspectPolicyLiteAndMetaTests.test_03_turn_begin_message_surfaces_active_aspect_policy_and_omits_empty()`
# @used-by :meth:`test_command_regex_ban.TestCommandRegexBanAndCliLazyImports.test_turn_begin_command_specification_rejects_x_flags_and_accepts_plain_python()`
# @used-by :meth:`test_df_harness_s11_wave2d_hook_cov.DfHarnessS11Wave2dHookCovTests.test_turn_begin_message_answer_prepare_cmd_executes_first_try()`
# @used-by :meth:`test_df_harness_s11_wave2d_hook_cov.DfHarnessS11Wave2dHookCovTests.test_verif_pre_invocation_and_crash_ops()`
# @used-by :meth:`test_hook_startup_and_manifest_specs.HookStartupAndManifestSpecsTests.test_04_turn_begin_command_spec_validates_source_and_runtime_message()`
# @used-by :meth:`test_opencode_hooks.OpenCodeLifecycleHooksTests.test_04_turn_begin_command_spec_and_startup_budget()`
# @used-by :meth:`test_python315_lazy_imports_launchers.Python315LazyImportsLaunchersTests.test_canonical_hooks_manifest_git_wrapper_runner_and_pre_invocation_emit_lazy_imports()`
def dfh_format_turn_begin_message(canon_root: Path, res: dict, *, conversation_id: str | None=None, platform: str='antigravity') -> dict:
	from Df.Harness.lib.hook_addon_ops import dfh_format_pre_invocation_companion_warning
	turn_key = str(res['turn_key'])
	cid = str(res.get('conversation_id') or conversation_id or '').strip()
	cid_part = f', conversation_id={cid}' if cid else ''
	scratch_ans = dfh_scratch_answer_path(canon_root, turn_key)
	title_info = res.get('conversation_title_sync') if isinstance(res.get('conversation_title_sync'), dict) else {}
	title_val = title_info.get('title')
	title_part = f', journal_title={title_val}' if title_val else ''
	sim_peers = [str(p) for p in (res.get('similar_project_repos') or res.get('similar_projects') or ()) if str(p).strip()]
	peer_part = f", similar_peers={','.join(sim_peers)}" if sim_peers else ''
	def_loc = dfh_default_user_locale()
	loc_part = f', user_default_locale={def_loc}' if def_loc else ''
	# 2026-12-21 "Implement SHA-256 COMPACT-1 verification and live active_worktrees diagnostics": https://github.com/dmitry-ai/harness/issues/806
	# 2026-12-24 "Support lite preset in TurnAspectPolicy and project Aspect Policy metadata": https://github.com/dmitry-ai/harness/issues/873
	wt_part = _format_active_worktrees_part(canon_root) + _format_aspect_policy_part(res)
	comp_part = dfh_format_pre_invocation_companion_warning()
	prep_cmd = _format_answer_prepare_cmd(canon_root, scratch_ans, turn_key, cid, platform=platform)
	return {'injectSteps': [{'systemMessage': {'systemMessage': f'Harness PreInvocation: turn-begin initialized (turn_key={turn_key}{cid_part}{title_part}{peer_part}{loc_part}{wt_part}{comp_part}, scratch_answer={scratch_ans}, answer_prepare_cmd={prep_cmd}).'}}]}
# @used-by :func:`check_pre_invocation._latest_completed_user_step()`
# @used-by :meth:`Df.Harness.Hook.PreInvocationGate.PreInvocationGate.__resolve_step_and_target()`
def dfh_latest_completed_user_step(conversations_dir: Path, conversation_id: str) -> int | None:
	conv_db = conversations_dir / f'{conversation_id}.db'
	r: int | None = None
	if conv_db.is_file():
		conn = sqlite3.connect(conv_db.resolve().as_uri() + '?mode=ro', uri=True)
		try:
			row = conn.execute('SELECT MAX(idx) FROM steps WHERE step_type=14 AND status IN (3,5)').fetchone()
			r = int(row[0]) if row and None is not row[0] else None
		except Exception:
			r = None
		finally:
			conn.close()
	return r
# @used-by :func:`check_pre_invocation._pre_flush_begin_context()`
# @used-by :meth:`Df.Harness.Hook.PreInvocationGate.PreInvocationGate.__run_begin()`
@contextmanager
def dfh_pre_flush_begin_context(brain_dir: Path, conversations_dir: Path, conversation_id: str):
	logs_dir = brain_dir / conversation_id / '.system_generated/logs'
	full_t, comp_t = (logs_dir / 'transcript_full.jsonl', logs_dir / 'transcript.jsonl')
	if full_t.is_file() or comp_t.is_file() or _has_planner_steps(conversations_dir, conversation_id):
		yield
	else:
		from Df.Harness.lib.trace_common import PRE_FLUSH_READER_HOOK, dfh_read_jsonl_objects
		prev_hook = PRE_FLUSH_READER_HOOK[0]
		allowed = {full_t.resolve(), comp_t.resolve()}
		# @used-by :func:`dfh_pre_flush_begin_context()`
		def _empty_if_unflushed(source, *, partial_error=None):
			if not isinstance(source, (bytes, bytearray)) and (not Path(source).is_file()) and Path(source).resolve() in allowed:
				r: list = []
			else:
				PRE_FLUSH_READER_HOOK[0] = prev_hook
				try:
					r = dfh_read_jsonl_objects(source, partial_error=partial_error)
				finally:
					PRE_FLUSH_READER_HOOK[0] = _empty_if_unflushed
			return r
		PRE_FLUSH_READER_HOOK[0] = _empty_if_unflushed
		try:
			yield
		finally:
			PRE_FLUSH_READER_HOOK[0] = prev_hook
# @used-by :func:`check_pre_invocation._resolve_root()`
# @used-by :meth:`Df.Harness.Hook.WorkspaceContextFacade.WorkspaceContextFacade.resolve_hook_context()`
# @used-by :meth:`Df.Harness.Hook.WorkspaceContextFacade.WorkspaceContextFacade.resolve_pre_invocation()`
def dfh_resolve_hook_root(payload: dict) -> Path | None:
	from Df.Harness.lib.trace_common import dfh_local_uri_to_path
	cwd_raw = str(payload.get('cwd') or '').strip()
	r: Path | None = None
	if cwd_raw:
		cand = dfh_local_uri_to_path(cwd_raw) if cwd_raw.lower().startswith('file://') else Path(cwd_raw)
		r = Path(cand).resolve()
	else:
		ws = payload.get('workspacePaths')
		if isinstance(ws, list) and 1 == len(ws) and isinstance(ws[0], str) and ws[0].strip():
			raw = ws[0].strip()
			cand = dfh_local_uri_to_path(raw) if raw.lower().startswith('file://') else Path(raw)
			r = Path(cand).resolve()
	return r
# @used-by :func:`check_pre_invocation._resolve_pre_invocation_target()`
# @used-by :meth:`Df.Harness.Hook.PreInvocationGate.PreInvocationGate.__resolve_step_and_target()`
def dfh_resolve_pre_invocation_target(canon_root: Path, backend: Path, conversation_id: str, max_user_step: int, brain_dir: Path, conversations_dir: Path, t_path: Path | None) -> Path | None:
	from Df.Harness.lib.turn_routing_ops import dfh_resolve_active_turn_state
	orig_st = dfh_resolve_active_turn_state(dfh_journal.dfh_turns_dir(canon_root, explicit_only=True), conversation_id, max_user_step)
	if isinstance(orig_st, dict) and 'handed_off' == orig_st.get('status'):
		r: Path | None = None
	else:
		routed = dfh_routed_pre_invocation_root(canon_root, conversation_id, max_user_step, brain_dir, conversations_dir, t_path)
		r = None if dfh_turn_step_already_covered(dfh_journal.dfh_turns_dir(routed, explicit_only=True), backend, conversation_id, max_user_step) else routed
	return r
# 2026-12-12 "Support OpenCode sessions in Harness lifecycle and PreToolUse hooks": https://github.com/dmitry-ai/harness/issues/692
# @used-by :meth:`Df.Harness.Hook.PreInvocationGate.PreInvocationGate.__resolve_step_and_target()`
def dfh_resolve_opencode_pre_invocation_target(canon_root: Path, backend: Path, conversation_id: str, max_user_step: int, user_text: str | None) -> Path | None:
	from Df.Harness.lib.turn_routing_ops import dfh_resolve_active_turn_state, dfh_resolve_handoff_target_root
	orig_turns = dfh_journal.dfh_turns_dir(canon_root, explicit_only=True)
	orig_st = dfh_resolve_active_turn_state(orig_turns, conversation_id, max_user_step)
	if isinstance(orig_st, dict) and 'handed_off' == orig_st.get('status'):
		r: Path | None = None
	else:
		routed = dfh_resolve_handoff_target_root(orig_turns, conversation_id, max_user_step, user_text=user_text)
		eff_root = routed if None is not routed else canon_root
		r = None if dfh_turn_step_already_covered(dfh_journal.dfh_turns_dir(eff_root, explicit_only=True), backend, conversation_id, max_user_step) else eff_root
	return r
# @used-by :func:`check_pre_invocation._routed_pre_invocation_root()`
# @used-by :func:`dfh_resolve_pre_invocation_target()`
def dfh_routed_pre_invocation_root(canon_root: Path, conversation_id: str, max_user_step: int, brain_dir: Path, conversations_dir: Path, t_path: Path | None) -> Path:
	from Df.Harness.lib.turn_routing_ops import dfh_resolve_handoff_target_root
	routed = dfh_resolve_handoff_target_root(dfh_journal.dfh_turns_dir(canon_root, explicit_only=True), conversation_id, max_user_step, brain_dir=brain_dir, conversations_dir=conversations_dir, t_path=t_path)
	return routed if None is not routed else canon_root
# @used-by :func:`check_pre_invocation._scratch_answer_path()`
# @used-by :func:`dfh_format_turn_begin_message()`
def dfh_scratch_answer_path(canon_root: Path, turn_key: str) -> str:
	try:
		r = (dfh_project_paths(canon_root, exact_root=True).scratch_dir / f'answer-{turn_key}.md').as_posix()
	except Exception:
		r = (canon_root / '\ua616/data/scratch' / f'answer-{turn_key}.md').as_posix()
	return r
# @used-by :func:`check_pre_invocation._summary_primary_status()`
# @used-by :meth:`Df.Harness.Hook.WorkspaceContextFacade.WorkspaceContextFacade.__resolve_pre_invocation_tracked()`
def dfh_summary_primary_status(conversations_db: Path, conversation_id: str) -> str:
	r = 'unavailable'
	if conversations_db.is_file():
		conn = sqlite3.connect(conversations_db.resolve().as_uri() + '?mode=ro', uri=True)
		try:
			row = conn.execute('SELECT parent_conversation_id FROM conversation_summaries WHERE conversation_id=?', (conversation_id,)).fetchone()
			if None is not row:
				r = 'child' if bool(row[0]) else 'primary'
		except Exception:
			r = 'unavailable'
		finally:
			conn.close()
	return r
# @used-by :func:`check_pre_invocation._terminate_error()`
# @used-by :meth:`Df.Harness.Hook.PreInvocationGate.PreInvocationGate.__run_begin()`
# @used-by :meth:`Df.Harness.Hook.WorkspaceContextFacade.WorkspaceContextFacade.__resolve_ag_context()`
# @used-by :meth:`test_hook_payload_contracts.HookPayloadContractsTests.test_02_pre_invocation_input_and_output_contract()`
def dfh_terminate_error(message: str) -> dict:
	return {'injectSteps': [{'errorMessage': {'userMessage': f'Harness PreInvocation turn-begin blocked: {message}'}}], 'terminationBehavior': 'terminate'}
# @used-by :func:`check_pre_invocation._turn_step_already_covered()`
# @used-by :func:`dfh_resolve_opencode_pre_invocation_target()`
# @used-by :func:`dfh_resolve_pre_invocation_target()`
# @used-by :meth:`test_liveness_tail_and_abandoned_turns.LivenessTailAndAbandonedTurnsTests.test_04_abandoned_turn_terminal_in_budget_and_reopenable_on_live_begin()`
def dfh_turn_step_already_covered(t_dir: Path, backend: Path, conversation_id: str, max_user_step: int) -> bool:
	from Df.Harness.lib.turn_routing_ops import dfh_resolve_active_turn_state
	st = dfh_resolve_active_turn_state(t_dir, conversation_id, max_user_step)
	return isinstance(st, dict) and st.get('status') in ('open', 'prepared', 'delivered', 'conflict', 'handed_off')