# 2026-10-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from .runtime import HARNESS_META, PRIMARY as PRIMARY_AGENTS_DIR, all_instances, extract_platform_instances, find_conversation_instance, instance_entry, platform_active, platform_homes, platform_instances, platform_name, platform_settings, request_day, role_settings, settings, using
# 2026-11-26 "Move analysis workflow classes into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/380
# 2026-12-06 "Implement lazy initialization across Harness hooks and CLI startup": https://github.com/dmitry-ai/harness/issues/556
__all__ = ['ANTIGRAVITY_FOLDERS_JSON', 'ANTIGRAVITY_PROJECTS_DIR', 'DAILY_PROPOSALS_ROOT', 'GLOBAL_KINDS', 'HARNESS_META', 'HOOK_RUNNER_HEADER', 'PRIMARY_AGENTS_DIR', 'UNDECLARED_ANTIGRAVITY_HOME', 'WORKSPACE_ROOT', '_has_entry', '_install_profile_customizations', 'all_instances', 'antigravity_global_config_dirs', 'attachment_path', 'canonical_global_hooks', 'check_configuration', 'check_global_customizations', 'configure_project', 'default_context_config', 'doctor', 'extract_platform_instances', 'extract_upwork_job', 'find_conversation_instance', 'harness_hook_runner_source', 'initialize_upwork_project', 'install_global_customizations', 'instance_entry', 'instances_report', 'legacy_direct_global_hooks', 'legacy_runner_global_hooks', 'main', 'platform_active', 'platform_homes', 'platform_instances', 'platform_name', 'platform_settings', 'register_antigravity_default', 'register_antigravity_project', 'register_project', 'request_day', 'resolve_or_create_project_dir', 'role_settings', 'run', 'save_registration', 'settings', 'using', 'validate_label']
# @used-by python
def __dir__() -> list[str]:
	return sorted({*globals(), *__all__})
# @used-by :func:`run()`
# @used-by :mod:`agent_tools.upwork_project`
def __getattr__(name: str):
	if 'WORKSPACE_ROOT' == name:
		val = Path(settings()['workspace_root']).resolve()
	elif 'DAILY_PROPOSALS_ROOT' == name:
		val = _daily_proposals_root()
	elif name in ('GLOBAL_KINDS', 'HOOK_RUNNER_HEADER', 'UNDECLARED_ANTIGRAVITY_HOME'):
		from Df.Harness.Upwork.GlobalCustomizationManager import GlobalCustomizationManager
		val = getattr(GlobalCustomizationManager, name)
	elif name in ('ANTIGRAVITY_FOLDERS_JSON', 'ANTIGRAVITY_PROJECTS_DIR', 'register_antigravity_default', 'register_antigravity_project'):
		from .platforms import antigravity as _ag
		val = _ag.register if 'register_antigravity_default' == name else getattr(_ag, name)
	elif 'normalize_job_id' == name:
		from .upwork_data import normalize_job_id as val
	elif name in ('attachment_path', 'extract_upwork_job'):
		from . import upwork_extract as _ue
		val = getattr(_ue, name)
	else:
		raise AttributeError(f'module {__name__!r} has no attribute {name!r}')
	globals()[name] = val
	return val
# @used-by :func:`__getattr__()`
# @used-by :func:`initialize_upwork_project()`
# @used-by :func:`main()`
# @used-by :func:`resolve_or_create_project_dir()`
def _daily_proposals_root() -> Path:
	if 'DAILY_PROPOSALS_ROOT' in globals():
		r = globals()['DAILY_PROPOSALS_ROOT']
	else:
		cfg = settings()
		r = Path(cfg['workspace_root']).resolve() / cfg['daily_root']
	return r
# @used-by :mod:`agent_tools.upwork_project`
def _has_entry(entries, target):
	from Df.Harness.Upwork.GlobalCustomizationManager import GlobalCustomizationManager
	return GlobalCustomizationManager.has_entry(entries, target)
# @used-by :mod:`agent_tools.upwork_project`
def _install_profile_customizations(config, primary=PRIMARY_AGENTS_DIR):
	from Df.Harness.Upwork.GlobalCustomizationManager import GlobalCustomizationManager
	return GlobalCustomizationManager.install_profile_customizations(config, primary)
# @used-by :func:`run()`
def _intake_mod():
	from . import intake
	return intake
