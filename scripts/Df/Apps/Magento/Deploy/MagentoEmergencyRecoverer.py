# 2026-12-28 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from Df.Apps.Magento.Deploy.MagentoDeployPlanBuilder import MagentoDeployPlanBuilder
from Df.Harness.Deploy.DualEnvironmentLease import DualEnvironmentLease
from Df.Harness.Deploy.EnvironmentRegistry import EnvironmentRegistry
from Df.Harness.Deploy.SshPosixTransport import SshPosixTransport
from Df.Harness.Deploy.StorefrontVerifier import StorefrontVerifier
# 2026-12-28
# "Add bounded-flock idempotent magento-deploy recover command":
# https://github.com/dmitry-ai/harness/issues/1186
class MagentoEmergencyRecoverer:
	# 2026-12-28
	# "Add bounded-flock idempotent magento-deploy recover command":
	# https://github.com/dmitry-ai/harness/issues/1186
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.__exec_deploy_recover()`
	# @used-by tests/101–120/118.py::T118::t8
	# @used-by tests/101–120/118.py::T118::t9
	def __init__(self, project_root: Path | str, *, registry: EnvironmentRegistry | None=None, transport: SshPosixTransport | None=None, verifier: StorefrontVerifier | None=None) -> None:
		self.__project_root = Path(project_root).resolve()
		self.__registry = registry if None is not registry else EnvironmentRegistry.load(self.__project_root)
		self.__leases = DualEnvironmentLease(self.__project_root / '\ua616/data/deploy/leases')
		self.__transport = transport if None is not transport else SshPosixTransport()
		self.__verifier = verifier if None is not verifier else StorefrontVerifier()
	# 2026-12-28
	# "Add bounded-flock idempotent magento-deploy recover command":
	# https://github.com/dmitry-ai/harness/issues/1186
	# @used-by :meth:`MagentoEmergencyRecoverer.recover()`
	def __check_lease_preconditions(self, env_cfg: Mapping[str, Any], force: bool, clean_reason: str) -> tuple[dict[str, Any], dict[str, Any] | None]:
		st = self.__leases.status(env_cfg['name'], env_kind='remote')
		if st['quarantined'] and ((not force) or (not clean_reason)):
			err: dict[str, Any] | None = {'env': env_cfg['name'], 'errors': ['QUARANTINE_RECOVERY_REQUIRES_CONFIRMATION: quarantined environment requires --force and non-empty --reason'], 'exit_code': 2, 'lease': st, 'quarantine_cleared': False, 'valid': False}
		elif (not st['quarantined']) and (not st['free']) and (not force):
			err = {'env': env_cfg['name'], 'errors': ['ACTIVE_LEASE_RECOVERY_REQUIRES_FORCE: active local deploy lease requires --force'], 'exit_code': 2, 'lease': st, 'quarantine_cleared': False, 'valid': False}
		else:
			err = None
		return (st, err)
	# 2026-12-28
	# "Add bounded-flock idempotent magento-deploy recover command":
	# https://github.com/dmitry-ai/harness/issues/1186
	# @used-by :meth:`MagentoEmergencyRecoverer.recover()`
	def __execute_and_verify(self, env_cfg: Mapping[str, Any], st: Mapping[str, Any], opts: tuple[bool, str, float]) -> dict[str, Any]:
		force, clean_reason, timeout = opts
		script = self.build_recovery_script(env_cfg, force=force)
		ex = self.__transport.run_script(env_cfg['ssh_target'], script, confinement_prefix=env_cfg['confinement_prefix'], deploy_key=env_cfg['deploy_key'], env_vars=env_cfg['env_vars'], unset_vars=('DF_DEVELOPER',), ssh_options=env_cfg['ssh_options'], timeout=timeout)
		if not ex.get('ok'):
			r: dict[str, Any] = {'emergency_recovery_required': True, 'env': env_cfg['name'], 'errors': [str(ex.get('stderr') or ex.get('error') or f"RECOVER_REMOTE_FAILED: exit={ex.get('exit_code')}")], 'exec': ex, 'exit_code': int(ex.get('exit_code') or 2), 'quarantine_cleared': False, 'valid': False}
		else:
			ver = self.__verify_storefront(env_cfg)
			if ver['valid']:
				r = {'emergency_recovery_required': False, 'env': env_cfg['name'], 'errors': [], 'exec': ex, 'exit_code': 0, 'quarantine_cleared': self.__finalize_verified_lease(env_cfg['name'], st, clean_reason), 'valid': True, 'verification': ver}
			else:
				r = {'emergency_recovery_required': True, 'env': env_cfg['name'], 'errors': list(ver.get('errors') or ('RECOVER_VERIFY_FAILED',)), 'exec': ex, 'exit_code': 2, 'quarantine_cleared': False, 'valid': False, 'verification': ver}
		return r
	# 2026-12-28
	# "Add bounded-flock idempotent magento-deploy recover command":
	# https://github.com/dmitry-ai/harness/issues/1186
	# @used-by :meth:`MagentoEmergencyRecoverer.__execute_and_verify()`
	def __finalize_verified_lease(self, env_name: str, st: Mapping[str, Any], clean_reason: str) -> bool:
		r = False
		if st['quarantined']:
			clr = self.__leases.clear_quarantine(env_name, reason=clean_reason, force=True, env_kind='remote')
			r = bool(clr.get('cleared'))
		elif not st['free']:
			self.__leases.release(env_name, force=True, env_kind='remote')
		return r
	# 2026-12-28
	# "Add bounded-flock idempotent magento-deploy recover command":
	# https://github.com/dmitry-ai/harness/issues/1186
	# @used-by :meth:`MagentoEmergencyRecoverer.__execute_and_verify()`
	def __verify_storefront(self, env_cfg: Mapping[str, Any]) -> dict[str, Any]:
		v_hdrs = env_cfg.get('verify_headers') or (env_cfg.get('extra') or {}).get('verify_headers')
		v_kw: dict[str, Any] = {'headers': v_hdrs} if isinstance(v_hdrs, Mapping) and v_hdrs else {}
		try:
			r = self.__verifier.verify(env_cfg.get('verify_urls') or (), timeout=15.0, **v_kw)
		except Exception as exc:
			r = {'checks': [], 'errors': [f'RECOVER_VERIFY_ERROR: {exc}'], 'valid': False}
		return r
	# 2026-12-28
	# "Add bounded-flock idempotent magento-deploy recover command":
	# https://github.com/dmitry-ai/harness/issues/1186
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.__exec_deploy_recover()`
	# @used-by tests/101–120/118.py::T118::t8
	# @used-by tests/101–120/118.py::T118::t9
	def recover(self, env_name: str, *, force: bool=False, reason: str='', timeout: float=120.0) -> dict[str, Any]:
		env_cfg = self.__registry.get(env_name)
		clean_reason = str(reason or '').strip()
		if 'remote' != env_cfg['kind']:
			r: dict[str, Any] = {'env': env_cfg['name'], 'errors': ['RECOVER_REMOTE_ONLY: magento-deploy recover targets remote environments only'], 'exit_code': 2, 'quarantine_cleared': False, 'valid': False}
		else:
			st, err = self.__check_lease_preconditions(env_cfg, force, clean_reason)
			if None is not err:
				r = err
			else:
				r = self.__execute_and_verify(env_cfg, st, (force, clean_reason, timeout))
		return r
	# 2026-12-28
	# "Add bounded-flock idempotent magento-deploy recover command":
	# https://github.com/dmitry-ai/harness/issues/1186
	# @used-by :meth:`MagentoEmergencyRecoverer.build_recovery_script()`
	@staticmethod
	def __flock_busy_lines(q_log: str) -> list[str]:
		return [
			f'_df_st=$(ls -1t {q_log}/df-deploy-*.json 2>/dev/null | head -n 1)',
			"_df_pid=''; _df_phase='unknown'; _df_alive=0",
			'if [ -n "$_df_st" ] && [ -f "$_df_st" ]; then _df_pid=$(sed -n \'s/.*"pid":[[:space:]]*"\\{0,1\\}\\([0-9][0-9]*\\)"\\{0,1\\}.*/\\1/p\' "$_df_st" | head -n 1); _df_phase=$(sed -n \'s/.*"phase":[[:space:]]*"\\([^"]*\\)".*/\\1/p\' "$_df_st" | head -n 1); fi',
			'if [ -n "$_df_pid" ] && kill -0 "$_df_pid" 2>/dev/null; then _df_alive=1; fi',
			'printf \'RECOVER_FLOCK_BUSY: pid=%s phase=%s alive=%s\\n\' "${_df_pid:-unknown}" "${_df_phase:-unknown}" "$_df_alive" >&2',
			'exit 75',
		]
	# 2026-12-28
	# "Add bounded-flock idempotent magento-deploy recover command":
	# https://github.com/dmitry-ai/harness/issues/1186
	# @used-by :meth:`MagentoEmergencyRecoverer.build_recovery_script()`
	@staticmethod
	def __maint_ip_restore_lines(q_ip: str, force: bool) -> list[str]:
		if force:
			multi = f'elif [ 1 -lt "$_df_ip_cnt" ]; then _df_newest=$(ls -1t var/.df_maint_ip_* 2>/dev/null | head -n 1); [ -f "$_df_newest" ] && mv -f "$_df_newest" {q_ip}; rm -f var/.df_maint_ip_*; fi'
		else:
			multi = 'elif [ 1 -lt "$_df_ip_cnt" ]; then printf \'AMBIGUOUS_MAINT_IP_STASH: %s stashed files found; pass --force to restore newest\\n\' "$_df_ip_cnt" >&2; exit 43; fi'
		return [
			"_df_ips=''; _df_ip_cnt=0",
			'for _f in var/.df_maint_ip_*; do [ -f "$_f" ] || continue; _df_ip_cnt=$((_df_ip_cnt + 1)); _df_ips="$_f"; done',
			f'if [ 1 -eq "$_df_ip_cnt" ]; then mv -f "$_df_ips" {q_ip}; {multi}',
		]
	# 2026-12-28
	# "Add bounded-flock idempotent magento-deploy recover command":
	# https://github.com/dmitry-ai/harness/issues/1186
	# @used-by :meth:`MagentoEmergencyRecoverer.__execute_and_verify()`
	# @used-by tests/101–120/118.py::T118::t9
	@classmethod
	def build_recovery_script(cls, env_cfg: Mapping[str, Any], *, force: bool=False) -> str:
		prefix = str(env_cfg['confinement_prefix'])
		root_dir = SshPosixTransport.assert_confined(env_cfg['root_dir'], prefix)
		q_root = SshPosixTransport.posix_quote(root_dir)
		q_lock = SshPosixTransport.posix_quote(SshPosixTransport.assert_confined(f'{root_dir}/var/.df_deploy.lock', prefix))
		q_ip = SshPosixTransport.posix_quote(SshPosixTransport.assert_confined(f'{root_dir}/var/.maintenance.ip', prefix))
		q_log = SshPosixTransport.posix_quote(SshPosixTransport.assert_confined(f'{root_dir}/var/log', prefix))
		lines = [
			'set -eu',
			f'exec 9>{q_lock}',
			'if ! flock -w 15 9; then',
			*cls.__flock_busy_lines(q_log),
			'fi',
			f'cd {q_root}',
			*cls.__maint_ip_restore_lines(q_ip, force),
			'if [ -f var/.maintenance.flag ]; then php bin/magento maintenance:disable || rm -f var/.maintenance.flag; fi',
			*MagentoDeployPlanBuilder.opcache_commands(env_cfg, required=True),
			"printf 'RECOVER_OK\\n'",
		]
		return '\n'.join(lines) + '\n'