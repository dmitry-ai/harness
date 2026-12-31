# 2026-11-13 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
from Df.Harness.Issue.ParityAuditor import ParityAuditor
from Df.Harness.Issue.TurnAuditor import TurnAuditor
from Df.Harness.lib.issue_turn import dfh_extract_implemented_m_roots
from .issues import IssueEvidenceWorkspace, TurnIssueLifecycleAuditor
from .issues.parity import check_similar_project_parity, extract_implemented_m_roots, similar_project_repo_slugs
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
_check_similar_project_parity = check_similar_project_parity
_extract_implemented_m_roots_from_response = dfh_extract_implemented_m_roots
# 2026-12-16 "Exempt external closed standalone repairs from TurnAuditor multi-commit check": https://github.com/dmitry-ai/harness/issues/770
# @used-by :mod:`agent_tools.issue_lifecycle`
# @uses :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.__getattr__()`
def _check_multi_subtask_decomposition(root: Path, response, repo_touched: dict, committed_by_repo: dict[Path, set[str]], turn_issues: dict, required_issues_by_repo: dict[Path, set[str]], candidate_repos: list[Path], violations: list[str]) -> None:
	auditor = TurnAuditor(Path(root), {}, None, response)
	auditor.repo_touched = repo_touched
	auditor.turn_issues = turn_issues
	auditor.candidate_repos = candidate_repos
	auditor.workspace_code_repos = {Path(c).resolve() for c in candidate_repos}
	auditor.violations = violations
	auditor._check_multi_subtask_decomposition(committed_by_repo, required_issues_by_repo)
# @used-by :mod:`agent_tools.issue_lifecycle`
def _collect_turn_issues(turn: dict, turn_state: dict | None) -> dict[str, dict]:
	return TurnAuditor.collect_turn_issues(turn, turn_state)
# @used-by :func:`Df.Harness.lib.completion_commands._collect_check_payload()`
# @used-by :func:`Df.Harness.lib.completion_state._initial_lifecycle_checks()`
# @used-by :func:`Df.Harness.lib.completion_state._refresh_active_turn_checks()`
# @used-by :func:`agent_tools.completion._completion_ops()`
# @used-by :meth:`Df.Harness.Completion.AnswerCheckReceipt.AnswerCheckReceipt.resolve_hygiene_fns()`
# @used-by :mod:`agent_tools.issue_lifecycle`
def code_and_issue_lifecycle_status(root, turn, turn_state=None, response=None) -> dict:
	return TurnAuditor(Path(root), turn, turn_state, response).audit()
# @used-by :meth:`Df.Harness.Tdd.RatchetGuard.RatchetGuard.__find_issue_approval()`
# @used-by :mod:`agent_tools.issue_lifecycle`
def evidence_issue_files(root: Path, repo_slug: str, fname: str, candidate_repos=()) -> list[Path]:
	return EvidenceWorkspace.evidence_issue_files(root, repo_slug, fname, candidate_repos)
# @used-by :mod:`agent_tools.issue_lifecycle`
def evidence_issue_state(root: Path, repo_slug: str, number: int, candidate_repos=()) -> str | None:
	return EvidenceWorkspace.evidence_issue_state(root, repo_slug, number, candidate_repos)
# @used-by :meth:`Df.Harness.Tdd.Exemption.Exemption.verify_staged_issue_urls()`
# @used-by :meth:`Df.Harness.Tdd.MechanicalExemption.MechanicalExemption.__resolve_existing_repo()`
# @used-by :mod:`agent_tools.issue_lifecycle`
def origin_repo_slug(code_repo: Path) -> str | None:
	return EvidenceWorkspace.origin_repo_slug(code_repo)
__all__ = ('IssueEvidenceWorkspace', 'ParityAuditor', 'TurnIssueLifecycleAuditor', '_check_multi_subtask_decomposition', '_check_similar_project_parity', '_collect_turn_issues', '_extract_implemented_m_roots_from_response', 'check_similar_project_parity', 'code_and_issue_lifecycle_status', 'evidence_issue_files', 'evidence_issue_state', 'extract_implemented_m_roots', 'origin_repo_slug', 'similar_project_repo_slugs')