# @used-by :func:`check_global_customizations()`
# @used-by :func:`install_global_customizations()`
# @used-by :mod:`agent_tools.upwork_project`
def antigravity_global_config_dirs():
	from Df.Harness.Upwork.GlobalCustomizationManager import GlobalCustomizationManager
	return GlobalCustomizationManager.antigravity_global_config_dirs(settings_fn=settings)
# @used-by :func:`Df.Harness.lib.native_ag_plan._merge_ag_hooks()`
# @used-by :func:`Df.Harness.lib.native_ag_plan._populate_ag_shared_outputs()`
# @used-by :mod:`agent_tools.upwork_project`
def canonical_global_hooks(primary=PRIMARY_AGENTS_DIR, *, config_dir: str | Path | None=None):
	from Df.Harness.Upwork.GlobalCustomizationManager import GlobalCustomizationManager
	return GlobalCustomizationManager.canonical_global_hooks(primary, config_dir=config_dir)
# @used-by :func:`run()`
# @used-by :mod:`agent_tools.upwork_project`
def check_configuration(project_root, primary_agents_dir=PRIMARY_AGENTS_DIR):
	from Df.Harness.Upwork.ConfigurationChecker import ConfigurationChecker
	return ConfigurationChecker(project_root, primary_agents_dir, settings_fn=settings).check()
# @used-by :func:`doctor()`
# @used-by :func:`install_global_customizations()`
# @used-by :mod:`agent_tools.upwork_project`
def check_global_customizations(config_dirs=None, primary=PRIMARY_AGENTS_DIR, *, git_ignore_path=None):
	from Df.Harness.Upwork.GlobalCustomizationManager import GlobalCustomizationManager
	return GlobalCustomizationManager.check_global(config_dirs, primary, git_ignore_path=git_ignore_path, dirs_fn=antigravity_global_config_dirs)
# @used-by :func:`initialize_upwork_project()`
# @used-by :func:`run()`
# @used-by :mod:`agent_tools.upwork_project`
def configure_project(project_root, primary_agents_dir=PRIMARY_AGENTS_DIR, job_url=None, domain_or_topic=None, *, platform=None):
	from Df.Harness.Upwork.ProjectConfigurator import ProjectConfigurator
	return ProjectConfigurator(project_root, primary_agents_dir, job_url, domain_or_topic, platform=platform, settings_fn=settings).configure()
# @used-by :mod:`agent_tools.upwork_project`
def default_context_config(root: Path | None=None):
	from Df.Harness.Upwork.ProjectConfigurator import ProjectConfigurator
	return ProjectConfigurator.default_context_config(root)
# 2026-12-31
# "Detect and repair NUL-corrupted tracked files in doctor --repair":
# https://github.com/dmitry-ai/harness/issues/1448
# @used-by :func:`run()`
# @used-by :mod:`agent_tools.upwork_project`
# @used-by tests/181–200/198.py::T198::t9
def doctor(primary=None, *, git_ignore_path=None, repair: bool=False):
	from Df.Harness.Upwork.DoctorAuditor import DoctorAuditor
	return DoctorAuditor(primary, git_ignore_path=git_ignore_path, settings_fn=settings, platform_settings_fn=platform_settings, check_global_fn=check_global_customizations).audit(repair=repair)
# @used-by :mod:`agent_tools.upwork_project`
def harness_hook_runner_source(primary=PRIMARY_AGENTS_DIR, *, store_dir=None) -> str:
	from Df.Harness.Upwork.GlobalCustomizationManager import GlobalCustomizationManager
	return GlobalCustomizationManager.harness_hook_runner_source(primary, store_dir=store_dir)
# @used-by :func:`run()`
# @used-by :mod:`agent_tools.upwork_project`
def initialize_upwork_project(url_or_id, domain_or_topic=None, date_str=None, daily_root=None, primary_agents_dir=PRIMARY_AGENTS_DIR, extracted_data=None, register_antigravity=None, antigravity_projects_dir=None, antigravity_folders_json=None, site_hypothesis=None, platform=None, register_native=None, all_platforms=None, launcher_root=None, conversation_id=None, topic=None):
	from Df.Harness.Upwork.ProjectInitializer import ProjectInitializer
	from . import knowledge
	from .platforms.antigravity import register as register_ag_default
	eff_daily = _daily_proposals_root() if None is daily_root else daily_root
	return ProjectInitializer(url_or_id, domain_or_topic, date_str, eff_daily, primary_agents_dir, extracted_data, register_antigravity, antigravity_projects_dir, antigravity_folders_json, site_hypothesis, platform, register_native, all_platforms, launcher_root, conversation_id, topic, default_daily_root=_daily_proposals_root(), platform_settings_fn=platform_settings, configure_fn=configure_project, resolve_dir_fn=resolve_or_create_project_dir, register_ag_fn=globals().get('register_antigravity_default', register_ag_default), extra_sources_fn=knowledge.build_project_extra_sources).initialize()
