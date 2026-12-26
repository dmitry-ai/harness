# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Collection, Iterable, Mapping, Sequence
from datetime import datetime
from pathlib import Path
from typing import Any
from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
from Df.Harness.Issue.ReadCache import ReadCache
from Df.Harness.lib.issue_turn import dfh_is_external_standalone_defects, dfh_issue_parent_num, dfh_issue_trace_meta, dfh_load_issue_record
from Df.Harness.lib.shell import dfh_extract_issue_urls, dfh_parse_issue_url
# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
class TurnProvenanceRepository:
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`Df.Harness.Issue.ParentRequirementSpecification.ParentRequirementSpecification.check_commit_requires_parent()`
	# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.__inspect_latest_commits()`
	# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.check_multi_subtask_decomposition()`
	# @used-by tests/21–40/29.py::T29::t12
	# @used-by tests/21–40/29.py::T29::t3
	# @used-by tests/21–40/29.py::T29::t4
	# @used-by tests/21–40/29.py::T29::t5
	# @used-by tests/21–40/29.py::T29::t7
	def __init__(self, workspace: EvidenceWorkspace, root: Path, candidate_repos: Sequence[Path], git_cache: ReadCache | None=None) -> None:
		self.__workspace = workspace
		self.__root = Path(root).resolve()
		self.__candidate_repos = tuple((Path(r).resolve() for r in candidate_repos))
		self.__git_cache = git_cache if None is not git_cache else ReadCache()
		self.__record_cache: dict[tuple[str, int, Path], dict[str, Any] | None] = {}
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`TurnProvenanceRepository.is_post_closure_repair_commit()`
	def __eval_current_repair_chain(self, code_repo: Path, slug: str, current_num: int, preds: Sequence[tuple[datetime, datetime, str, str, frozenset[str]]], current_ev: Mapping[str, Any] | None) -> bool:
		raw = current_ev if None is not current_ev else self.__load_issue_record(slug, current_num, code_repo)
		cur_rec = raw.get('issue') if isinstance(raw, Mapping) and isinstance(raw.get('issue'), Mapping) else raw
		if not (isinstance(cur_rec, Mapping) and 'closed' == str(cur_rec.get('state') or '').strip().lower()):
			open_tail = self.__project_open_tail(code_repo, slug, current_num, rec=cur_rec)
			r = None is not open_tail and self.__is_valid_disjoint_chain(preds, open_tail)
		else:
			staged_fn = getattr(self.__git_cache, 'staged_paths', None)
			has_staged = bool(staged_fn(code_repo)) if None is not staged_fn else False
			cur_pred = None if has_staged else self.__project_closed_predecessor(code_repo, slug, current_num, rec=cur_rec)
			r = None is not cur_pred and self.__is_valid_disjoint_chain([*preds, cur_pred], None)
		return r
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`TurnProvenanceRepository.is_post_closure_repair_commit()`
	def __has_turn_parents(self, code_repo: Path, slug: str, turn_meta: Mapping[int, Mapping[str, Any]] | None, turn_parents: Collection[int] | None) -> bool:
		r = bool(turn_parents)
		for num, slot in (turn_meta or {}).items() if not r else ():
			raw_p = slot.get('parent_number') if isinstance(slot, Mapping) else None
			pnum = raw_p if int is type(raw_p) and raw_p != num else dfh_issue_parent_num(self.__load_issue_record(slug, num, code_repo), slug, num)
			if None is not pnum and pnum != num:
				r = True
				break
		return r
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`TurnProvenanceRepository.scope_turn_commit_urls()`
	def __is_foreign_upstream_commit(self, code_repo: Path, url: str, active_cid: str) -> bool:
		parsed = dfh_parse_issue_url(url)
		find_fn, up_fn = (getattr(self.__git_cache, 'find_commit_for_issue', None), getattr(self.__git_cache, 'is_commit_on_upstream', None))
		sha = find_fn(code_repo, url, dfh_extract_issue_urls) if (None is not parsed and None is not find_fn and None is not up_fn) else ''
		if not (sha and up_fn(code_repo, sha)):
			r = False
		else:
			rec = self.__load_issue_record(parsed[0], parsed[1], code_repo)
			trace_cid, _ = dfh_issue_trace_meta(rec)
			state = str((rec or {}).get('state') or '').strip().lower()
			t_low, a_low = (trace_cid.lower(), active_cid.lower())
			r = bool(t_low and a_low and t_low != a_low) or ('closed' == state and not (t_low and a_low and t_low == a_low))
		return r
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`TurnProvenanceRepository.__eval_current_repair_chain()`
	# @used-by :meth:`TurnProvenanceRepository.unparented_multi_commit_urls()`
	@staticmethod
	def __is_valid_disjoint_chain(closed_preds: Sequence[tuple[datetime, datetime, str, str, frozenset[str]]], open_tail: tuple[datetime, str, frozenset[str]] | None) -> bool:
		total = len(closed_preds) + (1 if None is not open_tail else 0)
		if (not closed_preds) or 2 > total:
			r = False
		else:
			ordered = sorted(closed_preds, key=lambda item: (item[0], item[1], item[2]))
			seq_ok = all((ordered[idx - 1][1] < ordered[idx][0] and 'defect' == ordered[idx][3] for idx in range(1, len(ordered))))
			tail_ok = True if None is open_tail else ordered[-1][1] < open_tail[0]
			fsets = [item[4] for item in ordered] + ([open_tail[2]] if None is not open_tail else [])
			r = seq_ok and tail_ok and all(fsets) and sum((len(f) for f in fsets)) == len(set().union(*fsets))
		return r
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`TurnProvenanceRepository.__project_closed_predecessor()`
	# @used-by :meth:`TurnProvenanceRepository.__project_open_tail()`
	def __issue_committed_files(self, code_repo: Path, url: str) -> frozenset[str]:
		fn = getattr(self.__git_cache, 'files_for_issue', None)
		return frozenset(fn(code_repo, url, dfh_extract_issue_urls)) if None is not fn else frozenset()
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`TurnProvenanceRepository.__project_closed_predecessor()`
	# @used-by :meth:`TurnProvenanceRepository.__project_open_tail()`
	@staticmethod
	def __issue_kind(rec: Mapping[str, Any]) -> str:
		from Df.Harness.Arch.RegressionGenealogySpecification import RegressionGenealogySpecification
		labels = [str(lb.get('name') if isinstance(lb, Mapping) else lb) for lb in (rec.get('labels') or ())]
		return RegressionGenealogySpecification.classify_issue_kind(str(rec.get('title') or ''), labels)
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`TurnProvenanceRepository.__eval_current_repair_chain()`
	# @used-by :meth:`TurnProvenanceRepository.__has_turn_parents()`
	# @used-by :meth:`TurnProvenanceRepository.__is_foreign_upstream_commit()`
	# @used-by :meth:`TurnProvenanceRepository.__project_closed_predecessor()`
	# @used-by :meth:`TurnProvenanceRepository.__project_open_tail()`
	def __load_issue_record(self, slug: str, num: int, code_repo: Path) -> dict[str, Any] | None:
		resolved = Path(code_repo).resolve()
		key = (slug.lower(), int(num), resolved)
		if key not in self.__record_cache:
			base = [r for r in self.__candidate_repos if r != self.__root]
			cands = base if resolved == self.__root or resolved in base else [*base, resolved]
			self.__record_cache[key] = dfh_load_issue_record(self.__workspace.evidence_issue_files(self.__root, slug, f'issue-{int(num)}.json', cands))
		return self.__record_cache[key]
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`TurnProvenanceRepository.__eval_current_repair_chain()`
	# @used-by :meth:`TurnProvenanceRepository.__project_closed_predecessors()`
	def __project_closed_predecessor(self, code_repo: Path, slug: str, num: int, *, rec: Mapping[str, Any] | None=None) -> tuple[datetime, datetime, str, str, frozenset[str]] | None:
		from Df.Harness.Meta.TimestampFormatter import TimestampFormatter
		iss = rec if None is not rec else self.__load_issue_record(slug, num, code_repo)
		r: tuple[datetime, datetime, str, str, frozenset[str]] | None = None
		if isinstance(iss, Mapping) and 'closed' == str(iss.get('state') or '').strip().lower() and None is dfh_issue_parent_num(dict(iss), slug, num):
			created_dt = TimestampFormatter.parse_timestamp(iss.get('created_at'))
			closed_dt = TimestampFormatter.parse_timestamp(iss.get('closed_at') or iss.get('updated_at'))
			url = f'https://github.com/{slug}/issues/{int(num)}'
			files = self.__issue_committed_files(code_repo, url)
			if None is not created_dt and None is not closed_dt and created_dt <= closed_dt and files:
				r = (created_dt, closed_dt, url, self.__issue_kind(iss), files)
		return r
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`TurnProvenanceRepository.is_post_closure_repair_commit()`
	# @used-by :meth:`TurnProvenanceRepository.unparented_multi_commit_urls()`
	def __project_closed_predecessors(self, code_repo: Path, slug: str, issue_nums: Sequence[int]) -> list[tuple[datetime, datetime, str, str, frozenset[str]]] | None:
		preds = [p for num in issue_nums if None is not (p := self.__project_closed_predecessor(code_repo, slug, num))]
		return preds if preds and len(preds) == len(issue_nums) else None
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`TurnProvenanceRepository.__eval_current_repair_chain()`
	def __project_open_tail(self, code_repo: Path, slug: str, num: int, *, rec: Mapping[str, Any] | None=None) -> tuple[datetime, str, frozenset[str]] | None:
		from Df.Harness.Meta.TimestampFormatter import TimestampFormatter
		iss = rec if None is not rec else self.__load_issue_record(slug, num, code_repo)
		r: tuple[datetime, str, frozenset[str]] | None = None
		if isinstance(iss, Mapping) and 'closed' != str(iss.get('state') or '').strip().lower() and None is iss.get('closed_at') and None is dfh_issue_parent_num(dict(iss), slug, num):
			created_dt = TimestampFormatter.parse_timestamp(iss.get('created_at'))
			url = f'https://github.com/{slug}/issues/{int(num)}'
			staged_fn = getattr(self.__git_cache, 'staged_paths', None)
			files = self.__issue_committed_files(code_repo, url) | (frozenset(staged_fn(code_repo)) if None is not staged_fn else frozenset())
			if None is not created_dt and 'defect' == self.__issue_kind(iss) and files:
				r = (created_dt, url, files)
		return r
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`TurnProvenanceRepository.unparented_multi_commit_urls()`
	@staticmethod
	def __repo_turn_issues(slug: str, turn_issues: Mapping[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
		slug_low = slug.lower()
		return {k.lower(): v for k, v in turn_issues.items() if str(v.get('repo') or '').strip().lower() == slug_low}
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`TurnProvenanceRepository.unparented_multi_commit_urls()`
	@staticmethod
	def __turn_issue_parents(turn_by_low: Mapping[str, dict[str, Any]], resolve_parent_fn: Any) -> set[int]:
		return {p for info in turn_by_low.values() if None is not (p := resolve_parent_fn(info['repo'], int(info['number']), require_parent_evidence=False))}
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`Df.Harness.Issue.ParentRequirementSpecification.ParentRequirementSpecification.check_commit_requires_parent()`
	# @used-by tests/21–40/29.py::T29::t12
	# @used-by tests/21–40/29.py::T29::t4
	# @used-by tests/21–40/29.py::T29::t5
	def is_post_closure_repair_commit(self, code_repo: Path, slug: str, current_num: int, sibling_nums: Sequence[int], *, current_ev: Mapping[str, Any] | None=None, turn_meta: Mapping[int, Mapping[str, Any]] | None=None, turn_parents: Collection[int] | None=None) -> bool:
		sibs = sorted({int(s) for s in sibling_nums if int(s) != int(current_num)})
		preds = None if (not sibs) or self.__has_turn_parents(code_repo, slug, turn_meta, turn_parents) else self.__project_closed_predecessors(code_repo, slug, sibs)
		return False if None is preds else self.__eval_current_repair_chain(code_repo, slug, current_num, preds, current_ev)
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.__inspect_latest_commits()`
	# @used-by tests/21–40/29.py::T29::t3
	def scope_turn_commit_urls(self, code_repo: Path, existing_rels: Sequence[str], raw_commit_urls: Iterable[str], turn_issues: Mapping[str, Any], *, active_cid: str='') -> list[str]:
		turn_low = {str(u).lower() for u in turn_issues}
		scoped: list[str] = []
		excluded_any = False
		for url in raw_commit_urls:
			if url.lower() not in turn_low and self.__is_foreign_upstream_commit(code_repo, url, active_cid):
				excluded_any = True
			elif url not in scoped:
				scoped.append(url)
		if excluded_any and existing_rels and None is not (hist_fn := getattr(self.__git_cache, 'file_commit_url_history', None)):
			for url in hist_fn(code_repo, existing_rels, dfh_extract_issue_urls):
				if url.lower() in turn_low and url not in scoped:
					scoped.append(url)
		return scoped
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.check_multi_subtask_decomposition()`
	# @used-by tests/21–40/29.py::T29::t7
	def unparented_multi_commit_urls(self, code_repo: Path, slug: str, committed_urls: set[str], turn_issues: Mapping[str, dict[str, Any]], workspace_code_repos: set[Path], resolve_parent_fn: Any, *, impl_m_roots: Sequence[str]=()) -> list[str]:
		turn_by_low = self.__repo_turn_issues(slug, turn_issues)
		turn_repo_urls = {u for u in committed_urls if u.lower() in turn_by_low}
		unparented = [u for u in sorted(turn_repo_urls) if 'create' in set(turn_by_low[u.lower()].get('actions') or ()) and None is resolve_parent_fn(turn_by_low[u.lower()]['repo'], int(turn_by_low[u.lower()]['number']))]
		if 2 > len(turn_repo_urls) or (not unparented):
			r: list[str] = []
		elif 2 <= len(impl_m_roots) or (turn_parents := self.__turn_issue_parents(turn_by_low, resolve_parent_fn)):
			r = unparented
		elif dfh_is_external_standalone_defects(self.__root, self.__workspace, workspace_code_repos, list(self.__candidate_repos), dict(turn_issues), resolve_parent_fn, code_repo, slug, turn_repo_urls, turn_parents):
			r = []
		else:
			preds = self.__project_closed_predecessors(code_repo, slug, [int(turn_by_low[u.lower()]['number']) for u in sorted(turn_repo_urls)])
			r = [] if None is not preds and self.__is_valid_disjoint_chain(preds, None) else unparented
		return r