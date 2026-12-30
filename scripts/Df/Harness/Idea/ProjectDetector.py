# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Sequence
from pathlib import Path
from typing import Any
from Df.Harness.Idea.IdeaModels import IdeaModels
from Df.Harness.Idea.Profile.BaseProfile import BaseProfile
from Df.Harness.Idea.ProfileRegistry import ProfileRegistry
from Df.Harness.Idea.ProjectContext import ProjectContext
# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
class ProjectDetector:
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`Df.Harness.Idea.IdeaCli.IdeaCli.__exec_detect()`
	# @used-by :meth:`Df.Harness.Idea.WorkspaceAuditor.WorkspaceAuditor.__init__()`
	# @used-by :meth:`Df.Harness.Idea.WorkspaceGenerator.WorkspaceGenerator.__init__()`
	# @used-by tests/41–60/49.py::T49::t7
	# @used-by tests/41–60/49.py::T49::t9
	def __init__(self, registry: ProfileRegistry | None=None) -> None:
		self.registry = ProfileRegistry.default() if None is registry else registry
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`Df.Harness.Idea.IdeaCli.IdeaCli.__exec_detect()`
	# @used-by tests/41–60/49.py::T49::t7
	# @uses :meth:`Df.Harness.Idea.ProfileRegistry.ProfileRegistry.describe()`
	def detect(self, root: str | Path, *, requested: Sequence[str] | None=None) -> dict[str, Any]:
		ctx = self.detect_context(root)
		active = self.detect_profiles(ctx, requested=requested)
		slot1 = self.resolve_slot1_suffix(active)
		return {
			'detected_title_prefix': self.detect_existing_title_prefix(ctx, slot1),
			'existing_instances': [p.name for p in ctx.existing_instances],
			'instance_names': dict(ctx.instance_names),
			'macros': self.collect_macros(ctx, active),
			'module_specs': self.collect_module_specs(ctx, active),
			'profiles': [p.profile_id for p in active],
			'project_name': ctx.project_name,
			'project_root': ctx.root.as_posix(),
			'registered_profiles': self.registry.describe(),
			'root_excludes': self.collect_root_excludes(ctx, active),
			'slot1_suffix': slot1,
			'valid': True,
			'vcs_roots': self.collect_vcs_roots(ctx, active),
		}
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`Df.Harness.Idea.WorkspaceAuditor.WorkspaceAuditor.audit()`
	# @used-by :meth:`Df.Harness.Idea.WorkspaceGenerator.WorkspaceGenerator.apply()`
	# @used-by :meth:`ProjectDetector.detect()`
	# @used-by tests/41–60/49.py::T49::t7
	# @used-by tests/41–60/49.py::T49::t9
	# @uses :meth:`Df.Harness.Idea.Profile.BaseProfile.BaseProfile.detect()`
	# @uses :meth:`Df.Harness.Idea.Profile.GenericProfile.GenericProfile.detect()`
	# @uses :meth:`Df.Harness.Idea.Profile.MagentoProfile.MagentoProfile.detect()`
	# @uses :meth:`Df.Harness.Idea.Profile.ServerProfile.ServerProfile.detect()`
	# @uses :meth:`Df.Harness.Idea.ProfileRegistry.ProfileRegistry.get()`
	def detect_profiles(self, ctx: ProjectContext, *, requested: Sequence[str] | None=None) -> list[BaseProfile]:
		req = list(dict.fromkeys((str(pid).strip() for pid in requested if str(pid).strip()))) if requested else []
		if req and ['auto'] != req:
			r = [self.registry.get(pid) for pid in req]
		else:
			specialized = [p for p in self.registry.all_profiles() if 100 > p.priority and p.detect(ctx)]
			if specialized:
				r = specialized
			else:
				r = [p for p in self.registry.all_profiles() if 100 <= p.priority and p.detect(ctx)]
		return r
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`Df.Harness.Idea.WorkspaceAuditor.WorkspaceAuditor.__load_macros()`
	# @used-by :meth:`Df.Harness.Idea.WorkspaceGenerator.WorkspaceGenerator.__collect_plan()`
	# @used-by :meth:`ProjectDetector.detect()`
	# @uses :meth:`Df.Harness.Idea.Profile.BaseProfile.BaseProfile.macros()`
	# @uses :meth:`Df.Harness.Idea.Profile.GenericProfile.GenericProfile.macros()`
	# @uses :meth:`Df.Harness.Idea.Profile.MagentoProfile.MagentoProfile.macros()`
	# @uses :meth:`Df.Harness.Idea.Profile.ServerProfile.ServerProfile.macros()`
	@staticmethod
	def collect_macros(ctx: ProjectContext, profiles: Sequence[BaseProfile]) -> dict[str, str]:
		r: dict[str, str] = {}
		for prof in profiles:
			r.update(prof.macros(ctx))
		return r
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`Df.Harness.Idea.WorkspaceGenerator.WorkspaceGenerator.__collect_plan()`
	# @used-by :meth:`ProjectDetector.detect()`
	# @uses :meth:`Df.Harness.Idea.Profile.BaseProfile.BaseProfile.module_specs()`
	# @uses :meth:`Df.Harness.Idea.Profile.GenericProfile.GenericProfile.module_specs()`
	# @uses :meth:`Df.Harness.Idea.Profile.MagentoProfile.MagentoProfile.module_specs()`
	# @uses :meth:`Df.Harness.Idea.Profile.ServerProfile.ServerProfile.module_specs()`
	@staticmethod
	def collect_module_specs(ctx: ProjectContext, profiles: Sequence[BaseProfile]) -> list[dict[str, Any]]:
		r: list[dict[str, Any]] = []
		for prof in profiles:
			r.extend(prof.module_specs(ctx))
		return r
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`Df.Harness.Idea.WorkspaceAuditor.WorkspaceAuditor.audit()`
	# @used-by :meth:`Df.Harness.Idea.WorkspaceGenerator.WorkspaceGenerator.__collect_plan()`
	# @used-by :meth:`ProjectDetector.detect()`
	# @used-by tests/41–60/48.py::T48::t10
	# @uses :meth:`Df.Harness.Idea.Profile.BaseProfile.BaseProfile.root_excludes()`
	# @uses :meth:`Df.Harness.Idea.Profile.GenericProfile.GenericProfile.root_excludes()`
	# @uses :meth:`Df.Harness.Idea.Profile.MagentoProfile.MagentoProfile.root_excludes()`
	# @uses :meth:`Df.Harness.Idea.Profile.ServerProfile.ServerProfile.root_excludes()`
	@staticmethod
	def collect_root_excludes(ctx: ProjectContext, profiles: Sequence[BaseProfile]) -> list[str]:
		# 2026-12-31
		# "Exclude journal and manual directories from V2 root IDEA IML":
		# https://github.com/dmitry-ai/harness/issues/1441
		seen: set[str] = set(BaseProfile.DEFAULT_ROOT_EXCLUDES)
		r: list[str] = list(BaseProfile.DEFAULT_ROOT_EXCLUDES)
		for prof in profiles:
			for ex in prof.root_excludes(ctx):
				if ex not in seen:
					seen.add(ex)
					r.append(ex)
		return sorted(r)
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`Df.Harness.Idea.WorkspaceGenerator.WorkspaceGenerator.__collect_plan()`
	# @used-by :meth:`ProjectDetector.detect()`
	# @uses :meth:`Df.Harness.Idea.Profile.BaseProfile.BaseProfile.vcs_roots()`
	# @uses :meth:`Df.Harness.Idea.Profile.GenericProfile.GenericProfile.vcs_roots()`
	# @uses :meth:`Df.Harness.Idea.Profile.ServerProfile.ServerProfile.vcs_roots()`
	@staticmethod
	def collect_vcs_roots(ctx: ProjectContext, profiles: Sequence[BaseProfile]) -> list[str]:
		seen: set[str] = set()
		r: list[str] = []
		for prof in profiles:
			for vr in prof.vcs_roots(ctx):
				if vr not in seen:
					seen.add(vr)
					r.append(vr)
		return r
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`Df.Apps.Magento.Common.MagentoWorkspaceRouter.MagentoWorkspaceRouter.__find_enclosing_workspace()`
	# @used-by :meth:`Df.Apps.Magento.Common.MagentoWorkspaceRouter.MagentoWorkspaceRouter.__map_to_m_latest()`
	# @used-by :meth:`Df.Apps.Magento.Common.MagentoWorkspaceRouter.MagentoWorkspaceRouter.__resolve_explicit_project()`
	# @used-by :meth:`Df.Apps.Magento.Common.MagentoWorkspaceRouter.MagentoWorkspaceRouter.__route_multi_mirrors()`
	# @used-by :meth:`Df.Apps.Magento.Common.MagentoWorkspaceRouter.MagentoWorkspaceRouter.resolve_context()`
	# @used-by :meth:`Df.Apps.Magento.Sync.Mage2ProWorkspaceSynchronizer.Mage2ProWorkspaceSynchronizer.__idea_php_level()`
	# @used-by :meth:`Df.Apps.Magento.Sync.Mage2ProWorkspaceSynchronizer.Mage2ProWorkspaceSynchronizer.__resolve_store_dir()`
	# @used-by :meth:`Df.Apps.Magento.Verify.PhpUnitWorktreeBootstrap.PhpUnitWorktreeBootstrap.__m_latest_magento_root()`
	# @used-by :meth:`Df.Harness.Idea.WorkspaceAuditor.WorkspaceAuditor.audit()`
	# @used-by :meth:`Df.Harness.Idea.WorkspaceGenerator.WorkspaceGenerator.apply()`
	# @used-by :meth:`ProjectDetector.detect()`
	# @used-by tests/41–60/49.py::T49::t7
	@staticmethod
	def detect_context(root: str | Path) -> ProjectContext:
		return ProjectContext.scan(root)
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`Df.Harness.Idea.WorkspaceAuditor.WorkspaceAuditor.__audit_all_instances()`
	# @used-by :meth:`Df.Harness.Idea.WorkspaceGenerator.WorkspaceGenerator.__resolve_title_prefix()`
	# @used-by :meth:`ProjectDetector.detect()`
	@staticmethod
	def detect_existing_title_prefix(ctx: ProjectContext, slot1_suffix: str=IdeaModels.SLOT1_DEFAULT) -> str:
		r = ''
		for name_text in ctx.instance_names.values():
			cand = IdeaModels.extract_title_prefix(name_text, slot1_suffix)
			if cand:
				r = cand
				break
		return r
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`Df.Harness.Idea.WorkspaceAuditor.WorkspaceAuditor.__audit_all_instances()`
	# @used-by :meth:`Df.Harness.Idea.WorkspaceGenerator.WorkspaceGenerator.__apply_rename_only()`
	# @used-by :meth:`Df.Harness.Idea.WorkspaceGenerator.WorkspaceGenerator.__plan_instance()`
	# @used-by :meth:`Df.Harness.Idea.WorkspaceGenerator.WorkspaceGenerator.apply()`
	# @used-by :meth:`ProjectDetector.detect()`
	@staticmethod
	def resolve_slot1_suffix(profiles: Sequence[BaseProfile]) -> str:
		r = IdeaModels.SLOT1_DEFAULT
		for prof in profiles:
			clean = str(getattr(prof, 'slot1_suffix', '') or '').strip()
			if clean and IdeaModels.SLOT1_DEFAULT != clean:
				r = clean
				break
		return r