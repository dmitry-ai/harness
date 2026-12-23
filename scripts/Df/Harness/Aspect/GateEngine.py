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
	# @used-by :meth:`test_aspect_gate_engine.AspectGateEngineTests.test_03_gate_engine_short_circuits_granted_aspect_with_zero_imports_and_runs_observers()`
	# @used-by :meth:`test_aspect_gate_engine.AspectGateEngineTests.test_04_gate_engine_applies_ratchet_and_mutators()`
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
	# @used-by :meth:`GateEngine.evaluate()`
	def __notify(self, stage: Stage, target: TargetDescriptor, decision: dict[str, Any], applied_events: tuple[dict[str, Any], ...]) -> None:
		for obs in self.__observers:
			obs.on_decision(stage, target, decision, applied_events)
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
	# @used-by :meth:`GateEngine.evaluate()`
	def __run_mutators(self, stage: Stage, target: TargetDescriptor, ctx: StageContext) -> tuple[str | None, dict[str, Any] | None, StageContext]:
		err: str | None = None
		overwrite: dict[str, Any] | None = None
		eff_ctx = ctx
		for mut in self.__mutators:
			m_err, m_ov = mut.mutate(stage, target, eff_ctx)
			if m_err:
				err = str(m_err)
				break
			if isinstance(m_ov, dict) and m_ov:
				overwrite = {**(overwrite or {}), **m_ov}
				eff_ctx = eff_ctx.with_tool_args(m_ov)
		return (err, overwrite, eff_ctx)
	# @used-by :meth:`test_aspect_gate_engine.AspectGateEngineTests.test_03_gate_engine_short_circuits_granted_aspect_with_zero_imports_and_runs_observers()`
	# @used-by :meth:`test_aspect_gate_engine.AspectGateEngineTests.test_04_gate_engine_applies_ratchet_and_mutators()`
	def evaluate(self, stage: Stage, target: TargetDescriptor, ctx: StageContext, policy: TurnAspectPolicy | None=None) -> dict[str, Any]:
		eff_pol = TurnAspectPolicy.empty() if None is policy else policy
		mut_err, overwrite, eff_ctx = self.__run_mutators(stage, target, ctx)
		if None is not mut_err:
			viols: tuple[Violation, ...] = (Violation(aspect_id='mutator', rule_ref='EXEC-2', message=mut_err),)
			events: tuple[dict[str, Any], ...] = ()
		else:
			viols, events = self.__run_checks(stage, target, eff_ctx, eff_pol)
		decision: dict[str, Any] = {'applied_policy_events': events, 'decision': 'deny' if viols else 'allow', 'overwrite': overwrite, 'policy_sha256': eff_pol.policy_sha256, 'violations': viols}
		self.__notify(stage, target, decision, events)
		return decision