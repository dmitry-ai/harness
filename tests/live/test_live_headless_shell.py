# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Isolate live browser tests into tests/live tier with runner priority control": https://github.com/dmitry-ai/harness/issues/863
from __future__ import annotations
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import json
import sys
import tempfile
import threading
import time
import unittest
ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
from Df.Harness.Text.Browser.HeadlessDomCollector import HeadlessDomCollector
from agent_tools import upwork_extract
from agent_tools.research import collect_plan
from agent_tools.runtime import settings
from agent_tools.text_browser import CDPSession, ManagedHeadlessShell, READ_ONLY_CDP_EXPRESSIONS, resolve_headless_shell
# @used-by :meth:`LiveHeadlessShellTests.test_03_live_headless_shell_read_only_cdp_expressions_contract()`
def _poll_nuxt_page_state(case: unittest.TestCase, mux: CDPSession, page_sid: str) -> dict:
	deadline, page_state = (time.time() + 10.0, None)
	while time.time() < deadline:
		res = mux.send('Runtime.evaluate', {'expression': READ_ONLY_CDP_EXPRESSIONS['upwork_page_state'], 'throwOnSideEffect': True, 'returnByValue': True}, session_id=page_sid)
		case.assertIsNone(res.get('exceptionDetails'), res)
		val = res.get('result', {}).get('value')
		if isinstance(val, dict) and val.get('nuxt') and 'complete' == val.get('readyState'):
			page_state = val
			break
		time.sleep(0.1)
	case.assertIsNotNone(page_state)
	return page_state
# @used-by :meth:`LiveHeadlessShellTests.test_01_live_headless_shell_emits_modern_ua_sec_ch_ua_and_js_identity()`
# @used-by :meth:`LiveHeadlessShellTests.test_02_live_headless_shell_public_spa_dom_capture()`
# @used-by :meth:`LiveHeadlessShellTests.test_03_live_headless_shell_read_only_cdp_expressions_contract()`
def _serve_html(body: bytes) -> tuple[HTTPServer, int, list[dict[str, str]]]:
	captured: list[dict[str, str]] = []
	class Handler(BaseHTTPRequestHandler):
		# @used-by :func:`_serve_html()`
		def do_GET(self) -> None:
			captured.append({k.lower(): v for k, v in self.headers.items()})
			self.send_response(200)
			self.send_header('Content-Type', 'text/html; charset=utf-8')
			self.send_header('Content-Length', str(len(body)))
			self.end_headers()
			self.wfile.write(body)
		# @used-by :func:`_serve_html()`
		def log_message(self, *_args) -> None:
			return None
	srv = HTTPServer(('127.0.0.1', 0), Handler)
	threading.Thread(target=srv.serve_forever, daemon=True).start()
	return (srv, srv.server_address[1], captured)
class LiveHeadlessShellTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_live_headless_shell_emits_modern_ua_sec_ch_ua_and_js_identity(self) -> None:
		paths_raw = json.loads((ROOT / 'paths.json').read_text(encoding='utf-8'))
		runtime_raw = json.loads((ROOT / 'runtime.json').read_text(encoding='utf-8'))
		ver = paths_raw['variables']['CHROME_HEADLESS_VERSION']
		suffix = runtime_raw['text']['browser']['headless_shell']['user_agent_suffix']
		exe = Path(paths_raw['variables']['TOOLS_ROOT']) / 'chrome-headless-shell' / ver / 'chrome-headless-shell.exe'
		if not exe.is_file():
			self.skipTest(f'chrome-headless-shell not present: {exe}')
		cfg = settings()
		cfg['text']['browser']['headless_shell']['executable'] = str(exe)
		cfg['text']['browser']['headless_shell']['user_agent_suffix'] = suffix
		body = b'<!doctype html><html><head><title>UA</title></head><body><pre id="out"></pre><script>document.getElementById("out").textContent=JSON.stringify({ua:navigator.userAgent,brands:navigator.userAgentData?navigator.userAgentData.brands:null});</script></body></html>'
		srv, port, captured = _serve_html(body)
		try:
			with tempfile.TemporaryDirectory() as td:
				root = Path(td)
				(root / '\ua616/data').mkdir(parents=True)
				res = HeadlessDomCollector(root, f'http://127.0.0.1:{port}/ua-live', timeout=15, config=cfg).collect()
		finally:
			srv.shutdown()
			srv.server_close()
		self.assertTrue(captured)
		hdrs = captured[0]
		expected_ua = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36 (Dmitrii Fediuk)'
		self.assertEqual(expected_ua, hdrs.get('user-agent'))
		self.assertEqual('"Chromium";v="159", "Google Chrome";v="159", "Not;A=Brand";v="99"', hdrs.get('sec-ch-ua'))
		self.assertIn('Chrome/159.0.0.0', res['html'])
		self.assertIn('(Dmitrii Fediuk)', res['html'])
		self.assertNotIn('HeadlessChrome', res['html'])
	# @used-by :mod:`unittest`
	def test_02_live_headless_shell_public_spa_dom_capture(self) -> None:
		try:
			resolve_headless_shell()
		except FileNotFoundError:
			self.skipTest('chrome-headless-shell not installed on host')
		html = ('<!DOCTYPE html><html><head><title>SPA</title><style>' + ('body{}' * 1400) + '</style></head><body><noscript>Enable JavaScript</noscript><script>document.body.innerHTML="<h1>Headless Rendered</h1><p>Clean isolated public DOM capture.</p>";</script></body></html>').encode('utf-8')
		srv, port, _ = _serve_html(html)
		try:
			with tempfile.TemporaryDirectory() as td:
				root = Path(td).resolve()
				(root / '\ua616/KB/Evidence').mkdir(parents=True)
				(root / '\ua616/data').mkdir(parents=True)
				batch = collect_plan(root, {'requests': [{'url': f'http://127.0.0.1:{port}/spa', 'profile': 'html'}]}, browser='auto')
				self.assertTrue(batch['complete'], batch)
				item = batch['results'][0]
				self.assertEqual('dom', item['kind'])
				self.assertTrue(item.get('browser_fallback_from_http'))
				self.assertEqual('ephemeral_headless_context', item.get('target_mode'))
				self.assertGreater(item.get('word_count', 0), 0)
				saved_id = json.loads((root / '\ua616/KB' / item['cdp_identity']).read_text(encoding='utf-8'))
				self.assertEqual('verified', saved_id['profile']['status'])
				self.assertEqual('ephemeral_headless_shell', saved_id['profile']['mode'])
				self.assertIn('HeadlessChrome/', saved_id['browser'])
		finally:
			srv.shutdown()
			srv.server_close()
	# @used-by :mod:`unittest`
	def test_03_live_headless_shell_read_only_cdp_expressions_contract(self) -> None:
		try:
			resolve_headless_shell()
		except FileNotFoundError:
			self.skipTest('chrome-headless-shell not installed on host')
		nuxt_payload = json.dumps([{'vuex': 1}, {'jobDetails': 2}, {'job': 3, 'buyer': 6, 'workHistory': 7, 'openJobs': 8}, {'ciphertext': 4, 'title': 5, 'description': 5}, '~021234567890', 'Live Chromium Contract Job', {}, [], []])
		html = f'<!DOCTYPE html><html><head><title>Contract Page</title></head><body><h1>Contract Heading</h1><p>Body text for live throwOnSideEffect verification.</p><script id="__NUXT_DATA__" type="application/json">{nuxt_payload}</script></body></html>'.encode('utf-8')
		srv, port, _ = _serve_html(html)
		try:
			with ManagedHeadlessShell() as shell, CDPSession(shell.browser_ws) as mux:
				ctx_id = mux.send('Target.createBrowserContext', {})['browserContextId']
				target_id = mux.send('Target.createTarget', {'url': f'http://127.0.0.1:{port}/job', 'browserContextId': ctx_id})['targetId']
				page_sid = mux.attach_target(target_id)
				try:
					page_state = _poll_nuxt_page_state(self, mux, page_sid)
					self.assertEqual('Live Chromium Contract Job', upwork_extract.decode_page(page_state, '~021234567890')['job']['title'])
					self.assertEqual(('Contract Page', 'Contract Heading'), (page_state['title'], page_state['heading']))
					self.assertIn('live throwOnSideEffect verification', page_state['body'])
					for name, expr in READ_ONLY_CDP_EXPRESSIONS.items():
						res = mux.send('Runtime.evaluate', {'expression': expr, 'throwOnSideEffect': True, 'returnByValue': True}, session_id=page_sid)
						self.assertIsNone(res.get('exceptionDetails'), f'{name} failed under throwOnSideEffect=True: {res}')
						val = res.get('result', {}).get('value')
						if 'user_agent' == name:
							self.assertTrue(isinstance(val, str) and val.strip())
						else:
							self.assertIsInstance(val, dict, name)
							if 'html' in val:
								self.assertIn('Contract Heading', val['html'])
				finally:
					mux.detach_target(page_sid)
					mux.send('Target.disposeBrowserContext', {'browserContextId': ctx_id})
		finally:
			srv.shutdown()
			srv.server_close()
if '__main__' == __name__:
	unittest.main()
