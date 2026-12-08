# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import override
from Df.Harness.lib.path_resolve import dfh_load_registry, dfh_tool_list
from helpers.ShimSubprocessHarness import ShellStrategy
import subprocess
_DEFAULT_BASH = Path('C:/tools/cygwin/bin/bash.exe')
_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
# 2026-12-08 "Add ShimSubprocessHarness with Cygwin and pwsh E2E integration tests": https://github.com/dmitry-ai/harness/issues/626
class CygwinShellStrategy(ShellStrategy):
	# @used-by :meth:`test_shim_subprocess_integration.ShimSubprocessIntegrationTests.__strategies()`
	# @used-by :meth:`test_shim_subprocess_integration.ShimSubprocessIntegrationTests.test_01_strategies_never_invoke_legacy_windows_powershell()`
	# @used-by :meth:`test_shim_subprocess_integration.ShimSubprocessIntegrationTests.test_04_cygwin_cygdrive_path_and_case_distinct_env_vars_roundtrip_through_git_exe()`
	def __init__(self, shim_dir: Path, *, paths_json: Path | None=None, executable: Path | None=None) -> None:
		self.__shim_dir = Path(shim_dir).resolve()
		assert (self.__shim_dir / 'git.exe').is_file(), f'Compiled git.exe shim missing in {self.__shim_dir}'
		self.__exe = self.__resolve_bash(paths_json, executable)
	# @used-by :meth:`CygwinShellStrategy.__init__()`
	@staticmethod
	def __resolve_bash(paths_json: Path | None, explicit: Path | None) -> Path:
		if None is not explicit:
			r = Path(explicit)
		else:
			reg = dfh_load_registry(paths_json) if None is not paths_json else dfh_load_registry()
			cands = [Path(c) for c in dfh_tool_list('bash_candidates', registry=reg)]
			r = next((c for c in cands if c.is_file()), _DEFAULT_BASH)
		return ShellStrategy.validate_not_legacy_powershell(r)
	# @used-by :meth:`CygwinShellStrategy.run_git()`
	# @used-by :meth:`test_shim_subprocess_integration.ShimSubprocessIntegrationTests.test_01_strategies_never_invoke_legacy_windows_powershell()`
	# @see :meth:`helpers.ShimSubprocessHarness.ShellStrategy.build_command()`
	@override
	def build_command(self, git_args: list[str] | tuple[str, ...], *, extra_exports: dict[str, str] | None=None) -> list[str]:
		assert 'bash.exe' == self.__exe.name.lower(), f'Expected Cygwin bash.exe, got {self.__exe}'
		posix_shim = CygwinShellStrategy.to_posix_path(self.__shim_dir)
		parts = [f'export PATH={CygwinShellStrategy.quote_arg(posix_shim)}:"$PATH:/usr/bin"']
		if extra_exports:
			pairs = ' '.join((f'{k}={CygwinShellStrategy.quote_arg(v)}' for k, v in extra_exports.items()))
			parts.append(f'export {pairs}')
		quoted_args = ' '.join((CygwinShellStrategy.quote_arg(str(a)) for a in git_args))
		parts.append(f'git {quoted_args}')
		return [str(self.__exe), '-c', '; '.join(parts)]
	# @used-by :meth:`test_shim_subprocess_integration.ShimSubprocessIntegrationTests.test_01_strategies_never_invoke_legacy_windows_powershell()`
	# @see :meth:`helpers.ShimSubprocessHarness.ShellStrategy.executable()`
	@override
	def executable(self) -> Path:
		return self.__exe
	# @used-by :meth:`test_shim_subprocess_integration.ShimSubprocessIntegrationTests.test_01_strategies_never_invoke_legacy_windows_powershell()`
	# @see :meth:`helpers.ShimSubprocessHarness.ShellStrategy.is_available()`
	@override
	def is_available(self) -> bool:
		return self.__exe.is_file()
	# @used-by :meth:`test_shim_subprocess_integration.ShimSubprocessIntegrationTests.test_01_strategies_never_invoke_legacy_windows_powershell()`
	# @see :meth:`helpers.ShimSubprocessHarness.ShellStrategy.name()`
	@override
	def name(self) -> str:
		return 'cygwin-bash'
	# @used-by :meth:`CygwinShellStrategy.build_command()`
	@staticmethod
	def quote_arg(value: str) -> str:
		return "'" + value.replace("'", "'\"'\"'") + "'"
	# @used-by :meth:`helpers.ShimSubprocessHarness.ShimSubprocessHarness.run_git()`
	# @see :meth:`helpers.ShimSubprocessHarness.ShellStrategy.run_git()`
	@override
	def run_git(self, git_args: list[str] | tuple[str, ...], *, cwd: Path | None=None, env_overrides: dict[str, str] | None=None, extra_exports: dict[str, str] | None=None, timeout: int=25) -> subprocess.CompletedProcess:
		merged = {'LANG': 'C.UTF-8', 'LC_ALL': 'C.UTF-8', **(env_overrides or {})}
		env = ShellStrategy.prepare_env(self.__shim_dir, merged)
		cmd = self.build_command(git_args, extra_exports=extra_exports)
		return subprocess.run(cmd, cwd=None if None is cwd else str(cwd), env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout, check=False, creationflags=_NO_WINDOW)
	# @used-by :meth:`CygwinShellStrategy.build_command()`
	# @used-by :meth:`test_shim_subprocess_integration.ShimSubprocessIntegrationTests.test_04_cygwin_cygdrive_path_and_case_distinct_env_vars_roundtrip_through_git_exe()`
	@staticmethod
	def to_posix_path(path: Path | str) -> str:
		posix = Path(path).resolve().as_posix()
		if 2 <= len(posix) and ':' == posix[1]:
			rest = posix[2:].lstrip('/')
			r = f'/cygdrive/{posix[0].lower()}/{rest}' if rest else f'/cygdrive/{posix[0].lower()}'
		else:
			r = posix
		assert '\\' not in r, f'POSIX path must not contain backslashes: {r}'
		return r
