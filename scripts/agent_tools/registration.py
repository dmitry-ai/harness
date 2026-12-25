# 2026-10-16 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-11-26 "Move analysis workflow classes into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/380
from Df.Harness.Project.RegistrationAttemptStarter import RegistrationAttemptStarter
from Df.Harness.Project.RegistrationConflict import RegistrationConflict
from Df.Harness.Project.RegistrationExpectation import RegistrationExpectation
from Df.Harness.Project.RegistrationStore import RegistrationStore
from Df.Harness.Project.RegistrationValidator import RegistrationValidator
from Df.Harness.Project.Registry import Registry
from .runtime import settings
# @used-by :mod:`agent_tools.registration`
def _begin(root, platform, intent):
	return RegistrationAttemptStarter(root, platform, intent).begin()
# @used-by :mod:`agent_tools.registration`
def _expected(project, label=None, day=None):
	return RegistrationExpectation(project, label, day).build()
# @used-by :mod:`agent_tools.registration`
def register_project(project, label=None, day=None, *, platform=None):
	return Registry(project, label, day, settings_fn=settings).register(platform=platform, single=True)
# @used-by :mod:`agent_tools.registration`
def register_projects(project, label=None, day=None, *, platform=None, targets=None, registrars=None):
	return Registry(project, label, day, settings_fn=settings).register(platform=platform, targets=targets, registrars=registrars, single=False)
# @used-by :mod:`agent_tools.registration`
def save_registration(root, platform, result):
	return RegistrationStore(root, platform, result).save()
# @used-by :meth:`Df.Harness.Platform.Codex.ProjectRegistrar.ProjectRegistrar.run()`
# @used-by :mod:`agent_tools.registration`
def validate_registration(project, label, day, platform, result):
	return RegistrationValidator(project, label, day, platform, result).validate()
__all__ = ['RegistrationConflict', '_begin', '_expected', 'register_project', 'register_projects', 'save_registration', 'settings', 'validate_registration']