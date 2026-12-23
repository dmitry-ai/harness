# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Isolate live browser tests into tests/live tier with runner priority control": https://github.com/dmitry-ai/harness/issues/863
from __future__ import annotations
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
from Df.Harness.TestRunner.ProcessTree import ProcessTree
from Df.Harness.TestRunner.WorkerSemaphore import WorkerSemaphore
from agent_tools.path_registry import load_registry
# @used-by :meth:`LiveChromeUaExtensionTests.test_01_live_chrome_loads_extension_from_unicode_path_and_syncs_http_js_and_app_version()`
# @used-by :meth:`LiveChromeUaExtensionTests.test_02_dynamic_feed_update_propagates_to_http_and_js()`
def _chrome_paths() -> tuple[Path, Path]:
	reg = load_registry(ROOT / 'paths.json')
	return (Path(reg.expand('${CHROME_EXE}')), Path(reg.expand('${CHROME_EXT_DF_DIR}')))
# @used-by :meth:`LiveChromeUaExtensionTests.test_01_live_chrome_loads_extension_from_unicode_path_and_syncs_http_js_and_app_version()`
# @used-by :meth:`LiveChromeUaExtensionTests.test_02_dynamic_feed_update_propagates_to_http_and_js()`
def _start_ua_server(page_html: bytes, feed_body: bytes=b'', hold_live: list[bool] | None=None) -> tuple[ThreadingHTTPServer, int, list[tuple[str, dict[str, str]]]]:
	captured: list[tuple[str, dict[str, str]]] = []
	feed_seen = [False]
	class Handler(BaseHTTPRequestHandler):
		# @used-by :func:`_start_ua_server()`
		def do_GET(self) -> None:
			captured.append((self.path, {k.lower(): v for k, v in self.headers.items()}))
			is_feed = '/feed.json' == self.path and bool(feed_body)
			is_probe = '/probe' == self.path
			if is_feed:
				feed_seen[0] = True
			elif hold_live and hold_live[0] and ('/live' == self.path):
				deadline = time.monotonic() + 5.0
				while not feed_seen[0] and deadline > time.monotonic():
					time.sleep(0.05)
			if is_probe:
				ready = 'Chrome/162.' in (self.headers.get('User-Agent') or '')
				body = json.dumps({'checkJs': not (hold_live and hold_live[0]), 'ready': ready}).encode('utf-8')
			else:
				body = feed_body if is_feed else page_html
			self.send_response(200)
			self.send_header('Content-Type', 'application/json; charset=utf-8' if is_feed or is_probe else 'text/html; charset=utf-8')
			self.send_header('Content-Length', str(len(body)))
			self.end_headers()
			self.wfile.write(body)
		# @used-by :func:`_start_ua_server()`
		def log_message(self, *_args) -> None:
			return None
	srv = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
	threading.Thread(target=srv.serve_forever, daemon=True).start()
	return (srv, srv.server_address[1], captured)
class LiveChromeUaExtensionTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_live_chrome_loads_extension_from_unicode_path_and_syncs_http_js_and_app_version(self) -> None:
		chrome, ext_dir = _chrome_paths()
		if not chrome.is_file() or (not ext_dir.is_dir()):
			self.skipTest(f'Chrome binary or Df extension unavailable: {chrome}')
		body = b'<!doctype html><html><head><title>UA</title></head><body><pre id="out"></pre><script>document.getElementById("out").textContent=JSON.stringify({ua:navigator.userAgent,app:navigator.appVersion,brands:navigator.userAgentData?navigator.userAgentData.brands:null});</script></body></html>'
		srv, port, captured = _start_ua_server(body)
		expected_ua = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36 (Dmitrii Fediuk)'
		try:
			with tempfile.TemporaryDirectory() as td:
				base = Path(td).resolve()
				ext_copy = base / '\u2c0f' / '\u227b' / '\u2655' / '\u26ef' / '\U0001d404' / 'Df'
				shutil.copytree(ext_dir, ext_copy, ignore=shutil.ignore_patterns('_metadata'))
				udd = base / 'udd'
				cmd = [str(chrome), '--headless=new', '--no-first-run', '--no-default-browser-check', f'--user-data-dir={udd}', '--disable-features=ExtensionManifestV2Unsupported,ExtensionManifestV2Disabled,DisableLoadExtensionCommandLineSwitch', f'--load-extension={ext_copy}', '--dump-dom', f'http://127.0.0.1:{port}/live']
				with WorkerSemaphore.browser_slot():
					proc = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=45, **ProcessTree.normal_popen_kwargs())
				ext_copy_meta = (ext_copy / '_metadata').exists()
		finally:
			srv.shutdown()
			srv.server_close()
		self.assertEqual(0, proc.returncode, proc.stderr)
		self.assertTrue(captured)
		hdrs = captured[0][1]
		self.assertEqual(expected_ua, hdrs.get('user-agent'))
		self.assertEqual('"Chromium";v="159", "Google Chrome";v="159", "Not;A=Brand";v="99"', hdrs.get('sec-ch-ua'))
		self.assertIn(expected_ua, proc.stdout)
		self.assertIn('5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36 (Dmitrii Fediuk)', proc.stdout)
		self.assertIn('"Google Chrome","version":"159"', proc.stdout)
		self.assertNotIn('"version":"139"', proc.stdout)
		self.assertNotIn('139.0.0.0', proc.stdout)
		self.assertTrue(ext_copy_meta)
	# @used-by :mod:`unittest`
	def test_02_dynamic_feed_update_propagates_to_http_and_js(self) -> None:
		chrome, ext_dir = _chrome_paths()
		if not chrome.is_file() or (not ext_dir.is_dir()):
			self.skipTest(f'Chrome binary or Df extension unavailable: {chrome}')
		page = b'<!doctype html><html><head><title>UA</title></head><body><pre id="out"></pre><script>(async()=>{const end=Date.now()+8000;let waitFlush=false;while(Date.now()<end){try{const r=await fetch("/probe",{cache:"no-store"});const j=await r.json();if(j.ready&&(!j.checkJs||navigator.userAgent.includes("Chrome/162."))){waitFlush=!j.checkJs;break;}}catch(_){}await new Promise(ok=>setTimeout(ok,80));}if(waitFlush)await new Promise(ok=>setTimeout(ok,400));const hi=navigator.userAgentData?await navigator.userAgentData.getHighEntropyValues(["fullVersionList","uaFullVersion"]):null;document.getElementById("out").textContent=JSON.stringify({ua:navigator.userAgent,brands:navigator.userAgentData?navigator.userAgentData.brands:null,hi});})();</script></body></html>'
		hold_live = [True]
		srv, port, captured = _start_ua_server(page, b'{"channels":{"Stable":{"version":"162.0.8400.12"}}}', hold_live)
		expected_162 = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/162.0.0.0 Safari/537.36 (Dmitrii Fediuk)'
		try:
			with tempfile.TemporaryDirectory() as td:
				base = Path(td).resolve()
				ext_copy = base / '\u2c0f' / '\u227b' / '\u2655' / '\u26ef' / '\U0001d404' / 'Df'
				shutil.copytree(ext_dir, ext_copy, ignore=shutil.ignore_patterns('_metadata'))
				(ext_copy / 'feed.json').write_text(json.dumps({'url': f'http://127.0.0.1:{port}/feed.json'}), encoding='utf-8')
				udd = base / 'udd'
				base_cmd = [str(chrome), '--headless=new', '--no-first-run', '--no-default-browser-check', f'--user-data-dir={udd}', '--disable-features=ExtensionManifestV2Unsupported,ExtensionManifestV2Disabled,DisableLoadExtensionCommandLineSwitch', f'--load-extension={ext_copy}', '--virtual-time-budget=8000', '--dump-dom', f'http://127.0.0.1:{port}/live']
				with WorkerSemaphore.browser_slot():
					self.assertEqual(0, subprocess.run(base_cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=45, **ProcessTree.normal_popen_kwargs()).returncode)
					hold_live[0] = False
					captured.clear()
					proc2 = subprocess.run(base_cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=45, **ProcessTree.normal_popen_kwargs())
		finally:
			srv.shutdown()
			srv.server_close()
		self.assertEqual(0, proc2.returncode, proc2.stderr)
		live_reqs = [h for p, h in captured if '/live' == p]
		self.assertTrue(live_reqs)
		self.assertEqual(expected_162, live_reqs[0].get('user-agent'))
		self.assertEqual('"Chromium";v="162", "Google Chrome";v="162", "Not;A=Brand";v="99"', live_reqs[0].get('sec-ch-ua'))
		self.assertIn(expected_162, proc2.stdout)
		self.assertIn('"Google Chrome","version":"162"', proc2.stdout)
		self.assertIn('"uaFullVersion":"162.0.8400.12"', proc2.stdout)
		self.assertNotIn('"version":"139"', proc2.stdout)
if '__main__' == __name__:
	unittest.main()
