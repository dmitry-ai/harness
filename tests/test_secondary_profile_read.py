# 2026-12-05 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from copy import deepcopy
from pathlib import Path
from typing import override
import json
import sys
import tempfile
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from agent_tools.text_browser import GuardedCDP
from agent_tools.upwork_extract import extract_upwork_job
GEMINI_URL = 'https://gemini.google.com/u/1/app/37167f7843f3ee58'
JOB_ID = '~021234567890'
JOB_URL = 'https://www.upwork.com/jobs/~021234567890'
NUXT = json.dumps([{'vuex': 1}, {'jobDetails': 2}, {'job': 3, 'buyer': 6, 'workHistory': 7, 'openJobs': 8}, {'ciphertext': 4, 'title': 5, 'description': 5}, JOB_ID, 'Secondary Profile Job', {}, [], []])
# 2026-12-05 "Implement read-only access to secondary-profile tabs with Default-only creation": https://github.com/dmitry-ai/harness/issues/539
class MultiProfileBrowser:
	# @used-by :meth:`SecondaryProfileReadTests.setUp()`
	def __init__(self):
		self.calls = []
		self.create_context = 'ctx-default'
		self.targets = [
			self.__page('tab-default', 'https://example.invalid/default', 'ctx-default'),
			self.__page('tab-prof4', GEMINI_URL, 'ctx-prof4'),
			self.__page('upwork-prof4', JOB_URL, 'ctx-prof4'),
		]
	# @used-by :meth:`MultiProfileBrowser.__create()`
	# @used-by :meth:`MultiProfileBrowser.__init__()`
	@staticmethod
	def __page(tid: str, url: str, ctx: str) -> dict:
		return {'id': tid, 'targetId': tid, 'type': 'page', 'url': url, 'title': tid, 'browserContextId': ctx, 'webSocketDebuggerUrl': 'ws://127.0.0.1:9222/devtools/page/' + tid}
	# @used-by :meth:`MultiProfileBrowser.call()`
	def __create(self, params: dict) -> dict:
		self.targets.append(self.__page('created', params['url'], self.create_context))
		return {'targetId': 'created'}
	# @used-by unittest
	def call(self, ws_url, method, params):
		self.calls.append((ws_url, method, deepcopy(params)))
		if 'Browser.getBrowserCommandLine' == method:
			raise RuntimeError('Command line not returned because --enable-automation not set.')
		handlers = {
			'Runtime.evaluate': lambda: {'result': {'value': {'nuxt': NUXT, 'title': 'Job', 'heading': 'Job', 'body': 'Body', 'readyState': 'complete', 'url': GEMINI_URL, 'html': '<html><body><h1>Gemini chat</h1></body></html>'}}},
			'Storage.getUsageAndQuota': lambda: {'usage': 1024 if ws_url.endswith('tab-default') else 0, 'quota': 100000},
			'Target.attachToTarget': lambda: {'sessionId': 'sid-' + params['targetId']},
			'Target.createTarget': lambda: self.__create(params),
			'Target.getTargets': lambda: {'targetInfos': deepcopy(self.targets)},
		}
		return handlers.get(method, lambda: {})()
	# @used-by unittest
	def get(self, url):
		if url.endswith('/json/version'):
			r = {'Browser': 'Chrome/139.0.7258.155', 'webSocketDebuggerUrl': 'ws://127.0.0.1:9222/devtools/browser/live'}
		elif url.endswith('/json/list'):
			r = deepcopy(self.targets)
		else:
			raise AssertionError(url)
		return r
