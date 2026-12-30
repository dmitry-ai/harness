# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Text.Browser.BrowserInteractor import BrowserInteractor
from Df.Harness.Text.Browser.CdpDomCollector import CdpDomCollector
from Df.Harness.Text.Browser.DedicatedWindowTargetCreator import DedicatedWindowTargetCreator
from Df.Harness.Text.Browser.GuardedCdp import GuardedCdp
from Df.Harness.Text.Browser.OpenerTabCreator import OpenerTabCreator
# 2026-12-27
# "Isolate CDP agent targets in dedicated Chrome windows":
# https://github.com/dmitry-ai/harness/issues/1103
from Df.Harness.Text.SourceEvaluator import SourceEvaluator
from Df.Harness.Upwork.JobExtractor import JobExtractor
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
import tempfile
import unittest
# 2026-12-27
# "Preserve persistent CDP mux in GuardedCdp preflight":
# https://github.com/dmitry-ai/harness/issues/1078
class T88(unittest.TestCase):
	# 2026-12-27
	# "Preserve persistent CDP mux in GuardedCdp preflight":
	# https://github.com/dmitry-ai/harness/issues/1078
	# @used-by :meth:`T88.t1()`
	# @used-by :meth:`T88.t11()`
	# @used-by :meth:`T88.t2()`
	# @used-by :meth:`T88.t3()`
	# @used-by :meth:`T88.t4()`
	# @used-by :meth:`T88.t5()`
	# @used-by :meth:`T88.t9()`
	def _build_guard(self, root: Path, cdp_call=None) -> GuardedCdp:
		cfg = {'text': {'browser': {'node': 'node', 'sessions': {'chrome-default': {'surface': 'browser', 'endpoint': 'http://127.0.0.1:9222', 'profile': {'path': 'C:/ChromeU', 'argument': '--user-data-dir'}, 'target_url_patterns': ['https://*'], 'allowed_operations': ['read']}}}}}
		return GuardedCdp(root, {'session_id': 'chrome-default'}, config=cfg, cdp_call=cdp_call)
	# 2026-12-30
	# "Add GuardedCdp browser-interact CLI for declarative authenticated actions":
	# https://github.com/dmitry-ai/harness/issues/1325
	# @used-by :meth:`T88.t13()`
	# @used-by :meth:`T88.t14()`
	def _build_interact_guard(self, root: Path, cdp_call) -> GuardedCdp:
		cfg = {'workspace_root': str(root), 'text': {'browser': {'node': 'node', 'sessions': {'chrome-default': {'surface': 'browser', 'endpoint': 'http://127.0.0.1:9222', 'profile': {'path': 'C:/ChromeU', 'argument': '--user-data-dir'}, 'target_url_patterns': ['https://*'], 'allowed_operations': ['create', 'read', 'write', 'close']}}}}}
		return GuardedCdp(root, {'session_id': 'chrome-default'}, config=cfg, http_get=lambda _u: [{'id': 'tid-1', 'url': 'https://example.org/redirected', 'webSocketDebuggerUrl': 'ws://127.0.0.1:9222/devtools/page/tid-1'}], cdp_call=cdp_call)
	# 2026-12-27
	# "Preserve persistent CDP mux in GuardedCdp preflight":
	# https://github.com/dmitry-ai/harness/issues/1078
	# @used-by :meth:`T88.t1()`
	# @used-by :meth:`T88.t2()`
	# @used-by :meth:`T88.t3()`
	def _capture_preflight_cdp_call(self, guard: GuardedCdp):
		captured: list = []
		# @used-by :meth:`T88._capture_preflight_cdp_call()`
		def fake_preflight(*_args, **kwargs):
			captured.append(kwargs.get('cdp_call'))
			return SimpleNamespace(check=lambda: {'valid': True, 'profile': {'status': 'verified'}, 'target': {'status': 'omitted'}, 'issues': []})
		with patch('Df.Harness.Text.Browser.GuardedCdp.PreflightChecker', side_effect=fake_preflight):
			guard._GuardedCdp__check(require_target=False)
		return captured[0]
	# 2026-12-27
	# "Preserve persistent CDP mux in GuardedCdp preflight":
	# https://github.com/dmitry-ai/harness/issues/1078
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			guard = self._build_guard(Path(td))
			self.assertIsNone(self._capture_preflight_cdp_call(guard))
	# 2026-12-27
	# "Preserve persistent CDP mux in GuardedCdp preflight":
	# https://github.com/dmitry-ai/harness/issues/1078
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		# @used-by :meth:`T88.t2()`
		def custom_call(_url, _method, _params):
			return {}
		with tempfile.TemporaryDirectory() as td:
			guard = self._build_guard(Path(td), cdp_call=custom_call)
			self.assertIs(custom_call, self._capture_preflight_cdp_call(guard))
	# 2026-12-27
	# "Preserve persistent CDP mux in GuardedCdp preflight":
	# https://github.com/dmitry-ai/harness/issues/1078
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		# @used-by :meth:`T88.t3()`
		def patched_call(_url, _method, _params):
			return {}
		with tempfile.TemporaryDirectory() as td:
			guard = self._build_guard(Path(td))
			guard.call_native = patched_call
			self.assertIs(patched_call, self._capture_preflight_cdp_call(guard))
	# 2026-12-27
	# "Isolate CDP agent targets in dedicated Chrome windows":
	# https://github.com/dmitry-ai/harness/issues/1103
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		p1 = DedicatedWindowTargetCreator.create_target_params('https://example.org', background=True, verified_ctx='ctx-1')
		self.assertEqual({'background': True, 'browserContextId': 'ctx-1', 'newWindow': True, 'url': 'https://example.org'}, p1)
		p2 = DedicatedWindowTargetCreator.create_target_params('https://example.org', background=False)
		self.assertEqual({'newWindow': True, 'url': 'https://example.org'}, p2)
		with tempfile.TemporaryDirectory() as td:
			guard = self._build_guard(Path(td))
			gp = guard._GuardedCdp__create_params('https://example.org', True, True, 'ctx-2')
			self.assertTrue(gp.get('newWindow'))
			self.assertTrue(gp.get('background'))
			self.assertEqual('ctx-2', gp.get('browserContextId'))
	# 2026-12-27
	# "Isolate CDP agent targets in dedicated Chrome windows":
	# https://github.com/dmitry-ai/harness/issues/1103
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			guard = self._build_guard(Path(td))
			mux = Mock()
			mux.send.return_value = {'targetId': 'win-tid-1'}
			rep_anchor = {'endpoint': 'http://127.0.0.1:9222', 'target_profile': {'anchor_target_id': 'anc-1', 'browser_context_id': 'ctx-1', 'secondary_profile': False}}
			with patch.object(guard, '_GuardedCdp__broker_create_tab', return_value=('m2a-tid', 77)) as spy_b:
				res = guard._GuardedCdp__create_auth_target(mux, rep_anchor, 'https://example.org')
			self.assertEqual(('m2a-tid', 77, 'm2a_extension_background_tab'), res)
			self.assertEqual(0, mux.send.call_count)
			self.assertEqual(1, spy_b.call_count)
			rep_no_anchor = {'endpoint': 'http://127.0.0.1:9222', 'target_profile': {'browser_context_id': 'ctx-1', 'secondary_profile': False}}
			res2 = guard._GuardedCdp__create_auth_target(mux, rep_no_anchor, 'https://example.org')
			self.assertEqual(('win-tid-1', None, 'dedicated_window_target'), res2)
			self.assertTrue(mux.send.call_args[0][1].get('newWindow'))
	# 2026-12-27
	# "Isolate CDP agent targets in dedicated Chrome windows":
	# https://github.com/dmitry-ai/harness/issues/1103
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		seen: list[str] = []
		mux = Mock()
		# @used-by :meth:`T88.t6()`
		def fake_send(method, params=None, **_kw):
			if 'Page.getFrameTree' == method:
				r = {'frameTree': {'frame': {'id': 'f1'}}}
			elif 'Page.createIsolatedWorld' == method:
				r = {'executionContextId': 9}
			else:
				if 'Runtime.evaluate' == method:
					seen.append(str((params or {}).get('expression') or ''))
				r = {'result': {'value': None}}
			return r
		mux.attach_target.return_value = 'sid-1'
		mux.send.side_effect = fake_send
		OpenerTabCreator(mux, lambda _u: [], 'ctx-1', 'https://example.org', 'http://127.0.0.1:9222')._OpenerTabCreator__open('op-1', 'about:blank#n')
		self.assertEqual(1, len(seen))
		self.assertIn('popup=yes', seen[0])
	# 2026-12-27
	# "Isolate CDP agent targets in dedicated Chrome windows":
	# https://github.com/dmitry-ai/harness/issues/1103
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		sent: list[dict] = []
		# @used-by :meth:`T88.t7()`
		def fake_cdp(_ws, method, params):
			if 'Target.createTarget' == method:
				sent.append(dict(params))
				r = {'targetId': 'cdp-win-1'}
			elif 'Target.attachToTarget' == method:
				r = {'sessionId': 's1'}
			elif 'Runtime.evaluate' == method:
				r = {'result': {'value': {'html': '<html><body>ok</body></html>', 'readyState': 'complete', 'textLen': 2, 'title': 't', 'url': 'https://example.org'}}}
			else:
				r = {'success': True}
			return r
		with tempfile.TemporaryDirectory() as td:
			col = CdpDomCollector(Path(td), 'https://example.org', cdp_call=fake_cdp, http_get=lambda _u: [])
			col._CdpDomCollector__capture_via_cdp('ws://127.0.0.1:9222/b', 'http://127.0.0.1:9222', set(), lambda _u: [], {})
		self.assertTrue(sent and sent[0].get('newWindow') and sent[0].get('background'))
	# 2026-12-27
	# "Isolate CDP agent targets in dedicated Chrome windows":
	# https://github.com/dmitry-ai/harness/issues/1103
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		mux, guard = (Mock(), Mock())
		guard._broker_create_tab.return_value = ('j-tid', 88)
		guard.session = {'profile': {'path': 'C:/ChromeU'}}
		ext = JobExtractor('~0123456789abcdef01')
		with patch('Df.Harness.Upwork.JobExtractor.AnchorExtensionJunction.restore') as spy_r:
			self.assertEqual(('j-tid', 88), ext._JobExtractor__create_temp_tab(guard, mux, True, 'anc-1', 'ctx-1', 'https://www.upwork.com/jobs/~0123456789abcdef01', 'http://127.0.0.1:9222'))
			self.assertEqual(0, spy_r.call_count)
		self.assertEqual(0, mux.send.call_count)
		mux.send.return_value = {'targetId': 'j-win-2'}
		self.assertEqual(('j-win-2', None), ext._JobExtractor__create_temp_tab(guard, mux, True, None, 'ctx-1', 'https://www.upwork.com/jobs/~0123456789abcdef01', 'http://127.0.0.1:9222'))
		self.assertTrue(mux.send.call_args[0][1].get('newWindow'))
	# 2026-12-27
	# "Isolate CDP agent targets in dedicated Chrome windows":
	# https://github.com/dmitry-ai/harness/issues/1103
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		order: list[str] = []
		mux = Mock()
		mux.send.side_effect = lambda _m, _p: (order.append('direct'), (_ for _ in ()).throw(RuntimeError('direct off')))[1]
		cbs = {'broker': lambda: (order.append('broker'), (_ for _ in ()).throw(RuntimeError('broker off')))[1], 'opener': lambda: (order.append('opener'), ('op-tid', None))[1], 'restore_anchor': lambda: order.append('restore')}
		res = DedicatedWindowTargetCreator.create_isolated_target(mux, 'https://example.org', {'anchor_tid': 'anc-1', 'in_default': True, 'verified_ctx': 'ctx-3'}, callbacks=cbs)
		self.assertEqual(('op-tid', None, 'default_opener_tab'), res)
		self.assertEqual(['broker', 'direct', 'restore', 'opener'], order)
		with tempfile.TemporaryDirectory() as td:
			guard = self._build_guard(Path(td))
			seen_cb: list = []
			patched = lambda _ws, _m, _p: {'targetId': 'nat-1'}
			guard.call_native = patched
			rep = {'browser': {'websocket_url': 'ws://127.0.0.1:9222/b'}, 'endpoint': 'http://127.0.0.1:9222', 'target': {'id': 'old'}, 'target_profile': {'anchor_target_id': 'anc-9', 'browser_context_id': 'ctx-9', 'secondary_profile': False}}
			with patch('Df.Harness.Text.Browser.GuardedCdp.CdpSession', side_effect=lambda *_a, **kw: (seen_cb.append(kw.get('cdp_call')), Mock(__enter__=lambda s: mux, __exit__=lambda *_e: None))[1]), patch.object(guard, '_GuardedCdp__broker_create_tab', return_value=('brok-tid', 55)):
				self.assertEqual(('brok-tid', 55), guard._GuardedCdp__create_target_id(rep, 'https://example.org', True, False))
			self.assertEqual([patched], seen_cb)
	# 2026-12-27
	# "Isolate CDP agent targets in dedicated Chrome windows":
	# https://github.com/dmitry-ai/harness/issues/1103
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		tp = {'browser_context_id': 'ctx-1', 'chrome_profile': 'Default', 'secondary_profile': False}
		auth_data = {'session_id': 'chrome-default', 'target_mode': 'dedicated_window_target', 'target_profile': tp}
		auth_meta = {'cdp_identity': 'id-1', 'cdp_identity_sha256': 'sha-1', 'request_scope': 'CDP-session:chrome-default', 'target_profile': tp}
		self.assertTrue(SourceEvaluator._SourceEvaluator__dom_mode_auth(auth_data, auth_meta, {'session_id': 'chrome-default'}, 'id-1', 'sha-1'))
		pub_data = {'session_id': None, 'target_mode': 'dedicated_window_target', 'target_profile': None}
		pub_meta = {'cdp_identity': 'id-2', 'cdp_identity_sha256': 'sha-2', 'request_scope': 'public-cdp'}
		self.assertTrue(SourceEvaluator._SourceEvaluator__dom_mode_public(pub_data, pub_meta, {}, 'id-2', 'sha-2'))
	# 2026-12-27
	# "Isolate CDP agent targets in dedicated Chrome windows":
	# https://github.com/dmitry-ai/harness/issues/1103
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			guard, calls = (self._build_guard(Path(td)), [])
			guard.call_native = lambda _ws, m, p: (calls.append((m, dict(p))), {'targetId': f'dir-{len(calls)}'})[1]
			rep = {'browser': {'websocket_url': 'ws://127.0.0.1:9222/b'}, 'endpoint': 'http://127.0.0.1:9222', 'target': {'id': 'old'}, 'target_profile': {'browser_context_id': 'ctx-9', 'secondary_profile': False}}
			self.assertEqual(('dir-1', None), guard._GuardedCdp__create_target_id(rep, 'https://example.org', False, False))
			self.assertEqual([('Target.createTarget', {'browserContextId': 'ctx-9', 'newWindow': True, 'url': 'https://example.org'})], calls)
			rep2 = {**rep, 'target_profile': {**rep['target_profile'], 'anchor_target_id': 'anc-9'}}
			with patch.object(guard, '_GuardedCdp__broker_create_tab', side_effect=RuntimeError('broker down')):
				self.assertEqual(('dir-2', None), guard._GuardedCdp__create_target_id(rep2, 'https://example.org/2', True, False))
			self.assertEqual(('Target.createTarget', {'background': True, 'browserContextId': 'ctx-9', 'newWindow': True, 'url': 'https://example.org/2'}), calls[1])
	# 2026-12-27
	# "Isolate CDP agent targets in dedicated Chrome windows":
	# https://github.com/dmitry-ai/harness/issues/1103
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		mux = Mock()
		mux.send.side_effect = RuntimeError('direct fail')
		with self.assertRaises(PermissionError):
			DedicatedWindowTargetCreator.create_isolated_target(mux, 'https://example.org', {'allow_opener': False, 'in_default': True, 'verified_ctx': 'ctx-1'})
		with self.assertRaises(PermissionError):
			DedicatedWindowTargetCreator.create_isolated_target(mux, 'https://example.org', {'in_default': False, 'verified_ctx': 'ctx-1'})
		with self.assertRaises(RuntimeError):
			DedicatedWindowTargetCreator.create_isolated_target(mux, 'https://example.org', {'in_default': True, 'verified_ctx': None})
	# 2026-12-30
	# "Add GuardedCdp browser-interact CLI for declarative authenticated actions":
	# https://github.com/dmitry-ai/harness/issues/1325
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		calls, sleeps, wait_seq = ([], [], [RuntimeError('CDP Runtime.evaluate error: Execution context was destroyed'), {'result': {'value': {'blank': True, 'found': True}}}, {'result': {'value': {'blank': False, 'found': True}}}])
		# @used-by :meth:`T88.t13()`
		def fake_cdp(_url, method, params):
			calls.append((method, params))
			if 'Runtime.evaluate' == method and 'about:blank' in params.get('expression', ''):
				nxt = wait_seq.pop(0)
				if isinstance(nxt, Exception):
					raise nxt
				r = nxt
			else:
				r = {'targetId': 'tid-1'} if 'Target.createTarget' == method else {'sessionId': 'sid-1'} if 'Target.attachToTarget' == method else {'result': {'value': {'ok': True, 'value': 'FILLED'}}} if 'Runtime.evaluate' == method else {'success': True}
			return r
		report = {'valid': True, 'endpoint': 'http://127.0.0.1:9222', 'browser': {'websocket_url': 'ws://127.0.0.1:9222/devtools/browser/1', 'product': 'Chrome'}, 'profile': {'status': 'verified'}, 'target': {'status': 'omitted'}, 'target_profile': {'secondary_profile': False}, 'issues': []}
		with tempfile.TemporaryDirectory() as td, patch('Df.Harness.Text.Browser.GuardedCdp.PreflightChecker', return_value=SimpleNamespace(check=lambda: report)):
			guard = self._build_interact_guard(Path(td), fake_cdp)
			steps = [{'action': 'wait', 'selector': 'input[aria-label="Add"]', 'timeout_ms': 500}, {'action': 'fill', 'selector': 'textarea.note', 'value': 0}, {'action': 'keydown', 'selector': 'input[aria-label="Add"]', 'key': 'Enter', 'wait_ms': 100}, {'action': 'click', 'selector': 'div[jsname="x8hlje"]', 'wait_ms': 200}, {'action': 'read', 'selector': 'div[data-item-value="ngp.lo"]'}]
			res = BrowserInteractor(guard=guard, sleep_fn=sleeps.append).run('https://example.org/settings', steps)
		evals = [p['expression'] for m, p in calls if 'Runtime.evaluate' == m]
		self.assertTrue(res['valid'])
		self.assertEqual([0.15, 0.15, 0.1, 0.2], sleeps)
		self.assertIn('Object.getPrototypeOf(e)', evals[3])
		self.assertEqual('Target.closeTarget', calls[-1][0])
	# 2026-12-30
	# "Add GuardedCdp browser-interact CLI for declarative authenticated actions":
	# https://github.com/dmitry-ai/harness/issues/1325
	# @used-by :mod:`unittest`
	def t14(self) -> None:
		calls = []
		# @used-by :meth:`T88.t14()`
		def fail_cdp(_url, method, _params):
			calls.append(method)
			if 'Runtime.evaluate' == method:
				raise RuntimeError('eval boom')
			return {'targetId': 'tid-1'} if 'Target.createTarget' == method else {'sessionId': 'sid-1'} if 'Target.attachToTarget' == method else {'success': True}
		report = {'valid': True, 'endpoint': 'http://127.0.0.1:9222', 'browser': {'websocket_url': 'ws://127.0.0.1:9222/devtools/browser/1', 'product': 'Chrome'}, 'profile': {'status': 'verified'}, 'target': {'status': 'omitted'}, 'target_profile': {'secondary_profile': False}, 'issues': []}
		with tempfile.TemporaryDirectory() as td, patch('Df.Harness.Text.Browser.GuardedCdp.PreflightChecker', return_value=SimpleNamespace(check=lambda: report)):
			guard = self._build_interact_guard(Path(td), fail_cdp)
			with self.assertRaises(RuntimeError):
				BrowserInteractor(guard=guard).run('https://example.org/settings', [{'action': 'click', 'selector': '#save'}])
		self.assertIn('Target.detachFromTarget', calls)
		self.assertEqual('Target.closeTarget', calls[-1])
	# 2026-12-30
	# "Add GuardedCdp browser-interact CLI for declarative authenticated actions":
	# https://github.com/dmitry-ai/harness/issues/1325
	# @used-by :mod:`unittest`
	def t15(self) -> None:
		from Df.Harness.lib.cli_registry_defs import REGISTRY, dfh_ensure_builtin_plugins
		guard = Mock()
		bad = ([{'action': 'eval_raw', 'selector': 'body'}], [{'action': 'wait', 'selector': '#x', 'timeout_ms': 0}], [{'action': 'wait', 'selector': '#x', 'timeout_ms': 15000}], [{'action': 'click', 'selector': '#x', 'wait_ms': -1}], [{'action': 'keydown', 'selector': '#x', 'key_code': True}])
		for steps in bad:
			with self.assertRaises(ValueError):
				BrowserInteractor(guard=guard).run('https://example.org/settings', steps)
		guard.authenticated_session.assert_not_called()
		dfh_ensure_builtin_plugins('browser-interact')
		self.assertIn('browser-interact', REGISTRY)
		with tempfile.TemporaryDirectory() as td, patch('Df.Harness.Text.Browser.GuardedCdp.GuardedCdp', return_value=guard), patch.object(BrowserInteractor, 'run', return_value={'steps': [], 'target_id': 't1', 'url': 'https://example.org', 'valid': True}):
			sf = Path(td) / 'steps.json'
			sf.write_text('[{"action":"read","selector":"h1"}]', encoding='utf-8')
			out = BrowserInteractor.exec_cli(SimpleNamespace(chrome_profile='Default', consume_input=True, project=Path(td), session_id='chrome-default', steps_file=sf, url='https://example.org'))
			self.assertTrue(out['valid'] and (not sf.exists()))