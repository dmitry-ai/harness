# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from Df.Apps.Magento.Cli.MagentoCliAdapter import MagentoCliAdapter
from Df.Apps.Magento.Common.MagentoProjectConfig import MagentoProjectConfig
from Df.Apps.Magento.Deploy.MagentoDeployOrchestrator import MagentoDeployOrchestrator
from Df.Harness.Deploy.StorefrontVerifier import StorefrontVerifier
from Df.Harness.Text.Browser.CdpSession import CdpSession
from Df.Harness.Text.Browser.DomPoller import DomPoller
# 2026-12-30
# "Extract browser CDP client and mux session inline Node.js blobs into native ESM modules":
# https://github.com/dmitry-ai/harness/issues/1379
from Df.Harness.lib.browser import dfh_transport
import atexit
import io
import json
import tempfile
import unittest
# 2026-12-30
# "Verify browser console errors in StorefrontVerifier": https://github.com/dmitry-ai/harness/issues/1320
class T167(unittest.TestCase):
	_td: tempfile.TemporaryDirectory[str] | None = None
	# 2026-12-30
	# "Verify browser console errors in StorefrontVerifier":
	# https://github.com/dmitry-ai/harness/issues/1320
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		import Df.Harness.Text.Browser.CdpSession as cdp_mod
		lines = [json.dumps({'ready': True}), json.dumps({'event': 'Log.entryAdded', 'params': {'entry': {'level': 'error', 'text': 'e1'}}, 'sessionId': 's1'}), json.dumps({'event': 'Network.dataReceived', 'params': {}, 'sessionId': 's1'}), json.dumps({'event': 'Log.entryAdded', 'params': {'entry': {'level': 'error', 'text': 'other'}}, 'sessionId': 's2'}), json.dumps({'event': 'Log.entryAdded', 'params': {'entry': {'level': 'error', 'text': 'e2'}}, 'sessionId': 's1'}), json.dumps({'event': 'Log.entryAdded', 'params': {'entry': {'level': 'error', 'text': 'e3'}}, 'sessionId': 's1'}), json.dumps({'req_id': 1, 'result': {'subscribed': True}})]
		out_io, in_io, err_io = (io.StringIO('\n'.join(lines) + '\n'), io.StringIO(), io.StringIO())
		proc = SimpleNamespace(poll=lambda: 0, stderr=err_io, stdin=in_io, stdout=out_io, wait=lambda **_k: 0)
		with patch.object(cdp_mod, 'dfh_node_binary', return_value='node'), patch.object(cdp_mod.subprocess, 'Popen', return_value=proc):
			with CdpSession('ws://127.0.0.1:9222', {}) as sess:
				with self.assertRaises(ValueError):
					sess.enable_events([])
				ack = sess.enable_events(('Log.entryAdded',), session_id='s1', max_events=2)
				drained = sess.drain_events()
				self.assertEqual((True, 2, 'e1', 'e2'), (ack['subscribed'], len(drained), drained[0]['params']['entry']['text'], drained[1]['params']['entry']['text']))
				self.assertEqual([], sess.drain_events())
	# 2026-12-30
	# "Verify browser console errors in StorefrontVerifier":
	# https://github.com/dmitry-ai/harness/issues/1320
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		now = [1000.0]
		clk = SimpleNamespace(sleep=lambda s: now.__setitem__(0, now[0] + s), time=lambda: now[0])
		ok_s = SimpleNamespace(send=lambda *_a, **_k: {'result': {'value': {'html': '<html><body>Hello world</body></html>', 'readyState': 'complete', 'textLen': 11, 'title': 'Ok', 'url': 'https://249.ngp.lo:2272/'}}})
		bad_s = SimpleNamespace(send=lambda *_a, **_k: {'result': {'value': {'html': '<html><body><div class="loader"></div></body></html>', 'readyState': 'complete', 'textLen': 11, 'title': 'Busy', 'url': 'https://249.ngp.lo:2272/'}}})
		with patch('Df.Harness.Text.Browser.DomPoller.time', clk):
			p_ok = DomPoller(ok_s, 'sid', 5.0, settle=1.5)
			d_ok = p_ok.poll()
			p_bad = DomPoller(bad_s, 'sid', 1.0, settle=1.5)
			d_bad = p_bad.poll()
		self.assertTrue(p_ok.settled and isinstance(d_ok, dict))
		self.assertFalse(p_bad.settled)
		self.assertIsInstance(d_bad, dict)
	# 2026-12-30
	# "Verify browser console errors in StorefrontVerifier":
	# https://github.com/dmitry-ai/harness/issues/1320
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		seen_hdrs: list[dict[str, str]] = []
		# @used-by :meth:`T167.t3()`
		def _cprobe(url: str, _t: float, hdrs) -> dict[str, object]:
			seen_hdrs.append(dict(hdrs))
			if 'boom' in url:
				raise RuntimeError('chrome dead')
			return {'console_errors': ['recaptcha__en.js:1716 Error'], 'failed_requests': ['500 https://249.ngp.lo:2272/api'], 'ok': False, 'page_errors': ['Uncaught Ref'], 'probe_error': ''}
		http_ok = lambda u, _t: {'bytes': 120, 'content_type': 'font/woff2' if u.endswith('.woff2') else 'text/html', 'errors': [], 'ok': True, 'status': 200, 'url': u}
		ver = StorefrontVerifier(probe_fn=http_ok, console_probe_fn=_cprobe)
		res = ver.verify(['https://249.ngp.lo:2272/', 'https://249.ngp.lo:2272/boom'], asset_urls=['https://249.ngp.lo:2272/f.woff2'], headers={'X-Test': '1'})
		self.assertFalse(res['valid'])
		self.assertEqual([{'X-Test': '1'}, {'X-Test': '1'}], seen_hdrs)
		self.assertTrue(any(('BROWSER_CONSOLE_ERROR' in e for e in res['errors'])))
		self.assertTrue(any(('BROWSER_PAGE_ERROR' in e for e in res['errors'])))
		self.assertTrue(any(('BROWSER_NETWORK_ERROR' in e for e in res['errors'])))
		self.assertTrue(any(('BROWSER_PROBE_ERROR' in e and 'chrome dead' in e for e in res['errors'])))
		self.assertIs(ver, ver.with_env_options({'verify_browser_console': True}))
		self.assertIsNot(StorefrontVerifier(), StorefrontVerifier().with_env_options({'verify_browser_console': True}))
	# 2026-12-30
	# "Verify browser console errors in StorefrontVerifier":
	# https://github.com/dmitry-ai/harness/issues/1320
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		calls, rem_calls = ([], [])
		evs = [{'event': 'Network.requestWillBeSent', 'params': {'request': {'url': 'https://249.ngp.lo:2272/bad.js'}, 'requestId': 'r1'}, 'sessionId': 'sid-1'}, {'event': 'Network.loadingFailed', 'params': {'canceled': False, 'errorText': 'net::ERR_FAILED', 'requestId': 'r1'}, 'sessionId': 'sid-1'}, {'event': 'Network.loadingFailed', 'params': {'canceled': True, 'errorText': 'net::ERR_ABORTED', 'requestId': 'r2'}, 'sessionId': 'sid-1'}, {'event': 'Network.responseReceived', 'params': {'response': {'status': 404, 'url': 'https://249.ngp.lo:2272/miss.css'}}, 'sessionId': 'sid-1'}, {'event': 'Runtime.consoleAPICalled', 'params': {'args': [{'description': 'recaptcha__en.js:1716 Error'}], 'type': 'error'}, 'sessionId': 'sid-1'}, {'event': 'Log.entryAdded', 'params': {'entry': {'level': 'error', 'text': 'CSP blocked', 'url': 'https://pagead2.googlesyndication.com'}}, 'sessionId': 'sid-1'}, {'event': 'Runtime.exceptionThrown', 'params': {'exceptionDetails': {'exception': {'description': 'ReferenceError: x'}}}, 'sessionId': 'sid-1'}]
		out_lo = self._run_cdp_probe('https://249.ngp.lo:2272/', calls, evs, {'headers': {'X-H': '1'}})
		out_rem = self._run_cdp_probe('https://example.com/', rem_calls, [], {'headers': {}})
		self.assertIn('Security.setIgnoreCertificateErrors', calls)
		self.assertNotIn('Security.setIgnoreCertificateErrors', rem_calls)
		self.assertIn('Network.setExtraHTTPHeaders', calls)
		self.assertEqual((False, True), (out_lo['ok'], out_rem['ok']))
		self.assertEqual(['recaptcha__en.js:1716 Error', 'CSP blocked https://pagead2.googlesyndication.com'], out_lo['console_errors'])
		self.assertEqual(['ReferenceError: x'], out_lo['page_errors'])
		self.assertEqual(['net::ERR_FAILED https://249.ngp.lo:2272/bad.js', '404 https://249.ngp.lo:2272/miss.css'], out_lo['failed_requests'])
	# 2026-12-30
	# "Verify browser console errors in StorefrontVerifier":
	# https://github.com/dmitry-ai/harness/issues/1320
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		calls_nav, calls_boom = ([], [])
		r_nav = self._run_cdp_probe('https://249.ngp.lo:2272/', calls_nav, [], {'nav_res': {'errorText': 'net::ERR_NAME_NOT_RESOLVED'}})
		r_to = self._run_cdp_probe('https://249.ngp.lo:2272/', [], [], {'settled': False})
		r_exc = self._run_cdp_probe('https://249.ngp.lo:2272/', calls_boom, [], {'fail_on': 'Page.navigate'})
		self.assertTrue((not r_nav['ok']) and 'ERR_NAME_NOT_RESOLVED' in r_nav['probe_error'])
		self.assertTrue((not r_to['ok']) and 'DomPoller did not settle' in r_to['probe_error'])
		self.assertTrue((not r_exc['ok']) and 'RuntimeError' in r_exc['probe_error'])
		self.assertEqual('Target.disposeBrowserContext', calls_boom[-1])
		self.assertIn('Target.detachFromTarget', calls_boom)
		self.assertIn('Target.closeTarget', calls_boom)
	# 2026-12-30
	# "Verify browser console errors in StorefrontVerifier":
	# https://github.com/dmitry-ai/harness/issues/1320
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		root, store, cfg = self._seed_env('t6')
		seen: list[str] = []
		resp = MagicMock()
		resp.__enter__.return_value = SimpleNamespace(headers={'Content-Type': 'text/html'}, read=lambda _n=0: b'<html>ok</html>', status=200)
		# @used-by :meth:`T167.t6()`
		def _fake_cdp(url: str, _t: float, _h=None) -> dict[str, object]:
			seen.append(url)
			return {'console_errors': ['console boom'], 'failed_requests': [], 'ok': False, 'page_errors': [], 'probe_error': ''}
		with patch('agent_tools.path_registry.project_paths', side_effect=FileNotFoundError), patch('Df.Harness.Deploy.StorefrontVerifier.urlopen', return_value=resp), patch.object(StorefrontVerifier, 'cdp_console_probe', side_effect=_fake_cdp):
			orch = MagentoDeployOrchestrator(root, store_root=store, config=cfg, git_blob_fn=lambda _r, _p: None)
			res_loc = orch.verify_local(repo_heads={})
			res_cli = MagentoCliAdapter.exec_verify_local(SimpleNamespace(asset_url=[], conversation='', env='local', http_timeout=15.0, owner='bot', payload_dir=None, project=root, store_root=store, url=['https://249.ngp.lo:2272/']), orchestrator_factory=lambda _p: orch, head_reader=lambda _p: '')
			res_abs, _ = orch._AbstractDeployOrchestrator__run_verify(orch.registry.get('local'), {})
		self.assertEqual(['https://249.ngp.lo:2272/', 'https://249.ngp.lo:2272/', 'https://249.ngp.lo:2272/'], seen)
		self.assertTrue((not res_loc['valid']) and (not res_loc['receipt']['valid']) and (not res_cli['valid']) and (not res_abs['valid']))
	# 2026-12-30
	# "Verify browser console errors in StorefrontVerifier":
	# https://github.com/dmitry-ai/harness/issues/1320
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		chatter = [{'event': 'Network.requestWillBeSent', 'params': {'request': {'url': f'https://249.ngp.lo:2272/s/{i}.js'}, 'requestId': f'ok-{i}'}, 'sessionId': 'sid-1'} for i in range(300)] + [{'event': 'Network.responseReceived', 'params': {'requestId': f'ok-{i}', 'response': {'status': 200, 'url': f'https://249.ngp.lo:2272/s/{i}.js'}}, 'sessionId': 'sid-1'} for i in range(300)] + [{'event': 'Runtime.consoleAPICalled', 'params': {'args': [{'value': 'info'}], 'type': 'log'}, 'sessionId': 'sid-1'}, {'event': 'Log.entryAdded', 'params': {'entry': {'level': 'warning', 'text': 'warn'}}, 'sessionId': 'sid-1'}]
		tail = [{'event': 'Network.requestWillBeSent', 'params': {'request': {'url': 'https://249.ngp.lo:2272/late.js'}, 'requestId': 'late'}, 'sessionId': 'sid-1'}, {'event': 'Network.loadingFailed', 'params': {'canceled': False, 'errorText': 'net::ERR_FAILED', 'requestId': 'late'}, 'sessionId': 'sid-1'}, {'event': 'Runtime.consoleAPICalled', 'params': {'args': [{'description': 'late error'}], 'type': 'error'}, 'sessionId': 'sid-1'}]
		out = self._run_cdp_probe('https://249.ngp.lo:2272/', [], chatter + tail)
		self.assertEqual((False, '', ['late error'], ['net::ERR_FAILED https://249.ngp.lo:2272/late.js']), (out['ok'], out['probe_error'], out['console_errors'], out['failed_requests']))
		flood = [{'event': 'Runtime.consoleAPICalled', 'params': {'args': [{'description': f'err-{i}'}], 'type': 'error'}, 'sessionId': 'sid-1'} for i in range(520)]
		out_tr = self._run_cdp_probe('https://249.ngp.lo:2272/', [], flood)
		self.assertTrue((not out_tr['ok']) and 'truncated (8 error events dropped)' in out_tr['probe_error'])
		http_ok = lambda u, _t: {'bytes': 120, 'content_type': 'text/html', 'errors': [], 'ok': True, 'status': 200, 'url': u}
		r_bad = StorefrontVerifier(probe_fn=http_ok, console_probe_fn=lambda *_a: 'bad').verify(['https://249.ngp.lo:2272/'])
		r_empty = StorefrontVerifier(probe_fn=http_ok, console_probe_fn=lambda *_a: {'ok': False}).verify(['https://249.ngp.lo:2272/'])
		self.assertTrue((not r_bad['valid']) and any(('non-mapping str' in e for e in r_bad['errors'])))
		self.assertTrue((not r_empty['valid']) and any(('ok=False without error details' in e for e in r_empty['errors'])))
	# 2026-12-30
	# "Verify browser console errors in StorefrontVerifier":
	# https://github.com/dmitry-ai/harness/issues/1320
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		evs = [{'event': 'Log.entryAdded', 'params': {'entry': {'level': 'error', 'text': f'e{i}'}}, 'sessionId': 's1'} for i in range(4)]
		cdp = lambda _u, m, _p: {'events': evs} if '__drain_events__' == m else {'subscribed': True}
		with CdpSession('ws://127.0.0.1:9222', {}, cdp_call=cdp) as sess:
			sess.enable_events(('Log.entryAdded',), session_id='s1', max_events=2, error_only=True)
			drained = sess.drain_events()
			self.assertEqual((2, 2), (len(drained), sess.dropped_events))
	# 2026-12-30
	# "Extract browser CDP client and mux session inline Node.js blobs into native ESM modules":
	# https://github.com/dmitry-ai/harness/issues/1379
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		seen_run: list[tuple[list[str], str]] = []
		seen_popen: list[tuple[list[str], dict[str, str]]] = []
		js_dir = Path(__file__).resolve().parents[2] / 'scripts/Df/Harness/Text/Browser/Js'
		# @used-by :meth:`T167.t9()`
		def _run(cmd: list[str], **kw: object) -> SimpleNamespace:
			seen_run.append((list(cmd), str(kw.get('input') or '')))
			return SimpleNamespace(returncode=0, stderr='', stdout='{"ok": 1}')
		# @used-by :meth:`T167.t9()`
		def _popen(cmd: list[str], **kw: object) -> SimpleNamespace:
			seen_popen.append((list(cmd), dict(kw.get('env') or {})))
			return SimpleNamespace(poll=lambda: 0, stderr=io.StringIO(), stdin=io.StringIO(), stdout=io.StringIO('{"ready": true}\n'), wait=lambda **_k: 0)
		cfg = {'text': {'browser': {'node': 'node'}}}
		with patch('Df.Harness.lib.browser.subprocess.run', side_effect=_run), patch('Df.Harness.Text.Browser.CdpSession.subprocess.Popen', side_effect=_popen):
			res = dfh_transport(cfg, None)('ws://127.0.0.1:9222/t', 'Page.enable', {'a': 1}, session_id='s1')
			with CdpSession('ws://127.0.0.1:9222/b', cfg):
				pass
		c_p, m_p = ((js_dir / 'cdp_client.mjs').resolve(), (js_dir / 'cdp_mux_session.mjs').resolve())
		self.assertTrue(c_p.is_file() and m_p.is_file() and 1 == res['ok'])
		self.assertEqual((['node', str(c_p)], ['node', str(m_p)]), (seen_run[0][0], seen_popen[0][0]))
		self.assertTrue('-e' not in seen_run[0][0] and '-e' not in seen_popen[0][0] and 'ws://127.0.0.1:9222/b' == seen_popen[0][1]['HARNESS_CDP_WS'])
		self.assertEqual('s1', json.loads(seen_run[0][1])['sessionId'])
	# 2026-12-30
	# "Verify browser console errors in StorefrontVerifier":
	# https://github.com/dmitry-ai/harness/issues/1320
	# @used-by :meth:`T167.t4()`
	# @used-by :meth:`T167.t5()`
	# @used-by :meth:`T167.t7()`
	@staticmethod
	def _run_cdp_probe(url: str, calls: list[str], events: list[dict], opts: dict | None=None) -> dict:
		o = opts or {}
		fail_on, nav_res, settled = (str(o.get('fail_on') or ''), o.get('nav_res'), bool(o.get('settled', True)))
		# @used-by :meth:`T167._run_cdp_probe()`
		def _cdp(_u, method, _p):
			calls.append(method)
			if fail_on and fail_on == method:
				raise RuntimeError('cdp boom')
			table = {'Page.navigate': nav_res or {'frameId': 'f1'}, 'Target.attachToTarget': {'sessionId': 'sid-1'}, 'Target.createBrowserContext': {'browserContextId': 'ctx-1'}, 'Target.createTarget': {'targetId': 'tid-1'}, '__drain_events__': {'events': events}}
			return table.get(method, {'success': True})
		shell = MagicMock()
		shell.__enter__.return_value = SimpleNamespace(browser_ws='ws://127.0.0.1:9999/devtools/browser/1')
		polled = {'html': '<html><body>ok</body></html>', 'readyState': 'complete', 'textLen': 2, 'url': url} if settled else {'html': '<html><body></body></html>', 'readyState': 'interactive', 'textLen': 0, 'url': url}
		fake_p = SimpleNamespace(poll=lambda: polled, settled=settled)
		with patch('agent_tools.runtime.settings', return_value={}), patch('Df.Harness.Text.Browser.DomPoller.DomPoller', return_value=fake_p):
			return StorefrontVerifier.cdp_console_probe(url, 5.0, o.get('headers'), opts={'cdp_call': _cdp, 'shell_factory': lambda _c: shell})
	# 2026-12-30
	# "Verify browser console errors in StorefrontVerifier":
	# https://github.com/dmitry-ai/harness/issues/1320
	# @used-by :meth:`T167.t6()`
	@classmethod
	def _seed_env(cls, name: str) -> tuple[Path, Path, MagentoProjectConfig]:
		if None is cls._td:
			cls._td = tempfile.TemporaryDirectory()
			atexit.register(cls._td.cleanup)
		root = Path(cls._td.name).resolve() / name
		store = root / 'store'
		for d in (root / 'ꘖ/apps/magento', store / 'pub/media', store / 'vendor/ngp/core'):
			d.mkdir(parents=True, exist_ok=True)
		(root / 'ꘖ/apps/magento/config.json').write_text(json.dumps({'default_branch': 'main', 'owned_modules': {'ngp/core': {'scope': 'dedicated'}}, 'schema_version': 1}), encoding='utf-8')
		envs = {'environments': {'local': {'kind': 'local', 'root_dir': store.as_posix(), 'url': 'https://249.ngp.lo:2272/', 'verify_browser_console': True, 'verify_urls': ['https://249.ngp.lo:2272/']}}, 'schema_version': 1}
		(root / 'ꘖ/environments.json').write_text(json.dumps(envs), encoding='utf-8')
		return (root, store, MagentoProjectConfig.load(root))
if '__main__' == __name__:
	unittest.main()