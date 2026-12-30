# 2026-11-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from copy import deepcopy
import json
import os
import subprocess
from Df.Harness.TestRunner.ProcessTree import ProcessTree
# 2026-12-30
# "Extract browser CDP client and mux session inline Node.js blobs into native ESM modules":
# https://github.com/dmitry-ai/harness/issues/1379
from Df.Harness.lib.browser import CDP_MUX_SESSION_SCRIPT, dfh_node_binary
from agent_tools.runtime import settings
# 2026-11-27 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
class CdpSession:
	# @used-by :meth:`Df.Harness.Deploy.StorefrontVerifier.StorefrontVerifier.cdp_console_probe()`
	# @used-by :meth:`Df.Harness.Text.Browser.AnchorStatusChecker.AnchorStatusChecker.__bind_anchor()`
	# @used-by :meth:`Df.Harness.Text.Browser.AnchorStatusChecker.AnchorStatusChecker.__init_sentinel()`
	# @used-by :meth:`Df.Harness.Text.Browser.CdpDomCollector.CdpDomCollector.__capture_via_cdp()`
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeWindowSnapshot.ChromeWindowSnapshot.__close_via_cdp()`
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeWindowSnapshot.ChromeWindowSnapshot.__verify_cdp_browser()`
	# @used-by :meth:`Df.Harness.Text.Browser.GuardedCdp.GuardedCdp.__create_target_id()`
	# @used-by :meth:`Df.Harness.Text.Browser.GuardedCdp.GuardedCdp.authenticated_batch()`
	# @used-by :meth:`Df.Harness.Text.Browser.GuardedCdp.GuardedCdp.authenticated_session()`
	# @used-by :meth:`Df.Harness.Text.Browser.GuardedCdp.GuardedCdp.capture_authenticated_dom()`
	# @used-by :meth:`Df.Harness.Text.Browser.HeadlessDomCollector.HeadlessDomCollector.__capture_in_shell()`
	# @used-by :meth:`Df.Harness.Text.Browser.PreflightChecker.PreflightChecker.__mux()`
	# @used-by :meth:`Df.Harness.Upwork.JobExtractor.JobExtractor.__run_mux()`
	# @used-by tests/161–180/167.py::T167::t1
	# @used-by tests/161–180/167.py::T167::t8
	# @used-by tests/161–180/167.py::T167::t9
	# @used-by tests/1–20/5.py::T5::t14
	def __init__(self, browser_ws, config=None, *, cdp_call=None):
		self.browser_ws = browser_ws
		self.config = settings() if None is config else config
		self.__override = cdp_call
		self.__proc = None
		self.__req_id = 0
		self.__session_targets = {}
		# 2026-12-30
		# "Verify browser console errors in StorefrontVerifier":
		# https://github.com/dmitry-ai/harness/issues/1320
		self.__dropped_events = 0
		self.__error_only = False
		self.__event_cap = 512
		self.__event_methods: frozenset[str] = frozenset()
		self.__event_sid: str | None = None
		self.__events: list[dict] = []
		self.__req_urls: dict[str, str] = {}
	# @used-by :meth:`Df.Harness.Deploy.StorefrontVerifier.StorefrontVerifier.cdp_console_probe()`
	# @used-by :meth:`Df.Harness.Text.Browser.AnchorStatusChecker.AnchorStatusChecker.__bind_anchor()`
	# @used-by :meth:`Df.Harness.Text.Browser.AnchorStatusChecker.AnchorStatusChecker.__init_sentinel()`
	# @used-by :meth:`Df.Harness.Text.Browser.CdpDomCollector.CdpDomCollector.__capture_via_cdp()`
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeWindowSnapshot.ChromeWindowSnapshot.__close_via_cdp()`
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeWindowSnapshot.ChromeWindowSnapshot.__verify_cdp_browser()`
	# @used-by :meth:`Df.Harness.Text.Browser.GuardedCdp.GuardedCdp.__create_target_id()`
	# @used-by :meth:`Df.Harness.Text.Browser.GuardedCdp.GuardedCdp.authenticated_batch()`
	# @used-by :meth:`Df.Harness.Text.Browser.GuardedCdp.GuardedCdp.authenticated_session()`
	# @used-by :meth:`Df.Harness.Text.Browser.GuardedCdp.GuardedCdp.capture_authenticated_dom()`
	# @used-by :meth:`Df.Harness.Text.Browser.HeadlessDomCollector.HeadlessDomCollector.__capture_in_shell()`
	# @used-by :meth:`Df.Harness.Text.Browser.PreflightChecker.PreflightChecker.__mux()`
	# @used-by :meth:`Df.Harness.Upwork.JobExtractor.JobExtractor.__run_mux()`
	# @used-by tests/161–180/167.py::T167::t1
	# @used-by tests/161–180/167.py::T167::t8
	# @used-by tests/161–180/167.py::T167::t9
	# @used-by tests/1–20/5.py::T5::t14
	def __enter__(self):
		if None is self.__override:
			node = dfh_node_binary(self.config)
			if not node:
				raise ValueError('Configure a Node runtime for the persistent CDP session')
			# 2026-12-30
			# "Extract browser CDP client and mux session inline Node.js blobs into native ESM modules":
			# https://github.com/dmitry-ai/harness/issues/1379
			self.__proc = subprocess.Popen([node, str(CDP_MUX_SESSION_SCRIPT)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding='utf-8', bufsize=1, env={**os.environ, 'HARNESS_CDP_WS': self.browser_ws}, **ProcessTree.normal_popen_kwargs())
			# 2026-12-29
			# "Enforce try-finally subprocess teardown in WatchdogRunner, PytestWorkstealRunner, and CdpSession":
			# https://github.com/dmitry-ai/harness/issues/1238
			try:
				ready_line = self.__proc.stdout.readline() if self.__proc.stdout else ''
				if not ready_line.strip():
					err = self.__proc.stderr.read().strip() if self.__proc.stderr else 'no ready signal'
					raise RuntimeError('CDP session startup failed: ' + err)
				ready_obj = json.loads(ready_line)
				if not isinstance(ready_obj, dict) or not ready_obj.get('ready'):
					raise RuntimeError('CDP session did not report ready')
			except BaseException:
				self.close()
				raise
		return self
	# @used-by :meth:`Df.Harness.Deploy.StorefrontVerifier.StorefrontVerifier.cdp_console_probe()`
	# @used-by :meth:`Df.Harness.Text.Browser.AnchorStatusChecker.AnchorStatusChecker.__bind_anchor()`
	# @used-by :meth:`Df.Harness.Text.Browser.AnchorStatusChecker.AnchorStatusChecker.__init_sentinel()`
	# @used-by :meth:`Df.Harness.Text.Browser.CdpDomCollector.CdpDomCollector.__capture_via_cdp()`
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeWindowSnapshot.ChromeWindowSnapshot.__close_via_cdp()`
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeWindowSnapshot.ChromeWindowSnapshot.__verify_cdp_browser()`
	# @used-by :meth:`Df.Harness.Text.Browser.GuardedCdp.GuardedCdp.__create_target_id()`
	# @used-by :meth:`Df.Harness.Text.Browser.GuardedCdp.GuardedCdp.authenticated_batch()`
	# @used-by :meth:`Df.Harness.Text.Browser.GuardedCdp.GuardedCdp.authenticated_session()`
	# @used-by :meth:`Df.Harness.Text.Browser.GuardedCdp.GuardedCdp.capture_authenticated_dom()`
	# @used-by :meth:`Df.Harness.Text.Browser.HeadlessDomCollector.HeadlessDomCollector.__capture_in_shell()`
	# @used-by :meth:`Df.Harness.Text.Browser.PreflightChecker.PreflightChecker.__mux()`
	# @used-by :meth:`Df.Harness.Upwork.JobExtractor.JobExtractor.__run_mux()`
	# @used-by tests/161–180/167.py::T167::t1
	# @used-by tests/161–180/167.py::T167::t8
	# @used-by tests/161–180/167.py::T167::t9
	def __exit__(self, exc_type, exc, tb):
		self.close()
		return False
	# 2026-12-30
	# "Verify browser console errors in StorefrontVerifier":
	# https://github.com/dmitry-ai/harness/issues/1320
	# @used-by :meth:`CdpSession.__read_reply()`
	# @used-by :meth:`CdpSession.drain_events()`
	def __buffer_event(self, msg) -> None:
		if isinstance(msg, dict) and msg.get('event') in self.__event_methods and ((not self.__event_sid) or msg.get('sessionId') == self.__event_sid):
			params = msg.get('params') if isinstance(msg.get('params'), dict) else {}
			kept = CdpSession.__filter_error_event(msg['event'], params, self.__req_urls) if self.__error_only else params
			if None is not kept:
				if self.__event_cap > len(self.__events):
					self.__events.append({'event': msg['event'], 'params': kept, 'sessionId': str(msg.get('sessionId') or '')})
				else:
					self.__dropped_events += 1
	# @used-by :meth:`CdpSession.close()`
	def __close_streams(self, proc) -> None:
		for stream in (proc.stdin, proc.stdout, proc.stderr):
			if None is not stream:
				try:
					stream.close()
				except OSError:
					pass
	# @used-by :meth:`CdpSession.enable_events()`
	# @used-by :meth:`CdpSession.send()`
	def __read_reply(self, method: str, rid: int):
		while True:
			line = self.__proc.stdout.readline()
			if not line:
				err_tail = self.__proc.stderr.read().strip() if self.__proc.stderr else ''
				tail = err_tail or 'EOF'
				raise RuntimeError(f'CDP session closed during {method}: {tail}')
			msg = json.loads(line)
			# 2026-12-30
			# "Verify browser console errors in StorefrontVerifier":
			# https://github.com/dmitry-ai/harness/issues/1320
			if isinstance(msg, dict):
				if 'event' in msg:
					self.__buffer_event(msg)
				elif msg.get('req_id') == rid:
					if 'error' in msg:
						raise RuntimeError(f'CDP {method} error: ' + json.dumps(msg['error']))
					r = msg.get('result', {})
					break
		return r
	# 2026-12-30
	# "Verify browser console errors in StorefrontVerifier":
	# https://github.com/dmitry-ai/harness/issues/1320
	# @used-by :meth:`CdpSession.close()`
	# @used-by :meth:`CdpSession.enable_events()`
	def __reset_event_state(self, methods: frozenset[str]=frozenset(), sid: str | None=None, error_only: bool=False) -> None:
		self.__dropped_events, self.__error_only = (0, error_only)
		self.__event_methods, self.__event_sid = (methods, sid)
		self.__events.clear()
		self.__req_urls.clear()
	# @used-by :meth:`Df.Harness.Text.Browser.AnchorStatusChecker.AnchorStatusChecker.__set_sentinel_cookie()`
	# @used-by :meth:`Df.Harness.Text.Browser.CdpDomCollector.CdpDomCollector.__capture_via_cdp()`
	# @used-by :meth:`Df.Harness.Text.Browser.GuardedCdp.GuardedCdp.__poll_target()`
	# @used-by :meth:`Df.Harness.Text.Browser.GuardedCdp.GuardedCdp.authenticated_session()`
	# @used-by :meth:`Df.Harness.Text.Browser.HeadlessDomCollector.HeadlessDomCollector.__capture_in_shell()`
	# @used-by :meth:`Df.Harness.Upwork.JobExtractor.JobExtractor.__run_captured_session()`
	def attach_target(self, target_id, *, fallback_ws=None):
		res = self.send('Target.attachToTarget', {'targetId': target_id, 'flatten': True})
		sid = res.get('sessionId') if isinstance(res, dict) else None
		if isinstance(sid, str) and sid:
			self.__session_targets[sid] = fallback_ws or f'{self.browser_ws}#session={sid}'
			r = sid
		elif None is not self.__override and fallback_ws:
			fake_sid = f'compat:{target_id}'
			self.__session_targets[fake_sid] = fallback_ws
			r = fake_sid
		else:
			raise RuntimeError(f'CDP Target.attachToTarget did not return a sessionId for {target_id}')
		return r
	# @used-by :meth:`CdpSession.__enter__()`
	# @used-by :meth:`CdpSession.__exit__()`
	def close(self):
		proc = self.__proc
		self.__proc = None
		# 2026-12-30
		# "Verify browser console errors in StorefrontVerifier":
		# https://github.com/dmitry-ai/harness/issues/1320
		self.__reset_event_state()
		if None is not proc:
			# 2026-12-29
			# "Enforce try-finally subprocess teardown in WatchdogRunner, PytestWorkstealRunner, and CdpSession":
			# https://github.com/dmitry-ai/harness/issues/1238
			try:
				CdpSession.__send_close(proc)
				try:
					proc.wait(timeout=3)
				except subprocess.TimeoutExpired:
					pass
			finally:
				try:
					if None is proc.poll():
						ProcessTree(proc).kill()
				finally:
					self.__close_streams(proc)
	# @used-by :meth:`Df.Harness.Text.Browser.AnchorStatusChecker.AnchorStatusChecker.__set_sentinel_cookie()`
	# @used-by :meth:`Df.Harness.Text.Browser.CdpDomCollector.CdpDomCollector.__capture_via_cdp()`
	# @used-by :meth:`Df.Harness.Text.Browser.GuardedCdp.GuardedCdp.__poll_target()`
	# @used-by :meth:`Df.Harness.Text.Browser.GuardedCdp.GuardedCdp.authenticated_session()`
	# @used-by :meth:`Df.Harness.Text.Browser.HeadlessDomCollector.HeadlessDomCollector.__capture_in_shell()`
	# @used-by :meth:`Df.Harness.Upwork.JobExtractor.JobExtractor.__run_captured_session()`
	def detach_target(self, session_id):
		if isinstance(session_id, str) and session_id and (not session_id.startswith('compat:')):
			try:
				self.send('Target.detachFromTarget', {'sessionId': session_id})
			except Exception:
				pass
		self.__session_targets.pop(session_id, None)
	# 2026-12-30
	# "Verify browser console errors in StorefrontVerifier":
	# https://github.com/dmitry-ai/harness/issues/1320
	# @used-by tests/161–180/167.py::T167::t1
	# @used-by tests/161–180/167.py::T167::t8
	def drain_events(self) -> list[dict]:
		if None is not self.__override:
			target_url = self.__session_targets.get(self.__event_sid, self.browser_ws) if self.__event_sid else self.browser_ws
			res = self.__override(target_url, '__drain_events__', {'event_methods': sorted(self.__event_methods), 'sessionId': self.__event_sid or ''})
			for ev in (res.get('events') if isinstance(res, dict) and isinstance(res.get('events'), list) else ()):
				self.__buffer_event(ev)
		r = list(self.__events)
		self.__events.clear()
		return r
	# 2026-12-30
	# "Verify browser console errors in StorefrontVerifier":
	# https://github.com/dmitry-ai/harness/issues/1320
	# @used-by tests/161–180/167.py::T167::t8
	@property
	def dropped_events(self) -> int:
		return self.__dropped_events
	# 2026-12-30
	# "Verify browser console errors in StorefrontVerifier":
	# https://github.com/dmitry-ai/harness/issues/1320
	# @used-by tests/161–180/167.py::T167::t1
	# @used-by tests/161–180/167.py::T167::t8
	def enable_events(self, methods, *, session_id=None, max_events=512, error_only=False) -> dict:
		clean = frozenset((str(m).strip() for m in (methods or ()) if str(m or '').strip()))
		if not clean:
			raise ValueError('enable_events requires a non-empty methods allowlist')
		self.__event_cap = max(1, min(int(max_events), 4096))
		self.__reset_event_state(clean, str(session_id or '').strip() or None, bool(error_only))
		if None is not self.__override:
			target_url = self.__session_targets.get(self.__event_sid, self.browser_ws) if self.__event_sid else self.browser_ws
			res = self.__override(target_url, '__subscribe_events__', {'error_only': self.__error_only, 'event_methods': sorted(clean), 'sessionId': self.__event_sid or ''})
			r = res if isinstance(res, dict) else {'subscribed': True}
		else:
			if None is self.__proc or None is self.__proc.stdin or None is self.__proc.stdout:
				raise RuntimeError('Persistent CDP session is not open')
			self.__req_id += 1
			wire = {'error_only': self.__error_only, 'event_methods': sorted(clean), 'req_id': self.__req_id, 'subscribe_events': True, **({'sessionId': self.__event_sid} if self.__event_sid else {})}
			self.__proc.stdin.write(json.dumps(wire) + '\n')
			self.__proc.stdin.flush()
			r = self.__read_reply('__subscribe_events__', self.__req_id)
		return r
	# @used-by :meth:`CdpSession.attach_target()`
	# @used-by :meth:`CdpSession.detach_target()`
	# @used-by :meth:`Df.Harness.Text.Browser.AnchorStatusChecker.AnchorStatusChecker.__set_sentinel_cookie()`
	# @used-by :meth:`Df.Harness.Text.Browser.CdpDomCollector.CdpDomCollector.__close_target()`
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeWindowSnapshot.ChromeWindowSnapshot.__close_via_cdp()`
	# @used-by :meth:`Df.Harness.Text.Browser.GuardedCdp.GuardedCdp.authenticated_session()`
	# @used-by :meth:`Df.Harness.Text.Browser.HeadlessDomCollector.HeadlessDomCollector.__capture_in_shell()`
	# @used-by :meth:`Df.Harness.Text.Browser.HeadlessDomCollector.HeadlessDomCollector.__create_context()`
	# @used-by :meth:`Df.Harness.Text.Browser.HeadlessDomCollector.HeadlessDomCollector.__dispose_target()`
	def send(self, method, params=None, *, session_id=None, timeout_ms=12000):
		params = deepcopy(params or {})
		if None is not self.__override:
			target_url = self.__session_targets.get(session_id, self.browser_ws) if session_id else self.browser_ws
			r = self.__override(target_url, method, params)
		else:
			if None is self.__proc or None is self.__proc.stdin or None is self.__proc.stdout:
				raise RuntimeError('Persistent CDP session is not open')
			self.__req_id += 1
			wire = {'req_id': self.__req_id, 'method': method, 'params': params, 'timeout_ms': int(timeout_ms)}
			if session_id:
				wire['sessionId'] = session_id
			self.__proc.stdin.write(json.dumps(wire) + '\n')
			self.__proc.stdin.flush()
			r = self.__read_reply(method, self.__req_id)
		return r
	# 2026-12-30
	# "Verify browser console errors in StorefrontVerifier":
	# https://github.com/dmitry-ai/harness/issues/1320
	# @used-by :meth:`CdpSession.__buffer_event()`
	@staticmethod
	def __filter_error_event(method: str, params: dict, req_urls: dict[str, str]) -> dict | None:
		if method.startswith('Network.'):
			r: dict | None = CdpSession.__filter_network_event(method, params, req_urls)
		elif 'Runtime.consoleAPICalled' == method:
			r = params if 'error' == params.get('type') else None
		elif 'Log.entryAdded' == method:
			r = params if 'error' == (params.get('entry') or {}).get('level') else None
		else:
			r = params
		return r
	# 2026-12-30
	# "Verify browser console errors in StorefrontVerifier":
	# https://github.com/dmitry-ai/harness/issues/1320
	# @used-by :meth:`CdpSession.__filter_error_event()`
	@staticmethod
	def __filter_network_event(method: str, params: dict, req_urls: dict[str, str]) -> dict | None:
		rid = str(params.get('requestId') or '')
		if 'Network.requestWillBeSent' == method:
			CdpSession.__record_req_url(rid, params, req_urls)
			r: dict | None = None
		elif 'Network.responseReceived' == method:
			req_urls.pop(rid, None)
			r = params if 400 <= int((params.get('response') or {}).get('status') or 0) else None
		elif 'Network.loadingFailed' == method:
			u = str(params.get('url') or '') or req_urls.pop(rid, '')
			r = None if params.get('canceled') else ({**params, 'url': u} if u else params)
		else:
			r = params
		return r
	# 2026-12-30
	# "Verify browser console errors in StorefrontVerifier":
	# https://github.com/dmitry-ai/harness/issues/1320
	# @used-by :meth:`CdpSession.__filter_network_event()`
	@staticmethod
	def __record_req_url(rid: str, params: dict, req_urls: dict[str, str]) -> None:
		u = str((params.get('request') or {}).get('url') or '')
		if rid and u:
			if 2048 <= len(req_urls):
				req_urls.pop(next(iter(req_urls)), None)
			req_urls[rid] = u
	# 2026-12-29
	# "Enforce try-finally subprocess teardown in WatchdogRunner, PytestWorkstealRunner, and CdpSession":
	# https://github.com/dmitry-ai/harness/issues/1238
	# @used-by :meth:`CdpSession.close()`
	@staticmethod
	def __send_close(proc) -> None:
		if None is proc.poll() and proc.stdin and (not proc.stdin.closed):
			try:
				proc.stdin.write(json.dumps({'close': True}) + '\n')
				proc.stdin.flush()
			except OSError:
				pass
