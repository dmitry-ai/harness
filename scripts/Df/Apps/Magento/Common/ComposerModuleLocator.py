# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Sequence
from pathlib import Path
from typing import Any
from Df.Apps.Magento.Common.MagentoProjectConfig import MagentoProjectConfig
from Df.Core.lib.git import df_git_root
import json
import os
import re
_COMPOSER_SEMVER_RE = re.compile(r'^(?P<major>\d+)\.(?P<minor>\d+)\.(?P<patch>\d+)(?:[-+](?P<extra>[A-Za-z0-9.-]+))?$')
_DOC_META_FILES = frozenset({'.editorconfig', '.gitattributes', '.gitignore', '.gitmodules'})
_DOC_META_SUFFIXES = frozenset({'.md', '.rst', '.txt'})
_SEMVER_TAG_RE = re.compile(r'^v?(?P<major>\d+)\.(?P<minor>\d+)\.(?P<patch>\d+)(?:[-+](?P<extra>[A-Za-z0-9.-]+))?$')
# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
class ComposerModuleLocator:
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`ComposerModuleLocator.discover()`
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
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`ComposerModuleLocator.__collect_candidates()`
	@classmethod
	def __collect_project_repos(cls, target: Path, out: list[Path]) -> None:
		if (target / 'ꘖ/paths.json').is_file() or (target / '_/ꘖ/paths.json').is_file():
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
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`ComposerModuleLocator.__collect_candidates()`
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
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`ComposerModuleLocator.discover()`
	@classmethod
	def __filter_modules(cls, modules: list[Path], filters: Sequence[str]) -> list[Path]:
		return [mod for mod in modules if any((cls.__filter_single(mod, flt) for flt in filters))] if filters else modules
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`ComposerModuleLocator.__filter_modules()`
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
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`ComposerModuleLocator.__collect_candidates()`
	# @used-by :meth:`ComposerModuleLocator.__collect_project_repos()`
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
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`ComposerModuleLocator.locate_owned()`
	# @used-by :meth:`Df.Apps.Magento.ModuleRelease.ModuleReleaseSpecification.ModuleReleaseSpecification.discover_modules()`
	# @used-by tests/1–20/12.py::T12::t2
	@classmethod
	def discover(cls, target: Path, *, module_filters: Sequence[str]=()) -> list[Path]:
		return cls.__filter_modules(cls.__collect_candidates(target), module_filters)
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`ComposerModuleLocator.__dedupe_modules()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.CoreFixModuleScopeCheck.CoreFixModuleScopeCheck.__resolve_pkg_and_config()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.ForeignVendorPatchCheck.ForeignVendorPatchCheck.__evaluate_staged()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.ForeignVendorPatchCheck.ForeignVendorPatchCheck.__find_store_and_m2v()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.MagentoCodegenFinalCheck.MagentoCodegenFinalCheck.__locate_owned_module()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.MagentoCoreReuseCheck.MagentoCoreReuseCheck.__locate_module()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.MagentoPhpDocStyleCheck.MagentoPhpDocStyleCheck.__locate_owned_module()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.VendorPatchHygieneCheck.VendorPatchHygieneCheck.__is_store_repo()`
	# @used-by :meth:`Df.Apps.Magento.Common.AuthorExemplarCatalog.AuthorExemplarCatalog.locate_owned_module()`
	# @used-by :meth:`Df.Apps.Magento.ModuleRelease.ModuleReleaseSpecification.ModuleReleaseSpecification.is_magento_composer_module()`
	# @used-by :meth:`Df.Apps.Magento.Verify.MagentoReleaseVerificationPolicy.MagentoReleaseVerificationPolicy.auto_verification_spec()`
	# @used-by :meth:`Df.Apps.Magento.Verify.MagentoReleaseVerificationPolicy.MagentoReleaseVerificationPolicy.missing_receipt_errors()`
	# @used-by :meth:`Df.Apps.Magento.Verify.MagentoReleaseVerificationPolicy.MagentoReleaseVerificationPolicy.verify_release_receipts()`
	@classmethod
	def is_magento_composer_module(cls, repo: Path) -> bool:
		manifest = cls.read_manifest(repo)
		return isinstance(manifest, dict) and 'magento2-module' == str(manifest.get('type') or '').strip().lower()
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`Df.Apps.Magento.ModuleRelease.ModuleReleaseSpecification.ModuleReleaseSpecification.is_programming_path()`
	# @used-by tests/1–20/12.py::T12::t2
	@staticmethod
	def is_programming_path(rel_path: str) -> bool:
		clean = str(rel_path or '').replace('\\', '/').lstrip('./')
		if not clean or 'ꘖ' == clean or clean.startswith('ꘖ/') or '.git/' in clean:
			r = False
		else:
			name, suf = (Path(clean).name.lower(), Path(clean).suffix.lower())
			r = name not in _DOC_META_FILES and (not name.startswith('license')) and suf not in _DOC_META_SUFFIXES
		return r
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`Df.Apps.Magento.Deploy.PayloadProvenanceValidator.PayloadProvenanceValidator.resolve_owned_repo()`
	# @used-by tests/1–20/12.py::T12::t2
	@classmethod
	def locate_owned(cls, project_root: Path | str, magento_root: Path | str, config: MagentoProjectConfig) -> dict[str, dict[str, Any]]:
		found: dict[str, Path] = {}
		for base in (Path(project_root).resolve(), Path(magento_root).resolve()):
			for mod in cls.discover(base):
				pkg = str((cls.read_manifest(mod) or {}).get('name') or '').strip().lower()
				if pkg and pkg not in found:
					found[pkg] = mod
		m_root = Path(magento_root).resolve()
		out: dict[str, dict[str, Any]] = {}
		for pkg, scope in sorted(config.owned_modules.items()):
			vendor_dir = m_root / 'vendor' / pkg
			repo_p = found.get(pkg) or (vendor_dir if vendor_dir.is_dir() else None)
			out[pkg] = {'exists': None is not repo_p and repo_p.is_dir(), 'git_repo': None is not repo_p and (repo_p / '.git').exists(), 'package': pkg, 'path': repo_p.as_posix() if None is not repo_p else '', 'scope': scope, 'vendor_rel': f'vendor/{pkg}'}
		return out
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`Df.Apps.Magento.Common.ComposerVersionPolicy.ComposerVersionPolicy.is_single_digit_yz()`
	# @used-by :meth:`Df.Apps.Magento.Common.ComposerVersionPolicy.ComposerVersionPolicy.next_version()`
	# @used-by :meth:`Df.Apps.Magento.Common.ComposerVersionPolicy.ComposerVersionPolicy.violation_message()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.ComposerBypassEvaluator.ComposerBypassEvaluator.__eval_one()`
	# @used-by :meth:`Df.Apps.Magento.ModuleRelease.ModuleReleaseSpecification.ModuleReleaseSpecification.__validate_descriptor()`
	# @used-by :meth:`Df.Apps.Magento.ModuleRelease.PackagistParitySpecification.PackagistParitySpecification.max_cross_source_semver()`
	# @used-by :meth:`Df.Apps.Magento.Sync.Mage2ProWorkspaceSynchronizer.Mage2ProWorkspaceSynchronizer.__highest_semver_tag()`
	# @used-by :meth:`Df.Apps.Magento.Verify.MagentoReleaseVerificationPolicy.MagentoReleaseVerificationPolicy.__max_ancestor_semver()`
	# @used-by tests/1–20/12.py::T12::t2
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
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`ComposerModuleLocator.__filter_single()`
	# @used-by :meth:`ComposerModuleLocator.is_magento_composer_module()`
	# @used-by :meth:`ComposerModuleLocator.locate_owned()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.CoreFixModuleScopeCheck.CoreFixModuleScopeCheck.__resolve_pkg_and_config()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.MagentoCodegenFinalCheck.MagentoCodegenFinalCheck.__locate_owned_module()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.MagentoCoreReuseCheck.MagentoCoreReuseCheck.__locate_module()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.MagentoModuleMirrorCompatCheck.MagentoModuleMirrorCompatCheck.__locate_package()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.MagentoPhpDocStyleCheck.MagentoPhpDocStyleCheck.__locate_owned_module()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.PhpDiAbiCompatibilityCheck.PhpDiAbiCompatibilityCheck.__locate_package()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.PhpDiAbiCompatibilityCheck.PhpDiAbiCompatibilityCheck.__sibling_pkg_dirs()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.PhpTestHygieneCheck.PhpTestHygieneCheck.__locate_package()`
	# @used-by :meth:`Df.Apps.Magento.Common.AuthorExemplarCatalog.AuthorExemplarCatalog.locate_owned_module()`
	# @used-by :meth:`Df.Apps.Magento.Common.MagentoWorkspaceRouter.MagentoWorkspaceRouter.__find_mage2pro_pkg()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.__build_owned_touches()`
	# @used-by :meth:`Df.Apps.Magento.ModuleRelease.ModuleReleaseSpecification.ModuleReleaseSpecification.__check_create_tag_digits()`
	# @used-by :meth:`Df.Apps.Magento.ModuleRelease.ModuleReleaseSpecification.ModuleReleaseSpecification.__validate_descriptor()`
	# @used-by :meth:`Df.Apps.Magento.ModuleRelease.ModuleReleaseSpecification.ModuleReleaseSpecification.read_composer_manifest()`
	# @used-by :meth:`Df.Apps.Magento.Sync.Mage2ProWorkspaceSynchronizer.Mage2ProWorkspaceSynchronizer.__composer_php_parts()`
	# @used-by :meth:`Df.Apps.Magento.Sync.Mage2ProWorkspaceSynchronizer.Mage2ProWorkspaceSynchronizer.__route_project()`
	# @used-by :meth:`Df.Apps.Magento.Sync.Mage2ProWorkspaceSynchronizer.Mage2ProWorkspaceSynchronizer.__scan_mage2pro()`
	# @used-by :meth:`Df.Apps.Magento.Verify.PhpUnitWorktreeBootstrap.PhpUnitWorktreeBootstrap.__find_module()`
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