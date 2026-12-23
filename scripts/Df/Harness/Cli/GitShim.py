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
from agent_tools.git_gate import READ_SUBCOMMANDS, cleanup_stale_credential_locks, is_agent_git_context, normalize_host_path, run_git_hook, verify_git_write_invocation
import os
import subprocess
import sys
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
_NET_SUBCOMMANDS = ('push', 'fetch', 'pull', 'clone', 'ls-remote', 'submodule')
class GitShim:
	# @used-by :func:`git_shim.main()`
	# @used-by :func:`git_shim.prepare_git_invocation()`
	# @used-by :func:`git_shim.resolve_system_git()`
	# @used-by :meth:`helpers.ShimSubprocessHarness.ShimSubprocessHarness.__resolve_real_git()`
	# @used-by :meth:`test_df_harness_s11_wave2d.DfHarnessS11Wave2DTests.test_cli_subsystem_classes()`
	# @used-by :meth:`test_df_harness_s11_wave2d_cli_cov.DfHarnessS11Wave2dCliCovTests.test_dispatcher_and_git_shim_modes()`
	# @used-by :meth:`test_main_checkout_git_mutation_guard.MainCheckoutGitMutationGuardTests.test_02_pretool_and_git_shim_block_primary_mutations_and_allow_worktree()`
	# @used-by :meth:`test_main_checkout_git_mutation_guard.MainCheckoutGitMutationGuardTests.test_03_spoofed_lease_token_rejected_while_worktree_merger_succeeds()`
	# @used-by :meth:`test_main_checkout_git_mutation_guard.MainCheckoutGitMutationGuardTests.test_05_f02_multi_flag_and_env_override_bypasses_blocked()`
	# @used-by :meth:`test_main_checkout_git_mutation_guard.MainCheckoutGitMutationGuardTests.test_06_f03_f04_local_push_forms_and_benign_token_mentions()`
	# @used-by :meth:`test_main_checkout_git_mutation_guard.MainCheckoutGitMutationGuardTests.test_07_f01_f05_f06_cleanup_daily_tag_empty_sha_and_push_validator()`
	# @used-by :meth:`test_main_checkout_git_mutation_guard.MainCheckoutGitMutationGuardTests.test_08_r2_f01_to_f04_windows_push_gitdir_chained_c_and_pwsh_env()`
	# @used-by :meth:`test_main_checkout_git_mutation_guard.MainCheckoutGitMutationGuardTests.test_09_27_mutating_subcommands_and_intra_command_cd_tracking()`
	# @used-by :meth:`test_main_checkout_git_mutation_guard.MainCheckoutGitMutationGuardTests.test_10_f01_to_f06_stash_symref_post_c_gitdir_push_and_cd_flags()`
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
	# @used-by :meth:`GitShim.__resolve_system_git()`
	def __excluded_shim_dirs(self) -> set[Path]:
		mod_scripts = Path(__file__).resolve().parents[3]
		script_dir = (self.__script_dir or mod_scripts).resolve()
		return {dfh_tool_path('git_shim_dir').resolve(), mod_scripts, (mod_scripts / 'shim').resolve(), script_dir, (script_dir / 'shim').resolve()}
	# @used-by :meth:`GitShim.__prepare()`
	def __normalize_arg_token(self, token: str) -> str:
		prefixes = tuple(dfh_tool_list('posix_drive_prefixes'))
		return str(normalize_host_path(token)).replace('\\', '/') if token.startswith(prefixes) and 3 <= len(token.split('/')) else token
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
		child_env = {**os.environ, 'GIT_OPTIONAL_LOCKS': '0'}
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
	# 2026-12-23 "Enforce dual-layer main-checkout Git mutation guard with lease-bound WorktreeMerger token": https://github.com/dmitry-ai/harness/issues/840
	# @used-by :meth:`GitShim.__prepare()`
	def __verify_mutating(self, effective: list[str], subcommand: str) -> None:
		MainCheckoutMutationSpecification.verify_or_raise(effective, subcommand=subcommand, cwd=self.__cwd)
		if subcommand in ('commit', 'push', 'filter-branch', 'merge', 'rebase', 'cherry-pick'):
			verify_git_write_invocation(GitWriteCommandInspector.expand_attached_global_opts(effective), cwd=self.__cwd)
	# @used-by :func:`git_shim.main()`
	# @used-by :func:`git_shim.prepare_git_invocation()`
	# @used-by :func:`git_shim.resolve_system_git()`
	# @used-by :meth:`helpers.ShimSubprocessHarness.ShimSubprocessHarness.__resolve_real_git()`
	# @used-by :meth:`test_df_harness_s11_wave2d.DfHarnessS11Wave2DTests.test_cli_subsystem_classes()`
	# @used-by :meth:`test_df_harness_s11_wave2d_cli_cov.DfHarnessS11Wave2dCliCovTests.test_dispatcher_and_git_shim_modes()`
	# @used-by :meth:`test_main_checkout_git_mutation_guard.MainCheckoutGitMutationGuardTests.test_02_pretool_and_git_shim_block_primary_mutations_and_allow_worktree()`
	# @used-by :meth:`test_main_checkout_git_mutation_guard.MainCheckoutGitMutationGuardTests.test_03_spoofed_lease_token_rejected_while_worktree_merger_succeeds()`
	# @used-by :meth:`test_main_checkout_git_mutation_guard.MainCheckoutGitMutationGuardTests.test_05_f02_multi_flag_and_env_override_bypasses_blocked()`
	# @used-by :meth:`test_main_checkout_git_mutation_guard.MainCheckoutGitMutationGuardTests.test_06_f03_f04_local_push_forms_and_benign_token_mentions()`
	# @used-by :meth:`test_main_checkout_git_mutation_guard.MainCheckoutGitMutationGuardTests.test_07_f01_f05_f06_cleanup_daily_tag_empty_sha_and_push_validator()`
	# @used-by :meth:`test_main_checkout_git_mutation_guard.MainCheckoutGitMutationGuardTests.test_08_r2_f01_to_f04_windows_push_gitdir_chained_c_and_pwsh_env()`
	# @used-by :meth:`test_main_checkout_git_mutation_guard.MainCheckoutGitMutationGuardTests.test_09_27_mutating_subcommands_and_intra_command_cd_tracking()`
	# @used-by :meth:`test_main_checkout_git_mutation_guard.MainCheckoutGitMutationGuardTests.test_10_f01_to_f06_stash_symref_post_c_gitdir_push_and_cd_flags()`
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