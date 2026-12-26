# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from typing import Any
from Df.Apps.Magento.Common.WinAdaptationCatalog import WinAdaptationCatalog
import hashlib
import json
import xml.etree.ElementTree as ET
# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
class XmlDomClassifier:
	DB_SCHEMA_XML = 'db_schema_xml'
	DI_XML = 'di_xml'
	EXTENSION_ATTRIBUTES_XML = 'extension_attributes_xml'
	MODULE_XML = 'module_xml'
	RUNTIME_XML = 'runtime_xml'
	THEME_XML = 'theme_xml'
	__AREA_DIRS = frozenset({'adminhtml', 'crontab', 'frontend', 'graphql', 'webapi_rest', 'webapi_soap'})
	__ETC_DIRECT = {'db_schema.xml': DB_SCHEMA_XML, 'di.xml': DI_XML, 'extension_attributes.xml': EXTENSION_ATTRIBUTES_XML, 'module.xml': MODULE_XML}
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`XmlDomClassifier.canonical_dom()`
	@classmethod
	def __canon_elem(cls, elem: ET.Element) -> dict[str, Any]:
		children = [cls.__canon_elem(ch) for ch in list(elem)]
		text = (elem.text or '').strip() if not children else ''
		return {'attrib': dict(sorted(((str(k), str(v)) for k, v in elem.attrib.items()))), 'children': children, 'tag': str(elem.tag), 'text': text}
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`XmlDomClassifier.__extract_module_meta()`
	@staticmethod
	def __collect_module_nodes(root: ET.Element) -> tuple[dict[str, str], tuple[str, ...]]:
		mods: dict[str, str] = {}
		for mod in root.findall('module'):
			m_name = str(mod.attrib.get('name') or '').strip()
			if m_name:
				mods[m_name] = str(mod.attrib.get('setup_version') or '').strip()
		seq = sorted({str(el.attrib.get('name') or '').strip() for el in root.findall('.//sequence/module') if str(el.attrib.get('name') or '').strip()})
		return (dict(sorted(mods.items())), tuple(seq))
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`XmlDomClassifier.__module_flags()`
	@classmethod
	def __extract_module_meta(cls, xml_text: str | None) -> tuple[dict[str, str], tuple[str, ...], bool]:
		if None is xml_text or (not xml_text.strip()):
			r: tuple[dict[str, str], tuple[str, ...], bool] = ({}, (), False)
		else:
			try:
				root = ET.fromstring(xml_text)
			except ET.ParseError:
				r = ({}, (), True)
			else:
				mods, seq = cls.__collect_module_nodes(root)
				r = (mods, seq, False)
		return r
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`XmlDomClassifier.analyze_change()`
	@classmethod
	def __module_flags(cls, old_xml: str | None, new_xml: str | None) -> tuple[bool, bool, bool]:
		om, oseq, obad = cls.__extract_module_meta(old_xml)
		nm, nseq, nbad = cls.__extract_module_meta(new_xml)
		bad = obad or nbad
		seq_changed = bad or oseq != nseq
		mod_changed = bad or om != nm or seq_changed
		return (seq_changed, mod_changed, bad)
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`Df.Apps.Magento.Deploy.DeployGoalResolver.DeployGoalResolver.__analyze_xml()`
	# @used-by tests/1–20/14.py::T14::t3
	@classmethod
	def analyze_change(cls, rel_path: str, old_xml: str | None, new_xml: str | None) -> dict[str, Any]:
		rel = WinAdaptationCatalog.normalize_path(rel_path)
		kind = cls.classify_path(rel)
		old_sha, old_bad = cls.canonical_dom(old_xml)
		new_sha, new_bad = cls.canonical_dom(new_xml)
		parse_err = old_bad or new_bad
		changed = parse_err or old_sha != new_sha
		if cls.MODULE_XML == kind:
			req_di, req_up, m_bad = cls.__module_flags(old_xml, new_xml)
			parse_err = parse_err or m_bad
		else:
			req_di = changed and kind in (cls.DI_XML, cls.EXTENSION_ATTRIBUTES_XML)
			req_up = changed and cls.DB_SCHEMA_XML == kind
		return {'dom_changed': changed, 'kind': kind, 'parse_error': parse_err, 'rel_path': rel, 'requires_cache_clean': changed, 'requires_di': req_di, 'requires_upgrade': req_up}
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`XmlDomClassifier.analyze_change()`
	@classmethod
	def canonical_dom(cls, xml_text: str | None) -> tuple[str, bool]:
		if None is xml_text or (not xml_text.strip()):
			r = ('', False)
		else:
			try:
				root = ET.fromstring(xml_text)
			except ET.ParseError:
				r = ('', True)
			else:
				canon = json.dumps(cls.__canon_elem(root), ensure_ascii=False, separators=(',', ':'), sort_keys=True)
				r = (hashlib.sha256(canon.encode('utf-8')).hexdigest(), False)
		return r
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`XmlDomClassifier.analyze_change()`
	@classmethod
	def classify_path(cls, rel_path: str) -> str:
		parts = [p.lower() for p in WinAdaptationCatalog.normalize_path(rel_path).split('/') if p]
		name, parent, grand = (parts[-1] if parts else '', parts[-2] if 2 <= len(parts) else '', parts[-3] if 3 <= len(parts) else '')
		if 'etc' == parent and name in cls.__ETC_DIRECT:
			r = cls.__ETC_DIRECT[name]
		elif 'di.xml' == name and 'etc' == grand and parent in cls.__AREA_DIRS:
			r = cls.DI_XML
		elif 'theme.xml' == name and ('design' in parts or (parts and 'vendor' == parts[0])):
			r = cls.THEME_XML
		else:
			r = cls.RUNTIME_XML
		return r