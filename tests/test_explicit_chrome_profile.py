# 2026-12-05 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-05 "Implement explicit Chrome profile resolution and context-isolated GuardedCdp": https://github.com/dmitry-ai/harness/issues/544
from __future__ import annotations
from copy import deepcopy
from pathlib import Path
from typing import override
import json
import sys
import tempfile
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from Df.Harness.Text.Browser.AnchorStatusChecker import AnchorStatusChecker
from Df.Harness.Text.Browser.GuardedCdp import GuardedCdp
from Df.Harness.Text.Browser.PreflightChecker import PreflightChecker
from Df.Harness.Upwork.CliRunner import CliRunner
class _FakeMultiProfileCdp:
	# @used-by :meth:`ExplicitChromeProfileTests.setUp()`
	# @used-by :meth:`test_opener_tab_creation._OpenerFakeCdp.__init__()`
	def __init__(self, *, isolated: bool=True) -> None:
		self.isolated = isolated
		self.calls: list[tuple[str, str, dict]] = []
		self.cookies_by_ctx: dict[str, dict[str, set[str]]] = {'ctx-default': {'https://harness-profile.invalid': {'__harness_primary_profile'}}}
		self.create_context_override: str | None = None
		self.create_fail_once = False
		self.targets = [
			self.__page('tab-default', 'https://example.invalid/default', 'ctx-default'),
			self.__page('tab-prof4', 'https://example.invalid/prof4', 'ctx-prof4'),
			self.__page('tab-prof9', 'https://example.invalid/prof9', 'ctx-prof9'),
		]
	# @used-by :meth:`_FakeMultiProfileCdp.__create()`
	# @used-by :meth:`_FakeMultiProfileCdp.__init__()`
	@staticmethod
	def __page(tid: str, url: str, ctx: str) -> dict:
		return {'id': tid, 'targetId': tid, 'type': 'page', 'url': url, 'title': tid, 'browserContextId': ctx, 'webSocketDebuggerUrl': 'ws://127.0.0.1:9222/devtools/page/' + tid}
	# @used-by :meth:`_FakeMultiProfileCdp.__get_cookies()`
	# @used-by :meth:`_FakeMultiProfileCdp.__set_cookie()`
	def __ctx_for_ws(self, ws_url: str) -> str | None:
		tid = ws_url.rsplit('/', 1)[-1]
		hit = next((t for t in self.targets if t['id'] == tid), None)
		return hit['browserContextId'] if None is not hit else None
	# @used-by :meth:`_FakeMultiProfileCdp.call()`
	def __create(self, params: dict) -> dict:
		if self.create_fail_once:
			self.create_fail_once = False
			raise RuntimeError('Cannot create target when another window is focused')
		ctx = self.create_context_override or params.get('browserContextId') or 'ctx-default'
		tid = f'created-{len(self.targets)}'
		self.targets.append(self.__page(tid, params['url'], ctx))
		return {'targetId': tid}
	# @used-by :meth:`_FakeMultiProfileCdp.call()`
	def __get_cookies(self, ws_url: str, params: dict) -> dict:
		ctx = self.__ctx_for_ws(ws_url) or ''
		out = []
		for u in params.get('urls') or ():
			origin = str(u).rstrip('/')
			for name in sorted(self.cookies_by_ctx.get(ctx, {}).get(origin, ())):
				out.append({'name': name, 'value': 'verified'})
		return {'cookies': out}
	# @used-by :meth:`_FakeMultiProfileCdp.call()`
	def __set_cookie(self, ws_url: str, params: dict) -> dict:
		ctx = self.__ctx_for_ws(ws_url) or ''
		origin = str(params.get('url') or '').rstrip('/')
		self.cookies_by_ctx.setdefault(ctx, {}).setdefault(origin, set()).add(str(params.get('name') or ''))
		return {'success': True}
	# @used-by :meth:`test_opener_tab_creation._OpenerFakeCdp.call()`
	# @used-by unittest
	def call(self, ws_url: str, method: str, params: dict) -> dict:
		self.calls.append((ws_url, method, deepcopy(params)))
		if 'Browser.getBrowserCommandLine' == method:
			if self.isolated:
				raise RuntimeError('No --enable-automation')
			r: dict = {'arguments': ['chrome.exe', '--user-data-dir=' + self.user_data_dir]}
		elif 'Target.getTargets' == method:
			r = {'targetInfos': deepcopy(self.targets)}
		elif 'Target.attachToTarget' == method:
			r = {'sessionId': 'sid-' + params['targetId']}
		elif 'Target.createTarget' == method:
			r = self.__create(params)
		elif 'Target.closeTarget' == method:
			self.targets = [t for t in self.targets if t['id'] != params.get('targetId')]
			r = {'success': True}
		elif 'Network.getCookies' == method:
			r = self.__get_cookies(ws_url, params)
		elif 'Network.setCookie' == method:
			r = self.__set_cookie(ws_url, params)
		elif 'Storage.getUsageAndQuota' == method:
			r = {'usage': 0, 'quota': 100000}
		elif 'Runtime.evaluate' == method:
			r = {'result': {'value': {'url': 'https://example.invalid/captured', 'html': '<html><body><h1>Profile 4 DOM</h1></body></html>', 'title': 'Profile 4', 'readyState': 'complete', 'textLen': 13}}}
		else:
			r = {}
		return r
	# @used-by :meth:`test_anchor_extension_junction.AnchorExtensionJunctionTests.test_05_guarded_capture_restores_the_stable_path_when_m2a_is_absent()`
	# @used-by unittest
	def get(self, url: str):
		if url.endswith('/json/version'):
			r = {'Browser': 'Chrome/140.0.0.0', 'webSocketDebuggerUrl': 'ws://127.0.0.1:9222/devtools/browser/live'}
		elif url.endswith('/json/list'):
			r = deepcopy(self.targets)
		else:
			raise AssertionError(url)
		return r
