# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from urllib.parse import urlparse
from Df.Harness.Codec.ShellArgCodec import ShellArgCodec
import os
import re
# 2026-12-27 "Harden local Magento vhost verification and static Harness rule guards": https://github.com/dmitry-ai/harness/issues/1035
class MagentoLocalVhostCheck:
	__APACHE_DEFINE_RE = re.compile(r'^\s*Define\s+([A-Za-z_][A-Za-z0-9_]*)\s+(.+?)\s*$', re.I)
	__APACHE_DOCROOT_RE = re.compile(r'^\s*DocumentRoot\s+(.+?)\s*$', re.I)
	__APACHE_HOST_RE = re.compile(r'^\s*(?:ServerName|ServerAlias)\s+(.+?)\s*$', re.I | re.M)
	__APACHE_PORT_RE = re.compile(r'(?:^\s*Listen\s+(?:\[[^\]]+\]:|[^\s:]+:)?(\d+)\b|<VirtualHost\s+[^>]*:(\d+)\s*>)', re.I | re.M)
	__NGINX_HOST_RE = re.compile(r'^server_name\s+(.+)$', re.I | re.S)
	__NGINX_LISTEN_RE = re.compile(r'^listen\s+(?:\[[^\]]+\]:|[^\s:;]+:)?(\d+)\b', re.I)
	__NGINX_PROXY_PORT_RE = re.compile(r'^proxy_pass\s+https?://(?:\[[^\]]+\]|[^/:\s;]+):(\d+)\b', re.I)
	__NGINX_ROOT_RE = re.compile(r'^root\s+(.+)$', re.I | re.S)
	__NGINX_SET_RE = re.compile(r'^set\s+\$([A-Za-z_][A-Za-z0-9_]*)\s+(.+)$', re.I | re.S)
	__NGINX_VAR_RE = re.compile(r'\$(?:\{([A-Za-z_][A-Za-z0-9_]*)\}|([A-Za-z_][A-Za-z0-9_]*))')
	__VAR_RE = re.compile(r'\$\{([A-Za-z_][A-Za-z0-9_]*)\}')
	# 2026-12-27 "Harden local Magento vhost verification and static Harness rule guards": https://github.com/dmitry-ai/harness/issues/1035
	# @used-by :meth:`MagentoLocalVhostCheck.__discover_vhosts()`
	@classmethod
	def __apache_match(cls, text: str, ports: set[int], hosts: set[str]) -> bool:
		clean = cls.__strip_comments(text)
		found_p = {int(raw) for m in cls.__APACHE_PORT_RE.finditer(clean) if (raw := m.group(1) or m.group(2))}
		found_h = {cls.__norm_host(tok) for m in cls.__APACHE_HOST_RE.finditer(clean) for tok in m.group(1).split()}
		found_h.discard('')
		return cls.__match_endpoints(ports, hosts, found_p, found_h)
	# 2026-12-27 "Harden local Magento vhost verification and static Harness rule guards": https://github.com/dmitry-ai/harness/issues/1035
	# @used-by :meth:`MagentoLocalVhostCheck.__validate_vhost()`
	@classmethod
	def __check_root_entry(cls, server: str, conf: Path, raw_val: str, ctx: Mapping[str, Any]) -> tuple[dict[str, Any], str | None]:
		expanded = cls.__expand_vars(ShellArgCodec.unquote(str(raw_val or '').strip()), ctx['vars_map'], allow_dollar='nginx' == server)
		exp_root: Path = ctx['expected']
		if '${' in expanded or ('nginx' == server and bool(cls.__NGINX_VAR_RE.search(expanded))):
			err: str | None = f'VHOST_VAR_UNRESOLVED: {server} root contains unresolved variable in {conf.as_posix()}: {expanded}'
			chk = {'config': conf.as_posix(), 'ok': False, 'resolved_root': expanded, 'server': server}
		else:
			res_p = Path(expanded).resolve()
			allowed = {cls.__norm_key(exp_root), cls.__norm_key(exp_root / 'pub')}
			if not res_p.is_dir():
				err = f'VHOST_ROOT_NOT_FOUND: {server} root does not exist on disk: {res_p.as_posix()} (expected {exp_root.as_posix()}) in {conf.as_posix()}'
			elif cls.__norm_key(res_p) not in allowed:
				err = f'VHOST_ROOT_MISMATCH: {server} root {res_p.as_posix()} does not match active local root_dir {exp_root.as_posix()} in {conf.as_posix()}'
			else:
				err = None
			chk = {'config': conf.as_posix(), 'ok': None is err, 'resolved_root': res_p.as_posix(), 'server': server}
		return (chk, err)
	# 2026-12-27 "Harden local Magento vhost verification and static Harness rule guards": https://github.com/dmitry-ai/harness/issues/1035
	# @used-by :meth:`MagentoLocalVhostCheck.__discover_vhosts()`
	@staticmethod
	def __discover_in_dir(sites_dir: Path | None, matcher) -> Path | None:
		r: Path | None = None
		if None is not sites_dir and sites_dir.is_dir():
			for fp in sorted(sites_dir.glob('*.conf')):
				try:
					txt = fp.read_text(encoding='utf-8', errors='replace')
				except OSError:
					continue
				if matcher(txt):
					r = fp.resolve()
					break
		return r
	# 2026-12-27 "Harden local Magento vhost verification and static Harness rule guards": https://github.com/dmitry-ai/harness/issues/1035
	# @used-by :meth:`MagentoLocalVhostCheck.evaluate()`
	@classmethod
	def __discover_vhosts(cls, env_cfg: Mapping[str, Any], pp: Any, overrides: Mapping[str, Any], vars_map: Mapping[str, str]) -> list[tuple[str, Path]]:
		ports, hosts = cls.__env_endpoints(env_cfg)
		ng_conf = cls.__explicit_path(overrides, pp, 'nginx_conf', 'nginx_vhost_conf')
		if None is ng_conf and (ports or hosts):
			ng_dir = cls.__sites_dir(overrides, pp, vars_map, ('nginx_sites_dir', 'NGINX_SITES_DIR'))
			ng_conf = cls.__discover_in_dir(ng_dir, lambda txt: cls.__nginx_match(txt, ports, hosts))
		ap_ports = set(ports)
		if None is not ng_conf and ng_conf.is_file():
			ap_ports.update(cls.__nginx_proxy_ports(ng_conf.read_text(encoding='utf-8', errors='replace')))
		ap_conf = cls.__explicit_path(overrides, pp, 'apache_conf', 'apache_vhost_conf')
		if None is ap_conf and (ap_ports or hosts):
			ap_dir = cls.__sites_dir(overrides, pp, vars_map, ('apache_sites_dir', 'APACHE_SITES_DIR'))
			ap_conf = cls.__discover_in_dir(ap_dir, lambda txt: cls.__apache_match(txt, ap_ports, hosts))
		return [(srv, p) for srv, p in (('apache', ap_conf), ('nginx', ng_conf)) if None is not p]
	# 2026-12-27 "Harden local Magento vhost verification and static Harness rule guards": https://github.com/dmitry-ai/harness/issues/1035
	# @used-by :meth:`MagentoLocalVhostCheck.__discover_vhosts()`
	@staticmethod
	def __env_endpoints(env_cfg: Mapping[str, Any]) -> tuple[set[int], set[str]]:
		raw_urls = ([str(env_cfg['url'])] if env_cfg.get('url') else []) + [str(u) for u in (env_cfg.get('verify_urls') or ()) if u]
		ports, hosts = (set(), set())
		for u in raw_urls:
			try:
				parsed = urlparse(u)
			except ValueError:
				continue
			if None is not parsed.port:
				ports.add(int(parsed.port))
			if parsed.hostname:
				hosts.add(parsed.hostname.lower())
		return (ports, hosts)
	# 2026-12-27 "Harden local Magento vhost verification and static Harness rule guards": https://github.com/dmitry-ai/harness/issues/1035
	# @used-by :meth:`MagentoLocalVhostCheck.evaluate()`
	@classmethod
	def __evaluate_vhosts(cls, vhosts: list[tuple[str, Path]], expected: Path | None, vars_map: Mapping[str, str]) -> dict[str, Any]:
		if not vhosts:
			r: dict[str, Any] = {'checks': [], 'errors': [], 'expected_root': expected.as_posix() if None is not expected else '', 'skipped': True, 'valid': True}
		elif None is expected:
			r = {'checks': [], 'errors': ['VHOST_EXPECTED_ROOT_MISSING: cannot resolve active local root_dir'], 'expected_root': '', 'skipped': False, 'valid': False}
		else:
			checks, errs = ([], [])
			for srv, conf in vhosts:
				c_list, e_list = cls.__validate_vhost(srv, conf, expected, vars_map)
				checks.extend(c_list)
				errs.extend(e_list)
			r = {'checks': checks, 'errors': errs, 'expected_root': expected.as_posix(), 'skipped': False, 'valid': not errs}
		return r
	# 2026-12-27 "Harden local Magento vhost verification and static Harness rule guards": https://github.com/dmitry-ai/harness/issues/1035
	# @used-by :meth:`MagentoLocalVhostCheck.__check_root_entry()`
	@classmethod
	def __expand_vars(cls, raw: str, vars_map: Mapping[str, str], *, allow_dollar: bool=False) -> str:
		cur = raw
		for _ in range(4):
			nxt = cls.__VAR_RE.sub(lambda m: str(vars_map[m.group(1)]) if m.group(1) in vars_map else m.group(0), cur)
			if allow_dollar:
				nxt = cls.__NGINX_VAR_RE.sub(lambda m: str(vars_map[k]) if (k := m.group(1) or m.group(2)) in vars_map else m.group(0), nxt)
			if nxt == cur:
				break
			cur = nxt
		return cur
	# 2026-12-27 "Harden local Magento vhost verification and static Harness rule guards": https://github.com/dmitry-ai/harness/issues/1035
	# @used-by :meth:`MagentoLocalVhostCheck.__discover_vhosts()`
	@staticmethod
	def __explicit_path(overrides: Mapping[str, Any], pp: Any, ov_key: str, pp_key: str) -> Path | None:
		raw = overrides.get(ov_key)
		if None is not raw and str(raw).strip():
			r: Path | None = Path(str(raw).strip()).resolve()
		elif None is not pp:
			cand = str((getattr(pp, 'paths_str', None) or {}).get(pp_key) or '').strip()
			r = Path(cand).resolve() if cand and '${' not in cand else None
		else:
			r = None
		return r
	# 2026-12-27 "Harden local Magento vhost verification and static Harness rule guards": https://github.com/dmitry-ai/harness/issues/1035
	# @used-by :meth:`MagentoLocalVhostCheck.__validate_vhost()`
	@classmethod
	def __extract_roots(cls, server: str, text: str) -> list[str]:
		if 'apache' == server:
			r = [m.group(1).strip() for ln in cls.__strip_comments(text).splitlines() if None is not (m := cls.__APACHE_DOCROOT_RE.match(ln))]
		else:
			r = [m.group(1).strip() for st in cls.__nginx_directives(text) if None is not (m := cls.__NGINX_ROOT_RE.match(st))]
		return r
	# 2026-12-27 "Harden local Magento vhost verification and static Harness rule guards": https://github.com/dmitry-ai/harness/issues/1035
	# @used-by :meth:`MagentoLocalVhostCheck.__validate_vhost()`
	@classmethod
	def __load_apache_defines(cls, conf: Path) -> dict[str, str]:
		defs: dict[str, str] = {}
		for src in (conf.parent.parent / 'httpd.conf', conf):
			if src.is_file():
				try:
					clean = cls.__strip_comments(src.read_text(encoding='utf-8', errors='replace'))
				except OSError:
					continue
				for ln in clean.splitlines():
					if None is not (m := cls.__APACHE_DEFINE_RE.match(ln)):
						defs[m.group(1)] = ShellArgCodec.unquote(str(m.group(2) or '').strip())
		return defs
	# 2026-12-27 "Harden local Magento vhost verification and static Harness rule guards": https://github.com/dmitry-ai/harness/issues/1035
	# @used-by :meth:`MagentoLocalVhostCheck.__validate_vhost()`
	@classmethod
	def __load_nginx_sets(cls, text: str) -> dict[str, str]:
		return {m.group(1): ShellArgCodec.unquote(str(m.group(2) or '').strip()) for st in cls.__nginx_directives(text) if None is not (m := cls.__NGINX_SET_RE.match(st))}
	# 2026-12-27 "Harden local Magento vhost verification and static Harness rule guards": https://github.com/dmitry-ai/harness/issues/1035
	# @used-by :meth:`MagentoLocalVhostCheck.__load_vars()`
	@staticmethod
	def __load_overlay_vars(pp: Any) -> dict[str, str]:
		out: dict[str, str] = {}
		ov = getattr(pp, 'overlay', None)
		ov_map = ov.get('variables') if isinstance(ov, Mapping) else None
		if isinstance(ov_map, Mapping):
			var_fn = getattr(pp, 'var', None)
			for k, v in ov_map.items():
				res = var_fn(str(k)) if callable(var_fn) else None
				out[str(k)] = str(res) if isinstance(res, str) else str(v)
		return out
	# 2026-12-27 "Harden local Magento vhost verification and static Harness rule guards": https://github.com/dmitry-ai/harness/issues/1035
	# @used-by :meth:`MagentoLocalVhostCheck.evaluate()`
	@staticmethod
	def __load_project_paths(project_root: Path | str) -> Any:
		try:
			from agent_tools.path_registry import project_paths
			r: Any = project_paths(Path(project_root).resolve())
		except (FileNotFoundError, OSError, ValueError):
			r = None
		return r
	# 2026-12-27 "Harden local Magento vhost verification and static Harness rule guards": https://github.com/dmitry-ai/harness/issues/1035
	# @used-by :meth:`MagentoLocalVhostCheck.__load_vars()`
	@staticmethod
	def __load_registry_vars(pp: Any) -> dict[str, str]:
		reg = getattr(pp, 'registry', None)
		if None is reg:
			try:
				from Df.Harness.lib.path_resolve import dfh_load_registry
				reg = dfh_load_registry()
			except (FileNotFoundError, OSError, ValueError):
				reg = None
		rv = getattr(reg, 'resolved_variables', None) if None is not reg else None
		return {str(k): str(v) for k, v in rv.items() if isinstance(v, str)} if isinstance(rv, Mapping) else {}
	# 2026-12-27 "Harden local Magento vhost verification and static Harness rule guards": https://github.com/dmitry-ai/harness/issues/1035
	# @used-by :meth:`MagentoLocalVhostCheck.evaluate()`
	@classmethod
	def __load_vars(cls, pp: Any, overrides: Mapping[str, Any]) -> dict[str, str]:
		ov_vars = overrides.get('vars')
		extra = {str(k): str(v) for k, v in ov_vars.items() if isinstance(v, str)} if isinstance(ov_vars, Mapping) else {}
		return {**cls.__load_registry_vars(pp), **cls.__load_overlay_vars(pp), **extra}
	# 2026-12-27 "Harden local Magento vhost verification and static Harness rule guards": https://github.com/dmitry-ai/harness/issues/1035
	# @used-by :meth:`MagentoLocalVhostCheck.__apache_match()`
	# @used-by :meth:`MagentoLocalVhostCheck.__nginx_match()`
	@staticmethod
	def __match_endpoints(ports: set[int], hosts: set[str], found_p: set[int], found_h: set[str]) -> bool:
		custom_p = ports - {80, 443}
		return bool(custom_p & found_p) if custom_p else (bool(hosts & found_h) and ((not ports) or bool(ports & found_p)))
	# 2026-12-27 "Harden local Magento vhost verification and static Harness rule guards": https://github.com/dmitry-ai/harness/issues/1035
	# @used-by :meth:`MagentoLocalVhostCheck.__extract_roots()`
	# @used-by :meth:`MagentoLocalVhostCheck.__load_nginx_sets()`
	# @used-by :meth:`MagentoLocalVhostCheck.__nginx_match()`
	# @used-by :meth:`MagentoLocalVhostCheck.__nginx_proxy_ports()`
	@classmethod
	def __nginx_directives(cls, text: str) -> list[str]:
		clean = cls.__strip_comments(text)
		out, start, i, n = ([], 0, 0, len(clean))
		while i < n:
			ch = clean[i]
			if ch in ('"', "'"):
				i = cls.__scan_quoted_end(clean, i)
			elif None is not (m := cls.__VAR_RE.match(clean, i)):
				i = m.end()
			elif ch in ';{}':
				out.append(clean[start:i].strip())
				start = i = i + 1
			else:
				i += 1
		out.append(clean[start:].strip())
		return [s for s in out if s]
	# 2026-12-27 "Harden local Magento vhost verification and static Harness rule guards": https://github.com/dmitry-ai/harness/issues/1035
	# @used-by :meth:`MagentoLocalVhostCheck.__discover_vhosts()`
	@classmethod
	def __nginx_match(cls, text: str, ports: set[int], hosts: set[str]) -> bool:
		stmts = cls.__nginx_directives(text)
		found_p = {int(m.group(1)) for st in stmts if None is not (m := cls.__NGINX_LISTEN_RE.match(st))}
		found_h = {cls.__norm_host(tok) for st in stmts if None is not (m := cls.__NGINX_HOST_RE.match(st)) for tok in m.group(1).split()}
		found_h.discard('')
		return cls.__match_endpoints(ports, hosts, found_p, found_h)
	# 2026-12-27 "Harden local Magento vhost verification and static Harness rule guards": https://github.com/dmitry-ai/harness/issues/1035
	# @used-by :meth:`MagentoLocalVhostCheck.__discover_vhosts()`
	@classmethod
	def __nginx_proxy_ports(cls, text: str) -> set[int]:
		return {int(m.group(1)) for st in cls.__nginx_directives(text) if None is not (m := cls.__NGINX_PROXY_PORT_RE.match(st))}
	# 2026-12-27 "Harden local Magento vhost verification and static Harness rule guards": https://github.com/dmitry-ai/harness/issues/1035
	# @used-by :meth:`MagentoLocalVhostCheck.__apache_match()`
	# @used-by :meth:`MagentoLocalVhostCheck.__nginx_match()`
	@staticmethod
	def __norm_host(raw: str) -> str:
		tok = ShellArgCodec.unquote(str(raw or '').strip())
		if not tok or tok.startswith('~'):
			r = ''
		else:
			try:
				r = str(urlparse(tok if '://' in tok else f'//{tok}').hostname or tok.split(':', 1)[0]).lower()
			except ValueError:
				r = ''
		return r
	# 2026-12-27 "Harden local Magento vhost verification and static Harness rule guards": https://github.com/dmitry-ai/harness/issues/1035
	# @used-by :meth:`MagentoLocalVhostCheck.__check_root_entry()`
	@staticmethod
	def __norm_key(path: Path) -> str:
		return os.path.normcase(path.resolve().as_posix()).rstrip('/\\')
	# 2026-12-27 "Harden local Magento vhost verification and static Harness rule guards": https://github.com/dmitry-ai/harness/issues/1035
	# @used-by :meth:`MagentoLocalVhostCheck.evaluate()`
	@staticmethod
	def __resolve_expected_root(env_cfg: Mapping[str, Any], store_root: Path | str | None, pp: Any) -> Path | None:
		raw = str(store_root).strip() if None is not store_root else str(env_cfg.get('root_dir') or '').strip()
		if (not raw or '${' in raw) and None is not pp:
			raw = str((getattr(pp, 'paths_str', None) or {}).get('client_code_dir') or (pp.var('MAGENTO_CODE_DIR') if callable(getattr(pp, 'var', None)) else '') or '').strip()
		return Path(raw).resolve() if raw and '${' not in raw else None
	# 2026-12-27 "Harden local Magento vhost verification and static Harness rule guards": https://github.com/dmitry-ai/harness/issues/1035
	# @used-by :meth:`MagentoLocalVhostCheck.__nginx_directives()`
	@staticmethod
	def __scan_quoted_end(text: str, i: int) -> int:
		q, j, n = (text[i], i + 1, len(text))
		while j < n and q != text[j]:
			j += 2 if '\\' == text[j] else 1
		return min(j + 1, n)
	# 2026-12-27 "Harden local Magento vhost verification and static Harness rule guards": https://github.com/dmitry-ai/harness/issues/1035
	# @used-by :meth:`MagentoLocalVhostCheck.__discover_vhosts()`
	@staticmethod
	def __sites_dir(overrides: Mapping[str, Any], pp: Any, vars_map: Mapping[str, str], keys: tuple[str, str]) -> Path | None:
		ov_k, var_k = keys
		raw = overrides.get(ov_k)
		if None is not raw and str(raw).strip():
			r: Path | None = Path(str(raw).strip()).resolve()
		else:
			cand = (pp.var(var_k) if None is not pp and callable(getattr(pp, 'var', None)) else '') or vars_map.get(var_k) or ''
			r = Path(str(cand).strip()).resolve() if str(cand).strip() and '${' not in str(cand) else None
		return r
	# 2026-12-27 "Harden local Magento vhost verification and static Harness rule guards": https://github.com/dmitry-ai/harness/issues/1035
	# @used-by :meth:`MagentoLocalVhostCheck.__apache_match()`
	# @used-by :meth:`MagentoLocalVhostCheck.__extract_roots()`
	# @used-by :meth:`MagentoLocalVhostCheck.__load_apache_defines()`
	# @used-by :meth:`MagentoLocalVhostCheck.__nginx_directives()`
	@staticmethod
	def __strip_comments(text: str) -> str:
		out: list[str] = []
		for ln in str(text or '').splitlines():
			quote, cut = ('', len(ln))
			for idx, ch in enumerate(ln):
				if quote:
					quote = '' if ch == quote else quote
				elif ch in ('"', "'"):
					quote = ch
				elif '#' == ch:
					cut = idx
					break
			out.append(ln[:cut])
		return '\n'.join(out)
	# 2026-12-27 "Harden local Magento vhost verification and static Harness rule guards": https://github.com/dmitry-ai/harness/issues/1035
	# @used-by :meth:`MagentoLocalVhostCheck.__evaluate_vhosts()`
	@classmethod
	def __validate_vhost(cls, server: str, conf: Path, expected: Path, base_vars: Mapping[str, str]) -> tuple[list[dict[str, Any]], list[str]]:
		if not conf.is_file():
			r = ([{'config': conf.as_posix(), 'ok': False, 'resolved_root': '', 'server': server}], [f'VHOST_CONFIG_MISSING: {server} vhost config not found: {conf.as_posix()}'])
		else:
			txt = conf.read_text(encoding='utf-8', errors='replace')
			roots = cls.__extract_roots(server, txt)
			if not roots:
				r = ([{'config': conf.as_posix(), 'ok': False, 'resolved_root': '', 'server': server}], [f'VHOST_ROOT_MISSING: {server} vhost {conf.as_posix()} has no root directive'])
			else:
				local_defs = cls.__load_apache_defines(conf) if 'apache' == server else cls.__load_nginx_sets(txt)
				vmap = {**base_vars, **local_defs}
				checks, errs = ([], [])
				for rv in roots:
					chk, err = cls.__check_root_entry(server, conf, rv, {'expected': expected, 'vars_map': vmap})
					checks.append(chk)
					if None is not err:
						errs.append(err)
				r = (checks, errs)
		return r
	# 2026-12-27 "Harden local Magento vhost verification and static Harness rule guards": https://github.com/dmitry-ai/harness/issues/1035
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.__evaluate_local_vhost()`
	# @used-by tests/61–80/67.py::T67::t1
	# @used-by tests/61–80/67.py::T67::t10
	# @used-by tests/61–80/67.py::T67::t11
	# @used-by tests/61–80/67.py::T67::t12
	# @used-by tests/61–80/67.py::T67::t13
	# @used-by tests/61–80/67.py::T67::t2
	# @used-by tests/61–80/67.py::T67::t3
	# @used-by tests/61–80/67.py::T67::t4
	@classmethod
	def evaluate(cls, project_root: Path | str, env_cfg: Mapping[str, Any] | None=None, *, store_root: Path | str | None=None, vhost_overrides: Mapping[str, Any] | None=None) -> dict[str, Any]:
		ec, ov = (env_cfg if isinstance(env_cfg, Mapping) else {}, vhost_overrides if isinstance(vhost_overrides, Mapping) else {})
		pp = cls.__load_project_paths(project_root)
		expected = cls.__resolve_expected_root(ec, store_root, pp)
		if None is pp and (not ov):
			r: dict[str, Any] = {'checks': [], 'errors': [], 'expected_root': expected.as_posix() if None is not expected else '', 'skipped': True, 'valid': True}
		else:
			vars_map = cls.__load_vars(pp, ov)
			r = cls.__evaluate_vhosts(cls.__discover_vhosts(ec, pp, ov, vars_map), expected, vars_map)
		return r
