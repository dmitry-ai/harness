# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from contextlib import ExitStack
from pathlib import Path
from typing import Any
from Df.Harness.lib.storage import dfh_replace_bytes
import json
import posixpath
import re
import xml.etree.ElementTree as ET
import zipfile
# 2026-12-29
# "Add descriptor-closure IdeaPluginPruner and per-run idea.log verification":
# https://github.com/dmitry-ai/harness/issues/1264
class IdeaPluginPruner:
	CORE_ID = 'com.intellij'
	PHP_PLUGIN_ID = 'com.jetbrains.php'
	# 2026-12-31
	# "Filter IDEA inspection profiles by com.jetbrains.php and SQL descriptors":
	# https://github.com/dmitry-ai/harness/issues/1449
	SQL_PLUGIN_IDS = frozenset({'com.intellij.database', 'com.intellij.sql'})
	__LOADED_PHP_RE = re.compile(r'Loaded (?:bundled|custom) plugins:.*\(com\.jetbrains\.php,')
	__REQ_LOADINGS = frozenset({'embedded', 'required'})
	# 2026-12-29
	# "Add descriptor-closure IdeaPluginPruner and per-run idea.log verification":
	# https://github.com/dmitry-ai/harness/issues/1264
	# @used-by :meth:`IdeaPluginPruner.__discover_plugins()`
	@staticmethod
	def __collect_unit_jars(unit: Path) -> list[Path]:
		if unit.is_file() and '.jar' == unit.suffix.lower():
			r = [unit]
		elif unit.is_dir():
			lib_d = unit / 'lib'
			top = sorted((p for p in lib_d.glob('*.jar') if p.is_file()), key=lambda p: p.name.lower()) if lib_d.is_dir() else []
			mods = sorted((p for p in (lib_d / 'modules').glob('*.jar') if p.is_file()), key=lambda p: p.name.lower()) if (lib_d / 'modules').is_dir() else []
			r = [*top, *mods] or sorted((p for p in unit.glob('*.jar') if p.is_file()), key=lambda p: p.name.lower())
		else:
			r = []
		return r
	# 2026-12-29
	# "Add descriptor-closure IdeaPluginPruner and per-run idea.log verification":
	# https://github.com/dmitry-ai/harness/issues/1264
	# @used-by :meth:`IdeaPluginPruner.prepare_disabled_plugins()`
	@classmethod
	def __compute_closure(cls, plugins: dict[str, dict[str, Any]], providers: dict[str, str], seeds: set[str]) -> tuple[set[str], list[str]]:
		kept, errs, changed = (set(seeds), [], True)
		while changed:
			changed = False
			for pid in sorted(kept):
				if None is not (rec := plugins.get(pid)):
					active_deps = set(rec['required_deps'])
					for cond, cdeps in rec['cond_deps'].items():
						if providers.get(cond) in kept or cond in rec['local_provides']:
							active_deps.update(cdeps)
					changed = cls.__expand_deps((pid, rec), active_deps, (providers, kept, errs)) or changed
		return (kept, sorted(set(errs)))
	# 2026-12-29
	# "Add descriptor-closure IdeaPluginPruner and per-run idea.log verification":
	# https://github.com/dmitry-ai/harness/issues/1264
	# @used-by :meth:`IdeaPluginPruner.php_and_sql_inspection_ids()`
	# @used-by :meth:`IdeaPluginPruner.prepare_disabled_plugins()`
	@classmethod
	def __discover_plugins(cls, jb_home: Path, plugins_dir: Path | None, df_idea_jar: Path | None) -> tuple[dict[str, dict[str, Any]], str | None]:
		units: list[Path] = []
		for root in (jb_home / 'plugins', plugins_dir):
			if None is not root and root.is_dir():
				units.extend(sorted(root.iterdir(), key=lambda p: p.name.lower()))
		plugins, df_id = ({}, None)
		for u in units:
			jars = cls.__collect_unit_jars(u)
			if jars and None is not (rec := cls.__parse_plugin_unit(jars)):
				plugins[rec['id']] = rec
		if None is not df_idea_jar and df_idea_jar.is_file():
			if None is not (df_rec := cls.__parse_plugin_unit([df_idea_jar])):
				plugins[df_rec['id']] = df_rec
				df_id = df_rec['id']
		return (plugins, df_id)
	# 2026-12-29
	# "Add descriptor-closure IdeaPluginPruner and per-run idea.log verification":
	# https://github.com/dmitry-ai/harness/issues/1264
	# @used-by :meth:`IdeaPluginPruner.prepare_disabled_plugins()`
	@staticmethod
	def __enabled_profile_tools(profile_xml: Path | None) -> set[str]:
		r: set[str] = set()
		if None is not profile_xml and profile_xml.is_file():
			try:
				root = ET.parse(profile_xml).getroot()
				r = {c for el in root.iter('inspection_tool') if 'true' == str(el.attrib.get('enabled') or '').lower() and (c := str(el.attrib.get('class') or '').strip())}
			except (ET.ParseError, OSError):
				r = set()
		return r
	# 2026-12-29
	# "Add descriptor-closure IdeaPluginPruner and per-run idea.log verification":
	# https://github.com/dmitry-ai/harness/issues/1264
	# @used-by :meth:`IdeaPluginPruner.__compute_closure()`
	@staticmethod
	def __expand_deps(ctx: tuple[str, dict[str, Any]], deps: set[str], state: tuple[dict[str, str], set[str], list[str]]) -> bool:
		pid, rec = ctx
		providers, kept, errs = state
		added = False
		for dep in sorted(deps):
			if dep not in rec['provides'] and dep not in rec['local_provides']:
				owner = providers.get(dep)
				if None is owner:
					errs.append(f'Unresolved required dependency {dep!r} of plugin {pid!r}')
				elif owner not in kept:
					kept.add(owner)
					added = True
		return added
	# 2026-12-29
	# "Add descriptor-closure IdeaPluginPruner and per-run idea.log verification":
	# https://github.com/dmitry-ai/harness/issues/1264
	# @used-by :meth:`IdeaPluginPruner.__walk_descriptor()`
	@staticmethod
	def __extract_inspections(root: ET.Element, target: set[str]) -> None:
		for el in root.iter():
			if el.tag.rsplit('}', 1)[-1] in ('globalInspection', 'localInspection'):
				if (sn := str(el.attrib.get('shortName') or '').strip()):
					# 2026-12-31
					# "Filter IDEA inspection profiles by com.jetbrains.php and SQL descriptors":
					# https://github.com/dmitry-ai/harness/issues/1449
					target.update((sn, sn if sn.endswith('Inspection') else f'{sn}Inspection'))
				if (impl := str(el.attrib.get('implementationClass') or '').strip()):
					simple = impl.rsplit('.', 1)[-1].rsplit('$', 1)[-1]
					target.update((simple, simple[:-10]) if simple.endswith('Inspection') and 10 < len(simple) else (simple,))
	# 2026-12-29
	# "Add descriptor-closure IdeaPluginPruner and per-run idea.log verification":
	# https://github.com/dmitry-ai/harness/issues/1264
	# @used-by :meth:`IdeaPluginPruner.__walk_descriptor()`
	@staticmethod
	def __index_dependencies(root: ET.Element, dep_target: set[str]) -> None:
		for el in root.findall('depends'):
			if 'true' != str(el.attrib.get('optional') or '').lower() and (d := (el.text or '').strip()):
				dep_target.add(d)
		for deps_el in root.findall('dependencies'):
			for ch in deps_el:
				tag = ch.tag.rsplit('}', 1)[-1]
				if 'true' != str(ch.attrib.get('optional') or '').lower():
					val = str(ch.attrib.get('id' if 'plugin' == tag else 'name') or '').strip()
					if tag in ('module', 'plugin') and val:
						dep_target.add(val)
	# 2026-12-29
	# "Add descriptor-closure IdeaPluginPruner and per-run idea.log verification":
	# https://github.com/dmitry-ai/harness/issues/1264
	# @used-by :meth:`IdeaPluginPruner.prepare_disabled_plugins()`
	@classmethod
	def __index_providers(cls, plugins: dict[str, dict[str, Any]], jb_home: Path) -> dict[str, str]:
		providers: dict[str, str] = {}
		for pid, rec in plugins.items():
			for sym in rec['provides']:
				providers[sym] = pid
		pinfo = jb_home / 'product-info.json'
		if pinfo.is_file():
			try:
				doc = json.loads(pinfo.read_text(encoding='utf-8'))
				for item in (doc.get('layout') or () if isinstance(doc, Mapping) else ()):
					if isinstance(item, Mapping) and item.get('kind') in ('pluginAlias', 'productModuleV2') and (name := str(item.get('name') or '').strip()):
						providers.setdefault(name, cls.CORE_ID)
			except (OSError, ValueError):
				pass
		providers.setdefault(cls.CORE_ID, cls.CORE_ID)
		providers.setdefault('com.intellij.modules.platform', cls.CORE_ID)
		return providers
	# 2026-12-29
	# "Add descriptor-closure IdeaPluginPruner and per-run idea.log verification":
	# https://github.com/dmitry-ai/harness/issues/1264
	# @used-by :meth:`IdeaPluginPruner.__walk_content()`
	@classmethod
	def __load_content_module_xml(cls, mod_el: ET.Element, mname: str, entry_map: dict[str, tuple[zipfile.ZipFile, str]]) -> ET.Element | None:
		raw_txt = (mod_el.text or '').strip()
		r: ET.Element | None = None
		if raw_txt.startswith('<'):
			try:
				r = ET.fromstring(raw_txt)
			except ET.ParseError:
				r = None
		else:
			r = cls.__read_xml_entry(entry_map, f"{mname.replace('/', '.')}.xml")
		return r
	# 2026-12-29
	# "Add descriptor-closure IdeaPluginPruner and per-run idea.log verification":
	# https://github.com/dmitry-ai/harness/issues/1264
	# @used-by :meth:`IdeaPluginPruner.__discover_plugins()`
	@classmethod
	def __parse_plugin_unit(cls, jars: list[Path]) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		with ExitStack() as stack:
			entry_map: dict[str, tuple[zipfile.ZipFile, str]] = {}
			for jp in jars:
				try:
					zf = stack.enter_context(zipfile.ZipFile(jp, 'r'))
				except (OSError, zipfile.BadZipFile):
					continue
				for nm in zf.namelist():
					entry_map.setdefault(nm.lstrip('/'), (zf, nm))
			if 'META-INF/plugin.xml' in entry_map:
				r = cls.__parse_root_descriptor(entry_map)
		return r
	# 2026-12-29
	# "Add descriptor-closure IdeaPluginPruner and per-run idea.log verification":
	# https://github.com/dmitry-ai/harness/issues/1264
	# @used-by :meth:`IdeaPluginPruner.__parse_plugin_unit()`
	@classmethod
	def __parse_root_descriptor(cls, entry_map: dict[str, tuple[zipfile.ZipFile, str]]) -> dict[str, Any] | None:
		root = cls.__read_xml_entry(entry_map, 'META-INF/plugin.xml')
		pid = (root.findtext('id') or root.findtext('name') or '').strip() if None is not root else ''
		if not pid or None is root:
			r: dict[str, Any] | None = None
		else:
			rec: dict[str, Any] = {'cond_deps': {}, 'id': pid, 'inspections': set(), 'local_provides': set(), 'opt_insp_deps': {}, 'provides': {pid}, 'required_deps': set()}
			cls.__walk_descriptor(root, 'META-INF/plugin.xml', (entry_map, set()), (rec, None, None))
			r = rec
		return r
	# 2026-12-29
	# "Add descriptor-closure IdeaPluginPruner and per-run idea.log verification":
	# https://github.com/dmitry-ai/harness/issues/1264
	# @used-by :meth:`IdeaPluginPruner.__load_content_module_xml()`
	# @used-by :meth:`IdeaPluginPruner.__parse_root_descriptor()`
	# @used-by :meth:`IdeaPluginPruner.__walk_depends()`
	# @used-by :meth:`IdeaPluginPruner.__walk_includes()`
	@staticmethod
	def __read_xml_entry(entry_map: dict[str, tuple[zipfile.ZipFile, str]], rel: str) -> ET.Element | None:
		hit = entry_map.get(rel.lstrip('/'))
		r: ET.Element | None = None
		if None is not hit:
			try:
				r = ET.fromstring(hit[0].read(hit[1]))
			except (ET.ParseError, KeyError, OSError, zipfile.BadZipFile):
				r = None
		return r
	# 2026-12-29
	# "Add descriptor-closure IdeaPluginPruner and per-run idea.log verification":
	# https://github.com/dmitry-ai/harness/issues/1264
	# @used-by :meth:`IdeaPluginPruner.__walk_depends()`
	# @used-by :meth:`IdeaPluginPruner.__walk_includes()`
	@staticmethod
	def __resolve_rel_entry(entry_map: dict[str, tuple[zipfile.ZipFile, str]], cur_entry: str, href: str) -> str:
		h = href.strip()
		if h.startswith('/'):
			cand = posixpath.normpath(h.lstrip('/'))
		else:
			base = posixpath.dirname(cur_entry)
			joined = posixpath.normpath(posixpath.join(base, h)) if base else posixpath.normpath(h)
			cand = joined if joined in entry_map else posixpath.normpath(h)
		return cand
	# 2026-12-29
	# "Add descriptor-closure IdeaPluginPruner and per-run idea.log verification":
	# https://github.com/dmitry-ai/harness/issues/1264
	# @used-by :meth:`IdeaPluginPruner.prepare_disabled_plugins()`
	@classmethod
	def __seed_keep_ids(cls, plugins: dict[str, dict[str, Any]], providers: dict[str, str], enabled_tools: set[str], df_id: str | None) -> set[str]:
		seeds = {cls.CORE_ID, cls.PHP_PLUGIN_ID}
		if None is not df_id:
			seeds.add(df_id)
		for pid, rec in plugins.items():
			if enabled_tools & rec['inspections']:
				seeds.add(pid)
			for tool in (enabled_tools & set(rec['opt_insp_deps'])):
				seeds.add(pid)
				for dep in rec['opt_insp_deps'][tool]:
					if None is not (owner := providers.get(dep)):
						seeds.add(owner)
		return seeds
	# 2026-12-29
	# "Add descriptor-closure IdeaPluginPruner and per-run idea.log verification":
	# https://github.com/dmitry-ai/harness/issues/1264
	# @used-by :meth:`IdeaPluginPruner.__walk_descriptor()`
	@classmethod
	def __walk_content(cls, root: ET.Element, jar_ctx: tuple[dict[str, tuple[zipfile.ZipFile, str]], set[tuple[Any, ...]]], rec: dict[str, Any]) -> None:
		for content_el in root.findall('content'):
			for mod_el in content_el.findall('module'):
				if (mname := str(mod_el.attrib.get('name') or '').strip()):
					is_req = str(mod_el.attrib.get('loading') or '').strip().lower() in cls.__REQ_LOADINGS
					req_if = str(mod_el.attrib.get('required-if-available') or '').strip()
					sub_root = cls.__load_content_module_xml(mod_el, mname, jar_ctx[0])
					is_priv = None is not sub_root and 'private' == str(sub_root.attrib.get('visibility') or '').strip().lower()
					rec['local_provides' if is_priv else 'provides'].add(mname)
					if None is not sub_root:
						mode = (rec, None, None) if is_req else ((rec, req_if, None) if req_if else (rec, None, frozenset()))
						cls.__walk_descriptor(sub_root, f"{mname.replace('/', '.')}.xml", jar_ctx, mode)
	# 2026-12-29
	# "Add descriptor-closure IdeaPluginPruner and per-run idea.log verification":
	# https://github.com/dmitry-ai/harness/issues/1264
	# @used-by :meth:`IdeaPluginPruner.__walk_descriptor()`
	@classmethod
	def __walk_depends(cls, root: ET.Element, cur_entry: str, jar_ctx: tuple[dict[str, tuple[zipfile.ZipFile, str]], set[tuple[Any, ...]]], state: tuple[dict[str, Any], str | None, frozenset[str] | None]) -> None:
		entry_map, visited = jar_ctx
		rec, cond, guard = state
		base_g = guard if None is not guard else (frozenset({cond}) if None is not cond else frozenset())
		for el in root.findall('depends'):
			if (dep := (el.text or '').strip()) and (cfg := str(el.attrib.get('config-file') or '').strip()):
				is_opt = 'true' == str(el.attrib.get('optional') or '').lower()
				rel = cls.__resolve_rel_entry(entry_map, cur_entry, cfg)
				n_state = (rec, None, base_g | {dep}) if is_opt else state
				vkey = (rel, n_state[1], n_state[2])
				if vkey not in visited and None is not (sub := cls.__read_xml_entry(entry_map, rel)):
					visited.add(vkey)
					cls.__walk_descriptor(sub, rel, jar_ctx, n_state)
	# 2026-12-29
	# "Add descriptor-closure IdeaPluginPruner and per-run idea.log verification":
	# https://github.com/dmitry-ai/harness/issues/1264
	# @used-by :meth:`IdeaPluginPruner.__parse_root_descriptor()`
	# @used-by :meth:`IdeaPluginPruner.__walk_content()`
	# @used-by :meth:`IdeaPluginPruner.__walk_depends()`
	# @used-by :meth:`IdeaPluginPruner.__walk_includes()`
	@classmethod
	def __walk_descriptor(cls, root: ET.Element, cur_entry: str, jar_ctx: tuple[dict[str, tuple[zipfile.ZipFile, str]], set[tuple[Any, ...]]], state: tuple[dict[str, Any], str | None, frozenset[str] | None]) -> None:
		rec, cond, guard = state
		rec['provides'].update((v for m in root.findall('module') if (v := str(m.attrib.get('value') or '').strip())))
		local_deps: set[str] = set()
		cls.__index_dependencies(root, local_deps)
		if None is cond and None is guard:
			rec['required_deps'].update(local_deps)
			cls.__extract_inspections(root, rec['inspections'])
		else:
			if None is not cond:
				rec['cond_deps'].setdefault(cond, set()).update(local_deps)
			eff_g = (guard if None is not guard else frozenset({cond})) | local_deps
			sub_insps: set[str] = set()
			cls.__extract_inspections(root, sub_insps)
			for tool in sub_insps:
				rec['opt_insp_deps'].setdefault(tool, set()).update(eff_g)
		sub_state = (rec, cond, None if None is guard else (guard | local_deps))
		cls.__walk_depends(root, cur_entry, jar_ctx, sub_state)
		cls.__walk_includes(root, cur_entry, jar_ctx, sub_state)
		cls.__walk_content(root, jar_ctx, rec)
	# 2026-12-29
	# "Add descriptor-closure IdeaPluginPruner and per-run idea.log verification":
	# https://github.com/dmitry-ai/harness/issues/1264
	# @used-by :meth:`IdeaPluginPruner.__walk_descriptor()`
	@classmethod
	def __walk_includes(cls, root: ET.Element, cur_entry: str, jar_ctx: tuple[dict[str, tuple[zipfile.ZipFile, str]], set[tuple[Any, ...]]], state: tuple[dict[str, Any], str | None, frozenset[str] | None]) -> None:
		entry_map, visited = jar_ctx
		for el in root.iter():
			if 'include' == el.tag.rsplit('}', 1)[-1] and (href := str(el.attrib.get('href') or '').strip()):
				rel = cls.__resolve_rel_entry(entry_map, cur_entry, href)
				vkey = (rel, state[1], state[2])
				if vkey not in visited and None is not (sub := cls.__read_xml_entry(entry_map, rel)):
					visited.add(vkey)
					cls.__walk_descriptor(sub, rel, jar_ctx, state)
	# 2026-12-29
	# "Add descriptor-closure IdeaPluginPruner and per-run idea.log verification":
	# https://github.com/dmitry-ai/harness/issues/1264
	# @used-by :meth:`IdeaPluginPruner.prepare_disabled_plugins()`
	@staticmethod
	def __write_disabled_file(cfg_d: Path, disabled: list[str]) -> None:
		dp_file = cfg_d / 'disabled_plugins.txt'
		raw = ('\n'.join(disabled) + '\n').encode('utf-8') if disabled else b''
		cfg_d.mkdir(parents=True, exist_ok=True)
		if (not dp_file.is_file()) or dp_file.read_bytes() != raw:
			dfh_replace_bytes(dp_file, raw)
	# 2026-12-31
	# "Filter IDEA inspection profiles by com.jetbrains.php and SQL descriptors":
	# https://github.com/dmitry-ai/harness/issues/1449
	# @used-by :meth:`Df.Apps.Magento.Verify.IdeaPhpInspectionRunner.IdeaPhpInspectionRunner.__run_locked()`
	# @used-by tests/121–140/136.py::T136::t8
	# @used-by tests/121–140/136.py::T136::t9
	@classmethod
	def php_and_sql_inspection_ids(cls, inspect_bat: Path | str, plugins_dir: Path | str | None, *, df_idea_jar: Path | str | None=None) -> set[str]:
		plugins, _ = cls.__discover_plugins(Path(inspect_bat).resolve().parents[1], Path(plugins_dir).resolve() if None is not plugins_dir else None, Path(df_idea_jar).resolve() if None is not df_idea_jar else None)
		roots = {cls.PHP_PLUGIN_ID, *cls.SQL_PLUGIN_IDS}
		rsyms = roots | {sym for pid in roots if pid in plugins for sym in plugins[pid]['provides']}
		return {t for pid, rec in plugins.items() for t in ((rec['inspections'] | set(rec['opt_insp_deps'])) if pid in roots or bool(rsyms & rec['required_deps']) else {k for k, deps in rec['opt_insp_deps'].items() if rsyms & deps})}
	# 2026-12-29
	# "Add descriptor-closure IdeaPluginPruner and per-run idea.log verification":
	# https://github.com/dmitry-ai/harness/issues/1264
	# @used-by :meth:`Df.Apps.Magento.Verify.IdeaPhpInspectionRunner.IdeaPhpInspectionRunner.__run_locked()`
	# @used-by tests/121–140/136.py::T136::t1
	# @used-by tests/121–140/136.py::T136::t2
	# @used-by tests/121–140/136.py::T136::t3
	# @used-by tests/121–140/136.py::T136::t6
	# @used-by tests/121–140/136.py::T136::t7
	@classmethod
	def prepare_disabled_plugins(cls, config_dir: Path | str, inspect_bat: Path | str, plugins_dir: Path | str | None, opts: Mapping[str, Any] | None=None) -> dict[str, Any]:
		cfg_d, jb_home, opt = (Path(config_dir).resolve(), Path(inspect_bat).resolve().parents[1], dict(opts or {}))
		pdir = Path(plugins_dir).resolve() if None is not plugins_dir else None
		df_jar = Path(opt['df_idea_jar']).resolve() if None is not opt.get('df_idea_jar') else None
		prof_p = Path(opt['profile_xml']).resolve() if None is not opt.get('profile_xml') else None
		plugins, df_id = cls.__discover_plugins(jb_home, pdir, df_jar)
		if cls.PHP_PLUGIN_ID not in plugins:
			r: dict[str, Any] = {'active': False, 'disabled': [], 'errors': [f'Required PHP plugin {cls.PHP_PLUGIN_ID!r} not found in IDEA plugin directories'], 'kept': []}
		else:
			providers = cls.__index_providers(plugins, jb_home)
			kept, errs = cls.__compute_closure(plugins, providers, cls.__seed_keep_ids(plugins, providers, cls.__enabled_profile_tools(prof_p), df_id))
			if errs:
				r = {'active': False, 'disabled': [], 'errors': errs, 'kept': sorted(kept)}
			else:
				disabled = sorted((pid for pid in plugins if pid not in kept and cls.CORE_ID != pid))
				cls.__write_disabled_file(cfg_d, disabled)
				r = {'active': True, 'disabled': disabled, 'errors': [], 'kept': sorted(kept)}
		return r
	# 2026-12-29
	# "Add descriptor-closure IdeaPluginPruner and per-run idea.log verification":
	# https://github.com/dmitry-ai/harness/issues/1264
	# @used-by :meth:`Df.Apps.Magento.Verify.IdeaPhpInspectionRunner.IdeaPhpInspectionRunner.__merge_proc_result()`
	# @used-by tests/121–140/136.py::T136::t5
	@classmethod
	def verify_php_plugin_loaded(cls, log_dir: Path | str) -> list[str]:
		ldir = Path(log_dir).resolve()
		log_p = ldir / 'idea.log'
		if not log_p.is_file():
			r = [f'IntelliJ IDEA fresh idea.log not found in {ldir.as_posix()}']
		else:
			try:
				txt = log_p.read_text(encoding='utf-8', errors='replace')
			except OSError as exc:
				r = [f'Failed to read IntelliJ IDEA idea.log: {exc}']
			else:
				r = [] if any((cls.__LOADED_PHP_RE.search(ln) for ln in txt.splitlines())) else [f'IntelliJ IDEA fresh idea.log did not confirm {cls.PHP_PLUGIN_ID} loaded']
		return r