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
	# @used-by tests/101–120/117.py::T117::t4
	# @used-by tests/101–120/118.py::T118::t3
	# @used-by tests/101–120/118.py::T118::t7
	# @used-by tests/101–120/118.py::T118::t8
	# @used-by tests/101–120/118.py::T118::t9
	# @used-by tests/161–180/163.py::T163::t5
	# @used-by tests/161–180/163.py::T163::t6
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
	def __init__(self, *, probe_fn: Callable[[str, float], dict[str, Any]] | None=None, headers: Mapping[str, str] | None=None, max_bytes: int=__MAX_BODY_BYTES) -> None:
		self.__custom_probe = probe_fn
		# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
		self.__headers = {str(k): str(v) for k, v in (headers or {}).items() if str(k).strip()}
		self.__max_bytes = max(1024, int(max_bytes))
	# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
	# @used-by :meth:`StorefrontVerifier.verify()`
	def __probe_target(self, url: str, timeout: float, *, is_asset: bool, headers: Mapping[str, str]) -> dict[str, Any]:
		if None is not self.__custom_probe:
			chk = dict(self.__custom_probe(url, timeout))
			ct_err = self.__check_asset_content_type(url, str(chk.get('content_type') or '')) if is_asset else None
			if None is not ct_err:
				chk['errors'] = [*list(chk.get('errors') or ()), ct_err]
				chk['ok'] = False
			r = chk
		else:
			r = self.__default_probe(url, timeout, headers=headers, is_asset=is_asset, max_bytes=self.__max_bytes)
		return r
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.__probe_post_failure()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.verify_local()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoEmergencyRecoverer.MagentoEmergencyRecoverer.__verify_storefront()`
	# @used-by :meth:`Df.Harness.Deploy.AbstractDeployOrchestrator.AbstractDeployOrchestrator.__run_verify()`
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
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`StorefrontVerifier.__probe_target()`
	@classmethod
	def __default_probe(cls, url: str, timeout: float, *, headers: Mapping[str, str] | None=None, is_asset: bool=False, max_bytes: int=__MAX_BODY_BYTES) -> dict[str, Any]:
		host = (urlparse(url).hostname or '').lower()
		ctx = ssl._create_unverified_context() if url.lower().startswith('https://') and host in cls.__LOOPBACK_HOSTS else None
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