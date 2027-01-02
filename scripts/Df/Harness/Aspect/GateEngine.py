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
	# @used-by :meth:`Df.Harness.App.AppAspectPreToolGate.AppAspectPreToolGate.__maybe_refresh_denial()`
	# @used-by :meth:`Df.Harness.App.AppAspectPreToolGate.AppAspectPreToolGate.__run_selected()`
	# @used-by :meth:`Df.Harness.Gate.BrowserMcpGate.BrowserMcpGate.check()`
	# @used-by :meth:`Df.Harness.Gate.CdpBypassGate.CdpBypassGate.check()`
	# @used-by :meth:`Df.Harness.Gate.CodeStyleChecker.CodeStyleChecker.check()`
	# @used-by :meth:`Df.Harness.Gate.IssueCommentPreToolGate.IssueCommentPreToolGate.__check_style_aspects()`
	# @used-by :meth:`Df.Harness.Gate.JournalWriteGate.JournalWriteGate.__check_turn_perimeter()`
	# @used-by :meth:`Df.Harness.Gate.NonPyCodeStyleSpecification.NonPyCodeStyleSpecification.violations()`
	# @used-by :meth:`Df.Harness.Gate.PlanDeliverableSpecification.PlanDeliverableSpecification.evaluate_answer_aspects()`
	# @used-by :meth:`Df.Harness.Gate.RefusalBannerSpecification.RefusalBannerSpecification.__run_banner_gate()`
	# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.__binary_engines()`
	# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.verify_per_file()`
	# @used-by :meth:`Df.Harness.Grounding.DfAnalysisValidator.DfAnalysisValidator.validate_with_telemetry()`
	# @used-by :meth:`Df.Harness.Grounding.ResponseAuditor.ResponseAuditor.validate()`
	# @used-by :meth:`Df.Harness.Hook.MarkdownSlopGate.MarkdownSlopGate.__evaluate_content()`
	# @used-by :meth:`Df.Harness.Issue.Linter.Linter.lint_issue_scope()`
	# @used-by tests/141–160/142.py::T142::t2
	# @used-by tests/161–180/169.py::T169::_seed
	# @used-by tests/161–180/170.py::T170::_seed
	# @used-by tests/161–180/172.py::T172::t4
	# @used-by tests/161–180/173.py::T173::t4
	# @used-by tests/161–180/174.py::T174::t4
	# @used-by tests/181–200/185.py::T185::_seed
	# @used-by tests/181–200/187.py
	# @used-by tests/181–200/187.py::T187::t4
	# @used-by tests/181–200/195.py::T195::t3
	# @used-by tests/181–200/196.py::T196::t3
	# @used-by tests/1–20/14.py::T14::t18
	# @used-by tests/1–20/14.py::T14::t19
	# @used-by tests/1–20/14.py::T14::t20
	# @used-by tests/1–20/14.py::T14::t21
	# @used-by tests/1–20/14.py::T14::t7
	# @used-by tests/1–20/2.py::T2::t4
	# @used-by tests/1–20/20.py::T20::t8
	# @used-by tests/1–20/3.py::T3::t5
	# @used-by tests/201–220/203.py::T203::t4
	# @used-by tests/21–40/25.py::T25::t2
	# @used-by tests/261–280/263.py::T263::t5
	# @used-by tests/41–60/41.py::T41::t4
	# @used-by tests/41–60/57.py::T57::t7
	# @used-by tests/41–60/57.py::T57::t8
	# @used-by tests/61–80/63.py::T63::t6
	# @used-by tests/61–80/77.py::T77::t5
	# @used-by tests/81–100/83.py::T83::t3
	# @used-by tests/81–100/83.py::T83::t4
	# @used-by tests/81–100/91.py::T91::t1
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
	# @used-by :meth:`Df.Harness.App.AppAspectPreToolGate.AppAspectPreToolGate.__maybe_refresh_denial()`
	# @used-by :meth:`Df.Harness.App.AppAspectPreToolGate.AppAspectPreToolGate.__run_selected()`
	# @used-by :meth:`Df.Harness.Gate.BrowserMcpGate.BrowserMcpGate.check()`
	# @used-by :meth:`Df.Harness.Gate.CdpBypassGate.CdpBypassGate.check()`
	# @used-by :meth:`Df.Harness.Gate.CodeStyleChecker.CodeStyleChecker.check()`
	# @used-by :meth:`Df.Harness.Gate.IssueCommentPreToolGate.IssueCommentPreToolGate.__check_style_aspects()`
	# @used-by :meth:`Df.Harness.Gate.JournalWriteGate.JournalWriteGate.__check_turn_perimeter()`
	# @used-by :meth:`Df.Harness.Gate.NonPyCodeStyleSpecification.NonPyCodeStyleSpecification.violations()`
	# @used-by :meth:`Df.Harness.Gate.PlanDeliverableSpecification.PlanDeliverableSpecification.evaluate_answer_aspects()`
	# @used-by :meth:`Df.Harness.Gate.RefusalBannerSpecification.RefusalBannerSpecification.__run_banner_gate()`
	# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.__eval_text_file()`
	# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.__verify_binary_files()`
	# @used-by :meth:`Df.Harness.Grounding.DfAnalysisValidator.DfAnalysisValidator.validate_with_telemetry()`
	# @used-by :meth:`Df.Harness.Grounding.ResponseAuditor.ResponseAuditor.__eval_segment()`
	# @used-by :meth:`Df.Harness.Hook.MarkdownSlopGate.MarkdownSlopGate.__evaluate_content()`
	# @used-by :meth:`Df.Harness.Issue.Linter.Linter.lint_issue_scope()`
	# @used-by tests/141–160/142.py::T142::t2
	# @used-by tests/161–180/169.py::T169::_eval
	# @used-by tests/161–180/170.py::T170::_eval
	# @used-by tests/161–180/172.py::T172::t4
	# @used-by tests/161–180/173.py::T173::t4
	# @used-by tests/161–180/174.py::T174::t4
	# @used-by tests/181–200/185.py::T185::_eval
	# @used-by tests/181–200/187.py
	# @used-by tests/181–200/187.py::T187::t4
	# @used-by tests/181–200/195.py::T195::t3
	# @used-by tests/181–200/196.py::T196::t3
	# @used-by tests/1–20/14.py::T14::t18
	# @used-by tests/1–20/14.py::T14::t19
	# @used-by tests/1–20/14.py::T14::t20
	# @used-by tests/1–20/14.py::T14::t21
	# @used-by tests/1–20/14.py::T14::t7
	# @used-by tests/1–20/2.py::T2::t4
	# @used-by tests/1–20/20.py::T20::t8
	# @used-by tests/1–20/3.py::T3::t5
	# @used-by tests/201–220/203.py::T203::t4
	# @used-by tests/21–40/25.py::T25::t2
	# @used-by tests/261–280/263.py::T263::t5
	# @used-by tests/41–60/41.py::T41::t4
	# @used-by tests/41–60/57.py::T57::t7
	# @used-by tests/41–60/57.py::T57::t8
	# @used-by tests/61–80/63.py::T63::t6
	# @used-by tests/61–80/77.py::T77::t5
	# @used-by tests/81–100/83.py::T83::t3
	# @used-by tests/81–100/83.py::T83::t4
	# @used-by tests/81–100/91.py::T91::t1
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