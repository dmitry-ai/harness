# 2026-11-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from contextlib import contextmanager
from copy import deepcopy
from datetime import datetime, timezone
from fnmatch import fnmatchcase
from pathlib import Path
from urllib.parse import urldefrag, urlsplit
# 2026-12-10 "Open authenticated tabs from a verified Default tab without M-2A": https://github.com/dmitry-ai/harness/issues/669
from Df.Harness.Text.Browser.AnchorExtensionJunction import AnchorExtensionJunction
from Df.Harness.Text.Browser.CdpSession import CdpSession
# 2026-12-27
# "Isolate CDP agent targets in dedicated Chrome windows":
# https://github.com/dmitry-ai/harness/issues/1103
from Df.Harness.Text.Browser.DedicatedWindowTargetCreator import DedicatedWindowTargetCreator
from Df.Harness.Text.Browser.DomPoller import DomPoller
# 2026-12-24 "Resolve per-profile Harness extension anchors and enable secondary-profile M-2A tab brokering": https://github.com/dmitry-ai/harness/issues/894
from Df.Harness.Text.Browser.ExtensionAnchorResolver import ExtensionAnchorResolver
# 2026-12-10 "Open authenticated tabs from a verified Default tab without M-2A": https://github.com/dmitry-ai/harness/issues/669
from Df.Harness.Text.Browser.OpenerTabCreator import OpenerTabCreator
from Df.Harness.Text.Browser.PreflightChecker import PreflightChecker
from Df.Harness.Text.Browser.TabCreator import TabCreator
from Df.Harness.Text.Browser.TabRemover import TabRemover
# 2026-12-05 "Implement explicit Chrome profile resolution and context-isolated GuardedCdp": https://github.com/dmitry-ai/harness/issues/544
from Df.Harness.lib.browser import dfh_checked_ws, dfh_endpoint, dfh_endpoint_lock, dfh_http_json, dfh_operation, dfh_query_target_infos, dfh_save_cdp_identity, dfh_session, dfh_transport, dfh_validate_profile_selector_args
from agent_tools.runtime import settings
import time
# 2026-11-27 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
class GuardedCdp:
	__AUTH_SETTLE = 1.5
	# @used-by :meth:`Df.Harness.Research.DomCapturer.DomCapturer.__resolve_guard()`
	# @used-by :meth:`Df.Harness.Text.Browser.BrowserInteractor.BrowserInteractor.exec_cli()`
	# @used-by :meth:`Df.Harness.Text.Browser.CdpDomCollector.CdpDomCollector.authenticated_batch()`
	# @used-by :meth:`Df.Harness.Text.Browser.CdpDomCollector.CdpDomCollector.collect()`
	# @used-by :meth:`Df.Harness.Text.Browser.DiscourseArticleClient.DiscourseArticleClient.__build_guard()`
	# @used-by :meth:`Df.Harness.Upwork.JobExtractor.JobExtractor.extract()`
	# @used-by tests/81–100/88.py::T88::_build_guard
	# @used-by tests/81–100/88.py::T88::_build_interact_guard
	def __init__(self, root, spec, *, config=None, http_get=None, cdp_call=None):
		if None is root or not str(root).strip():
			raise ValueError('An explicit project root is required')
		self.root = Path(root).resolve()
		if not self.root.is_dir():
			raise ValueError('Project root is not a directory')
		# 2026-12-05 "Implement explicit Chrome profile resolution and context-isolated GuardedCdp": https://github.com/dmitry-ai/harness/issues/544
		dfh_validate_profile_selector_args(chrome_profile=spec.get('chrome_profile'), profile_directory=spec.get('profile_directory'), browser_context_id=spec.get('browser_context_id'), allow_secondary_profile=spec.get('allow_secondary_profile'), allow_target_mutation=spec.get('allow_target_mutation'))
		self.config = settings() if None is config else deepcopy(config)
		self.spec = deepcopy(spec)
		self.session = dfh_session(spec, self.config)
		self.get = http_get or dfh_http_json
		self.__cdp_override = cdp_call
		# 2026-12-27
		# "Preserve persistent CDP mux in GuardedCdp preflight":
		# https://github.com/dmitry-ai/harness/issues/1078
		self.__default_call_native = dfh_transport(self.config, cdp_call)
		self.call_native = self.__default_call_native
		self.__owned = {}
	# 2026-12-10 "Reuse one tab and session across authenticated batch captures": https://github.com/dmitry-ai/harness/issues/674
	# @used-by :meth:`GuardedCdp.authenticated_batch()`
	def __batch_capture(self, mux, report: dict, url: str, tab: dict, timeout: float) -> dict:
		self.__validate_auth_url(url)
		single_pass = None is not self.__cdp_override
		try:
			if tab:
				self.__navigate_tab(mux, tab['id'], url)
			else:
				tab['id'], tab['ext'], tab['mode'] = self.__create_auth_target(mux, report, url)
			self.__verify_created_auth_context(mux, report['endpoint'], tab['id'], (report.get('target_profile') or {}).get('browser_context_id'))
			data = self.__poll_target(mux, tab['id'], report['endpoint'], timeout, single_pass)
			r = self.__capture_record(report, url, (tab['id'], tab['mode']), data, False)
		except (OSError, ValueError, RuntimeError):
			if tab:
				# 2026-12-24 "Resolve per-profile Harness extension anchors and enable secondary-profile M-2A tab brokering": https://github.com/dmitry-ai/harness/issues/894
				anchor_tid = ExtensionAnchorResolver.target_anchor(report)
				self.__broker_remove_tab(mux, anchor_tid, tab['ext'] if anchor_tid else None, tab['id'])
				tab.clear()
			raise
		return r
	# @used-by :meth:`GuardedCdp.__create_auth_target()`
	# @used-by :meth:`GuardedCdp.__create_target_id()`
	# @used-by :mod:`Df.Harness.Text.Browser.GuardedCdp`
	def __broker_create_tab(self, cdp_sess, anchor_target_id, verified_ctx, url, endpoint):
		return TabCreator(cdp_sess, self.get, anchor_target_id, verified_ctx, url, endpoint).create()
	# @used-by :meth:`GuardedCdp.__batch_capture()`
	# @used-by :meth:`GuardedCdp.authenticated_batch()`
	# @used-by :meth:`GuardedCdp.authenticated_session()`
	# @used-by :meth:`GuardedCdp.capture_authenticated_dom()`
	# @used-by :mod:`Df.Harness.Text.Browser.GuardedCdp`
	def __broker_remove_tab(self, cdp_sess, anchor_target_id, ext_tab_id, target_id):
		return TabRemover(cdp_sess, anchor_target_id, ext_tab_id, target_id).remove()
	# 2026-12-10 "Reuse one tab and session across authenticated batch captures": https://github.com/dmitry-ai/harness/issues/674
	# @used-by :meth:`GuardedCdp.__batch_capture()`
	# @used-by :meth:`GuardedCdp.capture_authenticated_dom()`
	def __capture_record(self, report: dict, url: str, target: tuple, data, closed: bool) -> dict:
		target_id, target_mode = target
		browser_ws, endpoint = (report['browser']['websocket_url'], report['endpoint'])
		if not isinstance(data, dict) or not isinstance(data.get('html'), str) or (not data['html'].strip()):
			raise RuntimeError('Authenticated CDP DOM capture returned empty or invalid HTML')
		id_ref, id_hash = dfh_save_cdp_identity(self.root, {'schema_version': 1, 'observed_at': datetime.now(timezone.utc).isoformat(timespec='microseconds'), 'session_id': self.spec['session_id'], 'endpoint': endpoint, 'browser': report['browser']['product'], 'browser_websocket': browser_ws, 'target_id': target_id, 'target_mode': target_mode, 'closed_after_capture': closed, 'profile': report['profile'], 'target_profile': report.get('target_profile')})
		return {'url': data.get('url') or url, 'html': data['html'], 'title': data.get('title') or '', 'target_id': target_id, 'target_mode': target_mode, 'closed_after_capture': closed, 'cdp_identity': id_ref, 'cdp_identity_sha256': id_hash, 'endpoint': endpoint, 'target_profile': report.get('target_profile')}
	# @used-by :meth:`GuardedCdp.authenticated_batch()`
	# @used-by :meth:`GuardedCdp.authenticated_session()`
	# @used-by :meth:`GuardedCdp.call()`
	# @used-by :meth:`GuardedCdp.capture_authenticated_dom()`
	# @used-by :meth:`GuardedCdp.create_target()`
	# @used-by :meth:`GuardedCdp.inspect()`
	# @used-by tests/81–100/88.py::T88::_capture_preflight_cdp_call
	def __check(self, *, require_target=True, cdp_session=None):
		# 2026-12-27
		# "Preserve persistent CDP mux in GuardedCdp preflight":
		# https://github.com/dmitry-ai/harness/issues/1078
		# 2026-12-27
		# "Isolate CDP agent targets in dedicated Chrome windows":
		# https://github.com/dmitry-ai/harness/issues/1103
		report = PreflightChecker(self.spec, config=self.config, http_get=self.get, cdp_call=self.__effective_cdp_call(), require_target=require_target, cdp_session=cdp_session).check()
		if not report['valid']:
			raise PermissionError('; '.join(report['issues']) or 'CDP profile/target is unknown')
		return report
	# 2026-12-05 "Implement explicit Chrome profile resolution and context-isolated GuardedCdp": https://github.com/dmitry-ai/harness/issues/544
	# @used-by :meth:`GuardedCdp.__batch_capture()`
	# @used-by :meth:`GuardedCdp.authenticated_session()`
	# @used-by :meth:`GuardedCdp.capture_authenticated_dom()`
	# @used-by tests/81–100/88.py::T88::t5
	def __create_auth_target(self, mux, report: dict, url: str) -> tuple[str, object, str]:
		# 2026-12-27
		# "Isolate CDP agent targets in dedicated Chrome windows":
		# https://github.com/dmitry-ai/harness/issues/1103
		tp = report.get('target_profile') or {}
		eff_ctx, anchor_tid, in_def = (tp.get('browser_context_id'), ExtensionAnchorResolver.target_anchor(report, tp), False is tp.get('secondary_profile'))
		ctx = {'anchor_tid': anchor_tid, 'background': True, 'in_default': in_def, 'verified_ctx': eff_ctx}
		cbs = {'broker': lambda: self.__broker_create_tab(mux, anchor_tid, eff_ctx, url, report['endpoint']), 'opener': lambda: OpenerTabCreator(mux, self.get, eff_ctx, url, report['endpoint']).create(), 'restore_anchor': self.__restore_anchor_path}
		return DedicatedWindowTargetCreator.create_isolated_target(mux, url, ctx, callbacks=cbs)
	# @used-by tests/81–100/88.py::T88::t4
	def __create_params(self, url: str, background: bool, hidden: bool, verified_ctx: str | None) -> dict:
		# 2026-12-27
		# "Isolate CDP agent targets in dedicated Chrome windows":
		# https://github.com/dmitry-ai/harness/issues/1103
		return DedicatedWindowTargetCreator.create_target_params(url, background=bool(background or hidden), verified_ctx=verified_ctx)
	# 2026-12-05 "Implement explicit Chrome profile resolution and context-isolated GuardedCdp": https://github.com/dmitry-ai/harness/issues/544
	# @used-by :meth:`GuardedCdp.create_target()`
	# @used-by tests/81–100/88.py::T88::t11
	# @used-by tests/81–100/88.py::T88::t9
	def __create_target_id(self, report: dict, url: str, background: bool, hidden: bool) -> tuple[str, object]:
		tp = report.get('target_profile') or {}
		browser_ws, eff_ctx, anchor_tid = (report['browser']['websocket_url'], tp.get('browser_context_id'), ExtensionAnchorResolver.target_anchor(report, tp))
		# 2026-12-27
		# "Isolate CDP agent targets in dedicated Chrome windows":
		# https://github.com/dmitry-ai/harness/issues/1103
		ctx = {'allow_opener': bool(background or hidden), 'anchor_tid': anchor_tid, 'background': bool(background or hidden), 'in_default': False is tp.get('secondary_profile'), 'verified_ctx': eff_ctx}
		with CdpSession(browser_ws, self.config, cdp_call=self.__effective_cdp_call()) as mux:
			cbs = {'broker': lambda: self.__broker_create_tab(mux, anchor_tid, eff_ctx, url, report['endpoint']), 'opener': lambda: OpenerTabCreator(mux, self.get, eff_ctx, url, report['endpoint']).create(), 'restore_anchor': self.__restore_anchor_path}
			identifier, ext_tab_id, _ = DedicatedWindowTargetCreator.create_isolated_target(mux, url, ctx, callbacks=cbs)
		if identifier == report['target'].get('id'):
			raise RuntimeError('Browser did not return a distinct created target ID; no ownership is assigned')
		return (identifier, ext_tab_id)
	# 2026-12-27
	# "Isolate CDP agent targets in dedicated Chrome windows":
	# https://github.com/dmitry-ai/harness/issues/1103
	# @used-by :meth:`GuardedCdp.__check()`
	# @used-by :meth:`GuardedCdp.__create_target_id()`
	# @used-by :meth:`GuardedCdp.authenticated_session()`
	def __effective_cdp_call(self):
		return self.__cdp_override if self.call_native is self.__default_call_native else self.call_native
	# @used-by :meth:`GuardedCdp.__poll_target()`
	# @used-by :meth:`GuardedCdp.authenticated_session()`
	def __fallback_ws(self, endpoint: str, target_id: str) -> str | None:
		cur_list = self.get(endpoint + '/json/list')
		found = next((t for t in cur_list if isinstance(t, dict) and t.get('id') == target_id and t.get('webSocketDebuggerUrl')), None)
		return dfh_checked_ws(found['webSocketDebuggerUrl'], endpoint) if found else None
	# @used-by :meth:`GuardedCdp.authenticated_batch()`
	# @used-by :meth:`GuardedCdp.authenticated_session()`
	# @used-by :meth:`GuardedCdp.call()`
	# @used-by :meth:`GuardedCdp.capture_authenticated_dom()`
	# @used-by :meth:`GuardedCdp.create_target()`
	# @used-by :meth:`GuardedCdp.inspect()`
	# @used-by :meth:`GuardedCdp.select_owned()`
	# @used-by :mod:`Df.Harness.Text.Browser.GuardedCdp`
	@contextmanager
	def __lock(self):
		with dfh_endpoint_lock(dfh_endpoint(self.session), self.config):
			yield
	# 2026-12-10 "Reuse one tab and session across authenticated batch captures": https://github.com/dmitry-ai/harness/issues/674
	# @used-by :meth:`GuardedCdp.__batch_capture()`
	def __navigate_tab(self, mux, target_id: str, url: str) -> None:
		self.__permitted('navigate')
		sid = mux.attach_target(target_id)
		try:
			mux.send('Page.navigate', {'url': 'about:blank'}, session_id=sid)
			self.__wait_blank(mux, sid)
			mux.send('Page.navigate', {'url': url}, session_id=sid)
		finally:
			mux.detach_target(sid)
	# @used-by :meth:`GuardedCdp.__navigate_tab()`
	# @used-by :meth:`GuardedCdp.__validate_auth_url()`
	# @used-by :meth:`GuardedCdp.authenticated_session()`
	# @used-by :meth:`GuardedCdp.call()`
	# @used-by :meth:`GuardedCdp.create_target()`
	def __permitted(self, op: str) -> None:
		allowed = set(self.session.get('allowed_operations', []))
		if 'allowed_operations' in self.spec:
			allowed &= set(self.spec['allowed_operations'])
		if op not in allowed:
			raise PermissionError(f'CDP {op} is not authorized for this session')
	# @used-by :meth:`GuardedCdp.__batch_capture()`
	# @used-by :meth:`GuardedCdp.capture_authenticated_dom()`
	def __poll_target(self, mux, target_id: str, endpoint: str, timeout: float, single_pass: bool):
		fb_ws = self.__fallback_ws(endpoint, target_id) if single_pass else None
		page_sid = mux.attach_target(target_id, fallback_ws=fb_ws)
		try:
			r = DomPoller(mux, page_sid, timeout, single_pass=single_pass, settle=GuardedCdp.__AUTH_SETTLE).poll()
		finally:
			mux.detach_target(page_sid)
		return r
	# @used-by :meth:`GuardedCdp.call()`
	def __refresh_owned(self, op: str, target: dict, owned: dict | None) -> None:
		if owned:
			if 'close' == op:
				self.__owned.pop(target['id'], None)
			else:
				after = PreflightChecker(self.spec, config=self.config, http_get=self.get, cdp_call=self.__cdp_override).check()
				if after['valid']:
					owned['url'] = after['target']['url']
	# 2026-12-10 "Route every authenticated tab creation through the fallback chain": https://github.com/dmitry-ai/harness/issues/669
	# @used-by :meth:`GuardedCdp.__create_auth_target()`
	# @used-by :meth:`GuardedCdp.__create_target_id()`
	def __restore_anchor_path(self) -> None:
		AnchorExtensionJunction.restore(self.session.get('profile'))
	# @used-by :meth:`GuardedCdp.__batch_capture()`
	# @used-by :meth:`GuardedCdp.authenticated_session()`
	# @used-by :meth:`GuardedCdp.capture_authenticated_dom()`
	def __validate_auth_url(self, url: str) -> None:
		if 'browser' != self.session['surface']:
			raise PermissionError('Authenticated DOM capture requires a browser session surface')
		for op in ('create', 'read', 'close'):
			self.__permitted(op)
		parsed_req = urlsplit(urldefrag(url)[0])
		if parsed_req.scheme not in ('http', 'https') or not parsed_req.hostname:
			raise ValueError('A valid HTTP(S) URL is required for CDP DOM collection')
		if not any((fnmatchcase(url, pattern) for pattern in self.session.get('target_url_patterns', []))):
			raise PermissionError('Target URL is outside the authorized session patterns')
	# 2026-12-05 "Implement explicit Chrome profile resolution and context-isolated GuardedCdp": https://github.com/dmitry-ai/harness/issues/544
	# @used-by :meth:`GuardedCdp.call()`
	def __validate_call(self, method: str, params: dict, op: str, target: dict, browser: dict, owned: dict | None, target_profile: dict) -> None:
		if op in ('navigate', 'write', 'close'):
			self.__validate_mutation(target, browser, owned, target_profile)
		if 'targetId' in params and params['targetId'] != target['id']:
			raise PermissionError('CDP targetId differs from the verified selection')
		if any((key in params for key in ('sessionId', 'browserContextId'))):
			raise PermissionError('Caller-supplied CDP context/session routing is unsupported')
		if 'navigate' == op and 'Page.navigate' == method and (not any((fnmatchcase(params.get('url', ''), p) for p in self.session['target_url_patterns']))):
			raise PermissionError('Navigation URL is outside the authorized session')
	# 2026-12-05 "Implement explicit Chrome profile resolution and context-isolated GuardedCdp": https://github.com/dmitry-ai/harness/issues/544
	# @used-by :meth:`GuardedCdp.__validate_call()`
	def __validate_mutation(self, target: dict, browser: dict, owned: dict | None, target_profile: dict) -> None:
		if 'browser' != self.session['surface']:
			raise PermissionError('Existing user/app targets permit only authorized reads and screenshots')
		if owned:
			if owned['browser'] != browser['websocket_url'] or owned['url'] != target['url']:
				raise PermissionError('Owned target changed outside this guard; inspect ownership again')
		else:
			tp_ctx, t_ctx = (target_profile.get('browser_context_id'), target.get('browser_context_id'))
			ctx_bad = (None is not tp_ctx or None is not t_ctx) and t_ctx != tp_ctx
			sec_bad = True is target.get('secondary_profile') and True is not target_profile.get('secondary_profile')
			if True is not self.spec.get('allow_target_mutation') or target['id'] != self.spec.get('target_id') or ctx_bad or sec_bad:
				raise PermissionError('Existing user/app targets permit only authorized reads and screenshots')
	# 2026-12-05 "Implement explicit Chrome profile resolution and context-isolated GuardedCdp": https://github.com/dmitry-ai/harness/issues/544
	# @used-by :meth:`GuardedCdp.__batch_capture()`
	# @used-by :meth:`GuardedCdp.authenticated_session()`
	# @used-by :meth:`GuardedCdp.capture_authenticated_dom()`
	def __verify_created_auth_context(self, mux, endpoint: str, target_id: str, effective_ctx: str | None) -> None:
		if effective_ctx:
			infos = dfh_query_target_infos(mux, self.get(endpoint + '/json/list'))
			t_info = next((ti for ti in infos if (ti.get('targetId') or ti.get('id')) == target_id), None)
			if None is t_info or t_info.get('browserContextId') != effective_ctx:
				raise PermissionError(f'Created authenticated target landed outside expected browserContextId {effective_ctx}')
	# 2026-12-10 "Reuse one tab and session across authenticated batch captures": https://github.com/dmitry-ai/harness/issues/674
	# @used-by :meth:`GuardedCdp.__navigate_tab()`
	def __wait_blank(self, mux, sid: str) -> None:
		deadline, blank = (time.time() + 2.0, False)
		while not blank and time.time() < deadline:
			try:
				res = mux.send('Runtime.evaluate', {'expression': 'location.href', 'returnByValue': True}, session_id=sid)
				val = (res.get('result') or {}).get('value') if isinstance(res, dict) and (not res.get('exceptionDetails')) else None
				blank = 'about:blank' == (val.get('url') if isinstance(val, dict) else val)
			except RuntimeError:
				blank = False
			if not blank:
				time.sleep(0.01)
		if not blank:
			raise RuntimeError('Authenticated batch tab did not reset to about:blank before navigation')
	# 2026-12-10 "Reuse one tab and session across authenticated batch captures": https://github.com/dmitry-ai/harness/issues/674
	# @used-by :meth:`Df.Harness.Text.Browser.CdpDomCollector.CdpDomCollector.authenticated_batch()`
	@contextmanager
	def authenticated_batch(self, *, timeout=15):
		with self.__lock():
			report, tab = (self.__check(require_target=False), {})
			# 2026-12-24 "Resolve per-profile Harness extension anchors and enable secondary-profile M-2A tab brokering": https://github.com/dmitry-ai/harness/issues/894
			anchor_tid = ExtensionAnchorResolver.target_anchor(report)
			with CdpSession(report['browser']['websocket_url'], self.config, cdp_call=self.__cdp_override) as mux:
				try:
					yield (lambda url: self.__batch_capture(mux, report, url, tab, timeout))
				finally:
					if tab:
						self.__broker_remove_tab(mux, anchor_tid, tab['ext'] if anchor_tid else None, tab['id'])
	# 2026-12-30
	# "Add GuardedCdp browser-interact CLI for declarative authenticated actions":
	# https://github.com/dmitry-ai/harness/issues/1325
	# @used-by :meth:`Df.Harness.Text.Browser.BrowserInteractor.BrowserInteractor.run()`
	# @used-by :meth:`Df.Harness.Text.Browser.DiscourseArticleClient.DiscourseArticleClient.__request()`
	@contextmanager
	def authenticated_session(self, url: str):
		self.__validate_auth_url(url)
		self.__permitted('write')
		with self.__lock():
			report = self.__check(require_target=False)
			tp = report.get('target_profile') or {}
			eff_ctx, anchor_tid = (tp.get('browser_context_id'), ExtensionAnchorResolver.target_anchor(report, tp))
			cdp_call = self.__effective_cdp_call()
			with CdpSession(report['browser']['websocket_url'], self.config, cdp_call=cdp_call) as mux:
				target_id, ext_tab_id, _ = self.__create_auth_target(mux, report, url)
				page_sid = None
				try:
					self.__verify_created_auth_context(mux, report['endpoint'], target_id, eff_ctx)
					page_sid = mux.attach_target(target_id, fallback_ws=self.__fallback_ws(report['endpoint'], target_id) if None is not cdp_call else None)
					# 2026-12-30
					# "Add deterministic mage2.pro article linter and guarded Discourse CLI":
					# https://github.com/dmitry-ai/harness/issues/1332
					yield {'eval': lambda expr, timeout_ms=5000, await_promise=False: mux.send('Runtime.evaluate', {'awaitPromise': bool(await_promise), 'expression': expr, 'returnByValue': True}, session_id=page_sid, timeout_ms=timeout_ms), 'target_id': target_id}
				finally:
					if page_sid:
						mux.detach_target(page_sid)
					self.__broker_remove_tab(mux, anchor_tid, ext_tab_id if anchor_tid else None, target_id)
	# @used-by :meth:`Df.Harness.Research.DomCapturer.DomCapturer.__read_dom()`
	def call(self, method, params=None, *, include_identity=False):
		params = deepcopy(params or {})
		op = dfh_operation(method, params)
		if 'forbidden' == op:
			raise PermissionError(f'Unsupported or unsafe CDP method: {method}')
		self.__permitted(op)
		with self.__lock():
			report = self.__check()
			target, browser = (report['target'], report['browser'])
			owned = self.__owned.get(target['id'])
			self.__validate_call(method, params, op, target, browser, owned, report.get('target_profile') or {})
			endpoint = browser['websocket_url'] if method.startswith(('Target.', 'Browser.')) else target['websocket_url']
			if method in ('Target.closeTarget', 'Browser.getWindowForTarget'):
				params['targetId'] = target['id']
			result = self.call_native(endpoint, method, params)
			self.__refresh_owned(op, target, owned)
			r = (result, deepcopy(report)) if include_identity else result
		return r
	# 2026-12-05 "Implement explicit Chrome profile resolution and context-isolated GuardedCdp": https://github.com/dmitry-ai/harness/issues/544
	# @used-by :meth:`Df.Harness.Text.Browser.CdpDomCollector.CdpDomCollector.collect()`
	def capture_authenticated_dom(self, url, *, timeout=15):
		self.__validate_auth_url(url)
		with self.__lock():
			report = self.__check(require_target=False)
			tp = report.get('target_profile') or {}
			# 2026-12-24 "Resolve per-profile Harness extension anchors and enable secondary-profile M-2A tab brokering": https://github.com/dmitry-ai/harness/issues/894
			eff_ctx, anchor_tid = (tp.get('browser_context_id'), ExtensionAnchorResolver.target_anchor(report, tp))
			browser_ws, endpoint, single_pass = (report['browser']['websocket_url'], report['endpoint'], None is not self.__cdp_override)
			with CdpSession(browser_ws, self.config, cdp_call=self.__cdp_override) as mux:
				target_id, ext_tab_id, target_mode = self.__create_auth_target(mux, report, url)
				try:
					self.__verify_created_auth_context(mux, endpoint, target_id, eff_ctx)
					data = self.__poll_target(mux, target_id, endpoint, timeout, single_pass)
				finally:
					closed = self.__broker_remove_tab(mux, anchor_tid, ext_tab_id if anchor_tid else None, target_id)
			# 2026-12-10 "Reuse one tab and session across authenticated batch captures": https://github.com/dmitry-ai/harness/issues/674
			r = self.__capture_record(report, url, (target_id, target_mode), data, closed)
		return r
	# 2026-12-05 "Implement read-only access to secondary-profile tabs with Default-only creation": https://github.com/dmitry-ai/harness/issues/539
	# 2026-12-05 "Implement explicit Chrome profile resolution and context-isolated GuardedCdp": https://github.com/dmitry-ai/harness/issues/544
	# @used-by unused
	def create_target(self, url, *, background=False, hidden=False):
		if 'browser' != self.session['surface']:
			raise PermissionError('Desktop application window creation is unsupported')
		self.__permitted('create')
		if not any((fnmatchcase(url, pattern) for pattern in self.session.get('target_url_patterns', []))):
			raise PermissionError('New target URL is outside the authorized session')
		with self.__lock():
			report = self.__check(require_target=bool(self.spec.get('target_id')))
			browser_ws, eff_ctx = (report['browser']['websocket_url'], (report.get('target_profile') or {}).get('browser_context_id'))
			identifier, ext_tab_id = self.__create_target_id(report, url, background, hidden)
			created = PreflightChecker({**self.spec, 'target_id': identifier, 'target_url': url}, config=self.config, http_get=self.get, cdp_call=self.__cdp_override).check()
			ctx_mismatch = bool(eff_ctx) and created['target'].get('browser_context_id') != eff_ctx
			if not created['valid'] or created['browser']['websocket_url'] != browser_ws or ctx_mismatch:
				raise RuntimeError('Created target could not be verified in the same browser; it was left open without ownership')
			self.__owned[identifier] = {'browser': browser_ws, 'url': url, 'ext_tab_id': ext_tab_id}
			# 2026-12-27
			# "Isolate CDP agent targets in dedicated Chrome windows":
			# https://github.com/dmitry-ai/harness/issues/1103
			r = {'target_id': identifier, 'owner': 'this-guard', 'session_id': self.spec['session_id'], 'new_window': True, 'background': bool(background or hidden), 'browser': browser_ws, 'target_profile': report.get('target_profile')}
		return r
	# @used-by :meth:`Df.Harness.Research.DomCapturer.DomCapturer.capture()`
	def inspect(self, *, require_target=True):
		with self.__lock():
			r = self.__check(require_target=require_target)
		return r
	# @used-by unused
	def select_owned(self, identifier):
		with self.__lock():
			if identifier not in self.__owned:
				raise PermissionError('Target was not created by this guard')
			self.spec['target_id'] = identifier
			self.spec.pop('target_url', None)
# 2026-11-27 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
GuardedCdp._broker_create_tab = GuardedCdp._GuardedCdp__broker_create_tab
GuardedCdp._broker_remove_tab = GuardedCdp._GuardedCdp__broker_remove_tab
GuardedCdp._lock = GuardedCdp._GuardedCdp__lock
