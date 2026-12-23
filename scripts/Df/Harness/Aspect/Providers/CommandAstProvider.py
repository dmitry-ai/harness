# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from typing import Any
# 2026-12-23 "Implement StageContext flyweight providers and GateEngine pipeline": https://github.com/dmitry-ai/harness/issues/845
class CommandAstProvider:
	# @used-by :meth:`Df.Harness.Aspect.StageContext.StageContext.parsed_commands()`
	# @used-by :meth:`test_aspect_gate_engine.AspectGateEngineTests.test_02_stage_context_memoizes_all_lazy_providers_once()`
	@staticmethod
	def parse(command_line: str) -> tuple[Any, ...]:
		if not str(command_line or '').strip():
			r: tuple[Any, ...] = ()
		else:
			from Df.Harness.Command.CommandParser import CommandParser
			r = tuple(CommandParser.parse_all(command_line))
		return r