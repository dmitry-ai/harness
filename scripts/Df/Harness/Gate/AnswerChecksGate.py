# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
class AnswerChecksGate:
	__BLOCKED_REPORT_DEFERRED_GATES = frozenset({'code_lifecycle', 'issue_first', 'tdd'})
	# @used-by :meth:`AnswerChecksGate.run()`
	# @used-by :mod:`Df.Harness.Gate.AnswerChecksGate`
	@staticmethod
	def __addon_observability_messages(ctx: dict) -> list[str]:
		chk = ctx.get('addon_obs_chk')
		if None is chk and None is not ctx.get('root'):
			from agent_tools.addon_observability import evaluate_addon_observability
			chk = evaluate_addon_observability(ctx['root'], ctx.get('native'), ctx.get('turn'), ctx.get('value'), ctx.get('response'))
			ctx['addon_obs_chk'] = chk
		return [] if (chk or {}).get('verified', True) else [str(chk['detail'])]
	# 2026-12-01 "Scope open arch-auditor findings to owning conversation and targets": https://github.com/dmitry-ai/harness/issues/419
	# @used-by :meth:`AnswerChecksGate.run()`
	# @used-by :mod:`Df.Harness.Gate.AnswerChecksGate`
	@staticmethod
	def __architecture_messages(ctx: dict) -> list[str]:
		chk = ctx.get('arch_chk')
		if None is chk and None is not ctx.get('response'):
			from Df.Harness.Arch.Evaluator import Evaluator
			from agent_tools.arch.evaluator import evaluate_response_architecture
			# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
			chk = evaluate_response_architecture(ctx.get('root'), ctx.get('turn'), ctx.get('response'), blocked_report=bool(ctx.get('blocked_report')), conversation_id=Evaluator.context_conversation_id(ctx.get('native'), ctx.get('value'), ctx.get('turn')), turn_state=ctx.get('value'))
			ctx['arch_chk'] = chk
		return [] if (chk or {}).get('verified', True) else list((chk or {}).get('violations') or [])
	# 2026-12-14 "Block escaped blocked-report exits and enforce scoped blocked hygiene": https://github.com/dmitry-ai/harness/issues/734
	# @used-by :meth:`AnswerChecksGate.run()`
	@staticmethod
	def __blocked_hygiene_messages(ctx: dict, gate_id: str) -> list[str]:
		part = ctx.get('_blocked_hygiene_partition')
		if None is part:
			from Df.Harness.Completion.BlockedReportScopeSpecification import BlockedReportScopeSpecification
			part = BlockedReportScopeSpecification.partition_hygiene_violations(ctx.get('root'), str(ctx.get('response') or ''), ctx.get('issue_first_chk'), ctx.get('lifecycle_chk'), ctx.get('tdd_chk'))
			ctx['_blocked_hygiene_partition'] = part
		raw = part[0].get(gate_id) or []
		return [f'EXEC-5 violation in active turn (code/issue lifecycle incomplete): {v}' for v in raw] if 'code_lifecycle' == gate_id else list(raw)
	# @used-by :meth:`AnswerChecksGate.run()`
	@staticmethod
	def __build_checks_map(ctx: dict) -> dict[str, bool]:
		return {
			'addon_observability': bool((ctx.get('addon_obs_chk') or {}).get('verified', True)), 'architecture': bool((ctx.get('arch_chk') or {}).get('verified', True)),
			'causal_probability': not ctx['prob_errs'], 'code_lifecycle': bool(ctx['lifecycle_chk'].get('verified', True)),
			'compaction': bool(ctx['comp_chk'].get('verified', True) and (not ctx['evicted_cited'])), 'delegation': bool(ctx['del_chk'].get('verified', True) and (not ctx['del_chk'].get('aa_partial_read_violations'))),
			'doc4': not (ctx.get('doc4_errs') or []), 'ephemeral_artifact_link': bool((ctx.get('ephemeral_artifact_link_chk') or {}).get('verified', True)), 'exec5': bool(ctx['exec5_chk'].get('verified', True)),
			# 2026-12-07 "Wire heading_numbering gate across Harness completion pipelines with fixture migration": https://github.com/dmitry-ai/harness/issues/586
			'heading_numbering': bool((ctx.get('heading_numbering_chk') or {}).get('verified', True)),
			'hook_crash': bool((ctx.get('hook_crash_chk') or {}).get('verified', True)), 'http_fetch': bool(ctx['http_chk'].get('verified', True)),
			'issue_first': bool(ctx['issue_first_chk'].get('verified', True)), 'language_and_stub': not ctx['lang_errs'],
			# 2026-11-28 "Wire ProblemReportEvaluator into answer-check, answer-prepare, Stop Gate, TurnAuditor, and CrashAuditor": https://github.com/dmitry-ai/harness/issues/430
			'links': not ctx['link_errs'], 'plan_deliverable': bool((ctx.get('plan_deliverable_chk') or {}).get('verified', True)), 'problem_report': bool((ctx.get('problem_report_chk') or {}).get('verified', True)),
			# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
			'scatter_banner': bool((ctx.get('scatter_banner_chk') or {}).get('valid', True)),
			'scope_deferral': bool((ctx.get('scope_deferral_chk') or {}).get('verified', True)),
			'source_grounding': not ctx['source_errs'], 'tdd': bool(ctx['tdd_chk'].get('verified', True)),
			'verification_observability': bool((ctx.get('verification_observability_chk') or {}).get('verified', True)), 'workflow': not ctx['wf_errs'],
		}
	# @used-by :meth:`AnswerChecksGate.run()`
	# @used-by :mod:`Df.Harness.Gate.AnswerChecksGate`
	@staticmethod
	def __compaction_messages(ctx: dict) -> list[str]:
		msgs: list[str] = []
		comp = ctx['comp_chk']
		if ctx['role'] in ('primary', 'child') and (not comp.get('verified', True)):
			unreread = comp.get('unreread_analysis_sources') or []
			msgs.append(('COMPACT-1 / KB-3 violation in active turn: analysis.md written after CHECKPOINT without re-reading evicted sibling source.md: ' + ', '.join(unreread)) if unreread else 'COMPACT-1 / KB-3 violation in active turn: context compaction (CHECKPOINT) occurred after tool calls without post-checkpoint recovery; run recover-checkpoint or inspect transcript_full.jsonl before answer-prepare')
		return msgs
	# @used-by :meth:`AnswerChecksGate.run()`
	# @used-by :mod:`Df.Harness.Gate.AnswerChecksGate`
	@staticmethod
	def __delegation_messages(ctx: dict) -> list[str]:
		del_chk = ctx['del_chk']
		msgs: list[str] = []
		if 'primary' == ctx['role'] and (not del_chk.get('verified', True)):
			msgs.append(f"REVIEW-1 / KB-3 violation in active turn: bulk primary-agent research (tool_steps={del_chk.get('tool_step_count', 0)}, max_streak={del_chk.get('max_unpersisted_step_streak', 0)} > {del_chk.get('max_unpersisted_steps', 40)}) executed without A.F/A.A subagent delegation or incremental \ua616/KB persistence")
		return msgs
	# 2026-12-23 "Switch completion and grounding consumers atomically to composite GateEngine": https://github.com/dmitry-ai/harness/issues/869
	# @used-by :meth:`AnswerChecksGate.run()`
	# @used-by :mod:`Df.Harness.Gate.AnswerChecksGate`
	@staticmethod
	def __doc4_messages(ctx: dict) -> list[str]:
		errs = ctx.get('doc4_errs')
		if None is errs and None is not ctx.get('response'):
			from Df.Harness.Aspect.AspectCatalog import AspectCatalog
			from Df.Harness.Gate.PlanDeliverableSpecification import PlanDeliverableSpecification
			pol = ctx.get('aspect_policy')
			if None is pol:
				pol = PlanDeliverableSpecification.resolve_answer_policy(root=ctx.get('root'), turns_dir=ctx.get('turns_dir'), conversation_id=ctx.get('conversation_id'), turn_key=ctx.get('turn_key'), turn=ctx.get('turn'), native=ctx.get('native'), turn_state=ctx.get('value'))
			errs = PlanDeliverableSpecification.evaluate_answer_aspects(str(ctx.get('response') or ''), AspectCatalog.ANSWER_DOC4_ASPECT_IDS, policy=pol)
			ctx['doc4_errs'] = errs
		return list(errs or ())
	# 2026-12-20 "Integrate composite deliverable assembly and plan artifact specifications into completion gates": https://github.com/dmitry-ai/harness/issues/791
	# @used-by :meth:`AnswerChecksGate.run()`
	# @used-by :mod:`Df.Harness.Gate.AnswerChecksGate`
	@staticmethod
	def __ephemeral_artifact_link_messages(ctx: dict) -> list[str]:
		chk = ctx.get('ephemeral_artifact_link_chk')
		if None is chk and None is not ctx.get('response'):
			from Df.Harness.Gate.EphemeralArtifactLinkSpecification import EphemeralArtifactLinkSpecification
			viols = EphemeralArtifactLinkSpecification.violations(str(ctx.get('response') or ''))
			chk = {'verified': not viols, 'violations': viols}
			ctx['ephemeral_artifact_link_chk'] = chk
		return [] if (chk or {}).get('verified', True) else list((chk or {}).get('violations') or [])
	# @used-by :meth:`AnswerChecksGate.run()`
	# @used-by :mod:`Df.Harness.Gate.AnswerChecksGate`
	@staticmethod
	def __evicted_messages(ctx: dict) -> list[str]:
		ev = ctx['evicted_cited']
		return ['COMPACT-1 / KB-3 violation in active turn: primary source file(s) read before CHECKPOINT were evicted from context and cited in response without re-reading after checkpoint: ' + ', '.join(ev)] if ev else []
	# @used-by :meth:`AnswerChecksGate.run()`
	# @used-by :mod:`Df.Harness.Gate.AnswerChecksGate`
	@staticmethod
	def __exec5_messages(ctx: dict) -> list[str]:
		chk = ctx['exec5_chk']
		if chk.get('verified', True):
			r: list[str] = []
		else:
			cmds = [cmd for item in chk.get('violations') or [] for cmd in item.get('commands', [])]
			r = ['EXEC-5 violation in active turn (git read command without --no-optional-locks; run recover-turn-violation): ' + '; '.join(cmds)]
		return r
	# 2026-12-07 "Wire heading_numbering gate across Harness completion pipelines with fixture migration": https://github.com/dmitry-ai/harness/issues/586
	# @used-by :meth:`AnswerChecksGate.run()`
	# @used-by :mod:`Df.Harness.Gate.AnswerChecksGate`
	@staticmethod
	def __heading_numbering_messages(ctx: dict) -> list[str]:
		chk = ctx.get('heading_numbering_chk')
		if None is chk and None is not ctx.get('response'):
			from Df.Harness.Grounding.HeadingNumberingEvaluator import HeadingNumberingEvaluator
			chk = HeadingNumberingEvaluator(ctx.get('response')).evaluate()
			ctx['heading_numbering_chk'] = chk
			if isinstance(ctx.get('value'), dict):
				ctx['value']['heading_numbering_check'] = chk
		return [] if (chk or {}).get('verified', True) else list((chk or {}).get('violations') or [])
	# @used-by :meth:`AnswerChecksGate.run()`
	# @used-by :mod:`Df.Harness.Gate.AnswerChecksGate`
	@staticmethod
	def __hook_crash_messages(ctx: dict) -> list[str]:
		chk = ctx.get('hook_crash_chk') or {}
		return [] if chk.get('verified', True) else [str(chk.get('detail') or 'DOC-5 / EXEC-5 hook_crash_check: unhandled JSON hook failure in active turn')]
	# @used-by :meth:`AnswerChecksGate.run()`
	# @used-by :mod:`Df.Harness.Gate.AnswerChecksGate`
	@staticmethod
	def __http_messages(ctx: dict) -> list[str]:
		chk = ctx['http_chk']
		if chk.get('verified', True):
			r: list[str] = []
		else:
			cmds = [cmd for item in chk.get('violations') or [] for cmd in item.get('commands', [])]
			r = ['KB-3 / EXEC-1 violation in active turn (ad-hoc HTTP fetch in shell without persistent Evidence collection): ' + '; '.join(cmds)]
		return r
	# @used-by :meth:`AnswerChecksGate.run()`
	# @used-by :mod:`Df.Harness.Gate.AnswerChecksGate`
	@staticmethod
	def __lifecycle_messages(ctx: dict) -> list[str]:
		chk = ctx['lifecycle_chk']
		return [] if chk.get('verified', True) else [f'EXEC-5 violation in active turn (code/issue lifecycle incomplete): {v}' for v in chk.get('violations') or []]
	# @used-by :meth:`AnswerChecksGate.run()`
	# @used-by :mod:`Df.Harness.Gate.AnswerChecksGate`
	@staticmethod
	def __partial_read_messages(ctx: dict) -> list[str]:
		p_viols = ctx['del_chk'].get('aa_partial_read_violations') or []
		return ['REVIEW-3 / REVIEW-4: Independent A.A reviewer subagent performed a partial/truncated read of the candidate response: ' + '; '.join(p_viols)] if p_viols else []
	# 2026-12-20 "Integrate composite deliverable assembly and plan artifact specifications into completion gates": https://github.com/dmitry-ai/harness/issues/791
	# @used-by :meth:`AnswerChecksGate.run()`
	# @used-by :mod:`Df.Harness.Gate.AnswerChecksGate`
	@staticmethod
	def __plan_deliverable_messages(ctx: dict) -> list[str]:
		chk = ctx.get('plan_deliverable_chk')
		if None is chk and (not ctx.get('blocked_report')) and None is not ctx.get('response'):
			from Df.Harness.Gate.PlanDeliverableSpecification import PlanDeliverableSpecification
			chk = PlanDeliverableSpecification.evaluate(ctx.get('turn'), str(ctx.get('response') or ''), embedded_artifacts=ctx.get('embedded_artifacts'))
			ctx['plan_deliverable_chk'] = chk
		return [] if (chk or {}).get('verified', True) else list((chk or {}).get('violations') or [])
	# 2026-11-28 "Wire ProblemReportEvaluator into answer-check, answer-prepare, Stop Gate, TurnAuditor, and CrashAuditor": https://github.com/dmitry-ai/harness/issues/430
	# @used-by :meth:`AnswerChecksGate.run()`
	# @used-by :mod:`Df.Harness.Gate.AnswerChecksGate`
	@staticmethod
	def __problem_report_messages(ctx: dict) -> list[str]:
		chk = ctx.get('problem_report_chk')
		if None is chk and None is not ctx.get('response'):
			from Df.Harness.Grounding.ProblemReportEvaluator import ProblemReportEvaluator
			turn = ctx.get('turn')
			reqs = list(turn.get('requests') or ()) if isinstance(turn, dict) and 'primary' == ctx.get('role') else []
			# 2026-12-05 "Allow continuation blocked reports and progress-aware ThrashCircuitState": https://github.com/dmitry-ai/harness/issues/548
			chk = ProblemReportEvaluator(ctx.get('root'), turn, ctx.get('value'), ctx.get('response'), requests=reqs, native=ctx.get('native'), blocked_report=bool(ctx.get('blocked_report'))).evaluate()
			ctx['problem_report_chk'] = chk
		return [] if (chk or {}).get('verified', True) else list((chk or {}).get('violations') or [])
	# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
	# @used-by :meth:`AnswerChecksGate.run()`
	@staticmethod
	def __record_gate_messages(gate_id: str, code: str, msgs: list[str], defer_lite: bool, issues: list[dict], seen: set[str], lite_deferred: dict[str, list[str]]) -> None:
		for msg in msgs:
			if not msg:
				continue
			if defer_lite:
				bucket = lite_deferred.setdefault(gate_id, [])
				if msg not in bucket:
					bucket.append(msg)
			elif msg not in seen:
				seen.add(msg)
				issues.append({'code': code, 'gate_id': gate_id, 'message': msg})
	# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
	# @used-by :meth:`AnswerChecksGate.run()`
	@staticmethod
	def __resolve_lite_lease(ctx: dict) -> dict | None:
		from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
		from Df.Harness.Meta.HeaderRenderer import HeaderRenderer
		from Df.Harness.lib.completion_core import dfh_hash, dfh_turns_folder
		root = ctx.get('root')
		turns_dir = ctx.get('turns_dir') or (dfh_turns_folder(root) if None is not root else None)
		val = ctx.get('value') if isinstance(ctx.get('value'), dict) else {}
		nat = ctx.get('native') if isinstance(ctx.get('native'), dict) else {}
		cid = str(nat.get('conversation_id') or val.get('conversation_id') or ctx.get('conversation_id') or '').strip()
		tk = str(val.get('key') or ctx.get('turn_key') or '').strip()
		raw_resp = ctx.get('raw_chat_response') if None is not ctx.get('raw_chat_response') else ctx.get('response')
		body_sha = dfh_hash(HeaderRenderer.strip_leading(str(raw_resp)).encode('utf-8')) if None is not raw_resp else str(ctx.get('body_sha256') or '').strip()
		return GateEnforcementPolicy.load_active_lease(turns_dir, cid, tk, allow_prepared=bool(body_sha), response_sha256=body_sha or None) if None is not turns_dir and cid and tk else None
	# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
	# @used-by :meth:`AnswerChecksGate.run()`
	# @used-by :mod:`Df.Harness.Gate.AnswerChecksGate`
	@staticmethod
	def __scatter_banner_messages(ctx: dict) -> list[str]:
		chk = ctx.get('scatter_banner_chk')
		if None is chk and None is not ctx.get('response'):
			from Df.Harness.Grounding.ScatterBannerAuditor import ScatterBannerAuditor
			from Df.Harness.Meta.HeaderRenderer import HeaderRenderer
			issues = ScatterBannerAuditor(HeaderRenderer.strip_leading(str(ctx.get('response') or ''))).audit()
			chk = {'valid': not issues, 'issues': issues}
			ctx['scatter_banner_chk'] = chk
			if isinstance(ctx.get('value'), dict):
				ctx['value']['scatter_banner_check'] = chk
		return [] if (chk or {}).get('valid', True) else list((chk or {}).get('issues') or [])
	# 2026-12-24 "Resolve interim-wait FILE-3 conflict and stale scope_deferral_check entries on interrupted turns": https://github.com/dmitry-ai/harness/issues/900
	# @used-by :meth:`AnswerChecksGate.run()`
	# @used-by :meth:`test_scope_deferral_dedup_and_terminal_conflict.ScopeDeferralDedupAndTerminalConflictTests.test_03_r2_unclosed_parent_dedup_peer_evidence_and_altered_conflict_bytes()`
	# @used-by :mod:`Df.Harness.Gate.AnswerChecksGate`
	@staticmethod
	def __scope_deferral_messages(ctx: dict) -> list[str]:
		chk = ctx.get('scope_deferral_chk')
		if None is chk:
			from agent_tools.scope_deferral import evaluate_scope_deferral
			chk = evaluate_scope_deferral(ctx.get('turn'), ctx.get('value'), ctx.get('lifecycle_chk'), ctx.get('response'), blocked_report=bool(ctx.get('blocked_report')), project_root=ctx.get('root'))
			ctx['scope_deferral_chk'] = chk
		return [] if chk.get('verified', True) else list(chk.get('violations') or ())
	# @used-by :meth:`AnswerChecksGate.run()`
	# @used-by :mod:`Df.Harness.Gate.AnswerChecksGate`
	@staticmethod
	def __verification_obs_messages(ctx: dict) -> list[str]:
		chk = ctx.get('verification_observability_chk')
		if None is chk and None is not ctx.get('root'):
			from agent_tools.verification_observability import evaluate_verification_observability
			chk = evaluate_verification_observability(ctx['root'], ctx.get('native'), ctx.get('turn') or ctx.get('turn_obj'), ctx.get('value') or ctx.get('value_obj'), ctx.get('response'))
			ctx['verification_observability_chk'] = chk
		return [] if (chk or {}).get('verified', True) else [str(chk.get('detail') or 'EXEC-2 / VERIFY-4 verification_observability_check: unresolved shadow-replay failure in active turn')]
	ANSWER_GATES = (
		# 2026-12-23 "Switch completion and grounding consumers atomically to composite GateEngine": https://github.com/dmitry-ai/harness/issues/869
		('doc4', 'response.doc4', __doc4_messages),
		# 2026-12-07 "Wire heading_numbering gate across Harness completion pipelines with fixture migration": https://github.com/dmitry-ai/harness/issues/586
		('heading_numbering', 'response.heading_numbering', __heading_numbering_messages),
		('links', 'response.links', lambda c: list(c['link_errs'])),
		# 2026-12-20 "Integrate composite deliverable assembly and plan artifact specifications into completion gates": https://github.com/dmitry-ai/harness/issues/791
		('ephemeral_artifact_link', 'response.ephemeral_artifact_link', __ephemeral_artifact_link_messages),
		('plan_deliverable', 'response.plan_deliverable', __plan_deliverable_messages),
		('causal_probability', 'response.doc2', lambda c: list(c['prob_errs'])),
		('source_grounding', 'response.grounding', lambda c: list(c['source_errs'])),
		('problem_report', 'response.problem_report', __problem_report_messages),
		# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
		('scatter_banner', 'response.file6', __scatter_banner_messages),
		('language_and_stub', 'response.language', lambda c: list(c['lang_errs'])),
		('exec5', 'turn.exec5', __exec5_messages),
		('hook_crash', 'turn.hook_crash', __hook_crash_messages),
		('addon_observability', 'turn.addon_observability', __addon_observability_messages),
		('verification_observability', 'turn.verification_observability', __verification_obs_messages),
		('architecture', 'response.architecture', __architecture_messages),
		('http_fetch', 'turn.http_fetch', __http_messages),
		('compaction', 'turn.compaction', __compaction_messages),
		('evicted_citations', 'turn.evicted_citations', __evicted_messages),
		('delegation', 'turn.delegation', __delegation_messages),
		('aa_partial_read', 'turn.aa_partial_read', __partial_read_messages),
		('issue_first', 'turn.issue_first', lambda c: [] if c['issue_first_chk'].get('verified', True) else list(c['issue_first_chk'].get('violations') or [])),
		('code_lifecycle', 'turn.code_lifecycle', __lifecycle_messages),
		('scope_deferral', 'turn.scope_deferral', __scope_deferral_messages),
		('tdd', 'turn.tdd', lambda c: [] if c['tdd_chk'].get('verified', True) else list(c['tdd_chk'].get('violations') or [])),
		('workflow', 'turn.workflow', lambda c: list(c['wf_errs'])),
	)
	# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
	# @used-by :func:`agent_tools.gates.answer_checks.run_answer_gates()`
	# @used-by :meth:`test_blocked_report_anti_escape_and_scoped_hygiene.BlockedReportAntiEscapeAndScopedHygieneTests.test_03_scoped_hygiene_partition_blocks_non_deferrable_main_and_landed_violations_with_check_prepare_parity()`
	# @used-by :meth:`test_blocked_report_code_workspace.BlockedReportCodeWorkspaceTests.test_continuation_blocked_report_rejects_foreign_issue_on_normal_and_mixed_problem_reports()`
	# @used-by :meth:`test_composite_answer_consumer_parity.CompositeAnswerConsumerParityTests.test_03_blocked_report_doc4_parity_and_lazy_answer_checks_gate()`
	# @used-by :meth:`test_df_harness_s11_wave2b_gate.DfHarnessS11Wave2bGateTests.test_gate_pretool_classes_cover_all_guards()`
	# @used-by :meth:`test_heading_numbering_gates.HeadingNumberingGatesTests.test_02_answer_gate_stop_gate_and_policy_wiring()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_02_standalone_scatter_banner_split_blocks_under_active_and_prepared_lite()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_04_answer_checks_gate_defers_deferrable_honors_prepared_sha_and_blocks_non_waivable()`
	# @used-by :meth:`test_lite_gate_enforcement_policy.LiteGateEnforcementPolicyTests.test_11_r1_header_body_sha_binding_and_stale_diagnostics_cleanup()`
	# @used-by :meth:`test_plan_deliverable_pipeline.PlanDeliverablePipelineTests.test_09_lite_mode_cross_gate_non_waivable_parity_prevents_stop_gate_self_lock()`
	# @used-by :meth:`test_problem_report_governance.ProblemReportGovernanceTests.test_cli_description_exclusion_blocker_detection_and_lazy_answer_gate()`
	# @used-by :meth:`test_turn_issue_disclosure.TurnIssueDisclosureTests.test_step_295_readonly_and_code_editing_mixed_turns_enforce_omitted_created_problem_issue()`
	# @uses :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__addon_observability_messages()`
	# @uses :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__architecture_messages()`
	# @uses :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__compaction_messages()`
	# @uses :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__delegation_messages()`
	# @uses :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__doc4_messages()`
	# @uses :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__ephemeral_artifact_link_messages()`
	# @uses :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__evicted_messages()`
	# @uses :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__exec5_messages()`
	# @uses :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__heading_numbering_messages()`
	# @uses :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__hook_crash_messages()`
	# @uses :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__http_messages()`
	# @uses :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__lifecycle_messages()`
	# @uses :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__partial_read_messages()`
	# @uses :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__plan_deliverable_messages()`
	# @uses :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__problem_report_messages()`
	# @uses :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__scatter_banner_messages()`
	# @uses :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__scope_deferral_messages()`
	# @uses :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__verification_obs_messages()`
	def run(self, ctx: dict) -> tuple[list[dict], dict[str, bool]]:
		from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
		issues: list[dict] = []
		seen: set[str] = set()
		lite_deferred: dict[str, list[str]] = {}
		deferred = AnswerChecksGate.__BLOCKED_REPORT_DEFERRED_GATES if ctx.get('blocked_report') else frozenset()
		lite_lease = AnswerChecksGate.__resolve_lite_lease(ctx)
		for gate_id, code, fn in AnswerChecksGate.ANSWER_GATES:
			# 2026-12-14 "Block escaped blocked-report exits and enforce scoped blocked hygiene": https://github.com/dmitry-ai/harness/issues/734
			msgs = AnswerChecksGate.__blocked_hygiene_messages(ctx, gate_id) if gate_id in deferred else fn(ctx)
			if msgs and ctx.get('embedded_artifacts'):
				from Df.Harness.Gate.PlanDeliverableSpecification import PlanDeliverableSpecification
				msgs = PlanDeliverableSpecification.annotate_artifact_violations(str(ctx.get('response') or ''), msgs, ctx['embedded_artifacts'])
			defer_lite = None is not lite_lease and GateEnforcementPolicy.can_defer_answer_gate(gate_id)
			AnswerChecksGate.__record_gate_messages(gate_id, code, msgs, defer_lite, issues, seen, lite_deferred)
		if lite_deferred:
			ctx['lite_deferred_diagnostics'] = lite_deferred
			if isinstance(ctx.get('value'), dict):
				ctx['value']['lite_deferred_diagnostics'] = lite_deferred
		return (issues, AnswerChecksGate.__build_checks_map(ctx))
