# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Implement AstDiffImpactSelector and LandSuiteRunner for selective worktree landings": https://github.com/dmitry-ai/harness/issues/865
from __future__ import annotations
from collections.abc import Callable, Sequence
from pathlib import Path
# 2026-12-25 "Add targeted_bootstrap landing mode for sub-100ms suite migration": https://github.com/dmitry-ai/harness/issues/932
from Df.Harness.Git.LandBootstrapPolicy import LandBootstrapPolicy
from Df.Harness.Git.Phase1VerificationCache import Phase1VerificationCache
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.Tdd.AstDiffImpactSelector import AstDiffImpactSelector
from Df.Harness.Tdd.DiffCoverage import DiffCoverage
from Df.Harness.Tdd.DiffCoverageHook import DiffCoverageHook
# 2026-12-25 "Implement per-module subgraph verification cache and test duration ratchet": https://github.com/dmitry-ai/harness/issues/910
from Df.Harness.Tdd.ModuleSubgraphCache import ModuleSubgraphCache
from Df.Harness.Tdd.TestDurationRatchet import TestDurationRatchet
from Df.Harness.Tdd.TestImpactIndex import TestImpactIndex
from Df.Harness.Tdd.TestImpactRecorder import TestImpactRecorder
from Df.Harness.TestRunner.ParallelRunner import ParallelRunner
from Df.Harness.TestRunner.PytestWorkstealRunner import PytestWorkstealRunner
from Df.Harness.lib.shell import dfh_extract_issue_urls
from agent_tools.path_registry import project_paths
import hashlib
import inspect
import os
import tempfile
import time
import uuid
class LandSuiteRunner:
	# 2026-12-24 "Isolate TestImpactIndex in dedicated test-impact cache with module-level interning": https://github.com/dmitry-ai/harness/issues/904
	__AUTO_RECORD_REASONS = frozenset({'anchor_drift_limit', 'missing_or_invalid_index'})
	__STAGED_TTL_SECONDS = 3600.0
	# @used-by :func:`test_test_impact_index_isolation_and_packing._assert_f8_f9_cache_guards()`
	# @used-by :func:`test_test_impact_index_isolation_and_packing._assert_f8_f9_unmapped_guards()`
	# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__run_land_checks()`
	# @used-by :meth:`test_suite_timeout_and_impact_guard.SuiteTimeoutAndImpactGuardTests.test_04_batch_lander_and_land_suite_runner_forward_record_impact_and_suite_timeout()`
	# @used-by :meth:`test_tdd_worktree_land_green.TddWorktreeLandGreenTests.test_targeted_bootstrap_policy_and_suite_runner_in_memory()`
	# @used-by :meth:`test_test_impact_index_isolation_and_packing.TestImpactIndexIsolationAndPackingTests.test_04_cold_start_default_path_staging_and_automatic_drift_anchor_refresh()`
	# @used-by :meth:`test_test_impact_index_isolation_and_packing.TestImpactIndexIsolationAndPackingTests.test_05_module_subgraph_cache_skips_unchanged_in_full_anchor_and_invalidates_precisely()`
	# @used-by :meth:`test_w3_selective_land_runner.W3SelectiveLandRunnerTests.test_04_land_suite_runner_selective_anchor_recording_and_live_tier_execution()`
	# @used-by :meth:`test_w3_selective_land_runner.W3SelectiveLandRunnerTests.test_07_config_aspects_to_dict_and_overlay_composition_with_subset_diff_cov()`
	# @used-by :meth:`test_w3_selective_land_runner.W3SelectiveLandRunnerTests.test_08_f1_to_f4_live_cache_rebase_hit_staged_promotion_anchor_live_cov_and_fixture_fail_closed()`
	def __init__(self, main_repo: Path, wt_path: Path, target_branch: str, *, workers: int | None, force_full_anchor: bool=False, impact_index_path: Path | None=None, record_impact: bool=False, suite_timeout: float | None=None, no_module_cache: bool=False) -> None:
		self.__main_repo, self.__wt_path, self.__target_branch = (Path(main_repo).resolve(), Path(wt_path).resolve(), target_branch)
		self.__workers, self.__force_full_anchor, self.__impact_index_path = (workers, bool(force_full_anchor), impact_index_path)
		# 2026-12-24 "Fix full-anchor 900s timeout ceiling and cold-subprocess bottleneck in worktree-land": https://github.com/dmitry-ai/harness/issues/897
		self.__record_impact, self.__suite_timeout = (bool(record_impact), suite_timeout)
		# 2026-12-25 "Implement per-module subgraph verification cache and test duration ratchet": https://github.com/dmitry-ai/harness/issues/910
		self.__no_module_cache = bool(no_module_cache) or ('1' == os.environ.get('HARNESS_NO_MODULE_CACHE'))
		self.__pending_cache_write: tuple[Path, tuple[str, ...], dict[str, str]] | None = None
	# 2026-12-25 "Implement per-module subgraph verification cache and test duration ratchet": https://github.com/dmitry-ai/harness/issues/910
	# @used-by :meth:`LandSuiteRunner.__evaluate_ratchet_breach()`
	def __added_tests_and_issues(self) -> tuple[tuple[str, ...], tuple[str, ...]]:
		gate = RepoGate(self.__wt_path)
		p_diff = gate.run_read(['diff', '--name-only', '--diff-filter=A', f'{self.__target_branch}..HEAD', '--', 'tests/'], check=False)
		added = tuple((ln.strip().replace('\\', '/') for ln in (p_diff.stdout.decode('utf-8', errors='replace').splitlines() if 0 == p_diff.returncode else ()) if ln.strip().endswith('.py') and Path(ln.strip()).name.startswith('test_')))
		p_log = gate.run_read(['log', '--format=%B', f'{self.__target_branch}..HEAD'], check=False)
		issues = tuple(sorted(dfh_extract_issue_urls(p_log.stdout.decode('utf-8', errors='replace') if 0 == p_log.returncode else '')))
		return (added, issues)
	# 2026-12-25 "Implement per-module subgraph verification cache and test duration ratchet": https://github.com/dmitry-ai/harness/issues/910
	# 2026-12-25 "Eliminate ModuleSubgraphCache global invalidation traps and TestDurationRatchet baseline poisoning": https://github.com/dmitry-ai/harness/issues/914
	# @used-by :meth:`LandSuiteRunner.run_suite()`
	def __apply_duration_ratchet(self, tests_dir: Path, selection: AstDiffImpactSelector.Plan, timings_path: Path | None, base_map: dict[str, float], ok: bool, res: dict | None) -> tuple[bool, dict | None]:
		if not isinstance(res, dict):
			r: tuple[bool, dict | None] = (ok, res)
		else:
			obs_map = dict(res.get('module_durations') or {})
			out = {**res, **TestDurationRatchet.compute_telemetry(base_map, obs_map)}
			if ok and obs_map:
				ok, out = self.__evaluate_ratchet_breach(tests_dir, selection, timings_path, base_map, obs_map, out)
			r = (ok, out)
		return r
	# 2026-12-24 "Isolate TestImpactIndex in dedicated test-impact cache with module-level interning": https://github.com/dmitry-ai/harness/issues/904
	# @used-by :meth:`LandSuiteRunner.__can_queue_tier1_cache()`
	# @used-by :meth:`LandSuiteRunner.__evaluate_ratchet_breach()`
	# @used-by :meth:`LandSuiteRunner.__should_record_impact()`
	# @used-by :meth:`LandSuiteRunner.__stage_impact_index()`
	def __can_persist_index(self) -> bool:
		idx_path = self.__effective_index_path()
		return None is not self.__impact_index_path or idx_path.parent.is_dir() or idx_path.parent.parent.is_dir()
	# 2026-12-25 "Implement per-module subgraph verification cache and test duration ratchet": https://github.com/dmitry-ai/harness/issues/910
	# @used-by :meth:`LandSuiteRunner.__finalize_recorded_anchor()`
	# @used-by :meth:`LandSuiteRunner.__run_cached_or_full_anchor()`
	# @used-by :meth:`LandSuiteRunner.__run_uncached_anchor()`
	def __can_queue_tier1_cache(self, ok: bool, runs: int, res: dict | None, cov: dict) -> bool:
		return ok and 0 < runs and isinstance(res, dict) and bool(cov.get('valid', True)) and self.__can_persist_index()
	# @used-by :meth:`LandSuiteRunner.__run_tier1_anchor()`
	def __default_anchor_run(self, tests_dir: Path, timings_path: Path | None, impact_env: dict[str, str] | None, modules: list[str] | None=None) -> tuple[bool, int, dict | None, dict]:
		from agent_tools.parallel_runner import run_parallel_tests
		# 2026-12-24 "Fix full-anchor 900s timeout ceiling and cold-subprocess bottleneck in worktree-land": https://github.com/dmitry-ai/harness/issues/897
		# 2026-12-25 "Implement per-module subgraph verification cache and test duration ratchet": https://github.com/dmitry-ai/harness/issues/910
		with tempfile.TemporaryDirectory() as td:
			order_tp = (Path(td) / 'order-timings.json') if None is not timings_path and timings_path.is_file() else None
			if None is not order_tp:
				order_tp.write_bytes(timings_path.read_bytes())
			res = run_parallel_tests(tests_dir, workers=self.__workers, modules=modules, failfast=True, timings_file=order_tp, env_extra=impact_env, emit_receipt=False, suite_timeout=self.__suite_timeout)
		return (bool(res.get('ok')), 1, res, {'checked_functions': 0, 'uncovered': [], 'valid': True})
	# @used-by :meth:`LandSuiteRunner.__can_persist_index()`
	# @used-by :meth:`LandSuiteRunner.__effective_module_cache_path()`
	# @used-by :meth:`LandSuiteRunner.__run_cached_or_full_anchor()`
	# @used-by :meth:`LandSuiteRunner.__run_tier1_anchor()`
	# @used-by :meth:`LandSuiteRunner.__scoped_ratchet_stems()`
	# @used-by :meth:`LandSuiteRunner.__should_record_impact()`
	# @used-by :meth:`LandSuiteRunner.__stage_impact_index()`
	# @used-by :meth:`LandSuiteRunner.select_plan()`
	def __effective_index_path(self) -> Path:
		return Path(self.__impact_index_path) if None is not self.__impact_index_path else TestImpactIndex.default_path(self.__main_repo)
	# 2026-12-25 "Implement per-module subgraph verification cache and test duration ratchet": https://github.com/dmitry-ai/harness/issues/910
	# @used-by :meth:`LandSuiteRunner.__finalize_recorded_anchor()`
	# @used-by :meth:`LandSuiteRunner.__run_cached_or_full_anchor()`
	# @used-by :meth:`LandSuiteRunner.__run_recorded_anchor()`
	def __effective_module_cache_path(self) -> Path:
		return self.__effective_index_path().parent / 'module-verify-cache.json'
	# @used-by :meth:`LandSuiteRunner.__run_anchor_live_cov()`
	# @used-by :meth:`LandSuiteRunner.__run_subset_with_cov_and_live()`
	def __eval_subset_cov(self, added: dict, cov_dir: Path | None, ok: bool, res: dict | None, modules: list[str]) -> dict:
		return {'checked_functions': 0, 'uncovered': [], 'valid': True} if (not added or None is cov_dir) else DiffCoverage.evaluate_collected(self.__wt_path, added, cov_dir, exit_code=0 if ok else 1, timed_out=bool((res or {}).get('timed_out')), targeted_modules=modules)
	# 2026-12-25 "Implement per-module subgraph verification cache and test duration ratchet": https://github.com/dmitry-ai/harness/issues/910
	# 2026-12-25 "Eliminate ModuleSubgraphCache global invalidation traps and TestDurationRatchet baseline poisoning": https://github.com/dmitry-ai/harness/issues/914
	# @used-by :meth:`LandSuiteRunner.__apply_duration_ratchet()`
	def __evaluate_ratchet_breach(self, tests_dir: Path, selection: AstDiffImpactSelector.Plan, timings_path: Path | None, base_map: dict[str, float], obs_map: dict[str, float], out: dict) -> tuple[bool, dict]:
		ok = True
		if None is not timings_path or (self.__wt_path / '.git').exists():
			added_rels, issue_urls = self.__added_tests_and_issues()
			if None is not timings_path or added_rels:
				proj = project_paths(self.__main_repo).root if self.__can_persist_index() else self.__main_repo
				scoped = self.__scoped_ratchet_stems(selection)
				raw_w = out.get('workers')
				eff_w = int(raw_w) if int is type(raw_w) else min(len(obs_map), int(self.__workers) if None is not self.__workers else ParallelRunner.default_worker_count(len(obs_map)))
				ok, viol, tel2, _ = TestDurationRatchet.evaluate(self.__wt_path, tests_dir, obs_map, baseline=base_map, added_test_rels=added_rels, scoped_stems=scoped, project_root=proj, issue_urls=issue_urls, ratify_timings_path=timings_path, workers=eff_w)
				out = {**out, **tel2}
				if not ok:
					out.update({'error': '; '.join(viol), 'exit_code': 1, 'failure_output': '\n'.join(viol), 'failure_stage': 'duration_ratchet', 'ok': False, 'ratchet_violations': viol, 'valid': False})
		return (ok, out)
	# 2026-12-25 "Eliminate ModuleSubgraphCache global invalidation traps and TestDurationRatchet baseline poisoning": https://github.com/dmitry-ai/harness/issues/914
	# @used-by :meth:`LandSuiteRunner.__run_recorded_anchor()`
	# @used-by :meth:`LandSuiteRunner.__run_recorded_exec()`
	def __finalize_recorded_anchor(self, tests_dir: Path, all_t1: list[Path], shards_dir: Path | None, state: tuple[bool, int, dict | None, dict], *, existing_idx: dict | None=None, hits: int=0, ref_stems: set[str] | None=None) -> tuple[bool, int, dict | None, dict]:
		ok, runs, res, cov = state
		if ok and isinstance(res, dict):
			active = {p.stem for p in all_t1}
			staged = self.__stage_impact_index(shards_dir, existing_idx=existing_idx, refreshed_stems=ref_stems, active_t1_stems=active)
			res = {**res, 'module_cache_hits': hits, **({'staged_impact_index': str(staged)} if None is not staged else {})}
			if None is not staged and all_t1 and self.__can_queue_tier1_cache(ok, runs, res, cov):
				cache_p = self.__effective_module_cache_path()
				_, keys, _ = ModuleSubgraphCache.partition_modules(self.__wt_path, tests_dir, all_t1, index_data=TestImpactIndex.load(staged), cache_path=cache_p)
				self.__pending_cache_write = (cache_p, tuple((p.stem for p in all_t1)), keys)
		return (ok, runs, res, cov)
	# 2026-12-25 "Implement per-module subgraph verification cache and test duration ratchet": https://github.com/dmitry-ai/harness/issues/910
	# @used-by :meth:`LandSuiteRunner.__run_cached_or_full_anchor()`
	# @used-by :meth:`LandSuiteRunner.__run_recorded_exec()`
	# @used-by :meth:`LandSuiteRunner.__run_uncached_anchor()`
	@staticmethod
	def __invoke_anchor(exec_fn: Callable, impact_env: dict[str, str] | None, modules: list[str] | None) -> tuple[bool, int, dict | None, dict]:
		params = list(inspect.signature(exec_fn).parameters.values())
		takes_mods = 2 <= len(params) or any((inspect.Parameter.VAR_POSITIONAL == p.kind for p in params))
		return exec_fn(impact_env, modules) if takes_mods else exec_fn(impact_env)
	# @used-by :func:`test_test_impact_index_isolation_and_packing._assert_f8_f9_cache_guards()`
	# @used-by :meth:`LandSuiteRunner.__run_anchor_with_live()`
	# @used-by :meth:`LandSuiteRunner.__run_subset_with_cov_and_live()`
	@staticmethod
	def __merge_live_result(t1_res: dict | None, live_res: dict | None) -> dict | None:
		# 2026-12-25 "Implement per-module subgraph verification cache and test duration ratchet": https://github.com/dmitry-ai/harness/issues/910
		# 2026-12-25 "Eliminate ModuleSubgraphCache global invalidation traps and TestDurationRatchet baseline poisoning": https://github.com/dmitry-ai/harness/issues/914
		eff_w = t1_res.get('workers') if (None is not t1_res and t1_res.get('module_durations')) else (live_res.get('workers') if None is not live_res else None)
		return {**t1_res, **({'workers': int(eff_w)} if int is type(eff_w) else {}), 'live_tier_cached': bool(live_res.get('phase1_cached')), 'live_tier_result': live_res, 'module_durations': {**(t1_res.get('module_durations') or {}), **(live_res.get('module_durations') or {})}, 'total_tests': int(t1_res.get('total_tests') or 0) + int(live_res.get('total_tests') or 0)} if (None is not t1_res and None is not live_res) else (t1_res if None is not t1_res else live_res)
	# @used-by :meth:`LandSuiteRunner.__stage_impact_index()`
	@staticmethod
	def __prune_stale_staged(parent_dir: Path) -> None:
		cutoff = time.time() - LandSuiteRunner.__STAGED_TTL_SECONDS
		for fp in parent_dir.glob('.test-impact-staged-*.json'):
			try:
				if fp.stat().st_mtime < cutoff:
					fp.unlink(missing_ok=True)
			except OSError:
				continue
	# @used-by :meth:`LandSuiteRunner.__run_anchor_with_live()`
	def __run_anchor_live_cov(self, tests_dir: Path, selection: AstDiffImpactSelector.Plan, added: dict, plan: dict | None, cov: dict) -> tuple[bool, int, dict | None, dict]:
		base_pp = PytestWorkstealRunner.strip_host_env(os.environ).get('PYTHONPATH', '')
		with tempfile.TemporaryDirectory() as td:
			live_env, cov_dir = DiffCoverageHook(self.__wt_path, added, Path(td)).prepare_env_overlay(base_pythonpath=base_pp)
			ok_l, runs_l, res_l = self.__run_tier2_live(tests_dir, selection, plan=plan, cov_overlay=live_env, bypass_cache=True)
			live_cov = self.__eval_subset_cov(added, cov_dir, ok_l, res_l, list(selection.live_modules))
		live_unc = set(live_cov.get('uncovered') or ())
		still_unc = [u for u in (cov.get('uncovered') or ()) if u in live_unc]
		merged_cov = {**cov, 'uncovered': still_unc, 'valid': ok_l and (not still_unc)}
		return (ok_l, runs_l, res_l, merged_cov)
	# @used-by :meth:`LandSuiteRunner.run_suite()`
	def __run_anchor_with_live(self, tests_dir: Path, selection: AstDiffImpactSelector.Plan, added: dict, timings_path: Path | None, anchor_fn: Callable | None, plan: dict | None) -> tuple[bool, int, dict | None, dict]:
		# 2026-12-24 "Isolate TestImpactIndex in dedicated test-impact cache with module-level interning": https://github.com/dmitry-ai/harness/issues/904
		# 2026-12-25 "Implement per-module subgraph verification cache and test duration ratchet": https://github.com/dmitry-ai/harness/issues/910
		ok, runs, res, cov = self.__run_tier1_anchor(tests_dir, timings_path, anchor_fn, selection, added=added)
		if ok and selection.run_live_tier:
			if added and (not cov.get('valid')):
				ok_l, runs_l, res_l, cov = self.__run_anchor_live_cov(tests_dir, selection, added, plan, cov)
			else:
				ok_l, runs_l, res_l = self.__run_tier2_live(tests_dir, selection, plan=plan, cov_overlay=None, bypass_cache=False)
			ok, runs, res = (ok_l, runs + runs_l, self.__merge_live_result(res, res_l) if ok_l else res_l)
		return (ok, runs, res, cov)
	# @used-by :meth:`LandSuiteRunner.run_suite()`
	def __run_subset_with_cov_and_live(self, tests_dir: Path, selection: AstDiffImpactSelector.Plan, added: dict, plan: dict | None) -> tuple[bool, int, dict | None, dict]:
		base_pp = PytestWorkstealRunner.strip_host_env(os.environ).get('PYTHONPATH', '')
		with tempfile.TemporaryDirectory() as td:
			cov_overlay, cov_dir = DiffCoverageHook(self.__wt_path, added, Path(td)).prepare_env_overlay(base_pythonpath=base_pp) if added else (None, None)
			ok, runs, res = self.__run_tier1_subset(tests_dir, selection, cov_overlay)
			cov = self.__eval_subset_cov(added, cov_dir, ok, res, list(selection.tier1_modules))
			if ok and selection.run_live_tier:
				need_cov = bool(added) and (not cov.get('valid'))
				ok_l, runs_l, res_l = self.__run_tier2_live(tests_dir, selection, plan=plan, cov_overlay=cov_overlay if need_cov else None, bypass_cache=need_cov)
				ok, runs, res = (ok_l, runs + runs_l, self.__merge_live_result(res, res_l) if ok_l else res_l)
				if need_cov:
					cov = self.__eval_subset_cov(added, cov_dir, ok, res, [*selection.tier1_modules, *selection.live_modules])
		return (ok, runs, res, cov)
	# 2026-12-25 "Implement per-module subgraph verification cache and test duration ratchet": https://github.com/dmitry-ai/harness/issues/910
	# 2026-12-25 "Eliminate ModuleSubgraphCache global invalidation traps and TestDurationRatchet baseline poisoning": https://github.com/dmitry-ai/harness/issues/914
	# @used-by :meth:`LandSuiteRunner.__run_tier1_anchor()`
	def __run_cached_or_full_anchor(self, tests_dir: Path, all_t1: list[Path], exec_fn: Callable, added: dict) -> tuple[bool, int, dict | None, dict]:
		cache_p, idx_p = (self.__effective_module_cache_path(), self.__effective_index_path())
		if self.__no_module_cache or (not all_t1):
			r = self.__run_uncached_anchor(tests_dir, all_t1, exec_fn, idx_p, cache_p)
		else:
			uncached, keys, hits = ModuleSubgraphCache.partition_modules(self.__wt_path, tests_dir, all_t1, index_path=idx_p, cache_path=cache_p)
			if 0 < hits and 0 == len(uncached) and (not added):
				t_cnt = ModuleSubgraphCache.count_test_defs(all_t1, cache_path=cache_p)
				r = (True, 1, {'duration_seconds': 0.0, 'exit_code': 0, 'module_cache_hits': hits, 'module_durations': {}, 'ok': True, 'passed_modules': hits, 'total_modules': hits, 'total_tests': t_cnt, 'valid': True}, {'checked_functions': 0, 'uncovered': [], 'valid': True})
			else:
				mods = [p.name for p in uncached] if 0 < hits else None
				ok, runs, res, cov = LandSuiteRunner.__invoke_anchor(exec_fn, None, mods)
				ran_all = isinstance(res, dict) and None is not mods and int(res.get('total_modules') or 0) >= len(all_t1)
				res = {**res, 'module_cache_hits': 0 if ran_all else hits} if isinstance(res, dict) else res
				if (uncached or ran_all) and self.__can_queue_tier1_cache(ok, runs, res, cov):
					self.__pending_cache_write = (cache_p, tuple((p.stem for p in (uncached if None is not mods and (not ran_all) else all_t1))), keys)
				r = (ok, runs, res, cov)
		return r
	# 2026-12-25 "Eliminate ModuleSubgraphCache global invalidation traps and TestDurationRatchet baseline poisoning": https://github.com/dmitry-ai/harness/issues/914
	# @used-by :meth:`LandSuiteRunner.__run_tier1_anchor()`
	def __run_recorded_anchor(self, tests_dir: Path, all_t1: list[Path], exec_fn: Callable, added: dict, existing_idx: dict | None) -> tuple[bool, int, dict | None, dict]:
		cache_p = self.__effective_module_cache_path()
		unc, _, hits = ModuleSubgraphCache.partition_modules(self.__wt_path, tests_dir, all_t1, index_data=existing_idx, cache_path=cache_p) if None is not existing_idx else (all_t1, {}, 0)
		if 0 < hits and 0 == len(unc) and (not added):
			st_hit = (True, 1, {'duration_seconds': 0.0, 'exit_code': 0, 'module_durations': {}, 'ok': True, 'passed_modules': hits, 'total_modules': hits, 'total_tests': ModuleSubgraphCache.count_test_defs(all_t1, cache_path=cache_p), 'valid': True}, {'checked_functions': 0, 'uncovered': [], 'valid': True})
			r = self.__finalize_recorded_anchor(tests_dir, all_t1, None, st_hit, existing_idx=existing_idx, hits=hits, ref_stems=set())
		else:
			r = self.__run_recorded_exec(tests_dir, all_t1, unc, exec_fn, existing_idx, hits)
		return r
	# 2026-12-25 "Eliminate ModuleSubgraphCache global invalidation traps and TestDurationRatchet baseline poisoning": https://github.com/dmitry-ai/harness/issues/914
	# @used-by :meth:`LandSuiteRunner.__run_recorded_anchor()`
	def __run_recorded_exec(self, tests_dir: Path, all_t1: list[Path], unc: list[Path], exec_fn: Callable, existing_idx: dict | None, hits: int) -> tuple[bool, int, dict | None, dict]:
		mods = [p.name for p in unc] if 0 < hits and unc else None
		base_pp = PytestWorkstealRunner.strip_host_env(os.environ).get('PYTHONPATH', '')
		with tempfile.TemporaryDirectory() as td:
			overlay, shards_dir = TestImpactRecorder.prepare_env_overlay(self.__wt_path, Path(td), base_pythonpath=base_pp)
			st = LandSuiteRunner.__invoke_anchor(exec_fn, overlay, mods)
			ran_all = None is mods or (isinstance(st[2], dict) and int(st[2].get('total_modules') or 0) >= len(all_t1))
			return self.__finalize_recorded_anchor(tests_dir, all_t1, shards_dir, st, existing_idx=None if ran_all else existing_idx, hits=0 if ran_all else hits, ref_stems={p.stem for p in (all_t1 if ran_all else unc)})
	# 2026-12-24 "Isolate TestImpactIndex in dedicated test-impact cache with module-level interning": https://github.com/dmitry-ai/harness/issues/904
	# 2026-12-25 "Implement per-module subgraph verification cache and test duration ratchet": https://github.com/dmitry-ai/harness/issues/910
	# 2026-12-25 "Eliminate ModuleSubgraphCache global invalidation traps and TestDurationRatchet baseline poisoning": https://github.com/dmitry-ai/harness/issues/914
	# @used-by :meth:`LandSuiteRunner.__run_anchor_with_live()`
	def __run_tier1_anchor(self, tests_dir: Path, timings_path: Path | None, anchor_fn: Callable | None, selection: AstDiffImpactSelector.Plan, *, added: dict | None=None) -> tuple[bool, int, dict | None, dict]:
		exec_fn = anchor_fn if None is not anchor_fn else (lambda env, mods=None: self.__default_anchor_run(tests_dir, timings_path, env, modules=mods))
		all_t1 = sorted((p for p in tests_dir.glob('test_*.py') if p.is_file())) if tests_dir.is_dir() else []
		eff_add = added or {}
		if not self.__should_record_impact(selection):
			r = self.__run_cached_or_full_anchor(tests_dir, all_t1, exec_fn, eff_add)
		else:
			existing_idx = None if (self.__record_impact or self.__no_module_cache or (not all_t1)) else TestImpactIndex.load(self.__effective_index_path())
			r = self.__run_recorded_anchor(tests_dir, all_t1, exec_fn, eff_add, existing_idx)
		return r
	# @used-by :meth:`LandSuiteRunner.__run_subset_with_cov_and_live()`
	def __run_tier1_subset(self, tests_dir: Path, selection: AstDiffImpactSelector.Plan, cov_overlay: dict[str, str] | None) -> tuple[bool, int, dict]:
		mods = list(selection.tier1_modules)
		eff_w = max(1, min(len(mods), int(self.__workers or 4)))
		eff_env = {'PYTHONDONTWRITEBYTECODE': '1', **(cov_overlay or {})}
		# 2026-12-24 "Fix full-anchor 900s timeout ceiling and cold-subprocess bottleneck in worktree-land": https://github.com/dmitry-ai/harness/issues/897
		res = ParallelRunner(tests_dir, workers=eff_w, modules=mods, failfast=True, env_extra=eff_env, emit_receipt=False, suite_timeout=self.__suite_timeout).run()
		return (bool(res.get('ok')), 1, res)
	# @used-by :meth:`LandSuiteRunner.__run_anchor_live_cov()`
	# @used-by :meth:`LandSuiteRunner.__run_anchor_with_live()`
	# @used-by :meth:`LandSuiteRunner.__run_subset_with_cov_and_live()`
	def __run_tier2_live(self, tests_dir: Path, selection: AstDiffImpactSelector.Plan, *, plan: dict | None, cov_overlay: dict[str, str] | None, bypass_cache: bool) -> tuple[bool, int, dict | None]:
		live_dir = tests_dir / 'live'
		if not live_dir.is_dir():
			r: tuple[bool, int, dict | None] = (True, 0, None)
		else:
			mods = list(selection.live_modules) or None
			live_scope_sha = hashlib.sha256('\n'.join(selection.live_modules).encode('utf-8')).hexdigest()
			eff_env = {'PYTHONDONTWRITEBYTECODE': '1', **(cov_overlay or {})}
			# @used-by :meth:`LandSuiteRunner.__run_tier2_live()`
			def _exec() -> tuple[dict | None, int, dict | None]:
				res = ParallelRunner(live_dir, workers=1, modules=mods, failfast=True, low_priority=False, env_extra=eff_env, emit_receipt=False).run()
				return (None if res.get('ok') else {'ok': False}, 1, res)
			if (not bypass_cache) and None is not plan:
				err, runs, res = Phase1VerificationCache(self.__main_repo).verify_or_run(self.__wt_path, self.__target_branch, plan, eff_run=True, run_fn=_exec, suite_tier='tier2_live', selection_sha256=live_scope_sha, browser_subgraph_sha256=selection.browser_subgraph_sha256)
			else:
				err, runs, res = _exec()
			r = (None is err, runs, res)
		return r
	# 2026-12-25 "Implement per-module subgraph verification cache and test duration ratchet": https://github.com/dmitry-ai/harness/issues/910
	# @used-by :meth:`LandSuiteRunner.__run_cached_or_full_anchor()`
	def __run_uncached_anchor(self, tests_dir: Path, all_t1: list[Path], exec_fn: Callable, idx_p: Path, cache_p: Path) -> tuple[bool, int, dict | None, dict]:
		ok, runs, res, cov = LandSuiteRunner.__invoke_anchor(exec_fn, None, None)
		res = {**res, 'module_cache_hits': 0} if isinstance(res, dict) else res
		if all_t1 and self.__can_queue_tier1_cache(ok, runs, res, cov):
			_, keys, _ = ModuleSubgraphCache.partition_modules(self.__wt_path, tests_dir, all_t1, index_path=idx_p, cache_path=cache_p)
			self.__pending_cache_write = (cache_p, tuple((p.stem for p in all_t1)), keys)
		return (ok, runs, res, cov)
	# 2026-12-25 "Eliminate ModuleSubgraphCache global invalidation traps and TestDurationRatchet baseline poisoning": https://github.com/dmitry-ai/harness/issues/914
	# @used-by :meth:`LandSuiteRunner.__evaluate_ratchet_breach()`
	def __scoped_ratchet_stems(self, selection: AstDiffImpactSelector.Plan) -> frozenset[str] | None:
		p_diff = RepoGate(self.__wt_path).run_read(['diff', '--name-only', f'{self.__target_branch}..HEAD'], check=False)
		diff_files = [ln.strip().replace('\\', '/') for ln in (p_diff.stdout.decode('utf-8', errors='replace').splitlines() if 0 == p_diff.returncode else ()) if ln.strip()]
		if not diff_files:
			r: frozenset[str] | None = None
		else:
			stems = {Path(rel).stem for rel in diff_files if rel.startswith('tests/') and rel.endswith('.py') and Path(rel).name.startswith('test_')}
			stems.update((Path(m).stem for m in (*selection.tier1_modules, *getattr(selection, 'integration_modules', ()), *selection.live_modules)))
			idx = TestImpactIndex.load(self.__effective_index_path()) if selection.changed_aspects else None
			if None is not idx and selection.changed_aspects:
				stems.update((Path(m).stem for m in TestImpactIndex.tests_for_aspects(idx, set(selection.changed_aspects))))
			r = frozenset(stems)
		return r
	# 2026-12-24 "Isolate TestImpactIndex in dedicated test-impact cache with module-level interning": https://github.com/dmitry-ai/harness/issues/904
	# @used-by :meth:`LandSuiteRunner.__run_tier1_anchor()`
	def __should_record_impact(self, selection: AstDiffImpactSelector.Plan) -> bool:
		fb = getattr(selection, 'fallback_reason', None)
		if self.__record_impact or (self.__can_persist_index() and fb in LandSuiteRunner.__AUTO_RECORD_REASONS):
			r = True
		elif self.__can_persist_index() and 'force_full_anchor' == fb:
			idx = TestImpactIndex.load(self.__effective_index_path())
			r = None is idx or AstDiffImpactSelector.DEFAULT_MAX_SELECTIVE_COMMITS <= int(idx.get('selective_commits_since_anchor') or 0)
		else:
			r = False
		return r
	# 2026-12-24 "Isolate TestImpactIndex in dedicated test-impact cache with module-level interning": https://github.com/dmitry-ai/harness/issues/904
	# 2026-12-25 "Eliminate ModuleSubgraphCache global invalidation traps and TestDurationRatchet baseline poisoning": https://github.com/dmitry-ai/harness/issues/914
	# @used-by :meth:`LandSuiteRunner.__finalize_recorded_anchor()`
	def __stage_impact_index(self, shards_dir: Path | None, *, existing_idx: dict | None=None, refreshed_stems: set[str] | None=None, active_t1_stems: set[str] | None=None) -> Path | None:
		idx_path = self.__effective_index_path()
		r: Path | None = None
		has_shards = None is not shards_dir and shards_dir.is_dir() and any(shards_dir.glob('*.json'))
		if self.__can_persist_index() and (has_shards or None is not existing_idx):
			if idx_path.parent.is_dir():
				LandSuiteRunner.__prune_stale_staged(idx_path.parent)
			proc = RepoGate(self.__wt_path).run_read(['rev-parse', 'HEAD'], check=False)
			anchor_sha = proc.stdout.decode('utf-8', errors='replace').strip() if 0 == proc.returncode else ''
			merged = TestImpactIndex.merge_incremental_shards(existing_idx, shards_dir, repo_root=self.__wt_path, anchor_commit_sha=anchor_sha, refreshed_stems=refreshed_stems or set(), active_t1_stems=active_t1_stems) if None is not existing_idx else TestImpactIndex.merge_shards(shards_dir, repo_root=self.__wt_path, anchor_commit_sha=anchor_sha)
			r = TestImpactIndex.save(idx_path.parent / f'.test-impact-staged-{uuid.uuid4().hex[:10]}.json', merged)
		return r
	# @used-by :meth:`LandSuiteRunner.run_suite()`
	@staticmethod
	def __stamp(res: dict | None, selection: AstDiffImpactSelector.Plan) -> dict | None:
		return {**res, 'fallback_reason': selection.fallback_reason, 'impact_proof_sha256': selection.impact_proof_sha256, 'run_live_tier': selection.run_live_tier, 'selected_live_modules': list(selection.live_modules), 'selected_tier1_modules': list(selection.tier1_modules), 'selection_mode': selection.mode} if isinstance(res, dict) else res
	# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__run_single_pass_cov()`
	# @used-by :meth:`test_w3_selective_land_runner.W3SelectiveLandRunnerTests.test_07_config_aspects_to_dict_and_overlay_composition_with_subset_diff_cov()`
	@staticmethod
	def compose_env_overlays(cov_overlay: dict[str, str] | None, impact_overlay: dict[str, str] | None) -> dict[str, str] | None:
		if None is impact_overlay:
			r = cov_overlay
		elif None is cov_overlay:
			r = impact_overlay
		else:
			split_pp = lambda d: [p for p in d.get('PYTHONPATH', '').split(os.pathsep) if p]
			imp_parts = split_pp(impact_overlay)
			r = {**cov_overlay, **impact_overlay, 'PYTHONPATH': os.pathsep.join(list(dict.fromkeys([*imp_parts[:1], *split_pp(cov_overlay), *imp_parts[1:]])))}
		return r
	# @used-by :func:`test_test_impact_index_isolation_and_packing._assert_drift_incremental_refresh()`
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.__finalize_success()`
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__land_under_lease()`
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__phase2_commit()`
	# @used-by :meth:`test_test_impact_index_isolation_and_packing.TestImpactIndexIsolationAndPackingTests.test_04_cold_start_default_path_staging_and_automatic_drift_anchor_refresh()`
	# @used-by :meth:`test_w3_selective_land_runner.W3SelectiveLandRunnerTests.test_04_land_suite_runner_selective_anchor_recording_and_live_tier_execution()`
	@staticmethod
	def finalize_landed_impact_index(main_repo: Path, res: dict | None, *, impact_index_path: Path | None=None) -> bool:
		r = False
		if isinstance(res, dict) and bool(res.get('landed')) and isinstance((tr := res.get('test_result')), dict):
			idx_path = Path(impact_index_path) if None is not impact_index_path else TestImpactIndex.default_path(main_repo)
			staged_raw = tr.get('staged_impact_index')
			if isinstance(staged_raw, str) and staged_raw.strip():
				staged_p = Path(staged_raw)
				data = TestImpactIndex.load(staged_p)
				if None is not data:
					data['anchor_commit_sha'] = str(res.get('head') or data.get('anchor_commit_sha') or '')
					TestImpactIndex.save(idx_path, data)
					r = True
				staged_p.unlink(missing_ok=True)
			elif 'impact_subset' == tr.get('selection_mode'):
				r = 0 < TestImpactIndex.increment_selective_commits(idx_path)
		return r
	# @used-by :func:`test_test_impact_index_isolation_and_packing._assert_drift_incremental_refresh()`
	# @used-by :func:`test_test_impact_index_isolation_and_packing._assert_f8_f9_cache_guards()`
	# @used-by :func:`test_test_impact_index_isolation_and_packing._assert_f8_f9_unmapped_guards()`
	# @used-by :meth:`test_suite_timeout_and_impact_guard.SuiteTimeoutAndImpactGuardTests.test_04_batch_lander_and_land_suite_runner_forward_record_impact_and_suite_timeout()`
	# @used-by :meth:`test_tdd_worktree_land_green.TddWorktreeLandGreenTests.test_targeted_bootstrap_policy_and_suite_runner_in_memory()`
	# @used-by :meth:`test_test_impact_index_isolation_and_packing.TestImpactIndexIsolationAndPackingTests.test_04_cold_start_default_path_staging_and_automatic_drift_anchor_refresh()`
	# @used-by :meth:`test_test_impact_index_isolation_and_packing.TestImpactIndexIsolationAndPackingTests.test_05_module_subgraph_cache_skips_unchanged_in_full_anchor_and_invalidates_precisely()`
	# @used-by :meth:`test_w3_selective_land_runner.W3SelectiveLandRunnerTests.test_04_land_suite_runner_selective_anchor_recording_and_live_tier_execution()`
	# @used-by :meth:`test_w3_selective_land_runner.W3SelectiveLandRunnerTests.test_07_config_aspects_to_dict_and_overlay_composition_with_subset_diff_cov()`
	# @used-by :meth:`test_w3_selective_land_runner.W3SelectiveLandRunnerTests.test_08_f1_to_f4_live_cache_rebase_hit_staged_promotion_anchor_live_cov_and_fixture_fail_closed()`
	def run_suite(self, tests_dir: Path, *, selection: AstDiffImpactSelector.Plan, added: dict, timings_path: Path | None, anchor_fn: Callable | None=None, plan: dict | None=None) -> tuple[bool, int, dict | None, dict]:
		# 2026-12-25 "Implement per-module subgraph verification cache and test duration ratchet": https://github.com/dmitry-ai/harness/issues/910
		# 2026-12-25 "Add targeted_bootstrap landing mode for sub-100ms suite migration": https://github.com/dmitry-ai/harness/issues/932
		self.__pending_cache_write = None
		if LandBootstrapPolicy.MODE == selection.mode:
			r: tuple[bool, int, dict | None, dict] = LandBootstrapPolicy.run_suite(self.__wt_path, tests_dir, selection, target_branch=self.__target_branch, added=added, workers=self.__workers, suite_timeout=self.__suite_timeout)
		else:
			base_map = ParallelRunner.load_timings(timings_path)
			ok, runs, res, cov = self.__run_anchor_with_live(tests_dir, selection, added, timings_path, anchor_fn, plan) if 'impact_subset' != selection.mode else self.__run_subset_with_cov_and_live(tests_dir, selection, added, plan)
			ok, res = self.__apply_duration_ratchet(tests_dir, selection, timings_path, base_map, ok, res)
			if ok and bool(cov.get('valid', True)) and None is not self.__pending_cache_write:
				ModuleSubgraphCache.record_passed(*self.__pending_cache_write)
			r = (ok, runs, self.__stamp(res, selection), cov)
		return r
	# @used-by :func:`test_test_impact_index_isolation_and_packing._assert_drift_incremental_refresh()`
	# @used-by :func:`test_test_impact_index_isolation_and_packing._assert_f8_f9_cache_guards()`
	# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__run_land_checks()`
	# @used-by :meth:`test_tdd_worktree_land_green.TddWorktreeLandGreenTests.test_targeted_bootstrap_policy_and_suite_runner_in_memory()`
	# @used-by :meth:`test_test_impact_index_isolation_and_packing.TestImpactIndexIsolationAndPackingTests.test_04_cold_start_default_path_staging_and_automatic_drift_anchor_refresh()`
	# @used-by :meth:`test_test_impact_index_isolation_and_packing.TestImpactIndexIsolationAndPackingTests.test_05_module_subgraph_cache_skips_unchanged_in_full_anchor_and_invalidates_precisely()`
	# @used-by :meth:`test_w3_selective_land_runner.W3SelectiveLandRunnerTests.test_04_land_suite_runner_selective_anchor_recording_and_live_tier_execution()`
	# @used-by :meth:`test_w3_selective_land_runner.W3SelectiveLandRunnerTests.test_07_config_aspects_to_dict_and_overlay_composition_with_subset_diff_cov()`
	# @used-by :meth:`test_w3_selective_land_runner.W3SelectiveLandRunnerTests.test_08_f1_to_f4_live_cache_rebase_hit_staged_promotion_anchor_live_cov_and_fixture_fail_closed()`
	def select_plan(self, *, xref_test_modules: Sequence[str]=()) -> AstDiffImpactSelector.Plan:
		# 2026-12-25 "Add targeted_bootstrap landing mode for sub-100ms suite migration": https://github.com/dmitry-ai/harness/issues/932
		return LandBootstrapPolicy.select_plan(self.__wt_path, self.__target_branch) if LandBootstrapPolicy.is_active(self.__main_repo) else AstDiffImpactSelector.select(self.__wt_path, self.__target_branch, index_path=self.__effective_index_path(), force_full_anchor=self.__force_full_anchor, xref_test_modules=xref_test_modules)
