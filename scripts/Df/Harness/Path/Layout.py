# 2027-01-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Sequence
from pathlib import Path
from typing import Any
from Df.Core.lib.fs.path.ds.cc import df_cc_path_p
from Df.Harness.Path.PathNameContract import PathNameContract as N
# 2027-01-02
# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
class Layout:
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by :meth:`Layout.local()`
	# @used-by :meth:`Layout.temp()`
	# @used-by :meth:`Layout.tracked()`
	@classmethod
	def __contour_root(cls, root: Path | str, kind: str, *, fast: bool=False, ensure_gitignore: bool=False) -> Path:
		base = Path(root).resolve()
		if fast:
			r = cls.__fast_contour_root(base, kind, ensure_gitignore)
		elif ensure_gitignore and 'tracked' != kind:
			from Df.Harness.lib.storage import dfh_local_dir_for, dfh_temp_dir_for
			r = (dfh_local_dir_for if 'local' == kind else dfh_temp_dir_for)(base, exact_root=True)
		else:
			pp = cls.__project_paths(base)
			r = pp.tracked_dir if 'tracked' == kind else (pp.local_dir if 'local' == kind else pp.temp_dir)
		return r
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by :meth:`Layout.app_candidates()`
	# @used-by :meth:`Layout.data_candidates()`
	# @used-by :meth:`Layout.environments_candidates()`
	# @used-by :meth:`Layout.local_candidates()`
	# @used-by :meth:`Layout.paths_overlay_candidates()`
	# @used-by :meth:`Layout.temp_candidates()`
	@staticmethod
	def __dedup(paths: Sequence[Path]) -> tuple[Path, ...]:
		seen: set[str] = set()
		out: list[Path] = []
		for p in paths:
			key = p.as_posix().casefold()
			if key not in seen:
				seen.add(key)
				out.append(p)
		return tuple(out)
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by :meth:`Layout.__contour_root()`
	# @used-by :meth:`Layout.kb_dir()`
	# @used-by :meth:`Layout.scratch_dir()`
	# @used-by :meth:`Layout.turns_dir()`
	# @used-by :meth:`Layout.worktrees_dir()`
	@classmethod
	def __fast_contour_root(cls, base: Path, kind: str, ensure_gitignore: bool) -> Path:
		if cls.is_v3(base, fast=True):
			if 'tracked' == kind:
				r = df_cc_path_p(base, N.AGENT, N.ARTIFACTS, N.DELIVERABLES)
			elif 'local' == kind:
				r = df_cc_path_p(base, N.AGENT, N.ARTIFACTS, N.INTERMEDIARY)
			else:
				r = df_cc_path_p(base, N.AGENT, N.RECYCLABLE)
			if ensure_gitignore and 'tracked' != kind:
				from Df.Harness.lib.storage import _ensure_v3_gitignore
				_ensure_v3_gitignore(r)
		else:
			r = df_cc_path_p(cls.__legacy_agent_dir(base), N.DATA)
		return r
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by :meth:`Layout.__fast_contour_root()`
	# @used-by :meth:`Layout.kb_dir()`
	@staticmethod
	def __legacy_agent_dir(base: Path) -> Path:
		ag = df_cc_path_p(base, N.AGENT)
		meta_ag = df_cc_path_p(base, N.META_LEGACY, N.AGENT)
		return meta_ag if (not ag.is_dir()) and meta_ag.is_dir() else ag
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by :meth:`Layout.__contour_root()`
	# @used-by :meth:`Layout.evidence_dir()`
	# @used-by :meth:`Layout.is_v3()`
	# @used-by :meth:`Layout.kb_dir()`
	# @used-by :meth:`Layout.scratch_dir()`
	# @used-by :meth:`Layout.software_deliverables_dir()`
	# @used-by :meth:`Layout.turns_dir()`
	# @used-by :meth:`Layout.worktrees_dir()`
	@staticmethod
	def __project_paths(base: Path) -> Any:
		from Df.Harness.lib.path_resolve import dfh_project_paths
		return dfh_project_paths(base, exact_root=True)
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by :meth:`Df.Apps.Magento.Common.MagentoPathLayout.MagentoPathLayout.app_config_candidates()`
	@classmethod
	def app_candidates(cls, root: Path | str, app_name: str, *parts: Any, fast: bool=False) -> tuple[Path, ...]:
		base = Path(root).resolve()
		head = (cls.tracked(base, N.APPS, app_name, *parts, fast=fast),) if cls.is_v3(base, fast=fast) else ()
		return cls.__dedup((*head, df_cc_path_p(base, N.AGENT, N.APPS, app_name, *parts), df_cc_path_p(base, N.META_LEGACY, N.AGENT, N.APPS, app_name, *parts)))
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by tests/261–280/262.py::T262::t6
	@classmethod
	def arch_reviews_dir(cls, root: Path | str, *parts: Any, fast: bool=False) -> Path:
		return cls.tracked(root, N.ARCH_REVIEWS, *parts, fast=fast)
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by tests/261–280/262.py::T262::t6
	@classmethod
	def data_candidates(cls, root: Path | str, *parts: Any, fast: bool=False) -> tuple[Path, ...]:
		base = Path(root).resolve()
		return cls.__dedup((cls.tracked(base, *parts, fast=fast), df_cc_path_p(base, N.AGENT, N.DATA, *parts), df_cc_path_p(base, N.META_LEGACY, N.AGENT, N.DATA, *parts)))
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by :meth:`Layout.environments_file()`
	@classmethod
	def environments_candidates(cls, root: Path | str, *, fast: bool=False) -> tuple[Path, ...]:
		base = Path(root).resolve()
		head = (cls.tracked(base, N.ENVIRONMENTS_JSON, fast=fast),) if cls.is_v3(base, fast=fast) else ()
		return cls.__dedup((*head, df_cc_path_p(base, N.AGENT, N.ENVIRONMENTS_JSON), df_cc_path_p(base, N.META_LEGACY, N.AGENT, N.ENVIRONMENTS_JSON)))
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by tests/261–280/262.py::T262::t5
	@classmethod
	def environments_file(cls, root: Path | str, *, fast: bool=False) -> Path:
		return cls.existing_or_primary(cls.environments_candidates(root, fast=fast), files_only=True)
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by tests/261–280/262.py::T262::t2
	# @used-by tests/261–280/262.py::T262::t5
	@classmethod
	def evidence_dir(cls, root: Path | str, *parts: Any, fast: bool=False) -> Path:
		base = Path(root).resolve()
		head = df_cc_path_p(cls.kb_dir(base, fast=True), N.EVIDENCE) if fast else cls.__project_paths(base).evidence_dir
		return df_cc_path_p(head, *parts)
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by :meth:`Df.Apps.Magento.Common.MagentoPathLayout.MagentoPathLayout.app_config_file()`
	# @used-by :meth:`Layout.environments_file()`
	# @used-by :meth:`Layout.paths_overlay_file()`
	@staticmethod
	def existing_or_primary(candidates: Sequence[Path], *, files_only: bool=False) -> Path:
		if not candidates:
			raise ValueError('candidates must be non-empty')
		return next((p for p in candidates if (p.is_file() if files_only else p.exists())), candidates[0])
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by tests/261–280/262.py::T262::t6
	@staticmethod
	def git_dir(root: Path | str, *parts: Any) -> Path:
		return df_cc_path_p(Path(root).resolve(), N.GIT, *parts)
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by tests/261–280/262.py::T262::t6
	@staticmethod
	def idea_dir(root: Path | str, *parts: Any) -> Path:
		return df_cc_path_p(Path(root).resolve(), N.IDEA, *parts)
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by :meth:`Df.Apps.Magento.Common.MagentoPathLayout.MagentoPathLayout.__local_by_ver()`
	# @used-by :meth:`Layout.__fast_contour_root()`
	# @used-by :meth:`Layout.app_candidates()`
	# @used-by :meth:`Layout.environments_candidates()`
	# @used-by :meth:`Layout.kb_dir()`
	# @used-by :meth:`Layout.paths_overlay_candidates()`
	@classmethod
	def is_v3(cls, root: Path | str, *, fast: bool=False) -> bool:
		base = Path(root).resolve()
		return df_cc_path_p(base, N.AGENT, N.ARTIFACTS, N.DELIVERABLES, N.V3_SENTINEL).is_file() if fast else bool(cls.__project_paths(base).is_v3)
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by :meth:`Layout.evidence_dir()`
	# @used-by tests/261–280/262.py::T262::t2
	# @used-by tests/261–280/262.py::T262::t5
	@classmethod
	def kb_dir(cls, root: Path | str, *parts: Any, fast: bool=False) -> Path:
		base = Path(root).resolve()
		if fast:
			parent = cls.__fast_contour_root(base, 'tracked', False) if cls.is_v3(base, fast=True) else cls.__legacy_agent_dir(base)
			head = df_cc_path_p(parent, N.KB)
		else:
			head = cls.__project_paths(base).kb_dir
		return df_cc_path_p(head, *parts)
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by :meth:`Df.Apps.Magento.Common.MagentoPathLayout.MagentoPathLayout.__local_by_ver()`
	# @used-by :meth:`Df.Apps.Magento.Common.MagentoPathLayout.MagentoPathLayout.deferred_lock_sync_file()`
	# @used-by :meth:`Df.Apps.Magento.Common.MagentoPathLayout.MagentoPathLayout.deploy_dry_run_stage_dir()`
	# @used-by :meth:`Df.Apps.Magento.Common.MagentoPathLayout.MagentoPathLayout.deploy_leases_dir()`
	# @used-by :meth:`Df.Apps.Magento.Common.MagentoPathLayout.MagentoPathLayout.deploy_rollback_stage_dir()`
	# @used-by :meth:`Df.Apps.Magento.Common.MagentoPathLayout.MagentoPathLayout.deploy_staged_dir()`
	# @used-by :meth:`Df.Apps.Magento.Common.MagentoPathLayout.MagentoPathLayout.idea_inspect_dir()`
	# @used-by :meth:`Layout.local_candidates()`
	# @used-by tests/261–280/262.py::T262::t2
	# @used-by tests/261–280/262.py::T262::t5
	@classmethod
	def local(cls, root: Path | str, *parts: Any, fast: bool=False, ensure_gitignore: bool=False) -> Path:
		return df_cc_path_p(cls.__contour_root(root, 'local', fast=fast, ensure_gitignore=ensure_gitignore), *parts)
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by :meth:`Df.Apps.Magento.Common.MagentoPathLayout.MagentoPathLayout.deferred_lock_sync_candidates()`
	@classmethod
	def local_candidates(cls, root: Path | str, *parts: Any, fast: bool=False) -> tuple[Path, ...]:
		base = Path(root).resolve()
		return cls.__dedup((cls.local(base, *parts, fast=fast, ensure_gitignore=False), df_cc_path_p(base, N.AGENT, N.DATA, *parts), df_cc_path_p(base, N.META_LEGACY, N.AGENT, N.DATA, *parts)))
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by tests/261–280/262.py::T262::t6
	@classmethod
	def locks_dir(cls, root: Path | str, *parts: Any, fast: bool=False) -> Path:
		return cls.temp(root, N.LOCKS, *parts, fast=fast)
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by :meth:`Layout.paths_overlay_file()`
	@classmethod
	def paths_overlay_candidates(cls, root: Path | str, *, fast: bool=False) -> tuple[Path, ...]:
		base = Path(root).resolve()
		head = (cls.tracked(base, N.PATHS_JSON, fast=fast),) if cls.is_v3(base, fast=fast) else ()
		return cls.__dedup((*head, df_cc_path_p(base, N.AGENTS_DIR, N.PATHS_JSON), df_cc_path_p(base, N.META_LEGACY, N.AGENT, N.PATHS_JSON), df_cc_path_p(base, N.AGENT, N.PATHS_JSON)))
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by tests/261–280/262.py::T262::t6
	@classmethod
	def paths_overlay_file(cls, root: Path | str, *, fast: bool=False) -> Path:
		return cls.existing_or_primary(cls.paths_overlay_candidates(root, fast=fast), files_only=True)
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by tests/261–280/262.py::T262::t6
	@classmethod
	def scratch_dir(cls, root: Path | str, *parts: Any, fast: bool=False) -> Path:
		base = Path(root).resolve()
		head = df_cc_path_p(cls.__fast_contour_root(base, 'temp', False), N.SCRATCH) if fast else cls.__project_paths(base).scratch_dir
		return df_cc_path_p(head, *parts)
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by :meth:`Df.Apps.Magento.Common.MagentoPathLayout.MagentoPathLayout.m_latest_core_dir()`
	@classmethod
	def software_deliverables_dir(cls, root: Path | str, *parts: Any, fast: bool=False) -> Path:
		base = Path(root).resolve()
		slot = None if fast else cls.__project_paths(base).path('software_deliverables_dir')
		if None is not slot:
			head = slot
		else:
			cand = df_cc_path_p(base, N.ARTIFACTS, N.ARTIFACTS_OUT, N.DELIVERABLES, N.SOFTWARE)
			alt = df_cc_path_p(base, N.ARTIFACTS_LEGACY, N.ARTIFACTS_OUT, N.DELIVERABLES_LEGACY, N.SOFTWARE)
			head = alt if (not cand.exists()) and alt.exists() else cand
		return df_cc_path_p(head, *parts)
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by :meth:`Df.Apps.Magento.Common.MagentoPathLayout.MagentoPathLayout.idea_sandbox_dir()`
	# @used-by :meth:`Df.Apps.Magento.Common.MagentoPathLayout.MagentoPathLayout.snapshot_staging_dir()`
	# @used-by :meth:`Layout.locks_dir()`
	# @used-by :meth:`Layout.temp_candidates()`
	# @used-by tests/261–280/262.py::T262::t2
	@classmethod
	def temp(cls, root: Path | str, *parts: Any, fast: bool=False, ensure_gitignore: bool=False) -> Path:
		return df_cc_path_p(cls.__contour_root(root, 'temp', fast=fast, ensure_gitignore=ensure_gitignore), *parts)
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by tests/261–280/262.py::T262::t6
	@classmethod
	def temp_candidates(cls, root: Path | str, *parts: Any, fast: bool=False) -> tuple[Path, ...]:
		base = Path(root).resolve()
		return cls.__dedup((cls.temp(base, *parts, fast=fast, ensure_gitignore=False), df_cc_path_p(base, N.AGENT, N.DATA, *parts), df_cc_path_p(base, N.META_LEGACY, N.AGENT, N.DATA, *parts)))
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by :meth:`Layout.app_candidates()`
	# @used-by :meth:`Layout.arch_reviews_dir()`
	# @used-by :meth:`Layout.data_candidates()`
	# @used-by :meth:`Layout.environments_candidates()`
	# @used-by :meth:`Layout.paths_overlay_candidates()`
	@classmethod
	def tracked(cls, root: Path | str, *parts: Any, fast: bool=False) -> Path:
		return df_cc_path_p(cls.__contour_root(root, 'tracked', fast=fast), *parts)
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by tests/261–280/262.py::T262::t2
	# @used-by tests/261–280/262.py::T262::t5
	@classmethod
	def turns_dir(cls, root: Path | str, *parts: Any, fast: bool=False) -> Path:
		base = Path(root).resolve()
		head = df_cc_path_p(cls.__fast_contour_root(base, 'tracked', False), N.TURNS) if fast else cls.__project_paths(base).turns_dir
		return df_cc_path_p(head, *parts)
	# 2027-01-02
	# "Add canonical path and URL composition facades": https://github.com/dmitry-ai/harness/issues/1717
	# @used-by tests/261–280/262.py::T262::t6
	@classmethod
	def worktrees_dir(cls, root: Path | str, *parts: Any, fast: bool=False) -> Path:
		base = Path(root).resolve()
		head = df_cc_path_p(cls.__fast_contour_root(base, 'temp', False), N.WORKTREES) if fast else cls.__project_paths(base).worktrees_dir
		return df_cc_path_p(head, *parts)