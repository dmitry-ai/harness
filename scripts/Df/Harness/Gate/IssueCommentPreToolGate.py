# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
class IssueCommentPreToolGate:
	NAME = 'ISSUE-COMMENT-GATE'
	PRIORITY = 126
	TOOLS = frozenset({'write_file', 'edit_file'})
	# 2026-12-29 "Xref-removal no-comment": https://github.com/dmitry-ai/harness/issues/1211
	# @used-by :meth:`IssueCommentPreToolGate.check()`
	def __eval_resolved(self, resolved: tuple, name: str, args: dict, meta: tuple[dict, bool]) -> str | None:
		from Df.Harness.Gate.IssueCommentChecker import IssueCommentChecker
		from Df.Harness.Gate.NonPyCodeStyleSpecification import NonPyCodeStyleSpecification
		from Df.Harness.Git.RepoGate import RepoGate
		from Df.Harness.Tdd.Enforcement import Enforcement
		repo_root, target, rel = resolved
		pl, extra_only = meta
		_, new_text, _, _ = Enforcement.compute_edited_content(name, args, target)
		r = None
		if None is not new_text:
			base = self.__resolve_baseline(repo_root, target, rel)
			# 2026-12-29
			# "Exempt upstream Magento core files from CODE-3 and issue-comment style gates":
			# https://github.com/dmitry-ai/harness/issues/1226
			is_up = NonPyCodeStyleSpecification.is_upstream_magento_core_path(repo_root, rel)
			req_new = None is not repo_root and (not is_up) and RepoGate(repo_root).is_issue_tracked()
			errs = [] if extra_only else IssueCommentChecker(rel, new_text, baseline_source=base, require_new_symbol_comment=req_new).check(allow_hunk_author=is_up)
			aids = frozenset({'code3.xref_removal_no_comment'}) if extra_only else None
			errs.extend(self.__check_style_aspects(rel, new_text, base, {'aspect_ids': aids, 'payload': pl, 'repo_root': repo_root, 'target': target, 'tool': name}))
			r = '; '.join(errs[:3]) if errs else None
		return r
	# @used-by :func:`agent_tools.gates.issue_comment.check()`
	# @used-by :func:`agent_tools.issue_comment_gate.evaluate_pre_tool_use_issue_comment()`
	# @used-by tests/121–140/126.py::T126::t5
	# @used-by tests/1–20/3.py::T3::t6
	# @used-by tests/81–100/83.py::T83::t14
	# @used-by tests/81–100/83.py::T83::t15
	# @used-by tests/81–100/83.py::T83::t6
	def check(self, name: str, args: dict, payload: dict | None=None) -> str | None:
		r = None
		if name in ('write_file', 'edit_file'):
			from Df.Harness.Gate.IssueCommentScanner import IssueCommentScanner
			pl = payload or {}
			resolved = IssueCommentScanner.resolve_target(args, pl)
			# 2026-12-29 "Xref-removal no-comment": https://github.com/dmitry-ai/harness/issues/1211
			extra_only = None is resolved
			resolved = self.__resolve_extra_target(args, pl) if extra_only else resolved
			if None is not resolved:
				r = self.__eval_resolved(resolved, name, args, (pl, extra_only))
		return r
	# 2026-12-27 "Comment wrap and continuity": https://github.com/dmitry-ai/harness/issues/1059
	# @used-by :meth:`IssueCommentPreToolGate.__eval_resolved()`
	@staticmethod
	def __check_style_aspects(rel: str, new_text: str, base: str | None, ctx_meta: dict) -> list[str]:
		from Df.Harness.Aspect.AspectCatalog import AspectCatalog
		from Df.Harness.Aspect.GateEngine import GateEngine
		from Df.Harness.Aspect.Stage import Stage
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		pol = StageAdapter.resolve_policy_for_pre_tool(ctx_meta['payload'], target_path=str(ctx_meta['target']))
		pre_pl = {'cwd': str(ctx_meta['repo_root'] or ''), 'toolCall': {'name': ctx_meta['tool'], 'args': {'Path': rel}}}
		tgt, ctx = StageAdapter.for_pre_tool(pre_pl, raw_text=new_text, baseline_text=base, surface='code_file', allow_disk_baseline=False, policy=pol)
		# 2026-12-29 "Xref-removal no-comment": https://github.com/dmitry-ai/harness/issues/1211
		aids = ctx_meta.get('aspect_ids') or AspectCatalog.ISSUE_COMMENT_STYLE_ASPECT_IDS
		res = GateEngine(AspectCatalog.sub_registry(aids)).evaluate(Stage.PRE_TOOL, tgt, ctx)
		return [v.message for v in res['violations']]
	# 2026-12-27 "Comment wrap and continuity": https://github.com/dmitry-ai/harness/issues/1059
	# @used-by :meth:`IssueCommentPreToolGate.__eval_resolved()`
	@staticmethod
	def __resolve_baseline(repo_root, target, rel: str) -> str | None:
		from Df.Harness.Tdd.Enforcement import Enforcement
		if None is not repo_root:
			r = Enforcement.git_head_text(repo_root, rel)
		else:
			r = target.read_text(encoding='utf-8', errors='replace') if target.is_file() else None
		return r
	# 2026-12-29 "Xref-removal no-comment": https://github.com/dmitry-ai/harness/issues/1211
	# @used-by :meth:`IssueCommentPreToolGate.check()`
	@staticmethod
	def __resolve_extra_target(args: dict, payload: dict):
		from pathlib import Path
		from Df.Core.lib.git import df_git_root
		from Df.Harness.Aspect.Checks.Code3XrefRemovalNoCommentCheck import Code3XrefRemovalNoCommentCheck
		from agent_tools.shell_audit import normalize_host_path
		raw_p = str(args.get('Path') or '').strip()
		r = None
		if raw_p:
			cwd_raw = str(payload.get('cwd') or '').strip()
			cand = normalize_host_path(raw_p)
			target = cand.resolve() if cand.is_absolute() else ((Path(cwd_raw).resolve() / cand).resolve() if cwd_raw else cand.resolve())
			repo = df_git_root(target.parent)
			rel = target.relative_to(repo).as_posix() if None is not repo and target.is_relative_to(repo) else target.name
			if Code3XrefRemovalNoCommentCheck.is_target_rel(rel):
				r = (repo, target, rel)
		return r
