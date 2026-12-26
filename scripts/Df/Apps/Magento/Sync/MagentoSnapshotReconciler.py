# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
from Df.Apps.Magento.Common.CleanCoreReferenceProvider import CleanCoreReferenceProvider
from Df.Apps.Magento.Common.MagentoProjectConfig import MagentoProjectConfig
from Df.Apps.Magento.Common.WinAdaptationCatalog import WinAdaptationCatalog
from Df.Apps.Magento.Sync.CoreModificationAuditor import CoreModificationAuditor
from Df.Apps.Magento.Sync.GitignoreRegistrySynchronizer import GitignoreRegistrySynchronizer
from Df.Harness.Deploy.EnvironmentRegistry import EnvironmentRegistry
from Df.Harness.Deploy.SshPosixTransport import SshPosixTransport
import base64
import io
import json
import os
import re
import tarfile
_SNAP_NAME_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$')
# 2026-12-26 "Implement Magento clean-core sync subsystem and declarative apps/magento package": https://github.com/dmitry-ai/harness/issues/964
class MagentoSnapshotReconciler:
	__DRIFT_PHP = r"""$r=getcwd();$rr=realpath($r)?:$r;$l=@json_decode(@file_get_contents("$rr/composer.lock"),true)?:[];$c=@json_decode(@file_get_contents("$rr/composer.json"),true)?:[];$pkgs=[];foreach($l["packages"]??[] as $p){$n=strtolower($p["name"]??"");$v=ltrim($p["version"]??"","v");if($n){$pkgs[$n]=$v;}}$cv=$pkgs["magento/product-community-edition"]??$pkgs["magento/product-enterprise-edition"]??$pkgs["magento/magento2-base"]??"";if(!$cv){foreach(["magento/product-community-edition","magento/product-enterprise-edition","magento/magento2-base"] as $k){if(!empty($c["require"][$k])){$cv=ltrim((string)$c["require"][$k],"^~>=< v");break;}}}$bins=[".avif"=>1,".bmp"=>1,".eot"=>1,".gif"=>1,".gz"=>1,".ico"=>1,".jpeg"=>1,".jpg"=>1,".otf"=>1,".pdf"=>1,".png"=>1,".tar"=>1,".ttf"=>1,".webp"=>1,".woff"=>1,".woff2"=>1,".zip"=>1];$hs=[];$pfx=rtrim($rr,"/")."/";foreach(json_decode(base64_decode($argv[1]),true)?:[] as $rel){if(!is_string($rel)||""===$rel||"/"===$rel[0]||false!==strpos($rel,"..")||false!==strpos($rel,"\0")){continue;}$fp="$rr/$rel";if(is_file($fp)&&!is_link($fp)){$rp=realpath($fp);if(false!==$rp&&0===strpos($rp,$pfx)){$raw=@file_get_contents($rp);if(false!==$raw){$ext=strtolower(strrchr($rel,".")?:"");$isb=isset($bins[$ext])||false!==strpos(substr($raw,0,8192),"\0");$norm=$isb?$raw:str_replace(["\r\n","\r"],"\n",$raw);$hs[$rel]=hash("sha256",$norm);}}}}echo json_encode(["core_version"=>$cv,"hashes"=>$hs]);"""
	__TAR_EXCLUDES = ('./.git', './var', './generated', './pub/static', './pub/media', './vendor/bin')
	# 2026-12-26 "Implement Magento clean-core sync subsystem and declarative apps/magento package": https://github.com/dmitry-ai/harness/issues/964
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.exec_sync()`
	# @used-by tests/1–20/16.py::T16::t3
	# @used-by tests/1–20/16.py::T16::t4
	# @used-by tests/1–20/16.py::T16::t7
	# @used-by tests/1–20/16.py::T16::t8
	# @used-by tests/1–20/17.py::T17::t5
	def __init__(self, project_root: Path | str, *, store_root: Path | str | None=None, config: MagentoProjectConfig | None=None, registry: EnvironmentRegistry | None=None, transport: SshPosixTransport | None=None, local_versions_root: Path | str | None=None) -> None:
		self.__project_root = Path(project_root).resolve()
		self.__config = config if None is not config else MagentoProjectConfig.load(self.__project_root)
		self.__registry = registry if None is not registry else EnvironmentRegistry.load(self.__project_root)
		self.__transport = transport if None is not transport else SshPosixTransport(project_root=self.__project_root)
		self.__store, self.__m2v = self.__resolve_roots(store_root, local_versions_root)
	# 2026-12-26 "Implement Magento clean-core sync subsystem and declarative apps/magento package": https://github.com/dmitry-ai/harness/issues/964
	# @used-by :meth:`MagentoSnapshotReconciler.__finalize_pulled()`
	@staticmethod
	def __apply_adaptations(dest: Path, prov: CleanCoreReferenceProvider) -> dict[str, Any]:
		res = WinAdaptationCatalog.apply_to_store(dest, prov)
		applied, missing = (list(res['applied']), [])
		for rel in res['missing']:
			fpath = (dest / rel).resolve()
			if fpath.is_file() and fpath.is_relative_to(dest):
				text = fpath.read_text(encoding='utf-8', errors='replace')
				fpath.write_text(WinAdaptationCatalog.apply_to_text(rel, text), encoding='utf-8', newline='\n')
				applied.append(rel)
			else:
				missing.append(rel)
		return {'applied': sorted(set(applied)), 'missing': sorted(set(missing)), 'store_root': dest.as_posix()}
	# 2026-12-26 "Implement Magento clean-core sync subsystem and declarative apps/magento package": https://github.com/dmitry-ai/harness/issues/964
	# @used-by :meth:`MagentoSnapshotReconciler.pull_snapshot()`
	@classmethod
	def __build_tar_script(cls, root_dir: str) -> str:
		prunes = ' -o '.join((f'-path {SshPosixTransport.posix_quote(p)} -prune' for p in cls.__TAR_EXCLUDES))
		return f'cd {SshPosixTransport.posix_quote(root_dir)}\nfind . {prunes} -o -type f -print0 | tar --null -T - -czf - | base64\n'
	# 2026-12-26 "Implement Magento clean-core sync subsystem and declarative apps/magento package": https://github.com/dmitry-ai/harness/issues/964
	# @used-by :meth:`MagentoSnapshotReconciler.audit_drift()`
	@staticmethod
	def __compare_drift(env_name: str, local_ver: str, local_hashes: Mapping[str, str], remote_doc: Mapping[str, Any]) -> dict[str, Any]:
		rem_ver = str(remote_doc.get('core_version') or '').strip()
		rem_hashes = remote_doc.get('hashes') if isinstance(remote_doc.get('hashes'), Mapping) else {}
		modified, missing = ([], [])
		for rel, l_sha in sorted(local_hashes.items()):
			if rel not in rem_hashes:
				missing.append(rel)
			elif str(rem_hashes[rel]) != l_sha:
				modified.append(rel)
		ver_ok = bool(local_ver and rem_ver and local_ver == rem_ver)
		return {'core_version_match': ver_ok, 'env': env_name, 'errors': [], 'local_core_version': local_ver, 'missing_remote': tuple(missing), 'modified_files': tuple(modified), 'remote_core_version': rem_ver, 'valid': ver_ok and (not modified) and (not missing)}
	# 2026-12-26 "Implement Magento clean-core sync subsystem and declarative apps/magento package": https://github.com/dmitry-ai/harness/issues/964
	# @used-by :meth:`MagentoSnapshotReconciler.__resolve_roots()`
	def __env_local_store(self) -> Path | None:
		return Path(self.__registry.get('local')['root_dir']).resolve() if 'local' in self.__registry.env_names() and self.__registry.get('local').get('root_dir') else None
	# 2026-12-26 "Implement Magento clean-core sync subsystem and declarative apps/magento package": https://github.com/dmitry-ai/harness/issues/964
	# @used-by :meth:`MagentoSnapshotReconciler.__finalize_pulled()`
	@classmethod
	def __extract_tar_b64(cls, raw_b64: str, dest: Path) -> int:
		blob = base64.b64decode(''.join(raw_b64.split()), validate=True)
		dest_res = dest.resolve()
		count = 0
		with tarfile.open(fileobj=io.BytesIO(blob), mode='r:*') as tf:
			planned = cls.__validate_tar_members(tf.getmembers(), dest_res)
			dest_res.mkdir(parents=True, exist_ok=True)
			for m, target in planned:
				if m.isdir():
					target.mkdir(parents=True, exist_ok=True)
				elif m.isfile():
					target.parent.mkdir(parents=True, exist_ok=True)
					src = tf.extractfile(m)
					if None is not src:
						target.write_bytes(src.read())
						count += 1
		return count
	# 2026-12-26 "Implement Magento clean-core sync subsystem and declarative apps/magento package": https://github.com/dmitry-ai/harness/issues/964
	# @used-by :meth:`MagentoSnapshotReconciler.pull_snapshot()`
	def __finalize_pulled(self, env_name: str, dest: Path, raw_b64: str, *, apply_win: bool, reconcile_gi: bool) -> dict[str, Any]:
		try:
			cnt = self.__extract_tar_b64(raw_b64, dest)
		except (OSError, ValueError, tarfile.TarError) as exc:
			r: dict[str, Any] = {'dry_run': False, 'env': env_name, 'errors': [f'PULL_EXTRACT_FAILED: {exc}'], 'target_dir': dest.as_posix(), 'valid': False}
		else:
			prov = CleanCoreReferenceProvider(dest, config=self.__config, local_versions_root=self.__m2v)
			win_res = self.__apply_adaptations(dest, prov) if apply_win else {'applied': [], 'missing': [], 'store_root': dest.as_posix()}
			gi_res = GitignoreRegistrySynchronizer(dest, self.__config, reference_provider=prov).sync(check=False, extra_whitelist=win_res['applied']) if reconcile_gi else None
			r = {'dry_run': False, 'env': env_name, 'errors': [], 'extracted_files': cnt, 'gitignore_sync': gi_res, 'target_dir': dest.as_posix(), 'valid': True, 'win_adaptations': win_res}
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
	# 2026-12-26 "Implement Magento clean-core sync subsystem and declarative apps/magento package": https://github.com/dmitry-ai/harness/issues/964
	# @used-by :meth:`MagentoSnapshotReconciler.pull_snapshot()`
	def __resolve_target_dir(self, target_dir: Path | str | None, snapshot_name: str) -> Path:
		if None is not target_dir:
			r = Path(target_dir).resolve()
		else:
			snap = str(snapshot_name or '').strip()
			if None is _SNAP_NAME_RE.fullmatch(snap):
				raise ValueError(f'Invalid snapshot_name: {snapshot_name!r}')
			r = (self.__store.parent.parent / snap / self.__store.name).resolve()
		return r
	# 2026-12-26 "Implement Magento clean-core sync subsystem and declarative apps/magento package": https://github.com/dmitry-ai/harness/issues/964
	# @used-by :meth:`MagentoSnapshotReconciler.__extract_tar_b64()`
	@staticmethod
	def __validate_tar_members(members: Sequence[tarfile.TarInfo], dest_res: Path) -> list[tuple[tarfile.TarInfo, Path]]:
		planned: list[tuple[tarfile.TarInfo, Path]] = []
		for m in members:
			if m.issym() or m.islnk():
				raise ValueError(f'Unsafe link member in snapshot tar: {m.name!r}')
			clean = m.name.replace('\\', '/')
			while clean.startswith('./'):
				clean = clean[2:]
			if clean and '.' != clean:
				target = (dest_res / clean).resolve()
				if not target.is_relative_to(dest_res):
					raise ValueError(f'Tar member escapes target directory: {m.name!r}')
				planned.append((m, target))
		return planned
	# 2026-12-26 "Implement Magento clean-core sync subsystem and declarative apps/magento package": https://github.com/dmitry-ai/harness/issues/964
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.exec_sync()`
	# @used-by tests/1–20/16.py::T16::t3
	# @used-by tests/1–20/16.py::T16::t7
	def audit_drift(self, env_name: str, *, extra_paths: Sequence[str]=()) -> dict[str, Any]:
		env_cfg = self.__registry.get(env_name)
		root_dir = SshPosixTransport.assert_confined(env_cfg['root_dir'], env_cfg['confinement_prefix'])
		local_ver = CleanCoreReferenceProvider(self.__store, config=self.__config, local_versions_root=self.__m2v).core_version
		local_hashes = self.__local_confined_hashes(root_dir, env_cfg['confinement_prefix'], extra_paths)
		paths_b64 = base64.b64encode(json.dumps(sorted(local_hashes)).encode('utf-8')).decode('ascii')
		script = f'cd {SshPosixTransport.posix_quote(root_dir)}\nphp -r {SshPosixTransport.posix_quote(self.__DRIFT_PHP)} {SshPosixTransport.posix_quote(paths_b64)}\n'
		res = self.__transport.run_script(env_cfg['ssh_target'], script, confinement_prefix=env_cfg['confinement_prefix'], deploy_key=env_cfg['deploy_key'], env_vars=env_cfg['env_vars'], ssh_options=env_cfg['ssh_options'])
		if not res.get('ok'):
			r: dict[str, Any] = {'core_version_match': False, 'env': env_name, 'errors': [f"DRIFT_SSH_FAILED: {res.get('stderr') or res.get('exit_code')}"], 'local_core_version': local_ver, 'missing_remote': (), 'modified_files': (), 'remote_core_version': '', 'valid': False}
		else:
			try:
				doc = json.loads(str(res.get('stdout') or ''))
				r = self.__compare_drift(env_name, local_ver, local_hashes, doc) if isinstance(doc, Mapping) else {'core_version_match': False, 'env': env_name, 'errors': ['DRIFT_JSON_INVALID: expected object'], 'local_core_version': local_ver, 'missing_remote': (), 'modified_files': (), 'remote_core_version': '', 'valid': False}
			except ValueError as exc:
				r = {'core_version_match': False, 'env': env_name, 'errors': [f'DRIFT_JSON_INVALID: {exc}'], 'local_core_version': local_ver, 'missing_remote': (), 'modified_files': (), 'remote_core_version': '', 'valid': False}
		return r
	# 2026-12-26 "Implement Magento clean-core sync subsystem and declarative apps/magento package": https://github.com/dmitry-ai/harness/issues/964
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.exec_sync()`
	# @used-by tests/1–20/16.py::T16::t4
	# @used-by tests/1–20/16.py::T16::t7
	# @used-by tests/1–20/16.py::T16::t8
	def pull_snapshot(self, env_name: str, *, snapshot_name: str='', target_dir: Path | str | None=None, apply_win_adaptations: bool=True, reconcile_gitignore: bool=True, dry_run: bool=False) -> dict[str, Any]:
		env_cfg = self.__registry.get(env_name)
		root_dir = SshPosixTransport.assert_confined(env_cfg['root_dir'], env_cfg['confinement_prefix'])
		dest = self.__resolve_target_dir(target_dir, snapshot_name)
		script = self.__build_tar_script(root_dir)
		if dry_run:
			r: dict[str, Any] = {'dry_run': True, 'env': env_name, 'errors': [], 'remote_script': script, 'target_dir': dest.as_posix(), 'valid': True}
		else:
			res = self.__transport.run_script(env_cfg['ssh_target'], script, confinement_prefix=env_cfg['confinement_prefix'], deploy_key=env_cfg['deploy_key'], env_vars=env_cfg['env_vars'], ssh_options=env_cfg['ssh_options'])
			if not res.get('ok'):
				r = {'dry_run': False, 'env': env_name, 'errors': [f"PULL_SSH_FAILED: {res.get('stderr') or res.get('exit_code')}"], 'target_dir': dest.as_posix(), 'valid': False}
			else:
				r = self.__finalize_pulled(env_name, dest, str(res.get('stdout') or ''), apply_win=apply_win_adaptations, reconcile_gi=reconcile_gitignore)
		return r