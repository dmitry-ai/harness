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
import re
# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
class TurnProvenanceRepository:
	# 2026-12-30
	# "Allow distinct pushed semver release batches in TurnProvenanceRepository":
	# https://github.com/dmitry-ai/harness/issues/1390
	__SEMVER_TAG_RE = re.compile(r'^v?\d+\.\d+\.\d+$')
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`Df.Harness.Issue.ParentRequirementSpecification.ParentRequirementSpecification.check_commit_requires_parent()`
	# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.__inspect_latest_commits()`
	# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.check_multi_subtask_decomposition()`
	# @used-by tests/121–140/123.py::T123::t1
	# @used-by tests/121–140/123.py::T123::t2
	# @used-by tests/121–140/123.py::T123::t3
	# @used-by tests/121–140/123.py::T123::t4
	# @used-by tests/121–140/123.py::T123::t6
	# @used-by tests/121–140/123.py::T123::t7
	# @used-by tests/121–140/123.py::T123::t8
	# @used-by tests/121–140/123.py::T123::t9
	# @used-by tests/21–40/29.py::T29::t12
	# @used-by tests/21–40/29.py::T29::t13
	# @used-by tests/21–40/29.py::T29::t14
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
	# 2026-12-29
	# "Exempt external closed standalone repairs alongside closed epics in TurnProvenanceRepository":
	# https://github.com/dmitry-ai/harness/issues/1208
	# @used-by :meth:`TurnProvenanceRepository.unparented_multi_commit_urls()`
	def __allows_parented_turn_unparented(self, code_repo: Path, slug: str, ctx: tuple[Mapping[str, dict[str, Any]], set[str], Any, set[int]], ext_ctx: tuple[list[str], set[Path]]) -> bool:
		return self.__allows_post_epic_unparented(code_repo, slug, ctx) or self.__is_external_closed_with_epics(code_repo, slug, ctx, ext_ctx)
	# 2026-12-28
	# "Allow post-closure disjoint defect repairs after closed parent-child epics in TurnProvenanceRepository":
	# https://github.com/dmitry-ai/harness/issues/1184
	# @used-by :meth:`TurnProvenanceRepository.__allows_parented_turn_unparented()`
	def __allows_post_epic_unparented(self, code_repo: Path, slug: str, ctx: tuple[Mapping[str, dict[str, Any]], set[str], Any, set[int]]) -> bool:
		turn_by_low, turn_repo_urls, resolve_parent_fn, turn_parents = ctx
		epic_groups = self.__collect_epic_groups([int(info['number']) for info in turn_by_low.values()], lambda n: resolve_parent_fn(slug, n, require_parent_evidence=False), turn_parents)
		covered = set(epic_groups).union(*epic_groups.values())
		rem_nums = sorted({int(turn_by_low[u.lower()]['number']) for u in turn_repo_urls if int(turn_by_low[u.lower()]['number']) not in covered})
		repairs = self.__project_closed_predecessors(code_repo, slug, rem_nums) if rem_nums else None
		if None is repairs or any(('defect' != item[3] for item in repairs)):
			r = False
		else:
			bounds = (min((item[0] for item in repairs)), frozenset().union(*(item[4] for item in repairs)))
			barrier = self.__project_closed_epic_barrier(code_repo, slug, epic_groups, bounds)
			r = None is not barrier and self.__is_valid_post_epic_chain(barrier, repairs, None)
		return r
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`TurnProvenanceRepository.is_post_closure_repair_commit()`
	def __eval_current_repair_chain(self, code_repo: Path, slug: str, current_num: int, preds: Sequence[tuple[datetime, datetime, str, str, frozenset[str]]], current_ev: Mapping[str, Any] | None) -> bool:
		# 2026-12-28
		# "Allow post-closure disjoint defect repairs after closed parent-child epics in TurnProvenanceRepository":
		# https://github.com/dmitry-ai/harness/issues/1184
		is_open, cand = self.__resolve_current_candidate(code_repo, slug, current_num, current_ev)
		return None is not cand and (self.__is_valid_disjoint_chain(preds, cand) if is_open else self.__is_valid_disjoint_chain([*preds, cand], None))
	# 2026-12-28
	# "Allow post-closure disjoint defect repairs after closed parent-child epics in TurnProvenanceRepository":
	# https://github.com/dmitry-ai/harness/issues/1184
	# @used-by :meth:`TurnProvenanceRepository.is_post_closure_repair_commit()`
	def __eval_post_epic_siblings(self, code_repo: Path, slug: str, current_num: int, ctx: tuple[Sequence[int], Mapping[int, set[int]], Mapping[str, Any] | None]) -> bool:
		sibs, epic_groups, current_ev = ctx
		is_open, cand = self.__resolve_current_candidate(code_repo, slug, current_num, current_ev)
		if None is cand:
			r = False
		else:
			covered = set(epic_groups).union(*epic_groups.values())
			rem_sibs = [n for n in sibs if n not in covered]
			repairs = self.__project_closed_predecessors(code_repo, slug, rem_sibs) if rem_sibs else []
			bounds = (cand[0], cand[2] if is_open else cand[4])
			barrier = None if None is repairs else self.__project_closed_epic_barrier(code_repo, slug, epic_groups, bounds)
			r = None is not repairs and None is not barrier and (self.__is_valid_post_epic_chain(barrier, repairs, cand) if is_open else self.__is_valid_post_epic_chain(barrier, [*repairs, cand], None))
		return r
	# 2026-12-28
	# "Allow post-closure disjoint defect repairs after closed parent-child epics in TurnProvenanceRepository":
	# https://github.com/dmitry-ai/harness/issues/1184
	# @used-by :meth:`TurnProvenanceRepository.__project_closed_epic()`
	def __fold_epic_children(self, code_repo: Path, slug: str, kids: Sequence[int], state: tuple[datetime, set[str], bool]) -> tuple[datetime, bool]:
		max_end, files, require_files, ok = (*state, True)
		for cn in kids:
			if None is (cp := self.__project_closed_epic_child(code_repo, slug, cn, require_files)):
				ok = False
				break
			max_end = max(max_end, cp[0])
			files.update(cp[1])
		return (max_end, ok)
	# 2026-12-30
	# "Allow distinct pushed semver release batches in TurnProvenanceRepository":
	# https://github.com/dmitry-ai/harness/issues/1390
	# @used-by :meth:`TurnProvenanceRepository.unparented_multi_commit_urls()`
	def __is_closed_semver_release_batch(self, code_repo: Path, slug: str, ctx: tuple[Mapping[str, dict[str, Any]], set[str], Any]) -> bool:
		turn_by_low, turn_repo_urls, resolve_parent_fn = ctx
		find_fn, up_fn, tags_fn = (getattr(self.__git_cache, 'find_commit_for_issue', None), getattr(self.__git_cache, 'is_commit_on_upstream', None), getattr(self.__git_cache, 'tags_for_commit', None))
		shas, tags, ok = (set(), set(), None is not find_fn and None is not up_fn and None is not tags_fn and bool(turn_repo_urls))
		for url in sorted(turn_repo_urls) if ok else ():
			hit = self.__semver_release_for_url(code_repo, slug, url, (turn_by_low[url.lower()], resolve_parent_fn, find_fn, up_fn, tags_fn))
			if None is hit or hit[0] in shas or hit[1] in tags:
				ok = False
				break
			shas.add(hit[0])
			tags.add(hit[1])
		return ok
	# 2026-12-29
	# "Exempt external closed standalone repairs alongside closed epics in TurnProvenanceRepository":
	# https://github.com/dmitry-ai/harness/issues/1208
	# @used-by :meth:`TurnProvenanceRepository.__allows_parented_turn_unparented()`
	def __is_external_closed_with_epics(self, code_repo: Path, slug: str, ctx: tuple[Mapping[str, dict[str, Any]], set[str], Any, set[int]], ext_ctx: tuple[list[str], set[Path]]) -> bool:
		turn_by_low, _, resolve_parent_fn, turn_parents = ctx
		unparented, ws_repos = ext_ctx
		ext_ok = dfh_is_external_standalone_defects(self.__root, self.__workspace, ws_repos, list(self.__candidate_repos), dict(turn_by_low), resolve_parent_fn, code_repo, slug, {u.lower() for u in unparented}, set())
		epic_nums = set(turn_parents) | {int(info['number']) for info in turn_by_low.values() if resolve_parent_fn(info['repo'], int(info['number']), require_parent_evidence=False) in turn_parents} if ext_ok else set()
		return ext_ok and all((None is not self.__closed_interval(self.__load_issue_record(slug, num, code_repo)) for num in epic_nums))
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
	# @used-by :meth:`TurnProvenanceRepository.__project_closed_epic()`
	# @used-by :meth:`TurnProvenanceRepository.__project_closed_epic_child()`
	# @used-by :meth:`TurnProvenanceRepository.__project_closed_predecessor()`
	def __issue_committed_files(self, code_repo: Path, url: str) -> frozenset[str]:
		# 2026-12-30
		# "Fix TurnProvenanceRepository counting comment-only xref files in disjointness checks":
		# https://github.com/dmitry-ai/harness/issues/1408
		raw, sub = self.__issue_committed_pair(code_repo, url)
		return sub or raw
	# 2026-12-30
	# "Fix TurnProvenanceRepository counting comment-only xref files in disjointness checks":
	# https://github.com/dmitry-ai/harness/issues/1408
	# @used-by :meth:`TurnProvenanceRepository.__issue_committed_files()`
	# @used-by :meth:`TurnProvenanceRepository.__project_open_tail()`
	def __issue_committed_pair(self, code_repo: Path, url: str) -> tuple[frozenset[str], frozenset[str]]:
		fn = getattr(self.__git_cache, 'files_for_issue', None)
		raw = frozenset(fn(code_repo, url, dfh_extract_issue_urls)) if None is not fn else frozenset()
		c_fn = getattr(self.__git_cache, 'commits_for_issue', None)
		shas = tuple(c_fn(code_repo, url, dfh_extract_issue_urls)) if raw and None is not c_fn else ()
		if shas and (code_repo / '.git').exists():
			from Df.Harness.Tdd.DiffExecutability import DiffExecutability
			r = (raw, DiffExecutability.filter_substantive_commits(code_repo, raw, shas))
		else:
			r = (raw, raw)
		return r
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`TurnProvenanceRepository.__is_external_closed_with_epics()`
	# @used-by :meth:`TurnProvenanceRepository.__is_foreign_upstream_commit()`
	# @used-by :meth:`TurnProvenanceRepository.__project_closed_epic()`
	# @used-by :meth:`TurnProvenanceRepository.__project_closed_epic_child()`
	# @used-by :meth:`TurnProvenanceRepository.__project_closed_predecessor()`
	# @used-by :meth:`TurnProvenanceRepository.__project_open_tail()`
	# @used-by :meth:`TurnProvenanceRepository.__resolve_current_candidate()`
	# @used-by :meth:`TurnProvenanceRepository.__resolve_epic_parent()`
	# @used-by :meth:`TurnProvenanceRepository.__semver_release_for_url()`
	def __load_issue_record(self, slug: str, num: int, code_repo: Path) -> dict[str, Any] | None:
		resolved = Path(code_repo).resolve()
		key = (slug.lower(), int(num), resolved)
		if key not in self.__record_cache:
			base = [r for r in self.__candidate_repos if r != self.__root]
			cands = base if resolved == self.__root or resolved in base else [*base, resolved]
			self.__record_cache[key] = dfh_load_issue_record(self.__workspace.evidence_issue_files(self.__root, slug, f'issue-{int(num)}.json', cands))
		return self.__record_cache[key]
	# 2026-12-28
	# "Allow post-closure disjoint defect repairs after closed parent-child epics in TurnProvenanceRepository":
	# https://github.com/dmitry-ai/harness/issues/1184
	# @used-by :meth:`TurnProvenanceRepository.__project_closed_epic_barrier()`
	def __project_closed_epic(self, code_repo: Path, slug: str, pnum: int, spec: tuple[Collection[int], tuple[datetime | None, frozenset[str]]]) -> tuple[datetime, frozenset[str]] | None:
		turn_children, bounds = spec
		p_rec, r = (self.__load_issue_record(slug, pnum, code_repo), None)
		if None is not (p_span := self.__closed_interval(p_rec)) and isinstance(p_rec, Mapping) and None is dfh_issue_parent_num(dict(p_rec), slug, pnum):
			turn_set = {int(c) for c in turn_children if int(c) != pnum}
			files = set(self.__issue_committed_files(code_repo, f'https://github.com/{slug}/issues/{int(pnum)}'))
			max_end, ok = self.__fold_epic_children(code_repo, slug, sorted(turn_set), (p_span[1], files, True))
			if ok and (None is bounds[0] or max_end < bounds[0]) and (not (files & bounds[1])):
				extra = sorted({int(c['number']) for c in self.__workspace.find_tracked_child_issues(slug, pnum, project_root=self.__root, code_repo=code_repo) if int is type(c.get('number')) and int(c['number']) != pnum and int(c['number']) not in turn_set})
				max_end, ok = self.__fold_epic_children(code_repo, slug, extra, (max_end, files, False))
				r = (max_end, frozenset(files)) if ok and files else None
		return r
	# 2026-12-28
	# "Allow post-closure disjoint defect repairs after closed parent-child epics in TurnProvenanceRepository":
	# https://github.com/dmitry-ai/harness/issues/1184
	# @used-by :meth:`TurnProvenanceRepository.__allows_post_epic_unparented()`
	# @used-by :meth:`TurnProvenanceRepository.__eval_post_epic_siblings()`
	def __project_closed_epic_barrier(self, code_repo: Path, slug: str, epic_groups: Mapping[int, Collection[int]], bounds: tuple[datetime | None, frozenset[str]]) -> tuple[datetime, frozenset[str]] | None:
		max_end, files, ok = (None, set(), bool(epic_groups))
		for pnum in sorted(epic_groups):
			if None is (ep := self.__project_closed_epic(code_repo, slug, pnum, (epic_groups[pnum], bounds))):
				ok = False
				break
			max_end = ep[0] if None is max_end else max(max_end, ep[0])
			files.update(ep[1])
		return (max_end, frozenset(files)) if ok and None is not max_end and files else None
	# 2026-12-28
	# "Allow post-closure disjoint defect repairs after closed parent-child epics in TurnProvenanceRepository":
	# https://github.com/dmitry-ai/harness/issues/1184
	# @used-by :meth:`TurnProvenanceRepository.__fold_epic_children()`
	def __project_closed_epic_child(self, code_repo: Path, slug: str, ch_num: int, require_files: bool) -> tuple[datetime, frozenset[str]] | None:
		iss = self.__load_issue_record(slug, ch_num, code_repo)
		span, r = (self.__closed_interval(iss), None)
		if None is not span and isinstance(iss, Mapping):
			files = self.__issue_committed_files(code_repo, f'https://github.com/{slug}/issues/{int(ch_num)}')
			if files or (not require_files) or 'not_planned' == str(iss.get('state_reason', '')).strip().lower():
				r = (span[1], files)
		return r
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`TurnProvenanceRepository.__project_closed_predecessors()`
	# @used-by :meth:`TurnProvenanceRepository.__resolve_current_candidate()`
	def __project_closed_predecessor(self, code_repo: Path, slug: str, num: int, *, rec: Mapping[str, Any] | None=None) -> tuple[datetime, datetime, str, str, frozenset[str]] | None:
		iss = rec if None is not rec else self.__load_issue_record(slug, num, code_repo)
		# 2026-12-28
		# "Allow post-closure disjoint defect repairs after closed parent-child epics in TurnProvenanceRepository":
		# https://github.com/dmitry-ai/harness/issues/1184
		span, r = (self.__closed_interval(iss), None)
		if None is not span and isinstance(iss, Mapping) and None is dfh_issue_parent_num(dict(iss), slug, num):
			url = f'https://github.com/{slug}/issues/{int(num)}'
			files = self.__issue_committed_files(code_repo, url)
			if files:
				r = (span[0], span[1], url, self.__issue_kind(iss), files)
		return r
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`TurnProvenanceRepository.__allows_post_epic_unparented()`
	# @used-by :meth:`TurnProvenanceRepository.__eval_post_epic_siblings()`
	# @used-by :meth:`TurnProvenanceRepository.is_post_closure_repair_commit()`
	# @used-by :meth:`TurnProvenanceRepository.unparented_multi_commit_urls()`
	def __project_closed_predecessors(self, code_repo: Path, slug: str, issue_nums: Sequence[int]) -> list[tuple[datetime, datetime, str, str, frozenset[str]]] | None:
		preds = [p for num in issue_nums if None is not (p := self.__project_closed_predecessor(code_repo, slug, num))]
		return preds if preds and len(preds) == len(issue_nums) else None
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`TurnProvenanceRepository.__resolve_current_candidate()`
	def __project_open_tail(self, code_repo: Path, slug: str, num: int, *, rec: Mapping[str, Any] | None=None) -> tuple[datetime, str, frozenset[str]] | None:
		from Df.Harness.Meta.TimestampFormatter import TimestampFormatter
		iss = rec if None is not rec else self.__load_issue_record(slug, num, code_repo)
		r: tuple[datetime, str, frozenset[str]] | None = None
		if isinstance(iss, Mapping) and 'closed' != str(iss.get('state') or '').strip().lower() and None is iss.get('closed_at') and None is dfh_issue_parent_num(dict(iss), slug, num):
			created_dt = TimestampFormatter.parse_timestamp(iss.get('created_at'))
			url = f'https://github.com/{slug}/issues/{int(num)}'
			staged_fn = getattr(self.__git_cache, 'staged_paths', None)
			# 2026-12-30
			# "Fix TurnProvenanceRepository counting comment-only xref files in disjointness checks":
			# https://github.com/dmitry-ai/harness/issues/1408
			raw_c, sub_c = self.__issue_committed_pair(code_repo, url)
			raw_s = frozenset(staged_fn(code_repo)) if None is not staged_fn else frozenset()
			from Df.Harness.Tdd.DiffExecutability import DiffExecutability
			sub_s = DiffExecutability.filter_substantive_staged(code_repo, raw_s) if raw_s and isinstance(self.__git_cache, ReadCache) and (code_repo / '.git').exists() else raw_s
			files = (sub_c | sub_s) or (raw_c | raw_s)
			if None is not created_dt and 'defect' == self.__issue_kind(iss) and files:
				r = (created_dt, url, files)
		return r
	# 2026-12-28
	# "Allow post-closure disjoint defect repairs after closed parent-child epics in TurnProvenanceRepository":
	# https://github.com/dmitry-ai/harness/issues/1184
	# @used-by :meth:`TurnProvenanceRepository.__eval_current_repair_chain()`
	# @used-by :meth:`TurnProvenanceRepository.__eval_post_epic_siblings()`
	def __resolve_current_candidate(self, code_repo: Path, slug: str, current_num: int, current_ev: Mapping[str, Any] | None) -> tuple[bool, Any]:
		raw = current_ev if None is not current_ev else self.__load_issue_record(slug, current_num, code_repo)
		cur_rec = raw.get('issue') if isinstance(raw, Mapping) and isinstance(raw.get('issue'), Mapping) else raw
		if not (isinstance(cur_rec, Mapping) and 'closed' == str(cur_rec.get('state', '')).strip().lower()):
			r: tuple[bool, Any] = (True, self.__project_open_tail(code_repo, slug, current_num, rec=cur_rec))
		else:
			staged_fn = getattr(self.__git_cache, 'staged_paths', None)
			has_staged = bool(staged_fn(code_repo)) if None is not staged_fn else False
			r = (False, None if has_staged else self.__project_closed_predecessor(code_repo, slug, current_num, rec=cur_rec))
		return r
	# 2026-12-28
	# "Allow post-closure disjoint defect repairs after closed parent-child epics in TurnProvenanceRepository":
	# https://github.com/dmitry-ai/harness/issues/1184
	# @used-by :meth:`TurnProvenanceRepository.is_post_closure_repair_commit()`
	def __resolve_epic_parent(self, code_repo: Path, slug: str, num: int, slot: Mapping[str, Any] | None=None) -> int | None:
		raw_p = slot.get('parent_number') if isinstance(slot, Mapping) else None
		pnum = raw_p if int is type(raw_p) and raw_p != num else dfh_issue_parent_num(self.__load_issue_record(slug, num, code_repo), slug, num)
		return pnum if None is not pnum and pnum != num else None
	# 2026-12-30
	# "Allow distinct pushed semver release batches in TurnProvenanceRepository":
	# https://github.com/dmitry-ai/harness/issues/1390
	# @used-by :meth:`TurnProvenanceRepository.__is_closed_semver_release_batch()`
	def __semver_release_for_url(self, code_repo: Path, slug: str, url: str, ctx: tuple[Mapping[str, Any], Any, Any, Any, Any]) -> tuple[str, str] | None:
		info, resolve_parent_fn, find_fn, up_fn, tags_fn = ctx
		num, r = (int(info['number']), None)
		if None is resolve_parent_fn(slug, num, require_parent_evidence=False) and None is not self.__closed_interval(self.__load_issue_record(slug, num, code_repo)):
			sha = str(find_fn(code_repo, url, dfh_extract_issue_urls) or '').strip()
			if sha and up_fn(code_repo, sha):
				sem = next((t for t in (tags_fn(code_repo, sha) or ()) if self.__SEMVER_TAG_RE.match(str(t))), '')
				if sem:
					r = (sha, sem)
		return r
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`Df.Harness.Issue.ParentRequirementSpecification.ParentRequirementSpecification.check_commit_requires_parent()`
	# @used-by tests/121–140/123.py::T123::t8
	# @used-by tests/121–140/123.py::T123::t9
	# @used-by tests/21–40/29.py::T29::t12
	# @used-by tests/21–40/29.py::T29::t13
	# @used-by tests/21–40/29.py::T29::t4
	# @used-by tests/21–40/29.py::T29::t5
	def is_post_closure_repair_commit(self, code_repo: Path, slug: str, current_num: int, sibling_nums: Sequence[int], *, current_ev: Mapping[str, Any] | None=None, turn_meta: Mapping[int, Mapping[str, Any]] | None=None, turn_parents: Collection[int] | None=None) -> bool:
		sibs = sorted({int(s) for s in sibling_nums if int(s) != int(current_num)})
		# 2026-12-28
		# "Allow post-closure disjoint defect repairs after closed parent-child epics in TurnProvenanceRepository":
		# https://github.com/dmitry-ai/harness/issues/1184
		if not sibs:
			r = False
		else:
			meta_map = turn_meta or {}
			all_nums = sorted(set(sibs) | {int(n) for n in meta_map if int(n) != int(current_num)})
			epic_groups = self.__collect_epic_groups(all_nums, lambda n: self.__resolve_epic_parent(code_repo, slug, n, meta_map.get(n)), turn_parents or ())
			if not epic_groups:
				preds = self.__project_closed_predecessors(code_repo, slug, sibs)
				r = False if None is preds else self.__eval_current_repair_chain(code_repo, slug, current_num, preds, current_ev)
			else:
				r = self.__eval_post_epic_siblings(code_repo, slug, current_num, (sibs, epic_groups, current_ev))
		return r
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
	# @used-by tests/121–140/123.py::T123::t1
	# @used-by tests/121–140/123.py::T123::t2
	# @used-by tests/121–140/123.py::T123::t3
	# @used-by tests/121–140/123.py::T123::t4
	# @used-by tests/121–140/123.py::T123::t6
	# @used-by tests/21–40/29.py::T29::t14
	# @used-by tests/21–40/29.py::T29::t7
	def unparented_multi_commit_urls(self, code_repo: Path, slug: str, committed_urls: set[str], turn_issues: Mapping[str, dict[str, Any]], workspace_code_repos: set[Path], resolve_parent_fn: Any, *, impl_m_roots: Sequence[str]=()) -> list[str]:
		turn_by_low = self.__repo_turn_issues(slug, turn_issues)
		turn_repo_urls = {u for u in committed_urls if u.lower() in turn_by_low}
		# 2026-12-28
		# "Allow post-closure disjoint defect repairs after closed parent-child epics in TurnProvenanceRepository":
		# https://github.com/dmitry-ai/harness/issues/1184
		unparented = self.__created_unparented_urls(turn_by_low, turn_repo_urls, resolve_parent_fn)
		if 2 > len(turn_repo_urls) or (not unparented):
			r: list[str] = []
		elif 2 <= len(impl_m_roots):
			r = unparented
		elif (turn_parents := self.__turn_issue_parents(turn_by_low, resolve_parent_fn)):
			# 2026-12-29
			# "Exempt external closed standalone repairs alongside closed epics in TurnProvenanceRepository":
			# https://github.com/dmitry-ai/harness/issues/1208
			r = [] if self.__allows_parented_turn_unparented(code_repo, slug, (turn_by_low, turn_repo_urls, resolve_parent_fn, turn_parents), (unparented, workspace_code_repos)) else unparented
		elif dfh_is_external_standalone_defects(self.__root, self.__workspace, workspace_code_repos, list(self.__candidate_repos), dict(turn_issues), resolve_parent_fn, code_repo, slug, turn_repo_urls, turn_parents):
			r = []
		else:
			preds = self.__project_closed_predecessors(code_repo, slug, [int(turn_by_low[u.lower()]['number']) for u in sorted(turn_repo_urls)])
			# 2026-12-30
			# "Allow distinct pushed semver release batches in TurnProvenanceRepository":
			# https://github.com/dmitry-ai/harness/issues/1390
			ok = (None is not preds and self.__is_valid_disjoint_chain(preds, None)) or self.__is_closed_semver_release_batch(code_repo, slug, (turn_by_low, turn_repo_urls, resolve_parent_fn))
			r = [] if ok else unparented
		return r
	# 2026-12-28
	# "Allow post-closure disjoint defect repairs after closed parent-child epics in TurnProvenanceRepository":
	# https://github.com/dmitry-ai/harness/issues/1184
	# @used-by :meth:`TurnProvenanceRepository.__is_external_closed_with_epics()`
	# @used-by :meth:`TurnProvenanceRepository.__project_closed_epic()`
	# @used-by :meth:`TurnProvenanceRepository.__project_closed_epic_child()`
	# @used-by :meth:`TurnProvenanceRepository.__project_closed_predecessor()`
	# @used-by :meth:`TurnProvenanceRepository.__semver_release_for_url()`
	@staticmethod
	def __closed_interval(iss: Mapping[str, Any] | None) -> tuple[datetime, datetime] | None:
		from Df.Harness.Meta.TimestampFormatter import TimestampFormatter
		r: tuple[datetime, datetime] | None = None
		if isinstance(iss, Mapping) and 'closed' == str(iss.get('state', '')).strip().lower():
			c_dt, e_dt = (TimestampFormatter.parse_timestamp(iss.get('created_at')), TimestampFormatter.parse_timestamp(iss.get('closed_at') or iss.get('updated_at')))
			if None is not c_dt and None is not e_dt and c_dt <= e_dt:
				r = (c_dt, e_dt)
		return r
	# 2026-12-28
	# "Allow post-closure disjoint defect repairs after closed parent-child epics in TurnProvenanceRepository":
	# https://github.com/dmitry-ai/harness/issues/1184
	# @used-by :meth:`TurnProvenanceRepository.__allows_post_epic_unparented()`
	# @used-by :meth:`TurnProvenanceRepository.is_post_closure_repair_commit()`
	@staticmethod
	def __collect_epic_groups(nums: Collection[int], parent_of: Any, seed_parents: Collection[int]=()) -> dict[int, set[int]]:
		groups: dict[int, set[int]] = {int(p): set() for p in seed_parents if int is type(p)}
		for num in nums:
			if None is not (pnum := parent_of(num)) and pnum != num:
				groups.setdefault(pnum, set()).add(num)
		return groups
	# 2026-12-28
	# "Allow post-closure disjoint defect repairs after closed parent-child epics in TurnProvenanceRepository":
	# https://github.com/dmitry-ai/harness/issues/1184
	# @used-by :meth:`TurnProvenanceRepository.unparented_multi_commit_urls()`
	@staticmethod
	def __created_unparented_urls(turn_by_low: Mapping[str, dict[str, Any]], turn_repo_urls: set[str], resolve_parent_fn: Any) -> list[str]:
		# 2026-12-29
		# "Exempt external closed standalone repairs alongside closed epics in TurnProvenanceRepository":
		# https://github.com/dmitry-ai/harness/issues/1208
		return [u for u in sorted(turn_repo_urls, key=lambda item: (item.lower(), item)) if 'create' in set(turn_by_low[u.lower()].get('actions') or ()) and None is resolve_parent_fn(turn_by_low[u.lower()]['repo'], int(turn_by_low[u.lower()]['number']))]
	# 2026-12-28
	# "Allow post-closure disjoint defect repairs after closed parent-child epics in TurnProvenanceRepository":
	# https://github.com/dmitry-ai/harness/issues/1184
	# @used-by :meth:`TurnProvenanceRepository.__is_valid_disjoint_chain()`
	# @used-by :meth:`TurnProvenanceRepository.__is_valid_post_epic_chain()`
	@staticmethod
	def __files_disjoint(fsets: Sequence[frozenset[str]]) -> bool:
		return all(fsets) and sum((len(f) for f in fsets)) == len(set().union(*fsets))
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`TurnProvenanceRepository.__eval_current_repair_chain()`
	# @used-by :meth:`TurnProvenanceRepository.unparented_multi_commit_urls()`
	@classmethod
	def __is_valid_disjoint_chain(cls, closed_preds: Sequence[tuple[datetime, datetime, str, str, frozenset[str]]], open_tail: tuple[datetime, str, frozenset[str]] | None) -> bool:
		total = len(closed_preds) + (1 if None is not open_tail else 0)
		if (not closed_preds) or 2 > total:
			r = False
		else:
			ordered = sorted(closed_preds, key=lambda item: (item[0], item[1], item[2]))
			seq_ok = all((ordered[idx - 1][1] < ordered[idx][0] and 'defect' == ordered[idx][3] for idx in range(1, len(ordered))))
			tail_ok = True if None is open_tail else ordered[-1][1] < open_tail[0]
			fsets = [item[4] for item in ordered] + ([open_tail[2]] if None is not open_tail else [])
			# 2026-12-28
			# "Allow post-closure disjoint defect repairs after closed parent-child epics in TurnProvenanceRepository":
			# https://github.com/dmitry-ai/harness/issues/1184
			r = seq_ok and tail_ok and cls.__files_disjoint(fsets)
		return r
	# 2026-12-28
	# "Allow post-closure disjoint defect repairs after closed parent-child epics in TurnProvenanceRepository":
	# https://github.com/dmitry-ai/harness/issues/1184
	# @used-by :meth:`TurnProvenanceRepository.__allows_post_epic_unparented()`
	# @used-by :meth:`TurnProvenanceRepository.__eval_post_epic_siblings()`
	@classmethod
	def __is_valid_post_epic_chain(cls, barrier: tuple[datetime, frozenset[str]], closed_repairs: Sequence[tuple[datetime, datetime, str, str, frozenset[str]]], open_tail: tuple[datetime, str, frozenset[str]] | None) -> bool:
		ordered = sorted(closed_repairs, key=lambda item: (item[0], item[1], item[2]))
		prev_end, seq_ok, fsets = (barrier[0], bool(ordered) or None is not open_tail, [barrier[1]])
		for item in ordered:
			if 'defect' != item[3] or prev_end >= item[0]:
				seq_ok = False
				break
			prev_end = item[1]
			fsets.append(item[4])
		if None is not open_tail:
			seq_ok = seq_ok and prev_end < open_tail[0]
			fsets.append(open_tail[2])
		return seq_ok and cls.__files_disjoint(fsets)
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`TurnProvenanceRepository.__project_closed_predecessor()`
	# @used-by :meth:`TurnProvenanceRepository.__project_open_tail()`
	@staticmethod
	def __issue_kind(rec: Mapping[str, Any]) -> str:
		from Df.Harness.Arch.RegressionGenealogySpecification import RegressionGenealogySpecification
		labels = [str(lb.get('name') if isinstance(lb, Mapping) else lb) for lb in (rec.get('labels') or ())]
		return RegressionGenealogySpecification.classify_issue_kind(str(rec.get('title') or ''), labels)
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
