# 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-14 "Enforce artifact-hash anti-ping-pong and guarded sibling supersession lifecycle": https://github.com/dmitry-ai/harness/issues/733
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
import json
from Df.Harness.Arch.RepoReceiptSpecification import RepoReceiptSpecification
from Df.Harness.lib.issue_turn import dfh_is_temp_path
from Df.Harness.lib.path_template import dfh_is_linked
from Df.Harness.lib.shell import dfh_parse_issue_url
class SiblingSupersessionSpecification:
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
	# @used-by :meth:`SiblingSupersessionSpecification.supersedes()`
	@staticmethod
	def __norm(value: Any) -> str:
		return str(value or '').strip().lower()
	# @used-by :meth:`SiblingSupersessionSpecification.__sibling_repo_clean()`
	@staticmethod
	def __norm_repo(value: Any) -> str:
		if None is value or (not str(value).strip()):
			r = ''
		elif isinstance(value, Path):
			r = value.resolve().as_posix().rstrip('/').casefold()
		else:
			r = str(value).strip().replace('\\', '/').rstrip('/').casefold()
		return r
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
	# @used-by :meth:`Df.Harness.Arch.NotPlannedArchiver.NotPlannedArchiver.__resolve_parent_key()`
	# @used-by :meth:`SiblingSupersessionSpecification.__shared_parent_url()`
	# @used-by :meth:`test_convergence_sibling_supersession_and_not_planned.ConvergenceSiblingAndNotPlannedTests.test_06_r4_unlinked_parent_resolution_junction_root_and_linked_dot_git_refused()`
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
	# @used-by :meth:`Df.Harness.Arch.FindingScopeSpecification.FindingScopeSpecification.is_superseded_by_approval()`
	# @used-by :meth:`test_convergence_sibling_supersession_and_not_planned.ConvergenceSiblingAndNotPlannedTests.test_05_open_sibling_cleaned_not_superseded_and_real_junction_repo_root_refused()`
	# @used-by :meth:`test_convergence_sibling_supersession_and_not_planned.ConvergenceSiblingAndNotPlannedTests.test_06_r4_unlinked_parent_resolution_junction_root_and_linked_dot_git_refused()`
	@staticmethod
	def supersedes(finding: Mapping[str, Any], pkg: Mapping[str, Any], parent_id: str | None, *, finding_owner: str, target_covered: bool, roots: Sequence[Path] | None=None) -> bool:
		r = False
		if 'code_diff' == pkg.get('subject_kind') and 'code_diff' == finding.get('subject_kind') and target_covered:
			same_owner = bool(finding_owner) and SiblingSupersessionSpecification.__norm(parent_id) == finding_owner
			f_issue = SiblingSupersessionSpecification.__norm(finding.get('issue_url'))
			p_issue = SiblingSupersessionSpecification.__norm(pkg.get('issue_url'))
			f_slug, p_slug = (RepoReceiptSpecification.issue_slug(f_issue), RepoReceiptSpecification.issue_slug(p_issue))
			if same_owner and bool(f_issue) and bool(p_issue) and f_issue != p_issue and bool(f_slug) and f_slug == p_slug:
				repo_root = pkg.get('target_repo') or finding.get('target_repo')
				repo_p = Path(str(repo_root)) if repo_root else None
				eff_roots = list(roots or ()) or ([repo_p] if None is not repo_p else [])
				r = (None is repo_p or (not dfh_is_linked(repo_p))) and None is not SiblingSupersessionSpecification.__shared_parent_url(f_issue, p_issue, eff_roots) and SiblingSupersessionSpecification.__is_closed_issue(f_issue, eff_roots) and SiblingSupersessionSpecification.__sibling_repo_clean(finding.get('target_repo'), pkg.get('target_repo'))
		return r