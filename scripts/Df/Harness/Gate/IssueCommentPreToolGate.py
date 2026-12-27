# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
class IssueCommentPreToolGate:
	NAME = 'ISSUE-COMMENT-GATE'
	PRIORITY = 126
	TOOLS = frozenset({'write_file', 'edit_file'})
	# 2026-12-27 "Comment wrap and continuity": https://github.com/dmitry-ai/harness/issues/1059
	# @used-by :meth:`IssueCommentPreToolGate.check()`
	@staticmethod
	def __check_style_aspects(rel: str, new_text: str, base: str | None, ctx_meta: dict) -> list[str]:
		from Df.Harness.Aspect.AspectCatalog import AspectCatalog
		from Df.Harness.Aspect.GateEngine import GateEngine
		from Df.Harness.Aspect.Stage import Stage
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		pol = StageAdapter.resolve_policy_for_pre_tool(ctx_meta['payload'], target_path=str(ctx_meta['target']))
		pre_pl = {'cwd': str(ctx_meta['repo_root'] or ''), 'toolCall': {'name': ctx_meta['tool'], 'args': {'Path': rel}}}
		tgt, ctx = StageAdapter.for_pre_tool(pre_pl, raw_text=new_text, baseline_text=base, surface='code_file', allow_disk_baseline=False, policy=pol)
		res = GateEngine(AspectCatalog.sub_registry(AspectCatalog.ISSUE_COMMENT_STYLE_ASPECT_IDS)).evaluate(Stage.PRE_TOOL, tgt, ctx)
		return [v.message for v in res['violations']]
	# 2026-12-27 "Comment wrap and continuity": https://github.com/dmitry-ai/harness/issues/1059
	# @used-by :meth:`IssueCommentPreToolGate.check()`
	@staticmethod
	def __resolve_baseline(repo_root, target, rel: str) -> str | None:
		from Df.Harness.Tdd.Enforcement import Enforcement
		if None is not repo_root:
			r = Enforcement.git_head_text(repo_root, rel)
		else:
			r = target.read_text(encoding='utf-8', errors='replace') if target.is_file() else None
		return r
	# @used-by :func:`agent_tools.gates.issue_comment.check()`
	# @used-by :func:`agent_tools.issue_comment_gate.evaluate_pre_tool_use_issue_comment()`
	# @used-by tests/1–20/3.py::T3::t6
	# @used-by tests/81–100/83.py::T83::t6
	def check(self, name: str, args: dict, payload: dict | None=None) -> str | None:
		r = None
		if name in ('write_file', 'edit_file'):
			from Df.Harness.Gate.IssueCommentChecker import IssueCommentChecker
			from Df.Harness.Gate.IssueCommentScanner import IssueCommentScanner
			# 2026-12-26 "Enforce strict method issue-comment placement and 20-SLOC test limit": https://github.com/dmitry-ai/harness/issues/945
			from Df.Harness.Git.RepoGate import RepoGate
			from Df.Harness.Tdd.Enforcement import Enforcement
			pl = payload or {}
			resolved = IssueCommentScanner.resolve_target(args, pl)
			if None is not resolved:
				repo_root, target, rel = resolved
				_, new_text, _, _ = Enforcement.compute_edited_content(name, args, target)
				if None is not new_text:
					# 2026-12-27 "Comment wrap and continuity": https://github.com/dmitry-ai/harness/issues/1059
					base = self.__resolve_baseline(repo_root, target, rel)
					# 2026-12-26 "Enforce strict method issue-comment placement and 20-SLOC test limit": https://github.com/dmitry-ai/harness/issues/945
					req_new = None is not repo_root and RepoGate(repo_root).is_issue_tracked()
					errs = IssueCommentChecker(rel, new_text, baseline_source=base, require_new_symbol_comment=req_new).check()
					errs.extend(self.__check_style_aspects(rel, new_text, base, {'payload': pl, 'repo_root': repo_root, 'target': target, 'tool': name}))
					r = '; '.join(errs[:3]) if errs else None
		return r
