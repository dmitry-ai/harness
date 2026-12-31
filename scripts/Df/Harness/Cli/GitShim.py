# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
# 2026-12-08 "Remove runtime.py PATH shim side-effect and isolate CanaryProbe temp-repo git from shim": https://github.com/dmitry-ai/harness/issues/627
from Df.Core.Git.SystemGitResolver import SystemGitResolver
# 2026-12-23 "Enforce dual-layer main-checkout Git mutation guard with lease-bound WorktreeMerger token": https://github.com/dmitry-ai/harness/issues/840
from Df.Harness.Command.GitWriteCommandInspector import GitWriteCommandInspector
from Df.Harness.Git.MainCheckoutMutationSpecification import MainCheckoutMutationSpecification
from Df.Harness.lib.path_resolve import dfh_tool_list, dfh_tool_path
from agent_tools.git_gate import READ_SUBCOMMANDS, cleanup_stale_credential_locks, is_agent_git_context, normalize_host_path, resolve_git_repo_from_argv, run_git_hook, verify_git_write_invocation
import os
import subprocess
import sys
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
_NET_SUBCOMMANDS = ('push', 'fetch', 'pull', 'clone', 'ls-remote', 'submodule')
class GitShim:
	# @used-by :func:`git_shim.main()`
	# @used-by :func:`git_shim.prepare_git_invocation()`
	# @used-by :func:`git_shim.resolve_system_git()`
	# @used-by tests/101–120/117.py::T117::t7
	# @used-by tests/21–40/37.py::T37::t17
	# @used-by tests/41–60/42.py::T42::t6
	def __init__(self, argv: list[str] | None=None, *, mode: str='prepare', shim_mode: str | None=None, cwd: Path | None=None, script_dir: Path | None=None) -> None:
		self.__argv = list(sys.argv[1:] if None is argv else argv)
		self.__mode = mode
		self.__shim_mode = shim_mode
		self.__cwd = cwd
		self.__script_dir = script_dir
	# 2026-12-08 "Replace git.cmd shim with native executable launcher and migrate WorktreeLockFinder to pwsh": https://github.com/dmitry-ai/harness/issues/620
	# @used-by :meth:`GitShim.__resolve_system_git()`
	def __excluded_shim_dirs(self) -> set[Path]:
		mod_scripts = Path(__file__).resolve().parents[3]
		script_dir = (self.__script_dir or mod_scripts).resolve()
		return {dfh_tool_path('git_shim_dir').resolve(), mod_scripts, (mod_scripts / 'shim').resolve(), script_dir, (script_dir / 'shim').resolve()}
	# @used-by :meth:`GitShim.__prepare()`
	def __normalize_arg_token(self, token: str) -> str:
		prefixes = tuple(dfh_tool_list('posix_drive_prefixes'))
		return str(normalize_host_path(token)).replace('\\', '/') if token.startswith(prefixes) and 3 <= len(token.split('/')) else token
	# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
	# @used-by :meth:`GitShim.__prepare()`
	def __policy_root_env(self) -> dict[str, str]:
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		r: dict[str, str] = {}
		if is_agent_git_context() and (not str(os.environ.get(StageAdapter.POLICY_ROOT_ENV) or '').strip()):
			try:
				base = (self.__cwd or Path.cwd()).resolve()
			except OSError:
				base = None
			if None is not base:
				from Df.Harness.Arch.RepoOwnerResolver import RepoOwnerResolver
				owner = RepoOwnerResolver.resolve_repo_owner(base, allow_registry_scan=False, standalone_fallback=False)
				r = {StageAdapter.POLICY_ROOT_ENV: str(owner or base)}
		return r
	# @used-by :meth:`GitShim.__run_main()`
	# @used-by :meth:`GitShim.run()`
	def __prepare(self) -> tuple[list[str], dict[str, str]]:
		mode = (self.__shim_mode or os.environ.get('GIT_SHIM_MODE') or os.environ.get('UPWORK_GIT_SHIM_MODE') or 'inject').strip().lower()
		effective = [self.__normalize_arg_token(tok) for tok in self.__argv]
		# 2026-12-23 "Enforce dual-layer main-checkout Git mutation guard with lease-bound WorktreeMerger token": https://github.com/dmitry-ai/harness/issues/840
		sub_idx, _ = GitWriteCommandInspector.parse_git_argv(effective)
		subcommand = effective[sub_idx].lower() if None is not sub_idx else None
		has_flag = None is not sub_idx and '--no-optional-locks' in effective[:sub_idx]
		if subcommand in READ_SUBCOMMANDS and (not has_flag):
			if 'reject' == mode:
				raise ValueError(f'EXEC-5 violation: git {subcommand} requires --no-optional-locks')
			effective = ['--no-optional-locks', *effective]
		elif subcommand in GitWriteCommandInspector.ROUTED_MUTATING_SUBCOMMANDS:
			self.__verify_mutating(effective, subcommand)
		if subcommand in _NET_SUBCOMMANDS and (not any((tok.lower().startswith('credentialstore.locktimeoutms=') for tok in effective))):
			effective = ['-c', 'credentialstore.locktimeoutms=5000', *effective]
		# 2026-12-08 "Replace git.cmd shim with native executable launcher and migrate WorktreeLockFinder to pwsh": https://github.com/dmitry-ai/harness/issues/620
		# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
		child_env = {**os.environ, **self.__policy_root_env(), 'GIT_OPTIONAL_LOCKS': '0'}
		return (effective, child_env)
	# 2026-12-08 "Replace git.cmd shim with native executable launcher and migrate WorktreeLockFinder to pwsh": https://github.com/dmitry-ai/harness/issues/620
	# 2026-12-08 "Remove runtime.py PATH shim side-effect and isolate CanaryProbe temp-repo git from shim": https://github.com/dmitry-ai/harness/issues/627
	# @used-by :meth:`GitShim.__run_main()`
	# @used-by :meth:`GitShim.run()`
	def __resolve_system_git(self) -> str:
		r = SystemGitResolver.resolve(extra_excluded=self.__excluded_shim_dirs(), candidates=dfh_tool_list('git_candidates'), allow_explicit=True, fallback=None, normalizer=normalize_host_path)
		if None is r:
			raise FileNotFoundError('System git executable not found outside .agents shim directory')
		return r
	# @used-by :meth:`GitShim.run()`
	def __run_main(self) -> int:
		if 2 <= len(self.__argv) and '--hook' == self.__argv[0]:
			r = run_git_hook(self.__argv[1], self.__argv[2:])
		else:
			cleanup_stale_credential_locks()
			try:
				effective, env = self.__prepare()
				binary = self.__resolve_system_git()
			except (ValueError, FileNotFoundError) as exc:
				print(f'ERROR: {exc}', file=sys.stderr)
				r = 2
			else:
				try:
					# 2026-12-08 "Replace git.cmd shim with native executable launcher and migrate WorktreeLockFinder to pwsh": https://github.com/dmitry-ai/harness/issues/620
					flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0) if is_agent_git_context() else 0
					std_kw = {'stdin': self.__std_fd(sys.stdin, sys.__stdin__), 'stdout': self.__std_fd(sys.stdout, sys.__stdout__), 'stderr': self.__std_fd(sys.stderr, sys.__stderr__)} if flags else {}
					r = subprocess.run([binary, *effective], env=env, creationflags=flags, **std_kw).returncode
				finally:
					cleanup_stale_credential_locks()
		return r
	# 2026-12-23 "Enforce dual-layer main-checkout Git mutation guard with lease-bound WorktreeMerger token": https://github.com/dmitry-ai/harness/issues/840
	# @used-by :meth:`GitShim.__prepare()`
	def __verify_mutating(self, effective: list[str], subcommand: str) -> None:
		# 2026-12-26 "Wire SCOPE-1 policy overrides into Git hook drivers": https://github.com/dmitry-ai/harness/issues/985
		expanded = GitWriteCommandInspector.expand_attached_global_opts(effective)
		pol = None
		if is_agent_git_context():
			from Df.Harness.Aspect.StageAdapter import StageAdapter
			pol = StageAdapter.resolve_live_policy(resolve_git_repo_from_argv(expanded, cwd=self.__cwd) or self.__cwd or Path.cwd())
		# 2026-12-31
		# "Unify unrestricted CLI policy across Git hooks, shim, and test firewall":
		# https://github.com/dmitry-ai/harness/issues/1487
		if not (None is not pol and pol.is_unrestricted_cli()):
			MainCheckoutMutationSpecification.verify_or_raise(effective, subcommand=subcommand, cwd=self.__cwd, policy=pol)
			if subcommand in ('commit', 'push', 'filter-branch', 'merge', 'rebase', 'cherry-pick'):
				verify_git_write_invocation(expanded, cwd=self.__cwd, policy=pol)
	# @used-by :func:`git_shim.main()`
	# @used-by :func:`git_shim.prepare_git_invocation()`
	# @used-by :func:`git_shim.resolve_system_git()`
	# @used-by tests/101–120/117.py::T117::t7
	# @used-by tests/21–40/37.py::T37::t17
	# @used-by tests/41–60/42.py::T42::t6
	def run(self) -> Any:
		if 'main' == self.__mode:
			r: Any = self.__run_main()
		elif 'resolve_git' == self.__mode:
			r = self.__resolve_system_git()
		else:
			r = self.__prepare()
		return r
	# 2026-12-08 "Replace git.cmd shim with native executable launcher and migrate WorktreeLockFinder to pwsh": https://github.com/dmitry-ai/harness/issues/620
	# @used-by :meth:`GitShim.__run_main()`
	@staticmethod
	def __std_fd(stream: Any, fallback: Any) -> int | None:
		r: int | None = None
		for cand in (stream, fallback):
			if None is not cand:
				try:
					fd = cand.fileno()
				except (AttributeError, OSError, ValueError):
					continue
				if isinstance(fd, int) and 0 <= fd:
					r = fd
					break
		return r