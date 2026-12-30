# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.lib.shell import dfh_parse_issue_url
import json
import re
import tempfile
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
_DEFERRED_HEADING_RE = re.compile('(?i)\\b(?:\\u043e\\u0442\\u043b\\u043e\\u0436\\u0435\\u043d\\w*|\\u043d\\u0435\\s+\\u0440\\u0435\\u0430\\u043b\\u0438\\u0437\\w*|\\u043d\\u0435\\s+\\u0437\\u0430\\u0442\\u0440\\u043e\\u043d\\u0443\\u0442\\w*|\\u043f\\u0440\\u043e\\u043f\\u0443\\u0449\\u0435\\u043d\\w*|deferred|skipped|excluded|out\\s+of\\s+scope|not\\s+implemented)\\b')
_DEFERRED_LINE_RE = re.compile('(?i)\\b(?:\\u043d\\u0435\\s+\\u0440\\u0435\\u0430\\u043b\\u0438\\u0437\\w*|\\u043e\\u0442\\u043b\\u043e\\u0436\\u0435\\u043d\\w*|deferred|skipped|excluded|not\\s+implemented)\\b')
# 2026-12-02 "Implement TurnIssueDisclosureSpecification and bidirectional DOC-5 issue completeness": https://github.com/dmitry-ai/harness/issues/515
_JSON_FENCE_RE = re.compile(r'```json[ \t]*\r?\n([\s\S]*?)\r?\n```')
_M_SUBTASK_ITEM_RE = re.compile('^(?:\\s*#{1,6}\\s+(?:\\d+(?:\\.\\d+)*\\.?\\s*)?|\\s*(?:[-*+]|\\d+[.)])\\s+)(?:\\*\\*|__|`|\\u00ab|"|\\\')*(?:(?i:implement|fix|add|enforce|update|resolve|subtask|method|\\u0440\\u0435\\u0430\\u043b\\u0438\\u0437\\u043e\\u0432\\u0430\\u0442\\u044c|\\u0438\\u0441\\u043f\\u0440\\u0430\\u0432\\u0438\\u0442\\u044c|\\u0434\\u043e\\u0431\\u0430\\u0432\\u0438\\u0442\\u044c|\\u043f\\u043e\\u0434\\u0437\\u0430\\u0434\\u0430\\u0447\\u0430|\\u043c\\u0435\\u0442\\u043e\\u0434)\\s+)?(?:\\*\\*|__|`|\\u00ab|"|\\\')*(?P<mid>M-(?:[A-Za-z]+-)*\\d+)[A-Za-z]?\\b')
# 2026-12-02 "Implement TurnIssueDisclosureSpecification and bidirectional DOC-5 issue completeness": https://github.com/dmitry-ai/harness/issues/515
# @used-by :func:`dfh_has_tracked_children()`
def _active_turn_has_child(repo: str, num: int, turn: dict[str, Any] | None, turn_state: dict[str, Any] | None, root: Path | None, active_cid: str) -> bool:
	r_low, p_int = (repo.lower(), int(num))
	items = [a for a in ((turn or {}).get('issue_actions') or ()) if isinstance(a, dict)]
	items.extend(dfh_active_turn_state_issues(turn, turn_state, root=root, active_cid=active_cid))
	return any((str(it.get('repo') or '').strip().lower() == r_low and it.get('parent_number') == p_int and it.get('number') != p_int for it in items))
# 2026-12-10 "Enforce cross-repository DOC-5 issue ownership and problem-metadata conversation binding": https://github.com/dmitry-ai/harness/issues/658
# @used-by :func:`dfh_workspace_repo_slugs()`
def _cand_github_slug(cand: Path) -> str | None:
	from Df.Harness.Gate.RepoLinkResolver import RepoLinkResolver
	try:
		exists = cand.exists()
	except (OSError, ValueError):
		exists = False
	_, slug = RepoLinkResolver.enclosing_github_repo(cand) if exists else (None, None)
	return slug.lower() if slug else None
