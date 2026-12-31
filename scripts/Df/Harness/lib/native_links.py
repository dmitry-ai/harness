# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.lib.config_blocks import dfh_has_linked_ancestor, dfh_is_linked_path, dfh_store_content_backup
from Df.Harness.lib.path_resolve import dfh_relocated_harness_code_dirs
from Df.Harness.lib.storage import dfh_data_dir_for
import hashlib
import json
import os
import subprocess
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
END = '<!-- harness:native-loader:end -->'
# 2026-12-31
# "Resolve main-checkout generated-manifest deadlocks via safe restore specification":
# https://github.com/dmitry-ai/harness/issues/1490
HAND_AUTHORED_AGENTS = frozenset({'agents/worker.md'})
# 2026-12-30
# "Project isolated read-only ORACLE and upwork-aa manifests across platforms":
# https://github.com/dmitry-ai/harness/issues/1350
ISOLATED_ROLES = ('AA', 'ARCH', 'ORACLE', 'STRATEGIST')
ISSUE = 'https://github.com/dmitry-ai/harness/issues/35'
# 2026-12-22 "Implement cross-platform code-worker role and quota-gated flat orchestration": https://github.com/dmitry-ai/harness/issues/820
# 2026-12-22 "Register cross-platform arch-strategist role and PivotPromptEnvelopeSpecification": https://github.com/dmitry-ai/harness/issues/823
# 2026-12-23 "Retire policy-verifier role manifests and pre-tool filters": https://github.com/dmitry-ai/harness/issues/857
# 2026-12-30
# "Project isolated read-only ORACLE and upwork-aa manifests across platforms":
# https://github.com/dmitry-ai/harness/issues/1350
PURPOSES = {'AA': 'Independent substantive review of the five stages and KB consistency.', 'AF': 'Collection and extraction of evidence for an assigned question.', 'ARCH': 'Independent falsifier audit of software design patterns and architecture specifications.', 'BUILDER': 'Isolated linked-worktree code and test implementation worker without nested subagents.', 'ORACLE': 'Read-only analytical research and codebase inspection oracle without default coding rules.', 'STRATEGIST': 'Sterile read-only strategic pivot arbitration over divergent architecture audits.'}
# 2026-12-30
# "Retire AF role from runtime.json and auto-clean generated AF manifests":
# https://github.com/dmitry-ai/harness/issues/1352
RETIRED_GENERATED_ROLE_FILES = ('agents/af-worker.md', 'platforms/opencode/agents/af-worker.md', 'platforms/codex/agents/upwork-af.toml')
START = '<!-- harness:native-loader:start -->'
# 2026-12-31
# "Resolve main-checkout generated-manifest deadlocks via safe restore specification":
# https://github.com/dmitry-ai/harness/issues/1490
STATIC_PROJECTION_EXACT = frozenset({'platforms/antigravity/agents.json', 'platforms/antigravity/hooks.json', 'platforms/antigravity/rules.json', 'platforms/antigravity/skills.json', 'platforms/codex/AGENTS.md', *RETIRED_GENERATED_ROLE_FILES})
# 2026-12-30
# "Extract native_links inline Node.js junction blob into create_junction.mjs":
# https://github.com/dmitry-ai/harness/issues/1378
_JUNCTION_SCRIPT = (Path(__file__).resolve().parents[1] / 'Config/Js/create_junction.mjs').resolve()
# @used-by :func:`Df.Harness.lib.native_ag_plan._resolve_shared_owned_hash()`
# @used-by :func:`Df.Harness.lib.native_ag_plan.dfh_antigravity_plan()`
# @used-by :func:`Df.Harness.lib.native_ag_plan.dfh_profile_state()`
# @used-by :func:`Df.Harness.lib.native_ag_plan.dfh_shared_plan()`
# @used-by :func:`Df.Harness.lib.native_codex_plan._plan_codex_roles()`
# @used-by :func:`Df.Harness.lib.native_codex_plan._plan_codex_skills()`
# @used-by :func:`Df.Harness.lib.native_codex_plan._resolve_target_names()`
# @used-by :func:`Df.Harness.lib.native_codex_plan.dfh_codex_plan()`
# @used-by :func:`Df.Harness.lib.native_codex_roles._find_shared_owned()`
# @used-by :func:`Df.Harness.lib.native_codex_roles._retire_generated_role_files()`
# @used-by :func:`Df.Harness.lib.native_codex_roles._retire_obsolete_skill_entry()`
# @used-by :func:`Df.Harness.lib.native_codex_roles._retire_one_profile_role()`
# @used-by :func:`Df.Harness.lib.native_codex_roles._retire_one_profile_skill()`
# @used-by :func:`Df.Harness.lib.native_codex_roles._retire_one_shared_role()`
# @used-by :func:`Df.Harness.lib.native_codex_roles.dfh_retire_profile_roles()`
# @used-by :func:`Df.Harness.lib.native_codex_roles.dfh_retire_profile_skills()`
# @used-by :func:`Df.Harness.lib.native_codex_roles.dfh_retire_shared_roles()`
# @used-by :func:`Df.Harness.lib.native_codex_roles.dfh_role_identity()`
# @used-by :func:`Df.Harness.lib.native_opencode_plan._find_owned_file_hash()`
# @used-by :func:`Df.Harness.lib.native_opencode_plan._retire_obsolete_oc_agents()`
# @used-by :func:`Df.Harness.lib.native_opencode_plan.dfh_opencode_plan()`
# @used-by :func:`Df.Harness.lib.native_opencode_plan.dfh_retire_shared_opencode_roles()`
# @used-by :func:`dfh_direct_link_matches_target()`
# @used-by :func:`dfh_is_relocated_owned_link()`
# @used-by :func:`dfh_link_matches_target()`
# @used-by :func:`dfh_link_target_path()`
# @used-by :func:`dfh_relocated_primaries()`
# @used-by :meth:`Df.Harness.Config.NativeProfile.Applier.Applier.__attach_profile_views()`
# @used-by :meth:`Df.Harness.Config.NativeProfile.ManagedLink.ManagedLink.__init__()`
# @used-by :meth:`Df.Harness.Config.NativeProfile.Plan.Plan.file()`
# @used-by tests/161–180/171.py::T171::t4
def dfh_absolute(path: str | Path) -> Path:
	return Path(os.path.abspath(path))
