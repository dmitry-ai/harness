# 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-14 "Implement multi-profile Chrome 139 MV3 User-Agent and Client Hints extension": https://github.com/dmitry-ai/harness/issues/730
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
ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
from Df.Harness.lib.browser import dfh_node_binary
from agent_tools.path_registry import load_registry
from agent_tools.runtime import settings
# 2026-12-14 "Relocate Chrome extensions to dmitrii-fediuk/Chrome and retire AI/harness/code junctions": https://github.com/dmitry-ai/harness/issues/739
# @used-by :meth:`ChromeUaExtensionTests._assert_bad_feed_preserves_cached()`
# @used-by :meth:`ChromeUaExtensionTests.test_02_manifest_and_static_rules_define_mv3_modify_headers_with_owner_suffix()`
# @used-by :meth:`ChromeUaExtensionTests.test_03_ua_config_js_builds_dynamic_rule_from_stable_feed_via_node()`
# @used-by :meth:`ChromeUaExtensionTests.test_04_live_chrome_139_loads_extension_from_unicode_path_and_syncs_http_and_js()`
# @used-by :meth:`ChromeUaExtensionTests.test_05_bad_feed_preserves_cached_version_and_dynamic_update_propagates_to_http_and_js()`
# @used-by :meth:`ChromeUaExtensionTests.test_06_standalone_manifest_key_http_matches_and_app_version_without_cli_ua()`
def _df_ext_dir() -> Path:
	return Path(load_registry(ROOT / 'paths.json').expand('${CHROME_EXT_DF_DIR}'))