# 2026-12-02 "Implement TurnIssueDisclosureSpecification and bidirectional DOC-5 issue completeness": https://github.com/dmitry-ai/harness/issues/515
# 2026-12-02 "Allow DOC-5 blocked-report preparation in tracked code workspaces without workflow.json": https://github.com/dmitry-ai/harness/issues/444
# @used-by :func:`_scan_temp_children()`
# @used-by :func:`dfh_issue_evidence_files()`
def _evidence_roots(rt: Path, *, include_global: bool=True) -> list[Path]:
	from agent_tools.path_registry import project_paths, store_path
	in_temp = dfh_is_temp_path(rt)
	cands: list[Path] = [rt / '_/\ua616/KB/Evidence/GitHub', rt / '\ua616/KB/Evidence/GitHub']
	try:
		pp = project_paths(rt)
		ev_dir = pp.evidence_dir / 'GitHub'
		if ((not in_temp) or dfh_is_temp_path(ev_dir)) and ev_dir not in cands:
			cands.insert(0, ev_dir)
		cands.extend(_repo_evidence_roots(rt, pp, in_temp))
	except (OSError, ValueError):
		cands.extend(_repo_evidence_roots(rt, None, in_temp))
	if include_global and (not in_temp):
		cands.append(store_path('github_evidence_dir'))
	return list(dict.fromkeys((c.resolve() for c in cands)))
# 2026-12-10 "Enforce cross-repository DOC-5 issue ownership and problem-metadata conversation binding": https://github.com/dmitry-ai/harness/issues/658
# @used-by :func:`dfh_workspace_repo_slugs()`
def _existing_root_dir(root: Any) -> Path | None:
	r: Path | None = None
	if isinstance(root, (Path, str)) and str(root).strip():
		try:
			cand = Path(root).resolve()
			r = cand if cand.exists() else None
		except (OSError, ValueError):
			r = None
	return r
# 2026-12-02 "Implement TurnIssueDisclosureSpecification and bidirectional DOC-5 issue completeness": https://github.com/dmitry-ai/harness/issues/515
# @used-by :func:`_scan_temp_children()`
def _file_matches_parent(ifile: Path, repo: str, parent_num: int) -> bool:
	iss_obj = dfh_load_issue_record([ifile])
	c_num = (iss_obj.get('number') or iss_obj.get('issue_number')) if isinstance(iss_obj, dict) else None
	return int is type(c_num) and c_num != parent_num and dfh_issue_parent_num(iss_obj, repo, c_num) == parent_num
# @used-by :func:`dfh_filter_turn_state_items()`
def _item_belongs_to_turn(item: dict, ts_cid_low: str, ts_plat: str, native_urls: set[str], has_competing_open_turns: bool) -> bool:
	rec_cid = str(item.get('recorded_conversation_id') or '').strip().lower()
	rec_plat = str(item.get('recorded_platform') or '').strip().lower()
	u_item = (item.get('url') or '').strip()
	plat_skip = ('codex' == rec_plat and ts_plat and 'codex' != ts_plat) or ('non_codex' == rec_plat and 'codex' == ts_plat)
	if plat_skip:
		r = False
	elif rec_cid:
		r = (not ts_cid_low) or (rec_cid == ts_cid_low)
	elif u_item in native_urls:
		r = True
	elif ts_plat in ('antigravity', 'codex') and ('non_codex' == rec_plat or bool(native_urls) or has_competing_open_turns):
		r = False
	else:
		r = (not native_urls) or (u_item in native_urls)
	return r
# 2026-12-02 "Implement TurnIssueDisclosureSpecification and bidirectional DOC-5 issue completeness": https://github.com/dmitry-ai/harness/issues/515
# @used-by :func:`dfh_active_turn_state_issues()`
def _native_action_urls(turn: dict[str, Any] | None) -> set[str]:
	out: set[str] = set()
	for act in (turn or {}).get('issue_actions') or ():
		if isinstance(act, dict):
			url = str(act.get('url') or '').strip()
			if url:
				out.add(url)
	return out
