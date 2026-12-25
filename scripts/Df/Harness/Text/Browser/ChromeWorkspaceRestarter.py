# 2026-12-25 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-25 "Add workspace-preserving chrome-restart CLI command to Harness": https://github.com/dmitry-ai/harness/issues/917
from __future__ import annotations
from pathlib import Path
from typing import Any, Callable
from Df.Harness.TestRunner.WorkerSemaphore import WorkerSemaphore
from Df.Harness.Text.Browser.AnchorStatusChecker import AnchorStatusChecker
from Df.Harness.Text.Browser.ChromeExtensionInstaller import ChromeExtensionInstaller
from Df.Harness.Text.Browser.ChromeWindowSnapshot import ChromeWindowSnapshot
from agent_tools.path_registry import load_registry
from agent_tools.runtime import settings
import subprocess
import time
class ChromeWorkspaceRestarter:
	DEFAULT_TIMEOUT = 30.0
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_chrome_restart()`
	# @used-by :meth:`test_chrome_workspace_restarter.ChromeWorkspaceRestarterTests.test_02_restart_full_lifecycle_preserves_profiles_debug_port_and_placement()`
	# @used-by :meth:`test_chrome_workspace_restarter.ChromeWorkspaceRestarterTests.test_03_restart_fails_closed_when_graceful_exit_or_lock_drain_fails()`
	def __init__(self, *, user_data_dir: Path | str | None=None, chrome_exe: Path | str | None=None, profiles: list[str] | tuple[str, ...] | None=None, shortcut_dir: Path | str | None=None, debug_port: int=ChromeWindowSnapshot.DEFAULT_DEBUG_PORT, config: dict | None=None, window_adapter: Any=None, is_running_fn: Callable[[], bool] | None=None, install_ext_fn: Callable[[list[str]], dict] | None=None, anchor_check_fn: Callable[[], dict] | None=None, sleep_fn: Callable[[float], None]=time.sleep) -> None:
		self.__config = settings() if None is config else config
		reg = load_registry()
		browser = (self.__config.get('text') or {}).get('browser') or {}
		prof_cfg = ((browser.get('sessions') or {}).get(browser.get('primary_session_id') or 'chrome-default') or {}).get('profile') or {}
		self.__user_data_dir = Path(user_data_dir) if None is not user_data_dir else Path(prof_cfg.get('path') or reg.expand('${CHROME_PROFILE_DIR}'))
		self.__chrome_exe = Path(chrome_exe) if None is not chrome_exe else Path(reg.expand('${CHROME_EXE}'))
		self.__profiles = [str(p).strip() for p in (profiles or []) if str(p).strip()]
		self.__shortcut_dir = Path(shortcut_dir) if None is not shortcut_dir else None
		self.__debug_port = int(debug_port)
		self.__windows = ChromeWindowSnapshot(config=self.__config) if None is window_adapter else window_adapter
		self.__is_running = is_running_fn
		self.__install_ext = install_ext_fn
		self.__anchor_check = anchor_check_fn
		self.__sleep = sleep_fn
	# @used-by :meth:`ChromeWorkspaceRestarter.__relaunch_and_verify()`
	def __check_anchor(self, timeout: float) -> dict:
		fn = self.__anchor_check if None is not self.__anchor_check else (lambda: AnchorStatusChecker(config=self.__config).check())
		deadline = time.monotonic() + max(1.0, float(timeout))
		last: dict = {'issues': ['Anchor verification did not execute'], 'valid': False}
		while True:
			last = fn()
			if last.get('valid') or time.monotonic() >= deadline:
				break
			self.__sleep(0.5)
		return last
	# @used-by :meth:`ChromeWorkspaceRestarter.__execute_restart()`
	def __default_install_ext(self, profiles: list[str]) -> dict:
		try:
			if None is not self.__install_ext:
				r = self.__install_ext(profiles)
			else:
				r = ChromeExtensionInstaller(user_data_dir=self.__user_data_dir, chrome_exe=self.__chrome_exe, profiles=profiles, config=self.__config).install(check=False)
		except (OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
			r = {'error': str(exc), 'installed': {}, 'valid': False}
		return r
	# @used-by :meth:`ChromeWorkspaceRestarter.__restart_in_slot()`
	# @uses :meth:`Df.Harness.Text.Browser.ChromeWindowSnapshot.ChromeWindowSnapshot.graceful_exit()`
	def __execute_restart(self, *, base: dict, snapshot: dict, target_profiles: list[str], launch_plan: dict[str, list[str]], install_ext: bool, verify_anchor: bool, timeout: float) -> dict:
		exit_res = self.__windows.graceful_exit(snapshot, user_data_dir=self.__user_data_dir, timeout=timeout) if base['chrome_running'] else {'exited': True, 'method': 'already_stopped'}
		if not exit_res.get('exited'):
			r = {**base, 'error': 'Chrome graceful exit timed out without force-killing browser', 'exit': exit_res, 'valid': False}
		elif not self.__wait_lock_clear(timeout):
			r = {**base, 'error': 'Chrome lockfile remained held after graceful exit', 'exit': exit_res, 'valid': False}
		else:
			ext_res = self.__default_install_ext(target_profiles) if install_ext else None
			if None is not ext_res and (not ext_res.get('valid')):
				r = {**base, 'error': str(ext_res.get('error') or 'chrome-install-ext failed'), 'exit': exit_res, 'extensions': ext_res, 'valid': False}
			elif install_ext and (not self.__wait_lock_clear(timeout)):
				r = {**base, 'error': 'Chrome lockfile remained held after chrome-install-ext', 'exit': exit_res, 'extensions': ext_res, 'valid': False}
			else:
				r = self.__relaunch_and_verify(base=base, exit_res=exit_res, ext_res=ext_res, snapshot=snapshot, target_profiles=target_profiles, launch_plan=launch_plan, verify_anchor=verify_anchor, timeout=timeout)
		return r
	# @used-by :meth:`ChromeWorkspaceRestarter.__restart_in_slot()`
	# @used-by :meth:`ChromeWorkspaceRestarter.__wait_lock_clear()`
	def __is_chrome_running(self) -> bool:
		if None is not self.__is_running:
			r = bool(self.__is_running())
		else:
			r = ChromeExtensionInstaller(user_data_dir=self.__user_data_dir, chrome_exe=self.__chrome_exe, config=self.__config).is_chrome_running()
		return r
	# @used-by :meth:`ChromeWorkspaceRestarter.__execute_restart()`
	# @uses :meth:`Df.Harness.Text.Browser.ChromeWindowSnapshot.ChromeWindowSnapshot.launch_detached()`
	# @uses :meth:`Df.Harness.Text.Browser.ChromeWindowSnapshot.ChromeWindowSnapshot.restore_placement()`
	def __relaunch_and_verify(self, *, base: dict, exit_res: dict, ext_res: dict | None, snapshot: dict, target_profiles: list[str], launch_plan: dict[str, list[str]], verify_anchor: bool, timeout: float) -> dict:
		launches: dict[str, dict] = {}
		for idx, prof in enumerate(target_profiles):
			if 0 < idx:
				self.__sleep(1.0)
			launches[prof] = self.__windows.launch_detached(self.__chrome_exe, launch_plan[prof])
		if not all((bool(v.get('launched')) for v in launches.values())):
			r = {**base, 'error': 'Detached Chrome launch failed for one or more profiles', 'exit': exit_res, 'extensions': ext_res, 'launches': launches, 'valid': False}
		else:
			placement = self.__windows.restore_placement(snapshot, user_data_dir=self.__user_data_dir, timeout=timeout)
			anchor = self.__check_anchor(timeout) if verify_anchor else None
			ok = (None is anchor) or bool(anchor.get('valid'))
			r = {**base, 'anchor': anchor, 'exit': exit_res, 'extensions': ext_res, 'launches': launches, 'placement': placement, 'valid': ok}
		return r
	# @used-by :meth:`ChromeWorkspaceRestarter.__restart_in_slot()`
	def __resolve_target_profiles(self, snapshot: dict) -> list[str]:
		if self.__profiles:
			r = list(self.__profiles)
		else:
			active = [p for p in (snapshot.get('active_profiles') or []) if (self.__user_data_dir / p).is_dir()]
			r = active if active else ['Default']
		return r
	# @used-by :meth:`ChromeWorkspaceRestarter.restart()`
	# @uses :meth:`Df.Harness.Text.Browser.ChromeWindowSnapshot.ChromeWindowSnapshot.build_launch_args()`
	# @uses :meth:`Df.Harness.Text.Browser.ChromeWindowSnapshot.ChromeWindowSnapshot.capture()`
	def __restart_in_slot(self, *, check: bool, install_ext: bool, verify_anchor: bool, timeout: float) -> dict:
		snapshot = self.__windows.capture(self.__user_data_dir, debug_port=self.__debug_port)
		target_profiles = self.__resolve_target_profiles(snapshot)
		launch_plan = {prof: self.__windows.build_launch_args(chrome_exe=self.__chrome_exe, user_data_dir=self.__user_data_dir, profile_name=prof, debug_port=self.__debug_port, shortcut_dir=self.__shortcut_dir) for prof in target_profiles}
		running = self.__is_chrome_running() or bool(snapshot.get('pids'))
		base = {'check': bool(check), 'chrome_exe': str(self.__chrome_exe), 'chrome_running': running, 'launch_plan': launch_plan, 'snapshot': snapshot, 'target_profiles': target_profiles, 'user_data_dir': str(self.__user_data_dir)}
		if check:
			r = {**base, 'valid': self.__chrome_exe.is_file() and self.__user_data_dir.is_dir()}
		elif not self.__chrome_exe.is_file():
			r = {**base, 'error': f'Chrome executable not found: {self.__chrome_exe}', 'valid': False}
		else:
			r = self.__execute_restart(base=base, snapshot=snapshot, target_profiles=target_profiles, launch_plan=launch_plan, install_ext=install_ext, verify_anchor=verify_anchor, timeout=timeout)
		return r
	# @used-by :meth:`ChromeWorkspaceRestarter.__execute_restart()`
	def __wait_lock_clear(self, timeout: float) -> bool:
		deadline = time.monotonic() + max(0.0, float(timeout))
		while self.__is_chrome_running() and time.monotonic() < deadline:
			self.__sleep(0.2)
		return not self.__is_chrome_running()
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_chrome_restart()`
	# @used-by :meth:`test_chrome_workspace_restarter.ChromeWorkspaceRestarterTests.test_02_restart_full_lifecycle_preserves_profiles_debug_port_and_placement()`
	# @used-by :meth:`test_chrome_workspace_restarter.ChromeWorkspaceRestarterTests.test_03_restart_fails_closed_when_graceful_exit_or_lock_drain_fails()`
	# @uses :meth:`Df.Harness.TestRunner.WorkerSemaphore.WorkerSemaphore.browser_slot()`
	def restart(self, *, check: bool=False, install_ext: bool=False, verify_anchor: bool=True, timeout: float=DEFAULT_TIMEOUT) -> dict:
		with WorkerSemaphore.browser_slot():
			r = self.__restart_in_slot(check=check, install_ext=install_ext, verify_anchor=verify_anchor, timeout=timeout)
		return r