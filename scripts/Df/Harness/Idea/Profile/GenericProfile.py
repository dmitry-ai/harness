# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from typing import Any, override
from Df.Harness.Idea.Profile.BaseProfile import BaseProfile
from Df.Harness.Idea.ProjectContext import ProjectContext
# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
class GenericProfile(BaseProfile):
	display_name = 'Generic V2'
	doc_ref = 'profiles/generic.md'
	priority = 100
	profile_id = 'generic'
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`Df.Harness.Idea.ProjectDetector.ProjectDetector.detect_profiles()`
	# @used-by tests/41–60/48.py::T48::t5
	# @see :meth:`Df.Harness.Idea.Profile.BaseProfile.BaseProfile.detect()`
	@override
	def detect(self, ctx: ProjectContext) -> bool:
		return (ctx.root / '\ua616').is_dir() or None is not ctx.software_repo
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`Df.Harness.Idea.ProjectDetector.ProjectDetector.collect_macros()`
	# @used-by tests/41–60/48.py::T48::t5
	# @see :meth:`Df.Harness.Idea.Profile.BaseProfile.BaseProfile.macros()`
	@override
	def macros(self, ctx: ProjectContext) -> dict[str, str]:
		return {'df.c': '../\u2c0f/\u227b/\u2655/\u26ef'} if None is not ctx.software_repo else {}
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`Df.Harness.Idea.ProjectDetector.ProjectDetector.collect_module_specs()`
	# @used-by tests/41–60/48.py::T48::t9
	# @see :meth:`Df.Harness.Idea.Profile.BaseProfile.BaseProfile.module_specs()`
	@override
	def module_specs(self, ctx: ProjectContext) -> list[dict[str, Any]]:
		return [{'name': ctx.project_name, 'macro': 'df.c', 'excludes': [], 'sources': []}] if None is not ctx.software_repo else []
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`Df.Harness.Idea.ProjectDetector.ProjectDetector.collect_root_excludes()`
	# @used-by tests/41–60/48.py::T48::t5
	# @see :meth:`Df.Harness.Idea.Profile.BaseProfile.BaseProfile.root_excludes()`
	@override
	def root_excludes(self, ctx: ProjectContext) -> list[str]:
		return ['\u2c0f/\u227b/\u2655/\u26ef'] if None is not ctx.software_repo else []
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`Df.Harness.Idea.ProjectDetector.ProjectDetector.collect_vcs_roots()`
	# @used-by tests/41–60/48.py::T48::t5
	# @see :meth:`Df.Harness.Idea.Profile.BaseProfile.BaseProfile.vcs_roots()`
	@override
	def vcs_roots(self, ctx: ProjectContext) -> list[str]:
		return ['$df.c$'] if None is not ctx.software_repo else []