# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Sequence
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen
import ssl
# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
class StorefrontVerifier:
	__ERROR_MARKERS = ('Fatal error:', 'Parse error:', 'Uncaught Error', 'Warning</b>:', 'Notice</b>:', 'Exception #0', 'Failed to open stream', '503 Service Temporarily Unavailable')
	__LOOPBACK_HOSTS = frozenset({'127.0.0.1', '::1', 'localhost', 'localhost.com'})
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.exec_verify_local()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.__init__()`
	# @used-by :meth:`Df.Harness.Deploy.AbstractDeployOrchestrator.AbstractDeployOrchestrator.__init__()`
	# @used-by tests/1–20/15.py::T15::t10
	# @used-by tests/1–20/15.py::T15::t12
	# @used-by tests/1–20/15.py::T15::t13
	# @used-by tests/1–20/15.py::T15::t14
	# @used-by tests/1–20/15.py::T15::t15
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
	def __init__(self, *, probe_fn: Callable[[str, float], dict[str, Any]] | None=None) -> None:
		self.__probe = probe_fn if None is not probe_fn else self.__default_probe
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`StorefrontVerifier.__init__()`
	@classmethod
	def __default_probe(cls, url: str, timeout: float) -> dict[str, Any]:
		host = (urlparse(url).hostname or '').lower()
		ctx = ssl._create_unverified_context() if url.lower().startswith('https://') and host in cls.__LOOPBACK_HOSTS else None
		req = Request(url, headers={'User-Agent': 'Harness-Deploy-Verifier/1.0'})
		status, raw, errors = (0, b'', [])
		try:
			with urlopen(req, timeout=timeout, context=ctx) as resp:
				status, raw = (int(getattr(resp, 'status', 200)), resp.read(262144))
		except HTTPError as exc:
			status, errors = (int(exc.code), [f'HTTP_STATUS: {url} returned HTTP {exc.code}'])
		except (OSError, URLError) as exc:
			errors = [f'HTTP_CONNECT_ERROR: {url} failed ({exc})']
		if errors:
			r: dict[str, Any] = {'bytes': len(raw), 'errors': errors, 'ok': False, 'status': status, 'url': url}
		else:
			r = cls.evaluate_response(url, status, raw)
		return r
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`StorefrontVerifier.__default_probe()`
	# @used-by tests/1–20/7.py::T7::t6
	@classmethod
	def evaluate_response(cls, url: str, status: int, body_bytes: bytes, *, min_bytes: int=1) -> dict[str, Any]:
		errors: list[str] = []
		if 200 != int(status):
			errors.append(f'HTTP_STATUS: {url} returned HTTP {status}')
		elif max(1, int(min_bytes)) > len(body_bytes):
			errors.append(f'EMPTY_RESPONSE: {url} returned {len(body_bytes)} bytes (< {max(1, int(min_bytes))})')
		else:
			text = body_bytes.decode('utf-8', errors='replace')
			hit = next((m for m in cls.__ERROR_MARKERS if m in text), None)
			if None is not hit:
				errors.append(f'SERVER_ERROR_MARKER: {url} returned HTTP 200 containing {hit!r}')
		return {'bytes': len(body_bytes), 'errors': errors, 'ok': 200 == int(status) and (not errors), 'status': int(status), 'url': url}
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.exec_verify_local()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.verify_local()`
	# @used-by :meth:`Df.Harness.Deploy.AbstractDeployOrchestrator.AbstractDeployOrchestrator.__verify_and_finalize()`
	# @used-by tests/1–20/7.py::T7::t15
	# @used-by tests/1–20/7.py::T7::t6
	def verify(self, urls: Sequence[str], *, asset_urls: Sequence[str]=(), timeout: float=30.0) -> dict[str, Any]:
		targets = list(dict.fromkeys([str(u).strip() for u in (*urls, *asset_urls) if str(u or '').strip()]))
		if not targets:
			r: dict[str, Any] = {'checks': [], 'errors': ['MISSING_VERIFY_URLS: no storefront or asset URLs configured'], 'valid': False}
		else:
			checks = [self.__probe(u, timeout) for u in targets]
			errors = [e for chk in checks for e in (chk.get('errors') or ())]
			r = {'checks': checks, 'errors': errors, 'valid': not errors and all((bool(c.get('ok')) for c in checks))}
		return r