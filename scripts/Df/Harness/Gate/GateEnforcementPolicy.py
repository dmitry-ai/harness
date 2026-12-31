# 2026-12-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
from __future__ import annotations
from pathlib import Path
from typing import Any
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
	# 2026-12-26 "Wire SCOPE-1 policy overrides into PreToolUse and hook gate pipelines": https://github.com/dmitry-ai/harness/issues/983
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	DEFERRABLE_PRE_TOOL_MODULES = frozenset({
		'app_aspects', 'arch_audit', 'bulk_source_read', 'code_size', 'code_style', 'issue_comment', 'issue_first', 'markdown_slop', 'on_demand_rule_read', 'rules_budget', 'stall_circuit', 'tdd', 'xref',
	})
	# 2026-12-27
	# "Implement core Emergency Mode store and PreToolUse filter bypass":
	# https://github.com/dmitry-ai/harness/issues/1134
	# 2026-12-31
	# "Add unconditional SyntheticSystemMessageSpecification across completion and stop gates":
	# https://github.com/dmitry-ai/harness/issues/1539
	EMERGENCY_IMMUNE_ANSWER_GATES = frozenset({'emergency_report', 'synthetic_system_message'})
	EMERGENCY_IMMUNE_PRE_TOOL_MODULES = frozenset({'epistemic_convergence', 'review_prompt', 'reviewer_isolation'})
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	FREESTYLE_PRESERVED_PRE_TOOL_MODULES = frozenset({'browser_mcp', 'cdp_bypass', 'journal_write'})
	# 2026-12-20 "Implement transactional ArtifactBackfillReconciler and journal-backfill-artifacts CLI": https://github.com/dmitry-ai/harness/issues/792
	# 2026-12-24 "Bind signed AnswerPrepareReceipt to StopChecksGate verification": https://github.com/dmitry-ai/harness/issues/872
	# 2026-12-27 "Wire unconditional unfinished-work refusal banner across completion and stop gates": https://github.com/dmitry-ai/harness/issues/1033
	# 2026-12-31
	# "Verify pre-existing journal baseline integrity in StopChecksGate":
	# https://github.com/dmitry-ai/harness/issues/1535
	# "Add unconditional SyntheticSystemMessageSpecification across completion and stop gates":
	# https://github.com/dmitry-ai/harness/issues/1539
	NON_WAIVABLE_ANSWER_GATES = frozenset({
		'answer_prepare_receipt', 'blocked_report', 'ephemeral_artifact_link', 'factual_kb_note', 'journal_admission', 'journal_integrity', 'language_and_stub', 'plan_deliverable', 'prepared', 'review_authorize', 'scatter_banner', 'synthetic_system_message', 'turn_unchanged', 'unfinished_work_banner', 'workflow', 'workflow_adoption',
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
	# 2026-12-26 "Wire SCOPE-1 policy overrides into PreToolUse and hook gate pipelines": https://github.com/dmitry-ai/harness/issues/983
	# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
	# 2026-12-31 "Add isolated TagImmutabilityGate PreToolUse gate":
	# https://github.com/dmitry-ai/harness/issues/1540
	# "Add AsyncPollingPreToolGate with 3-read diagnostic window":
	# https://github.com/dmitry-ai/harness/issues/1566
	NON_WAIVABLE_PRE_TOOL_MODULES = frozenset({
		'ask_question_gate', 'async_polling', 'batch_synthesis', 'browser_mcp', 'cdp_bypass', 'command_regex_ban', 'epistemic_convergence', 'external_write', 'git_write', 'journal_write', 'legacy_powershell', 'main_checkout_git_mutation', 'review_prompt', 'reviewer_isolation', 'rules_semantic_ratchet', 'schedule_gate', 'send_message_gate', 'server_hygiene', 'subagent_concurrency', 'subprocess_hygiene', 'tag_immutability', 'worktree_isolation',
	})
	# 2026-12-24 "Support lite preset in TurnAspectPolicy and project Aspect Policy metadata": https://github.com/dmitry-ai/harness/issues/873
	# @used-by :meth:`GateEnforcementPolicy.__load_if_present()`
	@staticmethod
	def __has_lite_candidate(turns_dir: Path, cid: str, turn_key: str) -> bool:
		r, valid = (False, True)
		try:
			# 2026-12-30
			# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
			# https://github.com/dmitry-ai/harness/issues/1304
			r = GateEnforcementPolicy.__lite_store().lease_path(turns_dir, turn_key).is_file()
		except ValueError:
			valid = False
		if valid and (not r):
			from Df.Harness.Policy.ActivePolicyProjection import ActivePolicyProjection
			dig = ActivePolicyProjection.read_digest(turns_dir, cid, turn_key)
			if isinstance(dig, dict):
				# 2026-12-26 "Wire SCOPE-1 policy overrides into PreToolUse and hook gate pipelines": https://github.com/dmitry-ai/harness/issues/983
				# 2026-12-27
				# "Implement core Emergency Mode store and PreToolUse filter bypass":
				# https://github.com/dmitry-ai/harness/issues/1134
				r = any((isinstance(p, str) and p.strip().lower() in ('emergency', 'lite', 'unrestricted') for p in (dig.get('presets') or ())))
			else:
				from Df.Harness.Gate.EmergencyOverrideStore import EmergencyOverrideStore
				r = (Path(turns_dir) / f'{turn_key}.json').is_file() or None is not EmergencyOverrideStore.load_active(turns_dir, cid)
		return r
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :meth:`GateEnforcementPolicy.__has_lite_candidate()`
	# @used-by :meth:`GateEnforcementPolicy.flush_deferred_pre_tools()`
	# @used-by :meth:`GateEnforcementPolicy.load_active_lease()`
	# @used-by :meth:`GateEnforcementPolicy.record_deferred_pre_tool()`
	# @used-by :meth:`GateEnforcementPolicy.record_deferred_pre_tools()`
	@staticmethod
	def __lite_store() -> Any:
		from Df.Harness.Gate.LiteOverrideStore import LiteOverrideStore
		return LiteOverrideStore
	# @used-by :meth:`GateEnforcementPolicy.resolve_pre_tool_lease()`
	@classmethod
	def __load_if_present(cls, turns_dir: Path, cid: str, turn_key: str, *, allow_prepared: bool) -> dict[str, Any] | None:
		return cls.load_active_lease(turns_dir, cid, turn_key, allow_prepared=allow_prepared) if cls.__has_lite_candidate(turns_dir, cid, turn_key) else None
	# 2026-12-26 "Wire SCOPE-1 policy overrides into PreToolUse and hook gate pipelines": https://github.com/dmitry-ai/harness/issues/983
	# @used-by :meth:`GateEnforcementPolicy.allows_answer_gate()`
	# @used-by :meth:`GateEnforcementPolicy.allows_hook_gate()`
	# @used-by :meth:`GateEnforcementPolicy.allows_pre_tool_module()`
	# @used-by :meth:`GateEnforcementPolicy.allows_staged_gate()`
	@staticmethod
	def __policy_allows(aspect_ids: tuple[str, ...], policy: Any, surface: str='any') -> bool:
		r = False
		if None is not policy and hasattr(policy, 'is_unrestricted') and hasattr(policy, 'grants_aspect'):
			r = bool(policy.is_unrestricted()) or any((policy.grants_aspect(aid, surface) for aid in aspect_ids))
		return r
	# @used-by :meth:`GateEnforcementPolicy.__resolve_with_settings()`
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
	# @used-by :meth:`GateEnforcementPolicy.__resolve_with_settings()`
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
	# @used-by :meth:`GateEnforcementPolicy.__resolve_with_settings()`
	@staticmethod
	def __resolve_tracked_context(payload: dict[str, Any], *, backend_override: Path | None=None, settings_fn=None) -> dict[str, Any] | None:
		from Df.Harness.Hook.WorkspaceContextFacade import WorkspaceContextFacade
		return WorkspaceContextFacade.resolve_hook_context(payload, backend_override=backend_override, settings_fn=settings_fn, allow_opencode=True)
	# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
	# @used-by :meth:`GateEnforcementPolicy.resolve_pre_tool_turn_binding()`
	@classmethod
	def __resolve_with_settings(cls, payload: dict[str, Any], backend_override: Path | None, settings_fn) -> tuple[Path, str, str] | None:
		r: tuple[Path, str, str] | None = None
		ctx = cls.__resolve_tracked_context(payload, backend_override=backend_override, settings_fn=settings_fn)
		if None is not ctx:
			if 'opencode' == ctx.get('platform'):
				from Df.Harness.lib.hook_opencode_pretool_ops import dfh_oc_resolve_pre_tool_turn_binding
				r = dfh_oc_resolve_pre_tool_turn_binding(ctx, payload)
			else:
				log_file = cls.__resolve_log_file(ctx['brain_dir'], ctx['session_id'], ctx['t_path'])
				r = cls.__resolve_routed_binding(ctx, payload, log_file) if None is not log_file else None
		return r
	# 2026-12-26 "Wire SCOPE-1 policy overrides into PreToolUse and hook gate pipelines": https://github.com/dmitry-ai/harness/issues/983
	# @used-by :meth:`GateEnforcementPolicy.is_answer_gate_waived()`
	# @used-by tests/101–120/103.py::T103::t5
	# @used-by tests/21–40/36.py::T36::t11
	# @used-by tests/21–40/36.py::T36::t15
	# @used-by tests/221–240/224.py::T224::t5
	@classmethod
	def allows_answer_gate(cls, gate_name: str | None, policy: Any, *, surface: str='chat_reply') -> bool:
		# 2026-12-27
		# "Implement core Emergency Mode store and PreToolUse filter bypass":
		# https://github.com/dmitry-ai/harness/issues/1134
		if str(gate_name or '').strip() in cls.EMERGENCY_IMMUNE_ANSWER_GATES:
			r = False
		elif cls.is_emergency_policy(policy):
			r = True
		else:
			from Df.Harness.Aspect.HarnessGateSpecs import HarnessGateSpecs
			# 2026-12-31
			# "Verify pre-existing journal baseline integrity in StopChecksGate":
			# https://github.com/dmitry-ai/harness/issues/1535
			aids = HarnessGateSpecs.aspect_ids_for_answer(gate_name)
			surfs = (surface, 'markdown_file', 'shell') if 'journal_integrity' == str(gate_name or '').strip() else (surface,)
			r = any((cls.__policy_allows(aids, policy, surface=s) for s in surfs))
		return r
	# 2026-12-26 "Wire SCOPE-1 policy overrides into PreToolUse and hook gate pipelines": https://github.com/dmitry-ai/harness/issues/983
	# @used-by :meth:`Df.Harness.Hook.RulesServerGate.RulesServerGate.__apply_failfast()`
	# @used-by tests/101–120/103.py::T103::t5
	# @used-by tests/141–160/154.py::T154::t7
	# @used-by tests/21–40/36.py::T36::t11
	# @used-by tests/21–40/36.py::T36::t15
	@classmethod
	def allows_hook_gate(cls, hook_gate_id: str | None, policy: Any, *, surface: str='any') -> bool:
		# 2026-12-27
		# "Implement core Emergency Mode store and PreToolUse filter bypass":
		# https://github.com/dmitry-ai/harness/issues/1134
		# 2026-12-30
		# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
		# https://github.com/dmitry-ai/harness/issues/1304
		if cls.is_emergency_policy(policy) or cls.is_freestyle_policy(policy):
			r = True
		else:
			from Df.Harness.Aspect.HarnessGateSpecs import HarnessGateSpecs
			r = cls.__policy_allows(HarnessGateSpecs.aspect_ids_for_hook(hook_gate_id), policy, surface=surface)
		return r
	# 2026-12-26 "Wire SCOPE-1 policy overrides into PreToolUse and hook gate pipelines": https://github.com/dmitry-ai/harness/issues/983
	# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__allowed_by_policy()`
	# @used-by :meth:`Df.Harness.Git.RepoGate.RepoGate.filter_unwaived_paths()`
	# @used-by :meth:`Df.Harness.Git.RepoGate.RepoGate.hook_policy_allows()`
	# @used-by tests/101–120/103.py::T103::t5
	# @used-by tests/141–160/154.py::T154::t7
	# @used-by tests/21–40/36.py::T36::t11
	# @used-by tests/21–40/36.py::T36::t15
	@classmethod
	def allows_pre_tool_module(cls, mod_key: str | None, policy: Any, *, surface: str='any') -> bool:
		key = str(mod_key or '').strip()
		# 2026-12-27
		# "Implement core Emergency Mode store and PreToolUse filter bypass":
		# https://github.com/dmitry-ai/harness/issues/1134
		# 2026-12-30
		# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
		# https://github.com/dmitry-ai/harness/issues/1304
		if cls.is_emergency_policy(policy):
			r = key not in cls.EMERGENCY_IMMUNE_PRE_TOOL_MODULES
		elif cls.is_freestyle_policy(policy):
			r = key not in cls.freestyle_preserved_pre_tool_modules()
		else:
			from Df.Harness.Aspect.HarnessGateSpecs import HarnessGateSpecs
			aids = ('gate.journal_write',) if 'journal_write' == key else HarnessGateSpecs.aspect_ids_for_pre_tool(key)
			r = cls.__policy_allows(aids, policy, surface=surface)
		return r
	# 2026-12-26 "Wire SCOPE-1 policy overrides into PreToolUse and hook gate pipelines": https://github.com/dmitry-ai/harness/issues/983
	# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.verify()`
	# @used-by tests/101–120/103.py::T103::t5
	# @used-by tests/21–40/23.py
	# @used-by tests/21–40/31.py::T31::t10
	# @used-by tests/21–40/36.py::T36::t11
	# @used-by tests/21–40/37.py
	@classmethod
	def allows_staged_gate(cls, staged_id: str | None, policy: Any, *, surface: str='any') -> bool:
		# 2026-12-27
		# "Implement core Emergency Mode store and PreToolUse filter bypass":
		# https://github.com/dmitry-ai/harness/issues/1134
		if cls.is_emergency_policy(policy):
			r = True
		else:
			from Df.Harness.Aspect.HarnessGateSpecs import HarnessGateSpecs
			r = cls.__policy_allows(HarnessGateSpecs.aspect_ids_for_staged(staged_id), policy, surface=surface)
		return r
	# @used-by :meth:`Df.Harness.Completion.AnswerPreparer.AnswerPreparer._fail_gate()`
	# @used-by :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.run()`
	# @used-by :meth:`Df.Harness.Gate.StopChecksGate.StopChecksGate.run()`
	@staticmethod
	def can_defer_answer_gate(gate_name: str | None) -> bool:
		return str(gate_name or '').strip() in GateEnforcementPolicy.DEFERRABLE_ANSWER_GATES
	# @used-by :meth:`Df.Harness.Hook.MarkdownSlopGate.MarkdownSlopGate.__resolve_violation_decision()`
	@staticmethod
	def can_defer_hook_gate(hook_gate_id: str | None) -> bool:
		return str(hook_gate_id or '').strip() in GateEnforcementPolicy.DEFERRABLE_HOOK_GATES
	# @used-by :meth:`GateEnforcementPolicy.can_defer_pre_tool_violation()`
	# @used-by tests/21–40/22.py::T22::t6
	# @used-by tests/41–60/50.py::T50::t6
	# @used-by tests/41–60/55.py::T55::t7
	@staticmethod
	def can_defer_pre_tool_module(mod_key: str | None) -> bool:
		return str(mod_key or '').strip() in GateEnforcementPolicy.DEFERRABLE_PRE_TOOL_MODULES
	# 2026-12-05 "Scope design findings by worktree and add HALF_OPEN lite recovery": https://github.com/dmitry-ai/harness/issues/547
	# 2026-12-07 "Remove ARCH-THRASH-GATE and ThrashCircuitState circuit breaker": https://github.com/dmitry-ai/harness/issues/569
	# 2026-12-24 "Implement Python CODE-1 and test-sleep budget checks in AspectCatalog": https://github.com/dmitry-ai/harness/issues/888
	# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__try_lease_deferral()`
	# @used-by tests/1–20/2.py::T2::t6
	@staticmethod
	def can_defer_pre_tool_violation(mod_key: str | None, reason: str | None='', *, tool_name: str | None=None) -> bool:
		key, msg = (str(mod_key or '').strip(), str(reason or ''))
		# 2026-12-25 "Enforce non-waivable static AST guards for numbered tests": https://github.com/dmitry-ai/harness/issues/943
		if 'code_style' == key and any((msg.startswith(pfx) or f'; {pfx}' in msg for pfx in ('CODE-3 (', 'CODE-4 ('))):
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
				# 2026-12-30
				# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
				# https://github.com/dmitry-ai/harness/issues/1304
				GateEnforcementPolicy.__lite_store().record_deferred_gates(resolved[0], resolved[1], resolved[2], gates)
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :meth:`Df.Harness.Gate.FreestyleReadOnlyGuard.FreestyleReadOnlyGuard.fast_path_decision()`
	# @used-by :meth:`GateEnforcementPolicy.allows_pre_tool_module()`
	# @used-by tests/141–160/154.py::T154::t11
	@classmethod
	def freestyle_preserved_pre_tool_modules(cls) -> frozenset[str]:
		return cls.FREESTYLE_PRESERVED_PRE_TOOL_MODULES | cls.EMERGENCY_IMMUNE_PRE_TOOL_MODULES
	# 2026-12-27
	# "Implement core Emergency Mode store and PreToolUse filter bypass":
	# https://github.com/dmitry-ai/harness/issues/1134
	# @used-by :meth:`Df.Harness.Completion.AnswerPreparer.AnswerPreparer.__is_gate_waived()`
	# @used-by :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__is_policy_waived()`
	# @used-by :meth:`Df.Harness.Gate.StopChecksGate.StopChecksGate.run()`
	# @used-by tests/101–120/103.py::T103::t5
	# @used-by tests/221–240/225.py::T225::t2
	@classmethod
	def is_answer_gate_waived(cls, gate_name: str | None, policy: Any, lite_lease: dict[str, Any] | None, *, surface: str='chat_reply') -> bool:
		# 2026-12-31
		# "Add unconditional SyntheticSystemMessageSpecification across completion and stop gates":
		# https://github.com/dmitry-ai/harness/issues/1539
		return False if str(gate_name or '').strip() in cls.EMERGENCY_IMMUNE_ANSWER_GATES else (cls.allows_answer_gate(gate_name, policy, surface=surface) or cls.is_unrestricted_lease(lite_lease))
	# 2026-12-27
	# "Implement core Emergency Mode store and PreToolUse filter bypass":
	# https://github.com/dmitry-ai/harness/issues/1134
	# @used-by :meth:`GateEnforcementPolicy.allows_answer_gate()`
	# @used-by :meth:`GateEnforcementPolicy.allows_hook_gate()`
	# @used-by :meth:`GateEnforcementPolicy.allows_pre_tool_module()`
	# @used-by :meth:`GateEnforcementPolicy.allows_staged_gate()`
	# @used-by tests/101–120/103.py::T103::t5
	@staticmethod
	def is_emergency_policy(policy: Any) -> bool:
		return None is not policy and hasattr(policy, 'is_emergency') and bool(policy.is_emergency())
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :meth:`GateEnforcementPolicy.allows_hook_gate()`
	# @used-by :meth:`GateEnforcementPolicy.allows_pre_tool_module()`
	# @used-by tests/141–160/154.py::T154::t7
	@staticmethod
	def is_freestyle_policy(policy: Any) -> bool:
		return None is not policy and hasattr(policy, 'is_freestyle') and bool(policy.is_freestyle())
	# 2026-12-26 "Wire SCOPE-1 policy overrides into PreToolUse and hook gate pipelines": https://github.com/dmitry-ai/harness/issues/983
	# @used-by :meth:`GateEnforcementPolicy.is_answer_gate_waived()`
	# @used-by tests/21–40/36.py::T36::t11
	@staticmethod
	def is_unrestricted_lease(lease: dict[str, Any] | None) -> bool:
		# 2026-12-27
		# "Implement core Emergency Mode store and PreToolUse filter bypass":
		# https://github.com/dmitry-ai/harness/issues/1134
		return isinstance(lease, dict) and str(lease.get('mode') or '').strip().lower() in ('emergency', 'unrestricted')
	# @used-by :meth:`Df.Harness.Completion.AnswerPreparer.AnswerPreparer.__active_lite_lease()`
	# @used-by :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__resolve_lite_lease()`
	# @used-by :meth:`Df.Harness.Gate.StopChecksGate.StopChecksGate.__resolve_lite_lease()`
	# @used-by :meth:`GateEnforcementPolicy.__load_if_present()`
	@staticmethod
	def load_active_lease(turns_dir: Path | None, conversation_id: str | None, turn_key: str | None, *, allow_prepared: bool=False, response_sha256: str | None=None) -> dict[str, Any] | None:
		cid, tk = (str(conversation_id or '').strip(), str(turn_key or '').strip())
		# 2026-12-30
		# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
		# https://github.com/dmitry-ai/harness/issues/1304
		return GateEnforcementPolicy.__lite_store().load_effective_lease(Path(turns_dir), cid, tk, allow_prepared=allow_prepared, response_sha256=response_sha256) if None is not turns_dir and cid and tk else None
	# @used-by :meth:`Df.Harness.Hook.MarkdownSlopGate.MarkdownSlopGate.__record_deferral()`
	@staticmethod
	def record_deferred_pre_tool(turns_dir: Path, conversation_id: str, turn_key: str, gate_id: str) -> None:
		# 2026-12-30
		# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
		# https://github.com/dmitry-ai/harness/issues/1304
		GateEnforcementPolicy.__lite_store().record_deferred_gate(turns_dir, conversation_id, turn_key, gate_id)
	# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__finalize_deferrals()`
	@staticmethod
	def record_deferred_pre_tools(turns_dir: Path, conversation_id: str, turn_key: str, gate_ids: list[str] | tuple[str, ...]) -> None:
		# 2026-12-30
		# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
		# https://github.com/dmitry-ai/harness/issues/1304
		GateEnforcementPolicy.__lite_store().record_deferred_gates(turns_dir, conversation_id, turn_key, gate_ids)
	# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__try_lease_deferral()`
	# @used-by :meth:`Df.Harness.Hook.MarkdownSlopGate.MarkdownSlopGate.__resolve_violation_decision()`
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
	# @used-by :meth:`GateEnforcementPolicy.resolve_pre_tool_lease()`
	# @used-by tests/61–80/72.py::T72::t10
	@classmethod
	def resolve_pre_tool_turn_binding(cls, payload: dict[str, Any] | None, *, backend_override: Path | None=None, settings_fn=None) -> tuple[Path, str, str] | None:
		r: tuple[Path, str, str] | None = None
		if isinstance(payload, dict):
			# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
			if None is not settings_fn:
				r = cls.__resolve_with_settings(payload, backend_override, settings_fn)
			else:
				from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
				binding = ActiveTurnPointer.resolve_turn_context(payload, backend_override=backend_override)
				if isinstance(binding, dict) and binding.get('turns_dir') and binding.get('session_id') and binding.get('turn_key'):
					r = (Path(binding['turns_dir']), str(binding['session_id']), str(binding['turn_key']))
		return r
