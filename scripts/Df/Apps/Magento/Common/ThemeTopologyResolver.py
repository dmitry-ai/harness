# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
import xml.etree.ElementTree as ET
# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
class ThemeTopologyResolver:
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`ThemeTopologyResolver.resolve()`
	@classmethod
	def __active_frontend_locales(cls, store_configs: Sequence[Mapping[str, Any]], by_id: Mapping[int, dict[str, Any]], stores: Sequence[Mapping[str, Any]]) -> dict[str, set[str]]:
		def_tid = cls.__config_val(store_configs, 'design/theme/theme_id', 'default', 0)
		def_loc_cfg = cls.__config_val(store_configs, 'general/locale/code', 'default', 0)
		def_loc = def_loc_cfg or 'en_US'
		if stores:
			out = cls.__locales_from_stores(store_configs, by_id, stores, def_tid, def_loc)
		else:
			out = cls.__locales_from_configs(store_configs, by_id, def_tid, def_loc_cfg, def_loc)
		return out
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`ThemeTopologyResolver.__config_val()`
	# @used-by :meth:`ThemeTopologyResolver.__flag_for_stores()`
	# @used-by :meth:`ThemeTopologyResolver.__locales_from_stores()`
	# @used-by :meth:`ThemeTopologyResolver.__parent_map()`
	# @used-by :meth:`ThemeTopologyResolver.__resolve_code()`
	# @used-by :meth:`ThemeTopologyResolver.__scope_ids()`
	# @used-by :meth:`ThemeTopologyResolver.resolve()`
	@staticmethod
	def __as_int(val: Any) -> int | None:
		s = str(val).strip() if None is not val else ''
		return int(s) if s.isdigit() else None
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`ThemeTopologyResolver.resolve()`
	@staticmethod
	def __build_chain(code: str, parent_by_code: Mapping[str, str | None]) -> tuple[str, ...]:
		chain, seen, cur = ([], set(), code)
		while cur and cur not in seen:
			seen.add(cur)
			chain.append(cur)
			cur = parent_by_code.get(cur) or ''
		return tuple(chain)
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`ThemeTopologyResolver.__active_frontend_locales()`
	# @used-by :meth:`ThemeTopologyResolver.__flag_for_stores()`
	# @used-by :meth:`ThemeTopologyResolver.__locales_from_configs()`
	# @used-by :meth:`ThemeTopologyResolver.__locales_from_stores()`
	@classmethod
	def __config_val(cls, store_configs: Sequence[Mapping[str, Any]], path: str, scope: str, scope_id: int) -> str:
		r = ''
		want_sc = cls.__norm_scope(scope)
		for row in store_configs:
			rid = cls.__as_int(row.get('scope_id'))
			if path == str(row.get('path') or '').strip() and want_sc == cls.__norm_scope(row.get('scope')) and int(scope_id) == (0 if None is rid else rid):
				r = str(row.get('value') or '').strip()
		return r
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`ThemeTopologyResolver.resolve()`
	@staticmethod
	def __detect_engine(area: str, chain: tuple[str, ...], magento_root: Path | None) -> str:
		is_hyva = 'frontend' == area and any((c.lower().startswith('hyva/') for c in chain))
		if not is_hyva and 'frontend' == area and None is not magento_root:
			is_hyva = any(((magento_root / 'app/design/frontend' / c / 'web/tailwind').is_dir() for c in chain))
		return 'hyva' if is_hyva else 'luma'
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`ThemeTopologyResolver.resolve()`
	@classmethod
	def __flag(cls, store_configs: Sequence[Mapping[str, Any]], path: str, *, default: bool=False, stores: Sequence[Mapping[str, Any]]=()) -> bool:
		# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
		if stores:
			r = cls.__flag_for_stores(store_configs, path, stores, default)
		else:
			by_scope: dict[str, list[str]] = {'default': [], 'stores': [], 'websites': []}
			for row in store_configs:
				sc = cls.__norm_scope(row.get('scope'))
				val = str(row.get('value') or '').strip().lower()
				if sc and path == str(row.get('path') or '').strip() and val:
					by_scope[sc].append(val)
			vals = by_scope['stores'] or by_scope['websites'] or by_scope['default']
			r = default if not vals else any((v in ('1', 'true', 'yes') for v in vals))
		return r
	# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
	# @used-by :meth:`ThemeTopologyResolver.__flag()`
	@classmethod
	def __flag_for_stores(cls, store_configs: Sequence[Mapping[str, Any]], path: str, stores: Sequence[Mapping[str, Any]], default: bool) -> bool:
		def_val = cls.__config_val(store_configs, path, 'default', 0).lower()
		flags: list[bool] = []
		for st in stores:
			sid, wid = (cls.__as_int(st.get('store_id')), cls.__as_int(st.get('website_id')))
			if None is not sid and 0 < sid and 0 != cls.__as_int(st.get('is_active', 1)):
				w_val = cls.__config_val(store_configs, path, 'websites', wid).lower() if None is not wid else ''
				eff = cls.__config_val(store_configs, path, 'stores', sid).lower() or w_val or def_val
				flags.append(eff in ('1', 'true', 'yes') if eff else default)
		return any(flags) if flags else (def_val in ('1', 'true', 'yes') if def_val else default)
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`ThemeTopologyResolver.__active_frontend_locales()`
	@classmethod
	def __locales_from_configs(cls, store_configs: Sequence[Mapping[str, Any]], by_id: Mapping[int, dict[str, Any]], def_tid: str, def_loc_cfg: str, def_loc: str) -> dict[str, set[str]]:
		out: dict[str, set[str]] = {}
		for scope in ('stores', 'websites'):
			for sid in cls.__scope_ids(store_configs, scope):
				tid = cls.__config_val(store_configs, 'design/theme/theme_id', scope, sid) or def_tid
				loc = cls.__config_val(store_configs, 'general/locale/code', scope, sid) or def_loc
				out.setdefault(cls.__resolve_code(by_id, tid), set()).add(loc)
		if def_tid or def_loc_cfg or (not out):
			out.setdefault(cls.__resolve_code(by_id, def_tid), set()).add(def_loc)
		return out
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`ThemeTopologyResolver.__active_frontend_locales()`
	@classmethod
	def __locales_from_stores(cls, store_configs: Sequence[Mapping[str, Any]], by_id: Mapping[int, dict[str, Any]], stores: Sequence[Mapping[str, Any]], def_tid: str, def_loc: str) -> dict[str, set[str]]:
		out: dict[str, set[str]] = {}
		for st in stores:
			sid = cls.__as_int(st.get('store_id'))
			wid = cls.__as_int(st.get('website_id'))
			active = cls.__as_int(st.get('is_active', 1))
			if None is not sid and 0 < sid and (None is active or 0 != active):
				w_tid = cls.__config_val(store_configs, 'design/theme/theme_id', 'websites', wid) if None is not wid else ''
				w_loc = cls.__config_val(store_configs, 'general/locale/code', 'websites', wid) if None is not wid else ''
				tid = cls.__config_val(store_configs, 'design/theme/theme_id', 'stores', sid) or w_tid or def_tid
				loc = cls.__config_val(store_configs, 'general/locale/code', 'stores', sid) or w_loc or def_loc
				out.setdefault(cls.__resolve_code(by_id, tid), set()).add(loc)
		if not out:
			out.setdefault(cls.__resolve_code(by_id, def_tid), set()).add(def_loc)
		return out
	# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
	# @used-by :meth:`ThemeTopologyResolver.__config_val()`
	# @used-by :meth:`ThemeTopologyResolver.__flag()`
	# @used-by :meth:`ThemeTopologyResolver.__scope_ids()`
	@staticmethod
	def __norm_scope(raw: Any) -> str:
		sc = str(raw or 'default').strip().lower()
		if sc in ('store', 'stores'):
			r = 'stores'
		elif sc in ('website', 'websites'):
			r = 'websites'
		else:
			r = 'default' if 'default' == sc else ''
		return r
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`ThemeTopologyResolver.__parent_map()`
	@staticmethod
	def __parent_from_xml(xml_text: str) -> str | None:
		r: str | None = None
		if xml_text.strip():
			try:
				root = ET.fromstring(xml_text)
				p_el = root.find('parent')
				val = (p_el.text or '').strip() if None is not p_el else ''
				r = val or None
			except ET.ParseError:
				r = None
		return r
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`ThemeTopologyResolver.resolve()`
	@classmethod
	def __parent_map(cls, by_id: Mapping[int, dict[str, Any]], theme_xml_map: Mapping[str, str], magento_root: Path | None) -> dict[str, str | None]:
		out: dict[str, str | None] = {}
		for row in by_id.values():
			pid = cls.__as_int(row.get('parent_id'))
			parent = by_id[pid]['code'] if None is not pid and pid in by_id else None
			if None is parent:
				xml_txt = theme_xml_map.get(f"{row['area']}:{row['code']}") or theme_xml_map.get(row['code']) or ''
				if not xml_txt and None is not magento_root:
					tx = magento_root / 'app/design' / row['area'] / row['code'] / 'theme.xml'
					xml_txt = tx.read_text(encoding='utf-8', errors='replace') if tx.is_file() else ''
				parent = cls.__parent_from_xml(xml_txt) if xml_txt else None
			out[row['code']] = parent
		return out
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`ThemeTopologyResolver.__locales_from_configs()`
	# @used-by :meth:`ThemeTopologyResolver.__locales_from_stores()`
	@classmethod
	def __resolve_code(cls, by_id: Mapping[int, dict[str, Any]], tid_raw: str) -> str:
		tid = cls.__as_int(tid_raw)
		row = by_id.get(tid) if None is not tid else None
		return row['code'] if None is not row else 'Magento/luma'
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`ThemeTopologyResolver.__locales_from_configs()`
	@classmethod
	def __scope_ids(cls, store_configs: Sequence[Mapping[str, Any]], scope_name: str) -> list[int]:
		ids: set[int] = set()
		want_sc = cls.__norm_scope(scope_name)
		for row in store_configs:
			if want_sc == cls.__norm_scope(row.get('scope')):
				sid = cls.__as_int(row.get('scope_id'))
				if None is not sid:
					ids.add(sid)
		return sorted(ids)
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDbPrivilegePreflight.MagentoDbPrivilegePreflight.parse_preflight_json()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator._capture_preflight()`
	# @used-by tests/101–120/118.py::T118::t12
	# @used-by tests/101–120/118.py::T118::t4
	# @used-by tests/101–120/118.py::T118::t5
	# @used-by tests/101–120/118.py::T118::t6
	# @used-by tests/101–120/118.py::T118::t7
	# @used-by tests/121–140/129.py::T129::t1
	# @used-by tests/121–140/129.py::T129::t2
	# @used-by tests/1–20/14.py::T14::t15
	# @used-by tests/1–20/14.py::T14::t4
	# @used-by tests/1–20/14.py::T14::t9
	# @used-by tests/1–20/15.py::T15::_topology
	# @used-by tests/21–40/30.py::T30::t10
	# @used-by tests/21–40/30.py::T30::t12
	# @used-by tests/21–40/30.py::T30::t13
	# @used-by tests/21–40/30.py::T30::t4
	# @used-by tests/21–40/30.py::T30::t5
	# @used-by tests/21–40/30.py::T30::t6
	# @used-by tests/21–40/30.py::T30::t8
	# @used-by tests/21–40/30.py::T30::t9
	# @used-by tests/21–40/39.py::T39::t11
	# @used-by tests/21–40/39.py::T39::t5
	# @used-by tests/21–40/39.py::T39::t6
	# @used-by tests/21–40/39.py::T39::t8
	# @used-by tests/21–40/40.py::T40::_sync_orch
	# @used-by tests/21–40/40.py::T40::t1
	# @used-by tests/21–40/40.py::T40::t11
	# @used-by tests/21–40/40.py::T40::t13
	# @used-by tests/21–40/40.py::T40::t14
	# @used-by tests/21–40/40.py::T40::t4
	# @used-by tests/21–40/40.py::T40::t7
	# @used-by tests/21–40/40.py::T40::t8
	# @used-by tests/81–100/95.py::T95::t2
	# @used-by tests/81–100/95.py::T95::t3
	# @used-by tests/81–100/95.py::T95::t4
	# @used-by tests/81–100/95.py::T95::t5
	@classmethod
	def resolve(cls, *, theme_rows: Sequence[Mapping[str, Any]]=(), store_configs: Sequence[Mapping[str, Any]]=(), admin_locales: Sequence[str]=(), theme_xml_map: Mapping[str, str] | None=None, magento_root: Path | str | None=None, stores: Sequence[Mapping[str, Any]]=()) -> dict[str, Any]:
		m_root = Path(magento_root).resolve() if None is not magento_root else None
		by_id = {tid: {'area': str(r.get('area') or 'frontend').strip().lower(), 'code': str(r.get('code') or r.get('theme_path') or '').strip(), 'parent_id': r.get('parent_id')} for r in theme_rows if None is not (tid := cls.__as_int(r.get('theme_id')))}
		parents = cls.__parent_map(by_id, theme_xml_map or {}, m_root)
		fe_locs = cls.__active_frontend_locales(store_configs, by_id, stores)
		fe_list = [{'area': 'frontend', 'chain': (ch := cls.__build_chain(code, parents)), 'code': code, 'engine': cls.__detect_engine('frontend', ch, m_root), 'locales': tuple(sorted(locs)), 'parent': parents.get(code)} for code, locs in sorted(fe_locs.items())]
		adm_locs = tuple(sorted({str(x).strip() for x in admin_locales if str(x or '').strip()})) or ('en_US',)
		adm_codes = sorted({r['code'] for r in by_id.values() if 'adminhtml' == r['area'] and r['code']}) or ['Magento/backend']
		adm_list = [{'area': 'adminhtml', 'chain': cls.__build_chain(c, parents), 'code': c, 'engine': 'luma', 'locales': adm_locs, 'parent': parents.get(c)} for c in adm_codes]
		by_key = {f"{t['area']}:{t['code']}": t for t in (*fe_list, *adm_list)}
		return {'areas': {'adminhtml': adm_list, 'frontend': fe_list}, 'css_minified': cls.__flag(store_configs, 'dev/css/minify_files', stores=stores), 'js_minified': cls.__flag(store_configs, 'dev/js/minify_files', stores=stores), 'static_version_signed': cls.__flag(store_configs, 'dev/static/sign', default=True, stores=stores), 'themes_by_key': by_key}