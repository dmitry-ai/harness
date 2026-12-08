# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.lib.shell import dfh_normalize_commit_message, dfh_parse_issue_url
# 2026-12-08 "Move commit-message issue URL policy to OS-argv boundary behind CommitMessagePolicySpecification": https://github.com/dmitry-ai/harness/issues/621
class CommitMessagePolicySpecification:
	# @used-by :meth:`Df.Harness.Git.IssueWorkflowVerifier.IssueWorkflowVerifier.verify()`
	# @used-by :meth:`Df.Harness.Git.PushValidator.PushValidator.__verify_commit()`
	# @used-by :meth:`test_commit_message_policy_spec.CommitMessagePolicySpecificationTests.test_01_specification_tracked_vs_untracked_messages()`
	def __init__(self, gate) -> None:
		self.__gate = gate
	# @used-by :meth:`CommitMessagePolicySpecification.is_satisfied_by()`
	# @used-by :meth:`Df.Harness.Git.IssueWorkflowVerifier.IssueWorkflowVerifier.verify()`
	# @used-by :meth:`test_commit_message_policy_spec.CommitMessagePolicySpecificationTests.test_01_specification_tracked_vs_untracked_messages()`
	def is_issue_tracked(self) -> bool:
		return bool(self.__gate.is_issue_tracked())
	# @used-by :meth:`CommitMessagePolicySpecification.verify()`
	# @used-by :meth:`test_commit_message_policy_spec.CommitMessagePolicySpecificationTests.test_01_specification_tracked_vs_untracked_messages()`
	def is_satisfied_by(self, message: str | None) -> bool:
		return (not self.is_issue_tracked()) or None is message or None is not dfh_parse_issue_url(dfh_normalize_commit_message(message))
	# @used-by :meth:`Df.Harness.Git.IssueWorkflowVerifier.IssueWorkflowVerifier.verify()`
	# @used-by :meth:`Df.Harness.Git.PushValidator.PushValidator.__verify_commit()`
	# @used-by :meth:`test_commit_message_policy_spec.CommitMessagePolicySpecificationTests.test_01_specification_tracked_vs_untracked_messages()`
	def verify(self, message: str | None, *, prefix: str='') -> str | None:
		r = None
		if None is not message:
			if not self.is_satisfied_by(message):
				lead = 'commit' if prefix else 'Commit'
				raise ValueError(f'{prefix}{lead} message for an agent commit must contain only the GitHub Issue URL (https://github.com/<owner>/<repo>/issues/<N>)')
			r = dfh_normalize_commit_message(message)
		return r
