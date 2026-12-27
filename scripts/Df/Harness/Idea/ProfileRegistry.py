# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.Idea.Profile.BaseProfile import BaseProfile
import importlib
import inspect
# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
class ProfileRegistry:
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`ProfileRegistry.default()`
	def __init__(self) -> None:
		self.__profiles: dict[str, BaseProfile] = {}
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`Df.Harness.Idea.ProjectDetector.ProjectDetector.__init__()`
	# @used-by :meth:`Df.Harness.Idea.WorkspaceAuditor.WorkspaceAuditor.default_registry()`
	# @used-by tests/41–60/48.py::T48::t6
	# @used-by tests/41–60/48.py::T48::t9
	# @uses :class:`Df.Harness.Idea.Profile.GenericProfile.GenericProfile`
	# @uses :class:`Df.Harness.Idea.Profile.ServerProfile.ServerProfile`
	@classmethod
	def default(cls) -> ProfileRegistry:
		reg = cls()
		prof_dir = Path(__file__).resolve().parent / 'Profile'
		for py_file in sorted(prof_dir.glob('*.py')):
			if py_file.stem in ('__init__', 'BaseProfile'):
				continue
			mod = importlib.import_module(f'Df.Harness.Idea.Profile.{py_file.stem}')
			for _, obj in inspect.getmembers(mod, inspect.isclass):
				if obj.__module__ == mod.__name__ and issubclass(obj, BaseProfile) and (not inspect.isabstract(obj)) and getattr(obj, 'profile_id', ''):
					reg.register(obj())
		return reg
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`Df.Harness.Idea.ProjectDetector.ProjectDetector.detect_profiles()`
	# @used-by :meth:`ProfileRegistry.describe()`
	# @used-by :meth:`ProfileRegistry.profile_ids()`
	def all_profiles(self) -> list[BaseProfile]:
		return sorted(self.__profiles.values(), key=lambda p: (p.priority, p.profile_id))
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`Df.Harness.Idea.ProjectDetector.ProjectDetector.detect()`
	# @used-by tests/41–60/48.py::T48::t9
	def describe(self) -> list[dict[str, Any]]:
		return [{'doc': p.doc_ref, 'id': p.profile_id, 'name': p.display_name, 'priority': p.priority} for p in self.all_profiles()]
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`Df.Harness.Idea.ProjectDetector.ProjectDetector.detect_profiles()`
	# @used-by tests/41–60/48.py::T48::t6
	def get(self, profile_id: str) -> BaseProfile:
		if profile_id not in self.__profiles:
			raise ValueError(f'Unknown IntelliJ IDEA profile: {profile_id}')
		return self.__profiles[profile_id]
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by tests/41–60/48.py::T48::t6
	def profile_ids(self) -> list[str]:
		return [p.profile_id for p in self.all_profiles()]
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`ProfileRegistry.default()`
	# @used-by tests/41–60/48.py::T48::t6
	def register(self, profile: BaseProfile) -> None:
		if not isinstance(profile, BaseProfile):
			raise TypeError('ProfileRegistry.register requires a BaseProfile instance')
		if not profile.profile_id:
			raise ValueError('BaseProfile subclass must define a non-empty profile_id')
		self.__profiles[profile.profile_id] = profile