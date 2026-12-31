# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any
from Df.Apps.Magento.Common.MagentoMonorepoPathMapper import MagentoMonorepoPathMapper
from Df.Apps.Magento.Common.MagentoProjectConfig import MagentoProjectConfig
import hashlib
import json
import os
import zipfile
# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
class CleanCoreReferenceProvider:
	__BINARY_SUFFIXES = frozenset({'.avif', '.bmp', '.eot', '.gif', '.gz', '.ico', '.jpeg', '.jpg', '.otf', '.pdf', '.png', '.tar', '.ttf', '.webp', '.woff', '.woff2', '.zip'})
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	__MONOREPO_ROOT_PKGS = frozenset({'magento/magento2', 'magento/magento2ce', 'magento/magento2ee'})
	__PRODUCT_PKGS = ('magento/product-community-edition', 'magento/product-enterprise-edition', 'magento/magento2-base')
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`CleanCoreReferenceProvider.for_project()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.VendorPatchHygieneCheck.VendorPatchHygieneCheck.__get_ref_provider()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.VendorPatchHygieneCheck.VendorPatchHygieneCheck.audit_repository()`
	# @used-by :meth:`Df.Apps.Magento.Common.VendorPathClassifier.VendorPathClassifier.for_store()`
	# @used-by :meth:`Df.Apps.Magento.Common.WinAdaptationCatalog.WinAdaptationCatalog.__fallback_reference_provider()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.PayloadProvenanceValidator.PayloadProvenanceValidator.local_core_version()`
	# @used-by :meth:`Df.Apps.Magento.Sync.CoreBaselineStager.CoreBaselineStager.__init__()`
	# @used-by :meth:`Df.Apps.Magento.Sync.CoreModificationAuditor.CoreModificationAuditor.__init__()`
	# @used-by :meth:`Df.Apps.Magento.Sync.GitignoreRegistrySynchronizer.GitignoreRegistrySynchronizer.__init__()`
	# @used-by tests/101–120/104.py::T104::t1
	# @used-by tests/101–120/104.py::T104::t10
	# @used-by tests/101–120/104.py::T104::t11
	# @used-by tests/101–120/104.py::T104::t13
	# @used-by tests/101–120/104.py::T104::t14
	# @used-by tests/101–120/104.py::T104::t2
	# @used-by tests/101–120/104.py::T104::t3
	# @used-by tests/101–120/104.py::T104::t4
	# @used-by tests/101–120/104.py::T104::t5
	# @used-by tests/101–120/104.py::T104::t7
	# @used-by tests/101–120/104.py::T104::t8
	# @used-by tests/101–120/104.py::T104::t9
	# @used-by tests/1–20/12.py::T12::t14
	# @used-by tests/1–20/12.py::T12::t15
	# @used-by tests/1–20/12.py::T12::t16
	# @used-by tests/1–20/12.py::T12::t5
	# @used-by tests/1–20/12.py::T12::t8
	# @used-by tests/1–20/16.py::T16::t1
	# @used-by tests/1–20/16.py::T16::t2
	# @used-by tests/1–20/16.py::T16::t7
	# @used-by tests/1–20/16.py::T16::t9
	# @used-by tests/201–220/202.py::T202::t2
	# @used-by tests/21–40/38.py::T38::t3
	# @used-by tests/61–80/69.py::T69::t11
	# @used-by tests/61–80/69.py::T69::t12
	# @used-by tests/61–80/69.py::T69::t13
	# @used-by tests/61–80/69.py::T69::t15
	# @used-by tests/61–80/69.py::T69::t16
	# @used-by tests/61–80/69.py::T69::t17
	# @used-by tests/61–80/69.py::T69::t3
	# @used-by tests/81–100/100.py::T100::_build_store
	def __init__(self, magento_root: Path | str, *, config: MagentoProjectConfig | None=None, local_versions_root: Path | str | None=None, monorepo_git_dir: Path | str | None=None, monorepo_mapper: MagentoMonorepoPathMapper | None=None, composer_cache_dir: Path | str | None=None, git_blob_fn: Callable[[str, str], bytes | None] | None=None, archive_lookup_fn: Callable[[str, str, str], bytes | None] | None=None) -> None:
		self.__store = Path(magento_root).resolve()
		self.__ref_policy = config.reference_policy if None is not config else {}
		self.__local_vroot = self.__resolve_local_vroot(local_versions_root, self.__ref_policy)
		# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
		self.__mono_git = self.__resolve_monorepo_git(monorepo_git_dir, self.__local_vroot)
		self.__mapper = monorepo_mapper
		self.__ccache = Path(composer_cache_dir).resolve() if None is not composer_cache_dir else None
		self.__git_blob_fn = git_blob_fn
		self.__archive_fn = archive_lookup_fn
		self.__locked_meta = self.__read_locked_packages(self.__store)
		self.__version = self.__detect_core_version(self.__store, self.__locked_meta)
		self.__dist_versions: dict[str, str] | None = None
		# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
		self.__head_cache: dict[str, bytes | None] = {}
		self.__mono_cache: dict[str, bytes | None] = {}
		self.__mono_tag_ok: bool | None = None
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`CleanCoreReferenceProvider.__try_composer_archive()`
	def __archive_candidates(self, pkg: str, pkg_ver: str) -> list[Path]:
		pkg_dir = (self.__ccache / pkg) if None is not self.__ccache else None
		meta = (self.__locked_meta.get(pkg) or {}) if None is not pkg_dir and pkg_dir.is_dir() else {}
		ref, url = (meta.get('dist_reference', ''), meta.get('dist_url', ''))
		# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
		url_sha = hashlib.sha1(url.encode('utf-8')).hexdigest() if url else ''
		return [pkg_dir / f'{x}.zip' for x in dict.fromkeys((n for n in (ref, url_sha, pkg_ver) if n))] if None is not pkg_dir and pkg_dir.is_dir() else []
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`CleanCoreReferenceProvider.__try_local_dist()`
	# @used-by :meth:`CleanCoreReferenceProvider.is_package_version_matched()`
	def __dist_pkg_version(self, dist_dir: Path, pkg: str) -> str:
		if None is self.__dist_versions:
			self.__dist_versions = self.__load_dist_versions(dist_dir)
		ver = self.__dist_versions.get(pkg, '')
		if not ver:
			cj = dist_dir / 'vendor' / pkg / 'composer.json'
			if cj.is_file():
				try:
					doc = json.loads(cj.read_text(encoding='utf-8-sig'))
					ver = str(doc.get('version') or '').strip().lstrip('v') if isinstance(doc, Mapping) else ''
				except (OSError, ValueError):
					ver = ''
		return ver
	# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
	# @used-by :meth:`CleanCoreReferenceProvider.__prewarm_mono_git()`
	# @used-by :meth:`CleanCoreReferenceProvider.__try_monorepo_git()`
	# @used-by :meth:`CleanCoreReferenceProvider.has_reference_source()`
	# @used-by :meth:`CleanCoreReferenceProvider.is_package_version_matched()`
	def __mono_has_tag(self) -> bool:
		# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
		if None is self.__mono_tag_ok:
			r = False
			if None is not self.__mono_git and self.__mono_git.exists() and self.__version:
				tag_ref = f'refs/tags/{self.__version}'
				r = (self.__mono_git / tag_ref).is_file() or (self.__mono_git / '.git' / tag_ref).is_file() or any((pf.is_file() and f' {tag_ref}\n' in (pf.read_text(encoding='utf-8', errors='replace') + '\n') for pf in (self.__mono_git / 'packed-refs', self.__mono_git / '.git/packed-refs')))
			self.__mono_tag_ok = r
		return self.__mono_tag_ok
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :meth:`CleanCoreReferenceProvider.prewarm()`
	def __prewarm_mono_git(self, rels: Sequence[str]) -> set[str]:
		pairs, specs = ([], [])
		if None is self.__git_blob_fn and self.__mono_has_tag() and None is not self.__mono_git:
			self.__mapper = self.__mapper or MagentoMonorepoPathMapper.from_git_tag(self.__mono_git, self.__version)
			for rel in rels:
				m = self.__mapper.to_monorepo_path(rel)
				if None is not m:
					sp = f'{self.__version}:{m}'
					pairs.append((rel, sp))
					if sp not in self.__mono_cache:
						specs.append(sp)
			if specs:
				self.__mono_cache.update(dict.fromkeys(specs))
				self.__mono_cache.update(MagentoMonorepoPathMapper.read_git_blobs(self.__mono_git, tuple(dict.fromkeys(specs))))
		return {rel for rel, sp in pairs if None is not self.__mono_cache.get(sp)}
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :meth:`CleanCoreReferenceProvider.resolve()`
	def __resolve_raw(self, rel: str, pkg: str, pkg_ver: str, subpath: str) -> tuple[str, bytes | None]:
		source, raw = ('local_dist', self.__try_local_dist(rel, pkg, pkg_ver))
		if None is raw:
			source, raw = ('monorepo_git', self.__try_monorepo_git(rel, pkg, pkg_ver))
		if None is raw:
			source, raw = ('composer_archive', self.__try_composer_archive(pkg, pkg_ver, subpath))
		if None is raw and (not pkg) and MagentoMonorepoPathMapper.is_monorepo_core_path(rel):
			source, raw = ('monorepo_head', self.__head_cache[rel] if rel in self.__head_cache else self.__head_cache.setdefault(rel, MagentoMonorepoPathMapper.read_head_blob(self.__store, rel)))
		return (source, raw)
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`CleanCoreReferenceProvider.__resolve_raw()`
	def __try_composer_archive(self, pkg: str, pkg_ver: str, subpath: str) -> bytes | None:
		r: bytes | None = None
		if pkg and pkg_ver and subpath:
			if None is not self.__archive_fn:
				r = self.__archive_fn(pkg, pkg_ver, subpath)
			else:
				for cand in self.__archive_candidates(pkg, pkg_ver):
					r = self.__read_from_zip(cand, subpath)
					if None is not r:
						break
		return r
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`CleanCoreReferenceProvider.__resolve_raw()`
	def __try_local_dist(self, rel: str, pkg: str, pkg_ver: str) -> bytes | None:
		dist_dir = (self.__local_vroot / self.__version).resolve() if None is not self.__local_vroot and self.__version else None
		cand = (dist_dir / rel).resolve() if None is not dist_dir else None
		ok = None is not cand and None is not dist_dir and cand.is_file() and cand.is_relative_to(dist_dir)
		dist_ver = self.__dist_pkg_version(dist_dir, pkg) if ok and pkg and None is not dist_dir else ''
		return cand.read_bytes() if ok and None is not cand and ((not pkg) or (not pkg_ver) or (bool(dist_ver) and pkg_ver == dist_ver)) else None
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`CleanCoreReferenceProvider.__resolve_raw()`
	def __try_monorepo_git(self, rel: str, pkg: str, pkg_ver: str) -> bytes | None:
		r: bytes | None = None
		# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
		has_tag = self.__mono_has_tag()
		if has_tag and None is self.__mapper and None is not self.__mono_git:
			self.__mapper = MagentoMonorepoPathMapper.from_git_tag(self.__mono_git, self.__version)
		m_rel = self.__mapper.to_monorepo_path(rel) if self.__version and None is not self.__mapper else None
		if None is not m_rel and None is not self.__mapper and ((not pkg) or (not pkg_ver) or (self.__mapper.package_version(pkg) == pkg_ver)):
			if None is not self.__git_blob_fn:
				r = self.__git_blob_fn(self.__version, m_rel)
			elif has_tag and None is not self.__mono_git:
				sp = f'{self.__version}:{m_rel}'
				r = self.__mono_cache[sp] if sp in self.__mono_cache else self.__mono_cache.setdefault(sp, MagentoMonorepoPathMapper.read_git_blobs(self.__mono_git, (sp,)).get(sp))
		return r
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`Df.Apps.Magento.Deploy.PayloadProvenanceValidator.PayloadProvenanceValidator.local_core_version()`
	# @used-by :meth:`Df.Apps.Magento.Sync.CoreBaselineStager.CoreBaselineStager.__resolve_clean_blobs()`
	# @used-by :meth:`Df.Apps.Magento.Sync.CoreModificationAuditor.CoreModificationAuditor.audit()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.__dry_run_summary()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.audit_drift()`
	# @used-by tests/1–20/12.py::T12::t15
	# @used-by tests/1–20/12.py::T12::t8
	# @used-by tests/61–80/69.py::T69::t3
	@property
	def core_version(self) -> str:
		return self.__version
	# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
	# @used-by :meth:`Df.Apps.Magento.Aspect.CorePatchAnnotationSpecification.CorePatchAnnotationSpecification.__resolve_clean()`
	# @used-by :meth:`Df.Apps.Magento.Sync.CoreBaselineStager.CoreBaselineStager.__resolve_clean_blobs()`
	# @used-by :meth:`Df.Apps.Magento.Sync.CoreModificationAuditor.CoreModificationAuditor.audit()`
	# @used-by tests/1–20/16.py::T16::t10
	# @used-by tests/21–40/38.py::T38::t3
	# @used-by tests/61–80/69.py::T69::t3
	def has_reference_source(self) -> bool:
		has_mono = any((None is not self.__mapper, None is not self.__git_blob_fn, self.__mono_has_tag()))
		has_arch = None is not self.__archive_fn or (None is not self.__ccache and (self.__ccache / 'magento').is_dir())
		# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
		return MagentoMonorepoPathMapper.is_monorepo_checkout(self.__store) or (bool(self.__version) and any((None is not self.local_dist_dir, has_mono, has_arch)))
	# 2026-12-28
	# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
	# https://github.com/dmitry-ai/harness/issues/1140
	# @used-by :meth:`Df.Apps.Magento.Aspect.CorePatchAnnotationSpecification.CorePatchAnnotationSpecification.__audit_unmatched_or_added()`
	# @used-by :meth:`Df.Apps.Magento.Sync.CoreModificationAuditor.CoreModificationAuditor.__audit_unmatched()`
	# @used-by tests/101–120/104.py::T104::t1
	# @used-by tests/101–120/104.py::T104::t14
	def is_package_version_matched(self, package_name: str) -> bool:
		pkg = str(package_name or '').strip().lower()
		pkg_ver = (self.__locked_meta.get(pkg) or {}).get('version', '') if pkg else ''
		dist = self.local_dist_dir if pkg_ver else None
		r = None is not dist and (dist / 'vendor' / pkg).is_dir() and self.__dist_pkg_version(dist, pkg) == pkg_ver
		if pkg_ver and (not r):
			has_mono = bool(self.__version) and (self.__mono_has_tag() or None is not self.__git_blob_fn)
			if has_mono and None is self.__mapper and None is not self.__mono_git:
				self.__mapper = MagentoMonorepoPathMapper.from_git_tag(self.__mono_git, self.__version)
			r = has_mono and None is not self.__mapper and None is not self.__mapper.to_monorepo_path(f'vendor/{pkg}') and self.__mapper.package_version(pkg) == pkg_ver
		return r
	# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
	# @used-by :meth:`CleanCoreReferenceProvider.has_reference_source()`
	# @used-by :meth:`CleanCoreReferenceProvider.is_package_version_matched()`
	# @used-by :meth:`CleanCoreReferenceProvider.prewarm()`
	# @used-by :meth:`Df.Apps.Magento.Common.VendorPathClassifier.VendorPathClassifier.__resolve_clean_bytes()`
	@property
	def local_dist_dir(self) -> Path | None:
		return self.resolve_dist_dir_for_version(self.__version)
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :meth:`Df.Apps.Magento.Sync.CoreBaselineStager.CoreBaselineStager.__resolve_clean_blobs()`
	# @used-by :meth:`Df.Apps.Magento.Sync.CoreModificationAuditor.CoreModificationAuditor.audit()`
	def prewarm(self, rel_paths: Sequence[str]) -> None:
		dist = self.local_dist_dir
		missing = list(dict.fromkeys((n for p in rel_paths if (n := self.__normalize_rel(p)) and (None is dist or not (dist / n).is_file()))))
		mono_hit = self.__prewarm_mono_git(missing) if missing else set()
		if missing and MagentoMonorepoPathMapper.is_monorepo_checkout(self.__store):
			pending = [n for n in missing if n not in mono_hit and n not in self.__head_cache and (not n.lower().startswith('vendor/')) and MagentoMonorepoPathMapper.is_monorepo_core_path(n)]
			if pending:
				self.__head_cache.update(dict.fromkeys(pending))
				self.__head_cache.update(MagentoMonorepoPathMapper.read_head_blobs(self.__store, pending))
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by tests/1–20/12.py::T12::t8
	def read_clean_text(self, rel_path: str) -> str | None:
		res = self.resolve(rel_path)
		return res['bytes'].decode('utf-8', errors='replace') if res['found'] and isinstance(res['bytes'], bytes) else None
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`CleanCoreReferenceProvider.read_clean_text()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.CorePatchAnnotationSpecification.CorePatchAnnotationSpecification.__resolve_clean()`
	# @used-by :meth:`Df.Apps.Magento.Common.VendorPathClassifier.VendorPathClassifier.__resolve_clean_bytes()`
	# @used-by :meth:`Df.Apps.Magento.Common.WinAdaptationCatalog.WinAdaptationCatalog.matches_store_adaptation()`
	# @used-by :meth:`Df.Apps.Magento.Sync.CoreBaselineStager.CoreBaselineStager.__resolve_clean_blobs()`
	# @used-by :meth:`Df.Apps.Magento.Sync.CoreModificationAuditor.CoreModificationAuditor.__audit_one()`
	# @used-by tests/1–20/12.py::T12::t14
	# @used-by tests/1–20/12.py::T12::t16
	# @used-by tests/1–20/12.py::T12::t5
	# @used-by tests/61–80/69.py::T69::t13
	# @used-by tests/61–80/69.py::T69::t17
	# @used-by tests/61–80/69.py::T69::t3
	def resolve(self, rel_path: str) -> dict[str, Any]:
		rel = self.__normalize_rel(rel_path)
		pkg, subpath = self.__package_and_subpath(rel)
		pkg_ver = (self.__locked_meta.get(pkg) or {}).get('version', '') if pkg else self.__version
		# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
		source, raw = self.__resolve_raw(rel, pkg, pkg_ver, subpath)
		norm_b = None if None is raw else self.__normalize_bytes(rel, raw)
		return {'bytes': norm_b, 'found': None is not norm_b, 'package': pkg, 'rel_path': rel, 'sha256_lf': '' if None is norm_b else hashlib.sha256(norm_b).hexdigest(), 'source': 'missing' if None is norm_b else source, 'version': pkg_ver}
	# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
	# @used-by :meth:`CleanCoreReferenceProvider.local_dist_dir()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.__prepare_delta()`
	# @used-by tests/21–40/38.py::T38::t3
	def resolve_dist_dir_for_version(self, version: str) -> Path | None:
		ver = str(version or '').strip()
		base = self.__local_vroot.resolve() if None is not self.__local_vroot else None
		cand = (base / ver).resolve() if base and ver and all((t not in ver for t in ('/', '\\', '..', '\x00'))) else None
		return cand if None is not cand and base and cand != base and cand.is_relative_to(base) and cand.is_dir() and any(((cand / m).exists() for m in ('app', 'composer.json', 'composer.lock', 'lib', 'pub', 'vendor'))) else None
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`CleanCoreReferenceProvider.__init__()`
	@classmethod
	def __detect_core_version(cls, store: Path, locked_meta: Mapping[str, Mapping[str, str]]) -> str:
		# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
		hit = next((str(locked_meta[p].get('version') or '') for p in cls.__PRODUCT_PKGS if locked_meta.get(p, {}).get('version')), '')
		return hit if hit else cls.__read_composer_version(store)
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`CleanCoreReferenceProvider.__dist_pkg_version()`
	@classmethod
	def __load_dist_versions(cls, dist_dir: Path) -> dict[str, str]:
		vers = {k: v['version'] for k, v in cls.__read_locked_packages(dist_dir).items() if v.get('version')}
		inst_f = dist_dir / 'vendor/composer/installed.json'
		if inst_f.is_file():
			try:
				doc = json.loads(inst_f.read_text(encoding='utf-8-sig'))
				items = doc.get('packages') if isinstance(doc, Mapping) else doc
				for item in items if isinstance(items, list) else ():
					if isinstance(item, Mapping) and item.get('name') and item.get('version'):
						vers.setdefault(str(item['name']).strip().lower(), str(item['version']).strip().lstrip('v'))
			except (OSError, ValueError):
				pass
		return vers
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :meth:`CleanCoreReferenceProvider.__read_composer_version()`
	@classmethod
	def __monorepo_root_version(cls, store: Path, doc: Mapping[str, Any]) -> str:
		ok = str(doc.get('name') or '').strip().lower() in cls.__MONOREPO_ROOT_PKGS
		ver = str(doc.get('version') or '').strip().lstrip('v') if ok else ''
		raw = (store / '.git/HEAD').read_text(encoding='utf-8', errors='replace').strip() if ok and (not ver) and (store / '.git/HEAD').is_file() else ''
		return ver or (raw[16:].strip() if raw.startswith('ref: refs/heads/') else '')
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`CleanCoreReferenceProvider.resolve()`
	@classmethod
	def __normalize_bytes(cls, rel: str, raw: bytes) -> bytes:
		is_bin = Path(rel).suffix.lower() in cls.__BINARY_SUFFIXES or b'\x00' in raw[:8192]
		return raw if is_bin else raw.replace(b'\r\n', b'\n').replace(b'\r', b'\n')
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`CleanCoreReferenceProvider.prewarm()`
	# @used-by :meth:`CleanCoreReferenceProvider.resolve()`
	@staticmethod
	def __normalize_rel(raw: str) -> str:
		norm = str(raw or '').strip().replace('\\', '/')
		while norm.startswith('./'):
			norm = norm[2:]
		parts = norm.split('/') if norm else []
		if not norm or norm.startswith('/') or '\x00' in norm or '' in parts or '..' in parts or '.' in parts:
			raise ValueError(f'Unsafe relative reference path: {raw!r}')
		return norm
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`CleanCoreReferenceProvider.__read_from_zip()`
	@staticmethod
	def __norm_zip_member(name: str) -> str:
		norm = str(name or '').replace('\\', '/')
		while norm.startswith('./'):
			norm = norm[2:]
		return norm.lstrip('/')
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`CleanCoreReferenceProvider.resolve()`
	@staticmethod
	def __package_and_subpath(rel: str) -> tuple[str, str]:
		parts = rel.split('/')
		return (f'{parts[1]}/{parts[2]}'.lower(), '/'.join(parts[3:])) if 4 <= len(parts) and 'vendor' == parts[0].lower() else ('', rel)
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :meth:`CleanCoreReferenceProvider.__detect_core_version()`
	@classmethod
	def __read_composer_version(cls, store: Path) -> str:
		cj = store / 'composer.json'
		try:
			doc = json.loads(cj.read_text(encoding='utf-8-sig')) if cj.is_file() else None
		except (OSError, ValueError):
			doc = None
		req = doc.get('require') if isinstance(doc, Mapping) and isinstance(doc.get('require'), Mapping) else {}
		return (next((str(req[p]).strip().lstrip('^~>=< v') for p in cls.__PRODUCT_PKGS if req.get(p)), '') or cls.__monorepo_root_version(store, doc)) if isinstance(doc, Mapping) else ''
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`CleanCoreReferenceProvider.__try_composer_archive()`
	@classmethod
	def __read_from_zip(cls, zpath: Path, subpath: str) -> bytes | None:
		r: bytes | None = None
		if zpath.is_file():
			try:
				with zipfile.ZipFile(zpath, 'r') as zf:
					by_norm = {cls.__norm_zip_member(nm): nm for nm in zf.namelist() if not nm.endswith('/')}
					raw_nm = by_norm.get(subpath)
					if None is raw_nm:
						wrap = cls.__zip_wrapper_prefix(tuple(by_norm))
						raw_nm = by_norm.get(f'{wrap}{subpath}') if wrap else None
					if None is not raw_nm:
						r = zf.read(raw_nm)
			except (OSError, zipfile.BadZipFile, KeyError):
				r = None
		return r
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`CleanCoreReferenceProvider.__init__()`
	# @used-by :meth:`CleanCoreReferenceProvider.__load_dist_versions()`
	@staticmethod
	def __read_locked_packages(base_dir: Path) -> dict[str, dict[str, str]]:
		lock_f = base_dir / 'composer.lock'
		out: dict[str, dict[str, str]] = {}
		if lock_f.is_file():
			try:
				doc = json.loads(lock_f.read_text(encoding='utf-8-sig'))
				for key in ('packages', 'packages-dev'):
					for item in (doc.get(key) or ()) if isinstance(doc, Mapping) else ():
						if isinstance(item, Mapping) and item.get('name') and item.get('version'):
							dist = item.get('dist') if isinstance(item.get('dist'), Mapping) else {}
							out[str(item['name']).strip().lower()] = {'dist_reference': str(dist.get('reference') or '').strip(), 'dist_url': str(dist.get('url') or '').strip(), 'version': str(item['version']).strip().lstrip('v')}
			except (OSError, ValueError):
				pass
		return out
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`CleanCoreReferenceProvider.__init__()`
	@staticmethod
	def __resolve_local_vroot(explicit: Path | str | None, ref_policy: Mapping[str, Any]) -> Path | None:
		# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
		env_key = str(ref_policy.get('local_versions_root_var') or '').strip()
		raw = explicit if None is not explicit else (str(os.environ.get(env_key) or '').strip() if env_key else '')
		return Path(raw).resolve() if raw else None
	# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
	# @used-by :meth:`CleanCoreReferenceProvider.__init__()`
	@staticmethod
	def __resolve_monorepo_git(explicit: Path | str | None, local_vroot: Path | None) -> Path | None:
		# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
		cand = explicit if None is not explicit else (local_vroot / '.git-cache/magento2.git' if None is not local_vroot and (local_vroot / '.git-cache/magento2.git').exists() else None)
		return Path(cand).resolve() if None is not cand else None
	# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
	# @used-by :meth:`CleanCoreReferenceProvider.for_project()`
	@staticmethod
	def __resolve_project_m2v(proj: Path, cfg: MagentoProjectConfig, explicit: Path | str | None) -> Path | None:
		from agent_tools.path_registry import project_paths
		v_key = str(cfg.reference_policy.get('local_versions_root_var') or 'M2_VERSIONS_ROOT').strip()
		raw_v = str(project_paths(proj).var(v_key) or os.environ.get(v_key) or '').strip() if None is explicit else ''
		return Path(explicit).resolve() if None is not explicit else (Path(raw_v).resolve() if raw_v and '${' not in raw_v else None)
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`CleanCoreReferenceProvider.__read_from_zip()`
	@staticmethod
	def __zip_wrapper_prefix(norm_names: tuple[str, ...]) -> str:
		# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
		non_empty = [nm for nm in norm_names if nm]
		roots = {nm.split('/', 1)[0] for nm in non_empty} if non_empty and all(('/' in nm for nm in non_empty)) else set()
		return f'{next(iter(roots))}/' if 1 == len(roots) else ''
	# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
	# @used-by :meth:`Df.Apps.Magento.Aspect.VendorPatchHygieneCheck.VendorPatchHygieneCheck.__get_ref_provider()`
	# @used-by :meth:`Df.Apps.Magento.Common.VendorPathClassifier.VendorPathClassifier.for_store()`
	# @used-by :meth:`Df.Apps.Magento.Common.WinAdaptationCatalog.WinAdaptationCatalog.__build_reference_provider()`
	# @used-by :meth:`Df.Apps.Magento.Sync.CoreBaselineStager.CoreBaselineStager.for_project()`
	# @used-by :meth:`Df.Apps.Magento.Sync.GitignoreRegistrySynchronizer.GitignoreRegistrySynchronizer.for_project()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.__dry_run_summary()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.__finalize_pulled()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.__prepare_delta()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.audit_drift()`
	# @used-by tests/1–20/16.py::T16::t10
	# @used-by tests/81–100/100.py::T100::t15
	@classmethod
	def for_project(cls, project_root: Path | str, store_root: Path | str, *, config: MagentoProjectConfig | None=None, local_versions_root: Path | str | None=None, monorepo_git_dir: Path | str | None=None, composer_cache_dir: Path | str | None=None) -> CleanCoreReferenceProvider:
		proj = Path(project_root).resolve()
		cfg = config if None is not config else MagentoProjectConfig.load(proj)
		m2v = cls.__resolve_project_m2v(proj, cfg, local_versions_root)
		raw_cc = str(os.environ.get('COMPOSER_CACHE_FILES_DIR') or '').strip()
		cc = Path(composer_cache_dir).resolve() if None is not composer_cache_dir else (Path(raw_cc).resolve() if raw_cc and Path(raw_cc).is_dir() else None)
		return cls(store_root, config=cfg, local_versions_root=m2v, monorepo_git_dir=monorepo_git_dir, composer_cache_dir=cc)