# 2026-12-05 "Implement read-only access to secondary-profile tabs with Default-only creation": https://github.com/dmitry-ai/harness/issues/539
class SecondaryProfileReadTests(unittest.TestCase):
	# @used-by :meth:`unittest.TestCase.setUp()`
	# @used-by :mod:`unittest`
	# @see :meth:`unittest.TestCase.setUp()`
	@override
	def setUp(self):
		self.temp = tempfile.TemporaryDirectory()
		self.addCleanup(self.temp.cleanup)
		self.root = Path(self.temp.name)
		self.browser = MultiProfileBrowser()
		self.cfg = {'workspace_root': str(self.root), 'platforms': {'antigravity': {'browser': {'cdp_port': 9222}}}, 'text': {'browser': {'primary_session_id': 'chrome-default', 'sessions': {'chrome-default': {'surface': 'browser', 'endpoint': 'http://127.0.0.1:9222', 'profile': {'path': str(self.root), 'argument': '--user-data-dir', 'sentinel_origin': 'https://harness-profile.invalid', 'sentinel_cookie_name': '__harness_primary_profile'}, 'target_url_patterns': ['https://*', 'http://*'], 'allowed_operations': ['read', 'screenshot', 'create', 'navigate', 'write', 'close']}}}}}
	# @used-by :meth:`SecondaryProfileReadTests.test_capture_dom_identity_records_secondary_profile_context()`
	# @used-by :meth:`SecondaryProfileReadTests.test_created_target_landing_in_secondary_profile_is_refused()`
	# @used-by :meth:`SecondaryProfileReadTests.test_explicitly_selected_secondary_profile_tab_is_readable()`
	# @used-by :meth:`SecondaryProfileReadTests.test_secondary_profile_tab_rejects_mutation()`
	def __guard(self, target_id=None):
		spec = {'session_id': 'chrome-default', **({'target_id': target_id} if target_id else {})}
		return GuardedCDP(self.root, spec, config=self.cfg, http_get=self.browser.get, cdp_call=self.browser.call)
	# @used-by :mod:`unittest`
	def test_capture_dom_identity_records_secondary_profile_context(self):
		from agent_tools.research import capture_dom
		obs = capture_dom(self.root, GEMINI_URL, 'tab-prof4', session_id='chrome-default', config=self.cfg, guard=self.__guard('tab-prof4'))
		self.assertFalse(obs['error'])
		saved = json.loads((self.root / 'ꘖ/KB' / obs['cdp_identity']).read_text(encoding='utf-8'))
		self.assertEqual('ctx-default', saved['profile']['browser_context_id'])
		self.assertEqual({'browser_context_id': 'ctx-prof4', 'secondary_profile': True}, saved['target'])
	# @used-by :mod:`unittest`
	def test_created_target_landing_in_secondary_profile_is_refused(self):
		self.browser.create_context = 'ctx-prof4'
		with self.assertRaises(RuntimeError):
			self.__guard().create_target('https://example.invalid/new', background=True)
		created = [p for _, m, p in self.browser.calls if 'Target.createTarget' == m]
		self.assertEqual('ctx-default', created[0]['browserContextId'])
	# @used-by :mod:`unittest`
	def test_explicitly_selected_secondary_profile_tab_is_readable(self):
		guard = self.__guard('tab-prof4')
		report = guard.inspect()
		self.assertTrue(report['valid'])
		self.assertEqual('ctx-default', report['profile']['browser_context_id'])
		self.assertEqual('ctx-prof4', report['target']['browser_context_id'])
		self.assertTrue(report['target']['secondary_profile'])
		result = guard.call('Runtime.evaluate', {'expression': 'document.title', 'throwOnSideEffect': True, 'returnByValue': True})
		self.assertIn('result', result)
	# @used-by :mod:`unittest`
	def test_secondary_profile_tab_rejects_mutation(self):
		guard = self.__guard('tab-prof4')
		with self.assertRaises(PermissionError):
			guard.call('Page.navigate', {'url': 'https://example.invalid/elsewhere'})
		with self.assertRaises(PermissionError):
			guard.call('Target.closeTarget')
		self.assertNotIn('Page.navigate', {m for _, m, _ in self.browser.calls})
		self.assertNotIn('Target.closeTarget', {m for _, m, _ in self.browser.calls})
	# @used-by :mod:`unittest`
	def test_upwork_extract_keeps_refusing_secondary_profile_tab(self):
		with self.assertRaises(PermissionError):
			extract_upwork_job(JOB_ID, cdp_port=9222, fetch_related=True, tab_id='upwork-prof4', config=self.cfg, http_get=self.browser.get, cdp_call=self.browser.call)
		attached = {p.get('targetId') for _, m, p in self.browser.calls if 'Target.attachToTarget' == m}
		self.assertNotIn('upwork-prof4', attached)
		cookie_urls = [u for _, m, p in self.browser.calls if 'Network.getCookies' == m for u in p.get('urls', [])]
		self.assertEqual([], [u for u in cookie_urls if 'upwork.com' in u])
if '__main__' == __name__:
	unittest.main()
