# 2026-10-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.Issue.BatchRunner import BatchRunner
from Df.Harness.Issue.DirtyIssueFirstScanner import DirtyIssueFirstScanner
from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
from Df.Harness.Issue.Linter import Linter
from Df.Harness.Issue.PendingPeerFinder import PendingPeerFinder
from Df.Harness.Issue.Service import Service
from Df.Harness.lib.issue import dfh_gh_api_call
from .cli_common import consume_unchanged_files, dump_json
from .git_gate import is_issue_tracked_code_repo, verify_repo_issue_ready_for_close
from .issues import GitHubIssueService, IssueEvidenceWorkspace, IssueMarkdownLinter
from .issues.linter import REPO_RE
from .runtime import HARNESS_META
import argparse
import subprocess
import sys
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
_COMMON_TAIL_SPECS = (('--target-locale', {'default': 'en-US', 'help': 'Expected target locale (default: en-US per TEXT-1).'}), ('--project-root', {'help': 'Optional explicit project root directory.'}), ('--repo-root', {'help': 'Optional explicit local Git repository or linked worktree root.'}), ('--conversation', {'help': 'Optional explicit active conversation UUID for turn-state attribution.'}), ('--consume-input', {'action': 'store_true', 'help': 'Delete input file(s) after verified publication.'}))
# 2026-12-30
# "Add bidirectional --related cross-repo issue linking and closure verification":
# https://github.com/dmitry-ai/harness/issues/1403
_RELATED_SPEC = ('--related', {'action': 'append', 'help': 'Related GitHub issue URL(s) to link bidirectionally (repeatable or comma-separated).'})
_REPO_SPEC = (('--repo', '-R'), {'required': True, 'help': 'Target repository in owner/repo format.'})
_consume_files = consume_unchanged_files
_LINTER: Linter = Linter()
_WORKSPACE: EvidenceWorkspace = EvidenceWorkspace()
# @used-by unused
def _dirty_issue_first_files(repo: str, *, project_root: str | Path | None=None, source_files: list[tuple[Path, bytes]] | None=None, repo_root: str | Path | None=None) -> list[str]:
	return DirtyIssueFirstScanner(_WORKSPACE, repo, project_root=project_root, source_files=source_files, repo_root=repo_root).scan()
# @used-by unused
def _find_existing_issue_comments(source_files: list[tuple[Path, bytes]], repo: str, issue_num: int, project_root: str | Path | None=None) -> list[int]:
	return _WORKSPACE.find_existing_issue_comments(source_files, repo, issue_num, project_root=project_root)
# @used-by :mod:`agent_tools.github_issue`
def _find_local_code_repo(repo: str, project_root: str | Path | None=None, source_files: list[tuple[Path, bytes]] | None=None, *, repo_root: str | Path | None=None) -> Path | None:
	return _WORKSPACE.find_local_code_repo(repo, project_root=project_root, source_files=source_files, repo_root=repo_root)
# @used-by :func:`_service()`
def _gh_api(endpoint: str, *, method: str='GET', payload: dict[str, Any] | None=None, paginate: bool=False) -> Any:
	return dfh_gh_api_call(endpoint, method=method, payload=payload, paginate=paginate, runner=subprocess.run)
# @used-by unused
def _issue_target_for_path(target_path: Path) -> tuple[Path, Path] | None:
	return _WORKSPACE.issue_target_for_path(target_path)
# @used-by unused
def _load_saved_issue_container_text(source_files: list[tuple[Path, bytes]], repo: str, issue_num: int | None, project_root: str | Path | None=None) -> str | None:
	return _WORKSPACE.load_saved_issue_container_text(source_files, repo, issue_num, project_root=project_root)
# @used-by unused
def _meta_dir_for_project_root(proj_root: Path) -> Path | None:
	return _WORKSPACE.meta_dir_for_project_root(proj_root)
# @used-by unused
def _pending_similar_peer_slugs(code_repo: Path | None, *, repo: str, project_root: str | Path | None=None, source_files: list[tuple[Path, bytes]]=()) -> list[str]:
	return PendingPeerFinder(_WORKSPACE, code_repo, repo=repo, project_root=project_root, source_files=source_files).find()
# @used-by unused
def _persist_issue_evidence(source_files: list[tuple[Path, bytes]], repo: str, fetched: dict[str, Any], *, kind: str='issue', action: str | None=None, project_root: str | Path | None=None, parent_number: int | None=None, conversation_id: str | None=None) -> str | None:
	return _WORKSPACE.persist_issue_evidence(source_files, repo, fetched, kind=kind, action=action, project_root=project_root, parent_number=parent_number, conversation_id=conversation_id)
# @used-by unused
def _record_issue_in_open_turns(turns_dir: Path, repo: str, record: dict[str, Any], action: str | None, *, conversation_id: str | None=None) -> None:
	_WORKSPACE.record_issue_in_open_turns(turns_dir, repo, record, action, conversation_id=conversation_id)