# @used-by :func:`agent_tools.native_profiles._facade_ops()`
# @used-by :meth:`Df.Harness.Config.NativeProfile.Applier.Applier.__apply()`
def dfh_backup(primary: str | Path, state: dict, path: str | Path, payload: bytes) -> str:
	backup, digest = dfh_store_content_backup(dfh_data_dir_for(primary) / 'native-profiles/backups', path, payload)
	state.setdefault('backups', {})[str(path) + ':' + digest] = str(backup)
	return str(backup)
# @used-by :func:`Df.Harness.lib.native_ag_plan._rewrite_mcp_chrome_servers()`
# @used-by :func:`Df.Harness.lib.native_ag_plan.dfh_model_fields()`
# @used-by :func:`Df.Harness.lib.native_ag_plan.dfh_role_values()`
# @used-by :func:`Df.Harness.lib.native_ag_plan.dfh_shared_native_outputs()`
# @used-by :func:`Df.Harness.lib.native_codex_plan.dfh_install_native_profiles()`
# @used-by :func:`Df.Harness.lib.native_opencode_plan.dfh_opencode_plan()`
# @used-by :func:`agent_tools.native_profiles._configuration()`
# @used-by :func:`dfh_directory_link()`
def dfh_configuration(primary: str | Path, *, settings_fn: Any=None) -> dict:
	from Df.Harness.Runtime.SettingsLoader import SettingsLoader
	path = Path(primary) / 'runtime.json'
	loader = settings_fn if None is not settings_fn else (lambda p=None: SettingsLoader(p).run())
	return loader(path) if path.is_file() else loader()
