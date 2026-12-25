# 2026-12-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.Gate.LiteOverrideStore import LiteOverrideStore
# @used-by :meth:`Df.Harness.Completion.AnswerPreparer.AnswerPreparer._fail_gate()`
# @used-by :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.run()`
# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.run()`
# @used-by :meth:`Df.Harness.Gate.StopChecksGate.StopChecksGate.run()`
# @used-by :meth:`Df.Harness.Hook.MarkdownSlopGate.MarkdownSlopGate.run()`
class GateEnforcementPolicy:
	# 2026-12-07 "Wire heading_numbering gate across Harness completion pipelines with fixture migration": https://github.com/dmitry-ai/harness/issues/586
	DEFERRABLE_ANSWER_GATES = frozenset({
		'aa_partial_read', 'addon_observability', 'arch_audit', 'architecture', 'causal_probability', 'code_lifecycle', 'compaction', 'delegation', 'doc4', 'evicted_citations', 'exec5', 'heading_numbering', 'hook_crash', 'http_fetch', 'issue_first', 'links', 'problem_report', 'scope_deferral', 'source_grounding', 'tdd', 'verification_observability',
	})
	DEFERRABLE_HOOK_GATES = frozenset({'markdown_slop'})
	# 2026-12-07 "Remove ARCH-THRASH-GATE and ThrashCircuitState circuit breaker": https://github.com/dmitry-ai/harness/issues/569
	# 2026-12-09 "Retire turn_budget PreToolGate into post-allow TurnTelemetryRecorder facade": https://github.com/dmitry-ai/harness/issues/642
	# 2026-12-23 "Register markdown_slop builtin gate and remove embedded RulesServerGate hook": https://github.com/dmitry-ai/harness/issues/859
	DEFERRABLE_PRE_TOOL_MODULES = frozenset({
		'arch_audit', 'bulk_source_read', 'code_size', 'code_style', 'issue_comment', 'issue_first', 'markdown_slop', 'rules_budget', 'stall_circuit', 'tdd', 'xref',
	})
	# 2026-12-20 "Implement transactional ArtifactBackfillReconciler and journal-backfill-artifacts CLI": https://github.com/dmitry-ai/harness/issues/792
	# 2026-12-24 "Bind signed AnswerPrepareReceipt to StopChecksGate verification": https://github.com/dmitry-ai/harness/issues/872
	NON_WAIVABLE_ANSWER_GATES = frozenset({
		'answer_prepare_receipt', 'blocked_report', 'ephemeral_artifact_link', 'factual_kb_note', 'journal_admission', 'language_and_stub', 'plan_deliverable', 'prepared', 'review_authorize', 'scatter_banner', 'turn_unchanged', 'workflow', 'workflow_adoption',
	})
	NON_WAIVABLE_HOOK_GATES = frozenset({'test_failfast'})
	# 2026-12-07 "Add artifact-scoped epistemic convergence ledger and non-locking remediation gate": https://github.com/dmitry-ai/harness/issues/573
	# 2026-12-07 "Encapsulate CLI lazy_imports and add CommandRegexBanSpecification": https://github.com/dmitry-ai/harness/issues/567
	# 2026-12-08 "Implement leaf review contracts and non-waivable ReviewPromptPreToolGate": https://github.com/dmitry-ai/harness/issues/632
	# 2026-12-17 "Codify PowerShell 5.1 prohibition in shared rules and enforce addon parity": https://github.com/dmitry-ai/harness/issues/778
	# 2026-12-21 "Enforce subagent concurrency cap, 5h quota floor, and weekly uniform-pacing guard": https://github.com/dmitry-ai/harness/issues/810
	# 2026-12-22 "Implement ReviewerIsolationPreToolGate and Tier-0 anti-strawman enforcement": https://github.com/dmitry-ai/harness/issues/816
	# 2026-12-23 "Enforce dual-layer main-checkout Git mutation guard with lease-bound WorktreeMerger token": https://github.com/dmitry-ai/harness/issues/840
	# 2026-12-25 "Wire AppRegistry into PreToolUse and staged gate pipelines": https://github.com/dmitry-ai/harness/issues/925
	NON_WAIVABLE_PRE_TOOL_MODULES = frozenset({
		'app_aspects', 'ask_question_gate', 'batch_synthesis', 'browser_mcp', 'cdp_bypass', 'command_regex_ban', 'epistemic_convergence', 'external_write', 'git_write', 'journal_write', 'legacy_powershell', 'main_checkout_git_mutation', 'review_prompt', 'reviewer_isolation', 'schedule_gate', 'send_message_gate', 'server_hygiene', 'subagent_concurrency', 'subprocess_hygiene', 'worktree_isolation',
	})
	# 2026-12-24 "Support lite preset in TurnAspectPolicy and project Aspect Policy metadata": https://github.com/dmitry-ai/harness/issues/873
	# @used-by :meth:`GateEnforcementPolicy.__load_if_present()`
	# @used-by :meth:`test_aspect_policy_lite_and_meta.AspectPolicyLiteAndMetaTests.test_05_corrupt_sidecar_owner_isolation_traversal_and_no_orphan_lock_sidecar()`
	@staticmethod
	def __has_lite_candidate(turns_dir: Path, cid: str, turn_key: str) -> bool:
		r, valid = (False, True)
		try:
			r = LiteOverrideStore.lease_path(turns_dir, turn_key).is_file()
		except ValueError:
			valid = False
		if valid and (not r):
			from Df.Harness.Policy.ActivePolicyProjection import ActivePolicyProjection
			dig = ActivePolicyProjection.read_digest(turns_dir, cid, turn_key)
			if isinstance(dig, dict):
				r = any((isinstance(p, str) and 'lite' == p.strip().lower() for p in (dig.get('presets') or ())))
			else:
				r = (Path(turns_dir) / f'{turn_key}.json').is_file()
		return r
	# @used-by :meth:`GateEnforcementPolicy.resolve_pre_tool_lease()`
	@classmethod
	def __load_if_present(cls, turns_dir: Path, cid: str, turn_key: str, *, allow_prepared: bool) -> dict[str, Any] | None:
		return cls.load_active_lease(turns_dir, cid, turn_key, allow_prepared=allow_prepared) if cls.__has_lite_candidate(turns_dir, cid, turn_key) else None
	# @used-by :meth:`GateEnforcementPolicy.resolve_pre_tool_turn_binding()`
	@staticmethod
	def __resolve_log_file(brain_dir: Path, session_id: str, t_path: Path | None) -> Path | None:
		logs_dir = t_path.parent if None is not t_path else (brain_dir / session_id / '.system_generated/logs')
		full_t, compact_t = (logs_dir / 'transcript_full.jsonl', logs_dir / 'transcript.jsonl')
		if full_t.is_file():
			r: Path | None = full_t
		elif None is not t_path and t_path.is_file():
			r = t_path
		else:
			r = compact_t if compact_t.is_file() else None
		return r
	# @used-by :meth:`GateEnforcementPolicy.resolve_pre_tool_turn_binding()`
	@staticmethod
	def __resolve_routed_binding(ctx: dict[str, Any], payload: dict[str, Any], log_file: Path) -> tuple[Path, str, str] | None:
		from Df.Harness.lib import journal as dfh_journal
		from Df.Harness.lib.hook_pre_invocation_ops import dfh_expected_turn_key
		from Df.Harness.lib.hook_runtime_ops import dfh_read_last_user_segment
		from Df.Harness.lib.turn_routing_ops import dfh_resolve_active_turn_state, dfh_resolve_handoff_target_root
		r: tuple[Path, str, str] | None = None
		rows, last_user, _ = dfh_read_last_user_segment(log_file, by_step_index=True)
		if None is not last_user:
			turns_dir, sid = (dfh_journal.dfh_turns_dir(ctx['canon_root']), ctx['session_id'])
			handoff = dfh_resolve_handoff_target_root(turns_dir, sid, last_user, brain_dir=ctx['brain_dir'], conversations_dir=ctx['conversations_dir'], t_path=log_file, rows=rows)
			if None is not handoff:
				turns_dir = dfh_journal.dfh_turns_dir(handoff)
			matched = dfh_resolve_active_turn_state(turns_dir, sid, last_user, rows=rows)
			if not (isinstance(matched, dict) and 'handed_off' == matched.get('status')):
				raw_key = str((matched or {}).get('key') or payload.get('turnKey') or payload.get('turn_key') or '').strip()
				turn_key = raw_key or dfh_expected_turn_key(ctx['backend'], sid, last_user)
				if turn_key:
					r = (turns_dir, sid, turn_key)
		return r
	# 2026-12-08 "Consolidate hook workspace context resolution behind WorkspaceContextFacade": https://github.com/dmitry-ai/harness/issues/598
	# 2026-12-12 "Support OpenCode sessions in Harness lifecycle and PreToolUse hooks": https://github.com/dmitry-ai/harness/issues/692
	# @used-by :meth:`GateEnforcementPolicy.resolve_pre_tool_turn_binding()`
	@staticmethod
	def __resolve_tracked_context(payload: dict[str, Any], *, backend_override: Path | None=None, settings_fn=None) -> dict[str, Any] | None:
		from Df.Harness.Hook.WorkspaceContextFacade import WorkspaceContextFacade
		return WorkspaceContextFacade.resolve_hook_context(payload, backend_override=backend_override, settings_fn=settings_fn, allow_opencode=True)
	# @used-by :meth:`Df.Harness.Completion.AnswerPreparer.AnswerPreparer._fail_gate()`
	# @used-by :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.run()`
	# @used-by :meth:`Df.Harness.Gate.StopChecksGate.StopChecksGate.run()`
	# @used-by :meth:`test_answer_prepare_receipt.AnswerPrepareReceiptTests.test_05_fail_closed_omitted_keys_bool_version_empty_fields_blocked_report_and_single_verify()`
	# @used-by :meth:`test_heading_numbering_gates.HeadingNumberingGatesTests.test_02_answer_gate_stop_gate_and_policy_wiring()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_01_policy_classification_invariants_and_fail_closed_defaults()`
	@staticmethod
	def can_defer_answer_gate(gate_name: str | None) -> bool:
		return str(gate_name or '').strip() in GateEnforcementPolicy.DEFERRABLE_ANSWER_GATES
	# @used-by :meth:`Df.Harness.Hook.MarkdownSlopGate.MarkdownSlopGate.__resolve_violation_decision()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_12_r1_atomic_pretool_deferral_dotted_plugin_and_hook_policy()`
	@staticmethod
	def can_defer_hook_gate(hook_gate_id: str | None) -> bool:
		return str(hook_gate_id or '').strip() in GateEnforcementPolicy.DEFERRABLE_HOOK_GATES
	# @used-by :meth:`GateEnforcementPolicy.can_defer_pre_tool_violation()`
	# @used-by :meth:`test_app_registry_and_boundaries.AppRegistryAndBoundariesTests.test_08_app_aspect_pretool_and_select_before_io()`
	# @used-by :meth:`test_command_regex_ban.TestCommandRegexBanAndCliLazyImports.test_pre_tool_gate_registry_policy_and_staged_gates()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_01_policy_classification_invariants_and_fail_closed_defaults()`
	# @used-by :meth:`test_main_checkout_git_mutation_guard.MainCheckoutGitMutationGuardTests.test_04_registry_non_waivable_policy_and_hot_hook_startup_budget()`
	# @used-by :meth:`test_review_prompt_gate.ReviewPromptGateTests.test_04_registry_priority_and_non_waivable_policy_under_lite_lease()`
	# @used-by :meth:`test_subagent_concurrency_pretool_gate.SubagentConcurrencyPreToolGateTests.test_05_registry_non_waivable_policy_and_runtime_json_config()`
	@staticmethod
	def can_defer_pre_tool_module(mod_key: str | None) -> bool:
		return str(mod_key or '').strip() in GateEnforcementPolicy.DEFERRABLE_PRE_TOOL_MODULES
	# 2026-12-05 "Scope design findings by worktree and add HALF_OPEN lite recovery": https://github.com/dmitry-ai/harness/issues/547
	# 2026-12-07 "Remove ARCH-THRASH-GATE and ThrashCircuitState circuit breaker": https://github.com/dmitry-ai/harness/issues/569
	# 2026-12-24 "Implement Python CODE-1 and test-sleep budget checks in AspectCatalog": https://github.com/dmitry-ai/harness/issues/888
	# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__try_defer_gate()`
	# @used-by :meth:`test_test_sleep_budget_aspect.TestSleepBudgetAspectTests.test_05_r1_single_parse_pretool_policy_and_lite_non_deferral()`
	@staticmethod
	def can_defer_pre_tool_violation(mod_key: str | None, reason: str | None='', *, tool_name: str | None=None) -> bool:
		key, msg = (str(mod_key or '').strip(), str(reason or ''))
		if 'code_style' == key and (msg.startswith('CODE-4 (') or '; CODE-4 (' in msg):
			r = False
		else:
			r = GateEnforcementPolicy.can_defer_pre_tool_module(key)
		return r
	# @used-by :meth:`Df.Harness.Hook.RulesServerGate.RulesServerGate.__flush_pending_deferrals()`
	@staticmethod
	def flush_deferred_pre_tools(pending: dict[str, Any] | None) -> None:
		if isinstance(pending, dict):
			resolved = pending.get('resolved')
			gates = list(pending.get('gates') or ())
			if None is not resolved and gates:
				LiteOverrideStore.record_deferred_gates(resolved[0], resolved[1], resolved[2], gates)
	# @used-by :meth:`Df.Harness.Completion.AnswerPreparer.AnswerPreparer.__active_lite_lease()`
	# @used-by :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__resolve_lite_lease()`
	# @used-by :meth:`Df.Harness.Gate.StopChecksGate.StopChecksGate.__resolve_lite_lease()`
	# @used-by :meth:`GateEnforcementPolicy.__load_if_present()`
	# @used-by :meth:`test_aspect_policy_lite_and_meta.AspectPolicyLiteAndMetaTests.test_01_lite_preset_in_turn_aspect_policy_activates_deferral_and_preserves_non_waivables()`
	# @used-by :meth:`test_aspect_policy_lite_and_meta.AspectPolicyLiteAndMetaTests.test_05_corrupt_sidecar_owner_isolation_traversal_and_no_orphan_lock_sidecar()`
	# @used-by :meth:`test_cross_gate_readonly_and_lite_regressions.CrossGateReadOnlyAndLiteRegressionsTests.test_04_lite_isolation_consent_and_post_turn_auto_expiration()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_01_policy_classification_invariants_and_fail_closed_defaults()`
	@staticmethod
	def load_active_lease(turns_dir: Path | None, conversation_id: str | None, turn_key: str | None, *, allow_prepared: bool=False, response_sha256: str | None=None) -> dict[str, Any] | None:
		cid, tk = (str(conversation_id or '').strip(), str(turn_key or '').strip())
		return LiteOverrideStore.load_effective_lease(Path(turns_dir), cid, tk, allow_prepared=allow_prepared, response_sha256=response_sha256) if None is not turns_dir and cid and tk else None
	# @used-by :meth:`Df.Harness.Hook.MarkdownSlopGate.MarkdownSlopGate.__record_deferral()`
	@staticmethod
	def record_deferred_pre_tool(turns_dir: Path, conversation_id: str, turn_key: str, gate_id: str) -> None:
		LiteOverrideStore.record_deferred_gate(turns_dir, conversation_id, turn_key, gate_id)
	# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__finalize_deferrals()`
	# @used-by :meth:`test_aspect_policy_lite_and_meta.AspectPolicyLiteAndMetaTests.test_05_corrupt_sidecar_owner_isolation_traversal_and_no_orphan_lock_sidecar()`
	@staticmethod
	def record_deferred_pre_tools(turns_dir: Path, conversation_id: str, turn_key: str, gate_ids: list[str] | tuple[str, ...]) -> None:
		LiteOverrideStore.record_deferred_gates(turns_dir, conversation_id, turn_key, gate_ids)
	# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__try_defer_gate()`
	# @used-by :meth:`Df.Harness.Hook.MarkdownSlopGate.MarkdownSlopGate.__resolve_violation_decision()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_07_pre_tool_lease_resolution_and_registry_deferral_with_nw_enforcement()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_08_markdown_slop_gate_and_rules_failfast_policy_enforcement()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_10_handoff_pretool_nw_builtin_on_disk_scatter_and_check_answer_e2e()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_12_r1_atomic_pretool_deferral_dotted_plugin_and_hook_policy()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_13_rules_server_gate_allow_flushes_deferred_gates_atomically()`
	# @used-by :meth:`test_opencode_pretool_hooks.OpenCodePreToolHooksTests.test_02_gate_enforcement_policy_opencode_turn_binding_and_lite_lease()`
	@classmethod
	def resolve_pre_tool_lease(cls, payload: dict[str, Any] | None, *, allow_prepared: bool=True, backend_override: Path | None=None, settings_fn=None) -> tuple[Path, str, str, dict[str, Any]] | None:
		r: tuple[Path, str, str, dict[str, Any]] | None = None
		binding = cls.resolve_pre_tool_turn_binding(payload, backend_override=backend_override, settings_fn=settings_fn)
		if None is not binding:
			lease = cls.__load_if_present(binding[0], binding[1], binding[2], allow_prepared=allow_prepared)
			if None is not lease:
				r = (binding[0], binding[1], binding[2], lease)
		return r
	# 2026-12-05 "Scope design findings by worktree and add HALF_OPEN lite recovery": https://github.com/dmitry-ai/harness/issues/547
	# @used-by :func:`test_contract_invariants._assert_all_hooks_agree()`
	# @used-by :meth:`GateEnforcementPolicy.resolve_pre_tool_lease()`
	# @used-by :meth:`test_opencode_pretool_hooks.OpenCodePreToolHooksTests.test_02_gate_enforcement_policy_opencode_turn_binding_and_lite_lease()`
	# @used-by :meth:`test_opencode_pretool_hooks.OpenCodePreToolHooksTests.test_07_r2_custom_db_worktree_cycle_handoff_o1_and_readonly_fastpath()`
	@classmethod
	def resolve_pre_tool_turn_binding(cls, payload: dict[str, Any] | None, *, backend_override: Path | None=None, settings_fn=None) -> tuple[Path, str, str] | None:
		r: tuple[Path, str, str] | None = None
		ctx = cls.__resolve_tracked_context(payload, backend_override=backend_override, settings_fn=settings_fn) if isinstance(payload, dict) else None
		if None is not ctx and isinstance(payload, dict):
			if 'opencode' == ctx.get('platform'):
				from Df.Harness.lib.hook_opencode_pretool_ops import dfh_oc_resolve_pre_tool_turn_binding
				r = dfh_oc_resolve_pre_tool_turn_binding(ctx, payload)
			else:
				log_file = cls.__resolve_log_file(ctx['brain_dir'], ctx['session_id'], ctx['t_path'])
				r = cls.__resolve_routed_binding(ctx, payload, log_file) if None is not log_file else None
		return r
