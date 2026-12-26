# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Mapping, Sequence
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
import json
import os
# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
class EdgeCachePurger:
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`Df.Harness.Deploy.AbstractDeployOrchestrator.AbstractDeployOrchestrator.__init__()`
	# @used-by tests/1–20/15.py::T15::t10
	# @used-by tests/1–20/15.py::T15::t14
	# @used-by tests/1–20/15.py::T15::t9
	# @used-by tests/1–20/7.py::T7::_make_orchestrator
	# @used-by tests/1–20/7.py::T7::t6
	def __init__(self, *, http_fn: Callable[..., tuple[int, str]] | None=None, command_fn: Callable[[str], dict[str, Any]] | None=None) -> None:
		self.__http = http_fn if None is not http_fn else self.__default_http
		self.__command = command_fn
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`EdgeCachePurger.__init__()`
	# @used-by tests/1–20/7.py::T7::t15
	@staticmethod
	def __default_http(url: str, *, method: str='GET', headers: Mapping[str, str] | None=None, body: bytes | None=None, timeout: float=30.0) -> tuple[int, str]:
		req = Request(url, data=body, headers=dict(headers or {}), method=method)
		try:
			with urlopen(req, timeout=timeout) as resp:
				r = (int(getattr(resp, 'status', 200)), resp.read(65536).decode('utf-8', errors='replace'))
		except HTTPError as exc:
			r = (int(exc.code), exc.read(65536).decode('utf-8', errors='replace'))
		except (OSError, URLError) as exc:
			r = (0, str(exc))
		return r
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`EdgeCachePurger.purge()`
	def __purge_cloudflare(self, cfg: Mapping[str, Any], timeout: float) -> dict[str, Any]:
		zone = str(cfg.get('zone_id') or '').strip()
		tok = os.environ.get(str(cfg.get('api_token_env') or '').strip(), '').strip()
		if not zone or (not tok):
			r: dict[str, Any] = {'error': 'CLOUDFLARE_CREDENTIALS_MISSING: configure zone_id and api_token_env', 'ok': False, 'provider': 'cloudflare'}
		else:
			url = f'https://api.cloudflare.com/client/v4/zones/{zone}/purge_cache'
			status, body = self.__http(url, method='POST', headers={'Authorization': f'Bearer {tok}', 'Content-Type': 'application/json'}, body=json.dumps({'purge_everything': True}).encode('utf-8'), timeout=timeout)
			ok = 200 <= status < 300
			r = {'body': body[:1000], 'error': '' if ok else f'CLOUDFLARE_PURGE_FAILED: HTTP {status}', 'ok': ok, 'provider': 'cloudflare', 'status': status}
		return r
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`EdgeCachePurger.purge()`
	def __purge_sucuri(self, cfg: Mapping[str, Any], timeout: float) -> dict[str, Any]:
		api_k = os.environ.get(str(cfg.get('api_key_env') or '').strip(), '').strip()
		api_s = os.environ.get(str(cfg.get('api_secret_env') or '').strip(), '').strip()
		if not api_k or (not api_s):
			r: dict[str, Any] = {'error': 'SUCURI_CREDENTIALS_MISSING: configure api_key_env and api_secret_env', 'ok': False, 'provider': 'sucuri_waf'}
		else:
			qs = urlencode({'a': 'clearcache', 'k': api_k, 's': api_s})
			url = f'https://waf.sucuri.net/api?v2&{qs}'
			status, body = self.__http(url, method='GET', headers={'User-Agent': 'Harness-EdgeCachePurger/1.0'}, body=None, timeout=timeout)
			ok = 200 <= status < 300
			r = {'body': body[:1000], 'error': '' if ok else f'SUCURI_PURGE_FAILED: HTTP {status}', 'ok': ok, 'provider': 'sucuri_waf', 'status': status}
		return r
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`EdgeCachePurger.purge()`
	@staticmethod
	def __run_post_commands(cmds: Sequence[str], runner: Callable[[str], dict[str, Any]] | None) -> tuple[list[dict[str, Any]], list[str], bool]:
		results, errors, timed_out = ([], [], False)
		for raw in cmds:
			cmd = str(raw or '').strip()
			if not cmd:
				continue
			if None is runner:
				results.append({'command': cmd, 'ok': False, 'skipped': True})
				errors.append(f'POST_DEPLOY_COMMAND_NO_RUNNER: cannot execute {cmd!r}')
			else:
				res = runner(cmd)
				results.append({'command': cmd, **res})
				if not res.get('ok'):
					errors.append(f'POST_DEPLOY_COMMAND_FAILED: {cmd!r}')
				if bool(res.get('timed_out')):
					timed_out = True
					break
		return (results, errors, timed_out)
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`Df.Harness.Deploy.AbstractDeployOrchestrator.AbstractDeployOrchestrator.__verify_and_finalize()`
	@property
	def has_command_runner(self) -> bool:
		return None is not self.__command
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`Df.Harness.Deploy.AbstractDeployOrchestrator.AbstractDeployOrchestrator.__verify_and_finalize()`
	# @used-by tests/1–20/7.py::T7::t6
	def purge(self, edge_cache_cfg: Mapping[str, Any] | None, *, post_deploy_commands: Sequence[str]=(), command_fn: Callable[[str], dict[str, Any]] | None=None, timeout: float=30.0) -> dict[str, Any]:
		cfg = edge_cache_cfg if isinstance(edge_cache_cfg, Mapping) else {}
		prov = str(cfg.get('provider') or 'none').strip().lower()
		if 'none' == prov:
			p_res: dict[str, Any] = {'error': '', 'ok': True, 'provider': 'none', 'status': 0}
		elif 'sucuri_waf' == prov:
			p_res = self.__purge_sucuri(cfg, timeout)
		elif 'cloudflare' == prov:
			p_res = self.__purge_cloudflare(cfg, timeout)
		else:
			p_res = {'error': f'UNKNOWN_EDGE_CACHE_PROVIDER: {prov!r}', 'ok': False, 'provider': prov, 'status': 0}
		eff_runner = command_fn if None is not command_fn else self.__command
		cmd_res, cmd_errs, timed_out = self.__run_post_commands(post_deploy_commands, eff_runner)
		errs = ([p_res['error']] if p_res.get('error') else []) + cmd_errs
		return {'commands': cmd_res, 'errors': errs, 'ok': bool(p_res.get('ok')) and (not cmd_errs), 'purge': p_res, 'timed_out': timed_out}