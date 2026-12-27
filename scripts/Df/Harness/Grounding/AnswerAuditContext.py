# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
from typing import Any
# 2026-12-27 "Defer PreTool policy loading and inject AnswerAuditContext across completion": https://github.com/dmitry-ai/harness/issues/1038
@dataclass(frozen=True)
class AnswerAuditContext:
	root: Path | None
	doc4_checked: bool = False
	native: dict[str, Any] | None = None
	policy: Any = None
	requests: list | tuple = ()
	skip_df_analysis: bool = False
	touched_files: Any = None
	turn: dict[str, Any] | None = None
	turn_state: dict[str, Any] | None = None
	# 2026-12-27 "Defer PreTool policy loading and inject AnswerAuditContext across completion": https://github.com/dmitry-ai/harness/issues/1038
	# @used-by :meth:`Df.Harness.Grounding.CliCommandAuditor.CliCommandAuditor.audit_turn_gates()`
	# @used-by :meth:`Df.Harness.Grounding.ProblemReportEvaluator.ProblemReportEvaluator.evaluate()`
	def turn_context(self, *, blocked_report: bool | None=None) -> dict[str, Any]:
		r: dict[str, Any] = {'native': self.native, 'root': self.root, 'turn': self.turn, 'turn_state': self.turn_state}
		if None is not self.policy:
			r['aspect_policy'] = self.policy
		if None is not blocked_report:
			r['blocked_report'] = bool(blocked_report)
		return r