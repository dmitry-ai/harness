# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
from Df.Harness.Deploy.EnvironmentRegistry import EnvironmentRegistry
from Df.Harness.Deploy.SshPosixTransport import SshPosixTransport
import base64
import json
# 2026-12-27
# "Add confined remote log pruning to magento-sync":
# https://github.com/dmitry-ai/harness/issues/1116
class MagentoLogPruner:
	ALLOWED_PREFIXES = ('var/log/mage2.pro/', 'var/report/')
	__GLOB_CHARS = frozenset({'*', '?', '[', ']'})
	__PRUNE_PHP = r"""$r=getcwd();$rr=false===$r?false:realpath($r);$cf=isset($argv[2])?realpath($argv[2]):false;if(false===$rr||false===$cf||($rr!==$cf&&0!==strpos($rr,rtrim($cf,"/")."/"))){fwrite(STDERR,"CONFINEMENT_FAILED");exit(2);}if(!isset($argv[1])){fwrite(STDERR,"MISSING_PAYLOAD");exit(2);}$raw=base64_decode($argv[1],true);$list=false===$raw?null:json_decode($raw,true);if(!is_array($list)||array_values($list)!==$list){fwrite(STDERR,"INVALID_PAYLOAD");exit(2);}$pfx=rtrim($rr,"/")."/";$a1=$pfx."var/log/mage2.pro/";$a2=$pfx."var/report/";$del=[];$miss=[];$rej=[];foreach($list as $rel){if(!is_string($rel)||""===$rel||"/"===$rel[0]||false!==strpos($rel,"..")||false!==strpos($rel,"\0")){$rej[]=(string)$rel;continue;}if(0!==strpos($rel,"var/log/mage2.pro/")&&0!==strpos($rel,"var/report/")){$rej[]=$rel;continue;}$cur=rtrim($rr,"/");$sym=false;foreach(explode("/",$rel) as $seg){if(""===$seg||"."===$seg||".."===$seg){$sym=true;break;}$cur.="/".$seg;if(is_link($cur)){$sym=true;break;}}if($sym){$rej[]=$rel;continue;}if(!file_exists($cur)){$miss[]=$rel;continue;}$rp=realpath($cur);if(false===$rp||$rp!==$cur||(0!==strpos($rp,$a1)&&0!==strpos($rp,$a2))||!is_file($rp)){$rej[]=$rel;continue;}if(@unlink($rp)){$del[]=$rel;}else{$rej[]=$rel;}}echo json_encode(["deleted_files"=>$del,"missing_files"=>$miss,"rejected_files"=>$rej]);"""
	# 2026-12-27
	# "Add confined remote log pruning to magento-sync":
	# https://github.com/dmitry-ai/harness/issues/1116
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.exec_sync()`
	# @used-by tests/41–60/46.py::T46::t10
	# @used-by tests/41–60/46.py::T46::t8
	# @used-by tests/41–60/46.py::T46::t9
	def __init__(self, project_root: Path | str, *, registry: EnvironmentRegistry | None=None, transport: SshPosixTransport | None=None) -> None:
		self.__project_root = Path(project_root).resolve()
		self.__registry = registry if None is not registry else EnvironmentRegistry.load(self.__project_root)
		self.__transport = transport if None is not transport else SshPosixTransport(project_root=self.__project_root)
	# 2026-12-27
	# "Add confined remote log pruning to magento-sync":
	# https://github.com/dmitry-ai/harness/issues/1116
	# @used-by tests/41–60/46.py::T46::t10
	# @used-by tests/41–60/46.py::T46::t8
	# @used-by tests/41–60/46.py::T46::t9
	def prune_logs(self, env_name: str, paths: Sequence[str], *, dry_run: bool=False) -> dict[str, Any]:
		env_cfg = self.__registry.get(env_name)
		root_dir = SshPosixTransport.assert_confined(env_cfg['root_dir'], env_cfg['confinement_prefix'])
		planned, errs = self.__validate_paths(root_dir, env_cfg['confinement_prefix'], paths)
		if errs:
			r: dict[str, Any] = {'deleted_files': [], 'dry_run': dry_run, 'env': env_name, 'errors': errs, 'missing_files': [], 'planned_files': [], 'rejected_files': list(paths), 'valid': False}
		elif dry_run:
			r = {'deleted_files': [], 'dry_run': True, 'env': env_name, 'errors': [], 'missing_files': [], 'planned_files': planned, 'rejected_files': [], 'valid': True}
		else:
			paths_b64 = base64.b64encode(json.dumps(planned).encode('utf-8')).decode('ascii')
			conf_q = SshPosixTransport.posix_quote(env_cfg['confinement_prefix'])
			script = f'cd {SshPosixTransport.posix_quote(root_dir)}\nphp -r {SshPosixTransport.posix_quote(self.__PRUNE_PHP)} -- {SshPosixTransport.posix_quote(paths_b64)} {conf_q}\n'
			res = self.__transport.run_script(env_cfg['ssh_target'], script, confinement_prefix=env_cfg['confinement_prefix'], deploy_key=env_cfg['deploy_key'], env_vars=env_cfg['env_vars'], ssh_options=env_cfg['ssh_options'])
			r = self.__parse_remote_output(env_name, planned, res)
		return r
	# 2026-12-27
	# "Add confined remote log pruning to magento-sync":
	# https://github.com/dmitry-ai/harness/issues/1116
	# @used-by :meth:`MagentoLogPruner.prune_logs()`
	@classmethod
	def __parse_remote_output(cls, env_name: str, planned: list[str], res: Mapping[str, Any]) -> dict[str, Any]:
		if not res.get('ok'):
			r: dict[str, Any] = {'deleted_files': [], 'dry_run': False, 'env': env_name, 'errors': [f"PRUNE_SSH_FAILED: {res.get('stderr') or res.get('exit_code')}"], 'missing_files': [], 'planned_files': planned, 'rejected_files': [], 'valid': False}
		else:
			try:
				doc = json.loads(str(res.get('stdout') or ''))
				if not isinstance(doc, Mapping):
					raise ValueError('expected object')
				del_f, miss_f, rej_f = (cls.__read_bucket(doc, k) for k in ('deleted_files', 'missing_files', 'rejected_files'))
				cls.__verify_coverage(planned, (del_f, miss_f, rej_f))
				errs = [f'PRUNE_REMOTE_REJECTED: {p}' for p in rej_f]
				r = {'deleted_files': del_f, 'dry_run': False, 'env': env_name, 'errors': errs, 'missing_files': miss_f, 'planned_files': planned, 'rejected_files': rej_f, 'valid': not errs}
			except ValueError as exc:
				r = {'deleted_files': [], 'dry_run': False, 'env': env_name, 'errors': [f'PRUNE_JSON_INVALID: {exc}'], 'missing_files': [], 'planned_files': planned, 'rejected_files': [], 'valid': False}
		return r
	# 2026-12-27
	# "Add confined remote log pruning to magento-sync":
	# https://github.com/dmitry-ai/harness/issues/1116
	# @used-by :meth:`MagentoLogPruner.__parse_remote_output()`
	@staticmethod
	def __read_bucket(doc: Mapping[str, Any], key: str) -> list[str]:
		val = doc.get(key)
		if not isinstance(val, list) or any((not isinstance(x, str) for x in val)):
			raise ValueError(f'{key} must be a list of strings')
		return list(val)
	# 2026-12-27
	# "Add confined remote log pruning to magento-sync":
	# https://github.com/dmitry-ai/harness/issues/1116
	# @used-by :meth:`MagentoLogPruner.__validate_paths()`
	@classmethod
	def __validate_one(cls, root_dir: str, conf_prefix: str, raw: str) -> tuple[str | None, str | None]:
		txt = str(raw or '').strip()
		if not txt or txt.endswith(('/', '\\')) or any((ch in txt for ch in cls.__GLOB_CHARS)):
			r: tuple[str | None, str | None] = (None, f'PRUNE_PATH_INVALID: {raw!r}')
		else:
			try:
				target = SshPosixTransport.assert_relative_target(root_dir, txt, conf_prefix)
				norm = target[len(root_dir.rstrip('/')) + 1:]
				if not norm.startswith(cls.ALLOWED_PREFIXES):
					r = (None, f'PRUNE_PATH_OUTSIDE_ALLOWLIST: {raw!r} must start with var/log/mage2.pro/ or var/report/')
				else:
					r = (norm, None)
			except ValueError as exc:
				r = (None, f'PRUNE_PATH_UNCONFINED: {exc}')
		return r
	# 2026-12-27
	# "Add confined remote log pruning to magento-sync":
	# https://github.com/dmitry-ai/harness/issues/1116
	# @used-by :meth:`MagentoLogPruner.prune_logs()`
	@classmethod
	def __validate_paths(cls, root_dir: str, conf_prefix: str, paths: Sequence[str]) -> tuple[list[str], list[str]]:
		planned: list[str] = []
		errors: list[str] = []
		if not paths:
			errors.append('PRUNE_PATHS_EMPTY: specify at least one --path under var/log/mage2.pro/ or var/report/')
		else:
			for raw in paths:
				ok_p, err = cls.__validate_one(root_dir, conf_prefix, raw)
				if None is not err:
					errors.append(err)
				elif None is not ok_p:
					planned.append(ok_p)
		return (list(dict.fromkeys(planned)), errors)
	# 2026-12-27
	# "Add confined remote log pruning to magento-sync":
	# https://github.com/dmitry-ai/harness/issues/1116
	# @used-by :meth:`MagentoLogPruner.__parse_remote_output()`
	@staticmethod
	def __verify_coverage(planned: list[str], buckets: tuple[list[str], list[str], list[str]]) -> None:
		combined = buckets[0] + buckets[1] + buckets[2]
		if len(combined) != len(set(combined)) or set(combined) != set(planned):
			raise ValueError('remote buckets do not partition planned paths')