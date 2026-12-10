# 2026-12-10 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-10 "Open authenticated tabs from a verified Default tab without M-2A": https://github.com/dmitry-ai/harness/issues/669
from __future__ import annotations
from copy import deepcopy
from itertools import chain, repeat
from pathlib import Path
from types import SimpleNamespace
from typing import override
from unittest import mock
import re
import sys
import tempfile
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from Df.Harness.Text.Browser.GuardedCdp import GuardedCdp
from test_explicit_chrome_profile import _FakeMultiProfileCdp
class _OpenerFakeCdp(_FakeMultiProfileCdp):
	# @used-by :meth:`OpenerTabCreationTests.setUp()`
	# @used-by :meth:`test_anchor_extension_junction.AnchorExtensionJunctionTests.test_05_guarded_capture_restores_the_stable_path_when_m2a_is_absent()`
	# @used-by :meth:`test_anchor_junction_diagnostics.AnchorJunctionDiagnosticsTests.setUp()`
	# @used-by :meth:`test_authenticated_batch_capture.AuthenticatedBatchCaptureTests.setUp()`
	# @used-by :meth:`test_tab_chain_completion.TabChainCompletionTests.setUp()`
	# @see :meth:`test_explicit_chrome_profile._FakeMultiProfileCdp.__init__()`
	@override
	def __init__(self) -> None:
		super().__init__(isolated=True)
		self.opened_by: list[str] = []
		self.open_duplicates = False
	# @used-by :meth:`_OpenerFakeCdp.call()`
	def __open(self, ws_url: str, params: dict) -> dict:
		opener = ws_url.rsplit('#session=sid-', 1)[-1]
		url = re.search(r"window\.open\(\"([^\"]+)\"", params['expression']).group(1)
		ctx = next((t['browserContextId'] for t in self.targets if t['id'] == opener))
		tid = f'opened-{len(self.targets)}'
		self.targets.append({'id': tid, 'targetId': tid, 'type': 'page', 'url': url, 'title': tid, 'browserContextId': ctx, 'webSocketDebuggerUrl': 'ws://127.0.0.1:9222/devtools/page/' + tid})
		if self.open_duplicates:
			self.targets.append({'id': tid + 'b', 'targetId': tid + 'b', 'type': 'page', 'url': url, 'title': tid, 'browserContextId': ctx, 'webSocketDebuggerUrl': 'ws://127.0.0.1:9222/devtools/page/' + tid + 'b'})
		self.opened_by.append(opener)
		return {'result': {'value': True}}
	# @used-by :meth:`_OpenerFakeCdp.call()`
	def __navigated(self, ws_url: str, params: dict) -> dict:
		tid = ws_url.rsplit('#session=sid-', 1)[-1]
		for t in self.targets:
			if t['id'] == tid:
				t['url'] = params['url']
		return {}
	# @used-by :meth:`test_anchor_extension_junction.AnchorExtensionJunctionTests.test_05_guarded_capture_restores_the_stable_path_when_m2a_is_absent()`
	# @used-by :meth:`test_authenticated_batch_capture._TicketCdp.call()`
	# @used-by :meth:`test_tab_chain_completion._UpworkOpenerCdp.call()`
	# @used-by unittest
	# @see :meth:`test_explicit_chrome_profile._FakeMultiProfileCdp.call()`
	@override
	def call(self, ws_url: str, method: str, params: dict) -> dict:
		if 'Page.getFrameTree' == method:
			r = {'frameTree': {'frame': {'id': 'frame-1'}}}
		elif 'Page.createIsolatedWorld' == method:
			r = {'executionContextId': 7}
		elif 'Page.navigate' == method:
			self.calls.append((ws_url, method, deepcopy(params)))
			r = self.__navigated(ws_url, params)
		elif 'Runtime.evaluate' == method and 'window.open' in params.get('expression', ''):
			self.calls.append((ws_url, method, deepcopy(params)))
			r = self.__open(ws_url, params)
		else:
			r = super().call(ws_url, method, params)
		return r