# 2026-12-14 "Synchronize Chrome UA dynamic feed refresh in test_chrome_ua_extension": https://github.com/dmitry-ai/harness/issues/744
# @used-by :meth:`ChromeUaExtensionTests.test_04_live_chrome_139_loads_extension_from_unicode_path_and_syncs_http_and_js()`
# @used-by :meth:`ChromeUaExtensionTests.test_05_bad_feed_preserves_cached_version_and_dynamic_update_propagates_to_http_and_js()`
# @used-by :meth:`ChromeUaExtensionTests.test_06_standalone_manifest_key_http_matches_and_app_version_without_cli_ua()`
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
			# 2026-12-20 "Enable pytest-xdist worksteal runner by default with single-pass diff coverage": https://github.com/dmitry-ai/harness/issues/795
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
class ChromeUaExtensionTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_paths_and_runtime_point_to_chrome_extensions_repo_without_harness_code_junctions(self) -> None:
		paths_vars = json.loads((ROOT / 'paths.json').read_text(encoding='utf-8'))['variables']
		runtime_raw = json.loads((ROOT / 'runtime.json').read_text(encoding='utf-8'))
		expected_root = '${PROVISION_CODE}/Software/Google/Chrome/${ARTIFACTS_DIR_NAME}/${ARTIFACTS_OUT_DIR_NAME}/${DELIVERABLES_DIR_NAME}/${SOFTWARE_DIR_NAME}/𝐄'
		self.assertEqual(expected_root, paths_vars['CHROME_EXTENSIONS_DIR'])
		self.assertEqual('${CHROME_EXTENSIONS_DIR}/Df', paths_vars['CHROME_EXT_DF_DIR'])
		self.assertEqual('${CHROME_EXTENSIONS_DIR}/Harness', paths_vars['CHROME_EXT_HARNESS_DIR'])
		self.assertNotIn('HARNESS_BROWSER_EXT_STABLE_DIR', paths_vars)
		self.assertNotIn('HARNESS_UA_EXT_STABLE_DIR', paths_vars)
		ua_cfg = runtime_raw['text']['browser']['user_agent_extension']
		self.assertEqual('${CHROME_EXT_DF_DIR}', ua_cfg['extension_path'])
		self.assertNotIn('extension_stable_path', ua_cfg)
		prof_cfg = runtime_raw['text']['browser']['sessions']['chrome-default']['profile']
		self.assertEqual('${CHROME_EXT_HARNESS_DIR}', prof_cfg['extension_path'])
		self.assertNotIn('extension_stable_path', prof_cfg)
		self.assertFalse((ROOT / 'user_agent_extension').exists())
		self.assertFalse((ROOT / 'browser_extension').exists())
	# @used-by :mod:`unittest`
	def test_02_manifest_and_static_rules_define_mv3_modify_headers_with_owner_suffix(self) -> None:
		ext_dir = _df_ext_dir()
		if not ext_dir.is_dir():
			self.skipTest(f'Chrome Df extension dir unavailable: {ext_dir}')
		manifest = json.loads((ext_dir / 'manifest.json').read_text(encoding='utf-8'))
		self.assertEqual(3, manifest['manifest_version'])
		self.assertEqual('Df', manifest['name'])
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
		ext_dir = _df_ext_dir()
		node = dfh_node_binary(settings())
		if not node or not Path(node).is_file() or (not ext_dir.is_dir()):
			self.skipTest('Node runtime or Df extension unavailable')
		mod_url = (ext_dir / 'ua-config.js').resolve().as_uri()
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
	def test_04_live_chrome_139_loads_extension_from_unicode_path_and_syncs_http_and_js(self) -> None:
		ext_dir = _df_ext_dir()
		chrome = Path(r'C:\Users\dfedi\AppData\Local\Google\Chrome\Application\chrome.exe')
		if not chrome.is_file() or (not ext_dir.is_dir()):
			self.skipTest(f'Chrome binary or Df extension unavailable: {chrome}')
		body = b'<!doctype html><html><head><title>UA</title></head><body><pre id="out"></pre><script>document.getElementById("out").textContent=JSON.stringify({ua:navigator.userAgent,brands:navigator.userAgentData?navigator.userAgentData.brands:null});</script></body></html>'
		srv, port, captured = _start_ua_server(body)
		expected_ua = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36 (Dmitrii Fediuk)'
		try:
			with tempfile.TemporaryDirectory() as td:
				base = Path(td).resolve()
				ext_copy = base / 'Ⰿ' / '≻' / '♕' / '⛯' / '𝐄' / 'Df'
				shutil.copytree(ext_dir, ext_copy, ignore=shutil.ignore_patterns('_metadata'))
				udd = base / 'udd'
				cmd = [str(chrome), '--headless=new', '--no-first-run', '--no-default-browser-check', f'--user-data-dir={udd}', '--disable-features=ExtensionManifestV2Unsupported,ExtensionManifestV2Disabled,DisableLoadExtensionCommandLineSwitch', f'--load-extension={ext_copy}', '--dump-dom', f'http://127.0.0.1:{port}/live']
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
		ext_dir = _df_ext_dir()
		node = dfh_node_binary(settings())
		if node and Path(node).is_file() and ext_dir.is_dir():
			mod_url = (ext_dir / 'ua-config.js').resolve().as_uri()
			expr = f"import({json.dumps(mod_url)}).then(m=>{{console.log(JSON.stringify({{bad:m.parseStableVersion({{broken:true}}),kept:m.resolveVersion(null,'161.0.8300.5')}}));}})"
			res = subprocess.run([node, '--input-type=module', '-e', expr], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=15)
			self.assertEqual(0, res.returncode, res.stderr)
			parsed = json.loads(res.stdout.strip())
			self.assertIsNone(parsed['bad'])
			self.assertEqual('161.0.8300.5', parsed['kept'])
	# 2026-12-14 "Synchronize Chrome UA dynamic feed refresh in test_chrome_ua_extension": https://github.com/dmitry-ai/harness/issues/744
	# @used-by :mod:`unittest`
	def test_05_bad_feed_preserves_cached_version_and_dynamic_update_propagates_to_http_and_js(self) -> None:
		self._assert_bad_feed_preserves_cached()
		ext_dir = _df_ext_dir()
		chrome = Path(r'C:\Users\dfedi\AppData\Local\Google\Chrome\Application\chrome.exe')
		if not chrome.is_file() or (not ext_dir.is_dir()):
			self.skipTest(f'Chrome binary or Df extension unavailable: {chrome}')
		# 2026-12-20 "Enable pytest-xdist worksteal runner by default with single-pass diff coverage": https://github.com/dmitry-ai/harness/issues/795
		page = b'<!doctype html><html><head><title>UA</title></head><body><pre id="out"></pre><script>(async()=>{const end=Date.now()+8000;let waitFlush=false;while(Date.now()<end){try{const r=await fetch("/probe",{cache:"no-store"});const j=await r.json();if(j.ready&&(!j.checkJs||navigator.userAgent.includes("Chrome/162."))){waitFlush=!j.checkJs;break;}}catch(_){}await new Promise(ok=>setTimeout(ok,80));}if(waitFlush)await new Promise(ok=>setTimeout(ok,400));const hi=navigator.userAgentData?await navigator.userAgentData.getHighEntropyValues(["fullVersionList","uaFullVersion"]):null;document.getElementById("out").textContent=JSON.stringify({ua:navigator.userAgent,brands:navigator.userAgentData?navigator.userAgentData.brands:null,hi});})();</script></body></html>'
		hold_live = [True]
		srv, port, captured = _start_ua_server(page, b'{"channels":{"Stable":{"version":"162.0.8400.12"}}}', hold_live)
		expected_162 = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/162.0.0.0 Safari/537.36 (Dmitrii Fediuk)'
		try:
			with tempfile.TemporaryDirectory() as td:
				base = Path(td).resolve()
				ext_copy = base / 'Ⰿ' / '≻' / '♕' / '⛯' / '𝐄' / 'Df'
				shutil.copytree(ext_dir, ext_copy, ignore=shutil.ignore_patterns('_metadata'))
				(ext_copy / 'feed.json').write_text(json.dumps({'url': f'http://127.0.0.1:{port}/feed.json'}), encoding='utf-8')
				udd = base / 'udd'
				base_cmd = [str(chrome), '--headless=new', '--no-first-run', '--no-default-browser-check', f'--user-data-dir={udd}', '--disable-features=ExtensionManifestV2Unsupported,ExtensionManifestV2Disabled,DisableLoadExtensionCommandLineSwitch', f'--load-extension={ext_copy}', '--virtual-time-budget=8000', '--dump-dom', f'http://127.0.0.1:{port}/live']
				self.assertEqual(0, subprocess.run(base_cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=25).returncode)
				hold_live[0] = False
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
		ext_dir = _df_ext_dir()
		if not ext_dir.is_dir():
			self.skipTest(f'Chrome Df extension dir unavailable: {ext_dir}')
		manifest = json.loads((ext_dir / 'manifest.json').read_text(encoding='utf-8'))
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
				ext_copy = base / 'Ⰿ' / '≻' / '♕' / '⛯' / '𝐄' / 'Df'
				shutil.copytree(ext_dir, ext_copy, ignore=shutil.ignore_patterns('_metadata'))
				udd = base / 'udd'
				cmd = [str(chrome), '--headless=new', '--no-first-run', '--no-default-browser-check', f'--user-data-dir={udd}', '--disable-features=ExtensionManifestV2Unsupported,ExtensionManifestV2Disabled,DisableLoadExtensionCommandLineSwitch', f'--load-extension={ext_copy}', '--dump-dom', f'http://127.0.0.1:{port}/standalone']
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