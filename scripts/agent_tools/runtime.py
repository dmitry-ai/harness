# 2026-10-15 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Runtime.SettingsLoader import SettingsLoader
from Df.Harness.lib.runtime_cache import dfh_cached_addon_roots, dfh_skip_shell_violations as skip_shell_violations
from Df.Harness.lib.runtime_context import CONTEXT_INSTANCE as _instance, CONTEXT_PLATFORM as _platform, CONTEXT_PROFILE as _profile, dfh_default_user_locale, dfh_platform_name, dfh_platform_settings, dfh_profile_name, dfh_registration_profile_name, dfh_request_day, dfh_role_settings, dfh_using
from Df.Harness.lib.runtime_instances import dfh_all_instances, dfh_default_system_paths, dfh_enabled_platforms, dfh_extract_platform_homes, dfh_extract_platform_instances, dfh_instance_entry, dfh_instance_paths, dfh_platform_active, dfh_platform_adapter_name, dfh_platform_enabled, dfh_platform_homes, dfh_platform_instances, dfh_platform_key_for_adapter, dfh_resolve_platform_cfg
from Df.Harness.lib.runtime_resolve import dfh_antigravity_backend_has_conversation as _antigravity_backend_has_conversation, dfh_codex_home_conversation_trace as _codex_home_conversation_trace, dfh_find_conversation_instance, dfh_resolve_antigravity_backend, dfh_resolve_antigravity_paths, dfh_resolve_codex_home, dfh_resolve_codex_paths, dfh_resolve_opencode_paths
from Df.Harness.lib.runtime_validate import dfh_exists_flag as _exists_flag, dfh_expand_path as _expand_path, dfh_has_glob_wildcard as _has_glob_wildcard, dfh_resolve_glob_paths as _resolve_glob_paths, dfh_validate_runtime as _validate_runtime
import os
import sys
from .path_registry import DEFAULT_REGISTRY_FILE, _CODE_ANCHOR, default_platform_paths, default_runtime_file, derive_platform_system_paths, load_registry, normalize_path_str, store_path, var_value
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
PRIMARY = Path(var_value('HARNESS_CODE')).resolve()
HARNESS_ROOT = Path(var_value('HARNESS_ROOT')).resolve()
HARNESS_META = Path(var_value('HARNESS_META')).resolve()
LEGACY_PRIMARY = store_path('legacy_primary')
# 2026-12-08 "Remove runtime.py PATH shim side-effect and isolate CanaryProbe temp-repo git from shim": https://github.com/dmitry-ai/harness/issues/627
os.environ.setdefault('GIT_OPTIONAL_LOCKS', '0')
# @used-by unused
def _resolve_platform_cfg(platform, *, config=None):
	return dfh_resolve_platform_cfg(platform, config=config, settings_fn=settings)
# @used-by :meth:`Df.Harness.Upwork.DoctorAuditor.DoctorAuditor.__audit_body()`
# @used-by :meth:`Df.Harness.Upwork.InstancesReporter.InstancesReporter.report()`
# @used-by :mod:`agent_tools.upwork_project`
def all_instances(*, config=None, platform=None, include_disabled=True, check_exists=False):
	return dfh_all_instances(config=config, platform=platform, include_disabled=include_disabled, check_exists=check_exists, settings_fn=settings)
# @used-by unused
def default_system_paths(platform, inst_id, inst_cfg, plat_cfg=None):
	return dfh_default_system_paths(platform, inst_id, inst_cfg, plat_cfg)
# @used-by unused
def default_user_locale(config=None) -> str | None:
	return dfh_default_user_locale(config=config, settings_fn=settings)
# @used-by unused
def enabled_platforms(*, config=None):
	return dfh_enabled_platforms(config=config, settings_fn=settings)
# @used-by :func:`Df.Harness.lib.browser.dfh_profile()`
# @used-by :func:`agent_tools.platforms.codex._cx_ops()`
def extract_platform_homes(plat_cfg, *, platform='', include_disabled=False):
	return dfh_extract_platform_homes(plat_cfg, platform=platform, include_disabled=include_disabled)
# @used-by :meth:`Df.Harness.Text.DiagnosticsScanner.DiagnosticsScanner.__scan_codex_profiles()`
# @used-by :meth:`Df.Harness.Upwork.GlobalCustomizationManager.GlobalCustomizationManager.antigravity_global_config_dirs()`
# @used-by :mod:`agent_tools.upwork_project`
def extract_platform_instances(plat_cfg, *, platform='', include_disabled=False):
	return dfh_extract_platform_instances(plat_cfg, platform=platform, include_disabled=include_disabled)
