# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Implement AstDiffImpactSelector and LandSuiteRunner for selective worktree landings": https://github.com/dmitry-ai/harness/issues/865
from __future__ import annotations
from collections.abc import Callable, Sequence
from pathlib import Path
from Df.Harness.Git.Phase1VerificationCache import Phase1VerificationCache
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.Tdd.AstDiffImpactSelector import AstDiffImpactSelector
from Df.Harness.Tdd.DiffCoverage import DiffCoverage
from Df.Harness.Tdd.DiffCoverageHook import DiffCoverageHook
from Df.Harness.Tdd.TestImpactIndex import TestImpactIndex
from Df.Harness.Tdd.TestImpactRecorder import TestImpactRecorder
from Df.Harness.TestRunner.ParallelRunner import ParallelRunner
from Df.Harness.TestRunner.PytestWorkstealRunner import PytestWorkstealRunner
import hashlib
import os
import tempfile
import time
import uuid
class LandSuiteRunner:
	# 2026-12-24 "Isolate TestImpactIndex in dedicated test-impact cache with module-level interning": https://github.com/dmitry-ai/harness/issues/904
	__AUTO_RECORD_REASONS = frozenset({'anchor_drift_limit', 'missing_or_invalid_index'})
	__STAGED_TTL_SECONDS = 3600.0
	# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__run_land_checks()`
	# @used-by :meth:`test_suite_timeout_and_impact_guard.SuiteTimeoutAndImpactGuardTests.test_04_batch_lander_and_land_suite_runner_forward_record_impact_and_suite_timeout()`
	# @used-by :meth:`test_test_impact_index_isolation_and_packing.TestImpactIndexIsolationAndPackingTests.test_04_cold_start_default_path_staging_and_automatic_drift_anchor_refresh()`
	# @used-by :meth:`test_w3_selective_land_runner.W3SelectiveLandRunnerTests.test_04_land_suite_runner_selective_anchor_recording_and_live_tier_execution()`
	# @used-by :meth:`test_w3_selective_land_runner.W3SelectiveLandRunnerTests.test_07_config_aspects_to_dict_and_overlay_composition_with_subset_diff_cov()`
	# @used-by :meth:`test_w3_selective_land_runner.W3SelectiveLandRunnerTests.test_08_f1_to_f4_live_cache_rebase_hit_staged_promotion_anchor_live_cov_and_fixture_fail_closed()`
	def __init__(self, main_repo: Path, wt_path: Path, target_branch: str, *, workers: int | None, force_full_anchor: bool=False, impact_index_path: Path | None=None, record_impact: bool=False, suite_timeout: float | None=None) -> None:
		self.__main_repo = Path(main_repo).resolve()
		self.__wt_path = Path(wt_path).resolve()
		self.__target_branch = target_branch
		self.__workers = workers
		self.__force_full_anchor = bool(force_full_anchor)
		self.__impact_index_path = impact_index_path
		self.__record_impact = bool(record_impact)
		# 2026-12-24 "Fix full-anchor 900s timeout ceiling and cold-subprocess bottleneck in worktree-land": https://github.com/dmitry-ai/harness/issues/897
		self.__suite_timeout = suite_timeout
	# 2026-12-24 "Isolate TestImpactIndex in dedicated test-impact cache with module-level interning": https://github.com/dmitry-ai/harness/issues/904
	# @used-by :meth:`LandSuiteRunner.__should_record_impact()`
	# @used-by :meth:`LandSuiteRunner.__stage_impact_index()`
	def __can_persist_index(self) -> bool:
		idx_path = self.__effective_index_path()
		return None is not self.__impact_index_path or idx_path.parent.is_dir() or idx_path.parent.parent.is_dir()
	# @used-by :meth:`LandSuiteRunner.__run_tier1_anchor()`
	def __default_anchor_run(self, tests_dir: Path, timings_path: Path | None, impact_env: dict[str, str] | None) -> tuple[bool, int, dict | None, dict]:
		from agent_tools.parallel_runner import run_parallel_tests
		# 2026-12-24 "Fix full-anchor 900s timeout ceiling and cold-subprocess bottleneck in worktree-land": https://github.com/dmitry-ai/harness/issues/897
		res = run_parallel_tests(tests_dir, workers=self.__workers, failfast=True, timings_file=timings_path, env_extra=impact_env, emit_receipt=False, suite_timeout=self.__suite_timeout)
		return (bool(res.get('ok')), 1, res, {'valid': True, 'checked_functions': 0, 'uncovered': []})
	# @used-by :meth:`LandSuiteRunner.__can_persist_index()`
	# @used-by :meth:`LandSuiteRunner.__should_record_impact()`
	# @used-by :meth:`LandSuiteRunner.__stage_impact_index()`
	# @used-by :meth:`LandSuiteRunner.select_plan()`
	def __effective_index_path(self) -> Path:
		return Path(self.__impact_index_path) if None is not self.__impact_index_path else TestImpactIndex.default_path(self.__main_repo)
	# @used-by :meth:`LandSuiteRunner.__run_anchor_live_cov()`
	# @used-by :meth:`LandSuiteRunner.__run_subset_with_cov_and_live()`
	def __eval_subset_cov(self, added: dict, cov_dir: Path | None, ok: bool, res: dict | None, modules: list[str]) -> dict:
		if not added or None is cov_dir:
			r = {'valid': True, 'checked_functions': 0, 'uncovered': []}
		else:
			r = DiffCoverage.evaluate_collected(self.__wt_path, added, cov_dir, exit_code=0 if ok else 1, timed_out=bool((res or {}).get('timed_out')), targeted_modules=modules)
		return r
	# @used-by :meth:`LandSuiteRunner.__run_anchor_with_live()`
	# @used-by :meth:`LandSuiteRunner.__run_subset_with_cov_and_live()`
	@staticmethod
	def __merge_live_result(t1_res: dict | None, live_res: dict | None) -> dict | None:
		if None is not t1_res and None is not live_res:
			r = dict(t1_res)
			r['total_tests'] = int(t1_res.get('total_tests') or 0) + int(live_res.get('total_tests') or 0)
			r['live_tier_result'] = live_res
			r['live_tier_cached'] = bool(live_res.get('phase1_cached'))
		else:
			r = t1_res if None is not t1_res else live_res
		return r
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
	def __run_anchor_with_live(self, tests_dir: Path, selection: AstDiffImpactSelector.Plan, added: dict, timings_path: Path | None, anchor_fn: Callable[[dict[str, str] | None], tuple[bool, int, dict | None, dict]] | None, plan: dict | None) -> tuple[bool, int, dict | None, dict]:
		# 2026-12-24 "Isolate TestImpactIndex in dedicated test-impact cache with module-level interning": https://github.com/dmitry-ai/harness/issues/904
		ok, runs, res, cov = self.__run_tier1_anchor(tests_dir, timings_path, anchor_fn, selection)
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
	# 2026-12-24 "Isolate TestImpactIndex in dedicated test-impact cache with module-level interning": https://github.com/dmitry-ai/harness/issues/904
	# @used-by :meth:`LandSuiteRunner.__run_anchor_with_live()`
	def __run_tier1_anchor(self, tests_dir: Path, timings_path: Path | None, anchor_fn: Callable[[dict[str, str] | None], tuple[bool, int, dict | None, dict]] | None, selection: AstDiffImpactSelector.Plan) -> tuple[bool, int, dict | None, dict]:
		exec_fn = anchor_fn if None is not anchor_fn else (lambda env: self.__default_anchor_run(tests_dir, timings_path, env))
		if not self.__should_record_impact(selection):
			r = exec_fn(None)
		else:
			base_pp = PytestWorkstealRunner.strip_host_env(os.environ).get('PYTHONPATH', '')
			with tempfile.TemporaryDirectory() as td:
				overlay, shards_dir = TestImpactRecorder.prepare_env_overlay(self.__wt_path, Path(td), base_pythonpath=base_pp)
				ok, runs, res, cov = exec_fn(overlay)
				if ok and isinstance(res, dict):
					staged = self.__stage_impact_index(shards_dir)
					if None is not staged:
						res = {**res, 'staged_impact_index': str(staged)}
			r = (ok, runs, res, cov)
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
	# 2026-12-24 "Isolate TestImpactIndex in dedicated test-impact cache with module-level interning": https://github.com/dmitry-ai/harness/issues/904
	# @used-by :meth:`LandSuiteRunner.__run_tier1_anchor()`
	def __should_record_impact(self, selection: AstDiffImpactSelector.Plan) -> bool:
		fb = getattr(selection, 'fallback_reason', None)
		if self.__record_impact:
			r = True
		elif not self.__can_persist_index():
			r = False
		elif fb in LandSuiteRunner.__AUTO_RECORD_REASONS:
			r = True
		elif 'force_full_anchor' == fb:
			idx = TestImpactIndex.load(self.__effective_index_path())
			r = None is idx or AstDiffImpactSelector.DEFAULT_MAX_SELECTIVE_COMMITS <= int(idx.get('selective_commits_since_anchor') or 0)
		else:
			r = False
		return r
	# 2026-12-24 "Isolate TestImpactIndex in dedicated test-impact cache with module-level interning": https://github.com/dmitry-ai/harness/issues/904
	# @used-by :meth:`LandSuiteRunner.__run_tier1_anchor()`
	def __stage_impact_index(self, shards_dir: Path) -> Path | None:
		idx_path = self.__effective_index_path()
		r: Path | None = None
		if self.__can_persist_index() and shards_dir.is_dir() and any(shards_dir.glob('*.json')):
			if idx_path.parent.is_dir():
				LandSuiteRunner.__prune_stale_staged(idx_path.parent)
			proc = RepoGate(self.__wt_path).run_read(['rev-parse', 'HEAD'], check=False)
			anchor_sha = proc.stdout.decode('utf-8', errors='replace').strip() if 0 == proc.returncode else ''
			merged = TestImpactIndex.merge_shards(shards_dir, repo_root=self.__wt_path, anchor_commit_sha=anchor_sha)
			r = TestImpactIndex.save(idx_path.parent / f'.test-impact-staged-{uuid.uuid4().hex[:10]}.json', merged)
		return r
	# @used-by :meth:`LandSuiteRunner.run_suite()`
	@staticmethod
	def __stamp(res: dict | None, selection: AstDiffImpactSelector.Plan) -> dict | None:
		if isinstance(res, dict):
			r: dict | None = {**res, 'fallback_reason': selection.fallback_reason, 'impact_proof_sha256': selection.impact_proof_sha256, 'run_live_tier': selection.run_live_tier, 'selected_live_modules': list(selection.live_modules), 'selected_tier1_modules': list(selection.tier1_modules), 'selection_mode': selection.mode}
		else:
			r = res
		return r
	# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__run_single_pass_cov()`
	# @used-by :meth:`test_w3_selective_land_runner.W3SelectiveLandRunnerTests.test_07_config_aspects_to_dict_and_overlay_composition_with_subset_diff_cov()`
	@staticmethod
	def compose_env_overlays(cov_overlay: dict[str, str] | None, impact_overlay: dict[str, str] | None) -> dict[str, str] | None:
		if None is impact_overlay:
			r = cov_overlay
		elif None is cov_overlay:
			r = impact_overlay
		else:
			imp_parts = [p for p in impact_overlay.get('PYTHONPATH', '').split(os.pathsep) if p]
			cov_parts = [p for p in cov_overlay.get('PYTHONPATH', '').split(os.pathsep) if p]
			merged_pp = list(dict.fromkeys([*imp_parts[:1], *cov_parts, *imp_parts[1:]]))
			r = {**cov_overlay, **impact_overlay, 'PYTHONPATH': os.pathsep.join(merged_pp)}
		return r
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
	# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__run_python_suite_with_cov()`
	# @used-by :meth:`test_suite_timeout_and_impact_guard.SuiteTimeoutAndImpactGuardTests.test_04_batch_lander_and_land_suite_runner_forward_record_impact_and_suite_timeout()`
	# @used-by :meth:`test_test_impact_index_isolation_and_packing.TestImpactIndexIsolationAndPackingTests.test_04_cold_start_default_path_staging_and_automatic_drift_anchor_refresh()`
	# @used-by :meth:`test_w3_selective_land_runner.W3SelectiveLandRunnerTests.test_04_land_suite_runner_selective_anchor_recording_and_live_tier_execution()`
	# @used-by :meth:`test_w3_selective_land_runner.W3SelectiveLandRunnerTests.test_07_config_aspects_to_dict_and_overlay_composition_with_subset_diff_cov()`
	# @used-by :meth:`test_w3_selective_land_runner.W3SelectiveLandRunnerTests.test_08_f1_to_f4_live_cache_rebase_hit_staged_promotion_anchor_live_cov_and_fixture_fail_closed()`
	def run_suite(self, tests_dir: Path, *, selection: AstDiffImpactSelector.Plan, added: dict, timings_path: Path | None, anchor_fn: Callable[[dict[str, str] | None], tuple[bool, int, dict | None, dict]] | None=None, plan: dict | None=None) -> tuple[bool, int, dict | None, dict]:
		if 'impact_subset' != selection.mode:
			ok, runs, res, cov = self.__run_anchor_with_live(tests_dir, selection, added, timings_path, anchor_fn, plan)
		else:
			ok, runs, res, cov = self.__run_subset_with_cov_and_live(tests_dir, selection, added, plan)
		return (ok, runs, self.__stamp(res, selection), cov)
	# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__run_land_checks()`
	# @used-by :meth:`test_test_impact_index_isolation_and_packing.TestImpactIndexIsolationAndPackingTests.test_04_cold_start_default_path_staging_and_automatic_drift_anchor_refresh()`
	# @used-by :meth:`test_w3_selective_land_runner.W3SelectiveLandRunnerTests.test_04_land_suite_runner_selective_anchor_recording_and_live_tier_execution()`
	# @used-by :meth:`test_w3_selective_land_runner.W3SelectiveLandRunnerTests.test_07_config_aspects_to_dict_and_overlay_composition_with_subset_diff_cov()`
	# @used-by :meth:`test_w3_selective_land_runner.W3SelectiveLandRunnerTests.test_08_f1_to_f4_live_cache_rebase_hit_staged_promotion_anchor_live_cov_and_fixture_fail_closed()`
	def select_plan(self, *, xref_test_modules: Sequence[str]=()) -> AstDiffImpactSelector.Plan:
		return AstDiffImpactSelector.select(self.__wt_path, self.__target_branch, index_path=self.__effective_index_path(), force_full_anchor=self.__force_full_anchor, xref_test_modules=xref_test_modules)