# @used-by unused
# @uses :meth:`Df.Harness.Issue.EvidenceWorkspace.EvidenceWorkspace.repo_matches_slug()`
def _repo_matches_github_slug(code_repo: Path, repo: str) -> bool:
	return _WORKSPACE.repo_matches_slug(code_repo, repo)
# @used-by unused
def _resolve_issue_targets(source_files: list[tuple[Path, bytes]], repo: str, project_root: str | Path | None=None) -> list[tuple[Path, Path]]:
	return _WORKSPACE.resolve_issue_targets(source_files, repo, project_root=project_root)
# @used-by unused
def _saved_issue_parent_number(source_files: list[tuple[Path, bytes]], repo: str, issue_num: int | None, project_root: str | Path | None=None) -> int | None:
	return _WORKSPACE.saved_issue_parent_number(source_files, repo, issue_num, project_root=project_root)
# @used-by :func:`build_parser()`
# @used-by :func:`cmd_audit_repo()`
# @used-by :func:`cmd_close()`
# @used-by :func:`cmd_comment()`
# @used-by :func:`cmd_create()`
# @used-by :func:`cmd_edit()`
# @used-by :func:`cmd_fetch()`
# @used-by :func:`cmd_lint()`
# @used-by :func:`cmd_transfer_repo()`
def _service(args: argparse.Namespace | None=None) -> Service:
	return Service(api_fn=lambda *a, **kw: _gh_api(*a, **kw), linter=_LINTER, workspace=_WORKSPACE, conversation_id=getattr(args, 'conversation', None))
# @used-by unused
def _validate_repo(repo: str) -> str:
	return _LINTER.validate_repo(repo)
# @used-by :mod:`agent_tools.github_issue`
def body_references_parent_issue(body: str, repo: str | None, parent_number: int) -> bool:
	return _LINTER.body_references_parent(body, repo, parent_number)
