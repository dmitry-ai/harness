# 2026-12-05 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-05 "Propagate explicit Chrome profile selectors across collectors, Upwork extract, and provenance": https://github.com/dmitry-ai/harness/issues/545
from __future__ import annotations
from copy import deepcopy
from pathlib import Path
from typing import override
from unittest.mock import patch
import json
import sys
import tempfile
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from Df.Harness.Experiment.ConditionAuditor import ConditionAuditor
from Df.Harness.Experiment.PreregistrationAuditor import PreregistrationAuditor
from Df.Harness.Research.BatchCollector import BatchCollector
from Df.Harness.Research.BrowserCollector import BrowserCollector
from Df.Harness.Research.DomCapturer import DomCapturer
from Df.Harness.Research.HttpCollector import HttpCollector
from Df.Harness.Research.Response import Response
from Df.Harness.Text.Browser.AnchorStatusChecker import AnchorStatusChecker
from Df.Harness.Text.Browser.CdpDomCollector import CdpDomCollector
from Df.Harness.Text.Browser.GuardedCdp import GuardedCdp
from Df.Harness.Text.CliRunner import CliRunner as TextCliRunner
from Df.Harness.Text.SourceEvaluator import SourceEvaluator
from Df.Harness.Upwork.CliRunner import CliRunner as UpworkCliRunner
from Df.Harness.Upwork.JobExtractor import JobExtractor
from Df.Harness.lib.cli_domain_ops import dfh_execute_collect
from Df.Harness.lib.research import dfh_request_context
from agent_tools import research as at_research
from agent_tools import text_browser as at_text_browser
from agent_tools import upwork_extract as at_upwork_extract
JOB_ID = '~021234567890'
JOB_URL = 'https://www.upwork.com/jobs/~021234567890'
NUXT = json.dumps([{'vuex': 1}, {'jobDetails': 2}, {'job': 3, 'buyer': 6, 'workHistory': 7, 'openJobs': 8}, {'ciphertext': 4, 'title': 5, 'description': 5}, JOB_ID, 'Profile 4 Job', {}, [], []])
class _ProfileBrowserHarness:
	# @used-by :meth:`ExplicitProfileCollectorsTests.setUp()`
	def __init__(self) -> None:
		self.calls: list[tuple[str, str, dict]] = []
		self.cookies: dict[str, dict[str, set[str]]] = {'ctx-default': {'https://harness-profile.invalid': {'__harness_primary_profile'}}}
		self.create_ctx_override: str | None = None
		self.targets = [
			self.__page('tab-default', 'https://example.invalid/default', 'ctx-default'),
			self.__page('tab-prof4', 'https://example.invalid/p4', 'ctx-prof4'),
			self.__page('upwork-p4', JOB_URL, 'ctx-prof4'),
		]
	# @used-by :meth:`_ProfileBrowserHarness.call()`
	def __create(self, params: dict) -> dict:
		ctx = self.create_ctx_override or params.get('browserContextId') or 'ctx-default'
		tid = f'created-{len(self.targets)}'
		self.targets.append(self.__page(tid, params['url'], ctx))
		return {'targetId': tid}
	# @used-by :meth:`_ProfileBrowserHarness.call()`
	def __ctx_for(self, ws_url: str) -> str:
		tid = ws_url.rsplit('/', 1)[-1]
		hit = next((t for t in self.targets if t['id'] == tid), None)
		return hit['browserContextId'] if None is not hit else ''
	# @used-by :meth:`_ProfileBrowserHarness.__create()`
	# @used-by :meth:`_ProfileBrowserHarness.__init__()`
	@staticmethod
	def __page(tid: str, url: str, ctx: str) -> dict:
		return {'id': tid, 'targetId': tid, 'type': 'page', 'url': url, 'title': tid, 'browserContextId': ctx, 'webSocketDebuggerUrl': 'ws://127.0.0.1:9222/devtools/page/' + tid}
	# @used-by unittest
	def call(self, ws_url: str, method: str, params: dict) -> dict:
		self.calls.append((ws_url, method, deepcopy(params)))
		if 'Browser.getBrowserCommandLine' == method:
			raise RuntimeError('no --enable-automation')
		if 'Target.getTargets' == method:
			r: dict = {'targetInfos': deepcopy(self.targets)}
		elif 'Target.attachToTarget' == method:
			r = {'sessionId': 'sid-' + params['targetId']}
		elif 'Target.createTarget' == method:
			r = self.__create(params)
		elif 'Target.closeTarget' == method:
			self.targets = [t for t in self.targets if t['id'] != params.get('targetId')]
			r = {'success': True}
		elif 'Network.getCookies' == method:
			ctx = self.__ctx_for(ws_url)
			out = [{'name': nm, 'value': 'ok'} for u in (params.get('urls') or ()) for nm in sorted(self.cookies.get(ctx, {}).get(str(u).rstrip('/'), ()))]
			r = {'cookies': out}
		elif 'Network.setCookie' == method:
			ctx = self.__ctx_for(ws_url)
			self.cookies.setdefault(ctx, {}).setdefault(str(params.get('url') or '').rstrip('/'), set()).add(str(params.get('name') or ''))
			r = {'success': True}
		elif 'Storage.getUsageAndQuota' == method:
			r = {'usage': 0, 'quota': 100000}
		elif 'Runtime.evaluate' == method:
			expr = str(params.get('expression') or '')
			if '#__NUXT_DATA__' in expr:
				r = {'result': {'value': {'nuxt': NUXT, 'title': 'Profile 4 Job', 'heading': 'Profile 4 Job', 'body': 'Body', 'readyState': 'complete'}}}
			else:
				r = {'result': {'value': {'url': 'https://example.invalid/p4', 'html': '<html><body><h1>Profile 4 Content</h1><p>Unique quoted evidence sentence.</p></body></html>', 'title': 'Profile 4', 'readyState': 'complete', 'textLen': 50}}}
		else:
			r = {}
		return r
	# @used-by unittest
	def get(self, url: str):
		if url.endswith('/json/version'):
			r = {'Browser': 'Chrome/140.0.0.0', 'webSocketDebuggerUrl': 'ws://127.0.0.1:9222/devtools/browser/live'}
		elif url.endswith('/json/list'):
			r = deepcopy(self.targets)
		else:
			raise AssertionError(url)
		return r
