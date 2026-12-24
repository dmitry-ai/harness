# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Implement tree-addressed Phase1VerificationCache preserving TDD-FULL-GATE receipts (WT-5)":
# https://github.com/dmitry-ai/harness/issues/841
from __future__ import annotations
from collections.abc import Callable
from pathlib import Path
from typing import Any
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.Git.WorktreeExcludeManager import WorktreeExcludeManager
from agent_tools.path_registry import project_paths
from agent_tools.storage import locked, replace_bytes
import hashlib
import json
import math
import time
class Phase1VerificationCache:
	DEFAULT_TTL_SECONDS = 3600.0
	MAX_ENTRIES = 32
	SCHEMA_VERSION = 1
	__SAFE_KEY_CHARS = frozenset('abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-')
	# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.__run_tier2_live()`
	# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__run_land_checks()`
	# @used-by :meth:`test_phase1_verification_cache.Phase1VerificationCacheTests.test_03_invalidation_on_tree_or_plan_change_and_dirty_worktree()`
	# @used-by :meth:`test_phase1_verification_cache.Phase1VerificationCacheTests.test_04_lru_32_entry_rotation_ttl_expiry_and_fail_closed_corruption()`
	# @used-by :meth:`test_test_impact_index_isolation_and_packing.TestImpactIndexIsolationAndPackingTests.test_01_dedicated_test_impact_dir_survives_phase1_cache_pruning_and_self_excludes()`
	# @used-by :meth:`test_w3_selective_land_runner.W3SelectiveLandRunnerTests.test_03_phase1_cache_tier2_live_subgraph_key_survives_non_browser_main_commits()`
	def __init__(self, main_repo: Path | str, *, cache_dir: Path | str | None=None, max_entries: int=MAX_ENTRIES, ttl_seconds: float=DEFAULT_TTL_SECONDS) -> None:
		self.__main_repo = Path(main_repo).resolve()
		self.__cache_dir = Path(cache_dir).resolve() if None is not cache_dir else (project_paths(self.__main_repo).data_dir / 'land-cache').resolve()
		self.__max_entries = max(1, int(max_entries))
		self.__ttl = max(0.001, float(ttl_seconds))
	# @used-by :meth:`Phase1VerificationCache.compute_key()`
	@staticmethod
	def __canonical_plan_sha(wt: Path, target_branch: str, plan: dict[str, Any]) -> str:
		di = plan.get('diff_info') if isinstance(plan.get('diff_info'), dict) else {}
		cls_name = str(di.get('classification') or plan.get('diff_classification') or '')
		exec_f = sorted((str(x) for x in (di.get('executable_files') if 'executable_files' in di else (plan.get('executable_files') or ()))))
		non_exec_f = sorted((str(x) for x in (di.get('non_executable_files') if 'non_executable_files' in di else (plan.get('non_executable_files') or ()))))
		skip_r = plan.get('test_skip_reason') if 'test_skip_reason' in plan else plan.get('no_tests_reason')
		plan_obj = {'diff_classification': cls_name, 'executable_files': exec_f, 'has_tests_dir': (wt / 'tests').is_dir(), 'non_executable_files': non_exec_f, 'should_run_post_health': bool(plan.get('should_run_post_health')), 'should_run_tests': bool(plan.get('should_run_tests')), 'target_branch': str(target_branch), 'test_skip_reason': skip_r}
		return hashlib.sha256(json.dumps(plan_obj, sort_keys=True, separators=(',', ':')).encode('utf-8')).hexdigest()
	# @used-by :meth:`Phase1VerificationCache.lookup()`
	# @used-by :meth:`Phase1VerificationCache.store()`
	def __entry_path(self, key: str) -> Path:
		safe = 1 <= len(key) <= 64 and all((ch in Phase1VerificationCache.__SAFE_KEY_CHARS for ch in key))
		stem = key if safe else hashlib.sha256(key.encode('utf-8')).hexdigest()
		return self.__cache_dir / f'{stem}.json'
	# @used-by :meth:`Phase1VerificationCache.__read_valid_locked()`
	# @used-by :meth:`Phase1VerificationCache.store()`
	@staticmethod
	def __is_valid_result(test_runs: Any, test_res: Any) -> bool:
		r = False
		if int is type(test_runs) and 0 < test_runs and isinstance(test_res, dict) and True is test_res.get('ok'):
			total = test_res.get('total_tests')
			r = None is total or (int is type(total) and 0 < total)
		return r
	# @used-by :meth:`Phase1VerificationCache.__prune_locked()`
	# @used-by :meth:`Phase1VerificationCache.__read_valid_locked()`
	@staticmethod
	def __load_entry(path: Path) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if path.is_file():
			try:
				raw = json.loads(path.read_text(encoding='utf-8'))
				if isinstance(raw, dict):
					r = raw
			except (OSError, ValueError):
				r = None
		return r
	# @used-by :meth:`Phase1VerificationCache.__prune_locked()`
	# @used-by :meth:`Phase1VerificationCache.__read_valid_locked()`
	@staticmethod
	def __parse_finite_ts(raw: Any) -> float | None:
		r: float | None = None
		if isinstance(raw, (int, float)) and (not isinstance(raw, bool)):
			val = float(raw)
			if math.isfinite(val) and 0.0 < val:
				r = val
		return r
	# @used-by :meth:`Phase1VerificationCache.store()`
	def __prune_locked(self, now: float) -> None:
		live: list[tuple[float, float, Path]] = []
		for fp in self.__cache_dir.glob('*.json'):
			data = Phase1VerificationCache.__load_entry(fp)
			stored = Phase1VerificationCache.__parse_finite_ts(data.get('stored_at')) if isinstance(data, dict) else None
			if None is stored or self.__ttl < now - stored:
				fp.unlink(missing_ok=True)
			else:
				used = Phase1VerificationCache.__parse_finite_ts((data or {}).get('last_used_at'))
				live.append((stored if None is used else used, stored, fp))
		if len(live) > self.__max_entries:
			live.sort(key=lambda item: (item[0], item[1]))
			for _, _, victim in live[:len(live) - self.__max_entries]:
				victim.unlink(missing_ok=True)
	# @used-by :meth:`Phase1VerificationCache.lookup()`
	def __read_valid_locked(self, fp: Path, key: str, now: float) -> tuple[int, dict[str, Any]] | None:
		r: tuple[int, dict[str, Any]] | None = None
		data = Phase1VerificationCache.__load_entry(fp)
		stored = Phase1VerificationCache.__parse_finite_ts(data.get('stored_at')) if isinstance(data, dict) else None
		valid = isinstance(data, dict) and None is not stored and Phase1VerificationCache.SCHEMA_VERSION == data.get('schema_version') and key == data.get('key') and self.__ttl >= now - stored and Phase1VerificationCache.__is_valid_result(data.get('test_runs'), data.get('test_result'))
		if valid and isinstance(data, dict):
			data['last_used_at'] = now
			replace_bytes(fp, (json.dumps(data, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
			r = (int(data['test_runs']), {**data['test_result'], 'phase1_cached': True, 'phase1_cache_key': key})
		else:
			fp.unlink(missing_ok=True)
		return r
	# 2026-12-23 "Implement AstDiffImpactSelector and LandSuiteRunner for selective worktree landings": https://github.com/dmitry-ai/harness/issues/865
	# @used-by :meth:`Phase1VerificationCache.verify_or_run()`
	# @used-by :meth:`test_phase1_verification_cache.Phase1VerificationCacheTests.test_03_invalidation_on_tree_or_plan_change_and_dirty_worktree()`
	# @used-by :meth:`test_w3_selective_land_runner.W3SelectiveLandRunnerTests.test_03_phase1_cache_tier2_live_subgraph_key_survives_non_browser_main_commits()`
	def compute_key(self, wt_path: Path | str, target_branch: str, plan: dict[str, Any], *, suite_tier: str='tier1_full', selection_sha256: str='', browser_subgraph_sha256: str='') -> str | None:
		wt = Path(wt_path).resolve()
		r: str | None = None
		try:
			wt_gate = RepoGate(wt)
			if not wt_gate.git('status', '--porcelain').strip():
				if 'tier2_live' == suite_tier:
					if browser_subgraph_sha256:
						key_obj = {'browser_subgraph_sha256': browser_subgraph_sha256, 'main_repo': self.__main_repo.as_posix().lower(), 'schema_version': Phase1VerificationCache.SCHEMA_VERSION, 'selection_sha256': selection_sha256, 'suite_tier': suite_tier}
						r = hashlib.sha256(json.dumps(key_obj, sort_keys=True, separators=(',', ':')).encode('utf-8')).hexdigest()
				else:
					main_tree = RepoGate(self.__main_repo).git('rev-parse', '--verify', f'{target_branch}^{{tree}}').decode('utf-8', errors='replace').strip()
					cand_tree = wt_gate.git('rev-parse', '--verify', 'HEAD^{tree}').decode('utf-8', errors='replace').strip()
					plan_sha = Phase1VerificationCache.__canonical_plan_sha(wt, target_branch, plan)
					key_obj = {'candidate_tree_sha': cand_tree, 'main_repo': self.__main_repo.as_posix().lower(), 'main_tree_sha': main_tree, 'plan_sha256': plan_sha, 'schema_version': Phase1VerificationCache.SCHEMA_VERSION, 'selection_sha256': selection_sha256, 'suite_tier': suite_tier}
					r = hashlib.sha256(json.dumps(key_obj, sort_keys=True, separators=(',', ':')).encode('utf-8')).hexdigest()
		except (OSError, RuntimeError):
			r = None
		return r
	# @used-by :meth:`Phase1VerificationCache.verify_or_run()`
	# @used-by :meth:`test_phase1_verification_cache.Phase1VerificationCacheTests.test_03_invalidation_on_tree_or_plan_change_and_dirty_worktree()`
	# @used-by :meth:`test_phase1_verification_cache.Phase1VerificationCacheTests.test_04_lru_32_entry_rotation_ttl_expiry_and_fail_closed_corruption()`
	# @used-by :meth:`test_w3_selective_land_runner.W3SelectiveLandRunnerTests.test_03_phase1_cache_tier2_live_subgraph_key_survives_non_browser_main_commits()`
	def lookup(self, key: str | None) -> tuple[int, dict[str, Any]] | None:
		r: tuple[int, dict[str, Any]] | None = None
		if key and self.__cache_dir.is_dir():
			fp = self.__entry_path(key)
			if fp.is_file():
				try:
					with locked(self.__cache_dir / 'land-cache.lock'):
						r = self.__read_valid_locked(fp, key, time.time())
				except (OSError, TimeoutError, TypeError, ValueError):
					r = None
		return r
	# @used-by :meth:`Phase1VerificationCache.verify_or_run()`
	# @used-by :meth:`test_phase1_verification_cache.Phase1VerificationCacheTests.test_03_invalidation_on_tree_or_plan_change_and_dirty_worktree()`
	# @used-by :meth:`test_phase1_verification_cache.Phase1VerificationCacheTests.test_04_lru_32_entry_rotation_ttl_expiry_and_fail_closed_corruption()`
	# @used-by :meth:`test_test_impact_index_isolation_and_packing.TestImpactIndexIsolationAndPackingTests.test_01_dedicated_test_impact_dir_survives_phase1_cache_pruning_and_self_excludes()`
	# @used-by :meth:`test_w3_selective_land_runner.W3SelectiveLandRunnerTests.test_03_phase1_cache_tier2_live_subgraph_key_survives_non_browser_main_commits()`
	def store(self, key: str | None, test_runs: int, test_res: dict[str, Any] | None) -> bool:
		r = False
		if key and Phase1VerificationCache.__is_valid_result(test_runs, test_res):
			try:
				WorktreeExcludeManager(self.__cache_dir).ensure()
				self.__cache_dir.mkdir(parents=True, exist_ok=True)
				now = time.time()
				clean_res = {k: v for k, v in (test_res or {}).items() if k not in ('phase1_cached', 'phase1_cache_key')}
				payload = {'key': key, 'last_used_at': now, 'main_repo': self.__main_repo.as_posix().lower(), 'schema_version': Phase1VerificationCache.SCHEMA_VERSION, 'stored_at': now, 'test_result': clean_res, 'test_runs': int(test_runs)}
				with locked(self.__cache_dir / 'land-cache.lock'):
					replace_bytes(self.__entry_path(key), (json.dumps(payload, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
					self.__prune_locked(now)
				r = True
			except (OSError, TimeoutError, TypeError, ValueError):
				r = False
		return r
	# 2026-12-23 "Implement AstDiffImpactSelector and LandSuiteRunner for selective worktree landings": https://github.com/dmitry-ai/harness/issues/865
	# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.__run_tier2_live()`
	# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__run_land_checks()`
	def verify_or_run(self, wt_path: Path | str, target_branch: str, plan: dict[str, Any], *, eff_run: bool, run_fn: Callable[[], tuple[dict | None, int, dict | None]], suite_tier: str='tier1_full', selection_sha256: str='', browser_subgraph_sha256: str='') -> tuple[dict | None, int, dict | None]:
		if not eff_run:
			r = run_fn()
		else:
			key = self.compute_key(wt_path, target_branch, plan, suite_tier=suite_tier, selection_sha256=selection_sha256, browser_subgraph_sha256=browser_subgraph_sha256)
			hit = self.lookup(key) if None is not key else None
			if None is not hit:
				r = (None, hit[0], hit[1])
			else:
				err, runs, res = run_fn()
				if None is err and None is not key:
					self.store(key, runs, res)
				r = (err, runs, res)
		return r