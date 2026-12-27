# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Iterable, Mapping, Sequence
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
# 2026-12-27
# "Close orphan open issue blind spot in touched repositories":
# https://github.com/dmitry-ai/harness/issues/1081
from Df.Harness.lib.shell import dfh_parse_issue_url
import json
# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
class OrphanTurnIssueSpecification:
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :meth:`Df.Harness.Completion.PrimaryDeliverableCheckpoint.PrimaryDeliverableCheckpoint.__eval_spec_orphans()`
	# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.audit()`
	# @used-by tests/61–80/73.py::T73::t1
	# @used-by tests/61–80/73.py::T73::t2
	def __init__(self, root: Path, workspace: EvidenceWorkspace, candidate_repos: Sequence[Path]=()) -> None:
		self.__root = Path(root).resolve()
		self.__workspace = workspace
		self.__candidate_repos = tuple(candidate_repos or ())
	# 2026-12-27
	# "Close orphan open issue blind spot in touched repositories":
	# https://github.com/dmitry-ai/harness/issues/1081
	# @used-by :meth:`OrphanTurnIssueSpecification.build_exempt_urls()`
	def __committed_parent_urls(self, raw: Sequence[str], cfg: Mapping[str, Any]) -> set[str]:
		resolve_fn = cfg.get('resolve_parent')
		info_map = {str(k).strip().rstrip('/').lower(): v for k, v in (cfg.get('turn_issues') or {}).items() if isinstance(v, Mapping)}
		parents: set[str] = set()
		for c_url in raw:
			if None is not (parsed := dfh_parse_issue_url(c_url)):
				pnum = resolve_fn(parsed[0], parsed[1], require_parent_evidence=False) if callable(resolve_fn) else self.__resolve_parent_for_url(parsed[0], parsed[1], info_map.get(c_url.lower()) or {})
				if None is not pnum:
					parents.add(f'https://github.com/{parsed[0]}/issues/{pnum}'.lower())
		return parents
	# 2026-12-27
	# "Close orphan open issue blind spot in touched repositories":
	# https://github.com/dmitry-ai/harness/issues/1081
	# @used-by :meth:`OrphanTurnIssueSpecification.build_exempt_urls()`
	@staticmethod
	def __deferred_exempt_urls(deferred: Sequence[Any], turn: Mapping[str, Any] | None, turn_state: Mapping[str, Any] | None) -> set[str]:
		out: set[str] = set()
		if deferred:
			from Df.Harness.Grounding.ScopeDeferralEvaluator import ScopeDeferralEvaluator
			has_consent = None is not ScopeDeferralEvaluator.find_explicit_stop_consent(turn, turn_state)
			for item in (it for it in deferred if isinstance(it, Mapping)):
				out.update((str(c).strip().rstrip('/').lower() for c in (item.get('children') or ()) if str(c or '').strip()))
				if has_consent and str(item.get('parent_url') or '').strip():
					out.add(str(item['parent_url']).strip().rstrip('/').lower())
		return out
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :meth:`OrphanTurnIssueSpecification.metadata_fence_issue_urls()`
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
	# 2026-12-27
	# "Close orphan open issue blind spot in touched repositories":
	# https://github.com/dmitry-ai/harness/issues/1081
	# @used-by :meth:`OrphanTurnIssueSpecification.evaluate()`
	@staticmethod
	def __format_violation(url: str, slug: str, touched: set[str]) -> str:
		scope = f'repository {slug} with zero committed files' if slug.lower() in touched else f'untouched repository {slug} with zero committed/touched files'
		return f'EXEC-5 / ORPHAN_OPEN_TURN_ISSUE: Active turn created open GitHub issue {url} in {scope}; close it as completed/not_planned or document it in problem metadata before answer-prepare'
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :meth:`OrphanTurnIssueSpecification.evaluate()`
	@staticmethod
	def __is_created_in_turn(info: Mapping[str, Any]) -> bool:
		last = str(info.get('last_action') or '').strip().lower()
		acts = {str(a).strip().lower() for a in (info.get('actions') or ()) if a}
		return 'create' == last or 'create' in acts
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :meth:`OrphanTurnIssueSpecification.evaluate()`
	def __is_deferred_design_parent(self, slug: str, num: int, info: Mapping[str, Any]) -> bool:
		files = self.__workspace.evidence_issue_files(self.__root, slug, f'issue-{num}.json', self.__candidate_repos)
		rec = dfh_load_issue_record(files)
		p_num = self.__resolve_parent(slug, num, rec, info)
		return None is p_num and None is not TriageIssuePolicy.deferred_design_mode(rec if None is not rec else info)
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :meth:`OrphanTurnIssueSpecification.evaluate()`
	def __is_governed_repo(self, slug: str) -> bool:
		if RepoOwnershipSpecification.is_owned_repo(slug):
			r = True
		else:
			local = self.__workspace.find_local_code_repo(slug, project_root=self.__root)
			r = None is not local and RepoGate(local.resolve()).is_issue_tracked()
		return r
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :meth:`OrphanTurnIssueSpecification.__is_deferred_design_parent()`
	# @used-by :meth:`OrphanTurnIssueSpecification.__resolve_parent_for_url()`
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
	# 2026-12-27
	# "Close orphan open issue blind spot in touched repositories":
	# https://github.com/dmitry-ai/harness/issues/1081
	# @used-by :meth:`OrphanTurnIssueSpecification.__committed_parent_urls()`
	def __resolve_parent_for_url(self, slug: str, num: int, info: Mapping[str, Any]) -> int | None:
		files = self.__workspace.evidence_issue_files(self.__root, slug, f'issue-{num}.json', self.__candidate_repos)
		return self.__resolve_parent(slug, num, dfh_load_issue_record(files), info)
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :meth:`OrphanTurnIssueSpecification.evaluate()`
	def __touched_repo_slugs(self, repo_touched: Mapping[Path, set[str]]) -> set[str]:
		slugs: set[str] = set()
		for code_repo, rels in (repo_touched or {}).items():
			if rels and (slug := self.__workspace.origin_repo_slug(code_repo)):
				slugs.add(slug.lower())
		return slugs
	# 2026-12-27
	# "Close orphan open issue blind spot in touched repositories":
	# https://github.com/dmitry-ai/harness/issues/1081
	# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.audit()`
	def audit_turn(self, auditor: Any, committed_by_repo: Mapping[Path, set[str]]) -> list[str]:
		committed = [u for urls in (committed_by_repo or {}).values() for u in (urls or ())]
		exempt = self.build_exempt_urls(committed, getattr(auditor, 'deferred_children', ()) or (), {'resolve_parent': auditor.resolve_parent_number, 'turn': auditor.turn, 'turn_state': auditor.turn_state})
		orphans, errs = self.evaluate(auditor.turn_issues, {'exempt_urls': exempt, 'repo_touched': auditor.repo_touched, 'response': auditor.response})
		auditor.violations.extend(errs)
		return orphans
	# 2026-12-27
	# "Close orphan open issue blind spot in touched repositories":
	# https://github.com/dmitry-ai/harness/issues/1081
	# @used-by :meth:`Df.Harness.Completion.PrimaryDeliverableCheckpoint.PrimaryDeliverableCheckpoint.__eval_spec_orphans()`
	# @used-by :meth:`OrphanTurnIssueSpecification.audit_turn()`
	def build_exempt_urls(self, committed_urls: Iterable[str], deferred: Sequence[Any], ctx: Mapping[str, Any] | None=None) -> set[str]:
		cfg = ctx if isinstance(ctx, Mapping) else {}
		raw = [str(u).strip().rstrip('/') for u in (committed_urls or ()) if str(u or '').strip()]
		exempt = {u.lower() for u in raw}
		exempt.update(self.__committed_parent_urls(raw, cfg))
		exempt.update(self.__deferred_exempt_urls(deferred, cfg.get('turn'), cfg.get('turn_state')))
		return exempt
	# 2026-12-27
	# "Close orphan open issue blind spot in touched repositories":
	# https://github.com/dmitry-ai/harness/issues/1081
	# @used-by :meth:`OrphanTurnIssueSpecification.audit_turn()`
	# @used-by :meth:`OrphanTurnIssueSpecification.find_orphan_open_issues()`
	# @used-by :meth:`OrphanTurnIssueSpecification.find_orphan_open_urls()`
	# @used-by tests/61–80/73.py::T73::t2
	def evaluate(self, turn_issues: Mapping[str, Any], ctx: Mapping[str, Any] | None=None) -> tuple[list[str], list[str]]:
		cfg = ctx if isinstance(ctx, Mapping) else {}
		touched = self.__touched_repo_slugs(cfg.get('repo_touched') or {})
		meta_urls = self.metadata_fence_issue_urls(cfg.get('response'))
		exempt = {str(u).strip().rstrip('/').lower() for u in (cfg.get('exempt_urls') or ()) if str(u or '').strip()}
		orphans, errs = ([], [])
		for url, info in sorted((turn_issues or {}).items()):
			if not isinstance(info, Mapping) or (not self.__is_created_in_turn(info)):
				continue
			slug, num, u_low = (str(info.get('repo') or '').strip(), int(info.get('number') or 0), url.rstrip('/').lower())
			if ((not slug) or 0 >= num) and None is not (parsed := dfh_parse_issue_url(url)):
				slug, num = parsed
			if (not slug) or 0 >= num or u_low in meta_urls or u_low in exempt:
				continue
			eff_state = str(self.__workspace.evidence_issue_state(self.__root, slug, num, self.__candidate_repos) or info.get('state') or 'open').strip().lower()
			if 'open' == eff_state and self.__is_governed_repo(slug) and (not self.__is_deferred_design_parent(slug, num, info)):
				orphans.append(url)
				errs.append(self.__format_violation(url, slug, touched))
		return (orphans, errs)
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by tests/61–80/73.py::T73::t1
	# @used-by tests/61–80/73.py::T73::t2
	def find_orphan_open_issues(self, turn_issues: Mapping[str, Any], repo_touched: Mapping[Path, set[str]], response: str | None) -> list[str]:
		# 2026-12-27
		# "Close orphan open issue blind spot in touched repositories":
		# https://github.com/dmitry-ai/harness/issues/1081
		return self.evaluate(turn_issues, {'repo_touched': repo_touched, 'response': response})[1]
	# 2026-12-27
	# "Close orphan open issue blind spot in touched repositories":
	# https://github.com/dmitry-ai/harness/issues/1081
	# @used-by :meth:`Df.Harness.Completion.PrimaryDeliverableCheckpoint.PrimaryDeliverableCheckpoint.__eval_spec_orphans()`
	def find_orphan_open_urls(self, turn_issues: Mapping[str, Any], ctx: Mapping[str, Any] | None=None) -> list[str]:
		return self.evaluate(turn_issues, ctx)[0]
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# 2026-12-27
	# "Close orphan open issue blind spot in touched repositories":
	# https://github.com/dmitry-ai/harness/issues/1081
	# @used-by :meth:`Df.Harness.Completion.PrimaryDeliverableCheckpoint.PrimaryDeliverableCheckpoint.__filter_response_fences()`
	# @used-by :meth:`OrphanTurnIssueSpecification.evaluate()`
	@classmethod
	def metadata_fence_issue_urls(cls, response: str | None) -> set[str]:
		urls: set[str] = set()
		for block in cls.__extract_json_fences(response or ''):
			try:
				obj = json.loads(block)
			except ValueError:
				obj = None
			if isinstance(obj, Mapping):
				urls.update((u.rstrip('/').lower() for u in dfh_extract_metadata_issue_urls(obj)))
		return urls