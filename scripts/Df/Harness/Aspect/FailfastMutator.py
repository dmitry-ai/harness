# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from typing import Any
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.TargetDescriptor import TargetDescriptor
# 2026-12-23 "Implement PostDecisionObserver layer and FailfastMutator stage adapters": https://github.com/dmitry-ai/harness/issues/846
class FailfastMutator:
	NAME = 'EXEC-2-TEST-FAILFAST-GATE'
	# @used-by tests/221–240/226.py::T226::t3
	def mutate(self, stage: Stage, target: TargetDescriptor, ctx: StageContext) -> tuple[str | None, dict[str, Any] | None]:
		# 2026-12-31
		# "Rewrite compound test commands in FailfastGate":
		# https://github.com/dmitry-ai/harness/issues/1548
		from Df.Harness.Command.ShellCallNormalizer import ShellCallNormalizer
		if Stage.PRE_TOOL != stage or (not ShellCallNormalizer.is_shell_tool(target.tool_name)):
			r: tuple[str | None, dict[str, Any] | None] = (None, None)
		else:
			from Df.Harness.Gate.FailfastGate import FailfastGate
			cwd = ctx.payload.get('cwd') if isinstance(ctx.payload, dict) else None
			ff_err, ff_ov = FailfastGate().evaluate(target.tool_name, ctx.tool_args, cwd=cwd)
			r = (f'EXEC-2-TEST-FAILFAST-GATE: {ff_err}', None) if ff_err else (None, ff_ov if isinstance(ff_ov, dict) and ff_ov else None)
		return r