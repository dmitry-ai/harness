# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any
from Df.Core.Git.SystemGitResolver import SystemGitResolver
from Df.Harness.Git.LocalTagRefReader import LocalTagRefReader
from Df.Harness.lib.worktree import dfh_git_config_file
import configparser
import os
import subprocess
_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
# 2026-12-31
# "Add transactional verify-before-tag release publishing and Packagist parity":
# https://github.com/dmitry-ai/harness/issues/1547
class ReleaseTagPublisher:
	# 2026-12-31
	# "Add transactional verify-before-tag release publishing and Packagist parity":
	# https://github.com/dmitry-ai/harness/issues/1547
	# @used-by :meth:`Df.Harness.Git.GitHubReleaseService.GitHubReleaseService.create()`
	# @used-by :meth:`ReleaseTagPublisher.probe_pushed_tag_sha()`
	# @used-by tests/221–240/227.py::T227::_run_fail_step3
	# @used-by tests/221–240/227.py::T227::t10
	# @used-by tests/221–240/227.py::T227::t11
	# @used-by tests/221–240/227.py::T227::t12
	# @used-by tests/221–240/227.py::T227::t4
	# @used-by tests/221–240/227.py::T227::t8
	def __init__(self, *, git_runner: Callable[..., Any] | None=None) -> None:
		self.__git_runner = git_runner
	# 2026-12-31
	# "Add transactional verify-before-tag release publishing and Packagist parity":
	# https://github.com/dmitry-ai/harness/issues/1547
	# @used-by :meth:`ReleaseTagPublisher.__ensure_branch_pushed()`
	# @used-by :meth:`ReleaseTagPublisher.__is_branch_pushed()`
	# @used-by :meth:`ReleaseTagPublisher.__local_tag_sha()`
	# @used-by :meth:`ReleaseTagPublisher.__publish_steps()`
	# @used-by :meth:`ReleaseTagPublisher.__read_adapter()`
	# @used-by :meth:`ReleaseTagPublisher.__resolve_expected_sha()`
	# @used-by :meth:`ReleaseTagPublisher.__rollback_unaccepted_tag()`
	# @used-by :meth:`ReleaseTagPublisher.verify_clean_and_head()`
	def __exec_git(self, repo: Path, args: Sequence[str], *, read_only: bool=False) -> Any:
		git_bin = SystemGitResolver.resolve() or 'git'
		argv = [git_bin, *(['--no-optional-locks'] if read_only else ()), '-C', str(repo), *args]
		if None is not self.__git_runner:
			r: Any = self.__git_runner(argv)
		else:
			env = {**os.environ, 'GIT_OPTIONAL_LOCKS': '0', 'GIT_TERMINAL_PROMPT': '0'}
			r = subprocess.run(argv, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', env=env, check=False, timeout=30, creationflags=_NO_WINDOW)
		return r
	# 2026-12-31
	# "Add transactional verify-before-tag release publishing and Packagist parity":
	# https://github.com/dmitry-ai/harness/issues/1547
	# @used-by :meth:`ReleaseTagPublisher.__publish_steps()`
	# @used-by :meth:`ReleaseTagPublisher.publish()`
	def __ensure_branch_pushed(self, repo: Path, tag: str, head_sha: str, create_tag: bool) -> bool:
		r = False
		# 2026-12-31 "Harden idempotent release retries in GitHubReleaseService":
		# https://github.com/dmitry-ai/harness/issues/1569
		if not self.__is_branch_pushed(repo, head_sha, allow_untracked=not create_tag):
			if not create_tag:
				raise RuntimeError(f'Commit {head_sha[:12]} in {repo} is not pushed to upstream branch')
			p1 = self.__exec_git(repo, ('push', 'origin', 'HEAD'))
			if 0 != p1.returncode:
				raise RuntimeError(f"Branch push failed for {tag!r}: {(p1.stderr or p1.stdout or '').strip()}")
			r = True
		return r
	# 2026-12-31
	# "Add transactional verify-before-tag release publishing and Packagist parity":
	# https://github.com/dmitry-ai/harness/issues/1547
	# @used-by :meth:`ReleaseTagPublisher.__ensure_branch_pushed()`
	def __is_branch_pushed(self, repo: Path, head_sha: str, *, allow_untracked: bool=False) -> bool:
		up = self.__exec_git(repo, ('rev-parse', '--abbrev-ref', '--symbolic-full-name', '@{u}'), read_only=True)
		# 2026-12-31 "Harden idempotent release retries in GitHubReleaseService":
		# https://github.com/dmitry-ai/harness/issues/1569
		return allow_untracked if 0 != up.returncode else (0 == self.__exec_git(repo, ('merge-base', '--is-ancestor', head_sha, '@{u}'), read_only=True).returncode)
	# 2026-12-31
	# "Add transactional verify-before-tag release publishing and Packagist parity":
	# https://github.com/dmitry-ai/harness/issues/1547
	# @used-by :meth:`ReleaseTagPublisher.inspect_tag_state()`
	# @used-by :meth:`ReleaseTagPublisher.publish()`
	def __local_tag_sha(self, repo: Path, tag: str) -> str | None:
		proc = self.__exec_git(repo, ('for-each-ref', '--format=%(objectname)\t%(*objectname)\t%(refname:short)', 'refs/tags'), read_only=True)
		return self.parse_refs(proc.stdout, local=True).get(tag) if 0 == proc.returncode else None
	# 2026-12-31
	# "Add transactional verify-before-tag release publishing and Packagist parity":
	# https://github.com/dmitry-ai/harness/issues/1547
	# @used-by :meth:`ReleaseTagPublisher.inspect_tag_state()`
	# @used-by :meth:`ReleaseTagPublisher.publish()`
	def __probe_remote_or_raise(self, repo: Path, tag: str) -> str | None:
		sha, ok = self.probe_pushed_tag_sha(repo, tag, git_read_fn=self.__read_adapter)
		if not ok:
			raise RuntimeError(f'Unable to query origin tags in {repo} for {tag!r}')
		return sha
	# 2026-12-31
	# "Add transactional verify-before-tag release publishing and Packagist parity":
	# https://github.com/dmitry-ai/harness/issues/1547
	# @used-by :meth:`ReleaseTagPublisher.publish()`
	def __publish_steps(self, repo: Path, tag: str, head_sha: str, local_sha: str | None) -> dict[str, Any]:
		# 2026-12-31 "Harden idempotent release retries in GitHubReleaseService":
		# https://github.com/dmitry-ai/harness/issues/1569
		pushed_br = self.__ensure_branch_pushed(repo, tag, head_sha, True)
		created = False
		if None is local_sha:
			p2 = self.__exec_git(repo, ('tag', tag, head_sha))
			if 0 != p2.returncode:
				raise RuntimeError(f"Local tag creation failed for {tag!r}: {(p2.stderr or p2.stdout or '').strip()}")
			created = True
		p3 = self.__exec_git(repo, ('push', 'origin', f'refs/tags/{tag}'))
		if 0 != p3.returncode:
			err = (p3.stderr or p3.stdout or '').strip()
			if created:
				self.__rollback_unaccepted_tag(repo, tag, err)
			raise RuntimeError(f'Push of release tag {tag!r} failed: {err}')
		return {'branch_pushed': pushed_br, 'head_sha': head_sha, 'tag_created': created, 'tag_pushed': True}
	# 2026-12-31
	# "Add transactional verify-before-tag release publishing and Packagist parity":
	# https://github.com/dmitry-ai/harness/issues/1547
	# @used-by :meth:`ReleaseTagPublisher.__probe_remote_or_raise()`
	# @used-by :meth:`ReleaseTagPublisher.__rollback_unaccepted_tag()`
	# @used-by :meth:`ReleaseTagPublisher.probe_pushed_tag_sha()`
	def __read_adapter(self, repo: Path, *args: str) -> Any:
		return self.__exec_git(repo, args, read_only=True)
	# 2026-12-31 "Harden idempotent release retries in GitHubReleaseService":
	# https://github.com/dmitry-ai/harness/issues/1569
	# @used-by :meth:`ReleaseTagPublisher.inspect_tag_state()`
	def __resolve_expected_sha(self, repo: Path, expected_sha: str | None, head_sha: str) -> str:
		raw = str(expected_sha or '').strip()
		if not raw:
			r = head_sha
		elif 40 == len(raw) and all((ch in '0123456789abcdefABCDEF' for ch in raw)):
			r = raw.lower()
		else:
			proc = self.__exec_git(repo, ('rev-parse', '--verify', f'{raw}^{{commit}}'), read_only=True)
			if 0 != proc.returncode or (not proc.stdout.strip()):
				raise ValueError(f'--target-commitish {raw!r} does not resolve to a commit in {repo}')
			r = proc.stdout.strip().lower()
		return r
	# 2026-12-31
	# "Add transactional verify-before-tag release publishing and Packagist parity":
	# https://github.com/dmitry-ai/harness/issues/1547
	# @used-by :meth:`ReleaseTagPublisher.__publish_steps()`
	def __rollback_unaccepted_tag(self, repo: Path, tag: str, push_err: str) -> None:
		rem_after, probe_ok = self.probe_pushed_tag_sha(repo, tag, git_read_fn=self.__read_adapter)
		if not probe_ok:
			raise RuntimeError(f'Push of release tag {tag!r} failed ({push_err}) and follow-up origin verification failed; local tag preserved')
		if None is not rem_after:
			raise RuntimeError(f'Push of release tag {tag!r} failed ({push_err}), but origin already exposes {rem_after[:12]}; local tag preserved')
		del_p = self.__exec_git(repo, ('tag', '-d', tag))
		rb_msg = 'local tag rolled back after confirming remote absence' if 0 == del_p.returncode else f"local rollback git tag -d failed: {(del_p.stderr or del_p.stdout or '').strip()}"
		raise RuntimeError(f'Push of release tag {tag!r} failed ({push_err}); {rb_msg}')
	# 2026-12-31
	# "Add transactional verify-before-tag release publishing and Packagist parity":
	# https://github.com/dmitry-ai/harness/issues/1547
	# @used-by tests/221–240/227.py::T227::t11
	# @used-by tests/221–240/227.py::T227::t8
	def inspect_tag_state(self, repo: Path, tag: str, *, expected_sha: str | None=None) -> dict[str, Any]:
		head_sha = self.verify_clean_and_head(repo)
		local_sha = self.__local_tag_sha(repo, tag)
		remote_sha = self.__probe_remote_or_raise(repo, tag)
		# 2026-12-31 "Harden idempotent release retries in GitHubReleaseService":
		# https://github.com/dmitry-ai/harness/issues/1569
		target_sha = self.__resolve_expected_sha(repo, expected_sha, head_sha)
		self.__assert_no_tag_collision(repo, tag, target_sha, (local_sha, remote_sha))
		return {'head_sha': head_sha, 'local_sha': local_sha, 'remote_sha': remote_sha, 'target_sha': target_sha}
	# 2026-12-31
	# "Add transactional verify-before-tag release publishing and Packagist parity":
	# https://github.com/dmitry-ai/harness/issues/1547
	# @used-by :meth:`Df.Harness.Git.GitHubReleaseService.GitHubReleaseService.create()`
	# @used-by tests/221–240/227.py::T227::_run_fail_step3
	# @used-by tests/221–240/227.py::T227::t10
	# @used-by tests/221–240/227.py::T227::t12
	# @used-by tests/221–240/227.py::T227::t4
	# @used-by tests/221–240/227.py::T227::t8
	def publish(self, repo: Path, tag: str, *, head_sha: str, create_tag: bool=True) -> dict[str, Any]:
		local_sha = self.__local_tag_sha(repo, tag)
		remote_sha = self.__probe_remote_or_raise(repo, tag)
		self.__assert_no_tag_collision(repo, tag, head_sha, (local_sha, remote_sha))
		if None is not local_sha and None is not remote_sha:
			pushed_br = self.__ensure_branch_pushed(repo, tag, head_sha, create_tag)
			r: dict[str, Any] = {'branch_pushed': pushed_br, 'head_sha': head_sha, 'tag_created': False, 'tag_pushed': False}
		elif not create_tag:
			raise RuntimeError(f'HEAD in {repo} is not tagged and pushed with {tag!r}')
		else:
			r = self.__publish_steps(repo, tag, head_sha, local_sha)
		return r
	# 2026-12-31
	# "Add transactional verify-before-tag release publishing and Packagist parity":
	# https://github.com/dmitry-ai/harness/issues/1547
	# @used-by :meth:`ReleaseTagPublisher.inspect_tag_state()`
	def verify_clean_and_head(self, repo: Path) -> str:
		st_p = self.__exec_git(repo, ('-c', 'core.quotePath=false', 'status', '--porcelain'), read_only=True)
		dirty = [ln[3:].strip() for ln in st_p.stdout.splitlines() if 3 <= len(ln) and (not ln[3:].strip().startswith(('ꘖ/', 'ꙮ/', 'ꘖ', 'ꙮ')))]
		if 0 != st_p.returncode or dirty:
			raise RuntimeError(f'Working tree in {repo} has uncommitted changes')
		head_sha = self.__exec_git(repo, ('rev-parse', 'HEAD'), read_only=True).stdout.strip()
		if not head_sha:
			raise RuntimeError(f'Repository {repo} has no resolvable HEAD commit')
		if not self.read_origin_target(repo):
			raise RuntimeError(f'Repository {repo} has no origin remote configured')
		return head_sha
	# 2026-12-31
	# "Add transactional verify-before-tag release publishing and Packagist parity":
	# https://github.com/dmitry-ai/harness/issues/1547
	# @used-by :meth:`ReleaseTagPublisher.inspect_tag_state()`
	# @used-by :meth:`ReleaseTagPublisher.publish()`
	@staticmethod
	def __assert_no_tag_collision(repo: Path, tag: str, head_sha: str, pair: tuple[str | None, str | None]) -> None:
		local_sha, remote_sha = pair
		head_low = head_sha.strip().lower()
		if None is not local_sha and local_sha.strip().lower() != head_low:
			raise RuntimeError(f'Local tag {tag!r} in {repo} already exists on {local_sha[:12]} (HEAD is {head_low[:12]})')
		if None is not remote_sha and remote_sha.strip().lower() != head_low:
			raise RuntimeError(f'Remote tag {tag!r} in {repo} already exists on {remote_sha[:12]} (HEAD is {head_low[:12]})')
	# 2026-12-31
	# "Add transactional verify-before-tag release publishing and Packagist parity":
	# https://github.com/dmitry-ai/harness/issues/1547
	# @used-by :meth:`ReleaseTagPublisher.__local_tag_sha()`
	# @used-by :meth:`ReleaseTagPublisher.probe_pushed_tag_sha()`
	@staticmethod
	def parse_refs(raw: str, *, local: bool) -> dict[str, str]:
		direct, peeled = ({}, {})
		for line in (raw or '').splitlines():
			parts = line.split('\t') if local else line.strip().split('\t', 1)
			if local and 3 == len(parts) and parts[2].strip():
				direct[parts[2].strip()] = parts[1].strip() or parts[0].strip()
			elif (not local) and 2 == len(parts) and parts[1].startswith('refs/tags/'):
				ref = parts[1][len('refs/tags/'):]
				if ref.endswith('^{}'):
					peeled[ref[:-3]] = parts[0].strip()
				else:
					direct[ref] = parts[0].strip()
		return {name: peeled.get(name, sha) for name, sha in direct.items() if peeled.get(name, sha)}
	# 2026-12-31
	# "Add transactional verify-before-tag release publishing and Packagist parity":
	# https://github.com/dmitry-ai/harness/issues/1547
	# @used-by :meth:`ReleaseTagPublisher.probe_pushed_tag_sha()`
	# @used-by :meth:`ReleaseTagPublisher.verify_clean_and_head()`
	@staticmethod
	def read_origin_target(repo: Path) -> str:
		cfg_file = dfh_git_config_file(repo)
		r = ''
		if None is not cfg_file and cfg_file.is_file():
			parser = configparser.RawConfigParser(strict=False)
			try:
				parser.read_string(cfg_file.read_text(encoding='utf-8', errors='replace'))
				sec = 'remote "origin"'
				if parser.has_section(sec):
					r = (parser.get(sec, 'pushurl', fallback='') or parser.get(sec, 'url', fallback='')).strip()
			except (OSError, configparser.Error):
				pass
		return r
	# 2026-12-31
	# "Add transactional verify-before-tag release publishing and Packagist parity":
	# https://github.com/dmitry-ai/harness/issues/1547
	# @used-by :meth:`Df.Harness.Git.TagImmutabilitySpecification.TagImmutabilitySpecification.__probe_origin_tag()`
	# @used-by :meth:`ReleaseTagPublisher.__probe_remote_or_raise()`
	# @used-by :meth:`ReleaseTagPublisher.__rollback_unaccepted_tag()`
	# @used-by :meth:`ReleaseTagPublisher.resolve_pushed_tag_sha()`
	@classmethod
	def probe_pushed_tag_sha(cls, repo: Path, tag_name: str, *, git_read_fn: Callable[..., Any] | None=None) -> tuple[str | None, bool]:
		res_repo = Path(repo).resolve()
		origin = cls.read_origin_target(res_repo)
		r: tuple[str | None, bool] = (None, True)
		if origin and tag_name:
			read_fn = git_read_fn if None is not git_read_fn else cls().__read_adapter
			local_dir = LocalTagRefReader.resolve_local_origin_dir(res_repo, origin)
			if None is local_dir:
				rem_p = read_fn(res_repo, 'ls-remote', '--tags', 'origin')
				r = (cls.parse_refs(rem_p.stdout, local=False).get(tag_name), True) if 0 == rem_p.returncode else (None, False)
			else:
				oid, needs_pack = LocalTagRefReader.resolve_tag_oid(local_dir, tag_name)
				if not needs_pack:
					r = (oid, True)
				else:
					loc_p = read_fn(local_dir, 'for-each-ref', '--format=%(objectname)\t%(*objectname)\t%(refname:short)', f'refs/tags/{tag_name}')
					r = (cls.parse_refs(loc_p.stdout, local=True).get(tag_name), True) if 0 == loc_p.returncode else (None, False)
		return r
	# 2026-12-31
	# "Add transactional verify-before-tag release publishing and Packagist parity":
	# https://github.com/dmitry-ai/harness/issues/1547
	# @used-by :meth:`Df.Harness.Git.GitHubReleaseService.GitHubReleaseService.resolve_pushed_tag_sha()`
	@classmethod
	def resolve_pushed_tag_sha(cls, repo: Path, tag_name: str, *, git_read_fn: Callable[..., Any] | None=None) -> str | None:
		return cls.probe_pushed_tag_sha(repo, tag_name, git_read_fn=git_read_fn)[0]