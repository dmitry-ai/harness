# 2026-12-10 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-10 "Route every authenticated tab creation through the fallback chain": https://github.com/dmitry-ai/harness/issues/669
from __future__ import annotations
from copy import deepcopy
from pathlib import Path
from typing import override
import json
import sys
import tempfile
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from Df.Harness.Text.Browser.GuardedCdp import GuardedCdp
from Df.Harness.Upwork.JobExtractor import JobExtractor
from test_opener_tab_creation import _OpenerFakeCdp
JOB_ID = '~021234567890'
NUXT = json.dumps([{'vuex': 1}, {'jobDetails': 2}, {'job': 3, 'buyer': 6, 'workHistory': 7, 'openJobs': 8}, {'ciphertext': 4, 'title': 5, 'description': 5}, JOB_ID, 'Default Job', {}, [], []])
class _UpworkOpenerCdp(_OpenerFakeCdp):
	# @used-by unittest
	# @see :meth:`test_opener_tab_creation._OpenerFakeCdp.call()`
	@override
	def call(self, ws_url: str, method: str, params: dict) -> dict:
		if 'Runtime.evaluate' == method and '#__NUXT_DATA__' in params.get('expression', ''):
			r = {'result': {'value': {'nuxt': NUXT, 'title': 'Default Job', 'heading': 'Default Job', 'body': 'Body', 'readyState': 'complete'}}}
		else:
			r = super().call(ws_url, method, params)
		return r
class TabChainCompletionTests(unittest.TestCase):
	# @used-by :meth:`unittest.TestCase.setUp()`
	# @used-by :mod:`unittest`
	# @see :meth:`unittest.TestCase.setUp()`
	@override
	def setUp(self) -> None:
		self.temp = tempfile.TemporaryDirectory()
		self.addCleanup(self.temp.cleanup)
		self.root = Path(self.temp.name)
		self.browser = _UpworkOpenerCdp()
		self.browser.user_data_dir = str(self.root)
		self.cfg = {'workspace_root': str(self.root), 'platforms': {'antigravity': {'browser': {'cdp_port': 9222}}}, 'text': {'browser': {'primary_session_id': 'chrome-default', 'sessions': {'chrome-default': {'surface': 'browser', 'endpoint': 'http://127.0.0.1:9222', 'profile': {'path': str(self.root), 'argument': '--user-data-dir', 'sentinel_origin': 'https://harness-profile.invalid', 'sentinel_cookie_name': '__harness_primary_profile'}, 'target_url_patterns': ['https://*', 'http://*'], 'allowed_operations': ['read', 'screenshot', 'create', 'navigate', 'write', 'close']}}}}}
	# @used-by :meth:`TabChainCompletionTests.test_01_create_target_falls_back_to_the_opener_tab_without_m2a()`
	# @used-by :meth:`TabChainCompletionTests.test_02_a_new_window_request_is_still_refused()`
	def __guard(self) -> GuardedCdp:
		return GuardedCdp(self.root, {'session_id': 'chrome-default'}, config=deepcopy(self.cfg), http_get=self.browser.get, cdp_call=self.browser.call)
	# @used-by :mod:`unittest`
	def test_01_create_target_falls_back_to_the_opener_tab_without_m2a(self) -> None:
		self.browser.create_fail_once = True
		res = self.__guard().create_target('https://example.invalid/case/9', background=True, hidden=True)
		self.assertEqual('ctx-default', next((t for t in self.browser.targets if t['id'] == res['target_id']))['browserContextId'])
		self.assertEqual(['tab-default'], self.browser.opened_by)
	# @used-by :mod:`unittest`
	def test_02_a_new_window_request_is_still_refused(self) -> None:
		self.browser.create_fail_once = True
		with self.assertRaises(PermissionError):
			self.__guard().create_target('https://example.invalid/case/9')
		self.assertEqual([], self.browser.opened_by)
	# @used-by :mod:`unittest`
	def test_03_upwork_temp_tab_uses_the_opener_chain_and_is_closed(self) -> None:
		self.browser.create_fail_once = True
		cap = JobExtractor(JOB_ID, cdp_port=9222, fetch_related=False, config=deepcopy(self.cfg), http_get=self.browser.get, cdp_call=self.browser.call).extract()
		self.assertTrue(cap['source_tab']['temporary'])
		self.assertEqual(['tab-default'], self.browser.opened_by)
		self.assertEqual(['tab-default', 'tab-prof4', 'tab-prof9'], [t['id'] for t in self.browser.targets])
if '__main__' == __name__:
	unittest.main()
