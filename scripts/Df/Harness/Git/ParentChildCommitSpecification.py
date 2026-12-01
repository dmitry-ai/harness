# 2026-12-01 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from typing import Any
# 2026-12-01 "Implement ParentChildCommitSpecification for pre-commit blocking and post-push closure reconciliation": https://github.com/dmitry-ai/harness/issues/499
class ParentChildCommitSpecification:
	# @used-by :meth:`ParentChildCommitSpecification.evaluate_parent_closure()`
	@staticmethod
	def __completed_children(children: Sequence[Mapping[str, Any]], visiting: set[int]) -> list[dict[str, Any]]:
		return [dict(c) for c in children if 'closed' == c.get('state') and 'not_planned' != str(c.get('state_reason') or '').lower() and c.get('number') not in visiting]
	# @used-by :meth:`ParentChildCommitSpecification.evaluate_parent_closure()`
	@staticmethod
	def __open_child_urls(children: Sequence[Mapping[str, Any]]) -> list[str]:
		return [str(c.get('url') or f"#{c.get('number')}") for c in children if 'closed' != c.get('state')]
	# @used-by :meth:`Df.Harness.Git.IssueCloseVerifier.IssueCloseVerifier.__verify_parent_children()`
	@classmethod
	def evaluate_parent_closure(cls, issue_url: str, commit_sha: str | None, children: Sequence[Mapping[str, Any]], *, commit_on_upstream: bool, visiting: set[int]) -> tuple[list[dict[str, Any]], bool]:
		if commit_sha and (not commit_on_upstream):
			raise ValueError(f'EXEC-5 violation: parent issue {issue_url} has child subtask issues and must document the original problem without direct monolithic code commits ({commit_sha[:12]})')
		open_children = cls.__open_child_urls(children)
		if open_children:
			joined_open = ', '.join(open_children)
			raise ValueError(f'EXEC-5 violation: parent issue {issue_url} cannot be closed as completed while child issue(s) remain open: {joined_open}')
		completed = cls.__completed_children(children, visiting)
		if not completed:
			raise ValueError(f'EXEC-5 violation: parent issue {issue_url} has no completed child issues with verified commits')
		return (completed, bool(commit_sha and commit_on_upstream))
	# @used-by :meth:`Df.Harness.Git.IssueWorkflowVerifier.IssueWorkflowVerifier.__verify_parent_and_children()`
	# @used-by :meth:`test_parent_child_commit_specification.ParentChildCommitSpecificationTests.test_pre_commit_and_commit_msg_block_direct_commit_to_parent_with_tracked_child()`
	@staticmethod
	def verify_new_commit(issue_url: str, issue_number: int, children: Sequence[Mapping[str, Any]]) -> None:
		if children:
			child_refs = ', '.join((str(c.get('url') or f"#{c.get('number')}") for c in children))
			raise ValueError(f'EXEC-5 violation: parent issue {issue_url} already has tracked child subtask issue(s) ({child_refs}); commit code against a child subtask issue (--parent {issue_number}) instead of directly against the parent')