# @used-by :func:`dfh_extract_implemented_m_roots()`
def _next_skip_depth(line: str, skip_depth: int | None) -> int | None:
	r = skip_depth
	m_hdr = re.match('^\\s*(#{1,6})\\s+', line)
	if m_hdr:
		d = len(m_hdr.group(1))
		if _DEFERRED_HEADING_RE.search(line):
			r = d if None is skip_depth or d < skip_depth else skip_depth
		elif None is not skip_depth and d <= skip_depth:
			r = None
	return r
# 2026-12-02 "Implement TurnIssueDisclosureSpecification and bidirectional DOC-5 issue completeness": https://github.com/dmitry-ai/harness/issues/515
# @used-by :func:`dfh_issue_trace_meta()`
def _parse_trace_json(iss_obj: dict[str, Any] | None) -> dict[str, Any] | None:
	r: dict[str, Any] | None = None
	if isinstance(iss_obj, dict):
		m = _JSON_FENCE_RE.search(str(iss_obj.get('body') or ''))
		if None is not m:
			try:
				parsed = json.loads(m.group(1))
			except ValueError:
				parsed = None
			if isinstance(parsed, dict) and isinstance(parsed.get('Trace'), dict):
				r = parsed['Trace']
	return r
# 2026-12-02 "Allow DOC-5 blocked-report preparation in tracked code workspaces without workflow.json": https://github.com/dmitry-ai/harness/issues/444
# @used-by :func:`_evidence_roots()`
def _repo_evidence_roots(rt: Path, pp: Any, in_temp: bool) -> list[Path]:
	from Df.Harness.Issue.RepoLocator import V2_CODE_RELS
	bases: list[Path] = [rt / 'code', *(rt / rel for rel in V2_CODE_RELS)]
	if None is not pp:
		for repo in getattr(pp, 'code_repos', ()) or ():
			rp = Path(repo).resolve()
			if (not in_temp) or dfh_is_temp_path(rp):
				bases.append(rp)
	return [b / rel for b in bases for rel in ('\ua616/KB/Evidence/GitHub', '_/\ua616/KB/Evidence/GitHub')]
# 2026-12-02 "Implement TurnIssueDisclosureSpecification and bidirectional DOC-5 issue completeness": https://github.com/dmitry-ai/harness/issues/515
# @used-by :func:`dfh_has_tracked_children()`
def _scan_temp_children(root: Path, repo: str, num: int) -> bool:
	safe_repo, p_int = (repo.replace('/', '__'), int(num))
	return any((_file_matches_parent(ifile, repo, p_int) for base_gh in _evidence_roots(root.resolve()) if (base_gh / safe_repo).is_dir() for ifile in sorted((base_gh / safe_repo).glob('issue-*.json'))))
# 2026-12-02 "Implement TurnIssueDisclosureSpecification and bidirectional DOC-5 issue completeness": https://github.com/dmitry-ai/harness/issues/515
# @used-by :func:`_active_turn_has_child()`
# @used-by :meth:`Df.Harness.Grounding.Doc5RequirementChecker.Doc5RequirementChecker.__collect_state_candidates()`
# @used-by :meth:`Df.Harness.Grounding.ProblemIssueSpecification.ProblemIssueSpecification.__state_created_items()`
# @used-by :meth:`Df.Harness.Issue.ParentRequirementSpecification.ParentRequirementSpecification.__collect_turn_state_issues()`
def dfh_active_turn_state_issues(turn: dict[str, Any] | None, turn_state: dict[str, Any] | None, *, root: Path | None=None, active_cid: str='') -> list[dict[str, Any]]:
	r: list[dict[str, Any]] = []
	if isinstance(turn_state, dict):
		gh_raw = turn_state.get('github_issues') or ()
		gh_items = list(gh_raw.values()) if isinstance(gh_raw, dict) else list(gh_raw)
		ts_cid = active_cid or str(turn_state.get('conversation_id') or '').strip()
		ts_plat = str(turn_state.get('platform') or '').strip().lower()
		from Df.Harness.Issue.CompetingTurnChecker import CompetingTurnChecker
		competing = CompetingTurnChecker(root, ts_cid).has_competing() if None is not root else False
		r = dfh_filter_turn_state_items(gh_items, ts_cid, ts_plat, _native_action_urls(turn), has_competing_open_turns=competing)
	return r
