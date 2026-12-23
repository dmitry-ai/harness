# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from typing import Any
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.TargetDescriptor import TargetDescriptor
# 2026-12-23 "Implement PostDecisionObserver layer and FailfastMutator stage adapters": https://github.com/dmitry-ai/harness/issues/846
class StallCircuitObserver:
	__STALL_TOOLS = frozenset({'edit_file', 'invoke_subagent', 'run_command', 'write_file'})
	# @used-by :meth:`StallCircuitObserver.on_decision()`
	@staticmethod
	def __extract_denial(decision: dict[str, Any]) -> tuple[str | None, str | None]:
		viols = decision.get('violations') or ()
		if 'deny' == decision.get('decision') and viols:
			first = viols[0]
			r: tuple[str | None, str | None] = (getattr(first, 'aspect_id', None), getattr(first, 'message', str(first)))
		else:
			r = (None, None)
		return r
	# @used-by :meth:`test_aspect_observers_and_mutators.AspectObserversAndMutatorsTests.test_03_read_digest_and_deny_stall_observers_and_all_stage_adapters()`
	def on_decision(self, stage: Stage, target: TargetDescriptor, ctx: StageContext, decision: dict[str, Any], applied_events: tuple[dict[str, Any], ...]) -> None:
		name = str(target.tool_name or '')
		if Stage.PRE_TOOL == stage and name in StallCircuitObserver.__STALL_TOOLS and ctx.payload:
			from Df.Harness.Gate.StallCircuitGate import StallCircuitGate
			gate_id, reason = StallCircuitObserver.__extract_denial(decision)
			StallCircuitGate().record_outcome(name, ctx.tool_args, ctx.payload, decision, denied_gate=gate_id, denied_reason=reason)