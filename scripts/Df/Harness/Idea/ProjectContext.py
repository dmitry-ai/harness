# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, ClassVar
from Df.Harness.Idea.PropertiesResolver import PropertiesResolver
from Df.Harness.Path.ProjectPaths import ProjectPaths
from Df.Harness.lib.path_resolve import dfh_load_registry
from Df.Harness.lib.path_schema import dfh_discover_overlay_file
import json
import os
import re
# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
@dataclass(frozen=True)
class ProjectContext:
	root: Path
	app_configs: dict[str, dict[str, Any]] = field(default_factory=dict)
	code_repos: tuple[Path, ...] = ()
	environments: dict[str, Any] = field(default_factory=dict)
	existing_instances: tuple[Path, ...] = ()
	idea_macros: dict[str, str] = field(default_factory=dict)
	instance_names: dict[str, str] = field(default_factory=dict)
	paths_overlay: dict[str, Any] = field(default_factory=dict)
	project_config: dict[str, Any] = field(default_factory=dict)
	resolved_paths: dict[str, str] = field(default_factory=dict)
	server_roots: tuple[Path, ...] = ()
	software_repo: Path | None = None
	website_roots: tuple[Path, ...] = ()
	__INSTANCE_RE = re.compile(r'^.+--(\d+)$')
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	__PATHS_CACHE: ClassVar[dict[tuple[int, str, str, int, int], ProjectPaths]] = {}
	__SKIP_DIRS = frozenset({'.git', 'generated', 'node_modules', 'pub', 'snapshots', 'var', 'vendor'})
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`Df.Harness.Idea.MagentoHelper.MagentoHelper.__json_schema_paths()`
	# @used-by :meth:`Df.Harness.Idea.MagentoHelper.MagentoHelper.audit_v2_layout()`
	# @used-by tests/241–260/254.py::T254::t9
	# @used-by tests/41–60/48.py::T48::t3
	def app_config(self, app_id: str) -> dict[str, Any]:
		return self.app_configs.get(app_id, {})
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`Df.Harness.Idea.Profile.GenericProfile.GenericProfile.module_specs()`
	# @used-by :meth:`Df.Harness.Idea.Profile.ServerProfile.ServerProfile.module_specs()`
	# @used-by :meth:`Df.Harness.Idea.ProjectDetector.ProjectDetector.detect()`
	# @used-by :meth:`Df.Harness.Idea.WorkspaceGenerator.WorkspaceGenerator.__resolve_slug_prefix()`
	# @used-by :meth:`Df.Harness.Idea.WorkspaceGenerator.WorkspaceGenerator.__resolve_title_prefix()`
	@property
	def project_name(self) -> str:
		return self.root.name
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`Df.Harness.Idea.Profile.MagentoProfile.MagentoProfile.macros()`
	# @used-by :meth:`Df.Harness.Idea.Profile.MagentoProfile.MagentoProfile.root_excludes()`
	# @used-by :meth:`Df.Harness.Idea.Profile.ServerProfile.ServerProfile.macros()`
	# @used-by tests/41–60/48.py::T48::t7
	def rel_posix(self, path: Path) -> str:
		# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
		return Path(os.path.abspath(path)).relative_to(self.root).as_posix()
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`ProjectContext.__find_website_roots()`
	@staticmethod
	def __declared_website_roots(root: Path, ppaths: ProjectPaths | None, w_dir: Path) -> list[Path]:
		found: list[Path] = []
		for cand in ProjectContext.__overlay_website_candidates(ppaths, w_dir):
			res = cand.resolve()
			if res.is_dir() and res.is_relative_to(root) and res not in found:
				found.append(res)
		return found
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`ProjectContext.scan()`
	@staticmethod
	def __find_instances(idea_dir: Path) -> tuple[tuple[Path, ...], dict[str, str]]:
		items: list[tuple[int, Path]] = []
		names: dict[str, str] = {}
		if idea_dir.is_dir():
			for child in idea_dir.iterdir():
				m = ProjectContext.__INSTANCE_RE.match(child.name) if child.is_dir() else None
				if None is not m and (child / '.idea').is_dir():
					items.append((int(m.group(1)), child))
					nf = child / '.idea/.name'
					if nf.is_file():
						names[child.name] = nf.read_text(encoding='utf-8-sig', errors='replace').strip()
		items.sort(key=lambda pair: (pair[0], pair[1].name))
		return (tuple((pair[1] for pair in items)), names)
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`ProjectContext.scan()`
	@staticmethod
	def __find_server_roots(s_dir: Path) -> tuple[Path, ...]:
		found: list[Path] = []
		if s_dir.is_dir():
			for child in sorted(s_dir.iterdir()):
				# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
				if ProjectContext.__is_server_node(child):
					found.append(child)
				elif child.is_dir() and (not child.name.startswith('.')):
					found.extend((sub for sub in sorted(child.iterdir()) if ProjectContext.__is_server_node(sub)))
			if not found and (s_dir / '.git').exists():
				found.append(s_dir)
		return tuple(found)
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`ProjectContext.__find_website_roots()`
	@staticmethod
	def __find_site_leaf(site_dir: Path) -> list[Path]:
		found: list[Path] = []
		direct_code = site_dir / '⛯'
		# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
		if direct_code.is_dir():
			found.append(direct_code)
		for child in sorted(site_dir.iterdir(), reverse=True):
			if child.is_dir() and child.name not in ProjectContext.__SKIP_DIRS and (child / '⛯').is_dir():
				found.append(child / '⛯')
		return found
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`ProjectContext.scan()`
	@staticmethod
	def __find_website_roots(root: Path, w_dir: Path, ppaths: ProjectPaths | None) -> tuple[Path, ...]:
		found = ProjectContext.__declared_website_roots(root, ppaths, w_dir)
		if w_dir.is_dir():
			direct = w_dir / '⛯'
			# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
			if direct.is_dir() and direct not in found:
				found.append(direct)
			for site_dir in sorted(w_dir.iterdir()):
				if site_dir.is_dir() and '⛯' != site_dir.name and site_dir.name not in ProjectContext.__SKIP_DIRS:
					for leaf in ProjectContext.__find_site_leaf(site_dir):
						if leaf not in found:
							found.append(leaf)
		return tuple(found)
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`ProjectContext.__find_server_roots()`
	@staticmethod
	def __is_server_node(path: Path) -> bool:
		return path.is_dir() and (not path.name.startswith('.')) and ((path / '.git').exists() or (path / 'etc').is_dir())
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`ProjectContext.scan()`
	@staticmethod
	def __load_app_configs(root: Path) -> dict[str, dict[str, Any]]:
		# 2027-01-02
		# "Unify V3 path profiles, ProjectInitializer provisioning, and IDEA V3 metadata loading (Slice A1)":
		# https://github.com/dmitry-ai/harness/issues/1703
		v3_apps = root / 'ꘖ/Ⰿ/♕/apps'
		apps_dir = v3_apps if v3_apps.is_dir() else (root / 'ꘖ/apps')
		out: dict[str, dict[str, Any]] = {}
		if apps_dir.is_dir():
			for child in sorted(apps_dir.iterdir()):
				cfg = child / 'config.json'
				if child.is_dir() and cfg.is_file():
					loaded = ProjectContext.__load_json_first(child, ('config.json',))
					if loaded:
						out[child.name] = loaded
		return out
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`ProjectContext.scan()`
	@staticmethod
	def __load_idea_properties(root: Path) -> dict[str, str]:
		props_p = root / '.idea/.properties'
		r: dict[str, str] = {}
		if props_p.is_file():
			try:
				r = PropertiesResolver.parse_file(props_p)
			except (OSError, ValueError):
				r = {}
		return r
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`ProjectContext.__load_app_configs()`
	# @used-by :meth:`ProjectContext.scan()`
	@staticmethod
	def __load_json_first(root: Path, rels: tuple[str, ...]) -> dict[str, Any]:
		r: dict[str, Any] = {}
		for rel in rels:
			cand = root / rel
			if cand.is_file():
				try:
					loaded = json.loads(cand.read_text(encoding='utf-8-sig'))
				except (OSError, ValueError):
					loaded = {}
				if isinstance(loaded, dict):
					r = loaded
					break
		return r
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`ProjectContext.scan()`
	@staticmethod
	def __load_project_paths(root: Path) -> ProjectPaths | None:
		# 2027-01-02
		# "Unify V3 path profiles, ProjectInitializer provisioning, and IDEA V3 metadata loading (Slice A1)":
		# https://github.com/dmitry-ai/harness/issues/1703
		r: ProjectPaths | None = None
		try:
			reg = dfh_load_registry()
			ov_file = dfh_discover_overlay_file(root, reg, _resolved_root=True)
			if None is not ov_file:
				st = ov_file.stat()
				key = (id(reg), root.as_posix(), ov_file.as_posix(), st.st_mtime_ns, st.st_size)
				r = ProjectContext.__PATHS_CACHE.get(key)
				if None is r:
					r = ProjectPaths(root, registry=reg, _register_links=False)
					if 64 <= len(ProjectContext.__PATHS_CACHE):
						ProjectContext.__PATHS_CACHE.clear()
					ProjectContext.__PATHS_CACHE[key] = r
		except (OSError, ValueError):
			r = None
		return r
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`ProjectContext.__declared_website_roots()`
	@staticmethod
	def __overlay_website_candidates(ppaths: ProjectPaths | None, w_dir: Path) -> list[Path]:
		cands: list[Path] = []
		if None is not ppaths:
			if 'client_code_dir' in ppaths.paths_str:
				cands.append(Path(ppaths.paths_str['client_code_dir']))
			if 'website_snapshot_dir' in ppaths.paths_str:
				cands.append(Path(ppaths.paths_str['website_snapshot_dir']) / '⛯')
			w_res = w_dir.resolve()
			cands.extend((repo for repo in ppaths.code_repos if '⛯' == repo.name and repo.is_relative_to(w_res)))
		return cands
	# 2026-12-27 "Implement core Df.Harness.Idea profile kernel foundation": https://github.com/dmitry-ai/harness/issues/1005
	# @used-by :meth:`Df.Harness.Idea.ProjectDetector.ProjectDetector.detect_context()`
	# @used-by tests/241–260/254.py::T254::t9
	# @used-by tests/41–60/48.py::T48::t10
	# @used-by tests/41–60/48.py::T48::t3
	# @used-by tests/41–60/48.py::T48::t4
	# @used-by tests/41–60/48.py::T48::t5
	# @used-by tests/41–60/48.py::T48::t7
	# @used-by tests/41–60/48.py::T48::t8
	# @used-by tests/41–60/48.py::T48::t9
	# @used-by tests/41–60/49.py::T49::t1
	# @used-by tests/41–60/49.py::T49::t10
	# @used-by tests/41–60/49.py::T49::t11
	# @used-by tests/41–60/49.py::T49::t2
	# @used-by tests/41–60/49.py::T49::t3
	# @used-by tests/41–60/49.py::T49::t6
	# @used-by tests/41–60/49.py::T49::t8
	# @used-by tests/41–60/49.py::T49::t9
	# @used-by tests/41–60/59.py::T59::t11
	# @used-by tests/41–60/59.py::T59::t5
	# @used-by tests/41–60/59.py::T59::t8
	@classmethod
	def scan(cls, root: str | Path) -> ProjectContext:
		root_p = Path(root).resolve()
		soft_dir = root_p / 'Ⰿ/≻/♕/⛯'
		# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
		ppaths = cls.__load_project_paths(root_p)
		# 2027-01-02
		# "Unify V3 path profiles, ProjectInitializer provisioning, and IDEA V3 metadata loading (Slice A1)":
		# https://github.com/dmitry-ai/harness/issues/1703
		overlay = dict(ppaths.overlay) if None is not ppaths and ppaths.overlay else cls.__load_json_first(root_p, ('ꘖ/Ⰿ/♕/paths.json', 'ꘖ/paths.json', '.agents/paths.json', '_/ꘖ/paths.json'))
		instances, names = cls.__find_instances(root_p / '.idea')
		sw_repo = soft_dir if (soft_dir / '.git').exists() else None
		code_repos = ppaths.code_repos if None is not ppaths else ()
		res_paths = dict(ppaths.paths_str) if None is not ppaths else {}
		envs = cls.__load_json_first(root_p, ('ꘖ/Ⰿ/♕/environments.json', 'ꘖ/environments.json'))
		proj_cfg = cls.__load_json_first(root_p, ('ꘖ/Ⰿ/♕/project.json', 'ꘖ/project.json'))
		return cls(root=root_p, app_configs=cls.__load_app_configs(root_p), code_repos=code_repos, environments=envs, existing_instances=instances, idea_macros=cls.__load_idea_properties(root_p), instance_names=names, paths_overlay=overlay, project_config=proj_cfg, resolved_paths=res_paths, server_roots=cls.__find_server_roots(soft_dir / '𝐒'), software_repo=sw_repo, website_roots=cls.__find_website_roots(root_p, soft_dir / '𝐖', ppaths))