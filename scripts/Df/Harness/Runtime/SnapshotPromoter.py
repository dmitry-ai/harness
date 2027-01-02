# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from Df.Harness.lib.runtime_snapshot_ops import DEFAULT_KEEP_RELEASES, REQUIRED_ENTRYPOINTS, dfh_deploy_git_hooks, dfh_export_git_archive, dfh_has_git_head, dfh_read_pointer, dfh_rotate_releases, dfh_runtime_store_dir, dfh_set_local_hooks_path, dfh_validate_staged_release
from Df.Harness.lib.snapshot_canary_ops import dfh_evaluate_stage_verdict, dfh_finalize_snapshot_promotion
from Df.Harness.lib.storage import dfh_locked, dfh_replace_bytes
import json
import os
import shutil
import uuid
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
# 2026-12-21 "Stage runtime snapshot before ff-merge and unify launcher watchdog": https://github.com/dmitry-ai/harness/issues/801
class SnapshotPromoter:
	# 2026-12-26 "Replace per-file git show loops with batch cat-file blob reader": https://github.com/dmitry-ai/harness/issues/947
	# @used-by :func:`Df.Harness.lib.runtime_snapshot_ops.dfh_finalize_native_install()`
	# @used-by :func:`agent_tools.runtime_snapshot.promote_runtime_snapshot()`
	# @used-by :meth:`Df.Harness.Git.WorktreeMerger.WorktreeMerger.__make_promoter()`
	# @used-by tests/1–20/6.py::T6::t7
	# @used-by tests/241–260/260.py::T260::t11
	def __init__(self, primary: str | Path, *, store_dir: str | Path | None=None, keep: int=DEFAULT_KEEP_RELEASES, entrypoints: tuple[str, ...]=(), configure_repo_hooks: bool=True, fail_on_fallback_spike: bool=False, base_ref: str | None=None, canary_fn: Any=None, diff_info: dict | None=None) -> None:
		self.__primary = Path(primary).resolve()
		self.__store_dir = store_dir
		self.__keep = keep
		self.__entrypoints = entrypoints
		self.__configure_repo_hooks = configure_repo_hooks
		self.__fail_on_fallback_spike = fail_on_fallback_spike
		self.__base_ref = base_ref
		self.__canary_fn = canary_fn
		self.__diff_info = diff_info
	# @used-by :meth:`SnapshotPromoter.__promote_locked()`
	# @used-by :meth:`SnapshotPromoter.activate_staged()`
	def __activate_release(self, store: Path, staging: Path, sha: str) -> dict:
		releases_dir = store / 'releases'
		releases_dir.mkdir(parents=True, exist_ok=True)
		release_dir = releases_dir / sha
		if not release_dir.exists():
			os.replace(staging, release_dir)
		prior = dfh_read_pointer(store)
		old_cur, old_prev = (str(prior.get('current') or '').strip() or None, str(prior.get('previous') or '').strip() or None)
		new_prev = old_cur if old_cur and old_cur != sha else old_prev
		ptr = {'canonical_primary': self.__primary.as_posix(), 'current': sha, 'previous': new_prev, 'updated_at': datetime.now(timezone.utc).isoformat(), 'version': 1}
		# 2027-01-02
		# "Route runtime-snapshots and hook timings to dfh_local_dir_for with legacy current.json bridge (Slice S7)":
		# https://github.com/dmitry-ai/harness/issues/1692
		ptr_bytes = (json.dumps(ptr, ensure_ascii=False, indent='\t', sort_keys=True) + '\n').encode('utf-8')
		dfh_replace_bytes(store / 'current.json', ptr_bytes)
		self.__sync_legacy_pointer(store, ptr_bytes)
		gh_dir = dfh_deploy_git_hooks(store, self.__primary)
		if self.__configure_repo_hooks:
			dfh_set_local_hooks_path(self.__primary, gh_dir)
		pruned = dfh_rotate_releases(releases_dir, self.__keep, {s for s in (sha, new_prev) if s})
		return {'commit_sha': sha, 'git_hooks_dir': gh_dir.as_posix(), 'previous': new_prev, 'promoted': True, 'pruned': pruned, 'release_dir': release_dir.as_posix(), 'store_dir': store.as_posix(), 'valid': True}
	# @used-by :meth:`SnapshotPromoter.run()`
	def __promote_locked(self, store: Path) -> dict:
		staging = store / f'.staging-{uuid.uuid4().hex[:10]}'
		try:
			sha, ok, detail, run_canary, canary_reason = self.__stage_and_check(staging, 'HEAD')
			r = dfh_finalize_snapshot_promotion(store, dfh_read_pointer(store), sha, ok, detail, lambda: self.__activate_release(store, staging, sha), fail_on_fallback_spike=self.__fail_on_fallback_spike)
			r.update(canary_reason=canary_reason, canary_skipped=not run_canary)
		finally:
			shutil.rmtree(staging, ignore_errors=True)
		return r
	# 2026-12-21 "Stage runtime snapshot before ff-merge and unify launcher watchdog": https://github.com/dmitry-ai/harness/issues/801
	# @used-by :meth:`SnapshotPromoter.__promote_locked()`
	# @used-by :meth:`SnapshotPromoter.__stage_in_store()`
	# @used-by tests/1–20/6.py::T6::t4
	# @used-by tests/1–20/6.py::T6::t7
	def __stage_and_check(self, staging: Path, commit_ref: str) -> tuple[str, bool, str, bool, str]:
		from agent_tools.tdd.diff_executability import classify_git_range, should_run_snapshot_canary
		eps = self.__entrypoints or REQUIRED_ENTRYPOINTS
		sha = dfh_export_git_archive(self.__primary, staging, commit_ref=commit_ref)
		meta = {'canonical_primary': self.__primary.as_posix(), 'commit_sha': sha, 'created_at': datetime.now(timezone.utc).isoformat(), 'schema_version': 1}
		dfh_replace_bytes(staging / 'snapshot.json', (json.dumps(meta, ensure_ascii=False, indent='\t', sort_keys=True) + '\n').encode('utf-8'))
		# 2026-12-26 "Replace per-file git show loops with batch cat-file blob reader": https://github.com/dmitry-ai/harness/issues/947
		has_diff = isinstance(self.__diff_info, dict) and 'is_executable' in self.__diff_info
		diff_info = self.__diff_info if has_diff else (classify_git_range(self.__primary, str(self.__base_ref), commit_ref) if self.__base_ref and 'HEAD' != commit_ref else None)
		run_canary, canary_reason = should_run_snapshot_canary(self.__primary, self.__base_ref, diff_info=diff_info)
		ok, detail = dfh_validate_staged_release(staging, self.__primary, eps, run_canary=run_canary, canary_fn=self.__canary_fn)
		return (sha, ok, detail, run_canary, canary_reason)
	# 2026-12-23 "Replace wall-clock canary thresholds with deterministic CanaryStructuralBudget": https://github.com/dmitry-ai/harness/issues/838
	# @used-by :meth:`SnapshotPromoter.stage_and_validate()`
	def __stage_in_store(self, store: Path, commit_ref: str) -> dict:
		staging = store / f'.staging-{uuid.uuid4().hex[:10]}'
		keep_staging = False
		try:
			sha, ok, detail, run_canary, canary_reason = self.__stage_and_check(staging, commit_ref)
			fb_audit, fail = dfh_evaluate_stage_verdict(store, dfh_read_pointer(store), sha, ok, detail, fail_on_fallback_spike=self.__fail_on_fallback_spike)
			if None is not fail:
				r = {**fail, 'canary_reason': canary_reason, 'canary_skipped': not run_canary, 'staged': False}
			else:
				keep_staging = True
				r = {'canary_reason': canary_reason, 'canary_skipped': not run_canary, 'commit_sha': sha, 'fallback_audit': fb_audit, 'promoted': False, 'staged': True, 'staging_dir': staging.as_posix(), 'store_dir': store.as_posix(), 'valid': True}
		finally:
			if not keep_staging:
				shutil.rmtree(staging, ignore_errors=True)
		return r
	# 2027-01-02
	# "Route runtime-snapshots and hook timings to dfh_local_dir_for with legacy current.json bridge (Slice S7)":
	# https://github.com/dmitry-ai/harness/issues/1692
	# @used-by :meth:`SnapshotPromoter.__activate_release()`
	def __sync_legacy_pointer(self, store: Path, ptr_bytes: bytes) -> None:
		if 4 <= len(self.__primary.parents):
			leg = (self.__primary.parents[3] / 'ꘖ/data/runtime-snapshots').resolve()
			if leg.is_dir() and leg != store.resolve():
				dfh_replace_bytes(leg / 'current.json', ptr_bytes)
	# 2026-12-21 "Stage runtime snapshot before ff-merge and unify launcher watchdog": https://github.com/dmitry-ai/harness/issues/801
	# @used-by :meth:`Df.Harness.Git.WorktreeMerger.WorktreeMerger.__activate_staged_snapshot()`
	# @used-by tests/241–260/260.py::T260::t11
	def activate_staged(self, staged: dict) -> dict:
		store = Path(str(staged['store_dir'])).resolve()
		staging = Path(str(staged['staging_dir'])).resolve()
		sha = str(staged['commit_sha'])
		try:
			with dfh_locked(store / 'promote.lock'):
				r = {**self.__activate_release(store, staging, sha), 'canary_reason': staged.get('canary_reason', ''), 'canary_skipped': bool(staged.get('canary_skipped', False)), 'fallback_audit': staged.get('fallback_audit') or {}}
		finally:
			shutil.rmtree(staging, ignore_errors=True)
		return r
	# @used-by :func:`Df.Harness.lib.runtime_snapshot_ops.dfh_finalize_native_install()`
	# @used-by :func:`agent_tools.runtime_snapshot.promote_runtime_snapshot()`
	def run(self) -> dict:
		if not dfh_has_git_head(self.__primary):
			r = {'promoted': False, 'reason': 'not_a_git_repo', 'skipped': True, 'valid': True}
		else:
			store = dfh_runtime_store_dir(self.__primary, store_dir=self.__store_dir)
			store.mkdir(parents=True, exist_ok=True)
			with dfh_locked(store / 'promote.lock'):
				r = self.__promote_locked(store)
		return r
	# 2026-12-21 "Stage runtime snapshot before ff-merge and unify launcher watchdog": https://github.com/dmitry-ai/harness/issues/801
	# 2026-12-23 "Replace wall-clock canary thresholds with deterministic CanaryStructuralBudget": https://github.com/dmitry-ai/harness/issues/838
	# @used-by :meth:`Df.Harness.Git.WorktreeMerger.WorktreeMerger.__stage_snapshot_before_merge()`
	def stage_and_validate(self, commit_ref: str='HEAD') -> dict:
		if not dfh_has_git_head(self.__primary):
			r = {'promoted': False, 'reason': 'not_a_git_repo', 'skipped': True, 'staged': False, 'valid': True}
		else:
			store = dfh_runtime_store_dir(self.__primary, store_dir=self.__store_dir)
			store.mkdir(parents=True, exist_ok=True)
			r = self.__stage_in_store(store, commit_ref)
		return r
	# 2026-12-21 "Stage runtime snapshot before ff-merge and unify launcher watchdog": https://github.com/dmitry-ai/harness/issues/801
	# @used-by :meth:`Df.Harness.Git.WorktreeMerger.WorktreeMerger.merge()`
	@staticmethod
	def cleanup_staged(staged: dict | None) -> None:
		raw_dir = str((staged or {}).get('staging_dir') or '').strip()
		if raw_dir:
			shutil.rmtree(Path(raw_dir), ignore_errors=True)