# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
# 2026-11-29 "Enforce one-way legacy ratchet on edits to existing Markdown files in MarkdownSlopGate and ResponseAuditor": https://github.com/dmitry-ai/harness/issues/470
from Df.Harness.lib.hook_markdown_ops import dfh_check_markdown_content, dfh_is_request_journal_file, dfh_resolve_markdown_content_with_baseline
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
class MarkdownSlopGate:
	# 2026-12-23 "Use O(U) indexed TraceEventCache and lazy table-permission checks across DOC-4 consumers": https://github.com/dmitry-ai/harness/issues/839
	# 2026-12-23 "Migrate DOC-4 consumers to TurnAspectPolicy and retire MarkdownTablePermissionSpecification": https://github.com/dmitry-ai/harness/issues/855
	# @used-by :meth:`MarkdownSlopGate.run()`
	def __allow_markdown_tables(self, content: str | None, resolved: str) -> bool:
		r = False
		if content and isinstance(content, str):
			from Df.Harness.lib.grounding_md import dfh_find_markdown_table_lines
			if dfh_find_markdown_table_lines(content):
				from Df.Harness.Aspect.StageAdapter import StageAdapter
				surface = StageAdapter.infer_surface(resolved)
				r = StageAdapter.allows_aspect_for_turn('doc4.markdown_table', surface, payload=self.__payload, target_path=resolved)
		return r
	# @used-by :func:`check_markdown_slop._evaluate_payload()`
	# @used-by :meth:`Df.Harness.Hook.RulesServerGate.RulesServerGate.__apply_markdown_slop()`
	# @used-by :meth:`test_aspect_policy_end_to_end.AspectPolicyEndToEndTests.test_02_real_prompts_grants_restrictions_and_non_directive_cases()`
	# @used-by :meth:`test_aspect_policy_end_to_end.AspectPolicyEndToEndTests.test_03_multi_turn_grant_inherit_and_revoke_lifecycle()`
	# @used-by :meth:`test_aspect_policy_end_to_end.AspectPolicyEndToEndTests.test_04_live_loopback_http_opencode_daemon_compiles_policy_into_markdown_slop_gate()`
	# @used-by :meth:`test_df_harness_s11_wave2d.DfHarnessS11Wave2DTests.test_hook_subsystem_classes()`
	# @used-by :meth:`test_hook_payload_contracts.HookPayloadContractsTests.test_03_pre_tool_use_and_stop_gate_envelopes_and_synthetic_ban()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_08_markdown_slop_gate_and_rules_failfast_policy_enforcement()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_12_r1_atomic_pretool_deferral_dotted_plugin_and_hook_policy()`
	# @used-by :meth:`test_markdown_ratchet.MarkdownRatchetTests.test_markdown_slop_gate_ratchets_legacy_edits_blocks_new_blocks_and_handles_cwd_and_mismatch()`
	# @used-by :meth:`test_scope1_markdown_table_permission.Scope1MarkdownTablePermissionTests.test_03_markdown_slop_gate_uses_compiled_aspect_policy_and_enforces_rule_file_hard_ban()`
	# @used-by :meth:`test_scope1_markdown_table_permission.Scope1MarkdownTablePermissionTests.test_05_multi_turn_aspect_policy_propagates_across_all_six_consumers_without_cross_chat_leak()`
	# @used-by :meth:`test_scope1_markdown_table_permission.Scope1MarkdownTablePermissionTests.test_06_r1_fixes_scratch_ownership_stale_pointer_historical_isolation_and_custom_overlay()`
	# @used-by :meth:`test_stall_circuit_breaker.StallCircuitBreakerTests.test_r1_failfast_markdown_slop_lock_balk_and_budget_counter_normalization()`
	# @used-by :meth:`test_stall_circuit_breaker.StallCircuitBreakerTests.test_r2_dual_hook_md_denial_contextvar_sharing_and_zero_lock_fast_path()`
	def __init__(self, payload: dict) -> None:
		self.__payload = payload
	# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
	# @used-by :meth:`MarkdownSlopGate.__resolve_violation_decision()`
	@staticmethod
	def __record_deferral(resolved: tuple, pending_deferrals: dict | None) -> None:
		if None is pending_deferrals:
			from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
			GateEnforcementPolicy.record_deferred_pre_tool(resolved[0], resolved[1], resolved[2], 'markdown_slop')
		else:
			pending_deferrals['resolved'] = resolved
			pending_deferrals.setdefault('gates', []).append('markdown_slop')
	# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
	# @used-by :meth:`MarkdownSlopGate.run()`
	def __resolve_violation_decision(self, violation: str, pending_deferrals: dict | None) -> dict:
		from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
		resolved = GateEnforcementPolicy.resolve_pre_tool_lease(self.__payload) if GateEnforcementPolicy.can_defer_hook_gate('markdown_slop') else None
		if None is resolved:
			r = {'decision': 'deny', 'reason': f'REJECTED (DOC-4 / VERIFY-1 Anti-Slop Hook): {violation}'}
		else:
			self.__record_deferral(resolved, pending_deferrals)
			r = {'decision': 'allow'}
		return r
	# 2026-11-29 "Enforce one-way legacy ratchet on edits to existing Markdown files in MarkdownSlopGate and ResponseAuditor": https://github.com/dmitry-ai/harness/issues/470
	# @used-by :func:`check_markdown_slop._evaluate_payload()`
	# @used-by :meth:`Df.Harness.Hook.RulesServerGate.RulesServerGate.__apply_markdown_slop()`
	# @used-by :meth:`test_aspect_policy_end_to_end.AspectPolicyEndToEndTests.test_02_real_prompts_grants_restrictions_and_non_directive_cases()`
	# @used-by :meth:`test_aspect_policy_end_to_end.AspectPolicyEndToEndTests.test_03_multi_turn_grant_inherit_and_revoke_lifecycle()`
	# @used-by :meth:`test_aspect_policy_end_to_end.AspectPolicyEndToEndTests.test_04_live_loopback_http_opencode_daemon_compiles_policy_into_markdown_slop_gate()`
	# @used-by :meth:`test_df_harness_s11_wave2d.DfHarnessS11Wave2DTests.test_hook_subsystem_classes()`
	# @used-by :meth:`test_hook_payload_contracts.HookPayloadContractsTests.test_03_pre_tool_use_and_stop_gate_envelopes_and_synthetic_ban()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_08_markdown_slop_gate_and_rules_failfast_policy_enforcement()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_12_r1_atomic_pretool_deferral_dotted_plugin_and_hook_policy()`
	# @used-by :meth:`test_markdown_ratchet.MarkdownRatchetTests.test_markdown_slop_gate_ratchets_legacy_edits_blocks_new_blocks_and_handles_cwd_and_mismatch()`
	# @used-by :meth:`test_scope1_markdown_table_permission.Scope1MarkdownTablePermissionTests.test_03_markdown_slop_gate_uses_compiled_aspect_policy_and_enforces_rule_file_hard_ban()`
	# @used-by :meth:`test_scope1_markdown_table_permission.Scope1MarkdownTablePermissionTests.test_05_multi_turn_aspect_policy_propagates_across_all_six_consumers_without_cross_chat_leak()`
	# @used-by :meth:`test_scope1_markdown_table_permission.Scope1MarkdownTablePermissionTests.test_06_r1_fixes_scratch_ownership_stale_pointer_historical_isolation_and_custom_overlay()`
	# @used-by :meth:`test_stall_circuit_breaker.StallCircuitBreakerTests.test_r1_failfast_markdown_slop_lock_balk_and_budget_counter_normalization()`
	# @used-by :meth:`test_stall_circuit_breaker.StallCircuitBreakerTests.test_r2_dual_hook_md_denial_contextvar_sharing_and_zero_lock_fast_path()`
	def run(self, *, pending_deferrals: dict | None=None) -> dict:
		tool_call = self.__payload.get('toolCall', {})
		name, args = (tool_call.get('name', ''), tool_call.get('args', {}))
		raw_p = str(args.get('Path', '') or '')
		cwd = str(self.__payload.get('cwd') or '').strip()
		p_obj = Path(raw_p) if raw_p else None
		resolved = str(p_obj if None is p_obj or p_obj.is_absolute() or (not cwd) else Path(cwd) / p_obj) if None is not p_obj else ''
		norm_p = resolved.replace('\\', '/').lower()
		decision = {'decision': 'allow'}
		if name in ('write_file', 'edit_file') and resolved and norm_p.endswith('.md') and (not dfh_is_request_journal_file(norm_p)):
			# 2026-12-22 "Honor explicit SCOPE-1 Markdown table permission across DOC-4 gates": https://github.com/dmitry-ai/harness/issues/831
			# 2026-12-23 "Use O(U) indexed TraceEventCache and lazy table-permission checks across DOC-4 consumers": https://github.com/dmitry-ai/harness/issues/839
			content, baseline = dfh_resolve_markdown_content_with_baseline(name, args, resolved)
			allow_tables = self.__allow_markdown_tables(content, resolved)
			violation = dfh_check_markdown_content(content, resolved, baseline=baseline, allow_markdown_tables=allow_tables)
			if violation:
				# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
				decision = self.__resolve_violation_decision(violation, pending_deferrals)
		return decision