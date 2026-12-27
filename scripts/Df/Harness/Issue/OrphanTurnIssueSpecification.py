# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
from Df.Harness.Arch.TriageIssuePolicy import TriageIssuePolicy
from Df.Harness.Gate.RepoOwnershipSpecification import RepoOwnershipSpecification
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
from Df.Harness.Issue.Linter import Linter
from Df.Harness.lib.grounding_md import dfh_mask_fenced_lines
from Df.Harness.lib.issue_turn import dfh_load_issue_record
from Df.Harness.lib.problem_issue_urls import dfh_extract_metadata_issue_urls
import json
# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
class OrphanTurnIssueSpecification:
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.audit()`
	# @used-by tests/61–80/73.py::T73::t1
	# @used-by tests/61–80/73.py::T73::t2
	def __init__(self, root: Path, workspace: EvidenceWorkspace, candidate_repos: Sequence[Path]=()) -> None:
		self.__root = Path(root).resolve()
		self.__workspace = workspace
		self.__candidate_repos = tuple(candidate_repos or ())
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :meth:`OrphanTurnIssueSpecification.__metadata_fence_issue_urls()`
	@staticmethod
	def __extract_json_fences(response: str) -> list[str]:
		blocks, buf, marker, width, is_json = ([], [], '', 0, False)
		for _, raw, fenced in dfh_mask_fenced_lines(response):
			if not fenced:
				continue
			s = raw.strip()
			if not marker:
				if s.startswith(('```', '~~~')):
					ch = s[0]
					width = len(s) - len(s.lstrip(ch))
					marker, is_json = (ch, 'json' == s[width:].strip().lower())
			elif s.startswith(marker * width) and (not s.strip(marker)):
				if is_json:
					blocks.append('\n'.join(buf))
				buf, marker, width, is_json = ([], '', 0, False)
			elif is_json:
				buf.append(raw)
		return blocks
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :meth:`OrphanTurnIssueSpecification.find_orphan_open_issues()`
	@staticmethod
	def __is_created_in_turn(info: Mapping[str, Any]) -> bool:
		last = str(info.get('last_action') or '').strip().lower()
		acts = {str(a).strip().lower() for a in (info.get('actions') or ()) if a}
		return 'create' == last or 'create' in acts
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :meth:`OrphanTurnIssueSpecification.find_orphan_open_issues()`
	def __is_deferred_design_parent(self, slug: str, num: int, info: Mapping[str, Any]) -> bool:
		files = self.__workspace.evidence_issue_files(self.__root, slug, f'issue-{num}.json', self.__candidate_repos)
		rec = dfh_load_issue_record(files)
		p_num = self.__resolve_parent(slug, num, rec, info)
		return None is p_num and None is not TriageIssuePolicy.deferred_design_mode(rec if None is not rec else info)
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :meth:`OrphanTurnIssueSpecification.find_orphan_open_issues()`
	def __is_governed_repo(self, slug: str) -> bool:
		if RepoOwnershipSpecification.is_owned_repo(slug):
			r = True
		else:
			local = self.__workspace.find_local_code_repo(slug, project_root=self.__root)
			r = None is not local and RepoGate(local.resolve()).is_issue_tracked()
		return r
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :meth:`OrphanTurnIssueSpecification.find_orphan_open_issues()`
	@classmethod
	def __metadata_fence_issue_urls(cls, response: str | None) -> set[str]:
		urls: set[str] = set()
		for block in cls.__extract_json_fences(response or ''):
			try:
				obj = json.loads(block)
			except ValueError:
				obj = None
			if isinstance(obj, Mapping):
				urls.update((u.rstrip('/').lower() for u in dfh_extract_metadata_issue_urls(obj)))
		return urls
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :meth:`OrphanTurnIssueSpecification.__is_deferred_design_parent()`
	@staticmethod
	def __resolve_parent(slug: str, num: int, rec: Mapping[str, Any] | None, info: Mapping[str, Any]) -> int | None:
		raw_p = (rec or {}).get('parent_number') if isinstance(rec, Mapping) else None
		cand = raw_p if int is type(raw_p) else info.get('parent_number')
		if int is type(cand) and cand != num:
			r: int | None = cand
		else:
			body = str((rec or {}).get('body') or '') if isinstance(rec, Mapping) else ''
			parsed = Linter.extract_parent_number(body, slug) if body else None
			r = parsed if None is not parsed and parsed != num else None
		return r
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :meth:`OrphanTurnIssueSpecification.find_orphan_open_issues()`
	def __touched_repo_slugs(self, repo_touched: Mapping[Path, set[str]]) -> set[str]:
		slugs: set[str] = set()
		for code_repo, rels in (repo_touched or {}).items():
			if rels and (slug := self.__workspace.origin_repo_slug(code_repo)):
				slugs.add(slug.lower())
		return slugs
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.audit()`
	# @used-by tests/61–80/73.py::T73::t1
	# @used-by tests/61–80/73.py::T73::t2
	def find_orphan_open_issues(self, turn_issues: Mapping[str, Any], repo_touched: Mapping[Path, set[str]], response: str | None) -> list[str]:
		touched = self.__touched_repo_slugs(repo_touched)
		meta_urls = self.__metadata_fence_issue_urls(response)
		errs: list[str] = []
		for url, info in sorted((turn_issues or {}).items()):
			if not isinstance(info, Mapping) or (not self.__is_created_in_turn(info)):
				continue
			slug, num = (str(info.get('repo') or '').strip(), int(info.get('number') or 0))
			if (not slug) or 0 >= num or slug.lower() in touched or url.rstrip('/').lower() in meta_urls:
				continue
			eff_state = str(self.__workspace.evidence_issue_state(self.__root, slug, num, self.__candidate_repos) or info.get('state') or 'open').strip().lower()
			if 'open' == eff_state and self.__is_governed_repo(slug) and (not self.__is_deferred_design_parent(slug, num, info)):
				errs.append(f'EXEC-5 / ORPHAN_OPEN_TURN_ISSUE: Active turn created open GitHub issue {url} in untouched repository {slug} with zero committed/touched files; close it as completed/not_planned or document it in problem metadata before answer-prepare')
		return errs