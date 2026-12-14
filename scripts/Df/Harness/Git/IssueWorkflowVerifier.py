# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
# 2026-12-08 "Move commit-message issue URL policy to OS-argv boundary behind CommitMessagePolicySpecification": https://github.com/dmitry-ai/harness/issues/621
from Df.Harness.Git.CommitMessagePolicySpecification import CommitMessagePolicySpecification
# 2026-12-01 "Implement ParentChildCommitSpecification for pre-commit blocking and post-push closure reconciliation": https://github.com/dmitry-ai/harness/issues/499
from Df.Harness.Git.ParentChildCommitSpecification import ParentChildCommitSpecification
from Df.Harness.lib.shell import dfh_parse_issue_url
import json
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
class IssueWorkflowVerifier:
	# @used-by :meth:`Df.Harness.Git.RepoGate.RepoGate.verify_issue_workflow()`
	# @used-by :meth:`test_commit_message_policy_spec.CommitMessagePolicySpecificationTests.test_03_issue_workflow_verifier_gates_urls_and_staged_diff_on_is_issue_tracked()`
	# @used-by :meth:`test_df_harness_s11_wave2c_cov_git.DfHarnessS11Wave2CCovGitTests.test_issue_workflow_verifier_tracked_evidence()`
	# @used-by :meth:`test_df_harness_s11_wave2c_git.DfHarnessS11Wave2CGitTests.test_git_gate_worktree_locks_and_issues()`
	# @used-by :meth:`test_failfast_parent_requirement_guard.FailFastParentRequirementGuardTests.test_03_pre_commit_and_worktree_land_block_unparented_multi_issue_turn_commit()`
	# @used-by :meth:`test_triage_split_and_regression_genealogy.TriageSplitAndRegressionGenealogyTests.test_03b_triage_locks_direct_and_child_commits_until_parent_upgraded()`
	def __init__(self, gate) -> None:
		self.__gate = gate
	# @used-by :meth:`IssueWorkflowVerifier.__verify_parent_and_children()`
	@staticmethod
	def __extract_parent(ev_data: dict, u_slug: str) -> int | None:
		from Df.Harness.Issue.Linter import Linter
		iss_obj = ev_data.get('issue') if isinstance(ev_data.get('issue'), dict) else ev_data
		raw_p = ev_data.get('parent_number')
		if not isinstance(raw_p, int) or isinstance(raw_p, bool):
			raw_p = iss_obj.get('parent_number') if isinstance(iss_obj, dict) else None
		if not isinstance(raw_p, int) or isinstance(raw_p, bool):
			raw_p = Linter.extract_parent_number(str((iss_obj or {}).get('body') or ''), u_slug)
		return raw_p if isinstance(raw_p, int) and (not isinstance(raw_p, bool)) else None
	# 2026-12-01 "Implement ParentChildCommitSpecification for pre-commit blocking and post-push closure reconciliation": https://github.com/dmitry-ai/harness/issues/499
	# 2026-12-07 "Implement triage split and zero-subprocess regression genealogy": https://github.com/dmitry-ai/harness/issues/579
	# @used-by :meth:`IssueWorkflowVerifier.__verify_parent_and_children()`
	# @used-by :meth:`IssueWorkflowVerifier.__verify_parent_evidence()`
	@staticmethod
	def __load_json_dict(ev_file: Path) -> dict | None:
		try:
			loaded = json.loads(ev_file.read_text(encoding='utf-8'))
			r = loaded if isinstance(loaded, dict) else None
		except (OSError, ValueError):
			r = None
		return r
	# 2026-12-01 "Implement ParentChildCommitSpecification for pre-commit blocking and post-push closure reconciliation": https://github.com/dmitry-ai/harness/issues/499
	# 2026-12-07 "Implement triage split and zero-subprocess regression genealogy": https://github.com/dmitry-ai/harness/issues/579
	# 2026-12-14 "Enforce fail-fast parent requirement in Service and Git gates": https://github.com/dmitry-ai/harness/issues/750
	# @used-by :meth:`IssueWorkflowVerifier.__verify_single_url()`
	def __verify_parent_and_children(self, proj_root: Path, u_slug: str, u_num: int, url: str, ev_file: Path, *, is_commit_url: bool=False) -> None:
		from Df.Harness.Arch.TriageIssuePolicy import TriageIssuePolicy
		from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
		ev_data = self.__load_json_dict(ev_file)
		if isinstance(ev_data, dict):
			# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
			ev_mode = TriageIssuePolicy.deferred_design_mode(ev_data)
			if None is not ev_mode:
				raise ValueError(f'EXEC-5 ISSUE-FIRST-GATE: Referenced issue {url} is marked {ev_mode}; upgrade it with an approved architecture design before committing code')
			parent_num = self.__extract_parent(ev_data, u_slug)
			if None is not parent_num and parent_num != u_num:
				self.__verify_parent_evidence(proj_root, u_slug, parent_num, url)
			elif is_commit_url:
				from Df.Harness.Issue.ParentRequirementSpecification import ParentRequirementSpecification
				if None is not (p_err := ParentRequirementSpecification.check_commit_requires_parent(self.__gate.root, proj_root, url, ev_data=ev_data)):
					raise ValueError(p_err)
		children = EvidenceWorkspace().find_tracked_child_issues(u_slug, u_num, project_root=proj_root, code_repo=self.__gate.root)
		ParentChildCommitSpecification.verify_new_commit(url, u_num, children)
	# 2026-12-14 "Enforce fail-fast parent requirement in Service and Git gates": https://github.com/dmitry-ai/harness/issues/750
	# @used-by :meth:`IssueWorkflowVerifier.__verify_parent_and_children()`
	def __verify_parent_evidence(self, proj_root: Path, u_slug: str, parent_num: int, url: str) -> None:
		from Df.Harness.Arch.TriageIssuePolicy import TriageIssuePolicy
		from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
		p_files = EvidenceWorkspace.evidence_issue_files(proj_root, u_slug, f'issue-{parent_num}.json', candidate_repos=[self.__gate.root])
		if not p_files:
			raise ValueError(f'EXEC-5 ISSUE-FIRST-GATE: Child issue {url} references parent #{parent_num}, which has no saved API read-back Evidence JSON (issue-{parent_num}.json)')
		p_mode = TriageIssuePolicy.deferred_design_mode(self.__load_json_dict(p_files[0]))
		if None is not p_mode:
			raise ValueError(f'EXEC-5 ISSUE-FIRST-GATE: Child issue {url} references parent #{parent_num}, which is marked {p_mode}; upgrade parent #{parent_num} with an approved architecture design before committing code')
	# @used-by :meth:`IssueWorkflowVerifier.__verify_tracked_evidence()`
	def __verify_single_url(self, proj_root: Path, repo_slug: str, url: str, *, is_commit_url: bool=False) -> None:
		from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
		parsed = dfh_parse_issue_url(url)
		if None is not parsed:
			u_slug, u_num = parsed
			if u_slug.lower() != repo_slug.lower():
				raise ValueError(f'EXEC-5 ISSUE-FIRST-GATE: Referenced issue {url} does not match repository {repo_slug}')
			ev_files = EvidenceWorkspace.evidence_issue_files(proj_root, u_slug, f'issue-{u_num}.json', candidate_repos=[self.__gate.root])
			if not ev_files:
				raise ValueError(f'EXEC-5 ISSUE-FIRST-GATE: Referenced issue {url} has no saved API read-back Evidence JSON (issue-{u_num}.json); create or fetch the parent issue via df_github_issue.py before writing tests or code')
			# 2026-12-01 "Implement ParentChildCommitSpecification for pre-commit blocking and post-push closure reconciliation": https://github.com/dmitry-ai/harness/issues/499
			self.__verify_parent_and_children(proj_root, u_slug, u_num, url, ev_files[0], is_commit_url=is_commit_url)
	# @used-by :meth:`IssueWorkflowVerifier.verify()`
	def __verify_tracked_evidence(self, stripped_msg: str | None, all_new_diff_urls: set[str]) -> None:
		from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
		repo_slug = EvidenceWorkspace.origin_repo_slug(self.__gate.root)
		if repo_slug:
			urls: list[str] = [stripped_msg] if None is not stripped_msg else []
			urls.extend((u for u in sorted(all_new_diff_urls) if u not in urls))
			proj_root = self.__gate.tdd_project_root()
			for url in urls:
				self.__verify_single_url(proj_root, repo_slug, url, is_commit_url=url == stripped_msg)
	# 2026-12-08 "Move commit-message issue URL policy to OS-argv boundary behind CommitMessagePolicySpecification": https://github.com/dmitry-ai/harness/issues/621
	# @used-by :meth:`Df.Harness.Git.RepoGate.RepoGate.verify_issue_workflow()`
	# @used-by :meth:`test_commit_message_policy_spec.CommitMessagePolicySpecificationTests.test_03_issue_workflow_verifier_gates_urls_and_staged_diff_on_is_issue_tracked()`
	# @used-by :meth:`test_df_harness_s11_wave2c_cov_git.DfHarnessS11Wave2CCovGitTests.test_issue_workflow_verifier_tracked_evidence()`
	# @used-by :meth:`test_df_harness_s11_wave2c_git.DfHarnessS11Wave2CGitTests.test_git_gate_worktree_locks_and_issues()`
	# @used-by :meth:`test_failfast_parent_requirement_guard.FailFastParentRequirementGuardTests.test_03_pre_commit_and_worktree_land_block_unparented_multi_issue_turn_commit()`
	# @used-by :meth:`test_triage_split_and_regression_genealogy.TriageSplitAndRegressionGenealogyTests.test_03b_triage_locks_direct_and_child_commits_until_parent_upgraded()`
	# @uses :meth:`Df.Harness.Git.RepoGate.RepoGate.__getattr__()`
	def verify(self, relative: list[str], message: str | None=None, *, agent_context: bool=True) -> None:
		if agent_context:
			spec = CommitMessagePolicySpecification(self.__gate)
			if spec.is_issue_tracked():
				stripped_msg = spec.verify(message)
				from agent_tools.tdd.exemption import verify_staged_issue_urls
				all_new = verify_staged_issue_urls(self.__gate, relative, stripped_msg, project_root=self.__gate.tdd_project_root())
				self.__verify_tracked_evidence(stripped_msg, all_new)
