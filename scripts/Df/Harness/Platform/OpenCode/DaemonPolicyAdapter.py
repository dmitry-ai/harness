# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Implement stateless loopback daemon policy adapters and report validator": https://github.com/dmitry-ai/harness/issues/851
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from urllib.parse import urlparse
import base64
import http.client
import json
import time
import urllib.error
import urllib.request
class DaemonPolicyAdapter:
	DEFAULT_MODEL: dict[str, str] = {'id': 'gemini-2.5-flash-lite', 'providerID': 'google-ai-plan'}
	ENDPOINT = '/api/experimental/generate/text'
	# 2026-12-24 "Raise daemon policy extraction timeout and wire PreToolUse pending retry": https://github.com/dmitry-ai/harness/issues/892
	MAX_TIMEOUT_S = 12.0
	__LOOPBACK_HOSTS = frozenset({'127.0.0.1', '::1', 'localhost'})
	# @used-by :meth:`Df.Harness.Gate.AskQuestionGate.AskQuestionGate.__resolve_oc_extractor()`
	# @used-by :meth:`Df.Harness.Policy.PolicyCompilerService.PolicyCompilerService.__resolve_extractor()`
	# @used-by :meth:`test_aspect_policy_end_to_end.AspectPolicyEndToEndTests.test_04_live_loopback_http_opencode_daemon_compiles_policy_into_markdown_slop_gate()`
	# @used-by :meth:`test_daemon_policy_adapters.DaemonPolicyAdaptersTests.test_04_opencode_adapter_uses_loopback_basic_auth_and_rejects_non_loopback()`
	def __init__(self, *, service: Mapping[str, Any] | None=None, backend: Any=None, instance: Any=None, paths: Mapping[str, Any] | None=None, model: Mapping[str, str] | None=None, _ops: dict[str, Any] | None=None) -> None:
		self.__service = service
		self.__backend = backend
		self.__instance = instance
		self.__paths = paths
		self.__model = dict(model) if isinstance(model, Mapping) else None
		self.__ops = _ops or {}
	# @used-by :meth:`DaemonPolicyAdapter.extract()`
	@staticmethod
	def __auth_headers(password: str) -> dict[str, str]:
		headers = {'content-type': 'application/json'}
		if password:
			token = base64.b64encode(f'opencode:{password}'.encode('utf-8')).decode('ascii')
			headers['authorization'] = f'Basic {token}'
		return headers
	# @used-by :meth:`DaemonPolicyAdapter.__post_generate()`
	@staticmethod
	def __is_timeout_exc(exc: BaseException) -> bool:
		reason = getattr(exc, 'reason', None)
		return isinstance(exc, TimeoutError) or isinstance(reason, TimeoutError) or 'timed out' in str(exc).lower()
	# @used-by :meth:`DaemonPolicyAdapter.__post_generate()`
	# @used-by :meth:`test_daemon_policy_adapters.DaemonPolicyAdaptersTests.test_06_r1_failover_strict_types_and_malformed_json_error()`
	@staticmethod
	def __parse_text_payload(raw: str, status: int) -> str:
		parsed: Any = None
		if 200 == status and raw.strip():
			try:
				parsed = json.loads(raw)
			except ValueError as exc:
				raise RuntimeError(f'OpenCode daemon generate/text returned malformed JSON: {exc}') from exc
		if not isinstance(parsed, dict) or (not isinstance(parsed.get('text'), str)):
			raise RuntimeError(f'OpenCode daemon generate/text invalid response (HTTP {status})')
		return parsed['text']
	# @used-by :meth:`DaemonPolicyAdapter.extract()`
	def __post_generate(self, url: str, body: Mapping[str, Any], headers: dict[str, str], deadline: float) -> str:
		rem = deadline - time.monotonic()
		if 0.0 >= rem:
			raise TimeoutError('OpenCode daemon generate/text exceeded timeout budget')
		req = urllib.request.Request(url, data=json.dumps(body, ensure_ascii=False).encode('utf-8'), method='POST', headers=headers)
		try:
			with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=rem) as resp:
				raw, status = (resp.read().decode('utf-8', errors='replace'), int(getattr(resp, 'status', 200)))
		except (OSError, http.client.HTTPException, urllib.error.URLError) as exc:
			if self.__is_timeout_exc(exc):
				raise TimeoutError(f'OpenCode daemon generate/text timed out: {exc}') from exc
			raise RuntimeError(f'OpenCode daemon generate/text failed: {exc}') from exc
		return self.__parse_text_payload(raw, status)
	# @used-by :meth:`DaemonPolicyAdapter.__resolve_service()`
	@staticmethod
	def __read_service_json(service_path: Path | None) -> Mapping[str, Any] | None:
		r: Mapping[str, Any] | None = None
		if None is not service_path and service_path.is_file():
			try:
				parsed = json.loads(service_path.read_text(encoding='utf-8-sig'))
				if isinstance(parsed, Mapping) and parsed.get('url'):
					r = parsed
			except (OSError, ValueError):
				r = None
		return r
	# @used-by :meth:`DaemonPolicyAdapter.extract()`
	def __resolve_model(self, svc: Mapping[str, Any]) -> dict[str, str]:
		cand = self.__model or (svc.get('policy_model') if isinstance(svc.get('policy_model'), Mapping) else None) or self.DEFAULT_MODEL
		pid = str(cand.get('providerID') or self.DEFAULT_MODEL['providerID']).strip()
		mid = str(cand.get('id') or self.DEFAULT_MODEL['id']).strip()
		return {'id': mid, 'providerID': pid}
	# @used-by :meth:`DaemonPolicyAdapter.extract()`
	def __resolve_service(self) -> tuple[str, str, Mapping[str, Any]]:
		if None is not self.__service:
			svc: Mapping[str, Any] | None = self.__service
		else:
			if None is not self.__paths:
				resolved: Mapping[str, Any] = self.__paths
			else:
				from Df.Harness.lib.oc_db import dfh_oc_paths
				resolved = dfh_oc_paths(backend=self.__backend, instance=self.__instance, settings_fn=self.__ops.get('settings'))
			svc_p = Path(resolved['service_json']) if resolved.get('service_json') else None
			svc = self.__read_service_json(svc_p)
		if not isinstance(svc, Mapping):
			raise RuntimeError('OpenCode service.json unavailable for policy extraction')
		base_url = str(svc.get('url') or '').strip().rstrip('/')
		parsed = urlparse(base_url)
		if parsed.scheme not in ('http', 'https') or (parsed.hostname or '').lower() not in self.__LOOPBACK_HOSTS:
			raise ValueError(f'Non-loopback OpenCode service URL is prohibited: {base_url!r}')
		return (base_url, str(svc.get('password') or ''), svc)
	# 2026-12-24 "Raise daemon policy extraction timeout and wire PreToolUse pending retry": https://github.com/dmitry-ai/harness/issues/892
	# @used-by :meth:`Df.Harness.Policy.PolicyCompilerService.PolicyCompilerService.__invoke_extractor()`
	# @used-by :meth:`test_daemon_policy_adapters.DaemonPolicyAdaptersTests.test_04_opencode_adapter_uses_loopback_basic_auth_and_rejects_non_loopback()`
	def extract(self, prompt: str, *, timeout: float=12.0) -> dict[str, Any]:
		t0 = time.monotonic()
		deadline = t0 + min(max(0.01, float(timeout)), self.MAX_TIMEOUT_S)
		base_url, password, svc = self.__resolve_service()
		model_obj = self.__resolve_model(svc)
		text = self.__post_generate(f'{base_url}{self.ENDPOINT}', {'model': model_obj, 'prompt': prompt}, self.__auth_headers(password), deadline)
		return {'latency_ms': int((time.monotonic() - t0) * 1000), 'model': f"{model_obj['providerID']}/{model_obj['id']}", 'platform': 'opencode', 'raw_text': text}