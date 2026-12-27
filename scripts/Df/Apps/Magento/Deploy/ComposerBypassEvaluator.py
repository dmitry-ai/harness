# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any
from Df.Apps.Magento.Common.ComposerModuleLocator import ComposerModuleLocator
# 2026-12-27
# "Enforce complete owned module release filesets in Composer bypass":
# https://github.com/dmitry-ai/harness/issues/1100
from Df.Core.lib.git import df_git_read_text
from Df.Harness.Deploy.PayloadWorkspace import PayloadWorkspace
from agent_tools.storage import locked, replace_bytes
import json
# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
class ComposerBypassEvaluator:
	__META_KEYS = frozenset({'authors', 'description', 'homepage', 'keywords', 'license', 'readme', 'support', 'time', 'version'})
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`ComposerBypassEvaluator.__eval_one()`
	@staticmethod
	def __classmap_needs_dump(uploads: Mapping[str, Any], deletes: Sequence[str], s_before: Mapping[str, Any]) -> bool:
		auth = bool(s_before.get('classmap_authoritative'))
		cmap = {str(p).replace('\\', '/').lstrip('/').lower() for p in (s_before.get('autoload_classmap_files') or ())}
		php_touched = any((str(p).lower().endswith('.php') for p in (*uploads, *deletes)))
		del_in_cmap = any((str(p).replace('\\', '/').lstrip('/').lower() in cmap for p in deletes if str(p).lower().endswith('.php')))
		return (auth and php_touched) or del_in_cmap
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`ComposerBypassEvaluator.evaluate()`
	@classmethod
	def __eval_one(cls, pkg: str, info: Mapping[str, Any], s_before: Mapping[str, Any]) -> dict[str, Any]:
		inst = (s_before.get('installed_packages') or {}).get(pkg)
		loc_cj, rem_cj = (info.get('local_composer_json'), inst.get('composer_json') if isinstance(inst, Mapping) else None)
		ver = str(info.get('released_version') or '').strip()
		ver_ok = None is not ComposerModuleLocator.parse_semver(ver, allow_v=False) and isinstance(loc_cj, Mapping) and ver == str(loc_cj.get('version') or '').strip()
		mods_ok = isinstance(inst, Mapping) and cls.__modules_unchanged(info, inst)
		proj_ok = isinstance(loc_cj, Mapping) and isinstance(rem_cj, Mapping) and cls.executable_projection(loc_cj) == cls.executable_projection(rem_cj)
		# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
		# 2026-12-27
		# "Enforce complete owned module release filesets in Composer bypass":
		# https://github.com/dmitry-ai/harness/issues/1100
		rem_ver = str(inst.get('version') or '').strip().lstrip('v') if isinstance(inst, Mapping) else ''
		fs_ok = cls.__has_complete_release_fileset(pkg, info, rem_ver, ver)
		spec = f'{pkg}:{ver}' if ver else pkg
		if all((mods_ok, proj_ok, ver_ok, fs_ok)):
			dump = cls.__classmap_needs_dump(info.get('uploads') or {}, info.get('deletes') or (), s_before)
			r: dict[str, Any] = {'composer_pkg': '', 'deferred_pkg': spec if ver != rem_ver else '', 'dump_autoload': dump, 'reason': '', 'requires_composer': False}
		else:
			why = cls.__failure_reason(mods_ok, proj_ok, ver_ok)
			r = {'composer_pkg': spec, 'deferred_pkg': '', 'dump_autoload': False, 'reason': f'composer_required:{pkg}:{why}', 'requires_composer': True}
		return r
	# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
	# @used-by :meth:`ComposerBypassEvaluator.__eval_one()`
	@staticmethod
	def __failure_reason(mods_ok: bool, proj_ok: bool, ver_ok: bool) -> str:
		if not mods_ok:
			r = 'package_or_modules_changed'
		elif not proj_ok:
			r = 'composer_manifest_changed'
		else:
			r = 'unreleased_semver' if not ver_ok else 'incomplete_release_fileset'
		return r
	# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
	# @used-by :meth:`ComposerBypassEvaluator.__eval_one()`
	@classmethod
	def __has_complete_release_fileset(cls, pkg: str, info: Mapping[str, Any], rem_ver: str, tgt_ver: str) -> bool:
		# 2026-12-27
		# "Enforce complete owned module release filesets in Composer bypass":
		# https://github.com/dmitry-ai/harness/issues/1100
		raw_req = info.get('release_changed_files')
		req_files = () if None is raw_req else cls.__normalize_release_paths(raw_req)
		if not req_files:
			r = bool(tgt_ver and rem_ver == tgt_ver)
		else:
			staged = {PayloadWorkspace.normalize_rel_path(str(p).strip().replace('\\', '/').lstrip('/')).lower() for p in (*(info.get('uploads') or ()), *(info.get('deletes') or ())) if str(p or '').strip()}
			pfx = f'vendor/{pkg}/'.lower()
			expected = {f.lower() if f.lower().startswith(pfx) else f'{pfx}{f.lower()}' for f in req_files}
			r = expected.issubset(staged)
		return r
	# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
	# @used-by :meth:`ComposerBypassEvaluator.evaluate()`
	@staticmethod
	def __merge_prior_deferred(comp_pkgs: Sequence[str], prior_deferred: Sequence[str]) -> tuple[str, ...]:
		by_pkg: dict[str, str] = {}
		for raw in (*prior_deferred, *comp_pkgs):
			spec = str(raw or '').strip()
			if spec:
				by_pkg[spec.split(':', 1)[0].lower()] = spec
		return tuple((by_pkg[k] for k in sorted(by_pkg)))
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`ComposerBypassEvaluator.__eval_one()`
	@staticmethod
	def __modules_unchanged(info: Mapping[str, Any], inst: Mapping[str, Any]) -> bool:
		loc_mods = {str(m).strip() for m in (info.get('local_modules') or ()) if str(m).strip()}
		rem_mods = {str(m).strip() for m in (inst.get('modules') or ()) if str(m).strip()}
		dels = tuple((str(p).replace('\\', '/').lower() for p in (info.get('deletes') or ())))
		reg_del = any((d.endswith(('/registration.php', '/etc/module.xml')) for d in dels))
		# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
		loc_cj, rem_cj = (info.get('local_composer_json') or {}, inst.get('composer_json') or {})
		pkg_type = str(loc_cj.get('type') or rem_cj.get('type') or '').strip().lower()
		pure_lib = (not loc_mods) and (not rem_mods) and ('magento2-module' != pkg_type)
		return (pure_lib or (bool(rem_mods) and loc_mods == rem_mods)) and (not reg_del)
	# 2026-12-27
	# "Enforce complete owned module release filesets in Composer bypass":
	# https://github.com/dmitry-ai/harness/issues/1100
	# @used-by :meth:`ComposerBypassEvaluator.__has_complete_release_fileset()`
	# @used-by :meth:`ComposerBypassEvaluator.resolve_release_changed_files()`
	@staticmethod
	def __normalize_release_paths(raw_paths: Sequence[str]) -> tuple[str, ...]:
		cleaned: list[str] = []
		for raw in raw_paths:
			trimmed = str(raw or '').strip().replace('\\', '/').lstrip('/')
			if trimmed:
				cleaned.append(PayloadWorkspace.normalize_rel_path(trimmed))
		return tuple(sorted(set(cleaned)))
	# 2026-12-27
	# "Enforce complete owned module release filesets in Composer bypass":
	# https://github.com/dmitry-ai/harness/issues/1100
	# @used-by :meth:`ComposerBypassEvaluator.resolve_release_changed_files()`
	@staticmethod
	def __resolve_git_tag_ref(module_repo: Path, installed_version: str) -> str | None:
		r: str | None = None
		for tag in (installed_version, f'v{installed_version}'):
			ref = f'refs/tags/{tag}'
			if str(df_git_read_text(module_repo, 'rev-parse', '--verify', ref) or '').strip():
				r = ref
				break
		return r
	# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
	# @used-by :meth:`ComposerBypassEvaluator.load_deferred_lock_sync()`
	# @used-by :meth:`ComposerBypassEvaluator.record_deferred_lock_sync()`
	@staticmethod
	def deferred_store_path(project_root: Path | str) -> Path:
		return Path(project_root).resolve() / '\ua616/data/deploy/deferred-lock-sync.json'
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`Df.Apps.Magento.Deploy.DeployGoalResolver.DeployGoalResolver.__eval_composer()`
	# @used-by tests/1–20/15.py::T15::t4
	# @used-by tests/21–40/39.py::T39::t10
	# @used-by tests/21–40/39.py::T39::t12
	# @used-by tests/21–40/39.py::T39::t2
	# @used-by tests/21–40/39.py::T39::t6
	@classmethod
	def evaluate(cls, owned_touches: Mapping[str, Mapping[str, Any]], s_before: Mapping[str, Any], *, root_composer_changed: bool=False, config_php_changed: bool=False, prior_deferred: Sequence[str]=()) -> dict[str, Any]:
		comp_pkgs, def_sync, reasons = ([], [], [])
		# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
		req_comp, dump = (bool(root_composer_changed) or (bool(config_php_changed) and bool(owned_touches)), False)
		if root_composer_changed:
			reasons.append('root_composer_manifest_changed')
		if config_php_changed and owned_touches:
			reasons.append('config_php_module_state_changed')
		for pkg, info in sorted(owned_touches.items()):
			res = cls.__eval_one(str(pkg).strip().lower(), info, s_before)
			req_comp, dump = (req_comp or res['requires_composer'], dump or res['dump_autoload'])
			comp_pkgs.extend((res['composer_pkg'],) if res['composer_pkg'] else ())
			def_sync.extend((res['deferred_pkg'],) if res['deferred_pkg'] else ())
			reasons.extend((res['reason'],) if res['reason'] else ())
		final_pkgs, final_def = (cls.__merge_prior_deferred((*def_sync, *comp_pkgs), prior_deferred), ()) if req_comp else (tuple(comp_pkgs), tuple(def_sync))
		return {'composer_packages': final_pkgs, 'deferred_lock_sync': final_def, 'dump_autoload': dump and (not req_comp), 'reasons': tuple(reasons), 'requires_composer': req_comp}
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`ComposerBypassEvaluator.__eval_one()`
	@classmethod
	def executable_projection(cls, manifest: Mapping[str, Any]) -> dict[str, Any]:
		return {str(k): v for k, v in sorted(manifest.items()) if str(k).strip().lower() not in cls.__META_KEYS}
	# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
	# @used-by :meth:`ComposerBypassEvaluator.record_deferred_lock_sync()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator._build_execution_plan()`
	# @used-by tests/21–40/39.py::T39::t2
	# @used-by tests/21–40/40.py::T40::t3
	# @used-by tests/21–40/40.py::T40::t6
	@classmethod
	def load_deferred_lock_sync(cls, project_root: Path | str) -> dict[str, dict[str, str]]:
		p = cls.deferred_store_path(project_root)
		out: dict[str, dict[str, str]] = {}
		if p.is_file():
			try:
				doc = json.loads(p.read_text(encoding='utf-8-sig'))
				envs = doc.get('environments') if isinstance(doc, Mapping) else {}
				for env, items in (envs.items() if isinstance(envs, Mapping) else ()):
					if isinstance(items, Mapping):
						out[str(env)] = {str(k).lower(): str(v) for k, v in sorted(items.items()) if str(k).strip() and str(v).strip()}
			except (OSError, ValueError):
				out = {}
		return out
	# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.deploy()`
	# @used-by tests/21–40/39.py::T39::t2
	# @used-by tests/21–40/39.py::T39::t6
	# @used-by tests/21–40/40.py::T40::t6
	@classmethod
	def record_deferred_lock_sync(cls, project_root: Path | str, env_name: str, specs: Sequence[str], *, cleared: bool=False) -> dict[str, str]:
		env = str(env_name or '').strip()
		if not env:
			raise ValueError('env_name must be non-empty')
		p = cls.deferred_store_path(project_root)
		p.parent.mkdir(parents=True, exist_ok=True)
		with locked(p.with_suffix('.lock')):
			data = cls.load_deferred_lock_sync(project_root)
			cur = {} if cleared else dict(data.get(env) or {})
			for raw in specs:
				spec = str(raw or '').strip()
				if spec:
					cur[spec.split(':', 1)[0].lower()] = spec
			data[env] = dict(sorted(cur.items()))
			replace_bytes(p, (json.dumps({'environments': dict(sorted(data.items())), 'schema_version': 1}, ensure_ascii=False, indent='\t') + '\n').encode('utf-8'))
		return data[env]
	# 2026-12-27
	# "Enforce complete owned module release filesets in Composer bypass":
	# https://github.com/dmitry-ai/harness/issues/1100
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.__build_owned_touches()`
	# @used-by tests/21–40/39.py::T39::t10
	# @used-by tests/21–40/39.py::T39::t12
	@classmethod
	def resolve_release_changed_files(cls, module_repo: Path, installed_version: str, target_version: str, *, diff_fn: Callable[[Path, str], Sequence[str] | None] | None=None) -> tuple[str, ...] | None:
		rem_v, tgt_v = (str(installed_version or '').strip().lstrip('v'), str(target_version or '').strip().lstrip('v'))
		if (not tgt_v) or rem_v == tgt_v:
			r: tuple[str, ...] | None = ()
		elif None is not diff_fn:
			raw = diff_fn(module_repo, rem_v)
			r = None if None is raw else cls.__normalize_release_paths(raw)
		elif (not rem_v) or (not (module_repo / '.git').exists()):
			r = None
		else:
			base_ref = cls.__resolve_git_tag_ref(module_repo, rem_v)
			out = None if None is base_ref else df_git_read_text(module_repo, '-c', 'core.quotepath=false', 'diff', '--no-renames', '--name-only', '-z', f'{base_ref}..HEAD')
			r = None if None is out else cls.__normalize_release_paths(out.split('\x00'))
		return r