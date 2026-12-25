# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from pathlib import Path
from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
# 2026-12-25 "Implement per-module subgraph verification cache and test duration ratchet": https://github.com/dmitry-ai/harness/issues/910
from Df.Harness.Tdd.ModuleSubgraphCache import ModuleSubgraphCache
# 2026-12-23 "Isolate live browser tests into tests/live tier with runner priority control": https://github.com/dmitry-ai/harness/issues/863
from Df.Harness.Tdd.NarrowPytestFlagSpecification import NarrowPytestFlagSpecification
from Df.Harness.Tdd.TestDurationRatchet import TestDurationRatchet
from Df.Harness.Tdd.TestImpactIndex import TestImpactIndex
# 2026-12-25 "Implement Journal-mirrored numbered test bucket layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/934
from Df.Harness.Tdd.TestLayoutSpecification import TestLayoutSpecification
# 2026-12-20 "Enable pytest-xdist worksteal runner by default with single-pass diff coverage": https://github.com/dmitry-ai/harness/issues/795
from Df.Harness.TestRunner.ParallelRunner import ParallelRunner
from Df.Harness.TestRunner.ProcessTree import ProcessTree
from Df.Harness.TestRunner.PytestWorkstealRunner import PytestWorkstealRunner
from Df.Harness.TestRunner.WorkerSemaphore import WorkerSemaphore
from Df.Harness.lib.cli import dfh_default_workers
from agent_tools.path_registry import project_paths
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import uuid
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
class SuiteRunner:
	__RAN_RE = re.compile(r'(?m)^Ran\s+(\d+)\s+tests?\s+in\s+')
	__SKIPPED_RE = re.compile(r'\bskipped=(\d+)\b')
	# 2026-12-20 "Enable pytest-xdist worksteal runner by default with single-pass diff coverage": https://github.com/dmitry-ai/harness/issues/795
	# 2026-12-23 "Isolate live browser tests into tests/live tier with runner priority control": https://github.com/dmitry-ai/harness/issues/863
	# @used-by :func:`agent_tools.suite_runner.run_test_suite()`
	# @used-by :func:`test_test_impact_index_isolation_and_packing._assert_f8_f9_cache_guards()`
	# @used-by :meth:`test_df_harness_s11_wave2b.DfHarnessS11Wave2bTests.test_perf_and_test_runner_classes()`
	# @used-by :meth:`test_df_harness_s11_wave2b_perf_runner_cov.DfHarnessS11Wave2bPerfRunnerCovTests.test_runner_failfast_timeout_and_format_text()`
	# @used-by :meth:`test_opencode_turn_scanner_and_runner_env.OpenCodeTurnScannerAndRunnerEnvTests.test_03_test_runners_strip_opencode_and_xdg_host_env_vars_in_workers()`
	# @used-by :meth:`test_run_tests_suite_timeout_forwarding.RunTestsSuiteTimeoutForwardingTests.test_01_run_tests_cli_and_suite_runner_forward_suite_timeout()`
	# @used-by :meth:`test_tdd_receipts_and_command_consumers.TestTddReceiptsAndCommandConsumers.test_runners_and_diff_coverage_receipt_isolation()`
	# @used-by :meth:`test_test_impact_index_isolation_and_packing.TestImpactIndexIsolationAndPackingTests.test_05_module_subgraph_cache_skips_unchanged_in_full_anchor_and_invalidates_precisely()`
	# @used-by :meth:`test_w1b_live_browser_tier.W1bLiveBrowserTierTests.test_02_parallel_and_suite_runners_skip_live_on_root_and_mark_live_receipt_not_full_suite()`
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_05_parallel_and_suite_runners_guard_save_timings_map_for_partial_node_targets()`
	# @used-by :meth:`test_wave2_pytest_xdist_and_single_pass_cov.Wave2PytestXdistAndSinglePassCovTests.test_02_pytest_runner_parses_durations_failed_module_and_persists_timings_file()`
	def __init__(self, tests_dir: Path | str | None=None, *, workers: int | None=None, module_timeout: float=300.0, failfast: bool=True, pattern: str='test_*.py', modules: list[str] | tuple[str, ...] | None=None, runner: str='auto', slot_budget_fn=None, timings_file: Path | None=None, low_priority: bool=True, suite_timeout: float | None=None, no_module_cache: bool=False) -> None:
		self.__tests_dir = tests_dir
		self.__workers = workers
		self.__module_timeout = module_timeout
		self.__failfast = failfast
		self.__pattern = pattern
		self.__modules = modules
		self.__runner = runner
		self.__slot_budget_fn = slot_budget_fn
		self.__timings_file = timings_file
		self.__low_priority = bool(low_priority)
		# 2026-12-24 "Forward --suite-timeout through run-tests CLI and SuiteRunner": https://github.com/dmitry-ai/harness/issues/907
		self.__suite_timeout = suite_timeout
		# 2026-12-25 "Implement per-module subgraph verification cache and test duration ratchet": https://github.com/dmitry-ai/harness/issues/910
		self.__no_module_cache = bool(no_module_cache) or ('1' == os.environ.get('HARNESS_NO_MODULE_CACHE'))
	# @used-by :func:`agent_tools.suite_runner.run_test_suite()`
	# @used-by :func:`test_test_impact_index_isolation_and_packing._assert_f8_f9_cache_guards()`
	# @used-by :meth:`test_df_harness_s11_wave2b.DfHarnessS11Wave2bTests.test_perf_and_test_runner_classes()`
	# @used-by :meth:`test_df_harness_s11_wave2b_perf_runner_cov.DfHarnessS11Wave2bPerfRunnerCovTests.test_runner_failfast_timeout_and_format_text()`
	# @used-by :meth:`test_opencode_turn_scanner_and_runner_env.OpenCodeTurnScannerAndRunnerEnvTests.test_03_test_runners_strip_opencode_and_xdg_host_env_vars_in_workers()`
	# @used-by :meth:`test_run_tests_suite_timeout_forwarding.RunTestsSuiteTimeoutForwardingTests.test_01_run_tests_cli_and_suite_runner_forward_suite_timeout()`
	# @used-by :meth:`test_tdd_receipts_and_command_consumers.TestTddReceiptsAndCommandConsumers.test_runners_and_diff_coverage_receipt_isolation()`
	# @used-by :meth:`test_test_impact_index_isolation_and_packing.TestImpactIndexIsolationAndPackingTests.test_05_module_subgraph_cache_skips_unchanged_in_full_anchor_and_invalidates_precisely()`
	# @used-by :meth:`test_w1b_live_browser_tier.W1bLiveBrowserTierTests.test_02_parallel_and_suite_runners_skip_live_on_root_and_mark_live_receipt_not_full_suite()`
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_05_parallel_and_suite_runners_guard_save_timings_map_for_partial_node_targets()`
	# @used-by :meth:`test_wave2_pytest_xdist_and_single_pass_cov.Wave2PytestXdistAndSinglePassCovTests.test_02_pytest_runner_parses_durations_failed_module_and_persists_timings_file()`
	def run(self) -> dict:
		# 2026-12-20 "Enable pytest-xdist worksteal runner by default with single-pass diff coverage": https://github.com/dmitry-ai/harness/issues/795
		# 2026-12-25 "Implement per-module subgraph verification cache and test duration ratchet": https://github.com/dmitry-ai/harness/issues/910
		base_probe = SuiteRunner.__resolve_tests_dir(self.__tests_dir)
		eff_timings, idx_p, cache_p = self.__resolve_storage_paths(base_probe)
		base_map = ParallelRunner.load_timings(eff_timings)
		base, ordered = SuiteRunner.discover_modules(base_probe, pattern=self.__pattern, modules=self.__modules, timings=base_map)
		if not ordered:
			raise ValueError(f'No test modules matched pattern {self.__pattern!r} in {base}')
		started = time.monotonic()
		run_targets, comp_keys, cache_hits = self.__partition_for_suite(base, ordered, idx_p, cache_p)
		if 0 < cache_hits and 0 == len(run_targets):
			r = SuiteRunner.__all_cached_report(base, ordered, cache_hits, cache_p, base_map, round(time.monotonic() - started, 3), self.__failfast, self.__module_timeout)
		else:
			r = self.__execute_suite_targets(base, ordered, run_targets, eff_timings, base_map, idx_p, cache_p, comp_keys, cache_hits, started)
		# 2026-12-07 "Add PytestReceiptPlugin, TDD/worktree receipts, and migrate remaining consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
		SuiteRunner.__emit_receipt(base, r, modules=self.__modules, pattern=self.__pattern)
		return r
	# 2026-12-25 "Implement per-module subgraph verification cache and test duration ratchet": https://github.com/dmitry-ai/harness/issues/910
	# @used-by :meth:`SuiteRunner.run()`
	@staticmethod
	def __all_cached_report(base: Path, ordered: list[Path], hits: int, cache_p: Path | None, base_map: dict[str, float], elapsed: float, failfast: bool, module_timeout: float) -> dict:
		tel = TestDurationRatchet.compute_telemetry(base_map, {})
		t_cnt = ModuleSubgraphCache.count_test_defs(ordered, cache_path=cache_p)
		return {'cancelled_modules': 0, 'elapsed': elapsed, 'exit_code': 0, 'failed_modules': 0, 'failfast': bool(failfast), 'module_cache_hits': hits, 'module_durations': {}, 'module_timeout': float(module_timeout), 'ok': True, 'passed_modules': len(ordered), 'results': [], 'runner': 'cached', 'scheduled_order': [m.relative_to(base).as_posix() for m in ordered], 'skipped_tests': 0, 'tests_dir': base.as_posix(), 'timed_out_modules': 0, 'total_modules': len(ordered), 'total_tests': t_cnt, 'workers': 1, **tel}
	# 2026-12-25 "Implement per-module subgraph verification cache and test duration ratchet": https://github.com/dmitry-ai/harness/issues/910
	# 2026-12-25 "Eliminate ModuleSubgraphCache global invalidation traps and TestDurationRatchet baseline poisoning": https://github.com/dmitry-ai/harness/issues/914
	# @used-by :meth:`SuiteRunner.__execute_suite_targets()`
	def __can_save_timings(self, base: Path, *, eff_workers: int, target_count: int, cache_hits: int) -> bool:
		if ParallelRunner.has_partial_node_targets(self.__modules):
			r = False
		elif None is not self.__timings_file:
			r = True
		else:
			r = self.__is_full_root_suite(base) and (not (base.parent / '.git').is_file()) and 0 == cache_hits and 1 < eff_workers and 4 <= target_count
		return r
	# 2026-12-07 "Add PytestReceiptPlugin, TDD/worktree receipts, and migrate remaining consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
	# 2026-12-23 "Isolate live browser tests into tests/live tier with runner priority control": https://github.com/dmitry-ai/harness/issues/863
	# @used-by :meth:`SuiteRunner.run()`
	# @uses :meth:`Df.Harness.Tdd.NarrowPytestFlagSpecification.NarrowPytestFlagSpecification.has_narrowing_subdir()`
	@staticmethod
	def __emit_receipt(base: Path, report: dict, *, modules: list[str] | tuple[str, ...] | None, pattern: str) -> None:
		# 2026-12-25 "Implement Journal-mirrored numbered test bucket layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/934
		scope = TestLayoutSpecification.resolve_repo_root(base)
		narrow = bool(modules) or ('*' not in pattern and '?' not in pattern) or NarrowPytestFlagSpecification.has_narrowing_subdir((str(base),))
		run_id = str(os.environ.get('HARNESS_RECEIPT_RUN_ID') or '').strip() or uuid.uuid4().hex
		passed = int(report.get('total_tests') or 0) if report.get('ok') else 0
		failed = 0 if report.get('ok') else max(1, int(report.get('failed_modules') or 0) + int(report.get('timed_out_modules') or 0))
		ExecutionReceiptRepository.record('test_run', {'runner': str(report.get('runner') or 'unittest'), 'scope_root': str(scope), 'is_full_suite': not narrow, 'exit_code': int(report.get('exit_code', 1)), 'passed': passed, 'failed': failed, 'skipped': int(report.get('skipped_tests') or 0), 'targets': [str(base)], 'run_id': run_id, 'elapsed': float(report.get('elapsed') or 0.0)}, target_path=scope, from_runner=True)
	# @used-by :meth:`SuiteRunner.__run_module_worker()`
	@staticmethod
	def __execute_module_proc(mod_path: Path, top_dir: Path, rel: str, *, failfast: bool, module_timeout: float, stop_event: threading.Event, active_lock: threading.Lock, active_procs: set[subprocess.Popen]) -> dict:
		# 2026-12-25 "Implement Journal-mirrored numbered test bucket layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/934
		cmd = [sys.executable, '-m', 'unittest', '-b'] + (['-f'] if failfast else []) + [mod_path.stem]
		pp = TestLayoutSpecification.unittest_pythonpath(top_dir, str(os.environ.get('PYTHONPATH') or ''))
		started = time.monotonic()
		with tempfile.TemporaryFile() as out_file:
			# 2026-12-12 "Harden live OpenCode self-hosting latency and worker isolation": https://github.com/dmitry-ai/harness/issues/695
			proc = subprocess.Popen(cmd, cwd=str(mod_path.parent), stdin=subprocess.DEVNULL, stdout=out_file, stderr=subprocess.STDOUT, env={'HARNESS_TEST_NO_FSYNC': '1', **PytestWorkstealRunner.strip_host_env(os.environ), 'HARNESS_TEST_IN_WORKER': '1', 'PYTHONPATH': pp}, **ProcessTree.POPEN_TREE_KWARGS)
			with active_lock:
				active_procs.add(proc)
			try:
				timed_out, cancelled, rc = SuiteRunner.__poll_module_proc(proc, started, module_timeout, stop_event)
			finally:
				with active_lock:
					active_procs.discard(proc)
			out_file.seek(0)
			output = out_file.read().decode('utf-8', errors='replace')
		tests, skipped = SuiteRunner.__parse_unittest_counts(output)
		status = 'timeout' if timed_out else 'cancelled' if cancelled else 'passed' if 0 == rc else 'failed'
		return {'module': rel, 'status': status, 'returncode': rc, 'elapsed': round(time.monotonic() - started, 3), 'tests': tests, 'skipped': skipped, 'output': output}
	# 2026-12-25 "Implement per-module subgraph verification cache and test duration ratchet": https://github.com/dmitry-ai/harness/issues/910
	# @used-by :meth:`SuiteRunner.run()`
	def __execute_suite_targets(self, base: Path, ordered: list[Path], run_targets: list[Path], eff_timings: Path | None, base_map: dict[str, float], idx_p: Path | None, cache_p: Path | None, comp_keys: dict[str, str], cache_hits: int, started: float) -> dict:
		req_w = min(max(1, int(self.__workers)) if None is not self.__workers else SuiteRunner.default_workers(), len(run_targets))
		budget_fn = self.__slot_budget_fn if None is not self.__slot_budget_fn else WorkerSemaphore.slot_budget
		with budget_fn(req_w) as lease:
			eff_w = min(max(1, int(lease['granted'])), len(run_targets))
			if 'pytest' == PytestWorkstealRunner.resolve_runner_mode(self.__runner):
				r = PytestWorkstealRunner.run_for_suite(base, run_targets, workers=eff_w, failfast=self.__failfast, module_timeout=self.__module_timeout, low_priority=self.__low_priority, suite_timeout=self.__suite_timeout)
			else:
				results = SuiteRunner.__run_unittest_suite(base, run_targets, eff_workers=eff_w, failfast=self.__failfast, module_timeout=self.__module_timeout)
				r = SuiteRunner.__summarize_suite(base, run_targets, results, eff_workers=eff_w, failfast=self.__failfast, module_timeout=self.__module_timeout, elapsed=round(time.monotonic() - started, 3))
			# 2026-12-25 "Eliminate ModuleSubgraphCache global invalidation traps and TestDurationRatchet baseline poisoning": https://github.com/dmitry-ai/harness/issues/914
			if r['ok'] and self.__can_save_timings(base, eff_workers=eff_w, target_count=len(run_targets), cache_hits=cache_hits):
				reanchor = self.__no_module_cache and None is self.__timings_file and self.__is_full_root_suite(base)
				ParallelRunner.save_timings_map(eff_timings, r.get('module_durations') or {}, allow_increase=reanchor)
		r.update({'module_cache_hits': cache_hits, 'total_modules': len(ordered), **TestDurationRatchet.compute_telemetry(base_map, r.get('module_durations') or {})})
		if r['ok']:
			r['passed_modules'] = len(ordered)
			self.__persist_suite_cache(base, ordered, run_targets, idx_p, cache_p, comp_keys)
		return r
	# @used-by :meth:`SuiteRunner.format_text()`
	@staticmethod
	def __format_item_lines(item: dict, module_timeout: float) -> list[str]:
		lines: list[str] = []
		st = item.get('status')
		if 'timeout' == st:
			lines.append(f"TIMEOUT: {item['module']} exceeded --module-timeout={module_timeout}s ({item['elapsed']:.3f}s)")
		elif 'failed' == st:
			lines.append(f"FAIL: {item['module']} (exit {item['returncode']}, {item['elapsed']:.3f}s)")
		if lines and item.get('output'):
			lines.append(item['output'].rstrip())
		return lines
	# @used-by :meth:`SuiteRunner.format_text()`
	@staticmethod
	def __format_status_line(report: dict) -> str:
		if report['ok']:
			skip_part = f" (skipped={report['skipped_tests']})" if report['skipped_tests'] else ''
			r = f'OK{skip_part}'
		else:
			parts = [f"failures={report['failed_modules']}"] if report['failed_modules'] else []
			if report['timed_out_modules']:
				parts.append(f"timeouts={report['timed_out_modules']}")
			r = f"FAILED ({', '.join(parts) or 'error'})"
		return r
	# 2026-12-25 "Implement per-module subgraph verification cache and test duration ratchet": https://github.com/dmitry-ai/harness/issues/910
	# @used-by :meth:`SuiteRunner.__can_save_timings()`
	# @used-by :meth:`SuiteRunner.__execute_suite_targets()`
	# @used-by :meth:`SuiteRunner.__partition_for_suite()`
	# @used-by :meth:`SuiteRunner.__persist_suite_cache()`
	def __is_full_root_suite(self, base: Path) -> bool:
		return (not self.__modules) and ('test_*.py' == self.__pattern) and ('tests' == base.name) and (base.parent / 'scripts').is_dir()
	# @used-by :meth:`SuiteRunner.__execute_module_proc()`
	@staticmethod
	def __parse_unittest_counts(text: str) -> tuple[int, int]:
		ran = sum((int(m.group(1)) for m in SuiteRunner.__RAN_RE.finditer(text or '')))
		skipped = sum((int(m.group(1)) for m in SuiteRunner.__SKIPPED_RE.finditer(text or '')))
		return (ran, skipped)
	# 2026-12-25 "Implement per-module subgraph verification cache and test duration ratchet": https://github.com/dmitry-ai/harness/issues/910
	# @used-by :meth:`SuiteRunner.run()`
	def __partition_for_suite(self, base: Path, ordered: list[Path], idx_p: Path | None, cache_p: Path | None) -> tuple[list[Path], dict[str, str], int]:
		if (not self.__is_full_root_suite(base)) or self.__no_module_cache or None is cache_p:
			r: tuple[list[Path], dict[str, str], int] = (ordered, {}, 0)
		else:
			r = ModuleSubgraphCache.partition_modules(base.parent, base, ordered, index_path=idx_p, cache_path=cache_p)
		return r
	# 2026-12-25 "Implement per-module subgraph verification cache and test duration ratchet": https://github.com/dmitry-ai/harness/issues/910
	# @used-by :meth:`SuiteRunner.__execute_suite_targets()`
	def __persist_suite_cache(self, base: Path, ordered: list[Path], run_targets: list[Path], idx_p: Path | None, cache_p: Path | None, comp_keys: dict[str, str]) -> None:
		can_write = self.__is_full_root_suite(base) and (not (base.parent / '.git').is_file()) and None is not cache_p
		if can_write and ModuleSubgraphCache.can_persist(cache_p):
			keys = comp_keys if comp_keys else ModuleSubgraphCache.partition_modules(base.parent, base, ordered, index_path=idx_p, cache_path=cache_p)[1]
			if keys:
				ModuleSubgraphCache.record_passed(cache_p, (p.stem for p in (ordered if self.__no_module_cache else run_targets)), keys)
	# @used-by :meth:`SuiteRunner.__execute_module_proc()`
	@staticmethod
	def __poll_module_proc(proc: subprocess.Popen, started: float, module_timeout: float, stop_event: threading.Event) -> tuple[bool, bool, int]:
		timed_out, cancelled = (False, False)
		while None is proc.poll():
			if stop_event.is_set():
				cancelled = True
				ProcessTree(proc).kill()
				break
			if (time.monotonic() - started) >= module_timeout:
				timed_out = True
				ProcessTree(proc).kill()
				break
			time.sleep(0.05)
		return (timed_out, cancelled, proc.wait(timeout=5))
	# 2026-12-25 "Implement per-module subgraph verification cache and test duration ratchet": https://github.com/dmitry-ai/harness/issues/910
	# @used-by :meth:`SuiteRunner.run()`
	def __resolve_storage_paths(self, base: Path) -> tuple[Path | None, Path | None, Path | None]:
		eff_t = self.__timings_file
		idx_p: Path | None = None
		cache_p: Path | None = None
		if 'tests' == base.name and (base.parent / 'scripts').is_dir():
			try:
				data_dir = project_paths(base.parent).data_dir
			except (OSError, ValueError):
				data_dir = None
			if None is not data_dir and data_dir.is_dir():
				eff_t = eff_t if None is not eff_t else (data_dir / 'test-timings.json')
				idx_p = TestImpactIndex.default_path(base.parent)
				cache_p = ModuleSubgraphCache.default_path(base.parent)
		return (eff_t, idx_p, cache_p)
	# @used-by :meth:`SuiteRunner.discover_modules()`
	# @used-by :meth:`SuiteRunner.run()`
	@staticmethod
	def __resolve_tests_dir(raw_dir: Path | str | None) -> Path:
		base = Path(raw_dir).resolve() if None is not raw_dir else (Path(__file__).resolve().parents[4] / 'tests').resolve()
		if not base.is_dir():
			raise FileNotFoundError(f'Test directory not found: {base}')
		sub_tests = base / 'tests'
		# 2026-12-25 "Implement Journal-mirrored numbered test bucket layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/934
		if sub_tests.is_dir() and (not TestLayoutSpecification.is_tests_root_dir(base)):
			base = sub_tests.resolve()
		return base
	# @used-by :meth:`SuiteRunner.__run_unittest_suite()`
	@staticmethod
	def __run_module_worker(mod_path: Path, top_dir: Path, *, failfast: bool, module_timeout: float, stop_event: threading.Event, active_lock: threading.Lock, active_procs: set[subprocess.Popen]) -> dict:
		rel = mod_path.relative_to(top_dir).as_posix()
		if stop_event.is_set():
			r = {'module': rel, 'status': 'cancelled', 'returncode': None, 'elapsed': 0.0, 'tests': 0, 'skipped': 0, 'output': ''}
		else:
			r = SuiteRunner.__execute_module_proc(mod_path, top_dir, rel, failfast=failfast, module_timeout=module_timeout, stop_event=stop_event, active_lock=active_lock, active_procs=active_procs)
		return r
	# @used-by :meth:`SuiteRunner.__execute_suite_targets()`
	@staticmethod
	def __run_unittest_suite(base: Path, ordered: list[Path], *, eff_workers: int, failfast: bool, module_timeout: float) -> list[dict]:
		stop_event, active_lock, active_procs, results, aborted = (threading.Event(), threading.Lock(), set(), [], False)
		executor = ThreadPoolExecutor(max_workers=eff_workers)
		try:
			pending = {executor.submit(SuiteRunner.__run_module_worker, mod, base, failfast=failfast, module_timeout=float(module_timeout), stop_event=stop_event, active_lock=active_lock, active_procs=active_procs): mod for mod in ordered}
			while pending and (not aborted):
				done, pending = wait(pending, return_when=FIRST_COMPLETED)
				for fut in done:
					res = fut.result()
					results.append(res)
					if failfast and res['status'] in ('failed', 'timeout'):
						aborted = True
						break
		finally:
			if aborted:
				stop_event.set()
				SuiteRunner.__terminate_active(active_lock, active_procs)
			executor.shutdown(wait=True, cancel_futures=aborted)
		return results
	# @used-by :meth:`SuiteRunner.__execute_suite_targets()`
	@staticmethod
	def __summarize_suite(base: Path, ordered: list[Path], results: list[dict], *, eff_workers: int, failfast: bool, module_timeout: float, elapsed: float) -> dict:
		passed = sum((1 for x in results if 'passed' == x['status']))
		failed = sum((1 for x in results if 'failed' == x['status']))
		timed_out = sum((1 for x in results if 'timeout' == x['status']))
		total_tests = sum((int(x['tests']) for x in results))
		skipped_tests = sum((int(x['skipped']) for x in results))
		ok = (0 == failed) and (0 == timed_out) and (passed == len(ordered)) and (0 < total_tests)
		# 2026-12-20 "Enable pytest-xdist worksteal runner by default with single-pass diff coverage": https://github.com/dmitry-ai/harness/issues/795
		mod_durs = {Path(x['module']).stem: float(x['elapsed']) for x in results if 'passed' == x['status']}
		return {'cancelled_modules': len(ordered) - passed - failed - timed_out, 'elapsed': elapsed, 'exit_code': 0 if ok else 1, 'failed_modules': failed, 'failfast': bool(failfast), 'module_durations': mod_durs, 'module_timeout': float(module_timeout), 'ok': ok, 'passed_modules': passed, 'results': results, 'runner': 'unittest', 'scheduled_order': [m.relative_to(base).as_posix() for m in ordered], 'skipped_tests': skipped_tests, 'tests_dir': base.as_posix(), 'timed_out_modules': timed_out, 'total_modules': len(ordered), 'total_tests': total_tests, 'workers': eff_workers}
	# @used-by :meth:`SuiteRunner.__run_unittest_suite()`
	@staticmethod
	def __terminate_active(active_lock: threading.Lock, active_procs: set[subprocess.Popen]) -> None:
		with active_lock:
			procs = list(active_procs)
		for proc in procs:
			ProcessTree(proc).kill()
	# @used-by :func:`agent_tools.suite_runner._default_workers()`
	# @used-by :meth:`SuiteRunner.__execute_suite_targets()`
	# @used-by :meth:`test_df_harness_s11_wave2b_perf_runner_cov.DfHarnessS11Wave2bPerfRunnerCovTests.test_runner_process_tree_watchdog_semaphore_and_pytest_modes()`
	@staticmethod
	def default_workers() -> int:
		return dfh_default_workers(8)
	# @used-by :func:`agent_tools.suite_runner.discover_test_modules()`
	# @used-by :meth:`Df.Harness.Perf.SuiteProfiler.SuiteProfiler.profile()`
	# @used-by :meth:`SuiteRunner.run()`
	# @used-by :meth:`test_code_classifier_python_spec.CodeClassifierPythonSpecTests.test_04_runners_bootstrap_diff_cov_and_xref_verifier_discover_numbered_buckets()`
	# @used-by :meth:`test_df_harness_s11_wave2b_perf_runner_cov.DfHarnessS11Wave2bPerfRunnerCovTests.test_runner_process_tree_watchdog_semaphore_and_pytest_modes()`
	# @used-by :meth:`test_w1b_live_browser_tier.W1bLiveBrowserTierTests.test_02_parallel_and_suite_runners_skip_live_on_root_and_mark_live_receipt_not_full_suite()`
	# @used-by :meth:`test_w1b_live_browser_tier.W1bLiveBrowserTierTests.test_03_repo_tests_live_modules_exist_and_are_excluded_from_tier1_discovery()`
	@staticmethod
	def discover_modules(tests_dir: Path | str | None=None, *, pattern: str='test_*.py', modules: list[str] | tuple[str, ...] | None=None, timings: dict[str, float] | None=None) -> tuple[Path, list[Path]]:
		base = SuiteRunner.__resolve_tests_dir(tests_dir)
		# 2026-12-25 "Implement Journal-mirrored numbered test bucket layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/934
		found = TestLayoutSpecification.discover_test_files(base, pattern=pattern)
		if modules:
			found = [m for m in found if TestLayoutSpecification.matches_module_filters(m, base, modules)]
		# 2026-12-20 "Enable pytest-xdist worksteal runner by default with single-pass diff coverage": https://github.com/dmitry-ai/harness/issues/795
		t_map = timings or {}
		return (base, sorted(found, key=lambda p: (-float(t_map.get(p.stem, -1.0)), -p.stat().st_size, p.relative_to(base).as_posix())))
	# @used-by :func:`agent_tools.suite_runner.format_text_report()`
	# @used-by :meth:`test_df_harness_s11_wave2b_perf_runner_cov.DfHarnessS11Wave2bPerfRunnerCovTests.test_runner_failfast_timeout_and_format_text()`
	# @used-by :meth:`test_wave3_xref_and_worktree_guard.Wave3XrefAndWorktreeGuardTests.test_03a_cli_run_tests_worktree_guard_and_verifier_env()`
	@staticmethod
	def format_text(report: dict) -> str:
		lines = [line for item in (report.get('results') or ()) for line in SuiteRunner.__format_item_lines(item, report['module_timeout'])]
		lines.extend(['-' * 70, f"Ran {report['total_tests']} tests in {report['elapsed']:.3f}s ({report['passed_modules']}/{report['total_modules']} modules, workers={report['workers']})", '', SuiteRunner.__format_status_line(report)])
		return '\n'.join(lines) + '\n'
