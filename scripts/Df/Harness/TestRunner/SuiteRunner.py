# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from pathlib import Path
from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
from Df.Harness.Receipt.PerTestDurationPlugin import PerTestDurationPlugin
# 2026-12-23 "Isolate live browser tests into tests/live tier with runner priority control": https://github.com/dmitry-ai/harness/issues/863
from Df.Harness.Tdd.NarrowPytestFlagSpecification import NarrowPytestFlagSpecification
# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
from Df.Harness.Tdd.PerTestDurationGate import PerTestDurationGate
# 2026-12-25 "Implement Journal-mirrored numbered test bucket layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/934
from Df.Harness.Tdd.TestLayoutSpecification import TestLayoutSpecification
from Df.Harness.TestRunner.ProcessTree import ProcessTree
from Df.Harness.TestRunner.PytestWorkstealRunner import PytestWorkstealRunner
# 2026-12-26 "Enforce zero-pytest duration shards for unittest and fix conftest path order": https://github.com/dmitry-ai/harness/issues/957
from Df.Harness.TestRunner.UnittestDurationRunner import UnittestDurationRunner
from Df.Harness.TestRunner.WorkerSemaphore import WorkerSemaphore
from Df.Harness.lib.cli import dfh_default_workers
# 2026-12-29
# "Enforce fail-closed host worker admission and barriered duration confirmation":
# https://github.com/dmitry-ai/harness/issues/1259
import contextlib
import os
import re
import subprocess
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
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# 2026-12-27
	# "Run duration-gated PytestWorkstealRunner workers at normal priority":
	# https://github.com/dmitry-ai/harness/issues/1127
	# @used-by :func:`agent_tools.suite_runner.run_test_suite()`
	# @used-by tests/121–140/135.py::T135::t5
	# @used-by tests/1–20/5.py::T5::t12
	# @used-by tests/1–20/5.py::T5::t5
	# @used-by tests/1–20/5.py::T5::t8
	def __init__(self, tests_dir: Path | str | None=None, *, workers: int | None=None, module_timeout: float=300.0, failfast: bool=True, pattern: str=TestLayoutSpecification.DEFAULT_PATTERN, modules: list[str] | tuple[str, ...] | None=None, runner: str='auto', slot_budget_fn=None, timings_file: Path | None=None, low_priority: bool=False, suite_timeout: float | None=None, no_module_cache: bool=False) -> None:
		self.__tests_dir = tests_dir
		self.__workers = workers
		self.__module_timeout = module_timeout
		self.__failfast = failfast
		self.__pattern = pattern
		self.__modules = modules
		self.__runner = runner
		self.__slot_budget_fn = slot_budget_fn
		self.__low_priority = bool(low_priority)
		# 2026-12-24 "Forward --suite-timeout through run-tests CLI and SuiteRunner": https://github.com/dmitry-ai/harness/issues/907
		self.__suite_timeout = suite_timeout
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# 2026-12-29
	# "Enforce fail-closed host worker admission and barriered duration confirmation":
	# https://github.com/dmitry-ai/harness/issues/1259
	# @used-by :meth:`SuiteRunner.run()`
	def __execute_suite_targets(self, base: Path, ordered: list[Path], started: float) -> dict:
		req_w = min(max(1, int(self.__workers)) if None is not self.__workers else SuiteRunner.default_workers(), len(ordered))
		budget_fn = self.__slot_budget_fn if None is not self.__slot_budget_fn else WorkerSemaphore.slot_budget
		suite_ctx = WorkerSemaphore.full_suite_slot() if None is self.__slot_budget_fn and (not self.__modules) else contextlib.nullcontext()
		with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as dur_td:
			dur_dir, dur_env = (Path(dur_td), {PerTestDurationPlugin.SHARDS_DIR_ENV: dur_td})
			try:
				with suite_ctx:
					with budget_fn(req_w) as lease:
						granted = int(lease.get('granted') or 0)
						if 0 >= granted:
							raise TimeoutError('Worker slot semaphore granted 0 slots')
						r = self.__run_selected_suite(base, ordered, min(granted, len(ordered)), {'dur_env': dur_env, 'started': started})
					if r['ok']:
						r = SuiteRunner.__apply_duration_gate(base, dur_dir, r)
			except TimeoutError as exc:
				r = SuiteRunner.__slot_timeout_report(base, ordered, str(exc), {'elapsed': round(time.monotonic() - started, 3), 'failfast': self.__failfast, 'module_timeout': self.__module_timeout, 'runner': self.__runner})
		r['total_modules'] = len(ordered)
		return r
	# 2026-12-29
	# "Enforce fail-closed host worker admission and barriered duration confirmation":
	# https://github.com/dmitry-ai/harness/issues/1259
	# @used-by :meth:`SuiteRunner.__execute_suite_targets()`
	def __run_selected_suite(self, base: Path, ordered: list[Path], eff_w: int, ctx: dict) -> dict:
		dur_env, started = (ctx['dur_env'], float(ctx['started']))
		if 'pytest' == PytestWorkstealRunner.resolve_runner_mode(self.__runner):
			r = PytestWorkstealRunner.run_for_suite(base, ordered, workers=eff_w, failfast=self.__failfast, module_timeout=self.__module_timeout, env_extra=dur_env, low_priority=self.__low_priority, suite_timeout=self.__suite_timeout)
		else:
			results = SuiteRunner.__run_unittest_suite(base, ordered, eff_workers=eff_w, failfast=self.__failfast, module_timeout=self.__module_timeout, env_extra=dur_env)
			r = SuiteRunner.__summarize_suite(base, ordered, results, eff_workers=eff_w, failfast=self.__failfast, module_timeout=self.__module_timeout, elapsed=round(time.monotonic() - started, 3))
		return r
	# @used-by :func:`agent_tools.suite_runner.run_test_suite()`
	# @used-by tests/121–140/135.py::T135::t5
	# @used-by tests/1–20/5.py::T5::t12
	# @used-by tests/1–20/5.py::T5::t5
	# @used-by tests/1–20/5.py::T5::t8
	def run(self) -> dict:
		base_probe = SuiteRunner.__resolve_tests_dir(self.__tests_dir)
		# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
		base, ordered = SuiteRunner.discover_modules(base_probe, pattern=self.__pattern, modules=self.__modules)
		if not ordered:
			raise ValueError(f'No test modules matched pattern {self.__pattern!r} in {base}')
		started = time.monotonic()
		r = self.__execute_suite_targets(base, ordered, started)
		# 2026-12-07 "Add PytestReceiptPlugin, TDD/worktree receipts, and migrate remaining consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
		SuiteRunner.__emit_receipt(base, r, modules=self.__modules, pattern=self.__pattern)
		return r
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by :meth:`SuiteRunner.__execute_suite_targets()`
	@staticmethod
	def __apply_duration_gate(base: Path, dur_dir: Path, report: dict) -> dict:
		ok, viol, tel = PerTestDurationGate.evaluate(TestLayoutSpecification.resolve_repo_root(base), base, dur_dir, total_tests=int(report.get('total_tests') or 0))
		out = {**report, **tel}
		if not ok:
			msg = '\n'.join(viol)
			out.update({'error': '; '.join(viol), 'exit_code': 1, 'failed_modules': max(1, len(viol)), 'failure_stage': 'duration_ratchet', 'ok': False, 'passed_modules': 0, 'ratchet_violations': viol, 'results': [*list(out.get('results') or ()), {'elapsed': float(out.get('elapsed') or 0.0), 'module': 'duration_gate', 'output': msg, 'returncode': 1, 'skipped': 0, 'status': 'failed', 'tests': int(out.get('total_tests') or 0)}]})
		return out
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
	# 2026-12-26 "Enforce zero-pytest duration shards for unittest and fix conftest path order": https://github.com/dmitry-ai/harness/issues/957
	# @used-by :meth:`SuiteRunner.__run_module_worker()`
	@staticmethod
	def __execute_module_proc(mod_path: Path, top_dir: Path, rel: str, *, failfast: bool, module_timeout: float, stop_event: threading.Event, active_lock: threading.Lock, active_procs: set[subprocess.Popen], env_extra: dict[str, str] | None=None) -> dict:
		# 2026-12-25 "Implement Journal-mirrored numbered test bucket layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/934
		cmd = UnittestDurationRunner.build_worker_cmd(mod_path, top_dir, failfast=failfast, buffer_output=True)
		pp = UnittestDurationRunner.worker_pythonpath(top_dir, str((env_extra or {}).get('PYTHONPATH') or os.environ.get('PYTHONPATH') or ''))
		started = time.monotonic()
		with tempfile.TemporaryFile() as out_file:
			# 2026-12-12 "Harden live OpenCode self-hosting latency and worker isolation": https://github.com/dmitry-ai/harness/issues/695
			proc = subprocess.Popen(cmd, cwd=str(mod_path.parent), stdin=subprocess.DEVNULL, stdout=out_file, stderr=subprocess.STDOUT, env={'HARNESS_TEST_NO_FSYNC': '1', **PytestWorkstealRunner.strip_host_env(os.environ), 'HARNESS_TEST_IN_WORKER': '1', **(env_extra or {}), 'PYTHONPATH': pp}, **ProcessTree.POPEN_TREE_KWARGS)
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
	# @used-by :meth:`SuiteRunner.__execute_module_proc()`
	@staticmethod
	def __parse_unittest_counts(text: str) -> tuple[int, int]:
		ran = sum((int(m.group(1)) for m in SuiteRunner.__RAN_RE.finditer(text or '')))
		skipped = sum((int(m.group(1)) for m in SuiteRunner.__SKIPPED_RE.finditer(text or '')))
		return (ran, skipped)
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
	# 2026-12-26 "Enforce zero-pytest duration shards for unittest and fix conftest path order": https://github.com/dmitry-ai/harness/issues/957
	# @used-by :meth:`SuiteRunner.__run_unittest_suite()`
	@staticmethod
	def __run_module_worker(mod_path: Path, top_dir: Path, *, failfast: bool, module_timeout: float, stop_event: threading.Event, active_lock: threading.Lock, active_procs: set[subprocess.Popen], env_extra: dict[str, str] | None=None) -> dict:
		rel = mod_path.relative_to(top_dir).as_posix()
		if stop_event.is_set():
			r = {'module': rel, 'status': 'cancelled', 'returncode': None, 'elapsed': 0.0, 'tests': 0, 'skipped': 0, 'output': ''}
		else:
			r = SuiteRunner.__execute_module_proc(mod_path, top_dir, rel, failfast=failfast, module_timeout=module_timeout, stop_event=stop_event, active_lock=active_lock, active_procs=active_procs, env_extra=env_extra)
		return r
	# 2026-12-26 "Enforce zero-pytest duration shards for unittest and fix conftest path order": https://github.com/dmitry-ai/harness/issues/957
	# @used-by :meth:`SuiteRunner.__run_selected_suite()`
	@staticmethod
	def __run_unittest_suite(base: Path, ordered: list[Path], *, eff_workers: int, failfast: bool, module_timeout: float, env_extra: dict[str, str] | None=None) -> list[dict]:
		stop_event, active_lock, active_procs, results, aborted = (threading.Event(), threading.Lock(), set(), [], False)
		executor = ThreadPoolExecutor(max_workers=eff_workers)
		try:
			pending = {executor.submit(SuiteRunner.__run_module_worker, mod, base, failfast=failfast, module_timeout=float(module_timeout), stop_event=stop_event, active_lock=active_lock, active_procs=active_procs, env_extra=env_extra): mod for mod in ordered}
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
	# 2026-12-29
	# "Enforce fail-closed host worker admission and barriered duration confirmation":
	# https://github.com/dmitry-ai/harness/issues/1259
	# @used-by :meth:`SuiteRunner.__execute_suite_targets()`
	@staticmethod
	def __slot_timeout_report(base: Path, ordered: list[Path], err: str, cfg: dict) -> dict:
		return {'cancelled_modules': len(ordered), 'elapsed': float(cfg['elapsed']), 'error': err, 'exit_code': 1, 'failed_modules': 0, 'failfast': bool(cfg['failfast']), 'failure_stage': 'worker_slot_timeout', 'module_durations': {}, 'module_timeout': float(cfg['module_timeout']), 'ok': False, 'passed_modules': 0, 'results': [], 'runner': PytestWorkstealRunner.resolve_runner_mode(str(cfg['runner'])), 'scheduled_order': [m.relative_to(base).as_posix() for m in ordered], 'skipped_tests': 0, 'tests_dir': base.as_posix(), 'timed_out': True, 'timed_out_modules': 1, 'total_modules': len(ordered), 'total_tests': 0, 'workers': 0}
	# @used-by :meth:`SuiteRunner.__run_selected_suite()`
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
	@staticmethod
	def default_workers() -> int:
		return dfh_default_workers(8)
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by :func:`agent_tools.suite_runner.discover_test_modules()`
	# @used-by :meth:`Df.Harness.Perf.SuiteProfiler.SuiteProfiler.profile()`
	# @used-by :meth:`SuiteRunner.run()`
	@staticmethod
	def discover_modules(tests_dir: Path | str | None=None, *, pattern: str=TestLayoutSpecification.DEFAULT_PATTERN, modules: list[str] | tuple[str, ...] | None=None, timings: dict[str, float] | None=None) -> tuple[Path, list[Path]]:
		base = SuiteRunner.__resolve_tests_dir(tests_dir)
		# 2026-12-25 "Implement Journal-mirrored numbered test bucket layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/934
		found = TestLayoutSpecification.discover_test_files(base, pattern=pattern)
		if modules:
			found = [m for m in found if TestLayoutSpecification.matches_module_filters(m, base, modules)]
		t_map = timings or {}
		return (base, sorted(found, key=lambda p: (-float(t_map.get(p.stem, -1.0)), -p.stat().st_size, p.relative_to(base).as_posix())))
	# @used-by :func:`agent_tools.suite_runner.format_text_report()`
	@staticmethod
	def format_text(report: dict) -> str:
		lines = [line for item in (report.get('results') or ()) for line in SuiteRunner.__format_item_lines(item, report['module_timeout'])]
		lines.extend(['-' * 70, f"Ran {report['total_tests']} tests in {report['elapsed']:.3f}s ({report['passed_modules']}/{report['total_modules']} modules, workers={report['workers']})", '', SuiteRunner.__format_status_line(report)])
		return '\n'.join(lines) + '\n'