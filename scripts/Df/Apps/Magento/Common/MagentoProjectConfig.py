# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any
import json
import re
_PKG_RE = re.compile(r'^[a-z0-9](?:[_.-]?[a-z0-9]+)*/[a-z0-9](?:[_.-]?[a-z0-9]+)*$')
# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
class MagentoProjectConfig:
	__ALLOWED_SCOPES = frozenset({'dedicated', 'shared'})
	__DEFAULT_REF_POLICY = {'local_versions_root_var': 'M2_VERSIONS_ROOT', 'official_git_repo': 'https://github.com/magento/magento2.git'}
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`Df.Apps.Magento.Aspect.VendorPatchHygieneCheck.VendorPatchHygieneCheck.audit_repository()`
	# @used-by :meth:`MagentoProjectConfig.load()`
	# @used-by tests/1–20/12.py::T12::t12
	# @used-by tests/1–20/12.py::T12::t15
	# @used-by tests/1–20/12.py::T12::t2
	# @used-by tests/1–20/12.py::T12::t6
	# @used-by tests/1–20/12.py::T12::t8
	# @used-by tests/21–40/32.py::T32::t10
	# @used-by tests/21–40/39.py::T39::t14
	# @used-by tests/21–40/40.py::T40::t5
	def __init__(self, project_root: Path, config_path: Path, default_branch: str, owned_modules: Mapping[str, str], reference_policy: Mapping[str, Any]) -> None:
		self.__project_root = Path(project_root).resolve()
		self.__config_path = Path(config_path).resolve()
		self.__default_branch = str(default_branch or 'main').strip() or 'main'
		self.__owned_modules = self.__validate_owned(owned_modules)
		self.__reference_policy = {**self.__DEFAULT_REF_POLICY, **{str(k): v for k, v in reference_policy.items()}}
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by tests/1–20/12.py::T12::t1
	def dedicated_modules(self) -> tuple[str, ...]:
		return tuple(sorted((k for k, v in self.__owned_modules.items() if 'dedicated' == v)))
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by tests/1–20/12.py::T12::t1
	@property
	def default_branch(self) -> str:
		return self.__default_branch
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`Df.Apps.Magento.Aspect.PhpTestHygieneCheck.PhpTestHygieneCheck.__is_strict_pkg()`
	# @used-by tests/1–20/12.py::T12::t1
	def is_owned_module(self, package_name: str) -> bool:
		return None is not self.module_scope(package_name)
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`Df.Apps.Magento.Aspect.CoreFixModuleScopeCheck.CoreFixModuleScopeCheck.evaluate()`
	# @used-by :meth:`Df.Apps.Magento.Common.VendorPathClassifier.VendorPathClassifier.classify()`
	# @used-by :meth:`Df.Apps.Magento.Common.VendorPathClassifier.VendorPathClassifier.classify_bytes()`
	# @used-by :meth:`MagentoProjectConfig.is_owned_module()`
	# @used-by tests/1–20/12.py::T12::t1
	def module_scope(self, package_name: str) -> str | None:
		return self.__owned_modules.get(str(package_name or '').strip().lower())
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.__collect_candidate_repos()`
	# @used-by :meth:`Df.Apps.Magento.Common.ComposerModuleLocator.ComposerModuleLocator.locate_owned()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.__build_owned_touches()`
	# @used-by :meth:`Df.Apps.Magento.Sync.CoreModificationAuditor.CoreModificationAuditor.__init__()`
	@property
	def owned_modules(self) -> dict[str, str]:
		return dict(self.__owned_modules)
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`Df.Apps.Magento.Aspect.ForeignVendorPatchCheck.ForeignVendorPatchCheck.__find_store_and_m2v()`
	# @used-by :meth:`Df.Apps.Magento.Common.CleanCoreReferenceProvider.CleanCoreReferenceProvider.__init__()`
	# @used-by :meth:`Df.Apps.Magento.Common.CleanCoreReferenceProvider.CleanCoreReferenceProvider.__resolve_project_m2v()`
	# @used-by :meth:`Df.Apps.Magento.Sync.GitignoreRegistrySynchronizer.GitignoreRegistrySynchronizer.resolve_project_store()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.__resolve_roots()`
	# @used-by :meth:`MagentoProjectConfig.to_dict()`
	@property
	def reference_policy(self) -> dict[str, Any]:
		return dict(self.__reference_policy)
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`Df.Apps.Magento.Aspect.CoreFixModuleScopeCheck.CoreFixModuleScopeCheck.evaluate()`
	# @used-by tests/1–20/12.py::T12::t1
	def shared_modules(self) -> tuple[str, ...]:
		return tuple(sorted((k for k, v in self.__owned_modules.items() if 'shared' == v)))
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`Df.Apps.Magento.Common.VendorPathClassifier.VendorPathClassifier.for_store()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.PayloadProvenanceValidator.PayloadProvenanceValidator.__init__()`
	# @used-by :meth:`Df.Apps.Magento.Sync.GitignoreRegistrySynchronizer.GitignoreRegistrySynchronizer.__hygiene_violations()`
	# @used-by tests/1–20/12.py::T12::t1
	def to_dict(self) -> dict[str, Any]:
		return {'config_path': self.__config_path.as_posix(), 'default_branch': self.__default_branch, 'owned_modules': {k: {'scope': v} for k, v in self.__owned_modules.items()}, 'project_root': self.__project_root.as_posix(), 'reference_policy': self.reference_policy, 'schema_version': 1}
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`MagentoProjectConfig.load()`
	@staticmethod
	def __parse_branch(raw: Mapping[str, Any], cfg_p: Path) -> str:
		if 'default_branch' not in raw:
			r = 'main'
		else:
			val = raw['default_branch']
			if not isinstance(val, str) or not val.strip():
				raise ValueError(f'Magento config default_branch must be a non-empty string: {cfg_p}')
			r = val.strip()
		return r
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`MagentoProjectConfig.load()`
	@staticmethod
	def __parse_owned_map(raw: Any) -> dict[str, str]:
		if None is raw:
			r: dict[str, str] = {}
		elif not isinstance(raw, Mapping):
			raise ValueError('owned_modules must be a JSON object mapping package names to scope configs')
		else:
			r = {}
			for pkg, meta in raw.items():
				scope = str(meta.get('scope') if isinstance(meta, Mapping) else meta).strip().lower()
				r[str(pkg).strip().lower()] = scope
		return r
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`MagentoProjectConfig.load()`
	@staticmethod
	def __parse_schema_version(raw: Mapping[str, Any], cfg_p: Path) -> None:
		if 'schema_version' in raw:
			sv = raw['schema_version']
			if isinstance(sv, bool) or not isinstance(sv, int) or 1 != sv:
				raise ValueError(f'Unsupported Magento config schema_version {sv!r} in {cfg_p}')
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`MagentoProjectConfig.load()`
	@staticmethod
	def __resolve_config_path(root: Path, explicit: Path | str | None) -> Path:
		if None is not explicit:
			r = Path(explicit).resolve()
		else:
			cands = (root / '\ua616/apps/magento/config.json', root / '_/\ua616/apps/magento/config.json')
			r = next((p for p in cands if p.is_file()), cands[0])
		if not r.is_file():
			raise FileNotFoundError(f'Missing Magento app config: {r}')
		return r
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`MagentoProjectConfig.__init__()`
	@classmethod
	def __validate_owned(cls, raw_map: Mapping[str, str]) -> dict[str, str]:
		out: dict[str, str] = {}
		for pkg, scope in sorted(raw_map.items()):
			norm_pkg = str(pkg or '').strip().lower()
			norm_scope = str(scope or '').strip().lower()
			if None is _PKG_RE.fullmatch(norm_pkg):
				raise ValueError(f'Invalid owned Composer package name: {pkg!r}')
			if norm_scope not in cls.__ALLOWED_SCOPES:
				raise ValueError(f'Invalid owned_modules scope {scope!r} for {norm_pkg!r}; expected dedicated or shared')
			out[norm_pkg] = norm_scope
		return out
	# 2026-12-26 "Implement Df.Apps.Magento common models and release specification": https://github.com/dmitry-ai/harness/issues/953
	# @used-by :meth:`Df.Apps.Magento.Aspect.CoreFixModuleScopeCheck.CoreFixModuleScopeCheck.__resolve_pkg_and_config()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.CorePatchAnnotationSpecification.CorePatchAnnotationSpecification.classify_store_diff()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.ForeignVendorPatchCheck.ForeignVendorPatchCheck.__check_store_target()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.PhpTestHygieneCheck.PhpTestHygieneCheck.__is_strict_pkg()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.VendorPatchHygieneCheck.VendorPatchHygieneCheck.__validate_code_file()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.VendorPatchHygieneCheck.VendorPatchHygieneCheck.__validate_file()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.VendorPatchHygieneCheck.VendorPatchHygieneCheck.audit_repository()`
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.__collect_candidate_repos()`
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.collect_non_git_digests()`
	# @used-by :meth:`Df.Apps.Magento.Common.CleanCoreReferenceProvider.CleanCoreReferenceProvider.for_project()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.__init__()`
	# @used-by :meth:`Df.Apps.Magento.Sync.CoreBaselineStager.CoreBaselineStager.for_project()`
	# @used-by :meth:`Df.Apps.Magento.Sync.GitignoreRegistrySynchronizer.GitignoreRegistrySynchronizer.for_project()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.__init__()`
	# @used-by tests/101–120/104.py::T104::_seed
	# @used-by tests/101–120/118.py::T118::t3
	# @used-by tests/101–120/118.py::T118::t5
	# @used-by tests/101–120/118.py::T118::t7
	# @used-by tests/121–140/125.py::T125::_mk_store
	# @used-by tests/121–140/127.py::T127::t4
	# @used-by tests/161–180/167.py::T167::_seed_env
	# @used-by tests/1–20/12.py::T12::t1
	# @used-by tests/1–20/12.py::T12::t15
	# @used-by tests/1–20/15.py::T15::_build_project
	# @used-by tests/1–20/16.py::T16::_seed_store
	# @used-by tests/201–220/202.py::T202::_seed_store
	# @used-by tests/21–40/30.py::T30::_seed_magento
	# @used-by tests/21–40/32.py::T32::_seed_store
	# @used-by tests/21–40/38.py::T38::_seed
	# @used-by tests/21–40/39.py::T39::t11
	# @used-by tests/21–40/39.py::T39::t13
	# @used-by tests/21–40/40.py::T40::_seed
	# @used-by tests/41–60/46.py::T46::_seed_store
	# @used-by tests/61–80/69.py::T69::_seed_monorepo
	# @used-by tests/81–100/100.py::T100::_build_store
	# @used-by tests/81–100/95.py::T95::t5
	@classmethod
	def load(cls, project_root: Path | str, *, config_path: Path | str | None=None) -> MagentoProjectConfig:
		root = Path(project_root).resolve()
		cfg_p = cls.__resolve_config_path(root, config_path)
		raw = json.loads(cfg_p.read_text(encoding='utf-8-sig'))
		if not isinstance(raw, Mapping):
			raise ValueError(f'Magento config must be a JSON object: {cfg_p}')
		cls.__parse_schema_version(raw, cfg_p)
		branch = cls.__parse_branch(raw, cfg_p)
		owned = cls.__parse_owned_map(raw.get('owned_modules'))
		ref_pol = raw.get('reference_policy') if isinstance(raw.get('reference_policy'), Mapping) else {}
		return cls(root, cfg_p, branch, owned, ref_pol)