# @used-by :func:`agent_tools.native_profiles._directory_link()`
# @used-by :func:`dfh_restore_directory_link()`
# @used-by :meth:`Df.Harness.Config.NativeProfile.ManagedLink.ManagedLink.create()`
# @used-by tests/161–180/176.py::T176::t6
def dfh_directory_link(target: str | Path, path: str | Path, primary: str | Path, *, settings_fn: Any=None) -> None:
	path_p = Path(path)
	dfh_prepare_link_parent(path_p, 'skill')
	if 'nt' != os.name:
		path_p.symlink_to(target, target_is_directory=True)
	else:
		node = (dfh_configuration(primary, settings_fn=settings_fn)['platforms'].get('codex') or {}).get('node', 'node')
		# 2026-12-30
		# "Extract native_links inline Node.js junction blob into create_junction.mjs":
		# https://github.com/dmitry-ai/harness/issues/1378
		result = subprocess.run([node, str(_JUNCTION_SCRIPT), str(target), str(path_p)], capture_output=True, text=True, timeout=15)
		if result.returncode:
			raise OSError(f'Directory junction creation failed: {result.stderr.strip()}')
# @used-by :func:`Df.Harness.lib.native_codex_roles._handle_existing_codex_link()`
# @used-by :func:`Df.Harness.lib.native_codex_roles._retire_obsolete_skill_entry()`
# @used-by :func:`dfh_verify_retired_directory_link()`
def dfh_directory_link_identity(path: str | Path) -> dict[str, str]:
	path_p = Path(path)
	return {'kind': 'directory-junction' if bool(getattr(path_p, 'is_junction', lambda: False)()) else 'directory-symlink', 'target': os.readlink(path_p)}
# @used-by :func:`Df.Harness.lib.native_codex_plan._plan_codex_roles()`
# @used-by :func:`Df.Harness.lib.native_codex_plan._plan_codex_skills()`
def dfh_direct_link_matches_target(path: str | Path, target: str | Path) -> bool:
	return dfh_is_linked_path(path) and os.path.normcase(str(dfh_link_target_path(path))) == os.path.normcase(str(dfh_absolute(target)))
# @used-by :func:`Df.Harness.lib.native_codex_roles._retire_generated_role_files()`
# @used-by :func:`Df.Harness.lib.native_codex_roles._retire_obsolete_skill_entry()`
# @used-by :func:`Df.Harness.lib.native_codex_roles._retire_one_profile_role()`
# @used-by :func:`Df.Harness.lib.native_codex_roles.dfh_plan_codex_link()`
# @used-by :meth:`Df.Harness.Config.NativeProfile.ManagedLink.ManagedLink.restore_retired()`
# @used-by :meth:`Df.Harness.Config.NativeProfile.ManagedLink.ManagedLink.verify_before_create()`
def dfh_exists(path: str | Path) -> bool:
	return os.path.lexists(path)
# @used-by :func:`agent_tools.native_profiles._facade_ops()`
# @used-by :meth:`Df.Harness.Config.NativeProfile.ManagedLink.ManagedLink.create()`
# @used-by :meth:`Df.Harness.Config.NativeProfile.ManagedLink.ManagedLink.restore_retired()`
def dfh_file_link(target: str | Path, path: str | Path, primary: str | Path) -> None:
	path_p = Path(path)
	dfh_prepare_link_parent(path_p, 'role')
	path_p.symlink_to(target, target_is_directory=False)
# @used-by :func:`Df.Harness.lib.native_ag_plan._merge_ag_hooks()`
# @used-by :func:`Df.Harness.lib.native_ag_plan._plan_ag_config_json()`
# @used-by :func:`Df.Harness.lib.native_ag_plan._plan_ag_hooks()`
# @used-by :func:`Df.Harness.lib.native_ag_plan._plan_ag_manifests()`
# @used-by :func:`Df.Harness.lib.native_ag_plan._plan_ag_mcp_json()`
# @used-by :func:`Df.Harness.lib.native_ag_plan._plan_ag_runner()`
# @used-by :func:`Df.Harness.lib.native_ag_plan._retire_ag_hooks()`
# @used-by :func:`Df.Harness.lib.native_ag_plan.dfh_shared_plan()`
# @used-by :func:`Df.Harness.lib.native_codex_plan._plan_codex_agents_md()`
# @used-by :func:`Df.Harness.lib.native_codex_plan._plan_codex_config_toml()`
# @used-by :func:`Df.Harness.lib.native_codex_plan.dfh_retire_owned_project_projections()`
# @used-by :func:`Df.Harness.lib.native_codex_roles._collect_role_backup_originals()`
# @used-by :func:`Df.Harness.lib.native_codex_roles._match_owned_role_block()`
# @used-by :func:`Df.Harness.lib.native_codex_roles._retire_generated_role_files()`
# @used-by :func:`Df.Harness.lib.native_codex_roles._retire_one_profile_role()`
# @used-by :func:`Df.Harness.lib.native_codex_roles._retire_one_shared_role()`
# @used-by :func:`Df.Harness.lib.native_opencode_plan._plan_owned_file()`
# @used-by :func:`Df.Harness.lib.native_opencode_plan._retire_owned_oc_file()`
# @used-by :meth:`Df.Harness.Config.NativeProfile.Applier.Applier.__handle_failure()`
def dfh_hash(data: bytes) -> str:
	return hashlib.sha256(data).hexdigest()
