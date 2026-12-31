# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any
# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
from Df.Apps.Magento.Common.MagentoMonorepoPathMapper import MagentoMonorepoPathMapper
from Df.Apps.Magento.Common.WinAdaptationRecipes import WinAdaptationRecipes
# 2026-12-31
# "Route Magento sync store writes through atomic fsync streams":
# https://github.com/dmitry-ai/harness/issues/1460
from Df.Harness.lib.storage import dfh_replace_bytes
# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
class WinAdaptationCatalog:
	CANONICAL_PATHS = ('pub/get.php', 'setup/src/Magento/Setup/Module/Di/Code/Reader/ClassesScanner.php', 'vendor/magento/framework/Image/Adapter/Gd2.php', 'vendor/magento/framework/Interception/PluginListGenerator.php', 'vendor/magento/framework/View/Element/Template/File/Validator.php', 'vendor/magento/module-catalog/Model/View/Asset/Image.php')
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	MONOREPO_CANONICAL_PATHS = ('pub/get.php', 'setup/src/Magento/Setup/Module/Di/Code/Reader/ClassesScanner.php', 'lib/internal/Magento/Framework/Image/Adapter/Gd2.php', 'lib/internal/Magento/Framework/Interception/PluginListGenerator.php', 'lib/internal/Magento/Framework/View/Element/Template/File/Validator.php', 'app/code/Magento/Catalog/Model/View/Asset/Image.php')
	SOURCE_OF_TRUTH_URL = WinAdaptationRecipes.SOURCE_OF_TRUTH_URL
	__CANONICAL_BY_LOWER = {p.lower(): p for p in (*CANONICAL_PATHS, *MONOREPO_CANONICAL_PATHS)}
	__CONFIG_MARKERS = ('\ua616/apps/magento/config.json', '_/\ua616/apps/magento/config.json')
	__HANDLERS = {'pub/get.php': WinAdaptationRecipes.apply_get_php, 'setup/src/Magento/Setup/Module/Di/Code/Reader/ClassesScanner.php': WinAdaptationRecipes.apply_scanner, 'vendor/magento/framework/Image/Adapter/Gd2.php': WinAdaptationRecipes.apply_gd2, 'vendor/magento/framework/Interception/PluginListGenerator.php': WinAdaptationRecipes.apply_plugin_list, 'vendor/magento/framework/View/Element/Template/File/Validator.php': WinAdaptationRecipes.apply_validator, 'vendor/magento/module-catalog/Model/View/Asset/Image.php': WinAdaptationRecipes.apply_image_asset}
	__KEY_IMAGE = 'vendor/magento/module-catalog/Model/View/Asset/Image.php'
	__OVERLAY_MARKERS = ('\ua616/paths.json', '_/\ua616/paths.json', '.agents/paths.json')
	__RECIPE_KEY_BY_LOWER = {**{p.lower(): p for p in CANONICAL_PATHS}, **{m.lower(): c for c, m in zip(CANONICAL_PATHS, MONOREPO_CANONICAL_PATHS)}}
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :meth:`WinAdaptationCatalog.matches_canonical_adaptation()`
	@classmethod
	def __accepted_token_variants(cls, key: str, clean_text: str, clean_toks: tuple[tuple[str, str], ...], allow_pre: bool) -> tuple[tuple[tuple[str, str], ...], ...]:
		raw_vars = WinAdaptationRecipes.accepted_image_variants(clean_text) if cls.__KEY_IMAGE == key else (cls.apply_to_text(key, clean_text),)
		out: list[tuple[tuple[str, str], ...]] = []
		for txt in raw_vars:
			toks = WinAdaptationRecipes.canonical_php_tokens(txt)
			if toks and (toks != clean_toks or allow_pre):
				out.append(toks)
		return tuple(out)
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :meth:`WinAdaptationCatalog.apply_to_store()`
	@classmethod
	def __apply_one(cls, root: Path, rel: str, clean: str) -> str:
		adapted = cls.apply_to_text(rel, clean)
		if cls.matches_canonical_adaptation(rel, adapted, clean_text=clean):
			target = (root / rel).resolve()
			r = 'unmatched'
			if target.is_relative_to(root):
				# 2026-12-31
				# "Route Magento sync store writes through atomic fsync streams":
				# https://github.com/dmitry-ai/harness/issues/1460
				dfh_replace_bytes(target, adapted.replace('\r\n', '\n').encode('utf-8'))
				r = 'applied'
		elif cls.matches_canonical_adaptation(rel, adapted, clean_text=clean, allow_pre_adapted_clean=True):
			r = 'already_adapted'
		else:
			r = 'unmatched'
		return r
	# 2026-12-27 "Unblock canonical Magento Windows adaptations in upstream read-only repositories and client stores": https://github.com/dmitry-ai/harness/issues/1039
	# @used-by :meth:`WinAdaptationCatalog.matches_store_adaptation()`
	@classmethod
	def __build_reference_provider(cls, store: Path, project_root: Path | None) -> Any:
		proj, has_cfg = cls.__find_project_root(store, project_root)
		if None is not proj and has_cfg:
			from Df.Apps.Magento.Common.CleanCoreReferenceProvider import CleanCoreReferenceProvider
			try:
				r = CleanCoreReferenceProvider.for_project(proj, store)
			except (OSError, ValueError):
				r = cls.__fallback_reference_provider(store)
		else:
			r = cls.__fallback_reference_provider(store, cls.__overlay_m2v(proj) if None is not proj else '')
		return r
	# 2026-12-27 "Unblock canonical Magento Windows adaptations in upstream read-only repositories and client stores": https://github.com/dmitry-ai/harness/issues/1039
	# @used-by :meth:`WinAdaptationCatalog.__build_reference_provider()`
	@staticmethod
	def __fallback_reference_provider(store: Path, overlay_m2v: str='') -> Any:
		import os
		from Df.Apps.Magento.Common.CleanCoreReferenceProvider import CleanCoreReferenceProvider
		from agent_tools.path_registry import load_registry
		raw_m2v = (overlay_m2v or os.environ.get('M2_VERSIONS_ROOT', '') or str(load_registry().resolved_variables.get('M2_VERSIONS_ROOT', ''))).strip()
		m2v = Path(raw_m2v).resolve() if raw_m2v and '${' not in raw_m2v else None
		raw_cc = os.environ.get('COMPOSER_CACHE_FILES_DIR', '').strip()
		cc = Path(raw_cc).resolve() if raw_cc and Path(raw_cc).is_dir() else None
		return CleanCoreReferenceProvider(store, local_versions_root=m2v, composer_cache_dir=cc)
	# 2026-12-27 "Unblock canonical Magento Windows adaptations in upstream read-only repositories and client stores": https://github.com/dmitry-ai/harness/issues/1039
	# @used-by :meth:`WinAdaptationCatalog.__build_reference_provider()`
	@classmethod
	def __find_project_root(cls, store: Path, project_root: Path | None) -> tuple[Path | None, bool]:
		bases = (store, Path(project_root).resolve()) if None is not project_root else (store,)
		r: tuple[Path | None, bool] = (None, False)
		for b in bases:
			hit = cls.__match_markers(b, cls.__CONFIG_MARKERS)
			if None is not hit:
				r = (hit, True)
				break
			ov = cls.__match_markers(b, cls.__OVERLAY_MARKERS)
			if None is not ov:
				r = (ov, False)
				break
		return r
	# 2026-12-27 "Unblock canonical Magento Windows adaptations in upstream read-only repositories and client stores": https://github.com/dmitry-ai/harness/issues/1039
	# @used-by :meth:`WinAdaptationCatalog.__find_project_root()`
	@staticmethod
	def __match_markers(base: Path, markers: tuple[str, ...]) -> Path | None:
		return next((anc for anc in (base, *base.parents) if any(((anc / m).is_file() for m in markers))), None)
	# 2026-12-27 "Unblock canonical Magento Windows adaptations in upstream read-only repositories and client stores": https://github.com/dmitry-ai/harness/issues/1039
	# @used-by :meth:`WinAdaptationCatalog.__build_reference_provider()`
	@staticmethod
	def __overlay_m2v(proj: Path) -> str:
		from agent_tools.path_registry import project_paths
		try:
			pp = project_paths(proj)
			ov = pp.overlay.get('variables') if isinstance(pp.overlay, dict) else {}
			r = str(pp.var('M2_VERSIONS_ROOT') or '').strip() if isinstance(ov, dict) and 'M2_VERSIONS_ROOT' in ov else ''
		except (OSError, ValueError):
			r = ''
		return r
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :meth:`WinAdaptationCatalog.apply_to_text()`
	# @used-by :meth:`WinAdaptationCatalog.matches_canonical_adaptation()`
	# @used-by :meth:`WinAdaptationCatalog.source_links_for()`
	@classmethod
	def __recipe_key(cls, rel_path: str) -> str | None:
		return cls.__RECIPE_KEY_BY_LOWER.get(cls.normalize_path(rel_path).lower())
	# 2026-12-27 "Unblock canonical Magento Windows adaptations in upstream read-only repositories and client stores": https://github.com/dmitry-ai/harness/issues/1039
	# @used-by :meth:`WinAdaptationCatalog.matches_store_adaptation()`
	@staticmethod
	def __resolve_clean_for_ref(ref: Mapping[str, Any], baseline_text: str | None, candidate_text: str) -> str | None:
		r: str | None = None
		if ref['found'] and isinstance(ref['bytes'], bytes):
			clean = ref['bytes'].decode('utf-8', errors='replace')
			if 'monorepo_head' != ref['source']:
				r = clean
			elif clean != candidate_text.replace('\r\n', '\n').replace('\r', '\n'):
				r = clean
			elif None is not baseline_text:
				r = baseline_text
		return r
	# 2026-12-27 "Unblock canonical Magento Windows adaptations in upstream read-only repositories and client stores": https://github.com/dmitry-ai/harness/issues/1039
	# @used-by :meth:`WinAdaptationCatalog.matches_store_adaptation()`
	@staticmethod
	def __resolve_store_rel(path: str | Path, store: Path) -> str | None:
		cand = Path(path)
		full = cand.resolve() if cand.is_absolute() else (store / cand).resolve()
		return full.relative_to(store).as_posix() if full.is_relative_to(store) else None
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.__apply_adaptations()`
	# @used-by tests/1–20/12.py::T12::t8
	# @used-by tests/201–220/202.py::T202::t2
	# @used-by tests/21–40/39.py::T39::t1
	# @used-by tests/61–80/69.py::T69::t10
	@classmethod
	def apply_to_store(cls, store_root: Path | str, clean_provider: Any) -> dict[str, Any]:
		root = Path(store_root).resolve()
		# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
		# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
		buckets: dict[str, list[str]] = {'already_adapted': [], 'applied': [], 'missing': [], 'unmatched': []}
		paths = cls.MONOREPO_CANONICAL_PATHS if MagentoMonorepoPathMapper.is_monorepo_checkout(root) else cls.CANONICAL_PATHS
		for rel in paths:
			clean = clean_provider.read_clean_text(rel)
			bucket = 'missing' if None is clean else cls.__apply_one(root, rel, clean)
			buckets[bucket].append(rel)
		return {**buckets, 'store_root': root.as_posix()}
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.__apply_adaptations()`
	# @used-by :meth:`WinAdaptationCatalog.__accepted_token_variants()`
	# @used-by :meth:`WinAdaptationCatalog.__apply_one()`
	# @used-by tests/1–20/12.py::T12::t12
	# @used-by tests/1–20/12.py::T12::t16
	# @used-by tests/1–20/12.py::T12::t3
	# @used-by tests/1–20/12.py::T12::t6
	# @used-by tests/1–20/14.py::T14::t6
	# @used-by tests/1–20/16.py::T16::t1
	# @used-by tests/61–80/69.py::T69::t5
	# @used-by tests/61–80/69.py::T69::t6
	# @used-by tests/61–80/69.py::T69::t7
	# @used-by tests/61–80/69.py::T69::t8
	# @used-by tests/61–80/69.py::T69::t9
	# @used-by tests/81–100/100.py::T100::t4
	@classmethod
	def apply_to_text(cls, rel_path: str, clean_text: str) -> str:
		# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
		key = cls.__recipe_key(rel_path)
		fn = cls.__HANDLERS.get(key or '')
		if None is fn:
			raise ValueError(f'Path is not a canonical Windows adaptation target: {rel_path!r}')
		return fn(str(clean_text or '').replace('\r\n', '\n').replace('\r', '\n'))
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`Df.Apps.Magento.Common.VendorPathClassifier.VendorPathClassifier.classify()`
	# @used-by :meth:`Df.Apps.Magento.Common.VendorPathClassifier.VendorPathClassifier.classify_bytes()`
	# @used-by :meth:`WinAdaptationCatalog.is_canonical_path()`
	# @used-by tests/61–80/69.py::T69::t5
	@classmethod
	def canonical_path(cls, rel_path: str) -> str | None:
		return cls.__CANONICAL_BY_LOWER.get(cls.normalize_path(rel_path).lower())
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`Df.Apps.Magento.Sync.CoreModificationAuditor.CoreModificationAuditor.__is_committed_monorepo_win()`
	# @used-by :meth:`WinAdaptationCatalog.matches_store_adaptation()`
	# @used-by tests/1–20/12.py::T12::t3
	# @used-by tests/61–80/69.py::T69::t5
	@classmethod
	def is_canonical_path(cls, rel_path: str) -> bool:
		return None is not cls.canonical_path(rel_path)
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by :meth:`Df.Apps.Magento.Aspect.CorePatchAnnotationSpecification.CorePatchAnnotationSpecification.__validate_added()`
	# @used-by :meth:`Df.Apps.Magento.Common.VendorPathClassifier.VendorPathClassifier.__is_pre_adapted_canon()`
	# @used-by :meth:`Df.Apps.Magento.Common.VendorPathClassifier.VendorPathClassifier.__verify_win_adaptation()`
	# @used-by :meth:`Df.Apps.Magento.Sync.CoreModificationAuditor.CoreModificationAuditor.__is_committed_monorepo_win()`
	# @used-by :meth:`WinAdaptationCatalog.__apply_one()`
	# @used-by :meth:`WinAdaptationCatalog.matches_store_adaptation()`
	# @used-by tests/1–20/12.py::T12::t12
	# @used-by tests/1–20/12.py::T12::t16
	# @used-by tests/1–20/12.py::T12::t3
	# @used-by tests/21–40/39.py::T39::t1
	# @used-by tests/61–80/69.py::T69::t10
	# @used-by tests/61–80/69.py::T69::t14
	# @used-by tests/61–80/69.py::T69::t7
	# @used-by tests/61–80/69.py::T69::t8
	# @used-by tests/61–80/69.py::T69::t9
	@classmethod
	def matches_canonical_adaptation(cls, rel_path: str, candidate_text: str, *, clean_text: str, allow_pre_adapted_clean: bool=False) -> bool:
		key = cls.__recipe_key(rel_path)
		if None is key or (not WinAdaptationRecipes.is_adapted_text(key, candidate_text)):
			r = False
		else:
			cand_toks = WinAdaptationRecipes.canonical_php_tokens(candidate_text)
			clean_toks = WinAdaptationRecipes.canonical_php_tokens(clean_text)
			r = bool(cand_toks and clean_toks) and cand_toks in cls.__accepted_token_variants(key, clean_text, clean_toks, allow_pre_adapted_clean)
		return r
	# 2026-12-27 "Unblock canonical Magento Windows adaptations in upstream read-only repositories and client stores": https://github.com/dmitry-ai/harness/issues/1039
	# @used-by tests/61–80/71.py::T71::t10
	# @used-by tests/61–80/71.py::T71::t4
	@classmethod
	def matches_store_adaptation(cls, repo_root: Path | str, path: str | Path, diff: tuple[str | None, str], *, project_root: Path | None=None) -> bool:
		baseline_text, candidate_text = diff
		r = False
		if candidate_text:
			store = Path(repo_root).resolve()
			rel = cls.__resolve_store_rel(path, store)
			if None is not rel and cls.is_canonical_path(rel):
				ref = cls.__build_reference_provider(store, project_root).resolve(rel)
				clean = cls.__resolve_clean_for_ref(ref, baseline_text, candidate_text)
				if None is not clean:
					r = cls.matches_canonical_adaptation(rel, candidate_text, clean_text=clean)
		return r
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`Df.Apps.Magento.Aspect.CorePatchAnnotationSpecification.CorePatchAnnotationSpecification.classify_store_diff()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.ForeignVendorPatchCheck.ForeignVendorPatchCheck.__evaluate_staged()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.GitignoreHygieneSpecification.GitignoreHygieneSpecification.__parse_inversion()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.VendorPatchHygieneCheck.VendorPatchHygieneCheck.evaluate()`
	# @used-by :meth:`Df.Apps.Magento.Common.VendorPathClassifier.VendorPathClassifier.classify()`
	# @used-by :meth:`Df.Apps.Magento.Common.VendorPathClassifier.VendorPathClassifier.classify_bytes()`
	# @used-by :meth:`Df.Apps.Magento.Common.VendorPathClassifier.VendorPathClassifier.is_upstream_store_path()`
	# @used-by :meth:`Df.Apps.Magento.Common.XmlDomClassifier.XmlDomClassifier.analyze_change()`
	# @used-by :meth:`Df.Apps.Magento.Common.XmlDomClassifier.XmlDomClassifier.classify_path()`
	# @used-by :meth:`Df.Apps.Magento.Sync.CoreBaselineStager.CoreBaselineStager.__validate_one_target()`
	# @used-by :meth:`Df.Apps.Magento.Sync.CoreModificationAuditor.CoreModificationAuditor.__push_candidate()`
	# @used-by :meth:`Df.Apps.Magento.Sync.CoreModificationAuditor.CoreModificationAuditor.read_gitignore_whitelist()`
	# @used-by :meth:`Df.Apps.Magento.Sync.GitignoreRegistrySynchronizer.GitignoreRegistrySynchronizer.__build_diagnostic()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.__expected_env_drift_set()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.__local_confined_hashes()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.__safe_prune_root()`
	# @used-by :meth:`Df.Apps.Magento.Sync.SnapshotPolicySpecification.SnapshotPolicySpecification.__init__()`
	# @used-by :meth:`Df.Apps.Magento.Sync.SnapshotPolicySpecification.SnapshotPolicySpecification.is_path_allowed()`
	# @used-by :meth:`WinAdaptationCatalog.__recipe_key()`
	# @used-by :meth:`WinAdaptationCatalog.canonical_path()`
	@staticmethod
	def normalize_path(raw: str) -> str:
		norm = str(raw or '').strip().replace('\\', '/')
		while norm.startswith('./'):
			norm = norm[2:]
		norm = norm.lstrip('/')
		parts = norm.split('/') if norm else []
		if '\x00' in norm or '..' in parts or '.' in parts or '' in parts:
			raise ValueError(f'Unsafe relative path: {raw!r}')
		return norm
	# 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012
	# @used-by tests/61–80/69.py::T69::t5
	@classmethod
	def source_links_for(cls, rel_path: str) -> tuple[str, ...]:
		key = cls.__recipe_key(rel_path)
		return WinAdaptationRecipes.SOURCE_LINKS.get(key or '', ())