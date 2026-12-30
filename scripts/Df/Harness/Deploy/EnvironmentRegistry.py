# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from agent_tools.path_registry import project_paths
import json
import posixpath
# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
class EnvironmentRegistry:
	__ALLOWED_KINDS = frozenset({'local', 'remote'})
	__DEFAULT_SSH_OPTS = ('-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=accept-new', '-o', 'ConnectTimeout=30', '-o', 'ServerAliveInterval=30', '-o', 'ServerAliveCountMax=6')
	# 2026-12-26 "Harden detached maintenance deployment and non-blocking cache warming": https://github.com/dmitry-ai/harness/issues/972
	# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
	__RESERVED_KEYS = frozenset({'confinement_prefix', 'critical_assets', 'deploy_key', 'edge_cache', 'env_vars', 'extra', 'kind', 'lock_wait_seconds', 'opcache_reset_cmd', 'post_deploy_commands', 'post_deploy_warm_commands', 'private_repo_ssh_keys', 'remote_dir', 'requires_receipt_from', 'root_dir', 'ssh_options', 'ssh_target', 'url', 'verify_urls'})
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`EnvironmentRegistry.load()`
	def __init__(self, project_root: Path, config_path: Path, envs: dict[str, dict[str, Any]]) -> None:
		self.__project_root = project_root
		self.__config_path = config_path
		self.__envs = envs
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`EnvironmentRegistry.to_dict()`
	# @used-by tests/1–20/7.py::T7::t14
	def all_environments(self) -> dict[str, dict[str, Any]]:
		return {k: dict(v) for k, v in self.__envs.items()}
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`EnvironmentRegistry.to_dict()`
	# @used-by tests/1–20/7.py::T7::t14
	@property
	def config_path(self) -> Path:
		return self.__config_path
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by tests/1–20/7.py::T7::t14
	def direct_upstreams(self, name: str) -> tuple[str, ...]:
		return tuple(self.get(name)['requires_receipt_from'])
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.__resolve_store_root()`
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.exec_deploy_lease()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.__resolve_store_root()`
	# @used-by :meth:`Df.Apps.Magento.Sync.GitignoreRegistrySynchronizer.GitignoreRegistrySynchronizer.__local_env_store()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.__env_local_store()`
	# @used-by :meth:`EnvironmentRegistry.get()`
	# @used-by tests/1–20/7.py::T7::t1
	def env_names(self) -> tuple[str, ...]:
		return tuple(sorted(self.__envs))
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.__resolve_store_root()`
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.exec_verify_local()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.__attach_post_failure_probe()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.__resolve_store_root()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.lease_action()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.verify_local()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoEmergencyRecoverer.MagentoEmergencyRecoverer.recover()`
	# @used-by :meth:`Df.Apps.Magento.Sync.GitignoreRegistrySynchronizer.GitignoreRegistrySynchronizer.__local_env_store()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoLogPruner.MagentoLogPruner.prune_logs()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.__env_local_store()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.audit_drift()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.inspect_remote()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.pull_snapshot()`
	# @used-by :meth:`Df.Harness.Deploy.AbstractDeployOrchestrator.AbstractDeployOrchestrator.deploy()`
	# @used-by :meth:`Df.Harness.Deploy.SucuriWafClient.SucuriWafClient.from_project()`
	# @used-by :meth:`EnvironmentRegistry.direct_upstreams()`
	# @used-by :meth:`EnvironmentRegistry.upstream_chain()`
	# @used-by tests/101–120/118.py::T118::t5
	# @used-by tests/161–180/167.py::T167::t6
	# @used-by tests/1–20/7.py::T7::t9
	# @used-by tests/21–40/30.py::T30::t14
	# @used-by tests/21–40/30.py::T30::t7
	# @used-by tests/21–40/32.py::T32::t11
	# @used-by tests/21–40/39.py::T39::t11
	# @used-by tests/21–40/39.py::T39::t3
	# @used-by tests/21–40/40.py::T40::t1
	# @used-by tests/21–40/40.py::T40::t11
	# @used-by tests/21–40/40.py::T40::t2
	# @used-by tests/21–40/40.py::T40::t7
	# @used-by tests/21–40/40.py::T40::t8
	# @used-by tests/81–100/95.py::T95::t5
	def get(self, name: str) -> dict[str, Any]:
		key = str(name or '').strip()
		if key not in self.__envs:
			known = ', '.join(self.env_names())
			raise KeyError(f'Unknown environment {name!r}; known: {known}')
		return dict(self.__envs[key])
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by tests/1–20/7.py::T7::t14
	def to_dict(self) -> dict[str, Any]:
		return {'config_path': self.config_path.as_posix(), 'environments': self.all_environments(), 'project_root': self.__project_root.as_posix()}
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`Df.Harness.Deploy.AbstractDeployOrchestrator.AbstractDeployOrchestrator.__evaluate_standard_pre_checks()`
	# @used-by tests/1–20/7.py::T7::t1
	def upstream_chain(self, name: str) -> tuple[str, ...]:
		self.get(name)
		order: list[str] = []
		seen: set[str] = set()
		# @used-by :meth:`EnvironmentRegistry.upstream_chain()`
		def _walk(cur: str) -> None:
			for dep in self.__envs[cur]['requires_receipt_from']:
				if dep not in seen:
					seen.add(dep)
					_walk(dep)
					order.append(dep)
		_walk(str(name).strip())
		return tuple(order)
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`EnvironmentRegistry.__normalize_env()`
	@staticmethod
	def __check_confinement(name: str, root_dir: str, conf_prefix: str) -> None:
		raw_r, raw_c = (root_dir.replace('\\', '/'), conf_prefix.replace('\\', '/'))
		if not raw_r or (not raw_r.startswith('/')):
			raise ValueError(f'Remote environment {name!r} requires absolute POSIX root_dir, got {root_dir!r}')
		if not raw_c or (not raw_c.startswith('/')):
			raise ValueError(f'Remote environment {name!r} requires absolute POSIX confinement_prefix, got {conf_prefix!r}')
		n_pref = posixpath.normpath('/' + raw_c.lstrip('/'))
		n_root = posixpath.normpath('/' + raw_r.lstrip('/'))
		if not n_pref.rstrip('/') or (not n_root.rstrip('/')):
			raise ValueError(f'Remote environment {name!r} cannot use "/" as root_dir or confinement_prefix')
		if n_root != n_pref and (not n_root.startswith(n_pref.rstrip('/') + '/')):
			raise ValueError(f'Environment {name!r} root_dir {root_dir!r} escapes confinement_prefix {conf_prefix!r}')
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`EnvironmentRegistry.__normalize_env()`
	@classmethod
	def __collect_extra(cls, raw: Mapping[str, Any], pp: Any) -> dict[str, Any]:
		out: dict[str, Any] = {}
		if isinstance(raw.get('extra'), Mapping):
			for ek, ev in raw['extra'].items():
				out[str(ek)] = cls.__expand_value(ev, pp)
		for k, v in raw.items():
			if str(k) not in cls.__RESERVED_KEYS:
				out[str(k)] = cls.__expand_value(v, pp)
		return dict(sorted(out.items()))
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`EnvironmentRegistry.__normalize_env()`
	@classmethod
	def __expand_seq(cls, items: Any, pp: Any) -> tuple[str, ...]:
		return tuple((cls.__expand_str(x, pp) for x in (items or ()) if str(x or '').strip()))
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`EnvironmentRegistry.__expand_seq()`
	# @used-by :meth:`EnvironmentRegistry.__expand_value()`
	# @used-by :meth:`EnvironmentRegistry.__normalize_env()`
	# @used-by :meth:`EnvironmentRegistry.__normalize_ssh_keys()`
	@staticmethod
	def __expand_str(raw: Any, pp: Any) -> str:
		val = str(raw or '').strip()
		return str(pp.expand(val)) if val and None is not pp and '${' in val else val
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`EnvironmentRegistry.__collect_extra()`
	@classmethod
	def __expand_value(cls, val: Any, pp: Any) -> Any:
		if isinstance(val, str):
			r: Any = cls.__expand_str(val, pp)
		elif isinstance(val, list):
			r = [cls.__expand_value(x, pp) for x in val]
		elif isinstance(val, Mapping):
			r = {str(k): cls.__expand_value(v, pp) for k, v in val.items()}
		else:
			r = val
		return r
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`EnvironmentRegistry.__parse_envs()`
	@classmethod
	def __normalize_env(cls, name: str, raw: Mapping[str, Any], pp: Any) -> dict[str, Any]:
		kind = str(raw.get('kind') or 'remote').strip().lower()
		if kind not in cls.__ALLOWED_KINDS:
			raise ValueError(f'Environment {name!r} has invalid kind {kind!r}')
		root_dir = cls.__expand_str(raw.get('root_dir') or raw.get('remote_dir'), pp)
		conf_prefix = cls.__expand_str(raw.get('confinement_prefix') or (root_dir if 'remote' == kind else ''), pp)
		if 'remote' == kind:
			cls.__check_confinement(name, root_dir, conf_prefix)
		url = cls.__expand_str(raw.get('url'), pp)
		v_src = raw.get('verify_urls') or ((url,) if url else ())
		reqs = tuple(dict.fromkeys(cls.__expand_seq(raw.get('requires_receipt_from'), None)))
		ec = dict(raw['edge_cache']) if isinstance(raw.get('edge_cache'), Mapping) else {'provider': 'none'}
		ev = dict(raw['env_vars']) if isinstance(raw.get('env_vars'), Mapping) else {}
		opts = cls.__expand_seq(raw.get('ssh_options'), None) or cls.__DEFAULT_SSH_OPTS
		# 2026-12-26 "Harden detached maintenance deployment and non-blocking cache warming": https://github.com/dmitry-ai/harness/issues/972
		# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
		priv_keys = cls.__normalize_ssh_keys(name, raw.get('private_repo_ssh_keys'), pp)
		return {'confinement_prefix': conf_prefix, 'critical_assets': cls.__expand_seq(raw.get('critical_assets'), pp), 'deploy_key': cls.__expand_str(raw.get('deploy_key'), pp), 'edge_cache': ec, 'env_vars': ev, 'extra': cls.__collect_extra(raw, pp), 'kind': kind, 'lock_wait_seconds': max(1, int(raw.get('lock_wait_seconds') or 900)), 'name': name, 'opcache_reset_cmd': cls.__expand_str(raw.get('opcache_reset_cmd'), None), 'post_deploy_commands': cls.__expand_seq(raw.get('post_deploy_commands'), None), 'post_deploy_warm_commands': cls.__expand_seq(raw.get('post_deploy_warm_commands'), None), 'private_repo_ssh_keys': priv_keys, 'requires_receipt_from': reqs, 'root_dir': root_dir, 'ssh_options': opts, 'ssh_target': cls.__expand_str(raw.get('ssh_target'), pp), 'url': url, 'verify_urls': cls.__expand_seq(v_src, pp)}
	# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
	# @used-by :meth:`EnvironmentRegistry.__normalize_env()`
	@classmethod
	def __normalize_ssh_keys(cls, name: str, raw_val: Any, pp: Any) -> dict[str, str]:
		out: dict[str, str] = {}
		if None is not raw_val:
			if not isinstance(raw_val, Mapping):
				raise ValueError(f'Environment {name!r} private_repo_ssh_keys must be a mapping')
			for raw_k, raw_v in sorted(raw_val.items(), key=lambda kv: str(kv[0]).strip().lower()):
				k, v = (str(raw_k or '').strip().lower(), cls.__expand_str(raw_v, pp))
				if not k or (not v):
					raise ValueError(f'Environment {name!r} private_repo_ssh_keys contains empty repo or key path')
				out[k] = v
		return out
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`EnvironmentRegistry.load()`
	@classmethod
	def __parse_envs(cls, raw_doc: Mapping[str, Any], pp: Any) -> dict[str, dict[str, Any]]:
		raw_envs = raw_doc.get('environments')
		if not isinstance(raw_envs, Mapping) or (not raw_envs):
			raise ValueError('environments.json must contain a non-empty "environments" mapping')
		out: dict[str, dict[str, Any]] = {}
		for k, v in sorted(raw_envs.items(), key=lambda kv: str(kv[0]).strip()):
			name = str(k).strip()
			if not name or (not isinstance(v, Mapping)):
				raise ValueError(f'Invalid environment entry {k!r}')
			out[name] = cls.__normalize_env(name, v, pp)
		cls.__validate_dag(out)
		return out
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`EnvironmentRegistry.load()`
	@staticmethod
	def __resolve_config_path(root: Path, explicit: Path | str | None) -> Path:
		if None is not explicit:
			r = Path(explicit).resolve()
		else:
			cands = (root / '\ua616/environments.json', root / '_/\ua616/environments.json')
			r = next((p for p in cands if p.is_file()), cands[0])
		if not r.is_file():
			raise FileNotFoundError(f'Missing environments.json: {r}')
		return r
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`EnvironmentRegistry.__parse_envs()`
	@classmethod
	def __validate_dag(cls, envs: Mapping[str, Mapping[str, Any]]) -> None:
		for name, cfg in envs.items():
			for dep in cfg['requires_receipt_from']:
				if dep not in envs:
					raise ValueError(f'Environment {name!r} requires unknown upstream environment {dep!r}')
		state: dict[str, int] = {}
		for name in envs:
			cls.__visit_dag(name, envs, state)
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`EnvironmentRegistry.__validate_dag()`
	@classmethod
	def __visit_dag(cls, node: str, envs: Mapping[str, Mapping[str, Any]], state: dict[str, int]) -> None:
		cur = state.get(node, 0)
		if 1 == cur:
			raise ValueError(f'Cyclic requires_receipt_from dependency involving {node!r}')
		if 0 == cur:
			state[node] = 1
			for dep in envs[node]['requires_receipt_from']:
				cls.__visit_dag(dep, envs, state)
			state[node] = 2
	# 2026-12-26 "Implement universal Df.Harness.Deploy deployment engine": https://github.com/dmitry-ai/harness/issues/948
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.__resolve_store_root()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoEmergencyRecoverer.MagentoEmergencyRecoverer.__init__()`
	# @used-by :meth:`Df.Apps.Magento.Sync.GitignoreRegistrySynchronizer.GitignoreRegistrySynchronizer.__local_env_store()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoLogPruner.MagentoLogPruner.__init__()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.__init__()`
	# @used-by :meth:`Df.Harness.Deploy.AbstractDeployOrchestrator.AbstractDeployOrchestrator.__init__()`
	# @used-by :meth:`Df.Harness.Deploy.SucuriWafClient.SucuriWafClient.from_project()`
	# @used-by tests/1–20/16.py::T16::_seed_t4_fix
	# @used-by tests/1–20/7.py::T7::t1
	# @used-by tests/1–20/7.py::T7::t11
	# @used-by tests/1–20/7.py::T7::t13
	# @used-by tests/1–20/7.py::T7::t14
	# @used-by tests/1–20/7.py::T7::t9
	# @used-by tests/21–40/30.py::T30::t14
	# @used-by tests/21–40/30.py::T30::t7
	# @used-by tests/21–40/39.py::T39::t3
	@classmethod
	def load(cls, project_root: Path | str, *, config_path: Path | str | None=None) -> EnvironmentRegistry:
		root = Path(project_root).resolve()
		cfg_p = cls.__resolve_config_path(root, config_path)
		raw_text = cfg_p.read_text(encoding='utf-8-sig')
		raw = json.loads(raw_text)
		if not isinstance(raw, Mapping):
			raise ValueError(f'environments.json must be a JSON object: {cfg_p}')
		pp = None
		if '${' in raw_text:
			try:
				pp = project_paths(root)
			except (OSError, ValueError):
				pp = None
		return cls(root, cfg_p, cls.__parse_envs(raw, pp))