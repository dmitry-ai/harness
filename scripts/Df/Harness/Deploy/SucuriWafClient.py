# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from Df.Harness.Deploy.EnvironmentRegistry import EnvironmentRegistry
import ipaddress
import json
import os
# 2026-12-27 "Add Sucuri WAF API client and sucuri-waf CLI command": https://github.com/dmitry-ai/harness/issues/1032
class SucuriWafClient:
	API_URL = 'https://waf.sucuri.net/api?v2'
	CLI_ACTIONS = ('allowlist-ip', 'audit-trails', 'clear-cache', 'delete-allowlist-ip', 'show-settings')
	MIN_IPV4_PREFIX = 16
	MIN_IPV6_PREFIX = 64
	# 2026-12-27 "Add Sucuri WAF API client and sucuri-waf CLI command": https://github.com/dmitry-ai/harness/issues/1032
	# @used-by :meth:`SucuriWafClient.from_project()`
	# @used-by tests/61–80/65.py::T65::t1
	# @used-by tests/61–80/65.py::T65::t2
	# @used-by tests/61–80/65.py::T65::t3
	# @used-by tests/61–80/65.py::T65::t4
	# @used-by tests/61–80/65.py::T65::t5
	# @used-by tests/61–80/65.py::T65::t7
	# @used-by tests/61–80/65.py::T65::t9
	def __init__(self, api_key: str, api_secret: str, *, http_fn: Callable[..., tuple[int, str]] | None=None, timeout: float=30.0) -> None:
		self.__api_key = str(api_key or '').strip()
		self.__api_secret = str(api_secret or '').strip()
		self.__http = http_fn if None is not http_fn else self.__default_http
		self.__timeout = max(1.0, float(timeout or 30.0))
	# 2026-12-27 "Add Sucuri WAF API client and sucuri-waf CLI command": https://github.com/dmitry-ai/harness/issues/1032
	# @used-by :meth:`SucuriWafClient.allowlist_ip()`
	# @used-by :meth:`SucuriWafClient.audit_trails()`
	# @used-by :meth:`SucuriWafClient.clear_cache()`
	# @used-by :meth:`SucuriWafClient.delete_allowlist_ip()`
	# @used-by :meth:`SucuriWafClient.show_settings()`
	def __call_api(self, action: str, params: Mapping[str, str] | None=None) -> dict[str, Any]:
		form: dict[str, str] = {'a': action, 'k': self.__api_key, 's': self.__api_secret}
		for k, v in (params or {}).items():
			if str(v):
				form[str(k)] = str(v)
		hdrs = {'Content-Type': 'application/x-www-form-urlencoded', 'User-Agent': 'Harness-SucuriWafClient/1.0'}
		try:
			status, body = self.__http(self.API_URL, body_bytes=urlencode(form).encode('utf-8'), headers=hdrs, timeout=self.__timeout)
		except Exception as exc:
			r: dict[str, Any] = {'action': action, 'api_status': None, 'error': self.__redact(str(exc)), 'messages': [], 'output': None, 'status': 0, 'valid': False}
		else:
			r = self.__parse_response(action, int(status), str(body or ''))
		return r
	# 2026-12-27 "Add Sucuri WAF API client and sucuri-waf CLI command": https://github.com/dmitry-ai/harness/issues/1032
	# @used-by :meth:`SucuriWafClient.__call_api()`
	def __parse_response(self, action: str, status: int, body: str) -> dict[str, Any]:
		clean_body = self.__redact(body)
		if not (200 <= status < 300):
			r: dict[str, Any] = {'action': action, 'api_status': None, 'error': f'SUCURI_HTTP_ERROR: HTTP {status} ({clean_body[:300]})', 'messages': [], 'output': None, 'status': status, 'valid': False}
		else:
			try:
				doc = json.loads(clean_body)
			except ValueError:
				r = {'action': action, 'api_status': None, 'error': f'SUCURI_NON_JSON: {clean_body[:300]}', 'messages': [], 'output': None, 'status': status, 'valid': False}
			else:
				st = doc.get('status') if isinstance(doc, Mapping) else None
				ok = (1 == st) or (True is st) or ('1' == str(st or '').strip())
				msgs = self.__redact_obj(doc.get('messages') if isinstance(doc, Mapping) else [])
				out = self.__redact_obj(doc.get('output') if isinstance(doc, Mapping) else None)
				err = '' if ok else f'SUCURI_API_REJECTED: status={st!r} messages={msgs!r}'
				r = {'action': action, 'api_status': st, 'error': err, 'messages': msgs, 'output': out, 'status': status, 'valid': ok}
		return r
	# 2026-12-27 "Add Sucuri WAF API client and sucuri-waf CLI command": https://github.com/dmitry-ai/harness/issues/1032
	# @used-by :meth:`SucuriWafClient.__call_api()`
	# @used-by :meth:`SucuriWafClient.__parse_response()`
	# @used-by :meth:`SucuriWafClient.__redact_obj()`
	def __redact(self, text: str) -> str:
		r = str(text or '')
		for sec in (self.__api_key, self.__api_secret):
			if sec:
				r = r.replace(sec, '[REDACTED]')
		return r
	# 2026-12-27 "Add Sucuri WAF API client and sucuri-waf CLI command": https://github.com/dmitry-ai/harness/issues/1032
	# @used-by :meth:`SucuriWafClient.__parse_response()`
	def __redact_obj(self, val: Any) -> Any:
		if isinstance(val, str):
			r: Any = self.__redact(val)
		elif isinstance(val, list):
			r = [self.__redact_obj(x) for x in val]
		elif isinstance(val, Mapping):
			r = {self.__redact(str(k)): self.__redact_obj(v) for k, v in val.items()}
		else:
			r = val
		return r
	# 2026-12-27 "Add Sucuri WAF API client and sucuri-waf CLI command": https://github.com/dmitry-ai/harness/issues/1032
	# @used-by :meth:`SucuriWafClient.__dispatch_cli_action()`
	# @used-by tests/61–80/65.py::T65::t2
	# @used-by tests/61–80/65.py::T65::t3
	# @used-by tests/61–80/65.py::T65::t4
	def allowlist_ip(self, ip: str, *, duration: int=0) -> dict[str, Any]:
		dur = int(duration or 0)
		norm, err = self.__validate_ip(ip)
		if 0 > dur:
			r: dict[str, Any] = {'action': 'whitelist_ip', 'error': f'INVALID_DURATION: duration must be >= 0, got {dur}', 'valid': False}
		elif err:
			r = {'action': 'whitelist_ip', 'error': err, 'valid': False}
		else:
			params = {'ip': norm}
			if 0 < dur:
				params['duration'] = str(dur)
			r = self.__call_api('whitelist_ip', params)
		return r
	# 2026-12-27 "Add Sucuri WAF API client and sucuri-waf CLI command": https://github.com/dmitry-ai/harness/issues/1032
	# @used-by :meth:`SucuriWafClient.__dispatch_cli_action()`
	# @used-by tests/61–80/65.py::T65::t5
	def audit_trails(self, *, date: str='', query: str='', limit: int=20) -> dict[str, Any]:
		params: dict[str, str] = {'format': 'json', 'limit': str(max(1, int(limit or 20)))}
		if str(date or '').strip():
			params['date'] = str(date).strip()
		if str(query or '').strip():
			params['query'] = str(query).strip()
		return self.__call_api('audit_trails', params)
	# 2026-12-27 "Add Sucuri WAF API client and sucuri-waf CLI command": https://github.com/dmitry-ai/harness/issues/1032
	# @used-by :meth:`SucuriWafClient.__dispatch_cli_action()`
	# @used-by tests/61–80/65.py::T65::t5
	def clear_cache(self, *, path: str='') -> dict[str, Any]:
		clean = str(path or '').strip().lstrip('/')
		params = {'file': clean} if clean else {}
		return self.__call_api('clear_cache', params)
	# 2026-12-27 "Add Sucuri WAF API client and sucuri-waf CLI command": https://github.com/dmitry-ai/harness/issues/1032
	# @used-by :meth:`SucuriWafClient.__dispatch_cli_action()`
	# @used-by tests/61–80/65.py::T65::t4
	def delete_allowlist_ip(self, ip: str) -> dict[str, Any]:
		norm, err = self.__validate_ip(ip)
		if err:
			r: dict[str, Any] = {'action': 'delete_whitelist_ip', 'error': err, 'valid': False}
		else:
			r = self.__call_api('delete_whitelist_ip', {'ip': norm})
		return r
	# 2026-12-27 "Add Sucuri WAF API client and sucuri-waf CLI command": https://github.com/dmitry-ai/harness/issues/1032
	# @used-by :meth:`SucuriWafClient.__dispatch_cli_action()`
	# @used-by tests/61–80/65.py::T65::t1
	# @used-by tests/61–80/65.py::T65::t7
	# @used-by tests/61–80/65.py::T65::t9
	def show_settings(self) -> dict[str, Any]:
		return self.__call_api('show_settings')
	# 2026-12-27 "Add Sucuri WAF API client and sucuri-waf CLI command": https://github.com/dmitry-ai/harness/issues/1032
	# @used-by :meth:`SucuriWafClient.__init__()`
	@staticmethod
	def __default_http(url: str, *, body_bytes: bytes | None=None, headers: Mapping[str, str] | None=None, timeout: float=30.0) -> tuple[int, str]:
		req = Request(url, data=body_bytes, headers=dict(headers or {}), method='POST')
		try:
			with urlopen(req, timeout=timeout) as resp:
				r = (int(getattr(resp, 'status', 200)), resp.read(262144).decode('utf-8', errors='replace'))
		except HTTPError as exc:
			r = (int(exc.code), exc.read(262144).decode('utf-8', errors='replace'))
		except (OSError, URLError) as exc:
			r = (0, str(exc))
		return r
	# 2026-12-27 "Add Sucuri WAF API client and sucuri-waf CLI command": https://github.com/dmitry-ai/harness/issues/1032
	# @used-by :meth:`SucuriWafClient.execute_cli()`
	@staticmethod
	def __dispatch_cli_action(cli: SucuriWafClient, args: Any) -> dict[str, Any]:
		act = str(getattr(args, 'action', '') or '').strip()
		if 'show-settings' == act:
			r = cli.show_settings()
		elif 'allowlist-ip' == act:
			r = cli.allowlist_ip(str(getattr(args, 'ip', '') or ''), duration=int(getattr(args, 'duration', 0) or 0))
		elif 'delete-allowlist-ip' == act:
			r = cli.delete_allowlist_ip(str(getattr(args, 'ip', '') or ''))
		elif 'audit-trails' == act:
			r = cli.audit_trails(date=str(getattr(args, 'date', '') or ''), query=str(getattr(args, 'query', '') or ''), limit=int(getattr(args, 'limit', 20) or 20))
		elif 'clear-cache' == act:
			r = cli.clear_cache(path=str(getattr(args, 'path', '') or ''))
		else:
			r = {'action': act, 'error': f'UNSUPPORTED_SUCURI_ACTION: {act!r}', 'valid': False}
		return r
	# 2026-12-27 "Add Sucuri WAF API client and sucuri-waf CLI command": https://github.com/dmitry-ai/harness/issues/1032
	# @used-by :meth:`SucuriWafClient.__validate_ip()`
	@classmethod
	def __validate_cidr(cls, text: str) -> tuple[str, str]:
		try:
			net = ipaddress.ip_network(text, strict=False)
		except ValueError as exc:
			r = ('', f'INVALID_CIDR: {exc}')
		else:
			min_pref = cls.MIN_IPV4_PREFIX if 4 == net.version else cls.MIN_IPV6_PREFIX
			r = ('', f'CIDR_TOO_BROAD: IPv{net.version} prefix /{net.prefixlen} is broader than /{min_pref} limit') if min_pref > net.prefixlen else (str(net), '')
		return r
	# 2026-12-27 "Add Sucuri WAF API client and sucuri-waf CLI command": https://github.com/dmitry-ai/harness/issues/1032
	# @used-by :meth:`SucuriWafClient.allowlist_ip()`
	# @used-by :meth:`SucuriWafClient.delete_allowlist_ip()`
	@classmethod
	def __validate_ip(cls, raw_ip: str) -> tuple[str, str]:
		text = str(raw_ip or '').strip()
		if not text:
			r = ('', 'INVALID_IP: --ip is required')
		elif '/' in text:
			r = cls.__validate_cidr(text)
		else:
			try:
				r = (str(ipaddress.ip_address(text)), '')
			except ValueError as exc:
				r = ('', f'INVALID_IP: {exc}')
		return r
	# 2026-12-27 "Add Sucuri WAF API client and sucuri-waf CLI command": https://github.com/dmitry-ai/harness/issues/1032
	# @used-by :meth:`SucuriWafClient.register_commands()`
	# @used-by tests/61–80/65.py::T65::t8
	@classmethod
	def execute_cli(cls, args: Any, *, http_fn: Callable[..., tuple[int, str]] | None=None) -> dict[str, Any]:
		built = cls.from_project(args.project, env_name=str(getattr(args, 'env', 'production') or 'production'), http_fn=http_fn, timeout=float(getattr(args, 'timeout', 30.0) or 30.0))
		if not built.get('valid'):
			r = {'error': built['error'], 'valid': False}
		else:
			r = cls.__dispatch_cli_action(built['client'], args)
		return r
	# 2026-12-27 "Add Sucuri WAF API client and sucuri-waf CLI command": https://github.com/dmitry-ai/harness/issues/1032
	# @used-by :meth:`SucuriWafClient.execute_cli()`
	# @used-by tests/61–80/65.py::T65::t6
	@classmethod
	def from_project(cls, project_root: Path | str, *, env_name: str='production', http_fn: Callable[..., tuple[int, str]] | None=None, timeout: float=30.0) -> dict[str, Any]:
		ec = EnvironmentRegistry.load(project_root).get(env_name).get('edge_cache') or {}
		prov = str(ec.get('provider') or '').strip().lower()
		if 'sucuri_waf' != prov:
			r: dict[str, Any] = {'error': f'SUCURI_PROVIDER_REQUIRED: env {env_name!r} has provider {prov!r}', 'valid': False}
		else:
			api_k = os.environ.get(str(ec.get('api_key_env') or '').strip(), '').strip()
			api_s = os.environ.get(str(ec.get('api_secret_env') or '').strip(), '').strip()
			if not api_k or (not api_s):
				r = {'error': 'SUCURI_CREDENTIALS_MISSING: configure api_key_env and api_secret_env in environment', 'valid': False}
			else:
				r = {'client': cls(api_k, api_s, http_fn=http_fn, timeout=timeout), 'valid': True}
		return r
	# 2026-12-27 "Add Sucuri WAF API client and sucuri-waf CLI command": https://github.com/dmitry-ai/harness/issues/1032
	# @used-by :func:`Df.Harness.lib.cli_registry_defs._register_tool_group()`
	@classmethod
	def register_commands(cls, register_fn: Callable[..., None]) -> None:
		specs = (('action', {'choices': cls.CLI_ACTIONS, 'help': 'Sucuri WAF API v2 operation'}), ('project', {'type': Path, 'help': 'Project root containing environments.json'}), ('--env', {'default': 'production', 'help': 'Environment key in environments.json (default: production)'}), ('--ip', {'default': '', 'help': 'IP address or CIDR (IPv4 /16-/32, IPv6 /64-/128) for allowlist-ip / delete-allowlist-ip'}), ('--duration', {'type': int, 'default': 0, 'help': 'Optional non-negative temporary allowlist duration in seconds'}), ('--path', {'default': '', 'help': 'Optional relative path for clear-cache'}), ('--date', {'default': '', 'help': 'Audit date YYYY-MM-DD for audit-trails'}), ('--query', {'default': '', 'help': 'Audit filter substring for audit-trails'}), ('--limit', {'type': int, 'default': 20, 'help': 'Max audit rows (default: 20)'}), ('--timeout', {'type': float, 'default': 30.0, 'help': 'HTTP timeout in seconds (default: 30)'}))
		register_fn('sucuri-waf', 'Inspect and manage Sucuri Website Firewall settings, IP allowlists, cache, and audit trails via API v2', specs, cls.execute_cli, exit_code_fn=lambda res: 0 if res.get('valid') else 2)
