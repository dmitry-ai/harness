# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-30
# "Add bidirectional --related cross-repo issue linking and closure verification":
# https://github.com/dmitry-ai/harness/issues/1403
from __future__ import annotations
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from typing import Any
from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
from Df.Harness.Issue.SessionDetector import SessionDetector
from Df.Harness.Issue.TurnScopeResolver import TurnScopeResolver
from Df.Harness.lib.grounding_md import dfh_mask_fenced_lines
from Df.Harness.lib.issue import dfh_parse_csv_args
from Df.Harness.lib.shell import dfh_extract_issue_urls, dfh_parse_issue_url
import json
import re
_ACTIVE_LINKAGE: ContextVar[tuple[str | None, tuple[str, ...], bool] | None] = ContextVar('cross_repo_linkage_scope', default=None)
# 2026-12-30
# "Add bidirectional --related cross-repo issue linking and closure verification":
# https://github.com/dmitry-ai/harness/issues/1403
class CrossRepoIssueLinkageSpecification:
	__ISSUE_URL_RE = re.compile(r'^https://github\.com/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)/issues/(\d+)/?$')
	__MUTATED_ACTIONS = frozenset({'close', 'create', 'edit'})
	__RELATED_HDR_RE = re.compile(r'(?i)^Related:[ \t]*$')
	# 2026-12-30
	# "Add bidirectional --related cross-repo issue linking and closure verification":
	# https://github.com/dmitry-ai/harness/issues/1403
	# @used-by :meth:`CrossRepoIssueLinkageSpecification.verify_close_linkage()`
	@staticmethod
	def active_linkage() -> tuple[str | None, tuple[str, ...], bool]:
		scoped = _ACTIVE_LINKAGE.get()
		return scoped if None is not scoped else (None, (), False)
	# 2026-12-30
	# "Add bidirectional --related cross-repo issue linking and closure verification":
	# https://github.com/dmitry-ai/harness/issues/1403
	# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.audit()`
	# @used-by tests/181–200/193.py::T193::t4
	@classmethod
	def audit_turn(cls, root: Path, turn_issues: Mapping[str, dict[str, Any]], candidate_repos: Sequence[Path], workspace: EvidenceWorkspace) -> list[str]:
		return cls.__audit_turn_with_pending(root, turn_issues, {'candidate_repos': candidate_repos, 'workspace': workspace})
	# 2026-12-30
	# "Add bidirectional --related cross-repo issue linking and closure verification":
	# https://github.com/dmitry-ai/harness/issues/1403
	# @used-by :meth:`CrossRepoIssueLinkageSpecification.__load_link_graph()`
	# @used-by :meth:`CrossRepoIssueLinkageSpecification.merge_related_block()`
	# @used-by :meth:`Df.Harness.Issue.CrossRepoLinkSynchronizer.CrossRepoLinkSynchronizer.__patch_and_verify()`
	# @used-by tests/181–200/193.py::T193::t1
	# @used-by tests/181–200/193.py::T193::t6
	@staticmethod
	def extract_related_urls(body: str) -> set[str]:
		unfenced = '\n'.join((raw for _, raw, fenced in dfh_mask_fenced_lines(body or '') if not fenced))
		out: set[str] = set()
		for u in dfh_extract_issue_urls(unfenced):
			parsed = dfh_parse_issue_url(u)
			if None is not parsed:
				out.add(f'https://github.com/{parsed[0]}/issues/{parsed[1]}')
		return out
	# 2026-12-30
	# "Add bidirectional --related cross-repo issue linking and closure verification":
	# https://github.com/dmitry-ai/harness/issues/1403
	# @used-by :meth:`CrossRepoIssueLinkageSpecification.prepare_body()`
	# @used-by :meth:`Df.Harness.Issue.CrossRepoLinkSynchronizer.CrossRepoLinkSynchronizer.__patch_and_verify()`
	# @used-by :meth:`Df.Harness.Issue.CrossRepoLinkSynchronizer.CrossRepoLinkSynchronizer.prepare_edit_related()`
	# @used-by tests/181–200/193.py::T193::t1
	# @used-by tests/181–200/193.py::T193::t6
	@classmethod
	def merge_related_block(cls, body: str, urls: Sequence[str]) -> str:
		existing = {u.lower() for u in cls.extract_related_urls(body)}
		missing = [u for u in urls if u.lower() not in existing]
		if not missing:
			r = body
		else:
			bullets = [f'- {u}  ' for u in missing]
			hdr_idx = cls.__find_related_header_line(body)
			if None is not hdr_idx:
				r = cls.__insert_into_related(body, hdr_idx, bullets)
			else:
				base = body.rstrip()
				sep = '\n\n' if base else ''
				r = f"{base}{sep}Related:  \n" + '\n'.join(bullets)
		return r
	# 2026-12-30
	# "Add bidirectional --related cross-repo issue linking and closure verification":
	# https://github.com/dmitry-ai/harness/issues/1403
	# @used-by :meth:`CrossRepoIssueLinkageSpecification.prepare_body()`
	# @used-by :meth:`Df.Harness.Issue.CrossRepoLinkSynchronizer.CrossRepoLinkSynchronizer.apply_related_only()`
	# @used-by :meth:`Df.Harness.Issue.Service.Service.cmd_close()`
	# @used-by tests/181–200/193.py::T193::t1
	@classmethod
	def parse_related_args(cls, raw: Any, *, self_url: str | None=None) -> list[str]:
		norm_self = (self_url or '').strip().rstrip('/').lower()
		out, seen = ([], set())
		for item in dfh_parse_csv_args(raw):
			m = cls.__ISSUE_URL_RE.match(item)
			if None is m:
				raise ValueError(f'Invalid --related issue URL (expected https://github.com/<owner>/<repo>/issues/<N>): {item}')
			canon = f'https://github.com/{m.group(1)}/issues/{int(m.group(2))}'
			low = canon.lower()
			if norm_self and low == norm_self:
				raise ValueError(f'Issue cannot reference itself in --related: {canon}')
			if low not in seen:
				seen.add(low)
				out.append(canon)
		return out
	# 2026-12-30
	# "Add bidirectional --related cross-repo issue linking and closure verification":
	# https://github.com/dmitry-ai/harness/issues/1403
	# @used-by :meth:`Df.Harness.Issue.Service.Service.__execute_create()`
	# @used-by :meth:`Df.Harness.Issue.Service.Service.cmd_edit()`
	@classmethod
	def prepare_body(cls, raw_related: Any, body: str | None, *, self_url: str | None=None) -> tuple[str | None, list[str]]:
		rel_urls = cls.parse_related_args(raw_related, self_url=self_url)
		new_body = cls.merge_related_block(body, rel_urls) if rel_urls and None is not body else body
		return (new_body, rel_urls)
	# 2026-12-30
	# "Add bidirectional --related cross-repo issue linking and closure verification":
	# https://github.com/dmitry-ai/harness/issues/1403
	# @used-by :meth:`Df.Harness.Git.IssueCloseVerifier.IssueCloseVerifier.scoped_linkage()`
	@staticmethod
	@contextmanager
	def scoped_linkage(conversation_id: str | None=None, pending_related: Sequence[str]=(), *, skip: bool=False) -> Iterator[None]:
		tok = _ACTIVE_LINKAGE.set((conversation_id, tuple(pending_related), bool(skip)))
		try:
			yield
		finally:
			_ACTIVE_LINKAGE.reset(tok)
	# 2026-12-30
	# "Add bidirectional --related cross-repo issue linking and closure verification":
	# https://github.com/dmitry-ai/harness/issues/1403
	# @used-by :meth:`Df.Harness.Git.IssueCloseVerifier.IssueCloseVerifier.__verify_cross_repo_linkage()`
	# @used-by tests/181–200/193.py::T193::t5
	# @used-by tests/181–200/193.py::T193::t8
	@classmethod
	def verify_close_linkage(cls, repo: str, number: int, project_root: str | Path | None, candidate_repos: Sequence[Path]) -> str | None:
		cid, pend, skip = cls.active_linkage()
		r = None
		if not skip:
			roots, tdirs = cls.__resolve_turns_dirs(project_root, candidate_repos)
			turn_issues = cls.__load_scoped_turn_issues(tdirs, cid)
			if turn_issues:
				eff_root = roots[0] if roots else Path.cwd().resolve()
				url = f'https://github.com/{repo}/issues/{int(number)}'
				key = next((k for k in turn_issues if k.lower() == url.lower()), url)
				prev = dict(turn_issues.get(key) or {})
				acts = list(prev.get('actions') or ())
				if 'close' not in acts:
					acts.append('close')
				turn_issues[key] = {**prev, 'actions': acts, 'last_action': 'close', 'number': int(number), 'repo': repo, 'state': str(prev.get('state') or 'open')}
				errs = cls.__audit_turn_with_pending(eff_root, turn_issues, {'candidate_repos': candidate_repos, 'pending_links': cls.__build_pending_links(url, pend), 'workspace': EvidenceWorkspace()})
				r = errs[0] if errs else None
		return r
	# 2026-12-30
	# "Add bidirectional --related cross-repo issue linking and closure verification":
	# https://github.com/dmitry-ai/harness/issues/1403
	# @used-by :meth:`CrossRepoIssueLinkageSpecification.audit_turn()`
	# @used-by :meth:`CrossRepoIssueLinkageSpecification.verify_close_linkage()`
	@classmethod
	def __audit_turn_with_pending(cls, root: Path, turn_issues: Mapping[str, dict[str, Any]], ctx: Mapping[str, Any]) -> list[str]:
		by_repo = cls.__group_mutated_by_repo(turn_issues)
		repos, errs = (sorted(by_repo), [])
		if 2 <= len(repos):
			links = cls.__load_link_graph(root, by_repo, ctx)
			for i, r1 in enumerate(repos):
				for r2 in repos[i + 1:]:
					if not cls.__repos_mutually_linked(by_repo[r1], by_repo[r2], links):
						errs.append(f"EXEC-5 cross-repo linkage violation: turn mutated issues in '{r1}' ({by_repo[r1][0]}) and '{r2}' ({by_repo[r2][0]}) without mutual cross-repo URL links; run df_github_issue.py edit --related to link both issues")
		return errs
	# 2026-12-30
	# "Add bidirectional --related cross-repo issue linking and closure verification":
	# https://github.com/dmitry-ai/harness/issues/1403
	# @used-by :meth:`CrossRepoIssueLinkageSpecification.verify_close_linkage()`
	@staticmethod
	def __build_pending_links(src_url: str, pending_related: Sequence[str]) -> dict[str, set[str]]:
		out: dict[str, set[str]] = {}
		src_low = src_url.strip().rstrip('/').lower()
		for rel in pending_related:
			rel_low = str(rel or '').strip().rstrip('/').lower()
			if rel_low and rel_low != src_low:
				out.setdefault(src_low, set()).add(rel_low)
				out.setdefault(rel_low, set()).add(src_low)
		return out
	# 2026-12-30
	# "Add bidirectional --related cross-repo issue linking and closure verification":
	# https://github.com/dmitry-ai/harness/issues/1403
	# @used-by :meth:`CrossRepoIssueLinkageSpecification.__load_scoped_turn_issues()`
	@staticmethod
	def __collect_open_turns(tdirs: Sequence[Path]) -> list[tuple[Path, str, str]]:
		open_files, seen = ([], set())
		for tdir in tdirs:
			for item in EvidenceWorkspace.scan_open_turn_files(tdir):
				key = item[0].resolve()
				if key not in seen:
					seen.add(key)
					open_files.append(item)
		return open_files
	# 2026-12-30
	# "Add bidirectional --related cross-repo issue linking and closure verification":
	# https://github.com/dmitry-ai/harness/issues/1403
	# @used-by :meth:`CrossRepoIssueLinkageSpecification.merge_related_block()`
	@classmethod
	def __find_related_header_line(cls, body: str) -> int | None:
		r: int | None = None
		for idx, raw, fenced in dfh_mask_fenced_lines(body or ''):
			if (not fenced) and None is not cls.__RELATED_HDR_RE.match(raw):
				r = idx - 1
				break
		return r
	# 2026-12-30
	# "Add bidirectional --related cross-repo issue linking and closure verification":
	# https://github.com/dmitry-ai/harness/issues/1403
	# @used-by :meth:`CrossRepoIssueLinkageSpecification.__audit_turn_with_pending()`
	@classmethod
	def __group_mutated_by_repo(cls, turn_issues: Mapping[str, dict[str, Any]]) -> dict[str, list[str]]:
		by_repo: dict[str, list[str]] = {}
		for url, info in sorted(turn_issues.items()):
			acts = set(info.get('actions') or ()) | ({info.get('last_action')} if info.get('last_action') else set())
			reason = str(info.get('state_reason') or '').strip().lower()
			if bool(acts & cls.__MUTATED_ACTIONS) and 'not_planned' != reason:
				repo = str(info.get('repo') or '').strip().lower()
				if repo:
					by_repo.setdefault(repo, []).append(url)
		return by_repo
	# 2026-12-30
	# "Add bidirectional --related cross-repo issue linking and closure verification":
	# https://github.com/dmitry-ai/harness/issues/1403
	# @used-by :meth:`CrossRepoIssueLinkageSpecification.merge_related_block()`
	@staticmethod
	def __insert_into_related(body: str, hdr_idx: int, bullets: list[str]) -> str:
		lines = body.splitlines(keepends=True)
		idx = hdr_idx + 1
		if idx < len(lines) and '' == lines[idx].strip():
			idx += 1
		while idx < len(lines) and lines[idx].lstrip().startswith('- '):
			idx += 1
		prefix, suffix = (''.join(lines[:idx]), ''.join(lines[idx:]))
		nl = '' if (not prefix) or prefix.endswith('\n') else '\n'
		return prefix + nl + '\n'.join(bullets) + ('\n' if suffix else '') + suffix
	# 2026-12-30
	# "Add bidirectional --related cross-repo issue linking and closure verification":
	# https://github.com/dmitry-ai/harness/issues/1403
	# @used-by :meth:`CrossRepoIssueLinkageSpecification.__audit_turn_with_pending()`
	@classmethod
	def __load_link_graph(cls, root: Path, by_repo: Mapping[str, list[str]], ctx: Mapping[str, Any]) -> dict[str, set[str]]:
		ws, cands = (ctx.get('workspace') or EvidenceWorkspace(), ctx.get('candidate_repos') or ())
		pending, links = (ctx.get('pending_links') or {}, {})
		for urls in by_repo.values():
			for url in urls:
				parsed, body = (dfh_parse_issue_url(url), '')
				if None is not parsed:
					for p in ws.evidence_issue_files(root, parsed[0], f'issue-{parsed[1]}.json', cands)[:1]:
						try:
							data = json.loads(p.read_text(encoding='utf-8'))
							iss = data.get('issue') if isinstance(data, dict) and isinstance(data.get('issue'), dict) else data
							body = str((iss or {}).get('body') or '')
						except (OSError, ValueError):
							body = ''
				low = url.lower()
				links[low] = {u.lower() for u in cls.extract_related_urls(body)} | set(pending.get(low) or ())
		return links
	# 2026-12-30
	# "Add bidirectional --related cross-repo issue linking and closure verification":
	# https://github.com/dmitry-ai/harness/issues/1403
	# @used-by :meth:`CrossRepoIssueLinkageSpecification.verify_close_linkage()`
	@classmethod
	def __load_scoped_turn_issues(cls, tdirs: Sequence[Path], conversation_id: str | None) -> dict[str, dict[str, Any]]:
		open_files, out = (cls.__collect_open_turns(tdirs), {})
		if open_files:
			active_plat, active_cid = SessionDetector(conversation_id=conversation_id).detect()
			targets, _, _ = TurnScopeResolver(open_files, active_plat, active_cid).select()
			for tf in targets:
				try:
					data = json.loads(tf.read_text(encoding='utf-8'))
				except (OSError, ValueError):
					continue
				gh = data.get('github_issues') if isinstance(data, dict) else None
				if isinstance(gh, dict):
					out.update({k: v for k, v in gh.items() if isinstance(v, dict)})
		return out
	# 2026-12-30
	# "Add bidirectional --related cross-repo issue linking and closure verification":
	# https://github.com/dmitry-ai/harness/issues/1403
	# @used-by :meth:`CrossRepoIssueLinkageSpecification.__audit_turn_with_pending()`
	@staticmethod
	def __repos_mutually_linked(urls1: Sequence[str], urls2: Sequence[str], links: Mapping[str, set[str]]) -> bool:
		r = False
		for u1 in urls1:
			l1 = links.get(u1.lower(), set())
			for u2 in urls2:
				if u2.lower() in l1 and u1.lower() in links.get(u2.lower(), set()):
					r = True
					break
			if r:
				break
		return r
	# 2026-12-30
	# "Add bidirectional --related cross-repo issue linking and closure verification":
	# https://github.com/dmitry-ai/harness/issues/1403
	# @used-by :meth:`CrossRepoIssueLinkageSpecification.verify_close_linkage()`
	@staticmethod
	def __resolve_turns_dirs(project_root: str | Path | None, candidate_repos: Sequence[Path]) -> tuple[list[Path], list[Path]]:
		raw_roots = [Path(project_root).resolve()] if None is not project_root else list(dict.fromkeys((p for c in candidate_repos for p in (Path(c).resolve(), Path(c).resolve().parent))))
		tdirs: list[Path] = []
		for rt in raw_roots:
			tgt = EvidenceWorkspace.issue_target_for_path(rt)
			cands = [tgt[1].resolve()] if None is not tgt else []
			cands.extend(((rt / '_/ꘖ/data/turns').resolve(), (rt / 'ꘖ/data/turns').resolve()))
			for td in cands:
				if td.is_dir() and td not in tdirs:
					tdirs.append(td)
		return (raw_roots, tdirs)