# @used-by :func:`main()`
# @used-by :mod:`agent_tools.github_issue`
# @used-by tests/181–200/193.py
# @used-by tests/181–200/193.py::T193::_warm_create
# @used-by tests/181–200/193.py::T193::t2
# @used-by tests/181–200/193.py::T193::t3
# @used-by tests/181–200/193.py::T193::t7
# @used-by tests/81–100/82.py
# @used-by tests/81–100/82.py::T82::t1
# @used-by tests/81–100/82.py::T82::t8
def build_parser() -> argparse.ArgumentParser:
	r = argparse.ArgumentParser(prog='df_github_issue.py', description='Create, edit, close, comment, and audit GitHub issues with UTF-8 file input and read-back verification.')
	sub = r.add_subparsers(dest='subcommand', required=True)
	sub_defs = (
		# 2026-12-02 "Scope TriggerClassifier and TurnAuditor to workspace repos and guard RepoLinkResolver OSError": https://github.com/dmitry-ai/harness/issues/443
		# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
		# 2026-12-27 "Wire live CLI context into issue atomicity verification": https://github.com/dmitry-ai/harness/issues/1058
		('lint', 'Validate issue title/body Markdown offline.', cmd_lint, ((('--repo', '-R'), {'help': 'Optional owner/repo slug for validating parent issue URLs.'}), (('--parent', '-p'), {'help': 'Parent problem issue number or URL for a child subtask issue.'}), ('--title', {'help': 'Issue title string.'}), ('--title-file', {'help': 'UTF-8 file containing issue title.'}), ('--body-file', {'required': True, 'help': 'UTF-8 file containing issue/comment Markdown body.'}), ('--target-locale', {'default': 'en-US', 'help': 'Expected target locale (default: en-US per TEXT-1).'}), ('--project-root', {'help': 'Optional explicit project root directory.'}), ('--repo-root', {'help': 'Optional explicit local Git repository or linked worktree root.'}), ('--conversation', {'help': 'Optional explicit active conversation UUID for turn-state attribution.'}))),
		('fetch', 'Fetch an existing GitHub issue read-only and persist verified Evidence JSON.', cmd_fetch, (_REPO_SPEC, (('--issue', '-i'), {'type': int, 'required': True, 'help': 'Issue number.'}), ('--project-root', {'help': 'Optional explicit project root directory.'}), ('--conversation', {'help': 'Optional explicit active conversation UUID for turn-state attribution.'}))),
		('create', 'Create a GitHub issue from a UTF-8 file and verify via API read-back.', cmd_create, (_REPO_SPEC, (('--parent', '-p'), {'help': 'Parent problem issue number or URL for a child subtask issue.'}), (('--title', '-t'), {'help': 'Issue title string.'}), ('--title-file', {'help': 'UTF-8 file containing issue title.'}), (('--body-file', '-F'), {'required': True, 'help': 'UTF-8 file containing issue Markdown body.'}), (('--label', '-l'), {'action': 'append', 'help': 'Issue label(s), repeatable or comma-separated.'}), (('--assignee', '-a'), {'action': 'append', 'help': 'Assignee login(s), repeatable or comma-separated.'}), (('--milestone', '-m'), {'type': int, 'help': 'Milestone number.'}), _RELATED_SPEC, ('--no-metadata', {'action': 'store_true', 'help': 'Skip automatic prepending of the Harness JSON metadata header.'}), *_COMMON_TAIL_SPECS)),
		# 2026-12-16 "Add --label support to df_github_issue.py edit": https://github.com/dmitry-ai/harness/issues/762
		# 2026-12-27
		# "Preserve leading JSON metadata header during df_github_issue edit":
		# https://github.com/dmitry-ai/harness/issues/1068
		('edit', 'Update a GitHub issue from a UTF-8 file and verify via API read-back.', cmd_edit, (_REPO_SPEC, (('--issue', '-i'), {'type': int, 'required': True, 'help': 'Issue number.'}), (('--parent', '-p'), {'help': 'Parent problem issue number or URL for a child subtask issue.'}), (('--title', '-t'), {'help': 'Updated issue title string.'}), ('--title-file', {'help': 'UTF-8 file containing updated issue title.'}), (('--body-file', '-F'), {'help': 'UTF-8 file containing updated issue Markdown body.'}), (('--label', '-l'), {'action': 'append', 'help': 'Issue label(s) to set, repeatable or comma-separated.'}), _RELATED_SPEC, ('--no-metadata', {'action': 'store_true', 'help': 'Skip preserving or prepending the Harness JSON metadata header.'}), ('--state', {'choices': ['open', 'closed'], 'help': 'Optional state change.'}), *_COMMON_TAIL_SPECS)),
		('comment', 'Add or edit an issue comment from a UTF-8 file and verify via API read-back.', cmd_comment, (_REPO_SPEC, (('--issue', '-i'), {'type': int, 'help': 'Issue number (for creating a new comment).'}), (('--comment-id', '-c'), {'type': int, 'help': 'Comment ID (for editing an existing comment).'}), (('--body-file', '-F'), {'required': True, 'help': 'UTF-8 file containing comment Markdown body.'}), ('--allow-additional-comment', {'action': 'store_true', 'help': 'Explicitly allow creating an additional comment on an issue that already has a tracked comment.'}), *_COMMON_TAIL_SPECS)),
		('close', 'Close a GitHub issue with optional verified comment from a UTF-8 file.', cmd_close, (_REPO_SPEC, (('--issue', '-i'), {'type': int, 'required': True, 'help': 'Issue number.'}), (('--reason', '-r'), {'choices': ['completed', 'not_planned'], 'default': 'completed', 'help': 'Closure reason.'}), (('--comment-file', '-F'), {'help': 'Optional UTF-8 file containing closing comment Markdown.'}), _RELATED_SPEC, *_COMMON_TAIL_SPECS)),
		('audit-repo', 'Audit all issues and comments in a repository for syntax/encoding corruption.', cmd_audit_repo, (_REPO_SPEC, ('--state', {'choices': ['all', 'open', 'closed'], 'default': 'all', 'help': 'Issue state filter.'}), ('--include-comments', {'action': 'store_true', 'default': True, 'help': 'Audit issue comments as well.'}), ('--strict-structure', {'action': 'store_true', 'help': 'Also flag historical issues with enumerated titles or bundled subtask bodies.'}), ('--target-locale', {'default': 'en-US', 'help': 'Expected target locale (default: en-US per TEXT-1).'}))),
		('transfer-repo', 'Transfer a GitHub repository to a new owner/organization with read-back verification and Evidence persistence.', cmd_transfer_repo, (_REPO_SPEC, ('--new-owner', {'required': True, 'help': 'Destination GitHub user or organization login.'}), ('--new-name', {'help': 'Optional new repository name after transfer.'}), ('--project-root', {'help': 'Optional explicit project root directory.'}), ('--poll-attempts', {'type': int, 'default': 8, 'help': 'Number of read-back verification attempts.'}), ('--poll-interval', {'type': float, 'default': 1.5, 'help': 'Seconds between read-back verification attempts.'}))),
	)
	BatchRunner.register_subparsers(sub, sub_defs, _COMMON_TAIL_SPECS, _service)
	return r
# @used-by :func:`build_parser()`
# @used-by :mod:`agent_tools.github_issue`
def cmd_audit_repo(args: argparse.Namespace) -> int:
	return _service(args).cmd_audit_repo(args)
# @used-by :func:`build_parser()`
# @used-by :mod:`agent_tools.github_issue`
def cmd_close(args: argparse.Namespace) -> int:
	return _service(args).cmd_close(args)
