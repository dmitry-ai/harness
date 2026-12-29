# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Sequence
from pathlib import Path
from typing import Any
from Df.Harness.App.AppRegistry import AppRegistry
from Df.Harness.lib.config_blocks import dfh_has_linked_ancestor, dfh_is_linked_path, dfh_load_discovery_manifest, dfh_project_discovery_entries
from Df.Harness.lib.path_resolve import dfh_project_paths, dfh_relocated_harness_code_dirs
from Df.Harness.lib.storage import dfh_replace_bytes
import json
import os
# 2026-12-27
# "Extract WorkspaceManifestSyncer to unify workspace manifest sync across ProjectConfigurator and NativeBuilder":
# https://github.com/dmitry-ai/harness/issues/1152
class WorkspaceManifestSyncer:
	DEFAULT_KINDS = ('rules', 'skills')
	# 2026-12-27
	# "Extract WorkspaceManifestSyncer to unify workspace manifest sync across ProjectConfigurator and NativeBuilder":
	# https://github.com/dmitry-ai/harness/issues/1152
	# @used-by :meth:`Df.Harness.Config.NativeBuilder.NativeBuilder.__sync_workspace_manifests()`
	# @used-by :meth:`Df.Harness.Upwork.ProjectConfigurator.ProjectConfigurator.__sync_manifests()`
	# @used-by tests/1–20/8.py::T8::t10
	# @used-by tests/1–20/8.py::T8::t11
	def __init__(self, root: str | Path, primary: str | Path, *, agents_dir: str | Path | None=None, check: bool=False) -> None:
		self.__raw_root, self.__root, self.__primary = (Path(os.path.abspath(root)), Path(root).resolve(), Path(primary).resolve())
		self.__agents_dir = Path(os.path.abspath(agents_dir)) if None is not agents_dir else None
		self.__check = bool(check)
	# 2026-12-27
	# "Extract WorkspaceManifestSyncer to unify workspace manifest sync across ProjectConfigurator and NativeBuilder":
	# https://github.com/dmitry-ai/harness/issues/1152
	# @used-by :meth:`WorkspaceManifestSyncer.__sync_kind()`
	def __expected_entries(self, agents: Path, kind: str) -> list[dict[str, str]]:
		expected = dfh_project_discovery_entries(self.__primary, kind, require_dir=True)
		if 'rules' == kind and (not (agents / 'rules').is_dir()):
			expected = [e for e in expected if {'path': 'rules'} != e]
		app_dirs = AppRegistry.rule_dirs_for_root(self.__root, self.__primary) if 'rules' == kind else (AppRegistry.skill_dirs_for_root(self.__root, self.__primary) if 'skills' == kind else ())
		for d in app_dirs:
			entry = {'path': d.as_posix()}
			if entry not in expected:
				expected.append(entry)
		return expected
	# 2026-12-27
	# "Extract WorkspaceManifestSyncer to unify workspace manifest sync across ProjectConfigurator and NativeBuilder":
	# https://github.com/dmitry-ai/harness/issues/1152
	# @used-by :meth:`WorkspaceManifestSyncer.sync()`
	def __resolve_agents_dir(self) -> Path:
		if None is not self.__agents_dir:
			r = self.__agents_dir
		else:
			pp = dfh_project_paths(self.__root, exact_root=True)
			r = self.__raw_root / '.agents' if (not dfh_is_linked_path(pp.agents_config_dir)) and pp.agents_config_dir.resolve() == self.__primary else Path(os.path.abspath(pp.agents_config_dir))
		return r
	# 2026-12-27
	# "Extract WorkspaceManifestSyncer to unify workspace manifest sync across ProjectConfigurator and NativeBuilder":
	# https://github.com/dmitry-ai/harness/issues/1152
	# @used-by :meth:`WorkspaceManifestSyncer.__sync_kind()`
	def __sync_existing_manifest(self, path: Path, kind: str, expected: list[dict[str, str]], prune_ctx: tuple[set[str], tuple[Path, ...], set[str]]) -> tuple[list[dict[str, str]], list[str]]:
		relocated_shared, apps_roots, expected_norm = prune_ctx
		existing = dfh_load_discovery_manifest(path, missing_ok=False, entries_error=f'Native manifest needs an entries list; preserved: {path}')
		orig = existing.get('entries', [])
		cur = [e for e in orig if not self.__is_stale_entry(e, relocated_shared, apps_roots, expected_norm)]
		cur_norm = {os.path.normcase(os.path.abspath(e['path'])) for e in cur if isinstance(e, dict) and {'path'} == set(e) and isinstance(e.get('path'), str) and Path(e['path']).is_absolute()}
		missing = [entry for entry in expected if entry not in cur and (not (Path(entry['path']).is_absolute() and os.path.normcase(os.path.abspath(entry['path'])) in cur_norm))]
		if cur == orig and (not missing):
			r: tuple[list[dict[str, str]], list[str]] = ([], [])
		elif self.__check:
			r = ([{'file': str(path), 'message': f'Workspace {kind}.json manifest is stale; run build-native or configure'}], [])
		else:
			existing['entries'] = [*cur, *missing]
			dfh_replace_bytes(path, self.__json_bytes(existing))
			r = ([], [str(path)])
		return r
	# 2026-12-27
	# "Extract WorkspaceManifestSyncer to unify workspace manifest sync across ProjectConfigurator and NativeBuilder":
	# https://github.com/dmitry-ai/harness/issues/1152
	# @used-by :meth:`WorkspaceManifestSyncer.sync()`
	def __sync_kind(self, agents: Path, kind: str, relocated_codes: tuple[Path, ...], apps_roots: tuple[Path, ...]) -> tuple[list[dict[str, str]], list[str]]:
		path = agents / f'{kind}.json'
		if dfh_has_linked_ancestor(path):
			r: tuple[list[dict[str, str]], list[str]] = ([{'file': str(path), 'message': 'Linked native manifest preserved'}], [])
		else:
			expected = self.__expected_entries(agents, kind)
			if path.exists():
				expected_norm = {os.path.normcase(os.path.abspath(e['path'])) for e in expected if Path(e['path']).is_absolute()}
				relocated_shared = {os.path.normcase(os.path.abspath(rc / kind)) for rc in relocated_codes} - expected_norm
				r = self.__sync_existing_manifest(path, kind, expected, (relocated_shared, apps_roots, expected_norm))
			elif self.__check:
				r = ([{'file': str(path), 'message': f'Workspace {kind}.json manifest is missing; run build-native or configure'}], [])
			else:
				agents.mkdir(parents=True, exist_ok=True)
				dfh_replace_bytes(path, self.__json_bytes({'entries': expected}))
				r = ([], [str(path)])
		return r
	# 2026-12-27
	# "Extract WorkspaceManifestSyncer to unify workspace manifest sync across ProjectConfigurator and NativeBuilder":
	# https://github.com/dmitry-ai/harness/issues/1152
	# @used-by :meth:`Df.Harness.Config.NativeBuilder.NativeBuilder.__sync_workspace_manifests()`
	# @used-by :meth:`Df.Harness.Upwork.ProjectConfigurator.ProjectConfigurator.__sync_manifests()`
	# @used-by tests/1–20/8.py::T8::t10
	# @used-by tests/1–20/8.py::T8::t11
	def sync(self, relocated_codes: Sequence[Path] | None=None, *, kinds: Sequence[str]=DEFAULT_KINDS) -> dict[str, Any]:
		agents = self.__resolve_agents_dir()
		if None is not (dfh_has_linked_ancestor(self.__raw_root) or dfh_has_linked_ancestor(agents)):
			r: dict[str, Any] = {'issues': [{'file': str(agents), 'message': 'Configuration must be project-local; existing linked directory is preserved'}], 'valid': False, 'written': []}
		else:
			relocated = tuple((Path(rc) for rc in (dfh_relocated_harness_code_dirs(primary=self.__primary) if None is relocated_codes else relocated_codes)))
			apps_roots = tuple((Path(os.path.normcase(os.path.abspath(AppRegistry.apps_root(rc)))) for rc in (self.__primary, *relocated)))
			issues, written = ([], [])
			for kind in kinds:
				try:
					k_iss, k_wr = self.__sync_kind(agents, kind, relocated, apps_roots)
				except (ValueError, OSError) as exc:
					k_iss, k_wr = ([{'file': str(agents / f'{kind}.json'), 'message': str(exc)}], [])
				issues.extend(k_iss)
				written.extend(k_wr)
			r = {'issues': issues, 'valid': not issues, 'written': written}
		return r
	# 2026-12-27
	# "Extract WorkspaceManifestSyncer to unify workspace manifest sync across ProjectConfigurator and NativeBuilder":
	# https://github.com/dmitry-ai/harness/issues/1152
	# @used-by :meth:`WorkspaceManifestSyncer.__sync_existing_manifest()`
	@staticmethod
	def __is_stale_entry(entry: object, relocated_shared: set[str], apps_roots: tuple[Path, ...], expected_norm: set[str]) -> bool:
		r = False
		if isinstance(entry, dict) and {'path'} == set(entry) and isinstance(entry.get('path'), str):
			p = Path(entry['path'])
			if p.is_absolute():
				pn = os.path.normcase(os.path.abspath(p))
				r = pn in relocated_shared or (pn not in expected_norm and any((Path(pn).is_relative_to(ar) for ar in apps_roots)))
		return r
	# 2026-12-27
	# "Extract WorkspaceManifestSyncer to unify workspace manifest sync across ProjectConfigurator and NativeBuilder":
	# https://github.com/dmitry-ai/harness/issues/1152
	# @used-by :meth:`WorkspaceManifestSyncer.__sync_existing_manifest()`
	# @used-by :meth:`WorkspaceManifestSyncer.__sync_kind()`
	@staticmethod
	def __json_bytes(payload: dict[str, Any]) -> bytes:
		return (json.dumps(payload, ensure_ascii=False, indent=2) + '\n').encode('utf-8')