# @used-by :func:`resolve_antigravity_backend()`
# @used-by :func:`resolve_antigravity_paths()`
# @used-by :func:`resolve_codex_home()`
# @used-by :func:`resolve_codex_paths()`
# @used-by :func:`resolve_opencode_paths()`
# @used-by :meth:`Df.Harness.Meta.MetricsSummarizer.MetricsSummarizer.__resolve_instance_match()`
# @used-by :meth:`Df.Harness.Meta.MetricsSummarizer.MetricsSummarizer.resolve_target()`
# @used-by :meth:`Df.Harness.Perf.TimesheetCommon.TimesheetCommon.__lookup_conversation_trace()`
# @used-by :meth:`Df.Harness.Perf.TimesheetCommon.TimesheetCommon.__lookup_summary_db_optional()`
# @used-by :meth:`Df.Harness.Upwork.InstancesReporter.InstancesReporter.report()`
# @used-by :mod:`agent_tools.upwork_project`
def find_conversation_instance(conversation_id, *, platform=None, config=None, include_disabled=True):
	return dfh_find_conversation_instance(conversation_id, platform=platform, config=config, include_disabled=include_disabled, settings_fn=settings)
# @used-by :meth:`Df.Harness.Meta.MetricsSummarizer.MetricsSummarizer.__resolve_instance_match()`
# @used-by :meth:`Df.Harness.Meta.MetricsSummarizer.MetricsSummarizer.__resolve_opencode_ci_match()`
# @used-by :meth:`Df.Harness.Meta.MetricsSummarizer.MetricsSummarizer.resolve_target()`
# @used-by :meth:`Df.Harness.Upwork.CliRunner.CliRunner.main()`
# @used-by :meth:`Df.Harness.Upwork.InstancesReporter.InstancesReporter.report()`
# @used-by :mod:`agent_tools.upwork_project`
def instance_entry(instance_id, *, platform=None, config=None, include_disabled=True):
	return dfh_instance_entry(instance_id, platform=platform, config=config, include_disabled=include_disabled, settings_fn=settings, instances_fn=platform_instances)
# @used-by unused
def instance_paths(instance_id, *, platform=None, config=None, include_disabled=True):
	return dfh_instance_paths(instance_id, platform=platform, config=config, include_disabled=include_disabled, settings_fn=settings, instances_fn=platform_instances)
# @used-by :meth:`Df.Harness.Project.Registry.Registry.__resolve_targets()`
# @used-by :meth:`Df.Harness.Upwork.GlobalCustomizationManager.GlobalCustomizationManager.antigravity_global_config_dirs()`
# @used-by :meth:`Df.Harness.Workflow.RegistrationStatusChecker.RegistrationStatusChecker.status()`
# @used-by :mod:`agent_tools.upwork_project`
def platform_active(platform, *, config=None):
	return dfh_platform_active(platform, config=config, settings_fn=settings)
# @used-by :func:`agent_tools.platforms.adapter()`
# @used-by :meth:`Df.Harness.Arch.DeadDispatchReaper.DeadDispatchReaper.discover_reviewer_id()`
# @used-by :meth:`Df.Harness.Arch.DispatchAborter.DispatchAborter.__resolve_fallback_adapter()`
# @used-by :meth:`Df.Harness.Meta.MetricsSummarizer.MetricsSummarizer.summarize_instance()`
def platform_adapter_name(platform, plat_cfg=None, *, config=None):
	return dfh_platform_adapter_name(platform, plat_cfg, config=config, settings_fn=settings)
# @used-by unused
def platform_enabled(platform, *, config=None):
	return dfh_platform_enabled(platform, config=config, settings_fn=settings)
# @used-by :meth:`Df.Harness.Upwork.CliRunner.CliRunner.__add_all_subparsers()`
# @used-by :meth:`Df.Harness.Upwork.CliRunner.CliRunner.__add_targeted_subparser()`
# @used-by :meth:`Df.Harness.Upwork.CliRunner.CliRunner.__build_parser()`
# @used-by :mod:`agent_tools.upwork_project`
def platform_homes(platform, *, config=None, include_disabled=False):
	return dfh_platform_homes(platform, config=config, include_disabled=include_disabled, settings_fn=settings)
