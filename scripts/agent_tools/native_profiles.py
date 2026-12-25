# 2026-11-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
from Df.Harness.Config.NativeProfile.Applier import Applier
from Df.Harness.Config.NativeProfile.ApplyFailure import ApplyFailure as _ApplyFailure
from Df.Harness.Config.NativeProfile.ManagedLink import ManagedLink as _ManagedLink
from Df.Harness.Config.NativeProfile.Plan import Plan as _Plan
from Df.Harness.lib.config_blocks import DISCOVERY_KINDS as KINDS, dfh_has_linked_ancestor as _linked_ancestor, dfh_is_linked_path as _linked
from Df.Harness.lib.native_ag_plan import dfh_antigravity_plan, dfh_legacy_project_projection_paths, dfh_manifest as _manifest, dfh_model_fields, dfh_profile_state as _profile_state, dfh_role_values, dfh_shared_native_outputs, dfh_shared_plan, dfh_skills as _skills
from Df.Harness.lib.native_codex_plan import dfh_build_shared_native, dfh_codex_plan, dfh_install_native_profiles, dfh_retire_owned_project_projections
from Df.Harness.lib.native_codex_roles import dfh_compact_loader as _compact_loader, dfh_disable_codex_bundled_chrome_plugin as _disable_codex_bundled_chrome_plugin, dfh_legacy_role, dfh_legacy_role_config as _legacy_role_config, dfh_legacy_skill as _legacy_skill, dfh_plan_codex_link, dfh_profile_agents as _profile_agents, dfh_retire_profile_roles, dfh_retire_profile_skills, dfh_retire_shared_roles as _retire_shared_roles, dfh_role_config as _role_config, dfh_role_identity as _role_identity
from Df.Harness.lib.native_links import END, ISSUE, PURPOSES, START, dfh_absolute as _absolute, dfh_backup as _backup, dfh_configuration, dfh_direct_link_matches_target as _direct_link_matches_target, dfh_directory_link, dfh_directory_link_identity as _directory_link_identity, dfh_exists as _exists, dfh_file_link as _file_link, dfh_hash as _hash, dfh_is_relocated_owned_link as _is_relocated_owned_link, dfh_json_bytes as _json, dfh_link_matches_target as _link_matches_target, dfh_link_target_path as _link_target_path, dfh_load_state as _load_state, dfh_normalized_text as _normalized, dfh_prepare_link_parent as _prepare_link_parent, dfh_relocated_primaries as _relocated_primaries, dfh_remove_link as _remove_link, dfh_restore_directory_link, dfh_retire_directory_link as _retire_directory_link, dfh_same_path as _same_path, dfh_state_path as _state_path, dfh_verify_retired_directory_link as _verify_retired_directory_link
from . import runtime as _runtime_mod
from .runtime import PRIMARY, settings
from .storage import create_bytes, data_dir_for, locked, replace_bytes
_UNPATCHED_SETTINGS = settings
# @used-by :func:`_antigravity_plan()`
# @used-by :func:`_codex_plan()`
# @used-by :func:`_configuration()`
# @used-by :func:`_directory_link()`
# @used-by :func:`_legacy_role()`
# @used-by :func:`_model_fields()`
# @used-by :func:`_retire_profile_roles()`
# @used-by :func:`_role_values()`
# @used-by :func:`_shared_plan()`
# @used-by :func:`build_shared_native()`
# @used-by :func:`install_native_profiles()`
# @used-by :func:`legacy_project_projection_paths()`
# @used-by :func:`retire_owned_project_projections()`
# @used-by :func:`shared_native_outputs()`
def _active_settings(path=None):
	fn = settings if settings is not _UNPATCHED_SETTINGS else _runtime_mod.settings
	return fn() if None is path else fn(path)
# @used-by :func:`_codex_plan()`
# @used-by :func:`_execute()`
# @used-by :func:`_plan_codex_link()`
# @used-by :func:`_retire_profile_roles()`
# @used-by :func:`_retire_profile_skills()`
# @used-by :func:`build_shared_native()`
# @used-by :func:`install_native_profiles()`
# @used-by :func:`retire_owned_project_projections()`
def _facade_ops() -> dict:
	return {'backup': _backup, 'create_bytes': create_bytes, 'directory_link': _directory_link, 'file_link': _file_link, 'remove_link': _remove_link, 'replace_bytes': replace_bytes}
