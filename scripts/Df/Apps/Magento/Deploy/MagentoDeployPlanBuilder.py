# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from typing import Any
from urllib.parse import urlparse
from Df.Apps.Magento.Deploy.DeployGoalVector import DeployGoalVector
from Df.Apps.Magento.Deploy.VendorOverlayRestorer import VendorOverlayRestorer
from Df.Harness.Deploy.SshPosixTransport import SshPosixTransport
# 2026-12-27
# "Harden Magento remote Composer plan diffing and removal guard":
# https://github.com/dmitry-ai/harness/issues/1115
import base64
import re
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
		# 2026-12-26 "Implement local Hyva Tailwind build and opt-in Magento deploy bypass flags": https://github.com/dmitry-ai/harness/issues/988
		if goal.static:
			lines.extend(cls.__scd_commands(goal))
		# 2026-12-26 "Harden detached maintenance deployment and non-blocking cache warming": https://github.com/dmitry-ai/harness/issues/972
		lines.extend(cls.opcache_commands(env_cfg, required=goal.opcache_reset))
		if goal.cache:
			lines.append('php -d memory_limit=-1 bin/magento cache:flush' if 'all' in goal.cache else f"php -d memory_limit=-1 bin/magento cache:clean {' '.join(goal.cache)}")
		wrapped = SshPosixTransport.wrap_flock_script(lock_file, '\n'.join(lines), wait_seconds=int(env_cfg.get('lock_wait_seconds') or 900))
		return {'detached': False, 'goal': goal.to_dict(), 'maintenance': False, 'script': wrapped, 'strategy': 'HotOverlayPlan'}
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`MagentoDeployPlanBuilder.build()`
	@classmethod
	def __build_maintenance_plan(cls, root_dir: str, conf: str, lock_file: str, env_cfg: Mapping[str, Any], goal: DeployGoalVector, uploads: Mapping[str, bytes], deletes: Sequence[str], overlay_bytes: Mapping[str, bytes], run_id: str, topology: Mapping[str, Any]) -> dict[str, Any]:
		safe_id = ''.join((ch for ch in str(run_id or 'run') if ch.isalnum() or ch in ('-', '_'))) or 'run'
		q_ip = SshPosixTransport.posix_quote(SshPosixTransport.assert_confined(f'{root_dir}/var/.maintenance.ip', conf))
		q_bak = SshPosixTransport.posix_quote(SshPosixTransport.assert_confined(f'{root_dir}/var/.df_maint_ip_{safe_id}', conf))
		# 2026-12-26 "Harden detached maintenance deployment and non-blocking cache warming": https://github.com/dmitry-ai/harness/issues/972
		st_file = SshPosixTransport.assert_confined(f'{root_dir}/var/log/df-deploy-{safe_id}.json', conf)
		# 2026-12-28
		# "Add reversible Composer snapshot rollback and post-failure HTTP 503 probe":
		# https://github.com/dmitry-ai/harness/issues/1185
		q_snap = SshPosixTransport.posix_quote(SshPosixTransport.assert_confined(f'{root_dir}/var/.df_deploy_snap_{safe_id}', conf))
		lines = cls.__phase_preamble_lines(root_dir, lock_file, st_file, q_ip, q_bak, safe_id, int(env_cfg.get('lock_wait_seconds') or 900))
		lines.extend(cls.__exit_handler_lines(env_cfg, (q_ip, q_bak, q_snap), safe_id, goal.composer))
		# 2026-12-27
		# "Harden Magento remote Composer plan diffing and removal guard":
		# https://github.com/dmitry-ai/harness/issues/1115
		lines.extend(cls.__composer_preflight_lines(goal, uploads, safe_id, env_cfg))
		lines.extend(['_df_phase maintenance_enable 0 0', f'if [ -f {q_ip} ]; then mv -f {q_ip} {q_bak}; fi', 'php bin/magento maintenance:enable'])
		lines.extend(['if [ 1 -eq "$_DF_HAS_COMP_SNAP" ]; then _df_phase composer 1 0; else _df_phase composer 1 1; fi', *cls.__composer_step_lines(root_dir, conf, goal, uploads, deletes, overlay_bytes, run_id, env_cfg=env_cfg)] if goal.composer else ['_df_phase files 1 0', *cls.__direct_upload_lines(root_dir, conf, goal, uploads, deletes, run_id)])
		lines.extend(cls.__compile_and_scd_lines(goal, q_snap))
		lines.extend(['_df_phase pre_open_gate 1 0', *cls.__pre_open_gate_lines(root_dir, conf, env_cfg, goal, topology), '_df_phase cache_and_opcache 1 0', 'php -d memory_limit=-1 bin/magento cache:flush'])
		lines.extend(cls.opcache_commands(env_cfg, required=goal.opcache_reset or goal.composer or goal.di or goal.upgrade))
		lines.extend(['_df_phase maintenance_disable 1 0', 'php bin/magento maintenance:disable', f'if [ -f {q_bak} ]; then mv -f {q_bak} {q_ip}; fi', "_DF_PHASE='done'", '_df_write_state true 0 true'])
		launcher, w_log = cls.__wrap_detached_launcher(root_dir, conf, '\n'.join(lines) + '\n', safe_id)
		return {'detached': True, 'goal': goal.to_dict(), 'maintenance': True, 'script': launcher, 'status_file': st_file, 'strategy': 'GuardedMaintenancePlan', 'worker_log': w_log}
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# 2026-12-29
	# "Make MagentoDeployPlanBuilder rollback-safe for generated/ and pre-DB-mutation setup:upgrade failures":
	# https://github.com/dmitry-ai/harness/issues/1230
	# @used-by :meth:`MagentoDeployPlanBuilder.__build_maintenance_plan()`
	@classmethod
	def __compile_and_scd_lines(cls, goal: DeployGoalVector, q_snap: str) -> list[str]:
		lines: list[str] = []
		# 2026-12-26 "Harden detached maintenance deployment and non-blocking cache warming": https://github.com/dmitry-ai/harness/issues/972
		if goal.upgrade:
			q_fp = SshPosixTransport.posix_quote(cls.__db_fingerprint_php())
			lines.extend(['_df_phase setup_upgrade 1 0', f'_df_db_pre=$(php -r {q_fp} 2>/dev/null || echo ERR)', f'if ! php -d memory_limit=-1 bin/magento setup:upgrade --keep-generated --no-interaction; then _df_db_post=$(php -r {q_fp} 2>/dev/null || echo ERR); if [ -z "$_df_db_pre" ] || [ "ERR" = "$_df_db_pre" ] || [ "$_df_db_pre" != "$_df_db_post" ]; then _DF_IRREV=1; fi; exit 1; fi', '_DF_IRREV=1'])
		if goal.di:
			lines.extend(['_df_phase di_compile 1 0', f'rm -rf {q_snap}/gen_bak && mkdir -p {q_snap}/gen_bak && if [ -d generated/code ]; then mv -f generated/code {q_snap}/gen_bak/code; fi && if [ -d generated/metadata ]; then mv -f generated/metadata {q_snap}/gen_bak/metadata; fi && mkdir -p generated/code generated/metadata && _DF_HAS_GEN_SNAP=1', 'php -d memory_limit=-1 bin/magento setup:di:compile --no-interaction'])
		# 2026-12-26 "Implement local Hyva Tailwind build and opt-in Magento deploy bypass flags": https://github.com/dmitry-ai/harness/issues/988
		if goal.static:
			lines.extend(['_df_phase static_deploy 1 0', *cls.__scd_commands(goal)])
		return lines
	# 2026-12-29
	# "Make MagentoDeployPlanBuilder rollback-safe for generated/ and pre-DB-mutation setup:upgrade failures":
	# https://github.com/dmitry-ai/harness/issues/1230
	# @used-by :meth:`MagentoDeployPlanBuilder.__compile_and_scd_lines()`
	@staticmethod
	def __db_fingerprint_php() -> str:
		return r"""$e=@include "app/etc/env.php";$d=is_array($e)?($e["db"]["connection"]["default"]??null):null;if(!is_array($d)){echo "ERR";exit(0);}try{$pfx=$e["db"]["table_prefix"]??"";$h=trim((string)($d["host"]??"127.0.0.1"));$dn=(string)($d["dbname"]??"");$dsn=!empty($d["unix_socket"])?"mysql:unix_socket=".$d["unix_socket"].";dbname=".$dn:(0===strpos($h,"/")?"mysql:unix_socket=".$h.";dbname=".$dn:"mysql:host=".$h.";dbname=".$dn);$p=new PDO($dsn,(string)($d["username"]??""),(string)($d["password"]??""),[PDO::ATTR_ERRMODE=>PDO::ERRMODE_EXCEPTION]);$m=$p->query("SELECT module,schema_version,data_version FROM {$pfx}setup_module ORDER BY module")->fetchAll(PDO::FETCH_NUM);$pl=$p->query("SELECT patch_id,patch_name FROM {$pfx}patch_list ORDER BY patch_id")->fetchAll(PDO::FETCH_NUM);echo hash("sha256",json_encode([$m,$pl]));}catch(\Throwable $x){echo "ERR";}"""
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`MagentoDeployPlanBuilder.__build_maintenance_plan()`
	@classmethod
	def __composer_step_lines(cls, root_dir: str, conf: str, goal: DeployGoalVector, uploads: Mapping[str, bytes], deletes: Sequence[str], overlay_bytes: Mapping[str, bytes], run_id: str, *, env_cfg: Mapping[str, Any] | None=None) -> list[str]:
		pkgs = list(dict.fromkeys((*goal.composer_packages, *goal.deferred_lock_sync)))
		prefs = tuple((f"vendor/{p.split(':', 1)[0].lower()}/" for p in pkgs))
		# 2026-12-27 "Forbid cross-environment Magento artifact uploads and reckless Composer updates": https://github.com/dmitry-ai/harness/issues/1018
		root_mf = {k: v for k, v in uploads.items() if 'composer.json' == k.lower()}
		rem_up = {k: v for k, v in uploads.items() if k not in root_mf and (not k.lower().startswith(prefs))}
		rem_del = tuple((d for d in deletes if not d.lower().startswith(prefs)))
		lines = [SshPosixTransport.build_atomic_switch_script(root_dir, conf, root_mf, (), run_id=f'{run_id}_cm')] if root_mf else []
		# 2026-12-26 "Implement local Hyva Tailwind build and opt-in Magento deploy bypass flags": https://github.com/dmitry-ai/harness/issues/988
		lines.append(cls.__composer_invocation(pkgs, root_mf, env_cfg=env_cfg))
		rest_script = VendorOverlayRestorer.build_restore_script(root_dir, conf, overlay_bytes, run_id=run_id)
		# 2026-12-28
		# "Add reversible Composer snapshot rollback and post-failure HTTP 503 probe":
		# https://github.com/dmitry-ai/harness/issues/1185
		if rem_up or rem_del or rest_script:
			lines.append('_df_phase post_composer_files 1 1')
			if rem_up or rem_del:
				lines.append(SshPosixTransport.build_atomic_switch_script(root_dir, conf, rem_up, rem_del, run_id=run_id))
			if rest_script:
				lines.append(rest_script)
		return lines
	# 2026-12-27
	# "Harden Magento remote Composer plan diffing and removal guard":
	# https://github.com/dmitry-ai/harness/issues/1115
	# @used-by :meth:`MagentoDeployPlanBuilder.__composer_invocation()`
	@classmethod
	def __composer_flags(cls, env_cfg: Mapping[str, Any] | None, dry_run: bool) -> str:
		parts = ['--no-dev'] if cls.__composer_no_dev(env_cfg) else []
		if dry_run:
			parts.append('--dry-run')
		parts.append('--no-interaction')
		return ' '.join(parts)
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# 2026-12-27
	# "Harden Magento remote Composer plan diffing and removal guard":
	# https://github.com/dmitry-ai/harness/issues/1115
	# @used-by :meth:`MagentoDeployPlanBuilder.__composer_preflight_lines()`
	# @used-by :meth:`MagentoDeployPlanBuilder.__composer_step_lines()`
	@classmethod
	def __composer_invocation(cls, pkgs: Sequence[str], root_mf: Mapping[str, bytes], *, env_cfg: Mapping[str, Any] | None=None, dry_run: bool=False) -> str:
		# 2026-12-27 "Forbid cross-environment Magento artifact uploads and reckless Composer updates": https://github.com/dmitry-ai/harness/issues/1018
		names = tuple(dict.fromkeys((p.split(':', 1)[0].strip() for p in pkgs if str(p or '').strip())))
		# 2026-12-27
		# "Harden Magento remote Composer plan diffing and removal guard":
		# https://github.com/dmitry-ai/harness/issues/1115
		flags = cls.__composer_flags(env_cfg, dry_run)
		if names:
			q_names = ' '.join((SshPosixTransport.posix_quote(n) for n in names))
			cmd = f'composer update {q_names} {flags}'
		else:
			cmd = f'composer update --lock {flags}' if bool(root_mf) else f'composer install {flags}'
		# 2026-12-26 "Implement local Hyva Tailwind build and opt-in Magento deploy bypass flags": https://github.com/dmitry-ai/harness/issues/988
		return cls.__composer_ssh_prefix(env_cfg) + cmd
	# 2026-12-27
	# "Harden Magento remote Composer plan diffing and removal guard":
	# https://github.com/dmitry-ai/harness/issues/1115
	# @used-by :meth:`MagentoDeployPlanBuilder.__composer_flags()`
	@staticmethod
	def __composer_no_dev(env_cfg: Mapping[str, Any] | None) -> bool:
		cfg = env_cfg if isinstance(env_cfg, Mapping) else {}
		extra = cfg.get('extra') if isinstance(cfg.get('extra'), Mapping) else {}
		raw = cfg['composer_no_dev'] if 'composer_no_dev' in cfg else extra.get('composer_no_dev')
		if isinstance(raw, bool):
			r = raw
		else:
			name = str(cfg.get('name') or '').strip().lower()
			r = (not name) or 'production' == name
		return r
	# 2026-12-27
	# "Harden Magento remote Composer plan diffing and removal guard":
	# https://github.com/dmitry-ai/harness/issues/1115
	# @used-by :meth:`MagentoDeployPlanBuilder.__build_maintenance_plan()`
	@classmethod
	def __composer_preflight_lines(cls, goal: DeployGoalVector, uploads: Mapping[str, bytes], safe_id: str, env_cfg: Mapping[str, Any]) -> list[str]:
		# 2026-12-28
		# "Add reversible Composer snapshot rollback and post-failure HTTP 503 probe":
		# https://github.com/dmitry-ai/harness/issues/1185
		if not goal.composer:
			r: list[str] = []
		else:
			pkgs = list(dict.fromkeys((*goal.composer_packages, *goal.deferred_lock_sync)))
			root_mf = {k: v for k, v in uploads.items() if 'composer.json' == k.lower()}
			cmd = cls.__composer_invocation(pkgs, root_mf, env_cfg=env_cfg, dry_run=True)
			r = ['_df_phase composer_snapshot 0 0' if goal.allow_package_removal else '_df_phase composer_preflight 0 0']
			if root_mf:
				pf_j, pf_l = (f'.df_preflight_{safe_id}_composer.json', f'.df_preflight_{safe_id}_composer.lock')
				b64 = base64.b64encode(next(iter(root_mf.values()))).decode('ascii')
				r.extend([f"printf '%s' {SshPosixTransport.posix_quote(b64)} | base64 -d > {SshPosixTransport.posix_quote(pf_j)}", f'if [ -f composer.lock ]; then cp -f composer.lock {SshPosixTransport.posix_quote(pf_l)}; fi', f'_df_pf_rc=0; _df_pf_out=$(COMPOSER={SshPosixTransport.posix_quote(pf_j)} {cmd} 2>&1) || _df_pf_rc=$?', f'rm -f {SshPosixTransport.posix_quote(pf_j)} {SshPosixTransport.posix_quote(pf_l)}'])
			else:
				r.append(f'_df_pf_rc=0; _df_pf_out=$({cmd} 2>&1) || _df_pf_rc=$?')
			r.append('if [ 0 -ne "$_df_pf_rc" ]; then printf \'%s\\n\' "$_df_pf_out" >&2; exit "$_df_pf_rc"; fi')
			if not goal.allow_package_removal:
				r.append("if grep -Eq '^[[:space:]]*-[[:space:]]+Removing[[:space:]]+' <<< \"$_df_pf_out\"; then printf 'COMPOSER_UNEXPECTED_REMOVAL_BLOCKED:\\n%s\\n' \"$_df_pf_out\" >&2; exit 42; fi")
			r.extend(cls.__composer_snapshot_lines(env_cfg, safe_id))
		return r
	# 2026-12-28
	# "Add reversible Composer snapshot rollback and post-failure HTTP 503 probe":
	# https://github.com/dmitry-ai/harness/issues/1185
	# @used-by :meth:`MagentoDeployPlanBuilder.__composer_preflight_lines()`
	@staticmethod
	def __composer_snapshot_lines(env_cfg: Mapping[str, Any], safe_id: str) -> list[str]:
		conf = str(env_cfg.get('confinement_prefix') or env_cfg.get('root_dir') or '')
		root_dir = SshPosixTransport.assert_confined(str(env_cfg.get('root_dir') or ''), conf)
		q_snap = SshPosixTransport.posix_quote(SshPosixTransport.assert_confined(f'{root_dir}/var/.df_deploy_snap_{safe_id}', conf))
		extra_php = r"""$ps=array_filter(array_map("trim",explode("\n",$argv[1])));$lk=@json_decode(@file_get_contents("composer.lock"),true)?:[];$by=[];foreach($lk["packages"]??[] as $p){$by[strtolower($p["name"]??"")]=$p;}foreach($ps as $n){$ln=strtolower($n);$c=@json_decode(@file_get_contents("vendor/$ln/composer.json"),true)?:[];if(!empty($c["extra"]["map"])||!empty($by[$ln]["extra"]["map"])){echo "1";exit(0);}}echo "0";"""
		return ["_df_touched=$(printf '%s\\n' \"$_df_pf_out\" | sed -nE 's/^[[:space:]]*-[[:space:]]+(Installing|Upgrading|Downgrading|Removing)[[:space:]]+([a-z0-9._-]+\\/[a-z0-9._-]+).*/\\2/ip' | sort -u)", f'_df_extra_map=$(php -r {SshPosixTransport.posix_quote(extra_php)} "$_df_touched")', f'if [ "0" = "$_df_extra_map" ]; then rm -rf {q_snap} && mkdir -p {q_snap}/pkgs {q_snap}/vendor && : > {q_snap}/existed_pkgs.list && : > {q_snap}/new_pkgs.list; if [ -f composer.json ]; then cp -pf composer.json {q_snap}/composer.json; fi; if [ -f composer.lock ]; then cp -pf composer.lock {q_snap}/composer.lock; fi; if [ -f vendor/autoload.php ]; then cp -pf vendor/autoload.php {q_snap}/vendor/autoload.php; fi; if [ -d vendor/composer ]; then cp -a vendor/composer {q_snap}/vendor/composer; fi; if [ -d vendor/bin ]; then cp -a vendor/bin {q_snap}/vendor/bin; fi; while IFS= read -r _p; do [ -n "$_p" ] || continue; if [ -d "vendor/$_p" ]; then mkdir -p {q_snap}/pkgs/"$(dirname "$_p")" && cp -a "vendor/$_p" {q_snap}/pkgs/"$_p" && printf \'%s\\n\' "$_p" >> {q_snap}/existed_pkgs.list; else printf \'%s\\n\' "$_p" >> {q_snap}/new_pkgs.list; fi; done <<< "$_df_touched"; _DF_HAS_COMP_SNAP=1; fi']
	# 2026-12-26 "Implement local Hyva Tailwind build and opt-in Magento deploy bypass flags": https://github.com/dmitry-ai/harness/issues/988
	# @used-by :meth:`MagentoDeployPlanBuilder.__composer_invocation()`
	@staticmethod
	def __composer_ssh_prefix(env_cfg: Mapping[str, Any] | None) -> str:
		raw_map = (env_cfg or {}).get('private_repo_ssh_keys') or {}
		pairs = sorted({(re.sub(r'[^a-z0-9_./-]', '', str(k).strip().lower()), str(v).strip()) for k, v in raw_map.items() if str(k or '').strip() and str(v or '').strip()}, key=lambda kv: (-len(kv[0]), kv[0]))
		pairs = [(s, kp) for s, kp in pairs if s]
		if not pairs:
			r = ''
		else:
			def_k = str((env_cfg or {}).get('deploy_key') or '').strip()
			arms = ' '.join((f'*[!a-z0-9_-]{s}|*[!a-z0-9_-]{s}[!a-z0-9_-]*) _k={SshPosixTransport.posix_quote(kp)} ;;' for s, kp in pairs))
			inner = f'_k={SshPosixTransport.posix_quote(def_k)}; _a=$(printf \'%s\' "$*" | tr \'[:upper:]\' \'[:lower:]\'); case "$_a" in {arms} esac; case "$_k" in "~/"*) _k="$HOME/${{_k#"~/"}}" ;; esac; if [ -n "$_k" ]; then exec ssh -i "$_k" -o BatchMode=yes -o IdentitiesOnly=yes "$@"; else exec ssh -o BatchMode=yes "$@"; fi'
			r = f'GIT_SSH_COMMAND={SshPosixTransport.posix_quote(f"sh -c {SshPosixTransport.posix_quote(inner)} _")} '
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
	# 2026-12-28
	# "Add reversible Composer snapshot rollback and post-failure HTTP 503 probe":
	# https://github.com/dmitry-ai/harness/issues/1185
	# 2026-12-29
	# "Make MagentoDeployPlanBuilder rollback-safe for generated/ and pre-DB-mutation setup:upgrade failures":
	# https://github.com/dmitry-ai/harness/issues/1230
	# @used-by :meth:`MagentoDeployPlanBuilder.__build_maintenance_plan()`
	@classmethod
	def __exit_handler_lines(cls, env_cfg: Mapping[str, Any], q_paths: tuple[str, str, str], safe_id: str, include_composer_restore: bool) -> list[str]:
		q_ip, q_bak, q_snap = q_paths
		q_pf_j, q_pf_l = (SshPosixTransport.posix_quote(f'.df_preflight_{safe_id}_composer.json'), SshPosixTransport.posix_quote(f'.df_preflight_{safe_id}_composer.lock'))
		op_cmds = '; '.join((f'( {c} ) || _df_rb_ok=0' for c in cls.opcache_commands(env_cfg, required=True)))
		gen_fn = f'_df_restore_gen_snap() {{ _df_g_ok=1; if [ 1 -eq "$_DF_HAS_GEN_SNAP" ]; then rm -rf generated/code generated/metadata; if [ -d {q_snap}/gen_bak/code ]; then mv -f {q_snap}/gen_bak/code generated/code || _df_g_ok=0; fi; if [ -d {q_snap}/gen_bak/metadata ]; then mv -f {q_snap}/gen_bak/metadata generated/metadata || _df_g_ok=0; fi; fi; [ 1 -eq "$_df_g_ok" ]; }}'
		pre_rb = f'if [ 0 -eq "$_DF_MUTATED" ] && [ 0 -eq "$_DF_IRREV" ]; then php bin/magento maintenance:disable || rm -f var/.maintenance.flag; if [ -f {q_bak} ]; then mv -f {q_bak} {q_ip}; fi;'
		if not include_composer_restore:
			gen_rb = f'elif [ 1 -eq "$_DF_HAS_GEN_SNAP" ] && [ 0 -eq "$_DF_IRREV" ]; then _df_rb_ok=1; _df_restore_gen_snap || _df_rb_ok=0; {op_cmds}; if [ 1 -eq "$_df_rb_ok" ]; then php bin/magento maintenance:disable || rm -f var/.maintenance.flag; if [ -f {q_bak} ]; then mv -f {q_bak} {q_ip}; fi; _DF_ROLLED_BACK=1; else _DF_IRREV=1; _DF_ROLLED_BACK=0; fi;'
			r = [gen_fn, f'_df_on_exit() {{ rc=$?; rm -f {q_pf_j} {q_pf_l}; set +e; if [ 0 -ne "$rc" ]; then {pre_rb} {gen_rb} fi; rm -rf {q_snap}; _df_write_state true "$rc" false; else rm -rf {q_snap}; fi; }}', 'trap _df_on_exit EXIT', "trap 'exit 130' INT", "trap 'exit 143' TERM"]
		else:
			restore_fn = f'_df_restore_composer_snap() {{ _df_rb_ok=1; _df_restore_gen_snap || _df_rb_ok=0; if [ -f {q_snap}/composer.json ]; then cp -pf {q_snap}/composer.json composer.json || _df_rb_ok=0; fi; if [ -f {q_snap}/composer.lock ]; then cp -pf {q_snap}/composer.lock composer.lock || _df_rb_ok=0; fi; if [ -f {q_snap}/vendor/autoload.php ]; then cp -pf {q_snap}/vendor/autoload.php vendor/autoload.php || _df_rb_ok=0; fi; if [ -d {q_snap}/vendor/composer ]; then rm -rf vendor/composer && cp -a {q_snap}/vendor/composer vendor/composer || _df_rb_ok=0; fi; if [ -d {q_snap}/vendor/bin ]; then rm -rf vendor/bin && cp -a {q_snap}/vendor/bin vendor/bin || _df_rb_ok=0; fi; if [ -f {q_snap}/existed_pkgs.list ]; then while IFS= read -r _p; do [ -n "$_p" ] || continue; rm -rf "vendor/$_p" && mkdir -p "vendor/$(dirname "$_p")" && cp -a {q_snap}/pkgs/"$_p" "vendor/$_p" || _df_rb_ok=0; done < {q_snap}/existed_pkgs.list; fi; if [ -f {q_snap}/new_pkgs.list ]; then while IFS= read -r _p; do [ -n "$_p" ] || continue; rm -rf "vendor/$_p" || _df_rb_ok=0; done < {q_snap}/new_pkgs.list; fi; {op_cmds}; [ 1 -eq "$_df_rb_ok" ]; }}'
			on_exit = f'_df_on_exit() {{ rc=$?; rm -f {q_pf_j} {q_pf_l}; set +e; if [ 0 -ne "$rc" ]; then {pre_rb} elif [ 1 -eq "$_DF_HAS_COMP_SNAP" ] && [ 0 -eq "$_DF_IRREV" ]; then if _df_restore_composer_snap; then php bin/magento maintenance:disable || rm -f var/.maintenance.flag; if [ -f {q_bak} ]; then mv -f {q_bak} {q_ip}; fi; _DF_MUTATED=0; _DF_ROLLED_BACK=1; else _DF_IRREV=1; _DF_MUTATED=1; _DF_ROLLED_BACK=0; fi; fi; rm -rf {q_snap}; _df_write_state true "$rc" false; else rm -rf {q_snap}; fi; }}'
			r = [gen_fn, restore_fn, on_exit, 'trap _df_on_exit EXIT', "trap 'exit 130' INT", "trap 'exit 143' TERM"]
		return r
	# 2026-12-26 "Harden detached maintenance deployment and non-blocking cache warming": https://github.com/dmitry-ai/harness/issues/972
	# @used-by :meth:`MagentoDeployPlanBuilder.__build_maintenance_plan()`
	@staticmethod
	def __phase_preamble_lines(root_dir: str, lock_file: str, st_file: str, q_ip: str, q_bak: str, safe_id: str, wait_seconds: int) -> list[str]:
		q_lock, q_st, q_tmp = (SshPosixTransport.posix_quote(lock_file), SshPosixTransport.posix_quote(st_file), SshPosixTransport.posix_quote(f'{st_file}.tmp'))
		q_id = SshPosixTransport.posix_quote(safe_id)
		# 2026-12-28
		# "Add reversible Composer snapshot rollback and post-failure HTTP 503 probe":
		# https://github.com/dmitry-ai/harness/issues/1185
		return [f'cd {SshPosixTransport.posix_quote(root_dir)}', "trap '' HUP", 'unset DF_DEVELOPER', 'mkdir -p var/log "$(dirname ' + q_lock + ')"', "_DF_PHASE='init'", '_DF_MUTATED=0', '_DF_IRREV=0', '_DF_ROLLED_BACK=0', '_DF_HAS_COMP_SNAP=0', '_DF_HAS_GEN_SNAP=0', '_df_bool() { [ 1 -eq "$1" ] && echo true || echo false; }', f'_df_write_state() {{ printf \'{{"done":%s,"exit_code":%s,"irreversible":%s,"mutated":%s,"ok":%s,"phase":"%s","pid":%s,"rolled_back":%s,"run_id":"%s"}}\\n\' "$1" "$2" "$(_df_bool "$_DF_IRREV")" "$(_df_bool "$_DF_MUTATED")" "$3" "$_DF_PHASE" "$$" "$(_df_bool "$_DF_ROLLED_BACK")" {q_id} > {q_tmp} && mv -f {q_tmp} {q_st}; }}', '_df_phase() { _DF_PHASE="$1"; if [ "1" = "${2:-0}" ]; then _DF_MUTATED=1; fi; if [ "1" = "${3:-0}" ]; then _DF_IRREV=1; fi; _df_write_state false 0 false; }', f'exec 9>{q_lock}', f"flock -w {max(1, int(wait_seconds))} 9 || {{ _DF_PHASE='flock_wait'; _df_write_state true 75 false; exit 75; }}"]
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
		# 2026-12-26 "Harden detached maintenance deployment and non-blocking cache warming": https://github.com/dmitry-ai/harness/issues/972
		cmds: list[str] = ['rm -rf var/view_preprocessed/pub/static/*'] if goal.affected_themes else []
		for th in goal.affected_themes:
			area = SshPosixTransport.posix_quote(str(th.get('area') or 'frontend'))
			code = SshPosixTransport.posix_quote(str(th.get('code') or 'Magento/luma'))
			locs = ' '.join((SshPosixTransport.posix_quote(str(l)) for l in (th.get('locales') or ('en_US',))))
			cmds.append(f'php -d memory_limit=-1 bin/magento setup:static-content:deploy -f --area={area} --theme={code} {locs}')
		return cmds
	# 2026-12-26 "Harden detached maintenance deployment and non-blocking cache warming": https://github.com/dmitry-ai/harness/issues/972
	# @used-by :meth:`MagentoDeployPlanBuilder.__build_maintenance_plan()`
	@staticmethod
	def __wrap_detached_launcher(root_dir: str, conf: str, wrapped: str, safe_id: str) -> tuple[str, str]:
		log_dir = SshPosixTransport.assert_confined(f'{root_dir}/var/log', conf)
		w_sh = SshPosixTransport.assert_confined(f'{root_dir}/var/log/df-deploy-{safe_id}.sh', conf)
		w_log = SshPosixTransport.assert_confined(f'{root_dir}/var/log/df-deploy-{safe_id}.log', conf)
		eof = f'DF_DEPLOY_WORKER_{safe_id}_EOF'
		q_sh, q_log = (SshPosixTransport.posix_quote(w_sh), SshPosixTransport.posix_quote(w_log))
		body = wrapped.rstrip('\n')
		launcher = '\n'.join((f'mkdir -p {SshPosixTransport.posix_quote(log_dir)}', f"cat <<'{eof}' > {q_sh}", 'set -euo pipefail', body, eof, f'chmod 700 {q_sh}', f'nohup bash {q_sh} > {q_log} 2>&1 < /dev/null &', 'echo "DF_WORKER_PID=$!"')) + '\n'
		return (launcher, w_log)
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.__build_remote_plan()`
	# @used-by tests/101–120/118.py::T118::t6
	# @used-by tests/121–140/129.py::T129::t1
	# @used-by tests/121–140/129.py::T129::t2
	# @used-by tests/1–20/15.py::T15::t12
	# @used-by tests/1–20/15.py::T15::t13
	# @used-by tests/1–20/15.py::T15::t8
	# @used-by tests/21–40/30.py::T30::t4
	# @used-by tests/21–40/30.py::T30::t8
	# @used-by tests/21–40/40.py::T40::t11
	# @used-by tests/81–100/95.py::T95::t3
	# @used-by tests/81–100/95.py::T95::t4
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
	# 2026-12-26 "Harden detached maintenance deployment and non-blocking cache warming": https://github.com/dmitry-ai/harness/issues/972
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator._rollback()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoEmergencyRecoverer.MagentoEmergencyRecoverer.build_recovery_script()`
	# @used-by :meth:`MagentoDeployPlanBuilder.__build_hot_overlay()`
	# @used-by :meth:`MagentoDeployPlanBuilder.__build_maintenance_plan()`
	# @used-by :meth:`MagentoDeployPlanBuilder.__exit_handler_lines()`
	# @used-by tests/21–40/30.py::T30::t7
	@staticmethod
	def opcache_commands(env_cfg: Mapping[str, Any], *, required: bool=True) -> list[str]:
		if not required:
			r: list[str] = []
		else:
			extra_op = str(env_cfg.get('opcache_reset_cmd') or (env_cfg.get('extra') or {}).get('opcache_reset_cmd') or '').strip()
			r = [extra_op] if extra_op else ['if command -v cachetool >/dev/null 2>&1; then cachetool opcache:reset; elif _df_ct=$(command -v cachetool.phar 2>/dev/null) && [ -n "$_df_ct" ]; then php "$_df_ct" opcache:reset; elif [ -f cachetool.phar ]; then php cachetool.phar opcache:reset; fi']
		return r