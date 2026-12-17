# 2026-12-17 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from typing import Any
# 2026-12-17 "Block single-child sub-issue decomposition and multi-task bundling in Harness": https://github.com/dmitry-ai/harness/issues/773
class SingleChildSubIssueSpecification:
	# @used-by :meth:`Df.Harness.Issue.AcceptanceGate.AcceptanceGate.check_readiness()`
	# @used-by :meth:`Df.Harness.Issue.ScopeCompletenessChecker.ScopeCompletenessChecker.__check_single_child_turn()`
	@staticmethod
	def violation(slug: str, parent_num: int, children: Sequence[Mapping[str, Any]]) -> str | None:
		r: str | None = None
		active = [c for c in children if 'not_planned' != str(c.get('state_reason') or '').strip().lower()]
		if 1 == len(active):
			c_num = active[0].get('number')
			c_ref = f'#{c_num}' if None is not c_num else '1 child'
			r = f'EXEC-5 violation (SINGLE_CHILD_SUB_ISSUE): parent issue https://github.com/{slug}/issues/{int(parent_num)} in {slug} has only 1 child sub-issue ({c_ref}); split into >= 2 autonomous subtasks or work directly on the parent issue without a sole wrapper child.'
		return r