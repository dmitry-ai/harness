# 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-14 "Add sanctioned Chrome unpacked extension installer command": https://github.com/dmitry-ai/harness/issues/746
from __future__ import annotations
from pathlib import Path
import json
import socket
import sys
import tempfile
import unittest
ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
from agent_tools.cli_registry import execute_registered
# 2026-12-23 "Isolate live browser tests into tests/live tier with runner priority control": https://github.com/dmitry-ai/harness/issues/863
class ChromeExtensionInstallerTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_paths_declares_chrome_exe_and_cli_registers_chrome_install_ext(self) -> None:
		raw = json.loads((ROOT / 'paths.json').read_text(encoding='utf-8'))
		self.assertEqual('${LOCALAPPDATA}/Google/Chrome/Application/chrome.exe', raw['variables']['CHROME_EXE'])
		self.assertEqual('${CHROME_EXE}', raw['tools']['chrome'])
		with tempfile.TemporaryDirectory() as td:
			udd = Path(td) / 'udd'
			(udd / 'Default').mkdir(parents=True)
			(udd / 'Profile 2').mkdir(parents=True)
			from Df.Harness.lib.cli_registry_handlers import dfh_exec_chrome_install_ext
			from types import SimpleNamespace
			args = SimpleNamespace(command='chrome-install-ext', check=True, user_data_dir=udd, chrome=None, profile=[], extension=[])
			handled, payload, code = execute_registered(args)
			self.assertEqual(payload['profiles'], dfh_exec_chrome_install_ext(args)['profiles'])
		self.assertTrue(handled)
		self.assertEqual(0, code)
		self.assertTrue(payload['valid'])
		self.assertEqual(['Default', 'Profile 2'], payload['profiles'])
	# @used-by :mod:`unittest`
	def test_02_discovers_user_profiles_and_builds_default_plan_harness_default_only_df_all(self) -> None:
		from Df.Harness.Text.Browser.ChromeExtensionInstaller import ChromeExtensionInstaller
		with tempfile.TemporaryDirectory() as td:
			udd = Path(td) / 'udd'
			for name in ('Default', 'Profile 10', 'Profile 2', 'Profile 5', 'Guest Profile', 'System Profile'):
				(udd / name).mkdir(parents=True)
			df_dir = Path(td) / 'Df'
			h_dir = Path(td) / 'Harness'
			df_dir.mkdir()
			h_dir.mkdir()
			installer = ChromeExtensionInstaller(user_data_dir=udd, df_extension_dir=df_dir, harness_extension_dir=h_dir)
			profiles = installer.discover_profiles()
			self.assertEqual(['Default', 'Profile 2', 'Profile 5', 'Profile 10'], profiles)
			plan = installer.build_plan()
			# 2026-12-24 "Install Harness extension with persisted profileDirectory across all Chrome profiles": https://github.com/dmitry-ai/harness/issues/901
			self.assertEqual([str(df_dir), str(h_dir)], plan['Default'])
			self.assertEqual([str(df_dir), str(h_dir)], plan['Profile 2'])
			self.assertEqual([str(df_dir), str(h_dir)], plan['Profile 5'])
			self.assertEqual([str(df_dir), str(h_dir)], plan['Profile 10'])
	# @used-by :mod:`unittest`
	def test_03_running_chrome_guard_refuses_without_mutating_user_data_dir(self) -> None:
		from Df.Harness.Text.Browser.ChromeExtensionInstaller import ChromeExtensionInstaller
		import ctypes
		from ctypes import wintypes
		with tempfile.TemporaryDirectory() as td:
			udd = Path(td) / 'udd'
			(udd / 'Default').mkdir(parents=True)
			srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
			srv.bind(('127.0.0.1', 0))
			srv.listen(1)
			port = srv.getsockname()[1]
			try:
				dap = udd / 'DevToolsActivePort'
				dap.write_text(f'{port}\n/devtools/browser/test\n', encoding='utf-8')
				res = ChromeExtensionInstaller(user_data_dir=udd).install(check=False)
				self.assertFalse(res['valid'])
				self.assertTrue(res['chrome_running'])
				self.assertTrue(dap.is_file())
			finally:
				srv.close()
			dap.unlink()
			lock = udd / 'lockfile'
			lock.write_text('pid', encoding='utf-8')
			k32 = ctypes.WinDLL('kernel32', use_last_error=True)
			k32.CreateFileW.argtypes = (wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE)
			k32.CreateFileW.restype = wintypes.HANDLE
			k32.CloseHandle.argtypes = (wintypes.HANDLE,)
			k32.CloseHandle.restype = wintypes.BOOL
			h = k32.CreateFileW(str(lock), 0xC0000000, 0, None, 3, 0, None)
			try:
				res_lock = ChromeExtensionInstaller(user_data_dir=udd).install(check=False)
				self.assertFalse(res_lock['valid'])
				self.assertTrue(res_lock['chrome_running'])
				self.assertTrue(lock.is_file())
			finally:
				k32.CloseHandle(h)
			self.assertFalse(ChromeExtensionInstaller(user_data_dir=udd).is_chrome_running())
if '__main__' == __name__:
	unittest.main()
