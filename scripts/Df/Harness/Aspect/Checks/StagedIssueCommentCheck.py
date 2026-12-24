# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Route StagedGates per-file checks through GateEngine GIT_STAGED pipeline": https://github.com/dmitry-ai/harness/issues/890
from __future__ import annotations
from Df.Core.lib.fs import df_path_suffix
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.Gate.IssueCommentChecker import IssueCommentChecker
from Df.Harness.Gate.IssueCommentScanner import IssueCommentScanner
from Df.Harness.Gate.StagedGates import StagedGates
class StagedIssueCommentCheck:
	ASPECT_ID = 'staged.issue_comment'
	RULE_REF = 'CODE-3'
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.__staged_hard_specs()`
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		rel = StagedGates.norm_rel(ctx.target.path)
		ok_target = df_path_suffix(rel) in IssueCommentScanner.SUPPORTED_SUFFIXES and (not rel.casefold().startswith(('\ua616/', '\ua66e/', '.git/')))
		msgs = IssueCommentChecker(rel, ctx.raw_text(), baseline_source=ctx.baseline_text()).check() if ok_target else []
		return tuple((Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=m) for m in msgs))