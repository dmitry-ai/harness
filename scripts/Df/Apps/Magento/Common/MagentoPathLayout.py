# 2027-01-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Apps.Magento.Common.MagentoPathNameContract import MagentoPathNameContract as M
from Df.Core.lib.fs.path.ds.cc import df_cc_path_p
from Df.Harness.Path.Layout import Layout
from Df.Harness.Path.PathNameContract import PathNameContract as N
from Df.Harness.Path.Urls import Urls
# 2027-01-02
# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
class MagentoPathLayout:
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by :meth:`MagentoPathLayout.core_helper_cache_dir()`
	# @used-by :meth:`MagentoPathLayout.exemplar_cache_dir()`
	# @used-by :meth:`MagentoPathLayout.exemplar_prime_dir()`
	# @used-by :meth:`MagentoPathLayout.phpstan_cache_dir()`
	# @used-by :meth:`MagentoPathLayout.verify_receipts_dir()`
	@staticmethod
	def __local_by_ver(root: Path | str, v3_parts: tuple[Any, ...], v2_parts: tuple[Any, ...], opts: tuple[bool, bool]) -> Path:
		fast, ensure_gi = opts
		parts = v3_parts if Layout.is_v3(root, fast=fast) else v2_parts
		return Layout.local(root, *parts, fast=fast, ensure_gitignore=ensure_gi)
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by :meth:`MagentoPathLayout.app_config_file()`
	# @used-by :meth:`MagentoPathLayout.has_app_config()`
	@staticmethod
	def app_config_candidates(root: Path | str, *, fast: bool=False) -> tuple[Path, ...]:
		return Layout.app_candidates(root, M.MAGENTO, M.CONFIG_JSON, fast=fast)
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by tests/261–280/262.py::T262::t5
	@classmethod
	def app_config_file(cls, root: Path | str, *, fast: bool=False) -> Path:
		return Layout.existing_or_primary(cls.app_config_candidates(root, fast=fast), files_only=True)
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by tests/261–280/262.py::T262::t4
	@classmethod
	def core_helper_cache_dir(cls, root: Path | str, *, fast: bool=False, ensure_gitignore: bool=False) -> Path:
		return cls.__local_by_ver(root, (M.CATALOGS, M.CORE_HELPER_CATALOG), (M.CORE_HELPER_CATALOG,), (fast, ensure_gitignore))
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by tests/261–280/262.py::T262::t7
	@staticmethod
	def core_lib_dir(core_root: Path | str) -> Path:
		return df_cc_path_p(Path(core_root).resolve(), M.CORE, M.LIB)
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by tests/261–280/262.py::T262::t7
	@staticmethod
	def deferred_lock_sync_candidates(root: Path | str, *, fast: bool=False) -> tuple[Path, ...]:
		return Layout.local_candidates(root, M.DEPLOY, M.DEFERRED_LOCK_SYNC_JSON, fast=fast)
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by tests/261–280/262.py::T262::t4
	@staticmethod
	def deferred_lock_sync_file(root: Path | str, *, fast: bool=False, ensure_gitignore: bool=False) -> Path:
		return Layout.local(root, M.DEPLOY, M.DEFERRED_LOCK_SYNC_JSON, fast=fast, ensure_gitignore=ensure_gitignore)
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by tests/261–280/262.py::T262::t7
	@staticmethod
	def deploy_dry_run_stage_dir(root: Path | str, *parts: Any, fast: bool=False, ensure_gitignore: bool=False) -> Path:
		return Layout.local(root, M.DEPLOY, M.DRY_RUN_STAGE, *parts, fast=fast, ensure_gitignore=ensure_gitignore)
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by tests/261–280/262.py::T262::t7
	@staticmethod
	def deploy_leases_dir(root: Path | str, *parts: Any, fast: bool=False, ensure_gitignore: bool=False) -> Path:
		return Layout.local(root, M.DEPLOY, M.LEASES, *parts, fast=fast, ensure_gitignore=ensure_gitignore)
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by tests/261–280/262.py::T262::t7
	@staticmethod
	def deploy_rollback_stage_dir(root: Path | str, *parts: Any, fast: bool=False, ensure_gitignore: bool=False) -> Path:
		return Layout.local(root, M.DEPLOY, M.ROLLBACK_STAGE, *parts, fast=fast, ensure_gitignore=ensure_gitignore)
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by tests/261–280/262.py::T262::t4
	@staticmethod
	def deploy_staged_dir(root: Path | str, *parts: Any, fast: bool=False, ensure_gitignore: bool=False) -> Path:
		return Layout.local(root, M.DEPLOY, M.STAGED, *parts, fast=fast, ensure_gitignore=ensure_gitignore)
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by tests/261–280/262.py::T262::t4
	@classmethod
	def exemplar_cache_dir(cls, root: Path | str, *, fast: bool=False, ensure_gitignore: bool=False) -> Path:
		return cls.__local_by_ver(root, (M.CATALOGS, M.EXEMPLAR_CACHE), (M.EXEMPLAR_CACHE,), (fast, ensure_gitignore))
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by tests/261–280/262.py::T262::t4
	@classmethod
	def exemplar_prime_dir(cls, root: Path | str, *, fast: bool=False, ensure_gitignore: bool=False) -> Path:
		return cls.__local_by_ver(root, (M.CATALOGS, M.EXEMPLAR_PRIME), (M.EXEMPLAR_PRIME,), (fast, ensure_gitignore))
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by tests/261–280/262.py::T262::t7
	@classmethod
	def has_app_config(cls, root: Path | str, *, fast: bool=False) -> bool:
		return any((p.is_file() for p in cls.app_config_candidates(root, fast=fast)))
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by tests/261–280/262.py::T262::t7
	@staticmethod
	def idea_inspect_dir(root: Path | str, instance_name: str, *, fast: bool=False, ensure_gitignore: bool=False) -> Path:
		return Layout.local(root, M.IDEA_INSPECT, instance_name, fast=fast, ensure_gitignore=ensure_gitignore)
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by tests/261–280/262.py::T262::t7
	@staticmethod
	def idea_sandbox_dir(root: Path | str, slug: str, *, fast: bool=False, ensure_gitignore: bool=False) -> Path:
		return Layout.temp(root, M.IDEA_INSPECT_SANDBOX, slug, fast=fast, ensure_gitignore=ensure_gitignore)
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by tests/261–280/262.py::T262::t5
	@staticmethod
	def m_latest_core_dir(m_latest_root: Path | str) -> Path:
		return df_cc_path_p(Layout.software_deliverables_dir(m_latest_root, N.WEBSITE, M.MAGENTO_MAJOR_2, M.LATEST, N.SOFTWARE), M.VENDOR, M.MAGE2PRO, M.CORE_PKG)
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by tests/261–280/262.py::T262::t4
	@staticmethod
	def official_git_repo_url() -> str:
		return Urls.github_repo(M.MAGENTO, M.MAGENTO2_GIT)
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by tests/261–280/262.py::T262::t4
	@classmethod
	def phpstan_cache_dir(cls, root: Path | str, slug: str, *, fast: bool=False, ensure_gitignore: bool=False) -> Path:
		return cls.__local_by_ver(root, (M.PHPSTAN, slug), (M.LEGACY_PHPSTAN_CACHE, slug), (fast, ensure_gitignore))
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by tests/261–280/262.py::T262::t7
	@staticmethod
	def snapshot_staging_dir(root: Path | str, *parts: Any, fast: bool=False, ensure_gitignore: bool=False) -> Path:
		return Layout.temp(root, N.STAGING, *parts, fast=fast, ensure_gitignore=ensure_gitignore)
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by tests/261–280/262.py::T262::t7
	@staticmethod
	def store_app_etc(store_root: Path | str, *parts: Any) -> Path:
		return df_cc_path_p(Path(store_root).resolve(), M.APP, M.ETC, *parts)
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by tests/261–280/262.py::T262::t7
	@staticmethod
	def store_vendor(store_root: Path | str, *parts: Any) -> Path:
		return df_cc_path_p(Path(store_root).resolve(), M.VENDOR, *parts)
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by tests/261–280/262.py::T262::t7
	@staticmethod
	def vendor_mage2pro_core(base_root: Path | str) -> Path:
		return df_cc_path_p(Path(base_root).resolve(), M.VENDOR, M.MAGE2PRO, M.CORE_PKG)
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by tests/261–280/262.py::T262::t4
	@classmethod
	def verify_receipts_candidates(cls, root: Path | str, *, fast: bool=False) -> tuple[Path, ...]:
		base = Path(root).resolve()
		primary = cls.verify_receipts_dir(base, fast=fast, ensure_gitignore=False)
		leg1 = df_cc_path_p(base, N.AGENT, N.DATA, M.LEGACY_VERIFY_RECEIPTS)
		leg2 = df_cc_path_p(base, N.META_LEGACY, N.AGENT, N.DATA, M.LEGACY_VERIFY_RECEIPTS)
		seen: set[str] = set()
		out: list[Path] = []
		for p in (primary, leg1, leg2):
			if (k := p.as_posix().casefold()) not in seen:
				seen.add(k)
				out.append(p)
		return tuple(out)
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by :meth:`MagentoPathLayout.verify_receipts_candidates()`
	# @used-by tests/261–280/262.py::T262::t4
	# @used-by tests/261–280/262.py::T262::t5
	@classmethod
	def verify_receipts_dir(cls, root: Path | str, *, fast: bool=False, ensure_gitignore: bool=False) -> Path:
		return cls.__local_by_ver(root, (M.VERIFY_RECEIPTS,), (M.LEGACY_VERIFY_RECEIPTS,), (fast, ensure_gitignore))