# @used-by :func:`agent_tools.issues.parity.extract_implemented_m_roots()`
# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.check_multi_subtask_decomposition()`
# @used-by :mod:`agent_tools.issue_lifecycle`
def dfh_extract_implemented_m_roots(response: str) -> list[str]:
	r: list[str] = []
	if isinstance(response, str) and response.strip():
		skip_depth: int | None = None
		for line in re.sub('```[\\s\\S]*?```', '', response).splitlines():
			skip_depth = _next_skip_depth(line, skip_depth)
			m = _M_SUBTASK_ITEM_RE.match(line) if None is skip_depth else None
			if m and (not _DEFERRED_LINE_RE.search(line)):
				root_id = m.group('mid').upper()
				if root_id not in r:
					r.append(root_id)
	return r
# @used-by :func:`agent_tools.issues.parity.filter_turn_state_items()`
# @used-by :func:`dfh_active_turn_state_issues()`
# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.collect_turn_issues()`
def dfh_filter_turn_state_items(gh_items: list, ts_cid: str, ts_plat: str, native_urls: set[str], *, has_competing_open_turns: bool=False) -> list[dict]:
	ts_cid_low = str(ts_cid or '').strip().lower()
	ts_plat_low = str(ts_plat or '').strip().lower()
	return [item for item in gh_items if isinstance(item, dict) and _item_belongs_to_turn(item, ts_cid_low, ts_plat_low, native_urls, has_competing_open_turns)]
# 2026-12-02 "Implement TurnIssueDisclosureSpecification and bidirectional DOC-5 issue completeness": https://github.com/dmitry-ai/harness/issues/515
# @used-by :meth:`Df.Harness.Grounding.Doc5RequirementChecker.Doc5RequirementChecker.__is_eligible_post_failure_parent()`
# @used-by :meth:`Df.Harness.Grounding.ProblemIssueSpecification.ProblemIssueSpecification.__is_open_own_defect_parent()`
def dfh_has_tracked_children(root: Path | None, repo: str, num: int | None, turn: dict[str, Any] | None, turn_state: dict[str, Any] | None, *, active_cid: str='') -> bool:
	if None is num:
		r = False
	elif _active_turn_has_child(repo, num, turn, turn_state, root, active_cid):
		r = True
	elif None is root:
		r = False
	elif dfh_is_temp_path(root):
		r = _scan_temp_children(root, repo, num)
	else:
		from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
		r = bool(EvidenceWorkspace().find_tracked_child_issues(repo, num, project_root=root))
	return r
# 2026-12-02 "Implement TurnIssueDisclosureSpecification and bidirectional DOC-5 issue completeness": https://github.com/dmitry-ai/harness/issues/515
# @used-by :func:`_evidence_roots()`
# @used-by :func:`_repo_evidence_roots()`
# @used-by :func:`dfh_has_tracked_children()`
# @used-by :func:`dfh_resolve_issue_state()`
# @used-by :meth:`Df.Harness.Arch.IssueSpecHydrator.IssueSpecHydrator.__evidence_candidates()`
# @used-by :meth:`Df.Harness.Arch.IssueSpecHydrator.IssueSpecHydrator.__root_evidence_dirs()`
# @used-by :meth:`Df.Harness.Arch.SiblingSupersessionSpecification.SiblingSupersessionSpecification.__evidence_candidates()`
# @used-by :meth:`Df.Harness.Grounding.ProblemIssueSpecification.ProblemIssueSpecification.is_temp_path()`
def dfh_is_temp_path(path: Path | str | None) -> bool:
	r = False
	if None is not path and str(path).strip():
		try:
			r = Path(path).resolve().is_relative_to(Path(tempfile.gettempdir()).resolve())
		except (OSError, ValueError):
			r = False
	return r
