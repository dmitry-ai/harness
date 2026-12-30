# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from Df.Harness.Grounding.LocalSourceAuditor import LocalSourceAuditor
from Df.Harness.Issue.RepoLocator import RepoLocator, V2_CODE_RELS
from Df.Harness.lib.grounding import RELATIONAL_MOD_RE, dfh_read_only_grounding
import json
_SIGNAL_TOKENS = ('](', 'http://', 'https://', 'file://', '=', '≈', '≅')
# 2026-12-29
# "Unify pre-flight and post-flight issue body grounding in IssueEvidenceGrounder":
# https://github.com/dmitry-ai/harness/issues/1279
class IssueEvidenceGrounder:
	# 2026-12-29
	# "Unify pre-flight and post-flight issue body grounding in IssueEvidenceGrounder":
	# https://github.com/dmitry-ai/harness/issues/1279
	# @used-by :meth:`IssueEvidenceGrounder.audit_saved_comments()`
	@classmethod
	def __audit_saved_comment_file(cls, auditor: Any, issue_url: str, ctx: Mapping[str, Any], cp: Path) -> None:
		try:
			raw = json.loads(cp.read_text(encoding='utf-8'))
		except (OSError, ValueError):
			raw = None
		c_body = str(raw['body']) if isinstance(raw, dict) and raw.get('body') else ''
		if c_body:
			cid, slug = (ctx['cid'], ctx['slug'])
			for err in auditor.linter.lint(c_body, is_title=False, container_text=ctx.get('container_text'), check_structure_policy=False):
				auditor.violations.append(f"GitHub comment {issue_url}#issuecomment-{cid} lint error ({err.get('code')}): {err.get('message')}")
			for g_err in cls.ground_text(c_body, slug, {'auditor_cls': getattr(auditor, 'ground_auditor_cls', None), 'project_root': auditor.root}):
				auditor.violations.append(f'GitHub comment {issue_url}#issuecomment-{cid} grounding error: {g_err}')
	# 2026-12-29
	# "Unify pre-flight and post-flight issue body grounding in IssueEvidenceGrounder":
	# https://github.com/dmitry-ai/harness/issues/1279
	# @used-by :meth:`IssueEvidenceGrounder.__lint_saved_issue()`
	@classmethod
	def __check_saved_parent(cls, auditor: Any, issue_url: str, info: Mapping[str, Any], ctx: Mapping[str, Any]) -> int | None:
		slug, num = (ctx['slug'], ctx['num'])
		pnum = cls.extract_saved_parent(auditor.linter, info, ctx['iss_obj'], slug)
		if isinstance(pnum, int) and pnum != num and (not auditor.workspace.evidence_issue_files(auditor.root, slug, f'issue-{pnum}.json', auditor.candidate_repos)):
			auditor.violations.append(f'GitHub child issue {issue_url} references parent #{pnum}, which is missing saved API read-back Evidence JSON (issue-{pnum}.json)')
		return pnum
	# 2026-12-29
	# "Unify pre-flight and post-flight issue body grounding in IssueEvidenceGrounder":
	# https://github.com/dmitry-ai/harness/issues/1279
	# @used-by :meth:`IssueEvidenceGrounder.__find_fast_repo()`
	@staticmethod
	def __fast_repo_bases(ctx: Mapping[str, Any]) -> list[Path]:
		bases: list[Path] = []
		raw_rr = ctx.get('repo_root')
		if None is not raw_rr and str(raw_rr).strip():
			bases.append(Path(str(raw_rr)).resolve())
		for item in ctx.get('source_files') or ():
			p = Path(str(item[0] if isinstance(item, tuple) and item else item)).resolve()
			bases.extend((p if p.is_dir() else p.parent, *p.parents[:4]))
		if not bases:
			cwd = Path.cwd().resolve()
			bases.extend((cwd, *cwd.parents[:4]))
		return list(dict.fromkeys(bases))
	# 2026-12-29
	# "Unify pre-flight and post-flight issue body grounding in IssueEvidenceGrounder":
	# https://github.com/dmitry-ai/harness/issues/1279
	# @used-by :meth:`IssueEvidenceGrounder.__resolve_repo_or_cwd()`
	@classmethod
	def __find_fast_repo(cls, repo: str, ctx: Mapping[str, Any]) -> Path | None:
		r: Path | None = None
		for base in cls.__fast_repo_bases(ctx):
			for cand in (base, base / 'code', *(base / rel for rel in V2_CODE_RELS)):
				if cand.is_dir() and RepoLocator.repo_matches_slug(cand, repo):
					r = cand
					break
			if None is not r:
				break
		return r
	# 2026-12-29
	# "Unify pre-flight and post-flight issue body grounding in IssueEvidenceGrounder":
	# https://github.com/dmitry-ai/harness/issues/1279
	# @used-by :meth:`IssueEvidenceGrounder.ground_text()`
	@staticmethod
	def __has_groundable_signals(ground_root: Path, text: str) -> bool:
		has_corpus = (ground_root / 'ꘖ/KB').is_dir() or (ground_root / 'source').is_dir() or (ground_root / 'source.md').is_file()
		return has_corpus or any((tok in text for tok in _SIGNAL_TOKENS)) or bool(RELATIONAL_MOD_RE.search(text))
	# 2026-12-29
	# "Unify pre-flight and post-flight issue body grounding in IssueEvidenceGrounder":
	# https://github.com/dmitry-ai/harness/issues/1279
	# @used-by :meth:`IssueEvidenceGrounder.audit_saved_issue()`
	@classmethod
	def __lint_saved_issue(cls, auditor: Any, issue_url: str, info: Mapping[str, Any], ctx: Mapping[str, Any]) -> None:
		pnum = cls.__check_saved_parent(auditor, issue_url, info, ctx)
		if ctx['mutated'] and ctx['title']:
			for err in auditor.linter.lint(ctx['title'], is_title=True):
				auditor.violations.append(f"GitHub issue {issue_url} title lint error ({err.get('code')}): {err.get('message')}")
		if ctx['mutated'] and ctx['body']:
			cls.__lint_saved_issue_body(auditor, issue_url, pnum, ctx)
	# 2026-12-29
	# "Unify pre-flight and post-flight issue body grounding in IssueEvidenceGrounder":
	# https://github.com/dmitry-ai/harness/issues/1279
	# @used-by :meth:`IssueEvidenceGrounder.__lint_saved_issue()`
	@classmethod
	def __lint_saved_issue_body(cls, auditor: Any, issue_url: str, pnum: int | None, ctx: Mapping[str, Any]) -> None:
		from Df.Harness.Arch.ReadOnlyTurnSpecification import ReadOnlyTurnSpecification
		slug, num, b_txt = (ctx['slug'], ctx['num'], ctx['body'])
		eff_p = pnum if isinstance(pnum, int) and pnum != num else None
		policy = ReadOnlyTurnSpecification.turn_lint_kwargs(auditor.root, turn=auditor.turn, turn_state=auditor.turn_state) if None is eff_p else {}
		for err in auditor.linter.lint(b_txt, is_title=False, parent_number=eff_p, repo=slug, self_number=num, workspace_root=auditor.root, **policy):
			auditor.violations.append(f"GitHub issue {issue_url} body lint error ({err.get('code')}): {err.get('message')}")
		for g_err in cls.ground_text(b_txt, slug, {'auditor_cls': getattr(auditor, 'ground_auditor_cls', None), 'project_root': auditor.root}):
			auditor.violations.append(f'GitHub issue {issue_url} body grounding error: {g_err}')
	# 2026-12-29
	# "Unify pre-flight and post-flight issue body grounding in IssueEvidenceGrounder":
	# https://github.com/dmitry-ai/harness/issues/1279
	# @used-by :meth:`IssueEvidenceGrounder.audit_saved_issue()`
	@staticmethod
	def __load_saved_issue_obj(path: Path) -> dict[str, Any] | None:
		try:
			data = json.loads(path.read_text(encoding='utf-8'))
		except (OSError, ValueError):
			data = None
		r = data.get('issue') if isinstance(data, dict) and isinstance(data.get('issue'), dict) else data
		return r if isinstance(r, dict) else None
	# 2026-12-29
	# "Unify pre-flight and post-flight issue body grounding in IssueEvidenceGrounder":
	# https://github.com/dmitry-ai/harness/issues/1279
	# @used-by :meth:`IssueEvidenceGrounder.__resolve_repo_or_cwd()`
	@staticmethod
	def __resolve_code_repo_root(code_repo: Path) -> Path:
		fast = next((b for b in (code_repo, code_repo.parent, *code_repo.parents[3:4]) if (b / 'ꘖ').is_dir()), None)
		if None is not fast:
			r = fast
		else:
			try:
				from agent_tools.path_registry import project_paths
				r = project_paths(code_repo).root
			except (OSError, ValueError):
				r = code_repo
		return r
	# 2026-12-29
	# "Unify pre-flight and post-flight issue body grounding in IssueEvidenceGrounder":
	# https://github.com/dmitry-ai/harness/issues/1279
	# @used-by :meth:`IssueEvidenceGrounder.__resolve_repo_or_cwd()`
	@staticmethod
	def __resolve_cwd_root() -> Path:
		try:
			from agent_tools.path_registry import resolve_project_root
			r = resolve_project_root(Path.cwd().resolve())
		except (OSError, ValueError):
			r = Path.cwd().resolve()
		return r
	# 2026-12-29
	# "Unify pre-flight and post-flight issue body grounding in IssueEvidenceGrounder":
	# https://github.com/dmitry-ai/harness/issues/1279
	# @used-by :meth:`IssueEvidenceGrounder.resolve_root()`
	@classmethod
	def __resolve_repo_or_cwd(cls, repo: str | None, ctx: Mapping[str, Any]) -> Path | None:
		if not ctx.get('fallback_cwd'):
			code_repo = cls.__find_fast_repo(repo, ctx) if repo else None
		else:
			locator = ctx['workspace'] if None is not ctx.get('workspace') else RepoLocator()
			code_repo = locator.find_local_code_repo(repo, project_root=ctx.get('project_root'), source_files=ctx.get('source_files'), repo_root=ctx.get('repo_root')) if repo else None
		if None is not code_repo:
			r: Path | None = cls.__resolve_code_repo_root(code_repo)
		else:
			r = cls.__resolve_cwd_root() if ctx.get('fallback_cwd') else None
		return r
	# 2026-12-29
	# "Unify pre-flight and post-flight issue body grounding in IssueEvidenceGrounder":
	# https://github.com/dmitry-ai/harness/issues/1279
	# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.__check_turn_issue_evidence()`
	@classmethod
	def audit_saved_comments(cls, auditor: Any, issue_url: str, info: Mapping[str, Any], container_text: str | None) -> None:
		slug = info['repo']
		for cid in info.get('comment_ids') or ():
			for cp in auditor.workspace.evidence_issue_files(auditor.root, slug, f'comment-{cid}.json', auditor.candidate_repos)[:1]:
				cls.__audit_saved_comment_file(auditor, issue_url, {'cid': cid, 'container_text': container_text, 'slug': slug}, cp)
	# 2026-12-29
	# "Unify pre-flight and post-flight issue body grounding in IssueEvidenceGrounder":
	# https://github.com/dmitry-ai/harness/issues/1279
	# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.__check_turn_issue_evidence()`
	@classmethod
	def audit_saved_issue(cls, auditor: Any, issue_url: str, info: Mapping[str, Any], mutated: bool) -> str | None:
		slug, num = (info['repo'], int(info['number']))
		iss_files = auditor.workspace.evidence_issue_files(auditor.root, slug, f'issue-{num}.json', auditor.candidate_repos)
		if not iss_files and mutated:
			auditor.violations.append(f'GitHub issue {issue_url} is missing saved API read-back Evidence JSON (issue-{num}.json)')
		r: str | None = None
		if iss_files and None is not (iss_obj := cls.__load_saved_issue_obj(iss_files[0])):
			t_txt, b_txt = (str(iss_obj.get('title') or ''), str(iss_obj.get('body') or ''))
			r = f'{t_txt}\n{b_txt}'.strip()
			cls.__lint_saved_issue(auditor, issue_url, info, {'body': b_txt, 'iss_obj': iss_obj, 'mutated': mutated, 'num': num, 'slug': slug, 'title': t_txt})
		return r
	# 2026-12-29
	# "Unify pre-flight and post-flight issue body grounding in IssueEvidenceGrounder":
	# https://github.com/dmitry-ai/harness/issues/1279
	# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.resolve_parent_number()`
	# @used-by :meth:`IssueEvidenceGrounder.__check_saved_parent()`
	@staticmethod
	def extract_saved_parent(linter: Any, info: Mapping[str, Any], iss_obj: Mapping[str, Any], slug: str) -> int | None:
		pnum = info.get('parent_number')
		if not isinstance(pnum, int) or isinstance(pnum, bool):
			raw_p = iss_obj.get('parent_number')
			pnum = raw_p if isinstance(raw_p, int) and (not isinstance(raw_p, bool)) else linter.extract_parent_number(str(iss_obj.get('body') or ''), slug)
		return pnum
	# 2026-12-29
	# "Unify pre-flight and post-flight issue body grounding in IssueEvidenceGrounder":
	# https://github.com/dmitry-ai/harness/issues/1279
	# @used-by :meth:`Df.Harness.Issue.CommentGrounder.CommentGrounder.check_grounding()`
	# @used-by :meth:`IssueEvidenceGrounder.__audit_saved_comment_file()`
	# @used-by :meth:`IssueEvidenceGrounder.__lint_saved_issue_body()`
	# @used-by :meth:`IssueEvidenceGrounder.lint_errors()`
	# @used-by tests/141–160/143.py
	@classmethod
	def ground_text(cls, text: str | None, repo: str | None, ctx: Mapping[str, Any] | None=None) -> list[str]:
		r: list[str] = []
		if isinstance(text, str) and text.strip():
			ground_root = cls.resolve_root(repo, ctx)
			custom_cls = (ctx or {}).get('auditor_cls')
			if None is not ground_root and (None is not custom_cls or cls.__has_groundable_signals(ground_root, text)):
				auditor_cls = custom_cls or LocalSourceAuditor
				with dfh_read_only_grounding():
					r = auditor_cls(ground_root, text, doc_path=None).run()
		return r
	# 2026-12-29
	# "Unify pre-flight and post-flight issue body grounding in IssueEvidenceGrounder":
	# https://github.com/dmitry-ai/harness/issues/1279
	# @used-by :meth:`Df.Harness.Issue.IssueLintRunner.IssueLintRunner.run()`
	# @used-by :meth:`Df.Harness.Issue.Service.Service.__preflight_issue_grounding()`
	# @used-by tests/181–200/193.py
	@classmethod
	def lint_errors(cls, text: str | None, repo: str | None, ctx: Mapping[str, Any] | None=None) -> list[dict[str, str]]:
		return [{'code': 'LOCAL_SOURCE_GROUNDING_FAILED', 'message': f'Issue body grounding error: {err}'} for err in cls.ground_text(text, repo, ctx)]
	# 2026-12-29
	# "Unify pre-flight and post-flight issue body grounding in IssueEvidenceGrounder":
	# https://github.com/dmitry-ai/harness/issues/1279
	# @used-by :meth:`IssueEvidenceGrounder.ground_text()`
	@classmethod
	def resolve_root(cls, repo: str | None, ctx: Mapping[str, Any] | None=None) -> Path | None:
		c = ctx if None is not ctx else {}
		raw_pr = c.get('project_root')
		if None is not raw_pr and str(raw_pr).strip():
			r: Path | None = Path(raw_pr).resolve()
		else:
			r = cls.__resolve_repo_or_cwd(repo, c)
		return r
