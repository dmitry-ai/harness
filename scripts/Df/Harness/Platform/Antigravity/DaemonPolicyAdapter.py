# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Implement stateless loopback daemon policy adapters and report validator": https://github.com/dmitry-ai/harness/issues/851
from __future__ import annotations
from collections.abc import Mapping
from typing import Any
from Df.Harness.Model.CognitiveProfile import CognitiveProfile
from Df.Harness.Model.ControlPlaneGateway import ControlPlaneGateway
from Df.Harness.Model.LiveModelCatalog import LiveModelCatalog
from Df.Harness.Model.ModelQuarantineStore import ModelQuarantineStore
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
	# 2026-12-29
	# "Route daemon policy adapters and classifiers through ControlPlaneGateway":
	# https://github.com/dmitry-ai/harness/issues/1287
	METHOD_QUOTA = 'RetrieveUserQuotaSummary'
	METHOD_RESPONSE = 'GetModelResponse'
	QUOTA_RPC_TIMEOUT_S = 1.5
	__SERVICE = '/exa.language_server_pb.LanguageServerService'
	# @used-by :meth:`Df.Harness.Completion.CompletionRefusalClassifier.CompletionRefusalClassifier.__resolve_extractor()`
	# @used-by :meth:`Df.Harness.Gate.AskQuestionGate.AskQuestionGate.__resolve_ag_extractor()`
	# @used-by :meth:`Df.Harness.Issue.IssueAtomicityVerifier.IssueAtomicityVerifier.__resolve_extractor()`
	# @used-by :meth:`Df.Harness.Model.ControlPlaneHealthAuditor.ControlPlaneHealthAuditor.__default_extractor()`
	# @used-by :meth:`Df.Harness.Policy.PolicyCompilerService.PolicyCompilerService.__resolve_extractor()`
	# @used-by tests/141–160/146.py::T146::t1
	# @used-by tests/141–160/146.py::T146::t6
	def __init__(self, daemon: Mapping[str, Any] | None=None, *, backend: Any=None, instance: Any=None, paths: Any=None, model: str | None=None, _ops: dict[str, Any] | None=None) -> None:
		self.__daemon = daemon
		self.__backend = backend
		self.__instance = instance
		self.__paths = paths
		self.__model = str(model or '').strip() or None
		self.__ops = _ops or {}
	# 2026-12-29
	# "Route daemon policy adapters and classifiers through ControlPlaneGateway":
	# https://github.com/dmitry-ai/harness/issues/1287
	# @used-by :meth:`DaemonPolicyAdapter.extract()`
	def __build_run_cfg(self, daemon: Mapping[str, Any], profile: str, timeout: float, expect_json: bool | None) -> tuple[ControlPlaneGateway, dict[str, Any]]:
		csrf = str(daemon.get('csrf_token') or '').strip()
		if not csrf:
			raise RuntimeError('Antigravity daemon missing csrf_token')
		cfg = self.__load_config()
		prof_cfg = CognitiveProfile.for_name(profile, config=cfg)
		budget = min(max(0.01, float(timeout)), prof_cfg.timeout_seconds, self.MAX_TIMEOUT_S)
		gw = ControlPlaneGateway(config=cfg, quarantine=self.__ops.get('quarantine_store'))
		raw_pid = daemon.get('pid')
		pid = raw_pid if int is type(raw_pid) else None
		eff_json = bool(self.__ops.get('expect_json')) if None is expect_json else bool(expect_json)
		return (gw, {'config': cfg, 'csrf': csrf, 'deadline': time.monotonic() + budget, 'expect_json': eff_json, 'instance_key': ModelQuarantineStore.make_instance_key(pid=pid), 'profile': profile})
	# 2026-12-29
	# "Route daemon policy adapters and classifiers through ControlPlaneGateway":
	# https://github.com/dmitry-ai/harness/issues/1287
	# @used-by :meth:`DaemonPolicyAdapter.__run_endpoint()`
	def __discover_catalog(self, ep: tuple[str, int], csrf: str, deadline: float) -> LiveModelCatalog:
		if None is not self.__model:
			r = LiveModelCatalog.from_antigravity({'clientModelConfigs': [{'label': self.__model, 'modelOrAlias': {'model': self.__model}}]})
		else:
			status_data = self.__query_status(ep, csrf, deadline)
			quota_data = self.__query_optional_quota(ep, csrf, deadline) if None is not status_data else None
			r = LiveModelCatalog.from_antigravity(status_data, quota_summary=quota_data)
		return r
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
	# 2026-12-29
	# "Route daemon policy adapters and classifiers through ControlPlaneGateway":
	# https://github.com/dmitry-ai/harness/issues/1287
	# @used-by :meth:`DaemonPolicyAdapter.__run_endpoint()`
	def __invoke_response(self, ep: tuple[str, int], csrf: str, prompt: str, req_ctx: tuple[str, float]) -> tuple[str, str]:
		model_id, rem = req_ctx
		status, data = self.__post_json(ep, self.METHOD_RESPONSE, {'model': model_id, 'prompt': prompt}, csrf, time.monotonic() + max(0.01, rem))
		if 200 != status or (not isinstance(data, dict)) or (not isinstance(data.get('response'), str)) or (not data['response'].strip()):
			raise RuntimeError(f'Antigravity daemon GetModelResponse failed for {model_id} (HTTP {status})')
		return (model_id, data['response'])
	# 2026-12-29
	# "Route daemon policy adapters and classifiers through ControlPlaneGateway":
	# https://github.com/dmitry-ai/harness/issues/1287
	# @used-by :meth:`DaemonPolicyAdapter.__build_run_cfg()`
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
	# @used-by :meth:`DaemonPolicyAdapter.__invoke_response()`
	# @used-by :meth:`DaemonPolicyAdapter.__query_optional_quota()`
	# @used-by :meth:`DaemonPolicyAdapter.__query_status()`
	def __post_json(self, ep: tuple[str, int], method: str, body: Mapping[str, Any], csrf: str, deadline: float) -> tuple[int, dict[str, Any] | None]:
		scheme, port = ep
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
	# 2026-12-29
	# "Route daemon policy adapters and classifiers through ControlPlaneGateway":
	# https://github.com/dmitry-ai/harness/issues/1287
	# @used-by :meth:`DaemonPolicyAdapter.__discover_catalog()`
	def __query_optional_quota(self, ep: tuple[str, int], csrf: str, deadline: float) -> Mapping[str, Any] | None:
		rem = deadline - time.monotonic()
		r: Mapping[str, Any] | None = None
		if 0.2 < rem:
			try:
				st, q_raw = self.__post_json(ep, self.METHOD_QUOTA, {}, csrf, min(deadline, time.monotonic() + self.QUOTA_RPC_TIMEOUT_S))
				r = q_raw if 200 == st and isinstance(q_raw, Mapping) else None
			except TimeoutError:
				r = None
		return r
	# 2026-12-29
	# "Route daemon policy adapters and classifiers through ControlPlaneGateway":
	# https://github.com/dmitry-ai/harness/issues/1287
	# @used-by :meth:`DaemonPolicyAdapter.__discover_catalog()`
	def __query_status(self, ep: tuple[str, int], csrf: str, deadline: float) -> Mapping[str, Any] | None:
		r: Mapping[str, Any] | None = None
		for method in (self.METHOD_MODELS, self.METHOD_FALLBACK_MODELS):
			status, data = self.__post_json(ep, method, {}, csrf, deadline)
			if 200 == status and isinstance(data, Mapping) and LiveModelCatalog.from_antigravity(data).entries:
				r = data
				break
		return r
	# 2026-12-29
	# "Route daemon policy adapters and classifiers through ControlPlaneGateway":
	# https://github.com/dmitry-ai/harness/issues/1287
	# @used-by :meth:`DaemonPolicyAdapter.extract()`
	def __run_endpoint(self, ep: tuple[str, int], prompt: str, gw: ControlPlaneGateway, run_cfg: Mapping[str, Any]) -> dict[str, Any] | None:
		catalog = self.__discover_catalog(ep, str(run_cfg['csrf']), float(run_cfg['deadline']))
		r: dict[str, Any] | None = None
		if catalog.entries:
			prof, ranked = gw.resolve_candidates(catalog, str(run_cfg['profile']), str(run_cfg['instance_key']), config=run_cfg['config'])
			rem = float(run_cfg['deadline']) - time.monotonic()
			if 0.0 >= rem:
				raise TimeoutError('Antigravity daemon exceeded timeout budget before GetModelResponse')
			ctx = {'catalog': catalog, 'expect_json': bool(run_cfg['expect_json']), 'instance_key': str(run_cfg['instance_key']), 'profile': prof, 'timeout': min(rem, prof.timeout_seconds)}
			r = gw.execute(ranked, lambda e, t: self.__invoke_response(ep, str(run_cfg['csrf']), prompt, (e.model_id, t)), ctx)
		return r
	# 2026-12-24 "Raise daemon policy extraction timeout and wire PreToolUse pending retry": https://github.com/dmitry-ai/harness/issues/892
	# 2026-12-29
	# "Route daemon policy adapters and classifiers through ControlPlaneGateway":
	# https://github.com/dmitry-ai/harness/issues/1287
	# @used-by tests/141–160/146.py::T146::t1
	# @used-by tests/141–160/146.py::T146::t5
	# @used-by tests/141–160/146.py::T146::t6
	def extract(self, prompt: str, *, expect_json: bool | None=None, profile: str='semantic_compiler', timeout: float=12.0) -> dict[str, Any]:
		daemon = self.__discover_daemon()
		gw, run_cfg = self.__build_run_cfg(daemon, profile, timeout, expect_json)
		res, last_err = (None, None)
		for ep in self.__endpoints(daemon):
			try:
				res = self.__run_endpoint(ep, prompt, gw, run_cfg)
			except TimeoutError:
				raise
			except RuntimeError as exc:
				self.__reraise_runtime(exc)
			except (OSError, ValueError) as exc:
				last_err = exc
			if None is not res:
				break
		if None is res:
			raise RuntimeError('Antigravity daemon GetModelResponse failed across loopback endpoints') from last_err
		return res
	# @used-by :meth:`DaemonPolicyAdapter.__post_json()`
	@staticmethod
	def __build_opener(scheme: str) -> urllib.request.OpenerDirector:
		handlers: list[Any] = [urllib.request.ProxyHandler({})]
		if 'https' == scheme:
			handlers.append(urllib.request.HTTPSHandler(context=ssl._create_unverified_context()))
		return urllib.request.build_opener(*handlers)
	# @used-by :meth:`DaemonPolicyAdapter.extract()`
	@staticmethod
	def __endpoints(daemon: Mapping[str, Any]) -> list[tuple[str, int]]:
		eps = [(s, int(daemon[k])) for s, k in (('http', 'http_port'), ('https', 'https_port')) if int is type(daemon.get(k)) and 0 < int(daemon[k]) < 65536]
		if not eps:
			raise RuntimeError('Antigravity daemon missing valid loopback port')
		return eps
	# @used-by :meth:`DaemonPolicyAdapter.__post_json()`
	@staticmethod
	def __is_timeout_exc(exc: BaseException) -> bool:
		reason = getattr(exc, 'reason', None)
		return isinstance(exc, TimeoutError) or isinstance(reason, TimeoutError) or 'timed out' in str(exc).lower()
	# 2026-12-29
	# "Route daemon policy adapters and classifiers through ControlPlaneGateway":
	# https://github.com/dmitry-ai/harness/issues/1287
	# @used-by :meth:`DaemonPolicyAdapter.extract()`
	@staticmethod
	def __reraise_runtime(exc: RuntimeError) -> None:
		if isinstance(exc.__cause__, TimeoutError):
			raise exc.__cause__ from exc
		raise exc