# @used-by unused
def _antigravity_plan(plan, name, config, primary, state):
	return dfh_antigravity_plan(plan, name, config, primary, state, settings_fn=_active_settings)
# @used-by unused
def _codex_plan(plan, name, home, primary, state):
	return dfh_codex_plan(plan, name, home, primary, state, settings_fn=_active_settings, ops=_facade_ops())
# @used-by unused
def _configuration(primary):
	return dfh_configuration(primary, settings_fn=_active_settings)
# @used-by :func:`_facade_ops()`
# @used-by :func:`_restore_directory_link()`
def _directory_link(target, path, primary):
	return dfh_directory_link(target, path, primary, settings_fn=_active_settings)
# @used-by unused
def _execute(plan, primary, state, *, check=False):
	return Applier(plan, primary, state, check=check, ops=_facade_ops()).run()
# @used-by unused
def _legacy_role(primary, role, name, purpose):
	return dfh_legacy_role(primary, role, name, purpose, settings_fn=_active_settings)
# @used-by unused
def _model_fields(primary, role):
	return dfh_model_fields(primary, role, settings_fn=_active_settings)
# @used-by unused
def _plan_codex_link(plan, profile, link, active_valid, active_error, retire_path, legacy_valid, legacy_error, relocated_valid=lambda: False):
	return dfh_plan_codex_link(plan, profile, link, active_valid, active_error, retire_path, legacy_valid, legacy_error, relocated_valid=relocated_valid, ops=_facade_ops())
# @used-by unused
def _restore_directory_link(path, identity, primary):
	return dfh_restore_directory_link(path, identity, primary, dir_link_fn=_directory_link)
# @used-by unused
def _retire_profile_roles(plan, profile, previous, home, primary, state):
	return dfh_retire_profile_roles(plan, profile, previous, home, primary, state, settings_fn=_active_settings, ops=_facade_ops())
# @used-by unused
def _retire_profile_skills(plan, profile, previous, home, primary, skills):
	return dfh_retire_profile_skills(plan, profile, previous, home, primary, skills, ops=_facade_ops())
# @used-by unused
def _role_values(primary):
	return dfh_role_values(primary, settings_fn=_active_settings)
# @used-by unused
def _shared_plan(plan, primary, state):
	return dfh_shared_plan(plan, primary, state, settings_fn=_active_settings)
# @used-by unused
def build_shared_native(primary=PRIMARY, *, check=False):
	return dfh_build_shared_native(primary, check=check, settings_fn=_active_settings, ops=_facade_ops())
# 2026-12-12 "Generate OpenCode native profile agents and global hook runner installation": https://github.com/dmitry-ai/harness/issues/693
# @used-by :meth:`Df.Harness.Upwork.CliRunner.CliRunner.__run_install_global()`
# @used-by :meth:`Df.Harness.Upwork.GlobalCustomizationManager.GlobalCustomizationManager.check_global()`
# @used-by :meth:`Df.Harness.Upwork.GlobalCustomizationManager.GlobalCustomizationManager.install_global()`
# @used-by :meth:`Df.Harness.Upwork.GlobalCustomizationManager.GlobalCustomizationManager.install_profile_customizations()`
def install_native_profiles(target_profiles=None, *, check=False, primary=PRIMARY, config_dirs=None, codex_homes=None, opencode_dirs=None, git_ignore_path=None):
	return dfh_install_native_profiles(target_profiles, check=check, primary=primary, config_dirs=config_dirs, codex_homes=codex_homes, opencode_dirs=opencode_dirs, git_ignore_path=git_ignore_path, settings_fn=_active_settings, ops=_facade_ops())
# @used-by unused
def legacy_project_projection_paths(root, primary=PRIMARY):
	return dfh_legacy_project_projection_paths(root, primary, settings_fn=_active_settings)
# @used-by unused
def retire_owned_project_projections(root, *, check=False, primary=PRIMARY):
	return dfh_retire_owned_project_projections(root, check=check, primary=primary, settings_fn=_active_settings, ops=_facade_ops())
# @used-by unused
def shared_native_outputs(primary=PRIMARY):
	return dfh_shared_native_outputs(primary, settings_fn=_active_settings)
