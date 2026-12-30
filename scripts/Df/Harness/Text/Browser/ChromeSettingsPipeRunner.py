# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Add sanctioned Chrome profile settings sync command": https://github.com/dmitry-ai/harness/issues/882
from __future__ import annotations
from pathlib import Path
from Df.Harness.TestRunner.ProcessTree import ProcessTree
from Df.Harness.TestRunner.WorkerSemaphore import WorkerSemaphore
from Df.Harness.lib.browser import dfh_node_binary
import json
import os
import subprocess
class ChromeSettingsPipeRunner:
	DEFAULT_TIMEOUT = 45.0
	# 2026-12-30
	# "Extract ChromeSettingsPipeRunner inline Node.js blob into chrome_settings_pipe.mjs":
	# https://github.com/dmitry-ai/harness/issues/1375
	__PIPE_SCRIPT = (Path(__file__).resolve().parent / 'Js/chrome_settings_pipe.mjs').resolve()
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeSettingsSyncer.ChromeSettingsSyncer.__init__()`
	# @used-by tests/161–180/176.py::T176::t4
	def __init__(self, config: dict) -> None:
		self.__config = config
	# @used-by :meth:`ChromeSettingsPipeRunner.apply_profile()`
	# @used-by :meth:`ChromeSettingsPipeRunner.inspect_profile()`
	# @uses :meth:`Df.Harness.TestRunner.ProcessTree.ProcessTree.kill()`
	# @uses :meth:`Df.Harness.TestRunner.ProcessTree.ProcessTree.normal_popen_kwargs()`
	# @uses :meth:`Df.Harness.TestRunner.WorkerSemaphore.WorkerSemaphore.browser_slot()`
	def __execute(self, payload: dict, profile_name: str, timeout: float | None) -> dict:
		node = dfh_node_binary(self.__config)
		if not node:
			raise ValueError('Configure a Node runtime for Chrome pipe settings sync')
		eff_timeout = self.DEFAULT_TIMEOUT if None is timeout else float(timeout)
		env = {**os.environ, 'HARNESS_SETTINGS_SYNC_CFG': json.dumps({**payload, 'timeout': eff_timeout})}
		# 2026-12-30
		# "Extract ChromeSettingsPipeRunner inline Node.js blob into chrome_settings_pipe.mjs":
		# https://github.com/dmitry-ai/harness/issues/1375
		with WorkerSemaphore.browser_slot():
			proc = subprocess.Popen([node, str(self.__PIPE_SCRIPT)], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding='utf-8', env=env, **ProcessTree.normal_popen_kwargs())
			try:
				stdout, stderr = proc.communicate(timeout=eff_timeout + 10.0)
			finally:
				if None is proc.poll():
					ProcessTree(proc).kill()
		if 0 != proc.returncode:
			raise RuntimeError(f'Chrome pipe settings sync failed for {profile_name}: {(stderr or stdout).strip()}')
		return json.loads(stdout.strip())
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeSettingsSyncer.ChromeSettingsSyncer.__apply_and_verify()`
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeSettingsSyncer.ChromeSettingsSyncer.sync()`
	# @used-by tests/161–180/176.py::T176::t4
	def apply_profile(self, *, chrome_exe: Path, launch_args: list[str], profile_name: str, updates: dict, uninstall_exts: list[str], timeout: float | None=None) -> dict:
		return self.__execute({'args': launch_args, 'chrome': str(chrome_exe), 'mode': 'apply', 'uninstallExts': list(uninstall_exts), 'updates': dict(updates)}, profile_name, timeout)
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeSettingsSyncer.ChromeSettingsSyncer.__apply_and_verify()`
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeSettingsSyncer.ChromeSettingsSyncer.__sync_in_slot()`
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeSettingsSyncer.ChromeSettingsSyncer.sync()`
	def inspect_profile(self, *, chrome_exe: Path, launch_args: list[str], profile_name: str, include_extensions: bool, timeout: float | None=None) -> dict:
		return self.__execute({'args': launch_args, 'chrome': str(chrome_exe), 'includeExtensions': bool(include_extensions), 'mode': 'inspect'}, profile_name, timeout)