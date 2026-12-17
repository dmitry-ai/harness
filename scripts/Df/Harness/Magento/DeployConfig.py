# 2026-12-17 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Add serialized Magento build and deploy CLI orchestrator":
# https://github.com/dmitry-ai/harness/issues/781
from __future__ import annotations
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from agent_tools.path_registry import project_paths, tool_path
import json
import re
_AREAS = frozenset({'adminhtml', 'frontend'})
_COMPOSER_ARG_RE = re.compile(r'^--[A-Za-z0-9][A-Za-z0-9._=-]*$')
_CONSTRAINT_RE = re.compile(r'^[A-Za-z0-9.*^~><=|,\- ]+$')
_DEFAULT_LOCALES = ('en_US', 'en_GB')
_DEFAULT_SSH_OPTS = ('-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=accept-new', '-o', 'ConnectTimeout=30', '-o', 'ServerAliveInterval=30', '-o', 'ServerAliveCountMax=6')
_DEFAULT_THEMES = (('adminhtml', 'Magento/backend'),)
_LOCALE_RE = re.compile(r'^[A-Za-z]{2}_[A-Za-z]{2}$')
_NGINX_LISTEN_RE = re.compile(r'(?m)^\s*listen\s+(\d+)(\s+ssl)?\s*;')
_NGINX_SERVER_RE = re.compile(r'(?m)^\s*server_name\s+([^;\s]+)')
_PKG_RE = re.compile(r'^[a-z0-9](?:[_.-]?[a-z0-9]+)*/[a-z0-9](?:[_.-]?[a-z0-9]+)*$')
_SAFE_REL_RE = re.compile(r'^[A-Za-z0-9._/@+-]+$')
_THEME_RE = re.compile(r'^[A-Za-z0-9_]+/[A-Za-z0-9_-]+$')
@dataclass(frozen=True)
class DeployConfig:
	project_root: Path
	magento_root: Path
	server_root: Path | None
	data_dir: Path
	leases_dir: Path
	receipts_dir: Path
	local_url: str
	remote_target: str
	remote_dir: str
	remote_script: str
	locales: tuple[str, ...]
	themes: tuple[tuple[str, str], ...]
	required_static_files: tuple[str, ...]
	composer_extra_args: tuple[str, ...]
	lock_wait_seconds: int
	ssh_options: tuple[str, ...]
	php_exe: Path
	composer_phar: Path
	ssh_exe: Path
	config_file: Path | None
	# @used-by :meth:`DeployConfig.load()`
	@staticmethod
	def __infer_nginx_url(pp: Any) -> str:
		raw = pp.paths_str.get('nginx_vhost_conf')
		r = ''
		if raw and (conf := Path(raw)).is_file():
			text = conf.read_text(encoding='utf-8', errors='replace')
			m_listen, m_srv = (_NGINX_LISTEN_RE.search(text), _NGINX_SERVER_RE.search(text))
			if None is not m_listen and None is not m_srv:
				scheme = 'https' if m_listen.group(2) else 'http'
				r = f'{scheme}://{m_srv.group(1)}:{m_listen.group(1)}/'
		return r
	# @used-by :meth:`DeployConfig.load()`
	@staticmethod
	def __load_json_config(pp: Any) -> tuple[Path | None, dict[str, Any]]:
		hit = next((p for p in (pp.agent_dir / 'magento-deploy.json', pp.agents_config_dir / 'magento-deploy.json') if p.is_file()), None)
		if None is hit:
			r: tuple[Path | None, dict[str, Any]] = (None, {})
		else:
			raw = json.loads(hit.read_text(encoding='utf-8-sig'))
			if not isinstance(raw, dict):
				raise ValueError(f'Magento deploy config must be a JSON object: {hit}')
			r = (hit.resolve(), raw)
		return r
	# @used-by :meth:`DeployConfig.load()`
	@staticmethod
	def __resolve_magento_root(project_p: Path, pp: Any, loc_cfg: Mapping[str, Any]) -> Path:
		raw_cfg = str(loc_cfg.get('magento_root') or '').strip()
		if raw_cfg:
			r = Path(pp.expand(raw_cfg)).resolve()
		elif pp.paths_str.get('client_code_dir'):
			r = Path(pp.paths_str['client_code_dir']).resolve()
		elif (project_p / 'bin/magento').is_file():
			r = project_p
		else:
			r = pp.root
		return r
	# @used-by :meth:`DeployConfig.load()`
	@staticmethod
	def __resolve_tool(pp: Any, name: str) -> Path:
		raw = pp.tools.get(name)
		return Path(str(raw)).resolve() if isinstance(raw, str) and raw.strip() else tool_path(name, project_root=pp.root).resolve()
	# @used-by :meth:`DeployConfig.load()`
	@classmethod
	def __validate_composer_args(cls, raw_args: Sequence[str]) -> tuple[str, ...]:
		out: list[str] = []
		for item in raw_args:
			tok = str(item or '').strip()
			if not tok or None is _COMPOSER_ARG_RE.fullmatch(tok):
				raise ValueError(f'Invalid composer CLI flag: {item!r}')
			out.append(tok)
		return tuple(out)
	# @used-by :meth:`DeployConfig.load()`
	@classmethod
	def __validate_locales(cls, cli_locales: Sequence[str], cfg_locales: Any) -> tuple[str, ...]:
		src = list(cli_locales) if cli_locales else (list(cfg_locales) if isinstance(cfg_locales, list) and cfg_locales else list(_DEFAULT_LOCALES))
		return tuple(dict.fromkeys((cls.parse_locale(x) for x in src)))
	# @used-by :meth:`DeployConfig.load()`
	@staticmethod
	def __validate_required_files(raw: Any) -> tuple[str, ...]:
		items = list(raw) if isinstance(raw, list) else []
		return tuple(dict.fromkeys((DeployConfig.parse_safe_rel_path(str(x)) for x in items if str(x or '').strip())))
	# @used-by :meth:`DeployConfig.load()`
	@classmethod
	def __validate_themes(cls, cli_themes: Sequence[Any], cfg_themes: Any) -> tuple[tuple[str, str], ...]:
		src = list(cli_themes) if cli_themes else (list(cfg_themes) if isinstance(cfg_themes, list) and cfg_themes else list(_DEFAULT_THEMES))
		return tuple(dict.fromkeys((cls.parse_theme_spec(x) for x in src)))
	# @used-by :meth:`Df.Harness.Magento.DeployOrchestrator.DeployOrchestrator.__init__()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_01_config_resolves_project_paths_nginx_url_json_and_cli_overrides()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_02_dual_fifo_leases_isolate_local_remote_prevent_self_race_and_support_hold_release()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_03_git_state_fingerprint_and_local_verify_receipt_roundtrip()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_04_guard_enforces_readonly_turn_local_verify_local_lease_and_git_vendor_safety()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_05_plan_builder_generates_upgrade_md_remote_script_and_cygwin_ssh_argv()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_08_timeout_hold_lease_composer_modes_and_handler_coverage()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_09_remediation_f1_f6_f7_quoting_setup_upgrade_and_nested_git_root()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_10_remediation_f2_f3_f4_f5_holds_heartbeat_ambiguous_turns_and_toctou()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_11_force_release_with_active_conversation_and_no_hold()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_12_r2_f1_guard_fail_closed_duplicate_cid_unmatched_cid_and_codex_unavailable()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_13_r2_f2_f3_f4_remote_self_hold_verify_release_errors_and_keyed_stale_holds()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_14_r3_f1_codex_live_rollout_scan_allows_writes_and_blocks_readonly()`
	@classmethod
	def load(cls, project: Path | str, *, ssh_target: str | None=None, remote_dir: str | None=None, remote_script: str | None=None, local_url: str | None=None, locales: Sequence[str]=(), themes: Sequence[Any]=(), composer_args: Sequence[str]=(), lock_wait_seconds: int | None=None) -> DeployConfig:
		project_p = Path(project).resolve()
		pp = project_paths(project_p)
		cfg_file, raw = cls.__load_json_config(pp)
		loc_cfg = raw.get('local') if isinstance(raw.get('local'), Mapping) else {}
		rem_cfg = raw.get('remote') if isinstance(raw.get('remote'), Mapping) else {}
		m_root = cls.__resolve_magento_root(project_p, pp, loc_cfg)
		srv_raw = pp.paths_str.get('server_code_dir')
		eff_url = str(local_url or loc_cfg.get('url') or cls.__infer_nginx_url(pp) or '').strip()
		eff_target = str(ssh_target or rem_cfg.get('ssh_target') or '').strip()
		eff_rdir = str(remote_dir or rem_cfg.get('dir') or '').strip()
		eff_rscript = str(remote_script or rem_cfg.get('script') or '').strip()
		eff_lock = max(1, int(lock_wait_seconds if None is not lock_wait_seconds else (rem_cfg.get('lock_wait_seconds') or 900)))
		raw_comp_args = [*list(raw.get('composer_extra_args') or ()), *list(composer_args)]
		base_dir = pp.data_dir / 'magento-deploy'
		return cls(project_root=pp.root, magento_root=m_root, server_root=Path(srv_raw).resolve() if srv_raw else None, data_dir=pp.data_dir, leases_dir=base_dir / 'leases', receipts_dir=base_dir / 'receipts', local_url=eff_url, remote_target=eff_target, remote_dir=eff_rdir, remote_script=eff_rscript, locales=cls.__validate_locales(locales, raw.get('locales')), themes=cls.__validate_themes(themes, raw.get('themes')), required_static_files=cls.__validate_required_files(rem_cfg.get('required_static_files')), composer_extra_args=cls.__validate_composer_args(raw_comp_args), lock_wait_seconds=eff_lock, ssh_options=tuple((str(x) for x in (rem_cfg.get('ssh_options') or _DEFAULT_SSH_OPTS))), php_exe=cls.__resolve_tool(pp, 'php'), composer_phar=cls.__resolve_tool(pp, 'composer'), ssh_exe=cls.__resolve_tool(pp, 'ssh'), config_file=cfg_file)
	# @used-by :meth:`Df.Harness.Magento.DeployPlanBuilder.DeployPlanBuilder.__filter_themes()`
	# @used-by :meth:`Df.Harness.Magento.DeployPlanBuilder.DeployPlanBuilder.__remote_script_argv()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_09_remediation_f1_f6_f7_quoting_setup_upgrade_and_nested_git_root()`
	@staticmethod
	def parse_area(raw: str) -> str:
		val = str(raw or '').strip().lower()
		if val not in _AREAS:
			raise ValueError(f'Invalid Magento area: {raw!r}')
		return val
	# @used-by :meth:`DeployConfig.__validate_locales()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_01_config_resolves_project_paths_nginx_url_json_and_cli_overrides()`
	@staticmethod
	def parse_locale(raw: str) -> str:
		val = str(raw or '').strip()
		if None is _LOCALE_RE.fullmatch(val):
			raise ValueError(f'Invalid Magento locale: {raw!r}')
		return val
	# @used-by :meth:`Df.Harness.Magento.DeployOrchestrator.DeployOrchestrator.deploy()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_01_config_resolves_project_paths_nginx_url_json_and_cli_overrides()`
	@staticmethod
	def parse_module_spec(raw: str) -> tuple[str, str]:
		text = str(raw or '').strip()
		pkg, constraint = (text.split(':', 1) if ':' in text else (text, '*'))
		pkg_clean, con_clean = (pkg.strip().lower(), constraint.strip() or '*')
		if None is _PKG_RE.fullmatch(pkg_clean):
			raise ValueError(f'Invalid Composer package name: {raw!r}')
		if None is _CONSTRAINT_RE.fullmatch(con_clean):
			raise ValueError(f'Invalid Composer version constraint: {raw!r}')
		return (pkg_clean, con_clean)
	# @used-by :meth:`DeployConfig.__validate_required_files()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_09_remediation_f1_f6_f7_quoting_setup_upgrade_and_nested_git_root()`
	@staticmethod
	def parse_safe_rel_path(raw: str) -> str:
		norm = str(raw or '').strip().replace('\\', '/')
		while norm.startswith('./'):
			norm = norm[2:]
		if not norm or norm.startswith('/') or '..' in norm.split('/') or None is _SAFE_REL_RE.fullmatch(norm):
			raise ValueError(f'Unsafe relative path: {raw!r}')
		return norm
	# @used-by :meth:`DeployConfig.__validate_themes()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_01_config_resolves_project_paths_nginx_url_json_and_cli_overrides()`
	@staticmethod
	def parse_theme_spec(raw: Any) -> tuple[str, str]:
		if isinstance(raw, Mapping):
			area, theme = (str(raw.get('area') or '').strip(), str(raw.get('theme') or '').strip())
		elif isinstance(raw, (list, tuple)) and 2 == len(raw):
			area, theme = (str(raw[0]).strip(), str(raw[1]).strip())
		else:
			s = str(raw or '').strip()
			parts = s.split(':', 1) if ':' in s else s.split(None, 1)
			area, theme = ((parts[0].strip(), parts[1].strip()) if 2 == len(parts) else ('', ''))
		if area not in _AREAS or None is _THEME_RE.fullmatch(theme):
			raise ValueError(f'Invalid Magento theme specification: {raw!r}')
		return (area, theme)
	# @used-by :meth:`Df.Harness.Magento.DeployOrchestrator.DeployOrchestrator.status()`
	def to_dict(self) -> dict[str, Any]:
		return {'config_file': self.config_file.as_posix() if None is not self.config_file else None, 'composer_extra_args': list(self.composer_extra_args), 'composer_phar': self.composer_phar.as_posix(), 'local_url': self.local_url, 'locales': list(self.locales), 'lock_wait_seconds': self.lock_wait_seconds, 'magento_root': self.magento_root.as_posix(), 'php_exe': self.php_exe.as_posix(), 'project_root': self.project_root.as_posix(), 'remote_dir': self.remote_dir, 'remote_script': self.remote_script, 'remote_target': self.remote_target, 'required_static_files': list(self.required_static_files), 'server_root': self.server_root.as_posix() if None is not self.server_root else None, 'ssh_exe': self.ssh_exe.as_posix(), 'themes': [{'area': a, 'theme': t} for a, t in self.themes]}