class ExplicitChromeProfileTests(unittest.TestCase):
	# @used-by :meth:`unittest.TestCase.setUp()`
	# @used-by :mod:`unittest`
	# @see :meth:`unittest.TestCase.setUp()`
	@override
	def setUp(self) -> None:
		self.temp = tempfile.TemporaryDirectory()
		self.addCleanup(self.temp.cleanup)
		self.root = Path(self.temp.name)
		self.browser = _FakeMultiProfileCdp(isolated=True)
		self.browser.user_data_dir = str(self.root)
		self.cfg = {'workspace_root': str(self.root), 'platforms': {'antigravity': {'browser': {'cdp_port': 9222}}}, 'text': {'browser': {'primary_session_id': 'chrome-default', 'sessions': {'chrome-default': {'surface': 'browser', 'endpoint': 'http://127.0.0.1:9222', 'profile': {'path': str(self.root), 'argument': '--user-data-dir', 'sentinel_origin': 'https://harness-profile.invalid', 'sentinel_cookie_name': '__harness_primary_profile'}, 'target_url_patterns': ['https://*', 'http://*'], 'allowed_operations': ['read', 'screenshot', 'create', 'navigate', 'write', 'close']}}}}}
	# @used-by :mod:`unittest`
	def test_01_selector_validation_and_collision_resistant_sentinel_coords(self) -> None:
		from Df.Harness.Text.Browser.ProfileTargetResolver import ProfileTargetResolver
		from Df.Harness.lib.browser import dfh_validate_profile_selector_args
		norm = dfh_validate_profile_selector_args(chrome_profile='  default ', profile_directory='Default')
		self.assertEqual('Default', norm['chrome_profile'])
		for bad_kw in ({'chrome_profile': ''}, {'chrome_profile': 123}, {'browser_context_id': '  '}, {'allow_secondary_profile': 'yes'}, {'allow_target_mutation': 1}, {'chrome_profile': 'Default', 'profile_directory': 'Profile 4'}, {'chrome_profile': 'default', 'allow_secondary_profile': True}, {'chrome_profile': 'Profile 4', 'context': {'chrome_profile': 'Profile 9'}}, {'context': {'chrome_profile': 'Profile 4'}}, {'context': {'browser_context_id': 'ctx-prof4'}}):
			with self.assertRaises(ValueError):
				dfh_validate_profile_selector_args(**bad_kw)
		o1, c1 = ProfileTargetResolver.sentinel_coords('Profile 4')
		o2, c2 = ProfileTargetResolver.sentinel_coords('Profile-4')
		self.assertNotEqual(o1, o2)
		self.assertNotEqual(c1, c2)
	# @used-by :mod:`unittest`
	def test_02_non_circular_anchor_bootstrap_and_explicit_profile_resolution(self) -> None:
		with self.assertRaises(PermissionError):
			AnchorStatusChecker(session_id='chrome-default', chrome_profile='Profile 4', init_sentinel_tab='tab-default', config=self.cfg, http_get=self.browser.get, cdp_call=self.browser.call).check()
		boot = AnchorStatusChecker(session_id='chrome-default', chrome_profile='Profile 4', init_sentinel_tab='tab-prof4', config=self.cfg, http_get=self.browser.get, cdp_call=self.browser.call).check()
		self.assertTrue(boot['valid'])
		self.assertTrue(boot['sentinel_initialized'])
		self.assertEqual('Profile 4', boot['target_profile']['chrome_profile'])
		self.assertEqual('ctx-prof4', boot['target_profile']['browser_context_id'])
		self.assertTrue(boot['target_profile']['secondary_profile'])
		rep_ok = PreflightChecker({'session_id': 'chrome-default', 'chrome_profile': 'Profile 4', 'target_id': 'tab-prof4'}, config=self.cfg, http_get=self.browser.get, cdp_call=self.browser.call).check()
		self.assertTrue(rep_ok['valid'])
		self.assertEqual('ctx-prof4', rep_ok['target']['browser_context_id'])
		rep_bad = PreflightChecker({'session_id': 'chrome-default', 'chrome_profile': 'Profile 4', 'target_id': 'tab-default'}, config=self.cfg, http_get=self.browser.get, cdp_call=self.browser.call).check()
		self.assertFalse(rep_bad['valid'])
		rep_exp_def = PreflightChecker({'session_id': 'chrome-default', 'chrome_profile': 'Default', 'target_id': 'tab-prof4'}, config=self.cfg, http_get=self.browser.get, cdp_call=self.browser.call).check()
		self.assertFalse(rep_exp_def['valid'])
	# @used-by :mod:`unittest`
	def test_03_cmdline_only_session_retains_verified_status_with_selector(self) -> None:
		cfg_cmd = deepcopy(self.cfg)
		cfg_cmd['text']['browser']['sessions']['chrome-default']['profile'].pop('sentinel_origin', None)
		cfg_cmd['text']['browser']['sessions']['chrome-default']['profile'].pop('sentinel_cookie_name', None)
		self.browser.isolated = False
		rep = PreflightChecker({'session_id': 'chrome-default', 'browser_context_id': 'ctx-prof4', 'target_id': 'tab-prof4'}, config=cfg_cmd, http_get=self.browser.get, cdp_call=self.browser.call).check()
		self.assertTrue(rep['valid'])
		self.assertEqual('verified', rep['profile']['status'])
		self.assertEqual('ctx-prof4', rep['target_profile']['browser_context_id'])
		self.assertIsNone(rep['target_profile']['secondary_profile'])
		self.assertIsNone(rep['target']['secondary_profile'])
	# @used-by :mod:`unittest`
	def test_04_guarded_cdp_secondary_create_capture_and_post_creation_mismatch_close(self) -> None:
		AnchorStatusChecker(session_id='chrome-default', chrome_profile='Profile 4', init_sentinel_tab='tab-prof4', config=self.cfg, http_get=self.browser.get, cdp_call=self.browser.call).check()
		guard = GuardedCdp(self.root, {'session_id': 'chrome-default', 'chrome_profile': 'Profile 4'}, config=self.cfg, http_get=self.browser.get, cdp_call=self.browser.call)
		cap = guard.capture_authenticated_dom('https://example.invalid/p4')
		self.assertEqual('ctx-prof4', cap['target_profile']['browser_context_id'])
		saved = json.loads((self.root / '\ua616/KB' / cap['cdp_identity']).read_text(encoding='utf-8'))
		self.assertEqual('Profile 4', saved['target_profile']['chrome_profile'])
		self.browser.create_context_override = 'ctx-default'
		with self.assertRaises(PermissionError):
			guard.capture_authenticated_dom('https://example.invalid/misrouted')
		self.assertTrue(any(('Target.closeTarget' == m for _, m, _ in self.browser.calls)))
		self.browser.create_context_override = None
		created = guard.create_target('https://example.invalid/new-p4', background=True)
		guard.select_owned(created['target_id'])
		self.assertIn('result', guard.call('Runtime.evaluate', {'expression': '1', 'throwOnSideEffect': True}))
	# @used-by :mod:`unittest`
	def test_05_allow_target_mutation_boundaries_and_ownership_drift_precedence(self) -> None:
		AnchorStatusChecker(session_id='chrome-default', chrome_profile='Profile 4', init_sentinel_tab='tab-prof4', config=self.cfg, http_get=self.browser.get, cdp_call=self.browser.call).check()
		unflagged_mut = GuardedCdp(self.root, {'session_id': 'chrome-default', 'target_id': 'tab-prof4', 'allow_target_mutation': True}, config=self.cfg, http_get=self.browser.get, cdp_call=self.browser.call)
		with self.assertRaises(PermissionError):
			unflagged_mut.call('Page.navigate', {'url': 'https://example.invalid/x'})
		explicit_mut = GuardedCdp(self.root, {'session_id': 'chrome-default', 'chrome_profile': 'Profile 4', 'target_id': 'tab-prof4', 'allow_target_mutation': True}, config=self.cfg, http_get=self.browser.get, cdp_call=self.browser.call)
		self.assertEqual({}, explicit_mut.call('Page.navigate', {'url': 'https://example.invalid/next'}))
		owned_mut = GuardedCdp(self.root, {'session_id': 'chrome-default', 'chrome_profile': 'Profile 4', 'allow_target_mutation': True}, config=self.cfg, http_get=self.browser.get, cdp_call=self.browser.call)
		ct = owned_mut.create_target('https://example.invalid/owned', background=True)
		owned_mut.select_owned(ct['target_id'])
		next((t for t in self.browser.targets if t['id'] == ct['target_id']))['url'] = 'https://example.invalid/drifted'
		with self.assertRaisesRegex(PermissionError, 'Owned target changed'):
			owned_mut.call('Page.navigate', {'url': 'https://example.invalid/after-drift'})
	# @used-by :mod:`unittest`
	def test_06_browser_anchor_cli_accepts_chrome_profile_flag(self) -> None:
		from agent_tools.text_browser import browser_anchor_status
		parser = CliRunner._CliRunner__build_parser(self.cfg, self.root, 'test')
		parsed = parser.parse_args(['browser-anchor', '--chrome-profile', 'Profile 4', '--init-sentinel-tab', 'tab-prof4'])
		self.assertEqual('Profile 4', parsed.chrome_profile)
		self.assertEqual('tab-prof4', parsed.init_sentinel_tab)
		res = browser_anchor_status(session_id='chrome-default', chrome_profile='Profile 4', init_sentinel_tab='tab-prof4', config=self.cfg, http_get=self.browser.get, cdp_call=self.browser.call)
		self.assertTrue(res['valid'])
		self.assertEqual('Profile 4', res['target_profile']['chrome_profile'])
	# @used-by :mod:`unittest`
	def test_07_allow_secondary_profile_inventory_and_m2a_isolation(self) -> None:
		rep_allow = PreflightChecker({'session_id': 'chrome-default', 'target_id': 'tab-prof4', 'allow_secondary_profile': True}, config=self.cfg, http_get=self.browser.get, cdp_call=self.browser.call).check()
		self.assertTrue(rep_allow['valid'])
		self.assertEqual('ctx-prof4', rep_allow['target_profile']['browser_context_id'])
		self.assertTrue(rep_allow['target_profile']['secondary_profile'])
		inv_p4 = next((i for i in rep_allow['inventory'] if 'tab-prof4' == i['id']))
		self.assertEqual(('ctx-prof4', True), (inv_p4['browser_context_id'], inv_p4['secondary_profile']))
		rep_missing = PreflightChecker({'session_id': 'chrome-default', 'browser_context_id': 'ctx-nope'}, config=self.cfg, http_get=self.browser.get, cdp_call=self.browser.call, require_target=False).check()
		self.assertFalse(rep_missing['valid'])
		AnchorStatusChecker(session_id='chrome-default', chrome_profile='Profile 4', init_sentinel_tab='tab-prof4', config=self.cfg, http_get=self.browser.get, cdp_call=self.browser.call).check()
		cfg_ext = deepcopy(self.cfg)
		cfg_ext['text']['browser']['sessions']['chrome-default']['profile']['extension_id'] = 'extanchorid'
		self.browser.targets.append({'id': 'ext-off', 'targetId': 'ext-off', 'type': 'background_page', 'url': 'chrome-extension://extanchorid/offscreen.html', 'title': 'ext', 'browserContextId': 'ctx-default', 'webSocketDebuggerUrl': 'ws://127.0.0.1:9222/devtools/page/ext-off'})
		self.browser.create_fail_once = True
		guard_p4 = GuardedCdp(self.root, {'session_id': 'chrome-default', 'chrome_profile': 'Profile 4'}, config=cfg_ext, http_get=self.browser.get, cdp_call=self.browser.call)
		with self.assertRaises(PermissionError):
			guard_p4.capture_authenticated_dom('https://example.invalid/no-m2a')
if '__main__' == __name__:
	unittest.main()
