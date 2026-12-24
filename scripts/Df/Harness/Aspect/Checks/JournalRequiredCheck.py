# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Retire legacy regex consent and journal opt-out parsers into AspectCatalog": https://github.com/dmitry-ai/harness/issues/874
from __future__ import annotations
from collections.abc import Mapping
from typing import Any
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
class JournalRequiredCheck:
	ASPECT_ID = 'file3.journal_required'
	RULE_REF = 'FILE-3'
	# @used-by :meth:`JournalRequiredCheck.evaluate()`
	@staticmethod
	def __is_prepared(state: Mapping[str, Any]) -> bool:
		prep = state.get('prepared')
		status = str(state.get('status') or '').strip().lower()
		rc = state.get('readiness_check')
		rc_ok = True if not isinstance(rc, Mapping) else bool(rc.get('verified'))
		return rc_ok and ((status in ('prepared', 'delivered') and isinstance(prep, Mapping) and bool(prep)) or ((not status) and True is prep))
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.__wave1_specs()`
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		r: tuple[Violation, ...] = ()
		if Stage.TURN_STOP == ctx.stage:
			state: Mapping[str, Any] = ctx.payload if isinstance(ctx.payload, Mapping) and ctx.payload else ctx.extra
			if False is not state.get('journal_required') and (not self.__is_prepared(state)):
				r = (Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message='FILE-3: Turn response must be recorded in the project journal via harness.py answer-prepare.'),)
		return r