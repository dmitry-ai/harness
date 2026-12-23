# 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-14 "Implement multi-profile Chrome 139 MV3 User-Agent and Client Hints extension": https://github.com/dmitry-ai/harness/issues/730
from __future__ import annotations
from pathlib import Path
import json
import subprocess
import sys
import unittest
ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
# 2026-12-23 "Isolate live browser tests into tests/live tier with runner priority control": https://github.com/dmitry-ai/harness/issues/863
from Df.Harness.TestRunner.ProcessTree import ProcessTree
from Df.Harness.lib.browser import dfh_node_binary
from agent_tools.path_registry import load_registry
from agent_tools.runtime import settings
# 2026-12-14 "Relocate Chrome extensions to dmitrii-fediuk/Chrome and retire AI/harness/code junctions": https://github.com/dmitry-ai/harness/issues/739
# @used-by :meth:`ChromeUaExtensionTests.test_02_manifest_and_static_rules_define_mv3_modify_headers_with_owner_suffix()`
# @used-by :meth:`ChromeUaExtensionTests.test_03_ua_config_js_builds_dynamic_rule_from_stable_feed_via_node()`
# @used-by :meth:`ChromeUaExtensionTests.test_04_bad_feed_preserves_cached_version_via_node()`
# @used-by :meth:`ChromeUaExtensionTests.test_05_standalone_manifest_key_and_http_matches()`
def _df_ext_dir() -> Path:
	return Path(load_registry(ROOT / 'paths.json').expand('${CHROME_EXT_DF_DIR}'))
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
		proc = subprocess.run([node, '--input-type=module', '-e', expr], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=15, **ProcessTree.normal_popen_kwargs())
		self.assertEqual(0, proc.returncode, proc.stderr)
		data = json.loads(proc.stdout.strip())
		self.assertEqual('162.0.8400.12', data['v'])
		self.assertEqual(100, data['r']['id'])
		self.assertEqual(2, data['r']['priority'])
		hdrs = {h['header']: h['value'] for h in data['r']['action']['requestHeaders']}
		self.assertEqual('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/162.0.0.0 Safari/537.36 (Dmitrii Fediuk)', hdrs['User-Agent'])
		self.assertEqual('"Chromium";v="162", "Google Chrome";v="162", "Not;A=Brand";v="99"', hdrs['Sec-CH-UA'])
		self.assertEqual('"Chromium";v="162.0.8400.12", "Google Chrome";v="162.0.8400.12", "Not;A=Brand";v="99.0.0.0"', hdrs['Sec-CH-UA-Full-Version-List'])
	# 2026-12-23 "Isolate live browser tests into tests/live tier with runner priority control": https://github.com/dmitry-ai/harness/issues/863
	# @used-by :mod:`unittest`
	def test_04_bad_feed_preserves_cached_version_via_node(self) -> None:
		ext_dir = _df_ext_dir()
		node = dfh_node_binary(settings())
		if not node or not Path(node).is_file() or (not ext_dir.is_dir()):
			self.skipTest('Node runtime or Df extension unavailable')
		mod_url = (ext_dir / 'ua-config.js').resolve().as_uri()
		expr = f"import({json.dumps(mod_url)}).then(m=>{{console.log(JSON.stringify({{bad:m.parseStableVersion({{broken:true}}),kept:m.resolveVersion(null,'161.0.8300.5')}}));}})"
		res = subprocess.run([node, '--input-type=module', '-e', expr], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=15, **ProcessTree.normal_popen_kwargs())
		self.assertEqual(0, res.returncode, res.stderr)
		parsed = json.loads(res.stdout.strip())
		self.assertIsNone(parsed['bad'])
		self.assertEqual('161.0.8300.5', parsed['kept'])
	# 2026-12-14 "Harden user_agent_extension for standalone unpacked installation without CLI flags": https://github.com/dmitry-ai/harness/issues/736
	# 2026-12-23 "Isolate live browser tests into tests/live tier with runner priority control": https://github.com/dmitry-ai/harness/issues/863
	# @used-by :mod:`unittest`
	def test_05_standalone_manifest_key_and_http_matches(self) -> None:
		ext_dir = _df_ext_dir()
		if not ext_dir.is_dir():
			self.skipTest(f'Chrome Df extension dir unavailable: {ext_dir}')
		manifest = json.loads((ext_dir / 'manifest.json').read_text(encoding='utf-8'))
		self.assertIsInstance(manifest.get('key'), str)
		self.assertGreater(len(manifest['key']), 100)
		for cs in manifest['content_scripts']:
			self.assertEqual(['http://*/*', 'https://*/*'], cs['matches'])
if '__main__' == __name__:
	unittest.main()