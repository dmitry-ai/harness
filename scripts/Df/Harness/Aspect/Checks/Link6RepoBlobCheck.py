# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Implement Wave 1 DOC-4/LINK-6/VERIFY-1 atomic checks and AspectCatalog": https://github.com/dmitry-ai/harness/issues/854
from __future__ import annotations
from pathlib import Path
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.lib import hook_markdown_ops
import re
class Link6RepoBlobCheck:
	ASPECT_ID = 'link6.repo_blob'
	RULE_REF = 'LINK-6'
	# 2026-12-23 "Route MarkdownSlopGate through GateEngine and shared DOC-4 scan context": https://github.com/dmitry-ai/harness/issues/858
	# @used-by :meth:`Link6RepoBlobCheck.__collect_issues()`
	@staticmethod
	def __collect_file_issues(raw_path: str, text: str, exp_root: object) -> list[str]:
		p_obj, norm_p = (Path(raw_path), raw_path.replace('\\', '/').lower())
		skip = hook_markdown_ops.dfh_is_request_journal_file(norm_p) or hook_markdown_ops.dfh_is_scratch_draft_file(norm_p) or '/source/' in norm_p or 'source.md' == p_obj.name.lower()
		if skip:
			r: list[str] = []
		else:
			from Df.Harness.Gate.RepoLinkGate import RepoLinkGate
			from Df.Harness.Gate.RepoLinkResolver import RepoLinkResolver
			if RepoLinkResolver.is_skipped_doc(p_obj):
				r = []
			else:
				proj_root = Path(str(exp_root)).resolve() if exp_root else hook_markdown_ops.dfh_infer_project_root(p_obj)
				r = RepoLinkGate.check_file(p_obj, text, repo_root=proj_root)
		return r
	# 2026-12-23 "Route MarkdownSlopGate through GateEngine and shared DOC-4 scan context": https://github.com/dmitry-ai/harness/issues/858
	# 2026-12-23 "Unify composite answer envelopes and completion checks on GateEngine": https://github.com/dmitry-ai/harness/issues/860
	# @used-by :meth:`Link6RepoBlobCheck.evaluate()`
	@staticmethod
	def __collect_issues(ctx: StageContext, text: str) -> list[str]:
		exp_root = ctx.extra.get('project_root')
		if Stage.ANSWER_PREPARE == ctx.stage and ctx.target.surface in ('chat_reply', 'plan_artifact'):
			from Df.Harness.Gate.RepoLinkGate import RepoLinkGate
			raw_root = exp_root or ctx.target.repo_root
			r = RepoLinkGate.check_chat(text, root=Path(str(raw_root)).resolve() if raw_root else None)
		elif not ctx.target.path:
			r = []
		else:
			r = Link6RepoBlobCheck.__collect_file_issues(ctx.target.path, text, exp_root)
		return r
	# 2026-12-23 "Route MarkdownSlopGate through GateEngine and shared DOC-4 scan context": https://github.com/dmitry-ai/harness/issues/858
	# @used-by :meth:`test_markdown_slop_gate_engine.MarkdownSlopGateEngineTests.test_03_scratch_drafts_skip_root_scan_and_stateless_payloads_skip_policy_disk_io()`
	# @used-by :meth:`test_markdown_slop_gate_engine.MarkdownSlopGateEngineTests.test_05_r1_fixes_transcript_path_session_id_link6_regex_and_doc4_ratchet_parity()`
	# @used-by :meth:`test_wave1_aspect_checks.Wave1AspectChecksTests.test_03_link6_and_verify1_atomic_checks_honor_surface_and_scratch_exclusions()`
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		text = ctx.raw_text()
		issues = self.__collect_issues(ctx, text) if text else []
		return tuple((Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=msg, fingerprint=f"{self.ASPECT_ID}:{re.sub(r'\bline\s+\d+\b', 'line', msg, flags=re.I)}") for msg in issues))
