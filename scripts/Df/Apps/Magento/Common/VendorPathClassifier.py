# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from typing import Any
from Df.Apps.Magento.Common.CleanCoreReferenceProvider import CleanCoreReferenceProvider
from Df.Apps.Magento.Common.MagentoProjectConfig import MagentoProjectConfig
from Df.Apps.Magento.Common.WinAdaptationCatalog import WinAdaptationCatalog
import json
# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
class VendorPathClassifier:
	CORE_OR_VENDOR_MODIFICATION = 'CORE_OR_VENDOR_MODIFICATION'
	OUR_MODULE = 'OUR_MODULE'
	STORE_CUSTOM = 'STORE_CUSTOM'
	WIN_ADAPTATION = 'WIN_ADAPTATION'
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	__CORE_PREFIXES = ('app/code/magento/', 'bin/', 'lib/', 'phpserver/', 'setup/')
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
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`VendorPathClassifier.__is_patch_artifact()`
	@staticmethod
	def __composer_has_patches(candidate_text: str | None) -> bool:
		r = False
		if candidate_text:
			try:
				doc = json.loads(candidate_text)
				extra = doc.get('extra') if isinstance(doc, Mapping) else None
				r = isinstance(extra, Mapping) and bool(extra.get('patches'))
			except ValueError:
				r = False
		return r
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`VendorPathClassifier.classify()`
	@classmethod
	def __is_core_or_vendor_path(cls, lower: str, pkg: str, candidate_text: str | None) -> bool:
		is_pub_entry = lower.startswith('pub/') and lower.endswith('.php') and 1 == lower.count('/')
		return bool(pkg) or lower.startswith('vendor/') or is_pub_entry or cls.__is_patch_artifact(lower, candidate_text) or any((lower.startswith(p) for p in cls.__CORE_PREFIXES))
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`VendorPathClassifier.__is_core_or_vendor_path()`
	@classmethod
	def __is_patch_artifact(cls, lower: str, candidate_text: str | None) -> bool:
		return lower.startswith('patches/') or lower.endswith(('.diff', '.patch')) or ('composer.json' == lower and cls.__composer_has_patches(candidate_text))
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :meth:`VendorPathClassifier.__verify_win_adaptation()`
	def __resolve_clean(self, canon: str, clean_text: str | None, allow_pre: bool) -> tuple[str | None, bool]:
		if None is not clean_text:
			r: tuple[str | None, bool] = (clean_text, allow_pre)
		elif None is self.__ref:
			r = (None, False)
		else:
			ref = self.__ref.resolve(canon)
			raw = ref.get('bytes') if ref['found'] else None
			r = (raw.decode('utf-8', errors='replace') if isinstance(raw, bytes) else None, allow_pre or ('monorepo_head' == ref.get('source')))
		return r
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`VendorPathClassifier.classify()`
	@staticmethod
	def __vendor_package(rel: str) -> str:
		parts = rel.split('/')
		return f'{parts[1]}/{parts[2]}'.lower() if 3 <= len(parts) and 'vendor' == parts[0].lower() else ''
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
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
	# @used-by :meth:`Df.Apps.Magento.Aspect.ForeignVendorPatchCheck.ForeignVendorPatchCheck.__check_store_target()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.GitignoreHygieneSpecification.GitignoreHygieneSpecification.__validate_block()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.VendorPatchHygieneCheck.VendorPatchHygieneCheck.__validate_code_file()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.PayloadProvenanceValidator.PayloadProvenanceValidator.__check_foreign_vendor()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.PayloadProvenanceValidator.PayloadProvenanceValidator.__check_safety_upload()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.PayloadProvenanceValidator.PayloadProvenanceValidator.__validate_delete()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.PayloadProvenanceValidator.PayloadProvenanceValidator.__validate_upload()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.PayloadProvenanceValidator.PayloadProvenanceValidator.compute_non_git_digests()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.VendorOverlayRestorer.VendorOverlayRestorer.list_whitelisted_overlays()`
	# @used-by :meth:`Df.Apps.Magento.Sync.CoreModificationAuditor.CoreModificationAuditor.__classify_modified()`
	# @used-by tests/1–20/12.py::T12::t12
	# @used-by tests/1–20/12.py::T12::t6
	# @used-by tests/1–20/12.py::T12::t8
	# @used-by tests/61–80/69.py::T69::t11
	def classify(self, rel_path: str, *, candidate_text: str | None=None, clean_text: str | None=None, allow_pre_adapted_clean: bool=False) -> dict[str, Any]:
		rel = WinAdaptationCatalog.normalize_path(rel_path)
		lower = rel.lower()
		pkg = self.__vendor_package(rel)
		scope = self.__config.module_scope(pkg) if pkg else None
		canon = WinAdaptationCatalog.canonical_path(rel)
		if None is not scope:
			r: dict[str, Any] = {'classification': self.OUR_MODULE, 'package': pkg, 'rel_path': rel, 'scope': scope, 'win_adaptation_verified': None}
		elif None is not canon:
			cls_name, verified = self.__verify_win_adaptation(canon, candidate_text, clean_text, allow_pre_adapted_clean)
			r = {'classification': cls_name, 'package': pkg, 'rel_path': canon, 'scope': None, 'win_adaptation_verified': verified}
		elif self.__is_core_or_vendor_path(lower, pkg, candidate_text):
			r = {'classification': self.CORE_OR_VENDOR_MODIFICATION, 'package': pkg, 'rel_path': rel, 'scope': None, 'win_adaptation_verified': None}
		else:
			r = {'classification': self.STORE_CUSTOM, 'package': '', 'rel_path': rel, 'scope': None, 'win_adaptation_verified': None}
		return r