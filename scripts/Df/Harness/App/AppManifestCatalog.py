# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
import json
# 2026-12-27
# "Extract AppManifestCatalog to expose declared app deploy rules in AppRegistry":
# https://github.com/dmitry-ai/harness/issues/1104
class AppManifestCatalog:
	__ALLOWED_SLUG_CHARS = frozenset('abcdefghijklmnopqrstuvwxyz0123456789_-')
	__MANIFEST_CACHE: dict[tuple[str, str], tuple[tuple[int, int], dict[str, Any]]] = {}
	# 2026-12-27
	# "Extract AppManifestCatalog to expose declared app deploy rules in AppRegistry":
	# https://github.com/dmitry-ai/harness/issues/1104
	# @used-by :meth:`AppManifestCatalog.deploy_rule_files()`
	# @used-by :meth:`AppManifestCatalog.deploy_rules_for_subcommand()`
	# @used-by :meth:`AppManifestCatalog.deploy_subcommands()`
	@staticmethod
	def __str_items(raw: Any) -> tuple[str, ...]:
		if (not isinstance(raw, Sequence)) or isinstance(raw, (bytes, str)):
			r: tuple[str, ...] = ()
		else:
			r = tuple((s for it in raw if isinstance(it, str) and (s := it.strip())))
		return r
	# 2026-12-27
	# "Extract AppManifestCatalog to expose declared app deploy rules in AppRegistry":
	# https://github.com/dmitry-ai/harness/issues/1104
	# @used-by :meth:`Df.Harness.App.AppRegistry.AppRegistry.aspect_specs_for_apps()`
	@staticmethod
	def build_aspect_spec(item: Mapping[str, Any]) -> Any:
		from Df.Harness.Aspect.AspectSpec import AspectSpec
		from Df.Harness.Aspect.Polarity import Polarity
		from Df.Harness.Aspect.Stage import Stage
		raw_tools, raw_surfs = (item.get('tool_selector'), item.get('allowed_surfaces'))
		tools = frozenset((str(t).strip() for t in raw_tools if str(t).strip())) if isinstance(raw_tools, Sequence) and (not isinstance(raw_tools, (bytes, str))) else None
		stages, surfs = (frozenset((Stage(str(s).strip().upper()) for s in (item.get('stages') or ()) if str(s).strip())), frozenset({'any'}) if None is raw_surfs else frozenset((str(s).strip() for s in raw_surfs if str(s).strip())))
		aid, pol, waivable = (str(item['id']).strip(), Polarity(str(item['polarity']).strip().upper()), bool(item.get('waivable', False)))
		if Polarity.HARD_INVARIANT == pol or (not waivable):
			raise ValueError(f'App aspect {aid!r} must be waivable and non-HARD_INVARIANT (SCOPE-1)')
		return AspectSpec(allowed_surfaces=surfs, class_name=str(item['class_name']).strip(), default_lifetime=str(item.get('default_lifetime') or 'turn').strip(), description=str(item.get('description') or '').strip(), id=aid, module_path=str(item['module_path']).strip(), polarity=pol, priority=int(item.get('priority', 100)), ratchet_legacy=bool(item.get('ratchet_legacy', False)), rule_ref=str(item['rule_ref']).strip(), stages=stages, tool_selector=tools, waivable=waivable)
	# 2026-12-27
	# "Extract AppManifestCatalog to expose declared app deploy rules in AppRegistry":
	# https://github.com/dmitry-ai/harness/issues/1104
	# @used-by :meth:`AppManifestCatalog.deploy_rule_files()`
	# @used-by :meth:`AppManifestCatalog.deploy_rules_for_subcommand()`
	@classmethod
	def confined_app_file(cls, aroot: Path, app_id: str, rel_raw: str) -> Path | None:
		if not cls.is_valid_app_id(app_id):
			raise ValueError(f'Invalid application id {app_id!r}')
		rel = str(rel_raw or '').strip()
		app_base = (aroot / app_id).resolve()
		cand = (app_base / rel).resolve() if rel else app_base
		if Path(rel).is_absolute() or rel.startswith(('/', '\\')) or (not cand.is_relative_to(app_base)):
			raise ValueError(f'Application {app_id!r} path {rel_raw!r} escapes {app_base}')
		return cand if rel and cand.is_file() and '.md' == cand.suffix.lower() else None
	# 2026-12-27
	# "Extract AppManifestCatalog to expose declared app deploy rules in AppRegistry":
	# https://github.com/dmitry-ai/harness/issues/1104
	# @used-by :meth:`Df.Harness.App.AppRegistry.AppRegistry.__app_subdirs()`
	@classmethod
	def confined_app_subdir(cls, aroot: Path, app_id: str, rel_raw: str) -> Path | None:
		if not cls.is_valid_app_id(app_id):
			raise ValueError(f'Invalid application id {app_id!r}')
		rel = str(rel_raw or '').strip()
		app_base = (aroot / app_id).resolve()
		cand = (app_base / rel).resolve() if rel else app_base
		if Path(rel).is_absolute() or rel.startswith(('/', '\\')) or (not cand.is_relative_to(app_base)):
			raise ValueError(f'Application {app_id!r} path {rel_raw!r} escapes {app_base}')
		return cand if cand.is_dir() else None
	# 2026-12-27
	# "Extract AppManifestCatalog to expose declared app deploy rules in AppRegistry":
	# https://github.com/dmitry-ai/harness/issues/1104
	# @used-by :meth:`Df.Harness.App.AppRegistry.AppRegistry.deploy_rule_files_for_root()`
	@classmethod
	def deploy_rule_files(cls, aroot: Path, app_ids: Sequence[str]) -> tuple[Path, ...]:
		out: list[Path] = []
		for aid in dict.fromkeys(app_ids):
			for rel in cls.__str_items(cls.load_manifest(aroot, aid).get('deploy_rules')):
				fp = cls.confined_app_file(aroot, aid, rel)
				if None is not fp and fp not in out:
					out.append(fp)
		return tuple(out)
	# 2026-12-27
	# "Extract AppManifestCatalog to expose declared app deploy rules in AppRegistry":
	# https://github.com/dmitry-ai/harness/issues/1104
	# @used-by :meth:`Df.Harness.App.AppRegistry.AppRegistry.deploy_rules_for_subcommand()`
	@classmethod
	def deploy_rules_for_subcommand(cls, aroot: Path, subcommand: str, app_ids: Sequence[str] | None=None) -> tuple[Path, ...]:
		sub = str(subcommand or '').strip().lower()
		out: list[Path] = []
		if sub:
			ids = tuple(dict.fromkeys(app_ids)) if None is not app_ids else cls.installed_app_ids(aroot)
			for aid in ids:
				doc = cls.load_manifest(aroot, aid)
				if sub in {s.lower() for s in cls.__str_items(doc.get('deploy_subcommands'))}:
					for rel in cls.__str_items(doc.get('deploy_rules')):
						fp = cls.confined_app_file(aroot, aid, rel)
						if None is not fp and fp not in out:
							out.append(fp)
		return tuple(out)
	# 2026-12-27
	# "Extract AppManifestCatalog to expose declared app deploy rules in AppRegistry":
	# https://github.com/dmitry-ai/harness/issues/1104
	# @used-by :meth:`Df.Harness.App.AppRegistry.AppRegistry.deploy_subcommands()`
	@classmethod
	def deploy_subcommands(cls, aroot: Path, app_ids: Sequence[str] | None=None) -> frozenset[str]:
		ids = tuple(dict.fromkeys(app_ids)) if None is not app_ids else cls.installed_app_ids(aroot)
		return frozenset((s.lower() for aid in ids for s in cls.__str_items(cls.load_manifest(aroot, aid).get('deploy_subcommands'))))
	# 2026-12-27
	# "Extract AppManifestCatalog to expose declared app deploy rules in AppRegistry":
	# https://github.com/dmitry-ai/harness/issues/1104
	# @used-by :meth:`AppManifestCatalog.deploy_rules_for_subcommand()`
	# @used-by :meth:`AppManifestCatalog.deploy_subcommands()`
	# @used-by :meth:`Df.Harness.App.AppRegistry.AppRegistry.find_aspect_spec()`
	@classmethod
	def installed_app_ids(cls, aroot: Path) -> tuple[str, ...]:
		return tuple(sorted((d.name for d in aroot.iterdir() if d.is_dir() and cls.is_valid_app_id(d.name) and (d / 'app.json').is_file()))) if aroot.is_dir() else ()
	# 2026-12-27
	# "Extract AppManifestCatalog to expose declared app deploy rules in AppRegistry":
	# https://github.com/dmitry-ai/harness/issues/1104
	# @used-by :meth:`AppManifestCatalog.confined_app_file()`
	# @used-by :meth:`AppManifestCatalog.confined_app_subdir()`
	# @used-by :meth:`AppManifestCatalog.installed_app_ids()`
	# @used-by :meth:`AppManifestCatalog.load_manifest()`
	# @used-by :meth:`Df.Harness.App.AppRegistry.AppRegistry.__read_apps_tuple()`
	@classmethod
	def is_valid_app_id(cls, raw: Any) -> bool:
		s = str(raw).strip() if isinstance(raw, str) else ''
		return bool(s) and s[0].isalnum() and all((ch in cls.__ALLOWED_SLUG_CHARS for ch in s))
	# 2026-12-27
	# "Extract AppManifestCatalog to expose declared app deploy rules in AppRegistry":
	# https://github.com/dmitry-ai/harness/issues/1104
	# @used-by :meth:`AppManifestCatalog.deploy_rule_files()`
	# @used-by :meth:`AppManifestCatalog.deploy_rules_for_subcommand()`
	# @used-by :meth:`AppManifestCatalog.deploy_subcommands()`
	# @used-by :meth:`Df.Harness.App.AppRegistry.AppRegistry.__app_subdirs()`
	# @used-by :meth:`Df.Harness.App.AppRegistry.AppRegistry.aspect_specs_for_apps()`
	# @used-by :meth:`Df.Harness.App.AppRegistry.AppRegistry.load_symbol()`
	# @used-by tests/201–220/203.py::T203::t1
	@classmethod
	def load_manifest(cls, aroot: Path, app_id: str) -> dict[str, Any]:
		r: dict[str, Any] = {}
		if cls.is_valid_app_id(app_id):
			key = (aroot.as_posix(), app_id)
			mpath = aroot / app_id / 'app.json'
			if not mpath.is_file():
				cls.__MANIFEST_CACHE.pop(key, None)
			else:
				st = mpath.stat()
				sig = (st.st_mtime_ns, st.st_size)
				cached = cls.__MANIFEST_CACHE.get(key)
				if None is not cached and sig == cached[0]:
					r = cached[1]
				else:
					doc = json.loads(mpath.read_text(encoding='utf-8'))
					r = doc if isinstance(doc, dict) else {}
					cls.__MANIFEST_CACHE[key] = (sig, r)
		return dict(r)