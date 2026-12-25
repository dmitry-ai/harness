# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Implement AstDiffImpactSelector and LandSuiteRunner for selective worktree landings": https://github.com/dmitry-ai/harness/issues/865
from __future__ import annotations
from collections.abc import Callable, Sequence
from pathlib import Path
from Df.Harness.Git.Phase1VerificationCache import Phase1VerificationCache
from Df.Harness.Git.RepoGate import RepoGate
# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
from Df.Harness.Receipt.PerTestDurationPlugin import PerTestDurationPlugin
from Df.Harness.Tdd.AstDiffImpactSelector import AstDiffImpactSelector
from Df.Harness.Tdd.DiffCoverage import DiffCoverage
from Df.Harness.Tdd.DiffCoverageHook import DiffCoverageHook
from Df.Harness.Tdd.PerTestDurationGate import PerTestDurationGate
from Df.Harness.Tdd.TestImpactIndex import TestImpactIndex
from Df.Harness.Tdd.TestImpactRecorder import TestImpactRecorder
from Df.Harness.Tdd.TestLayoutSpecification import TestLayoutSpecification
from Df.Harness.TestRunner.ParallelRunner import ParallelRunner
from Df.Harness.TestRunner.PytestWorkstealRunner import PytestWorkstealRunner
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
	# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__run_land_checks()`
	# @used-by tests/1–20/5.py::T5::t4
	# @used-by tests/1–20/5.py::T5::t7
	def __init__(self, main_repo: Path, wt_path: Path, target_branch: str, *, workers: int | None, force_full_anchor: bool=False, impact_index_path: Path | None=None, record_impact: bool=False, suite_timeout: float | None=None, no_module_cache: bool=False) -> None:
		self.__main_repo, self.__wt_path, self.__target_branch = (Path(main_repo).resolve(), Path(wt_path).resolve(), target_branch)
		self.__workers, self.__force_full_anchor, self.__impact_index_path = (workers, bool(force_full_anchor), impact_index_path)
		# 2026-12-24 "Fix full-anchor 900s timeout ceiling and cold-subprocess bottleneck in worktree-land": https://github.com/dmitry-ai/harness/issues/897
		self.__record_impact, self.__suite_timeout = (bool(record_impact), suite_timeout)
		self.__no_module_cache = bool(no_module_cache) or ('1' == os.environ.get('HARNESS_NO_MODULE_CACHE'))
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by :meth:`LandSuiteRunner.run_suite()`
	def __apply_duration_gate(self, tests_dir: Path, dur_dir: Path, ok: bool, res: dict | None, *, cov_valid: bool=True) -> tuple[bool, dict | None]:
		if (not isinstance(res, dict)) or (not ok) or (not cov_valid):
			r: tuple[bool, dict | None] = (ok, res)
		else:
			expected = max(0, int(res.get('total_tests') or 0) - int(res.get('cached_live_tests') or 0))
			dur_ok, viol, tel = PerTestDurationGate.evaluate(self.__wt_path, tests_dir, dur_dir, total_tests=expected, base_ref=self.__target_branch)
			out = {**res, **tel}
			if not dur_ok:
				out.update({'error': '; '.join(viol), 'exit_code': 1, 'failure_output': '\n'.join(viol), 'failure_stage': 'duration_ratchet', 'ok': False, 'ratchet_violations': viol, 'valid': False})
			r = (dur_ok, out)
		return r
	# 2026-12-24 "Isolate TestImpactIndex in dedicated test-impact cache with module-level interning": https://github.com/dmitry-ai/harness/issues/904
	# @used-by :meth:`LandSuiteRunner.__should_record_impact()`
	# @used-by :meth:`LandSuiteRunner.__stage_impact_index()`
	def __can_persist_index(self) -> bool:
		idx_path = self.__effective_index_path()
		return None is not self.__impact_index_path or idx_path.parent.is_dir() or idx_path.parent.parent.is_dir()
	# @used-by :meth:`LandSuiteRunner.__run_tier1_anchor()`
	def __default_anchor_run(self, tests_dir: Path, impact_env: dict[str, str] | None, modules: list[str] | None=None) -> tuple[bool, int, dict | None, dict]:
		from agent_tools.parallel_runner import run_parallel_tests
		# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
		res = run_parallel_tests(tests_dir, workers=self.__workers, modules=modules, failfast=True, env_extra=impact_env, emit_receipt=False, suite_timeout=self.__suite_timeout)
		return (bool(res.get('ok')), 1, res, {'checked_functions': 0, 'uncovered': [], 'valid': True})
	# @used-by :meth:`LandSuiteRunner.__can_persist_index()`
	# @used-by :meth:`LandSuiteRunner.__should_record_impact()`
	# @used-by :meth:`LandSuiteRunner.__stage_impact_index()`
	# @used-by :meth:`LandSuiteRunner.select_plan()`
	def __effective_index_path(self) -> Path:
		return Path(self.__impact_index_path) if None is not self.__impact_index_path else TestImpactIndex.default_path(self.__main_repo)
	# @used-by :meth:`LandSuiteRunner.__run_anchor_live_cov()`
	def __eval_subset_cov(self, added: dict, cov_dir: Path | None, ok: bool, res: dict | None, modules: list[str]) -> dict:
		return {'checked_functions': 0, 'uncovered': [], 'valid': True} if (not added or None is cov_dir) else DiffCoverage.evaluate_collected(self.__wt_path, added, cov_dir, exit_code=0 if ok else 1, timed_out=bool((res or {}).get('timed_out')), targeted_modules=modules)
	# 2026-12-25 "Implement per-module subgraph verification cache and test duration ratchet": https://github.com/dmitry-ai/harness/issues/910
	# @used-by :meth:`LandSuiteRunner.__run_recorded_exec()`
	# @used-by :meth:`LandSuiteRunner.__run_tier1_anchor()`
	@staticmethod
	def __invoke_anchor(exec_fn: Callable, impact_env: dict[str, str] | None, modules: list[str] | None) -> tuple[bool, int, dict | None, dict]:
		params = list(inspect.signature(exec_fn).parameters.values())
		takes_mods = 2 <= len(params) or any((inspect.Parameter.VAR_POSITIONAL == p.kind for p in params))
		return exec_fn(impact_env, modules) if takes_mods else exec_fn(impact_env)
	# @used-by :meth:`LandSuiteRunner.__run_anchor_with_live()`
	# @used-by tests/1–20/5.py::T5::t7
	@staticmethod
	def __merge_live_result(t1_res: dict | None, live_res: dict | None) -> dict | None:
		eff_w = t1_res.get('workers') if (None is not t1_res and t1_res.get('module_durations')) else (live_res.get('workers') if None is not live_res else None)
		# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
		cached_live = int(live_res.get('total_tests') or 0) if (None is not live_res and bool(live_res.get('phase1_cached'))) else 0
		return {**t1_res, **({'workers': int(eff_w)} if int is type(eff_w) else {}), 'cached_live_tests': cached_live, 'live_tier_cached': bool(live_res.get('phase1_cached')), 'live_tier_result': live_res, 'module_durations': {**(t1_res.get('module_durations') or {}), **(live_res.get('module_durations') or {})}, 'total_tests': int(t1_res.get('total_tests') or 0) + int(live_res.get('total_tests') or 0)} if (None is not t1_res and None is not live_res) else (t1_res if None is not t1_res else live_res)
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
	def __run_anchor_live_cov(self, tests_dir: Path, selection: AstDiffImpactSelector.Plan, added: dict, plan: dict | None, cov: dict, dur_env: dict[str, str]) -> tuple[bool, int, dict | None, dict]:
		base_pp = PytestWorkstealRunner.strip_host_env(os.environ).get('PYTHONPATH', '')
		with tempfile.TemporaryDirectory() as td:
			live_env, cov_dir = DiffCoverageHook(self.__wt_path, added, Path(td)).prepare_env_overlay(base_pythonpath=base_pp)
			# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
			eff_live = LandSuiteRunner.compose_env_overlays(dur_env, live_env)
			ok_l, runs_l, res_l = self.__run_tier2_live(tests_dir, selection, plan=plan, cov_overlay=eff_live, bypass_cache=True)
			live_cov = self.__eval_subset_cov(added, cov_dir, ok_l, res_l, list(selection.live_modules))
		live_unc = set(live_cov.get('uncovered') or ())
		still_unc = [u for u in (cov.get('uncovered') or ()) if u in live_unc]
		merged_cov = {**cov, 'uncovered': still_unc, 'valid': ok_l and (not still_unc)}
		return (ok_l, runs_l, res_l, merged_cov)
	# @used-by :meth:`LandSuiteRunner.run_suite()`
	def __run_anchor_with_live(self, tests_dir: Path, selection: AstDiffImpactSelector.Plan, added: dict, anchor_fn: Callable | None, plan: dict | None, dur_env: dict[str, str]) -> tuple[bool, int, dict | None, dict]:
		# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
		ok, runs, res, cov = self.__run_tier1_anchor(tests_dir, anchor_fn, selection, dur_env)
		if ok and selection.run_live_tier:
			if added and (not cov.get('valid')):
				ok_l, runs_l, res_l, cov = self.__run_anchor_live_cov(tests_dir, selection, added, plan, cov, dur_env)
			else:
				ok_l, runs_l, res_l = self.__run_tier2_live(tests_dir, selection, plan=plan, cov_overlay=dur_env, bypass_cache=False)
			ok, runs, res = (ok_l, runs + runs_l, self.__merge_live_result(res, res_l) if ok_l else res_l)
		return (ok, runs, res, cov)
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by :meth:`LandSuiteRunner.__run_tier1_anchor()`
	def __run_recorded_exec(self, exec_fn: Callable, dur_env: dict[str, str]) -> tuple[bool, int, dict | None, dict]:
		base_pp = PytestWorkstealRunner.strip_host_env(os.environ).get('PYTHONPATH', '')
		with tempfile.TemporaryDirectory() as td:
			overlay, shards_dir = TestImpactRecorder.prepare_env_overlay(self.__wt_path, Path(td), base_pythonpath=base_pp)
			eff_env = LandSuiteRunner.compose_env_overlays(dur_env, overlay)
			ok, runs, res, cov = LandSuiteRunner.__invoke_anchor(exec_fn, eff_env, None)
			if ok and isinstance(res, dict):
				staged = self.__stage_impact_index(shards_dir)
				if None is not staged:
					res = {**res, 'staged_impact_index': str(staged)}
		return (ok, runs, res, cov)
	# 2026-12-24 "Isolate TestImpactIndex in dedicated test-impact cache with module-level interning": https://github.com/dmitry-ai/harness/issues/904
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by :meth:`LandSuiteRunner.__run_anchor_with_live()`
	def __run_tier1_anchor(self, tests_dir: Path, anchor_fn: Callable | None, selection: AstDiffImpactSelector.Plan, dur_env: dict[str, str]) -> tuple[bool, int, dict | None, dict]:
		exec_fn = anchor_fn if None is not anchor_fn else (lambda env, mods=None: self.__default_anchor_run(tests_dir, env, modules=mods))
		all_t1 = TestLayoutSpecification.discover_test_files(tests_dir) if tests_dir.is_dir() else []
		if all_t1 and self.__should_record_impact(selection):
			r = self.__run_recorded_exec(exec_fn, dur_env)
		else:
			r = LandSuiteRunner.__invoke_anchor(exec_fn, dur_env, None)
		return r
	# @used-by :meth:`LandSuiteRunner.__run_anchor_live_cov()`
	# @used-by :meth:`LandSuiteRunner.__run_anchor_with_live()`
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
		if self.__record_impact or (self.__can_persist_index() and fb in LandSuiteRunner.__AUTO_RECORD_REASONS):
			r = True
		elif self.__can_persist_index() and 'force_full_anchor' == fb:
			idx = TestImpactIndex.load(self.__effective_index_path())
			r = None is idx or AstDiffImpactSelector.DEFAULT_MAX_SELECTIVE_COMMITS <= int(idx.get('selective_commits_since_anchor') or 0)
		else:
			r = False
		return r
	# 2026-12-24 "Isolate TestImpactIndex in dedicated test-impact cache with module-level interning": https://github.com/dmitry-ai/harness/issues/904
	# @used-by :meth:`LandSuiteRunner.__run_recorded_exec()`
	def __stage_impact_index(self, shards_dir: Path | None) -> Path | None:
		idx_path = self.__effective_index_path()
		r: Path | None = None
		has_shards = None is not shards_dir and shards_dir.is_dir() and any(shards_dir.glob('*.json'))
		if self.__can_persist_index() and has_shards:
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
		return {**res, 'fallback_reason': selection.fallback_reason, 'impact_proof_sha256': selection.impact_proof_sha256, 'run_live_tier': selection.run_live_tier, 'selected_live_modules': list(selection.live_modules), 'selected_tier1_modules': list(selection.tier1_modules), 'selection_mode': selection.mode} if isinstance(res, dict) else res
	# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__run_single_pass_cov()`
	# @used-by :meth:`LandSuiteRunner.__run_anchor_live_cov()`
	# @used-by :meth:`LandSuiteRunner.__run_recorded_exec()`
	# @used-by tests/1–20/5.py::T5::t4
	@staticmethod
	def compose_env_overlays(cov_overlay: dict[str, str] | None, impact_overlay: dict[str, str] | None) -> dict[str, str] | None:
		if None is impact_overlay:
			r = cov_overlay
		elif None is cov_overlay:
			r = impact_overlay
		else:
			split_pp = lambda d: [p for p in d.get('PYTHONPATH', '').split(os.pathsep) if p]
			imp_parts = split_pp(impact_overlay)
			# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
			merged = {**cov_overlay, **impact_overlay}
			pp_parts = list(dict.fromkeys([*imp_parts[:1], *split_pp(cov_overlay), *imp_parts[1:]]))
			if pp_parts:
				merged['PYTHONPATH'] = os.pathsep.join(pp_parts)
			else:
				merged.pop('PYTHONPATH', None)
			r = merged
		return r
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.__finalize_success()`
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__land_under_lease()`
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__phase2_commit()`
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
	# @used-by tests/1–20/5.py::T5::t4
	# @used-by tests/1–20/5.py::T5::t7
	def run_suite(self, tests_dir: Path, *, selection: AstDiffImpactSelector.Plan, added: dict, timings_path: Path | None, anchor_fn: Callable | None=None, plan: dict | None=None) -> tuple[bool, int, dict | None, dict]:
		# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
		with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as dur_td:
			dur_dir = Path(dur_td)
			dur_env = {PerTestDurationPlugin.SHARDS_DIR_ENV: str(dur_dir)}
			ok, runs, res, cov = self.__run_anchor_with_live(tests_dir, selection, added, anchor_fn, plan, dur_env)
			ok, res = self.__apply_duration_gate(tests_dir, dur_dir, ok, res, cov_valid=bool((cov or {}).get('valid', True)))
		return (ok, runs, self.__stamp(res, selection), cov)
	# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__run_land_checks()`
	def select_plan(self, *, xref_test_modules: Sequence[str]=()) -> AstDiffImpactSelector.Plan:
		# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
		return AstDiffImpactSelector.select(self.__wt_path, self.__target_branch, index_path=self.__effective_index_path(), force_full_anchor=True, xref_test_modules=xref_test_modules)