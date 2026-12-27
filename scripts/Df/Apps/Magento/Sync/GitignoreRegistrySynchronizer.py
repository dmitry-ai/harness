# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
# 2026-12-28
# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
# https://github.com/dmitry-ai/harness/issues/1140
from Df.Apps.Magento.Aspect.VendorPatchHygieneCheck import VendorPatchHygieneCheck
from Df.Apps.Magento.Common.CleanCoreReferenceProvider import CleanCoreReferenceProvider
from Df.Apps.Magento.Common.MagentoProjectConfig import MagentoProjectConfig
from Df.Apps.Magento.Common.WinAdaptationCatalog import WinAdaptationCatalog
from Df.Apps.Magento.Sync.CoreModificationAuditor import CoreModificationAuditor
from Df.Harness.Deploy.EnvironmentRegistry import EnvironmentRegistry
import os
# 2026-12-26 "Implement Magento clean-core sync subsystem and declarative apps/magento package": https://github.com/dmitry-ai/harness/issues/964
class GitignoreRegistrySynchronizer:
	# 2026-12-26 "Implement Magento clean-core sync subsystem and declarative apps/magento package": https://github.com/dmitry-ai/harness/issues/964
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.__finalize_pulled()`
	# @used-by :meth:`GitignoreRegistrySynchronizer.for_project()`
	# @used-by tests/101–120/104.py::T104::t4
	# @used-by tests/101–120/104.py::T104::t5
	# @used-by tests/1–20/16.py::T16::t10
	# @used-by tests/1–20/16.py::T16::t2
	# @used-by tests/1–20/16.py::T16::t7
	# @used-by tests/21–40/38.py::T38::t3
	def __init__(self, store_root: Path | str, config: MagentoProjectConfig, *, reference_provider: CleanCoreReferenceProvider | None=None, auditor: CoreModificationAuditor | None=None) -> None:
		self.__store = Path(store_root).resolve()
		self.__config = config
		# 2026-12-28
		# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
		# https://github.com/dmitry-ai/harness/issues/1140
		self.__ref = reference_provider if None is not reference_provider else CleanCoreReferenceProvider(self.__store, config=config)
		self.__auditor = auditor if None is not auditor else CoreModificationAuditor(self.__store, config, reference_provider=self.__ref)
	# 2026-12-28
	# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
	# https://github.com/dmitry-ai/harness/issues/1140
	# @used-by :meth:`GitignoreRegistrySynchronizer.sync()`
	def __build_diagnostic(self, audit: Mapping[str, Any], gi: Path, extra_whitelist: Sequence[str]) -> dict[str, Any]:
		wl_low = set(CoreModificationAuditor.read_gitignore_whitelist(self.__store))
		extra_norm = tuple(sorted({WinAdaptationCatalog.normalize_path(p) for p in extra_whitelist if str(p or '').strip()}))
		extra_low = {p.lower() for p in extra_norm}
		to_add = tuple(sorted({*audit['untracked_modifications'], *(p for p in extra_norm if p.lower() not in wl_low)}))
		to_remove = tuple((p for p in audit['stale_clean_entries'] if p.lower() not in extra_low))
		gi_ok = gi.is_file()
		hyg_v = self.__hygiene_violations(gi)
		in_sync = all((gi_ok, not to_add, not to_remove, not hyg_v))
		return {'added': to_add, 'audit': audit, 'changed': False, 'check': True, 'errors': (), 'gitignore_exists': gi_ok, 'gitignore_path': gi.as_posix(), 'hygiene_violations': hyg_v, 'in_sync': in_sync, 'read_only': True, 'removed': to_remove, 'valid': in_sync}
	# 2026-12-28
	# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
	# https://github.com/dmitry-ai/harness/issues/1140
	# @used-by :meth:`GitignoreRegistrySynchronizer.__build_diagnostic()`
	def __hygiene_violations(self, gi: Path) -> tuple[str, ...]:
		if not gi.is_file():
			r: tuple[str, ...] = ()
		else:
			lines = {ln.strip() for ln in gi.read_text(encoding='utf-8', errors='replace').splitlines()}
			scaf = tuple((f"MAGENTO-2: Root .gitignore lacks required scaffold entry '{tok}'" for tok in ('*', '!*/') if tok not in lines))
			rep = VendorPatchHygieneCheck.audit_repository(self.__store, config=self.__config, project_root=self.__config.to_dict()['project_root'], reference_provider=self.__ref)
			r = (*scaf, *tuple(rep.get('violations') or ()))
		return r
	# 2026-12-26 "Implement Magento clean-core sync subsystem and declarative apps/magento package": https://github.com/dmitry-ai/harness/issues/964
	# @used-by :meth:`GitignoreRegistrySynchronizer.resolve_project_store()`
	@staticmethod
	def __local_env_store(project_root: Path) -> Path | None:
		r: Path | None = None
		try:
			reg = EnvironmentRegistry.load(project_root)
			if 'local' in reg.env_names() and reg.get('local').get('root_dir'):
				r = Path(reg.get('local')['root_dir']).resolve()
		except (FileNotFoundError, OSError, ValueError):
			r = None
		return r
	# 2026-12-26 "Implement Magento clean-core sync subsystem and declarative apps/magento package": https://github.com/dmitry-ai/harness/issues/964
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.exec_sync()`
	# @used-by tests/1–20/16.py::T16::t8
	@classmethod
	def for_project(cls, project_root: Path | str, *, store_root: Path | str | None=None, local_versions_root: Path | str | None=None) -> GitignoreRegistrySynchronizer:
		proj = Path(project_root).resolve()
		cfg = MagentoProjectConfig.load(proj)
		# 2026-12-28
		# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
		# https://github.com/dmitry-ai/harness/issues/1140
		store, m2v = cls.resolve_project_store(proj, store_root, cfg, local_versions_root)
		# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
		prov = CleanCoreReferenceProvider.for_project(proj, store, config=cfg, local_versions_root=m2v)
		return cls(store, cfg, reference_provider=prov)
	# 2026-12-26 "Implement Magento clean-core sync subsystem and declarative apps/magento package": https://github.com/dmitry-ai/harness/issues/964
	# 2026-12-28
	# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
	# https://github.com/dmitry-ai/harness/issues/1140
	# @used-by :meth:`Df.Apps.Magento.Sync.CoreBaselineStager.CoreBaselineStager.for_project()`
	# @used-by :meth:`GitignoreRegistrySynchronizer.for_project()`
	# @used-by tests/101–120/104.py::T104::t12
	@classmethod
	def resolve_project_store(cls, project_root: Path, explicit_store: Path | str | None, cfg: MagentoProjectConfig, explicit_m2v: Path | str | None) -> tuple[Path, Path | None]:
		store = Path(explicit_store).resolve() if None is not explicit_store else cls.__local_env_store(project_root)
		m2v = Path(explicit_m2v).resolve() if None is not explicit_m2v else None
		v_key = str(cfg.reference_policy.get('local_versions_root_var') or 'M2_VERSIONS_ROOT').strip()
		if None is store or None is m2v:
			from agent_tools.path_registry import project_paths
			pp = project_paths(project_root)
			store = store if None is not store else Path(pp.paths_str.get('client_code_dir') or pp.var('MAGENTO_CODE_DIR') or str(project_root)).resolve()
			raw_v = str(pp.var(v_key) or os.environ.get(v_key) or '').strip()
			m2v = m2v if None is not m2v else (Path(raw_v).resolve() if raw_v and '${' not in raw_v else None)
		return (store, m2v)
	# 2026-12-26 "Implement Magento clean-core sync subsystem and declarative apps/magento package": https://github.com/dmitry-ai/harness/issues/964
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.exec_sync()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.__finalize_pulled()`
	# @used-by tests/101–120/104.py::T104::t4
	# @used-by tests/101–120/104.py::T104::t5
	# @used-by tests/1–20/16.py::T16::t10
	# @used-by tests/1–20/16.py::T16::t2
	# @used-by tests/1–20/16.py::T16::t7
	# @used-by tests/1–20/16.py::T16::t8
	# @used-by tests/21–40/38.py::T38::t3
	def sync(self, *, check: bool=True, extra_whitelist: Sequence[str]=()) -> dict[str, Any]:
		_ = check
		audit = self.__auditor.audit()
		gi = self.__store / '.gitignore'
		# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
		audit_errs = tuple(audit.get('errors') or ())
		if audit_errs:
			# 2026-12-28
			# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
			# https://github.com/dmitry-ai/harness/issues/1140
			r: dict[str, Any] = {'added': (), 'audit': audit, 'changed': False, 'check': True, 'errors': audit_errs, 'gitignore_exists': gi.is_file(), 'gitignore_path': gi.as_posix(), 'hygiene_violations': (), 'in_sync': False, 'read_only': True, 'removed': (), 'valid': False}
		else:
			r = self.__build_diagnostic(audit, gi, extra_whitelist)
		return r