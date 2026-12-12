# 2026-12-12 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-12 "Exempt initial empty-repository scaffold writes in IssueFirstEvaluator": https://github.com/dmitry-ai/harness/issues/681
from __future__ import annotations
from collections.abc import Sequence
from pathlib import Path
from typing import Any
from Df.Harness.Command.CommandParser import CommandParser
from Df.Harness.Git.HostPathNormalizer import HostPathNormalizer
from agent_tools.tdd.outcomes import parse_command_outcome
import re
_GH_CREATE_URL_RE = re.compile(r'https?://github\.com/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+?)(?:\.git)?(?:/|\s|$)', re.IGNORECASE)
_SLUG_RE = re.compile(r'^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$')
class RepoInitExtractor:
	__GH_VALUE_FLAGS = frozenset({'-d', '--description', '-g', '--gitignore', '-h', '--homepage', '-l', '--license', '-s', '--source', '-t', '--template', '-r', '--remote'})
	# @used-by :func:`agent_tools.issue_first_gate.build_repo_init_events()`
	# @used-by :func:`agent_tools.issue_first_gate.is_turn_issue_shell_command()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstBgScanner.IssueFirstBgScanner.__handle_run_command()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstBgScanner.IssueFirstBgScanner.__record_bg_completion()`
	# @used-by :meth:`test_issue_first_initial_scaffold.IssueFirstInitialScaffoldTests.test_01_same_turn_repo_init_allows_root_scaffold_and_subsequent_parent_issue()`
	# @used-by :meth:`test_issue_first_initial_scaffold.IssueFirstInitialScaffoldTests.test_02_existing_repo_with_head_and_bypass_guards()`
	def __init__(self, step: int, cmd: str, outputs: Sequence[str] | str=(), *, cwd: Path | None=None, sub_step: int | None=None, subagent_id: str | None=None, require_success: bool=True) -> None:
		self.__step = int(step)
		self.__cmd = str(cmd or '')
		self.__outputs = [outputs] if isinstance(outputs, str) else [str(o) for o in (outputs or ()) if o]
		self.__cwd = cwd
		self.__sub_step = sub_step
		self.__subagent_id = subagent_id
		self.__require_success = require_success
	# @used-by :meth:`RepoInitExtractor.__extract_gh_create()`
	# @used-by :meth:`RepoInitExtractor.__extract_git_init()`
	# @used-by :meth:`RepoInitExtractor.__extract_git_remote()`
	def __base_event(self, action: str, *, repo_slug: str | None=None, repo_root: Path | None=None) -> dict[str, Any]:
		ev: dict[str, Any] = {'kind': 'repo_init', 'step': self.__step, 'action': action}
		if repo_slug:
			ev['repo_slug'] = repo_slug
		if None is not repo_root:
			ev['repo_root'] = str(repo_root)
		if None is not self.__sub_step:
			ev['sub_step'] = int(self.__sub_step)
		if self.__subagent_id:
			ev['subagent_id'] = str(self.__subagent_id)
		return ev
	# @used-by :meth:`RepoInitExtractor.__extract_gh_create()`
	# @used-by :meth:`RepoInitExtractor.__extract_git_init()`
	# @used-by :meth:`RepoInitExtractor.__extract_git_remote()`
	def __ensure_dir_path(self, raw_dir: str | None) -> Path | None:
		r: Path | None = None
		if raw_dir:
			cand = HostPathNormalizer(raw_dir).normalize()
			r = cand.resolve() if cand.is_absolute() else (self.__cwd / cand).resolve() if None is not self.__cwd else cand.resolve()
		elif None is not self.__cwd:
			r = Path(self.__cwd).resolve()
		return r
	# @used-by :meth:`RepoInitExtractor.__extract_invocation()`
	def __extract_gh_create(self, args: tuple[str, ...], joined_out: str) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if 2 <= len(args) and ('repo', 'create') == (args[0].lower(), args[1].lower()):
			slug, src_dir = self.__parse_gh_create_args(args[2:])
			if None is slug and joined_out:
				m = _GH_CREATE_URL_RE.search(joined_out)
				slug = m.group(1) if None is not m else None
			if slug:
				r = self.__base_event('gh_repo_create', repo_slug=slug, repo_root=self.__ensure_dir_path(src_dir) if src_dir else None)
		return r
	# @used-by :meth:`RepoInitExtractor.__extract_invocation()`
	def __extract_git_init(self, args: tuple[str, ...], joined_out: str) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		git_dir, sub_idx = self.__scan_git_subcommand(args)
		if None is not sub_idx and 'init' == args[sub_idx].lower() and ('--bare' not in args[sub_idx + 1:]):
			low_out = joined_out.lower()
			ok_out = ('initialized empty git repository' in low_out) if self.__require_success else ('reinitialized existing' not in low_out)
			if ok_out:
				pos = self.__first_git_init_dir(args[sub_idx + 1:])
				r = self.__base_event('git_init', repo_root=self.__ensure_dir_path(pos or git_dir))
		return r
	# @used-by :meth:`RepoInitExtractor.__extract_invocation()`
	def __extract_git_remote(self, args: tuple[str, ...]) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		git_dir, sub_idx = self.__scan_git_subcommand(args)
		if None is not sub_idx and 'remote' == args[sub_idx].lower() and sub_idx + 3 < len(args) and 'add' == args[sub_idx + 1].lower() and 'origin' == args[sub_idx + 2].lower():
			m = _GH_CREATE_URL_RE.search(args[sub_idx + 3]) or re.search(r'github\.com[:/]([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+?)(?:\.git)?/?$', args[sub_idx + 3], re.IGNORECASE)
			if None is not m:
				r = self.__base_event('git_remote_add', repo_slug=m.group(1), repo_root=self.__ensure_dir_path(git_dir))
		return r
	# @used-by :meth:`RepoInitExtractor.extract()`
	def __extract_invocation(self, inv: Any, joined_out: str) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if not inv.is_non_exec:
			if 'gh' == inv.executable:
				r = self.__extract_gh_create(inv.args, joined_out)
			elif 'git' == inv.executable:
				r = self.__extract_git_init(inv.args, joined_out) or self.__extract_git_remote(inv.args)
		return r
	# @used-by :meth:`RepoInitExtractor.__extract_git_init()`
	@staticmethod
	def __first_git_init_dir(tail: tuple[str, ...]) -> str | None:
		r: str | None = None
		skip = False
		for tok in tail:
			if skip:
				skip = False
			elif tok in ('-b', '--initial-branch', '--template', '--separate-git-dir', '--object-format', '--ref-format'):
				skip = True
			elif not tok.startswith('-'):
				r = tok
				break
		return r
	# @used-by :meth:`RepoInitExtractor.extract()`
	def __output_failed(self, joined_out: str) -> bool:
		r = self.__require_success and (not self.__outputs)
		if (not r) and self.__require_success and self.__outputs:
			r = bool(parse_command_outcome(self.__outputs).get('is_failure'))
		return r
	# @used-by :meth:`RepoInitExtractor.__extract_gh_create()`
	@classmethod
	def __parse_gh_create_args(cls, tail: tuple[str, ...]) -> tuple[str | None, str | None]:
		slug: str | None = None
		src_dir: str | None = None
		idx = 0
		while idx < len(tail):
			tok = tail[idx]
			if tok.startswith('--source='):
				src_dir = tok.split('=', 1)[1]
			elif tok in cls.__GH_VALUE_FLAGS and idx + 1 < len(tail):
				if tok in ('-s', '--source'):
					src_dir = tail[idx + 1]
				idx += 1
			elif None is slug and (not tok.startswith('-')) and _SLUG_RE.match(tok):
				slug = tok
			idx += 1
		return (slug, src_dir)
	# @used-by :meth:`RepoInitExtractor.__extract_git_init()`
	# @used-by :meth:`RepoInitExtractor.__extract_git_remote()`
	@staticmethod
	def __scan_git_subcommand(args: tuple[str, ...]) -> tuple[str | None, int | None]:
		git_dir: str | None = None
		sub_idx: int | None = None
		idx = 0
		while idx < len(args):
			tok = args[idx]
			if '-C' == tok and idx + 1 < len(args):
				git_dir = args[idx + 1]
				idx += 2
			elif tok in ('-c', '--git-dir', '--work-tree', '--namespace') and idx + 1 < len(args):
				idx += 2
			elif tok.startswith('-'):
				idx += 1
			else:
				sub_idx = idx
				break
		return (git_dir, sub_idx)
	# @used-by :func:`agent_tools.issue_first_gate.build_repo_init_events()`
	# @used-by :func:`agent_tools.issue_first_gate.is_turn_issue_shell_command()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstBgScanner.IssueFirstBgScanner.__handle_run_command()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstBgScanner.IssueFirstBgScanner.__record_bg_completion()`
	# @used-by :meth:`test_issue_first_initial_scaffold.IssueFirstInitialScaffoldTests.test_01_same_turn_repo_init_allows_root_scaffold_and_subsequent_parent_issue()`
	# @used-by :meth:`test_issue_first_initial_scaffold.IssueFirstInitialScaffoldTests.test_02_existing_repo_with_head_and_bypass_guards()`
	def extract(self) -> list[dict[str, Any]]:
		joined = '\n'.join(self.__outputs)
		r: list[dict[str, Any]] = []
		if self.__cmd and not self.__output_failed(joined):
			for inv in CommandParser.parse_all(self.__cmd):
				ev = self.__extract_invocation(inv, joined)
				if None is not ev:
					r.append(ev)
		return r