class ExplicitProfileCollectorsTests(unittest.TestCase):
	# @used-by :meth:`unittest.TestCase.setUp()`
	# @used-by :mod:`unittest`
	# @see :meth:`unittest.TestCase.setUp()`
	@override
	def setUp(self) -> None:
		self.temp = tempfile.TemporaryDirectory()
		self.addCleanup(self.temp.cleanup)
		self.root = Path(self.temp.name)
		self.browser = _ProfileBrowserHarness()
		self.cfg = {'workspace_root': str(self.root), 'platforms': {'antigravity': {'browser': {'cdp_port': 9222}}}, 'text': {'browser': {'primary_session_id': 'chrome-default', 'sessions': {'chrome-default': {'surface': 'browser', 'endpoint': 'http://127.0.0.1:9222', 'profile': {'path': str(self.root), 'argument': '--user-data-dir', 'sentinel_origin': 'https://harness-profile.invalid', 'sentinel_cookie_name': '__harness_primary_profile'}, 'target_url_patterns': ['https://*', 'http://*'], 'allowed_operations': ['read', 'screenshot', 'create', 'navigate', 'write', 'close']}}}}}
		AnchorStatusChecker(session_id='chrome-default', chrome_profile='Profile 4', init_sentinel_tab='tab-prof4', config=self.cfg, http_get=self.browser.get, cdp_call=self.browser.call).check()
	# @used-by :mod:`unittest`
	def test_01_cdp_dom_and_browser_collector_profile_isolation_and_scope(self) -> None:
		res = CdpDomCollector(self.root, 'https://example.invalid/p4', chrome_profile='Profile 4', config=self.cfg, http_get=self.browser.get, cdp_call=self.browser.call).collect()
		self.assertEqual('Profile 4', res['target_profile']['chrome_profile'])
		cfg_no_sid = deepcopy(self.cfg)
		cfg_no_sid['text']['browser'].pop('primary_session_id', None)
		with self.assertRaises(PermissionError):
			CdpDomCollector(self.root, 'https://example.invalid/p4', chrome_profile='Profile 4', config=cfg_no_sid).collect()
		with self.assertRaises(ValueError):
			BrowserCollector(self.root, 'https://example.invalid/p4', context={'chrome_profile': 'Profile 4'}, config=self.cfg).collect()
		item = BrowserCollector(self.root, 'https://example.invalid/p4', chrome_profile='Profile 4', config=self.cfg, http_get=self.browser.get, cdp_call=self.browser.call).collect()
		self.assertEqual('Profile 4', item['target_profile']['chrome_profile'])
		obs = json.loads((self.root / '\ua616/KB' / item['observation']).read_text(encoding='utf-8'))
		self.assertEqual('CDP-session:chrome-default:profile:Profile 4', obs['request_scope'])
		self.assertEqual('Profile 4', obs['conditions']['reported_context']['chrome_profile'])
	# @used-by :mod:`unittest`
	def test_02_dom_capturer_profile_validation_and_provenance_invariance(self) -> None:
		guard_p4 = GuardedCdp(self.root, {'session_id': 'chrome-default', 'target_id': 'tab-prof4', 'chrome_profile': 'Profile 4'}, config=self.cfg, http_get=self.browser.get, cdp_call=self.browser.call)
		with self.assertRaises(ValueError):
			DomCapturer(self.root, 'https://example.invalid/p4', 'tab-prof4', session_id='chrome-default', chrome_profile='Default', config=self.cfg, guard=guard_p4).capture()
		obs = DomCapturer(self.root, 'https://example.invalid/p4', 'tab-prof4', session_id='chrome-default', chrome_profile='Profile 4', config=self.cfg, guard=guard_p4).capture()
		self.assertEqual('Profile 4', obs['target_profile']['chrome_profile'])
		saved = json.loads((self.root / '\ua616/KB' / obs['cdp_identity']).read_text(encoding='utf-8'))
		self.assertEqual('ctx-prof4', saved['target_profile']['browser_context_id'])
		self.assertEqual(True, saved['target_profile']['secondary_profile'])
		unflagged = GuardedCdp(self.root, {'session_id': 'chrome-default', 'target_id': 'tab-prof4'}, config=self.cfg, http_get=self.browser.get, cdp_call=self.browser.call)
		obs_u = DomCapturer(self.root, 'https://example.invalid/p4', 'tab-prof4', session_id='chrome-default', config=self.cfg, guard=unflagged).capture()
		self.assertEqual('observed_target', obs_u['target_profile']['selector_source'])
		self.assertEqual('ctx-prof4', obs_u['target_profile']['browser_context_id'])
		self.assertIs(True, obs_u['target_profile']['secondary_profile'])
	# @used-by :mod:`unittest`
	def test_03_http_and_batch_collectors_fail_closed_validation_and_permission_propagation(self) -> None:
		with self.assertRaises(ValueError):
			HttpCollector(self.root, 'https://example.invalid/p4', browser='never', chrome_profile='Profile 4').collect()
		with self.assertRaises(ValueError):
			BatchCollector(self.root, {'requests': [{'url': 'https://example.invalid/p4', 'context': {'chrome_profile': 'Profile 4'}}]}).run()
		cfg_no_sid = deepcopy(self.cfg)
		cfg_no_sid['text']['browser'].pop('primary_session_id', None)
		with self.assertRaises(PermissionError):
			BatchCollector.collect_browser_batch(self.root, ['https://example.invalid/p4'], chrome_profile='Profile 4', config=cfg_no_sid)
		with patch('Df.Harness.Research.BrowserCollector.settings', return_value=self.cfg), patch('Df.Harness.Text.Browser.CdpDomCollector.settings', return_value=self.cfg), patch('Df.Harness.Text.Browser.GuardedCdp.settings', return_value=self.cfg):
			res = HttpCollector(self.root, 'https://example.invalid/p4', browser='always', chrome_profile='Profile 4', http_get=self.browser.get, cdp_call=self.browser.call).collect()
			self.assertEqual('Profile 4', res['target_profile']['chrome_profile'])
			batch = HttpCollector(self.root, ['https://example.invalid/p4', 'https://example.invalid/p4?b=2'], browser='always', chrome_profile='Profile 4', http_get=self.browser.get, cdp_call=self.browser.call).collect()
			self.assertEqual(2, len(batch['results']))
		with patch('Df.Harness.Research.BrowserCollector.settings', return_value=cfg_no_sid), patch('Df.Harness.Text.Browser.CdpDomCollector.settings', return_value=cfg_no_sid), patch('Df.Harness.Text.Browser.GuardedCdp.settings', return_value=cfg_no_sid):
			with self.assertRaises(PermissionError):
				HttpCollector(self.root, 'https://example.invalid/p4-fallback', browser='auto', chrome_profile='Profile 4', fetcher=lambda *_a, **_kw: Response('https://example.invalid/p4-fallback', 403, 'text/html', b'blocked'), http_get=self.browser.get, cdp_call=self.browser.call).collect()
	# @used-by :mod:`unittest`
	def test_04_upwork_job_extractor_explicit_profile_and_post_creation_guard(self) -> None:
		cap = JobExtractor(JOB_ID, cdp_port=9222, fetch_related=False, tab_id='upwork-p4', chrome_profile='Profile 4', config=self.cfg, http_get=self.browser.get, cdp_call=self.browser.call).extract()
		self.assertEqual('Profile 4', cap['coverage']['cdp_profile']['chrome_profile'])
		self.assertEqual('ctx-prof4', cap['source_tab']['browser_context_id'])
		self.assertIs(True, cap['source_tab']['secondary_profile'])
		self.browser.targets = [t for t in self.browser.targets if 'upwork-p4' != t['id']]
		self.browser.create_ctx_override = 'ctx-default'
		with self.assertRaises(PermissionError):
			JobExtractor(JOB_ID, cdp_port=9222, fetch_related=False, chrome_profile='Profile 4', config=self.cfg, http_get=self.browser.get, cdp_call=self.browser.call).extract()
		self.assertTrue(any(('Target.closeTarget' == m for _, m, _ in self.browser.calls)))
	# @used-by :mod:`unittest`
	def test_05_source_evaluator_and_experiment_schema_profile_provenance(self) -> None:
		ctx = dfh_request_context({'chrome_profile': 'Profile 4', 'browser_context_id': 'ctx-prof4'})
		self.assertEqual('Profile 4', ctx['chrome_profile'])
		self.assertEqual([], ConditionAuditor({'requirement': {'method': 'http'}, 'conditions': {'chrome_profile': 'Profile 4', 'browser_context_id': 'ctx-prof4'}}, {}, lambda _ids: []).issues())
		aud = PreregistrationAuditor(self.root, {'conditions': {'chrome_profile': 'Default'}})
		issues: list[str] = []
		aud._PreregistrationAuditor__check_conditions({'requirement': {'conditions': {'chrome_profile': 'Profile 4'}}}, issues)
		self.assertTrue(any(('chrome_profile' in i for i in issues)))
		item = BrowserCollector(self.root, 'https://example.invalid/p4', chrome_profile='Profile 4', config=self.cfg, http_get=self.browser.get, cdp_call=self.browser.call).collect()
		obs_meta = json.loads((self.root / '\ua616/KB' / item['observation']).read_text(encoding='utf-8'))
		cand = 'Evidence at https://example.invalid/p4 confirms Profile 4 Content.'
		spec = {'url': 'https://example.invalid/p4', 'currency': 'current', 'currency_basis': 'live', 'cdp_identity': item['cdp_identity'], 'evidence': {'source': 'https://example.invalid/p4', 'quote': 'Profile 4 Content', 'locator': {'type': 'text', 'value': 'Profile 4 Content'}, 'documentation': False, 'observation': item['observation'], 'source_sha256': obs_meta['body_sha256']}}
		ev = SourceEvaluator(self.root, cand, spec).evaluate()
		self.assertEqual('https://example.invalid/p4', ev['url'])
		guard_p4 = GuardedCdp(self.root, {'session_id': 'chrome-default', 'target_id': 'tab-prof4', 'chrome_profile': 'Profile 4'}, config=self.cfg, http_get=self.browser.get, cdp_call=self.browser.call)
		tab_obs = DomCapturer(self.root, 'https://example.invalid/p4', 'tab-prof4', session_id='chrome-default', chrome_profile='Profile 4', config=self.cfg, guard=guard_p4).capture()
		tab_spec = {'url': 'https://example.invalid/p4', 'currency': 'current', 'currency_basis': 'live', 'cdp_identity': tab_obs['cdp_identity'], 'evidence': {'source': 'https://example.invalid/p4', 'quote': 'Profile 4 Content', 'locator': {'type': 'text', 'value': 'Profile 4 Content'}, 'documentation': False, 'observation': tab_obs['observation'], 'source_sha256': tab_obs['body_sha256']}}
		self.assertEqual('https://example.invalid/p4', SourceEvaluator(self.root, cand, tab_spec).evaluate()['url'])
		self.assertFalse(SourceEvaluator._SourceEvaluator__dom_mode_auth({'session_id': 'chrome-default', 'target_mode': 'hidden_session_target', 'target_profile': {'chrome_profile': 'Profile 4', 'secondary_profile': True}}, {'request_scope': 'CDP-session:chrome-default', 'cdp_identity': 'id.json'}, {'session_id': 'chrome-default', 'chrome_profile': 'Profile 4'}, 'id.json', 'sha'))
		self.assertFalse(SourceEvaluator._SourceEvaluator__dom_mode_public({'session_id': None, 'target_mode': 'ephemeral_headless_context', 'target_profile': {'chrome_profile': 'Profile 4'}}, {'request_scope': 'CDP-profile:Profile 4', 'cdp_identity': 'id.json'}, {'chrome_profile': 'Profile 4'}, 'id.json', 'sha'))
		self.assertFalse(SourceEvaluator._SourceEvaluator__dom_mode_tab({'session_id': 'chrome-default', 'target_id': 't1', 'target': {'browser_context_id': 'ctx-default', 'secondary_profile': False}, 'target_profile': {'browser_context_id': 'ctx-prof4', 'secondary_profile': True}}, {'request_scope': 'CDP-session:chrome-default:tab:t1:identity:id.json', 'cdp_identity': 'id.json'}, {'session_id': 'chrome-default', 'browser_context_id': 'ctx-prof4'}, 'id.json', 'sha'))
	# @used-by :mod:`unittest`
	def test_06_cli_facades_and_domain_ops_profile_forwarding(self) -> None:
		guard_p4 = GuardedCdp(self.root, {'session_id': 'chrome-default', 'target_id': 'tab-prof4', 'chrome_profile': 'Profile 4'}, config=self.cfg, http_get=self.browser.get, cdp_call=self.browser.call)
		with patch('Df.Harness.Research.BrowserCollector.settings', return_value=self.cfg), patch('Df.Harness.Text.Browser.CdpDomCollector.settings', return_value=self.cfg), patch('Df.Harness.Text.Browser.GuardedCdp.settings', return_value=self.cfg):
			self.assertEqual('Profile 4', at_text_browser.collect_cdp_dom(self.root, 'https://example.invalid/p4', chrome_profile='Profile 4', http_get=self.browser.get, cdp_call=self.browser.call)['target_profile']['chrome_profile'])
			self.assertEqual('Profile 4', at_research.capture_dom(self.root, 'https://example.invalid/p4', 'tab-prof4', session_id='chrome-default', chrome_profile='Profile 4', guard=guard_p4)['target_profile']['chrome_profile'])
			self.assertEqual('Profile 4', at_research.collect_browser(self.root, 'https://example.invalid/p4', chrome_profile='Profile 4', http_get=self.browser.get, cdp_call=self.browser.call)['target_profile']['chrome_profile'])
			self.assertEqual(1, len(at_research.collect_browser_batch(self.root, ['https://example.invalid/p4'], chrome_profile='Profile 4', http_get=self.browser.get, cdp_call=self.browser.call)['results']))
			self.assertEqual('Profile 4', at_research.collect_http(self.root, 'https://example.invalid/p4', browser='always', chrome_profile='Profile 4', http_get=self.browser.get, cdp_call=self.browser.call)['target_profile']['chrome_profile'])
			self.assertEqual(1, len(at_research.collect_http_batch(self.root, ['https://example.invalid/p4'], browser='always', chrome_profile='Profile 4', http_get=self.browser.get, cdp_call=self.browser.call)['results']))
			self.assertEqual(1, len(at_research.collect_plan(self.root, {'requests': [{'url': 'https://example.invalid/p4', 'method': 'browser', 'chrome_profile': 'Profile 4'}]}, http_get=self.browser.get, cdp_call=self.browser.call)['results']))
		self.assertEqual('Profile 4', at_upwork_extract.extract_upwork_job(JOB_ID, cdp_port=9222, fetch_related=False, tab_id='upwork-p4', chrome_profile='Profile 4', config=self.cfg, http_get=self.browser.get, cdp_call=self.browser.call)['coverage']['cdp_profile']['chrome_profile'])
		spec_path = self.root / 'bcheck.json'
		spec_path.write_text(json.dumps({'session_id': 'chrome-default', 'target_id': 'tab-prof4'}), encoding='utf-8')
		seen: list[dict] = []
		with patch('Df.Harness.Text.CliRunner.PreflightChecker') as pfc:
			pfc.side_effect = lambda sp: type('C', (), {'check': lambda _s: (seen.append(sp) or {'valid': True})})()
			self.assertEqual(0, TextCliRunner(['browser-check', str(self.root), '--spec', str(spec_path), '--chrome-profile', 'Profile 4', '--profile-directory', 'Profile 4', '--browser-context-id', 'ctx-prof4', '--allow-secondary-profile', '--allow-target-mutation']).run())
		self.assertEqual(('Profile 4', 'Profile 4', 'ctx-prof4', True, True), (seen[0]['chrome_profile'], seen[0]['profile_directory'], seen[0]['browser_context_id'], seen[0]['allow_secondary_profile'], seen[0]['allow_target_mutation']))
		out_json = self.root / 'cap.json'
		captured_kw: list[dict] = []
		self.assertEqual(0, UpworkCliRunner.main(['inspect', JOB_URL, '--output', str(out_json), '--tab-id', 'upwork-p4', '--chrome-profile', 'Profile 4', '--profile-directory', 'Profile 4', '--browser-context-id', 'ctx-prof4'], run_fn=lambda a: UpworkCliRunner(a, extract_fn=lambda _u, **kw: (captured_kw.append(kw) or {'job_id': JOB_ID, 'coverage': {'cdp_profile': {'chrome_profile': kw['chrome_profile']}}})).run()))
		self.assertEqual(('Profile 4', 'Profile 4', 'ctx-prof4'), (captured_kw[0]['chrome_profile'], captured_kw[0]['profile_directory'], captured_kw[0]['browser_context_id']))
		plan_p = self.root / 'plan.json'
		plan_p.write_text(json.dumps({'requests': [{'url': 'https://example.invalid/p4', 'method': 'browser'}]}), encoding='utf-8')
		plan_calls: list[dict] = []
		with patch('agent_tools.research.collect_plan', side_effect=lambda _r, _p, **kw: plan_calls.append(kw) or {'results': []}):
			dfh_execute_collect(type('A', (), {'project': self.root, 'plan': plan_p, 'output': None, 'browser': 'auto', 'chrome_profile': 'Profile 4', 'browser_context_id': 'ctx-prof4'})())
		self.assertEqual(('Profile 4', 'ctx-prof4'), (plan_calls[0]['chrome_profile'], plan_calls[0]['browser_context_id']))
		from agent_tools import operations as at_ops
		op_calls: list[tuple[str, dict]] = []
		with patch('agent_tools.research.capture_dom', side_effect=lambda *_a, **kw: op_calls.append(('cap', kw)) or {'ok': True}), patch('agent_tools.research.collect_browser', side_effect=lambda *_a, **kw: op_calls.append(('cb', kw)) or {'ok': True}), patch('agent_tools.research.collect_http', side_effect=lambda *_a, **kw: op_calls.append(('ch', kw)) or {'ok': True}):
			at_ops.execute(type('A', (), {'command': 'capture-dom', 'project': self.root, 'url': 'https://example.invalid/p4', 'tab_id': 'tab-prof4', 'session_id': 'chrome-default', 'chrome_profile': 'Profile 4', 'browser_context_id': 'ctx-prof4', 'refresh_reason': None, 'max_age': 86400})())
			at_ops.execute(type('A', (), {'command': 'collect-browser', 'project': self.root, 'urls_pos': ['https://example.invalid/p4'], 'url_list': [], 'profile': 'html', 'scope': 'public', 'session_id': None, 'chrome_profile': 'Profile 4', 'browser_context_id': 'ctx-prof4', 'refresh_reason': None, 'max_age': 86400, 'cdp_port': None})())
			at_ops.execute(type('A', (), {'command': 'collect-http', 'project': self.root, 'urls_pos': ['https://example.invalid/p4'], 'url_list': [], 'profile': 'html', 'scope': 'public', 'session_id': None, 'chrome_profile': 'Profile 4', 'browser_context_id': 'ctx-prof4', 'refresh_reason': None, 'max_age': 86400, 'header': [], 'browser': 'auto', 'cdp_port': None})())
		self.assertEqual([('cap', 'Profile 4'), ('cb', 'Profile 4'), ('ch', 'Profile 4')], [(n, kw['chrome_profile']) for n, kw in op_calls])
if '__main__' == __name__:
	unittest.main()
