# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
class ScopeCompletenessChecker:
	# @used-by :func:`agent_tools.issues.scope_completeness.find_open_deferred_children()`
	# @used-by :func:`agent_tools.issues.scope_completeness.flag_parent_and_deferred_children()`
	# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.check_multi_subtask_decomposition()`
	# @used-by :meth:`test_df_harness_s11_wave2c_issues.DfHarnessS11Wave2CIssuesTests.test_parity_and_scope_completeness()`
	# @used-by :meth:`test_scope_deferral_dedup_and_terminal_conflict.ScopeDeferralDedupAndTerminalConflictTests.test_01_scope_completeness_dedups_multi_worktree_slug_and_evaluator_filters_closed_evidence()`
	# @used-by :meth:`test_scope_deferral_dedup_and_terminal_conflict.ScopeDeferralDedupAndTerminalConflictTests.test_03_r2_unclosed_parent_dedup_peer_evidence_and_altered_conflict_bytes()`
	def __init__(self, auditor, slug: str) -> None:
		self.__auditor = auditor
		self.__slug = slug
	# 2026-12-24 "Resolve interim-wait FILE-3 conflict and stale scope_deferral_check entries on interrupted turns": https://github.com/dmitry-ai/harness/issues/900
	# @used-by :meth:`ScopeCompletenessChecker.check()`
	def __append_deferred_entry(self, recorded: list[dict], seen: set[tuple[str, int]], pnum: int, raw_urls: list[str], has_consent: bool) -> None:
		key = (self.__slug.lower(), pnum)
		if key not in seen:
			seen.add(key)
			child_urls = list(dict.fromkeys(raw_urls))
			p_url = f'https://github.com/{self.__slug}/issues/{pnum}'
			recorded.append({'repo': self.__slug, 'parent_number': pnum, 'parent_url': p_url, 'children': child_urls})
			if not has_consent:
				joined = ', '.join(child_urls)
				self.__auditor.violations.append(f'SCOPE-2 / EXEC-5 violation: active turn created open deferred child issue(s) under parent {p_url} in {self.__slug} ({joined}) without completing them; finish all requested subtasks, pass --blocked-report for a documented blocker, or obtain explicit user authorization to stop the turn early')
	# 2026-12-17 "Block single-child sub-issue decomposition and multi-task bundling in Harness": https://github.com/dmitry-ai/harness/issues/773
	# @used-by :meth:`ScopeCompletenessChecker.__flag_unclosed_parent()`
	def __check_single_child_turn(self, pnum: int, p_url: str, children: list[dict]) -> None:
		from Df.Harness.Issue.SingleChildSubIssueSpecification import SingleChildSubIssueSpecification
		p_info = self.__auditor.turn_issues.get(p_url) or {}
		c_urls = [f"https://github.com/{self.__slug}/issues/{int(c['number'])}" for c in children if None is not c.get('number')]
		multi_repo = 2 <= len({str(it.get('repo') or '').lower() for it in self.__auditor.turn_issues.values() if it.get('repo')})
		if (not multi_repo) and (not self.__parent_is_not_planned(pnum, p_url)) and (ScopeCompletenessChecker.__issue_created_in_turn(p_info) or any((ScopeCompletenessChecker.__issue_created_in_turn(self.__auditor.turn_issues.get(u) or {}) for u in c_urls))):
			sc_err = SingleChildSubIssueSpecification.violation(self.__slug, pnum, children)
			if None is not sc_err:
				self.__auditor.violations.append(sc_err)
	# 2026-12-17 "Block single-child sub-issue decomposition and multi-task bundling in Harness": https://github.com/dmitry-ai/harness/issues/773
	# @used-by :meth:`ScopeCompletenessChecker.check()`
	def __flag_unclosed_parent(self, code_repo: Path, pnum: int) -> None:
		children = self.__auditor.workspace.find_tracked_child_issues(self.__slug, pnum, project_root=self.__auditor.root, code_repo=code_repo)
		if children and all(('closed' == c.get('state') for c in children)):
			p_url = f'https://github.com/{self.__slug}/issues/{pnum}'
			p_state = self.__auditor.workspace.evidence_issue_state(self.__auditor.root, self.__slug, pnum, self.__auditor.candidate_repos) or (self.__auditor.turn_issues.get(p_url) or {}).get('state') or 'open'
			if 'closed' != p_state:
				self.__auditor.violations.append(f'EXEC-5 violation: parent issue {p_url} in {self.__slug} remains {p_state} after all tracked child subtask issues are closed; close it via df_github_issue.py close')
			self.__check_single_child_turn(pnum, p_url, children)
	# @used-by :meth:`ScopeCompletenessChecker.__check_single_child_turn()`
	# @used-by :meth:`ScopeCompletenessChecker.find_open_deferred_children()`
	@staticmethod
	def __issue_created_in_turn(info: dict) -> bool:
		return 'create' == info.get('last_action') or 'create' in set(info.get('actions') or ())
	# 2026-12-17 "Block single-child sub-issue decomposition and multi-task bundling in Harness": https://github.com/dmitry-ai/harness/issues/773
	# @used-by :meth:`ScopeCompletenessChecker.__check_single_child_turn()`
	def __parent_is_not_planned(self, pnum: int, p_url: str) -> bool:
		from Df.Harness.lib.issue_turn import dfh_load_issue_record
		rec = dfh_load_issue_record(self.__auditor.workspace.evidence_issue_files(self.__auditor.root, self.__slug, f'issue-{int(pnum)}.json', self.__auditor.candidate_repos))
		r = 'not_planned' == str((rec or {}).get('state_reason') or '').strip().lower()
		if not r:
			gh_raw = (self.__auditor.turn_state or {}).get('github_issues') or {}
			items = list((self.__auditor.turn or {}).get('issue_actions') or ()) + (list(gh_raw.values()) if isinstance(gh_raw, dict) else list(gh_raw))
			r = any(('not_planned' == str(it.get('state_reason') or '').strip().lower() for it in items if isinstance(it, dict) and p_url == str(it.get('url') or '').strip()))
		return r
	# 2026-12-24 "Resolve interim-wait FILE-3 conflict and stale scope_deferral_check entries on interrupted turns": https://github.com/dmitry-ai/harness/issues/900
	# @used-by :func:`agent_tools.issues.scope_completeness.flag_parent_and_deferred_children()`
	# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.check_multi_subtask_decomposition()`
	# @used-by :meth:`test_scope_deferral_dedup_and_terminal_conflict.ScopeDeferralDedupAndTerminalConflictTests.test_01_scope_completeness_dedups_multi_worktree_slug_and_evaluator_filters_closed_evidence()`
	# @used-by :meth:`test_scope_deferral_dedup_and_terminal_conflict.ScopeDeferralDedupAndTerminalConflictTests.test_03_r2_unclosed_parent_dedup_peer_evidence_and_altered_conflict_bytes()`
	def check(self, code_repo: Path, parent_nums: set[int]) -> None:
		from Df.Harness.Grounding.ScopeDeferralEvaluator import ScopeDeferralEvaluator
		checked_parents = set(getattr(self.__auditor, '_checked_unclosed_parents', ()))
		slug_low = self.__slug.lower()
		for pnum in sorted(parent_nums):
			if (slug_low, pnum) not in checked_parents:
				checked_parents.add((slug_low, pnum))
				self.__flag_unclosed_parent(code_repo, pnum)
		self.__auditor._checked_unclosed_parents = checked_parents
		deferred = self.find_open_deferred_children()
		if deferred:
			recorded = list(getattr(self.__auditor, 'deferred_children', ()))
			seen = {(str(d.get('repo') or '').lower(), int(d['parent_number'])) for d in recorded if isinstance(d, dict) and isinstance(d.get('parent_number'), int) and (not isinstance(d.get('parent_number'), bool))}
			has_consent = None is not ScopeDeferralEvaluator.find_explicit_stop_consent(self.__auditor.turn, self.__auditor.turn_state)
			for pnum, child_urls in sorted(deferred.items()):
				self.__append_deferred_entry(recorded, seen, pnum, child_urls, has_consent)
			self.__auditor.deferred_children = recorded
	# @used-by :func:`agent_tools.issues.scope_completeness.find_open_deferred_children()`
	# @used-by :meth:`ScopeCompletenessChecker.check()`
	# @used-by :meth:`test_df_harness_s11_wave2c_issues.DfHarnessS11Wave2CIssuesTests.test_parity_and_scope_completeness()`
	def find_open_deferred_children(self) -> dict[int, list[str]]:
		grouped: dict[int, list[str]] = {}
		slug_low = self.__slug.lower()
		for issue_url, info in sorted(self.__auditor.turn_issues.items()):
			if info.get('repo', '').lower() != slug_low or (not self.__issue_created_in_turn(info)):
				continue
			num = int(info['number'])
			pnum = self.__auditor.resolve_parent_number(info['repo'], num, require_parent_evidence=False)
			if None is pnum:
				continue
			eff_state = self.__auditor.workspace.evidence_issue_state(self.__auditor.root, self.__slug, num, self.__auditor.candidate_repos) or info.get('state') or 'open'
			if 'closed' != eff_state:
				grouped.setdefault(pnum, []).append(issue_url)
		return grouped