# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
from Df.Apps.Magento.Common.CleanCoreReferenceProvider import CleanCoreReferenceProvider
from Df.Apps.Magento.Common.MagentoProjectConfig import MagentoProjectConfig
from Df.Apps.Magento.Common.WinAdaptationCatalog import WinAdaptationCatalog
# 2026-12-27
# "Separate expected environment config diffs in MagentoSnapshotReconciler.audit_drift":
# https://github.com/dmitry-ai/harness/issues/1130
from Df.Apps.Magento.Deploy.PayloadProvenanceValidator import PayloadProvenanceValidator
from Df.Apps.Magento.Sync.CoreModificationAuditor import CoreModificationAuditor
from Df.Apps.Magento.Sync.GitignoreRegistrySynchronizer import GitignoreRegistrySynchronizer
from Df.Apps.Magento.Sync.SnapshotPolicySpecification import SnapshotPolicySpecification
# 2026-12-29
# "Encapsulate Magento snapshot pull options in frozen SnapshotPullRequest":
# https://github.com/dmitry-ai/harness/issues/1201
from Df.Apps.Magento.Sync.SnapshotPullRequest import SnapshotPullRequest
from Df.Harness.Deploy.EnvironmentRegistry import EnvironmentRegistry
from Df.Harness.Deploy.SshPosixTransport import SshPosixTransport
import base64
import gzip
import json
import os
import shutil
import tarfile
import uuid
# 2026-12-26 "Implement Magento clean-core sync subsystem and declarative apps/magento package": https://github.com/dmitry-ai/harness/issues/964
# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
class MagentoSnapshotReconciler:
	__DELTA_FILTER_PHP = r"""$b=json_decode(gzdecode(base64_decode(trim((string)@file_get_contents($argv[1])))),true)?:[];$bins=[".avif"=>1,".bmp"=>1,".eot"=>1,".gif"=>1,".gz"=>1,".ico"=>1,".jpeg"=>1,".jpg"=>1,".otf"=>1,".pdf"=>1,".png"=>1,".tar"=>1,".ttf"=>1,".webp"=>1,".woff"=>1,".woff2"=>1,".zip"=>1];$in=stream_get_contents(STDIN);foreach(explode("\0",$in) as $p){if(""===$p){continue;}$c=ltrim(preg_replace("#^\./#","",$p),"/");if(0===strpos($c,"vendor/magento/")&&isset($b[$c])&&is_file($p)&&!is_link($p)){$sz=@filesize($p);if(false!==$sz&&(int)$b[$c][0]===(int)$sz){$raw=@file_get_contents($p);if(false!==$raw){$ext=strtolower(strrchr($c,".")?:"");$isb=isset($bins[$ext])||false!==strpos(substr($raw,0,8192),"\0");$norm=$isb?$raw:str_replace(["\r\n","\r"],"\n",$raw);if(substr(hash("sha256",$norm),0,16)===$b[$c][1]){continue;}}}}echo $p."\0";}"""
	__DRIFT_PHP = r"""$r=getcwd();$rr=realpath($r)?:$r;$l=@json_decode(@file_get_contents("$rr/composer.lock"),true)?:[];$c=@json_decode(@file_get_contents("$rr/composer.json"),true)?:[];$pkgs=[];foreach($l["packages"]??[] as $p){$n=strtolower($p["name"]??"");$v=ltrim($p["version"]??"","v");if($n){$pkgs[$n]=$v;}}$cv=$pkgs["magento/product-community-edition"]??$pkgs["magento/product-enterprise-edition"]??$pkgs["magento/magento2-base"]??"";if(!$cv){foreach(["magento/product-community-edition","magento/product-enterprise-edition","magento/magento2-base"] as $k){if(!empty($c["require"][$k])){$cv=ltrim((string)$c["require"][$k],"^~>=< v");break;}}}$bins=[".avif"=>1,".bmp"=>1,".eot"=>1,".gif"=>1,".gz"=>1,".ico"=>1,".jpeg"=>1,".jpg"=>1,".otf"=>1,".pdf"=>1,".png"=>1,".tar"=>1,".ttf"=>1,".webp"=>1,".woff"=>1,".woff2"=>1,".zip"=>1];$hs=[];$pfx=rtrim($rr,"/")."/";foreach(json_decode(base64_decode($argv[1]),true)?:[] as $rel){if(!is_string($rel)||""===$rel||"/"===$rel[0]||false!==strpos($rel,"..")||false!==strpos($rel,"\0")){continue;}$fp="$rr/$rel";if(is_file($fp)&&!is_link($fp)){$rp=realpath($fp);if(false!==$rp&&0===strpos($rp,$pfx)){$raw=@file_get_contents($rp);if(false!==$raw){$ext=strtolower(strrchr($rel,".")?:"");$isb=isset($bins[$ext])||false!==strpos(substr($raw,0,8192),"\0");$norm=$isb?$raw:str_replace(["\r\n","\r"],"\n",$raw);$hs[$rel]=hash("sha256",$norm);}}}}echo json_encode(["core_version"=>$cv,"hashes"=>$hs]);"""
	# 2026-12-27 "Switch magento-sync pull-snapshot to strict in-place reconciliation": https://github.com/dmitry-ai/harness/issues/1000
	__INSPECT_PHP = r"""$r=getcwd();$rr=realpath($r)?:$r;$l=@json_decode(@file_get_contents("$rr/composer.lock"),true)?:[];$c=@json_decode(@file_get_contents("$rr/composer.json"),true)?:[];$pkgs=[];foreach($l["packages"]??[] as $p){$n=strtolower($p["name"]??"");$v=ltrim($p["version"]??"","v");if($n){$pkgs[$n]=$v;}}$cv=$pkgs["magento/product-community-edition"]??$pkgs["magento/product-enterprise-edition"]??$pkgs["magento/magento2-base"]??"";if(!$cv){foreach(["magento/product-community-edition","magento/product-enterprise-edition","magento/magento2-base"] as $k){if(!empty($c["require"][$k])){$cv=ltrim((string)$c["require"][$k],"^~>=< v");break;}}}$top=[];$junk=[];$sec=[];$big=[];$est_f=0;$est_b=0;$max_f=(int)($argv[1]??10485760);$dd=json_decode($argv[2]??"[]",true)?:[".git",".idea","node_modules","bin"];$jsuf=[".sql",".sql.gz",".tar",".tar.gz",".tgz",".zip",".7z",".rar",".bak",".backup",".old",".orig",".log",".dump",".dmp"];foreach(@scandir($rr)?:[] as $e){if("."===$e||".."===$e){continue;}$fp="$rr/$e";$isd=is_dir($fp)&&!is_link($fp);$sz=$isd?0:(int)(@filesize($fp)?:0);$top[]=["name"=>$e,"type"=>$isd?"dir":(is_link($fp)?"link":"file"),"bytes"=>$sz];$el=strtolower($e);if(!$isd){foreach($jsuf as $sf){if(substr($el,-strlen($sf))===$sf){$junk[]=$e;break;}}}}foreach(["app/etc/env.php","auth.json",".env"] as $sp){if(is_file("$rr/$sp")){$sec[]=$sp;}}$rd=@stat($rr);$dev=$rd?$rd["dev"]:null;foreach(["app","bin","lib","phpserver","setup","vendor","pub/errors"] as $ar){$ap="$rr/$ar";if(!is_dir($ap)||is_link($ap)){continue;}$it=new RecursiveIteratorIterator(new RecursiveCallbackFilterIterator(new RecursiveDirectoryIterator($ap,FilesystemIterator::SKIP_DOTS),function($cur)use($dev,$dd){if($cur->isLink()){return false;}$nm=strtolower($cur->getFilename());if($cur->isDir()){if(in_array($nm,$dd,true)){return false;}$st=@stat($cur->getPathname());if(null!==$dev&&$st&&$st["dev"]!==$dev){return false;}}return true;}));foreach($it as $fi){if(!$fi->isFile()){continue;}$est_f++;$sz=(int)$fi->getSize();$est_b+=$sz;if($max_f>0&&$sz>$max_f&&count($big)<50){$big[]=["path"=>ltrim(substr($fi->getPathname(),strlen($rr)),"/"),"bytes"=>$sz];}}}echo json_encode(["core_version"=>$cv,"top_level"=>$top,"junk_hits"=>$junk,"secret_hits"=>$sec,"large_files"=>$big,"estimated_allowlist_files"=>$est_f,"estimated_allowlist_bytes"=>$est_b]);"""
	# 2026-12-26 "Implement Magento clean-core sync subsystem and declarative apps/magento package": https://github.com/dmitry-ai/harness/issues/964
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.exec_sync()`
	# @used-by tests/101–120/104.py::T104::t6
	# @used-by tests/1–20/16.py::T16::t12
	# @used-by tests/1–20/16.py::T16::t13
	# @used-by tests/1–20/16.py::T16::t15
	# @used-by tests/1–20/16.py::T16::t3
	# @used-by tests/1–20/16.py::T16::t4
	# @used-by tests/1–20/16.py::T16::t7
	# @used-by tests/1–20/16.py::T16::t8
	# @used-by tests/1–20/17.py::T17::t5
	# @used-by tests/21–40/38.py::T38::t1
	# @used-by tests/21–40/38.py::T38::t2
	# @used-by tests/21–40/38.py::T38::t4
	# @used-by tests/41–60/46.py::T46::t1
	# @used-by tests/41–60/46.py::T46::t11
	# @used-by tests/41–60/46.py::T46::t12
	# @used-by tests/41–60/46.py::T46::t2
	# @used-by tests/41–60/46.py::T46::t3
	# @used-by tests/41–60/46.py::T46::t4
	# @used-by tests/41–60/46.py::T46::t5
	# @used-by tests/41–60/46.py::T46::t7
	def __init__(self, project_root: Path | str, *, store_root: Path | str | None=None, config: MagentoProjectConfig | None=None, registry: EnvironmentRegistry | None=None, transport: SshPosixTransport | None=None, local_versions_root: Path | str | None=None) -> None:
		self.__project_root = Path(project_root).resolve()
		self.__config = config if None is not config else MagentoProjectConfig.load(self.__project_root)
		self.__registry = registry if None is not registry else EnvironmentRegistry.load(self.__project_root)
		self.__transport = transport if None is not transport else SshPosixTransport(project_root=self.__project_root)
		self.__store, self.__m2v = self.__resolve_roots(store_root, local_versions_root)
	# 2026-12-27 "Switch magento-sync pull-snapshot to strict in-place reconciliation": https://github.com/dmitry-ai/harness/issues/1000
	# 2026-12-29
	# "Encapsulate Magento snapshot pull options in frozen SnapshotPullRequest":
	# https://github.com/dmitry-ai/harness/issues/1201
	# @used-by :meth:`MagentoSnapshotReconciler.pull_snapshot()`
	def __dry_run_summary(self, env_name: str, req: SnapshotPullRequest, pre_script: tuple[Mapping[str, Any], str]) -> dict[str, Any]:
		(pre, remote_script), lv, rv = (pre_script, CleanCoreReferenceProvider.for_project(self.__project_root, self.__store, config=self.__config, local_versions_root=self.__m2v).core_version, str(pre_script[0].get('core_version') or '').strip())
		return {'core_version_match': bool(lv and rv and lv == rv), 'dry_run': True, 'env': env_name, 'errors': [], 'local_core_version': lv, 'mode': req.mode, 'preflight': pre, 'remote_core_version': rv, 'remote_script': remote_script, 'target_dir': self.__store.as_posix(), 'valid': True}
	# 2026-12-26 "Implement Magento clean-core sync subsystem and declarative apps/magento package": https://github.com/dmitry-ai/harness/issues/964
	# @used-by :meth:`MagentoSnapshotReconciler.__resolve_roots()`
	def __env_local_store(self) -> Path | None:
		return Path(self.__registry.get('local')['root_dir']).resolve() if 'local' in self.__registry.env_names() and self.__registry.get('local').get('root_dir') else None
	# 2026-12-26 "Implement Magento clean-core sync subsystem and declarative apps/magento package": https://github.com/dmitry-ai/harness/issues/964
	# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
	# 2026-12-29
	# "Encapsulate Magento snapshot pull options in frozen SnapshotPullRequest":
	# https://github.com/dmitry-ai/harness/issues/1201
	# @used-by :meth:`MagentoSnapshotReconciler.__stream_and_finalize()`
	def __finalize_pulled(self, target: tuple[str, Path, Path, Path | None], policy: SnapshotPolicySpecification, ctx: tuple[SnapshotPullRequest, Mapping[str, Any], str]) -> dict[str, Any]:
		(env_name, dest, archive_path, seed_dist), (req, preflight, eff_mode) = (target, ctx)
		try:
			# 2026-12-27 "Switch magento-sync pull-snapshot to strict in-place reconciliation": https://github.com/dmitry-ai/harness/issues/1000
			# 2026-12-29
			# "Encapsulate Magento snapshot pull options in frozen SnapshotPullRequest":
			# https://github.com/dmitry-ai/harness/issues/1201
			cnt, seeded, kept = self.__extract_tar_archive((archive_path, dest, seed_dist), policy)
			pruned = self.__prune_stale_in_place(dest, policy, kept)
		except (OSError, ValueError, tarfile.TarError) as exc:
			r: dict[str, Any] = {'dry_run': False, 'env': env_name, 'errors': [f'PULL_EXTRACT_FAILED: {exc}'], 'mode': eff_mode, 'preflight': preflight, 'target_dir': dest.as_posix(), 'valid': False}
		else:
			prov = CleanCoreReferenceProvider.for_project(self.__project_root, dest, config=self.__config, local_versions_root=self.__m2v)
			# 2026-12-29
			# "Encapsulate Magento snapshot pull options in frozen SnapshotPullRequest":
			# https://github.com/dmitry-ai/harness/issues/1201
			win_res = self.__apply_adaptations(dest, prov) if req.apply_win_adaptations else {'applied': [], 'missing': [], 'store_root': dest.as_posix()}
			# 2026-12-28
			# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
			# https://github.com/dmitry-ai/harness/issues/1140
			gi_res = GitignoreRegistrySynchronizer(dest, self.__config, reference_provider=prov).sync(check=True, extra_whitelist=win_res['applied']) if req.reconcile_gitignore else None
			errs = list(gi_res.get('errors') or ()) if isinstance(gi_res, Mapping) else []
			r = {'dry_run': False, 'env': env_name, 'errors': errs, 'extracted_files': cnt, 'gitignore_sync': gi_res, 'mode': eff_mode, 'preflight': preflight, 'pruned_files': pruned, 'seeded_files': seeded, 'target_dir': dest.as_posix(), 'valid': not errs, 'win_adaptations': win_res}
		return r
	# 2026-12-26 "Implement Magento clean-core sync subsystem and declarative apps/magento package": https://github.com/dmitry-ai/harness/issues/964
	# @used-by :meth:`MagentoSnapshotReconciler.audit_drift()`
	def __local_confined_hashes(self, root_dir: str, conf_prefix: str, extra_paths: Sequence[str]) -> dict[str, str]:
		raw_rels = [*CoreModificationAuditor.read_gitignore_whitelist(self.__store).values(), *extra_paths]
		out: dict[str, str] = {}
		for raw in sorted(set(raw_rels)):
			rel = WinAdaptationCatalog.normalize_path(raw)
			SshPosixTransport.assert_relative_target(root_dir, rel, conf_prefix)
			fp = self.__store / rel
			if fp.exists() and (not fp.is_symlink()) and fp.is_file() and fp.resolve().is_relative_to(self.__store):
				out[rel] = CoreModificationAuditor.sha256_lf(rel, fp.read_bytes())
		return out
	# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
	# @used-by :meth:`MagentoSnapshotReconciler.__stream_and_finalize()`
	def __prepare_delta(self, mode: str, rem_ver: str) -> tuple[str, Path | None, str]:
		eff_mode, seed_dist, b64 = (mode, None, '')
		if 'delta' == mode:
			prov = CleanCoreReferenceProvider.for_project(self.__project_root, self.__store, config=self.__config, local_versions_root=self.__m2v)
			cand = prov.resolve_dist_dir_for_version(rem_ver)
			if None is not cand and (cand / 'vendor/magento').is_dir():
				b64 = self.__collect_baseline_b64(cand)
				seed_dist = cand if b64 else None
			if None is seed_dist:
				eff_mode = 'full'
		return (eff_mode, seed_dist, b64)
	# 2026-12-26 "Implement Magento clean-core sync subsystem and declarative apps/magento package": https://github.com/dmitry-ai/harness/issues/964
	# @used-by :meth:`MagentoSnapshotReconciler.__init__()`
	def __resolve_roots(self, explicit_store: Path | str | None, explicit_m2v: Path | str | None) -> tuple[Path, Path | None]:
		store = Path(explicit_store).resolve() if None is not explicit_store else self.__env_local_store()
		m2v = Path(explicit_m2v).resolve() if None is not explicit_m2v else None
		v_key = str(self.__config.reference_policy.get('local_versions_root_var') or 'M2_VERSIONS_ROOT').strip()
		if None is store or None is m2v:
			from agent_tools.path_registry import project_paths
			pp = project_paths(self.__project_root)
			store = store if None is not store else Path(pp.paths_str.get('client_code_dir') or pp.var('MAGENTO_CODE_DIR') or str(self.__project_root)).resolve()
			raw_v = str(pp.var(v_key) or os.environ.get(v_key) or '').strip()
			m2v = m2v if None is not m2v else (Path(raw_v).resolve() if raw_v and '${' not in raw_v else None)
		return (store, m2v)
	# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
	# 2026-12-29
	# "Encapsulate Magento snapshot pull options in frozen SnapshotPullRequest":
	# https://github.com/dmitry-ai/harness/issues/1201
	# @used-by :meth:`MagentoSnapshotReconciler.pull_snapshot()`
	def __stream_and_finalize(self, env: tuple[str, Mapping[str, Any]], req: SnapshotPullRequest, state: tuple[SnapshotPolicySpecification, Mapping[str, Any]]) -> dict[str, Any]:
		(env_name, env_cfg), (policy, preflight), dest = (env, state, self.__store)
		eff_mode, seed_dist, b64 = self.__prepare_delta(req.mode, str(preflight.get('core_version') or ''))
		script = self.__build_stream_script(SshPosixTransport.assert_confined(env_cfg['root_dir'], env_cfg['confinement_prefix']), policy, baseline_b64=b64)
		staging = (self.__project_root / '\ua616/data/staging' / f'snap-{uuid.uuid4().hex[:8]}.tar.gz').resolve()
		limit = policy.max_total_bytes if 0 < policy.max_total_bytes else (1 << 40)
		try:
			res = self.__transport.stream_script_to_file(env_cfg['ssh_target'], script, staging, confinement_prefix=env_cfg['confinement_prefix'], deploy_key=env_cfg['deploy_key'], env_vars=env_cfg['env_vars'], ssh_options=env_cfg['ssh_options'], max_bytes=limit)
			if not res.get('ok'):
				r: dict[str, Any] = {'dry_run': False, 'env': env_name, 'errors': [f"PULL_SSH_FAILED: {res.get('error') or res.get('stderr') or res.get('exit_code')}"], 'mode': eff_mode, 'preflight': preflight, 'target_dir': dest.as_posix(), 'valid': False}
			else:
				# 2026-12-29
				# "Encapsulate Magento snapshot pull options in frozen SnapshotPullRequest":
				# https://github.com/dmitry-ai/harness/issues/1201
				r = self.__finalize_pulled((env_name, dest, staging, seed_dist), policy, (req, preflight, eff_mode))
		finally:
			staging.unlink(missing_ok=True)
		return r
	# 2026-12-26 "Implement Magento clean-core sync subsystem and declarative apps/magento package": https://github.com/dmitry-ai/harness/issues/964
	# @used-by tests/1–20/16.py::T16::t3
	# @used-by tests/1–20/16.py::T16::t7
	# @used-by tests/41–60/46.py::T46::t11
	# @used-by tests/41–60/46.py::T46::t12
	def audit_drift(self, env_name: str, *, extra_paths: Sequence[str]=()) -> dict[str, Any]:
		# 2026-12-27
		# "Separate expected environment config diffs in MagentoSnapshotReconciler.audit_drift":
		# https://github.com/dmitry-ai/harness/issues/1130
		env_cfg = self.__registry.get(env_name)
		root_dir, exp_env = (SshPosixTransport.assert_confined(env_cfg['root_dir'], env_cfg['confinement_prefix']), self.__expected_env_drift_set(env_cfg))
		local_ver, local_hashes = (CleanCoreReferenceProvider.for_project(self.__project_root, self.__store, config=self.__config, local_versions_root=self.__m2v).core_version, self.__local_confined_hashes(root_dir, env_cfg['confinement_prefix'], extra_paths))
		script = f"cd {SshPosixTransport.posix_quote(root_dir)}\nphp -r {SshPosixTransport.posix_quote(self.__DRIFT_PHP)} {SshPosixTransport.posix_quote(base64.b64encode(json.dumps(sorted(local_hashes)).encode('utf-8')).decode('ascii'))}\n"
		res = self.__transport.run_script(env_cfg['ssh_target'], script, confinement_prefix=env_cfg['confinement_prefix'], deploy_key=env_cfg['deploy_key'], env_vars=env_cfg['env_vars'], ssh_options=env_cfg['ssh_options'])
		doc, err = (None, f"DRIFT_SSH_FAILED: {res.get('stderr') or res.get('exit_code')}" if not res.get('ok') else '')
		if not err:
			try:
				doc = json.loads(str(res.get('stdout') or ''))
			except ValueError as exc:
				err = f'DRIFT_JSON_INVALID: {exc}'
			err = err or ('' if isinstance(doc, Mapping) else 'DRIFT_JSON_INVALID: expected object')
		return {'core_version_match': False, 'env': env_name, 'env_specific_files': (), 'errors': [err], 'local_core_version': local_ver, 'missing_remote': (), 'modified_files': (), 'remote_core_version': '', 'valid': False} if err else self.__compare_drift((env_name, exp_env), local_ver, local_hashes, doc)
	# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
	# @used-by :meth:`MagentoSnapshotReconciler.pull_snapshot()`
	# @used-by tests/1–20/16.py::T16::t12
	def inspect_remote(self, env_name: str, *, policy: SnapshotPolicySpecification | None=None) -> dict[str, Any]:
		pol = policy if None is not policy else SnapshotPolicySpecification()
		env_cfg = self.__registry.get(env_name)
		root_dir = SshPosixTransport.assert_confined(env_cfg['root_dir'], env_cfg['confinement_prefix'])
		# 2026-12-27 "Switch magento-sync pull-snapshot to strict in-place reconciliation": https://github.com/dmitry-ai/harness/issues/1000
		script = f"cd {SshPosixTransport.posix_quote(root_dir)}\nphp -r {SshPosixTransport.posix_quote(self.__INSPECT_PHP)} {pol.max_file_bytes} {SshPosixTransport.posix_quote(json.dumps(sorted((*pol.DENIED_DIR_SEGMENTS, 'bin'))))}\n"
		res = self.__transport.run_script(env_cfg['ssh_target'], script, confinement_prefix=env_cfg['confinement_prefix'], deploy_key=env_cfg['deploy_key'], env_vars=env_cfg['env_vars'], ssh_options=env_cfg['ssh_options'])
		if not res.get('ok'):
			r: dict[str, Any] = {'anomalies': (), 'blocking_anomalies': (), 'core_version': '', 'env': env_name, 'errors': [f"INSPECT_SSH_FAILED: {res.get('stderr') or res.get('exit_code')}"], 'inventory': {}, 'root_dir': root_dir, 'valid': False, 'warnings': ()}
		else:
			try:
				doc = json.loads(str(res.get('stdout') or ''))
				if not isinstance(doc, Mapping):
					raise ValueError('expected object')
				cls_a = pol.classify_anomalies(doc)
				r = {'anomalies': cls_a['anomalies'], 'blocking_anomalies': cls_a['blocking'], 'core_version': str(doc.get('core_version') or '').strip(), 'env': env_name, 'errors': list(cls_a['blocking']), 'inventory': dict(doc), 'root_dir': root_dir, 'valid': not cls_a['blocking'], 'warnings': cls_a['warnings']}
			except ValueError as exc:
				r = {'anomalies': (), 'blocking_anomalies': (), 'core_version': '', 'env': env_name, 'errors': [f'INSPECT_JSON_INVALID: {exc}'], 'inventory': {}, 'root_dir': root_dir, 'valid': False, 'warnings': ()}
		return r
	# 2026-12-26 "Implement Magento clean-core sync subsystem and declarative apps/magento package": https://github.com/dmitry-ai/harness/issues/964
	# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
	# 2026-12-27 "Switch magento-sync pull-snapshot to strict in-place reconciliation": https://github.com/dmitry-ai/harness/issues/1000
	# 2026-12-29
	# "Encapsulate Magento snapshot pull options in frozen SnapshotPullRequest":
	# https://github.com/dmitry-ai/harness/issues/1201
	# @used-by tests/101–120/104.py::T104::t6
	# @used-by tests/1–20/16.py::T16::t12
	# @used-by tests/1–20/16.py::T16::t13
	# @used-by tests/1–20/16.py::T16::t15
	# @used-by tests/1–20/16.py::T16::t4
	# @used-by tests/1–20/16.py::T16::t7
	# @used-by tests/1–20/16.py::T16::t8
	# @used-by tests/21–40/38.py::T38::t1
	# @used-by tests/21–40/38.py::T38::t2
	# @used-by tests/41–60/46.py::T46::t1
	# @used-by tests/41–60/46.py::T46::t2
	# @used-by tests/41–60/46.py::T46::t3
	# @used-by tests/41–60/46.py::T46::t4
	# @used-by tests/41–60/46.py::T46::t7
	def pull_snapshot(self, env_name: str, request: SnapshotPullRequest | None=None) -> dict[str, Any]:
		req = SnapshotPullRequest() if None is request else request
		if not isinstance(req, SnapshotPullRequest):
			raise TypeError(f'Expected SnapshotPullRequest, got {type(req).__name__}')
		pol, env_cfg = (req.to_policy(), self.__registry.get(env_name))
		root_dir, pre = (SshPosixTransport.assert_confined(env_cfg['root_dir'], env_cfg['confinement_prefix']), self.inspect_remote(env_name, policy=pol))
		pre_errs = self.__preflight_errors(pre, req.allow_anomalies or req.force)
		if pre_errs:
			r: dict[str, Any] = {'dry_run': req.dry_run, 'env': env_name, 'errors': pre_errs, 'mode': req.mode, 'preflight': pre, 'target_dir': self.__store.as_posix(), 'valid': False}
		elif req.dry_run:
			r = self.__dry_run_summary(env_name, req, (pre, self.__build_stream_script(root_dir, pol)))
		else:
			r = self.__stream_and_finalize((env_name, env_cfg), req, (pol, pre))
		return r
	# 2026-12-26 "Implement Magento clean-core sync subsystem and declarative apps/magento package": https://github.com/dmitry-ai/harness/issues/964
	# @used-by :meth:`MagentoSnapshotReconciler.__finalize_pulled()`
	@staticmethod
	def __apply_adaptations(dest: Path, prov: CleanCoreReferenceProvider) -> dict[str, Any]:
		res = WinAdaptationCatalog.apply_to_store(dest, prov)
		applied, missing = (list(res['applied']), [])
		for rel in res['missing']:
			fpath = (dest / rel).resolve()
			if fpath.is_file() and fpath.is_relative_to(dest):
				fpath.write_text(WinAdaptationCatalog.apply_to_text(rel, fpath.read_text(encoding='utf-8', errors='replace')), encoding='utf-8', newline='\n')
				applied.append(rel)
			else:
				missing.append(rel)
		return {'applied': sorted(set(applied)), 'missing': sorted(set(missing)), 'store_root': dest.as_posix()}
	# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
	# @used-by :meth:`MagentoSnapshotReconciler.__stream_and_finalize()`
	# @used-by :meth:`MagentoSnapshotReconciler.pull_snapshot()`
	@classmethod
	def __build_stream_script(cls, root_dir: str, policy: SnapshotPolicySpecification, *, baseline_b64: str='') -> str:
		# 2026-12-27 "Switch magento-sync pull-snapshot to strict in-place reconciliation": https://github.com/dmitry-ai/harness/issues/1000
		roots_q, prunes, excl = (' '.join((SshPosixTransport.posix_quote(p) for p in policy.allowlist_roots())), SnapshotPolicySpecification.build_find_prune_args(SshPosixTransport.posix_quote), SnapshotPolicySpecification.build_find_exclusion_args(SshPosixTransport.posix_quote))
		find_cmd = f'find "${{_R[@]}}" -xdev \\( {prunes} \\) -prune -o -type f {excl} -print0'
		delta_pre = cls.__delta_setup_lines(baseline_b64)
		pipe_mid = f' | php -r {SshPosixTransport.posix_quote(cls.__DELTA_FILTER_PHP)} "$_DF_BASE"' if baseline_b64 else ''
		tar_pre = '_TAR_PRE=(nice -n 19)\nif _io=$(command -v ionice 2>/dev/null) && "$_io" -c 3 true 2>/dev/null; then _TAR_PRE=(nice -n 19 "$_io" -c 3); fi'
		return f'cd {SshPosixTransport.posix_quote(root_dir)}\n{delta_pre}_R=()\nfor _p in {roots_q}; do [ -e "$_p" ] && _R+=("$_p"); done\n[ "${{#_R[@]}}" -gt 0 ] || exit 0\n{tar_pre}\n{find_cmd}{pipe_mid} | "${{_TAR_PRE[@]}}" tar --null -T - -czf -\n'
	# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
	# @used-by :meth:`MagentoSnapshotReconciler.__prepare_delta()`
	@staticmethod
	def __collect_baseline_b64(local_dist: Path) -> str:
		vm = local_dist / 'vendor/magento'
		manifest: dict[str, list[Any]] = {}
		if vm.is_dir():
			for dp, dnames, fnames in os.walk(vm, followlinks=False):
				dnames[:] = sorted((d for d in dnames if '.git' != d.lower() and (not (Path(dp) / d).is_symlink())))
				for fn in sorted(fnames):
					fp = Path(dp) / fn
					if not fp.is_symlink():
						rel = fp.relative_to(local_dist).as_posix()
						raw = fp.read_bytes()
						manifest[rel] = [len(raw), CoreModificationAuditor.sha256_lf(rel, raw)[:16]]
		return base64.b64encode(gzip.compress(json.dumps(manifest, separators=(',', ':')).encode('utf-8'))).decode('ascii') if manifest else ''
	# 2026-12-26 "Implement Magento clean-core sync subsystem and declarative apps/magento package": https://github.com/dmitry-ai/harness/issues/964
	# @used-by :meth:`MagentoSnapshotReconciler.audit_drift()`
	@staticmethod
	def __compare_drift(env_ctx: tuple[str, frozenset[str]], local_ver: str, local_hashes: Mapping[str, str], remote_doc: Mapping[str, Any]) -> dict[str, Any]:
		# 2026-12-27
		# "Separate expected environment config diffs in MagentoSnapshotReconciler.audit_drift":
		# https://github.com/dmitry-ai/harness/issues/1130
		(env_name, exp_env), rem_ver, rem_hashes, modified, missing, env_spec = (env_ctx, str(remote_doc.get('core_version') or '').strip(), remote_doc.get('hashes') if isinstance(remote_doc.get('hashes'), Mapping) else {}, [], [], [])
		for rel, l_sha in sorted(local_hashes.items()):
			if rel not in rem_hashes:
				missing.append(rel)
			elif str(rem_hashes[rel]) != l_sha:
				(env_spec if rel.lower() in exp_env else modified).append(rel)
		ver_ok = bool(local_ver and rem_ver and local_ver == rem_ver)
		return {'core_version_match': ver_ok, 'env': env_name, 'env_specific_files': tuple(env_spec), 'errors': [], 'local_core_version': local_ver, 'missing_remote': tuple(missing), 'modified_files': tuple(modified), 'remote_core_version': rem_ver, 'valid': ver_ok and (not modified) and (not missing)}
	# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
	# @used-by :meth:`MagentoSnapshotReconciler.__build_stream_script()`
	@staticmethod
	def __delta_setup_lines(baseline_b64: str) -> str:
		wrapped = '\n'.join((baseline_b64[i:i + 76] for i in range(0, len(baseline_b64), 76)))
		# 2026-12-27 "Switch magento-sync pull-snapshot to strict in-place reconciliation": https://github.com/dmitry-ai/harness/issues/1000
		return f"_DF_BASE=$(mktemp)\ntrap 'rm -f \"$_DF_BASE\"' EXIT\ncat <<'__DF_BASE_EOF__' > \"$_DF_BASE\"\n{wrapped}\n__DF_BASE_EOF__\n" if baseline_b64 else ''
	# 2026-12-27
	# "Separate expected environment config diffs in MagentoSnapshotReconciler.audit_drift":
	# https://github.com/dmitry-ai/harness/issues/1130
	# @used-by :meth:`MagentoSnapshotReconciler.audit_drift()`
	# @used-by tests/41–60/46.py::T46::t12
	@staticmethod
	def __expected_env_drift_set(env_cfg: Mapping[str, Any]) -> frozenset[str]:
		raw = env_cfg.get('expected_env_drift', (env_cfg.get('extra') if isinstance(env_cfg.get('extra'), Mapping) else {}).get('expected_env_drift'))
		items = () if None is raw else ((raw,) if isinstance(raw, str) else (tuple(raw) if isinstance(raw, (list, tuple, set, frozenset)) else None))
		if None is items or any((not isinstance(p, str) for p in items)):
			raise ValueError(f'Invalid expected_env_drift: {raw!r}')
		return PayloadProvenanceValidator.ENV_SENSITIVE_EXACT | frozenset((n for p in items if (n := WinAdaptationCatalog.normalize_path(p).lower())))
	# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
	# 2026-12-27 "Switch magento-sync pull-snapshot to strict in-place reconciliation": https://github.com/dmitry-ai/harness/issues/1000
	# 2026-12-29
	# "Encapsulate Magento snapshot pull options in frozen SnapshotPullRequest":
	# https://github.com/dmitry-ai/harness/issues/1201
	# @used-by :meth:`MagentoSnapshotReconciler.__finalize_pulled()`
	@classmethod
	def __extract_tar_archive(cls, paths: tuple[Path, Path, Path | None], policy: SnapshotPolicySpecification) -> tuple[int, int, set[str]]:
		(archive_path, dest, seed_dist), dest_res = (paths, paths[1].resolve())
		with tarfile.open(archive_path, mode='r:gz') as tf:
			planned = cls.__validate_tar_members(tf.getmembers(), dest_res, policy)
			dest_res.mkdir(parents=True, exist_ok=True)
			seeded, kept = cls.__seed_delta_baseline(seed_dist, dest_res) if None is not seed_dist else (0, set())
			written, total_b = (0, 0)
			for m, target, clean in planned:
				if m.isdir():
					target.mkdir(parents=True, exist_ok=True)
				elif m.isfile():
					target.parent.mkdir(parents=True, exist_ok=True)
					src = tf.extractfile(m)
					if None is not src:
						# 2026-12-29
						# "Encapsulate Magento snapshot pull options in frozen SnapshotPullRequest":
						# https://github.com/dmitry-ai/harness/issues/1201
						total_b = cls.__write_bounded_member(src, target, policy, (written + 1, total_b))
						kept.add(clean.lower())
						written += 1
		return (written, seeded, kept)
	# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
	# @used-by :meth:`MagentoSnapshotReconciler.__validate_tar_members()`
	@staticmethod
	def __normalize_tar_member_name(raw_name: str) -> str:
		raw = str(raw_name or '').replace('\\', '/')
		if raw.startswith('/') or '\x00' in raw:
			raise ValueError(f'Unsafe tar member path: {raw_name!r}')
		clean = raw
		while clean.startswith('./'):
			clean = clean[2:]
		if '..' in clean.split('/'):
			raise ValueError(f'Tar member escapes target directory: {raw_name!r}')
		return clean
	# 2026-12-27 "Switch magento-sync pull-snapshot to strict in-place reconciliation": https://github.com/dmitry-ai/harness/issues/1000
	# @used-by :meth:`MagentoSnapshotReconciler.pull_snapshot()`
	@staticmethod
	def __preflight_errors(pre: Mapping[str, Any], allow_blk: bool) -> list[str]:
		return list(pre['errors']) if pre['errors'] and (not pre['blocking_anomalies']) else ([f"PREFLIGHT_ANOMALIES_BLOCKED: {', '.join(pre['blocking_anomalies'])}"] if pre['blocking_anomalies'] and (not allow_blk) else [])
	# 2026-12-27 "Switch magento-sync pull-snapshot to strict in-place reconciliation": https://github.com/dmitry-ai/harness/issues/1000
	# @used-by :meth:`MagentoSnapshotReconciler.__finalize_pulled()`
	@classmethod
	def __prune_stale_in_place(cls, dest: Path, policy: SnapshotPolicySpecification, kept_low: set[str]) -> int:
		dest_res = dest.resolve()
		return sum((cls.__prune_subtree_dir(dest_res, sub_p, policy, kept_low) for sub in policy.prune_subtree_roots() if None is not (sub_p := cls.__safe_prune_root(dest_res, sub, policy))))
	# 2026-12-27 "Switch magento-sync pull-snapshot to strict in-place reconciliation": https://github.com/dmitry-ai/harness/issues/1000
	# @used-by :meth:`MagentoSnapshotReconciler.__prune_stale_in_place()`
	@staticmethod
	def __prune_subtree_dir(dest_res: Path, sub_p: Path, policy: SnapshotPolicySpecification, kept_low: set[str]) -> int:
		removed = 0
		for dp, dnames, fnames in os.walk(sub_p, topdown=True, followlinks=False):
			dp_p = Path(dp)
			dnames[:] = sorted((d for d in dnames if d.lower() not in policy.DENIED_DIR_SEGMENTS and (not (dp_p / d).is_symlink()) and (not (dp_p / d / '.git').exists())))
			for fn in sorted(fnames):
				fp = dp_p / fn
				if (not fp.is_symlink()) and (rel := fp.relative_to(dest_res).as_posix()).lower() not in kept_low and policy.is_path_allowed(rel)[0]:
					fp.unlink()
					removed += 1
		return removed
	# 2026-12-27 "Switch magento-sync pull-snapshot to strict in-place reconciliation": https://github.com/dmitry-ai/harness/issues/1000
	# @used-by :meth:`MagentoSnapshotReconciler.__prune_stale_in_place()`
	@staticmethod
	def __safe_prune_root(dest_res: Path, sub: str, policy: SnapshotPolicySpecification) -> Path | None:
		cur, segs = (dest_res, [s for s in WinAdaptationCatalog.normalize_path(sub).split('/') if s])
		for seg in segs:
			cur = cur / seg
			if any((seg in ('.', '..'), seg.lower() in policy.DENIED_DIR_SEGMENTS, cur.is_symlink(), not cur.is_dir(), (cur / '.git').exists())):
				cur = dest_res
				break
		return cur if cur != dest_res and cur.resolve().is_relative_to(dest_res) else None
	# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
	# 2026-12-27 "Switch magento-sync pull-snapshot to strict in-place reconciliation": https://github.com/dmitry-ai/harness/issues/1000
	# @used-by :meth:`MagentoSnapshotReconciler.__extract_tar_archive()`
	@staticmethod
	def __seed_delta_baseline(local_dist: Path, dest_res: Path) -> tuple[int, set[str]]:
		vm, count, kept = (local_dist / 'vendor/magento', 0, set())
		if vm.is_dir():
			for dp, dnames, fnames in os.walk(vm, followlinks=False):
				dnames[:] = sorted((d for d in dnames if '.git' != d.lower() and (not (Path(dp) / d).is_symlink())))
				for fn in sorted(fnames):
					src_p = Path(dp) / fn
					if not src_p.is_symlink():
						rel_p = src_p.relative_to(local_dist)
						tgt = (dest_res / rel_p).resolve()
						if tgt.is_relative_to(dest_res) and '.git' not in {p.lower() for p in tgt.relative_to(dest_res).parts}:
							tgt.parent.mkdir(parents=True, exist_ok=True)
							shutil.copy2(src_p, tgt)
							kept.add(rel_p.as_posix().lower())
							count += 1
		return (count, kept)
	# 2026-12-26 "Implement Magento clean-core sync subsystem and declarative apps/magento package": https://github.com/dmitry-ai/harness/issues/964
	# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
	# 2026-12-27 "Switch magento-sync pull-snapshot to strict in-place reconciliation": https://github.com/dmitry-ai/harness/issues/1000
	# @used-by :meth:`MagentoSnapshotReconciler.__extract_tar_archive()`
	@classmethod
	def __validate_tar_members(cls, members: Sequence[tarfile.TarInfo], dest_res: Path, policy: SnapshotPolicySpecification) -> list[tuple[tarfile.TarInfo, Path, str]]:
		planned, total_f, total_b = ([], 0, 0)
		for m in members:
			if m.issym() or m.islnk():
				raise ValueError(f'Unsafe link member in snapshot tar: {m.name!r}')
			clean = cls.__normalize_tar_member_name(m.name)
			if clean and '.' != clean:
				target = (dest_res / clean).resolve()
				if not target.is_relative_to(dest_res):
					raise ValueError(f'Tar member escapes target directory: {m.name!r}')
				if m.isfile():
					total_f, total_b = (total_f + 1, total_b + max(0, int(m.size)))
					if None is not (err := policy.validate_member(clean, max(0, int(m.size)), total_files=total_f, total_bytes=total_b)):
						raise ValueError(err)
				planned.append((m, target, clean))
		return planned
	# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
	# 2026-12-29
	# "Encapsulate Magento snapshot pull options in frozen SnapshotPullRequest":
	# https://github.com/dmitry-ai/harness/issues/1201
	# @used-by :meth:`MagentoSnapshotReconciler.__extract_tar_archive()`
	@staticmethod
	def __write_bounded_member(src: Any, target: Path, policy: SnapshotPolicySpecification, totals: tuple[int, int]) -> int:
		cur_file, (total_files, cur_total) = (0, totals)
		with target.open('wb') as out:
			while chunk := src.read(65536):
				cur_file, cur_total = (cur_file + len(chunk), cur_total + len(chunk))
				if None is not (err := policy.check_budget(member_size=cur_file, total_files=total_files, total_bytes=cur_total)):
					raise ValueError(err)
				out.write(chunk)
		return cur_total