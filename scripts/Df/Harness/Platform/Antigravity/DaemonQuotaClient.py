# 2026-12-21 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-21 "Implement turn sidecar cleanup with trace dedup and daemon quota client": https://github.com/dmitry-ai/harness/issues/809
from __future__ import annotations
from collections.abc import Mapping
from typing import Any
import http.client
import json
import ssl
import time
import urllib.error
import urllib.request
class DaemonQuotaClient:
	MAX_TIMEOUT_S = 0.8
	METHOD_QUOTA = 'RetrieveUserQuotaSummary'
	METHOD_STATUS = 'GetUserStatus'
	__SERVICE = '/exa.language_server_pb.LanguageServerService'
	# @used-by :meth:`Df.Harness.Gate.SubagentConcurrencyPreToolGate.SubagentConcurrencyPreToolGate.__default_quota_query()`
	# @used-by :meth:`Df.Harness.Perf.TelemetryDigestWriter.TelemetryDigestWriter.__query_quota()`
	# @used-by :meth:`test_sidecar_gc_and_quota_client.SidecarGcAndQuotaClientTests.test_07_daemon_quota_client_reuses_daemon_queries_both_rpcs_and_fails_open()`
	# @used-by :meth:`test_sidecar_gc_and_quota_client.SidecarGcAndQuotaClientTests.test_10_daemon_quota_client_http_exception_and_sidecar_cleaner_delimiter_and_reconciler_ttl()`
	def __init__(self, daemon: Mapping[str, Any] | None=None, *, backend: Any=None, instance: Any=None, paths: Any=None, timeout: float=0.8, _ops: dict[str, Any] | None=None) -> None:
		self.__daemon = daemon
		self.__backend = backend
		self.__instance = instance
		self.__paths = paths
		self.__timeout = min(float(timeout), self.MAX_TIMEOUT_S)
		self.__ops = _ops or {}
	# @used-by :meth:`DaemonQuotaClient.run()`
	def __discover_daemon(self) -> Mapping[str, Any] | None:
		if None is not self.__daemon:
			r: Mapping[str, Any] | None = self.__daemon
		else:
			discover_fn = self.__ops.get('discover_live_daemon')
			if None is discover_fn:
				from Df.Harness.lib.ag_daemon import dfh_discover_live_daemon
				discover_fn = lambda **kw: dfh_discover_live_daemon(settings_fn=self.__ops.get('settings'), is_live_pid_fn=self.__ops.get('is_live_pid'), **kw)
			try:
				found = discover_fn(backend=self.__backend, instance=self.__instance, paths=self.__paths)
				r = found if isinstance(found, Mapping) else None
			except (KeyError, OSError, TypeError, ValueError):
				r = None
		return r
	# @used-by :meth:`DaemonQuotaClient.__query_daemon()`
	@staticmethod
	def __endpoints(daemon: Mapping[str, Any]) -> list[tuple[str, int]]:
		return [(s, int(daemon[k])) for s, k in (('http', 'http_port'), ('https', 'https_port')) if isinstance(daemon.get(k), int) and (not isinstance(daemon.get(k), bool))]
	# @used-by :meth:`DaemonQuotaClient.__query_daemon()`
	def __post_method(self, scheme: str, port: int, method: str, headers: dict[str, str], deadline: float) -> dict[str, Any] | None:
		rem = deadline - time.monotonic()
		r: dict[str, Any] | None = None
		if 0.0 < rem:
			req = urllib.request.Request(f'{scheme}://127.0.0.1:{port}{self.__SERVICE}/{method}', data=b'{}', method='POST', headers=headers)
			handlers: list[Any] = [urllib.request.ProxyHandler({})]
			if 'https' == scheme:
				handlers.append(urllib.request.HTTPSHandler(context=ssl._create_unverified_context()))
			opener = urllib.request.build_opener(*handlers)
			try:
				with opener.open(req, timeout=rem) as resp:
					raw = resp.read().decode('utf-8', errors='replace')
					status = getattr(resp, 'status', 200)
				parsed = json.loads(raw) if 200 == status and raw.strip() else None
				r = parsed if isinstance(parsed, dict) else None
			except (OSError, TimeoutError, ValueError, http.client.HTTPException, urllib.error.URLError):
				r = None
		return r
	# @used-by :meth:`DaemonQuotaClient.run()`
	def __query_daemon(self, daemon: Mapping[str, Any], deadline: float) -> dict[str, Any] | None:
		csrf = str(daemon.get('csrf_token') or '').strip()
		headers = {'connect-protocol-version': '1', 'content-type': 'application/json', 'x-codeium-csrf-token': csrf}
		r: dict[str, Any] | None = None
		for scheme, port in self.__endpoints(daemon):
			if time.monotonic() >= deadline:
				break
			quota = self.__post_method(scheme, port, self.METHOD_QUOTA, headers, deadline)
			status = self.__post_method(scheme, port, self.METHOD_STATUS, headers, deadline)
			if None is not quota or None is not status:
				r = {'daemon_pid': daemon.get('pid'), 'endpoint_port': port, 'endpoint_scheme': scheme, 'quota_summary': quota, 'user_status': status}
				break
		return r
	# @used-by :meth:`Df.Harness.Gate.SubagentConcurrencyPreToolGate.SubagentConcurrencyPreToolGate.__default_quota_query()`
	# @used-by :meth:`Df.Harness.Perf.TelemetryDigestWriter.TelemetryDigestWriter.__query_quota()`
	# @used-by :meth:`test_sidecar_gc_and_quota_client.SidecarGcAndQuotaClientTests.test_07_daemon_quota_client_reuses_daemon_queries_both_rpcs_and_fails_open()`
	# @used-by :meth:`test_sidecar_gc_and_quota_client.SidecarGcAndQuotaClientTests.test_10_daemon_quota_client_http_exception_and_sidecar_cleaner_delimiter_and_reconciler_ttl()`
	def run(self) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if 0.0 < self.__timeout:
			deadline = time.monotonic() + self.__timeout
			daemon = self.__discover_daemon()
			if None is not daemon and time.monotonic() < deadline:
				r = self.__query_daemon(daemon, deadline)
		return r