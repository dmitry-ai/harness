# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Mapping, Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, override
from Df.Apps.Magento.Common.ComposerModuleLocator import ComposerModuleLocator
from Df.Apps.Magento.Common.MagentoProjectConfig import MagentoProjectConfig
from Df.Apps.Magento.Common.ThemeTopologyResolver import ThemeTopologyResolver
from Df.Apps.Magento.Deploy.ComposerBypassEvaluator import ComposerBypassEvaluator
from Df.Apps.Magento.Deploy.DeployGoalResolver import DeployGoalResolver
from Df.Apps.Magento.Deploy.HyvaLocalBuilder import HyvaLocalBuilder
from Df.Apps.Magento.Deploy.MagentoDeployPlanBuilder import MagentoDeployPlanBuilder
from Df.Apps.Magento.Deploy.PayloadProvenanceValidator import PayloadProvenanceValidator
from Df.Apps.Magento.Deploy.VendorOverlayRestorer import VendorOverlayRestorer
from Df.Harness.Deploy.AbstractDeployOrchestrator import AbstractDeployOrchestrator
from Df.Harness.Deploy.DeployReceiptStore import DeployReceiptStore
# 2026-12-27
# "Encapsulate deploy options in Value Objects with per-path env config gating":
# https://github.com/dmitry-ai/harness/issues/1092
from Df.Harness.Deploy.DeployRunOptions import DeployRunOptions
from Df.Harness.Deploy.DualEnvironmentLease import DualEnvironmentLease
from Df.Harness.Deploy.EdgeCachePurger import EdgeCachePurger
from Df.Harness.Deploy.EnvironmentRegistry import EnvironmentRegistry
from Df.Harness.Deploy.PayloadWorkspace import PayloadWorkspace
# 2026-12-27
# "Encapsulate deploy options in Value Objects with per-path env config gating":
# https://github.com/dmitry-ai/harness/issues/1092
from Df.Harness.Deploy.ProvenanceValidationOptions import ProvenanceValidationOptions
from Df.Harness.Deploy.SshPosixTransport import SshPosixTransport
from Df.Harness.Deploy.StorefrontVerifier import StorefrontVerifier
import base64
import json
import re
import time
import uuid
import xml.etree.ElementTree as ET
# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
class MagentoDeployOrchestrator(AbstractDeployOrchestrator):
	__PREFLIGHT_PHP = r"""$r=getcwd();$l=@json_decode(@file_get_contents("$r/composer.lock"),true)?:[];$c=@json_decode(@file_get_contents("$r/composer.json"),true)?:[];$pkgs=[];foreach($l["packages"]??[] as $p){$n=strtolower($p["name"]??"");$v=ltrim($p["version"]??"","v");$mods=[];$pd="$r/vendor/$n";if(is_dir($pd)){$it=new RecursiveIteratorIterator(new RecursiveDirectoryIterator($pd,FilesystemIterator::SKIP_DOTS));foreach($it as $fi){if($fi->isFile()&&"module.xml"===$fi->getFilename()&&"etc"===basename($fi->getPath())){$mxml=@file_get_contents($fi->getPathname());if($mxml&&preg_match('/<module\b[^>]*\bname=["\']([^"\']+)["\']/',$mxml,$mm)){$mods[]=$mm[1];}}}}$mods=array_values(array_unique($mods));sort($mods);$pkgs[$n]=["version"=>$v,"composer_json"=>@json_decode(@file_get_contents("$pd/composer.json"),true)?:[],"modules"=>$mods];}$cv=$pkgs["magento/product-community-edition"]["version"]??$pkgs["magento/product-enterprise-edition"]["version"]??$pkgs["magento/magento2-base"]["version"]??"";if(!$cv){foreach(["magento/product-community-edition","magento/product-enterprise-edition","magento/magento2-base"] as $k){if(!empty($c["require"][$k])){$cv=ltrim((string)$c["require"][$k],"^~>=< v");break;}}}$cm=is_file("$r/vendor/composer/autoload_classmap.php")?(array)@include "$r/vendor/composer/autoload_classmap.php":[];$cmf=[];$rp=$r."/";foreach($cm as $fp){if(is_string($fp)&&0===strpos($fp,$rp)){$cmf[]=substr($fp,strlen($rp));}}$fs=[];foreach(json_decode(base64_decode($argv[1]),true)?:[] as $rel){$fp="$r/$rel";if(is_file($fp)){$fs[$rel]=base64_encode(file_get_contents($fp));}}$tr=[];$sc=[];$st=[];$al=[];$dbe="";$skipDb=!empty($argv[2])&&"1"===$argv[2];$env=is_file("$r/app/etc/env.php")?@include "$r/app/etc/env.php":null;$db=is_array($env)?($env["db"]["connection"]["default"]??null):null;if(!$skipDb&&is_array($db)){try{$pfx=$env["db"]["table_prefix"]??"";$h=trim((string)($db["host"]??"127.0.0.1"));$dn=(string)($db["dbname"]??"");if(!empty($db["unix_socket"])){$dsn="mysql:unix_socket=".$db["unix_socket"].";dbname=".$dn;}elseif(0===strpos($h,"/")){$dsn="mysql:unix_socket=".$h.";dbname=".$dn;}elseif(false!==strrpos($h,":")&&ctype_digit(substr($h,strrpos($h,":")+1))){$dsn="mysql:host=".trim(substr($h,0,strrpos($h,":")),"[]").";port=".substr($h,strrpos($h,":")+1).";dbname=".$dn;}else{$dsn="mysql:host=".$h.";dbname=".$dn;}$pdo=new PDO($dsn,(string)($db["username"]??""),(string)($db["password"]??""),[PDO::ATTR_ERRMODE=>PDO::ERRMODE_EXCEPTION]);$tr=$pdo->query("SELECT theme_id,parent_id,theme_path AS code,area FROM {$pfx}theme")->fetchAll(PDO::FETCH_ASSOC)?:[];$sc=$pdo->query("SELECT scope,scope_id,path,value FROM {$pfx}core_config_data WHERE path IN ('design/theme/theme_id','general/locale/code','dev/js/minify_files','dev/css/minify_files','dev/static/sign')")->fetchAll(PDO::FETCH_ASSOC)?:[];$st=$pdo->query("SELECT store_id,website_id,is_active FROM {$pfx}store")->fetchAll(PDO::FETCH_ASSOC)?:[];$al=$pdo->query("SELECT DISTINCT interface_locale FROM {$pfx}admin_user WHERE is_active=1")->fetchAll(PDO::FETCH_COLUMN)?:[];foreach($tr as $trow){if("frontend"===strtolower((string)($trow["area"]??""))&&!empty($trow["code"])){$cr="app/design/frontend/".trim((string)$trow["code"],"/")."/web/css/styles.css";if(!isset($fs[$cr])&&is_file("$r/$cr")){$fs[$cr]=base64_encode(file_get_contents("$r/$cr"));}}}}catch(\Throwable $e){$dbe=$e->getMessage();}}elseif(!$skipDb&&is_file("$r/app/etc/env.php")){$dbe="Missing db.connection.default in app/etc/env.php";}echo json_encode(["admin_locales"=>$al,"autoload_classmap_files"=>array_values(array_unique($cmf)),"classmap_authoritative"=>!empty($c["config"]["classmap-authoritative"]),"core_version"=>$cv,"db_error"=>$dbe,"files_b64"=>$fs,"installed_packages"=>$pkgs,"store_configs"=>$sc,"stores"=>$st,"theme_rows"=>$tr]);"""
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# 2026-12-26 "Harden detached maintenance deployment and non-blocking cache warming": https://github.com/dmitry-ai/harness/issues/972
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.__exec_deploy_run()`
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.__exec_deploy_stage()`
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.exec_deploy_lease()`
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.exec_verify_local()`
	# @used-by tests/1–20/15.py::T15::t10
	# @used-by tests/1–20/15.py::T15::t12
	# @used-by tests/1–20/15.py::T15::t13
	# @used-by tests/1–20/15.py::T15::t14
	# @used-by tests/1–20/15.py::T15::t15
	# @used-by tests/1–20/15.py::T15::t16
	# @used-by tests/1–20/15.py::T15::t9
	# @used-by tests/1–20/17.py::T17::t11
	# @used-by tests/1–20/17.py::T17::t13
	# @used-by tests/1–20/17.py::T17::t14
	# @used-by tests/1–20/17.py::T17::t17
	# @used-by tests/1–20/17.py::T17::t4
	# @used-by tests/21–40/30.py::T30::t10
	# @used-by tests/21–40/30.py::T30::t12
	# @used-by tests/21–40/30.py::T30::t13
	# @used-by tests/21–40/30.py::T30::t5
	# @used-by tests/21–40/30.py::T30::t6
	# @used-by tests/21–40/30.py::T30::t8
	# @used-by tests/21–40/30.py::T30::t9
	# @used-by tests/21–40/32.py::T32::t11
	# @used-by tests/21–40/32.py::T32::t12
	# @used-by tests/21–40/32.py::T32::t8
	# @used-by tests/21–40/32.py::T32::t9
	# @used-by tests/21–40/39.py::T39::t11
	# @used-by tests/21–40/40.py::T40::_sync_orch
	# @used-by tests/21–40/40.py::T40::t1
	# @used-by tests/21–40/40.py::T40::t11
	# @used-by tests/21–40/40.py::T40::t14
	# @used-by tests/21–40/40.py::T40::t2
	# @used-by tests/21–40/40.py::T40::t4
	# @used-by tests/21–40/40.py::T40::t7
	# @used-by tests/21–40/40.py::T40::t8
	# @used-by tests/21–40/40.py::T40::t9
	# @used-by tests/61–80/67.py::T67::t5
	# @used-by tests/61–80/67.py::T67::t6
	# @used-by tests/81–100/95.py::T95::t5
	# @see :meth:`Df.Harness.Deploy.AbstractDeployOrchestrator.AbstractDeployOrchestrator.__init__()`
	@override
	def __init__(self, project_root: Path | str, *, store_root: Path | str | None=None, config: MagentoProjectConfig | None=None, registry: EnvironmentRegistry | None=None, receipts: DeployReceiptStore | None=None, leases: DualEnvironmentLease | None=None, transport: SshPosixTransport | None=None, verifier: StorefrontVerifier | None=None, purger: EdgeCachePurger | None=None, git_blob_fn: Callable[[Path, str], bytes | None] | None=None, release_spec: Any=None, preflight_fn: Callable[[dict[str, Any], PayloadWorkspace, dict[str, Any]], dict[str, Any]] | None=None, hyva_builder_fn: Callable[[Path, str], Mapping[str, bytes]] | None=None, poll_interval: float=2.0, poll_max_seconds: float=1800.0, poll_sleep_fn: Callable[[float], None] | None=None) -> None:
		super().__init__(project_root, registry=registry, receipts=receipts, leases=leases, transport=transport, verifier=verifier, purger=purger)
		self.__config = config if None is not config else MagentoProjectConfig.load(self._project_root)
		self.__store = self.__resolve_store_root(store_root)
		self.__git_blob_fn = git_blob_fn
		self.__validator = PayloadProvenanceValidator(self.__store, self.__config, project_root=self._project_root, git_blob_fn=git_blob_fn, release_spec=release_spec)
		self.__preflight_fn = preflight_fn
		# 2026-12-26 "Implement local Hyva Tailwind build and opt-in Magento deploy bypass flags": https://github.com/dmitry-ai/harness/issues/988
		self.__hyva_builder_fn = hyva_builder_fn
		self.__verifier = verifier if None is not verifier else StorefrontVerifier()
		self.__poll_interval = max(0.01, float(poll_interval))
		self.__poll_max_seconds = max(1.0, float(poll_max_seconds))
		self.__poll_sleep = poll_sleep_fn if None is not poll_sleep_fn else time.sleep
	# 2026-12-26 "Harden detached maintenance deployment and non-blocking cache warming": https://github.com/dmitry-ai/harness/issues/972
	# @used-by :meth:`MagentoDeployOrchestrator.__interpret_probe_payload()`
	# @used-by :meth:`MagentoDeployOrchestrator.__recover_failed_launch()`
	@staticmethod
	def __build_done_result(st: Mapping[str, Any], pid: str, status_file: str) -> dict[str, Any]:
		ok, ph = (bool(st.get('ok')), str(st.get('phase') or ''))
		rc = int(st.get('exit_code') or (0 if ok else 1))
		return {'detached': True, 'error': '' if ok else f'DETACHED_DEPLOY_FAILED: phase={ph} exit_code={rc}', 'exit_code': rc, 'irreversible': bool(st.get('irreversible')), 'mutated': bool(st.get('mutated', True)), 'ok': ok, 'phase': ph, 'pid': pid, 'status_file': status_file, 'timed_out': False}
	# 2026-12-26 "Harden detached maintenance deployment and non-blocking cache warming": https://github.com/dmitry-ai/harness/issues/972
	# @used-by :meth:`MagentoDeployOrchestrator.__interpret_probe_payload()`
	@staticmethod
	def __build_killed_result(st: Mapping[str, Any] | None, pid: str, status_file: str) -> dict[str, Any]:
		ph = str(st.get('phase') or 'killed') if None is not st else 'lost'
		return {'detached': True, 'error': f'DETACHED_WORKER_KILLED: phase={ph}', 'exit_code': 137, 'irreversible': True, 'mutated': True, 'ok': False, 'phase': ph, 'pid': pid, 'status_file': status_file, 'timed_out': False}
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`MagentoDeployOrchestrator._build_execution_plan()`
	def __build_owned_touches(self, workspace: PayloadWorkspace, prov: Mapping[str, Any], installed_pkgs: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
		uploads, deletes, out = (workspace.upload_map(), workspace.delete_paths, {})
		# 2026-12-26 "Implement local Hyva Tailwind build and opt-in Magento deploy bypass flags": https://github.com/dmitry-ai/harness/issues/988
		touched = prov.get('touched_owned') or tuple(sorted({p for p in self.__config.owned_modules if any((x.lower().startswith(f'vendor/{p}/') for x in (*uploads, *deletes)))}))
		for pkg in touched:
			pref, mrepo = (f'vendor/{pkg}/', self.__validator.resolve_owned_repo(pkg))
			cj = ComposerModuleLocator.read_manifest(mrepo) or {}
			rel_ver = str(((prov.get('releases') or {}).get(pkg) or {}).get('version') or cj.get('version') or '').strip()
			# 2026-12-27
			# "Enforce complete owned module release filesets in Composer bypass":
			# https://github.com/dmitry-ai/harness/issues/1100
			inst = installed_pkgs.get(pkg)
			rem_ver = str(inst.get('version') or '').strip() if isinstance(inst, Mapping) else ''
			out[pkg] = {'deletes': tuple((d for d in deletes if d.lower().startswith(pref))), 'local_composer_json': cj, 'local_modules': self.__read_module_names(mrepo), 'release_changed_files': ComposerBypassEvaluator.resolve_release_changed_files(mrepo, rem_ver, rel_ver), 'released_version': rel_ver, 'uploads': {k: v for k, v in uploads.items() if k.lower().startswith(pref)}}
		return out
	# 2026-12-26 "Harden detached maintenance deployment and non-blocking cache warming": https://github.com/dmitry-ai/harness/issues/972
	# @used-by :meth:`MagentoDeployOrchestrator.__poll_detached_worker()`
	# @used-by :meth:`MagentoDeployOrchestrator.__recover_failed_launch()`
	@staticmethod
	def __build_probe_script(q_st: str, pid: str) -> str:
		return f"_st=''; if [ -f {q_st} ]; then _st=$(cat {q_st}); fi\n_p='{pid}'\nif [ -z \"$_p\" ] && [ -n \"$_st\" ]; then _p=$(printf '%s' \"$_st\" | sed -n 's/.*\"pid\":\\([0-9][0-9]*\\).*/\\1/p'); fi\nif [ -z \"$_p\" ]; then _alive=null; elif kill -0 \"$_p\" 2>/dev/null; then _alive=true; else _alive=false; if [ -f {q_st} ]; then _st=$(cat {q_st}); fi; fi\nprintf '{{\"alive\":%s,\"status\":%s}}\\n' \"$_alive\" \"${{_st:-null}}\"\n"
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`MagentoDeployOrchestrator._capture_preflight()`
	def __capture_remote_preflight(self, env_cfg: dict[str, Any], workspace: PayloadWorkspace, *, skip_db: bool=False) -> dict[str, Any]:
		root_dir = SshPosixTransport.assert_confined(env_cfg['root_dir'], env_cfg['confinement_prefix'])
		paths_b64 = base64.b64encode(json.dumps(sorted(set(workspace.upload_paths).union(workspace.delete_paths))).encode('utf-8')).decode('ascii')
		# 2026-12-26 "Implement local Hyva Tailwind build and opt-in Magento deploy bypass flags": https://github.com/dmitry-ai/harness/issues/988
		script = f"cd {SshPosixTransport.posix_quote(root_dir)}\nphp -r {SshPosixTransport.posix_quote(self.__PREFLIGHT_PHP)} {SshPosixTransport.posix_quote(paths_b64)} {SshPosixTransport.posix_quote('1' if skip_db else '0')}\n"
		res = self.transport.run_script(env_cfg['ssh_target'], script, confinement_prefix=env_cfg['confinement_prefix'], deploy_key=env_cfg['deploy_key'], env_vars=env_cfg['env_vars'], ssh_options=env_cfg['ssh_options'])
		if not res.get('ok'):
			r: dict[str, Any] = {'core_version': '', 'errors': [f"PREFLIGHT_SSH_FAILED: {res.get('stderr') or res.get('exit_code')}"], 'files': {}, 'installed_packages': {}, 'topology': {}}
		else:
			r = self.__parse_preflight_json(str(res.get('stdout') or ''))
		return r
	# 2026-12-26 "Harden detached maintenance deployment and non-blocking cache warming": https://github.com/dmitry-ai/harness/issues/972
	# @used-by :meth:`MagentoDeployOrchestrator._execute_plan()`
	def __execute_detached_plan(self, env_cfg: dict[str, Any], plan: dict[str, Any]) -> dict[str, Any]:
		st_file = str(plan.get('status_file') or '')
		launch = self.transport.run_script(env_cfg['ssh_target'], str(plan['script']), confinement_prefix=env_cfg['confinement_prefix'], deploy_key=env_cfg['deploy_key'], env_vars=env_cfg['env_vars'], unset_vars=('DF_DEVELOPER',), ssh_options=env_cfg['ssh_options'], timeout=60.0)
		if launch.get('timed_out'):
			r: dict[str, Any] = {**launch, 'detached': True}
		elif not launch.get('ok'):
			r = self.__recover_failed_launch(env_cfg, st_file, launch)
		else:
			m = re.search(r'DF_WORKER_PID=(\d+)', str(launch.get('stdout') or ''))
			r = self.__poll_detached_worker(env_cfg, st_file, m.group(1) if None is not m else '')
		return r
	# 2026-12-26 "Harden detached maintenance deployment and non-blocking cache warming": https://github.com/dmitry-ai/harness/issues/972
	# @used-by :meth:`MagentoDeployOrchestrator.__poll_detached_worker()`
	@classmethod
	def __interpret_probe_payload(cls, doc: Mapping[str, Any], pid: str, status_file: str) -> tuple[dict[str, Any] | None, Mapping[str, Any] | None]:
		if 'alive' in doc and 'status' in doc:
			raw_st = doc['status']
			alive_val, st = (doc['alive'], raw_st if isinstance(raw_st, Mapping) else None)
		else:
			st, alive_val = (doc, not bool(doc.get('done')))
		if None is not st and bool(st.get('done')):
			r: tuple[dict[str, Any] | None, Mapping[str, Any] | None] = (cls.__build_done_result(st, pid, status_file), st)
		elif False is alive_val:
			r = (cls.__build_killed_result(st, pid, status_file), st)
		else:
			r = (None, st)
		return r
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`MagentoDeployOrchestrator.__capture_remote_preflight()`
	def __parse_preflight_json(self, raw_stdout: str) -> dict[str, Any]:
		try:
			doc = json.loads(raw_stdout)
		except ValueError as exc:
			r: dict[str, Any] = {'core_version': '', 'errors': [f'PREFLIGHT_JSON_INVALID: {exc}'], 'files': {}, 'installed_packages': {}, 'topology': {}}
		else:
			if not isinstance(doc, Mapping):
				r = {'core_version': '', 'errors': ['PREFLIGHT_JSON_INVALID: expected JSON object'], 'files': {}, 'installed_packages': {}, 'topology': {}}
			else:
				errs = [f"PREFLIGHT_DB_ERROR: {doc['db_error']}"] if str(doc.get('db_error') or '').strip() else []
				files = {k: base64.b64decode(v) for k, v in (doc.get('files_b64') or {}).items()}
				# 2026-12-26 "Implement local Hyva Tailwind build and opt-in Magento deploy bypass flags": https://github.com/dmitry-ai/harness/issues/988
				topo = doc.get('topology') or ThemeTopologyResolver.resolve(theme_rows=doc.get('theme_rows') or (), store_configs=doc.get('store_configs') or (), stores=doc.get('stores') or (), admin_locales=doc.get('admin_locales') or (), magento_root=self.__store)
				r = {'autoload_classmap_files': set(doc.get('autoload_classmap_files') or ()), 'classmap_authoritative': bool(doc.get('classmap_authoritative')), 'core_version': str(doc.get('core_version') or ''), 'errors': errs, 'files': files, 'installed_packages': doc.get('installed_packages') or {}, 'topology': topo}
		return r
	# 2026-12-26 "Harden detached maintenance deployment and non-blocking cache warming": https://github.com/dmitry-ai/harness/issues/972
	# @used-by :meth:`MagentoDeployOrchestrator.__poll_detached_worker()`
	# @used-by :meth:`MagentoDeployOrchestrator.__recover_failed_launch()`
	@staticmethod
	def __parse_worker_status(raw_stdout: str) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		for line in reversed(str(raw_stdout or '').splitlines()):
			clean = line.strip()
			if clean.startswith('{') and clean.endswith('}'):
				try:
					doc = json.loads(clean)
				except ValueError:
					continue
				if isinstance(doc, Mapping):
					r = dict(doc)
					break
		return r
	# 2026-12-26 "Harden detached maintenance deployment and non-blocking cache warming": https://github.com/dmitry-ai/harness/issues/972
	# @used-by :meth:`MagentoDeployOrchestrator.__execute_detached_plan()`
	# @used-by :meth:`MagentoDeployOrchestrator.__recover_failed_launch()`
	def __poll_detached_worker(self, env_cfg: dict[str, Any], status_file: str, pid: str) -> dict[str, Any]:
		q_st = SshPosixTransport.posix_quote(SshPosixTransport.assert_confined(status_file, env_cfg['confinement_prefix']))
		deadline, max_polls, polls = (time.monotonic() + self.__poll_max_seconds, max(1, int(self.__poll_max_seconds / self.__poll_interval)), 0)
		cur_pid, last_st, r = (pid, None, None)
		while polls < max_polls and time.monotonic() <= deadline:
			polls += 1
			pr = self.transport.run_script(env_cfg['ssh_target'], self.__build_probe_script(q_st, cur_pid), confinement_prefix=env_cfg['confinement_prefix'], deploy_key=env_cfg['deploy_key'], env_vars=env_cfg['env_vars'], ssh_options=env_cfg['ssh_options'], timeout=30.0)
			doc = self.__parse_worker_status(str(pr.get('stdout') or '')) if pr.get('ok') else None
			if None is not doc:
				res, st = self.__interpret_probe_payload(doc, cur_pid, status_file)
				last_st = st if None is not st else last_st
				if (not cur_pid) and isinstance(st, Mapping) and str(st.get('pid') or '').isdigit():
					cur_pid = str(st['pid'])
				if None is not res:
					r = res
					break
			self.__poll_sleep(self.__poll_interval)
		if None is r:
			r = {'detached': True, 'exit_code': 124, 'irreversible': bool((last_st or {}).get('irreversible', True)), 'ok': False, 'phase': str((last_st or {}).get('phase') or 'timeout'), 'pid': cur_pid, 'status_file': status_file, 'stderr': 'Detached deploy worker poll timeout', 'timed_out': True}
		return r
	# 2026-12-26 "Harden detached maintenance deployment and non-blocking cache warming": https://github.com/dmitry-ai/harness/issues/972
	# @used-by :meth:`MagentoDeployOrchestrator.__execute_detached_plan()`
	def __recover_failed_launch(self, env_cfg: dict[str, Any], status_file: str, launch: dict[str, Any]) -> dict[str, Any]:
		q_st = SshPosixTransport.posix_quote(SshPosixTransport.assert_confined(status_file, env_cfg['confinement_prefix']))
		pr = self.transport.run_script(env_cfg['ssh_target'], self.__build_probe_script(q_st, ''), confinement_prefix=env_cfg['confinement_prefix'], deploy_key=env_cfg['deploy_key'], env_vars=env_cfg['env_vars'], ssh_options=env_cfg['ssh_options'], timeout=30.0)
		doc = self.__parse_worker_status(str(pr.get('stdout') or '')) if pr.get('ok') else None
		st = doc.get('status') if isinstance(doc, Mapping) and 'status' in doc else doc
		if isinstance(st, Mapping):
			raw_pid = str(st.get('pid') or '')
			rec_pid = raw_pid if raw_pid.isdigit() else ''
			r = self.__build_done_result(st, rec_pid, status_file) if bool(st.get('done')) else self.__poll_detached_worker(env_cfg, status_file, rec_pid)
		elif (not pr.get('ok')) or 255 == int(launch.get('exit_code') or 0):
			r = {**launch, 'detached': True, 'irreversible': True, 'stderr': f"Ambiguous detached launch transport failure (exit={launch.get('exit_code')}): {launch.get('stderr')}", 'timed_out': True}
		else:
			r = {**launch, 'detached': True, 'mutated': False}
		return r
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`MagentoDeployOrchestrator.__build_owned_touches()`
	@staticmethod
	def __read_module_names(mod_repo: Path) -> tuple[str, ...]:
		names: list[str] = []
		if mod_repo.is_dir():
			for mxml in sorted(mod_repo.rglob('etc/module.xml')):
				try:
					el = ET.fromstring(mxml.read_text(encoding='utf-8', errors='replace')).find('module')
					if None is not el and el.attrib.get('name'):
						names.append(str(el.attrib['name']).strip())
				except (ET.ParseError, OSError):
					continue
		return tuple(sorted(set(names)))
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`MagentoDeployOrchestrator.__init__()`
	def __resolve_store_root(self, explicit: Path | str | None) -> Path:
		if None is not explicit:
			r = Path(explicit).resolve()
		elif 'local' in self.registry.env_names() and self.registry.get('local').get('root_dir'):
			r = Path(self.registry.get('local')['root_dir']).resolve()
		else:
			from agent_tools.path_registry import project_paths
			pp = project_paths(self._project_root)
			raw = pp.paths_str.get('client_code_dir') or pp.var('MAGENTO_CODE_DIR') or str(self._project_root)
			r = Path(raw).resolve()
		return r
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`MagentoDeployOrchestrator._build_execution_plan()`
	# @used-by :meth:`MagentoDeployOrchestrator._capture_preflight()`
	@staticmethod
	def __save_preflight_rollback(workspace: PayloadWorkspace, run_id: str, s_files: Mapping[str, Any], paths: Sequence[str] | None=None) -> None:
		# 2026-12-26 "Implement local Hyva Tailwind build and opt-in Magento deploy bypass flags": https://github.com/dmitry-ai/harness/issues/988
		for rel in sorted(set(workspace.upload_paths).union(workspace.delete_paths) if None is paths else set(paths)):
			if rel in s_files and None is not s_files[rel]:
				raw = s_files[rel] if isinstance(s_files[rel], bytes) else str(s_files[rel]).encode('utf-8')
				workspace.save_rollback_blob(run_id, rel, raw, existed=True)
			else:
				workspace.save_rollback_blob(run_id, rel, b'', existed=False)
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`MagentoDeployOrchestrator.deploy()`
	# @used-by tests/21–40/32.py::T32::t11
	# @used-by tests/21–40/39.py::T39::t11
	# @used-by tests/21–40/40.py::T40::t1
	# @used-by tests/21–40/40.py::T40::t7
	# @used-by tests/21–40/40.py::T40::t8
	# @used-by tests/81–100/95.py::T95::t5
	# @see :meth:`Df.Harness.Deploy.AbstractDeployOrchestrator.AbstractDeployOrchestrator._build_execution_plan()`
	@override
	def _build_execution_plan(self, env_cfg: dict[str, Any], workspace: PayloadWorkspace, preflight: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
		if preflight.get('errors'):
			r: dict[str, Any] = {'blocked': True, 'errors': list(preflight['errors']), 'goal': {}, 'maintenance': False, 'script': '', 'strategy': 'BlockedPreflight'}
		else:
			up_map, topo = (workspace.upload_map(), preflight.get('topology') or {})
			hyva_h, hyva_up = HyvaLocalBuilder.build_changed_themes(self.__store, topo, up_map, workspace.delete_paths, builder_fn=self.__hyva_builder_fn, dry_run=bool(context.get('dry_run')), remote_files=preflight.get('files') or {})
			# 2026-12-26 "Implement local Hyva Tailwind build and opt-in Magento deploy bypass flags": https://github.com/dmitry-ai/harness/issues/988
			# 2026-12-27 "Forbid cross-environment Magento artifact uploads and reckless Composer updates": https://github.com/dmitry-ai/harness/issues/1018
			# 2026-12-27
			# "Enforce complete owned module release filesets in Composer bypass":
			# https://github.com/dmitry-ai/harness/issues/1100
			# 2026-12-27
			# "Harden Magento remote Composer plan diffing and removal guard":
			# https://github.com/dmitry-ai/harness/issues/1115
			try:
				goal = DeployGoalResolver.resolve({**preflight, 'allow_package_removal': bool(context.get('allow_package_removal')), 'composer_packages': context.get('composer_packages', ()), 'env_kind': env_cfg['kind']}, up_map, workspace.delete_paths, owned_touches=self.__build_owned_touches(workspace, context.get('provenance') or {}, preflight.get('installed_packages') or {}), hyva_css_hashes=hyva_h, prior_deferred=tuple((ComposerBypassEvaluator.load_deferred_lock_sync(self._project_root).get(env_cfg['name']) or {}).values()))
			except ValueError as exc:
				r = {'blocked': True, 'errors': [str(exc)], 'goal': {}, 'maintenance': False, 'script': '', 'strategy': 'BlockedPreflight'}
			else:
				if 'local' == env_cfg['kind']:
					r = {'blocked': False, 'goal': goal.to_dict(), 'maintenance': goal.maintenance, 'script': '', 'strategy': 'LocalVerifyPlan'}
				else:
					if hyva_up and (not context.get('dry_run')):
						self.__save_preflight_rollback(workspace, context['run_id'], preflight.get('files') or {}, tuple(sorted(hyva_up)))
					eff_up = {**up_map, **hyva_up}
					# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
					ov_bytes = VendorOverlayRestorer.load_overlay_bytes(self.__store, VendorOverlayRestorer.filter_overlays_for_remote(VendorOverlayRestorer.list_whitelisted_overlays(self.__store, self.__config, extra_uploads=tuple(sorted(eff_up)), deletes=workspace.delete_paths, git_blob_fn=self.__git_blob_fn), touched_packages=VendorOverlayRestorer.touched_for_goal(goal, eff_up)), staged_uploads=eff_up, git_blob_fn=self.__git_blob_fn) if goal.composer else {}
					r = {**MagentoDeployPlanBuilder.build(env_cfg, goal, uploads=eff_up, deletes=workspace.delete_paths, overlay_bytes=ov_bytes, run_id=context['run_id'], topology=topo), 'blocked': False}
		return r
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`MagentoDeployOrchestrator.deploy()`
	# @used-by tests/21–40/40.py::T40::t2
	# @see :meth:`Df.Harness.Deploy.AbstractDeployOrchestrator.AbstractDeployOrchestrator._capture_preflight()`
	@override
	def _capture_preflight(self, env_cfg: dict[str, Any], workspace: PayloadWorkspace, context: dict[str, Any]) -> dict[str, Any]:
		if None is not self.__preflight_fn:
			sb = dict(self.__preflight_fn(env_cfg, workspace, context))
		elif 'local' == env_cfg['kind']:
			# 2026-12-26 "Implement local Hyva Tailwind build and opt-in Magento deploy bypass flags": https://github.com/dmitry-ai/harness/issues/988
			# 2026-12-27 "Forbid cross-environment Magento artifact uploads and reckless Composer updates": https://github.com/dmitry-ai/harness/issues/1018
			sb = {'core_version': self.__validator.local_core_version(), 'env_kind': 'local', 'errors': [], 'files': {}, 'installed_packages': {}, 'topology': ThemeTopologyResolver.resolve(magento_root=self.__store)}
		else:
			skip_db = bool(context.get('dry_run')) and (not HyvaLocalBuilder.needs_static_topology((*workspace.upload_paths, *workspace.delete_paths)))
			sb = self.__capture_remote_preflight(env_cfg, workspace, skip_db=skip_db)
		errs = list(sb.get('errors') or ())
		if not errs:
			if context.get('allow_core_mismatch'):
				context.setdefault('preflight_warnings', []).append('CORE_VERSION_MISMATCH_ALLOWED_BY_USER')
			else:
				errs.extend(self.__validator.check_core_version_parity(self.__validator.local_core_version(), str(sb.get('core_version') or '')))
			self.__save_preflight_rollback(workspace, context['run_id'], sb.get('files') or {})
		sb['errors'] = errs
		return sb
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`MagentoDeployOrchestrator.deploy()`
	# @see :meth:`Df.Harness.Deploy.AbstractDeployOrchestrator.AbstractDeployOrchestrator._execute_plan()`
	@override
	def _execute_plan(self, env_cfg: dict[str, Any], workspace: PayloadWorkspace, plan: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
		if plan.get('blocked'):
			r: dict[str, Any] = {'error': '; '.join(plan.get('errors') or ('Blocked preflight',)), 'exit_code': 2, 'ok': False, 'timed_out': False}
		elif 'local' == env_cfg['kind']:
			r = {'exit_code': 0, 'ok': True, 'stdout': 'local_verified', 'timed_out': False}
		# 2026-12-26 "Harden detached maintenance deployment and non-blocking cache warming": https://github.com/dmitry-ai/harness/issues/972
		elif plan.get('detached'):
			r = self.__execute_detached_plan(env_cfg, plan)
		else:
			r = self.transport.run_script(env_cfg['ssh_target'], str(plan['script']), confinement_prefix=env_cfg['confinement_prefix'], deploy_key=env_cfg['deploy_key'], env_vars=env_cfg['env_vars'], unset_vars=('DF_DEVELOPER',), ssh_options=env_cfg['ssh_options'])
		return r
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`MagentoDeployOrchestrator.deploy()`
	# @see :meth:`Df.Harness.Deploy.AbstractDeployOrchestrator.AbstractDeployOrchestrator._rollback()`
	@override
	def _rollback(self, env_cfg: dict[str, Any], workspace: PayloadWorkspace, run_id: str, context: dict[str, Any]) -> dict[str, Any]:
		rb_dir = self._project_root / '\ua616/data/deploy/rollback-stage' / run_id
		workspace.build_rollback_payload(run_id, rb_dir)
		rb_ws = PayloadWorkspace.load(self._project_root, rb_dir)
		if 'remote' != env_cfg['kind']:
			r: dict[str, Any] = {'ok': True, 'timed_out': False}
		else:
			root_dir = SshPosixTransport.assert_confined(env_cfg['root_dir'], env_cfg['confinement_prefix'])
			sw = SshPosixTransport.build_atomic_switch_script(root_dir, env_cfg['confinement_prefix'], rb_ws.upload_map(), rb_ws.delete_paths, run_id=f'{run_id}_rb')
			# 2026-12-26 "Harden detached maintenance deployment and non-blocking cache warming": https://github.com/dmitry-ai/harness/issues/972
			safe_id = ''.join((ch for ch in str(run_id or 'run') if ch.isalnum() or ch in ('-', '_'))) or 'run'
			q_ip = SshPosixTransport.posix_quote(SshPosixTransport.assert_confined(f'{root_dir}/var/.maintenance.ip', env_cfg['confinement_prefix']))
			q_bak = SshPosixTransport.posix_quote(SshPosixTransport.assert_confined(f'{root_dir}/var/.df_maint_ip_{safe_id}', env_cfg['confinement_prefix']))
			post = [f'cd {SshPosixTransport.posix_quote(root_dir)}', *MagentoDeployPlanBuilder.opcache_commands(env_cfg, required=True), 'php -d memory_limit=-1 bin/magento cache:clean', 'if [ -f var/.maintenance.flag ]; then php bin/magento maintenance:disable || rm -f var/.maintenance.flag; fi', f'if [ -f {q_bak} ]; then mv -f {q_bak} {q_ip}; fi']
			script = SshPosixTransport.wrap_flock_script(f'{root_dir}/var/.df_deploy.lock', sw + '\n'.join(post), wait_seconds=int(env_cfg.get('lock_wait_seconds', 900)))
			r = self.transport.run_script(env_cfg['ssh_target'], script, confinement_prefix=env_cfg['confinement_prefix'], deploy_key=env_cfg['deploy_key'], env_vars=env_cfg['env_vars'], unset_vars=('DF_DEVELOPER',), ssh_options=env_cfg['ssh_options'])
		return r
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`MagentoDeployOrchestrator.deploy()`
	# @see :meth:`Df.Harness.Deploy.AbstractDeployOrchestrator.AbstractDeployOrchestrator._validate_payload()`
	@override
	def _validate_payload(self, env_cfg: dict[str, Any], workspace: PayloadWorkspace, context: dict[str, Any]) -> list[str]:
		# 2026-12-27 "Forbid cross-environment Magento artifact uploads and reckless Composer updates": https://github.com/dmitry-ai/harness/issues/1018
		# 2026-12-27
		# "Encapsulate deploy options in Value Objects with per-path env config gating":
		# https://github.com/dmitry-ai/harness/issues/1092
		prov = self.__validator.validate_workspace(workspace, ProvenanceValidationOptions.from_context(context, env_cfg))
		context['provenance'] = prov
		return list(prov['errors'])
	# 2026-12-26 "Implement local Hyva Tailwind build and opt-in Magento deploy bypass flags": https://github.com/dmitry-ai/harness/issues/988
	# @used-by :meth:`MagentoDeployOrchestrator.deploy()`
	# @see :meth:`Df.Harness.Deploy.AbstractDeployOrchestrator.AbstractDeployOrchestrator._validate_payload_safety()`
	@override
	def _validate_payload_safety(self, env_cfg: dict[str, Any], workspace: PayloadWorkspace, context: dict[str, Any]) -> list[str]:
		# 2026-12-27 "Forbid cross-environment Magento artifact uploads and reckless Composer updates": https://github.com/dmitry-ai/harness/issues/1018
		# 2026-12-27
		# "Encapsulate deploy options in Value Objects with per-path env config gating":
		# https://github.com/dmitry-ai/harness/issues/1092
		return self.__validator.validate_safety(workspace, ProvenanceValidationOptions.from_context(context, env_cfg))
	# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.__exec_deploy_run()`
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.exec_verify_local()`
	@property
	def config(self) -> MagentoProjectConfig:
		return self.__config
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.__exec_deploy_run()`
	# @used-by tests/1–20/15.py::T15::t10
	# @used-by tests/1–20/15.py::T15::t12
	# @used-by tests/1–20/15.py::T15::t13
	# @used-by tests/1–20/15.py::T15::t14
	# @used-by tests/1–20/15.py::T15::t15
	# @used-by tests/1–20/15.py::T15::t16
	# @used-by tests/1–20/15.py::T15::t9
	# @used-by tests/21–40/30.py::T30::t10
	# @used-by tests/21–40/30.py::T30::t12
	# @used-by tests/21–40/30.py::T30::t13
	# @used-by tests/21–40/30.py::T30::t5
	# @used-by tests/21–40/30.py::T30::t6
	# @used-by tests/21–40/30.py::T30::t8
	# @used-by tests/21–40/30.py::T30::t9
	# @used-by tests/21–40/40.py::T40::t14
	# @used-by tests/21–40/40.py::T40::t3
	# @used-by tests/21–40/40.py::T40::t4
	# @used-by tests/21–40/40.py::T40::t6
	# @used-by tests/21–40/40.py::T40::t8
	# @used-by tests/21–40/40.py::T40::t9
	# @uses :meth:`MagentoDeployOrchestrator._build_execution_plan()`
	# @uses :meth:`MagentoDeployOrchestrator._capture_preflight()`
	# @uses :meth:`MagentoDeployOrchestrator._execute_plan()`
	# @uses :meth:`MagentoDeployOrchestrator._rollback()`
	# @uses :meth:`MagentoDeployOrchestrator._validate_payload()`
	# @uses :meth:`MagentoDeployOrchestrator._validate_payload_safety()`
	# @see :meth:`Df.Harness.Deploy.AbstractDeployOrchestrator.AbstractDeployOrchestrator.deploy()`
	@override
	def deploy(self, env_name: str, payload_dir: Path | str, repo_heads: Mapping[str, str], options: DeployRunOptions | None=None) -> dict[str, Any]:
		# 2026-12-26 "Implement local Hyva Tailwind build and opt-in Magento deploy bypass flags": https://github.com/dmitry-ai/harness/issues/988
		# 2026-12-27 "Forbid cross-environment Magento artifact uploads and reckless Composer updates": https://github.com/dmitry-ai/harness/issues/1018
		# 2026-12-27
		# "Encapsulate deploy options in Value Objects with per-path env config gating":
		# https://github.com/dmitry-ai/harness/issues/1092
		res = super().deploy(env_name, payload_dir, repo_heads, options)
		plan = res.get('plan')
		if isinstance(plan, Mapping) and plan.get('blocked'):
			res = {**res, 'errors': list(plan.get('errors') or ('Blocked preflight',)), 'exit_code': 2, 'valid': False}
		elif (None is options or (not options.dry_run)) and res.get('valid') and isinstance(plan, Mapping) and 'LocalVerifyPlan' != plan.get('strategy'):
			g = plan.get('goal') or {}
			if g.get('composer') or g.get('deferred_lock_sync'):
				ComposerBypassEvaluator.record_deferred_lock_sync(self._project_root, str(res.get('env') or env_name), () if g.get('composer') else g['deferred_lock_sync'], cleared=bool(g.get('composer')))
		return res
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.exec_deploy_lease()`
	# @used-by tests/1–20/15.py::T15::t10
	def lease_action(self, action: str, env_name: str, *, owner: str='', force: bool=False, reason: str='') -> dict[str, Any]:
		env_cfg = self.registry.get(env_name)
		act, kind = (str(action or '').strip().lower(), env_cfg['kind'])
		if 'status' == act:
			r: dict[str, Any] = {'lease': self.leases.status(env_cfg['name'], env_kind=kind), 'valid': True}
		elif 'release' == act:
			r = self.leases.release(env_cfg['name'], owner=owner, env_kind=kind, force=force)
		elif 'clear-quarantine' == act:
			r = self.leases.clear_quarantine(env_cfg['name'], reason=reason, force=force, env_kind=kind)
		else:
			raise ValueError(f'Unknown lease action: {action!r}')
		return r
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.__exec_deploy_stage()`
	# @used-by tests/1–20/15.py::T15::t12
	# @used-by tests/21–40/40.py::T40::t3
	# @used-by tests/21–40/40.py::T40::t6
	def stage_payload(self, files: Mapping[str, bytes], *, delete_paths: Sequence[str]=(), run_id: str | None=None) -> Path:
		rid = str(run_id).strip() if run_id else f"{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8]}"
		target = self._project_root / '\u2c0f/\u227b/\u2659/deploy' / rid
		return PayloadWorkspace.stage_files(target, dict(files), delete_paths=delete_paths)
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by tests/1–20/15.py::T15::t12
	# @used-by tests/1–20/15.py::T15::t16
	# @used-by tests/1–20/15.py::T15::t9
	# @used-by tests/21–40/32.py::T32::t12
	def verify_local(self, *, env_name: str='local', repo_heads: Mapping[str, str], non_git_digests: Mapping[str, str] | None=None, payload_sha256: str='', owner: str | None=None, conversation_id: str='') -> dict[str, Any]:
		env_cfg = self.registry.get(env_name)
		# 2026-12-26 "Harden streaming SSH transport and end-to-end deploy provenance verification": https://github.com/dmitry-ai/harness/issues/977
		raw_hdrs = env_cfg.get('verify_headers') or (env_cfg.get('extra') or {}).get('verify_headers')
		hdrs = raw_hdrs if isinstance(raw_hdrs, Mapping) else None
		ver = self.__verifier.verify(env_cfg.get('verify_urls') or (), asset_urls=env_cfg.get('critical_assets') or (), headers=hdrs)
		receipt = self.receipts.save(env_cfg['name'], repo_heads=repo_heads, non_git_digests=non_git_digests or {}, payload_sha256=payload_sha256, valid=bool(ver['valid']), checks=ver['checks'], conversation_id=conversation_id, owner=owner or '')
		return {'receipt': receipt, 'valid': bool(ver['valid']), 'verification': ver}