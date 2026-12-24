# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Resolve per-profile Harness extension anchors and enable secondary-profile M-2A tab brokering": https://github.com/dmitry-ai/harness/issues/894
from __future__ import annotations
from copy import deepcopy
from pathlib import Path
from typing import override
import json
import sys
import tempfile
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from Df.Harness.Text.Browser.GuardedCdp import GuardedCdp
from Df.Harness.Text.Browser.PreflightChecker import PreflightChecker
from Df.Harness.Upwork.JobExtractor import JobExtractor
EXT_ID = 'ijadacmfoiadhndncikfnnpcmhkfdbhf'
JOB_ID = '~021234567890'
NUXT = json.dumps([{'vuex': 1}, {'jobDetails': 2}, {'job': 3, 'buyer': 6, 'workHistory': 7, 'openJobs': 8}, {'ciphertext': 4, 'title': 5, 'description': 5}, JOB_ID, 'Profile 9 Job', {}, [], []])
class _MultiAnchorCdp:
	# @used-by :meth:`MultiProfileHarnessAnchorTests.setUp()`
	# @used-by :meth:`test_multiprofile_harness_installer.MultiProfileHarnessInstallerTests.setUp()`
	def __init__(self) -> None:
		self.calls: list[tuple[str, str, dict]] = []
		self.broker_calls: list[tuple[str, dict]] = []
		self.create_fail = False
		self.profile_by_anchor: dict[str, str | None] = {'off-def': 'Default', 'off-p9': 'Profile 9'}
		self.targets = [
			self.__page('tab-def', 'https://example.invalid/def', 'ctx-def'),
			self.__page('tab-p9', 'https://example.invalid/p9', 'ctx-p9'),
			self.__offscreen('off-def', 'ctx-def'),
			self.__offscreen('off-p9', 'ctx-p9'),
		]
	# @used-by :meth:`_MultiAnchorCdp.__init__()`
	@staticmethod
	def __offscreen(tid: str, ctx: str) -> dict:
		return {'id': tid, 'targetId': tid, 'type': 'background_page', 'url': f'chrome-extension://{EXT_ID}/offscreen.html', 'title': 'Offscreen', 'browserContextId': ctx, 'webSocketDebuggerUrl': f'ws://127.0.0.1:9222/devtools/page/{tid}'}
	# @used-by :meth:`_MultiAnchorCdp.__broker()`
	# @used-by :meth:`_MultiAnchorCdp.__init__()`
	# @used-by :meth:`_MultiAnchorCdp.call()`
	@staticmethod
	def __page(tid: str, url: str, ctx: str) -> dict:
		return {'id': tid, 'targetId': tid, 'type': 'page', 'url': url, 'title': tid, 'browserContextId': ctx, 'webSocketDebuggerUrl': f'ws://127.0.0.1:9222/devtools/page/{tid}'}
	# @used-by :meth:`_MultiAnchorCdp.__eval()`
	def __broker(self, tid: str, payload: dict) -> dict:
		self.broker_calls.append((tid, payload))
		action = payload.get('action')
		ctx = next((t['browserContextId'] for t in self.targets if tid == t['id']), None)
		if 'ping' == action:
			r = {'ok': True, 'extensionId': EXT_ID, 'offscreenPath': 'offscreen.html', 'profileDirectory': self.profile_by_anchor.get(tid)}
		elif 'setProfile' == action:
			self.profile_by_anchor[tid] = payload.get('profileDirectory')
			r = {'ok': True, 'extensionId': EXT_ID, 'offscreenPath': 'offscreen.html', 'profileDirectory': self.profile_by_anchor[tid]}
		elif 'createBackgroundTab' == action:
			new_id = f'broker-{ctx}-{len(self.targets)}'
			self.targets.append(self.__page(new_id, payload['url'], ctx))
			r = {'ok': True, 'tabId': 500 + len(self.targets), 'windowId': 20}
		elif 'removeTab' == action:
			self.targets = [t for t in self.targets if not str(t['id']).startswith(f'broker-{ctx}-')]
			r = {'ok': True, 'removed': True, 'tabId': payload.get('tabId')}
		else:
			r = {'ok': False, 'error': f'unsupported {action}'}
		return {'result': {'value': r}}
	# @used-by :meth:`_MultiAnchorCdp.call()`
	def __eval(self, ws_url: str, params: dict) -> dict:
		expr = str(params.get('expression') or '')
		tid = ws_url.rsplit('#session=sid-', 1)[-1] if '#session=sid-' in ws_url else ws_url.rsplit('/', 1)[-1]
		if '__harnessBroker(' in expr:
			raw = expr.split('__harnessBroker(', 1)[1].rsplit(')', 1)[0]
			r = self.__broker(tid, json.loads(raw))
		elif '#__NUXT_DATA__' in expr:
			r = {'result': {'value': {'nuxt': NUXT, 'title': 'Profile 9 Job', 'heading': 'Profile 9 Job', 'body': 'Body', 'readyState': 'complete'}}}
		else:
			r = {'result': {'value': {'url': 'https://example.invalid/captured-p9', 'html': '<html><body><h1>Profile 9 Broker DOM</h1></body></html>', 'title': 'P9', 'readyState': 'complete', 'textLen': 20}}}
		return r
	# @used-by unittest
	def call(self, ws_url: str, method: str, params: dict) -> dict:
		self.calls.append((ws_url, method, deepcopy(params)))
		if 'Browser.getBrowserCommandLine' == method:
			raise RuntimeError('No --enable-automation')
		if 'Target.getTargets' == method:
			r: dict = {'targetInfos': deepcopy(self.targets)}
		elif 'Target.attachToTarget' == method:
			r = {'sessionId': 'sid-' + params['targetId']}
		elif 'Target.createTarget' == method:
			if self.create_fail:
				raise RuntimeError('Cannot create target while another profile window is focused')
			tid = f'direct-{len(self.targets)}'
			self.targets.append(self.__page(tid, params['url'], params.get('browserContextId') or 'ctx-def'))
			r = {'targetId': tid}
		elif 'Target.closeTarget' == method:
			self.targets = [t for t in self.targets if t['id'] != params.get('targetId')]
			r = {'success': True}
		elif 'Page.navigate' == method:
			tid = ws_url.rsplit('#session=sid-', 1)[-1]
			for t in self.targets:
				if tid == t['id']:
					t['url'] = params['url']
			r = {'frameId': 'f1'}
		elif 'Runtime.evaluate' == method:
			r = self.__eval(ws_url, params)
		else:
			r = {}
		return r
	# @used-by unittest
	def get(self, url: str):
		if url.endswith('/json/version'):
			r = {'Browser': 'Chrome/139.0.7258.155', 'webSocketDebuggerUrl': 'ws://127.0.0.1:9222/devtools/browser/live'}
		elif url.endswith('/json/list'):
			r = deepcopy(self.targets)
		else:
			raise AssertionError(url)
		return r
