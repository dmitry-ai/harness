# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from typing import Any
import re
# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
_JS_I18N_RE = re.compile(r"""(?:\$t\s*\(\s*|\$\.mage\.__\s*\(\s*|mage\.translate\s*\(\s*|i18n\s*:\s*|translate\s*=\s*['"]\s*)(['"])((?:\\.|(?!\1)[^\\\n])*)\1""")
# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
class AffectedThemeSelector:
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`AffectedThemeSelector.select()`
	@classmethod
	def __classify_path(cls, rel: str, i18n_js_map: Mapping[str, bool]) -> dict[str, Any] | None:
		norm = str(rel or '').replace('\\', '/').lstrip('/')
		parts, low = (norm.split('/'), norm.lower())
		hit = cls.__design_path_hit(parts)
		if None is not hit:
			r: dict[str, Any] | None = hit
		elif low.startswith('lib/web/'):
			r = {'area': 'base', 'non_tailwind': True, 'tailwind': False, 'theme': ''}
		else:
			r = cls.__module_view_hit(low)
		# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
		if None is not r and low.endswith('.csv') and '/i18n/' in f'/{low}' and (False is i18n_js_map.get(low)):
			r = None
		return r
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`AffectedThemeSelector.__classify_path()`
	@classmethod
	def __design_path_hit(cls, parts: Sequence[str]) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if 6 <= len(parts) and ('app', 'design') == (parts[0].lower(), parts[1].lower()) and parts[2].lower() in ('adminhtml', 'frontend'):
			area, theme = (parts[2].lower(), f'{parts[3]}/{parts[4]}')
			sub_parts = [p.lower() for p in parts[5:]]
			is_non_tw, is_tw = cls.__design_sub_flags(sub_parts)
			if is_non_tw or is_tw:
				r = {'area': area, 'non_tailwind': is_non_tw, 'tailwind': is_tw, 'theme': theme}
		return r
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`AffectedThemeSelector.__design_path_hit()`
	@staticmethod
	def __design_sub_flags(sub_parts: Sequence[str]) -> tuple[bool, bool]:
		sub = '/'.join(sub_parts)
		mod_sub = '/'.join(sub_parts[1:]) if 2 <= len(sub_parts) and '_' in sub_parts[0] else ''
		tw_dir = sub.startswith('web/tailwind/') or mod_sub.startswith('web/tailwind/')
		is_tw = tw_dir or sub.endswith('.phtml')
		root_st = sub.startswith('web/') or 'requirejs-config.js' == sub or (sub.startswith('i18n/') and sub.endswith('.csv'))
		# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
		mod_st = bool(mod_sub) and (mod_sub.startswith('web/') or 'requirejs-config.js' == mod_sub or (mod_sub.startswith('i18n/') and mod_sub.endswith('.csv')))
		return ((root_st or mod_st) and (not tw_dir), is_tw)
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`AffectedThemeSelector.select()`
	@staticmethod
	def __eval_theme_need(theme: Mapping[str, Any], hits: Sequence[Mapping[str, Any]], hyva_css_hashes: Mapping[str, tuple[str, str]]) -> tuple[bool, bool, bool]:
		area, code, chain = (str(theme.get('area') or 'frontend'), str(theme.get('code') or ''), tuple((str(c).lower() for c in (theme.get('chain') or ()))))
		matching = [h for h in hits if h['area'] in ('base', area) and (not h['theme'] or h['theme'].lower() in chain)]
		if not matching:
			r = (False, False, False)
		else:
			has_non_tw = any((bool(h['non_tailwind']) for h in matching))
			has_tw = any((bool(h['tailwind']) for h in matching))
			if 'hyva' == str(theme.get('engine') or 'luma') and has_tw:
				pair = hyva_css_hashes.get(code)
				tw_same = None is not pair and bool(pair[0]) and pair[0] == pair[1]
				r = (has_non_tw or (not tw_same), not tw_same, tw_same and (not has_non_tw))
			else:
				r = (has_non_tw, False, False)
		return r
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`AffectedThemeSelector.__classify_path()`
	@staticmethod
	def __module_view_hit(low: str) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		for area in ('frontend', 'adminhtml', 'base'):
			marker = f'/view/{area}/'
			if marker in f'/{low}':
				tail = f'/{low}'.split(marker, 1)[1]
				is_st = tail.startswith('web/') or 'requirejs-config.js' == tail
				if is_st or tail.endswith('.phtml'):
					r = {'area': area, 'non_tailwind': is_st, 'tailwind': tail.endswith('.phtml'), 'theme': ''}
				break
		if None is r and '/i18n/' in f'/{low}' and low.endswith('.csv'):
			r = {'area': 'base', 'non_tailwind': True, 'tailwind': False, 'theme': ''}
		return r
	# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
	# @used-by tests/21–40/39.py::T39::t5
	# @used-by tests/21–40/39.py::T39::t8
	# @used-by tests/21–40/39.py::T39::t9
	@staticmethod
	def classify_i18n_js_impact(changed_phrases: Sequence[str], js_sources: Sequence[str]) -> bool:
		targets = {str(p or '').strip() for p in changed_phrases if str(p or '').strip()}
		found: set[str] = set()
		for src in js_sources:
			found.update((re.sub(r'\\(.)', r'\1', m.group(2)) for m in _JS_I18N_RE.finditer(str(src or ''))))
		return bool(targets.intersection(found))
	# 2026-12-26 "Implement Magento deploy goal resolver and zero-downtime orchestrator": https://github.com/dmitry-ai/harness/issues/963
	# @used-by :meth:`Df.Apps.Magento.Deploy.DeployGoalResolver.DeployGoalResolver.resolve()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.HyvaLocalBuilder.HyvaLocalBuilder.build_changed_themes()`
	# @used-by tests/1–20/15.py::T15::t13
	# @used-by tests/1–20/15.py::T15::t5
	# @used-by tests/21–40/39.py::T39::t5
	@classmethod
	def select(cls, topology: Mapping[str, Any], changed_paths: Sequence[str], *, hyva_css_hashes: Mapping[str, tuple[str, str]] | None=None, i18n_js_impact: Mapping[str, bool] | None=None) -> dict[str, Any]:
		# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
		i18n_map = {str(k).replace('\\', '/').lstrip('/').lower(): bool(v) for k, v in (i18n_js_impact or {}).items()}
		hits = [h for p in changed_paths if None is not (h := cls.__classify_path(p, i18n_map))]
		areas_map = topology.get('areas') if isinstance(topology.get('areas'), Mapping) else {}
		selected, hyva_builds, skipped = ([], [], [])
		css_map = hyva_css_hashes or {}
		for area in ('frontend', 'adminhtml'):
			for theme in areas_map.get(area) or ():
				need_scd, need_hyva, cut = cls.__eval_theme_need(theme, hits, css_map)
				if need_scd:
					selected.append({'area': area, 'code': theme['code'], 'engine': theme.get('engine', 'luma'), 'locales': tuple(theme.get('locales') or ('en_US',))})
				if need_hyva:
					hyva_builds.append(str(theme['code']))
				if cut:
					skipped.append(str(theme['code']))
		st_areas = tuple(sorted({t['area'] for t in selected}))
		return {'affected_themes': tuple(selected), 'hyva_build_themes': tuple(sorted(set(hyva_builds))), 'hyva_cutoff_skipped': tuple(sorted(set(skipped))), 'requires_static': bool(selected), 'static_areas': st_areas}