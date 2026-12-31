# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Sequence
from pathlib import Path
from typing import Any
from Df.Harness.Idea.IdeaModels import IdeaModels
from Df.Harness.Idea.JvmMacroVerifier import JvmMacroVerifier
from Df.Harness.Idea.Profile.BaseProfile import BaseProfile
from Df.Harness.Idea.ProfileRegistry import ProfileRegistry
from Df.Harness.Idea.ProjectContext import ProjectContext
from Df.Harness.Idea.ProjectDetector import ProjectDetector
from Df.Harness.Idea.PropertiesResolver import PropertiesResolver
from Df.Harness.Idea.V2LayoutAuditor import V2LayoutAuditor
# 2026-12-31
# "Enforce bidirectional V2 IDEA root zone visibility invariant":
# https://github.com/dmitry-ai/harness/issues/1555
import fnmatch
import os
import xml.etree.ElementTree as ET
# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
class WorkspaceAuditor:
	__DEFAULT_REGISTRY: ProfileRegistry | None = None
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# @used-by :meth:`Df.Harness.Idea.IdeaCli.IdeaCli.__exec_audit()`
	# @used-by :meth:`Df.Harness.Idea.WorkspaceGenerator.WorkspaceGenerator.__init__()`
	# @used-by tests/41–60/59.py::T59::t12
	# @used-by tests/41–60/59.py::T59::t13
	# @used-by tests/41–60/59.py::T59::t14
	# @used-by tests/41–60/59.py::T59::t15
	# @used-by tests/41–60/59.py::T59::t16
	# @used-by tests/41–60/59.py::T59::t4
	# @used-by tests/41–60/59.py::T59::t9
	def __init__(self, registry: ProfileRegistry | None=None, jvm_verifier: JvmMacroVerifier | None=None) -> None:
		self.__registry = WorkspaceAuditor.default_registry() if None is registry else registry
		self.__detector = ProjectDetector(registry=self.__registry)
		self.__jvm = JvmMacroVerifier() if None is jvm_verifier else jvm_verifier
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# @used-by :meth:`WorkspaceAuditor.audit()`
	# @uses :meth:`Df.Harness.Idea.Profile.BaseProfile.BaseProfile.audit_project()`
	# @uses :meth:`Df.Harness.Idea.Profile.MagentoProfile.MagentoProfile.audit_project()`
	def __audit_all_instances(self, ctx: ProjectContext, active: list[BaseProfile], strict_names: bool, collector: IdeaModels.AuditCollector) -> str:
		slot1 = self.__detector.resolve_slot1_suffix(active)
		title_prefix = self.__detector.detect_existing_title_prefix(ctx, slot1)
		if not ctx.existing_instances:
			collector.errors.append('No <project>--<N> IntelliJ IDEA instances found under .idea/')
		for idx, inst_dir in enumerate(ctx.existing_instances, 1):
			slot = WorkspaceAuditor.__instance_slot(inst_dir, idx)
			expected = IdeaModels.format_instance_title(title_prefix, slot, slot1) if title_prefix else ''
			WorkspaceAuditor.__audit_name_file(inst_dir, expected, strict_names, collector)
			WorkspaceAuditor.__audit_instance(ctx, inst_dir, slot, (active, collector))
		for prof in active:
			p_errs, p_warns = prof.audit_project(ctx, ctx.idea_macros)
			collector.errors.extend(p_errs)
			collector.warnings.extend(p_warns)
		return title_prefix
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# @used-by :meth:`WorkspaceAuditor.audit()`
	def __load_macros(self, ctx: ProjectContext, active: list[BaseProfile], errors: list[str]) -> dict[str, str]:
		props_p = ctx.root / '.idea/.properties'
		r: dict[str, str] = {}
		if props_p.is_file():
			try:
				r = PropertiesResolver.parse_file(props_p)
			except ValueError as exc:
				errors.append(str(exc))
		elif self.__detector.collect_macros(ctx, active):
			errors.append('Missing .idea/.properties')
		return r
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# @used-by :meth:`Df.Harness.Idea.IdeaCli.IdeaCli.__exec_audit()`
	# @used-by :meth:`Df.Harness.Idea.WorkspaceGenerator.WorkspaceGenerator.__apply_rename_only()`
	# @used-by :meth:`Df.Harness.Idea.WorkspaceGenerator.WorkspaceGenerator.__finish_apply()`
	# @used-by tests/41–60/59.py::T59::t12
	# @used-by tests/41–60/59.py::T59::t13
	# @used-by tests/41–60/59.py::T59::t14
	# @used-by tests/41–60/59.py::T59::t15
	# @used-by tests/41–60/59.py::T59::t16
	# @used-by tests/41–60/59.py::T59::t4
	# @used-by tests/41–60/59.py::T59::t9
	def audit(self, root: str | Path, *, requested: Sequence[str] | None=None, jvm_check: bool=False, strict_names: bool=False) -> dict[str, Any]:
		ctx = self.__detector.detect_context(root)
		active = self.__detector.detect_profiles(ctx, requested=requested)
		collector = IdeaModels.AuditCollector()
		v2_errs, v2_warns = V2LayoutAuditor.audit(ctx, active)
		collector.errors.extend(v2_errs)
		collector.warnings.extend(v2_warns)
		macros = self.__load_macros(ctx, active, collector.errors)
		title_prefix = self.__audit_all_instances(ctx, active, strict_names, collector)
		# 2026-12-31
		# "Enforce bidirectional V2 IDEA root zone visibility invariant":
		# https://github.com/dmitry-ai/harness/issues/1555
		WorkspaceAuditor.__audit_root_iml(ctx, self.__detector.collect_root_excludes(ctx, active), collector)
		jvm_rep = self.__jvm.verify(ctx, macros) if jvm_check else None
		if None is not jvm_rep:
			collector.errors.extend(jvm_rep['errors'])
			collector.warnings.extend(jvm_rep['warnings'])
		return {'errors': collector.errors, 'instance_count': len(ctx.existing_instances), 'jvm': jvm_rep, 'macros': macros, 'profiles': [p.profile_id for p in active], 'project_root': ctx.root.as_posix(), 'title_prefix': title_prefix, 'valid': not collector.errors, 'warnings': collector.warnings}
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# @used-by :meth:`WorkspaceAuditor.__audit_iml_file()`
	# @used-by :meth:`WorkspaceAuditor.__audit_root_content()`
	@staticmethod
	def __audit_exclude_patterns(root_el: ET.Element, label: str, errors: list[str]) -> None:
		found = {el.attrib.get('pattern', '') for el in root_el.findall('.//excludePattern')}
		missing = [p for p in IdeaModels.EXCLUDE_PATTERNS if p not in found]
		if missing:
			errors.append(f'{label}: missing {len(missing)} canonical <excludePattern> entries (first: {missing[0]})')
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# @used-by :meth:`WorkspaceAuditor.__audit_instance()`
	@staticmethod
	def __audit_external_deps(inst_dir: Path, errors: list[str]) -> None:
		ext_p = inst_dir / '.idea/externalDependencies.xml'
		if not ext_p.is_file():
			errors.append(f'{inst_dir.name}: missing .idea/externalDependencies.xml')
		else:
			txt = ext_p.read_text(encoding='utf-8-sig')
			if 'tips.df.idea' in txt:
				errors.append(f'{inst_dir.name}: obsolete plugin id tips.df.idea in externalDependencies.xml')
			if 'df.idea' not in txt:
				errors.append(f'{inst_dir.name}: missing required df.idea plugin in externalDependencies.xml')
	# 2026-12-31
	# "Enforce bidirectional V2 IDEA root zone visibility invariant":
	# https://github.com/dmitry-ai/harness/issues/1555
	# @used-by :meth:`WorkspaceAuditor.__audit_root_content()`
	@staticmethod
	def __audit_forbidden_root_excludes(root_el: ET.Element, ctx: ProjectContext, found_ex: set[str], collector: IdeaModels.AuditCollector) -> None:
		ex_paths = WorkspaceAuditor.__resolve_root_exclude_paths(ctx, found_ex)
		pats = [el.attrib.get('pattern', '').strip() for el in root_el.findall('.//excludePattern')]
		for zone in IdeaModels.FORBIDDEN_ROOT_EXCLUDES:
			if not WorkspaceAuditor.__is_mounted_zone(ctx, zone, collector.instance_mounted_roots):
				zone_p = Path(os.path.normcase(os.path.abspath(ctx.root / zone)))
				if any((zone_p.is_relative_to(ep) for ep in ex_paths)):
					collector.errors.append(f'.idea/_.iml forbids excludeFolder covering unmounted root zone: {zone}')
				WorkspaceAuditor.__check_forbidden_pattern(zone, pats, collector.errors)
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# 2026-12-31
	# "Enforce bidirectional V2 IDEA root zone visibility invariant":
	# https://github.com/dmitry-ai/harness/issues/1555
	# @used-by :meth:`WorkspaceAuditor.__audit_iml_file()`
	@staticmethod
	def __audit_iml_content(c_el: ET.Element, target: tuple[Path, Path], ctx: ProjectContext, collector: IdeaModels.AuditCollector) -> None:
		iml_path, inst_dir = target
		label = f'{inst_dir.name}/{iml_path.name}'
		c_url = c_el.attrib.get('url', '').strip()
		if not c_url:
			collector.errors.append(f'{label}: missing or empty <content url>')
		else:
			if '../../Ⰿ/' in c_url:
				collector.errors.append(f'{label}: raw ../../Ⰿ/ duplication instead of path macro')
			dirs = IdeaModels.MacroDirs(base_dir=PropertiesResolver.resolve_module_dir(iml_path), project_dir=inst_dir, props_dir=ctx.root / '.idea')
			try:
				resolved = PropertiesResolver.expand_url(c_url, dirs, ctx.idea_macros)
			except ValueError as exc:
				collector.errors.append(f'{label}: {exc}')
			else:
				if resolved.is_dir():
					collector.instance_mounted_roots.setdefault(inst_dir.name, set()).add(Path(os.path.normcase(os.path.abspath(resolved))))
				else:
					collector.errors.append(f'{label}: resolved content root does not exist: {resolved}')
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# 2026-12-31
	# "Enforce bidirectional V2 IDEA root zone visibility invariant":
	# https://github.com/dmitry-ai/harness/issues/1555
	# @used-by :meth:`WorkspaceAuditor.__audit_module_entry()`
	@staticmethod
	def __audit_iml_file(iml_path: Path, inst_dir: Path, ctx: ProjectContext, collector: IdeaModels.AuditCollector) -> None:
		label = f'{inst_dir.name}/{iml_path.name}'
		try:
			root_el = ET.fromstring(iml_path.read_text(encoding='utf-8-sig'))
		except (OSError, ET.ParseError) as exc:
			collector.errors.append(f'{label}: invalid XML ({exc})')
		else:
			WorkspaceAuditor.__audit_exclude_patterns(root_el, label, collector.errors)
			c_el = root_el.find('.//content')
			if None is c_el:
				collector.errors.append(f'{label}: missing <content> tag')
			else:
				WorkspaceAuditor.__audit_iml_content(c_el, (iml_path, inst_dir), ctx, collector)
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# @used-by :meth:`WorkspaceAuditor.__audit_all_instances()`
	# @uses :meth:`Df.Harness.Idea.Profile.BaseProfile.BaseProfile.audit_instance()`
	# @uses :meth:`Df.Harness.Idea.Profile.MagentoProfile.MagentoProfile.audit_instance()`
	@staticmethod
	def __audit_instance(ctx: ProjectContext, inst_dir: Path, slot: int, state: tuple[list[BaseProfile], IdeaModels.AuditCollector]) -> None:
		active, collector = state
		# 2026-12-31
		# "Enforce bidirectional V2 IDEA root zone visibility invariant":
		# https://github.com/dmitry-ai/harness/issues/1555
		collector.instance_mounted_roots.setdefault(inst_dir.name, set())
		has_dotted = WorkspaceAuditor.__audit_modules(inst_dir, ctx, collector)
		WorkspaceAuditor.__audit_external_deps(inst_dir, collector.errors)
		WorkspaceAuditor.__audit_misc_xml(inst_dir, collector.errors)
		WorkspaceAuditor.__audit_workspace_xml(inst_dir, has_dotted, collector)
		for prof in active:
			p_errs, p_warns = prof.audit_instance(ctx, inst_dir, slot, ctx.idea_macros)
			collector.errors.extend(p_errs)
			collector.warnings.extend(p_warns)
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# @used-by :meth:`WorkspaceAuditor.__audit_instance()`
	@staticmethod
	def __audit_misc_xml(inst_dir: Path, errors: list[str]) -> None:
		misc_p = inst_dir / '.idea/misc.xml'
		if misc_p.is_file():
			try:
				root_el = ET.fromstring(misc_p.read_text(encoding='utf-8-sig'))
			except (OSError, ET.ParseError) as exc:
				errors.append(f'{inst_dir.name}/misc.xml: invalid XML ({exc})')
			else:
				prm = root_el.find("./component[@name='ProjectRootManager']")
				if None is not prm:
					bad = [k for k in ('default', 'project-jdk-name', 'project-jdk-type') if k in prm.attrib]
					if bad:
						joined = ', '.join(bad)
						errors.append(f'{inst_dir.name}/misc.xml: ProjectRootManager must use <No SDK> (remove {joined})')
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# 2026-12-31
	# "Enforce bidirectional V2 IDEA root zone visibility invariant":
	# https://github.com/dmitry-ai/harness/issues/1555
	# @used-by :meth:`WorkspaceAuditor.__audit_modules()`
	@staticmethod
	def __audit_module_entry(m_el: ET.Element, inst_dir: Path, ctx: ProjectContext, collector: IdeaModels.AuditCollector) -> bool:
		rel_iml = m_el.attrib.get('filepath', '').replace('$PROJECT_DIR$/', '')
		iml_p = Path(os.path.abspath(inst_dir / rel_iml))
		r = False
		if not iml_p.is_file():
			collector.errors.append(f'{inst_dir.name}: missing module file {rel_iml}')
		elif '_.iml' != iml_p.name:
			r = '.' in iml_p.stem
			WorkspaceAuditor.__audit_iml_file(iml_p, inst_dir, ctx, collector)
		return r
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# 2026-12-31
	# "Enforce bidirectional V2 IDEA root zone visibility invariant":
	# https://github.com/dmitry-ai/harness/issues/1555
	# @used-by :meth:`WorkspaceAuditor.__audit_instance()`
	@staticmethod
	def __audit_modules(inst_dir: Path, ctx: ProjectContext, collector: IdeaModels.AuditCollector) -> bool:
		mod_xml = inst_dir / '.idea/modules.xml'
		has_dotted = False
		if not mod_xml.is_file():
			collector.errors.append(f'{inst_dir.name}: missing .idea/modules.xml')
		else:
			try:
				root_el = ET.fromstring(mod_xml.read_text(encoding='utf-8-sig'))
			except (OSError, ET.ParseError) as exc:
				collector.errors.append(f'{inst_dir.name}/modules.xml: invalid XML ({exc})')
			else:
				for m_el in root_el.findall('.//module'):
					if WorkspaceAuditor.__audit_module_entry(m_el, inst_dir, ctx, collector):
						has_dotted = True
		return has_dotted
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# @used-by :meth:`WorkspaceAuditor.__audit_all_instances()`
	@staticmethod
	def __audit_name_file(inst_dir: Path, expected: str, strict: bool, collector: IdeaModels.AuditCollector) -> None:
		nf = inst_dir / '.idea/.name'
		actual = nf.read_text(encoding='utf-8-sig', errors='replace').strip() if nf.is_file() else ''
		sink = collector.errors if strict else collector.warnings
		if not expected:
			sink.append(f'{inst_dir.name}: missing or non-standard .idea/.name (§4)')
		elif actual != expected:
			sink.append(f'{inst_dir.name}: .idea/.name is {actual!r} (expected {expected!r})')
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# 2026-12-31
	# "Enforce bidirectional V2 IDEA root zone visibility invariant":
	# https://github.com/dmitry-ai/harness/issues/1555
	# @used-by :meth:`WorkspaceAuditor.__audit_root_iml()`
	@staticmethod
	def __audit_root_content(root_el: ET.Element, ctx: ProjectContext, excludes: list[str], collector: IdeaModels.AuditCollector) -> None:
		c_el = root_el.find('.//content')
		if None is c_el or 'file://$MODULE_DIR$' != c_el.attrib.get('url', '').strip():
			collector.errors.append('.idea/_.iml must declare <content url="file://$MODULE_DIR$">')
		WorkspaceAuditor.__audit_exclude_patterns(root_el, '.idea/_.iml', collector.errors)
		found_ex = {el.attrib.get('url', '') for el in root_el.findall('.//excludeFolder')}
		WorkspaceAuditor.__audit_root_excludes(ctx, found_ex, excludes, collector.errors)
		WorkspaceAuditor.__audit_forbidden_root_excludes(root_el, ctx, found_ex, collector)
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# @used-by :meth:`WorkspaceAuditor.__audit_root_content()`
	@staticmethod
	def __audit_root_excludes(ctx: ProjectContext, found_ex: set[str], excludes: list[str], errors: list[str]) -> None:
		prefix = 'file://$MODULE_DIR$/'
		ex_paths = [Path(os.path.abspath(ctx.root / u[len(prefix):])) for u in found_ex if u.startswith(prefix)]
		for req in sorted({*excludes}):
			if f'{prefix}{req}' not in found_ex and not WorkspaceAuditor.__is_strict_ancestor_covered(req, ex_paths, ctx):
				errors.append(f'.idea/_.iml missing required excludeFolder: {req}')
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# 2026-12-31
	# "Enforce bidirectional V2 IDEA root zone visibility invariant":
	# https://github.com/dmitry-ai/harness/issues/1555
	# @used-by :meth:`WorkspaceAuditor.audit()`
	@staticmethod
	def __audit_root_iml(ctx: ProjectContext, excludes: list[str], collector: IdeaModels.AuditCollector) -> None:
		u_iml = ctx.root / '.idea/_.iml'
		if not u_iml.is_file():
			collector.errors.append('Missing shared .idea/_.iml')
		else:
			txt = u_iml.read_text(encoding='utf-8-sig')
			if '$MODULE_DIR$/..' in txt:
				collector.errors.append('.idea/_.iml uses forbidden $MODULE_DIR$/.. (PathMacroUtil.getModuleDir already strips .idea)')
			mod_dir = PropertiesResolver.resolve_module_dir(u_iml)
			if mod_dir != ctx.root:
				collector.errors.append(f'.idea/_.iml module dir {mod_dir} != project root {ctx.root}')
			try:
				root_el = ET.fromstring(txt)
			except ET.ParseError as exc:
				collector.errors.append(f'.idea/_.iml: invalid XML ({exc})')
			else:
				WorkspaceAuditor.__audit_root_content(root_el, ctx, excludes, collector)
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# @used-by :meth:`WorkspaceAuditor.__audit_instance()`
	@staticmethod
	def __audit_workspace_xml(inst_dir: Path, has_dotted: bool, collector: IdeaModels.AuditCollector) -> None:
		ws_p = inst_dir / '.idea/workspace.xml'
		if not ws_p.is_file():
			collector.errors.append(f'{inst_dir.name}: missing .idea/workspace.xml')
		else:
			try:
				root_el = ET.fromstring(ws_p.read_text(encoding='utf-8-sig'))
			except (OSError, ET.ParseError) as exc:
				collector.errors.append(f'{inst_dir.name}/workspace.xml: invalid XML ({exc})')
			else:
				WorkspaceAuditor.__check_ws_id(inst_dir, root_el.find("./component[@name='ProjectId']"), 'ProjectId', (collector.seen_pids, collector.errors, True))
				WorkspaceAuditor.__check_ws_id(inst_dir, root_el.find("./component[@name='ChangeListManager']/list"), 'ChangeListManager UUID', (collector.seen_cls, collector.errors, False))
				if has_dotted:
					pvs = root_el.find("./component[@name='ProjectViewState']")
					opts = {} if None is pvs else {o.attrib.get('name'): o.attrib.get('value') for o in pvs.findall('option')}
					if 'true' != opts.get('flattenModules'):
						collector.warnings.append(f'{inst_dir.name}: dotted module name without flattenModules="true" in ProjectViewState')
	# 2026-12-31
	# "Enforce bidirectional V2 IDEA root zone visibility invariant":
	# https://github.com/dmitry-ai/harness/issues/1555
	# @used-by :meth:`WorkspaceAuditor.__audit_forbidden_root_excludes()`
	@staticmethod
	def __check_forbidden_pattern(zone: str, pats: list[str], errors: list[str]) -> None:
		for pat in pats:
			if pat and fnmatch.fnmatch(zone, pat):
				errors.append(f'.idea/_.iml forbids excludePattern {pat!r} matching unmounted root zone: {zone}')
				break
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# @used-by :meth:`WorkspaceAuditor.__audit_workspace_xml()`
	@staticmethod
	def __check_ws_id(inst_dir: Path, el: ET.Element | None, label: str, spec: tuple[set[str], list[str], bool]) -> None:
		seen, errors, required = spec
		val = '' if None is el else str(el.attrib.get('id') or '').strip()
		if not val:
			if required:
				errors.append(f'{inst_dir.name}: missing {label} in workspace.xml')
		else:
			if val in seen:
				errors.append(f'{inst_dir.name}: duplicate {label} {val}')
			seen.add(val)
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# @used-by :meth:`WorkspaceAuditor.__is_strict_ancestor_covered()`
	@staticmethod
	def __has_strict_ancestor(target: Path, req_p: Path, ex_paths: list[Path]) -> bool:
		r = False
		for ep in ex_paths:
			if ep.is_relative_to(req_p) and target.is_relative_to(ep) and ep != target:
				r = True
				break
		return r
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# @used-by :meth:`WorkspaceAuditor.__audit_all_instances()`
	@staticmethod
	def __instance_slot(inst_dir: Path, fallback: int) -> int:
		tail = inst_dir.name.rsplit('--', 1)[-1] if '--' in inst_dir.name else ''
		return int(tail) if tail.isdigit() else fallback
	# 2026-12-31
	# "Enforce bidirectional V2 IDEA root zone visibility invariant":
	# https://github.com/dmitry-ai/harness/issues/1555
	# @used-by :meth:`WorkspaceAuditor.__audit_forbidden_root_excludes()`
	@staticmethod
	def __is_mounted_zone(ctx: ProjectContext, zone: str, instance_mounted: dict[str, set[Path]]) -> bool:
		zone_p = Path(os.path.normcase(os.path.abspath(ctx.root / zone)))
		return bool(ctx.existing_instances) and all((any((zone_p.is_relative_to(m) for m in instance_mounted.get(inst.name, ()))) for inst in ctx.existing_instances))
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# @used-by :meth:`WorkspaceAuditor.__audit_root_excludes()`
	@staticmethod
	def __is_strict_ancestor_covered(req: str, ex_paths: list[Path], ctx: ProjectContext) -> bool:
		req_p = Path(os.path.abspath(ctx.root / req))
		targets = [t for t in ctx.website_roots if t.is_relative_to(req_p)]
		return bool(targets) and all((WorkspaceAuditor.__has_strict_ancestor(t, req_p, ex_paths) for t in targets))
	# 2026-12-31
	# "Enforce bidirectional V2 IDEA root zone visibility invariant":
	# https://github.com/dmitry-ai/harness/issues/1555
	# @used-by :meth:`WorkspaceAuditor.__audit_forbidden_root_excludes()`
	@staticmethod
	def __resolve_root_exclude_paths(ctx: ProjectContext, found_ex: set[str]) -> list[Path]:
		base = 'file://$MODULE_DIR$'
		r: list[Path] = []
		for u in found_ex:
			raw = u.strip()
			if raw == base:
				r.append(Path(os.path.normcase(os.path.abspath(ctx.root))))
			elif raw.startswith(f'{base}/'):
				tail = raw[len(base) + 1:].replace('\\', '/').lstrip('/')
				target = ctx.root / tail if tail else ctx.root
				r.append(Path(os.path.normcase(os.path.abspath(target))))
		return r
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# @used-by :meth:`Df.Harness.Idea.IdeaCli.IdeaCli.__exec_detect()`
	# @used-by :meth:`Df.Harness.Idea.WorkspaceGenerator.WorkspaceGenerator.__init__()`
	# @used-by :meth:`WorkspaceAuditor.__init__()`
	# @used-by tests/41–60/59.py
	@classmethod
	def default_registry(cls) -> ProfileRegistry:
		if None is cls.__DEFAULT_REGISTRY:
			cls.__DEFAULT_REGISTRY = ProfileRegistry.default()
		return cls.__DEFAULT_REGISTRY