# 2026-12-02 "Implement TurnIssueDisclosureSpecification and bidirectional DOC-5 issue completeness": https://github.com/dmitry-ai/harness/issues/515
# @used-by :meth:`Df.Harness.Grounding.ProblemIssueSpecification.ProblemIssueSpecification.__matches_failure_anchor()`
def dfh_issue_created_at(iss_obj: dict[str, Any] | None, state_item: dict[str, Any] | None=None) -> Any:
	from Df.Harness.Meta.TimestampFormatter import TimestampFormatter
	raw = iss_obj.get('created_at') if isinstance(iss_obj, dict) else None
	if (not raw) and isinstance(state_item, dict):
		raw = state_item.get('created_at') or state_item.get('recorded_at') or state_item.get('updated_at')
	return TimestampFormatter.parse_timestamp(raw)
# 2026-12-02 "Implement TurnIssueDisclosureSpecification and bidirectional DOC-5 issue completeness": https://github.com/dmitry-ai/harness/issues/515
# 2026-12-02 "Allow DOC-5 blocked-report preparation in tracked code workspaces without workflow.json": https://github.com/dmitry-ai/harness/issues/444
# @used-by :meth:`Df.Harness.Arch.TriageIssuePolicy.TriageIssuePolicy.validate_problem_mode()`
# @used-by :meth:`Df.Harness.Completion.BlockedReportScopeSpecification.BlockedReportScopeSpecification.__load_evidence_state_parent()`
# @used-by :meth:`Df.Harness.Completion.BlockedReportScopeSpecification.BlockedReportScopeSpecification.__match_local_request_issue()`
# @used-by :meth:`Df.Harness.Grounding.Doc5RequirementChecker.Doc5RequirementChecker.__is_eligible_post_failure_parent()`
# @used-by :meth:`Df.Harness.Grounding.ProblemIssueSpecification.ProblemIssueSpecification.find_evidence_files()`
def dfh_issue_evidence_files(root: Path | str | None, repo_slug: str, issue_num: int | None, *, include_global: bool=True) -> list[Path]:
	ev_files: list[Path] = []
	if None is not root and str(root).strip() and None is not issue_num:
		safe_repo, fname = (repo_slug.replace('/', '__'), f'issue-{int(issue_num)}.json')
		for base_gh in _evidence_roots(Path(root).resolve(), include_global=include_global):
			p = (base_gh / safe_repo / fname).resolve()
			if p.is_file() and p not in ev_files:
				ev_files.append(p)
	return ev_files
# 2026-12-02 "Implement TurnIssueDisclosureSpecification and bidirectional DOC-5 issue completeness": https://github.com/dmitry-ai/harness/issues/515
# @used-by :func:`_file_matches_parent()`
# @used-by :meth:`Df.Harness.Grounding.Doc5RequirementChecker.Doc5RequirementChecker.__is_eligible_post_failure_parent()`
# @used-by :meth:`Df.Harness.Grounding.ProblemIssueSpecification.ProblemIssueSpecification.__check_issue_state_and_parent()`
# @used-by :meth:`Df.Harness.Grounding.ProblemIssueSpecification.ProblemIssueSpecification.__is_open_own_defect_parent()`
# @used-by :meth:`Df.Harness.Grounding.ProblemIssueSpecification.ProblemIssueSpecification.is_valid_open_parent_issue()`
# @used-by :meth:`Df.Harness.Issue.TurnProvenanceRepository.TurnProvenanceRepository.__project_closed_epic()`
# @used-by :meth:`Df.Harness.Issue.TurnProvenanceRepository.TurnProvenanceRepository.__project_closed_predecessor()`
# @used-by :meth:`Df.Harness.Issue.TurnProvenanceRepository.TurnProvenanceRepository.__project_open_tail()`
# @used-by :meth:`Df.Harness.Issue.TurnProvenanceRepository.TurnProvenanceRepository.__resolve_epic_parent()`
def dfh_issue_parent_num(iss_obj: dict[str, Any] | None, repo_slug: str, issue_num: int | None) -> int | None:
	r: int | None = None
	if isinstance(iss_obj, dict) and None is not issue_num:
		raw = iss_obj.get('parent_number')
		if int is type(raw) and raw != int(issue_num):
			r = raw
		else:
			from Df.Harness.Issue.Linter import Linter
			cand = Linter.extract_parent_number(str(iss_obj.get('body') or ''), repo_slug)
			r = cand if None is not cand and cand != int(issue_num) else None
	return r
