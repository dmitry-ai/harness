# 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-14 "Add sanctioned Chrome unpacked extension installer command": https://github.com/dmitry-ai/harness/issues/746
from __future__ import annotations
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import json
import socket
import subprocess
import sys
import tempfile
import threading
import unittest
ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
from agent_tools.cli_registry import execute_registered
from agent_tools.path_registry import load_registry
# @used-by :meth:`ChromeExtensionInstallerTests.test_04_live_chrome_139_installs_persists_without_flags_and_preserves_sessions()`
def _start_probe_server() -> tuple[HTTPServer, int, list[tuple[str, dict[str, str]]]]:
	captured: list[tuple[str, dict[str, str]]] = []
	body = b'<!doctype html><html><body><pre id="out"></pre><script>document.getElementById("out").textContent=navigator.userAgent;</script></body></html>'
	class Handler(BaseHTTPRequestHandler):
		# @used-by :func:`_start_probe_server()`
		def do_GET(self) -> None:
			captured.append((self.path, {k.lower(): v for k, v in self.headers.items()}))
			self.send_response(200)
			self.send_header('Content-Type', 'text/html; charset=utf-8')
			self.send_header('Content-Length', str(len(body)))
			self.end_headers()
			self.wfile.write(body)
		# @used-by :func:`_start_probe_server()`
		def log_message(self, *_args) -> None:
			return None
	srv = HTTPServer(('127.0.0.1', 0), Handler)
	threading.Thread(target=srv.serve_forever, daemon=True).start()
	return (srv, srv.server_address[1], captured)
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
			self.assertEqual([str(df_dir), str(h_dir)], plan['Default'])
			self.assertEqual([str(df_dir)], plan['Profile 2'])
			self.assertEqual([str(df_dir)], plan['Profile 5'])
			self.assertEqual([str(df_dir)], plan['Profile 10'])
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
	# @used-by :meth:`ChromeExtensionInstallerTests.test_04_live_chrome_139_installs_persists_without_flags_and_preserves_sessions()`
	def _assert_persisted(self, chrome: Path, udd: Path, port: int, captured: list[tuple[str, dict[str, str]]], expected_ua: str) -> None:
		sp_def = json.loads((udd / 'Default' / 'Secure Preferences').read_text(encoding='utf-8'))['extensions']['settings']
		sp_p2 = json.loads((udd / 'Profile 2' / 'Secure Preferences').read_text(encoding='utf-8'))['extensions']['settings']
		self.assertIn('ijadacmfoiadhndncikfnnpcmhkfdbhf', sp_def)
		self.assertEqual([], sp_def['ijadacmfoiadhndncikfnnpcmhkfdbhf'].get('disable_reasons') or [])
		self.assertNotIn('ijadacmfoiadhndncikfnnpcmhkfdbhf', sp_p2)
		for prof in ('Default', 'Profile 2'):
			captured.clear()
			cmd = [str(chrome), '--headless=new', '--no-first-run', '--no-default-browser-check', f'--user-data-dir={udd}', f'--profile-directory={prof}', '--dump-dom', f'http://127.0.0.1:{port}/persist']
			proc = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=25)
			self.assertEqual(0, proc.returncode, proc.stderr)
			self.assertTrue(captured, f'No HTTP request captured for {prof}')
			self.assertEqual(expected_ua, captured[0][1].get('user-agent'), f'Persist failed for {prof}')
			self.assertIn(expected_ua, proc.stdout, f'JS persist failed for {prof}')
	# @used-by :mod:`unittest`
	def test_04_live_chrome_139_installs_persists_without_flags_and_preserves_sessions(self) -> None:
		from Df.Harness.Text.Browser.ChromeExtensionInstaller import ChromeExtensionInstaller
		reg = load_registry(ROOT / 'paths.json')
		chrome = Path(reg.expand('${CHROME_EXE}'))
		df_dir = Path(reg.expand('${CHROME_EXT_DF_DIR}'))
		h_dir = Path(reg.expand('${CHROME_EXT_HARNESS_DIR}'))
		if not chrome.is_file() or (not df_dir.is_dir()) or (not h_dir.is_dir()):
			self.skipTest('Chrome binary or relocated extensions unavailable')
		expected_ua = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36 (Dmitrii Fediuk)'
		srv, port, captured = _start_probe_server()
		try:
			with tempfile.TemporaryDirectory() as td:
				udd = Path(td).resolve() / 'udd'
				s1 = udd / 'Default' / 'Sessions' / 'Session_123456'
				s2 = udd / 'Profile 2' / 'Sessions' / 'Session_654321'
				s1.parent.mkdir(parents=True)
				s2.parent.mkdir(parents=True)
				s1.write_bytes(b'SNSS-SENTINEL-DEFAULT')
				s2.write_bytes(b'SNSS-SENTINEL-PROFILE2')
				installer = ChromeExtensionInstaller(user_data_dir=udd, chrome_exe=chrome, df_extension_dir=df_dir, harness_extension_dir=h_dir)
				res = installer.install(check=False)
				self.assertTrue(res['valid'], res)
				self.assertEqual(['nmmeaikfjnlboclcmfeopfifnhcboakn', 'ijadacmfoiadhndncikfnnpcmhkfdbhf'], [item['extension_id'] for item in res['installed']['Default']])
				self.assertEqual(['nmmeaikfjnlboclcmfeopfifnhcboakn'], [item['extension_id'] for item in res['installed']['Profile 2']])
				self.assertTrue(installer.install(check=False)['valid'])
				self.assertEqual(b'SNSS-SENTINEL-DEFAULT', s1.read_bytes())
				self.assertEqual(b'SNSS-SENTINEL-PROFILE2', s2.read_bytes())
				self._assert_persisted(chrome, udd, port, captured, expected_ua)
		finally:
			srv.shutdown()
			srv.server_close()
if '__main__' == __name__:
	unittest.main()