# @used-by :func:`agent_tools.platforms.antigravity._ag_ops()`
# @used-by :func:`agent_tools.platforms.antigravity._default_folders_json()`
# @used-by :func:`agent_tools.platforms.antigravity._proof_paths()`
# @used-by :func:`agent_tools.platforms.antigravity._resolve_folders_json()`
# @used-by :func:`instance_entry()`
# @used-by :func:`instance_paths()`
# @used-by :func:`resolve_antigravity_backend()`
# @used-by :func:`resolve_antigravity_paths()`
# @used-by :func:`resolve_codex_home()`
# @used-by :func:`resolve_codex_paths()`
# @used-by :func:`resolve_opencode_paths()`
# @used-by :meth:`Df.Harness.Meta.ProjectIdentity.ProjectIdentity.antigravity_project_dirs()`
# @used-by :meth:`Df.Harness.Project.Rename.ProjectRenamer.ProjectRenamer.__antigravity_dirs_map()`
# @used-by :mod:`agent_tools.upwork_project`
def platform_instances(platform, *, config=None, include_disabled=False):
	return dfh_platform_instances(platform, config=config, include_disabled=include_disabled, settings_fn=settings)
# @used-by :mod:`agent_tools.platforms.antigravity`
def platform_key_for_adapter(adapter_name, config=None):
	return dfh_platform_key_for_adapter(adapter_name, config=config, settings_fn=settings)
# @used-by :func:`agent_tools.completion._completion_ops()`
# @used-by :func:`agent_tools.platforms.adapter()`
# @used-by :meth:`Df.Harness.Arch.DeadDispatchReaper.DeadDispatchReaper.discover_reviewer_id()`
# @used-by :meth:`Df.Harness.Arch.DispatchAborter.DispatchAborter.__resolve_fallback_adapter()`
# @used-by :meth:`Df.Harness.Project.RegistrationStore.RegistrationStore.__init__()`
# @used-by :meth:`Df.Harness.Project.Registry.Registry.register()`
# @used-by :meth:`Df.Harness.Review.InputReceiptBuilder.InputReceiptBuilder.build()`
# @used-by :meth:`Df.Harness.Upwork.DoctorAuditor.DoctorAuditor.__resolve_platform_cfg()`
# @used-by :meth:`Df.Harness.Upwork.ProjectInitializer.ProjectInitializer.initialize()`
# @used-by :meth:`Df.Harness.Workflow.RegistrationStatusChecker.RegistrationStatusChecker.status()`
# @used-by :mod:`agent_tools.upwork_project`
def platform_name(value=None, *, config=None):
	return dfh_platform_name(value=value, config=config, settings_fn=settings)
# @used-by :func:`Df.Harness.lib.browser.dfh_resolve_cdp_port()`
# @used-by :func:`agent_tools.platforms.antigravity._ag_ops()`
# @used-by :func:`agent_tools.platforms.antigravity._native_invocation()`
# @used-by :func:`agent_tools.platforms.codex._cx_ops()`
# @used-by :func:`agent_tools.platforms.codex._paths()`
# @used-by :func:`agent_tools.platforms.codex._trace()`
# @used-by :func:`agent_tools.platforms.codex.native_requests()`
# @used-by :func:`agent_tools.platforms.codex.require_current_binding()`
# @used-by :func:`agent_tools.platforms.codex.shared_control()`
# @used-by :func:`agent_tools.upwork_project.doctor()`
# @used-by :func:`agent_tools.upwork_project.initialize_upwork_project()`
# @used-by :func:`agent_tools.upwork_project.run()`
# @used-by :meth:`Df.Harness.Meta.ProjectIdentity.ProjectIdentity.resolve_codex_paths_safe()`
# @used-by :meth:`Df.Harness.Upwork.CliRunner.CliRunner.__init__()`
# @used-by :meth:`Df.Harness.Upwork.DoctorAuditor.DoctorAuditor.__init__()`
# @used-by :meth:`Df.Harness.Upwork.ProjectInitializer.ProjectInitializer.__init__()`
# @used-by :mod:`agent_tools.upwork_project`
def platform_settings(name=None):
	return dfh_platform_settings(name=name, settings_fn=settings)
# @used-by :func:`agent_tools.configuration.global_codex_instructions()`
# @used-by :meth:`Df.Harness.Workflow.RegistrationStatusChecker.RegistrationStatusChecker.__resolve_profile()`
# @used-by :mod:`agent_tools.configuration`
def profile_name(value=None, *, config=None, include_disabled=True):
	return dfh_profile_name(value=value, config=config, include_disabled=include_disabled, settings_fn=settings)