# 2026-12-31
# "Resolve main-checkout generated-manifest deadlocks via safe restore specification":
# https://github.com/dmitry-ai/harness/issues/1490
# @used-by :meth:`Df.Harness.Config.SharedNativeWorktreeSyncer.SharedNativeWorktreeSyncer.is_harness_code_repo()`
# @used-by :meth:`Df.Harness.Git.MainCheckoutCleanRestoreSpecification.MainCheckoutCleanRestoreSpecification.is_generated_manifest_rel()`
# @used-by :meth:`Df.Harness.Git.MainGeneratedManifestCleaner.MainGeneratedManifestCleaner.__load_expected_outputs()`
def dfh_is_harness_code_repo(repo: Path) -> bool:
	p = Path(repo).resolve()
	return (p / 'runtime.json').is_file() and (p / 'paths.json').is_file() and (p / 'rules').is_dir() and (p / 'scripts/harness.py').is_file()
# @used-by :func:`Df.Harness.lib.native_codex_plan._plan_codex_roles()`
# @used-by :func:`Df.Harness.lib.native_codex_plan._plan_codex_skills()`
def dfh_is_relocated_owned_link(path: str | Path, prior_target: Any, current_target: str | Path, relocated_targets: Any) -> bool:
	r = False
	if isinstance(prior_target, str):
		owned = {os.path.normcase(str(dfh_absolute(t))) for t in (current_target, *relocated_targets)}
		if os.path.normcase(str(dfh_absolute(prior_target))) in owned:
			try:
				actual = os.path.normcase(str(dfh_link_target_path(path)))
				r = actual in {os.path.normcase(str(dfh_absolute(t))) for t in relocated_targets}
			except OSError:
				r = False
	return r
# 2026-12-31
# "Resolve main-checkout generated-manifest deadlocks via safe restore specification":
# https://github.com/dmitry-ai/harness/issues/1490
# @used-by :meth:`Df.Harness.Config.SharedNativeWorktreeSyncer.SharedNativeWorktreeSyncer.__is_static_projection_rel()`
# @used-by :meth:`Df.Harness.Git.MainCheckoutCleanRestoreSpecification.MainCheckoutCleanRestoreSpecification.is_generated_manifest_rel()`
def dfh_is_static_projection_rel(rel: str) -> bool:
	norm = str(rel or '').strip().replace('\\', '/').lstrip('./')
	is_ag = norm.startswith('agents/') and norm.endswith('.md') and norm not in HAND_AUTHORED_AGENTS and (not norm.endswith('-protocol.md')) and ('/' not in norm[7:])
	is_cx = norm.startswith('platforms/codex/agents/') and norm.endswith('.toml') and ('/' not in norm[23:])
	is_oc = norm.startswith('platforms/opencode/agents/') and norm.endswith('.md') and ('/' not in norm[26:])
	return norm in STATIC_PROJECTION_EXACT or is_ag or is_cx or is_oc
