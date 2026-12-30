# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen
import ssl
# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
class StorefrontVerifier:
	# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
	__ASSET_MIME_MAP: dict[str, tuple[str, ...]] = {'.avif': ('image/avif',), '.bmp': ('image/bmp',), '.css': ('text/css',), '.eot': ('application/vnd.ms-fontobject', 'application/octet-stream', 'font/'), '.gif': ('image/gif',), '.ico': ('image/x-icon', 'image/vnd.microsoft.icon'), '.jpeg': ('image/jpeg',), '.jpg': ('image/jpeg',), '.js': ('application/javascript', 'text/javascript', 'application/x-javascript'), '.mjs': ('application/javascript', 'text/javascript'), '.otf': ('font/otf', 'application/font-sfnt', 'application/octet-stream', 'font/'), '.png': ('image/png',), '.svg': ('image/svg+xml',), '.ttf': ('font/ttf', 'application/font-sfnt', 'application/x-font-ttf', 'application/octet-stream', 'font/'), '.webp': ('image/webp',), '.woff': ('font/woff', 'application/font-woff', 'application/octet-stream', 'font/'), '.woff2': ('font/woff2', 'application/font-woff2', 'application/octet-stream', 'font/')}
	# 2026-12-30
	# "Verify browser console errors in StorefrontVerifier":
	# https://github.com/dmitry-ai/harness/issues/1320
	__CDP_EVENT_METHODS = ('Log.entryAdded', 'Network.loadingFailed', 'Network.requestWillBeSent', 'Network.responseReceived', 'Runtime.consoleAPICalled', 'Runtime.exceptionThrown')
	__DEFAULT_HEADERS: dict[str, str] = {'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8', 'Accept-Language': 'en-US,en;q=0.9', 'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36'}
	__ERROR_MARKERS = ('Fatal error:', 'Parse error:', 'Uncaught Error', 'Warning</b>:', 'Notice</b>:', 'Exception #0', 'Failed to open stream', '503 Service Temporarily Unavailable')
	__HTML_MIMES = frozenset({'application/xhtml+xml', 'text/html'})
	__LOOPBACK_HOSTS = frozenset({'127.0.0.1', '::1', 'localhost', 'localhost.com'})
	__MAX_BODY_BYTES = 8 * 1024 * 1024
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.exec_verify_local()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.__init__()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoEmergencyRecoverer.MagentoEmergencyRecoverer.__init__()`
	# @used-by :meth:`Df.Harness.Deploy.AbstractDeployOrchestrator.AbstractDeployOrchestrator.__init__()`
	# @used-by :meth:`StorefrontVerifier.with_env_options()`
	# @used-by tests/101–120/117.py::T117::t4
	# @used-by tests/101–120/118.py::T118::t3
	# @used-by tests/101–120/118.py::T118::t7
	# @used-by tests/101–120/118.py::T118::t8
	# @used-by tests/101–120/118.py::T118::t9
	# @used-by tests/161–180/163.py::T163::t5
	# @used-by tests/161–180/163.py::T163::t6
	# @used-by tests/161–180/167.py::T167::t3
	# @used-by tests/161–180/167.py::T167::t7
	# @used-by tests/1–20/15.py::T15::_warm_deploy
	# @used-by tests/1–20/15.py::T15::t10
	# @used-by tests/1–20/15.py::T15::t12
	# @used-by tests/1–20/15.py::T15::t13
	# @used-by tests/1–20/15.py::T15::t14
	# @used-by tests/1–20/15.py::T15::t15
	# @used-by tests/1–20/15.py::T15::t16
	# @used-by tests/1–20/15.py::T15::t9
	# @used-by tests/1–20/17.py::T17::t13
	# @used-by tests/1–20/17.py::T17::t14
	# @used-by tests/1–20/7.py::T7::_make_orchestrator
	# @used-by tests/1–20/7.py::T7::t15
	# @used-by tests/1–20/7.py::T7::t6
	# @used-by tests/21–40/30.py::T30::_make_stub_orch
	# @used-by tests/21–40/30.py::T30::t10
	# @used-by tests/21–40/30.py::T30::t11
	# @used-by tests/21–40/30.py::T30::t12
	# @used-by tests/21–40/30.py::T30::t13
	# @used-by tests/21–40/30.py::T30::t5
	# @used-by tests/21–40/30.py::T30::t6
	# @used-by tests/21–40/30.py::T30::t7
	# @used-by tests/21–40/30.py::T30::t8
	# @used-by tests/21–40/30.py::T30::t9
	# @used-by tests/21–40/32.py::T32::t3
	# @used-by tests/21–40/32.py::T32::t8
	# @used-by tests/21–40/32.py::T32::t9
	# @used-by tests/21–40/40.py::T40::_sync_orch
	# @used-by tests/21–40/40.py::T40::t4
	# @used-by tests/61–80/67.py::T67::t5
	# @used-by tests/61–80/67.py::T67::t6
	def __init__(self, *, probe_fn: Callable[[str, float], dict[str, Any]] | None=None, headers: Mapping[str, str] | None=None, max_bytes: int=__MAX_BODY_BYTES, console_probe_fn: Callable[[str, float, Mapping[str, str]], dict[str, Any]] | None=None) -> None:
		self.__custom_probe = probe_fn
		# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
		self.__headers = {str(k): str(v) for k, v in (headers or {}).items() if str(k).strip()}
		self.__max_bytes = max(1024, int(max_bytes))
		# 2026-12-30
		# "Verify browser console errors in StorefrontVerifier":
		# https://github.com/dmitry-ai/harness/issues/1320
		self.__console_probe = console_probe_fn
	# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
	# @used-by :meth:`StorefrontVerifier.verify()`
	def __probe_target(self, url: str, timeout: float, *, is_asset: bool, headers: Mapping[str, str]) -> dict[str, Any]:
		if None is self.__custom_probe:
			chk = self.__default_probe(url, timeout, headers=headers, is_asset=is_asset, max_bytes=self.__max_bytes)
		else:
			chk = dict(self.__custom_probe(url, timeout))
			ct_err = self.__check_asset_content_type(url, str(chk.get('content_type') or '')) if is_asset else None
			if None is not ct_err:
				chk['errors'] = [*list(chk.get('errors') or ()), ct_err]
				chk['ok'] = False
		# 2026-12-30
		# "Verify browser console errors in StorefrontVerifier":
		# https://github.com/dmitry-ai/harness/issues/1320
		mime = str(chk.get('content_type') or '').split(';', 1)[0].strip().lower()
		if None is not self.__console_probe and chk.get('ok') and (not is_asset) and (mime in self.__HTML_MIMES):
			self.__run_console_probe(url, timeout, headers, chk)
		return self.__apply_console_errors(url, chk)
	# 2026-12-30
	# "Verify browser console errors in StorefrontVerifier":
	# https://github.com/dmitry-ai/harness/issues/1320
	# @used-by :meth:`StorefrontVerifier.__probe_target()`
	def __run_console_probe(self, url: str, timeout: float, headers: Mapping[str, str], chk: dict[str, Any]) -> None:
		try:
			diag = self.__console_probe(url, timeout, headers)
		except Exception as exc:
			diag = {'probe_error': f'{type(exc).__name__}: {exc}'}
		if not isinstance(diag, Mapping):
			chk['probe_error'] = f'console_probe_fn returned non-mapping {type(diag).__name__}'
		else:
			self.__merge_console_diag(diag, chk)
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.__probe_post_failure()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.verify_local()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoEmergencyRecoverer.MagentoEmergencyRecoverer.__verify_storefront()`
	# @used-by :meth:`Df.Harness.Deploy.AbstractDeployOrchestrator.AbstractDeployOrchestrator.__run_verify()`
	# @used-by tests/161–180/167.py::T167::t3
	# @used-by tests/161–180/167.py::T167::t7
	# @used-by tests/1–20/7.py::T7::t15
	# @used-by tests/1–20/7.py::T7::t6
	# @used-by tests/21–40/32.py::T32::t3
	def verify(self, urls: Sequence[str], *, asset_urls: Sequence[str]=(), timeout: float=30.0, headers: Mapping[str, str] | None=None) -> dict[str, Any]:
		targets = list(dict.fromkeys([str(u).strip() for u in (*urls, *asset_urls) if str(u or '').strip()]))
		if not targets:
			r: dict[str, Any] = {'checks': [], 'errors': ['MISSING_VERIFY_URLS: no storefront or asset URLs configured'], 'valid': False}
		else:
			# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
			assets = {str(u).strip() for u in asset_urls if str(u or '').strip()}
			merged_hdrs = {**self.__headers, **{str(k): str(v) for k, v in (headers or {}).items() if str(k).strip()}}
			checks = [self.__probe_target(u, timeout, is_asset=u in assets, headers=merged_hdrs) for u in targets]
			errors = [e for chk in checks for e in (chk.get('errors') or ())]
			r = {'checks': checks, 'errors': errors, 'valid': not errors and all((bool(c.get('ok')) for c in checks))}
		return r
	# 2026-12-30
	# "Verify browser console errors in StorefrontVerifier":
	# https://github.com/dmitry-ai/harness/issues/1320
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.verify_local()`
	# @used-by :meth:`Df.Harness.Deploy.AbstractDeployOrchestrator.AbstractDeployOrchestrator.__run_verify()`
	# @used-by tests/161–180/167.py::T167::t3
	def with_env_options(self, env_cfg: Mapping[str, Any] | None) -> StorefrontVerifier:
		cfg = env_cfg if isinstance(env_cfg, Mapping) else {}
		use_browser = bool(cfg.get('verify_browser_console') or (cfg.get('extra') or {}).get('verify_browser_console'))
		if use_browser and None is self.__custom_probe and None is self.__console_probe:
			r = StorefrontVerifier(headers=self.__headers, max_bytes=self.__max_bytes, console_probe_fn=StorefrontVerifier.cdp_console_probe)
		else:
			r = self
		return r
	# 2026-12-30
	# "Verify browser console errors in StorefrontVerifier":
	# https://github.com/dmitry-ai/harness/issues/1320
	# @used-by :meth:`StorefrontVerifier.__probe_target()`
	@staticmethod
	def __apply_console_errors(url: str, chk: dict[str, Any]) -> dict[str, Any]:
		ce = [str(m).strip() for m in (chk.get('console_errors') or ()) if str(m or '').strip()]
		pe = [str(m).strip() for m in (chk.get('page_errors') or ()) if str(m or '').strip()]
		fr = [str(m).strip() for m in (chk.get('failed_requests') or ()) if str(m or '').strip()]
		perr = str(chk.get('probe_error') or '').strip()
		if ce or pe or fr or perr:
			errs = list(chk.get('errors') or ())
			if perr:
				errs.append(f'BROWSER_PROBE_ERROR: {url}: {perr}')
			errs.extend((f'BROWSER_CONSOLE_ERROR: {url}: {m}' for m in ce))
			errs.extend((f'BROWSER_PAGE_ERROR: {url}: {m}' for m in pe))
			errs.extend((f'BROWSER_NETWORK_ERROR: {url}: {m}' for m in fr))
			chk['errors'], chk['ok'] = (errs, False)
		return chk
	# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
	# @used-by :meth:`StorefrontVerifier.__probe_target()`
	# @used-by :meth:`StorefrontVerifier.evaluate_response()`
	@classmethod
	def __check_asset_content_type(cls, url: str, content_type: str) -> str | None:
		mime = str(content_type or '').split(';', 1)[0].strip().lower()
		ext = Path(urlparse(url).path).suffix.lower()
		expected = cls.__ASSET_MIME_MAP.get(ext)
		if mime in cls.__HTML_MIMES:
			r: str | None = f'ASSET_CONTENT_TYPE_MISMATCH: {url} returned HTML content-type {mime!r}'
		elif mime and None is not expected and (not any((mime == p or (p.endswith('/') and mime.startswith(p)) for p in expected))):
			r = f'ASSET_CONTENT_TYPE_MISMATCH: {url} expected {expected[0]!r}, got {mime!r}'
		else:
			r = None
		return r
	# 2026-12-30
	# "Verify browser console errors in StorefrontVerifier":
	# https://github.com/dmitry-ai/harness/issues/1320
	# @used-by :meth:`StorefrontVerifier.__settle_and_drain()`
	@classmethod
	def __classify_cdp_events(cls, events: Sequence[Mapping[str, Any]]) -> tuple[list[str], list[str], list[str]]:
		ce, pe, fr, req_urls = ([], [], [], {})
		for ev in events:
			m = str(ev.get('event') or '') if isinstance(ev, Mapping) else ''
			p = ev.get('params') if isinstance(ev, Mapping) and isinstance(ev.get('params'), Mapping) else {}
			c_msg, p_msg = cls.__format_console_event(m, p)
			n_msg = cls.__format_network_event(m, p, req_urls)
			if c_msg:
				ce.append(c_msg)
			if p_msg:
				pe.append(p_msg)
			if n_msg:
				fr.append(n_msg)
		return (ce, pe, fr)
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`StorefrontVerifier.__probe_target()`
	@classmethod
	def __default_probe(cls, url: str, timeout: float, *, headers: Mapping[str, str] | None=None, is_asset: bool=False, max_bytes: int=__MAX_BODY_BYTES) -> dict[str, Any]:
		# 2026-12-30
		# "Verify browser console errors in StorefrontVerifier":
		# https://github.com/dmitry-ai/harness/issues/1320
		ctx = ssl._create_unverified_context() if cls.__is_local_tls_host(url) else None
		# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
		req_hdrs = {**cls.__DEFAULT_HEADERS, **(headers or {})}
		req = Request(url, headers=req_hdrs)
		status, raw, ct, errors = (0, b'', '', [])
		try:
			with urlopen(req, timeout=timeout, context=ctx) as resp:
				status = int(getattr(resp, 'status', 200))
				hdr_obj = getattr(resp, 'headers', None)
				ct = str(hdr_obj.get('Content-Type') or '') if None is not hdr_obj else ''
				raw = resp.read(max(1024, int(max_bytes)))
		except HTTPError as exc:
			status, errors = (int(exc.code), [f'HTTP_STATUS: {url} returned HTTP {exc.code}'])
		except (OSError, URLError) as exc:
			errors = [f'HTTP_CONNECT_ERROR: {url} failed ({exc})']
		return {'bytes': len(raw), 'content_type': ct, 'errors': errors, 'ok': False, 'status': status, 'url': url} if errors else cls.evaluate_response(url, status, raw, content_type=ct, is_asset=is_asset)
	# 2026-12-30
	# "Verify browser console errors in StorefrontVerifier":
	# https://github.com/dmitry-ai/harness/issues/1320
	# @used-by :meth:`StorefrontVerifier.__probe_in_mux()`
	@staticmethod
	def __dispose_headless(mux: Any, target_id: str | None, ctx_id: str | None) -> None:
		if target_id:
			try:
				mux.send('Target.closeTarget', {'targetId': target_id})
			except Exception:
				pass
		if ctx_id:
			try:
				mux.send('Target.disposeBrowserContext', {'browserContextId': ctx_id})
			except Exception:
				pass
	# 2026-12-30
	# "Verify browser console errors in StorefrontVerifier":
	# https://github.com/dmitry-ai/harness/issues/1320
	# @used-by :meth:`StorefrontVerifier.__classify_cdp_events()`
	@staticmethod
	def __format_console_event(method: str, params: Mapping[str, Any]) -> tuple[str | None, str | None]:
		r: tuple[str | None, str | None] = (None, None)
		if 'Runtime.consoleAPICalled' == method and 'error' == params.get('type'):
			parts = [str(a.get('description') or a.get('value') or a.get('type') or '') for a in (params.get('args') or ()) if isinstance(a, Mapping)]
			r = (' '.join(filter(None, parts)).strip() or 'console.error', None)
		elif 'Log.entryAdded' == method:
			entry = params.get('entry') or {}
			if 'error' == entry.get('level'):
				r = (' '.join(filter(None, [str(entry.get('text') or 'Log error').strip(), str(entry.get('url') or '').strip()])), None)
		elif 'Runtime.exceptionThrown' == method:
			det = params.get('exceptionDetails') or {}
			exc = det.get('exception') or {}
			r = (None, str(exc.get('description') or det.get('text') or 'Uncaught exception').strip())
		return r
	# 2026-12-30
	# "Verify browser console errors in StorefrontVerifier":
	# https://github.com/dmitry-ai/harness/issues/1320
	# @used-by :meth:`StorefrontVerifier.__classify_cdp_events()`
	@staticmethod
	def __format_network_event(method: str, params: Mapping[str, Any], req_urls: dict[str, str]) -> str | None:
		r: str | None = None
		if 'Network.requestWillBeSent' == method:
			rid, req_u = (str(params.get('requestId') or ''), str((params.get('request') or {}).get('url') or ''))
			if rid and req_u and 512 > len(req_urls):
				req_urls[rid] = req_u
		elif 'Network.responseReceived' == method:
			resp = params.get('response') or {}
			st = int(resp.get('status') or 0)
			if 400 <= st:
				r = f"{st} {str(resp.get('url') or '').strip()}".strip()
		elif 'Network.loadingFailed' == method and (not params.get('canceled')):
			rid = str(params.get('requestId') or '')
			target = str(params.get('url') or '').strip() or req_urls.get(rid) or f'requestId={rid}'
			r = f"{str(params.get('errorText') or 'loadingFailed').strip()} {target}".strip()
		return r
	# 2026-12-30
	# "Verify browser console errors in StorefrontVerifier":
	# https://github.com/dmitry-ai/harness/issues/1320
	# @used-by :meth:`StorefrontVerifier.__default_probe()`
	# @used-by :meth:`StorefrontVerifier.__run_console_navigation()`
	@classmethod
	def __is_local_tls_host(cls, url: str) -> bool:
		host = (urlparse(url).hostname or '').lower()
		return url.lower().startswith('https://') and (host in cls.__LOOPBACK_HOSTS or host.endswith('.lo'))
	# 2026-12-30
	# "Verify browser console errors in StorefrontVerifier":
	# https://github.com/dmitry-ai/harness/issues/1320
	# @used-by :meth:`StorefrontVerifier.__run_console_probe()`
	@staticmethod
	def __merge_console_diag(diag: Mapping[str, Any], chk: dict[str, Any]) -> None:
		for key in ('console_errors', 'failed_requests', 'page_errors'):
			if key in diag:
				chk[key] = list(diag.get(key) or ())
		if diag.get('probe_error'):
			chk['probe_error'] = str(diag['probe_error'])
		elif False is diag.get('ok') and (not any((chk.get(k) for k in ('console_errors', 'failed_requests', 'page_errors')))):
			chk['probe_error'] = 'console_probe_fn returned ok=False without error details'
	# 2026-12-30
	# "Verify browser console errors in StorefrontVerifier":
	# https://github.com/dmitry-ai/harness/issues/1320
	# @used-by :meth:`StorefrontVerifier.cdp_console_probe()`
	@classmethod
	def __probe_in_mux(cls, mux: Any, req: Mapping[str, Any]) -> dict[str, Any]:
		ctx_id, target_id, page_sid = (None, None, None)
		try:
			ctx_res = mux.send('Target.createBrowserContext', {'disposeOnDetach': True})
			ctx_id = ctx_res.get('browserContextId') if isinstance(ctx_res, Mapping) else None
			t_res = mux.send('Target.createTarget', {'url': 'about:blank', 'background': True, **({'browserContextId': ctx_id} if ctx_id else {})})
			target_id = t_res.get('targetId') if isinstance(t_res, Mapping) else None
			page_sid = mux.attach_target(target_id)
			r = cls.__run_console_navigation(mux, page_sid, req)
		finally:
			if page_sid:
				mux.detach_target(page_sid)
			cls.__dispose_headless(mux, target_id, ctx_id)
		return r
	# 2026-12-30
	# "Verify browser console errors in StorefrontVerifier":
	# https://github.com/dmitry-ai/harness/issues/1320
	# @used-by :meth:`StorefrontVerifier.__probe_in_mux()`
	@classmethod
	def __run_console_navigation(cls, mux: Any, page_sid: str, req: Mapping[str, Any]) -> dict[str, Any]:
		url, timeout, headers = (str(req['url']), max(1.0, float(req['timeout'])), req.get('headers') or {})
		mux.send('Emulation.setDeviceMetricsOverride', {'deviceScaleFactor': 1, 'height': 900, 'mobile': False, 'width': 1366}, session_id=page_sid)
		mux.enable_events(cls.__CDP_EVENT_METHODS, session_id=page_sid, max_events=512, error_only=True)
		for dom in ('Page.enable', 'Runtime.enable', 'Log.enable', 'Network.enable'):
			mux.send(dom, {}, session_id=page_sid)
		if cls.__is_local_tls_host(url):
			mux.send('Security.setIgnoreCertificateErrors', {'ignore': True}, session_id=page_sid)
		if headers:
			mux.send('Network.setExtraHTTPHeaders', {'headers': dict(headers)}, session_id=page_sid)
		nav = mux.send('Page.navigate', {'url': url}, session_id=page_sid)
		nav_err = str(nav.get('errorText') or '').strip() if isinstance(nav, Mapping) else ''
		if nav_err:
			r: dict[str, Any] = {'console_errors': [], 'failed_requests': [], 'ok': False, 'page_errors': [], 'probe_error': f'Page.navigate failed: {nav_err}'}
		else:
			r = cls.__settle_and_drain(mux, page_sid, timeout)
		return r
	# 2026-12-30
	# "Verify browser console errors in StorefrontVerifier":
	# https://github.com/dmitry-ai/harness/issues/1320
	# @used-by :meth:`StorefrontVerifier.__run_console_navigation()`
	@classmethod
	def __settle_and_drain(cls, mux: Any, page_sid: str, timeout: float) -> dict[str, Any]:
		from Df.Harness.Text.Browser.DomPoller import DomPoller
		poller = DomPoller(mux, page_sid, timeout, settle=1.5)
		polled = poller.poll()
		cur_url = str(polled.get('url') or '') if isinstance(polled, Mapping) else ''
		bad_poll = (not poller.settled) or (not isinstance(polled, Mapping)) or cur_url in ('', 'about:blank') or cur_url.startswith('about:blank#') or 'complete' != polled.get('readyState')
		if bad_poll:
			r: dict[str, Any] = {'console_errors': [], 'failed_requests': [], 'ok': False, 'page_errors': [], 'probe_error': f"DomPoller did not settle (settled={poller.settled}, readyState={polled.get('readyState') if isinstance(polled, Mapping) else None!r}, url={cur_url!r})"}
		else:
			mux.send('Runtime.evaluate', {'expression': '0', 'returnByValue': True}, session_id=page_sid)
			ce, pe, fr = cls.__classify_cdp_events(mux.drain_events())
			dropped = int(getattr(mux, 'dropped_events', 0) or 0)
			trunc_err = f'CDP event buffer truncated ({dropped} error events dropped)' if 0 < dropped else ''
			r = {'console_errors': ce, 'failed_requests': fr, 'ok': not (ce or pe or fr or trunc_err), 'page_errors': pe, 'probe_error': trunc_err}
		return r
	# 2026-12-30
	# "Verify browser console errors in StorefrontVerifier":
	# https://github.com/dmitry-ai/harness/issues/1320
	# @used-by :meth:`StorefrontVerifier.with_env_options()`
	# @used-by tests/161–180/167.py::T167::_run_cdp_probe
	@classmethod
	def cdp_console_probe(cls, url: str, timeout: float, headers: Mapping[str, str] | None=None, *, opts: Mapping[str, Any] | None=None) -> dict[str, Any]:
		from Df.Harness.Text.Browser.CdpSession import CdpSession
		from Df.Harness.Text.Browser.HeadlessShell import HeadlessShell
		from agent_tools.runtime import settings
		o = opts if isinstance(opts, Mapping) else {}
		shell_factory, cdp_call = (o.get('shell_factory'), o.get('cdp_call'))
		try:
			cfg = settings()
			with (HeadlessShell(cfg) if None is shell_factory else shell_factory(cfg)) as shell, CdpSession(shell.browser_ws, cfg, cdp_call=cdp_call) as mux:
				r = cls.__probe_in_mux(mux, {'headers': headers or {}, 'timeout': timeout, 'url': url})
		except (FileNotFoundError, OSError, RuntimeError, ValueError) as exc:
			r = {'console_errors': [], 'failed_requests': [], 'ok': False, 'page_errors': [], 'probe_error': f'{type(exc).__name__}: {exc}'}
		return r
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`StorefrontVerifier.__default_probe()`
	# @used-by tests/1–20/7.py::T7::t6
	@classmethod
	def evaluate_response(cls, url: str, status: int, body_bytes: bytes, *, min_bytes: int=1, content_type: str='', is_asset: bool=False) -> dict[str, Any]:
		errors: list[str] = []
		if 200 != int(status):
			errors.append(f'HTTP_STATUS: {url} returned HTTP {status}')
		elif max(1, int(min_bytes)) > len(body_bytes):
			errors.append(f'EMPTY_RESPONSE: {url} returned {len(body_bytes)} bytes (< {max(1, int(min_bytes))})')
		else:
			# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
			ct_err = cls.__check_asset_content_type(url, content_type) if is_asset else None
			if None is not ct_err:
				errors.append(ct_err)
			text = body_bytes.decode('utf-8', errors='replace')
			hit = next((m for m in cls.__ERROR_MARKERS if m in text), None)
			if None is not hit:
				errors.append(f'SERVER_ERROR_MARKER: {url} returned HTTP 200 containing {hit!r}')
		return {'bytes': len(body_bytes), 'content_type': str(content_type or ''), 'errors': errors, 'ok': 200 == int(status) and (not errors), 'status': int(status), 'url': url}