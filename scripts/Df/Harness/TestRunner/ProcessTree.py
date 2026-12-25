# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Core.lib.state import df_is_windows
# 2026-12-20 "Enable pytest-xdist worksteal runner by default with single-pass diff coverage": https://github.com/dmitry-ai/harness/issues/795
import ctypes
import os
import signal
import subprocess
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
class ProcessTree:
	# 2026-12-21 "Lower xdist worker priority and pre-flight Xref diff coverage": https://github.com/dmitry-ai/harness/issues/802
	BELOW_NORMAL_PRIORITY = getattr(subprocess, 'BELOW_NORMAL_PRIORITY_CLASS', 0x00004000)
	NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
	# 2026-12-23 "Harden pytest narrowing guards and host browser slot scheduling": https://github.com/dmitry-ai/harness/issues/862
	NORMAL_PRIORITY = getattr(subprocess, 'NORMAL_PRIORITY_CLASS', 0x00000020)
	POPEN_TREE_KWARGS: dict = {'creationflags': NO_WINDOW} if df_is_windows() else {'start_new_session': True}
	# @used-by :func:`agent_tools.process_tree.kill_process_tree()`
	# @used-by :meth:`Df.Harness.TestRunner.ParallelRunner.ParallelRunner.__poll_proc()`
	# @used-by :meth:`Df.Harness.TestRunner.ParallelRunner.ParallelRunner.__read_proc_output()`
	# @used-by :meth:`Df.Harness.TestRunner.ParallelRunner.ParallelRunner.__stop_siblings()`
	# @used-by :meth:`Df.Harness.TestRunner.PytestWorkstealRunner.PytestWorkstealRunner.__advance_failfast()`
	# @used-by :meth:`Df.Harness.TestRunner.PytestWorkstealRunner.PytestWorkstealRunner.__wait_proc()`
	# @used-by :meth:`Df.Harness.TestRunner.SuiteRunner.SuiteRunner.__poll_module_proc()`
	# @used-by :meth:`Df.Harness.TestRunner.SuiteRunner.SuiteRunner.__terminate_active()`
	# @used-by :meth:`Df.Harness.TestRunner.WatchdogRunner.WatchdogRunner.__poll_until_exit()`
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeSettingsPipeRunner.ChromeSettingsPipeRunner.__execute()`
	# @used-by :meth:`test_df_harness_s11_wave2b_perf_runner_cov.DfHarnessS11Wave2bPerfRunnerCovTests.test_runner_process_tree_watchdog_semaphore_and_pytest_modes()`
	# @used-by :meth:`test_wave2_pytest_xdist_and_single_pass_cov.Wave2PytestXdistAndSinglePassCovTests.test_04_process_tree_posix_recursive_child_pids_and_error_guards()`
	def __init__(self, proc: subprocess.Popen, *, wait_timeout: float=5.0) -> None:
		self.__proc = proc
		self.__wait_timeout = wait_timeout
	# @used-by :func:`Df.Harness.lib.ag_daemon.dfh_is_live_language_server_pid()`
	# @used-by :func:`Df.Harness.lib.hook_addon_ops.dfh_is_pid_alive()`
	# @used-by :func:`Df.Harness.lib.process.dfh_pid_is_alive()`
	# @used-by :func:`agent_tools.process_tree.kill_process_tree()`
	# @used-by :func:`helpers.helpers.is_pid_alive()`
	# @used-by :func:`test_stdin_detachment._kill_tree()`
	# @used-by :func:`test_subprocess_hygiene_and_tree_kill._kill_pid()`
	# @used-by :func:`test_watchdog_and_timeout_gate._kill_pid()`
	# @used-by :meth:`Df.Harness.TestRunner.ParallelRunner.ParallelRunner.__poll_proc()`
	# @used-by :meth:`Df.Harness.TestRunner.ParallelRunner.ParallelRunner.__read_proc_output()`
	# @used-by :meth:`Df.Harness.TestRunner.ParallelRunner.ParallelRunner.__stop_siblings()`
	# @used-by :meth:`Df.Harness.TestRunner.PytestWorkstealRunner.PytestWorkstealRunner.__advance_failfast()`
	# @used-by :meth:`Df.Harness.TestRunner.PytestWorkstealRunner.PytestWorkstealRunner.__wait_proc()`
	# @used-by :meth:`Df.Harness.TestRunner.SuiteRunner.SuiteRunner.__poll_module_proc()`
	# @used-by :meth:`Df.Harness.TestRunner.SuiteRunner.SuiteRunner.__terminate_active()`
	# @used-by :meth:`Df.Harness.TestRunner.WatchdogRunner.WatchdogRunner.__poll_until_exit()`
	# @used-by :meth:`Df.Harness.Text.Browser.CdpSession.CdpSession.close()`
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeSettingsPipeRunner.ChromeSettingsPipeRunner.__execute()`
	# @used-by :meth:`Df.Harness.Text.Browser.HeadlessShell.HeadlessShell.__stop_process()`
	# @used-by :meth:`ProcessTree.__finish_kill()`
	# @used-by :meth:`ProcessTree.kill_children()`
	# @used-by :meth:`test_chrome_settings_syncer.ChromeSettingsSyncerTests.test_06_pipe_runner_kills_process_tree_on_timeout()`
	# @used-by :meth:`test_df_harness_s11_wave2b_perf_runner_cov.DfHarnessS11Wave2bPerfRunnerCovTests.test_runner_process_tree_watchdog_semaphore_and_pytest_modes()`
	def kill(self) -> None:
		if None is self.__proc.poll():
			if df_is_windows():
				subprocess.run(['taskkill', '/F', '/T', '/PID', str(self.__proc.pid)], stdin=subprocess.DEVNULL, capture_output=True, check=False, timeout=15, creationflags=ProcessTree.NO_WINDOW)
			else:
				ProcessTree.__kill_posix_group(self.__proc.pid)
			ProcessTree.__finish_kill(self.__proc, self.__wait_timeout)
	# 2026-12-20 "Enable pytest-xdist worksteal runner by default with single-pass diff coverage": https://github.com/dmitry-ai/harness/issues/795
	# @used-by :meth:`Df.Harness.TestRunner.PytestWorkstealRunner.PytestWorkstealRunner.__advance_failfast()`
	# @used-by :meth:`test_wave2_pytest_xdist_and_single_pass_cov.Wave2PytestXdistAndSinglePassCovTests.test_04_process_tree_posix_recursive_child_pids_and_error_guards()`
	def kill_children(self) -> int:
		r = 0
		if None is self.__proc.poll():
			pids = ProcessTree.__win_child_pids(self.__proc.pid) if df_is_windows() else ProcessTree.__posix_child_pids(self.__proc.pid)
			for cpid in pids:
				if df_is_windows():
					subprocess.run(['taskkill', '/F', '/T', '/PID', str(cpid)], stdin=subprocess.DEVNULL, capture_output=True, check=False, timeout=15, creationflags=ProcessTree.NO_WINDOW)
				else:
					try:
						os.kill(cpid, signal.SIGKILL)
					except OSError:
						pass
				r += 1
		return r
	# 2026-12-23 "Harden pytest narrowing guards and host browser slot scheduling": https://github.com/dmitry-ai/harness/issues/862
	# @used-by :meth:`Df.Harness.TestRunner.PytestWorkstealRunner.PytestWorkstealRunner.__execute_pytest()`
	# @used-by :meth:`Df.Harness.Text.Browser.ChromePipeRunner.ChromePipeRunner.run()`
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeSettingsPipeRunner.ChromeSettingsPipeRunner.__execute()`
	# @used-by :meth:`Df.Harness.Text.Browser.HeadlessShell.HeadlessShell.__enter__()`
	# @used-by :meth:`Df.Harness.Text.Browser.Win32ChromeAdapter.Win32ChromeAdapter.__run_pwsh()`
	# @used-by :meth:`live.test_live_chrome_extension_installer.LiveChromeExtensionInstallerTests._assert_harness_ping()`
	# @used-by :meth:`live.test_live_chrome_extension_installer.LiveChromeExtensionInstallerTests._assert_persisted()`
	# @used-by :meth:`live.test_live_chrome_ua_extension.LiveChromeUaExtensionTests.test_01_live_chrome_loads_extension_from_unicode_path_and_syncs_http_js_and_app_version()`
	# @used-by :meth:`live.test_live_chrome_ua_extension.LiveChromeUaExtensionTests.test_02_dynamic_feed_update_propagates_to_http_and_js()`
	# @used-by :meth:`test_chrome_ua_extension.ChromeUaExtensionTests.test_03_ua_config_js_builds_dynamic_rule_from_stable_feed_via_node()`
	# @used-by :meth:`test_chrome_ua_extension.ChromeUaExtensionTests.test_04_bad_feed_preserves_cached_version_via_node()`
	# @used-by :meth:`test_w1a_narrow_flags_and_browser_slot.W1aNarrowFlagsAndBrowserSlotTests.test_02_process_tree_normal_popen_kwargs_windows_and_posix()`
	# @used-by :meth:`test_w1a_narrow_flags_and_browser_slot.W1aNarrowFlagsAndBrowserSlotTests.test_05_headless_shell_uses_normal_priority_skips_mocked_slot_and_releases_on_error()`
	# @used-by :meth:`test_w1b_live_browser_tier.W1bLiveBrowserTierTests.test_01_pytest_worksteal_runner_honors_low_priority_and_ignores_live_dir_on_root_run()`
	@classmethod
	def normal_popen_kwargs(cls) -> dict:
		return {'creationflags': cls.NO_WINDOW | cls.NORMAL_PRIORITY} if df_is_windows() else {'start_new_session': True}
	# 2026-12-21 "Lower xdist worker priority and pre-flight Xref diff coverage": https://github.com/dmitry-ai/harness/issues/802
	# @used-by :meth:`Df.Harness.TestRunner.PytestWorkstealRunner.PytestWorkstealRunner.__execute_pytest()`
	# @used-by :meth:`test_w1b_live_browser_tier.W1bLiveBrowserTierTests.test_01_pytest_worksteal_runner_honors_low_priority_and_ignores_live_dir_on_root_run()`
	# @used-by :meth:`test_wt1_2_runner_priority_and_preflight_cov.RunnerPriorityAndPreflightCovTests.test_01_process_tree_worker_popen_kwargs_sets_below_normal_priority_on_windows_and_nice_on_posix()`
	# @used-by :meth:`test_wt1_2_runner_priority_and_preflight_cov.RunnerPriorityAndPreflightCovTests.test_02_pytest_worksteal_runner_spawns_with_low_priority_worker_kwargs()`
	@classmethod
	def worker_popen_kwargs(cls) -> dict:
		if df_is_windows():
			r: dict = {'creationflags': cls.NO_WINDOW | cls.BELOW_NORMAL_PRIORITY}
		else:
			r = {'start_new_session': True, 'preexec_fn': cls.__posix_nice_worker}
		return r
	# @used-by :meth:`ProcessTree.kill()`
	@staticmethod
	def __finish_kill(proc: subprocess.Popen, wait_timeout: float) -> None:
		try:
			proc.kill()
		except OSError:
			pass
		try:
			proc.wait(timeout=wait_timeout)
		except (OSError, subprocess.TimeoutExpired):
			pass
	# @used-by :meth:`ProcessTree.kill()`
	@staticmethod
	def __kill_posix_group(pid: int) -> None:
		try:
			os.killpg(os.getpgid(pid), signal.SIGKILL)
		except OSError:
			pass
	# 2026-12-20 "Enable pytest-xdist worksteal runner by default with single-pass diff coverage": https://github.com/dmitry-ai/harness/issues/795
	# @used-by :meth:`ProcessTree.__posix_child_pids()`
	@staticmethod
	def __posix_direct_children(pid: int) -> list[int]:
		try:
			proc = subprocess.run(['pgrep', '-P', str(pid)], stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False, timeout=5)
			r = [int(tok) for tok in (proc.stdout or '').split() if tok.isdigit()]
		except (OSError, subprocess.TimeoutExpired):
			r = []
		return r
	# 2026-12-21 "Lower xdist worker priority and pre-flight Xref diff coverage": https://github.com/dmitry-ai/harness/issues/802
	# @used-by :meth:`ProcessTree.worker_popen_kwargs()`
	@staticmethod
	def __posix_nice_worker() -> None:
		try:
			os.nice(10)
		except OSError:
			pass
	# 2026-12-20 "Enable pytest-xdist worksteal runner by default with single-pass diff coverage": https://github.com/dmitry-ai/harness/issues/795
	# @used-by :meth:`ProcessTree.kill_children()`
	@staticmethod
	def __posix_child_pids(parent_pid: int) -> list[int]:
		order, seen, stack = ([], {parent_pid}, [(parent_pid, False)])
		while stack:
			cur, expanded = stack.pop()
			if expanded:
				if cur != parent_pid:
					order.append(cur)
			else:
				stack.append((cur, True))
				for ch in ProcessTree.__posix_direct_children(cur):
					if ch not in seen:
						seen.add(ch)
						stack.append((ch, False))
		return order
	# 2026-12-20 "Enable pytest-xdist worksteal runner by default with single-pass diff coverage": https://github.com/dmitry-ai/harness/issues/795
	# @used-by :meth:`ProcessTree.kill_children()`
	@staticmethod
	def __win_child_pids(parent_pid: int) -> list[int]:
		class _Entry(ctypes.Structure):
			_fields_ = [('dwSize', ctypes.c_uint32), ('cntUsage', ctypes.c_uint32), ('th32ProcessID', ctypes.c_uint32), ('th32DefaultHeapID', ctypes.c_size_t), ('th32ModuleID', ctypes.c_uint32), ('cntThreads', ctypes.c_uint32), ('th32ParentProcessID', ctypes.c_uint32), ('pcPriClassBase', ctypes.c_long), ('dwFlags', ctypes.c_uint32), ('szExeFile', ctypes.c_wchar * 260)]
		k32 = ProcessTree.__win_kernel32(_Entry)
		snap = k32.CreateToolhelp32Snapshot(0x2, 0)
		invalid = ctypes.c_void_p(-1).value
		r: list[int] = []
		if snap not in (None, 0, invalid):
			try:
				ent = _Entry()
				ent.dwSize = ctypes.sizeof(_Entry)
				ok = k32.Process32FirstW(snap, ctypes.byref(ent))
				while ok:
					if int(ent.th32ParentProcessID) == parent_pid and int(ent.th32ProcessID) != parent_pid:
						r.append(int(ent.th32ProcessID))
					ok = k32.Process32NextW(snap, ctypes.byref(ent))
			finally:
				k32.CloseHandle(snap)
		return r
	# 2026-12-20 "Enable pytest-xdist worksteal runner by default with single-pass diff coverage": https://github.com/dmitry-ai/harness/issues/795
	# @used-by :meth:`ProcessTree.__win_child_pids()`
	@staticmethod
	def __win_kernel32(entry_cls):
		k32 = ctypes.WinDLL('kernel32')
		k32.CreateToolhelp32Snapshot.argtypes = (ctypes.c_uint32, ctypes.c_uint32)
		k32.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
		k32.Process32FirstW.argtypes = (ctypes.c_void_p, ctypes.POINTER(entry_cls))
		k32.Process32FirstW.restype = ctypes.c_int
		k32.Process32NextW.argtypes = (ctypes.c_void_p, ctypes.POINTER(entry_cls))
		k32.Process32NextW.restype = ctypes.c_int
		k32.CloseHandle.argtypes = (ctypes.c_void_p,)
		k32.CloseHandle.restype = ctypes.c_int
		return k32
