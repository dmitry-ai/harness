# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Raise hook watchdog budget with worktree self-repair allowlist and fast watchdog tests": https://github.com/dmitry-ai/harness/issues/879
from __future__ import annotations
import os
import time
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
def wait_pid_exit(pid: int, *, timeout: float=3.0, poll_interval: float=0.02) -> bool:
	deadline = time.monotonic() + max(0.0, float(timeout))
	step = max(0.005, float(poll_interval))
	alive = is_pid_alive(pid)
	while alive and time.monotonic() < deadline:
		time.sleep(min(step, max(0.0, deadline - time.monotonic())))
		alive = is_pid_alive(pid)
	return not alive
