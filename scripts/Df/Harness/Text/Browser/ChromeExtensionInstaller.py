# 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-14 "Add sanctioned Chrome unpacked extension installer command": https://github.com/dmitry-ai/harness/issues/746
from __future__ import annotations
from ctypes import wintypes
from pathlib import Path
import ctypes
import os
import socket
# 2026-12-23 "Harden pytest narrowing guards and host browser slot scheduling": https://github.com/dmitry-ai/harness/issues/862
from Df.Harness.Text.Browser.ChromePipeRunner import ChromePipeRunner
from agent_tools.path_registry import load_registry
from agent_tools.runtime import settings
class ChromeExtensionInstaller:
	__ERROR_SHARING_VIOLATION = 32
	__GENERIC_READ = 0x80000000
	__OPEN_EXISTING = 3
	# 2026-12-23 "Harden pytest narrowing guards and host browser slot scheduling": https://github.com/dmitry-ai/harness/issues/862
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_chrome_install_ext()`
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeSettingsSyncer.ChromeSettingsSyncer.__sync_in_slot()`
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeWorkspaceRestarter.ChromeWorkspaceRestarter.__default_install_ext()`
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeWorkspaceRestarter.ChromeWorkspaceRestarter.__is_chrome_running()`
	# @used-by :meth:`live.test_live_chrome_extension_installer.LiveChromeExtensionInstallerTests.test_01_live_chrome_139_installs_persists_without_flags_and_preserves_sessions()`
	# @used-by :meth:`test_chrome_extension_installer.ChromeExtensionInstallerTests.test_02_discovers_user_profiles_and_builds_default_plan_harness_default_only_df_all()`
	# @used-by :meth:`test_chrome_extension_installer.ChromeExtensionInstallerTests.test_03_running_chrome_guard_refuses_without_mutating_user_data_dir()`
	# @used-by :meth:`test_chrome_workspace_restarter.ChromeWorkspaceRestarterTests.test_06_extension_installer_waits_for_lockfile_drain_between_profiles()`
	# @used-by :meth:`test_multiprofile_harness_installer.MultiProfileHarnessInstallerTests.test_01_pipe_runner_receives_profile_name_and_harness_ext_id_with_set_profile_script()`
	# @used-by :meth:`test_w1a_narrow_flags_and_browser_slot.W1aNarrowFlagsAndBrowserSlotTests.test_04_chrome_pipe_runner_acquires_slot_uses_normal_priority_and_polls_preferences()`
	def __init__(self, *, user_data_dir: Path | str | None=None, chrome_exe: Path | str | None=None, df_extension_dir: Path | str | None=None, harness_extension_dir: Path | str | None=None, profiles: list[str] | tuple[str, ...] | None=None, extensions: list[Path | str] | tuple[Path | str, ...] | None=None, config: dict | None=None, timeout: float=ChromePipeRunner.DEFAULT_TIMEOUT) -> None:
		self.__config = settings() if None is config else config
		reg = load_registry()
		browser = (self.__config.get('text') or {}).get('browser') or {}
		prof_cfg = ((browser.get('sessions') or {}).get(browser.get('primary_session_id') or 'chrome-default') or {}).get('profile') or {}
		self.__primary_profile = str(prof_cfg.get('profile_directory') or 'Default')
		# 2026-12-24 "Install Harness extension with persisted profileDirectory across all Chrome profiles": https://github.com/dmitry-ai/harness/issues/901
		self.__harness_ext_id = str(prof_cfg.get('extension_id') or 'ijadacmfoiadhndncikfnnpcmhkfdbhf')
		self.__user_data_dir = Path(user_data_dir) if None is not user_data_dir else Path(prof_cfg.get('path') or reg.expand('${CHROME_PROFILE_DIR}'))
		self.__chrome_exe = Path(chrome_exe) if None is not chrome_exe else Path(reg.expand('${CHROME_EXE}'))
		ua_path = (browser.get('user_agent_extension') or {}).get('extension_path') or reg.expand('${CHROME_EXT_DF_DIR}')
		h_path = prof_cfg.get('extension_path') or reg.expand('${CHROME_EXT_HARNESS_DIR}')
		self.__df_dir = Path(df_extension_dir) if None is not df_extension_dir else Path(ua_path)
		self.__harness_dir = Path(harness_extension_dir) if None is not harness_extension_dir else Path(h_path)
		self.__profiles = [str(p) for p in (profiles or []) if str(p).strip()]
		self.__extensions = [Path(e) for e in (extensions or []) if str(e).strip()]
		self.__timeout = float(timeout)
	# @used-by :meth:`ChromeExtensionInstaller.__install_for_profile()`
	def __build_launch_args(self, profile_name: str) -> list[str]:
		return ['--no-startup-window', '--no-first-run', '--no-default-browser-check', f'--user-data-dir={self.__user_data_dir}', f'--profile-directory={profile_name}', '--remote-debugging-pipe', '--enable-unsafe-extension-debugging']
	# @used-by :meth:`ChromeExtensionInstaller.is_chrome_running()`
	def __devtools_port_reachable(self) -> bool:
		dap = self.__user_data_dir / 'DevToolsActivePort'
		r = False
		if dap.is_file():
			lines = [ln.strip() for ln in dap.read_text(encoding='utf-8', errors='replace').splitlines() if ln.strip()]
			if lines and lines[0].isdigit():
				try:
					with socket.create_connection(('127.0.0.1', int(lines[0])), timeout=0.3):
						r = True
				except OSError:
					r = False
		return r
	# 2026-12-23 "Harden pytest narrowing guards and host browser slot scheduling": https://github.com/dmitry-ai/harness/issues/862
	# 2026-12-24 "Install Harness extension with persisted profileDirectory across all Chrome profiles": https://github.com/dmitry-ai/harness/issues/901
	# @used-by :meth:`ChromeExtensionInstaller.__install_plan()`
	# @used-by :meth:`test_chrome_workspace_restarter.ChromeWorkspaceRestarterTests.test_06_extension_installer_waits_for_lockfile_drain_between_profiles()`
	# @uses :meth:`Df.Harness.Text.Browser.ChromePipeRunner.ChromePipeRunner.run()`
	def __install_for_profile(self, profile_name: str, ext_paths: list[str]) -> list[dict[str, str]]:
		return ChromePipeRunner(self.__config).run(chrome_exe=self.__chrome_exe, launch_args=self.__build_launch_args(profile_name), profile_name=profile_name, profile_dir=self.__user_data_dir / profile_name, ext_paths=ext_paths, harness_extension_id=self.__harness_ext_id, timeout=self.__timeout)
	# 2026-12-25 "Add workspace-preserving chrome-restart CLI command to Harness": https://github.com/dmitry-ai/harness/issues/917
	# @used-by :meth:`ChromeExtensionInstaller.install()`
	def __install_plan(self, plan: dict[str, list[str]]) -> tuple[dict[str, list[dict[str, str]]], str | None]:
		installed: dict[str, list[dict[str, str]]] = {}
		lock_err: str | None = None
		for idx, (prof, exts) in enumerate(((p, e) for p, e in plan.items() if e)):
			if 0 < idx and (not self.__wait_lock_clear()):
				lock_err = f'Chrome lockfile remained held before installing {prof} (EXEC-3)'
				break
			installed[prof] = self.__install_for_profile(prof, exts)
		return (installed, lock_err)
	# @used-by :meth:`ChromeExtensionInstaller.is_chrome_running()`
	def __lockfile_held(self) -> bool:
		lock = self.__user_data_dir / 'lockfile'
		r = False
		if 'nt' == os.name and lock.is_file():
			k32 = ctypes.WinDLL('kernel32', use_last_error=True)
			k32.CreateFileW.argtypes = (wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE)
			k32.CreateFileW.restype = wintypes.HANDLE
			k32.CloseHandle.argtypes = (wintypes.HANDLE,)
			k32.CloseHandle.restype = wintypes.BOOL
			handle = k32.CreateFileW(str(lock), self.__GENERIC_READ, 0, None, self.__OPEN_EXISTING, 0, None)
			invalid = ctypes.c_void_p(-1).value
			if invalid == handle:
				r = self.__ERROR_SHARING_VIOLATION == ctypes.get_last_error()
			else:
				k32.CloseHandle(handle)
		return r
	# 2026-12-25 "Add workspace-preserving chrome-restart CLI command to Harness": https://github.com/dmitry-ai/harness/issues/917
	# @used-by :meth:`ChromeExtensionInstaller.__install_plan()`
	def __wait_lock_clear(self) -> bool:
		import time
		deadline = time.monotonic() + float(getattr(self, 'LOCK_DRAIN_SECONDS', 5.0))
		while self.is_chrome_running() and time.monotonic() < deadline:
			time.sleep(0.1)
		return not self.is_chrome_running()
	# 2026-12-24 "Install Harness extension with persisted profileDirectory across all Chrome profiles": https://github.com/dmitry-ai/harness/issues/901
	# @used-by :meth:`ChromeExtensionInstaller.install()`
	# @used-by :meth:`test_chrome_extension_installer.ChromeExtensionInstallerTests.test_02_discovers_user_profiles_and_builds_default_plan_harness_default_only_df_all()`
	def build_plan(self) -> dict[str, list[str]]:
		targets = self.__profiles if self.__profiles else self.discover_profiles()
		items = [str(p) for p in self.__extensions] if self.__extensions else [str(self.__df_dir), str(self.__harness_dir)]
		return {prof: list(items) for prof in targets}
	# @used-by :meth:`ChromeExtensionInstaller.build_plan()`
	# @used-by :meth:`ChromeExtensionInstaller.install()`
	# @used-by :meth:`test_chrome_extension_installer.ChromeExtensionInstallerTests.test_02_discovers_user_profiles_and_builds_default_plan_harness_default_only_df_all()`
	def discover_profiles(self) -> list[str]:
		numbered: list[tuple[int, str]] = []
		has_default = False
		if self.__user_data_dir.is_dir():
			for entry in self.__user_data_dir.iterdir():
				if not entry.is_dir():
					continue
				if 'Default' == entry.name:
					has_default = True
				elif entry.name.startswith('Profile ') and entry.name[8:].isdigit():
					numbered.append((int(entry.name[8:]), entry.name))
		return (['Default'] if has_default else []) + [name for _, name in sorted(numbered)]
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_chrome_install_ext()`
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeWorkspaceRestarter.ChromeWorkspaceRestarter.__default_install_ext()`
	# @used-by :meth:`live.test_live_chrome_extension_installer.LiveChromeExtensionInstallerTests.test_01_live_chrome_139_installs_persists_without_flags_and_preserves_sessions()`
	# @used-by :meth:`test_chrome_extension_installer.ChromeExtensionInstallerTests.test_03_running_chrome_guard_refuses_without_mutating_user_data_dir()`
	# @used-by :meth:`test_chrome_workspace_restarter.ChromeWorkspaceRestarterTests.test_06_extension_installer_waits_for_lockfile_drain_between_profiles()`
	# @used-by :meth:`test_multiprofile_harness_installer.MultiProfileHarnessInstallerTests.test_01_pipe_runner_receives_profile_name_and_harness_ext_id_with_set_profile_script()`
	# @used-by :meth:`test_w1a_narrow_flags_and_browser_slot.W1aNarrowFlagsAndBrowserSlotTests.test_04_chrome_pipe_runner_acquires_slot_uses_normal_priority_and_polls_preferences()`
	def install(self, *, check: bool=False) -> dict:
		profiles = self.__profiles if self.__profiles else self.discover_profiles()
		plan = self.build_plan()
		running = self.is_chrome_running()
		base = {'chrome_exe': str(self.__chrome_exe), 'chrome_running': running, 'plan': plan, 'profiles': profiles, 'user_data_dir': str(self.__user_data_dir)}
		if check:
			r = {**base, 'check': True, 'valid': bool(profiles)}
		elif running:
			r = {**base, 'error': 'Chrome is currently running on user_data_dir; close Chrome before installing unpacked extensions (EXEC-3)', 'installed': {}, 'valid': False}
		elif not self.__chrome_exe.is_file():
			r = {**base, 'error': f'Chrome executable not found: {self.__chrome_exe}', 'installed': {}, 'valid': False}
		else:
			# 2026-12-25 "Add workspace-preserving chrome-restart CLI command to Harness": https://github.com/dmitry-ai/harness/issues/917
			installed, lock_err = self.__install_plan(plan)
			r = {**base, 'error': lock_err, 'installed': installed, 'valid': False} if None is not lock_err else {**base, 'installed': installed, 'valid': bool(installed)}
		return r
	# @used-by :meth:`ChromeExtensionInstaller.__wait_lock_clear()`
	# @used-by :meth:`ChromeExtensionInstaller.install()`
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeSettingsSyncer.ChromeSettingsSyncer.__assert_lock_clear()`
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeSettingsSyncer.ChromeSettingsSyncer.__preflight_error()`
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeWorkspaceRestarter.ChromeWorkspaceRestarter.__is_chrome_running()`
	# @used-by :meth:`test_chrome_extension_installer.ChromeExtensionInstallerTests.test_03_running_chrome_guard_refuses_without_mutating_user_data_dir()`
	# @used-by :meth:`test_chrome_workspace_restarter.ChromeWorkspaceRestarterTests.test_06_extension_installer_waits_for_lockfile_drain_between_profiles()`
	def is_chrome_running(self) -> bool:
		return self.__lockfile_held() or self.__devtools_port_reachable()