class OpenerTabCreationTests(unittest.TestCase):
	# @used-by :meth:`unittest.TestCase.setUp()`
	# @used-by :mod:`unittest`
	# @see :meth:`unittest.TestCase.setUp()`
	@override
	def setUp(self) -> None:
		self.temp = tempfile.TemporaryDirectory()
		self.addCleanup(self.temp.cleanup)
		self.root = Path(self.temp.name)
		self.browser = _OpenerFakeCdp()
		self.browser.user_data_dir = str(self.root)
		self.cfg = {'workspace_root': str(self.root), 'platforms': {'antigravity': {'browser': {'cdp_port': 9222}}}, 'text': {'browser': {'primary_session_id': 'chrome-default', 'sessions': {'chrome-default': {'surface': 'browser', 'endpoint': 'http://127.0.0.1:9222', 'profile': {'path': str(self.root), 'argument': '--user-data-dir', 'sentinel_origin': 'https://harness-profile.invalid', 'sentinel_cookie_name': '__harness_primary_profile'}, 'target_url_patterns': ['https://*', 'http://*'], 'allowed_operations': ['read', 'screenshot', 'create', 'navigate', 'write', 'close']}}}}}
	# @used-by :meth:`OpenerTabCreationTests.test_01_default_capture_uses_opener_tab_when_focus_refuses_and_m2a_is_absent()`
	# @used-by :meth:`OpenerTabCreationTests.test_02_default_without_http_tab_fails_closed()`
	# @used-by :meth:`OpenerTabCreationTests.test_03_failing_m2a_broker_falls_through_to_the_opener_tab()`
	# @used-by :meth:`OpenerTabCreationTests.test_04_uncorrelated_opened_tabs_are_closed_before_failing()`
	# @used-by :meth:`OpenerTabCreationTests.test_05_secondary_profile_never_uses_opener_tab()`
	def __guard(self, **spec) -> GuardedCdp:
		return GuardedCdp(self.root, {'session_id': 'chrome-default', **spec}, config=self.cfg, http_get=self.browser.get, cdp_call=self.browser.call)
	# @used-by :mod:`unittest`
	def test_01_default_capture_uses_opener_tab_when_focus_refuses_and_m2a_is_absent(self) -> None:
		self.browser.create_fail_once = True
		cap = self.__guard().capture_authenticated_dom('https://example.invalid/case/1')
		self.assertIn('Profile 4 DOM', cap['html'])
		self.assertEqual('default_opener_tab', cap['target_mode'])
		self.assertEqual(['tab-default'], self.browser.opened_by)
		evaluated = [p for _, m, p in self.browser.calls if 'Runtime.evaluate' == m and 'window.open' in p.get('expression', '')]
		self.assertEqual(1, len(evaluated))
		self.assertTrue(evaluated[0]['userGesture'])
		self.assertIn("'noopener'", evaluated[0]['expression'])
		self.assertEqual(7, evaluated[0]['contextId'])
		self.assertTrue(cap['closed_after_capture'])
		self.assertEqual(['tab-default', 'tab-prof4', 'tab-prof9'], [t['id'] for t in self.browser.targets])
		self.assertTrue(any(('Target.closeTarget' == m for _, m, _ in self.browser.calls)))
	# @used-by :mod:`unittest`
	def test_02_default_without_http_tab_fails_closed(self) -> None:
		self.browser.create_fail_once = True
		next((t for t in self.browser.targets if 'tab-default' == t['id']))['url'] = 'chrome://newtab/'
		with self.assertRaisesRegex(PermissionError, 'opener'):
			self.__guard().capture_authenticated_dom('https://example.invalid/case/2')
		self.assertEqual([], self.browser.opened_by)
	# @used-by :mod:`unittest`
	def test_03_failing_m2a_broker_falls_through_to_the_opener_tab(self) -> None:
		self.cfg['text']['browser']['sessions']['chrome-default']['profile']['extension_id'] = 'extanchorid'
		self.browser.targets.append({'id': 'ext-off', 'targetId': 'ext-off', 'type': 'background_page', 'url': 'chrome-extension://extanchorid/offscreen.html', 'title': 'ext', 'browserContextId': 'ctx-default', 'webSocketDebuggerUrl': 'ws://127.0.0.1:9222/devtools/page/ext-off'})
		self.browser.create_fail_once = True
		cap = self.__guard().capture_authenticated_dom('https://example.invalid/case/4')
		self.assertEqual('default_opener_tab', cap['target_mode'])
		self.assertEqual(['tab-default'], self.browser.opened_by)
	# @used-by :mod:`unittest`
	def test_04_uncorrelated_opened_tabs_are_closed_before_failing(self) -> None:
		self.browser.create_fail_once = True
		self.browser.open_duplicates = True
		clock = SimpleNamespace(time=chain([0, 0], repeat(100)).__next__, sleep=lambda _: None)
		with mock.patch('Df.Harness.Text.Browser.TabCreator.time', clock), self.assertRaises(RuntimeError):
			self.__guard().capture_authenticated_dom('https://example.invalid/case/5')
		self.assertEqual(['tab-default', 'tab-prof4', 'tab-prof9'], [t['id'] for t in self.browser.targets])
	# @used-by :mod:`unittest`
	def test_05_secondary_profile_never_uses_opener_tab(self) -> None:
		from Df.Harness.Text.Browser.AnchorStatusChecker import AnchorStatusChecker
		AnchorStatusChecker(session_id='chrome-default', chrome_profile='Profile 4', init_sentinel_tab='tab-prof4', config=self.cfg, http_get=self.browser.get, cdp_call=self.browser.call).check()
		self.browser.create_fail_once = True
		with self.assertRaises(PermissionError):
			self.__guard(chrome_profile='Profile 4').capture_authenticated_dom('https://example.invalid/case/3')
		self.assertEqual([], self.browser.opened_by)
	# @used-by :mod:`unittest`
	def test_06_default_opener_tab_passes_source_evaluator_and_rejects_secondary_profile(self) -> None:
		import json
		from Df.Harness.Research.BrowserCollector import BrowserCollector
		from Df.Harness.Text.SourceEvaluator import SourceEvaluator
		self.browser.create_fail_once = True
		url = 'https://example.invalid/captured'
		item = BrowserCollector(self.root, url, session_id='chrome-default', config=self.cfg, http_get=self.browser.get, cdp_call=self.browser.call).collect()
		self.assertEqual('default_opener_tab', item['target_mode'])
		obs_meta = json.loads((self.root / '\ua616/KB' / item['observation']).read_text(encoding='utf-8'))
		cand = f'Evidence at {url} confirms Profile 4 DOM.'
		spec = {'url': url, 'currency': 'current', 'currency_basis': 'live', 'cdp_identity': item['cdp_identity'], 'evidence': {'source': url, 'quote': 'Profile 4 DOM', 'locator': {'type': 'text', 'value': 'Profile 4 DOM'}, 'documentation': False, 'observation': item['observation'], 'source_sha256': obs_meta['body_sha256']}}
		self.assertEqual(url, SourceEvaluator(self.root, cand, spec).evaluate()['url'])
		self.assertFalse(SourceEvaluator._SourceEvaluator__dom_mode_auth({'session_id': 'chrome-default', 'target_mode': 'default_opener_tab', 'target_profile': {'chrome_profile': 'Profile 4', 'secondary_profile': True}}, {'request_scope': 'CDP-session:chrome-default', 'cdp_identity': 'id.json'}, {'session_id': 'chrome-default', 'chrome_profile': 'Default'}, 'id.json', 'sha'))
if '__main__' == __name__:
	unittest.main()
