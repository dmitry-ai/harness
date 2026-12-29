# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Implement stateless loopback daemon policy adapters and report validator": https://github.com/dmitry-ai/harness/issues/851
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from urllib.parse import urlparse
from Df.Harness.Model.CognitiveProfile import CognitiveProfile
from Df.Harness.Model.ControlPlaneGateway import ControlPlaneGateway
from Df.Harness.Model.LiveModelCatalog import LiveModelCatalog
from Df.Harness.Model.ModelQuarantineStore import ModelQuarantineStore
import base64
import http.client
import json
import time
import urllib.error
import urllib.request
class DaemonPolicyAdapter:
	ENDPOINT = '/api/experimental/generate/text'
	# 2026-12-29
	# "Fix OpenCode DaemonPolicyAdapter for Rune 2.6.7 response contract":
	# https://github.com/dmitry-ai/harness/issues/1221
	FALLBACK_ENDPOINT = '/api/experimental/generate'
	# 2026-12-24 "Raise daemon policy extraction timeout and wire PreToolUse pending retry": https://github.com/dmitry-ai/harness/issues/892
	MAX_TIMEOUT_S = 12.0
	__ALLOWED_OPTS = frozenset({'_ops', 'conversation_id', 'model', 'paths'})
	__LOOPBACK_HOSTS = frozenset({'127.0.0.1', '::1', 'localhost'})
	# @used-by :meth:`Df.Harness.Completion.CompletionRefusalClassifier.CompletionRefusalClassifier.__resolve_extractor()`
	# @used-by :meth:`Df.Harness.Gate.AskQuestionGate.AskQuestionGate.__resolve_oc_extractor()`
	# @used-by :meth:`Df.Harness.Issue.IssueAtomicityVerifier.IssueAtomicityVerifier.__resolve_extractor()`
	# @used-by :meth:`Df.Harness.Model.ControlPlaneHealthAuditor.ControlPlaneHealthAuditor.__default_extractor()`
	# @used-by :meth:`Df.Harness.Policy.PolicyCompilerService.PolicyCompilerService.__resolve_extractor()`
	# @used-by tests/121–140/124.py::T124::t5
	# @used-by tests/121–140/124.py::T124::t6
	# @used-by tests/141–160/146.py::T146::t2
	# @used-by tests/141–160/146.py::T146::t7
	def __init__(self, *, service: Mapping[str, Any] | None=None, backend: Any=None, instance: Any=None, **opts: Any) -> None:
		# 2026-12-29
		# "Fix OpenCode DaemonPolicyAdapter for Rune 2.6.7 response contract":
		# https://github.com/dmitry-ai/harness/issues/1221
		unknown = set(opts) - self.__ALLOWED_OPTS
		if unknown:
			raise TypeError(f"DaemonPolicyAdapter() got unexpected keyword argument(s): {', '.join(sorted(unknown))}")
		self.__service, self.__backend, self.__instance = (service, backend, instance)
		self.__paths = opts.get('paths')
		raw_model = opts.get('model')
		self.__model = dict(raw_model) if isinstance(raw_model, Mapping) else None
		self.__ops = dict(opts.get('_ops') or {})
		self.__conversation_id = str(opts.get('conversation_id') or self.__ops.get('conversation_id') or '').strip() or None
	# 2026-12-29
	# "Route daemon policy adapters and classifiers through ControlPlaneGateway":
	# https://github.com/dmitry-ai/harness/issues/1287
	# @used-by :meth:`DaemonPolicyAdapter.extract()`
	def __invoke_candidate(self, conn: tuple[str, dict[str, str]], prompt: str, entry: LiveModelCatalog.Entry, rem: float) -> tuple[str, str]:
		base_url, headers = conn
		deadline = time.monotonic() + max(0.01, rem)
		model_obj = self.__split_model_id(entry.model_id)
		if None is not model_obj:
			text, resp_model = self.__post_with_model(f'{base_url}{self.ENDPOINT}', {'model': model_obj, 'prompt': prompt}, headers, deadline)
		else:
			text, resp_model = self.__post_default_endpoints(base_url, prompt, headers, deadline)
		return (self.__format_model_name(resp_model, model_obj), text)
	# 2026-12-29
	# "Route daemon policy adapters and classifiers through ControlPlaneGateway":
	# https://github.com/dmitry-ai/harness/issues/1287
	# @used-by :meth:`DaemonPolicyAdapter.extract()`
	def __load_config(self) -> Mapping[str, Any] | None:
		settings_fn = self.__ops.get('settings')
		r: Mapping[str, Any] | None = None
		if callable(settings_fn):
			try:
				loaded = settings_fn()
				r = loaded if isinstance(loaded, Mapping) else None
			except (OSError, ValueError):
				r = None
		return r
	# 2026-12-29
	# "Route daemon policy adapters and classifiers through ControlPlaneGateway":
	# https://github.com/dmitry-ai/harness/issues/1287
	# @used-by :meth:`DaemonPolicyAdapter.__invoke_candidate()`
	def __post_default_endpoints(self, base_url: str, prompt: str, headers: dict[str, str], deadline: float) -> tuple[str, Any]:
		body = {'prompt': prompt}
		try:
			r = self.__post_generate(f'{base_url}{self.ENDPOINT}', body, headers, deadline)
		except urllib.error.HTTPError as exc:
			if 404 != exc.code:
				raise RuntimeError(f'OpenCode daemon generate/text failed: {exc}') from exc
			try:
				r = self.__post_generate(f'{base_url}{self.FALLBACK_ENDPOINT}', body, headers, deadline)
			except urllib.error.HTTPError as fb_exc:
				raise RuntimeError(f'OpenCode daemon generate failed: {fb_exc}') from fb_exc
		return r
	# @used-by :meth:`DaemonPolicyAdapter.__post_default_endpoints()`
	# @used-by :meth:`DaemonPolicyAdapter.__post_with_model()`
	def __post_generate(self, url: str, body: Mapping[str, Any], headers: dict[str, str], deadline: float) -> tuple[str, Any]:
		rem = deadline - time.monotonic()
		if 0.0 >= rem:
			raise TimeoutError('OpenCode daemon generate/text exceeded timeout budget')
		req = urllib.request.Request(url, data=json.dumps(body, ensure_ascii=False).encode('utf-8'), method='POST', headers=headers)
		try:
			with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=rem) as resp:
				raw, status = (resp.read().decode('utf-8', errors='replace'), int(getattr(resp, 'status', 200)))
		except urllib.error.HTTPError as exc:
			# 2026-12-29
			# "Fix OpenCode DaemonPolicyAdapter for Rune 2.6.7 response contract":
			# https://github.com/dmitry-ai/harness/issues/1221
			if 404 == exc.code:
				raise
			raise RuntimeError(f'OpenCode daemon generate/text failed: {exc}') from exc
		except (OSError, http.client.HTTPException, urllib.error.URLError) as exc:
			if self.__is_timeout_exc(exc):
				raise TimeoutError(f'OpenCode daemon generate/text timed out: {exc}') from exc
			raise RuntimeError(f'OpenCode daemon generate/text failed: {exc}') from exc
		return self.__parse_text_payload(raw, status)
	# 2026-12-29
	# "Route daemon policy adapters and classifiers through ControlPlaneGateway":
	# https://github.com/dmitry-ai/harness/issues/1287
	# @used-by :meth:`DaemonPolicyAdapter.__invoke_candidate()`
	def __post_with_model(self, url: str, body: Mapping[str, Any], headers: dict[str, str], deadline: float) -> tuple[str, Any]:
		try:
			return self.__post_generate(url, body, headers, deadline)
		except urllib.error.HTTPError as exc:
			raise RuntimeError(f'OpenCode daemon generate/text failed: {exc}') from exc
	# @used-by :meth:`DaemonPolicyAdapter.extract()`
	def __resolve_service(self) -> tuple[str, str, Mapping[str, Any]]:
		if None is not self.__service:
			svc: Mapping[str, Any] | None = self.__service
		else:
			if None is not self.__paths:
				resolved: Mapping[str, Any] = self.__paths
			else:
				from Df.Harness.lib.oc_db import dfh_oc_paths
				# 2026-12-29
				# "Fix OpenCode DaemonPolicyAdapter for Rune 2.6.7 response contract":
				# https://github.com/dmitry-ai/harness/issues/1221
				resolved = dfh_oc_paths(backend=self.__backend, instance=self.__instance, conversation_id=self.__conversation_id, settings_fn=self.__ops.get('settings'))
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
	# 2026-12-29
	# "Route daemon policy adapters and classifiers through ControlPlaneGateway":
	# https://github.com/dmitry-ai/harness/issues/1287
	# @used-by tests/121–140/124.py::T124::t5
	# @used-by tests/121–140/124.py::T124::t6
	# @used-by tests/141–160/146.py::T146::t2
	# @used-by tests/141–160/146.py::T146::t5
	# @used-by tests/141–160/146.py::T146::t7
	def extract(self, prompt: str, *, expect_json: bool | None=None, profile: str='semantic_compiler', timeout: float=12.0) -> dict[str, Any]:
		base_url, password, svc = self.__resolve_service()
		conn, cfg = ((base_url, self.__auth_headers(password)), self.__load_config())
		prof_cfg = CognitiveProfile.for_name(profile, config=cfg)
		budget = min(max(0.01, float(timeout)), prof_cfg.timeout_seconds, self.MAX_TIMEOUT_S)
		catalog = LiveModelCatalog.from_opencode(svc, explicit_pins=prof_cfg.explicit_pins, model_override=self.__model)
		gw = ControlPlaneGateway(config=cfg, quarantine=self.__ops.get('quarantine_store'))
		ikey = ModelQuarantineStore.make_instance_key(base_url=base_url)
		prof, ranked = gw.resolve_candidates(catalog, profile, ikey, config=cfg)
		eff_json = bool(self.__ops.get('expect_json')) if None is expect_json else bool(expect_json)
		try:
			return gw.execute(ranked, lambda e, rem: self.__invoke_candidate(conn, prompt, e, rem), {'catalog': catalog, 'expect_json': eff_json, 'instance_key': ikey, 'profile': prof, 'timeout': budget})
		except RuntimeError as exc:
			if isinstance(exc.__cause__, TimeoutError):
				raise exc.__cause__ from exc
			raise
	# @used-by :meth:`DaemonPolicyAdapter.extract()`
	@staticmethod
	def __auth_headers(password: str) -> dict[str, str]:
		headers = {'content-type': 'application/json'}
		if password:
			token = base64.b64encode(f'opencode:{password}'.encode('utf-8')).decode('ascii')
			headers['authorization'] = f'Basic {token}'
		return headers
	# 2026-12-29
	# "Fix OpenCode DaemonPolicyAdapter for Rune 2.6.7 response contract":
	# https://github.com/dmitry-ai/harness/issues/1221
	# @used-by :meth:`DaemonPolicyAdapter.__invoke_candidate()`
	@staticmethod
	def __format_model_name(raw_model: Any, fallback: dict[str, str] | None) -> str:
		if isinstance(raw_model, Mapping):
			pid, mid = (str(raw_model.get('providerID') or '').strip(), str(raw_model.get('id') or raw_model.get('modelID') or '').strip())
			r = f'{pid}/{mid}' if pid and mid else (mid or 'opencode/default')
		elif isinstance(raw_model, str) and raw_model.strip():
			r = raw_model.strip()
		elif None is not fallback:
			r = f"{fallback['providerID']}/{fallback['id']}"
		else:
			r = 'opencode/default'
		return r
	# @used-by :meth:`DaemonPolicyAdapter.__post_generate()`
	@staticmethod
	def __is_timeout_exc(exc: BaseException) -> bool:
		reason = getattr(exc, 'reason', None)
		return isinstance(exc, TimeoutError) or isinstance(reason, TimeoutError) or 'timed out' in str(exc).lower()
	# @used-by :meth:`DaemonPolicyAdapter.__post_generate()`
	@staticmethod
	def __parse_text_payload(raw: str, status: int) -> tuple[str, Any]:
		parsed: Any = None
		if 200 == status and raw.strip():
			try:
				parsed = json.loads(raw)
			except ValueError as exc:
				raise RuntimeError(f'OpenCode daemon generate/text returned malformed JSON: {exc}') from exc
		# 2026-12-29
		# "Fix OpenCode DaemonPolicyAdapter for Rune 2.6.7 response contract":
		# https://github.com/dmitry-ai/harness/issues/1221
		data = parsed.get('data') if isinstance(parsed, dict) else None
		if isinstance(data, Mapping) and isinstance(data.get('text'), str):
			r: tuple[str, Any] = (data['text'], data.get('model'))
		elif isinstance(parsed, dict) and isinstance(parsed.get('text'), str):
			r = (parsed['text'], parsed.get('model'))
		else:
			raise RuntimeError(f'OpenCode daemon generate/text invalid response (HTTP {status})')
		return r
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
	# 2026-12-29
	# "Route daemon policy adapters and classifiers through ControlPlaneGateway":
	# https://github.com/dmitry-ai/harness/issues/1287
	# @used-by :meth:`DaemonPolicyAdapter.__invoke_candidate()`
	@staticmethod
	def __split_model_id(model_id: str) -> dict[str, str] | None:
		txt = str(model_id or '').strip()
		if '/' not in txt:
			r: dict[str, str] | None = None
		else:
			pid, mid = (p.strip() for p in txt.split('/', 1))
			r = {'id': mid, 'providerID': pid} if pid and mid else None
		return r