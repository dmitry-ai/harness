# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any
from Df.Harness.Idea.IdeaModels import IdeaModels
from Df.Harness.Idea.ProjectContext import ProjectContext
import xml.etree.ElementTree as ET
# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
class BaseProfile(ABC):
	# 2026-12-31
	# "Exclude journal and manual directories from V2 root IDEA IML":
	# https://github.com/dmitry-ai/harness/issues/1441
	DEFAULT_ROOT_EXCLUDES: tuple[str, ...] = ('ꙮ', '🕮')
	display_name: str = ''
	doc_ref: str = ''
	priority: int = 100
	profile_id: str = ''
	slot1_suffix: str = IdeaModels.SLOT1_DEFAULT
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`Df.Harness.Idea.WorkspaceAuditor.WorkspaceAuditor.__audit_instance()`
	def audit_instance(self, ctx: ProjectContext, inst_dir: Path, index: int, macros: dict[str, str]) -> tuple[list[str], list[str]]:
		return ([], [])
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`Df.Harness.Idea.WorkspaceAuditor.WorkspaceAuditor.__audit_all_instances()`
	def audit_project(self, ctx: ProjectContext, macros: dict[str, str]) -> tuple[list[str], list[str]]:
		return ([], [])
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`Df.Harness.Idea.V2LayoutAuditor.V2LayoutAuditor.audit()`
	def audit_v2_layout(self, ctx: ProjectContext) -> tuple[list[str], list[str]]:
		return ([], [])
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`Df.Harness.Idea.WorkspaceXmlBuilder.WorkspaceXmlBuilder.build()`
	def customize_workspace(self, ctx: ProjectContext, root_el: ET.Element, index: int) -> None:
		return None
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`Df.Harness.Idea.ProjectDetector.ProjectDetector.detect_profiles()`
	# @used-by tests/41–60/48.py::T48::t8
	@abstractmethod
	def detect(self, ctx: ProjectContext) -> bool:
		raise NotImplementedError
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`Df.Harness.Idea.WorkspaceGenerator.WorkspaceGenerator.__plan_instance_extras()`
	def instance_files(self, ctx: ProjectContext, index: int, macros: dict[str, str]) -> dict[str, str]:
		return {}
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`Df.Harness.Idea.ProjectDetector.ProjectDetector.collect_macros()`
	def macros(self, ctx: ProjectContext) -> dict[str, str]:
		return {}
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`Df.Harness.Idea.ProjectDetector.ProjectDetector.collect_module_specs()`
	def module_specs(self, ctx: ProjectContext) -> list[dict[str, Any]]:
		return []
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`Df.Harness.Idea.ProjectDetector.ProjectDetector.collect_root_excludes()`
	def root_excludes(self, ctx: ProjectContext) -> list[str]:
		return []
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`Df.Harness.Idea.ProjectDetector.ProjectDetector.collect_vcs_roots()`
	def vcs_roots(self, ctx: ProjectContext) -> list[str]:
		return []