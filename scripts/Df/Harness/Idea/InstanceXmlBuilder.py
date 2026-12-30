# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.Idea.IdeaModels import IdeaModels
import xml.etree.ElementTree as ET
# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
class InstanceXmlBuilder:
	__OBSOLETE_EXCLUDES = frozenset({'.git', '\ua616/data'})
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`InstanceXmlBuilder.render_module_iml()`
	# @used-by :meth:`InstanceXmlBuilder.render_root_iml()`
	@staticmethod
	def __build_iml_xml(base_url: str, excludes: list[str], sources: list[dict[str, str]]) -> str:
		mod = ET.Element('module', {'type': 'JAVA_MODULE', 'version': '4'})
		nmr = ET.SubElement(mod, 'component', {'name': 'NewModuleRootManager', 'inherit-compiler-output': 'true'})
		ET.SubElement(nmr, 'exclude-output')
		content = ET.SubElement(nmr, 'content', {'url': base_url})
		for ex_url in excludes:
			ET.SubElement(content, 'excludeFolder', {'url': ex_url})
		for src_attrib in sources:
			ET.SubElement(content, 'sourceFolder', dict(src_attrib))
		for pat in IdeaModels.EXCLUDE_PATTERNS:
			ET.SubElement(content, 'excludePattern', {'pattern': pat})
		ET.SubElement(nmr, 'orderEntry', {'type': 'inheritedJdk'})
		ET.SubElement(nmr, 'orderEntry', {'type': 'sourceFolder', 'forTests': 'false'})
		return InstanceXmlBuilder.__serialize(mod)
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`InstanceXmlBuilder.render_module_iml()`
	# @used-by :meth:`InstanceXmlBuilder.render_root_iml()`
	@staticmethod
	def __preserved_entries(existing_iml: Path | None, base_url: str, skip_ex: set[str], skip_src: set[str]) -> tuple[list[str], list[dict[str, str]]]:
		extra_ex: list[str] = []
		extra_src: list[dict[str, str]] = []
		seen_src = set(skip_src)
		root_el = InstanceXmlBuilder.__try_parse(existing_iml)
		if None is not root_el:
			obsolete = {f'{base_url}/{item}' for item in InstanceXmlBuilder.__OBSOLETE_EXCLUDES}
			for el in root_el.findall('.//excludeFolder'):
				u = el.attrib.get('url', '')
				if u and u.startswith(base_url) and u not in skip_ex and u not in obsolete and u not in extra_ex:
					extra_ex.append(u)
			for sf in root_el.findall('.//sourceFolder'):
				u = sf.attrib.get('url', '')
				# 2026-12-31
				# "Drop excluded directories from preserved IDEA sourceFolder entries":
				# https://github.com/dmitry-ai/harness/issues/1447
				if u and u.startswith(base_url) and u not in seen_src and u not in skip_ex:
					seen_src.add(u)
					extra_src.append(dict(sf.attrib))
		return (extra_ex, extra_src)
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`InstanceXmlBuilder.__build_iml_xml()`
	# @used-by :meth:`InstanceXmlBuilder.render_external_dependencies()`
	# @used-by :meth:`InstanceXmlBuilder.render_misc_xml()`
	# @used-by :meth:`InstanceXmlBuilder.render_modules_xml()`
	# @used-by :meth:`InstanceXmlBuilder.render_profiles_settings()`
	# @used-by :meth:`InstanceXmlBuilder.render_vcs_xml()`
	@staticmethod
	def __serialize(el: ET.Element, *, xml_decl: bool=True) -> str:
		ET.indent(el, space='  ')
		prefix = '<?xml version="1.0" encoding="UTF-8"?>\n' if xml_decl else ''
		return prefix + ET.tostring(el, encoding='unicode') + '\n'
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`InstanceXmlBuilder.__preserved_entries()`
	# @used-by :meth:`InstanceXmlBuilder.render_misc_xml()`
	@staticmethod
	def __try_parse(path: Path | None) -> ET.Element | None:
		r: ET.Element | None = None
		if None is not path and path.is_file():
			try:
				r = ET.fromstring(path.read_text(encoding='utf-8-sig'))
			except (OSError, ET.ParseError):
				r = None
		return r
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`Df.Harness.Idea.WorkspaceGenerator.WorkspaceGenerator.__plan_instance()`
	# @used-by tests/41–60/49.py::T49::t4
	@staticmethod
	def render_external_dependencies() -> str:
		proj = ET.Element('project', {'version': '4'})
		ET.SubElement(ET.SubElement(proj, 'component', {'name': 'ExternalDependencies'}), 'plugin', {'id': 'df.idea'})
		return InstanceXmlBuilder.__serialize(proj)
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`Df.Harness.Idea.WorkspaceGenerator.WorkspaceGenerator.__plan_instance()`
	# @used-by tests/41–60/49.py::T49::t5
	@staticmethod
	def render_misc_xml(existing_misc: Path | None=None) -> str:
		root_el = InstanceXmlBuilder.__try_parse(existing_misc)
		if None is root_el:
			root_el = ET.Element('project', {'version': '4'})
			prm = ET.SubElement(root_el, 'component', {'name': 'ProjectRootManager', 'version': '2'})
			ET.SubElement(prm, 'output', {'url': 'file://$PROJECT_DIR$/out'})
			ET.SubElement(ET.SubElement(root_el, 'component', {'name': 'ReaderModeSettings'}), 'option', {'name': 'enabled', 'value': 'false'})
		else:
			prm = root_el.find("./component[@name='ProjectRootManager']")
			if None is not prm:
				for attr in ('default', 'project-jdk-name', 'project-jdk-type'):
					prm.attrib.pop(attr, None)
		return InstanceXmlBuilder.__serialize(root_el)
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`Df.Harness.Idea.WorkspaceGenerator.WorkspaceGenerator.__plan_instance()`
	# @used-by tests/41–60/49.py::T49::t12
	# @used-by tests/41–60/49.py::T49::t4
	# @used-by tests/41–60/49.py::T49::t8
	@staticmethod
	def render_module_iml(spec: dict[str, Any], existing_iml: Path | None=None) -> str:
		base_url = f"file://${spec['macro']}$"
		default_ex = [f'{base_url}/{ex}' for ex in spec.get('excludes') or () if ex not in InstanceXmlBuilder.__OBSOLETE_EXCLUDES]
		default_src = [{'url': f'{base_url}/{rel}', 'isTestSource': 'true' if is_test else 'false'} for rel, is_test in spec.get('sources') or ()]
		extra_ex, extra_src = InstanceXmlBuilder.__preserved_entries(existing_iml, base_url, set(default_ex), {s['url'] for s in default_src})
		return InstanceXmlBuilder.__build_iml_xml(base_url, sorted({*default_ex, *extra_ex}), [*default_src, *extra_src])
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`Df.Harness.Idea.WorkspaceGenerator.WorkspaceGenerator.__plan_instance()`
	# @used-by tests/41–60/49.py::T49::t4
	@staticmethod
	def render_modules_xml(module_names: list[str]) -> str:
		proj = ET.Element('project', {'version': '4'})
		mods = ET.SubElement(ET.SubElement(proj, 'component', {'name': 'ProjectModuleManager'}), 'modules')
		for name in module_names:
			ET.SubElement(mods, 'module', {'fileurl': f'file://$PROJECT_DIR$/{name}.iml', 'filepath': f'$PROJECT_DIR$/{name}.iml'})
		ET.SubElement(mods, 'module', {'fileurl': 'file://$PROJECT_DIR$/../_.iml', 'filepath': '$PROJECT_DIR$/../_.iml'})
		return InstanceXmlBuilder.__serialize(proj)
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`Df.Harness.Idea.WorkspaceGenerator.WorkspaceGenerator.__plan_instance()`
	# @used-by :meth:`Df.Harness.Idea.WorkspaceGenerator.WorkspaceGenerator.__plan_rename_names()`
	# @used-by tests/41–60/49.py::T49::t5
	@staticmethod
	def render_name_file(prefix: str, index: int, slot1_suffix: str=IdeaModels.SLOT1_DEFAULT) -> str:
		return IdeaModels.format_instance_title(prefix, index, slot1_suffix)
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`Df.Harness.Idea.WorkspaceGenerator.WorkspaceGenerator.__plan_instance()`
	# @used-by tests/41–60/49.py::T49::t4
	@staticmethod
	def render_profiles_settings() -> str:
		comp = ET.Element('component', {'name': 'InspectionProjectProfileManager'})
		st = ET.SubElement(comp, 'settings')
		ET.SubElement(st, 'option', {'name': 'PROJECT_PROFILE', 'value': 'dfediuk'})
		ET.SubElement(st, 'option', {'name': 'USE_PROJECT_PROFILE', 'value': 'false'})
		return InstanceXmlBuilder.__serialize(comp, xml_decl=False)
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`Df.Harness.Idea.WorkspaceGenerator.WorkspaceGenerator.__plan_project_files()`
	# @used-by tests/41–60/49.py::T49::t4
	@staticmethod
	def render_root_iml(excludes: list[str], existing_iml: Path | None=None) -> str:
		base_url = 'file://$MODULE_DIR$'
		default_ex = [f'{base_url}/{ex}' for ex in sorted({*excludes}) if ex not in InstanceXmlBuilder.__OBSOLETE_EXCLUDES]
		extra_ex, extra_src = InstanceXmlBuilder.__preserved_entries(existing_iml, base_url, set(default_ex), set())
		return InstanceXmlBuilder.__build_iml_xml(base_url, sorted({*default_ex, *extra_ex}), extra_src)
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`Df.Harness.Idea.WorkspaceGenerator.WorkspaceGenerator.__plan_instance()`
	# @used-by tests/41–60/49.py::T49::t5
	@staticmethod
	def render_vcs_xml(vcs_roots: list[str], *, include_root_git: bool=True) -> str:
		proj = ET.Element('project', {'version': '4'})
		comp = ET.SubElement(proj, 'component', {'name': 'VcsDirectoryMappings'})
		if include_root_git:
			ET.SubElement(comp, 'mapping', {'directory': '$PROJECT_DIR$/../..', 'vcs': 'Git'})
		for vr in vcs_roots:
			ET.SubElement(comp, 'mapping', {'directory': vr, 'vcs': 'Git'})
		return InstanceXmlBuilder.__serialize(proj)