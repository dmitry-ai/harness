# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Core.lib.array.other.unique_fast import dfa_unique_fast
import re
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
ISSUE_LINKED_CODE_SUFFIXES = ('.py', '.js', '.mjs', '.cjs', '.ts', '.tsx', '.jsx', '.cs', '.ps1', '.sh', '.bash', '.cmd', '.bat', '.vbs')
READ_SUBCOMMANDS = ('status', 'diff', 'log', 'rev-parse', 'show', 'ls-files')
_COMMIT_MESSAGE_ISSUE_URL_RE = re.compile(r'^https://github\.com/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)/issues/(\d+)$')
_GITHUB_ISSUE_URL_RE = re.compile(r'https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/issues/\d+\b')
# @used-by :func:`agent_tools.shell_audit.extract_comment_issue_urls()`
# @used-by :meth:`Df.Harness.Git.RepoGate.RepoGate.extract_added_diff_urls()`
# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.inspect_touched_code_file()`
def dfh_extract_comment_issue_urls(text: str) -> set[str]:
	r: set[str] = set()
	for line in (text or '').splitlines():
		if re.match(r'^\s*(?:#|//|REM\b|/\*|\*)', line, re.I):
			r.update(_GITHUB_ISSUE_URL_RE.findall(line))
	return r
# @used-by :meth:`Df.Harness.Completion.BlockedReportScopeSpecification.BlockedReportScopeSpecification.__candidate_turn_issues()`
# @used-by :meth:`Df.Harness.Completion.BlockedReportScopeSpecification.BlockedReportScopeSpecification.__documented_blocked_family()`
# @used-by :meth:`Df.Harness.Completion.BlockedReportScopeSpecification.BlockedReportScopeSpecification.__has_uncovered_open_issue()`
# @used-by :meth:`Df.Harness.Completion.BlockedReportScopeSpecification.BlockedReportScopeSpecification.pivot_escalation_issue()`
# @used-by :meth:`Df.Harness.Git.BatchReplayEngine.BatchReplayEngine.__replay_single_commit()`
# @used-by :meth:`Df.Harness.Git.IssueCloseVerifier.IssueCloseVerifier.__ensure_clean()`
# @used-by :meth:`Df.Harness.Git.IssueCloseVerifier.IssueCloseVerifier.verify()`
# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__check_parent_requirement()`
# @used-by :meth:`Df.Harness.Issue.CrossRepoIssueLinkageSpecification.CrossRepoIssueLinkageSpecification.extract_related_urls()`
# @used-by :meth:`Df.Harness.Issue.ParentRequirementSpecification.ParentRequirementSpecification.__committed_issue_numbers()`
# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.__has_workspace_parent_issue()`
# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.__inspect_latest_commits()`
# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.inspect_touched_code_file()`
# @used-by :meth:`Df.Harness.Issue.TurnProvenanceRepository.TurnProvenanceRepository.__is_foreign_upstream_commit()`
# @used-by :meth:`Df.Harness.Issue.TurnProvenanceRepository.TurnProvenanceRepository.__issue_committed_pair()`
# @used-by :meth:`Df.Harness.Issue.TurnProvenanceRepository.TurnProvenanceRepository.__semver_release_for_url()`
# @used-by :meth:`Df.Harness.Issue.TurnProvenanceRepository.TurnProvenanceRepository.scope_turn_commit_urls()`
# @used-by tests/21–40/29.py::T29::t1
# @used-by tests/21–40/29.py::T29::t12
def dfh_extract_issue_urls(text: str) -> list[str]:
	return dfa_unique_fast(_GITHUB_ISSUE_URL_RE.findall(text or ''))
# @used-by :func:`agent_tools.shell_audit.normalize_commit_message()`
# @used-by :meth:`Df.Harness.Git.CommitMessagePolicySpecification.CommitMessagePolicySpecification.is_satisfied_by()`
# @used-by :meth:`Df.Harness.Git.CommitMessagePolicySpecification.CommitMessagePolicySpecification.verify()`
def dfh_normalize_commit_message(message: str | None) -> str:
	return '\n'.join((line for line in (message or '').splitlines() if not line.startswith('#'))).strip()