# @used-by :mod:`agent_tools.upwork_project`
def install_global_customizations(config_dir=None, primary=PRIMARY_AGENTS_DIR):
	from Df.Harness.Upwork.GlobalCustomizationManager import GlobalCustomizationManager
	return GlobalCustomizationManager.install_global(config_dir, primary, dirs_fn=antigravity_global_config_dirs, check_fn=check_global_customizations)
# @used-by :func:`run()`
# @used-by :mod:`agent_tools.upwork_project`
def instances_report(*, platform=None, instance=None, conversation=None, include_disabled=True, check_exists=True):
	from Df.Harness.Upwork.InstancesReporter import InstancesReporter
	return InstancesReporter(platform=platform, instance=instance, conversation=conversation, include_disabled=include_disabled, check_exists=check_exists, settings_fn=settings).report()
# @used-by :func:`Df.Harness.lib.native_ag_plan._merge_ag_hooks()`
# @used-by :mod:`agent_tools.upwork_project`
def legacy_direct_global_hooks(primary=PRIMARY_AGENTS_DIR):
	from Df.Harness.Upwork.GlobalCustomizationManager import GlobalCustomizationManager
	return GlobalCustomizationManager.legacy_direct_global_hooks(primary)
# @used-by :func:`Df.Harness.lib.native_ag_plan._merge_ag_hooks()`
# @used-by :mod:`agent_tools.upwork_project`
def legacy_runner_global_hooks(primary=PRIMARY_AGENTS_DIR):
	from Df.Harness.Upwork.GlobalCustomizationManager import GlobalCustomizationManager
	return GlobalCustomizationManager.legacy_runner_global_hooks(primary)
# @used-by :func:`agent_tools.harness_cli.main()`
# @used-by :func:`git_fixture_cache.run_harness_inprocess()`
# @used-by :mod:`agent_tools.upwork_project`
def main(argv=None):
	from Df.Harness.Upwork.CliRunner import CliRunner
	return CliRunner.main(argv, settings_fn=settings, daily_root=_daily_proposals_root(), run_fn=run, description=__doc__)
# @used-by :func:`run()`
# @used-by :mod:`agent_tools.upwork_project`
def register_project(project, label=None, day=None, *, platform=None):
	from Df.Harness.Project.Registry import Registry
	return Registry(project, label, day, settings_fn=settings).register(platform=platform, single=True)
# @used-by :func:`initialize_upwork_project()`
# @used-by :mod:`agent_tools.upwork_project`
def resolve_or_create_project_dir(job_id, domain_or_topic, date_str=None, daily_root=None):
	from Df.Harness.Upwork.ProjectDirResolver import ProjectDirResolver
	eff_daily = _daily_proposals_root() if None is daily_root else daily_root
	return ProjectDirResolver(job_id, domain_or_topic, date_str, eff_daily, default_daily_root=_daily_proposals_root()).resolve_or_create()
# @used-by :func:`main()`
# @used-by :mod:`agent_tools.upwork_project`
def run(args):
	from Df.Harness.Upwork.CliRunner import CliRunner
	return CliRunner(args, doctor_fn=doctor, configure_fn=configure_project, check_cfg_fn=check_configuration, init_fn=initialize_upwork_project, extract_fn=lambda *a, **kw: (globals().get('extract_upwork_job') or __getattr__('extract_upwork_job'))(*a, **kw), instances_fn=instances_report, register_fn=register_project, platform_settings_fn=platform_settings, incoming_fn=lambda: _intake_mod().INCOMING, commit_capture_fn=lambda *a, **kw: _intake_mod().commit_capture(*a, **kw), drain_incoming_fn=lambda *a, **kw: _intake_mod().drain_incoming(*a, **kw)).run()
# @used-by :mod:`agent_tools.upwork_project`
def save_registration(root, platform, result):
	from Df.Harness.Project.RegistrationStore import RegistrationStore
	return RegistrationStore(root, platform, result).save()
# @used-by :mod:`agent_tools.upwork_project`
def validate_label(value):
	from Df.Harness.Project.LabelValidator import LabelValidator
	return LabelValidator(value).validate(kind='safe')
if '__main__' == __name__:
	raise SystemExit(main())