# 2026-12-25 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-25 "Add targeted_bootstrap landing mode for sub-100ms suite migration": https://github.com/dmitry-ai/harness/issues/932
from __future__ import annotations
from collections.abc import Callable, Sequence
from pathlib import Path
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.Tdd.AstDiffImpactSelector import AstDiffImpactSelector
from Df.Harness.Tdd.DiffCoverage import DiffCoverage
from Df.Harness.Tdd.DiffCoverageHook import DiffCoverageHook
# 2026-12-25 "Implement Journal-mirrored numbered test bucket layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/934
from Df.Harness.Tdd.TestLayoutSpecification import TestLayoutSpecification
from Df.Harness.TestRunner.ParallelRunner import ParallelRunner
from Df.Harness.TestRunner.PytestWorkstealRunner import PytestWorkstealRunner
from agent_tools.path_registry import project_paths
import hashlib
import json
import os
import tempfile
class LandBootstrapPolicy:
	MODE = 'targeted_bootstrap'
	MODE_FILENAME = 'land-suite-mode.json'
	# @used-by :meth:`LandBootstrapPolicy.__eval_cov()`
	# @used-by :meth:`LandBootstrapPolicy.__run_with_cov()`
	@staticmethod
	def __combine_runs(first: dict | None, second: dict | None, child_key: str) -> dict | None:
		if None is first:
			r = second
		elif None is second:
			r = first
		else:
			ok = bool(first.get('ok')) and bool(second.get('ok'))
			to = bool(first.get('timed_out')) or bool(second.get('timed_out'))
			fm = first.get('failed_module') or second.get('failed_module')
			fo = first.get('failure_output') or second.get('failure_output') or ''
			durs = {**(first.get('module_durations') or {}), **(second.get('module_durations') or {})}
			r = {**first, child_key: second, 'duration_seconds': round(float(first.get('duration_seconds') or 0.0) + float(second.get('duration_seconds') or 0.0), 3), 'exit_code': 0 if ok else 1, 'failed_module': fm, 'failure_output': fo, 'module_durations': durs, 'ok': ok, 'passed_modules': int(first.get('passed_modules') or 0) + int(second.get('passed_modules') or 0), 'timed_out': to, 'total_modules': int(first.get('total_modules') or 0) + int(second.get('total_modules') or 0), 'total_tests': int(first.get('total_tests') or 0) + int(second.get('total_tests') or 0), 'valid': ok}
		return r
	# @used-by :meth:`LandBootstrapPolicy.select_plan()`
	@staticmethod
	def __diff_test_entries(wt_path: Path, target_branch: str) -> list[tuple[str, str, str | None]]:
		proc = RepoGate(wt_path).run_read(['diff', '--name-status', '-z', '-M', f'{target_branch}..HEAD', '--', 'tests/'], check=False)
		if 0 != proc.returncode:
			err = (proc.stderr or proc.stdout or b'').decode('utf-8', errors='replace').strip()
			raise RuntimeError(f'git diff failed ({proc.returncode}): {err}')
		toks = [t for t in proc.stdout.decode('utf-8', errors='replace').split('\x00') if t]
		idx, out = (0, [])
		while idx + 1 < len(toks):
			st = toks[idx]
			step = 3 if st[:1].upper() in ('R', 'C') and idx + 2 < len(toks) else 2
			out.append((st, toks[idx + step - 1].replace('\\', '/'), toks[idx + 1].replace('\\', '/') if 3 == step else None))
			idx += step
		return out
	# @used-by :meth:`LandBootstrapPolicy.__run_with_cov()`
	@classmethod
	def __eval_cov(cls, wt_path: Path, target_branch: str, tests_dir: Path, selection: AstDiffImpactSelector.Plan, t1_res: dict | None, live_res: dict | None, ok: bool, *, added: dict, cov_dir: Path | None, cov_overlay: dict[str, str] | None, workers: int | None, suite_timeout: float | None, runner_fn: Callable | None) -> tuple[bool, dict | None, dict]:
		if not added or None is cov_dir:
			r: tuple[bool, dict | None, dict] = (ok, t1_res, {'checked_functions': 0, 'uncovered': [], 'valid': True})
		else:
			t1_mods, live_mods = (list(selection.tier1_modules), list(selection.live_modules))
			cov = DiffCoverage.evaluate_collected(wt_path, added, cov_dir, exit_code=0 if ok else 1, timed_out=bool((t1_res or live_res or {}).get('timed_out')), targeted_modules=[*t1_mods, *live_mods])
			if ok and (not cov.get('valid')):
				ok_fb, ex_res, cov = cls.__fallback_cov_run(wt_path, target_branch, tests_dir, set(t1_mods), added, cov_dir, cov_overlay, workers=workers, suite_timeout=suite_timeout, runner_fn=runner_fn)
				r = (ok_fb, cls.__combine_runs(t1_res, ex_res, 'cov_fallback_result'), cov)
			else:
				r = (ok, t1_res, cov)
		return r
	# @used-by :meth:`LandBootstrapPolicy.__fallback_cov_run()`
	# @used-by :meth:`LandBootstrapPolicy.__run_with_cov()`
	@staticmethod
	def __exec_tier(tests_dir: Path, modules: Sequence[str], *, workers: int | None, cov_overlay: dict[str, str] | None, suite_timeout: float | None, low_priority: bool, runner_fn: Callable | None) -> dict:
		if None is not runner_fn:
			r = runner_fn(tests_dir, list(modules), cov_overlay)
		else:
			eff_w = max(1, min(len(modules), int(workers or 4))) if low_priority else 1
			eff_env = {'PYTHONDONTWRITEBYTECODE': '1', **(cov_overlay or {})}
			r = ParallelRunner(tests_dir, workers=eff_w, modules=list(modules), failfast=True, low_priority=low_priority, env_extra=eff_env, emit_receipt=False, suite_timeout=suite_timeout).run()
		return r
	# @used-by :meth:`LandBootstrapPolicy.__eval_cov()`
	@classmethod
	def __fallback_cov_run(cls, wt_path: Path, target_branch: str, tests_dir: Path, ran_t1: set[str], added: dict, cov_dir: Path, cov_overlay: dict[str, str] | None, *, workers: int | None, suite_timeout: float | None, runner_fn: Callable | None) -> tuple[bool, dict | None, dict]:
		t_root = tests_dir.resolve()
		# 2026-12-25 "Implement Journal-mirrored numbered test bucket layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/934
		extra = [sel for p in DiffCoverage.select_targeted_test_modules(wt_path, list(added), base_ref=target_branch, include_working_tree=False) if (not TestLayoutSpecification.is_live_test_path(p, t_root)) and (sel := TestLayoutSpecification.module_selector(p, t_root)) not in ran_t1][:8]
		if not extra:
			r: tuple[bool, dict | None, dict] = (True, None, DiffCoverage.evaluate_collected(wt_path, added, cov_dir, exit_code=0, timed_out=False, targeted_modules=sorted(ran_t1)))
		else:
			ex_res = cls.__exec_tier(tests_dir, extra, workers=workers, cov_overlay=cov_overlay, suite_timeout=suite_timeout, low_priority=True, runner_fn=runner_fn)
			ok_ex = bool(ex_res.get('ok'))
			cov = DiffCoverage.evaluate_collected(wt_path, added, cov_dir, exit_code=0 if ok_ex else 1, timed_out=bool(ex_res.get('timed_out')), targeted_modules=sorted({*ran_t1, *extra}))
			r = (ok_ex, ex_res, cov)
		return r
	# @used-by :meth:`LandBootstrapPolicy.__run_with_cov()`
	@classmethod
	def __merge_results(cls, combined: dict | None, selection: AstDiffImpactSelector.Plan) -> dict:
		base = {'duration_seconds': 0.0, 'exit_code': 0, 'module_durations': {}, 'ok': True, 'passed_modules': 0, 'runner': 'pytest', 'summary': 'Targeted bootstrap: 0 changed test modules\nOK', 'timed_out': False, 'total_modules': 0, 'total_tests': 0, 'valid': True} if None is combined else dict(combined)
		return {**base, 'fallback_reason': None, 'impact_proof_sha256': selection.impact_proof_sha256, 'run_live_tier': selection.run_live_tier, 'selected_live_modules': list(selection.live_modules), 'selected_tier1_modules': list(selection.tier1_modules), 'selection_mode': cls.MODE}
	# @used-by :meth:`LandBootstrapPolicy.is_active()`
	@classmethod
	def __mode_path(cls, main_repo: Path, mode_file: Path | None) -> Path:
		return Path(mode_file) if None is not mode_file else (project_paths(main_repo).data_dir / cls.MODE_FILENAME)
	# @used-by :meth:`LandBootstrapPolicy.run_suite()`
	@classmethod
	def __run_with_cov(cls, wt_path: Path, target_branch: str, tests_dir: Path, selection: AstDiffImpactSelector.Plan, *, added: dict, workers: int | None, suite_timeout: float | None, cov_overlay: dict[str, str] | None, cov_dir: Path | None, runner_fn: Callable | None) -> tuple[bool, int, dict, dict]:
		t1_mods, live_mods = (list(selection.tier1_modules), list(selection.live_modules))
		t1_res = cls.__exec_tier(tests_dir, t1_mods, workers=workers, cov_overlay=cov_overlay, suite_timeout=suite_timeout, low_priority=True, runner_fn=runner_fn) if t1_mods else None
		ok = True if None is t1_res else bool(t1_res.get('ok'))
		live_dir = tests_dir / 'live'
		live_res = cls.__exec_tier(live_dir, live_mods, workers=1, cov_overlay=cov_overlay, suite_timeout=suite_timeout, low_priority=False, runner_fn=runner_fn) if ok and live_mods and live_dir.is_dir() else None
		ok = ok and (True if None is live_res else bool(live_res.get('ok')))
		ok, t1_res, cov = cls.__eval_cov(wt_path, target_branch, tests_dir, selection, t1_res, live_res, ok, added=added, cov_dir=cov_dir, cov_overlay=cov_overlay, workers=workers, suite_timeout=suite_timeout, runner_fn=runner_fn)
		combined = cls.__combine_runs(t1_res, live_res, 'live_tier_result')
		return (ok, 1, cls.__merge_results(combined, selection), cov)
	# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.select_plan()`
	# @used-by :meth:`Df.Harness.Git.WorktreeMerger.WorktreeMerger.__post_merge_checks()`
	# @used-by :meth:`test_tdd_worktree_land_green.TddWorktreeLandGreenTests.test_targeted_bootstrap_policy_and_suite_runner_in_memory()`
	@classmethod
	def is_active(cls, main_repo: Path, *, mode_file: Path | None=None) -> bool:
		fp, r = (cls.__mode_path(Path(main_repo).resolve(), mode_file), False)
		if fp.is_file():
			try:
				raw = json.loads(fp.read_text(encoding='utf-8'))
				r = isinstance(raw, dict) and cls.MODE == raw.get('mode') and str(raw.get('epic_issue') or '').startswith('https://github.com/')
			except (OSError, ValueError):
				r = False
		return r
	# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.run_suite()`
	# @used-by :meth:`test_tdd_worktree_land_green.TddWorktreeLandGreenTests.test_targeted_bootstrap_fail_closed_and_proof_roundtrip()`
	# @used-by :meth:`test_tdd_worktree_land_green.TddWorktreeLandGreenTests.test_targeted_bootstrap_policy_and_suite_runner_in_memory()`
	@classmethod
	def run_suite(cls, wt_path: Path, tests_dir: Path, selection: AstDiffImpactSelector.Plan, *, target_branch: str='main', added: dict | None=None, workers: int | None=None, suite_timeout: float | None=None, runner_fn: Callable | None=None) -> tuple[bool, int, dict, dict]:
		eff_add = added or {}
		if not eff_add:
			r = cls.__run_with_cov(wt_path, target_branch, tests_dir, selection, added={}, workers=workers, suite_timeout=suite_timeout, cov_overlay=None, cov_dir=None, runner_fn=runner_fn)
		else:
			base_pp = PytestWorkstealRunner.strip_host_env(os.environ).get('PYTHONPATH', '')
			with tempfile.TemporaryDirectory() as td:
				overlay, cov_dir = DiffCoverageHook(wt_path, eff_add, Path(td)).prepare_env_overlay(base_pythonpath=base_pp)
				r = cls.__run_with_cov(wt_path, target_branch, tests_dir, selection, added=eff_add, workers=workers, suite_timeout=suite_timeout, cov_overlay=overlay, cov_dir=cov_dir, runner_fn=runner_fn)
		return r
	# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.select_plan()`
	# @used-by :meth:`test_code_classifier_python_spec.CodeClassifierPythonSpecTests.test_04_runners_bootstrap_diff_cov_and_xref_verifier_discover_numbered_buckets()`
	# @used-by :meth:`test_tdd_worktree_land_green.TddWorktreeLandGreenTests.test_targeted_bootstrap_fail_closed_and_proof_roundtrip()`
	# @used-by :meth:`test_tdd_worktree_land_green.TddWorktreeLandGreenTests.test_targeted_bootstrap_policy_and_suite_runner_in_memory()`
	@classmethod
	def select_plan(cls, wt_path: Path | str, target_branch: str, *, diff_entries: Sequence[tuple[str, str, str | None]] | None=None) -> AstDiffImpactSelector.Plan:
		wt = Path(wt_path).resolve()
		entries = list(diff_entries) if None is not diff_entries else cls.__diff_test_entries(wt, target_branch)
		sel_t1, sel_live = (set(), set())
		# 2026-12-25 "Implement Journal-mirrored numbered test bucket layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/934
		for st, rel, _ in entries:
			hit = TestLayoutSpecification.classify_land_test_rel(rel) if 'D' != st[:1].upper() and (wt / rel).is_file() else None
			if None is not hit:
				(sel_live if 'live' == hit[0] else sel_t1).add(hit[1])
		t1, live = (tuple(sorted(sel_t1)), tuple(sorted(sel_live)))
		proof = hashlib.sha256(json.dumps({'live_modules': list(live), 'mode': cls.MODE, 'tier1_modules': list(t1)}, sort_keys=True, separators=(',', ':')).encode('utf-8')).hexdigest()
		return AstDiffImpactSelector.Plan(browser_subgraph_sha256='', changed_aspects=(), fallback_reason=None, impact_proof_sha256=proof, live_modules=live, mode=cls.MODE, run_live_tier=bool(live), tier1_modules=t1)