# 2026-12-02 "Implement TurnIssueDisclosureSpecification and bidirectional DOC-5 issue completeness": https://github.com/dmitry-ai/harness/issues/515
# @used-by :meth:`Df.Harness.Grounding.Doc5RequirementChecker.Doc5RequirementChecker.__is_eligible_post_failure_parent()`
# @used-by :meth:`Df.Harness.Grounding.ProblemIssueSpecification.ProblemIssueSpecification.__check_provenance()`
# @used-by :meth:`Df.Harness.Grounding.ProblemIssueSpecification.ProblemIssueSpecification.__omitted_defect_url()`
# @used-by :meth:`Df.Harness.Issue.TurnProvenanceRepository.TurnProvenanceRepository.__is_foreign_upstream_commit()`
def dfh_issue_trace_meta(iss_obj: dict[str, Any] | None) -> tuple[str, int | None]:
	trace = _parse_trace_json(iss_obj)
	cid, step = ('', None)
	if None is not trace:
		cid = str(trace.get('Conversation ID') or '').strip()
		turn_m = trace.get('Turn') if isinstance(trace.get('Turn'), dict) else None
		raw_s = turn_m.get('Tool Step') if None is not turn_m else None
		if int is type(raw_s):
			step = raw_s
	return (cid, step)
# 2026-12-16 "Exempt external closed standalone repairs from TurnAuditor multi-commit check": https://github.com/dmitry-ai/harness/issues/770
# @used-by :func:`dfh_is_external_standalone_defects()`
def _is_closed_standalone_issue(root: Path, workspace: Any, candidate_repos: list[Path], resolve_parent_fn: Any, slug: str, c_info: dict[str, Any]) -> bool:
	num = int(c_info['number'])
	ev_ok = bool(workspace.evidence_issue_files(root, slug, f'issue-{num}.json', candidate_repos))
	st = workspace.evidence_issue_state(root, slug, num, candidate_repos) or str(c_info.get('state') or '').strip().lower()
	return None is resolve_parent_fn(slug, num, require_parent_evidence=False) and ev_ok and ('closed' == st)
# 2026-12-16 "Exempt external closed standalone repairs from TurnAuditor multi-commit check": https://github.com/dmitry-ai/harness/issues/770
# @used-by :meth:`Df.Harness.Issue.TurnProvenanceRepository.TurnProvenanceRepository.__is_external_closed_with_epics()`
# @used-by :meth:`Df.Harness.Issue.TurnProvenanceRepository.TurnProvenanceRepository.unparented_multi_commit_urls()`
def dfh_is_external_standalone_defects(root: Path, workspace: Any, workspace_code_repos: set[Path], candidate_repos: list[Path], turn_issues: dict[str, dict], resolve_parent_fn: Any, code_repo: Path, slug: str, committed_urls: set[str], parent_nums: set[int]) -> bool:
	cr_res, rt_res, slug_low = (code_repo.resolve(), root.resolve(), slug.lower())
	# 2026-12-30
	# "Treat nested vendor repositories as external in dfh_is_external_standalone_defects":
	# https://github.com/dmitry-ai/harness/issues/1389
	in_ws = slug_low in dfh_workspace_repo_slugs(root) or any((cr_res == b or (cr_res.is_relative_to(b) and 'vendor' not in (p.lower() for p in cr_res.relative_to(b).parts)) for b in (rt_res, *(Path(w).resolve() for w in workspace_code_repos))))
	if parent_nums or in_ws:
		r = False
	else:
		created = [turn_issues.get(u) or {} for u in sorted(committed_urls) if 'create' in set((turn_issues.get(u) or {}).get('actions') or ()) and (turn_issues.get(u) or {}).get('repo', '').lower() == slug_low]
		r = bool(created) and all((_is_closed_standalone_issue(root, workspace, candidate_repos, resolve_parent_fn, slug, it) for it in created))
	return r
