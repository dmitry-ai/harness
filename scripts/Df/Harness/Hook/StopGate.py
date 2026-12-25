# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Hook.ContinuationGuard import ContinuationGuard
from Df.Harness.Hook.SubagentChecker import SubagentChecker
# 2026-12-08 "Consolidate hook workspace context resolution behind WorkspaceContextFacade": https://github.com/dmitry-ai/harness/issues/598
from Df.Harness.Hook.WorkspaceContextFacade import WorkspaceContextFacade
from Df.Harness.lib import journal as dfh_journal
from Df.Harness.lib.hook_runtime_ops import dfh_read_last_user_segment
from Df.Harness.lib.hook_stop_ops import dfh_evaluate_prepared_match, dfh_find_turn_state, dfh_is_journal_opt_out
from Df.Harness.lib.hook_subagent_ops import dfh_extract_segment_subagent_state
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
class StopGate:
	# @used-by :func:`check_stop_gate.evaluate_stop_payload()`
	# @used-by :func:`test_contract_invariants._assert_all_hooks_agree()`
	# @used-by :meth:`Df.Harness.Shadow.ReplayPipeline.ReplayPipeline.__run_stop_gate()`
	# @used-by :meth:`test_blocked_report_code_workspace.BlockedReportCodeWorkspaceTests.test_blocked_report_prepared_turn_allows_stop_checks_and_stop_gate_e2e()`
	# @used-by :meth:`test_df_harness_s11_wave2d_hook_cov.DfHarnessS11Wave2dHookCovTests.test_stop_gate_continuation_guard_and_emergency_capture()`
	# @used-by :meth:`test_hook_payload_contracts.HookPayloadContractsTests.test_03_pre_tool_use_and_stop_gate_envelopes_and_synthetic_ban()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_06_stop_gate_handoff_reconciler_consume_and_next_turn_strict()`
	# @used-by :meth:`test_opencode_hooks.OpenCodeLifecycleHooksTests.test_03_stop_gate_opencode_unprepared_prepared_silent_wait_and_opt_out()`
	# @used-by :meth:`test_opencode_hooks.OpenCodeLifecycleHooksTests.test_06_stop_gate_lingering_job_finish_parity_and_instance_fallback()`
	# @used-by :meth:`test_stage4c_contract_cleanup.Stage4cContractCleanupTests.test_05_journal_required_check_via_gate_engine_and_stop_gate_handoff_opt_out()`
	# @used-by :meth:`test_turn_scanner_and_stop_gate_prose.TurnScannerAndStopGateProseTests.test_stop_gate_blocks_post_subagent_prose_and_allows_silent_wait()`
	def __init__(self, payload: dict, *, backend_override: Path | None=None, settings_fn=None) -> None:
		self.__payload = payload
		self.__backend_override = backend_override
		self.__settings_fn = settings_fn
	# @used-by :meth:`StopGate.run()`
	# @used-by :meth:`test_stage4c_contract_cleanup.Stage4cContractCleanupTests.test_05_journal_required_check_via_gate_engine_and_stop_gate_handoff_opt_out()`
	def __evaluate_handoff(self, ctx: dict, state_ctx: dict) -> dict | None:
		matched_state = state_ctx['matched_state']
		r: dict | None = None
		if None is not matched_state and 'handed_off' == matched_state.get('status'):
			handoff_info = matched_state.get('handed_off_to') if isinstance(matched_state.get('handed_off_to'), dict) else {}
			handoff_raw = str(handoff_info.get('project_root') or '').strip()
			if handoff_raw:
				handoff_root = Path(handoff_raw).resolve()
				# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
				handoff_t_dir = dfh_journal.dfh_turns_dir(handoff_root)
				target_state = dfh_find_turn_state(handoff_t_dir, ctx['session_id'], state_ctx['last_user_step'])
				if None is target_state:
					reason = f'FILE-3 / SCOPE-3 Stop Gate: Launcher turn was handed off to {handoff_root}, which has no turn-begin / answer-prepare record for the active turn. Run turn-begin and answer-prepare (or answer-prepare --blocked-report after saving continuation.md if blocked) in {handoff_root} before finishing the response.'
					r = ContinuationGuard(state_ctx['t_dir'], ctx['session_id'], state_ctx['last_user_step'], matched_state, {'decision': 'continue', 'reason': reason}, self.__payload, segment=state_ctx['segment']).run()
				else:
					# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
					ctx['canon_root'] = handoff_root
					state_ctx['t_dir'] = handoff_t_dir
					state_ctx['matched_state'] = target_state
					# 2026-12-24 "Retire legacy regex consent and journal opt-out parsers into AspectCatalog": https://github.com/dmitry-ai/harness/issues/874
					if dfh_is_journal_opt_out(self.__payload, state_ctx['rows'], state_ctx['last_user_step'], target_state):
						r = {'decision': 'allow'}
		return r
	# @used-by :meth:`StopGate.run()`
	def __evaluate_matched_state(self, ctx: dict, state_ctx: dict) -> dict:
		from agent_tools.gates import run_stop_gates
		matched_state = state_ctx['matched_state']
		emergency_ctx = {'backend': ctx['backend'], 'last_planner_text': state_ctx['last_planner_text'], 'log_file': state_ctx['log_file'], 'platform': ctx.get('platform', 'antigravity'), 'root': ctx['canon_root'], 'rows': state_ctx['rows']}
		if None is matched_state:
			decision = {'decision': 'continue', 'reason': 'FILE-3 / SCOPE-3 Stop Gate: Active turn has no turn-begin / answer-prepare record. Run turn-begin and answer-prepare (or answer-prepare --blocked-report after saving continuation.md for a pre-finalize blocker) before finishing the response.'}
		else:
			# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
			gate_hit = run_stop_gates(matched_state, turns_dir=state_ctx['t_dir'])
			decision = gate_hit if None is not gate_hit else dfh_evaluate_prepared_match(matched_state, state_ctx['last_planner_text'])
		return ContinuationGuard(state_ctx['t_dir'], ctx['session_id'], state_ctx['last_user_step'], matched_state, decision, self.__payload, segment=state_ctx['segment'], emergency_ctx=emergency_ctx).run()
	# 2026-12-12 "Support OpenCode sessions in Harness lifecycle and PreToolUse hooks": https://github.com/dmitry-ai/harness/issues/692
	# @used-by :meth:`StopGate.__load_state_context()`
	def __load_opencode_state_context(self, ctx: dict) -> dict | None:
		from Df.Harness.lib.hook_opencode_ops import dfh_oc_load_stop_segment
		seg_info = dfh_oc_load_stop_segment(ctx.get('db_path'), ctx['session_id'])
		r: dict | None = None
		if None is not seg_info:
			silent_wait = seg_info['has_active_work'] and (not str(seg_info.get('post_subagent_planner_text') or '').strip())
			if not silent_wait:
				t_dir = dfh_journal.dfh_turns_dir(ctx['canon_root'])
				rows, last_u = (seg_info['rows'], seg_info['last_user_step'])
				matched_state = dfh_find_turn_state(t_dir, ctx['session_id'], last_u, rows=rows)
				if not dfh_is_journal_opt_out(self.__payload, rows, last_u, matched_state):
					r = {'last_planner_text': seg_info['last_planner_text'], 'last_user_step': last_u, 'log_file': ctx.get('db_path'), 'matched_state': matched_state, 'rows': rows, 'segment': seg_info['segment'], 't_dir': t_dir}
		return r
	# @used-by :meth:`StopGate.__load_state_context()`
	def __load_ag_state_context(self, ctx: dict) -> dict | None:
		t_path = ctx['t_path']
		logs_dir = t_path.parent if None is not t_path else (ctx['brain_dir'] / ctx['session_id'] / '.system_generated/logs')
		full_t, compact_t = (logs_dir / 'transcript_full.jsonl', logs_dir / 'transcript.jsonl')
		log_file = full_t if full_t.is_file() else (t_path if None is not t_path and t_path.is_file() else compact_t)
		r: dict | None = None
		if None is not log_file and log_file.is_file():
			rows, last_user_step, segment = dfh_read_last_user_segment(log_file, by_step_index=True)
			if None is not last_user_step:
				sub_state = dfh_extract_segment_subagent_state(segment)
				# 2026-12-02 "Guard TurnScanner fallback and add PostSubagentProseSpecification in StopGate": https://github.com/dmitry-ai/harness/issues/518
				silent_wait = (not str(sub_state.get('post_subagent_planner_text') or '').strip()) and SubagentChecker(sub_state, ctx['session_id'], ctx['conversations_db']).run()
				if not silent_wait:
					t_dir = dfh_journal.dfh_turns_dir(ctx['canon_root'])
					matched_state = dfh_find_turn_state(t_dir, ctx['session_id'], last_user_step, rows=rows)
					if not dfh_is_journal_opt_out(self.__payload, rows, last_user_step, matched_state):
						r = {'last_planner_text': sub_state['last_planner_text'], 'last_user_step': last_user_step, 'log_file': log_file, 'matched_state': matched_state, 'rows': rows, 'segment': segment, 't_dir': t_dir}
		return r
	# @used-by :meth:`StopGate.run()`
	def __load_state_context(self, ctx: dict) -> dict | None:
		return self.__load_opencode_state_context(ctx) if 'opencode' == ctx.get('platform') else self.__load_ag_state_context(ctx)
	# 2026-12-08 "Consolidate hook workspace context resolution behind WorkspaceContextFacade": https://github.com/dmitry-ai/harness/issues/598
	# @used-by :meth:`StopGate.run()`
	def __resolve_tracked_context(self) -> dict | None:
		r: dict | None = None
		if isinstance(self.__payload, dict) and 'NO_TOOL_CALL' == self.__payload.get('terminationReason') and (not bool(self.__payload.get('error'))) and False is not self.__payload.get('fullyIdle'):
			r = WorkspaceContextFacade.resolve_hook_context(self.__payload, backend_override=self.__backend_override, settings_fn=self.__settings_fn, allow_opencode=True)
		return r
	# @used-by :func:`check_stop_gate.evaluate_stop_payload()`
	# @used-by :func:`test_contract_invariants._assert_all_hooks_agree()`
	# @used-by :meth:`Df.Harness.Shadow.ReplayPipeline.ReplayPipeline.__run_stop_gate()`
	# @used-by :meth:`test_blocked_report_code_workspace.BlockedReportCodeWorkspaceTests.test_blocked_report_prepared_turn_allows_stop_checks_and_stop_gate_e2e()`
	# @used-by :meth:`test_df_harness_s11_wave2d_hook_cov.DfHarnessS11Wave2dHookCovTests.test_stop_gate_continuation_guard_and_emergency_capture()`
	# @used-by :meth:`test_hook_payload_contracts.HookPayloadContractsTests.test_03_pre_tool_use_and_stop_gate_envelopes_and_synthetic_ban()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_06_stop_gate_handoff_reconciler_consume_and_next_turn_strict()`
	# @used-by :meth:`test_opencode_hooks.OpenCodeLifecycleHooksTests.test_03_stop_gate_opencode_unprepared_prepared_silent_wait_and_opt_out()`
	# @used-by :meth:`test_opencode_hooks.OpenCodeLifecycleHooksTests.test_06_stop_gate_lingering_job_finish_parity_and_instance_fallback()`
	# @used-by :meth:`test_turn_scanner_and_stop_gate_prose.TurnScannerAndStopGateProseTests.test_stop_gate_blocks_post_subagent_prose_and_allows_silent_wait()`
	def run(self) -> dict:
		r = {'decision': 'allow'}
		ctx = self.__resolve_tracked_context()
		if None is not ctx:
			state_ctx = self.__load_state_context(ctx)
			if None is not state_ctx:
				handoff_decision = self.__evaluate_handoff(ctx, state_ctx)
				r = handoff_decision if None is not handoff_decision else self.__evaluate_matched_state(ctx, state_ctx)
		return r