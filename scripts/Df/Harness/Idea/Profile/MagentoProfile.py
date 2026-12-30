# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any, override
from Df.Harness.Idea.MagentoHelper import MagentoHelper
from Df.Harness.Idea.Profile.BaseProfile import BaseProfile
from Df.Harness.Idea.ProjectContext import ProjectContext
import xml.etree.ElementTree as ET
# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
class MagentoProfile(BaseProfile):
	display_name = 'Magento 2'
	doc_ref = 'profiles/magento.md'
	priority = 20
	profile_id = 'magento'
	slot1_suffix = MagentoHelper.SLOT1_SUFFIX
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`Df.Harness.Idea.WorkspaceAuditor.WorkspaceAuditor.__audit_instance()`
	# @used-by tests/41–60/49.py::T49::t3
	# @see :meth:`Df.Harness.Idea.Profile.BaseProfile.BaseProfile.audit_instance()`
	@override
	def audit_instance(self, ctx: ProjectContext, inst_dir: Path, index: int, macros: dict[str, str]) -> tuple[list[str], list[str]]:
		return MagentoHelper.audit_instance(ctx, inst_dir, index, macros)
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`Df.Harness.Idea.WorkspaceAuditor.WorkspaceAuditor.__audit_all_instances()`
	# @used-by tests/41–60/49.py::T49::t2
	# @used-by tests/41–60/49.py::T49::t9
	# @see :meth:`Df.Harness.Idea.Profile.BaseProfile.BaseProfile.audit_project()`
	@override
	def audit_project(self, ctx: ProjectContext, macros: dict[str, str]) -> tuple[list[str], list[str]]:
		return MagentoHelper.audit_project(ctx, macros)
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`Df.Harness.Idea.V2LayoutAuditor.V2LayoutAuditor.audit()`
	# @used-by tests/41–60/49.py::T49::t9
	# @see :meth:`Df.Harness.Idea.Profile.BaseProfile.BaseProfile.audit_v2_layout()`
	@override
	def audit_v2_layout(self, ctx: ProjectContext) -> tuple[list[str], list[str]]:
		return MagentoHelper.audit_v2_layout(ctx)
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`Df.Harness.Idea.WorkspaceXmlBuilder.WorkspaceXmlBuilder.build()`
	# @used-by tests/41–60/49.py::T49::t2
	# @see :meth:`Df.Harness.Idea.Profile.BaseProfile.BaseProfile.customize_workspace()`
	@override
	def customize_workspace(self, ctx: ProjectContext, root_el: ET.Element, index: int) -> None:
		MagentoHelper.customize_workspace(ctx, root_el, index)
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`Df.Harness.Idea.ProjectDetector.ProjectDetector.detect_profiles()`
	# @used-by tests/41–60/49.py::T49::t1
	# @see :meth:`Df.Harness.Idea.Profile.BaseProfile.BaseProfile.detect()`
	@override
	def detect(self, ctx: ProjectContext) -> bool:
		return bool(MagentoHelper.find_magento_roots(ctx))
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`Df.Harness.Idea.WorkspaceGenerator.WorkspaceGenerator.__plan_instance_extras()`
	# @used-by tests/41–60/49.py::T49::t1
	# @used-by tests/41–60/49.py::T49::t2
	# @see :meth:`Df.Harness.Idea.Profile.BaseProfile.BaseProfile.instance_files()`
	@override
	def instance_files(self, ctx: ProjectContext, index: int, macros: dict[str, str]) -> dict[str, str]:
		return MagentoHelper.instance_files(ctx)
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`Df.Harness.Idea.ProjectDetector.ProjectDetector.collect_macros()`
	# @used-by tests/41–60/49.py::T49::t1
	# @used-by tests/41–60/49.py::T49::t2
	# @used-by tests/41–60/49.py::T49::t3
	# @used-by tests/41–60/49.py::T49::t6
	# @used-by tests/41–60/49.py::T49::t8
	# @see :meth:`Df.Harness.Idea.Profile.BaseProfile.BaseProfile.macros()`
	@override
	def macros(self, ctx: ProjectContext) -> dict[str, str]:
		roots = MagentoHelper.find_magento_roots(ctx)
		return {'df.m': f'../{ctx.rel_posix(roots[0])}'} if roots else {}
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`Df.Harness.Idea.ProjectDetector.ProjectDetector.collect_module_specs()`
	# @used-by tests/41–60/49.py::T49::t11
	# @used-by tests/41–60/49.py::T49::t6
	# @used-by tests/41–60/49.py::T49::t8
	# @see :meth:`Df.Harness.Idea.Profile.BaseProfile.BaseProfile.module_specs()`
	@override
	def module_specs(self, ctx: ProjectContext) -> list[dict[str, Any]]:
		roots = MagentoHelper.find_magento_roots(ctx)
		return [{'name': 'Magento', 'macro': 'df.m', 'excludes': list(MagentoHelper.DEFAULT_EXCLUDES), 'sources': list(MagentoHelper.DEFAULT_SOURCES)}] if roots else []
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`Df.Harness.Idea.ProjectDetector.ProjectDetector.collect_root_excludes()`
	# @used-by tests/41–60/49.py::T49::t1
	# @see :meth:`Df.Harness.Idea.Profile.BaseProfile.BaseProfile.root_excludes()`
	@override
	def root_excludes(self, ctx: ProjectContext) -> list[str]:
		roots = MagentoHelper.find_magento_roots(ctx)
		if not roots:
			r: list[str] = []
		else:
			raw_w = ctx.resolved_paths.get('website_deliverables_dir')
			w_dir = Path(raw_w).resolve() if raw_w else (ctx.root / '\u2c0f/\u227b/\u2655/\u26ef/\U0001d416').resolve()
			m_res = roots[0].resolve()
			if m_res.is_relative_to(w_dir) and m_res != w_dir and w_dir.is_relative_to(ctx.root):
				r = [ctx.rel_posix(w_dir)]
			else:
				r = [ctx.rel_posix(m_res)]
		return r