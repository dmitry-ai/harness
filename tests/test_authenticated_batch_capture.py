# 2026-12-10 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-10 "Reuse one tab and session across authenticated batch captures": https://github.com/dmitry-ai/harness/issues/674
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
from Df.Harness.Research.BatchCollector import BatchCollector
from test_opener_tab_creation import _OpenerFakeCdp
class _TicketCdp(_OpenerFakeCdp):
	# @used-by unittest
	# @see :meth:`test_opener_tab_creation._OpenerFakeCdp.call()`
	@override
	def call(self, ws_url: str, method: str, params: dict) -> dict:
		if 'Runtime.evaluate' == method and 'location.href' in params.get('expression', ''):
			tid = ws_url.rsplit('#session=sid-', 1)[-1].rsplit('/', 1)[-1]
			url = next((t['url'] for t in self.targets if t['id'] == tid), 'about:blank')
			r = {'result': {'value': {'url': url, 'html': f'<html><body><h1>Ticket</h1><p>Message body for {url}</p></body></html>', 'title': 'Ticket', 'readyState': 'complete', 'textLen': 60}}}
		else:
			r = super().call(ws_url, method, params)
		return r
class AuthenticatedBatchCaptureTests(unittest.TestCase):
	# @used-by :meth:`unittest.TestCase.setUp()`
	# @used-by :mod:`unittest`
	# @see :meth:`unittest.TestCase.setUp()`
	@override
	def setUp(self) -> None:
		self.temp = tempfile.TemporaryDirectory()
		self.addCleanup(self.temp.cleanup)
		self.root = Path(self.temp.name)
		self.browser = _TicketCdp()
		self.browser.user_data_dir = str(self.root)
		self.cfg = {'workspace_root': str(self.root), 'platforms': {'antigravity': {'browser': {'cdp_port': 9222}}}, 'text': {'browser': {'primary_session_id': 'chrome-default', 'sessions': {'chrome-default': {'surface': 'browser', 'endpoint': 'http://127.0.0.1:9222', 'profile': {'path': str(self.root), 'argument': '--user-data-dir', 'sentinel_origin': 'https://harness-profile.invalid', 'sentinel_cookie_name': '__harness_primary_profile'}, 'target_url_patterns': ['https://example.invalid/*'], 'allowed_operations': ['read', 'screenshot', 'create', 'navigate', 'write', 'close']}}}}}
	# @used-by :meth:`AuthenticatedBatchCaptureTests.test_01_three_urls_share_one_tab_and_one_close()`
	# @used-by :meth:`AuthenticatedBatchCaptureTests.test_02_a_value_error_url_does_not_stop_the_batch()`
	# @used-by :meth:`AuthenticatedBatchCaptureTests.test_03_a_permission_error_closes_the_tab_and_propagates()`
	def __batch(self, urls: list) -> dict:
		return BatchCollector.collect_browser_batch(self.root, urls, session_id='chrome-default', config=deepcopy(self.cfg), http_get=self.browser.get, cdp_call=self.browser.call)
	# @used-by :meth:`AuthenticatedBatchCaptureTests.test_01_three_urls_share_one_tab_and_one_close()`
	# @used-by :meth:`AuthenticatedBatchCaptureTests.test_03_a_permission_error_closes_the_tab_and_propagates()`
	# @used-by :meth:`AuthenticatedBatchCaptureTests.test_06_batch_requires_navigate_permission_and_recovers_dead_tab()`
	def __methods(self, name: str) -> list:
		return [params for _, method, params in self.browser.calls if name == method]
	# @used-by :mod:`unittest`
	def test_01_three_urls_share_one_tab_and_one_close(self) -> None:
		urls = [f'https://example.invalid/case/{n}' for n in (1, 2, 3)]
		res = self.__batch(urls)
		self.assertEqual(3, len(res['results']))
		self.assertEqual(1, len(self.__methods('Target.createTarget')))
		self.assertEqual(1, len(self.__methods('Target.closeTarget')))
		self.assertEqual(['about:blank', urls[1], 'about:blank', urls[2]], [p['url'] for p in self.__methods('Page.navigate')])
		self.assertEqual(1, len({item['target_id'] for item in res['results']}))
		self.assertEqual(3, len({item['cdp_identity'] for item in res['results']}))
		self.assertEqual(['tab-default', 'tab-prof4', 'tab-prof9'], [t['id'] for t in self.browser.targets])
		for url, item in zip(urls, res['results']):
			self.assertIn(url, json.dumps(item) + (self.root / '\ua616/KB' / item['observation']).read_text(encoding='utf-8'))
	# @used-by :mod:`unittest`
	def test_02_a_value_error_url_does_not_stop_the_batch(self) -> None:
		res = self.__batch(['https://example.invalid/case/1', 'ftp://bad.invalid/x', 'https://example.invalid/case/2'])
		self.assertEqual('ValueError', res['results'][1]['error'])
		self.assertIsNone(res['results'][0].get('error'))
		self.assertIsNone(res['results'][2].get('error'))
		self.assertEqual('https://example.invalid/case/2', res['results'][2]['final_url'])
		self.assertEqual(1, len(self.browser.calls and [c for c in self.browser.calls if 'Target.createTarget' == c[1]]))
	# @used-by :mod:`unittest`
	def test_03_a_permission_error_closes_the_tab_and_propagates(self) -> None:
		with self.assertRaises(PermissionError):
			self.__batch(['https://example.invalid/case/1', 'https://other.invalid/case/2'])
		self.assertEqual(1, len(self.__methods('Target.closeTarget')))
		self.assertEqual(['tab-default', 'tab-prof4', 'tab-prof9'], [t['id'] for t in self.browser.targets])
	# @used-by :mod:`unittest`
	def test_04_navigate_tab_waits_for_about_blank_before_next_url(self) -> None:
		from itertools import chain, repeat
		from types import SimpleNamespace
		from unittest import mock
		events: list = []
		orig_call = self.browser.call
		blank_checks = [0]
		# @used-by :meth:`AuthenticatedBatchCaptureTests.test_04_navigate_tab_waits_for_about_blank_before_next_url()`
		def delayed_blank(ws_url: str, method: str, params: dict) -> dict:
			if 'Page.navigate' == method and 'about:blank' == params.get('url'):
				self.browser.calls.append((ws_url, method, deepcopy(params)))
				events.append(('nav', 'about:blank'))
				r = {}
			elif 'Runtime.evaluate' == method and 'location.href' == params.get('expression'):
				blank_checks[0] += 1
				events.append(('check', blank_checks[0]))
				if 3 <= blank_checks[0]:
					for t in self.browser.targets:
						if ws_url.endswith(t['id']):
							t['url'] = 'about:blank'
				r = {'result': {'value': next((t['url'] for t in self.browser.targets if ws_url.endswith(t['id'])), 'about:blank')}}
			else:
				if 'Page.navigate' == method:
					events.append(('nav', params.get('url')))
				r = orig_call(ws_url, method, params)
			return r
		self.browser.call = delayed_blank
		res = BatchCollector.collect_browser_batch(self.root, ['https://example.invalid/case/1', 'https://example.invalid/case/2'], session_id='chrome-default', config=deepcopy(self.cfg), http_get=self.browser.get, cdp_call=delayed_blank)
		self.assertEqual(2, len(res['results']))
		self.assertGreaterEqual(blank_checks[0], 3)
		self.assertLess(events.index(('check', 3)), events.index(('nav', 'https://example.invalid/case/2')))
		# @used-by :meth:`AuthenticatedBatchCaptureTests.test_04_navigate_tab_waits_for_about_blank_before_next_url()`
		def stuck_blank(ws_url: str, method: str, params: dict) -> dict:
			return {} if 'Page.navigate' == method and 'about:blank' == params.get('url') else orig_call(ws_url, method, params)
		from Df.Harness.Text.Browser.GuardedCdp import GuardedCdp
		clock = SimpleNamespace(time=chain([0.0, 0.1], repeat(3.0)).__next__, sleep=lambda _s: None)
		with mock.patch('Df.Harness.Text.Browser.GuardedCdp.time', clock):
			res_stuck = BatchCollector.collect_browser_batch(self.root, ['https://example.invalid/case/3', 'https://example.invalid/case/4'], session_id='chrome-default', config=deepcopy(self.cfg), http_get=self.browser.get, cdp_call=stuck_blank)
		self.assertEqual('RuntimeError', res_stuck['results'][1]['error'])
		clock2 = SimpleNamespace(time=chain([0.0, 0.1], repeat(3.0)).__next__, sleep=lambda _s: None)
		with mock.patch('Df.Harness.Text.Browser.GuardedCdp.time', clock2), GuardedCdp(self.root, {'session_id': 'chrome-default'}, config=deepcopy(self.cfg), http_get=self.browser.get, cdp_call=stuck_blank).authenticated_batch() as fetch:
			fetch('https://example.invalid/case/5')
			with self.assertRaises(RuntimeError):
				fetch('https://example.invalid/case/6')
	# @used-by :mod:`unittest`
	def test_05_auth_settle_is_compact_and_cli_forwards_timeout(self) -> None:
		from unittest import mock
		from Df.Harness.Text.Browser.GuardedCdp import GuardedCdp
		from Df.Harness.lib.cli_operation_defs import dfh_add_operation_parsers
		from agent_tools import operations as at_ops
		import argparse
		self.assertLessEqual(1.5, GuardedCdp._GuardedCdp__AUTH_SETTLE)
		self.assertGreaterEqual(2.0, GuardedCdp._GuardedCdp__AUTH_SETTLE)
		parser = argparse.ArgumentParser()
		dfh_add_operation_parsers(parser.add_subparsers(dest='command'), target_cmd='collect-browser')
		parsed = parser.parse_args(['collect-browser', str(self.root), 'https://example.invalid/1', 'https://example.invalid/2', '--timeout', '42.5'])
		self.assertEqual(42.5, parsed.timeout)
		seen: list = []
		with mock.patch('agent_tools.research.collect_browser_batch', side_effect=lambda *_a, **kw: seen.append(kw) or {'results': []}):
			at_ops.execute(parsed)
		self.assertEqual(42.5, seen[0]['timeout'])
	# @used-by :mod:`unittest`
	def test_06_batch_requires_navigate_permission_and_recovers_dead_tab(self) -> None:
		cfg_no_nav = deepcopy(self.cfg)
		cfg_no_nav['text']['browser']['sessions']['chrome-default']['allowed_operations'] = ['read', 'create', 'close']
		with self.assertRaises(PermissionError):
			BatchCollector.collect_browser_batch(self.root, ['https://example.invalid/nav-1', 'https://example.invalid/nav-2'], session_id='chrome-default', config=cfg_no_nav, http_get=self.browser.get, cdp_call=self.browser.call)
		orig_call = self.browser.call
		fail_blank = [True]
		# @used-by :meth:`AuthenticatedBatchCaptureTests.test_06_batch_requires_navigate_permission_and_recovers_dead_tab()`
		def drop_once(ws_url: str, method: str, params: dict) -> dict:
			if fail_blank[0] and 'Page.navigate' == method and 'about:blank' == params.get('url'):
				fail_blank[0] = False
				raise OSError('target crashed')
			return orig_call(ws_url, method, params)
		res = BatchCollector.collect_browser_batch(self.root, ['https://example.invalid/rec-1', 'https://example.invalid/rec-2', 'https://example.invalid/rec-3'], session_id='chrome-default', config=deepcopy(self.cfg), http_get=self.browser.get, cdp_call=drop_once)
		self.assertEqual('OSError', res['results'][1]['error'])
		self.assertIsNone(res['results'][2].get('error'))
		self.assertEqual(3, len(self.__methods('Target.createTarget')))
		self.assertEqual(3, len(self.__methods('Target.closeTarget')))
if '__main__' == __name__:
	unittest.main()
