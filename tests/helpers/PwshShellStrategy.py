# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import override
from Df.Harness.lib.path_resolve import dfh_load_registry, dfh_tool_list
from helpers.ShimSubprocessHarness import ShellStrategy
import shutil
import subprocess
_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
# 2026-12-08 "Add ShimSubprocessHarness with Cygwin and pwsh E2E integration tests": https://github.com/dmitry-ai/harness/issues/626
class PwshShellStrategy(ShellStrategy):
	# @used-by :meth:`test_shim_subprocess_integration.ShimSubprocessIntegrationTests.__strategies()`
	# @used-by :meth:`test_shim_subprocess_integration.ShimSubprocessIntegrationTests.test_01_strategies_never_invoke_legacy_windows_powershell()`
	# @used-by :meth:`test_shim_subprocess_integration.ShimSubprocessIntegrationTests.test_05_real_git_seeding_ignores_shim_on_path()`
	def __init__(self, shim_dir: Path, *, paths_json: Path | None=None, executable: Path | None=None) -> None:
		self.__shim_dir = Path(shim_dir).resolve()
		assert (self.__shim_dir / 'git.exe').is_file(), f'Compiled git.exe shim missing in {self.__shim_dir}'
		self.__exe = self.__resolve_pwsh(paths_json, executable)
	# @used-by :meth:`PwshShellStrategy.__init__()`
	@staticmethod
	def __resolve_pwsh(paths_json: Path | None, explicit: Path | None) -> Path:
		if None is not explicit:
			r = Path(explicit)
		else:
			found = shutil.which('pwsh')
			if found:
				r = Path(found)
			else:
				reg = dfh_load_registry(paths_json) if None is not paths_json else dfh_load_registry()
				cands = [Path(c) for c in dfh_tool_list('pwsh_candidates', registry=reg)]
				r = next((c for c in cands if c.is_file()), cands[0] if cands else Path('pwsh.exe'))
		return ShellStrategy.validate_not_legacy_powershell(r)
	# @used-by :meth:`PwshShellStrategy.run_git()`
	# @used-by :meth:`test_shim_subprocess_integration.ShimSubprocessIntegrationTests.test_01_strategies_never_invoke_legacy_windows_powershell()`
	# @see :meth:`helpers.ShimSubprocessHarness.ShellStrategy.build_command()`
	@override
	def build_command(self, git_args: list[str] | tuple[str, ...], *, extra_exports: dict[str, str] | None=None) -> list[str]:
		assert 'powershell' not in self.__exe.name.lower(), f'Legacy Windows PowerShell 5.1 is prohibited: {self.__exe}'
		shim_prefix = PwshShellStrategy.quote_arg(str(self.__shim_dir) + ';')
		parts = [f'$env:PATH = {shim_prefix} + $env:PATH']
		if extra_exports:
			parts.extend((f'$env:{k} = {PwshShellStrategy.quote_arg(v)}' for k, v in extra_exports.items()))
		quoted_args = ' '.join((PwshShellStrategy.quote_arg(str(a)) for a in git_args))
		parts.append(f'& git {quoted_args}')
		parts.append('exit $LASTEXITCODE')
		return [str(self.__exe), '-NoProfile', '-Command', '; '.join(parts)]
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
		return 'pwsh'
	# @used-by :meth:`PwshShellStrategy.build_command()`
	@staticmethod
	def quote_arg(value: str) -> str:
		return "'" + value.replace("'", "''") + "'"
	# @used-by :meth:`helpers.ShimSubprocessHarness.ShimSubprocessHarness.run_git()`
	# @see :meth:`helpers.ShimSubprocessHarness.ShellStrategy.run_git()`
	@override
	def run_git(self, git_args: list[str] | tuple[str, ...], *, cwd: Path | None=None, env_overrides: dict[str, str] | None=None, extra_exports: dict[str, str] | None=None, timeout: int=25) -> subprocess.CompletedProcess:
		env = ShellStrategy.prepare_env(self.__shim_dir, env_overrides)
		cmd = self.build_command(git_args, extra_exports=extra_exports)
		return subprocess.run(cmd, cwd=None if None is cwd else str(cwd), env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout, check=False, creationflags=_NO_WINDOW)