class MultiProfileHarnessAnchorTests(unittest.TestCase):
	# @used-by :meth:`unittest.TestCase.setUp()`
	# @used-by :mod:`unittest`
	# @see :meth:`unittest.TestCase.setUp()`
	@override
	def setUp(self) -> None:
		self.temp = tempfile.TemporaryDirectory()
		self.addCleanup(self.temp.cleanup)
		self.root = Path(self.temp.name)
		self.browser = _MultiAnchorCdp()
		self.cfg = {'workspace_root': str(self.root), 'platforms': {'antigravity': {'browser': {'cdp_port': 9222}}}, 'text': {'browser': {'primary_session_id': 'chrome-default', 'sessions': {'chrome-default': {'surface': 'browser', 'endpoint': 'http://127.0.0.1:9222', 'profile': {'path': str(self.root), 'argument': '--user-data-dir', 'extension_id': EXT_ID, 'sentinel_origin': 'https://harness-profile.invalid', 'sentinel_cookie_name': '__harness_primary_profile'}, 'target_url_patterns': ['https://*', 'http://*'], 'allowed_operations': ['read', 'screenshot', 'create', 'navigate', 'write', 'close']}}}}}
	# @used-by :mod:`unittest`
	def test_01_preflight_resolves_default_and_secondary_via_m2a_without_sentinel_probing(self) -> None:
		rep = PreflightChecker({'session_id': 'chrome-default', 'chrome_profile': 'Profile 9'}, config=self.cfg, http_get=self.browser.get, cdp_call=self.browser.call, require_target=False).check()
		self.assertTrue(rep['valid'], rep)
		self.assertEqual('ctx-def', rep['profile']['browser_context_id'])
		self.assertEqual('off-def', rep['profile']['anchor_target_id'])
		self.assertEqual('M-2A:extension-offscreen-anchor', rep['profile']['evidence_method'])
		tp = rep['target_profile']
		self.assertEqual('Profile 9', tp['chrome_profile'])
		self.assertEqual('ctx-p9', tp['browser_context_id'])
		self.assertEqual('off-p9', tp['anchor_target_id'])
		self.assertEqual('M-2A:extension-offscreen-anchor', tp['evidence_method'])
		self.assertTrue(tp['secondary_profile'])
		methods = {m for _, m, _ in self.browser.calls}
		self.assertNotIn('Network.getCookies', methods)
		self.assertNotIn('Storage.getUsageAndQuota', methods)
	# @used-by :mod:`unittest`
	def test_02_guarded_cdp_uses_secondary_profile_own_m2a_broker_for_capture_and_create(self) -> None:
		self.browser.create_fail = True
		guard = GuardedCdp(self.root, {'session_id': 'chrome-default', 'chrome_profile': 'Profile 9'}, config=self.cfg, http_get=self.browser.get, cdp_call=self.browser.call)
		cap = guard.capture_authenticated_dom('https://example.invalid/p9-doc')
		self.assertEqual('m2a_extension_background_tab', cap['target_mode'])
		self.assertEqual('ctx-p9', cap['target_profile']['browser_context_id'])
		self.assertTrue(cap['closed_after_capture'])
		created_by = [tid for tid, p in self.browser.broker_calls if 'createBackgroundTab' == p.get('action')]
		removed_by = [tid for tid, p in self.browser.broker_calls if 'removeTab' == p.get('action')]
		self.assertEqual(['off-p9'], created_by)
		self.assertEqual(['off-p9'], removed_by)
		created = guard.create_target('https://example.invalid/p9-new', background=True)
		self.assertEqual('ctx-p9', created['target_profile']['browser_context_id'])
		self.assertEqual('ctx-p9', next((t['browserContextId'] for t in self.browser.targets if t['id'] == created['target_id'])))
	# @used-by :mod:`unittest`
	def test_03_job_extractor_uses_secondary_profile_own_m2a_broker_when_focus_refuses(self) -> None:
		self.browser.create_fail = True
		cap = JobExtractor(JOB_ID, cdp_port=9222, fetch_related=False, chrome_profile='Profile 9', config=self.cfg, http_get=self.browser.get, cdp_call=self.browser.call).extract()
		self.assertEqual('Profile 9', cap['source_tab']['chrome_profile'])
		self.assertEqual('ctx-p9', cap['source_tab']['browser_context_id'])
		self.assertTrue(cap['source_tab']['temporary'])
		created_by = [tid for tid, p in self.browser.broker_calls if 'createBackgroundTab' == p.get('action')]
		removed_by = [tid for tid, p in self.browser.broker_calls if 'removeTab' == p.get('action')]
		self.assertEqual(['off-p9'], created_by)
		self.assertEqual(['off-p9'], removed_by)
	# @used-by :mod:`unittest`
	def test_04_fail_closed_on_duplicate_unbound_and_non_default_single_anchor(self) -> None:
		self.browser.profile_by_anchor['off-p9'] = 'Default'
		dup = PreflightChecker({'session_id': 'chrome-default'}, config=self.cfg, http_get=self.browser.get, cdp_call=self.browser.call, require_target=False).check()
		self.assertFalse(dup['valid'])
		self.assertEqual('mismatch', dup['profile']['status'])
		self.browser.profile_by_anchor = {'off-def': None, 'off-p9': None}
		unb = PreflightChecker({'session_id': 'chrome-default'}, config=self.cfg, http_get=self.browser.get, cdp_call=self.browser.call, require_target=False).check()
		self.assertFalse(unb['valid'])
		self.assertEqual('mismatch', unb['profile']['status'])
		self.browser.targets = [t for t in self.browser.targets if 'off-def' != t['id']]
		self.browser.profile_by_anchor = {'off-p9': 'Profile 9'}
		non_def = PreflightChecker({'session_id': 'chrome-default'}, config=self.cfg, http_get=self.browser.get, cdp_call=self.browser.call, require_target=False).check()
		self.assertFalse(non_def['valid'])
		self.assertIsNone(non_def['profile'].get('browser_context_id'))
	# @used-by :mod:`unittest`
	def test_05_bind_profile_persists_canonical_name_and_rejects_invalid_names(self) -> None:
		from Df.Harness.Text.Browser.CdpSession import CdpSession
		from Df.Harness.Text.Browser.ExtensionAnchorResolver import ExtensionAnchorResolver
		with CdpSession('ws://127.0.0.1:9222/devtools/browser/live', self.cfg, cdp_call=self.browser.call) as mux:
			bound = ExtensionAnchorResolver.bind_profile(mux, 'off-p9', '  default  ')
			self.assertTrue(bound['ok'])
			self.assertEqual('Default', bound['profileDirectory'])
			self.assertEqual('Default', self.browser.profile_by_anchor['off-p9'])
			for bad in ('', '../x', 'a/b', 'C:x'):
				with self.assertRaises(ValueError):
					ExtensionAnchorResolver.bind_profile(mux, 'off-p9', bad)
if '__main__' == __name__:
	unittest.main()