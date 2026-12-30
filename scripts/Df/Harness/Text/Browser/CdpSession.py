# 2026-11-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from copy import deepcopy
import json
import os
import subprocess
from Df.Harness.TestRunner.ProcessTree import ProcessTree
from Df.Harness.lib.browser import NODE_MUX_SESSION, dfh_node_binary
from agent_tools.runtime import settings
# 2026-11-27 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
class CdpSession:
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
	# @used-by tests/1–20/5.py::T5::t14
	def __init__(self, browser_ws, config=None, *, cdp_call=None):
		self.browser_ws = browser_ws
		self.config = settings() if None is config else config
		self.__override = cdp_call
		self.__proc = None
		self.__req_id = 0
		self.__session_targets = {}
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
	# @used-by tests/1–20/5.py::T5::t14
	def __enter__(self):
		if None is self.__override:
			node = dfh_node_binary(self.config)
			if not node:
				raise ValueError('Configure a Node runtime for the persistent CDP session')
			self.__proc = subprocess.Popen([node, '--input-type=module', '-e', NODE_MUX_SESSION], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding='utf-8', bufsize=1, env={**os.environ, 'HARNESS_CDP_WS': self.browser_ws}, **ProcessTree.normal_popen_kwargs())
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
	def __exit__(self, exc_type, exc, tb):
		self.close()
		return False
	# @used-by :meth:`CdpSession.close()`
	def __close_streams(self, proc) -> None:
		for stream in (proc.stdin, proc.stdout, proc.stderr):
			if None is not stream:
				try:
					stream.close()
				except OSError:
					pass
	# @used-by :meth:`CdpSession.send()`
	def __read_reply(self, method: str, rid: int):
		while True:
			line = self.__proc.stdout.readline()
			if not line:
				err_tail = self.__proc.stderr.read().strip() if self.__proc.stderr else ''
				tail = err_tail or 'EOF'
				raise RuntimeError(f'CDP session closed during {method}: {tail}')
			msg = json.loads(line)
			if isinstance(msg, dict) and msg.get('req_id') == rid:
				if 'error' in msg:
					raise RuntimeError(f'CDP {method} error: ' + json.dumps(msg['error']))
				r = msg.get('result', {})
				break
		return r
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
