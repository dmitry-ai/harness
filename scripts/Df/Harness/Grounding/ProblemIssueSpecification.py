# 2026-11-28 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
# 2026-12-05 "Allow continuation blocked reports and progress-aware ThrashCircuitState": https://github.com/dmitry-ai/harness/issues/548
from Df.Harness.Grounding.ContinuationBlockerSpecification import ContinuationBlockerSpecification
# 2026-12-02 "Admit unreported same-conversation issues in ProblemIssueSpecification": https://github.com/dmitry-ai/harness/issues/523
from Df.Harness.Grounding.DeliveredIssueTracker import DeliveredIssueTracker
# 2026-12-02 "Implement TurnIssueDisclosureSpecification and bidirectional DOC-5 issue completeness": https://github.com/dmitry-ai/harness/issues/515
from Df.Harness.Grounding.Doc5RequirementChecker import Doc5RequirementChecker
from Df.Harness.lib.issue_turn import dfh_active_turn_state_issues, dfh_has_tracked_children, dfh_is_temp_path, dfh_issue_created_at, dfh_issue_evidence_files, dfh_issue_parent_num, dfh_issue_trace_meta, dfh_load_issue_record, dfh_workspace_repo_slugs
# 2026-12-14 "Enforce HypothesisCoverageSpec traceability and multi-issue problem metadata": https://github.com/dmitry-ai/harness/issues/455
from Df.Harness.lib.problem_issue_urls import dfh_parse_github_issue_url, dfh_unpack_metadata_issue_fields
import re
# 2026-11-28 "Implement hierarchical mixed-turn DOC-5 parser and problem-issue specification": https://github.com/dmitry-ai/harness/issues/428
_REQ_URL_RE = re.compile(r'https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/issues/\d+', re.I)
# @used-by :meth:`Df.Harness.Grounding.DfAnalysisValidator.DfAnalysisValidator.__check_issue_entries()`
class ProblemIssueSpecification:
	# 2026-12-02 "Implement TurnIssueDisclosureSpecification and bidirectional DOC-5 issue completeness": https://github.com/dmitry-ai/harness/issues/515
	# 2026-12-05 "Allow continuation blocked reports and progress-aware ThrashCircuitState": https://github.com/dmitry-ai/harness/issues/548
	# 2026-12-07 "Implement triage split and zero-subprocess regression genealogy": https://github.com/dmitry-ai/harness/issues/579
	# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
	# @used-by :meth:`Df.Harness.Aspect.Checks.Exec5ProblemIssueCheck.Exec5ProblemIssueCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Grounding.DfAnalysisValidator.DfAnalysisValidator.__check_issue_entries()`
	# @used-by :meth:`Df.Harness.Meta.Builders.Builders.__validate_default_problem_issues()`
	# @used-by :meth:`test_blocked_report_code_workspace.BlockedReportCodeWorkspaceTests.test_continuation_blocked_report_rejects_foreign_issue_on_normal_and_mixed_problem_reports()`
	# @used-by :meth:`test_cross_repo_null_issue_and_problem_metadata_cli.CrossRepoNullIssueAndProblemMetadataCliTests.test_02_df_analysis_and_problem_spec_reject_null_issue_with_github_source_project_path()`
	# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_05_problem_issue_spec_validates_additional_issues_and_omission_disclosure()`
	# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_07_r2_mode_consistency_numeric_tier2_multirepo_and_null_guard()`
	def __init__(self, entries: list[dict[str, Any]], *, root: Path | str | None=None, turn: dict[str, Any] | None=None, turn_state: dict[str, Any] | None=None, requests: list | tuple=(), schema_mode: str='problem', strict_evidence: bool=False, conversation_id: str | None=None, native: dict[str, Any] | None=None, check_completeness: bool=False, blocked_report: bool=False, allow_triage_only: bool=False, allow_design_draft: bool=False) -> None:
		self.__entries = entries
		self.__root = Path(root).resolve() if None is not root and str(root).strip() else None
		self.__turn = turn if isinstance(turn, dict) else None
		self.__turn_state = turn_state if isinstance(turn_state, dict) else None
		self.__requests = requests
		self.__schema_mode = schema_mode
		self.__strict_evidence = bool(strict_evidence)
		self.__native = native if isinstance(native, dict) else None
		self.__check_completeness = bool(check_completeness)
		self.__blocked_report = bool(blocked_report)
		self.__allow_triage_only = bool(allow_triage_only)
		self.__allow_design_draft = bool(allow_design_draft)
		# 2026-12-02 "Admit unreported same-conversation issues in ProblemIssueSpecification": https://github.com/dmitry-ai/harness/issues/523
		raw_cid = conversation_id or (self.__turn_state.get('conversation_id') if None is not self.__turn_state else '') or (self.__native.get('conversation_id') if None is not self.__native else '')
		self.__cid = str(raw_cid or '').strip()
	# @used-by :meth:`ProblemIssueSpecification.__state_created_items()`
	@staticmethod
	def __action_is_create(entry: dict[str, Any]) -> bool:
		last_act = str(entry.get('last_action') or '').strip().lower()
		acts = [str(a).strip().lower() for a in (entry.get('actions') or ())]
		return 'create' == last_act or 'create' in acts
	# 2026-12-02 "Implement TurnIssueDisclosureSpecification and bidirectional DOC-5 issue completeness": https://github.com/dmitry-ai/harness/issues/515
	# @used-by :meth:`ProblemIssueSpecification.__check_omitted_created_issues()`
	@staticmethod
	def __action_step_map(turn: dict[str, Any] | None) -> dict[str, int]:
		out: dict[str, int] = {}
		for act in (turn or {}).get('issue_actions') or ():
			if isinstance(act, dict) and 'create' == str(act.get('action') or '').strip().lower() and int is type(act.get('step')):
				url = str(act.get('url') or '').strip()
				if (not url) and act.get('repo') and act.get('number'):
					repo_s, num_s = (act['repo'], act['number'])
					url = f'https://github.com/{repo_s}/issues/{num_s}'
				if url:
					out[url.rstrip('/').lower()] = int(act['step'])
		return out
	# 2026-12-02 "Admit unreported same-conversation issues in ProblemIssueSpecification": https://github.com/dmitry-ai/harness/issues/523
	# @used-by :meth:`ProblemIssueSpecification.__check_provenance()`
	@staticmethod
	def __check_cross_turn_provenance(prefix: str, url: str, norm_url: str, iss_obj: dict[str, Any], active_cid: str, issue_cid: str, tracker: DeliveredIssueTracker, errs: list[str]) -> None:
		same_conv_prior = bool(active_cid and issue_cid and issue_cid.lower() == active_cid.lower() and (not tracker.is_same_turn(iss_obj)))
		if not same_conv_prior:
			errs.append(f'{prefix}DOC-5 / FOREIGN_PROBLEM_ISSUE: Newly discovered problem cites {url}, which was not created in the active turn (open a new dedicated parent issue)')
		elif tracker.was_reported(norm_url):
			errs.append(f'{prefix}DOC-5 / FOREIGN_PROBLEM_ISSUE: GitHub issue {url} was already reported in a prior delivered turn of conversation {active_cid} (open a new dedicated parent issue)')
	# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
	# 2026-12-14 "Enforce HypothesisCoverageSpec traceability and multi-issue problem metadata": https://github.com/dmitry-ai/harness/issues/455
	# @used-by :meth:`ProblemIssueSpecification.__check_single_url()`
	@classmethod
	def __check_evidence(cls, prefix: str, url: str, norm_url: str, repo_slug: str, num: int, ctx: dict[str, Any], errs: list[str], *, entry_mode: str | None=None) -> tuple[bool, str | None]:
		iss_obj = dfh_load_issue_record(cls.find_evidence_files(ctx['root'], repo_slug, num))
		if None is iss_obj:
			errs.append(f'{prefix}DOC-5 / UNVERIFIED_PROBLEM_ISSUE: GitHub issue {url} has no local saved Evidence JSON (issue-{num}.json); create or fetch it via df_github_issue.py first')
			r: tuple[bool, str | None] = (False, None)
		else:
			cls.__check_issue_state_and_parent(prefix, url, repo_slug, num, iss_obj, errs)
			from Df.Harness.Arch.TriageIssuePolicy import TriageIssuePolicy
			iss_mode = TriageIssuePolicy.deferred_design_mode(iss_obj)
			eff_mode = iss_mode or (str(entry_mode or '').strip().lower() or None)
			def_err = TriageIssuePolicy.deferred_design_evidence_error(eff_mode, url, allow_triage_only=bool(ctx.get('allow_triage_only')), allow_design_draft=bool(ctx.get('allow_design_draft')))
			if None is not def_err:
				errs.append(f'{prefix}{def_err}')
			cls.__check_provenance(prefix, url, norm_url, iss_obj, ctx, errs)
			r = (True, iss_mode)
		return r
	# 2026-12-14 "Enforce HypothesisCoverageSpec traceability and multi-issue problem metadata": https://github.com/dmitry-ai/harness/issues/455
	# @used-by :meth:`ProblemIssueSpecification.__check_evidence()`
	@staticmethod
	def __check_issue_state_and_parent(prefix: str, url: str, repo_slug: str, num: int, iss_obj: dict[str, Any], errs: list[str]) -> None:
		state = str(iss_obj.get('state') or '').strip().lower()
		if 'open' != state:
			st_lbl = state or 'unknown'
			errs.append(f'{prefix}DOC-5 / CLOSED_PROBLEM_ISSUE: GitHub issue {url} has state "{st_lbl}" (must be "open")')
		pnum = dfh_issue_parent_num(iss_obj, repo_slug, num)
		if None is not pnum:
			errs.append(f'{prefix}DOC-5 / CHILD_PROBLEM_ISSUE: GitHub issue {url} is a child subtask of #{pnum}; problem metadata requires an unparented parent issue')
	# 2026-12-10 "Enforce cross-repository DOC-5 issue ownership and problem-metadata conversation binding": https://github.com/dmitry-ai/harness/issues/658
	# @used-by :meth:`ProblemIssueSpecification.validate()`
	@classmethod
	def __check_null_policy(cls, entries: list[dict[str, Any]], root: Path | None, schema_mode: str, errs: list[str]) -> None:
		ws_gh = cls.has_github_repo(root)
		if 'mixed_problem' == schema_mode:
			for entry in entries:
				if None is entry.get('issue') and cls.__entry_has_github_repo(entry, ws_gh):
					errs.append(f"{entry.get('prefix') or ''}DOC-5 / NULL_PROBLEM_ISSUE: Problem metadata \"Issue\" cannot be null in a GitHub-tracked workspace or Source Project; open a dedicated open parent GitHub issue first")
		elif cls.__has_all_null_github_tracks(entries, ws_gh):
			errs.append('DOC-5 / NULL_PROBLEM_ISSUE: Problem analysis in a GitHub-tracked workspace or Source Project cannot set "Issue": null on every track; cite an open parent GitHub issue for the primary defect')
	# 2026-12-02 "Implement TurnIssueDisclosureSpecification and bidirectional DOC-5 issue completeness": https://github.com/dmitry-ai/harness/issues/515
	# @used-by :meth:`ProblemIssueSpecification.validate()`
	def __check_omitted_created_issues(self, seen: set[str], ctx: dict[str, Any], errs: list[str]) -> None:
		ws_slugs = self.workspace_repo_slugs(self.__root)
		is_ro = self.__is_readonly_turn()
		fail_step, fail_ts = Doc5RequirementChecker.failure_anchor(self.__turn, self.__native, turn_state=self.__turn_state)
		if ws_slugs and (is_ro or None is not fail_step or None is not fail_ts):
			step_map = self.__action_step_map(self.__turn)
			state_items = ctx['state_created']
			for norm_url in sorted(ctx['created_urls'] - seen):
				if norm_url not in ctx['requested_urls']:
					clean = self.__omitted_defect_url(norm_url, ws_slugs, is_ro, fail_step, fail_ts, step_map, state_items.get(norm_url))
					if None is not clean:
						errs.append(f'DOC-5 / OMITTED_CREATED_PROBLEM_ISSUE: Open parent GitHub issue {clean} created in the active turn is omitted from problem report metadata')
	# 2026-12-14 "Enforce HypothesisCoverageSpec traceability and multi-issue problem metadata": https://github.com/dmitry-ai/harness/issues/455
	# @used-by :meth:`ProblemIssueSpecification.validate()`
	@classmethod
	def __check_one_issue(cls, entry: dict[str, Any], seen: set[str], ctx: dict[str, Any], errs: list[str]) -> None:
		prefix = str(entry.get('prefix') or '')
		items, struct_errs = dfh_unpack_metadata_issue_fields(entry.get('issue'), entry.get('additional_issues'), prefix=prefix)
		errs.extend(struct_errs)
		entry_mode = str(entry.get('mode') or '').strip().lower() or None
		ev_modes: list[str | None] = []
		for field_name, raw_url in items:
			found, iss_mode = cls.__check_single_url(prefix, raw_url, seen, ctx, errs, entry_mode=entry_mode, field_name=field_name)
			if found:
				ev_modes.append(iss_mode)
		if entry_mode in ('triage_only', 'design_draft') and any((None is not m and m != entry_mode for m in ev_modes)):
			errs.append(f'{prefix}DOC-5 / INCONSISTENT_PROBLEM_MODE: Problem metadata Mode {entry_mode!r} conflicts with saved issue deferred-design mode')
		if 1 < len(set(ev_modes)):
			errs.append(f'{prefix}DOC-5 / INCONSISTENT_PROBLEM_MODE: Problem metadata URLs resolve to conflicting deferred-design modes: {sorted((str(m) for m in set(ev_modes)))}')
	# 2026-12-02 "Admit unreported same-conversation issues in ProblemIssueSpecification": https://github.com/dmitry-ai/harness/issues/523
	# 2026-12-05 "Allow continuation blocked reports and progress-aware ThrashCircuitState": https://github.com/dmitry-ai/harness/issues/548
	# @used-by :meth:`ProblemIssueSpecification.__check_evidence()`
	@classmethod
	def __check_provenance(cls, prefix: str, url: str, norm_url: str, iss_obj: dict[str, Any], ctx: dict[str, Any], errs: list[str]) -> None:
		if norm_url not in (ctx['requested_urls'] | ctx.get('continuation_blocker_urls', frozenset())):
			active_cid = ctx['active_cid']
			issue_cid, _ = dfh_issue_trace_meta(iss_obj)
			if active_cid and issue_cid and issue_cid.lower() != active_cid.lower():
				errs.append(f'{prefix}DOC-5 / FOREIGN_PROBLEM_ISSUE: GitHub issue {url} belongs to foreign conversation {issue_cid} (active conversation: {active_cid})')
			elif 'mixed_problem' == ctx['schema_mode'] and ctx['has_turn'] and (norm_url not in ctx['created_urls']):
				cls.__check_cross_turn_provenance(prefix, url, norm_url, iss_obj, active_cid, issue_cid, ctx['delivered_tracker'], errs)
	# 2026-12-14 "Enforce HypothesisCoverageSpec traceability and multi-issue problem metadata": https://github.com/dmitry-ai/harness/issues/455
	# @used-by :meth:`ProblemIssueSpecification.__check_one_issue()`
	@classmethod
	def __check_single_url(cls, prefix: str, raw_url: object, seen: set[str], ctx: dict[str, Any], errs: list[str], *, entry_mode: str | None=None, field_name: str='Issue') -> tuple[bool, str | None]:
		r: tuple[bool, str | None] = (False, None)
		parsed = cls.parse_issue_url(raw_url)
		if None is parsed:
			if 'Issue' == field_name:
				errs.append(f'{prefix}DOC-5 / df-analysis: Problem metadata "Issue" must be a valid GitHub issue URL or null (non-GitHub workspace)')
			else:
				errs.append(f'{prefix}DOC-5 / df-analysis: Problem metadata "Additional Issues" entries must be valid GitHub issue URLs (null is forbidden)')
		else:
			repo_slug, num, clean_url = parsed
			norm_url = clean_url.lower()
			if norm_url in seen:
				errs.append(f'{prefix}DOC-5 / DUPLICATE_PROBLEM_ISSUE: GitHub issue {clean_url} is duplicated across problem metadata; each issue URL must appear once')
			else:
				seen.add(norm_url)
				if ctx['enforce_evidence']:
					r = cls.__check_evidence(prefix, clean_url, norm_url, repo_slug, num, ctx, errs, entry_mode=entry_mode)
		return r
	# 2026-12-05 "Allow continuation blocked reports and progress-aware ThrashCircuitState": https://github.com/dmitry-ai/harness/issues/548
	# @used-by :meth:`ProblemIssueSpecification.validate()`
	def __continuation_blocker_urls(self) -> set[str]:
		return ContinuationBlockerSpecification(self.__root).active_blocker_urls() if self.__blocked_report and 'problem' == self.__schema_mode else set()
	# 2026-12-10 "Enforce cross-repository DOC-5 issue ownership and problem-metadata conversation binding": https://github.com/dmitry-ai/harness/issues/658
	# @used-by :meth:`ProblemIssueSpecification.__check_null_policy()`
	# @used-by :meth:`ProblemIssueSpecification.__has_all_null_github_tracks()`
	@classmethod
	def __entry_has_github_repo(cls, entry: dict[str, Any], ws_gh: bool) -> bool:
		sp = entry.get('source_project')
		raw_p = sp.get('Path') if isinstance(sp, dict) else None
		src_ok = isinstance(raw_p, str) and bool(raw_p.strip()) and Path(raw_p.strip()).is_absolute()
		return ws_gh or (src_ok and cls.has_github_repo(raw_p.strip()))
	# 2026-12-10 "Enforce cross-repository DOC-5 issue ownership and problem-metadata conversation binding": https://github.com/dmitry-ai/harness/issues/658
	# @used-by :meth:`ProblemIssueSpecification.__check_null_policy()`
	@classmethod
	def __has_all_null_github_tracks(cls, entries: list[dict[str, Any]], ws_gh: bool) -> bool:
		return bool(entries) and all((None is e.get('issue') for e in entries)) and any((cls.__entry_has_github_repo(e, ws_gh) for e in entries))
	# @used-by :meth:`ProblemIssueSpecification.validate()`
	@staticmethod
	def __has_local_evidence_dir(root: Path | None) -> bool:
		return None is not root and any(((root / rel).is_dir() for rel in ('\ua616/KB/Evidence/GitHub', '_/\ua616/KB/Evidence/GitHub')))
	# 2026-12-02 "Implement TurnIssueDisclosureSpecification and bidirectional DOC-5 issue completeness": https://github.com/dmitry-ai/harness/issues/515
	# @used-by :meth:`ProblemIssueSpecification.__is_readonly_turn()`
	@staticmethod
	def __is_non_meta_touched_path(root: Path | None, raw_p: str) -> bool:
		from Df.Harness.Git.WorktreePathResolver import WorktreePathResolver
		from Df.Harness.lib.issue import dfh_is_excluded_meta_rel
		p = Path(raw_p.strip())
		abs_p = p.resolve() if p.is_absolute() else ((root / p).resolve() if None is not root else p)
		if None is not WorktreePathResolver(abs_p, lambda r: (r / '.git').exists()).resolve():
			r = True
		else:
			rel = raw_p.strip()
			if None is not root:
				try:
					rel = abs_p.relative_to(root).as_posix()
				except ValueError:
					pass
			r = not dfh_is_excluded_meta_rel(rel)
		return r
	# 2026-12-02 "Implement TurnIssueDisclosureSpecification and bidirectional DOC-5 issue completeness": https://github.com/dmitry-ai/harness/issues/515
	# @used-by :meth:`ProblemIssueSpecification.__omitted_defect_url()`
	def __is_open_own_defect_parent(self, repo_slug: str, num: int, iss_obj: dict[str, Any] | None, issue_cid: str) -> bool:
		own = (not self.__cid) or (not issue_cid) or issue_cid.lower() == self.__cid.lower()
		is_open = isinstance(iss_obj, dict) and 'open' == str(iss_obj.get('state') or '').strip().lower()
		return own and is_open and None is dfh_issue_parent_num(iss_obj, repo_slug, num) and (not dfh_has_tracked_children(self.__root, repo_slug, num, self.__turn, self.__turn_state, active_cid=self.__cid))
	# 2026-12-02 "Implement TurnIssueDisclosureSpecification and bidirectional DOC-5 issue completeness": https://github.com/dmitry-ai/harness/issues/515
	# @used-by :meth:`ProblemIssueSpecification.__check_omitted_created_issues()`
	def __is_readonly_turn(self) -> bool:
		has_non_meta = any((self.__is_non_meta_touched_path(self.__root, t) for t in ((self.__turn or {}).get('touched_files') or ()) if isinstance(t, str) and t.strip()))
		turn_w = sum((1 for e in ((self.__turn or {}).get('issue_first_events') or ()) if isinstance(e, dict) and 'code_write' == e.get('kind')))
		repos = ((self.__turn_state or {}).get('issue_first_check') or {}).get('repos') if isinstance(self.__turn_state, dict) else None
		state_w = sum((int(v.get('code_write_count') or 0) for v in repos.values() if isinstance(v, dict))) if isinstance(repos, dict) else 0
		return (not has_non_meta) and 0 == max(turn_w, state_w)
	# 2026-12-02 "Implement TurnIssueDisclosureSpecification and bidirectional DOC-5 issue completeness": https://github.com/dmitry-ai/harness/issues/515
	# @used-by :meth:`ProblemIssueSpecification.__omitted_defect_url()`
	@staticmethod
	def __matches_failure_anchor(act_step: int | None, iss_obj: dict[str, Any] | None, state_item: dict[str, Any] | None, fail_step: int | None, fail_ts: Any) -> bool:
		if None is not fail_step:
			r = int is type(act_step) and act_step >= fail_step
		elif None is not fail_ts:
			iss_ts = dfh_issue_created_at(iss_obj, state_item)
			r = None is not iss_ts and iss_ts >= fail_ts
		else:
			r = False
		return r
	# 2026-12-02 "Implement TurnIssueDisclosureSpecification and bidirectional DOC-5 issue completeness": https://github.com/dmitry-ai/harness/issues/515
	# @used-by :meth:`ProblemIssueSpecification.__check_omitted_created_issues()`
	def __omitted_defect_url(self, norm_url: str, ws_slugs: set[str], is_ro: bool, fail_step: int | None, fail_ts: Any, step_map: dict[str, int], state_item: dict[str, Any] | None) -> str | None:
		r: str | None = None
		parsed = self.parse_issue_url(norm_url)
		if None is not parsed and parsed[0].lower() in ws_slugs:
			repo_slug, num, clean_url = parsed
			iss_obj = dfh_load_issue_record(self.find_evidence_files(self.__root, repo_slug, num))
			issue_cid, trace_step = dfh_issue_trace_meta(iss_obj)
			if self.__is_open_own_defect_parent(repo_slug, num, iss_obj, issue_cid):
				act_step = step_map.get(norm_url) if norm_url in step_map else trace_step
				if is_ro or self.__matches_failure_anchor(act_step, iss_obj, state_item, fail_step, fail_ts):
					r = clean_url
		return r
	# @used-by :meth:`ProblemIssueSpecification.validate()`
	@staticmethod
	def __requested_urls(requests: list | tuple) -> set[str]:
		out: set[str] = set()
		for req in requests or ():
			raw = str(req.get('text') or req.get('content') or '') if isinstance(req, dict) else str(req or '')
			for found in _REQ_URL_RE.findall(raw):
				out.add(found.strip().rstrip('/').lower())
		return out
	# 2026-12-02 "Implement TurnIssueDisclosureSpecification and bidirectional DOC-5 issue completeness": https://github.com/dmitry-ai/harness/issues/515
	# @used-by :meth:`ProblemIssueSpecification.validate()`
	@classmethod
	def __state_created_items(cls, turn: dict[str, Any] | None, turn_state: dict[str, Any] | None, root: Path | None, active_cid: str) -> dict[str, dict[str, Any]]:
		out: dict[str, dict[str, Any]] = {}
		for item in dfh_active_turn_state_issues(turn, turn_state, root=root, active_cid=active_cid):
			if cls.__action_is_create(item):
				url = str(item.get('url') or '').strip().rstrip('/').lower()
				if url:
					out[url] = item
		return out
	# @used-by :meth:`ProblemIssueSpecification.validate()`
	@staticmethod
	def __turn_action_created_urls(turn: dict[str, Any] | None) -> set[str]:
		out: set[str] = set()
		for act in (turn or {}).get('issue_actions') or ():
			if isinstance(act, dict) and 'create' == str(act.get('action') or '').strip().lower():
				url = str(act.get('url') or '').strip()
				if (not url) and act.get('repo') and act.get('number'):
					repo_s, num_s = (act['repo'], act['number'])
					url = f'https://github.com/{repo_s}/issues/{num_s}'
				if url:
					out.add(url.rstrip('/').lower())
		return out
	# 2026-12-02 "Allow DOC-5 blocked-report preparation in tracked code workspaces without workflow.json": https://github.com/dmitry-ai/harness/issues/444
	# 2026-12-10 "Enforce cross-repository DOC-5 issue ownership and problem-metadata conversation binding": https://github.com/dmitry-ai/harness/issues/658
	# @used-by :meth:`Df.Harness.Meta.Builders.Builders.build_problem()`
	@classmethod
	def assert_null_issue_allowed(cls, project_root: str | Path | None, source_project_root: str | Path | None=None, *, verified_clean: bool=False) -> None:
		if (not verified_clean) and (cls.has_github_repo(project_root) or cls.has_github_repo(source_project_root)):
			raise ValueError('DOC-5 / NULL_PROBLEM_ISSUE: --no-issue is prohibited when project or --source-project belongs to a GitHub-tracked repository; pass --issue <URL> (or --verified-clean for a verified-clean companion audit track)')
	# @used-by :func:`Df.Harness.lib.hook_crash_ops.dfh_has_recorded_hook_issue()`
	# @used-by :meth:`Df.Harness.Grounding.HypothesisCoverageSpecification.HypothesisCoverageSpecification.__load_issue_corpus()`
	# @used-by :meth:`Df.Harness.Meta.Builders.Builders.__intrinsic_issue_mode()`
	# @used-by :meth:`ProblemIssueSpecification.__check_evidence()`
	# @used-by :meth:`ProblemIssueSpecification.__omitted_defect_url()`
	# @used-by :meth:`ProblemIssueSpecification.is_valid_open_parent_issue()`
	# @used-by :meth:`test_problem_report_governance.ProblemReportGovernanceTests.test_mixed_schema_edge_cases_and_tempdir_isolation()`
	@classmethod
	def find_evidence_files(cls, root: Path | str | None, repo_slug: str, issue_num: int, *, include_global: bool=True) -> list[Path]:
		return dfh_issue_evidence_files(root, repo_slug, issue_num, include_global=include_global)
	# @used-by :func:`Df.Harness.lib.blocked_report_ops._code_workspace_blocked_issue()`
	# @used-by :meth:`ProblemIssueSpecification.__check_null_policy()`
	# @used-by :meth:`ProblemIssueSpecification.__entry_has_github_repo()`
	# @used-by :meth:`ProblemIssueSpecification.assert_null_issue_allowed()`
	# @used-by :meth:`ProblemIssueSpecification.validate()`
	# @used-by :meth:`test_cross_repo_null_issue_and_problem_metadata_cli.CrossRepoNullIssueAndProblemMetadataCliTests.test_01_workspace_repo_slugs_resolves_nested_monorepo_subdirectory()`
	@classmethod
	def has_github_repo(cls, root: Path | str | None) -> bool:
		return bool(cls.workspace_repo_slugs(root))
	# @used-by :meth:`Df.Harness.Grounding.HypothesisCoverageSpecification.HypothesisCoverageSpecification.__load_issue_corpus()`
	# @used-by :meth:`ProblemIssueSpecification.validate()`
	@staticmethod
	def is_temp_path(path: Path | str | None) -> bool:
		return dfh_is_temp_path(path)
	# 2026-12-02 "Allow DOC-5 blocked-report preparation in tracked code workspaces without workflow.json": https://github.com/dmitry-ai/harness/issues/444
	# @used-by :func:`Df.Harness.lib.blocked_report_ops._has_local_open_parent_issue()`
	# @used-by :func:`Df.Harness.lib.hook_crash_ops.dfh_has_recorded_hook_issue()`
	# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.__has_workspace_parent_issue()`
	# @used-by :meth:`test_problem_report_governance.ProblemReportGovernanceTests.test_problem_issue_specification_rejects_duplicate_closed_child_unverified_null_and_foreign_issues()`
	@classmethod
	def is_valid_open_parent_issue(cls, root: Path | str | None, repo_slug: str, issue_num: int, *, include_global: bool=True) -> bool:
		rec = dfh_load_issue_record(cls.find_evidence_files(root, repo_slug, int(issue_num), include_global=include_global))
		return None is not rec and 'open' == str(rec.get('state') or '').strip().lower() and (None is dfh_issue_parent_num(rec, repo_slug, int(issue_num)))
	# 2026-12-14 "Enforce HypothesisCoverageSpec traceability and multi-issue problem metadata": https://github.com/dmitry-ai/harness/issues/455
	# @used-by :func:`Df.Harness.lib.blocked_report_ops._has_local_open_parent_issue()`
	# @used-by :meth:`Df.Harness.Grounding.HypothesisCoverageSpecification.HypothesisCoverageSpecification.__load_issue_corpus()`
	# @used-by :meth:`Df.Harness.Meta.Builders.Builders.__intrinsic_issue_mode()`
	# @used-by :meth:`ProblemIssueSpecification.__check_single_url()`
	# @used-by :meth:`ProblemIssueSpecification.__omitted_defect_url()`
	@staticmethod
	def parse_issue_url(url: object) -> tuple[str, int, str] | None:
		return dfh_parse_github_issue_url(url)
	# @used-by :meth:`Df.Harness.Aspect.Checks.Exec5ProblemIssueCheck.Exec5ProblemIssueCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Grounding.DfAnalysisValidator.DfAnalysisValidator.__check_issue_entries()`
	# @used-by :meth:`Df.Harness.Meta.Builders.Builders.__validate_default_problem_issues()`
	# @used-by :meth:`test_blocked_report_code_workspace.BlockedReportCodeWorkspaceTests.test_continuation_blocked_report_rejects_foreign_issue_on_normal_and_mixed_problem_reports()`
	# @used-by :meth:`test_cross_repo_null_issue_and_problem_metadata_cli.CrossRepoNullIssueAndProblemMetadataCliTests.test_02_df_analysis_and_problem_spec_reject_null_issue_with_github_source_project_path()`
	# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_05_problem_issue_spec_validates_additional_issues_and_omission_disclosure()`
	# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_07_r2_mode_consistency_numeric_tier2_multirepo_and_null_guard()`
	def validate(self) -> list[str]:
		errs: list[str] = []
		self.__check_null_policy(self.__entries, self.__root, self.__schema_mode, errs)
		enforce_ev = False
		if None is not self.__root:
			enforce_ev = self.__strict_evidence or (not self.is_temp_path(self.__root)) or self.has_github_repo(self.__root) or self.__has_local_evidence_dir(self.__root)
		state_created = self.__state_created_items(self.__turn, self.__turn_state, self.__root, self.__cid)
		created_urls = self.__turn_action_created_urls(self.__turn) | set(state_created)
		# 2026-12-02 "Admit unreported same-conversation issues in ProblemIssueSpecification": https://github.com/dmitry-ai/harness/issues/523
		cur_key = str((self.__turn_state or {}).get('key') or '').strip()
		cur_tid = str((self.__turn or {}).get('turn_id') or (self.__turn_state or {}).get('native_turn_id') or '').strip()
		tracker = DeliveredIssueTracker(self.__root, self.__cid, current_turn_key=cur_key, current_turn_id=cur_tid)
		# 2026-12-05 "Allow continuation blocked reports and progress-aware ThrashCircuitState": https://github.com/dmitry-ai/harness/issues/548
		# 2026-12-07 "Implement triage split and zero-subprocess regression genealogy": https://github.com/dmitry-ai/harness/issues/579
		# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
		ctx = {'root': self.__root, 'active_cid': self.__cid, 'schema_mode': self.__schema_mode, 'has_turn': None is not self.__turn or None is not self.__turn_state, 'enforce_evidence': enforce_ev, 'created_urls': created_urls, 'state_created': state_created, 'requested_urls': self.__requested_urls(self.__requests), 'continuation_blocker_urls': self.__continuation_blocker_urls(), 'delivered_tracker': tracker, 'allow_triage_only': self.__allow_triage_only, 'allow_design_draft': self.__allow_design_draft}
		seen: set[str] = set()
		for entry in self.__entries:
			self.__check_one_issue(entry, seen, ctx, errs)
		# 2026-12-02 "Implement TurnIssueDisclosureSpecification and bidirectional DOC-5 issue completeness": https://github.com/dmitry-ai/harness/issues/515
		if self.__check_completeness and ctx['has_turn'] and ctx['enforce_evidence']:
			self.__check_omitted_created_issues(seen, ctx, errs)
		return errs
	# @used-by :meth:`ProblemIssueSpecification.__check_omitted_created_issues()`
	# @used-by :meth:`ProblemIssueSpecification.has_github_repo()`
	@staticmethod
	def workspace_repo_slugs(root: Path | str | None) -> set[str]:
		return dfh_workspace_repo_slugs(root)
