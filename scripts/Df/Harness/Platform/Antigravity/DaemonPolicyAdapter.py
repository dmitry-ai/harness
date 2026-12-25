# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Implement stateless loopback daemon policy adapters and report validator": https://github.com/dmitry-ai/harness/issues/851
from __future__ import annotations
from collections.abc import Mapping, Sequence
from typing import Any
import http.client
import json
import ssl
import time
import urllib.error
import urllib.request
class DaemonPolicyAdapter:
	# 2026-12-24 "Raise daemon policy extraction timeout and wire PreToolUse pending retry": https://github.com/dmitry-ai/harness/issues/892
	MAX_TIMEOUT_S = 12.0
	METHOD_FALLBACK_MODELS = 'GetCascadeModelConfigs'
	METHOD_MODELS = 'GetUserStatus'
	METHOD_RESPONSE = 'GetModelResponse'
	_MODEL_CACHE: dict[tuple[int, str], str] = {}
	__SERVICE = '/exa.language_server_pb.LanguageServerService'
	# @used-by :meth:`Df.Harness.Gate.AskQuestionGate.AskQuestionGate.__resolve_ag_extractor()`
	# @used-by :meth:`Df.Harness.Policy.PolicyCompilerService.PolicyCompilerService.__resolve_extractor()`
	# @used-by :meth:`test_daemon_policy_adapters.DaemonPolicyAdaptersTests.test_03_antigravity_adapter_discovers_light_model_caches_by_pid_and_calls_get_model_response()`
	# @used-by :meth:`test_daemon_policy_adapters.DaemonPolicyAdaptersTests.test_06_r1_failover_strict_types_and_malformed_json_error()`
	def __init__(self, daemon: Mapping[str, Any] | None=None, *, backend: Any=None, instance: Any=None, paths: Any=None, model: str | None=None, _ops: dict[str, Any] | None=None) -> None:
		self.__daemon = daemon
		self.__backend = backend
		self.__instance = instance
		self.__paths = paths
		self.__model = str(model or '').strip() or None
		self.__ops = _ops or {}
	# @used-by :meth:`DaemonPolicyAdapter.__post_json()`
	@staticmethod
	def __build_opener(scheme: str) -> urllib.request.OpenerDirector:
		handlers: list[Any] = [urllib.request.ProxyHandler({})]
		if 'https' == scheme:
			handlers.append(urllib.request.HTTPSHandler(context=ssl._create_unverified_context()))
		return urllib.request.build_opener(*handlers)
	# @used-by :meth:`DaemonPolicyAdapter.extract()`
	def __discover_daemon(self) -> Mapping[str, Any]:
		if None is not self.__daemon:
			found: Any = self.__daemon
		else:
			discover_fn = self.__ops.get('discover_live_daemon')
			if None is discover_fn:
				from Df.Harness.lib.ag_daemon import dfh_discover_live_daemon
				discover_fn = lambda **kw: dfh_discover_live_daemon(settings_fn=self.__ops.get('settings'), is_live_pid_fn=self.__ops.get('is_live_pid'), **kw)
			found = discover_fn(backend=self.__backend, instance=self.__instance, paths=self.__paths)
		if not isinstance(found, Mapping):
			raise RuntimeError('Antigravity live daemon unavailable for policy extraction')
		return found
	# @used-by :meth:`DaemonPolicyAdapter.extract()`
	@staticmethod
	def __endpoints(daemon: Mapping[str, Any]) -> list[tuple[str, int]]:
		eps = [(s, int(daemon[k])) for s, k in (('http', 'http_port'), ('https', 'https_port')) if int is type(daemon.get(k)) and 0 < int(daemon[k]) < 65536]
		if not eps:
			raise RuntimeError('Antigravity daemon missing valid loopback port')
		return eps
	# @used-by :meth:`DaemonPolicyAdapter.__query_models()`
	@staticmethod
	def __extract_model_configs(data: Mapping[str, Any] | None) -> list[Mapping[str, Any]]:
		if not isinstance(data, Mapping):
			r: list[Mapping[str, Any]] = []
		else:
			us = data.get('userStatus') if isinstance(data.get('userStatus'), Mapping) else {}
			cmd = us.get('cascadeModelConfigData') if isinstance(us.get('cascadeModelConfigData'), Mapping) else {}
			raw = cmd.get('clientModelConfigs') or data.get('clientModelConfigs') or data.get('configs') or ()
			r = [c for c in raw if isinstance(c, Mapping)] if isinstance(raw, Sequence) else []
		return r
	# @used-by :meth:`DaemonPolicyAdapter.__post_json()`
	@staticmethod
	def __is_timeout_exc(exc: BaseException) -> bool:
		reason = getattr(exc, 'reason', None)
		return isinstance(exc, TimeoutError) or isinstance(reason, TimeoutError) or 'timed out' in str(exc).lower()
	# @used-by :meth:`DaemonPolicyAdapter.__pick_light_model()`
	@staticmethod
	def __model_rank(label: str, enum_id: str) -> int:
		low = f'{label} {enum_id}'.lower()
		tiers = (('flash-lite', 'flash_lite', 'flash lite'), ('helium (low)', 'helium-low', 'helium_low'), ('hydrogen (low)', 'hydrogen-low', 'hydrogen_low'), ('carbon (low)', 'carbon-low', 'carbon_low'), ('neon (low)', 'neon-low', 'neon_low'), ('(low)', '-low', '_low'))
		return next((idx for idx, keys in enumerate(tiers) if any((k in low for k in keys))), len(tiers))
	# @used-by :meth:`DaemonPolicyAdapter.__resolve_model()`
	@classmethod
	def __pick_light_model(cls, configs: Sequence[Mapping[str, Any]]) -> str | None:
		cands: list[tuple[int, int, str]] = []
		for idx, cfg in enumerate(configs):
			moa = cfg.get('modelOrAlias') if isinstance(cfg.get('modelOrAlias'), Mapping) else {}
			enum_id = str(moa.get('model') or moa.get('alias') or '').strip()
			if enum_id:
				cands.append((cls.__model_rank(str(cfg.get('label') or ''), enum_id), idx, enum_id))
		cands.sort()
		return cands[0][2] if cands else None
	# @used-by :meth:`DaemonPolicyAdapter.__query_models()`
	# @used-by :meth:`DaemonPolicyAdapter.extract()`
	def __post_json(self, scheme: str, port: int, method: str, body: Mapping[str, Any], csrf: str, deadline: float) -> tuple[int, dict[str, Any] | None]:
		rem = deadline - time.monotonic()
		if 0.0 >= rem:
			raise TimeoutError(f'Antigravity daemon RPC {method} exceeded timeout budget')
		headers = {'connect-protocol-version': '1', 'content-type': 'application/json', 'x-codeium-csrf-token': csrf}
		req = urllib.request.Request(f'{scheme}://127.0.0.1:{port}{self.__SERVICE}/{method}', data=json.dumps(body, ensure_ascii=False).encode('utf-8'), method='POST', headers=headers)
		try:
			with self.__build_opener(scheme).open(req, timeout=rem) as resp:
				raw, status = (resp.read().decode('utf-8', errors='replace'), int(getattr(resp, 'status', 200)))
			parsed = json.loads(raw) if raw.strip() else {}
			r: tuple[int, dict[str, Any] | None] = (status, parsed if isinstance(parsed, dict) else None)
		except urllib.error.HTTPError as exc:
			r = (int(exc.code), None)
		except (OSError, ValueError, http.client.HTTPException, urllib.error.URLError) as exc:
			if self.__is_timeout_exc(exc):
				raise TimeoutError(f'Antigravity daemon RPC {method} timed out: {exc}') from exc
			r = (0, None)
		return r
	# @used-by :meth:`DaemonPolicyAdapter.__resolve_model()`
	def __query_models(self, scheme: str, port: int, csrf: str, deadline: float) -> list[Mapping[str, Any]]:
		r: list[Mapping[str, Any]] = []
		for method in (self.METHOD_MODELS, self.METHOD_FALLBACK_MODELS):
			status, data = self.__post_json(scheme, port, method, {}, csrf, deadline)
			cfgs = self.__extract_model_configs(data) if 200 == status else []
			if cfgs:
				r = cfgs
				break
		return r
	# @used-by :meth:`DaemonPolicyAdapter.extract()`
	def __resolve_model(self, daemon: Mapping[str, Any], scheme: str, port: int, csrf: str, deadline: float) -> str | None:
		key = (int(daemon.get('pid') or 0), str(daemon.get('discovery_file') or ''))
		cached = self._MODEL_CACHE.get(key) if 0 < key[0] else None
		if None is not self.__model:
			r: str | None = self.__model
		elif None is not cached:
			r = cached
		else:
			cfgs = self.__query_models(scheme, port, csrf, deadline)
			r = self.__pick_light_model(cfgs)
			if None is not r and 0 < key[0]:
				self._MODEL_CACHE[key] = r
		return r
	# @used-by :meth:`test_daemon_policy_adapters.DaemonPolicyAdaptersTests.test_03_antigravity_adapter_discovers_light_model_caches_by_pid_and_calls_get_model_response()`
	# @used-by :meth:`test_daemon_policy_adapters.DaemonPolicyAdaptersTests.test_06_r1_failover_strict_types_and_malformed_json_error()`
	@classmethod
	def clear_model_cache(cls) -> None:
		cls._MODEL_CACHE.clear()
	# 2026-12-24 "Raise daemon policy extraction timeout and wire PreToolUse pending retry": https://github.com/dmitry-ai/harness/issues/892
	# @used-by :meth:`Df.Harness.Policy.PolicyCompilerService.PolicyCompilerService.__invoke_extractor()`
	# @used-by :meth:`test_daemon_policy_adapters.DaemonPolicyAdaptersTests.test_03_antigravity_adapter_discovers_light_model_caches_by_pid_and_calls_get_model_response()`
	# @used-by :meth:`test_daemon_policy_adapters.DaemonPolicyAdaptersTests.test_06_r1_failover_strict_types_and_malformed_json_error()`
	def extract(self, prompt: str, *, timeout: float=12.0) -> dict[str, Any]:
		t0 = time.monotonic()
		deadline = t0 + min(max(0.01, float(timeout)), self.MAX_TIMEOUT_S)
		daemon = self.__discover_daemon()
		csrf = str(daemon.get('csrf_token') or '').strip()
		if not csrf:
			raise RuntimeError('Antigravity daemon missing csrf_token')
		res: dict[str, Any] | None = None
		for scheme, port in self.__endpoints(daemon):
			model_enum = self.__resolve_model(daemon, scheme, port, csrf, deadline)
			if None is model_enum:
				continue
			status, data = self.__post_json(scheme, port, self.METHOD_RESPONSE, {'model': model_enum, 'prompt': prompt}, csrf, deadline)
			if 200 == status and isinstance(data, dict) and isinstance(data.get('response'), str):
				res = {'latency_ms': int((time.monotonic() - t0) * 1000), 'model': model_enum, 'platform': 'antigravity', 'raw_text': data['response']}
				break
		if None is res:
			raise RuntimeError('Antigravity daemon GetModelResponse failed across loopback endpoints')
		return res