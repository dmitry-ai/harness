# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
class RulesServerGate:
	# @used-by :func:`check_rules_and_server_gate._evaluate_payload()`
	# @used-by :meth:`test_arch_readonly_and_design_draft.ArchReadOnlyAndDesignDraftTests.test_06_rules_server_gate_does_not_record_telemetry_on_denied_call()`
	# @used-by :meth:`test_df_harness_s11_wave2d_hook_cov.DfHarnessS11Wave2dHookCovTests.test_addon_and_markdown_ops()`
	# @used-by :meth:`test_hook_consolidation_and_scratch_fastpath.HookConsolidationAndScratchFastpathTests.test_rules_server_gate_enforces_markdown_slop_in_single_process()`
	# @used-by :meth:`test_hook_payload_contracts.HookPayloadContractsTests.test_03_pre_tool_use_and_stop_gate_envelopes_and_synthetic_ban()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_08_markdown_slop_gate_and_rules_failfast_policy_enforcement()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_12_r1_atomic_pretool_deferral_dotted_plugin_and_hook_policy()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_13_rules_server_gate_allow_flushes_deferred_gates_atomically()`
	# @used-by :meth:`test_path_registry_perf.PathRegistryPerformanceTests.test_non_temp_overlay_scan_and_scratch_md_skip_journal_disk_inspection()`
	# @used-by :meth:`test_stall_circuit_breaker.StallCircuitBreakerTests.test_r1_failfast_markdown_slop_lock_balk_and_budget_counter_normalization()`
	# @used-by :meth:`test_stall_circuit_breaker.StallCircuitBreakerTests.test_r2_dual_hook_md_denial_contextvar_sharing_and_zero_lock_fast_path()`
	# @used-by :meth:`test_table_permission_o1_lazy_consumers.TablePermissionO1LazyConsumersTests.test_01_rules_server_gate_table_free_md_opens_transcript_zero_times()`
	# @used-by :meth:`test_table_permission_o1_lazy_consumers.TablePermissionO1LazyConsumersTests.test_02_rules_server_gate_tabled_md_reads_o1_policy_with_zero_transcript_opens()`
	# @used-by :meth:`test_turn_budget_pretool_gate.TurnBudgetPreToolGateTests.test_pre_tool_gate_registry_discovery_code_autonomy_and_client_blocking()`
	# @used-by :meth:`test_turn_telemetry_recorder.TurnTelemetryRecorderTests.test_02_rules_server_gate_records_telemetry_only_on_allow_never_on_deny()`
	# @used-by :meth:`test_wave3_xref_and_worktree_guard.Wave3XrefAndWorktreeGuardTests.test_03b_failfast_and_rules_server_gate_worktree_guard()`
	def __init__(self, payload: dict) -> None:
		self.__payload = payload
	# 2026-12-20 "Support Python data-model Xref edges and linked-worktree full-suite guard": https://github.com/dmitry-ai/harness/issues/796
	# @used-by :meth:`RulesServerGate.run()`
	@staticmethod
	def __apply_failfast(name: str, args: dict, decision: dict, cwd: str | None=None) -> dict:
		r = decision
		if 'run_command' == name and 'allow' == decision.get('decision'):
			from agent_tools.failfast_gate import evaluate_pre_tool_use_test_failfast
			ff_err, ff_overwrite = evaluate_pre_tool_use_test_failfast(name, args, cwd=cwd)
			if ff_err:
				r = {'decision': 'deny', 'reason': f'REJECTED (EXEC-2-TEST-FAILFAST-GATE): {ff_err}'}
			elif ff_overwrite:
				r = {'decision': 'allow', 'overwrite': ff_overwrite, 'reason': 'EXEC-2-TEST-FAILFAST-GATE: Normalized test command fail-fast and WaitMsBeforeAsync.'}
		return r
	# 2026-12-02 "Implement StallCircuitState and StallCircuitGate zero-progress loop detector": https://github.com/dmitry-ai/harness/issues/537
	# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
	# @used-by :meth:`RulesServerGate.run()`
	@staticmethod
	def __apply_markdown_slop(name: str, args: dict, decision: dict, payload: dict, pending_deferrals: dict) -> dict:
		r = decision
		raw_p = str((args or {}).get('Path') or '').strip()
		if 'allow' == decision.get('decision') and name in ('edit_file', 'write_file') and raw_p.lower().endswith('.md'):
			from Df.Harness.Hook.MarkdownSlopGate import MarkdownSlopGate
			r = MarkdownSlopGate(payload).run(pending_deferrals=pending_deferrals)
		return r
	# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
	# @used-by :meth:`RulesServerGate.run()`
	@staticmethod
	def __flush_pending_deferrals(decision: dict, pending_deferrals: dict) -> None:
		if 'allow' == decision.get('decision') and pending_deferrals.get('gates'):
			from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
			GateEnforcementPolicy.flush_deferred_pre_tools(pending_deferrals)
	# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
	# 2026-12-09 "Retire turn_budget PreToolGate into post-allow TurnTelemetryRecorder facade": https://github.com/dmitry-ai/harness/issues/642
	# @used-by :meth:`RulesServerGate.run()`
	def __flush_telemetry(self, name: str, args: dict, decision: dict) -> None:
		if 'allow' == decision.get('decision') and name in ('edit_file', 'invoke_subagent', 'run_command', 'write_file'):
			from Df.Harness.Gate.TurnTelemetryRecorder import TurnTelemetryRecorder
			TurnTelemetryRecorder.record_allowed_telemetry(name, args, self.__payload)
	# 2026-12-02 "Implement StallCircuitState and StallCircuitGate zero-progress loop detector": https://github.com/dmitry-ai/harness/issues/537
	# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
	# @used-by :func:`check_rules_and_server_gate._evaluate_payload()`
	# @used-by :meth:`test_arch_readonly_and_design_draft.ArchReadOnlyAndDesignDraftTests.test_06_rules_server_gate_does_not_record_telemetry_on_denied_call()`
	# @used-by :meth:`test_df_harness_s11_wave2d_hook_cov.DfHarnessS11Wave2dHookCovTests.test_addon_and_markdown_ops()`
	# @used-by :meth:`test_hook_consolidation_and_scratch_fastpath.HookConsolidationAndScratchFastpathTests.test_rules_server_gate_enforces_markdown_slop_in_single_process()`
	# @used-by :meth:`test_hook_payload_contracts.HookPayloadContractsTests.test_03_pre_tool_use_and_stop_gate_envelopes_and_synthetic_ban()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_08_markdown_slop_gate_and_rules_failfast_policy_enforcement()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_12_r1_atomic_pretool_deferral_dotted_plugin_and_hook_policy()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_13_rules_server_gate_allow_flushes_deferred_gates_atomically()`
	# @used-by :meth:`test_path_registry_perf.PathRegistryPerformanceTests.test_non_temp_overlay_scan_and_scratch_md_skip_journal_disk_inspection()`
	# @used-by :meth:`test_stall_circuit_breaker.StallCircuitBreakerTests.test_r1_failfast_markdown_slop_lock_balk_and_budget_counter_normalization()`
	# @used-by :meth:`test_stall_circuit_breaker.StallCircuitBreakerTests.test_r2_dual_hook_md_denial_contextvar_sharing_and_zero_lock_fast_path()`
	# @used-by :meth:`test_table_permission_o1_lazy_consumers.TablePermissionO1LazyConsumersTests.test_01_rules_server_gate_table_free_md_opens_transcript_zero_times()`
	# @used-by :meth:`test_table_permission_o1_lazy_consumers.TablePermissionO1LazyConsumersTests.test_02_rules_server_gate_tabled_md_reads_o1_policy_with_zero_transcript_opens()`
	# @used-by :meth:`test_turn_budget_pretool_gate.TurnBudgetPreToolGateTests.test_pre_tool_gate_registry_discovery_code_autonomy_and_client_blocking()`
	# @used-by :meth:`test_turn_telemetry_recorder.TurnTelemetryRecorderTests.test_02_rules_server_gate_records_telemetry_only_on_allow_never_on_deny()`
	# @used-by :meth:`test_wave3_xref_and_worktree_guard.Wave3XrefAndWorktreeGuardTests.test_03b_failfast_and_rules_server_gate_worktree_guard()`
	def run(self) -> dict:
		from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
		from agent_tools.gates import run_pre_tool_gates
		tool_call = self.__payload.get('toolCall', {})
		name, args = (tool_call.get('name', ''), tool_call.get('args', {}))
		pending: dict = {}
		if name in PreToolRegistry.BUILTIN_TOOLS_MANIFEST['stall_circuit']:
			from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
			from Df.Harness.Gate.StallCircuitGate import StallCircuitGate
			with ActiveTurnPointer.scoped_turn_context():
				# 2026-12-20 "Support Python data-model Xref edges and linked-worktree full-suite guard": https://github.com/dmitry-ai/harness/issues/796
				dec = self.__apply_failfast(name, args, run_pre_tool_gates(name, args, self.__payload, record_stall=False, pending_deferrals=pending), cwd=self.__payload.get('cwd'))
				r = self.__apply_markdown_slop(name, args, dec, self.__payload, pending)
				self.__flush_pending_deferrals(r, pending)
				self.__flush_telemetry(name, args, r)
				StallCircuitGate().record_outcome(name, args, self.__payload, r, denied_gate=StallCircuitGate.extract_denied_gate(r.get('reason')), denied_reason=r.get('reason'))
		else:
			r = self.__apply_failfast(name, args, run_pre_tool_gates(name, args, self.__payload, record_stall=False, pending_deferrals=pending), cwd=self.__payload.get('cwd'))
			self.__flush_pending_deferrals(r, pending)
			self.__flush_telemetry(name, args, r)
		return r