# @used-by :func:`agent_tools.platforms.codex._cx_ops()`
# @used-by :meth:`Df.Harness.Workflow.RegistrationStatusChecker.RegistrationStatusChecker.__resolve_profile()`
def registration_profile_name(value=None, *, config=None):
	return dfh_registration_profile_name(value=value, config=config, settings_fn=settings)
# @used-by :func:`agent_tools.platforms.codex._cx_ops()`
# @used-by :meth:`Df.Harness.Project.RegistrationExpectation.RegistrationExpectation.build()`
# @used-by :meth:`Df.Harness.Project.Rename.ProjectRenamer.ProjectRenamer.__sync_antigravity_native_files()`
# @used-by :meth:`Df.Harness.Upwork.ProjectDirResolver.ProjectDirResolver.resolve_or_create()`
# @used-by :meth:`Df.Harness.Upwork.ProjectInitializer.ProjectInitializer.initialize()`
# @used-by :mod:`agent_tools.upwork_project`
def request_day(value=None):
	return dfh_request_day(value=value, settings_fn=settings)
# @used-by unused
def resolve_antigravity_backend(backend=None, *, instance=None, conversation_id=None, config=None):
	return dfh_resolve_antigravity_backend(backend=backend, instance=instance, conversation_id=conversation_id, config=config, settings_fn=settings, find_conv_fn=find_conversation_instance, instances_fn=platform_instances)
# @used-by :meth:`Df.Harness.Meta.ProjectIdentity.ProjectIdentity.resolve_ag_paths_safe()`
def resolve_antigravity_paths(backend=None, *, instance=None, conversation_id=None, config=None):
	return dfh_resolve_antigravity_paths(backend=backend, instance=instance, conversation_id=conversation_id, config=config, settings_fn=settings, find_conv_fn=find_conversation_instance, instances_fn=platform_instances)
# @used-by unused
def resolve_codex_home(backend=None, *, instance=None, conversation_id=None, config=None, codex_cfg=None):
	return dfh_resolve_codex_home(backend=backend, instance=instance, conversation_id=conversation_id, config=config, codex_cfg=codex_cfg, settings_fn=settings, find_conv_fn=find_conversation_instance, instances_fn=platform_instances)
# @used-by :meth:`Df.Harness.Meta.ProjectIdentity.ProjectIdentity.resolve_codex_paths_safe()`
def resolve_codex_paths(backend=None, *, instance=None, conversation_id=None, config=None, codex_cfg=None):
	return dfh_resolve_codex_paths(backend=backend, instance=instance, conversation_id=conversation_id, config=config, codex_cfg=codex_cfg, settings_fn=settings, find_conv_fn=find_conversation_instance, instances_fn=platform_instances)
# 2026-12-12 "Register OpenCode platform layout and A0.O/A6.O profile resolution in runtime and paths": https://github.com/dmitry-ai/harness/issues/687
# @used-by unused
def resolve_opencode_paths(backend=None, *, instance=None, conversation_id=None, config=None):
	return dfh_resolve_opencode_paths(backend=backend, instance=instance, conversation_id=conversation_id, config=config, settings_fn=settings, find_conv_fn=find_conversation_instance, instances_fn=platform_instances)
# @used-by :meth:`Df.Harness.Upwork.DoctorAuditor.DoctorAuditor.__audit_body()`
# @used-by :mod:`agent_tools.upwork_project`
def role_settings(platform, role, seen=()):
	return dfh_role_settings(platform, role, seen=seen, settings_fn=settings)
# @used-by :meth:`Df.Harness.Gate.CdpBypassGate.CdpBypassGate.is_inside_sanctioned_code()`
# @used-by :meth:`Df.Harness.Git.CdpBypassAudit.CdpBypassAudit.__is_sanctioned_addon()`
def sanctioned_addon_code_roots(config=None):
	return dfh_cached_addon_roots(config, sys.modules[__name__], _expand_path)
