# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from typing import Any
from urllib.parse import urlparse
from Df.Apps.Magento.Deploy.DeployGoalVector import DeployGoalVector
from Df.Apps.Magento.Deploy.VendorOverlayRestorer import VendorOverlayRestorer
from Df.Harness.Deploy.SshPosixTransport import SshPosixTransport
# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
class MagentoDeployPlanBuilder:
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`MagentoDeployPlanBuilder.__pre_open_gate_lines()`
	@staticmethod
	def __asset_to_store_rel(raw_asset: str) -> str:
		asset = str(raw_asset or '').strip()
		if not asset:
			r = ''
		elif asset.lower().startswith(('http://', 'https://')):
			parts = [p for p in urlparse(asset).path.lstrip('/').split('/') if p]
			if 2 <= len(parts) and 'pub' == parts[0].lower() and 'static' == parts[1].lower():
				parts = parts[1:]
			if 2 <= len(parts) and 'static' == parts[0].lower() and parts[1].startswith('version') and parts[1][7:].isdigit():
				parts = [parts[0], *parts[2:]]
			r = 'pub/' + '/'.join(parts) if parts and parts[0].lower() in ('media', 'static') else '/'.join(parts)
		else:
			r = asset.lstrip('/')
		return r
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`MagentoDeployPlanBuilder.build()`
	@classmethod
	def __build_hot_overlay(cls, root_dir: str, conf: str, lock_file: str, env_cfg: Mapping[str, Any], goal: DeployGoalVector, uploads: Mapping[str, bytes], deletes: Sequence[str], run_id: str) -> dict[str, Any]:
		lines = [SshPosixTransport.build_atomic_switch_script(root_dir, conf, uploads, deletes, run_id=run_id)]
		lines.append(f'cd {SshPosixTransport.posix_quote(root_dir)}')
		if goal.dump_autoload:
			lines.append('composer dump-autoload --no-interaction')
		lines.extend(cls.__hyva_build_commands(root_dir, conf, goal))
		if goal.static:
			lines.extend(cls.__scd_commands(goal))
		lines.extend(cls.__opcache_commands(env_cfg, goal))
		if goal.cache:
			lines.append('php bin/magento cache:flush' if 'all' in goal.cache else f"php bin/magento cache:clean {' '.join(goal.cache)}")
		wrapped = SshPosixTransport.wrap_flock_script(lock_file, '\n'.join(lines), wait_seconds=int(env_cfg.get('lock_wait_seconds') or 900))
		return {'goal': goal.to_dict(), 'maintenance': False, 'script': wrapped, 'strategy': 'HotOverlayPlan'}
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`MagentoDeployPlanBuilder.build()`
	@classmethod
	def __build_maintenance_plan(cls, root_dir: str, conf: str, lock_file: str, env_cfg: Mapping[str, Any], goal: DeployGoalVector, uploads: Mapping[str, bytes], deletes: Sequence[str], overlay_bytes: Mapping[str, bytes], run_id: str, topology: Mapping[str, Any]) -> dict[str, Any]:
		safe_id = ''.join((ch for ch in str(run_id or 'run') if ch.isalnum() or ch in ('-', '_'))) or 'run'
		q_ip = SshPosixTransport.posix_quote(SshPosixTransport.assert_confined(f'{root_dir}/var/.maintenance.ip', conf))
		q_bak = SshPosixTransport.posix_quote(SshPosixTransport.assert_confined(f'{root_dir}/var/.df_maint_ip_{safe_id}', conf))
		lines = [f'cd {SshPosixTransport.posix_quote(root_dir)}', "trap '' HUP", 'unset DF_DEVELOPER', f'if [ -f {q_ip} ]; then mv -f {q_ip} {q_bak}; fi', 'php bin/magento maintenance:enable']
		lines.extend(cls.__composer_step_lines(root_dir, conf, goal, uploads, deletes, overlay_bytes, run_id) if goal.composer else cls.__direct_upload_lines(root_dir, conf, goal, uploads, deletes, run_id))
		lines.extend(cls.__compile_and_scd_lines(root_dir, conf, goal))
		lines.extend(cls.__pre_open_gate_lines(root_dir, conf, env_cfg, goal, topology))
		lines.extend(['php bin/magento maintenance:disable', f'if [ -f {q_bak} ]; then mv -f {q_bak} {q_ip}; fi', 'php bin/magento cache:flush'])
		lines.extend(cls.__opcache_commands(env_cfg, goal))
		trap_cmd = f'if [ -f {q_bak} ]; then mv -f {q_bak} {q_ip}; fi'
		wrapped = SshPosixTransport.wrap_flock_script(lock_file, '\n'.join(lines), wait_seconds=int(env_cfg.get('lock_wait_seconds') or 900), cleanup_trap=trap_cmd)
		return {'goal': goal.to_dict(), 'maintenance': True, 'script': wrapped, 'strategy': 'GuardedMaintenancePlan'}
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`MagentoDeployPlanBuilder.__build_maintenance_plan()`
	@classmethod
	def __compile_and_scd_lines(cls, root_dir: str, conf: str, goal: DeployGoalVector) -> list[str]:
		lines: list[str] = []
		if goal.upgrade:
			lines.append('php bin/magento setup:upgrade --keep-generated --no-interaction')
		if goal.di:
			lines.append('php bin/magento setup:di:compile --no-interaction')
		lines.extend(cls.__hyva_build_commands(root_dir, conf, goal))
		if goal.static:
			lines.extend(cls.__scd_commands(goal))
		return lines
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`MagentoDeployPlanBuilder.__build_maintenance_plan()`
	@classmethod
	def __composer_step_lines(cls, root_dir: str, conf: str, goal: DeployGoalVector, uploads: Mapping[str, bytes], deletes: Sequence[str], overlay_bytes: Mapping[str, bytes], run_id: str) -> list[str]:
		pkgs = list(dict.fromkeys((*goal.composer_packages, *goal.deferred_lock_sync)))
		prefs = tuple((f"vendor/{p.split(':', 1)[0].lower()}/" for p in pkgs))
		root_mf = {k: v for k, v in uploads.items() if k.lower() in ('composer.json', 'composer.lock')}
		rem_up = {k: v for k, v in uploads.items() if k not in root_mf and (not k.lower().startswith(prefs))}
		rem_del = tuple((d for d in deletes if not d.lower().startswith(prefs)))
		lines = [SshPosixTransport.build_atomic_switch_script(root_dir, conf, root_mf, (), run_id=f'{run_id}_cm')] if root_mf else []
		lines.append(cls.__composer_invocation(pkgs, root_mf))
		if rem_up or rem_del:
			lines.append(SshPosixTransport.build_atomic_switch_script(root_dir, conf, rem_up, rem_del, run_id=run_id))
		rest_script = VendorOverlayRestorer.build_restore_script(root_dir, conf, overlay_bytes, run_id=run_id)
		if rest_script:
			lines.append(rest_script)
		return lines
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`MagentoDeployPlanBuilder.__composer_step_lines()`
	@staticmethod
	def __composer_invocation(pkgs: Sequence[str], root_mf: Mapping[str, bytes]) -> str:
		low_mf = {k.lower() for k in root_mf}
		if 'composer.lock' in low_mf and (not pkgs):
			r = 'composer install --no-dev --no-interaction'
		elif pkgs:
			q_pkgs = ' '.join((SshPosixTransport.posix_quote(p) for p in pkgs))
			r = f'composer require {q_pkgs} --update-with-dependencies --no-interaction'
		else:
			r = 'composer update --no-dev --no-interaction' if 'composer.json' in low_mf else 'composer install --no-dev --no-interaction'
		return r
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`MagentoDeployPlanBuilder.__build_maintenance_plan()`
	@staticmethod
	def __direct_upload_lines(root_dir: str, conf: str, goal: DeployGoalVector, uploads: Mapping[str, bytes], deletes: Sequence[str], run_id: str) -> list[str]:
		lines: list[str] = []
		if uploads or deletes:
			lines.append(SshPosixTransport.build_atomic_switch_script(root_dir, conf, uploads, deletes, run_id=run_id))
		if goal.dump_autoload:
			lines.append('composer dump-autoload --no-interaction')
		return lines
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`MagentoDeployPlanBuilder.__build_hot_overlay()`
	# @used-by :meth:`MagentoDeployPlanBuilder.__compile_and_scd_lines()`
	@staticmethod
	def __hyva_build_commands(root_dir: str, conf: str, goal: DeployGoalVector) -> list[str]:
		cmds: list[str] = []
		for code in goal.hyva_build_themes:
			tw_dir = SshPosixTransport.assert_relative_target(root_dir, f'app/design/frontend/{code}/web/tailwind', conf)
			q_tw = SshPosixTransport.posix_quote(tw_dir)
			cmds.append(f'if [ -d {q_tw} ]; then (cd {q_tw} && npm run build-prod); fi')
		return cmds
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`MagentoDeployPlanBuilder.__build_hot_overlay()`
	# @used-by :meth:`MagentoDeployPlanBuilder.__build_maintenance_plan()`
	@staticmethod
	def __opcache_commands(env_cfg: Mapping[str, Any], goal: DeployGoalVector) -> list[str]:
		cmds: list[str] = []
		if goal.opcache_reset:
			cmds.append('php -r \'if (function_exists("opcache_reset")) { opcache_reset(); }\'')
			extra_op = str((env_cfg.get('extra') or {}).get('opcache_reset_cmd') or '').strip()
			if extra_op:
				cmds.append(extra_op)
		return cmds
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`MagentoDeployPlanBuilder.__build_maintenance_plan()`
	@classmethod
	def __pre_open_gate_lines(cls, root_dir: str, conf: str, env_cfg: Mapping[str, Any], goal: DeployGoalVector, topology: Mapping[str, Any]) -> list[str]:
		lines = ['test -s vendor/autoload.php']
		if goal.static and bool(topology.get('static_version_signed', True)):
			lines.append('test -s pub/static/deployed_version.txt')
		for raw_asset in env_cfg.get('critical_assets') or ():
			rel = cls.__asset_to_store_rel(str(raw_asset or ''))
			if rel:
				tgt = SshPosixTransport.assert_relative_target(root_dir, rel, conf)
				lines.append(f'test -s {SshPosixTransport.posix_quote(tgt)}')
		return lines
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`MagentoDeployPlanBuilder.__build_hot_overlay()`
	# @used-by :meth:`MagentoDeployPlanBuilder.__compile_and_scd_lines()`
	@staticmethod
	def __scd_commands(goal: DeployGoalVector) -> list[str]:
		cmds: list[str] = []
		for th in goal.affected_themes:
			area = SshPosixTransport.posix_quote(str(th.get('area') or 'frontend'))
			code = SshPosixTransport.posix_quote(str(th.get('code') or 'Magento/luma'))
			locs = ' '.join((SshPosixTransport.posix_quote(str(l)) for l in (th.get('locales') or ('en_US',))))
			cmds.append(f'php bin/magento setup:static-content:deploy -f --area={area} --theme={code} {locs}')
		return cmds
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator._build_execution_plan()`
	# @used-by tests/1–20/15.py::T15::t12
	# @used-by tests/1–20/15.py::T15::t13
	# @used-by tests/1–20/15.py::T15::t8
	@classmethod
	def build(cls, env_cfg: Mapping[str, Any], goal: DeployGoalVector, *, uploads: Mapping[str, bytes], deletes: Sequence[str], overlay_bytes: Mapping[str, bytes], run_id: str, topology: Mapping[str, Any]) -> dict[str, Any]:
		conf = str(env_cfg.get('confinement_prefix') or env_cfg.get('root_dir') or '')
		root_dir = SshPosixTransport.assert_confined(str(env_cfg.get('root_dir') or ''), conf)
		lock_file = SshPosixTransport.assert_confined(f'{root_dir}/var/.df_deploy.lock', conf)
		if goal.is_hot_overlay():
			r = cls.__build_hot_overlay(root_dir, conf, lock_file, env_cfg, goal, uploads, deletes, run_id)
		else:
			r = cls.__build_maintenance_plan(root_dir, conf, lock_file, env_cfg, goal, uploads, deletes, overlay_bytes, run_id, topology)
		return r