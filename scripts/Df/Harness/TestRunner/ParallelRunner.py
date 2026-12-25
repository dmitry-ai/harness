# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
# 2026-12-23 "Isolate live browser tests into tests/live tier with runner priority control": https://github.com/dmitry-ai/harness/issues/863
from Df.Harness.Tdd.NarrowPytestFlagSpecification import NarrowPytestFlagSpecification
# 2026-12-25 "Implement Journal-mirrored numbered test bucket layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/934
from Df.Harness.Tdd.TestLayoutSpecification import TestLayoutSpecification
from Df.Harness.TestRunner.ProcessTree import ProcessTree
from Df.Harness.TestRunner.PytestWorkstealRunner import PytestWorkstealRunner
from Df.Harness.TestRunner.WorkerSemaphore import WorkerSemaphore
from agent_tools.storage import replace_bytes
import json
import os
import re
import subprocess
import sys
import threading
import time
import uuid
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
class ParallelRunner:
	__RAN_RE = re.compile(r'(?m)^Ran\s+(\d+)\s+tests?\s+in\s+')
	# 2026-12-23 "Isolate live browser tests into tests/live tier with runner priority control": https://github.com/dmitry-ai/harness/issues/863
	# @used-by :func:`agent_tools.parallel_runner.run_parallel_tests()`
	# @used-by :meth:`Df.Harness.Git.LandBootstrapPolicy.LandBootstrapPolicy.__exec_tier()`
	# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.__run_tier1_subset()`
	# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.__run_tier2_live()`
	# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__run_preflight_cov()`
	# @used-by :meth:`Df.Harness.Tdd.TestDurationRatchet.TestDurationRatchet.__confirm_single_worker()`
	# @used-by :meth:`test_df_harness_s11_wave2b.DfHarnessS11Wave2bTests.test_perf_and_test_runner_classes()`
	# @used-by :meth:`test_df_harness_s11_wave2b_perf_runner_cov.DfHarnessS11Wave2bPerfRunnerCovTests.test_runner_failfast_timeout_and_format_text()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tail_cov.DfHarnessS11Wave2bTailCovTests.test_perf_ag_timesheet_and_parallel_runner_timeout()`
	# @used-by :meth:`test_opencode_turn_scanner_and_runner_env.OpenCodeTurnScannerAndRunnerEnvTests.test_03_test_runners_strip_opencode_and_xdg_host_env_vars_in_workers()`
	# @used-by :meth:`test_suite_timeout_and_impact_guard.SuiteTimeoutAndImpactGuardTests.test_01_compute_suite_timeout_and_graceful_failfast_drain()`
	# @used-by :meth:`test_suite_timeout_and_impact_guard.SuiteTimeoutAndImpactGuardTests.test_04_batch_lander_and_land_suite_runner_forward_record_impact_and_suite_timeout()`
	# @used-by :meth:`test_tdd_receipts_and_command_consumers.TestTddReceiptsAndCommandConsumers.test_runners_and_diff_coverage_receipt_isolation()`
	# @used-by :meth:`test_w1b_live_browser_tier.W1bLiveBrowserTierTests.test_02_parallel_and_suite_runners_skip_live_on_root_and_mark_live_receipt_not_full_suite()`
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_05_parallel_and_suite_runners_guard_save_timings_map_for_partial_node_targets()`
	# @used-by :meth:`test_w3_selective_land_runner.W3SelectiveLandRunnerTests.test_04_land_suite_runner_selective_anchor_recording_and_live_tier_execution()`
	# @used-by :meth:`test_wave2_pytest_xdist_and_single_pass_cov.Wave2PytestXdistAndSinglePassCovTests.test_02_pytest_runner_parses_durations_failed_module_and_persists_timings_file()`
	def __init__(self, tests_dir: Path | str, *, workers: int | None=None, pattern: str='test_*.py', modules: list[str] | tuple[str, ...] | None=None, failfast: bool=True, buffer_output: bool=True, module_timeout: float=300.0, timings_file: Path | None=None, runner: str='auto', env_extra: dict[str, str] | None=None, slot_budget_fn=None, emit_receipt: bool=True, low_priority: bool=True, suite_timeout: float | None=None) -> None:
		self.__tests_dir = tests_dir
		self.__workers = workers
		self.__pattern = pattern
		self.__modules = modules
		self.__failfast = failfast
		self.__buffer_output = buffer_output
		self.__module_timeout = module_timeout
		self.__timings_file = timings_file
		self.__runner = runner
		self.__env_extra = env_extra
		self.__slot_budget_fn = slot_budget_fn
		self.__emit_receipt = bool(emit_receipt)
		self.__low_priority = bool(low_priority)
		# 2026-12-24 "Fix full-anchor 900s timeout ceiling and cold-subprocess bottleneck in worktree-land": https://github.com/dmitry-ai/harness/issues/897
		self.__suite_timeout = suite_timeout
	# @used-by :func:`agent_tools.parallel_runner.run_parallel_tests()`
	# @used-by :meth:`Df.Harness.Git.LandBootstrapPolicy.LandBootstrapPolicy.__exec_tier()`
	# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.__run_tier1_subset()`
	# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.__run_tier2_live()`
	# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__run_preflight_cov()`
	# @used-by :meth:`Df.Harness.Tdd.TestDurationRatchet.TestDurationRatchet.__confirm_single_worker()`
	# @used-by :meth:`test_df_harness_s11_wave2b.DfHarnessS11Wave2bTests.test_perf_and_test_runner_classes()`
	# @used-by :meth:`test_df_harness_s11_wave2b_perf_runner_cov.DfHarnessS11Wave2bPerfRunnerCovTests.test_runner_failfast_timeout_and_format_text()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tail_cov.DfHarnessS11Wave2bTailCovTests.test_perf_ag_timesheet_and_parallel_runner_timeout()`
	# @used-by :meth:`test_opencode_turn_scanner_and_runner_env.OpenCodeTurnScannerAndRunnerEnvTests.test_03_test_runners_strip_opencode_and_xdg_host_env_vars_in_workers()`
	# @used-by :meth:`test_tdd_receipts_and_command_consumers.TestTddReceiptsAndCommandConsumers.test_runners_and_diff_coverage_receipt_isolation()`
	# @used-by :meth:`test_w1b_live_browser_tier.W1bLiveBrowserTierTests.test_02_parallel_and_suite_runners_skip_live_on_root_and_mark_live_receipt_not_full_suite()`
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_05_parallel_and_suite_runners_guard_save_timings_map_for_partial_node_targets()`
	# @used-by :meth:`test_w3_selective_land_runner.W3SelectiveLandRunnerTests.test_08_f1_to_f4_live_cache_rebase_hit_staged_promotion_anchor_live_cov_and_fixture_fail_closed()`
	# @used-by :meth:`test_wave2_pytest_xdist_and_single_pass_cov.Wave2PytestXdistAndSinglePassCovTests.test_02_pytest_runner_parses_durations_failed_module_and_persists_timings_file()`
	def run(self) -> dict:
		root = Path(self.__tests_dir).resolve()
		# 2026-12-20 "Enable pytest-xdist worksteal runner by default with single-pass diff coverage": https://github.com/dmitry-ai/harness/issues/795
		mod_list = ParallelRunner.discover_modules(root, pattern=self.__pattern, modules=self.__modules, timings=ParallelRunner.load_timings(self.__timings_file))
		if not mod_list:
			raise ValueError(f'No test modules matched {self.__pattern!r} in {root}')
		req_workers = max(1, int(self.__workers)) if None is not self.__workers else ParallelRunner.default_worker_count(len(mod_list))
		started = time.monotonic()
		budget_fn = self.__slot_budget_fn if None is not self.__slot_budget_fn else WorkerSemaphore.slot_budget
		with budget_fn(req_workers) as lease:
			eff_workers = min(max(1, int(lease['granted'])), len(mod_list))
			summary = self.__execute_selected_runner(root, mod_list, eff_workers, started)
		# 2026-12-07 "Add PytestReceiptPlugin, TDD/worktree receipts, and migrate remaining consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
		if self.__emit_receipt:
			ParallelRunner.__emit_test_receipt(root, summary, modules=self.__modules, pattern=self.__pattern)
		return summary
	# 2026-12-20 "Enable pytest-xdist worksteal runner by default with single-pass diff coverage": https://github.com/dmitry-ai/harness/issues/795
	# 2026-12-23 "Isolate live browser tests into tests/live tier with runner priority control": https://github.com/dmitry-ai/harness/issues/863
	# @used-by :meth:`ParallelRunner.run()`
	def __execute_selected_runner(self, root: Path, mod_list: list[Path], eff_workers: int, started: float) -> dict:
		if 'pytest' == PytestWorkstealRunner.resolve_runner_mode(self.__runner):
			# 2026-12-24 "Fix full-anchor 900s timeout ceiling and cold-subprocess bottleneck in worktree-land": https://github.com/dmitry-ai/harness/issues/897
			summary = PytestWorkstealRunner.run_for_parallel(root, mod_list, workers=eff_workers, failfast=self.__failfast, module_timeout=self.__module_timeout, env_extra=self.__env_extra, low_priority=self.__low_priority, suite_timeout=self.__suite_timeout)
		else:
			results = ParallelRunner.__run_unittest_modules(root, mod_list, eff_workers=eff_workers, failfast=self.__failfast, buffer_output=self.__buffer_output, module_timeout=self.__module_timeout, env_extra=self.__env_extra)
			summary = ParallelRunner.__summarize_results(results, total_modules=len(mod_list), workers=eff_workers, elapsed=time.monotonic() - started)
		# 2026-12-23 "Implement PEP 669 dynamic test impact recording and atomic index persistence": https://github.com/dmitry-ai/harness/issues/864
		if summary['ok'] and (not ParallelRunner.has_partial_node_targets(self.__modules)):
			ParallelRunner.save_timings_map(self.__timings_file, summary.get('module_durations') or {})
		return summary
	# @used-by :meth:`ParallelRunner.__spawn_and_wait_module()`
	@staticmethod
	def __build_worker_cmd(module: Path, *, failfast: bool, buffer_output: bool) -> list[str]:
		cmd = [sys.executable, '-m', 'unittest']
		if failfast:
			cmd.append('-f')
		if buffer_output:
			cmd.append('-b')
		cmd.append(module.stem)
		return cmd
	# @used-by :meth:`ParallelRunner.__read_proc_output()`
	@staticmethod
	def __close_proc_pipes(proc: subprocess.Popen) -> None:
		for stream in (proc.stdout, proc.stderr):
			if None is not stream:
				try:
					stream.close()
				except OSError:
					pass
	# 2026-12-07 "Add PytestReceiptPlugin, TDD/worktree receipts, and migrate remaining consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
	# 2026-12-23 "Isolate live browser tests into tests/live tier with runner priority control": https://github.com/dmitry-ai/harness/issues/863
	# @used-by :meth:`ParallelRunner.run()`
	# @uses :meth:`Df.Harness.Tdd.NarrowPytestFlagSpecification.NarrowPytestFlagSpecification.has_narrowing_subdir()`
	@staticmethod
	def __emit_test_receipt(root: Path, summary: dict, *, modules: list[str] | tuple[str, ...] | None, pattern: str) -> None:
		# 2026-12-25 "Implement Journal-mirrored numbered test bucket layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/934
		scope = TestLayoutSpecification.resolve_repo_root(root)
		narrow = bool(modules) or ('*' not in pattern and '?' not in pattern) or NarrowPytestFlagSpecification.has_narrowing_subdir((str(root),))
		run_id = str(os.environ.get('HARNESS_RECEIPT_RUN_ID') or '').strip() or uuid.uuid4().hex
		ok = bool(summary.get('ok'))
		ExecutionReceiptRepository.record('test_run', {'runner': str(summary.get('runner') or 'unittest'), 'scope_root': str(scope), 'is_full_suite': not narrow, 'exit_code': int(summary.get('exit_code', 1)), 'passed': int(summary.get('total_tests') or 0) if ok else 0, 'failed': 0 if ok else 1, 'skipped': 0, 'targets': [str(root)], 'run_id': run_id, 'elapsed': float(summary.get('duration_seconds') or 0.0)}, target_path=scope, from_runner=True)
	# @used-by :meth:`ParallelRunner.__spawn_and_wait_module()`
	@staticmethod
	def __parse_ran_count(output: str) -> int:
		m = ParallelRunner.__RAN_RE.search(output or '')
		return int(m.group(1)) if m else 0
	# @used-by :meth:`ParallelRunner.__spawn_and_wait_module()`
	@staticmethod
	def __poll_proc(proc: subprocess.Popen, deadline: float, stop_event: threading.Event) -> tuple[bool, bool]:
		timed_out, aborted = (False, False)
		while None is proc.poll():
			if stop_event.is_set():
				aborted = True
				ProcessTree(proc).kill()
				break
			if time.monotonic() >= deadline:
				timed_out = True
				ProcessTree(proc).kill()
				break
			time.sleep(0.05)
		return (timed_out, aborted)
	# @used-by :meth:`ParallelRunner.__spawn_and_wait_module()`
	@staticmethod
	def __read_proc_output(proc: subprocess.Popen) -> str:
		try:
			out, err = proc.communicate(timeout=2.0)
		except (OSError, subprocess.TimeoutExpired):
			ProcessTree(proc).kill()
			ParallelRunner.__close_proc_pipes(proc)
			out, err = ('', '')
		return '\n'.join((p for p in (out, err) if p))
	# @used-by :meth:`ParallelRunner.__run_unittest_modules()`
	@staticmethod
	def __run_single_module(module: Path, tests_dir: Path, *, failfast: bool, buffer_output: bool, timeout: float, stop_event: threading.Event, active_procs: set, active_lock: threading.Lock, env_extra: dict[str, str] | None=None) -> dict:
		if stop_event.is_set():
			r = {'module': module.stem, 'ok': False, 'returncode': -1, 'timed_out': False, 'aborted': True, 'tests': 0, 'duration': 0.0, 'output': ''}
		else:
			r = ParallelRunner.__spawn_and_wait_module(module, tests_dir, failfast=failfast, buffer_output=buffer_output, timeout=timeout, stop_event=stop_event, active_procs=active_procs, active_lock=active_lock, env_extra=env_extra)
		return r
	# @used-by :meth:`ParallelRunner.__execute_selected_runner()`
	@staticmethod
	def __run_unittest_modules(root: Path, mod_list: list[Path], *, eff_workers: int, failfast: bool, buffer_output: bool, module_timeout: float, env_extra: dict[str, str] | None) -> list[dict]:
		stop_event, active_procs, active_lock, results = (threading.Event(), set(), threading.Lock(), [])
		pool = ThreadPoolExecutor(max_workers=eff_workers)
		try:
			futs = {pool.submit(ParallelRunner.__run_single_module, mod, root, failfast=failfast, buffer_output=buffer_output, timeout=module_timeout, stop_event=stop_event, active_procs=active_procs, active_lock=active_lock, env_extra=env_extra): mod for mod in mod_list}
			for fut in as_completed(futs):
				res = fut.result()
				results.append(res)
				if failfast and (not res['ok']) and (not res['aborted']):
					ParallelRunner.__stop_siblings(stop_event, active_procs, active_lock)
					break
		finally:
			pool.shutdown(wait=True, cancel_futures=True)
		return results
	# @used-by :meth:`ParallelRunner.__run_single_module()`
	@staticmethod
	def __spawn_and_wait_module(module: Path, tests_dir: Path, *, failfast: bool, buffer_output: bool, timeout: float, stop_event: threading.Event, active_procs: set, active_lock: threading.Lock, env_extra: dict[str, str] | None) -> dict:
		started = time.monotonic()
		cmd = ParallelRunner.__build_worker_cmd(module, failfast=failfast, buffer_output=buffer_output)
		# 2026-12-12 "Harden live OpenCode self-hosting latency and worker isolation": https://github.com/dmitry-ai/harness/issues/695
		# 2026-12-25 "Implement Journal-mirrored numbered test bucket layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/934
		pp = TestLayoutSpecification.unittest_pythonpath(tests_dir, str((env_extra or {}).get('PYTHONPATH') or os.environ.get('PYTHONPATH') or ''))
		env = {'HARNESS_TEST_NO_FSYNC': '1', **PytestWorkstealRunner.strip_host_env(os.environ), 'HARNESS_TEST_IN_WORKER': '1', 'PYTHONUTF8': '1', 'PYTHONDONTWRITEBYTECODE': '1', 'GIT_OPTIONAL_LOCKS': '0', **(env_extra or {}), 'PYTHONPATH': pp}
		proc = subprocess.Popen(cmd, cwd=str(module.parent), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding='utf-8', errors='replace', env=env, **ProcessTree.POPEN_TREE_KWARGS)
		with active_lock:
			active_procs.add(proc)
		try:
			timed_out, aborted = ParallelRunner.__poll_proc(proc, started + max(0.1, float(timeout)), stop_event)
			output = ParallelRunner.__read_proc_output(proc)
			rc = proc.returncode if None is not proc.returncode else -1
		finally:
			with active_lock:
				active_procs.discard(proc)
		return {'module': module.stem, 'ok': (0 == rc) and (not timed_out) and (not aborted), 'returncode': rc, 'timed_out': timed_out, 'aborted': aborted, 'tests': ParallelRunner.__parse_ran_count(output), 'duration': round(time.monotonic() - started, 3), 'output': output}
	# @used-by :meth:`ParallelRunner.__run_unittest_modules()`
	@staticmethod
	def __stop_siblings(stop_event: threading.Event, active_procs: set, active_lock: threading.Lock) -> None:
		stop_event.set()
		with active_lock:
			procs = list(active_procs)
		for proc in procs:
			ProcessTree(proc).kill()
	# @used-by :meth:`ParallelRunner.__execute_selected_runner()`
	@staticmethod
	def __summarize_results(results: list[dict], *, total_modules: int, workers: int, elapsed: float) -> dict:
		# 2026-12-20 "Enable pytest-xdist worksteal runner by default with single-pass diff coverage": https://github.com/dmitry-ai/harness/issues/795
		mod_durs = {it['module']: float(it['duration']) for it in results if it.get('ok')}
		total_tests = sum((int(item['tests']) for item in results))
		first_fail = next((item for item in results if (not item['ok']) and (not item['aborted'])), None)
		ok = (None is first_fail) and (len(mod_durs) == total_modules)
		slowest = sorted(({'module': it['module'], 'duration': it['duration'], 'tests': it['tests']} for it in results if not it['aborted']), key=lambda x: -x['duration'])[:10]
		status_line = f'Ran {total_tests} tests in {elapsed:.3f}s\n' + ('OK' if ok else 'FAILED')
		return {'ok': ok, 'valid': ok, 'exit_code': 0 if ok else 1, 'runner': 'unittest', 'workers': workers, 'total_modules': total_modules, 'passed_modules': len(mod_durs), 'total_tests': total_tests, 'duration_seconds': round(elapsed, 3), 'failed_module': first_fail['module'] if first_fail else None, 'timed_out': bool(first_fail and first_fail['timed_out']), 'failure_output': (first_fail['output'][-4000:] if first_fail else ''), 'module_durations': mod_durs, 'slowest_modules': slowest, 'summary': status_line}
	# @used-by :func:`agent_tools.parallel_runner.default_worker_count()`
	# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.__evaluate_ratchet_breach()`
	# @used-by :meth:`ParallelRunner.run()`
	# @used-by :meth:`test_df_harness_s11_wave2b_perf_runner_cov.DfHarnessS11Wave2bPerfRunnerCovTests.test_runner_process_tree_watchdog_semaphore_and_pytest_modes()`
	@staticmethod
	def default_worker_count(module_count: int) -> int:
		# 2026-12-20 "Enable pytest-xdist worksteal runner by default with single-pass diff coverage": https://github.com/dmitry-ai/harness/issues/795
		return max(1, min(max(1, int(module_count)), WorkerSemaphore.default_max_slots()))
	# @used-by :func:`agent_tools.parallel_runner.discover_test_modules()`
	# @used-by :meth:`ParallelRunner.run()`
	# @used-by :meth:`test_code_classifier_python_spec.CodeClassifierPythonSpecTests.test_04_runners_bootstrap_diff_cov_and_xref_verifier_discover_numbered_buckets()`
	# @used-by :meth:`test_w1b_live_browser_tier.W1bLiveBrowserTierTests.test_02_parallel_and_suite_runners_skip_live_on_root_and_mark_live_receipt_not_full_suite()`
	# @used-by :meth:`test_w1b_live_browser_tier.W1bLiveBrowserTierTests.test_03_repo_tests_live_modules_exist_and_are_excluded_from_tier1_discovery()`
	@staticmethod
	def discover_modules(tests_dir: Path | str, *, pattern: str='test_*.py', modules: list[str] | tuple[str, ...] | None=None, timings: dict[str, float] | None=None) -> list[Path]:
		root = Path(tests_dir).resolve()
		if not root.is_dir():
			raise FileNotFoundError(f'Tests directory not found: {root}')
		# 2026-12-25 "Implement Journal-mirrored numbered test bucket layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/934
		found = TestLayoutSpecification.discover_test_files(root, pattern=pattern)
		if modules:
			found = [p for p in found if TestLayoutSpecification.matches_module_filters(p, root, modules)]
		t_map = timings or {}
		# @used-by :meth:`ParallelRunner.discover_modules()`
		def _sort_key(path: Path) -> tuple[float, int, str]:
			try:
				size = path.stat().st_size
			except OSError:
				size = 0
			return (-float(t_map.get(path.stem, -1.0)), -size, path.stem)
		return sorted(found, key=_sort_key)
	# 2026-12-23 "Implement PEP 669 dynamic test impact recording and atomic index persistence": https://github.com/dmitry-ai/harness/issues/864
	# @used-by :meth:`Df.Harness.TestRunner.SuiteRunner.SuiteRunner.__can_save_timings()`
	# @used-by :meth:`ParallelRunner.__execute_selected_runner()`
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_05_parallel_and_suite_runners_guard_save_timings_map_for_partial_node_targets()`
	@staticmethod
	def has_partial_node_targets(modules: list[str] | tuple[str, ...] | None) -> bool:
		return any(('::' in str(m) for m in (modules or ())))
	# 2026-12-20 "Enable pytest-xdist worksteal runner by default with single-pass diff coverage": https://github.com/dmitry-ai/harness/issues/795
	# @used-by :func:`test_test_impact_index_isolation_and_packing._assert_f8_f9_cache_guards()`
	# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.run_suite()`
	# @used-by :meth:`Df.Harness.TestRunner.SuiteRunner.SuiteRunner.run()`
	# @used-by :meth:`ParallelRunner.run()`
	# @used-by :meth:`ParallelRunner.save_timings_map()`
	# @used-by :meth:`test_test_impact_index_isolation_and_packing.TestImpactIndexIsolationAndPackingTests.test_06_test_duration_ratchet_enforces_budgets_confirms_single_worker_and_honors_ratchet_ok()`
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_05_parallel_and_suite_runners_guard_save_timings_map_for_partial_node_targets()`
	@staticmethod
	def load_timings(cache_path: Path | None) -> dict[str, float]:
		r: dict[str, float] = {}
		if None is not cache_path and cache_path.is_file():
			try:
				raw = json.loads(cache_path.read_text(encoding='utf-8'))
				if isinstance(raw, dict):
					r = {str(k): float(v) for k, v in raw.items() if isinstance(v, (int, float))}
			except (OSError, ValueError):
				r = {}
		return r
	# 2026-12-20 "Enable pytest-xdist worksteal runner by default with single-pass diff coverage": https://github.com/dmitry-ai/harness/issues/795
	# 2026-12-23 "Implement PEP 669 dynamic test impact recording and atomic index persistence": https://github.com/dmitry-ai/harness/issues/864
	# 2026-12-25 "Implement per-module subgraph verification cache and test duration ratchet": https://github.com/dmitry-ai/harness/issues/910
	# @used-by :func:`test_test_impact_index_isolation_and_packing._assert_f8_f9_cache_guards()`
	# @used-by :meth:`Df.Harness.Tdd.TestDurationRatchet.TestDurationRatchet.__ratify_clean_timings()`
	# @used-by :meth:`Df.Harness.TestRunner.SuiteRunner.SuiteRunner.__execute_suite_targets()`
	# @used-by :meth:`ParallelRunner.__execute_selected_runner()`
	# @used-by :meth:`test_test_impact_index_isolation_and_packing.TestImpactIndexIsolationAndPackingTests.test_06_test_duration_ratchet_enforces_budgets_confirms_single_worker_and_honors_ratchet_ok()`
	# @used-by :meth:`test_w2_impact_recorder_and_index.W2ImpactRecorderAndIndexTests.test_05_parallel_and_suite_runners_guard_save_timings_map_for_partial_node_targets()`
	@staticmethod
	def save_timings_map(cache_path: Path | None, durations: dict[str, float], *, partial_modules: set[str] | None=None, allow_increase: bool=False, allow_increase_keys: set[str] | frozenset[str] | None=None) -> None:
		if None is not cache_path and durations:
			existing = ParallelRunner.load_timings(cache_path)
			skip, up_keys = (partial_modules or set(), allow_increase_keys or frozenset())
			for mod, dur in durations.items():
				key, val = (str(mod), float(dur))
				if '::' not in key and key not in skip:
					existing[key] = val if (allow_increase or key in up_keys or key not in existing) else min(float(existing[key]), val)
			try:
				replace_bytes(cache_path, (json.dumps(existing, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode('utf-8'))
			except OSError:
				pass