# @used-by :func:`Df.Harness.lib.browser.dfh_headless_mcp_args()`
# @used-by :func:`Df.Harness.lib.browser.dfh_resolve_cdp_port()`
# @used-by :func:`Df.Harness.lib.browser.dfh_resolve_headless_shell()`
# @used-by :func:`Df.Harness.lib.text_core.dfh_default_shell()`
# @used-by :func:`_resolve_platform_cfg()`
# @used-by :func:`agent_tools.cleanup.cleanup_projects()`
# @used-by :func:`agent_tools.cleanup.record_cleanup_answer()`
# @used-by :func:`agent_tools.cleanup_audit.record_cleanup_answer_log()`
# @used-by :func:`agent_tools.cleanup_audit.resolve_cleanup_log_root()`
# @used-by :func:`agent_tools.completion._completion_ops()`
# @used-by :func:`agent_tools.configuration._active_settings()`
# @used-by :func:`agent_tools.native_profiles._active_settings()`
# @used-by :func:`agent_tools.operations.add_parsers()`
# @used-by :func:`agent_tools.platforms.adapter()`
# @used-by :func:`agent_tools.platforms.antigravity._ag_ops()`
# @used-by :func:`agent_tools.platforms.antigravity._antigravity_paths()`
# @used-by :func:`agent_tools.platforms.antigravity._default_folders_json()`
# @used-by :func:`agent_tools.platforms.antigravity._native_invocation()`
# @used-by :func:`agent_tools.platforms.antigravity._proof_paths()`
# @used-by :func:`agent_tools.platforms.antigravity._request_scope()`
# @used-by :func:`agent_tools.platforms.antigravity._resolve_folders_json()`
# @used-by :func:`agent_tools.platforms.antigravity._workspace_context()`
# @used-by :func:`agent_tools.platforms.antigravity.discover_live_daemon()`
# @used-by :func:`agent_tools.platforms.antigravity.native_requests()`
# @used-by :func:`agent_tools.platforms.antigravity.require_current_binding()`
# @used-by :func:`agent_tools.platforms.codex._cx_ops()`
# @used-by :func:`agent_tools.platforms.opencode._oc_ops()`
# @used-by :func:`agent_tools.platforms.opencode.native_requests()`
# @used-by :func:`agent_tools.platforms.opencode.require_current_binding()`
# @used-by :func:`agent_tools.registration.register_project()`
# @used-by :func:`agent_tools.registration.register_projects()`
# @used-by :func:`agent_tools.repo_tags.commit_date_day()`
# @used-by :func:`agent_tools.upwork_project.__getattr__()`
# @used-by :func:`agent_tools.upwork_project._daily_proposals_root()`
# @used-by :func:`agent_tools.upwork_project.antigravity_global_config_dirs()`
# @used-by :func:`agent_tools.upwork_project.check_configuration()`
# @used-by :func:`agent_tools.upwork_project.configure_project()`
# @used-by :func:`agent_tools.upwork_project.doctor()`
# @used-by :func:`agent_tools.upwork_project.instances_report()`
# @used-by :func:`agent_tools.upwork_project.main()`
# @used-by :func:`agent_tools.upwork_project.register_project()`
# @used-by :func:`all_instances()`
# @used-by :func:`check_pre_invocation._lazy_settings()`
# @used-by :func:`check_pre_invocation._resolve_ag_paths()`
# @used-by :func:`check_stop_gate._resolve_stop_paths()`
# @used-by :func:`check_stop_gate.evaluate_stop_payload()`
# @used-by :func:`default_user_locale()`
# @used-by :func:`enabled_platforms()`
# @used-by :func:`find_conversation_instance()`
# @used-by :func:`instance_entry()`
# @used-by :func:`instance_paths()`
# @used-by :func:`platform_active()`
# @used-by :func:`platform_adapter_name()`
# @used-by :func:`platform_enabled()`
# @used-by :func:`platform_homes()`
# @used-by :func:`platform_instances()`
# @used-by :func:`platform_key_for_adapter()`
# @used-by :func:`platform_name()`
# @used-by :func:`platform_settings()`
# @used-by :func:`profile_name()`
# @used-by :func:`registration_profile_name()`
# @used-by :func:`request_day()`
# @used-by :func:`resolve_antigravity_backend()`
# @used-by :func:`resolve_antigravity_paths()`
# @used-by :func:`resolve_codex_home()`
# @used-by :func:`resolve_codex_paths()`
# @used-by :func:`resolve_opencode_paths()`
# @used-by :func:`role_settings()`
# @used-by :func:`using()`
# @used-by :meth:`Df.Harness.Deploy.StorefrontVerifier.StorefrontVerifier.cdp_console_probe()`
# @used-by :meth:`Df.Harness.Git.CommitTagger.CommitTagger.__configured_tz()`
# @used-by :meth:`Df.Harness.Git.RetroTagger.RetroTagger.__configured_tz()`
# @used-by :meth:`Df.Harness.Meta.ProjectIdentity.ProjectIdentity.resolve_ag_paths_safe()`
# @used-by :meth:`Df.Harness.Project.Intake.CaptureCommitter.CaptureCommitter.__init__()`
# @used-by :meth:`Df.Harness.Project.Intake.CaptureCommitter.CaptureCommitter.resolve_project()`
# @used-by :meth:`Df.Harness.Project.Registry.Registry.__init__()`
# @used-by :meth:`Df.Harness.Project.Rename.ProjectRenamer.ProjectRenamer.__sync_registrations()`
# @used-by :meth:`Df.Harness.Project.Rename.ProjectRenamer.ProjectRenamer.update_projects_index()`
# @used-by :meth:`Df.Harness.Research.BrowserCollector.BrowserCollector.__resolve_session_id()`
# @used-by :meth:`Df.Harness.Text.Browser.AnchorStatusChecker.AnchorStatusChecker.__init__()`
# @used-by :meth:`Df.Harness.Text.Browser.CdpDomCollector.CdpDomCollector.authenticated_batch()`
# @used-by :meth:`Df.Harness.Text.Browser.CdpDomCollector.CdpDomCollector.collect()`
# @used-by :meth:`Df.Harness.Text.Browser.CdpSession.CdpSession.__init__()`
# @used-by :meth:`Df.Harness.Text.Browser.ChromeExtensionInstaller.ChromeExtensionInstaller.__init__()`
# @used-by :meth:`Df.Harness.Text.Browser.ChromeSettingsSyncer.ChromeSettingsSyncer.__init__()`
# @used-by :meth:`Df.Harness.Text.Browser.ChromeWindowSnapshot.ChromeWindowSnapshot.__init__()`
# @used-by :meth:`Df.Harness.Text.Browser.ChromeWorkspaceRestarter.ChromeWorkspaceRestarter.__init__()`
# @used-by :meth:`Df.Harness.Text.Browser.GuardedCdp.GuardedCdp.__init__()`
# @used-by :meth:`Df.Harness.Text.Browser.HeadlessDomCollector.HeadlessDomCollector.collect()`
# @used-by :meth:`Df.Harness.Text.Browser.HeadlessShell.HeadlessShell.__init__()`
# @used-by :meth:`Df.Harness.Text.Browser.PreflightChecker.PreflightChecker.__init__()`
# @used-by :meth:`Df.Harness.Text.DiagnosticsScanner.DiagnosticsScanner.__init__()`
# @used-by :meth:`Df.Harness.Upwork.CliRunner.CliRunner.__run_install_global()`
# @used-by :meth:`Df.Harness.Upwork.CliRunner.CliRunner.main()`
# @used-by :meth:`Df.Harness.Upwork.ConfigurationChecker.ConfigurationChecker.__init__()`
# @used-by :meth:`Df.Harness.Upwork.DoctorAuditor.DoctorAuditor.__init__()`
# @used-by :meth:`Df.Harness.Upwork.GlobalCustomizationManager.GlobalCustomizationManager.antigravity_global_config_dirs()`
# @used-by :meth:`Df.Harness.Upwork.InstancesReporter.InstancesReporter.__init__()`
# @used-by :meth:`Df.Harness.Upwork.JobExtractor.JobExtractor.extract()`
# @used-by :meth:`Df.Harness.Upwork.ProjectConfigurator.ProjectConfigurator.__init__()`
# @used-by :meth:`Df.Harness.Upwork.ProjectDirResolver.ProjectDirResolver.resolve_or_create()`
# @used-by :meth:`Df.Harness.Upwork.ProjectInitializer.ProjectInitializer.initialize()`
# @used-by :meth:`Df.Harness.Workflow.RegistrationStatusChecker.RegistrationStatusChecker.status()`
# @used-by :mod:`agent_tools.configuration`
# @used-by :mod:`agent_tools.intake`
# @used-by :mod:`agent_tools.native_profiles`
# @used-by :mod:`agent_tools.platforms.antigravity`
# @used-by :mod:`agent_tools.registration`
# @used-by :mod:`agent_tools.runtime`
# @used-by :mod:`agent_tools.upwork_project`
def settings(path=None):
	return SettingsLoader(path, default_file_fn=default_runtime_file, primary=PRIMARY, code_anchor=_CODE_ANCHOR, registry_file=DEFAULT_REGISTRY_FILE).run()
# @used-by :meth:`Df.Harness.Upwork.CliRunner.CliRunner.main()`
# @used-by :mod:`agent_tools.upwork_project`
def using(platform=None, profile=None, instance=None):
	return dfh_using(platform=platform, profile=profile, instance=instance, settings_fn=settings)
_UNPATCHED_SETTINGS = settings
