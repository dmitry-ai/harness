# 2026-12-12 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.Arch.NativeRole import NativeRole
from Df.Harness.Path.CacheStore import CacheStore
from Df.Harness.Runtime.LauncherRenderer import LauncherRenderer
from Df.Harness.lib.config_blocks import dfh_has_linked_ancestor
from Df.Harness.lib.native_links import dfh_absolute, dfh_configuration, dfh_hash, dfh_relocated_primaries
from Df.Harness.lib.runtime_launcher_templates import HOOK_RUNNER_HEADER
import re
# 2026-12-12 "Generate OpenCode native profile agents and global hook runner installation": https://github.com/dmitry-ai/harness/issues/693
# @used-by :func:`_plan_owned_file()`
def _find_owned_file_hash(previous: dict, path: Path) -> Any:
	files_map = previous.get('files') or {}
	r = files_map.get(str(path))
	if None is r:
		for k, val in files_map.items():
			if dfh_absolute(k) == path:
				r = val
				break
	return r
# @used-by :func:`dfh_opencode_plan()`
def _plan_owned_file(plan: Any, path: Path, wanted: bytes, previous: dict, profile: dict, *, allow_header: bytes | None=None) -> None:
	try:
		if dfh_has_linked_ancestor(path):
			plan.issue(path, 'Linked native configuration preserved')
		elif path.exists() and (not path.is_file()):
			plan.issue(path, 'Expected a regular configuration file; preserved')
		else:
			actual = path.read_bytes() if path.is_file() else None
			owned = _find_owned_file_hash(previous, path)
			hdr_ok = None is not allow_header and None is not actual and actual.startswith(allow_header)
			if actual != wanted and None is not actual and (owned != dfh_hash(actual)) and (not hdr_ok):
				plan.issue(path, f'Existing {path.name} differs from its owned definition; preserved')
			else:
				plan.file(path, wanted)
				profile['files'][str(path)] = dfh_hash(wanted)
	except (ValueError, OSError) as exc:
		plan.issue(path, str(exc))
# @used-by :func:`_retire_obsolete_oc_agents()`
# @used-by :func:`dfh_retire_shared_opencode_roles()`
def _retire_owned_oc_file(plan: Any, path: Path, old_hash: Any, label: str) -> bool:
	retired = False
	try:
		linked = dfh_has_linked_ancestor(path) or path.is_symlink()
		if linked:
			plan.issue(path, f'Linked obsolete {label} preserved')
		elif not path.exists():
			retired = True
		elif not path.is_file():
			plan.issue(path, f'Obsolete {label} is not a regular file; preserved')
		elif dfh_hash(path.read_bytes()) != old_hash:
			plan.issue(path, f'Obsolete {label} was modified without ownership; preserved')
		else:
			plan.file(path, None)
			retired = True
	except OSError as exc:
		plan.issue(path, str(exc))
	return retired
# @used-by :func:`dfh_opencode_plan()`
def _retire_obsolete_oc_agents(plan: Any, cfg_abs: Path, previous: dict, active_paths: set[Path]) -> None:
	agents_dir = dfh_absolute(cfg_abs / 'agents')
	for old_str, old_hash in (previous.get('files') or {}).items():
		old_p = dfh_absolute(old_str)
		if old_p not in active_paths and old_p.parent == agents_dir and '.md' == old_p.suffix:
			_retire_owned_oc_file(plan, old_p, old_hash, 'OpenCode agent')
# @used-by :func:`Df.Harness.lib.native_codex_plan._plan_named_profile()`
def dfh_opencode_plan(plan: Any, name: str, config: str | Path, primary: Path, state: dict, *, settings_fn: Any=None) -> None:
	from Df.Harness.lib.native_ag_plan import dfh_profile_state
	cfg_abs = dfh_absolute(config)
	previous = dfh_profile_state(state, name, cfg_abs)
	profile: dict[str, Any] = {'files': {}, 'path': str(cfg_abs), 'platform': 'opencode'}
	plan.details[name] = {'agents': []}
	runner_wanted = LauncherRenderer(primary, kind='hook_runner').run().encode('utf-8')
	_plan_owned_file(plan, cfg_abs / 'harness_hook_runner.py', runner_wanted, previous, profile, allow_header=HOOK_RUNNER_HEADER.encode('utf-8'))
	shared_roles: dict[Path, str] = {}
	plats = dfh_configuration(primary, settings_fn=settings_fn).get('platforms') or {}
	dfh_populate_opencode_shared_outputs(shared_roles, primary, CacheStore(primary).run(), plats)
	active_paths: set[Path] = set()
	for src_path, content in sorted(shared_roles.items(), key=lambda item: item[0].name):
		dst_path = dfh_absolute(cfg_abs / 'agents' / src_path.name)
		active_paths.add(dst_path)
		_plan_owned_file(plan, dst_path, content.encode('utf-8'), previous, profile)
		plan.details[name]['agents'].append(src_path.name)
	_retire_obsolete_oc_agents(plan, cfg_abs, previous, active_paths)
	plan.profiles[name] = profile
# @used-by :func:`Df.Harness.lib.native_ag_plan.dfh_shared_native_outputs()`
# @used-by :func:`dfh_opencode_plan()`
def dfh_populate_opencode_shared_outputs(out: dict, primary: Path, canon: Path, plats: dict) -> None:
	oc_cfg = plats.get('opencode')
	if isinstance(oc_cfg, dict):
		NativeRole().populate_opencode(out, primary, canon, oc_cfg)
# @used-by :func:`Df.Harness.lib.native_codex_plan.dfh_build_shared_native()`
# @used-by :func:`Df.Harness.lib.native_codex_plan.dfh_install_native_profiles()`
def dfh_retire_shared_opencode_roles(plan: Any, primary: Path, state: dict) -> None:
	active_shared = {dfh_absolute(p) for p in plan.shared}
	valid_dirs = {dfh_absolute(cand) / 'platforms/opencode/agents' for cand in (primary, *dfh_relocated_primaries(primary))}
	for raw_path, owned in (state.get('shared') or {}).items():
		path = dfh_absolute(raw_path)
		skip = raw_path in plan.removed_shared or path in active_shared or path.parent not in valid_dirs or '.md' != path.suffix or (not re.fullmatch('[A-Za-z0-9_-]+', path.stem))
		if not skip and _retire_owned_oc_file(plan, path, owned, 'shared OpenCode role'):
			plan.removed_shared.add(raw_path)
			plan.removed_shared.add(str(path))
