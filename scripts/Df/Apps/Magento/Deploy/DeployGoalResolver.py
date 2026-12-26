# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from typing import Any
from Df.Apps.Magento.Common.PhpAstAbiExtractor import PhpAstAbiExtractor
from Df.Apps.Magento.Common.XmlDomClassifier import XmlDomClassifier
from Df.Apps.Magento.Deploy.AffectedThemeSelector import AffectedThemeSelector
from Df.Apps.Magento.Deploy.ComposerBypassEvaluator import ComposerBypassEvaluator
from Df.Apps.Magento.Deploy.DeployGoalVector import DeployGoalVector
# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
class DeployGoalResolver:
	__SETUP_PHP_NAMES = frozenset({'installdata.php', 'installschema.php', 'recurring.php', 'recurringdata.php', 'upgradedata.php', 'upgradeschema.php'})
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`DeployGoalResolver.__scan_files()`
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
	# @used-by :meth:`DeployGoalResolver.__scan_files()`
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
	@staticmethod
	def __as_text(val: Any) -> str | None:
		if None is val:
			r: str | None = None
		elif isinstance(val, bytes):
			r = val.decode('utf-8', errors='replace')
		else:
			r = str(val)
		return r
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
			low = rel.lower()
			old_v, new_v = (s_files.get(rel), uploads.get(rel))
			if low.endswith('.php'):
				opcache = True
				p_di, p_upg = cls.__analyze_php(rel, old_v, new_v, reasons, caches)
				di, upg = (di or p_di, upg or p_upg)
			elif low.endswith('.xml'):
				x_di, x_upg = cls.__analyze_xml(rel, old_v, new_v, reasons, caches)
				di, upg = (di or x_di, upg or x_upg)
			elif low.endswith('.phtml'):
				opcache = True
				caches.update(('block_html', 'full_page'))
		return (di, upg, opcache)
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator._build_execution_plan()`
	# @used-by tests/1–20/15.py::T15::t11
	# @used-by tests/1–20/15.py::T15::t6
	@classmethod
	def resolve(cls, s_before: Mapping[str, Any], uploads: Mapping[str, bytes], deletes: Sequence[str], *, owned_touches: Mapping[str, Mapping[str, Any]] | None=None, hyva_css_hashes: Mapping[str, tuple[str, str]] | None=None) -> DeployGoalVector:
		all_paths = tuple(sorted(set(uploads).union(deletes)))
		root_comp = any((p.lower() in ('composer.json', 'composer.lock') for p in all_paths))
		comp = ComposerBypassEvaluator.evaluate(owned_touches or {}, s_before, root_composer_changed=root_comp)
		reasons, caches = (list(comp['reasons']), set())
		di, upg, opcache = cls.__scan_files(uploads, deletes, s_before.get('files') or {}, reasons, caches)
		topo = s_before.get('topology') if isinstance(s_before.get('topology'), Mapping) else {}
		th = AffectedThemeSelector.select(topo, all_paths, hyva_css_hashes=hyva_css_hashes)
		if th['requires_static']:
			reasons.append('static_content:' + ','.join(th['static_areas']))
		req_comp, req_st = (bool(comp['requires_composer']), bool(th['requires_static']))
		maint = req_comp or upg or di or ('frontend' in th['static_areas'])
		eff_cache = ('all',) if req_comp or upg or di or req_st else tuple(sorted(caches))
		return DeployGoalVector(affected_themes=th['affected_themes'], cache=eff_cache, composer=req_comp, composer_packages=comp['composer_packages'], deferred_lock_sync=comp['deferred_lock_sync'], di=di, dump_autoload=bool(comp['dump_autoload']), hyva_build_themes=th['hyva_build_themes'], maintenance=maint, opcache_reset=opcache or req_comp or di, reasons=tuple(dict.fromkeys(reasons)), static=req_st, static_areas=th['static_areas'], upgrade=upg)