# 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-14 "Implement multi-profile Chrome 139 MV3 User-Agent and Client Hints extension": https://github.com/dmitry-ai/harness/issues/730
from __future__ import annotations
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import json
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
from Df.Harness.Text.Browser.AnchorExtensionJunction import AnchorExtensionJunction
from Df.Harness.lib.browser import dfh_node_binary
from agent_tools.runtime import settings
# @used-by :meth:`ChromeUaExtensionTests.test_04_live_chrome_139_loads_extension_via_ascii_junction_and_syncs_http_and_js()`
# @used-by :meth:`ChromeUaExtensionTests.test_05_bad_feed_preserves_cached_version_and_dynamic_update_propagates_to_http_and_js()`
# @used-by :meth:`ChromeUaExtensionTests.test_06_standalone_manifest_key_http_matches_and_app_version_without_cli_ua()`
def _start_ua_server(page_html: bytes, feed_body: bytes=b'') -> tuple[HTTPServer, int, list[tuple[str, dict[str, str]]]]:
	captured: list[tuple[str, dict[str, str]]] = []
	class Handler(BaseHTTPRequestHandler):
		# @used-by :func:`_start_ua_server()`
		def do_GET(self) -> None:
			captured.append((self.path, {k.lower(): v for k, v in self.headers.items()}))
			is_feed = '/feed.json' == self.path and bool(feed_body)
			body = feed_body if is_feed else page_html
			self.send_response(200)
			self.send_header('Content-Type', 'application/json; charset=utf-8' if is_feed else 'text/html; charset=utf-8')
			self.send_header('Content-Length', str(len(body)))
			self.end_headers()
			self.wfile.write(body)
		# @used-by :func:`_start_ua_server()`
		def log_message(self, *_args) -> None:
			return None
	srv = HTTPServer(('127.0.0.1', 0), Handler)
	threading.Thread(target=srv.serve_forever, daemon=True).start()
	return (srv, srv.server_address[1], captured)
class ChromeUaExtensionTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_paths_and_runtime_register_ua_extension_and_ascii_junction(self) -> None:
		paths_raw = json.loads((ROOT / 'paths.json').read_text(encoding='utf-8'))
		runtime_raw = json.loads((ROOT / 'runtime.json').read_text(encoding='utf-8'))
		self.assertEqual('${HARNESS_CODE}/user_agent_extension', paths_raw['variables']['HARNESS_UA_EXT_DIR'])
		self.assertEqual('${HARNESS_ROOT}/code/user_agent_extension', paths_raw['variables']['HARNESS_UA_EXT_STABLE_DIR'])
		ua_cfg = runtime_raw['text']['browser']['user_agent_extension']
		self.assertEqual('${HARNESS_UA_EXT_DIR}', ua_cfg['extension_path'])
		self.assertEqual('${HARNESS_UA_EXT_STABLE_DIR}', ua_cfg['extension_stable_path'])
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			ext = base / 'target'
			ext.mkdir()
			stable = base / 'stable'
			cfg = {'text': {'browser': {'user_agent_extension': {'extension_path': str(ext), 'extension_stable_path': str(stable)}}}}
			j = AnchorExtensionJunction.from_user_agent_config(cfg)
			self.assertIsNotNone(j)
			self.assertEqual('created', j.ensure()['status'])
			self.assertEqual('ok', j.ensure(check=True)['status'])
	# @used-by :mod:`unittest`
	def test_02_manifest_and_static_rules_define_mv3_modify_headers_with_owner_suffix(self) -> None:
		ext_dir = ROOT / 'user_agent_extension'
		manifest = json.loads((ext_dir / 'manifest.json').read_text(encoding='utf-8'))
		self.assertEqual(3, manifest['manifest_version'])
		self.assertIn('declarativeNetRequest', manifest['permissions'])
		self.assertIn('alarms', manifest['permissions'])
		self.assertIn('storage', manifest['permissions'])
		self.assertEqual('MAIN', manifest['content_scripts'][0]['world'])
		self.assertEqual('document_start', manifest['content_scripts'][0]['run_at'])
		self.assertEqual(2, len(manifest['content_scripts']))
		self.assertEqual('ISOLATED', manifest['content_scripts'][1]['world'])
		self.assertEqual('document_start', manifest['content_scripts'][1]['run_at'])
		for cs in manifest['content_scripts']:
			self.assertIn('*://chromewebstore.google.com/*', cs['exclude_matches'])
			self.assertIn('*://clients2.google.com/*', cs['exclude_matches'])
			self.assertIn('*://update.googleapis.com/*', cs['exclude_matches'])
		gi = (ROOT / '.gitignore').read_text(encoding='utf-8').splitlines()
		self.assertIn('user_agent_extension/_metadata/', gi)
		rules = json.loads((ext_dir / 'rules.json').read_text(encoding='utf-8'))
		self.assertEqual(1, len(rules))
		hdrs = {h['header']: h for h in rules[0]['action']['requestHeaders']}
		self.assertEqual('set', hdrs['User-Agent']['operation'])
		self.assertIn('Chrome/159.0.0.0', hdrs['User-Agent']['value'])
		self.assertIn('(Dmitrii Fediuk)', hdrs['User-Agent']['value'])
		self.assertEqual('"Chromium";v="159", "Google Chrome";v="159", "Not;A=Brand";v="99"', hdrs['Sec-CH-UA']['value'])
		self.assertIn('159.0.8154.59', hdrs['Sec-CH-UA-Full-Version-List']['value'])
		self.assertIn('chromewebstore.google.com', rules[0]['condition']['excludedRequestDomains'])
	# @used-by :mod:`unittest`
	def test_03_ua_config_js_builds_dynamic_rule_from_stable_feed_via_node(self) -> None:
		node = dfh_node_binary(settings())
		if not node or not Path(node).is_file():
			self.skipTest('Node runtime unavailable')
		mod_url = (ROOT / 'user_agent_extension' / 'ua-config.js').resolve().as_uri()
		expr = f"import({json.dumps(mod_url)}).then(m=>{{const v=m.parseStableVersion({{channels:{{Stable:{{version:'162.0.8400.12'}}}}}});const r=m.buildDynamicRule(v,'(Dmitrii Fediuk)');console.log(JSON.stringify({{v,r}}));}})"
		proc = subprocess.run([node, '--input-type=module', '-e', expr], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=15)
		self.assertEqual(0, proc.returncode, proc.stderr)
		data = json.loads(proc.stdout.strip())
		self.assertEqual('162.0.8400.12', data['v'])
		self.assertEqual(100, data['r']['id'])
		self.assertEqual(2, data['r']['priority'])
		hdrs = {h['header']: h['value'] for h in data['r']['action']['requestHeaders']}
		self.assertEqual('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/162.0.0.0 Safari/537.36 (Dmitrii Fediuk)', hdrs['User-Agent'])
		self.assertEqual('"Chromium";v="162", "Google Chrome";v="162", "Not;A=Brand";v="99"', hdrs['Sec-CH-UA'])
		self.assertEqual('"Chromium";v="162.0.8400.12", "Google Chrome";v="162.0.8400.12", "Not;A=Brand";v="99.0.0.0"', hdrs['Sec-CH-UA-Full-Version-List'])
	# @used-by :mod:`unittest`
	def test_04_live_chrome_139_loads_extension_via_ascii_junction_and_syncs_http_and_js(self) -> None:
		chrome = Path(r'C:\Users\dfedi\AppData\Local\Google\Chrome\Application\chrome.exe')
		if not chrome.is_file():
			self.skipTest(f'Chrome binary unavailable: {chrome}')
		body = b'<!doctype html><html><head><title>UA</title></head><body><pre id="out"></pre><script>document.getElementById("out").textContent=JSON.stringify({ua:navigator.userAgent,brands:navigator.userAgentData?navigator.userAgentData.brands:null});</script></body></html>'
		srv, port, captured = _start_ua_server(body)
		expected_ua = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36 (Dmitrii Fediuk)'
		try:
			with tempfile.TemporaryDirectory() as td:
				base = Path(td).resolve()
				ext_copy = base / 'ext_copy'
				shutil.copytree(ROOT / 'user_agent_extension', ext_copy, ignore=shutil.ignore_patterns('_metadata'))
				j_path = base / 'ua_ext_ascii'
				AnchorExtensionJunction(j_path, ext_copy).ensure()
				udd = base / 'udd'
				cmd = [str(chrome), '--headless=new', '--no-first-run', '--no-default-browser-check', f'--user-data-dir={udd}', '--disable-features=ExtensionManifestV2Unsupported,ExtensionManifestV2Disabled,DisableLoadExtensionCommandLineSwitch', f'--load-extension={j_path}', f'--user-agent={expected_ua}', '--dump-dom', f'http://127.0.0.1:{port}/live']
				proc = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=20)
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
		self.assertIn('"Google Chrome","version":"159"', proc.stdout)
		self.assertNotIn('"version":"139"', proc.stdout)
		self.assertTrue(ext_copy_meta)
	# @used-by :meth:`ChromeUaExtensionTests.test_05_bad_feed_preserves_cached_version_and_dynamic_update_propagates_to_http_and_js()`
	def _assert_bad_feed_preserves_cached(self) -> None:
		node = dfh_node_binary(settings())
		if node and Path(node).is_file():
			mod_url = (ROOT / 'user_agent_extension' / 'ua-config.js').resolve().as_uri()
			expr = f"import({json.dumps(mod_url)}).then(m=>{{console.log(JSON.stringify({{bad:m.parseStableVersion({{broken:true}}),kept:m.resolveVersion(null,'161.0.8300.5')}}));}})"
			res = subprocess.run([node, '--input-type=module', '-e', expr], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=15)
			self.assertEqual(0, res.returncode, res.stderr)
			parsed = json.loads(res.stdout.strip())
			self.assertIsNone(parsed['bad'])
			self.assertEqual('161.0.8300.5', parsed['kept'])
	# @used-by :mod:`unittest`
	def test_05_bad_feed_preserves_cached_version_and_dynamic_update_propagates_to_http_and_js(self) -> None:
		self._assert_bad_feed_preserves_cached()
		chrome = Path(r'C:\Users\dfedi\AppData\Local\Google\Chrome\Application\chrome.exe')
		if not chrome.is_file():
			self.skipTest(f'Chrome binary unavailable: {chrome}')
		page = b'<!doctype html><html><head><title>UA</title></head><body><pre id="out"></pre><script>setTimeout(async()=>{const hi=navigator.userAgentData?await navigator.userAgentData.getHighEntropyValues(["fullVersionList","uaFullVersion"]):null;document.getElementById("out").textContent=JSON.stringify({ua:navigator.userAgent,brands:navigator.userAgentData?navigator.userAgentData.brands:null,hi});},400);</script></body></html>'
		srv, port, captured = _start_ua_server(page, b'{"channels":{"Stable":{"version":"162.0.8400.12"}}}')
		expected_159 = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36 (Dmitrii Fediuk)'
		expected_162 = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/162.0.0.0 Safari/537.36 (Dmitrii Fediuk)'
		try:
			with tempfile.TemporaryDirectory() as td:
				base = Path(td).resolve()
				ext_copy = base / 'ext_copy'
				shutil.copytree(ROOT / 'user_agent_extension', ext_copy, ignore=shutil.ignore_patterns('_metadata'))
				(ext_copy / 'feed.json').write_text(json.dumps({'url': f'http://127.0.0.1:{port}/feed.json'}), encoding='utf-8')
				j_path = base / 'ua_ext_ascii'
				AnchorExtensionJunction(j_path, ext_copy).ensure()
				udd = base / 'udd'
				base_cmd = [str(chrome), '--headless=new', '--no-first-run', '--no-default-browser-check', f'--user-data-dir={udd}', '--disable-features=ExtensionManifestV2Unsupported,ExtensionManifestV2Disabled,DisableLoadExtensionCommandLineSwitch', f'--load-extension={j_path}', f'--user-agent={expected_159}', '--virtual-time-budget=3000', '--dump-dom', f'http://127.0.0.1:{port}/live']
				self.assertEqual(0, subprocess.run(base_cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=25).returncode)
				if not any(('/feed.json' == p for p, _ in captured)):
					self.assertEqual(0, subprocess.run(base_cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=25).returncode)
				captured.clear()
				proc2 = subprocess.run(base_cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=25)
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
	# 2026-12-14 "Harden user_agent_extension for standalone unpacked installation without CLI flags": https://github.com/dmitry-ai/harness/issues/736
	# @used-by :mod:`unittest`
	def test_06_standalone_manifest_key_http_matches_and_app_version_without_cli_ua(self) -> None:
		manifest = json.loads((ROOT / 'user_agent_extension' / 'manifest.json').read_text(encoding='utf-8'))
		self.assertIsInstance(manifest.get('key'), str)
		self.assertGreater(len(manifest['key']), 100)
		for cs in manifest['content_scripts']:
			self.assertEqual(['http://*/*', 'https://*/*'], cs['matches'])
		chrome = Path(r'C:\Users\dfedi\AppData\Local\Google\Chrome\Application\chrome.exe')
		if not chrome.is_file():
			self.skipTest(f'Chrome binary unavailable: {chrome}')
		page = b'<!doctype html><html><head><title>UA</title></head><body><pre id="out"></pre><script>document.getElementById("out").textContent=JSON.stringify({ua:navigator.userAgent,app:navigator.appVersion,brands:navigator.userAgentData?navigator.userAgentData.brands:null});</script></body></html>'
		srv, port, captured = _start_ua_server(page)
		expected_ua = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36 (Dmitrii Fediuk)'
		try:
			with tempfile.TemporaryDirectory() as td:
				base = Path(td).resolve()
				ext_copy = base / 'ext_copy'
				shutil.copytree(ROOT / 'user_agent_extension', ext_copy, ignore=shutil.ignore_patterns('_metadata'))
				j_path = base / 'ua_ext_ascii'
				AnchorExtensionJunction(j_path, ext_copy).ensure()
				udd = base / 'udd'
				cmd = [str(chrome), '--headless=new', '--no-first-run', '--no-default-browser-check', f'--user-data-dir={udd}', '--disable-features=ExtensionManifestV2Unsupported,ExtensionManifestV2Disabled,DisableLoadExtensionCommandLineSwitch', f'--load-extension={j_path}', '--dump-dom', f'http://127.0.0.1:{port}/standalone']
				proc = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=20)
		finally:
			srv.shutdown()
			srv.server_close()
		self.assertEqual(0, proc.returncode, proc.stderr)
		self.assertEqual(expected_ua, captured[0][1].get('user-agent'))
		self.assertIn(expected_ua, proc.stdout)
		self.assertIn('5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36 (Dmitrii Fediuk)', proc.stdout)
		self.assertNotIn('139.0.0.0', proc.stdout)
if '__main__' == __name__:
	unittest.main()
