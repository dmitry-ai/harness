# 2026-12-25 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-25 "Open Df.Apps architecture boundaries and implement AppRegistry microkernel loader": https://github.com/dmitry-ai/harness/issues/913
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
import importlib
import json
import os
import time
class AppRegistry:
	__ALLOWED_SLUG_CHARS = frozenset('abcdefghijklmnopqrstuvwxyz0123456789_-')
	__BOUNDARY_CACHE: dict[str, Path] = {}
	__MANIFEST_CACHE: dict[tuple[str, str], tuple[tuple[int, int], dict[str, Any]]] = {}
	__PROJECT_APPS_CACHE: dict[str, tuple[int, tuple[int, int], tuple[str, ...]]] = {}
	__STAT_TTL_NS = 25_000_000
	# @used-by :meth:`AppRegistry.aspect_specs_for_apps()`
	@staticmethod
	def __build_aspect_spec(item: Mapping[str, Any]) -> Any:
		from Df.Harness.Aspect.AspectSpec import AspectSpec
		from Df.Harness.Aspect.Polarity import Polarity
		from Df.Harness.Aspect.Stage import Stage
		raw_tools = item.get('tool_selector')
		tools = frozenset((str(t).strip() for t in raw_tools if str(t).strip())) if isinstance(raw_tools, Sequence) and (not isinstance(raw_tools, (bytes, str))) else None
		stages = frozenset((Stage(str(s).strip().upper()) for s in (item.get('stages') or ()) if str(s).strip()))
		raw_surfs = item.get('allowed_surfaces')
		surfs = frozenset({'any'}) if None is raw_surfs else frozenset((str(s).strip() for s in raw_surfs if str(s).strip()))
		return AspectSpec(allowed_surfaces=surfs, class_name=str(item['class_name']).strip(), default_lifetime=str(item.get('default_lifetime') or 'turn').strip(), id=str(item['id']).strip(), module_path=str(item['module_path']).strip(), polarity=Polarity(str(item['polarity']).strip().upper()), priority=int(item.get('priority', 100)), ratchet_legacy=bool(item.get('ratchet_legacy', False)), rule_ref=str(item['rule_ref']).strip(), stages=stages, tool_selector=tools, waivable=bool(item.get('waivable', False)))
	# @used-by :meth:`AppRegistry.rule_dirs_for_root()`
	# @used-by :meth:`AppRegistry.skill_dirs_for_root()`
	@staticmethod
	def __confined_app_subdir(aroot: Path, app_id: str, rel_raw: str) -> Path | None:
		app_base = (aroot / app_id).resolve()
		cand = (app_base / rel_raw).resolve()
		if not cand.is_relative_to(app_base):
			raise ValueError(f'Application {app_id!r} path {rel_raw!r} escapes {app_base}')
		return cand if cand.is_dir() else None
	# @used-by :meth:`AppRegistry.active_app_ids_for_payload()`
	@staticmethod
	def __extract_payload_paths(payload: Mapping[str, Any] | None) -> tuple[Path, ...]:
		cands: list[Path] = []
		if isinstance(payload, Mapping):
			cwd = str(payload.get('cwd') or '').strip()
			if cwd:
				cands.append(Path(cwd))
			ws = payload.get('workspacePaths')
			if isinstance(ws, list):
				cands.extend((Path(w.strip()) for w in ws if isinstance(w, str) and w.strip()))
			tc = payload.get('toolCall')
			args = tc.get('args') if isinstance(tc, Mapping) and isinstance(tc.get('args'), Mapping) else {}
			raw_p = str(args.get('Path') or args.get('TargetFile') or args.get('AbsolutePath') or args.get('path') or '').strip()
			if raw_p:
				tp = Path(raw_p)
				cands.append((Path(cwd) / tp) if cwd and (not tp.is_absolute()) else tp)
		return tuple(cands)
	# @used-by :meth:`AppRegistry.__resolve_direct_apps()`
	@classmethod
	def __find_workspace_boundary(cls, abs_key: str) -> Path | None:
		cached = cls.__BOUNDARY_CACHE.get(abs_key)
		if None is not cached:
			r: Path | None = cached
		else:
			p = Path(abs_key)
			cur = p if p.is_dir() else p.parent
			r = cls.__walk_workspace_boundary(cur)
			if None is not r:
				cls.__BOUNDARY_CACHE[abs_key] = r
		return r
	# @used-by :meth:`AppRegistry.__walk_workspace_boundary()`
	@staticmethod
	def __is_inside_agent_worktree(anc: Path) -> bool:
		parts = anc.parts
		return any((('\ua616', 'data', 'worktrees') == (parts[i], parts[i + 1].lower(), parts[i + 2].lower()) for i in range(len(parts) - 3)))
	# @used-by :meth:`AppRegistry.__load_manifest()`
	# @used-by :meth:`AppRegistry.__read_apps_tuple()`
	@classmethod
	def __is_valid_app_id(cls, raw: Any) -> bool:
		s = str(raw).strip() if isinstance(raw, str) else ''
		return bool(s) and s[0].isalnum() and all((ch in cls.__ALLOWED_SLUG_CHARS for ch in s))
	# @used-by :meth:`AppRegistry.aspect_specs_for_apps()`
	# @used-by :meth:`AppRegistry.load_symbol()`
	# @used-by :meth:`AppRegistry.rule_dirs_for_root()`
	# @used-by :meth:`AppRegistry.skill_dirs_for_root()`
	@classmethod
	def __load_manifest(cls, app_id: str, primary: Path | str | None) -> dict[str, Any]:
		if not cls.__is_valid_app_id(app_id):
			r: dict[str, Any] = {}
		else:
			aroot = cls.apps_root(primary)
			mpath = aroot / app_id / 'app.json'
			if not mpath.is_file():
				r = {}
			else:
				st = mpath.stat()
				sig, key = ((st.st_mtime_ns, st.st_size), (aroot.as_posix(), app_id))
				cached = cls.__MANIFEST_CACHE.get(key)
				if None is not cached and sig == cached[0]:
					r = cached[1]
				else:
					doc = json.loads(mpath.read_text(encoding='utf-8'))
					r = doc if isinstance(doc, dict) else {}
					cls.__MANIFEST_CACHE[key] = (sig, r)
		return r
	# @used-by :meth:`AppRegistry.__resolve_direct_apps()`
	@classmethod
	def __parse_apps_from_boundary(cls, abs_key: str, boundary: Path) -> tuple[tuple[str, ...], bool]:
		b_str = str(boundary)
		apps, ok = cls.__stat_apps_file(os.path.join(b_str, '\ua616', 'project.json'))
		if ok:
			r: tuple[tuple[str, ...], bool] = (apps, True)
		else:
			apps2, ok2 = cls.__stat_apps_file(os.path.join(b_str, '_', '\ua616', 'project.json'))
			if ok2 or os.path.isdir(b_str):
				r = (apps2, True)
			else:
				cls.__BOUNDARY_CACHE.pop(abs_key, None)
				r = ((), False)
		return r
	# @used-by :meth:`AppRegistry.__stat_apps_file()`
	@classmethod
	def __read_apps_tuple(cls, p_str: str, sig: tuple[int, int], now_ns: int) -> tuple[str, ...]:
		try:
			doc = json.loads(Path(p_str).read_text(encoding='utf-8'))
			raw = doc.get('apps') if isinstance(doc, Mapping) else None
			r = tuple(dict.fromkeys((s.strip() for s in raw if cls.__is_valid_app_id(s)))) if isinstance(raw, list) else ()
			cls.__PROJECT_APPS_CACHE[p_str] = (now_ns, sig, r)
		except (OSError, ValueError):
			r = ()
		return r
	# @used-by :meth:`AppRegistry.active_app_ids()`
	# @used-by :meth:`AppRegistry.active_app_ids_for_repo()`
	@classmethod
	def __resolve_direct_apps(cls, root: Path | str | None) -> tuple[tuple[str, ...], bool]:
		r: tuple[tuple[str, ...], bool] = ((), False)
		if None is not root and str(root).strip():
			abs_key = str(root) if isinstance(root, Path) and root.is_absolute() else os.path.abspath(str(root))
			boundary = cls.__find_workspace_boundary(abs_key)
			if None is not boundary:
				r = cls.__parse_apps_from_boundary(abs_key, boundary)
		return r
	# @used-by :meth:`AppRegistry.__parse_apps_from_boundary()`
	@classmethod
	def __stat_apps_file(cls, p_str: str) -> tuple[tuple[str, ...], bool]:
		now_ns = time.monotonic_ns()
		cached = cls.__PROJECT_APPS_CACHE.get(p_str)
		if None is not cached and cls.__STAT_TTL_NS > (now_ns - cached[0]):
			r: tuple[tuple[str, ...], bool] = (cached[2], True)
		else:
			try:
				st = os.stat(p_str)
			except OSError:
				cls.__PROJECT_APPS_CACHE.pop(p_str, None)
				r = ((), False)
			else:
				sig = (st.st_mtime_ns, st.st_size)
				if None is not cached and sig == cached[1]:
					cls.__PROJECT_APPS_CACHE[p_str] = (now_ns, sig, cached[2])
					r = (cached[2], True)
				else:
					r = (cls.__read_apps_tuple(p_str, sig, now_ns), True)
		return r
	# @used-by :meth:`AppRegistry.__find_workspace_boundary()`
	@classmethod
	def __walk_workspace_boundary(cls, cur: Path) -> Path | None:
		r: Path | None = None
		for anc in (cur, *cur.parents):
			if '\ua616' == anc.name:
				continue
			if (anc / '\ua616/project.json').is_file() or (anc / '_/\ua616/project.json').is_file() or (anc / '\ua616').is_dir() or (anc / '_/\ua616').is_dir():
				r = anc
				break
			if (anc / '.agents').is_dir() and (not cls.__is_inside_agent_worktree(anc)):
				r = anc
				break
		return r
	# @used-by :meth:`AppRegistry.active_app_ids_for_repo()`
	# @used-by :meth:`AppRegistry.rule_dirs_for_root()`
	# @used-by :meth:`AppRegistry.skill_dirs_for_root()`
	# @used-by :meth:`Df.Harness.Config.NativeBuilder.NativeBuilder.__prepare_codex_outputs()`
	# @used-by :meth:`test_app_registry_and_boundaries.AppRegistryAndBoundariesTests.test_01_app_registry_selective_loading_and_aspect_roundtrip()`
	# @used-by :meth:`test_app_registry_and_boundaries.AppRegistryAndBoundariesTests.test_06_round1_registry_roundtrip_and_confinement()`
	@classmethod
	def active_app_ids(cls, root: Path | str | None) -> tuple[str, ...]:
		return cls.__resolve_direct_apps(root)[0]
	# @used-by :meth:`test_app_registry_and_boundaries.AppRegistryAndBoundariesTests.test_01_app_registry_selective_loading_and_aspect_roundtrip()`
	@classmethod
	def active_app_ids_for_payload(cls, payload: Mapping[str, Any] | None) -> tuple[str, ...]:
		found: list[str] = []
		for cand in cls.__extract_payload_paths(payload):
			for aid in cls.active_app_ids_for_repo(cand):
				if aid not in found:
					found.append(aid)
		return tuple(found)
	# @used-by :meth:`AppRegistry.active_app_ids_for_payload()`
	# @used-by :meth:`AppRegistry.merged_registry_for_root()`
	# @used-by :meth:`test_app_registry_and_boundaries.AppRegistryAndBoundariesTests.test_07_round1_codex_publish_and_latency_budget()`
	@classmethod
	def active_app_ids_for_repo(cls, repo: Path | str | None) -> tuple[str, ...]:
		direct, hit_boundary = cls.__resolve_direct_apps(repo)
		if direct or hit_boundary or None is repo or (not str(repo).strip()):
			r = direct
		else:
			from Df.Harness.Arch.RepoOwnerResolver import RepoOwnerResolver
			owner = RepoOwnerResolver.resolve_repo_owner(repo, allow_registry_scan=False, standalone_fallback=False)
			r = cls.active_app_ids(owner) if None is not owner else ()
		return r
	# @used-by :meth:`AppRegistry.__load_manifest()`
	# @used-by :meth:`AppRegistry.rule_dirs_for_root()`
	# @used-by :meth:`AppRegistry.skill_dirs_for_root()`
	@classmethod
	def apps_root(cls, primary: Path | str | None=None) -> Path:
		if None is not primary:
			r = Path(primary).resolve() / 'apps'
		else:
			local_apps = Path(__file__).resolve().parents[4] / 'apps'
			if local_apps.is_dir():
				r = local_apps
			else:
				from Df.Harness.lib.path_resolve import dfh_var_value
				r = Path(dfh_var_value('HARNESS_CODE')).resolve() / 'apps'
		return r
	# @used-by :meth:`AppRegistry.merged_registry_for_root()`
	# @used-by :meth:`AppRegistry.sub_registry_for_apps()`
	# @used-by :meth:`test_app_registry_and_boundaries.AppRegistryAndBoundariesTests.test_01_app_registry_selective_loading_and_aspect_roundtrip()`
	# @used-by :meth:`test_app_registry_and_boundaries.AppRegistryAndBoundariesTests.test_06_round1_registry_roundtrip_and_confinement()`
	@classmethod
	def aspect_specs_for_apps(cls, app_ids: Sequence[str], *, primary: Path | str | None=None) -> tuple[Any, ...]:
		specs: list[Any] = []
		for aid in dict.fromkeys(app_ids):
			manifest = cls.__load_manifest(aid, primary)
			for item in manifest.get('aspects') or ():
				if isinstance(item, Mapping):
					specs.append(cls.__build_aspect_spec(item))
		return tuple(specs)
	# @used-by :meth:`test_app_registry_and_boundaries.AppRegistryAndBoundariesTests.test_01_app_registry_selective_loading_and_aspect_roundtrip()`
	@classmethod
	def load_symbol(cls, app_id: str, entrypoint_key: str, *, primary: Path | str | None=None) -> Any:
		manifest = cls.__load_manifest(app_id, primary)
		eps = manifest.get('entrypoints')
		target = str(eps.get(entrypoint_key) or '').strip() if isinstance(eps, Mapping) else ''
		if ':' not in target:
			raise KeyError(f'Missing entrypoint {entrypoint_key!r} in app {app_id!r}')
		mod_name, attr_name = target.split(':', 1)
		mod = importlib.import_module(mod_name.strip())
		return getattr(mod, attr_name.strip())
	# @used-by :meth:`test_app_registry_and_boundaries.AppRegistryAndBoundariesTests.test_01_app_registry_selective_loading_and_aspect_roundtrip()`
	# @used-by :meth:`test_app_registry_and_boundaries.AppRegistryAndBoundariesTests.test_06_round1_registry_roundtrip_and_confinement()`
	@classmethod
	def merged_registry_for_root(cls, root: Path | str | None, base_registry: Any=None, *, primary: Path | str | None=None) -> Any:
		from Df.Harness.Aspect.AspectCatalog import AspectCatalog
		from Df.Harness.Aspect.AspectRegistry import AspectRegistry
		base = base_registry if None is not base_registry else AspectCatalog.default_registry()
		app_ids = cls.active_app_ids_for_repo(root)
		if not app_ids:
			r = base
		else:
			extra = cls.aspect_specs_for_apps(app_ids, primary=primary)
			if not extra:
				r = base
			else:
				merged = AspectRegistry()
				for spec in (*base.all_specs(), *extra):
					merged.register(spec)
				r = merged
		return r
	# @used-by :meth:`AppRegistry.rule_files_for_root()`
	# @used-by :meth:`test_app_registry_and_boundaries.AppRegistryAndBoundariesTests.test_06_round1_registry_roundtrip_and_confinement()`
	@classmethod
	def rule_dirs_for_root(cls, root: Path | str | None, primary: Path | str | None=None) -> tuple[Path, ...]:
		app_ids = cls.active_app_ids(root)
		out: list[Path] = []
		if app_ids:
			aroot = cls.apps_root(primary)
			for aid in app_ids:
				rel = str(cls.__load_manifest(aid, primary).get('rules_dir') or 'rules').strip()
				rdir = cls.__confined_app_subdir(aroot, aid, rel)
				if None is not rdir:
					out.append(rdir)
		return tuple(out)
	# @used-by :func:`Df.Harness.lib.config_codex._run_codex_project_publish()`
	# @used-by :func:`Df.Harness.lib.config_codex.dfh_project_rule_paths()`
	# @used-by :meth:`Df.Harness.Config.NativeBuilder.NativeBuilder.run()`
	# @used-by :meth:`test_app_registry_and_boundaries.AppRegistryAndBoundariesTests.test_01_app_registry_selective_loading_and_aspect_roundtrip()`
	@classmethod
	def rule_files_for_root(cls, root: Path | str | None, primary: Path | str | None=None) -> tuple[Path, ...]:
		files: list[Path] = []
		for rdir in cls.rule_dirs_for_root(root, primary):
			files.extend(sorted(rdir.glob('*.md')))
		return tuple(files)
	# @used-by :meth:`test_app_registry_and_boundaries.AppRegistryAndBoundariesTests.test_01_app_registry_selective_loading_and_aspect_roundtrip()`
	@classmethod
	def skill_dirs_for_root(cls, root: Path | str | None, primary: Path | str | None=None) -> tuple[Path, ...]:
		app_ids = cls.active_app_ids(root)
		out: list[Path] = []
		if app_ids:
			aroot = cls.apps_root(primary)
			for aid in app_ids:
				rel = str(cls.__load_manifest(aid, primary).get('skills_dir') or 'skills').strip()
				sdir = cls.__confined_app_subdir(aroot, aid, rel)
				if None is not sdir:
					out.append(sdir)
		return tuple(out)
	# @used-by :meth:`test_app_registry_and_boundaries.AppRegistryAndBoundariesTests.test_01_app_registry_selective_loading_and_aspect_roundtrip()`
	@classmethod
	def sub_registry_for_apps(cls, app_ids: Sequence[str], *, primary: Path | str | None=None) -> Any:
		from Df.Harness.Aspect.AspectRegistry import AspectRegistry
		reg = AspectRegistry()
		for spec in cls.aspect_specs_for_apps(app_ids, primary=primary):
			reg.register(spec)
		return reg
