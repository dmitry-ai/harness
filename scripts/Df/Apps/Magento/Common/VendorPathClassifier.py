# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from Df.Apps.Magento.Common.CleanCoreReferenceProvider import CleanCoreReferenceProvider
from Df.Apps.Magento.Common.MagentoProjectConfig import MagentoProjectConfig
from Df.Apps.Magento.Common.WinAdaptationCatalog import WinAdaptationCatalog
import json
# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
class VendorPathClassifier:
	# 2026-12-28
	# "Permit verified Magento clean-core restoration across boundary guards":
	# https://github.com/dmitry-ai/harness/issues/1147
	BINARY_SUFFIXES = frozenset({'.avif', '.bmp', '.eot', '.gif', '.gz', '.ico', '.jpeg', '.jpg', '.otf', '.pdf', '.png', '.tar', '.ttf', '.webp', '.woff', '.woff2', '.zip'})
	CLEAN_CORE_RESTORE = 'CLEAN_CORE_RESTORE'
	CORE_OR_VENDOR_MODIFICATION = 'CORE_OR_VENDOR_MODIFICATION'
	EXTRA_CORE_FILES = frozenset({'app/autoload.php', 'app/bootstrap.php', 'app/etc/di.xml', 'app/functions.php'})
	EXTRA_CORE_PREFIXES = ('pub/errors/',)
	OUR_MODULE = 'OUR_MODULE'
	STORE_CUSTOM = 'STORE_CUSTOM'
	WIN_ADAPTATION = 'WIN_ADAPTATION'
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	__CORE_PREFIXES = ('app/code/magento/', 'bin/', 'lib/', 'phpserver/', 'setup/')
	# 2026-12-29
	# "Exempt upstream Magento core files from personal style, param, and arch gates":
	# https://github.com/dmitry-ai/harness/issues/1225
	__OWNED_CACHE: dict[tuple[str, int, int], frozenset[str]] = {}
	__REF_CACHE: dict[tuple[str, str, str, int, int], CleanCoreReferenceProvider] = {}
	__REF_CACHE_MAX = 32
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`Df.Apps.Magento.Aspect.CorePatchAnnotationSpecification.CorePatchAnnotationSpecification.audit_repository()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.ForeignVendorPatchCheck.ForeignVendorPatchCheck.__check_gitignore_additions()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.ForeignVendorPatchCheck.ForeignVendorPatchCheck.__check_store_target()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.VendorPatchHygieneCheck.VendorPatchHygieneCheck.__validate_code_file()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.VendorPatchHygieneCheck.VendorPatchHygieneCheck.__validate_file()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.PayloadProvenanceValidator.PayloadProvenanceValidator.__init__()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.PayloadProvenanceValidator.PayloadProvenanceValidator.compute_non_git_digests()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.VendorOverlayRestorer.VendorOverlayRestorer.list_whitelisted_overlays()`
	# @used-by :meth:`Df.Apps.Magento.Sync.CoreBaselineStager.CoreBaselineStager.__prepare_gitignore()`
	# @used-by :meth:`Df.Apps.Magento.Sync.CoreModificationAuditor.CoreModificationAuditor.__init__()`
	# @used-by :meth:`VendorPathClassifier.for_store()`
	# @used-by tests/1–20/12.py::T12::t12
	# @used-by tests/1–20/12.py::T12::t6
	# @used-by tests/1–20/12.py::T12::t8
	# @used-by tests/61–80/69.py::T69::t11
	# @used-by tests/81–100/100.py::T100::t1
	# @used-by tests/81–100/100.py::T100::t19
	# @used-by tests/81–100/100.py::T100::t2
	def __init__(self, config: MagentoProjectConfig, *, reference_provider: CleanCoreReferenceProvider | None=None) -> None:
		self.__config = config
		self.__ref = reference_provider
	# 2026-12-28
	# "Permit verified Magento clean-core restoration across boundary guards":
	# https://github.com/dmitry-ai/harness/issues/1147
	# @used-by :meth:`VendorPathClassifier.classify_bytes()`
	def __classify_core_bytes(self, eff: str, lower: str, canon: str | None, candidate_bytes: bytes) -> tuple[str, bool | None]:
		if (not self.__is_patch_artifact(lower, None)) and self.__matches_clean_bytes(eff, candidate_bytes) and (None is canon or (not self.__is_pre_adapted_canon(canon, candidate_bytes))):
			r: tuple[str, bool | None] = (self.CLEAN_CORE_RESTORE, None)
		elif None is not canon and (not self.__is_binary(canon, candidate_bytes)):
			try:
				r = self.__verify_win_adaptation(canon, candidate_bytes.decode('utf-8'), None)
			except UnicodeDecodeError:
				r = (self.CORE_OR_VENDOR_MODIFICATION, False)
		else:
			r = (self.CORE_OR_VENDOR_MODIFICATION, None)
		return r
	# 2026-12-28
	# "Permit verified Magento clean-core restoration across boundary guards":
	# https://github.com/dmitry-ai/harness/issues/1147
	# @used-by :meth:`VendorPathClassifier.__classify_core_bytes()`
	# @used-by :meth:`VendorPathClassifier.__matches_clean_text()`
	def __matches_clean_bytes(self, rel: str, raw_cand: bytes) -> bool:
		clean_b, _ = self.__resolve_clean_bytes(rel)
		return None is not clean_b and (raw_cand == clean_b if self.__is_binary(rel, raw_cand) or self.__is_binary(rel, clean_b) else raw_cand.replace(b'\r\n', b'\n').replace(b'\r', b'\n') == clean_b.replace(b'\r\n', b'\n').replace(b'\r', b'\n'))
	# 2026-12-28
	# "Permit verified Magento clean-core restoration across boundary guards":
	# https://github.com/dmitry-ai/harness/issues/1147
	# @used-by :meth:`VendorPathClassifier.classify()`
	def __matches_clean_text(self, rel: str, cand_text: str | None, clean_text: str | None) -> bool:
		ok_in = None is not cand_text and '\x00' not in cand_text and '\ufffd' not in cand_text and Path(rel).suffix.lower() not in self.BINARY_SUFFIXES
		return False if not ok_in else (('\ufffd' not in clean_text) and cand_text.replace('\r\n', '\n').replace('\r', '\n') == clean_text.replace('\r\n', '\n').replace('\r', '\n') if None is not clean_text else self.__matches_clean_bytes(rel, cand_text.encode('utf-8')))
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :meth:`VendorPathClassifier.__verify_win_adaptation()`
	def __resolve_clean(self, canon: str, clean_text: str | None, allow_pre: bool) -> tuple[str | None, bool]:
		if None is not clean_text:
			r: tuple[str | None, bool] = (clean_text, allow_pre)
		else:
			raw, is_mono = self.__resolve_clean_bytes(canon)
			# 2026-12-28
			# "Permit verified Magento clean-core restoration across boundary guards":
			# https://github.com/dmitry-ai/harness/issues/1147
			try:
				r = (None, False) if None is raw or self.__is_binary(canon, raw) else (raw.decode('utf-8'), allow_pre or is_mono)
			except UnicodeDecodeError:
				r = (None, False)
		return r
	# 2026-12-28
	# "Permit verified Magento clean-core restoration across boundary guards":
	# https://github.com/dmitry-ai/harness/issues/1147
	# @used-by :meth:`VendorPathClassifier.__matches_clean_bytes()`
	# @used-by :meth:`VendorPathClassifier.__resolve_clean()`
	def __resolve_clean_bytes(self, rel: str) -> tuple[bytes | None, bool]:
		skip_non_m2 = None is not self.__ref and rel.lower().startswith('vendor/') and (not rel.lower().startswith('vendor/magento/')) and (None is (dist := self.__ref.local_dist_dir) or (not (dist / rel).is_file()))
		ref = self.__ref.resolve(rel) if None is not self.__ref and (not skip_non_m2) else {}
		raw = ref.get('bytes') if ref.get('found') and isinstance(ref.get('bytes'), bytes) else None
		return (raw, 'monorepo_head' == ref.get('source'))
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :meth:`VendorPathClassifier.__classify_core_bytes()`
	# @used-by :meth:`VendorPathClassifier.classify()`
	def __verify_win_adaptation(self, canon: str, candidate_text: str | None, clean_text: str | None, allow_pre_adapted: bool=False) -> tuple[str, bool | None]:
		if None is candidate_text:
			r: tuple[str, bool | None] = (self.WIN_ADAPTATION, None)
		else:
			eff_clean, allow_pre = self.__resolve_clean(canon, clean_text, allow_pre_adapted)
			verified = False if None is eff_clean else WinAdaptationCatalog.matches_canonical_adaptation(canon, candidate_text, clean_text=eff_clean, allow_pre_adapted_clean=allow_pre)
			r = (self.WIN_ADAPTATION if verified else self.CORE_OR_VENDOR_MODIFICATION, verified)
		return r
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :meth:`Df.Apps.Magento.Aspect.CorePatchAnnotationSpecification.CorePatchAnnotationSpecification.audit_repository()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.ForeignVendorPatchCheck.ForeignVendorPatchCheck.__check_gitignore_additions()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.ForeignVendorPatchCheck.ForeignVendorPatchCheck.__check_governed_target()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.ForeignVendorPatchCheck.ForeignVendorPatchCheck.__check_store_target()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.GitignoreHygieneSpecification.GitignoreHygieneSpecification.__validate_block()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.VendorPatchHygieneCheck.VendorPatchHygieneCheck.__validate_code_file()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.PayloadProvenanceValidator.PayloadProvenanceValidator.__check_foreign_vendor()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.PayloadProvenanceValidator.PayloadProvenanceValidator.__check_safety_upload()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.PayloadProvenanceValidator.PayloadProvenanceValidator.__is_clean_core_restore()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.PayloadProvenanceValidator.PayloadProvenanceValidator.__validate_delete()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.PayloadProvenanceValidator.PayloadProvenanceValidator.__validate_upload()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.PayloadProvenanceValidator.PayloadProvenanceValidator.compute_non_git_digests()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.VendorOverlayRestorer.VendorOverlayRestorer.list_whitelisted_overlays()`
	# @used-by :meth:`Df.Apps.Magento.Sync.CoreModificationAuditor.CoreModificationAuditor.__classify_modified()`
	# @used-by tests/121–140/125.py::T125::t1
	# @used-by tests/121–140/125.py::T125::t2
	# @used-by tests/1–20/12.py::T12::t12
	# @used-by tests/1–20/12.py::T12::t6
	# @used-by tests/1–20/12.py::T12::t8
	# @used-by tests/61–80/69.py::T69::t11
	def classify(self, rel_path: str, *, candidate_text: str | None=None, clean_text: str | None=None, allow_pre_adapted_clean: bool=False) -> dict[str, Any]:
		rel = WinAdaptationCatalog.normalize_path(rel_path)
		lower, pkg = (rel.lower(), self.__vendor_package(rel))
		scope, canon = (self.__config.module_scope(pkg) if pkg else None, WinAdaptationCatalog.canonical_path(rel))
		if None is not scope:
			cls_name, eff, ver = (self.OUR_MODULE, rel, None)
		elif None is not canon:
			# 2026-12-28
			# "Permit verified Magento clean-core restoration across boundary guards":
			# https://github.com/dmitry-ai/harness/issues/1147
			cls_name, ver = (self.CLEAN_CORE_RESTORE, None) if None is not candidate_text and self.__matches_clean_text(canon, candidate_text, clean_text) and (not self.__is_pre_adapted_canon(canon, candidate_text)) else self.__verify_win_adaptation(canon, candidate_text, clean_text, allow_pre_adapted_clean)
			eff = canon
		elif self.__is_core_or_vendor_path(lower, pkg, candidate_text):
			is_clean = (not self.__is_patch_artifact(lower, candidate_text)) and self.__matches_clean_text(rel, candidate_text, clean_text)
			cls_name, eff, ver = (self.CLEAN_CORE_RESTORE if is_clean else self.CORE_OR_VENDOR_MODIFICATION, rel, None)
		else:
			cls_name, pkg, eff, ver = (self.STORE_CUSTOM, '', rel, None)
		return {'classification': cls_name, 'package': pkg, 'rel_path': eff, 'scope': scope, 'win_adaptation_verified': ver}
	# 2026-12-28
	# "Permit verified Magento clean-core restoration across boundary guards":
	# https://github.com/dmitry-ai/harness/issues/1147
	# @used-by :meth:`Df.Apps.Magento.Aspect.ForeignVendorPatchCheck.ForeignVendorPatchCheck.__check_governed_target()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.PayloadProvenanceValidator.PayloadProvenanceValidator.__is_clean_core_restore()`
	# @used-by tests/121–140/125.py::T125::t2
	def classify_bytes(self, rel_path: str, candidate_bytes: bytes) -> dict[str, Any]:
		rel = WinAdaptationCatalog.normalize_path(rel_path)
		lower, pkg = (rel.lower(), self.__vendor_package(rel))
		scope, canon = (self.__config.module_scope(pkg) if pkg else None, WinAdaptationCatalog.canonical_path(rel))
		if None is not scope:
			cls_name, eff, ver = (self.OUR_MODULE, rel, None)
		elif None is not canon or self.__is_core_or_vendor_path(lower, pkg, None):
			eff = canon if None is not canon else rel
			cls_name, ver = self.__classify_core_bytes(eff, lower, canon, candidate_bytes)
		else:
			cls_name, pkg, eff, ver = (self.STORE_CUSTOM, '', rel, None)
		return {'classification': cls_name, 'package': pkg, 'rel_path': eff, 'scope': scope, 'win_adaptation_verified': ver}
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`VendorPathClassifier.__is_patch_artifact()`
	@staticmethod
	def __composer_has_patches(candidate_text: str | None) -> bool:
		try:
			doc = json.loads(candidate_text) if candidate_text else None
			r = isinstance(doc, Mapping) and isinstance(doc.get('extra'), Mapping) and bool(doc['extra'].get('patches'))
		except ValueError:
			r = False
		return r
	# 2026-12-28
	# "Permit verified Magento clean-core restoration across boundary guards":
	# https://github.com/dmitry-ai/harness/issues/1147
	# @used-by :meth:`VendorPathClassifier.__classify_core_bytes()`
	# @used-by :meth:`VendorPathClassifier.__matches_clean_bytes()`
	# @used-by :meth:`VendorPathClassifier.__resolve_clean()`
	@classmethod
	def __is_binary(cls, rel: str, raw: bytes) -> bool:
		return Path(rel).suffix.lower() in cls.BINARY_SUFFIXES or b'\x00' in raw[:8192]
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`VendorPathClassifier.classify()`
	# @used-by :meth:`VendorPathClassifier.classify_bytes()`
	@classmethod
	def __is_core_or_vendor_path(cls, lower: str, pkg: str, candidate_text: str | None) -> bool:
		is_pub = lower.startswith('pub/') and lower.endswith('.php') and 1 == lower.count('/')
		# 2026-12-28
		# "Permit verified Magento clean-core restoration across boundary guards":
		# https://github.com/dmitry-ai/harness/issues/1147
		return bool(pkg) or lower.startswith('vendor/') or is_pub or cls.is_extra_core_path(lower) or cls.__is_patch_artifact(lower, candidate_text) or any((lower.startswith(p) for p in cls.__CORE_PREFIXES))
	# 2026-12-29
	# "Exempt upstream Magento core files from personal style, param, and arch gates":
	# https://github.com/dmitry-ai/harness/issues/1225
	# @used-by :meth:`VendorPathClassifier.is_upstream_store_path()`
	@classmethod
	def __is_magento_store_root(cls, root: Path) -> bool:
		r = False
		if (root / 'bin/magento').is_file() or (root / 'app/etc/env.php').is_file() or (root / 'app/etc/config.php').is_file():
			r = True
			cj = root / 'composer.json'
			if cj.is_file():
				try:
					r = 'magento2-module' != str(json.loads(cj.read_text(encoding='utf-8', errors='replace')).get('type') or '').lower()
				except (OSError, ValueError):
					r = True
		return r
	# 2026-12-29
	# "Exempt upstream Magento core files from personal style, param, and arch gates":
	# https://github.com/dmitry-ai/harness/issues/1225
	# @used-by :meth:`VendorPathClassifier.is_upstream_store_path()`
	@classmethod
	def __owned_packages_for_store(cls, root: Path) -> frozenset[str]:
		cfg_p = next((anc / 'ꘖ/apps/magento/config.json' for anc in (root, *root.parents) if (anc / 'ꘖ/apps/magento/config.json').is_file()), None)
		if None is cfg_p:
			r: frozenset[str] = frozenset()
		else:
			st = cfg_p.stat()
			key = (cfg_p.as_posix().lower(), st.st_mtime_ns, st.st_size)
			if key not in cls.__OWNED_CACHE:
				try:
					doc = json.loads(cfg_p.read_text(encoding='utf-8'))
					mods = doc.get('owned_modules') if isinstance(doc, Mapping) else None
					cls.__OWNED_CACHE[key] = frozenset((str(k).lower() for k in mods)) if isinstance(mods, Mapping) else frozenset()
				except (OSError, ValueError):
					cls.__OWNED_CACHE[key] = frozenset()
			r = cls.__OWNED_CACHE[key]
		return r
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`VendorPathClassifier.__classify_core_bytes()`
	# @used-by :meth:`VendorPathClassifier.__is_core_or_vendor_path()`
	# @used-by :meth:`VendorPathClassifier.classify()`
	@classmethod
	def __is_patch_artifact(cls, lower: str, candidate_text: str | None) -> bool:
		return lower.startswith('patches/') or lower.endswith(('.diff', '.patch')) or ('composer.json' == lower and cls.__composer_has_patches(candidate_text))
	# 2026-12-28
	# "Permit verified Magento clean-core restoration across boundary guards":
	# https://github.com/dmitry-ai/harness/issues/1147
	# @used-by :meth:`VendorPathClassifier.__classify_core_bytes()`
	# @used-by :meth:`VendorPathClassifier.classify()`
	@staticmethod
	def __is_pre_adapted_canon(canon: str, cand: str | bytes) -> bool:
		try:
			txt = cand.decode('utf-8') if isinstance(cand, bytes) else cand
			r = WinAdaptationCatalog.matches_canonical_adaptation(canon, txt, clean_text=txt, allow_pre_adapted_clean=True)
		except UnicodeDecodeError:
			r = False
		return r
	# 2026-12-28
	# "Permit verified Magento clean-core restoration across boundary guards":
	# https://github.com/dmitry-ai/harness/issues/1147
	# @used-by :meth:`VendorPathClassifier.for_store()`
	@staticmethod
	def __store_cache_key(proj: Path, store: Path, m2v: Path | None) -> tuple[str, str, str, int, int]:
		lock_p = store / 'composer.lock'
		st = lock_p.stat() if lock_p.is_file() else None
		return (proj.as_posix().lower(), store.as_posix().lower(), '' if None is m2v else m2v.as_posix().lower(), st.st_mtime_ns if None is not st else 0, st.st_size if None is not st else 0)
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`VendorPathClassifier.classify()`
	# @used-by :meth:`VendorPathClassifier.classify_bytes()`
	# @used-by :meth:`VendorPathClassifier.is_upstream_store_path()`
	@staticmethod
	def __vendor_package(rel: str) -> str:
		parts = rel.split('/')
		return f'{parts[1]}/{parts[2]}'.lower() if 3 <= len(parts) and 'vendor' == parts[0].lower() else ''
	# 2026-12-28
	# "Permit verified Magento clean-core restoration across boundary guards":
	# https://github.com/dmitry-ai/harness/issues/1147
	# @used-by :meth:`Df.Apps.Magento.Aspect.CorePatchAnnotationSpecification.CorePatchAnnotationSpecification.classify_store_diff()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.ForeignVendorPatchCheck.ForeignVendorPatchCheck.__check_governed_target()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.PayloadProvenanceValidator.PayloadProvenanceValidator.__clean_classifier()`
	# @used-by tests/121–140/125.py::T125::t1
	# @used-by tests/121–140/125.py::T125::t2
	# @used-by tests/121–140/125.py::T125::t3
	@classmethod
	def for_store(cls, config: MagentoProjectConfig, store_root: Path | str, *, project_root: Path | str | None=None, local_versions_root: Path | str | None=None) -> VendorPathClassifier:
		store = Path(store_root).resolve()
		proj = Path(project_root).resolve() if None is not project_root else Path(str(config.to_dict()['project_root'])).resolve()
		m2v = Path(local_versions_root).resolve() if None is not local_versions_root else None
		key = cls.__store_cache_key(proj, store, m2v)
		prov = cls.__REF_CACHE.get(key)
		if None is prov:
			try:
				prov = CleanCoreReferenceProvider.for_project(proj, store, config=config, local_versions_root=m2v)
			except (OSError, ValueError):
				prov = CleanCoreReferenceProvider(store, config=config, local_versions_root=m2v)
			if cls.__REF_CACHE_MAX <= len(cls.__REF_CACHE):
				cls.__REF_CACHE.pop(next(iter(cls.__REF_CACHE)))
			cls.__REF_CACHE[key] = prov
		return cls(config, reference_provider=prov)
	# 2026-12-28
	# "Permit verified Magento clean-core restoration across boundary guards":
	# https://github.com/dmitry-ai/harness/issues/1147
	# @used-by :meth:`Df.Apps.Magento.Aspect.GitignoreHygieneSpecification.GitignoreHygieneSpecification.is_governed_path()`
	# @used-by :meth:`VendorPathClassifier.__is_core_or_vendor_path()`
	# @used-by :meth:`VendorPathClassifier.is_upstream_store_path()`
	@classmethod
	def is_extra_core_path(cls, rel_path: str) -> bool:
		low = str(rel_path or '').replace('\\', '/').lstrip('/').lower()
		return low in cls.EXTRA_CORE_FILES or (any((low.startswith(p) for p in cls.EXTRA_CORE_PREFIXES)) and 'pub/errors/local.xml' != low)
	# 2026-12-29
	# "Exempt upstream Magento core files from personal style, param, and arch gates":
	# https://github.com/dmitry-ai/harness/issues/1225
	# @used-by :meth:`Df.Apps.Magento.Aspect.CorePatchAnnotationSpecification.CorePatchAnnotationSpecification.classify_store_diff()`
	# @used-by tests/121–140/126.py::T126::t1
	@classmethod
	def is_upstream_store_path(cls, repo_root: Path | str | None, rel_path: str) -> bool:
		r = False
		if None is not repo_root and rel_path:
			root = Path(repo_root).resolve()
			low = WinAdaptationCatalog.normalize_path(rel_path).lower()
			pkg = cls.__vendor_package(low)
			is_pub = low.startswith('pub/') and low.endswith('.php') and 1 == low.count('/')
			if cls.__is_magento_store_root(root) and (not low.startswith('vendor/mage2pro/')):
				r = cls.is_extra_core_path(low) or is_pub or any((low.startswith(p) for p in cls.__CORE_PREFIXES)) or (low.startswith('vendor/') and pkg not in cls.__owned_packages_for_store(root))
		return r