# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
# 2026-11-29 "Enforce one-way legacy ratchet on edits to existing Markdown files in MarkdownSlopGate and ResponseAuditor": https://github.com/dmitry-ai/harness/issues/470
# 2026-12-23 "Route MarkdownSlopGate through GateEngine and shared DOC-4 scan context": https://github.com/dmitry-ai/harness/issues/858
from Df.Harness.lib.hook_markdown_ops import dfh_is_request_journal_file, dfh_resolve_markdown_content_with_baseline
import re
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
class MarkdownSlopGate:
	# 2026-12-23 "Route MarkdownSlopGate through GateEngine and shared DOC-4 scan context": https://github.com/dmitry-ai/harness/issues/858
	# @used-by :meth:`MarkdownSlopGate.check_violation()`
	def __evaluate_content(self, content: str, baseline: str | None, resolved: str) -> str | None:
		from Df.Harness.Aspect.AspectCatalog import AspectCatalog
		from Df.Harness.Aspect.GateEngine import GateEngine
		from Df.Harness.Aspect.Stage import Stage
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		policy = StageAdapter.resolve_policy_for_pre_tool(self.__payload, target_path=resolved)
		tgt, ctx = StageAdapter.for_pre_tool(self.__payload, raw_text=content, baseline_text=baseline, allow_disk_baseline=False, policy=policy)
		dec = GateEngine(AspectCatalog.sub_registry(AspectCatalog.MARKDOWN_ASPECT_IDS)).evaluate(Stage.PRE_TOOL, tgt, ctx)
		viols = dec.get('violations') or ()
		return self.__format_violations(viols) if viols else None
	# 2026-12-23 "Route MarkdownSlopGate through GateEngine and shared DOC-4 scan context": https://github.com/dmitry-ai/harness/issues/858
	# @used-by :meth:`MarkdownSlopGate.__evaluate_content()`
	@staticmethod
	def __format_violations(viols: tuple) -> str:
		doc4 = [v.message for v in viols if 'DOC-4' == v.rule_ref]
		if doc4:
			r = re.sub('^DOC-4\\s+', '', doc4[0])
		else:
			from Df.Core.lib.array.other.unique_fast import dfa_unique_fast
			unique = dfa_unique_fast([v.message for v in viols])
			r = unique[0] if 1 == len(unique) else f'{len(unique)} grounding issues: ' + '; '.join(unique)
		return r
	# @used-by :func:`agent_tools.gates.markdown_slop.check()`
	# @used-by :func:`check_markdown_slop._evaluate_payload()`
	# @used-by :meth:`test_aspect_policy_end_to_end.AspectPolicyEndToEndTests.test_02_real_prompts_grants_restrictions_and_non_directive_cases()`
	# @used-by :meth:`test_aspect_policy_end_to_end.AspectPolicyEndToEndTests.test_03_multi_turn_grant_inherit_and_revoke_lifecycle()`
	# @used-by :meth:`test_aspect_policy_end_to_end.AspectPolicyEndToEndTests.test_04_live_loopback_http_opencode_daemon_compiles_policy_into_markdown_slop_gate()`
	# @used-by :meth:`test_df_harness_s11_wave2d.DfHarnessS11Wave2DTests.test_hook_subsystem_classes()`
	# @used-by :meth:`test_hook_payload_contracts.HookPayloadContractsTests.test_03_pre_tool_use_and_stop_gate_envelopes_and_synthetic_ban()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_08_markdown_slop_gate_and_rules_failfast_policy_enforcement()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_12_r1_atomic_pretool_deferral_dotted_plugin_and_hook_policy()`
	# @used-by :meth:`test_markdown_ratchet.MarkdownRatchetTests.test_markdown_slop_gate_ratchets_legacy_edits_blocks_new_blocks_and_handles_cwd_and_mismatch()`
	# @used-by :meth:`test_markdown_slop_gate_engine.MarkdownSlopGateEngineTests.test_02_markdown_slop_gate_enforces_per_aspect_surface_waivers_via_gate_engine()`
	# @used-by :meth:`test_markdown_slop_gate_engine.MarkdownSlopGateEngineTests.test_03_scratch_drafts_skip_root_scan_and_stateless_payloads_skip_policy_disk_io()`
	# @used-by :meth:`test_markdown_slop_gate_engine.MarkdownSlopGateEngineTests.test_05_r1_fixes_transcript_path_session_id_link6_regex_and_doc4_ratchet_parity()`
	# @used-by :meth:`test_policy_timeout_and_pretool_retry.PolicyTimeoutAndPretoolRetryTests.test_02_pretool_resolve_policy_retries_once_on_pending_retry_and_allows_markdown_table()`
	# @used-by :meth:`test_policy_timeout_and_pretool_retry.PolicyTimeoutAndPretoolRetryTests.test_04_r1_fixes_shared_ask_question_deadline_fail_closed_retry_cas_and_port_default()`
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
	# 2026-12-23 "Register markdown_slop builtin gate and remove embedded RulesServerGate hook": https://github.com/dmitry-ai/harness/issues/859
	# @used-by :func:`agent_tools.gates.markdown_slop.check()`
	# @used-by :meth:`MarkdownSlopGate.run()`
	def check_violation(self) -> str | None:
		tool_call = self.__payload.get('toolCall', {})
		name, args = (tool_call.get('name', ''), tool_call.get('args', {}))
		raw_p = str(args.get('Path', '') or '')
		cwd = str(self.__payload.get('cwd') or '').strip()
		p_obj = Path(raw_p) if raw_p else None
		resolved = str(p_obj if None is p_obj or p_obj.is_absolute() or (not cwd) else Path(cwd) / p_obj) if None is not p_obj else ''
		norm_p = resolved.replace('\\', '/').lower()
		r: str | None = None
		if name in ('write_file', 'edit_file') and resolved and norm_p.endswith('.md') and (not dfh_is_request_journal_file(norm_p)):
			content, baseline = dfh_resolve_markdown_content_with_baseline(name, args, resolved)
			r = self.__evaluate_content(content, baseline, resolved) if content and isinstance(content, str) else None
		return r
	# 2026-11-29 "Enforce one-way legacy ratchet on edits to existing Markdown files in MarkdownSlopGate and ResponseAuditor": https://github.com/dmitry-ai/harness/issues/470
	# 2026-12-23 "Register markdown_slop builtin gate and remove embedded RulesServerGate hook": https://github.com/dmitry-ai/harness/issues/859
	# @used-by :func:`check_markdown_slop._evaluate_payload()`
	# @used-by :meth:`test_aspect_policy_end_to_end.AspectPolicyEndToEndTests.test_02_real_prompts_grants_restrictions_and_non_directive_cases()`
	# @used-by :meth:`test_aspect_policy_end_to_end.AspectPolicyEndToEndTests.test_03_multi_turn_grant_inherit_and_revoke_lifecycle()`
	# @used-by :meth:`test_aspect_policy_end_to_end.AspectPolicyEndToEndTests.test_04_live_loopback_http_opencode_daemon_compiles_policy_into_markdown_slop_gate()`
	# @used-by :meth:`test_df_harness_s11_wave2d.DfHarnessS11Wave2DTests.test_hook_subsystem_classes()`
	# @used-by :meth:`test_hook_payload_contracts.HookPayloadContractsTests.test_03_pre_tool_use_and_stop_gate_envelopes_and_synthetic_ban()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_08_markdown_slop_gate_and_rules_failfast_policy_enforcement()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_12_r1_atomic_pretool_deferral_dotted_plugin_and_hook_policy()`
	# @used-by :meth:`test_markdown_ratchet.MarkdownRatchetTests.test_markdown_slop_gate_ratchets_legacy_edits_blocks_new_blocks_and_handles_cwd_and_mismatch()`
	# @used-by :meth:`test_markdown_slop_gate_engine.MarkdownSlopGateEngineTests.test_02_markdown_slop_gate_enforces_per_aspect_surface_waivers_via_gate_engine()`
	# @used-by :meth:`test_markdown_slop_gate_engine.MarkdownSlopGateEngineTests.test_03_scratch_drafts_skip_root_scan_and_stateless_payloads_skip_policy_disk_io()`
	# @used-by :meth:`test_markdown_slop_gate_engine.MarkdownSlopGateEngineTests.test_05_r1_fixes_transcript_path_session_id_link6_regex_and_doc4_ratchet_parity()`
	# @used-by :meth:`test_policy_timeout_and_pretool_retry.PolicyTimeoutAndPretoolRetryTests.test_02_pretool_resolve_policy_retries_once_on_pending_retry_and_allows_markdown_table()`
	# @used-by :meth:`test_policy_timeout_and_pretool_retry.PolicyTimeoutAndPretoolRetryTests.test_04_r1_fixes_shared_ask_question_deadline_fail_closed_retry_cas_and_port_default()`
	# @used-by :meth:`test_scope1_markdown_table_permission.Scope1MarkdownTablePermissionTests.test_03_markdown_slop_gate_uses_compiled_aspect_policy_and_enforces_rule_file_hard_ban()`
	# @used-by :meth:`test_scope1_markdown_table_permission.Scope1MarkdownTablePermissionTests.test_05_multi_turn_aspect_policy_propagates_across_all_six_consumers_without_cross_chat_leak()`
	# @used-by :meth:`test_scope1_markdown_table_permission.Scope1MarkdownTablePermissionTests.test_06_r1_fixes_scratch_ownership_stale_pointer_historical_isolation_and_custom_overlay()`
	# @used-by :meth:`test_stall_circuit_breaker.StallCircuitBreakerTests.test_r1_failfast_markdown_slop_lock_balk_and_budget_counter_normalization()`
	# @used-by :meth:`test_stall_circuit_breaker.StallCircuitBreakerTests.test_r2_dual_hook_md_denial_contextvar_sharing_and_zero_lock_fast_path()`
	def run(self, *, pending_deferrals: dict | None=None) -> dict:
		violation = self.check_violation()
		return self.__resolve_violation_decision(violation, pending_deferrals) if violation else {'decision': 'allow'}