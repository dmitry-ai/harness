# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from typing import Any
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.TargetDescriptor import TargetDescriptor
# 2026-12-23 "Implement PostDecisionObserver layer and FailfastMutator stage adapters": https://github.com/dmitry-ai/harness/issues/846
class FailfastMutator:
	NAME = 'EXEC-2-TEST-FAILFAST-GATE'
	# @used-by :meth:`test_aspect_observers_and_mutators.AspectObserversAndMutatorsTests.test_01_failfast_mutator_normalizes_and_denies_via_gate_engine()`
	def mutate(self, stage: Stage, target: TargetDescriptor, ctx: StageContext) -> tuple[str | None, dict[str, Any] | None]:
		if Stage.PRE_TOOL != stage or 'run_command' != target.tool_name:
			r: tuple[str | None, dict[str, Any] | None] = (None, None)
		else:
			from agent_tools.failfast_gate import evaluate_pre_tool_use_test_failfast
			cwd = ctx.payload.get('cwd') if isinstance(ctx.payload, dict) else None
			ff_err, ff_ov = evaluate_pre_tool_use_test_failfast('run_command', ctx.tool_args, cwd=cwd)
			r = (f'EXEC-2-TEST-FAILFAST-GATE: {ff_err}', None) if ff_err else (None, ff_ov if isinstance(ff_ov, dict) and ff_ov else None)
		return r