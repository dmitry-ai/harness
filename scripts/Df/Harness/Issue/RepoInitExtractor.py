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
	# @used-by :func:`Df.Harness.lib.hook_opencode_pretool_ops._append_oc_issue_first_shell()`
	# @used-by :func:`agent_tools.issue_first_gate.build_repo_init_events()`
	# @used-by :func:`agent_tools.issue_first_gate.is_turn_issue_shell_command()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstBgScanner.IssueFirstBgScanner.__handle_run_command()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstBgScanner.IssueFirstBgScanner.__record_bg_completion()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.evaluate()`
	# @used-by :meth:`test_issue_first_initial_scaffold.IssueFirstInitialScaffoldTests.test_01_same_turn_repo_init_allows_root_scaffold_and_subsequent_parent_issue()`
	# @used-by :meth:`test_issue_first_initial_scaffold.IssueFirstInitialScaffoldTests.test_02_existing_repo_with_head_and_bypass_guards()`
	# @used-by :meth:`test_issue_first_pre_tool_toctou.IssueFirstPreToolToctouTests.test_07_compound_init_scaffold_multiple_creates_and_source_dot()`
	# @used-by :meth:`test_opencode_pretool_latency_and_cache.OpenCodePreToolLatencyAndCacheTests.test_03_repo_init_and_tdd_shell_skip_outcome_parser_on_ordinary_commands()`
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
			slug, src_dir, pos_name = self.__parse_gh_create_args(args[2:])
			eff_root = self.__ensure_dir_path(src_dir) if src_dir else None
			eff_slug = self.__resolve_gh_slug(slug, joined_out, eff_root, pos_name)
			if eff_slug:
				r = self.__base_event('gh_repo_create', repo_slug=eff_slug, repo_root=eff_root)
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
		raw_url = self.__git_remote_url_arg(args, sub_idx)
		if raw_url:
			m = _GH_CREATE_URL_RE.search(raw_url) or re.search(r'github\.com[:/]([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+?)(?:\.git)?/?$', raw_url, re.IGNORECASE)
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
	# 2026-12-12 "Unify pre-git-init target resolution across PreToolUse and IssueFirstEvaluator": https://github.com/dmitry-ai/harness/issues/682
	# @used-by :meth:`RepoInitExtractor.__extract_git_remote()`
	@staticmethod
	def __git_remote_url_arg(args: tuple[str, ...], sub_idx: int | None) -> str:
		r = ''
		if None is not sub_idx:
			sub = args[sub_idx].lower()
			if 'remote' == sub and sub_idx + 3 < len(args) and args[sub_idx + 1].lower() in ('add', 'set-url') and 'origin' == args[sub_idx + 2].lower():
				r = args[sub_idx + 3]
			elif 'config' == sub and sub_idx + 2 < len(args) and 'remote.origin.url' == args[sub_idx + 1].lower():
				r = args[sub_idx + 2]
		return r
	# @used-by :meth:`RepoInitExtractor.extract()`
	def __output_failed(self, joined_out: str) -> bool:
		r = self.__require_success and (not self.__outputs)
		if (not r) and self.__require_success and self.__outputs:
			r = bool(parse_command_outcome(self.__outputs).get('is_failure'))
		return r
	# @used-by :meth:`RepoInitExtractor.__extract_gh_create()`
	@classmethod
	def __parse_gh_create_args(cls, tail: tuple[str, ...]) -> tuple[str | None, str | None, str | None]:
		slug: str | None = None
		src_dir: str | None = None
		pos_name: str | None = None
		idx = 0
		while idx < len(tail):
			tok = tail[idx]
			if tok.startswith('--source='):
				src_dir = tok.split('=', 1)[1]
			elif tok in cls.__GH_VALUE_FLAGS and idx + 1 < len(tail):
				if tok in ('-s', '--source'):
					src_dir = tail[idx + 1]
				idx += 1
			elif not tok.startswith('-'):
				if None is slug and _SLUG_RE.match(tok):
					slug = tok
				elif None is pos_name:
					pos_name = tok
			idx += 1
		return (slug, src_dir, pos_name)
	# 2026-12-12 "Unify pre-git-init target resolution across PreToolUse and IssueFirstEvaluator": https://github.com/dmitry-ai/harness/issues/682
	# @used-by :meth:`RepoInitExtractor.__extract_gh_create()`
	def __resolve_gh_slug(self, slug: str | None, joined_out: str, eff_root: Path | None, pos_name: str | None) -> str | None:
		r = slug
		if None is r and joined_out:
			m = _GH_CREATE_URL_RE.search(joined_out)
			r = m.group(1) if None is not m else None
		if None is r and (not self.__require_success):
			p_name = eff_root.name if None is not eff_root else pos_name
			r = f'_pending/{p_name}' if p_name else None
		return r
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
	# @used-by :func:`Df.Harness.lib.hook_opencode_pretool_ops._append_oc_issue_first_shell()`
	# @used-by :func:`agent_tools.issue_first_gate.build_repo_init_events()`
	# @used-by :func:`agent_tools.issue_first_gate.is_turn_issue_shell_command()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstBgScanner.IssueFirstBgScanner.__handle_run_command()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstBgScanner.IssueFirstBgScanner.__record_bg_completion()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.evaluate()`
	# @used-by :meth:`test_issue_first_initial_scaffold.IssueFirstInitialScaffoldTests.test_01_same_turn_repo_init_allows_root_scaffold_and_subsequent_parent_issue()`
	# @used-by :meth:`test_issue_first_initial_scaffold.IssueFirstInitialScaffoldTests.test_02_existing_repo_with_head_and_bypass_guards()`
	# @used-by :meth:`test_issue_first_pre_tool_toctou.IssueFirstPreToolToctouTests.test_07_compound_init_scaffold_multiple_creates_and_source_dot()`
	# @used-by :meth:`test_opencode_pretool_latency_and_cache.OpenCodePreToolLatencyAndCacheTests.test_03_repo_init_and_tdd_shell_skip_outcome_parser_on_ordinary_commands()`
	def extract(self) -> list[dict[str, Any]]:
		# 2026-12-13 "Eliminate redundant OpenCode PreToolUse scanning and outcome regex overhead": https://github.com/dmitry-ai/harness/issues/698
		r: list[dict[str, Any]] = []
		if self.__cmd:
			joined = '\n'.join(self.__outputs)
			cands = [ev for inv in CommandParser.parse_all(self.__cmd) if None is not (ev := self.__extract_invocation(inv, joined))]
			if cands and (not self.__output_failed(joined)):
				r = cands
		return r
