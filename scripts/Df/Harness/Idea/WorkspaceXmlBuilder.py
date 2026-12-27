# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Idea.IdeaModels import IdeaModels
from Df.Harness.Idea.ProjectContext import ProjectContext
import json
import uuid
import xml.etree.ElementTree as ET
# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
class WorkspaceXmlBuilder:
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`WorkspaceXmlBuilder.build()`
	@staticmethod
	def __ensure_changelist(root_el: ET.Element, used_cls: set[str]) -> None:
		cl = WorkspaceXmlBuilder.__upsert_component(root_el, 'ChangeListManager')
		lst = cl.find('list')
		cid = '' if None is lst else str(lst.attrib.get('id') or '').strip()
		if not cid or cid in used_cls:
			cid = str(uuid.uuid4())
		used_cls.add(cid)
		if None is lst:
			ET.SubElement(cl, 'list', {'default': 'true', 'id': cid, 'name': 'Changes', 'comment': ''})
		else:
			lst.attrib['id'] = cid
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`WorkspaceXmlBuilder.build()`
	@staticmethod
	def __ensure_project_id(root_el: ET.Element, used_pids: set[str]) -> None:
		pid_el = WorkspaceXmlBuilder.__upsert_component(root_el, 'ProjectId')
		pid = str(pid_el.attrib.get('id') or '').strip()
		if not pid or pid in used_pids:
			pid = uuid.uuid4().hex[:27]
		used_pids.add(pid)
		pid_el.attrib['id'] = pid
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`WorkspaceXmlBuilder.build()`
	@staticmethod
	def __ensure_project_view(root_el: ET.Element, flatten_modules: bool) -> None:
		pvs = WorkspaceXmlBuilder.__upsert_component(root_el, 'ProjectViewState')
		existing = {opt.attrib.get('name'): opt for opt in pvs.findall('option')}
		for name, val in (('hideEmptyMiddlePackages', 'true'), ('showLibraryContents', 'true')):
			if name not in existing:
				ET.SubElement(pvs, 'option', {'name': name, 'value': val})
		if flatten_modules:
			if 'flattenModules' in existing:
				existing['flattenModules'].attrib['value'] = 'true'
			else:
				ET.SubElement(pvs, 'option', {'name': 'flattenModules', 'value': 'true'})
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`WorkspaceXmlBuilder.build()`
	@staticmethod
	def __ensure_properties_comp(root_el: ET.Element, inst_rel: str) -> None:
		pc = WorkspaceXmlBuilder.__upsert_component(root_el, 'PropertiesComponent')
		if 0 == len(pc) and not (pc.text or '').strip():
			pc.text = json.dumps({'keyToString': {'ModuleVcsDetector.initialDetectionPerformed': 'true', 'last_opened_file_path': inst_rel}}, indent=2)
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`WorkspaceXmlBuilder.build()`
	@staticmethod
	def __load_or_create_root(existing_ws: Path | None) -> ET.Element:
		r: ET.Element | None = None
		if None is not existing_ws and existing_ws.is_file():
			try:
				r = ET.fromstring(existing_ws.read_text(encoding='utf-8-sig'))
			except (OSError, ET.ParseError):
				r = None
		if None is r:
			r = ET.Element('project', {'version': '4'})
			ET.SubElement(ET.SubElement(r, 'component', {'name': 'AutoImportSettings'}), 'option', {'name': 'autoReloadType', 'value': 'SELECTIVE'})
		return r
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`WorkspaceXmlBuilder.__ensure_changelist()`
	# @used-by :meth:`WorkspaceXmlBuilder.__ensure_project_id()`
	# @used-by :meth:`WorkspaceXmlBuilder.__ensure_project_view()`
	# @used-by :meth:`WorkspaceXmlBuilder.__ensure_properties_comp()`
	# @used-by :meth:`WorkspaceXmlBuilder.build()`
	@staticmethod
	def __upsert_component(root_el: ET.Element, name: str) -> ET.Element:
		found = root_el.find(f"./component[@name='{name}']")
		return found if None is not found else ET.SubElement(root_el, 'component', {'name': name})
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`Df.Harness.Idea.WorkspaceGenerator.WorkspaceGenerator.__plan_instance()`
	# @used-by tests/41–60/49.py::T49::t6
	# @used-by tests/41–60/49.py::T49::t8
	# @uses :meth:`Df.Harness.Idea.Profile.BaseProfile.BaseProfile.customize_workspace()`
	# @uses :meth:`Df.Harness.Idea.Profile.MagentoProfile.MagentoProfile.customize_workspace()`
	@staticmethod
	def build(ctx: ProjectContext, spec: IdeaModels.InstanceRenderSpec, existing_ws: Path | None, tracker: IdeaModels.AuditCollector) -> str:
		root_el = WorkspaceXmlBuilder.__load_or_create_root(existing_ws)
		WorkspaceXmlBuilder.__ensure_changelist(root_el, tracker.seen_cls)
		WorkspaceXmlBuilder.__ensure_project_id(root_el, tracker.seen_pids)
		WorkspaceXmlBuilder.__ensure_project_view(root_el, spec.flatten_modules)
		WorkspaceXmlBuilder.__ensure_properties_comp(root_el, spec.inst_dir.as_posix())
		WorkspaceXmlBuilder.__upsert_component(root_el, 'ProjectColorInfo')
		for prof in spec.profiles:
			prof.customize_workspace(ctx, root_el, spec.index)
		ET.indent(root_el, space='  ')
		return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root_el, encoding='unicode') + '\n'