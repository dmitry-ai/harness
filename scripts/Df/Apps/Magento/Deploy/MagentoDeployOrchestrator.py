# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Mapping, Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, override
from Df.Apps.Magento.Common.ComposerModuleLocator import ComposerModuleLocator
from Df.Apps.Magento.Common.MagentoProjectConfig import MagentoProjectConfig
from Df.Apps.Magento.Common.ThemeTopologyResolver import ThemeTopologyResolver
from Df.Apps.Magento.Deploy.DeployGoalResolver import DeployGoalResolver
from Df.Apps.Magento.Deploy.MagentoDeployPlanBuilder import MagentoDeployPlanBuilder
from Df.Apps.Magento.Deploy.PayloadProvenanceValidator import PayloadProvenanceValidator
from Df.Apps.Magento.Deploy.VendorOverlayRestorer import VendorOverlayRestorer
from Df.Harness.Deploy.AbstractDeployOrchestrator import AbstractDeployOrchestrator
from Df.Harness.Deploy.DeployReceiptStore import DeployReceiptStore
from Df.Harness.Deploy.DualEnvironmentLease import DualEnvironmentLease
from Df.Harness.Deploy.EdgeCachePurger import EdgeCachePurger
from Df.Harness.Deploy.EnvironmentRegistry import EnvironmentRegistry
from Df.Harness.Deploy.PayloadWorkspace import PayloadWorkspace
from Df.Harness.Deploy.SshPosixTransport import SshPosixTransport
from Df.Harness.Deploy.StorefrontVerifier import StorefrontVerifier
import base64
import json
import uuid
import xml.etree.ElementTree as ET
# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
class MagentoDeployOrchestrator(AbstractDeployOrchestrator):
	__PREFLIGHT_PHP = r"""$r=getcwd();$l=@json_decode(@file_get_contents("$r/composer.lock"),true)?:[];$c=@json_decode(@file_get_contents("$r/composer.json"),true)?:[];$pkgs=[];foreach($l["packages"]??[] as $p){$n=strtolower($p["name"]??"");$v=ltrim($p["version"]??"","v");$mods=[];$pd="$r/vendor/$n";if(is_dir($pd)){$it=new RecursiveIteratorIterator(new RecursiveDirectoryIterator($pd,FilesystemIterator::SKIP_DOTS));foreach($it as $fi){if($fi->isFile()&&"module.xml"===$fi->getFilename()&&"etc"===basename($fi->getPath())){$mxml=@file_get_contents($fi->getPathname());if($mxml&&preg_match('/<module\b[^>]*\bname=["\']([^"\']+)["\']/',$mxml,$mm)){$mods[]=$mm[1];}}}}$mods=array_values(array_unique($mods));sort($mods);$pkgs[$n]=["version"=>$v,"composer_json"=>@json_decode(@file_get_contents("$pd/composer.json"),true)?:[],"modules"=>$mods];}$cv=$pkgs["magento/product-community-edition"]["version"]??$pkgs["magento/product-enterprise-edition"]["version"]??$pkgs["magento/magento2-base"]["version"]??"";if(!$cv){foreach(["magento/product-community-edition","magento/product-enterprise-edition","magento/magento2-base"] as $k){if(!empty($c["require"][$k])){$cv=ltrim((string)$c["require"][$k],"^~>=< v");break;}}}$cm=is_file("$r/vendor/composer/autoload_classmap.php")?(array)@include "$r/vendor/composer/autoload_classmap.php":[];$cmf=[];$rp=$r."/";foreach($cm as $fp){if(is_string($fp)&&0===strpos($fp,$rp)){$cmf[]=substr($fp,strlen($rp));}}$fs=[];foreach(json_decode(base64_decode($argv[1]),true)?:[] as $rel){$fp="$r/$rel";if(is_file($fp)){$fs[$rel]=base64_encode(file_get_contents($fp));}}$tr=[];$sc=[];$st=[];$al=[];$dbe="";$env=is_file("$r/app/etc/env.php")?@include "$r/app/etc/env.php":null;$db=is_array($env)?($env["db"]["connection"]["default"]??null):null;if(is_array($db)){try{$pfx=$env["db"]["table_prefix"]??"";$h=trim((string)($db["host"]??"127.0.0.1"));$dn=(string)($db["dbname"]??"");if(!empty($db["unix_socket"])){$dsn="mysql:unix_socket=".$db["unix_socket"].";dbname=".$dn;}elseif(0===strpos($h,"/")){$dsn="mysql:unix_socket=".$h.";dbname=".$dn;}elseif(false!==strrpos($h,":")&&ctype_digit(substr($h,strrpos($h,":")+1))){$dsn="mysql:host=".trim(substr($h,0,strrpos($h,":")),"[]").";port=".substr($h,strrpos($h,":")+1).";dbname=".$dn;}else{$dsn="mysql:host=".$h.";dbname=".$dn;}$pdo=new PDO($dsn,(string)($db["username"]??""),(string)($db["password"]??""),[PDO::ATTR_ERRMODE=>PDO::ERRMODE_EXCEPTION]);$tr=$pdo->query("SELECT theme_id,parent_id,theme_path AS code,area FROM {$pfx}theme")->fetchAll(PDO::FETCH_ASSOC)?:[];$sc=$pdo->query("SELECT scope,scope_id,path,value FROM {$pfx}core_config_data WHERE path IN ('design/theme/theme_id','general/locale/code','dev/js/minify_files','dev/css/minify_files','dev/static/sign')")->fetchAll(PDO::FETCH_ASSOC)?:[];$st=$pdo->query("SELECT store_id,website_id,is_active FROM {$pfx}store")->fetchAll(PDO::FETCH_ASSOC)?:[];$al=$pdo->query("SELECT DISTINCT interface_locale FROM {$pfx}admin_user WHERE is_active=1")->fetchAll(PDO::FETCH_COLUMN)?:[];}catch(\Throwable $e){$dbe=$e->getMessage();}}elseif(is_file("$r/app/etc/env.php")){$dbe="Missing db.connection.default in app/etc/env.php";}echo json_encode(["admin_locales"=>$al,"autoload_classmap_files"=>array_values(array_unique($cmf)),"classmap_authoritative"=>!empty($c["config"]["classmap-authoritative"]),"core_version"=>$cv,"db_error"=>$dbe,"files_b64"=>$fs,"installed_packages"=>$pkgs,"store_configs"=>$sc,"stores"=>$st,"theme_rows"=>$tr]);"""
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.__exec_deploy_run()`
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.__exec_deploy_stage()`
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.exec_deploy_lease()`
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.exec_verify_local()`
	# @used-by tests/1–20/15.py::T15::t10
	# @used-by tests/1–20/15.py::T15::t12
	# @used-by tests/1–20/15.py::T15::t13
	# @used-by tests/1–20/15.py::T15::t14
	# @used-by tests/1–20/15.py::T15::t9
	# @used-by tests/1–20/17.py::T17::t11
	# @used-by tests/1–20/17.py::T17::t13
	# @used-by tests/1–20/17.py::T17::t14
	# @used-by tests/1–20/17.py::T17::t17
	# @used-by tests/1–20/17.py::T17::t4
	# @see :meth:`Df.Harness.Deploy.AbstractDeployOrchestrator.AbstractDeployOrchestrator.__init__()`
	@override
	def __init__(self, project_root: Path | str, *, store_root: Path | str | None=None, config: MagentoProjectConfig | None=None, registry: EnvironmentRegistry | None=None, receipts: DeployReceiptStore | None=None, leases: DualEnvironmentLease | None=None, transport: SshPosixTransport | None=None, verifier: StorefrontVerifier | None=None, purger: EdgeCachePurger | None=None, git_blob_fn: Callable[[Path, str], bytes | None] | None=None, release_spec: Any=None, preflight_fn: Callable[[dict[str, Any], PayloadWorkspace, dict[str, Any]], dict[str, Any]] | None=None) -> None:
		super().__init__(project_root, registry=registry, receipts=receipts, leases=leases, transport=transport, verifier=verifier, purger=purger)
		self.__config = config if None is not config else MagentoProjectConfig.load(self._project_root)
		self.__store = self.__resolve_store_root(store_root)
		self.__git_blob_fn = git_blob_fn
		self.__validator = PayloadProvenanceValidator(self.__store, self.__config, project_root=self._project_root, git_blob_fn=git_blob_fn, release_spec=release_spec)
		self.__preflight_fn = preflight_fn
		self.__verifier = verifier if None is not verifier else StorefrontVerifier()
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`MagentoDeployOrchestrator._build_execution_plan()`
	def __build_owned_touches(self, workspace: PayloadWorkspace, prov: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
		uploads, deletes, out = (workspace.upload_map(), workspace.delete_paths, {})
		for pkg in prov.get('touched_owned') or ():
			pref = f'vendor/{pkg}/'
			mrepo = self.__validator.resolve_owned_repo(pkg)
			cj = ComposerModuleLocator.read_manifest(mrepo) or {}
			rel_ver = str(((prov.get('releases') or {}).get(pkg) or {}).get('version') or cj.get('version') or '').strip()
			out[pkg] = {'deletes': tuple((d for d in deletes if d.lower().startswith(pref))), 'local_composer_json': cj, 'local_modules': self.__read_module_names(mrepo), 'released_version': rel_ver, 'uploads': {k: v for k, v in uploads.items() if k.lower().startswith(pref)}}
		return out
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`MagentoDeployOrchestrator._capture_preflight()`
	def __capture_remote_preflight(self, env_cfg: dict[str, Any], workspace: PayloadWorkspace) -> dict[str, Any]:
		root_dir = SshPosixTransport.assert_confined(env_cfg['root_dir'], env_cfg['confinement_prefix'])
		paths_b64 = base64.b64encode(json.dumps(sorted(set(workspace.upload_paths).union(workspace.delete_paths))).encode('utf-8')).decode('ascii')
		script = f'cd {SshPosixTransport.posix_quote(root_dir)}\nphp -r {SshPosixTransport.posix_quote(self.__PREFLIGHT_PHP)} {SshPosixTransport.posix_quote(paths_b64)}\n'
		res = self.transport.run_script(env_cfg['ssh_target'], script, confinement_prefix=env_cfg['confinement_prefix'], deploy_key=env_cfg['deploy_key'], env_vars=env_cfg['env_vars'], ssh_options=env_cfg['ssh_options'])
		if not res.get('ok'):
			r: dict[str, Any] = {'core_version': '', 'errors': [f"PREFLIGHT_SSH_FAILED: {res.get('stderr') or res.get('exit_code')}"], 'files': {}, 'installed_packages': {}, 'topology': {}}
		else:
			r = self.__parse_preflight_json(str(res.get('stdout') or ''))
		return r
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`MagentoDeployOrchestrator.__capture_remote_preflight()`
	@staticmethod
	def __parse_preflight_json(raw_stdout: str) -> dict[str, Any]:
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
				topo = doc.get('topology') or ThemeTopologyResolver.resolve(theme_rows=doc.get('theme_rows') or (), store_configs=doc.get('store_configs') or (), stores=doc.get('stores') or (), admin_locales=doc.get('admin_locales') or ())
				r = {'autoload_classmap_files': set(doc.get('autoload_classmap_files') or ()), 'classmap_authoritative': bool(doc.get('classmap_authoritative')), 'core_version': str(doc.get('core_version') or ''), 'errors': errs, 'files': files, 'installed_packages': doc.get('installed_packages') or {}, 'topology': topo}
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
	# @used-by :meth:`MagentoDeployOrchestrator._capture_preflight()`
	@staticmethod
	def __save_preflight_rollback(workspace: PayloadWorkspace, run_id: str, s_files: Mapping[str, Any]) -> None:
		for rel in sorted(set(workspace.upload_paths).union(workspace.delete_paths)):
			if rel in s_files and None is not s_files[rel]:
				raw = s_files[rel] if isinstance(s_files[rel], bytes) else str(s_files[rel]).encode('utf-8')
				workspace.save_rollback_blob(run_id, rel, raw, existed=True)
			else:
				workspace.save_rollback_blob(run_id, rel, b'', existed=False)
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`MagentoDeployOrchestrator.deploy()`
	# @see :meth:`Df.Harness.Deploy.AbstractDeployOrchestrator.AbstractDeployOrchestrator._build_execution_plan()`
	@override
	def _build_execution_plan(self, env_cfg: dict[str, Any], workspace: PayloadWorkspace, preflight: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
		if preflight.get('errors'):
			r: dict[str, Any] = {'blocked': True, 'errors': list(preflight['errors']), 'goal': {}, 'maintenance': False, 'script': '', 'strategy': 'BlockedPreflight'}
		else:
			owned = self.__build_owned_touches(workspace, context.get('provenance') or {})
			goal = DeployGoalResolver.resolve(preflight, workspace.upload_map(), workspace.delete_paths, owned_touches=owned)
			if 'local' == env_cfg['kind']:
				r = {'blocked': False, 'goal': goal.to_dict(), 'maintenance': goal.maintenance, 'script': '', 'strategy': 'LocalVerifyPlan'}
			else:
				ov_rels = VendorOverlayRestorer.list_whitelisted_overlays(self.__store, self.__config, extra_uploads=workspace.upload_paths, deletes=workspace.delete_paths) if goal.composer else ()
				ov_bytes = VendorOverlayRestorer.load_overlay_bytes(self.__store, ov_rels, staged_uploads=workspace.upload_map(), git_blob_fn=self.__git_blob_fn) if ov_rels else {}
				r = MagentoDeployPlanBuilder.build(env_cfg, goal, uploads=workspace.upload_map(), deletes=workspace.delete_paths, overlay_bytes=ov_bytes, run_id=context['run_id'], topology=preflight.get('topology') or {})
				r['blocked'] = False
		return r
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`MagentoDeployOrchestrator.deploy()`
	# @see :meth:`Df.Harness.Deploy.AbstractDeployOrchestrator.AbstractDeployOrchestrator._capture_preflight()`
	@override
	def _capture_preflight(self, env_cfg: dict[str, Any], workspace: PayloadWorkspace, context: dict[str, Any]) -> dict[str, Any]:
		if None is not self.__preflight_fn:
			sb = dict(self.__preflight_fn(env_cfg, workspace, context))
		elif 'local' == env_cfg['kind']:
			sb = {'core_version': self.__validator.local_core_version(), 'errors': [], 'files': {}, 'installed_packages': {}, 'topology': ThemeTopologyResolver.resolve()}
		else:
			sb = self.__capture_remote_preflight(env_cfg, workspace)
		errs = list(sb.get('errors') or ())
		if not errs:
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
			extra_op = str((env_cfg.get('extra') or {}).get('opcache_reset_cmd') or '').strip()
			post = [f'cd {SshPosixTransport.posix_quote(root_dir)}', 'php -r \'if (function_exists("opcache_reset")) { opcache_reset(); }\'']
			if extra_op:
				post.append(extra_op)
			post.append('php bin/magento cache:clean')
			script = SshPosixTransport.wrap_flock_script(f'{root_dir}/var/.df_deploy.lock', sw + '\n'.join(post), wait_seconds=int(env_cfg.get('lock_wait_seconds', 900)))
			r = self.transport.run_script(env_cfg['ssh_target'], script, confinement_prefix=env_cfg['confinement_prefix'], deploy_key=env_cfg['deploy_key'], env_vars=env_cfg['env_vars'], unset_vars=('DF_DEVELOPER',), ssh_options=env_cfg['ssh_options'])
		return r
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`MagentoDeployOrchestrator.deploy()`
	# @see :meth:`Df.Harness.Deploy.AbstractDeployOrchestrator.AbstractDeployOrchestrator._validate_payload()`
	@override
	def _validate_payload(self, env_cfg: dict[str, Any], workspace: PayloadWorkspace, context: dict[str, Any]) -> list[str]:
		prov = self.__validator.validate_workspace(workspace, offline='local' == env_cfg['kind'])
		context['provenance'] = prov
		return list(prov['errors'])
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.__exec_deploy_run()`
	# @used-by tests/1–20/15.py::T15::t10
	# @used-by tests/1–20/15.py::T15::t12
	# @used-by tests/1–20/15.py::T15::t13
	# @used-by tests/1–20/15.py::T15::t14
	# @used-by tests/1–20/15.py::T15::t9
	# @uses :meth:`MagentoDeployOrchestrator._build_execution_plan()`
	# @uses :meth:`MagentoDeployOrchestrator._capture_preflight()`
	# @uses :meth:`MagentoDeployOrchestrator._execute_plan()`
	# @uses :meth:`MagentoDeployOrchestrator._rollback()`
	# @uses :meth:`MagentoDeployOrchestrator._validate_payload()`
	# @see :meth:`Df.Harness.Deploy.AbstractDeployOrchestrator.AbstractDeployOrchestrator.deploy()`
	@override
	def deploy(self, env_name: str, *, payload_dir: Path | str, repo_heads: Mapping[str, str], non_git_digests: Mapping[str, str] | None=None, owner: str | None=None, conversation_id: str='', dry_run: bool=False, wait: bool=False, timeout: float=600.0, ttl: float=1800.0, run_id: str | None=None) -> dict[str, Any]:
		res = super().deploy(env_name, payload_dir=payload_dir, repo_heads=repo_heads, non_git_digests=non_git_digests, owner=owner, conversation_id=conversation_id, dry_run=dry_run, wait=wait, timeout=timeout, ttl=ttl, run_id=run_id)
		plan = res.get('plan')
		if isinstance(plan, Mapping) and plan.get('blocked'):
			res = {**res, 'errors': list(plan.get('errors') or ('Blocked preflight',)), 'exit_code': 2, 'valid': False}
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
	def stage_payload(self, files: Mapping[str, bytes], *, delete_paths: Sequence[str]=(), run_id: str | None=None) -> Path:
		rid = str(run_id).strip() if run_id else f"{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8]}"
		target = self._project_root / '\u2c0f/\u227b/\u2659/deploy' / rid
		return PayloadWorkspace.stage_files(target, dict(files), delete_paths=delete_paths)
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.exec_verify_local()`
	# @used-by tests/1–20/15.py::T15::t12
	# @used-by tests/1–20/15.py::T15::t13
	# @used-by tests/1–20/15.py::T15::t9
	def verify_local(self, *, env_name: str='local', repo_heads: Mapping[str, str], non_git_digests: Mapping[str, str] | None=None, payload_sha256: str='', owner: str | None=None, conversation_id: str='') -> dict[str, Any]:
		env_cfg = self.registry.get(env_name)
		ver = self.__verifier.verify(env_cfg.get('verify_urls') or (), asset_urls=env_cfg.get('critical_assets') or ())
		receipt = self.receipts.save(env_cfg['name'], repo_heads=repo_heads, non_git_digests=non_git_digests or {}, payload_sha256=payload_sha256, valid=bool(ver['valid']), checks=ver['checks'], conversation_id=conversation_id, owner=owner or '')
		return {'receipt': receipt, 'valid': bool(ver['valid']), 'verification': ver}