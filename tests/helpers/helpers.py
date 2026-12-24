# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Raise hook watchdog budget with worktree self-repair allowlist and fast watchdog tests": https://github.com/dmitry-ai/harness/issues/879
from __future__ import annotations
import os
import time
# @used-by :func:`test_subprocess_hygiene_and_tree_kill._kill_pid()`
# @used-by :func:`test_watchdog_and_timeout_gate._kill_pid()`
# @used-by :func:`wait_pid_exit()`
def is_pid_alive(pid: int) -> bool:
	r = False
	if 0 < pid:
		if 'nt' == os.name:
			import ctypes
			h = ctypes.windll.kernel32.OpenProcess(0x100000, False, pid)
			if h:
				code = ctypes.windll.kernel32.WaitForSingleObject(h, 0)
				ctypes.windll.kernel32.CloseHandle(h)
				r = 0 != code
		else:
			try:
				os.kill(pid, 0)
				r = True
			except OSError:
				r = False
	return r
# @used-by :meth:`test_hook_runner_watchdog.HookRunnerWatchdogTests.test_watchdog_env_override_terminates_hung_child_process_and_keeps_ascii_header()`
# @used-by :meth:`test_hook_trace_cache_and_watchdog.HookTraceCacheAndWatchdogTests.test_single_process_watchdog_and_hung_timeout_lkg_fallback()`
# @used-by :meth:`test_parallel_runner.ParallelRunnerTests.test_parallel_runner_failfast_kills_slow_siblings()`
# @used-by :meth:`test_parallel_test_runner.ParallelTestRunnerTests.test_fail_fast_cancels_slow_sibling_processes_quickly()`
# @used-by :meth:`test_parallel_test_runner.ParallelTestRunnerTests.test_module_timeout_terminates_hung_worker_and_fails_fast()`
# @used-by :meth:`test_subprocess_hygiene_and_tree_kill.SubprocessHygieneAndTreeKillTests.test_parallel_runner_kills_grandchild_holding_stdout_on_timeout()`
# @used-by :meth:`test_watchdog_and_timeout_gate.WatchdogAndTimeoutGateTests.test_watchdog_cli_kills_sleeping_test_and_grandchild_process_tree_on_timeout()`
def wait_pid_exit(pid: int, *, timeout: float=3.0, poll_interval: float=0.02) -> bool:
	deadline = time.monotonic() + max(0.0, float(timeout))
	step = max(0.005, float(poll_interval))
	alive = is_pid_alive(pid)
	while alive and time.monotonic() < deadline:
		time.sleep(min(step, max(0.0, deadline - time.monotonic())))
		alive = is_pid_alive(pid)
	return not alive
