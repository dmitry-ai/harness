# 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-14 "Enforce artifact-hash anti-ping-pong and guarded sibling supersession lifecycle": https://github.com/dmitry-ai/harness/issues/733
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
import json
import os
import posixpath
from Df.Harness.Arch.RepoReceiptSpecification import RepoReceiptSpecification
from Df.Harness.lib.issue_turn import dfh_is_temp_path
from Df.Harness.lib.path_template import dfh_is_linked
from Df.Harness.lib.shell import dfh_parse_issue_url
class SiblingSupersessionSpecification:
	# 2026-12-22 "Supersede deleted-worktree code_diff findings on same-issue approved receipts": https://github.com/dmitry-ai/harness/issues/829
	__WORKTREE_MARKER = '/\ua616/data/worktrees/'
	# 2026-12-22 "Supersede deleted-worktree code_diff findings on same-issue approved receipts": https://github.com/dmitry-ai/harness/issues/829
	# @used-by :meth:`SiblingSupersessionSpecification.__entry_supersedes()`
	@staticmethod
	def __approval_matches_same_issue(entry: Any, f_issue: str, f_owner: str, f_repo: str, f_ts: float | None, owners: Mapping[str, Any]) -> bool:
		if not isinstance(entry, Mapping) or 'code_diff' != entry.get('kind') or (not f_owner) or None is f_ts:
			r = False
		else:
			e_issue = SiblingSupersessionSpecification.__norm(entry.get('issue_url'))
			e_owner = SiblingSupersessionSpecification.__norm(entry.get('parent_id') or owners.get(str(entry.get('review_id') or '')))
			e_repo = SiblingSupersessionSpecification.__norm_repo(entry.get('target_repo'))
			e_ts = SiblingSupersessionSpecification.__parse_ts(entry.get('recorded_at'))
			r = e_issue == f_issue and bool(e_owner) and f_owner == e_owner and bool(e_repo) and e_repo != f_repo and None is not e_ts and e_ts >= f_ts
		return r
	# 2026-12-29
	# "Recognize en-dash numbered test bucket paths in FindingScopeSpecification":
	# https://github.com/dmitry-ai/harness/issues/1263
	# @used-by :meth:`SiblingSupersessionSpecification.__entry_supersedes()`
	@staticmethod
	def __approval_matches_same_repo_test(entry: Any, meta: tuple[str, str, str, float], owners: Mapping[str, Any]) -> bool:
		f_issue, f_owner, f_repo, f_ts = meta
		if not isinstance(entry, Mapping) or 'code_diff' != entry.get('kind') or (not f_owner):
			r = False
		else:
			e_issue = SiblingSupersessionSpecification.__norm(entry.get('issue_url'))
			e_owner = SiblingSupersessionSpecification.__norm(entry.get('parent_id') or owners.get(str(entry.get('review_id') or '')))
			e_repo = SiblingSupersessionSpecification.__norm_repo(entry.get('target_repo'))
			e_ts = SiblingSupersessionSpecification.__parse_ts(entry.get('recorded_at'))
			r = e_issue == f_issue and bool(e_owner) and f_owner == e_owner and bool(e_repo) and e_repo == f_repo and None is not e_ts and e_ts >= f_ts
		return r
	# 2026-12-29
	# "Recognize en-dash numbered test bucket paths in FindingScopeSpecification":
	# https://github.com/dmitry-ai/harness/issues/1263
	# @used-by :meth:`SiblingSupersessionSpecification.is_superseded_by_same_issue_approval()`
	@staticmethod
	def __entry_supersedes(entry: Any, meta: tuple[str, str, str, float], flags: tuple[bool, bool], owners: Mapping[str, Any]) -> bool:
		is_del, is_test = flags
		f_issue, f_owner, f_repo, f_ts = meta
		return (is_del and SiblingSupersessionSpecification.__approval_matches_same_issue(entry, f_issue, f_owner, f_repo, f_ts, owners)) or (is_test and SiblingSupersessionSpecification.__approval_matches_same_repo_test(entry, meta, owners))
	# @used-by :meth:`SiblingSupersessionSpecification.__load_unlinked_issue()`
	@staticmethod
	def __evidence_candidates(eff_roots: Sequence[Path], slug: str, num: int) -> list[Path] | None:
		if any((dfh_is_linked(rt) for rt in eff_roots)):
			r: list[Path] | None = None
		else:
			from agent_tools.path_registry import project_paths, store_path
			safe_repo, fname, in_temp, cands = (slug.replace('/', '__'), f'issue-{int(num)}.json', any((dfh_is_temp_path(rt) for rt in eff_roots)), [])
			for rt in eff_roots:
				bases = [rt / '_/\ua616/KB/Evidence/GitHub', rt / '\ua616/KB/Evidence/GitHub']
				try:
					ev_dir = project_paths(rt, exact_root=True).evidence_dir / 'GitHub'
					if (not dfh_is_linked(ev_dir)) and ((not in_temp) or dfh_is_temp_path(ev_dir)):
						bases.append(ev_dir)
				except (OSError, ValueError):
					pass
				cands.extend((base / safe_repo / fname for base in bases))
			if not in_temp:
				cands.append(store_path('github_evidence_dir') / safe_repo / fname)
			r = cands
		return r
	# @used-by :meth:`SiblingSupersessionSpecification.supersedes()`
	@staticmethod
	def __is_closed_issue(f_issue: str, eff_roots: Sequence[Path]) -> bool:
		iss = SiblingSupersessionSpecification.__load_unlinked_issue(f_issue, eff_roots)
		return None is not iss and 'closed' == str(iss.get('state') or '').strip().lower()
	# 2026-12-22 "Supersede deleted-worktree code_diff findings on same-issue approved receipts": https://github.com/dmitry-ai/harness/issues/829
	# @used-by :meth:`SiblingSupersessionSpecification.is_superseded_by_same_issue_approval()`
	# @used-by :meth:`SiblingSupersessionSpecification.supersedes()`
	@staticmethod
	def __is_deleted_worktree(repo_raw: Any) -> bool:
		norm = SiblingSupersessionSpecification.__norm_repo(repo_raw)
		if (not norm) or SiblingSupersessionSpecification.__WORKTREE_MARKER not in norm:
			r = False
		else:
			try:
				p = Path(str(repo_raw))
				r = (not dfh_is_linked(p)) and (not os.path.lexists(str(p))) and (not p.exists())
			except OSError:
				r = False
		return r
	# 2026-12-29
	# "Recognize en-dash numbered test bucket paths in FindingScopeSpecification":
	# https://github.com/dmitry-ai/harness/issues/1263
	# @used-by :meth:`SiblingSupersessionSpecification.is_superseded_by_same_issue_approval()`
	@staticmethod
	def __is_test_finding_target(target: Any) -> bool:
		from Df.Harness.Arch.FindingScopeSpecification import FindingScopeSpecification
		return FindingScopeSpecification.is_test_target(target)
	# @used-by :meth:`SiblingSupersessionSpecification.__is_closed_issue()`
	# @used-by :meth:`SiblingSupersessionSpecification.resolve_unlinked_parent_url()`
	@staticmethod
	def __load_unlinked_issue(issue_url: str, eff_roots: Sequence[Path]) -> dict[str, Any] | None:
		parsed = dfh_parse_issue_url(issue_url)
		r: dict[str, Any] | None = None
		if None is not parsed and eff_roots:
			slug, num = parsed
			cands = SiblingSupersessionSpecification.__evidence_candidates(eff_roots, slug, int(num))
			if None is not cands:
				for cand in cands:
					linked, iss = SiblingSupersessionSpecification.__read_evidence_issue(cand)
					if linked:
						r = None
						break
					if None is not iss:
						r = iss
						break
		return r
	# @used-by :meth:`SiblingSupersessionSpecification.__approval_matches_same_issue()`
	# @used-by :meth:`SiblingSupersessionSpecification.__approval_matches_same_repo_test()`
	# @used-by :meth:`SiblingSupersessionSpecification.is_superseded_by_same_issue_approval()`
	# @used-by :meth:`SiblingSupersessionSpecification.supersedes()`
	@staticmethod
	def __norm(value: Any) -> str:
		return str(value or '').strip().lower()
	# @used-by :meth:`SiblingSupersessionSpecification.__approval_matches_same_issue()`
	# @used-by :meth:`SiblingSupersessionSpecification.__approval_matches_same_repo_test()`
	# @used-by :meth:`SiblingSupersessionSpecification.__is_deleted_worktree()`
	# @used-by :meth:`SiblingSupersessionSpecification.__sibling_repo_clean()`
	# @used-by :meth:`SiblingSupersessionSpecification.is_superseded_by_same_issue_approval()`
	# @used-by :meth:`SiblingSupersessionSpecification.supersedes()`
	@staticmethod
	def __norm_repo(value: Any) -> str:
		if None is value or (not str(value).strip()):
			r = ''
		elif isinstance(value, Path):
			r = posixpath.normpath(value.resolve().as_posix()).rstrip('/').casefold()
		else:
			r = posixpath.normpath(str(value).strip().replace('\\', '/')).rstrip('/').casefold()
		return r
	# 2026-12-22 "Supersede deleted-worktree code_diff findings on same-issue approved receipts": https://github.com/dmitry-ai/harness/issues/829
	# @used-by :meth:`SiblingSupersessionSpecification.__approval_matches_same_issue()`
	# @used-by :meth:`SiblingSupersessionSpecification.__approval_matches_same_repo_test()`
	# @used-by :meth:`SiblingSupersessionSpecification.is_superseded_by_same_issue_approval()`
	@staticmethod
	def __parse_ts(raw: Any) -> float | None:
		from Df.Harness.Meta.TimestampFormatter import TimestampFormatter
		dt = TimestampFormatter.parse_timestamp(raw)
		return None if None is dt else dt.timestamp()
	# @used-by :meth:`SiblingSupersessionSpecification.__load_unlinked_issue()`
	@staticmethod
	def __read_evidence_issue(cand: Path) -> tuple[bool, dict[str, Any] | None]:
		if dfh_is_linked(cand):
			r: tuple[bool, dict[str, Any] | None] = (True, None)
		elif cand.is_file():
			try:
				raw = json.loads(cand.read_text(encoding='utf-8'))
			except (OSError, ValueError):
				raw = None
			if isinstance(raw, dict):
				nested = raw.get('issue') if isinstance(raw.get('issue'), dict) else {}
				merged = {**raw, **nested}
				r = (False, merged)
			else:
				r = (False, None)
		else:
			r = (False, None)
		return r
	# @used-by :meth:`SiblingSupersessionSpecification.supersedes()`
	@staticmethod
	def __shared_parent_url(f_issue: str, p_issue: str, eff_roots: Sequence[Path]) -> str | None:
		f_parent = SiblingSupersessionSpecification.resolve_unlinked_parent_url(f_issue, eff_roots)
		p_parent = SiblingSupersessionSpecification.resolve_unlinked_parent_url(p_issue, eff_roots)
		ok = None is not f_parent and f_parent == p_parent and f_parent != f_issue and f_parent != p_issue
		return f_parent if ok else None
	# @used-by :meth:`SiblingSupersessionSpecification.supersedes()`
	@staticmethod
	def __sibling_repo_clean(f_repo_raw: Any, p_repo_raw: Any) -> bool:
		f_norm = SiblingSupersessionSpecification.__norm_repo(f_repo_raw)
		p_norm = SiblingSupersessionSpecification.__norm_repo(p_repo_raw)
		if (not f_norm) or f_norm == p_norm:
			r = True
		else:
			from Df.Harness.Arch.NotPlannedArchiver import NotPlannedArchiver
			r = not NotPlannedArchiver.has_unclean_worktree({str(f_repo_raw)})
		return r
	# 2026-12-22 "Supersede deleted-worktree code_diff findings on same-issue approved receipts": https://github.com/dmitry-ai/harness/issues/829
	# @used-by :meth:`Df.Harness.Arch.AuditReportReceiptLedger.AuditReportReceiptLedger.__pkg_superseded()`
	# @used-by :meth:`Df.Harness.Arch.Enforcement.Enforcement.__is_blocking_item()`
	# @used-by tests/21–40/24.py::T24::t11
	# @used-by tests/21–40/24.py::T24::t4
	# @used-by tests/21–40/24.py::T24::t6
	@staticmethod
	def is_superseded_by_same_issue_approval(index: Mapping[str, Any], finding: Mapping[str, Any], *, owners: Mapping[str, Any] | None=None) -> bool:
		r = False
		if isinstance(finding, Mapping) and 'code_diff' == finding.get('subject_kind'):
			f_issue = SiblingSupersessionSpecification.__norm(finding.get('issue_url'))
			f_repo_raw = finding.get('target_repo')
			# 2026-12-29
			# "Recognize en-dash numbered test bucket paths in FindingScopeSpecification":
			# https://github.com/dmitry-ai/harness/issues/1263
			is_del = bool(f_issue) and SiblingSupersessionSpecification.__is_deleted_worktree(f_repo_raw)
			is_test = bool(f_issue) and SiblingSupersessionSpecification.__is_test_finding_target(finding.get('target'))
			if is_del or is_test:
				eff_owners = owners if None is not owners else ((index.get('review_owners') or RepoReceiptSpecification.review_owners(index)) if isinstance(index, Mapping) else {})
				f_owner = SiblingSupersessionSpecification.__norm(finding.get('parent_id') or eff_owners.get(str(finding.get('review_id') or '')))
				f_repo = SiblingSupersessionSpecification.__norm_repo(f_repo_raw)
				f_ts = SiblingSupersessionSpecification.__parse_ts(finding.get('recorded_at'))
				approvals = index.get('approved_subjects') if isinstance(index, Mapping) else None
				if f_owner and None is not f_ts and isinstance(approvals, Mapping):
					r = any((SiblingSupersessionSpecification.__entry_supersedes(e, (f_issue, f_owner, f_repo, f_ts), (is_del, is_test), eff_owners) for e in approvals.values()))
		return r
	# @used-by :meth:`Df.Harness.Arch.NotPlannedArchiver.NotPlannedArchiver.__resolve_parent_key()`
	# @used-by :meth:`SiblingSupersessionSpecification.__shared_parent_url()`
	@staticmethod
	def resolve_unlinked_parent_url(issue_url: str, eff_roots: Sequence[Path]) -> str | None:
		parsed = dfh_parse_issue_url(issue_url)
		r: str | None = None
		if None is not parsed and eff_roots:
			slug, num = parsed
			iss = SiblingSupersessionSpecification.__load_unlinked_issue(issue_url, eff_roots)
			if None is not iss:
				pnum = iss.get('parent_number')
				if (not isinstance(pnum, int)) or isinstance(pnum, bool):
					from Df.Harness.Issue.Linter import Linter
					pnum = Linter.extract_parent_number(str(iss.get('body') or ''), slug)
				if isinstance(pnum, int) and (not isinstance(pnum, bool)) and int(pnum) != int(num):
					r = f'https://github.com/{slug}/issues/{int(pnum)}'.lower()
		return r
	# 2026-12-22 "Supersede deleted-worktree code_diff findings on same-issue approved receipts": https://github.com/dmitry-ai/harness/issues/829
	# @used-by :meth:`Df.Harness.Arch.FindingScopeSpecification.FindingScopeSpecification.is_superseded_by_approval()`
	@staticmethod
	def supersedes(finding: Mapping[str, Any], pkg: Mapping[str, Any], parent_id: str | None, *, finding_owner: str, target_covered: bool, roots: Sequence[Path] | None=None) -> bool:
		r = False
		if 'code_diff' == pkg.get('subject_kind') and 'code_diff' == finding.get('subject_kind'):
			same_owner = bool(finding_owner) and SiblingSupersessionSpecification.__norm(parent_id) == finding_owner
			f_issue, p_issue = (SiblingSupersessionSpecification.__norm(finding.get('issue_url')), SiblingSupersessionSpecification.__norm(pkg.get('issue_url')))
			f_slug, p_slug = (RepoReceiptSpecification.issue_slug(f_issue), RepoReceiptSpecification.issue_slug(p_issue))
			if same_owner and bool(f_issue) and bool(p_issue) and bool(f_slug) and f_slug == p_slug:
				if f_issue == p_issue:
					f_repo, p_repo = (SiblingSupersessionSpecification.__norm_repo(finding.get('target_repo')), SiblingSupersessionSpecification.__norm_repo(pkg.get('target_repo')))
					p_raw = pkg.get('target_repo')
					r = bool(p_repo) and f_repo != p_repo and (not dfh_is_linked(Path(str(p_raw)))) and SiblingSupersessionSpecification.__is_deleted_worktree(finding.get('target_repo'))
				elif target_covered:
					repo_root = pkg.get('target_repo') or finding.get('target_repo')
					repo_p = Path(str(repo_root)) if repo_root else None
					eff_roots = list(roots or ()) or ([repo_p] if None is not repo_p else [])
					r = (None is repo_p or (not dfh_is_linked(repo_p))) and None is not SiblingSupersessionSpecification.__shared_parent_url(f_issue, p_issue, eff_roots) and SiblingSupersessionSpecification.__is_closed_issue(f_issue, eff_roots) and SiblingSupersessionSpecification.__sibling_repo_clean(finding.get('target_repo'), pkg.get('target_repo'))
		return r