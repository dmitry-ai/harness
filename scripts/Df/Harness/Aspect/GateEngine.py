# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Sequence
from typing import Any
from Df.Harness.Aspect.AspectRegistry import AspectRegistry
from Df.Harness.Aspect.AspectSpec import AspectSpec
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.TargetDescriptor import TargetDescriptor
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.Aspect.ViolationRatchet import ViolationRatchet
# 2026-12-23 "Implement StageContext flyweight providers and GateEngine pipeline": https://github.com/dmitry-ai/harness/issues/845
class GateEngine:
	# @used-by :func:`Df.Harness.lib.hook_markdown_ops.dfh_markdown_slop_issues()`
	# @used-by :func:`test_cdp_browser_aspect_checks._eval_pre_tool()`
	# @used-by :meth:`Df.Harness.App.AppAspectPreToolGate.AppAspectPreToolGate.__run_selected()`
	# @used-by :meth:`Df.Harness.Gate.BrowserMcpGate.BrowserMcpGate.check()`
	# @used-by :meth:`Df.Harness.Gate.CdpBypassGate.CdpBypassGate.check()`
	# @used-by :meth:`Df.Harness.Gate.CodeStyleChecker.CodeStyleChecker.check()`
	# @used-by :meth:`Df.Harness.Gate.NonPyCodeStyleSpecification.NonPyCodeStyleSpecification.violations()`
	# @used-by :meth:`Df.Harness.Gate.PlanDeliverableSpecification.PlanDeliverableSpecification.evaluate_answer_aspects()`
	# @used-by :meth:`Df.Harness.Gate.RefusalBannerSpecification.RefusalBannerSpecification.evaluate_blocked_report()`
	# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.verify_per_file()`
	# @used-by :meth:`Df.Harness.Grounding.DfAnalysisValidator.DfAnalysisValidator.validate_with_telemetry()`
	# @used-by :meth:`Df.Harness.Grounding.ResponseAuditor.ResponseAuditor.validate()`
	# @used-by :meth:`Df.Harness.Hook.MarkdownSlopGate.MarkdownSlopGate.__evaluate_content()`
	# @used-by :meth:`test_aspect_gate_engine.AspectGateEngineTests.test_03_gate_engine_short_circuits_granted_aspect_with_zero_imports_and_runs_observers()`
	# @used-by :meth:`test_aspect_gate_engine.AspectGateEngineTests.test_04_gate_engine_applies_ratchet_and_mutators()`
	# @used-by :meth:`test_aspect_observers_and_mutators.AspectObserversAndMutatorsTests.test_01_failfast_mutator_normalizes_and_denies_via_gate_engine()`
	# @used-by :meth:`test_aspect_observers_and_mutators.AspectObserversAndMutatorsTests.test_02_observers_fire_under_full_policy_bypass_and_skip_allow_receipts_on_deny()`
	# @used-by :meth:`test_df_analysis_gate_engine.DfAnalysisGateEngineTests.test_02_scatter_banner_cli_hygiene_and_heading_numbering_checks_share_heading_tree()`
	# @used-by :meth:`test_nonpy_code_style_aspect_checks.NonPyCodeStyleAspectChecksTests.test_02_nonpy_atomic_checks_enforce_magento_scope_and_share_repo_and_lexer_cache()`
	# @used-by :meth:`test_policy_compiler_lifecycle.PolicyCompilerLifecycleTests.test_04_begin_live_pre_invocation_pointer_and_o1_gate_engine_short_circuit()`
	# @used-by :meth:`test_refusal_banner_and_ask_question_gate.RefusalBannerAndAskQuestionGateTests.test_02_file6_refusal_banner_aspect_is_hard_invariant_and_wired_in_blocked_report()`
	# @used-by :meth:`test_response_auditor_aspect_checks.ResponseAuditorAspectChecksTests.test_02_evidence_index_provider_ingests_once_across_all_six_atomic_checks()`
	# @used-by :meth:`test_response_auditor_aspect_checks.ResponseAuditorAspectChecksTests.test_03_turn_aspect_policy_waivers_skip_checks_and_skip_ingestion_when_all_waived()`
	# @used-by :meth:`test_response_auditor_aspect_checks.ResponseAuditorAspectChecksTests.test_05_project_root_key_none_root_guard_and_lazy_prepopulated_index_hydration()`
	# @used-by :meth:`test_stage4c_contract_cleanup.Stage4cContractCleanupTests.test_05_journal_required_check_via_gate_engine_and_stop_gate_handoff_opt_out()`
	# @used-by :meth:`test_staged_gates_aspect_engine.StagedGatesAspectEngineTests.test_03_staged_checks_enforce_hook_specs_ast_guards_and_gate_policy_invariants()`
	# @used-by :meth:`test_test_sleep_budget_aspect.TestSleepBudgetAspectTests.test_02_code1_atomic_checks_share_single_analysis_and_match_baseline_ratchet()`
	# @used-by :meth:`test_test_sleep_budget_aspect.TestSleepBudgetAspectTests.test_03_test_sleep_budget_blocks_direct_sleep_unoverridden_canary_and_watchdog_and_exempts_live()`
	# @used-by :meth:`test_test_sleep_budget_aspect.TestSleepBudgetAspectTests.test_06_r1_test_sleep_budget_ast_scoping_and_line_order()`
	# @used-by :meth:`test_wave1_aspect_checks.Wave1AspectChecksTests.test_02_doc4_atomic_checks_evaluate_ratchet_and_respect_surface_waivers()`
	# @used-by :meth:`test_wave1_aspect_checks.Wave1AspectChecksTests.test_03_link6_and_verify1_atomic_checks_honor_surface_and_scratch_exclusions()`
	# @used-by :meth:`test_wave1_aspect_checks.Wave1AspectChecksTests.test_06_r1_fixes_tool_selector_relative_rule_file_ratchet_multiplicity_and_project_root()`
	def __init__(self, registry: AspectRegistry, *, mutators: Sequence[Any]=(), observers: Sequence[Any]=()) -> None:
		self.__registry = registry
		self.__mutators = tuple(mutators)
		self.__observers = tuple(observers)
	# @used-by :meth:`GateEngine.__run_checks()`
	def __eval_single(self, spec: AspectSpec, ctx: StageContext) -> tuple[Violation, ...]:
		check = self.__registry.load_check(spec)
		found = check.evaluate(ctx)
		if found and spec.ratchet_legacy and None is not ctx.baseline_text():
			r = ViolationRatchet.filter_new(found, check.evaluate(ctx.for_baseline()))
		else:
			r = found
		return r
	# 2026-12-23 "Implement PostDecisionObserver layer and FailfastMutator stage adapters": https://github.com/dmitry-ai/harness/issues/846
	# @used-by :meth:`GateEngine.evaluate()`
	# @uses :meth:`Df.Harness.Aspect.PostDecisionObserver.PostDecisionObserver.on_decision()`
	def __notify(self, stage: Stage, target: TargetDescriptor, ctx: StageContext, decision: dict[str, Any], applied_events: tuple[dict[str, Any], ...]) -> None:
		for obs in self.__observers:
			obs.on_decision(stage, target, ctx, decision, applied_events)
	# @used-by :meth:`GateEngine.evaluate()`
	def __run_checks(self, stage: Stage, target: TargetDescriptor, ctx: StageContext, policy: TurnAspectPolicy) -> tuple[tuple[Violation, ...], tuple[dict[str, Any], ...]]:
		violations: list[Violation] = []
		events: list[dict[str, Any]] = []
		for spec in self.__registry.select(stage, target):
			ev = policy.applied_event(spec, target)
			if None is not ev:
				events.append(ev)
			if policy.is_active(spec, target):
				violations.extend(self.__eval_single(spec, ctx))
		return (tuple(violations), tuple(events))
	# 2026-12-23 "Implement PostDecisionObserver layer and FailfastMutator stage adapters": https://github.com/dmitry-ai/harness/issues/846
	# @used-by :meth:`GateEngine.evaluate()`
	# @uses :meth:`Df.Harness.Aspect.ToolCallMutator.ToolCallMutator.mutate()`
	def __run_mutators(self, stage: Stage, target: TargetDescriptor, ctx: StageContext) -> tuple[str | None, str, dict[str, Any] | None, StageContext]:
		err, gate_id = (None, 'mutator')
		overwrite: dict[str, Any] | None = None
		eff_ctx = ctx
		for mut in self.__mutators:
			m_err, m_ov = mut.mutate(stage, target, eff_ctx)
			if m_err:
				err, gate_id = (str(m_err), str(getattr(mut, 'NAME', '') or 'mutator'))
				break
			if isinstance(m_ov, dict) and m_ov:
				overwrite = {**(overwrite or {}), **m_ov}
				eff_ctx = eff_ctx.with_tool_args(m_ov)
		return (err, gate_id, overwrite, eff_ctx)
	# @used-by :func:`Df.Harness.lib.hook_markdown_ops.dfh_markdown_slop_issues()`
	# @used-by :func:`test_cdp_browser_aspect_checks._eval_pre_tool()`
	# @used-by :meth:`Df.Harness.App.AppAspectPreToolGate.AppAspectPreToolGate.__run_selected()`
	# @used-by :meth:`Df.Harness.Gate.BrowserMcpGate.BrowserMcpGate.check()`
	# @used-by :meth:`Df.Harness.Gate.CdpBypassGate.CdpBypassGate.check()`
	# @used-by :meth:`Df.Harness.Gate.CodeStyleChecker.CodeStyleChecker.check()`
	# @used-by :meth:`Df.Harness.Gate.NonPyCodeStyleSpecification.NonPyCodeStyleSpecification.violations()`
	# @used-by :meth:`Df.Harness.Gate.PlanDeliverableSpecification.PlanDeliverableSpecification.evaluate_answer_aspects()`
	# @used-by :meth:`Df.Harness.Gate.RefusalBannerSpecification.RefusalBannerSpecification.evaluate_blocked_report()`
	# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.verify_per_file()`
	# @used-by :meth:`Df.Harness.Grounding.DfAnalysisValidator.DfAnalysisValidator.validate_with_telemetry()`
	# @used-by :meth:`Df.Harness.Grounding.ResponseAuditor.ResponseAuditor.__eval_segment()`
	# @used-by :meth:`Df.Harness.Hook.MarkdownSlopGate.MarkdownSlopGate.__evaluate_content()`
	# @used-by :meth:`test_aspect_gate_engine.AspectGateEngineTests.test_03_gate_engine_short_circuits_granted_aspect_with_zero_imports_and_runs_observers()`
	# @used-by :meth:`test_aspect_gate_engine.AspectGateEngineTests.test_04_gate_engine_applies_ratchet_and_mutators()`
	# @used-by :meth:`test_aspect_observers_and_mutators.AspectObserversAndMutatorsTests.test_01_failfast_mutator_normalizes_and_denies_via_gate_engine()`
	# @used-by :meth:`test_aspect_observers_and_mutators.AspectObserversAndMutatorsTests.test_02_observers_fire_under_full_policy_bypass_and_skip_allow_receipts_on_deny()`
	# @used-by :meth:`test_df_analysis_gate_engine.DfAnalysisGateEngineTests.test_02_scatter_banner_cli_hygiene_and_heading_numbering_checks_share_heading_tree()`
	# @used-by :meth:`test_nonpy_code_style_aspect_checks.NonPyCodeStyleAspectChecksTests.test_02_nonpy_atomic_checks_enforce_magento_scope_and_share_repo_and_lexer_cache()`
	# @used-by :meth:`test_policy_compiler_lifecycle.PolicyCompilerLifecycleTests.test_04_begin_live_pre_invocation_pointer_and_o1_gate_engine_short_circuit()`
	# @used-by :meth:`test_refusal_banner_and_ask_question_gate.RefusalBannerAndAskQuestionGateTests.test_02_file6_refusal_banner_aspect_is_hard_invariant_and_wired_in_blocked_report()`
	# @used-by :meth:`test_response_auditor_aspect_checks.ResponseAuditorAspectChecksTests.test_02_evidence_index_provider_ingests_once_across_all_six_atomic_checks()`
	# @used-by :meth:`test_response_auditor_aspect_checks.ResponseAuditorAspectChecksTests.test_03_turn_aspect_policy_waivers_skip_checks_and_skip_ingestion_when_all_waived()`
	# @used-by :meth:`test_response_auditor_aspect_checks.ResponseAuditorAspectChecksTests.test_05_project_root_key_none_root_guard_and_lazy_prepopulated_index_hydration()`
	# @used-by :meth:`test_stage4c_contract_cleanup.Stage4cContractCleanupTests.test_05_journal_required_check_via_gate_engine_and_stop_gate_handoff_opt_out()`
	# @used-by :meth:`test_staged_gates_aspect_engine.StagedGatesAspectEngineTests.test_03_staged_checks_enforce_hook_specs_ast_guards_and_gate_policy_invariants()`
	# @used-by :meth:`test_test_sleep_budget_aspect.TestSleepBudgetAspectTests.test_02_code1_atomic_checks_share_single_analysis_and_match_baseline_ratchet()`
	# @used-by :meth:`test_test_sleep_budget_aspect.TestSleepBudgetAspectTests.test_03_test_sleep_budget_blocks_direct_sleep_unoverridden_canary_and_watchdog_and_exempts_live()`
	# @used-by :meth:`test_test_sleep_budget_aspect.TestSleepBudgetAspectTests.test_06_r1_test_sleep_budget_ast_scoping_and_line_order()`
	# @used-by :meth:`test_wave1_aspect_checks.Wave1AspectChecksTests.test_02_doc4_atomic_checks_evaluate_ratchet_and_respect_surface_waivers()`
	# @used-by :meth:`test_wave1_aspect_checks.Wave1AspectChecksTests.test_03_link6_and_verify1_atomic_checks_honor_surface_and_scratch_exclusions()`
	# @used-by :meth:`test_wave1_aspect_checks.Wave1AspectChecksTests.test_06_r1_fixes_tool_selector_relative_rule_file_ratchet_multiplicity_and_project_root()`
	def evaluate(self, stage: Stage, target: TargetDescriptor, ctx: StageContext, policy: TurnAspectPolicy | None=None) -> dict[str, Any]:
		# 2026-12-23 "Integrate PolicyCompilerService into turn-begin and O(1) GateEngine projection": https://github.com/dmitry-ai/harness/issues/853
		eff_pol = (ctx.policy if None is not ctx.policy else TurnAspectPolicy.empty()) if None is policy else policy
		# 2026-12-23 "Implement PostDecisionObserver layer and FailfastMutator stage adapters": https://github.com/dmitry-ai/harness/issues/846
		mut_err, mut_gate, overwrite, eff_ctx = self.__run_mutators(stage, target, ctx)
		if None is not mut_err:
			viols: tuple[Violation, ...] = (Violation(aspect_id=mut_gate, rule_ref='EXEC-2', message=mut_err),)
			events: tuple[dict[str, Any], ...] = ()
		else:
			viols, events = self.__run_checks(stage, target, eff_ctx, eff_pol)
		decision: dict[str, Any] = {'applied_policy_events': events, 'decision': 'deny' if viols else 'allow', 'overwrite': None if viols else overwrite, 'policy_sha256': eff_pol.policy_sha256, 'violations': viols}
		self.__notify(stage, target, eff_ctx, decision, events)
		return decision