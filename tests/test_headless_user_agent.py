# 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-14 "Adapt chrome-headless-shell to Stable 159 with User-Agent and Client Hints override": https://github.com/dmitry-ai/harness/issues/729
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
import io
import json
import sys
import tempfile
import unittest
ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
from Df.Harness.Text.Browser.HeadlessDomCollector import HeadlessDomCollector
from Df.Harness.Text.Browser.HeadlessShell import HeadlessShell
from Df.Harness.lib.browser import dfh_headless_mcp_args
# 2026-12-23 "Isolate live browser tests into tests/live tier with runner priority control": https://github.com/dmitry-ai/harness/issues/863
class HeadlessUserAgentTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_paths_and_runtime_configure_stable_159_and_owner_suffix(self) -> None:
		paths_raw = json.loads((ROOT / 'paths.json').read_text(encoding='utf-8'))
		runtime_raw = json.loads((ROOT / 'runtime.json').read_text(encoding='utf-8'))
		self.assertEqual('159.0.8154.59', paths_raw['variables']['CHROME_HEADLESS_VERSION'])
		self.assertEqual('(Dmitrii Fediuk)', runtime_raw['text']['browser']['headless_shell']['user_agent_suffix'])
	# @used-by :mod:`unittest`
	def test_02_user_agent_profile_builds_coherent_ua_and_cdp_metadata(self) -> None:
		from Df.Harness.Text.Browser.UserAgentProfile import UserAgentProfile
		profile = UserAgentProfile.from_browser_version('HeadlessChrome/159.0.8154.59', suffix='(Dmitrii Fediuk)')
		self.assertEqual('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36 (Dmitrii Fediuk)', profile.user_agent)
		params = profile.cdp_override_params()
		self.assertEqual(profile.user_agent, params['userAgent'])
		self.assertEqual('Win32', params['platform'])
		meta = params['userAgentMetadata']
		self.assertEqual([{'brand': 'Chromium', 'version': '159'}, {'brand': 'Google Chrome', 'version': '159'}, {'brand': 'Not;A=Brand', 'version': '99'}], meta['brands'])
		self.assertEqual([{'brand': 'Chromium', 'version': '159.0.8154.59'}, {'brand': 'Google Chrome', 'version': '159.0.8154.59'}, {'brand': 'Not;A=Brand', 'version': '99.0.0.0'}], meta['fullVersionList'])
		self.assertEqual('Windows', meta['platform'])
		self.assertFalse(meta['mobile'])
		plain = UserAgentProfile.from_executable(Path('C:/tools/chrome-headless-shell/159.0.8154.59/chrome-headless-shell.exe'), suffix='')
		self.assertEqual('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36', plain.user_agent)
	# @used-by :mod:`unittest`
	def test_03_headless_shell_and_mcp_args_propagate_user_agent_flag(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			exe = Path(td) / '159.0.8154.59' / 'chrome-headless-shell.exe'
			exe.parent.mkdir(parents=True)
			exe.write_bytes(b'MZ')
			cfg = {'text': {'browser': {'headless_shell': {'executable': str(exe), 'user_agent_suffix': '(Dmitrii Fediuk)'}}}}
			expected_ua = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36 (Dmitrii Fediuk)'
			mcp_args = dfh_headless_mcp_args(cfg)
			self.assertIn(f'--chromeArg=--user-agent={expected_ua}', mcp_args)
			seen_argv: list[str] = []
			# @used-by :meth:`HeadlessUserAgentTests.test_03_headless_shell_and_mcp_args_propagate_user_agent_flag()`
			def fake_popen(argv, **_kw):
				seen_argv.extend(argv)
				udd = Path([a.split('=', 1)[1] for a in argv if a.startswith('--user-data-dir=')][0])
				(udd / 'DevToolsActivePort').write_text('9555\n/devtools/browser/b1\n', encoding='utf-8')
				return SimpleNamespace(poll=lambda: None, terminate=lambda: None, wait=lambda timeout=None: 0, stderr=io.BytesIO(b''))
			ver = {'Browser': 'HeadlessChrome/159.0.8154.59', 'webSocketDebuggerUrl': 'ws://127.0.0.1:9555/devtools/browser/b1'}
			with patch('Df.Harness.Text.Browser.HeadlessShell.subprocess.Popen', side_effect=fake_popen), patch('Df.Harness.Text.Browser.HeadlessShell.dfh_http_json', return_value=ver):
				with HeadlessShell(cfg):
					pass
			self.assertIn(f'--user-agent={expected_ua}', seen_argv)
	# @used-by :mod:`unittest`
	def test_04_headless_dom_collector_applies_cdp_override_before_navigation(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td)
			(root / 'ꘖ/data').mkdir(parents=True)
			exe = root / '159.0.8154.59' / 'chrome-headless-shell.exe'
			exe.parent.mkdir(parents=True)
			exe.write_bytes(b'MZ')
			cfg = {'workspace_root': str(root), 'text': {'browser': {'headless_shell': {'executable': str(exe), 'user_agent_suffix': '(Dmitrii Fediuk)'}}}}
			calls: list[tuple[str, dict]] = []
			dom_val = {'readyState': 'complete', 'url': 'https://example.com/p', 'html': '<html><body>OK</body></html>', 'title': 'OK'}
			# @used-by :meth:`HeadlessUserAgentTests.test_04_headless_dom_collector_applies_cdp_override_before_navigation()`
			def fake_send(method, params, **_kw):
				calls.append((method, dict(params)))
				table = {'Target.createBrowserContext': {'browserContextId': 'ctx1'}, 'Target.createTarget': {'targetId': 'th1'}, 'Runtime.evaluate': {'result': {'value': dom_val}}, 'Target.closeTarget': {'success': True}, 'Target.disposeBrowserContext': {}}
				return table.get(method, {})
			mux = MagicMock()
			mux.__enter__.return_value = mux
			mux.attach_target.return_value = 'sid1'
			mux.send.side_effect = fake_send
			shell = SimpleNamespace(executable=exe, endpoint='http://127.0.0.1:9555', browser_ws='ws://127.0.0.1:9555/devtools/browser/b1', version={'Browser': 'HeadlessChrome/159.0.8154.59'})
			with patch('Df.Harness.Text.Browser.HeadlessDomCollector.CdpSession', return_value=mux):
				HeadlessDomCollector(root, 'https://example.com/p', config=cfg, headless_shell=shell).collect()
			methods = [m for m, _ in calls]
			self.assertIn('Emulation.setUserAgentOverride', methods)
			self.assertIn('Page.navigate', methods)
			self.assertLess(methods.index('Emulation.setUserAgentOverride'), methods.index('Page.navigate'))
			create_params = dict(calls)['Target.createTarget']
			self.assertEqual('about:blank', create_params['url'])
			override_params = dict(calls)['Emulation.setUserAgentOverride']
			self.assertIn('(Dmitrii Fediuk)', override_params['userAgent'])
			self.assertEqual('159', override_params['userAgentMetadata']['brands'][0]['version'])
if '__main__' == __name__:
	unittest.main()