# @used-by :func:`Df.Harness.lib.native_ag_plan._merge_ag_hooks()`
# @used-by :func:`Df.Harness.lib.native_ag_plan._plan_ag_config_json()`
# @used-by :func:`Df.Harness.lib.native_ag_plan._plan_ag_hooks()`
# @used-by :func:`Df.Harness.lib.native_ag_plan._plan_ag_manifests()`
# @used-by :func:`Df.Harness.lib.native_ag_plan._plan_ag_mcp_json()`
# @used-by :func:`Df.Harness.lib.native_ag_plan._populate_ag_shared_outputs()`
# @used-by :func:`Df.Harness.lib.native_ag_plan._retire_ag_hooks()`
# @used-by :func:`Df.Harness.lib.native_codex_plan.dfh_retire_owned_project_projections()`
# @used-by :meth:`Df.Harness.Config.NativeProfile.Applier.Applier.__commit_receipt()`
# @used-by :meth:`Df.Harness.Config.NativeProfile.Applier.Applier.__handle_failure()`
# @used-by :meth:`Df.Harness.Config.NativeProfile.ManagedLink.ManagedLink.backup_payload()`
# @used-by tests/101–120/111.py::T111::t5
# @used-by tests/121–140/121.py::T121::t1
# @used-by tests/121–140/121.py::T121::t5
def dfh_json_bytes(data: Any) -> bytes:
	return (json.dumps(data, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
# @used-by :func:`Df.Harness.lib.native_codex_roles._retire_obsolete_skill_entry()`
# @used-by :func:`Df.Harness.lib.native_codex_roles._retire_one_profile_role()`
# @used-by :func:`dfh_remove_link()`
# @used-by :meth:`Df.Harness.Config.NativeProfile.ManagedLink.ManagedLink.verify_retired()`
def dfh_link_matches_target(path: str | Path, target: str | Path) -> bool:
	r = False
	try:
		r = dfh_same_path(path, target)
	except OSError:
		r = False
	if not r:
		r = dfh_is_linked_path(path) and os.path.normcase(str(dfh_link_target_path(path))) == os.path.normcase(str(dfh_absolute(target)))
	return r
# @used-by :func:`Df.Harness.lib.native_codex_roles._handle_existing_codex_link()`
# @used-by :func:`dfh_direct_link_matches_target()`
# @used-by :func:`dfh_is_relocated_owned_link()`
# @used-by :func:`dfh_link_matches_target()`
def dfh_link_target_path(path: str | Path) -> Path:
	raw = os.readlink(path)
	if raw.startswith(('\\\\?\\', '\\??\\')):
		raw = raw[4:]
	cand = Path(raw)
	return dfh_absolute(cand if cand.is_absolute() else Path(path).parent / cand)
# @used-by :func:`Df.Harness.lib.native_codex_plan.dfh_build_shared_native()`
# @used-by :func:`Df.Harness.lib.native_codex_plan.dfh_install_native_profiles()`
# @used-by :func:`Df.Harness.lib.native_codex_plan.dfh_retire_owned_project_projections()`
def dfh_load_state(primary: str | Path) -> dict:
	path = dfh_state_path(primary)
	data = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {'backups': {}, 'profiles': {}, 'schema_version': 1, 'shared': {}}
	if not isinstance(data, dict) or 1 != data.get('schema_version') or any((not isinstance(data.get(key, {}), dict) for key in ('shared', 'profiles', 'backups'))):
		raise ValueError('Native profile ownership receipt is malformed; preserved')
	return data
# @used-by :func:`Df.Harness.lib.native_codex_plan._plan_codex_roles()`
# @used-by :func:`Df.Harness.lib.native_codex_plan._plan_codex_skills()`
# @used-by :func:`Df.Harness.lib.native_codex_roles.dfh_profile_agents()`
def dfh_normalized_text(text: str) -> str:
	return text.replace('\r\n', '\n').replace('/scripts/upwork_project.py', '/scripts/harness.py').replace('via upwork_project.py git-read', 'via harness.py git-read').replace('run upwork_project.py build-native', 'run harness.py build-native').strip()
# @used-by :func:`dfh_directory_link()`
# @used-by :func:`dfh_file_link()`
# @used-by :func:`dfh_restore_directory_link()`
def dfh_prepare_link_parent(path: Path, label: str, action: str='creation') -> None:
	if dfh_has_linked_ancestor(path, include_self=False):
		raise ValueError(f'Linked {label} parent directory appeared before {action}; preserved: {path}')
	path.parent.mkdir(parents=True, exist_ok=True)
	if dfh_has_linked_ancestor(path, include_self=False):
		raise ValueError(f'Linked {label} parent directory appeared before {action}; preserved: {path}')
# @used-by :func:`Df.Harness.lib.native_ag_plan._merge_ag_hooks()`
# @used-by :func:`Df.Harness.lib.native_ag_plan.dfh_manifest()`
# @used-by :func:`Df.Harness.lib.native_ag_plan.dfh_shared_plan()`
# @used-by :func:`Df.Harness.lib.native_codex_plan.dfh_codex_plan()`
# @used-by :func:`Df.Harness.lib.native_codex_roles._retire_obsolete_skill_entry()`
# @used-by :func:`Df.Harness.lib.native_codex_roles.dfh_retire_shared_roles()`
# @used-by :func:`Df.Harness.lib.native_codex_roles.dfh_role_identity()`
# @used-by :func:`Df.Harness.lib.native_opencode_plan.dfh_retire_shared_opencode_roles()`
def dfh_relocated_primaries(primary: str | Path) -> tuple[Path, ...]:
	return tuple((dfh_absolute(p) for p in dfh_relocated_harness_code_dirs(primary=primary)))
# @used-by :func:`agent_tools.native_profiles._facade_ops()`
# @used-by :meth:`Df.Harness.Config.NativeProfile.ManagedLink.ManagedLink.remove_created()`
# @used-by :meth:`Df.Harness.Config.NativeProfile.ManagedLink.ManagedLink.retire()`
def dfh_remove_link(path: str | Path, target: str | Path) -> None:
	path_p = Path(path)
	if dfh_has_linked_ancestor(path_p, include_self=False) or not dfh_is_linked_path(path_p) or (not dfh_link_matches_target(path_p, target)):
		raise ValueError(f'Created link changed before rollback; preserved: {path_p}')
	path_p.rmdir() if bool(getattr(path_p, 'is_junction', lambda: False)()) else path_p.unlink()
# @used-by :func:`agent_tools.native_profiles._restore_directory_link()`
# @used-by :meth:`Df.Harness.Config.NativeProfile.ManagedLink.ManagedLink.restore_retired()`
def dfh_restore_directory_link(path: str | Path, identity: dict, primary: str | Path, *, dir_link_fn: Any=None) -> None:
	path_p = Path(path)
	if 'directory-junction' == identity['kind']:
		(dir_link_fn or dfh_directory_link)(identity['target'], path_p, primary)
	else:
		dfh_prepare_link_parent(path_p, 'obsolete skill', 'restoration')
		path_p.symlink_to(identity['target'], target_is_directory=True)
# @used-by :meth:`Df.Harness.Config.NativeProfile.ManagedLink.ManagedLink.retire()`
def dfh_retire_directory_link(path: str | Path, identity: dict) -> None:
	path_p = Path(path)
	dfh_verify_retired_directory_link(path_p, identity)
	path_p.rmdir() if 'directory-junction' == identity['kind'] else path_p.unlink()
# @used-by :func:`Df.Harness.lib.native_ag_plan._manifest_build_inherits()`
# @used-by :func:`Df.Harness.lib.native_ag_plan._manifest_filter_entries()`
# @used-by :func:`Df.Harness.lib.native_codex_plan._plan_codex_roles()`
# @used-by :func:`Df.Harness.lib.native_codex_plan._plan_codex_skills()`
# @used-by :func:`dfh_link_matches_target()`
# @used-by :meth:`Df.Harness.Config.NativeProfile.ManagedLink.ManagedLink.verify_created()`
def dfh_same_path(first: str | Path, second: str | Path) -> bool:
	return Path(first).resolve() == Path(second).resolve()
# @used-by :func:`dfh_load_state()`
# @used-by :meth:`Df.Harness.Config.NativeProfile.Applier.Applier.__apply()`
def dfh_state_path(primary: str | Path) -> Path:
	return dfh_data_dir_for(primary) / 'native-profiles' / 'ownership.json'
# @used-by :func:`dfh_retire_directory_link()`
# @used-by :meth:`Df.Harness.Config.NativeProfile.ManagedLink.ManagedLink.verify_retired()`
def dfh_verify_retired_directory_link(path: str | Path, identity: dict) -> None:
	if dfh_has_linked_ancestor(path, include_self=False) or not dfh_is_linked_path(path) or dfh_directory_link_identity(path) != identity:
		raise ValueError(f'Obsolete skill link changed during migration; preserved: {path}')
