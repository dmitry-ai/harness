# 2026-12-25 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-25 "Implement per-module subgraph verification cache and test duration ratchet": https://github.com/dmitry-ai/harness/issues/910
from __future__ import annotations
from collections.abc import Callable, Sequence
from pathlib import Path
from Df.Harness.Tdd.RatchetGuard import RatchetGuard
from Df.Harness.TestRunner.ParallelRunner import ParallelRunner
class TestDurationRatchet:
	EXISTING_ABS_SLACK_S = 0.50
	EXISTING_REL_SLACK = 0.20
	NEW_TIER1_BUDGET_S = 1.50
	NEW_TIER2_BUDGET_S = 8.00
	# @used-by :meth:`TestDurationRatchet.evaluate()`
	@staticmethod
	def __candidate_limit(stem: str, dur: float, baseline: dict[str, float], added_map: dict[str, str], repo_root: Path, tests_dir: Path) -> tuple[str, float, str] | None:
		if stem in added_map:
			rel = added_map[stem]
			lim = TestDurationRatchet.NEW_TIER2_BUDGET_S if TestDurationRatchet.__is_tier2_rel(rel) else TestDurationRatchet.NEW_TIER1_BUDGET_S
			r: tuple[str, float, str] | None = (rel, lim, 'new') if dur > lim else None
		elif stem in baseline:
			base_v = float(baseline[stem])
			lim = round(base_v + max(TestDurationRatchet.EXISTING_ABS_SLACK_S, TestDurationRatchet.EXISTING_REL_SLACK * base_v), 3)
			r = (TestDurationRatchet.__resolve_test_rel(repo_root, tests_dir, stem), lim, 'existing') if dur > lim else None
		else:
			r = None
		return r
	# @used-by :meth:`TestDurationRatchet.evaluate()`
	@staticmethod
	def __check_candidate(stem: str, dur: float, cand: tuple[str, float, str], root: Path, project_root: Path | None, issue_urls: tuple[str, ...], eff_confirm: Callable[[Path], float | None], confirmed: dict[str, float], approved_inc: set[str]) -> str | None:
		rel, lim, kind = cand
		if None is not RatchetGuard.find_approval(rel, repo_root=root, project_root=project_root, issue_urls=issue_urls):
			approved_inc.add(stem)
			r: str | None = None
		else:
			conf_v = eff_confirm(root / rel)
			confirmed[stem] = float(conf_v) if None is not conf_v else dur
			r = f'DURATION-RATCHET: {rel} took {confirmed[stem]:.3f}s > budget {lim:.3f}s ({kind} module; optimize or provide audited RATCHET-OK).' if confirmed[stem] > lim else None
		return r
	# @used-by :meth:`TestDurationRatchet.evaluate()`
	@staticmethod
	def __confirm_single_worker(mod_path: Path) -> float | None:
		r: float | None = None
		if mod_path.is_file():
			res = ParallelRunner(mod_path.parent, workers=1, modules=[mod_path.name], failfast=True, low_priority=False, emit_receipt=False).run()
			durs = res.get('module_durations') if isinstance(res, dict) else None
			if isinstance(durs, dict) and bool(res.get('ok')) and mod_path.stem in durs:
				r = float(durs[mod_path.stem])
		return r
	# @used-by :meth:`TestDurationRatchet.__candidate_limit()`
	@staticmethod
	def __is_tier2_rel(rel_posix: str) -> bool:
		norm = rel_posix.replace('\\', '/').lstrip('./')
		return norm.startswith(('tests/integration/', 'tests/live/', 'integration/', 'live/'))
	# @used-by :meth:`TestDurationRatchet.__candidate_limit()`
	@staticmethod
	def __resolve_test_rel(repo_root: Path, tests_dir: Path, stem: str) -> str:
		cands = (tests_dir / f'{stem}.py', tests_dir / 'integration' / f'{stem}.py', tests_dir / 'live' / f'{stem}.py')
		hit = next((p.resolve() for p in cands if p.is_file()), None)
		return hit.relative_to(repo_root).as_posix() if None is not hit and hit.is_relative_to(repo_root) else f'tests/{stem}.py'
	# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.__apply_duration_ratchet()`
	# @used-by :meth:`Df.Harness.TestRunner.SuiteRunner.SuiteRunner.__all_cached_report()`
	# @used-by :meth:`Df.Harness.TestRunner.SuiteRunner.SuiteRunner.__execute_suite_targets()`
	# @used-by :meth:`TestDurationRatchet.evaluate()`
	@staticmethod
	def compute_telemetry(baseline: dict[str, float], observed: dict[str, float]) -> dict[str, float]:
		obs_clean = {str(k): float(v) for k, v in (observed or {}).items()}
		base_clean = {str(k): float(v) for k, v in (baseline or {}).items()}
		merged = {**base_clean, **obs_clean}
		base_total, exec_total, merged_total = (round(sum(base_clean.values()), 3), round(sum(obs_clean.values()), 3), round(sum(merged.values()), 3))
		return {'worker_seconds_baseline': base_total, 'worker_seconds_delta': round(merged_total - base_total, 3), 'worker_seconds_executed': exec_total, 'worker_seconds_total': merged_total}
	# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.__evaluate_ratchet_breach()`
	# @used-by :meth:`test_test_impact_index_isolation_and_packing.TestImpactIndexIsolationAndPackingTests.test_06_test_duration_ratchet_enforces_budgets_confirms_single_worker_and_honors_ratchet_ok()`
	@staticmethod
	def evaluate(repo_root: Path, tests_dir: Path, observed: dict[str, float], *, baseline: dict[str, float], added_test_rels: Sequence[str]=(), project_root: Path | None=None, issue_urls: Sequence[str]=(), confirm_fn: Callable[[Path], float | None] | None=None, ratify_timings_path: Path | None=None) -> tuple[bool, list[str], dict[str, float], dict[str, float]]:
		root, tdir = (Path(repo_root).resolve(), Path(tests_dir).resolve())
		confirmed = {str(k): float(v) for k, v in (observed or {}).items()}
		added_map = {Path(str(rel)).stem: str(rel).replace('\\', '/').lstrip('./') for rel in added_test_rels if str(rel).strip()}
		eff_confirm = confirm_fn if None is not confirm_fn else TestDurationRatchet.__confirm_single_worker
		violations, approved_inc, urls = ([], set(), tuple(issue_urls))
		for stem, dur in sorted(list(confirmed.items())):
			cand = TestDurationRatchet.__candidate_limit(stem, dur, baseline, added_map, root, tdir)
			if None is not cand and None is not (err := TestDurationRatchet.__check_candidate(stem, dur, cand, root, project_root, urls, eff_confirm, confirmed, approved_inc)):
				violations.append(err)
		if (not violations) and None is not ratify_timings_path:
			ParallelRunner.save_timings_map(ratify_timings_path, confirmed, allow_increase_keys=approved_inc | set(added_map))
		return (not violations, violations, TestDurationRatchet.compute_telemetry(baseline, confirmed), confirmed)
