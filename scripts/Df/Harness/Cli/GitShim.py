# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.lib.path_resolve import dfh_tool_list, dfh_tool_path
from agent_tools.git_gate import READ_SUBCOMMANDS, classify_git_argv, cleanup_stale_credential_locks, is_agent_git_context, normalize_host_path, run_git_hook, verify_git_write_invocation
import os
import subprocess
import sys
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
_NET_SUBCOMMANDS = ('push', 'fetch', 'pull', 'clone', 'ls-remote', 'submodule')
class GitShim:
	# @used-by :func:`git_shim.main()`
	# @used-by :func:`git_shim.prepare_git_invocation()`
	# @used-by :func:`git_shim.resolve_system_git()`
	# @used-by :meth:`test_df_harness_s11_wave2d.DfHarnessS11Wave2DTests.test_cli_subsystem_classes()`
	# @used-by :meth:`test_df_harness_s11_wave2d_cli_cov.DfHarnessS11Wave2dCliCovTests.test_dispatcher_and_git_shim_modes()`
	# @used-by :meth:`test_native_git_shim_and_pwsh_lock_finder.NativeGitShimAndPwshLockFinderTests.test_07_git_shim_forwards_std_fds_with_create_no_window()`
	# @used-by :meth:`test_native_git_shim_and_pwsh_lock_finder.NativeGitShimAndPwshLockFinderTests.test_09_resolve_system_git_excludes_worktree_shim_and_cwd()`
	# @used-by :meth:`test_native_git_shim_and_pwsh_lock_finder.NativeGitShimAndPwshLockFinderTests.test_11_git_exe_commit_gate_and_nested_repo_gate_work_with_shim_on_path()`
	# @used-by :meth:`test_native_git_shim_and_pwsh_lock_finder.NativeGitShimAndPwshLockFinderTests.test_12_resolve_system_git_handles_quoted_path_and_rejects_shim_override()`
	def __init__(self, argv: list[str] | None=None, *, mode: str='prepare', shim_mode: str | None=None, cwd: Path | None=None, script_dir: Path | None=None) -> None:
		self.__argv = list(sys.argv[1:] if None is argv else argv)
		self.__mode = mode
		self.__shim_mode = shim_mode
		self.__cwd = cwd
		self.__script_dir = script_dir
	# 2026-12-08 "Replace git.cmd shim with native executable launcher and migrate WorktreeLockFinder to pwsh": https://github.com/dmitry-ai/harness/issues/620
	# @used-by :meth:`GitShim.__resolve_git_from_path()`
	# @used-by :meth:`GitShim.__resolve_system_git()`
	def __excluded_shim_dirs(self) -> set[Path]:
		mod_scripts = Path(__file__).resolve().parents[3]
		script_dir = (self.__script_dir or mod_scripts).resolve()
		return {dfh_tool_path('git_shim_dir').resolve(), mod_scripts, (mod_scripts / 'shim').resolve(), script_dir, (script_dir / 'shim').resolve()}
	# 2026-12-08 "Replace git.cmd shim with native executable launcher and migrate WorktreeLockFinder to pwsh": https://github.com/dmitry-ai/harness/issues/620
	# @used-by :meth:`GitShim.__resolve_git_from_path()`
	@staticmethod
	def __find_git_in_dir(entry_dir: Path, excluded: set[Path]) -> str | None:
		r: str | None = None
		names = ('git.exe', 'git.com', 'git') if 'nt' == os.name else ('git', 'git.exe')
		for name in names:
			cand = entry_dir / name
			try:
				resolved = cand.resolve()
			except OSError:
				continue
			if resolved.is_file() and resolved.parent not in excluded and ('nt' == os.name or os.access(resolved, os.X_OK)):
				r = str(resolved)
				break
		return r
	# @used-by :meth:`GitShim.__prepare()`
	def __normalize_arg_token(self, token: str) -> str:
		prefixes = tuple(dfh_tool_list('posix_drive_prefixes'))
		return str(normalize_host_path(token)).replace('\\', '/') if token.startswith(prefixes) and 3 <= len(token.split('/')) else token
	# @used-by :meth:`GitShim.__run_main()`
	# @used-by :meth:`GitShim.run()`
	def __prepare(self) -> tuple[list[str], dict[str, str]]:
		mode = (self.__shim_mode or os.environ.get('GIT_SHIM_MODE') or os.environ.get('UPWORK_GIT_SHIM_MODE') or 'inject').strip().lower()
		effective = [self.__normalize_arg_token(tok) for tok in self.__argv]
		subcommand, has_flag = classify_git_argv(effective)
		if subcommand in READ_SUBCOMMANDS and (not has_flag):
			if 'reject' == mode:
				raise ValueError(f'EXEC-5 violation: git {subcommand} requires --no-optional-locks')
			effective = ['--no-optional-locks', *effective]
		elif subcommand in ('commit', 'push', 'filter-branch', 'merge', 'rebase', 'cherry-pick'):
			verify_git_write_invocation(effective, cwd=self.__cwd)
		if subcommand in _NET_SUBCOMMANDS and (not any((tok.lower().startswith('credentialstore.locktimeoutms=') for tok in effective))):
			effective = ['-c', 'credentialstore.locktimeoutms=5000', *effective]
		# 2026-12-08 "Replace git.cmd shim with native executable launcher and migrate WorktreeLockFinder to pwsh": https://github.com/dmitry-ai/harness/issues/620
		child_env = {**os.environ, 'GIT_OPTIONAL_LOCKS': '0'}
		return (effective, child_env)
	# 2026-12-08 "Replace git.cmd shim with native executable launcher and migrate WorktreeLockFinder to pwsh": https://github.com/dmitry-ai/harness/issues/620
	# @used-by :meth:`GitShim.__resolve_system_git()`
	def __resolve_git_from_path(self) -> str | None:
		excluded = self.__excluded_shim_dirs()
		r: str | None = None
		for entry in os.environ.get('PATH', '').split(os.pathsep):
			cleaned = entry.strip().strip('"').strip()
			if cleaned:
				try:
					entry_dir = normalize_host_path(cleaned).resolve()
				except OSError:
					continue
				if entry_dir not in excluded:
					r = GitShim.__find_git_in_dir(entry_dir, excluded)
					if None is not r:
						break
		if None is r:
			r = next((str(Path(c).resolve()) for c in dfh_tool_list('git_candidates') if Path(c).is_file() and Path(c).resolve().parent not in excluded), None)
		return r
	# 2026-12-08 "Replace git.cmd shim with native executable launcher and migrate WorktreeLockFinder to pwsh": https://github.com/dmitry-ai/harness/issues/620
	# @used-by :meth:`GitShim.__run_main()`
	# @used-by :meth:`GitShim.run()`
	def __resolve_system_git(self) -> str:
		explicit = os.environ.get('UPWORK_REAL_GIT', '').strip().strip('"').strip()
		r: str | None = None
		if explicit:
			cand = normalize_host_path(explicit)
			if cand.is_file():
				resolved = cand.resolve()
				if resolved.parent in self.__excluded_shim_dirs() or 'git_shim.py' == resolved.name.lower():
					raise ValueError(f'UPWORK_REAL_GIT points to excluded git shim path: {resolved}')
				r = str(resolved)
		if None is r:
			r = self.__resolve_git_from_path()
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
	# @used-by :func:`git_shim.main()`
	# @used-by :func:`git_shim.prepare_git_invocation()`
	# @used-by :func:`git_shim.resolve_system_git()`
	# @used-by :meth:`test_df_harness_s11_wave2d.DfHarnessS11Wave2DTests.test_cli_subsystem_classes()`
	# @used-by :meth:`test_df_harness_s11_wave2d_cli_cov.DfHarnessS11Wave2dCliCovTests.test_dispatcher_and_git_shim_modes()`
	# @used-by :meth:`test_native_git_shim_and_pwsh_lock_finder.NativeGitShimAndPwshLockFinderTests.test_07_git_shim_forwards_std_fds_with_create_no_window()`
	# @used-by :meth:`test_native_git_shim_and_pwsh_lock_finder.NativeGitShimAndPwshLockFinderTests.test_09_resolve_system_git_excludes_worktree_shim_and_cwd()`
	# @used-by :meth:`test_native_git_shim_and_pwsh_lock_finder.NativeGitShimAndPwshLockFinderTests.test_11_git_exe_commit_gate_and_nested_repo_gate_work_with_shim_on_path()`
	# @used-by :meth:`test_native_git_shim_and_pwsh_lock_finder.NativeGitShimAndPwshLockFinderTests.test_12_resolve_system_git_handles_quoted_path_and_rejects_shim_override()`
	def run(self) -> Any:
		if 'main' == self.__mode:
			r: Any = self.__run_main()
		elif 'resolve_git' == self.__mode:
			r = self.__resolve_system_git()
		else:
			r = self.__prepare()
		return r