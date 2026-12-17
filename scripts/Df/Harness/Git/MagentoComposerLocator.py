# 2026-12-16 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Implement MagentoModuleReleaseSpecification and Harness release validation gates":
# https://github.com/dmitry-ai/harness/issues/766
from __future__ import annotations
from collections.abc import Sequence
from pathlib import Path
from typing import Any
import json
import os
import re
from Df.Core.lib.git import df_git_root
_COMPOSER_SEMVER_RE = re.compile(r'^(?P<major>\d+)\.(?P<minor>\d+)\.(?P<patch>\d+)(?:[-+](?P<extra>[A-Za-z0-9.-]+))?$')
_DOC_META_FILES = frozenset({'.editorconfig', '.gitattributes', '.gitignore', '.gitmodules'})
_DOC_META_SUFFIXES = frozenset({'.md', '.rst', '.txt'})
_SEMVER_TAG_RE = re.compile(r'^v?(?P<major>\d+)\.(?P<minor>\d+)\.(?P<patch>\d+)(?:[-+](?P<extra>[A-Za-z0-9.-]+))?$')
class MagentoComposerLocator:
	# @used-by :meth:`MagentoComposerLocator.discover()`
	@classmethod
	def __collect_candidates(cls, target: Path) -> list[Path]:
		t_res = Path(target).resolve()
		out: list[Path] = [t_res]
		git_root = df_git_root(t_res) if t_res.exists() else None
		if None is not git_root:
			out.append(git_root.resolve())
		cls.__scan_vendor_modules(t_res, out)
		cls.__collect_project_repos(t_res, out)
		return cls.__dedupe_modules(out)
	# @used-by :meth:`MagentoComposerLocator.__collect_candidates()`
	@classmethod
	def __collect_project_repos(cls, target: Path, out: list[Path]) -> None:
		from agent_tools.path_registry import project_paths
		try:
			pp = project_paths(target)
		except (OSError, ValueError):
			pp = None
		if None is not pp:
			for cr in pp.code_repos:
				resolved = cr.resolve()
				out.append(resolved)
				cls.__scan_vendor_modules(resolved, out)
	# @used-by :meth:`MagentoComposerLocator.__collect_candidates()`
	@classmethod
	def __dedupe_modules(cls, candidates: list[Path]) -> list[Path]:
		seen: set[str] = set()
		r: list[Path] = []
		for cand in candidates:
			key = cand.as_posix().lower()
			if key not in seen and cls.is_magento_composer_module(cand) and (cand / '.git').exists():
				seen.add(key)
				r.append(cand)
		return sorted(r, key=lambda p: p.as_posix().lower())
	# @used-by :meth:`MagentoComposerLocator.__filter_modules()`
	@classmethod
	def __filter_single(cls, mod: Path, raw_f: str) -> bool:
		manifest = cls.read_manifest(mod) or {}
		pkg_name = str(manifest.get('name') or '').strip().lower()
		r = pkg_name == raw_f.strip().lower() or mod.name.lower() == raw_f.strip().lower()
		if not r:
			try:
				r = Path(raw_f).resolve() == mod.resolve()
			except OSError:
				r = False
		return r
	# @used-by :meth:`MagentoComposerLocator.discover()`
	@classmethod
	def __filter_modules(cls, modules: list[Path], filters: Sequence[str]) -> list[Path]:
		if not filters:
			r = modules
		else:
			r = [mod for mod in modules if any((cls.__filter_single(mod, flt) for flt in filters))]
		return r
	# @used-by :meth:`MagentoComposerLocator.__collect_candidates()`
	# @used-by :meth:`MagentoComposerLocator.__collect_project_repos()`
	@staticmethod
	def __scan_vendor_modules(base: Path, out: list[Path]) -> None:
		vendor = base / 'vendor'
		if vendor.is_dir():
			try:
				v_dirs = [Path(e.path) for e in os.scandir(vendor) if e.is_dir(follow_symlinks=False)]
			except OSError:
				v_dirs = []
			for vd in v_dirs:
				try:
					out.extend((Path(p.path).resolve() for p in os.scandir(vd) if p.is_dir(follow_symlinks=False) and (Path(p.path) / '.git').exists()))
				except OSError:
					continue
	# @used-by :meth:`Df.Harness.Git.MagentoModuleReleaseSpecification.MagentoModuleReleaseSpecification.discover_modules()`
	# @used-by :meth:`Df.Harness.Magento.DeployStateStore.DeployStateStore.inspect_git_state()`
	@classmethod
	def discover(cls, target: Path, *, module_filters: Sequence[str]=()) -> list[Path]:
		return cls.__filter_modules(cls.__collect_candidates(target), module_filters)
	# @used-by :meth:`Df.Harness.Git.MagentoModuleReleaseSpecification.MagentoModuleReleaseSpecification.is_magento_composer_module()`
	# @used-by :meth:`MagentoComposerLocator.__dedupe_modules()`
	@classmethod
	def is_magento_composer_module(cls, repo: Path) -> bool:
		manifest = cls.read_manifest(repo)
		return isinstance(manifest, dict) and 'magento2-module' == str(manifest.get('type') or '').strip().lower()
	# @used-by :meth:`Df.Harness.Git.MagentoModuleReleaseSpecification.MagentoModuleReleaseSpecification.is_programming_path()`
	@staticmethod
	def is_programming_path(rel_path: str) -> bool:
		clean = str(rel_path or '').replace('\\', '/').lstrip('./')
		if not clean or '\ua616' == clean or clean.startswith('\ua616/') or '.git/' in clean:
			r = False
		else:
			name = Path(clean).name.lower()
			suf = Path(clean).suffix.lower()
			r = name not in _DOC_META_FILES and (not name.startswith('license')) and suf not in _DOC_META_SUFFIXES
		return r
	# @used-by :meth:`Df.Harness.Git.MagentoModuleReleaseSpecification.MagentoModuleReleaseSpecification.__max_ancestor_semver()`
	# @used-by :meth:`Df.Harness.Git.MagentoModuleReleaseSpecification.MagentoModuleReleaseSpecification.__validate_descriptor()`
	@staticmethod
	def parse_semver(raw: str, *, allow_v: bool=False) -> tuple[int, int, int, int, str] | None:
		pat = _SEMVER_TAG_RE if allow_v else _COMPOSER_SEMVER_RE
		m = pat.fullmatch((raw or '').strip())
		if None is m:
			r: tuple[int, int, int, int, str] | None = None
		else:
			extra = m.group('extra') or ''
			r = (int(m.group('major')), int(m.group('minor')), int(m.group('patch')), 0 if extra else 1, extra)
		return r
	# @used-by :meth:`Df.Harness.Git.MagentoModuleReleaseSpecification.MagentoModuleReleaseSpecification.__validate_descriptor()`
	# @used-by :meth:`Df.Harness.Git.MagentoModuleReleaseSpecification.MagentoModuleReleaseSpecification.read_composer_manifest()`
	# @used-by :meth:`Df.Harness.Magento.DeployStateStore.DeployStateStore.inspect_git_state()`
	# @used-by :meth:`MagentoComposerLocator.__filter_single()`
	# @used-by :meth:`MagentoComposerLocator.is_magento_composer_module()`
	@staticmethod
	def read_manifest(repo: Path) -> dict[str, Any] | None:
		p = Path(repo).resolve() / 'composer.json'
		r: dict[str, Any] | None = None
		if p.is_file():
			try:
				loaded = json.loads(p.read_text(encoding='utf-8-sig'))
				if isinstance(loaded, dict):
					r = loaded
			except (OSError, ValueError):
				r = None
		return r
