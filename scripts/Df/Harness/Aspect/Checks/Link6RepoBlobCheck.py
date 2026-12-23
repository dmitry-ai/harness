# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Implement Wave 1 DOC-4/LINK-6/VERIFY-1 atomic checks and AspectCatalog": https://github.com/dmitry-ai/harness/issues/854
from __future__ import annotations
from pathlib import Path
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.Gate.RepoLinkGate import RepoLinkGate
from Df.Harness.Gate.RepoLinkResolver import RepoLinkResolver
from Df.Harness.lib.hook_markdown_ops import dfh_infer_project_root, dfh_is_request_journal_file, dfh_is_scratch_draft_file
import re
class Link6RepoBlobCheck:
	ASPECT_ID = 'link6.repo_blob'
	RULE_REF = 'LINK-6'
	# @used-by :meth:`Link6RepoBlobCheck.evaluate()`
	@staticmethod
	def __collect_issues(ctx: StageContext, text: str) -> list[str]:
		exp_root = ctx.extra.get('project_root')
		if Stage.ANSWER_PREPARE == ctx.stage and 'chat_reply' == ctx.target.surface:
			raw_root = exp_root or ctx.target.repo_root
			r = RepoLinkGate.check_chat(text, root=Path(str(raw_root)).resolve() if raw_root else None)
		elif not ctx.target.path:
			r = []
		else:
			p_obj, norm_p = (Path(ctx.target.path), ctx.target.path.replace('\\', '/').lower())
			skip = dfh_is_request_journal_file(norm_p) or dfh_is_scratch_draft_file(norm_p) or '/source/' in norm_p or 'source.md' == p_obj.name.lower() or RepoLinkResolver.is_skipped_doc(p_obj)
			proj_root = Path(str(exp_root)).resolve() if exp_root else dfh_infer_project_root(p_obj)
			r = [] if skip else RepoLinkGate.check_file(p_obj, text, repo_root=proj_root)
		return r
	# @used-by :meth:`test_wave1_aspect_checks.Wave1AspectChecksTests.test_03_link6_and_verify1_atomic_checks_honor_surface_and_scratch_exclusions()`
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		text = ctx.raw_text()
		issues = self.__collect_issues(ctx, text) if text else []
		return tuple((Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=msg, fingerprint=f"{self.ASPECT_ID}:{re.sub(r'line\\s+\\d+', 'line', msg, flags=re.I)}") for msg in issues))
