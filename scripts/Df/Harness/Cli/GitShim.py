# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
# 2026-12-08 "Remove runtime.py PATH shim side-effect and isolate CanaryProbe temp-repo git from shim": https://github.com/dmitry-ai/harness/issues/627
from Df.Core.Git.SystemGitResolver import SystemGitResolver
# 2026-12-23 "Enforce dual-layer main-checkout Git mutation guard with lease-bound WorktreeMerger token": https://github.com/dmitry-ai/harness/issues/840
from Df.Harness.Command.GitWriteCommandInspector import GitWriteCommandInspector
# 2027-01-01
# "Record concrete Emergency bypassed gates via EmergencyBypassRecorder":
# https://github.com/dmitry-ai/harness/issues/1646
from Df.Harness.Gate.EmergencyBypassRecorder import EmergencyBypassRecorder
from Df.Harness.Git.MainCheckoutMutationSpecification import MainCheckoutMutationSpecification
# 2026-12-31
# "Enforce Git tag immutability across Harness Git enforcement planes":
# https://github.com/dmitry-ai/harness/issues/1529
from Df.Harness.Git.TagImmutabilitySpecification import TagImmutabilitySpecification
from Df.Harness.Git.WorktreeRemovalGuard import WorktreeRemovalGuard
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
	# @used-by tests/201–220/211.py::T211::t2
	# @used-by tests/201–220/211.py::T211::t3
	# @used-by tests/201–220/211.py::T211::t4
	# @used-by tests/201–220/211.py::T211::t5
	# @used-by tests/201–220/211.py::T211::t6
	# @used-by tests/201–220/211.py::T211::t7
	# @used-by tests/201–220/211.py::T211::t8
	# @used-by tests/201–220/211.py::T211::t9
	# @used-by tests/21–40/37.py::T37::t17
	# @used-by tests/221–240/223.py::T223::t6
	# @used-by tests/241–260/251.py::T251::t5
	# @used-by tests/241–260/251.py::T251::t6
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
	# @used-by :meth:`GitShim.__resolve_guarded_worktree_remove()`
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
	# 2027-01-01
	# "Record concrete Emergency bypassed gates via EmergencyBypassRecorder":
	# https://github.com/dmitry-ai/harness/issues/1646
	# @used-by :meth:`GitShim.__verify_mutating()`
	def __probe_emergency_mutating(self, effective: list[str], expanded: list[str], ctx: tuple[str, Path | None, Path], pol) -> None:
		subcommand, resolved_repo, repo_root = ctx
		if subcommand in TagImmutabilitySpecification.VERIFIED_WRITE_SUBCOMMANDS and None is not resolved_repo:
			try:
				verify_git_write_invocation(expanded, cwd=self.__cwd, policy=pol)
			except (OSError, RuntimeError, ValueError):
				pass
		else:
			EmergencyBypassRecorder.probe_bypass(repo_root, lambda: MainCheckoutMutationSpecification.verify_or_raise(effective, subcommand=subcommand, cwd=self.__cwd, policy=pol.empty()), EmergencyBypassRecorder.GATE_MAIN_MUTATION)
	# 2026-12-31
	# "Route agent git worktree remove through WorktreeRemovalGuard in GitShim":
	# https://github.com/dmitry-ai/harness/issues/1500
	# @used-by :meth:`GitShim.__run_system_git()`
	def __resolve_guarded_worktree_remove(self, effective: list[str]) -> tuple[Path, Path, int] | None:
		r: tuple[Path, Path, int] | None = None
		if is_agent_git_context() and '1' != os.environ.get(WorktreeRemovalGuard.GUARD_ACTIVE_ENV):
			expanded = [self.__normalize_arg_token(tok) for tok in GitWriteCommandInspector.expand_attached_global_opts(effective)]
			sub_idx, _ = GitWriteCommandInspector.parse_git_argv(expanded)
			rest = expanded[sub_idx + 1:] if None is not sub_idx and 'worktree' == expanded[sub_idx].lower() else []
			parsed = self.__parse_worktree_remove_args(rest[1:]) if rest and 'remove' == rest[0].lower() else None
			base = self.__resolve_clean_worktree_base(expanded[:sub_idx], self.__cwd) if None is not parsed else None
			if None is not base:
				wt_path = Path(os.path.normpath(base / parsed[0]))
				main_repo = resolve_git_repo_from_argv(expanded, cwd=self.__cwd)
				if None is not main_repo and self.__is_verified_linked_worktree(wt_path):
					r = (main_repo, wt_path, parsed[1])
		return r
	# 2026-12-08 "Replace git.cmd shim with native executable launcher and migrate WorktreeLockFinder to pwsh": https://github.com/dmitry-ai/harness/issues/620
	# 2026-12-08 "Remove runtime.py PATH shim side-effect and isolate CanaryProbe temp-repo git from shim": https://github.com/dmitry-ai/harness/issues/627
	# @used-by :meth:`GitShim.__run_main()`
	# @used-by :meth:`GitShim.run()`
	def __resolve_system_git(self) -> str:
		r = SystemGitResolver.resolve(extra_excluded=self.__excluded_shim_dirs(), candidates=dfh_tool_list('git_candidates'), allow_explicit=True, fallback=None, normalizer=normalize_host_path)
		if None is r:
			raise FileNotFoundError('System git executable not found outside .agents shim directory')
		return r
	# 2026-12-31
	# "Route agent git worktree remove through WorktreeRemovalGuard in GitShim":
	# https://github.com/dmitry-ai/harness/issues/1500
	# @used-by :meth:`GitShim.__run_system_git()`
	def __run_guarded_worktree_remove(self, binary: str, env: dict[str, str], spec: tuple[Path, Path, int]) -> int:
		from types import SimpleNamespace
		main_repo, wt_path, force = spec
		flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
		child_env = {**env, WorktreeRemovalGuard.GUARD_ACTIVE_ENV: '1'}
		last_rc = [1]
		# @used-by :meth:`GitShim.__run_guarded_worktree_remove()`
		def _git_exec(repo: Path, *args: str):
			try:
				proc = subprocess.run([binary, '--no-optional-locks', '-C', str(repo), *args], capture_output=True, text=True, encoding='utf-8', errors='replace', env=child_env, stdin=subprocess.DEVNULL, timeout=60, creationflags=flags)
			except (subprocess.TimeoutExpired, TimeoutError):
				proc = SimpleNamespace(returncode=124, stdout='', stderr='git worktree remove timed out after 60s')
			last_rc[0] = int(proc.returncode)
			return proc
		res = WorktreeRemovalGuard(main_repo, wt_path, force=force, git_exec_fn=_git_exec).remove()
		if not res['ok']:
			print(res['error'], file=sys.stderr)
		return 0 if res['ok'] else (last_rc[0] if 0 != last_rc[0] else 1)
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
					# 2026-12-31
					# "Route agent git worktree remove through WorktreeRemovalGuard in GitShim":
					# https://github.com/dmitry-ai/harness/issues/1500
					r = self.__run_system_git(binary, effective, env)
				finally:
					cleanup_stale_credential_locks()
		return r
	# 2026-12-31
	# "Route agent git worktree remove through WorktreeRemovalGuard in GitShim":
	# https://github.com/dmitry-ai/harness/issues/1500
	# @used-by :meth:`GitShim.__run_main()`
	def __run_system_git(self, binary: str, effective: list[str], env: dict[str, str]) -> int:
		wt_spec = self.__resolve_guarded_worktree_remove(effective)
		if None is not wt_spec:
			r = self.__run_guarded_worktree_remove(binary, env, wt_spec)
		else:
			# 2026-12-08 "Replace git.cmd shim with native executable launcher and migrate WorktreeLockFinder to pwsh": https://github.com/dmitry-ai/harness/issues/620
			flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0) if is_agent_git_context() else 0
			std_kw = {'stdin': self.__std_fd(sys.stdin, sys.__stdin__), 'stdout': self.__std_fd(sys.stdout, sys.__stdout__), 'stderr': self.__std_fd(sys.stderr, sys.__stderr__)} if flags else {}
			r = subprocess.run([binary, *effective], env=env, creationflags=flags, **std_kw).returncode
		return r
	# 2026-12-23 "Enforce dual-layer main-checkout Git mutation guard with lease-bound WorktreeMerger token": https://github.com/dmitry-ai/harness/issues/840
	# @used-by :meth:`GitShim.__prepare()`
	def __verify_mutating(self, effective: list[str], subcommand: str) -> None:
		# 2026-12-26 "Wire SCOPE-1 policy overrides into Git hook drivers": https://github.com/dmitry-ai/harness/issues/985
		expanded = GitWriteCommandInspector.expand_attached_global_opts(effective)
		resolved_repo = resolve_git_repo_from_argv(expanded, cwd=self.__cwd)
		repo_root = resolved_repo or self.__cwd or Path.cwd()
		pol = None
		if is_agent_git_context():
			from Df.Harness.Aspect.StageAdapter import StageAdapter
			pol = StageAdapter.resolve_live_policy(repo_root)
		# 2026-12-31
		# "Unify unrestricted CLI policy across Git hooks, shim, and test firewall":
		# https://github.com/dmitry-ai/harness/issues/1487
		if not (None is not pol and pol.is_unrestricted_cli()):
			MainCheckoutMutationSpecification.verify_or_raise(effective, subcommand=subcommand, cwd=self.__cwd, policy=pol)
			# 2026-12-31
			# "Enforce Git tag immutability across Harness Git enforcement planes":
			# https://github.com/dmitry-ai/harness/issues/1529
			if subcommand in TagImmutabilitySpecification.VERIFIED_WRITE_SUBCOMMANDS:
				verify_git_write_invocation(expanded, cwd=self.__cwd, policy=pol)
		# 2027-01-01
		# "Record concrete Emergency bypassed gates via EmergencyBypassRecorder":
		# https://github.com/dmitry-ai/harness/issues/1646
		elif pol.is_emergency():
			self.__probe_emergency_mutating(effective, expanded, (subcommand, resolved_repo, repo_root), pol)
	# @used-by :func:`git_shim.main()`
	# @used-by :func:`git_shim.prepare_git_invocation()`
	# @used-by :func:`git_shim.resolve_system_git()`
	# @used-by tests/101–120/117.py::T117::t7
	# @used-by tests/201–220/211.py::T211::t2
	# @used-by tests/201–220/211.py::T211::t3
	# @used-by tests/201–220/211.py::T211::t4
	# @used-by tests/201–220/211.py::T211::t5
	# @used-by tests/201–220/211.py::T211::t6
	# @used-by tests/201–220/211.py::T211::t7
	# @used-by tests/201–220/211.py::T211::t8
	# @used-by tests/201–220/211.py::T211::t9
	# @used-by tests/21–40/37.py::T37::t17
	# @used-by tests/221–240/223.py::T223::t6
	# @used-by tests/241–260/251.py::T251::t5
	# @used-by tests/241–260/251.py::T251::t6
	# @used-by tests/41–60/42.py::T42::t6
	def run(self) -> Any:
		if 'main' == self.__mode:
			r: Any = self.__run_main()
		elif 'resolve_git' == self.__mode:
			r = self.__resolve_system_git()
		else:
			r = self.__prepare()
		return r
	# 2026-12-31
	# "Route agent git worktree remove through WorktreeRemovalGuard in GitShim":
	# https://github.com/dmitry-ai/harness/issues/1500
	# @used-by :meth:`GitShim.__resolve_guarded_worktree_remove()`
	@staticmethod
	def __is_verified_linked_worktree(wt_path: Path) -> bool:
		is_junc = getattr(os.path, 'isjunction', None)
		git_marker = wt_path / '.git'
		return (not wt_path.is_symlink()) and (not (callable(is_junc) and is_junc(wt_path))) and wt_path.is_dir() and (not git_marker.is_symlink()) and git_marker.is_file()
	# 2026-12-31
	# "Route agent git worktree remove through WorktreeRemovalGuard in GitShim":
	# https://github.com/dmitry-ai/harness/issues/1500
	# @used-by :meth:`GitShim.__resolve_guarded_worktree_remove()`
	@staticmethod
	def __parse_worktree_remove_args(rest: list[str]) -> tuple[str, int] | None:
		force_map = {'-f': 1, '--force': 1, '-ff': 2}
		force, end_opts, targets, ok = (0, False, [], True)
		for tok in rest:
			if end_opts or (not tok.startswith('-')):
				targets.append(tok)
			elif '--' == tok:
				end_opts = True
			elif tok in force_map:
				force += force_map[tok]
			else:
				ok = False
				break
		return (targets[0], min(force, 2)) if ok and 1 == len(targets) else None
	# 2026-12-31
	# "Route agent git worktree remove through WorktreeRemovalGuard in GitShim":
	# https://github.com/dmitry-ai/harness/issues/1500
	# @used-by :meth:`GitShim.__resolve_guarded_worktree_remove()`
	@staticmethod
	def __resolve_clean_worktree_base(prefix: list[str], cwd: Path | None) -> Path | None:
		try:
			base: Path | None = (cwd or Path.cwd()).resolve()
			idx, n = (0, len(prefix))
			while idx < n and None is not base:
				tok = prefix[idx]
				if '--no-optional-locks' == tok:
					idx += 1
				elif '-C' == tok and idx + 1 < n:
					base, idx = ((base / prefix[idx + 1]).resolve(), idx + 2)
				else:
					base = None
		except (OSError, ValueError):
			base = None
		return base
	# 2026-12-08 "Replace git.cmd shim with native executable launcher and migrate WorktreeLockFinder to pwsh": https://github.com/dmitry-ai/harness/issues/620
	# @used-by :meth:`GitShim.__run_system_git()`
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