# @used-by :func:`build_parser()`
# @used-by :mod:`agent_tools.github_issue`
def cmd_comment(args: argparse.Namespace) -> int:
	return _service(args).cmd_comment(args)
# @used-by :func:`build_parser()`
# @used-by :mod:`agent_tools.github_issue`
def cmd_create(args: argparse.Namespace) -> int:
	return _service(args).cmd_create(args)
# @used-by :func:`build_parser()`
# @used-by :mod:`agent_tools.github_issue`
def cmd_edit(args: argparse.Namespace) -> int:
	return _service(args).cmd_edit(args)
# @used-by :func:`build_parser()`
# @used-by :mod:`agent_tools.github_issue`
def cmd_fetch(args: argparse.Namespace) -> int:
	return _service(args).cmd_fetch(args)
# @used-by :func:`build_parser()`
# @used-by :mod:`agent_tools.github_issue`
def cmd_lint(args: argparse.Namespace) -> int:
	return _service(args).cmd_lint(args)
# @used-by :func:`build_parser()`
# @used-by :mod:`agent_tools.github_issue`
def cmd_transfer_repo(args: argparse.Namespace) -> int:
	return _service(args).cmd_transfer_repo(args)
# @used-by :mod:`agent_tools.github_issue`
def extract_parent_issue_number(body: str, repo: str | None=None) -> int | None:
	return _LINTER.extract_parent_number(body, repo)
find_local_code_repo = _find_local_code_repo
# @used-by :mod:`agent_tools.github_issue`
def find_tracked_child_issues(repo: str, parent_number: int, *, project_root: str | Path | None=None, code_repo: Path | None=None) -> list[dict[str, Any]]:
	return _WORKSPACE.find_tracked_child_issues(repo, parent_number, project_root=project_root, code_repo=code_repo)
# 2026-12-02 "Scope TriggerClassifier and TurnAuditor to workspace repos and guard RepoLinkResolver OSError": https://github.com/dmitry-ai/harness/issues/443
# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
# @used-by :mod:`agent_tools.github_issue`
# @uses :meth:`Df.Harness.Issue.Linter.Linter.lint()`
def lint_issue_markdown(text: str, *, is_title: bool=False, target_locale: str='en-US', container_text: str | None=None, check_structure_policy: bool=True, parent_number: int | None=None, repo: str | None=None, self_number: int | None=None, workspace_root: Path | None=None, allow_triage_only: bool=False, allow_design_draft: bool=False) -> list[dict[str, Any]]:
	return _LINTER.lint(text, is_title=is_title, target_locale=target_locale, container_text=container_text, check_structure_policy=check_structure_policy, parent_number=parent_number, repo=repo, self_number=self_number, workspace_root=workspace_root, allow_triage_only=allow_triage_only, allow_design_draft=allow_design_draft)
# @used-by :mod:`agent_tools.github_issue`
# @used-by :mod:`df_github_issue`
def main(argv: list[str] | None=None) -> int:
	parser = build_parser()
	try:
		args = parser.parse_args(argv)
		r = args.func(args)
	except Exception as exc:
		dump_json({'ok': False, 'error': str(exc)}, stream=sys.stderr)
		r = 1
	return r
# @used-by :mod:`agent_tools.github_issue`
def normalize_newlines(text: str) -> str:
	return _LINTER.normalize_newlines(text)
# @used-by :mod:`agent_tools.github_issue`
def parse_parent_issue_arg(raw_parent: str | int | None, repo: str | None=None) -> int | None:
	return _LINTER.parse_parent_arg(raw_parent, repo)
# @used-by :mod:`agent_tools.github_issue`
def read_utf8_no_bom_file(path_str: str) -> tuple[Path, bytes, str]:
	return _LINTER.read_utf8_no_bom_file(path_str)
# 2026-12-27 "Retire legacy issue regex heuristics and wire atomic scope enforcement": https://github.com/dmitry-ai/harness/issues/1054
__all__ = ('GitHubIssueService', 'HARNESS_META', 'IssueEvidenceWorkspace', 'IssueMarkdownLinter', 'REPO_RE', 'body_references_parent_issue', 'build_parser', 'cmd_audit_repo', 'cmd_close', 'cmd_comment', 'cmd_create', 'cmd_edit', 'cmd_fetch', 'cmd_lint', 'cmd_transfer_repo', 'extract_parent_issue_number', 'find_local_code_repo', 'find_tracked_child_issues', 'is_issue_tracked_code_repo', 'lint_issue_markdown', 'main', 'normalize_newlines', 'parse_parent_issue_arg', 'read_utf8_no_bom_file', 'verify_repo_issue_ready_for_close')
if '__main__' == __name__:
	raise SystemExit(main())
