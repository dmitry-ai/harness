# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Harden pytest narrowing guards and host browser slot scheduling": https://github.com/dmitry-ai/harness/issues/862
from __future__ import annotations
from pathlib import Path
from Df.Harness.TestRunner.ProcessTree import ProcessTree
from Df.Harness.TestRunner.WorkerSemaphore import WorkerSemaphore
from Df.Harness.lib.browser import dfh_node_binary
import json
import os
import subprocess
class ChromePipeRunner:
	DEFAULT_TIMEOUT = 45.0
	# 2026-12-30
	# "Extract ChromePipeRunner inline Node.js blob into chrome_pipe_install.mjs":
	# https://github.com/dmitry-ai/harness/issues/1374
	__PIPE_SCRIPT = (Path(__file__).resolve().parent / 'Js/chrome_pipe_install.mjs').resolve()
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeExtensionInstaller.ChromeExtensionInstaller.__install_for_profile()`
	# @used-by tests/161–180/176.py::T176::t3
	def __init__(self, config: dict) -> None:
		self.__config = config
	# 2026-12-24 "Install Harness extension with persisted profileDirectory across all Chrome profiles": https://github.com/dmitry-ai/harness/issues/901
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeExtensionInstaller.ChromeExtensionInstaller.__install_for_profile()`
	# @used-by tests/161–180/176.py::T176::t3
	# @uses :meth:`Df.Harness.TestRunner.ProcessTree.ProcessTree.normal_popen_kwargs()`
	# @uses :meth:`Df.Harness.TestRunner.WorkerSemaphore.WorkerSemaphore.browser_slot()`
	def run(self, *, chrome_exe: Path, launch_args: list[str], profile_name: str, profile_dir: Path, ext_paths: list[str], harness_extension_id: str | None=None, timeout: float | None=None) -> list[dict[str, str]]:
		node = dfh_node_binary(self.__config)
		if not node:
			raise ValueError('Configure a Node runtime for Chrome pipe extension installation')
		eff_timeout = self.DEFAULT_TIMEOUT if None is timeout else float(timeout)
		payload = {'args': launch_args, 'chrome': str(chrome_exe), 'extensions': [str(Path(p).resolve()) for p in ext_paths], 'harnessExtensionId': str(harness_extension_id or ''), 'profileDir': str(profile_dir), 'profileName': str(profile_name), 'timeout': eff_timeout}
		env = {**os.environ, 'HARNESS_EXT_INSTALL_CFG': json.dumps(payload)}
		# 2026-12-30
		# "Extract ChromePipeRunner inline Node.js blob into chrome_pipe_install.mjs":
		# https://github.com/dmitry-ai/harness/issues/1374
		with WorkerSemaphore.browser_slot():
			proc = subprocess.run([node, str(self.__PIPE_SCRIPT)], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', timeout=eff_timeout + 10.0, env=env, **ProcessTree.normal_popen_kwargs())
		if 0 != proc.returncode:
			raise RuntimeError(f'Chrome pipe extension install failed for {profile_name}: {proc.stderr.strip() or proc.stdout.strip()}')
		return json.loads(proc.stdout.strip())
