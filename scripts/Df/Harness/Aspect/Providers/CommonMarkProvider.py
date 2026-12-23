# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from typing import Any
# 2026-12-23 "Implement StageContext flyweight providers and GateEngine pipeline": https://github.com/dmitry-ai/harness/issues/845
class CommonMarkProvider:
	# @used-by :meth:`Df.Harness.Aspect.StageContext.StageContext.commonmark_tokens()`
	# @used-by :meth:`test_aspect_gate_engine.AspectGateEngineTests.test_02_stage_context_memoizes_all_lazy_providers_once()`
	@staticmethod
	def parse(text: str) -> tuple[Any, ...]:
		try:
			from markdown_it import MarkdownIt
		except ImportError:
			r: tuple[Any, ...] = ()
		else:
			r = tuple(MarkdownIt('commonmark').enable('table').parse(text or ''))
		return r