# 2026-12-02 "Implement TurnIssueDisclosureSpecification and bidirectional DOC-5 issue completeness": https://github.com/dmitry-ai/harness/issues/515
# @used-by :func:`_file_matches_parent()`
# @used-by :meth:`Df.Harness.Arch.TriageIssuePolicy.TriageIssuePolicy.validate_problem_mode()`
# @used-by :meth:`Df.Harness.Grounding.Doc5RequirementChecker.Doc5RequirementChecker.__is_eligible_post_failure_parent()`
# @used-by :meth:`Df.Harness.Grounding.HypothesisCoverageSpecification.HypothesisCoverageSpecification.__load_issue_corpus()`
# @used-by :meth:`Df.Harness.Grounding.ProblemIssueSpecification.ProblemIssueSpecification.__check_evidence()`
# @used-by :meth:`Df.Harness.Grounding.ProblemIssueSpecification.ProblemIssueSpecification.__omitted_defect_url()`
# @used-by :meth:`Df.Harness.Grounding.ProblemIssueSpecification.ProblemIssueSpecification.is_valid_open_parent_issue()`
# @used-by :meth:`Df.Harness.Issue.OrphanTurnIssueSpecification.OrphanTurnIssueSpecification.__is_deferred_design_parent()`
# @used-by :meth:`Df.Harness.Issue.OrphanTurnIssueSpecification.OrphanTurnIssueSpecification.__resolve_parent_for_url()`
# @used-by :meth:`Df.Harness.Issue.ScopeCompletenessChecker.ScopeCompletenessChecker.__parent_is_not_planned()`
# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.__requires_close_commit()`
# @used-by :meth:`Df.Harness.Issue.TurnProvenanceRepository.TurnProvenanceRepository.__load_issue_record()`
# @used-by :meth:`Df.Harness.Meta.Builders.Builders.__intrinsic_issue_mode()`
def dfh_load_issue_record(paths: list[Path]) -> dict[str, Any] | None:
	r: dict[str, Any] | None = None
	for path in paths:
		try:
			data = json.loads(path.read_text(encoding='utf-8'))
		except (OSError, ValueError):
			continue
		iss_obj = data.get('issue') if isinstance(data, dict) and isinstance(data.get('issue'), dict) else data
		if isinstance(iss_obj, dict):
			r = iss_obj
			break
	return r
# @used-by :func:`agent_tools.issues.parity.merge_turn_issue_item()`
# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.collect_turn_issues()`
def dfh_merge_turn_issue_item(turn_issues: dict[str, dict], item: dict) -> None:
	url = (item.get('url') or '').strip()
	parsed = dfh_parse_issue_url(url)
	if None is not parsed:
		slug, num = parsed
		act = item.get('action') or item.get('last_action')
		st = 'closed' if 'close' == act else str(item.get('state') or '').strip().lower()
		prev = turn_issues.get(url, {})
		cids = list(dict.fromkeys([*(prev.get('comment_ids') or ()), *(item.get('comment_ids') or ())]))
		acts = list(dict.fromkeys([a for a in (*(prev.get('actions') or ()), *(item.get('actions') or ()), act) if a]))
		raw_p = item.get('parent_number')
		pnum = raw_p if isinstance(raw_p, int) and (not isinstance(raw_p, bool)) else prev.get('parent_number')
		entry = {'url': url, 'repo': slug, 'number': num, 'state': st or prev.get('state') or 'open', 'last_action': act or prev.get('last_action') or 'issue', 'actions': acts, 'comment_ids': cids}
		if isinstance(pnum, int) and pnum != num:
			entry['parent_number'] = pnum
		turn_issues[url] = entry
