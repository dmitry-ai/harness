# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Isolate live browser tests into tests/live tier with runner priority control": https://github.com/dmitry-ai/harness/issues/863
from __future__ import annotations
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import threading
import unittest
ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
from Df.Harness.TestRunner.ProcessTree import ProcessTree
from Df.Harness.TestRunner.WorkerSemaphore import WorkerSemaphore
from Df.Harness.Text.Browser.ChromeExtensionInstaller import ChromeExtensionInstaller
from agent_tools.path_registry import load_registry
# @used-by :meth:`LiveChromeExtensionInstallerTests.test_01_live_chrome_139_installs_persists_without_flags_and_preserves_sessions()`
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
class LiveChromeExtensionInstallerTests(unittest.TestCase):
	# @used-by :meth:`LiveChromeExtensionInstallerTests.test_01_live_chrome_139_installs_persists_without_flags_and_preserves_sessions()`
	def _assert_persisted(self, chrome: Path, udd: Path, port: int, captured: list[tuple[str, dict[str, str]]], expected_ua: str) -> None:
		sp_def = json.loads((udd / 'Default' / 'Secure Preferences').read_text(encoding='utf-8'))['extensions']['settings']
		sp_p2 = json.loads((udd / 'Profile 2' / 'Secure Preferences').read_text(encoding='utf-8'))['extensions']['settings']
		self.assertIn('ijadacmfoiadhndncikfnnpcmhkfdbhf', sp_def)
		self.assertEqual([], sp_def['ijadacmfoiadhndncikfnnpcmhkfdbhf'].get('disable_reasons') or [])
		self.assertNotIn('ijadacmfoiadhndncikfnnpcmhkfdbhf', sp_p2)
		for prof in ('Default', 'Profile 2'):
			captured.clear()
			cmd = [str(chrome), '--headless=new', '--no-first-run', '--no-default-browser-check', f'--user-data-dir={udd}', f'--profile-directory={prof}', '--dump-dom', f'http://127.0.0.1:{port}/persist']
			with WorkerSemaphore.browser_slot():
				proc = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=45, **ProcessTree.normal_popen_kwargs())
			self.assertEqual(0, proc.returncode, proc.stderr)
			self.assertTrue(captured, f'No HTTP request captured for {prof}')
			self.assertEqual(expected_ua, captured[0][1].get('user-agent'), f'Persist failed for {prof}')
			self.assertIn(expected_ua, proc.stdout, f'JS persist failed for {prof}')
	# @used-by :mod:`unittest`
	def test_01_live_chrome_139_installs_persists_without_flags_and_preserves_sessions(self) -> None:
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
