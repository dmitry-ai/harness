# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
# 2026-12-29
# "Unify pre-flight and post-flight issue body grounding in IssueEvidenceGrounder":
# https://github.com/dmitry-ai/harness/issues/1279
from Df.Harness.Issue.IssueEvidenceGrounder import IssueEvidenceGrounder
from Df.Harness.lib.issue import dfh_emit_grounding_failure
from agent_tools.cli_common import dump_json
import argparse
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
class CommentGrounder:
	# @used-by :func:`agent_tools.issues.comment_grounding.check_comment_grounding()`
	# @used-by :func:`agent_tools.issues.comment_grounding.check_comment_preflight()`
	# @used-by :meth:`Df.Harness.Issue.CloseCommentValidator.CloseCommentValidator.validate()`
	# @used-by :meth:`Df.Harness.Issue.Service.Service.cmd_comment()`
	# @used-by tests/141–160/143.py::T143::t2
	def __init__(self, workspace, repo: str, consumable: list[tuple[Path, bytes]], *, project_root: str | Path | None=None, repo_root: str | Path | None=None) -> None:
		self.__workspace = workspace
		self.__repo = repo
		self.__consumable = consumable
		self.__project_root = project_root
		self.__repo_root = repo_root
	# @used-by :func:`agent_tools.issues.comment_grounding.check_comment_grounding()`
	# @used-by :meth:`CommentGrounder.check_preflight()`
	# @used-by :meth:`Df.Harness.Issue.CloseCommentValidator.CloseCommentValidator.validate()`
	# @used-by tests/141–160/143.py::T143::t2
	def check_grounding(self, text: str | None) -> list[str]:
		# 2026-12-29
		# "Unify pre-flight and post-flight issue body grounding in IssueEvidenceGrounder":
		# https://github.com/dmitry-ai/harness/issues/1279
		return IssueEvidenceGrounder.ground_text(text, self.__repo, {'fallback_cwd': True, 'project_root': self.__project_root, 'repo_root': self.__repo_root, 'source_files': self.__consumable, 'workspace': self.__workspace})
	# @used-by :func:`agent_tools.issues.comment_grounding.check_comment_preflight()`
	# @used-by :meth:`Df.Harness.Issue.Service.Service.cmd_comment()`
	def check_preflight(self, args: argparse.Namespace, body: str) -> int | None:
		existing_cids = self.__workspace.find_existing_issue_comments(self.__consumable, self.__repo, args.issue, project_root=self.__project_root) if None is args.comment_id and None is not args.issue and (not getattr(args, 'allow_additional_comment', False)) else []
		if existing_cids:
			dump_json({'ok': False, 'action': 'comment', 'stage': 'idempotent_comment_gate', 'repo': self.__repo, 'issue': args.issue, 'existing_comment_ids': existing_cids, 'error': f'EXEC-5 / SCOPE-2: Issue #{args.issue} already has tracked comment(s) {existing_cids} in KB/Evidence/GitHub; use --comment-id {existing_cids[-1]} to update the existing comment in place instead of posting a duplicate comment (or pass --allow-additional-comment if explicitly instructed)'})
			r: int | None = 2
		else:
			g_errors = self.check_grounding(body)
			r = dfh_emit_grounding_failure('comment', self.__repo, g_errors, number=getattr(args, 'issue', None), comment_id=getattr(args, 'comment_id', None)) if g_errors else None
		return r
