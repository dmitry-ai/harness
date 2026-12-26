# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from typing import Any
from Df.Apps.Magento.Common.ComposerModuleLocator import ComposerModuleLocator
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
		loc_cj = info.get('local_composer_json')
		rem_cj = inst.get('composer_json') if isinstance(inst, Mapping) else None
		ver = str(info.get('released_version') or '').strip()
		ver_ok = None is not ComposerModuleLocator.parse_semver(ver, allow_v=False) and (isinstance(loc_cj, Mapping) and ver == str(loc_cj.get('version') or '').strip())
		mods_ok = isinstance(inst, Mapping) and cls.__modules_unchanged(info, inst)
		proj_ok = isinstance(loc_cj, Mapping) and isinstance(rem_cj, Mapping) and cls.executable_projection(loc_cj) == cls.executable_projection(rem_cj)
		spec = f'{pkg}:{ver}' if ver else pkg
		if mods_ok and proj_ok and ver_ok:
			rem_ver = str(inst.get('version') or '').strip().lstrip('v')
			dump = cls.__classmap_needs_dump(info.get('uploads') or {}, info.get('deletes') or (), s_before)
			r: dict[str, Any] = {'composer_pkg': '', 'deferred_pkg': spec if ver != rem_ver else '', 'dump_autoload': dump, 'reason': '', 'requires_composer': False}
		else:
			why = 'package_or_modules_changed' if not mods_ok else ('composer_manifest_changed' if not proj_ok else 'unreleased_semver')
			r = {'composer_pkg': spec, 'deferred_pkg': '', 'dump_autoload': False, 'reason': f'composer_required:{pkg}:{why}', 'requires_composer': True}
		return r
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`ComposerBypassEvaluator.__eval_one()`
	@staticmethod
	def __modules_unchanged(info: Mapping[str, Any], inst: Mapping[str, Any]) -> bool:
		loc_mods = {str(m).strip() for m in (info.get('local_modules') or ()) if str(m).strip()}
		rem_mods = {str(m).strip() for m in (inst.get('modules') or ()) if str(m).strip()}
		dels = tuple((str(p).replace('\\', '/').lower() for p in (info.get('deletes') or ())))
		reg_del = any((d.endswith(('/registration.php', '/etc/module.xml')) for d in dels))
		return bool(rem_mods) and loc_mods == rem_mods and (not reg_del)
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`Df.Apps.Magento.Deploy.DeployGoalResolver.DeployGoalResolver.resolve()`
	# @used-by tests/1–20/15.py::T15::t4
	@classmethod
	def evaluate(cls, owned_touches: Mapping[str, Mapping[str, Any]], s_before: Mapping[str, Any], *, root_composer_changed: bool=False) -> dict[str, Any]:
		comp_pkgs, def_sync, reasons = ([], [], [])
		req_comp, dump = (bool(root_composer_changed), False)
		if root_composer_changed:
			reasons.append('root_composer_manifest_changed')
		for pkg, info in sorted(owned_touches.items()):
			res = cls.__eval_one(str(pkg).strip().lower(), info, s_before)
			req_comp = req_comp or res['requires_composer']
			dump = dump or res['dump_autoload']
			if res['composer_pkg']:
				comp_pkgs.append(res['composer_pkg'])
			if res['deferred_pkg']:
				def_sync.append(res['deferred_pkg'])
			if res['reason']:
				reasons.append(res['reason'])
		return {'composer_packages': tuple(comp_pkgs), 'deferred_lock_sync': tuple(def_sync), 'dump_autoload': dump and (not req_comp), 'reasons': tuple(reasons), 'requires_composer': req_comp}
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`ComposerBypassEvaluator.__eval_one()`
	@classmethod
	def executable_projection(cls, manifest: Mapping[str, Any]) -> dict[str, Any]:
		return {str(k): v for k, v in sorted(manifest.items()) if str(k).strip().lower() not in cls.__META_KEYS}