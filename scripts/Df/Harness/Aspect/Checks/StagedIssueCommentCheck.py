# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Route StagedGates per-file checks through GateEngine GIT_STAGED pipeline": https://github.com/dmitry-ai/harness/issues/890
from __future__ import annotations
from Df.Core.lib.fs import df_path_suffix
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.Gate.IssueCommentChecker import IssueCommentChecker
from Df.Harness.Gate.IssueCommentScanner import IssueCommentScanner
from Df.Harness.Gate.NonPyCodeStyleSpecification import NonPyCodeStyleSpecification
from Df.Harness.Gate.StagedGates import StagedGates
# 2026-12-26 "Enforce strict method issue-comment placement and 20-SLOC test limit": https://github.com/dmitry-ai/harness/issues/945
from Df.Harness.Git.RepoGate import RepoGate
class StagedIssueCommentCheck:
	ASPECT_ID = 'staged.issue_comment'
	RULE_REF = 'CODE-3'
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.__staged_hard_specs()`
	# @used-by tests/121–140/126.py::T126::t4
	# @used-by tests/1–20/3.py::T3::t6
	# @used-by tests/1–20/3.py::T3::t8
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		rel = StagedGates.norm_rel(ctx.target.path)
		ok_target = df_path_suffix(rel) in IssueCommentScanner.SUPPORTED_SUFFIXES and (not rel.casefold().startswith(('\ua616/', '\ua66e/', '.git/')))
		# 2026-12-26 "Enforce strict method issue-comment placement and 20-SLOC test limit": https://github.com/dmitry-ai/harness/issues/945
		raw_root = str(getattr(ctx.target, 'repo_root', '') or '').strip()
		# 2026-12-29
		# "Exempt upstream Magento core files from CODE-3 and issue-comment style gates":
		# https://github.com/dmitry-ai/harness/issues/1226
		is_up = ok_target and NonPyCodeStyleSpecification.is_upstream_magento_core_file(ctx)
		req_new = ok_target and (not is_up) and bool(raw_root) and RepoGate(raw_root).is_issue_tracked()
		msgs = IssueCommentChecker(rel, ctx.raw_text(), baseline_source=ctx.baseline_text(), require_new_symbol_comment=req_new).check(allow_hunk_author=is_up) if ok_target else []
		return tuple((Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=m) for m in msgs))