# @used-by :func:`Df.Harness.lib.issue_turn.dfh_merge_turn_issue_item()`
# @used-by :func:`Df.Harness.lib.problem_issue_urls.dfh_parse_github_issue_url()`
# @used-by :func:`agent_tools.shell_audit.parse_issue_url()`
# @used-by :meth:`Df.Harness.Arch.SiblingSupersessionSpecification.SiblingSupersessionSpecification.__load_unlinked_issue()`
# @used-by :meth:`Df.Harness.Arch.SiblingSupersessionSpecification.SiblingSupersessionSpecification.resolve_unlinked_parent_url()`
# @used-by :meth:`Df.Harness.Arch.SubtaskSliceSpecification.SubtaskSliceSpecification.__active_child_refs()`
# @used-by :meth:`Df.Harness.Arch.TriageIssuePolicy.TriageIssuePolicy.validate_problem_mode()`
# @used-by :meth:`Df.Harness.Completion.BlockedReportScopeSpecification.BlockedReportScopeSpecification.__issue_state_and_parent()`
# @used-by :meth:`Df.Harness.Completion.BlockedReportScopeSpecification.BlockedReportScopeSpecification.__match_local_request_issue()`
# @used-by :meth:`Df.Harness.Git.CommitMessagePolicySpecification.CommitMessagePolicySpecification.is_satisfied_by()`
# @used-by :meth:`Df.Harness.Git.IssueWorkflowVerifier.IssueWorkflowVerifier.__verify_single_url()`
# @used-by :meth:`Df.Harness.Grounding.ScopeDeferralEvaluator.ScopeDeferralEvaluator.__is_closed_in_evidence()`
# @used-by :meth:`Df.Harness.Issue.ChildCreatePolicySpecification.ChildCreatePolicySpecification.__match_slot_entry()`
# @used-by :meth:`Df.Harness.Issue.ChildCreatePolicySpecification.ChildCreatePolicySpecification.__uncovered_entry_hits()`
# @used-by :meth:`Df.Harness.Issue.CrossRepoIssueLinkageSpecification.CrossRepoIssueLinkageSpecification.__load_link_graph()`
# @used-by :meth:`Df.Harness.Issue.CrossRepoIssueLinkageSpecification.CrossRepoIssueLinkageSpecification.extract_related_urls()`
# @used-by :meth:`Df.Harness.Issue.CrossRepoLinkSynchronizer.CrossRepoLinkSynchronizer.__validate_target_snap()`
# @used-by :meth:`Df.Harness.Issue.IssueFirstEvaluator.IssueFirstEvaluator.__extract_request_refs()`
# @used-by :meth:`Df.Harness.Issue.OrphanTurnIssueSpecification.OrphanTurnIssueSpecification.__committed_parent_urls()`
# @used-by :meth:`Df.Harness.Issue.OrphanTurnIssueSpecification.OrphanTurnIssueSpecification.evaluate()`
# @used-by :meth:`Df.Harness.Issue.ParentRequirementSpecification.ParentRequirementSpecification.__committed_issue_numbers()`
# @used-by :meth:`Df.Harness.Issue.ParentRequirementSpecification.ParentRequirementSpecification.check_commit_requires_parent()`
# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.__committed_parent_numbers()`
# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.__has_workspace_parent_issue()`
# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.__parent_linked_committed_urls()`
# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.__verify_required_repo_issues()`
# @used-by :meth:`Df.Harness.Issue.TurnProvenanceRepository.TurnProvenanceRepository.__is_foreign_upstream_commit()`
def dfh_parse_issue_url(url: str) -> tuple[str, int] | None:
	m = _COMMIT_MESSAGE_ISSUE_URL_RE.fullmatch((url or '').strip())
	return (m.group(1), int(m.group(2))) if m else None
# @used-by :func:`agent_tools.shell_audit.protected_browser_perimeter()`
# @used-by :meth:`Df.Harness.Git.CdpBypassAudit.CdpBypassAudit.detect()`
def dfh_protected_browser_perimeter(config=None) -> dict:
	from agent_tools import runtime as _rt
	from agent_tools.runtime_cache import cached_browser_perimeter
	return cached_browser_perimeter(config, _rt)