# 2026-12-02 "Implement TurnIssueDisclosureSpecification and bidirectional DOC-5 issue completeness": https://github.com/dmitry-ai/harness/issues/515
# @used-by :meth:`Df.Harness.Grounding.Doc5RequirementChecker.Doc5RequirementChecker.__is_eligible_post_failure_parent()`
def dfh_resolve_issue_state(root: Path | None, repo: str, num: int | None, iss_obj: dict[str, Any] | None, state_hint: str='') -> str:
	if None is not root and None is not num and (not dfh_is_temp_path(root)):
		from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
		r = EvidenceWorkspace.evidence_issue_state(root, repo, num) or state_hint or 'open'
	elif isinstance(iss_obj, dict) and iss_obj.get('state'):
		r = str(iss_obj['state']).strip().lower()
	else:
		r = state_hint or 'open'
	return r
# @used-by :func:`agent_tools.issues.parity.verify_multi_subtask_counts()`
# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.check_multi_subtask_decomposition()`
def dfh_verify_multi_subtask_counts(impl_m_roots: list[str], per_repo: list[tuple[Path, str, list[str]]], total_child_urls: int, violations: list[str]) -> None:
	if 2 <= len(impl_m_roots) and per_repo:
		joined_m = ', '.join(impl_m_roots)
		if 1 == len(per_repo):
			_, slug, c_urls = per_repo[0]
			if len(c_urls) < len(impl_m_roots):
				violations.append(f'EXEC-5 violation: response implements {len(impl_m_roots)} autonomous M-* subtasks ({joined_m}) in {slug}, which requires a parent problem issue and at least {len(impl_m_roots)} separate child subtask issues (--parent <N>) with separate commits, found {len(c_urls)} parent-linked committed child issue(s)')
		else:
			for _, slug, c_urls in per_repo:
				if not c_urls:
					violations.append(f'EXEC-5 violation: touched repository {slug} in multi-repository M-* implementation lacks a parent-linked committed child subtask issue (--parent <N>)')
			if total_child_urls < len(impl_m_roots):
				violations.append(f'EXEC-5 violation: response implements {len(impl_m_roots)} autonomous M-* subtasks ({joined_m}) across {len(per_repo)} repositories, which requires at least {len(impl_m_roots)} parent-linked committed child subtask issues in total, found {total_child_urls}')
# 2026-12-02 "Implement TurnIssueDisclosureSpecification and bidirectional DOC-5 issue completeness": https://github.com/dmitry-ai/harness/issues/515
# 2026-12-10 "Enforce cross-repository DOC-5 issue ownership and problem-metadata conversation binding": https://github.com/dmitry-ai/harness/issues/658
# @used-by :func:`dfh_is_external_standalone_defects()`
# @used-by :meth:`Df.Harness.Completion.BlockedReportScopeSpecification.BlockedReportScopeSpecification.__candidate_turn_issues()`
# @used-by :meth:`Df.Harness.Grounding.Doc5RequirementChecker.Doc5RequirementChecker.is_required()`
# @used-by :meth:`Df.Harness.Grounding.ProblemIssueSpecification.ProblemIssueSpecification.workspace_repo_slugs()`
def dfh_workspace_repo_slugs(root: Path | str | None) -> set[str]:
	slugs: set[str] = set()
	root_p = _existing_root_dir(root)
	if None is not root_p:
		from Df.Harness.Issue.RepoLocator import V2_CODE_RELS
		from agent_tools.path_registry import project_paths
		cands: list[Path] = [root_p, root_p / 'code', *(root_p / rel for rel in V2_CODE_RELS)]
		try:
			cands = [*project_paths(root_p).code_repos, *cands]
		except (OSError, ValueError):
			pass
		slugs.update((s for cand in cands if None is not (s := _cand_github_slug(cand))))
	return slugs
