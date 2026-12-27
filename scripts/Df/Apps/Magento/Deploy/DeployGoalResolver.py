# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from typing import Any
from Df.Apps.Magento.Common.PhpAstAbiExtractor import PhpAstAbiExtractor
from Df.Apps.Magento.Common.XmlDomClassifier import XmlDomClassifier
from Df.Apps.Magento.Deploy.AffectedThemeSelector import AffectedThemeSelector
from Df.Apps.Magento.Deploy.ComposerBypassEvaluator import ComposerBypassEvaluator
from Df.Apps.Magento.Deploy.DeployGoalVector import DeployGoalVector
# 2026-12-27 "Forbid cross-environment Magento artifact uploads and reckless Composer updates": https://github.com/dmitry-ai/harness/issues/1018
import json
# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
class DeployGoalResolver:
	__SETUP_PHP_NAMES = frozenset({'installdata.php', 'installschema.php', 'recurring.php', 'recurringdata.php', 'upgradedata.php', 'upgradeschema.php'})
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`DeployGoalResolver.__scan_one()`
	@classmethod
	def __analyze_php(cls, rel: str, old_raw: Any, new_raw: Any, reasons: list[str], caches: set[str]) -> tuple[bool, bool]:
		low = rel.replace('\\', '/').lower()
		upg = '/setup/patch/' in f'/{low}' or low.rsplit('/', 1)[-1] in cls.__SETUP_PHP_NAMES
		if upg:
			reasons.append(f'setup_patch_or_script:{rel}')
		di = cls.__php_abi_changed(rel, cls.__as_text(old_raw), cls.__as_text(new_raw), reasons)
		caches.update(('block_html', 'full_page'))
		return (di, upg)
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`DeployGoalResolver.__scan_one()`
	@classmethod
	def __analyze_xml(cls, rel: str, old_raw: Any, new_raw: Any, reasons: list[str], caches: set[str]) -> tuple[bool, bool]:
		res = XmlDomClassifier.analyze_change(rel, cls.__as_text(old_raw), cls.__as_text(new_raw))
		if res['requires_di']:
			reasons.append(f"xml_di:{rel}:{res['kind']}")
		if res['requires_upgrade']:
			reasons.append(f"xml_upgrade:{rel}:{res['kind']}")
		if res['requires_cache_clean']:
			if '/layout/' in f"/{rel.replace('\\', '/').lower()}":
				caches.update(('block_html', 'full_page', 'layout'))
			else:
				caches.update(('config', 'full_page'))
		return (bool(res['requires_di']), bool(res['requires_upgrade']))
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`DeployGoalResolver.__analyze_php()`
	# @used-by :meth:`DeployGoalResolver.__analyze_xml()`
	# @used-by :meth:`DeployGoalResolver.__composer_dep_map()`
	@staticmethod
	def __as_text(val: Any) -> str | None:
		if None is val:
			r: str | None = None
		elif isinstance(val, bytes):
			r = val.decode('utf-8', errors='replace')
		else:
			r = str(val)
		return r
	# 2026-12-27 "Forbid cross-environment Magento artifact uploads and reckless Composer updates": https://github.com/dmitry-ai/harness/issues/1018
	# @used-by :meth:`DeployGoalResolver.__parse_dep_map()`
	@classmethod
	def __composer_dep_map(cls, raw: Any) -> dict[str, str] | None:
		txt = cls.__as_text(raw)
		try:
			doc = json.loads(txt) if txt else None
		except ValueError:
			doc = None
		if not isinstance(doc, Mapping):
			r: dict[str, str] | None = None
		else:
			r = {f'{sec}:{str(k).strip().lower()}': str(v or '').strip() for sec in ('replace', 'require') if isinstance(doc.get(sec), Mapping) for k, v in doc[sec].items() if '/' in str(k or '')}
		return r
	# 2026-12-27 "Forbid cross-environment Magento artifact uploads and reckless Composer updates": https://github.com/dmitry-ai/harness/issues/1018
	# @used-by :meth:`DeployGoalResolver.resolve()`
	@classmethod
	def __diff_root_composer_packages(cls, uploads: Mapping[str, bytes], s_files: Mapping[str, Any], *, is_local: bool=False) -> tuple[str, ...]:
		loc_raw = cls.__find_composer_json(uploads)
		if None is loc_raw:
			r: tuple[str, ...] = ()
		else:
			loc_m = cls.__parse_dep_map(loc_raw, 'LOCAL_COMPOSER_JSON_INVALID: staged composer.json must be a valid JSON object')
			rem_raw = cls.__find_composer_json(s_files)
			if None is rem_raw:
				if loc_m and (not is_local):
					raise ValueError('REMOTE_COMPOSER_JSON_MISSING: cannot diff staged composer.json without remote composer.json')
				r = ()
			else:
				rem_m = cls.__parse_dep_map(rem_raw, 'REMOTE_COMPOSER_JSON_INVALID: remote composer.json is not a valid JSON object')
				r = tuple(sorted({k.split(':', 1)[1] for k in set(loc_m).union(rem_m) if loc_m.get(k) != rem_m.get(k)}))
		return r
	# 2026-12-27 "Forbid cross-environment Magento artifact uploads and reckless Composer updates": https://github.com/dmitry-ai/harness/issues/1018
	# @used-by :meth:`DeployGoalResolver.__diff_root_composer_packages()`
	@staticmethod
	def __find_composer_json(files: Mapping[str, Any]) -> Any:
		return next((v for k, v in files.items() if 'composer.json' == str(k).lower()), None)
	# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
	# @used-by :meth:`DeployGoalResolver.__scan_one()`
	# @used-by :meth:`DeployGoalResolver.resolve()`
	@staticmethod
	def __is_test_path(low: str) -> bool:
		parts = low.replace('\\', '/').lstrip('/').split('/')
		return any((seg in ('test', 'tests') for seg in parts))
	# 2026-12-27 "Forbid cross-environment Magento artifact uploads and reckless Composer updates": https://github.com/dmitry-ai/harness/issues/1018
	# @used-by :meth:`DeployGoalResolver.__diff_root_composer_packages()`
	@classmethod
	def __parse_dep_map(cls, raw: Any, err_msg: str) -> dict[str, str]:
		m = cls.__composer_dep_map(raw)
		if None is m:
			raise ValueError(err_msg)
		return m
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`DeployGoalResolver.__analyze_php()`
	@staticmethod
	def __php_abi_changed(rel: str, old_t: str | None, new_t: str | None, reasons: list[str]) -> bool:
		r = False
		if None is old_t and None is new_t:
			r = True
			reasons.append(f'php_deleted_unknown_abi:{rel}')
		elif None is old_t or None is new_t:
			ex = PhpAstAbiExtractor.extract_abi((new_t if None is not new_t else old_t) or '', rel_path=rel)
			if ex['types'] or ex['parse_incomplete']:
				r = True
				reasons.append(f'php_type_added_or_removed:{rel}')
		elif PhpAstAbiExtractor.diff_abi(old_t, new_t, rel_path=rel)['abi_changed']:
			r = True
			reasons.append(f'php_abi_changed:{rel}')
		return r
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`DeployGoalResolver.resolve()`
	@classmethod
	def __scan_files(cls, uploads: Mapping[str, bytes], deletes: Sequence[str], s_files: Mapping[str, Any], reasons: list[str], caches: set[str]) -> tuple[bool, bool, bool]:
		di, upg, opcache = (False, False, False)
		for rel in sorted(set(uploads).union(deletes)):
			# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
			f_di, f_upg, f_op = cls.__scan_one(rel, s_files.get(rel), uploads.get(rel), reasons, caches)
			di, upg, opcache = (di or f_di, upg or f_upg, opcache or f_op)
		return (di, upg, opcache)
	# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
	# @used-by :meth:`DeployGoalResolver.__scan_files()`
	@classmethod
	def __scan_one(cls, rel: str, old_v: Any, new_v: Any, reasons: list[str], caches: set[str]) -> tuple[bool, bool, bool]:
		low = rel.replace('\\', '/').lstrip('/').lower()
		r = (False, False, False)
		if 'app/etc/config.php' == low:
			reasons.append('app_etc_config_changed')
			caches.update(('config', 'full_page'))
			r = (True, True, True)
		elif not cls.__is_test_path(low):
			if low.endswith('.php'):
				p_di, p_upg = cls.__analyze_php(rel, old_v, new_v, reasons, caches)
				r = (p_di, p_upg, True)
			elif low.endswith('.xml'):
				x_di, x_upg = cls.__analyze_xml(rel, old_v, new_v, reasons, caches)
				r = (x_di, x_upg, False)
			elif low.endswith('.phtml'):
				caches.update(('block_html', 'full_page'))
				r = (False, False, True)
			elif low.endswith('.csv') and '/i18n/' in f'/{low}':
				caches.update(('block_html', 'full_page', 'translate'))
		return r
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator._build_execution_plan()`
	# @used-by tests/1–20/15.py::T15::t11
	# @used-by tests/1–20/15.py::T15::t6
	# @used-by tests/21–40/39.py::T39::t5
	# @used-by tests/21–40/39.py::T39::t8
	# @used-by tests/21–40/40.py::T40::t11
	# @used-by tests/21–40/40.py::T40::t13
	@classmethod
	def resolve(cls, s_before: Mapping[str, Any], uploads: Mapping[str, bytes], deletes: Sequence[str], *, owned_touches: Mapping[str, Mapping[str, Any]] | None=None, hyva_css_hashes: Mapping[str, tuple[str, str]] | None=None, prior_deferred: Sequence[str]=(), i18n_js_impact: Mapping[str, bool] | None=None) -> DeployGoalVector:
		all_paths = tuple(sorted(set(uploads).union(deletes)))
		# 2026-12-27 "Forbid cross-environment Magento artifact uploads and reckless Composer updates": https://github.com/dmitry-ai/harness/issues/1018
		root_comp = any(('composer.json' == p.lower() for p in all_paths))
		cfg_changed = any(('app/etc/config.php' == p.replace('\\', '/').lstrip('/').lower() for p in all_paths))
		eff_def = tuple(dict.fromkeys((*prior_deferred, *cls.__diff_root_composer_packages(uploads, s_before.get('files') or {}, is_local='local' == s_before.get('env_kind')))))
		comp = ComposerBypassEvaluator.evaluate(owned_touches or {}, s_before, root_composer_changed=root_comp, config_php_changed=cfg_changed, prior_deferred=eff_def)
		reasons, caches = (list(comp['reasons']), set())
		di, upg, opcache = cls.__scan_files(uploads, deletes, s_before.get('files') or {}, reasons, caches)
		topo = s_before.get('topology') if isinstance(s_before.get('topology'), Mapping) else {}
		non_test = tuple((p for p in all_paths if not cls.__is_test_path(p.replace('\\', '/').lstrip('/').lower())))
		th = AffectedThemeSelector.select(topo, non_test, hyva_css_hashes=hyva_css_hashes, i18n_js_impact=i18n_js_impact)
		if th['requires_static']:
			reasons.append('static_content:' + ','.join(th['static_areas']))
		req_comp, req_st = (bool(comp['requires_composer']), bool(th['requires_static']))
		maint = req_comp or upg or di or ('frontend' in th['static_areas'])
		eff_cache = ('all',) if req_comp or upg or di or req_st else tuple(sorted(caches))
		return DeployGoalVector(affected_themes=th['affected_themes'], cache=eff_cache, composer=req_comp, composer_packages=comp['composer_packages'], deferred_lock_sync=comp['deferred_lock_sync'], di=di, dump_autoload=bool(comp['dump_autoload']), hyva_build_themes=th['hyva_build_themes'], maintenance=maint, opcache_reset=opcache or req_comp or di, reasons=tuple(dict.fromkeys(reasons)), static=req_st, static_areas=th['static_areas'], upgrade=upg)