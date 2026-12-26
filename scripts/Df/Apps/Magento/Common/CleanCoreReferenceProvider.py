# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Mapping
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
	__PRODUCT_PKGS = ('magento/product-community-edition', 'magento/product-enterprise-edition', 'magento/magento2-base')
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`Df.Apps.Magento.Aspect.ForeignVendorPatchCheck.ForeignVendorPatchCheck.__check_store_target()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.PayloadProvenanceValidator.PayloadProvenanceValidator.local_core_version()`
	# @used-by :meth:`Df.Apps.Magento.Sync.CoreModificationAuditor.CoreModificationAuditor.__init__()`
	# @used-by :meth:`Df.Apps.Magento.Sync.GitignoreRegistrySynchronizer.GitignoreRegistrySynchronizer.for_project()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.__finalize_pulled()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.audit_drift()`
	# @used-by tests/1–20/12.py::T12::t14
	# @used-by tests/1–20/12.py::T12::t15
	# @used-by tests/1–20/12.py::T12::t16
	# @used-by tests/1–20/12.py::T12::t5
	# @used-by tests/1–20/12.py::T12::t8
	# @used-by tests/1–20/16.py::T16::t1
	# @used-by tests/1–20/16.py::T16::t2
	# @used-by tests/1–20/16.py::T16::t7
	# @used-by tests/1–20/16.py::T16::t9
	def __init__(self, magento_root: Path | str, *, config: MagentoProjectConfig | None=None, local_versions_root: Path | str | None=None, monorepo_git_dir: Path | str | None=None, monorepo_mapper: MagentoMonorepoPathMapper | None=None, composer_cache_dir: Path | str | None=None, git_blob_fn: Callable[[str, str], bytes | None] | None=None, archive_lookup_fn: Callable[[str, str, str], bytes | None] | None=None) -> None:
		self.__store = Path(magento_root).resolve()
		self.__ref_policy = config.reference_policy if None is not config else {}
		self.__local_vroot = self.__resolve_local_vroot(local_versions_root, self.__ref_policy)
		self.__mono_git = Path(monorepo_git_dir).resolve() if None is not monorepo_git_dir else None
		self.__mapper = monorepo_mapper
		self.__ccache = Path(composer_cache_dir).resolve() if None is not composer_cache_dir else None
		self.__git_blob_fn = git_blob_fn
		self.__archive_fn = archive_lookup_fn
		self.__locked_meta = self.__read_locked_packages(self.__store)
		self.__version = self.__detect_core_version(self.__store, self.__locked_meta)
		self.__dist_versions: dict[str, str] | None = None
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`CleanCoreReferenceProvider.__try_composer_archive()`
	def __archive_candidates(self, pkg: str, pkg_ver: str) -> list[Path]:
		out: list[Path] = []
		if None is not self.__ccache:
			pkg_dir = self.__ccache / pkg
			if pkg_dir.is_dir():
				meta = self.__locked_meta.get(pkg) or {}
				ref, url = (meta.get('dist_reference', ''), meta.get('dist_url', ''))
				names: list[str] = []
				if ref:
					names.append(f'{ref}.zip')
				if url:
					url_sha = hashlib.sha1(url.encode('utf-8')).hexdigest()
					names.append(f'{url_sha}.zip')
				names.append(f'{pkg_ver}.zip')
				out = [pkg_dir / name for name in dict.fromkeys(names)]
		return out
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`CleanCoreReferenceProvider.__init__()`
	@classmethod
	def __detect_core_version(cls, store: Path, locked_meta: Mapping[str, Mapping[str, str]]) -> str:
		hit = next((str(locked_meta[p].get('version') or '') for p in cls.__PRODUCT_PKGS if p in locked_meta and locked_meta[p].get('version')), '')
		if hit:
			r = hit
		else:
			cj = store / 'composer.json'
			r = ''
			if cj.is_file():
				try:
					doc = json.loads(cj.read_text(encoding='utf-8-sig'))
					req = doc.get('require') if isinstance(doc, Mapping) and isinstance(doc.get('require'), Mapping) else {}
					r = next((str(req[p]).strip().lstrip('^~>=< v') for p in cls.__PRODUCT_PKGS if req.get(p)), '')
				except (OSError, ValueError):
					r = ''
		return r
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`CleanCoreReferenceProvider.__try_local_dist()`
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
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`CleanCoreReferenceProvider.resolve()`
	@classmethod
	def __normalize_bytes(cls, rel: str, raw: bytes) -> bytes:
		is_bin = Path(rel).suffix.lower() in cls.__BINARY_SUFFIXES or b'\x00' in raw[:8192]
		return raw if is_bin else raw.replace(b'\r\n', b'\n').replace(b'\r', b'\n')
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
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
		if None is not explicit:
			r: Path | None = Path(explicit).resolve()
		else:
			env_key = str(ref_policy.get('local_versions_root_var') or '').strip()
			env_val = str(os.environ.get(env_key) or '').strip() if env_key else ''
			r = Path(env_val).resolve() if env_val else None
		return r
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`CleanCoreReferenceProvider.resolve()`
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
	# @used-by :meth:`CleanCoreReferenceProvider.resolve()`
	def __try_local_dist(self, rel: str, pkg: str, pkg_ver: str) -> bytes | None:
		r: bytes | None = None
		if None is not self.__local_vroot and self.__version:
			dist_dir = (self.__local_vroot / self.__version).resolve()
			cand = (dist_dir / rel).resolve()
			if cand.is_file() and cand.is_relative_to(dist_dir):
				dist_ver = self.__dist_pkg_version(dist_dir, pkg) if pkg else ''
				if not pkg or (not pkg_ver) or (bool(dist_ver) and pkg_ver == dist_ver):
					r = cand.read_bytes()
		return r
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`CleanCoreReferenceProvider.resolve()`
	def __try_monorepo_git(self, rel: str, pkg: str, pkg_ver: str) -> bytes | None:
		r: bytes | None = None
		if self.__version:
			if None is self.__mapper and None is not self.__mono_git and self.__mono_git.exists():
				self.__mapper = MagentoMonorepoPathMapper.from_git_tag(self.__mono_git, self.__version)
			m_rel = self.__mapper.to_monorepo_path(rel) if None is not self.__mapper else None
			mono_ver = self.__mapper.package_version(pkg) if pkg and None is not self.__mapper else ''
			ver_ok = (not pkg) or (not pkg_ver) or (bool(mono_ver) and mono_ver == pkg_ver)
			if None is not m_rel and ver_ok:
				if None is not self.__git_blob_fn:
					r = self.__git_blob_fn(self.__version, m_rel)
				elif None is not self.__mono_git and self.__mono_git.exists():
					spec = f'{self.__version}:{m_rel}'
					r = MagentoMonorepoPathMapper.read_git_blobs(self.__mono_git, (spec,)).get(spec)
		return r
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`CleanCoreReferenceProvider.__read_from_zip()`
	@staticmethod
	def __zip_wrapper_prefix(norm_names: tuple[str, ...]) -> str:
		non_empty = [nm for nm in norm_names if nm]
		if not non_empty or any(('/' not in nm for nm in non_empty)):
			r = ''
		else:
			roots = {nm.split('/', 1)[0] for nm in non_empty}
			r = f'{next(iter(roots))}/' if 1 == len(roots) else ''
		return r
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`Df.Apps.Magento.Deploy.PayloadProvenanceValidator.PayloadProvenanceValidator.local_core_version()`
	# @used-by :meth:`Df.Apps.Magento.Sync.CoreModificationAuditor.CoreModificationAuditor.audit()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.audit_drift()`
	# @used-by tests/1–20/12.py::T12::t15
	# @used-by tests/1–20/12.py::T12::t8
	@property
	def core_version(self) -> str:
		return self.__version
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`Df.Apps.Magento.Common.VendorPathClassifier.VendorPathClassifier.__verify_win_adaptation()`
	# @used-by tests/1–20/12.py::T12::t8
	def read_clean_text(self, rel_path: str) -> str | None:
		res = self.resolve(rel_path)
		return res['bytes'].decode('utf-8', errors='replace') if res['found'] and isinstance(res['bytes'], bytes) else None
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`CleanCoreReferenceProvider.read_clean_text()`
	# @used-by :meth:`Df.Apps.Magento.Sync.CoreModificationAuditor.CoreModificationAuditor.__audit_one()`
	# @used-by tests/1–20/12.py::T12::t14
	# @used-by tests/1–20/12.py::T12::t16
	# @used-by tests/1–20/12.py::T12::t5
	def resolve(self, rel_path: str) -> dict[str, Any]:
		rel = self.__normalize_rel(rel_path)
		pkg, subpath = self.__package_and_subpath(rel)
		pkg_ver = (self.__locked_meta.get(pkg) or {}).get('version', '') if pkg else self.__version
		source, raw = ('local_dist', self.__try_local_dist(rel, pkg, pkg_ver))
		if None is raw:
			source, raw = ('monorepo_git', self.__try_monorepo_git(rel, pkg, pkg_ver))
		if None is raw:
			source, raw = ('composer_archive', self.__try_composer_archive(pkg, pkg_ver, subpath))
		if None is raw:
			r: dict[str, Any] = {'bytes': None, 'found': False, 'package': pkg, 'rel_path': rel, 'sha256_lf': '', 'source': 'missing', 'version': pkg_ver}
		else:
			norm_b = self.__normalize_bytes(rel, raw)
			r = {'bytes': norm_b, 'found': True, 'package': pkg, 'rel_path': rel, 'sha256_lf': hashlib.sha256(norm_b).hexdigest(), 'source': source, 'version': pkg_ver}
		return r