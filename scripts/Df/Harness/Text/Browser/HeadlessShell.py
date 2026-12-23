# 2026-11-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
import subprocess
import tempfile
import time
# 2026-12-23 "Harden pytest narrowing guards and host browser slot scheduling": https://github.com/dmitry-ai/harness/issues/862
from Df.Harness.TestRunner.ProcessTree import ProcessTree
from Df.Harness.TestRunner.WorkerSemaphore import WorkerSemaphore
from Df.Harness.Text.Browser.UserAgentProfile import UserAgentProfile
from Df.Harness.lib.browser import dfh_checked_ws, dfh_http_json, dfh_read_active_port_file, dfh_resolve_headless_shell
from agent_tools.runtime import settings
_REAL_POPEN = subprocess.Popen
# 2026-11-27 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
class HeadlessShell:
	# 2026-12-23 "Harden pytest narrowing guards and host browser slot scheduling": https://github.com/dmitry-ai/harness/issues/862
	# @used-by :meth:`Df.Harness.Research.BatchCollector.BatchCollector.__lazy_headless_fetch()`
	# @used-by :meth:`Df.Harness.Research.BatchCollector.BatchCollector.__run_browser_url()`
	# @used-by :meth:`Df.Harness.Text.Browser.HeadlessDomCollector.HeadlessDomCollector.__shell_ctx()`
	# @used-by :meth:`live.test_live_headless_shell.LiveHeadlessShellTests.test_03_live_headless_shell_read_only_cdp_expressions_contract()`
	# @used-by :meth:`test_df_harness_s11_wave2c_browser.DfHarnessS11Wave2CBrowserTests.test_cdp_session_headless_shell_and_dom_poller()`
	# @used-by :meth:`test_headless_user_agent.HeadlessUserAgentTests.test_03_headless_shell_and_mcp_args_propagate_user_agent_flag()`
	# @used-by :meth:`test_w1a_narrow_flags_and_browser_slot.W1aNarrowFlagsAndBrowserSlotTests.test_05_headless_shell_uses_normal_priority_skips_mocked_slot_and_releases_on_error()`
	def __init__(self, config=None, *, executable=None, use_browser_slot: bool | None=None):
		self.config = settings() if None is config else config
		self.executable = Path(executable) if executable else dfh_resolve_headless_shell(self.config)
		self.__use_browser_slot = use_browser_slot
		self.__slot_ctx = None
		self.__temp_dir = None
		self.__proc = None
		self.endpoint = None
		self.browser_ws = None
		self.version = None
	# 2026-12-23 "Harden pytest narrowing guards and host browser slot scheduling": https://github.com/dmitry-ai/harness/issues/862
	# @used-by :meth:`Df.Harness.Research.BatchCollector.BatchCollector.__lazy_headless_fetch()`
	# @used-by :meth:`Df.Harness.Research.BatchCollector.BatchCollector.__run_browser_url()`
	# @used-by :meth:`Df.Harness.Text.Browser.HeadlessDomCollector.HeadlessDomCollector.__shell_ctx()`
	# @used-by :meth:`live.test_live_headless_shell.LiveHeadlessShellTests.test_03_live_headless_shell_read_only_cdp_expressions_contract()`
	# @used-by :meth:`test_df_harness_s11_wave2c_browser.DfHarnessS11Wave2CBrowserTests.test_cdp_session_headless_shell_and_dom_poller()`
	# @used-by :meth:`test_headless_user_agent.HeadlessUserAgentTests.test_03_headless_shell_and_mcp_args_propagate_user_agent_flag()`
	# @used-by :meth:`test_w1a_narrow_flags_and_browser_slot.W1aNarrowFlagsAndBrowserSlotTests.test_05_headless_shell_uses_normal_priority_skips_mocked_slot_and_releases_on_error()`
	# @uses :meth:`Df.Harness.TestRunner.ProcessTree.ProcessTree.normal_popen_kwargs()`
	# @uses :meth:`Df.Harness.TestRunner.WorkerSemaphore.WorkerSemaphore.browser_slot()`
	def __enter__(self):
		if not self.executable.is_file():
			raise FileNotFoundError(f'Configured chrome-headless-shell executable does not exist: {self.executable}')
		want_slot = (subprocess.Popen is _REAL_POPEN) if None is self.__use_browser_slot else bool(self.__use_browser_slot)
		if want_slot:
			self.__slot_ctx = WorkerSemaphore.browser_slot()
			self.__slot_ctx.__enter__()
		try:
			self.__temp_dir = tempfile.TemporaryDirectory(prefix='harness-chs-')
			udd = Path(self.__temp_dir.name)
			# 2026-12-14 "Adapt chrome-headless-shell to Stable 159 with User-Agent and Client Hints override": https://github.com/dmitry-ai/harness/issues/729
			ua_flag = UserAgentProfile.from_executable(self.executable, suffix=UserAgentProfile.config_suffix(self.config)).cli_flag()
			argv = [str(self.executable), '--headless', '--disable-gpu', '--no-first-run', '--no-default-browser-check', '--disable-background-networking', '--disable-sync', '--remote-debugging-port=0', f'--user-data-dir={udd}', ua_flag]
			self.__proc = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, **ProcessTree.normal_popen_kwargs())
			port = self.__wait_active_port(udd / 'DevToolsActivePort')
			self.endpoint = f'http://127.0.0.1:{port}'
			self.__wait_version()
		except Exception:
			self.close()
			raise
		return self
	# @used-by :meth:`Df.Harness.Text.Browser.HeadlessDomCollector.HeadlessDomCollector.__shell_ctx()`
	# @used-by :meth:`live.test_live_headless_shell.LiveHeadlessShellTests.test_03_live_headless_shell_read_only_cdp_expressions_contract()`
	# @used-by :meth:`test_headless_user_agent.HeadlessUserAgentTests.test_03_headless_shell_and_mcp_args_propagate_user_agent_flag()`
	# @used-by :meth:`test_w1a_narrow_flags_and_browser_slot.W1aNarrowFlagsAndBrowserSlotTests.test_05_headless_shell_uses_normal_priority_skips_mocked_slot_and_releases_on_error()`
	def __exit__(self, exc_type, exc, tb):
		self.close()
		return False
	# @used-by :meth:`HeadlessShell.close()`
	def __stop_process(self, proc) -> None:
		try:
			proc.terminate()
			proc.wait(timeout=3)
		except Exception:
			try:
				proc.kill()
				proc.wait(timeout=2)
			except Exception:
				pass
		if None is not proc.stderr:
			try:
				proc.stderr.close()
			except OSError:
				pass
	# @used-by :meth:`HeadlessShell.__enter__()`
	def __wait_active_port(self, active_file: Path) -> int:
		deadline, port = (time.time() + 10.0, None)
		while time.time() < deadline:
			if None is not self.__proc.poll():
				err = self.__proc.stderr.read().decode('utf-8', errors='replace').strip() if self.__proc.stderr else ''
				self.close()
				raise RuntimeError(f'chrome-headless-shell exited prematurely: {err}')
			if active_file.is_file():
				try:
					port, _ = dfh_read_active_port_file(active_file)
					break
				except (OSError, ValueError):
					pass
			time.sleep(0.05)
		if None is port:
			self.close()
			raise RuntimeError('Timed out waiting for chrome-headless-shell DevToolsActivePort')
		return port
	# @used-by :meth:`HeadlessShell.__enter__()`
	def __wait_version(self) -> None:
		ver_deadline = time.time() + 5.0
		while time.time() < ver_deadline:
			try:
				self.version = dfh_http_json(self.endpoint + '/json/version')
				self.browser_ws = dfh_checked_ws(self.version.get('webSocketDebuggerUrl'), self.endpoint)
				break
			except Exception:
				time.sleep(0.05)
		if not self.browser_ws:
			self.close()
			raise RuntimeError('chrome-headless-shell /json/version did not become ready')
	# 2026-12-23 "Harden pytest narrowing guards and host browser slot scheduling": https://github.com/dmitry-ai/harness/issues/862
	# @used-by :meth:`HeadlessShell.__enter__()`
	# @used-by :meth:`HeadlessShell.__exit__()`
	# @used-by :meth:`HeadlessShell.__wait_active_port()`
	# @used-by :meth:`HeadlessShell.__wait_version()`
	# @used-by :meth:`test_df_harness_s11_wave2c_browser.DfHarnessS11Wave2CBrowserTests.test_cdp_session_headless_shell_and_dom_poller()`
	def close(self):
		proc = self.__proc
		self.__proc = None
		if None is not proc:
			self.__stop_process(proc)
		temp_dir = self.__temp_dir
		self.__temp_dir = None
		if None is not temp_dir:
			try:
				temp_dir.cleanup()
			except OSError:
				pass
		slot_ctx = self.__slot_ctx
		self.__slot_ctx = None
		if None is not slot_ctx:
			slot_ctx.__exit__(None, None, None)
