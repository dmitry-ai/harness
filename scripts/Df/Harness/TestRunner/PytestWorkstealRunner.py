# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
# 2026-12-25 "Implement Journal-mirrored numbered test bucket layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/934
from Df.Harness.Tdd.TestLayoutSpecification import TestLayoutSpecification
from Df.Harness.TestRunner.ProcessTree import ProcessTree
import importlib.util
import os
import re
import subprocess
import sys
import tempfile
import time
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
class PytestWorkstealRunner:
	# 2026-12-12 "Harden live OpenCode self-hosting latency and worker isolation": https://github.com/dmitry-ai/harness/issues/695
	HOST_ENV_STRIP = frozenset({'OPENCODE', 'OPENCODE_ACCOUNT', 'OPENCODE_CLIENT', 'OPENCODE_DESKTOP_TEST_ROOT', 'OPENCODE_INSTANCE', 'OPENCODE_SESSION_ID', 'OPENCODE_TERMINAL'})
	HOST_XDG_STRIP = frozenset({'XDG_CACHE_HOME', 'XDG_CONFIG_HOME', 'XDG_DATA_HOME'})
	# 2026-12-20 "Enable pytest-xdist worksteal runner by default with single-pass diff coverage": https://github.com/dmitry-ai/harness/issues/795
	__DURATION_RE = re.compile(r'^\s*(\d+(?:\.\d+)?)s\s+(?:call|setup|teardown)\s+([^\s:]+?\.py)(?:::|$)')
	__FAILED_MOD_RE = re.compile(r'(?:^|\s)(?:FAILED|ERROR)\s+([^\s:]+?\.py)(?:::|\s|$)', re.M)
	__FAILED_RE = re.compile(r'\b(\d+)\s+(?:failed|errors?)\b')
	__PASSED_RE = re.compile(r'\b(\d+)\s+passed\b')
	__SKIPPED_RE = re.compile(r'\b(\d+)\s+skipped\b')
	# 2026-12-23 "Isolate live browser tests into tests/live tier with runner priority control": https://github.com/dmitry-ai/harness/issues/863
	# @used-by :func:`agent_tools.pytest_worksteal_runner.run_pytest_worksteal()`
	# @used-by :meth:`PytestWorkstealRunner.run_for_parallel()`
	# @used-by :meth:`PytestWorkstealRunner.run_for_suite()`
	# @used-by :meth:`test_opencode_turn_scanner_and_runner_env.OpenCodeTurnScannerAndRunnerEnvTests.test_03_test_runners_strip_opencode_and_xdg_host_env_vars_in_workers()`
	# @used-by :meth:`test_w1b_live_browser_tier.W1bLiveBrowserTierTests.test_01_pytest_worksteal_runner_honors_low_priority_and_ignores_live_dir_on_root_run()`
	# @used-by :meth:`test_wt1_2_runner_priority_and_preflight_cov.RunnerPriorityAndPreflightCovTests.test_02_pytest_worksteal_runner_spawns_with_low_priority_worker_kwargs()`
	def __init__(self, tests_dir: Path, modules: list[Path], *, workers: int, failfast: bool=True, timeout: float=300.0, env_extra: dict[str, str] | None=None, low_priority: bool=True) -> None:
		self.__tests_dir = tests_dir
		self.__modules = modules
		self.__workers = workers
		self.__failfast = failfast
		self.__timeout = timeout
		self.__env_extra = env_extra
		self.__low_priority = bool(low_priority)
	# @used-by :func:`agent_tools.pytest_worksteal_runner.run_pytest_worksteal()`
	# @used-by :meth:`PytestWorkstealRunner.run_for_parallel()`
	# @used-by :meth:`PytestWorkstealRunner.run_for_suite()`
	# @used-by :meth:`test_opencode_turn_scanner_and_runner_env.OpenCodeTurnScannerAndRunnerEnvTests.test_03_test_runners_strip_opencode_and_xdg_host_env_vars_in_workers()`
	# @used-by :meth:`test_w1b_live_browser_tier.W1bLiveBrowserTierTests.test_01_pytest_worksteal_runner_honors_low_priority_and_ignores_live_dir_on_root_run()`
	# @used-by :meth:`test_wt1_2_runner_priority_and_preflight_cov.RunnerPriorityAndPreflightCovTests.test_02_pytest_worksteal_runner_spawns_with_low_priority_worker_kwargs()`
	def run(self) -> dict:
		# 2026-12-20 "Avoid Windows WinError 206 command-line overflow in PytestWorkstealRunner": https://github.com/dmitry-ai/harness/issues/797
		# 2026-12-25 "Implement Journal-mirrored numbered test bucket layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/934
		run_cwd = TestLayoutSpecification.resolve_repo_root(self.__tests_dir)
		cmd = PytestWorkstealRunner.__build_pytest_cmd(self.__modules, workers=self.__workers, failfast=self.__failfast, tests_dir=self.__tests_dir, run_cwd=run_cwd)
		# 2026-12-12 "Harden live OpenCode self-hosting latency and worker isolation": https://github.com/dmitry-ai/harness/issues/695
		env = {'HARNESS_TEST_NO_FSYNC': '1', **PytestWorkstealRunner.strip_host_env(os.environ), 'HARNESS_TEST_IN_WORKER': '1', 'PYTHONUNBUFFERED': '1', 'PYTHONUTF8': '1', 'GIT_OPTIONAL_LOCKS': '0', **(self.__env_extra or {})}
		started = time.monotonic()
		# 2026-12-20 "Enable pytest-xdist worksteal runner by default with single-pass diff coverage": https://github.com/dmitry-ai/harness/issues/795
		# 2026-12-23 "Isolate live browser tests into tests/live tier with runner priority control": https://github.com/dmitry-ai/harness/issues/863
		rc, timed_out, output = PytestWorkstealRunner.__execute_pytest(cmd, run_cwd, env, timeout=self.__timeout, failfast=self.__failfast and 1 < int(self.__workers) and 1 < len(self.__modules), low_priority=self.__low_priority)
		passed, failed, skipped = PytestWorkstealRunner.__parse_pytest_counts(output)
		total = passed + failed + skipped
		ok = (0 == rc) and (not timed_out) and (0 < total)
		return {'elapsed': round(time.monotonic() - started, 3), 'failed_module': None if ok else PytestWorkstealRunner.__extract_failed_module(output, self.__modules, timed_out), 'failed_tests': failed, 'module_durations': PytestWorkstealRunner.__parse_module_durations(output), 'ok': ok, 'output': output, 'passed_tests': passed, 'returncode': rc, 'runner': 'pytest', 'skipped_tests': skipped, 'timed_out': timed_out, 'total_tests': total}
	# 2026-12-20 "Enable pytest-xdist worksteal runner by default with single-pass diff coverage": https://github.com/dmitry-ai/harness/issues/795
	# 2026-12-24 "Fix full-anchor 900s timeout ceiling and cold-subprocess bottleneck in worktree-land": https://github.com/dmitry-ai/harness/issues/897
	# @used-by :meth:`PytestWorkstealRunner.__wait_proc()`
	# @used-by :meth:`test_suite_timeout_and_impact_guard.SuiteTimeoutAndImpactGuardTests.test_01_compute_suite_timeout_and_graceful_failfast_drain()`
	@staticmethod
	def __advance_failfast(proc: subprocess.Popen, log_path: Path, now: float, state: list) -> bool:
		killed_ff = False
		if None is state[2]:
			state[0], state[1], hit = PytestWorkstealRunner.__read_new_log_chunk(log_path, state[0], state[1])
			state[2] = now + 2.0 if hit else None
		elif None is state[3] and now >= state[2]:
			ProcessTree(proc).kill_children()
			state[3] = now + 2.0
		elif None is not state[3] and now >= state[3]:
			ProcessTree(proc).kill()
			killed_ff = True
		return killed_ff
	# @used-by :meth:`PytestWorkstealRunner.run()`
	# @used-by :meth:`test_code_classifier_python_spec.CodeClassifierPythonSpecTests.test_04_runners_bootstrap_diff_cov_and_xref_verifier_discover_numbered_buckets()`
	# @used-by :meth:`test_wave2_pytest_xdist_and_single_pass_cov.Wave2PytestXdistAndSinglePassCovTests.test_05_pytest_cmd_avoids_windows_cmdline_overflow_with_directory_and_relative_targets()`
	@staticmethod
	def __build_pytest_cmd(modules: list[Path], *, workers: int, failfast: bool, tests_dir: Path | None=None, run_cwd: Path | None=None) -> list[str]:
		# 2026-12-20 "Enable pytest-xdist worksteal runner by default with single-pass diff coverage": https://github.com/dmitry-ai/harness/issues/795
		use_xdist = 1 < int(workers) and 1 < len(modules)
		verb = '-v' if failfast and use_xdist else '-q'
		# 2026-12-25 "Implement Journal-mirrored numbered test bucket layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/934
		cmd = [sys.executable, '-m', 'pytest', verb, '--no-header', '--durations=0', '--durations-min=0.0', '-o', 'addopts=', '-o', f'python_classes={TestLayoutSpecification.PYTEST_CLASSES_GLOB}', '-o', f'python_files={TestLayoutSpecification.PYTEST_FILES_GLOB}', '-p', 'no:cacheprovider']
		if use_xdist:
			cmd.extend(['-n', str(int(workers)), '--dist', 'worksteal'])
			if failfast:
				cmd.append('--max-worker-restart=0')
		if failfast:
			cmd.append('-x')
		# 2026-12-20 "Avoid Windows WinError 206 command-line overflow in PytestWorkstealRunner": https://github.com/dmitry-ai/harness/issues/797
		cmd.extend(PytestWorkstealRunner.__target_args(modules, tests_dir, run_cwd))
		return cmd
	# 2026-12-20 "Enable pytest-xdist worksteal runner by default with single-pass diff coverage": https://github.com/dmitry-ai/harness/issues/795
	# 2026-12-23 "Isolate live browser tests into tests/live tier with runner priority control": https://github.com/dmitry-ai/harness/issues/863
	# @used-by :meth:`PytestWorkstealRunner.run()`
	# @uses :meth:`Df.Harness.TestRunner.ProcessTree.ProcessTree.normal_popen_kwargs()`
	# @uses :meth:`Df.Harness.TestRunner.ProcessTree.ProcessTree.worker_popen_kwargs()`
	@staticmethod
	def __execute_pytest(cmd: list[str], run_cwd: Path, env: dict[str, str], *, timeout: float, failfast: bool, low_priority: bool=True) -> tuple[int, bool, str]:
		with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
			log_path = Path(td) / 'pytest.log'
			with open(log_path, 'wb') as out_file:
				# 2026-12-21 "Lower xdist worker priority and pre-flight Xref diff coverage": https://github.com/dmitry-ai/harness/issues/802
				popen_kw = ProcessTree.worker_popen_kwargs() if low_priority else ProcessTree.normal_popen_kwargs()
				proc = subprocess.Popen(cmd, cwd=str(run_cwd), stdin=subprocess.DEVNULL, stdout=out_file, stderr=subprocess.STDOUT, env=env, **popen_kw)
				rc, timed_out = PytestWorkstealRunner.__wait_proc(proc, log_path, timeout=timeout, failfast=failfast)
			output = log_path.read_text(encoding='utf-8', errors='replace') if log_path.is_file() else ''
		return (rc, timed_out, output)
	# 2026-12-20 "Enable pytest-xdist worksteal runner by default with single-pass diff coverage": https://github.com/dmitry-ai/harness/issues/795
	# @used-by :meth:`PytestWorkstealRunner.run()`
	@staticmethod
	def __extract_failed_module(output: str, modules: list[Path], timed_out: bool) -> str:
		m = PytestWorkstealRunner.__FAILED_MOD_RE.search(output or '')
		if None is not m:
			r = Path(m.group(1)).stem
		elif timed_out and 1 == len(modules):
			r = modules[0].stem
		else:
			r = 'pytest-xdist'
		return r
	# 2026-12-20 "Avoid Windows WinError 206 command-line overflow in PytestWorkstealRunner": https://github.com/dmitry-ai/harness/issues/797
	# @used-by :meth:`PytestWorkstealRunner.run_for_parallel()`
	# @used-by :meth:`test_wave2_pytest_xdist_and_single_pass_cov.Wave2PytestXdistAndSinglePassCovTests.test_05_pytest_cmd_avoids_windows_cmdline_overflow_with_directory_and_relative_targets()`
	@staticmethod
	def __extract_failure_output(output: str) -> str:
		text = output or ''
		m_dur = re.search(r'^=+ slowest .*?=+\s*$', text, re.M)
		if None is not m_dur:
			dur_s, dur_e = m_dur.span()
			m_sum = re.search(r'^=+ short test summary info =+\s*$', text[dur_e:], re.M)
			tail = text[dur_e + m_sum.span()[0]:] if None is not m_sum else ''
			head = text[:dur_s].rstrip()
			m_fail = re.search(r'^=+ (?:FAILURES|ERRORS) =+\s*$', head, re.M)
			keep = max(500, 4000 - len(tail) - 2)
			body = head[m_fail.span()[0]:][:keep] if None is not m_fail else head[-keep:]
			r = (f'{body}\n{tail}' if tail else body)[:4000]
		else:
			r = text[-4000:]
		return r
	# @used-by :meth:`PytestWorkstealRunner.__parse_pytest_counts()`
	@staticmethod
	def __last_count(pattern: re.Pattern, text: str) -> int:
		matches = list(pattern.finditer(text or ''))
		return int(matches[-1].group(1)) if matches else 0
	# 2026-12-20 "Enable pytest-xdist worksteal runner by default with single-pass diff coverage": https://github.com/dmitry-ai/harness/issues/795
	# @used-by :meth:`PytestWorkstealRunner.run()`
	@staticmethod
	def __parse_module_durations(output: str) -> dict[str, float]:
		totals: dict[str, float] = {}
		for line in (output or '').splitlines():
			m = PytestWorkstealRunner.__DURATION_RE.match(line)
			if None is not m:
				stem = Path(m.group(2)).stem
				totals[stem] = round(totals.get(stem, 0.0) + float(m.group(1)), 3)
		return totals
	# @used-by :meth:`PytestWorkstealRunner.run()`
	@staticmethod
	def __parse_pytest_counts(output: str) -> tuple[int, int, int]:
		return (PytestWorkstealRunner.__last_count(PytestWorkstealRunner.__PASSED_RE, output), PytestWorkstealRunner.__last_count(PytestWorkstealRunner.__FAILED_RE, output), PytestWorkstealRunner.__last_count(PytestWorkstealRunner.__SKIPPED_RE, output))
	# 2026-12-20 "Enable pytest-xdist worksteal runner by default with single-pass diff coverage": https://github.com/dmitry-ai/harness/issues/795
	# @used-by :meth:`PytestWorkstealRunner.__advance_failfast()`
	@staticmethod
	def __read_new_log_chunk(log_path: Path, offset: int, carry: str) -> tuple[int, str, bool]:
		matched = False
		if log_path.is_file():
			try:
				with open(log_path, 'rb') as rf:
					rf.seek(offset)
					chunk = rf.read()
				if chunk:
					offset += len(chunk)
					text = carry + chunk.decode('utf-8', errors='replace')
					matched = None is not PytestWorkstealRunner.__FAILED_MOD_RE.search(text)
					carry = text[-256:]
			except OSError:
				pass
		return (offset, carry, matched)
	# 2026-12-20 "Avoid Windows WinError 206 command-line overflow in PytestWorkstealRunner": https://github.com/dmitry-ai/harness/issues/797
	# 2026-12-23 "Isolate live browser tests into tests/live tier with runner priority control": https://github.com/dmitry-ai/harness/issues/863
	# @used-by :meth:`PytestWorkstealRunner.__build_pytest_cmd()`
	@staticmethod
	def __target_args(modules: list[Path], tests_dir: Path | None, run_cwd: Path | None) -> list[str]:
		rel_mods = [m.relative_to(run_cwd).as_posix() if None is not run_cwd and m.is_relative_to(run_cwd) else str(m) for m in modules]
		r = rel_mods
		# 2026-12-25 "Implement Journal-mirrored numbered test bucket layout across runners and verifiers": https://github.com/dmitry-ai/harness/issues/934
		if None is not tests_dir and tests_dir.is_dir() and TestLayoutSpecification.can_collapse_pytest_dir(tests_dir, modules):
			t_arg = tests_dir.relative_to(run_cwd).as_posix() if None is not run_cwd and tests_dir.is_relative_to(run_cwd) else str(tests_dir)
			live_dir = tests_dir / 'live'
			live_arg = live_dir.relative_to(run_cwd).as_posix() if None is not run_cwd and live_dir.is_relative_to(run_cwd) else str(live_dir)
			r = [f'--ignore={live_arg}', t_arg] if live_dir.is_dir() else [t_arg]
		return r
	# 2026-12-20 "Enable pytest-xdist worksteal runner by default with single-pass diff coverage": https://github.com/dmitry-ai/harness/issues/795
	# @used-by :meth:`PytestWorkstealRunner.__execute_pytest()`
	@staticmethod
	def __wait_proc(proc: subprocess.Popen, log_path: Path, *, timeout: float, failfast: bool) -> tuple[int, bool]:
		deadline = time.monotonic() + max(0.1, float(timeout))
		state: list = [0, '', None, None]
		timed_out, killed_ff = (False, False)
		while None is proc.poll():
			now = time.monotonic()
			if now >= deadline:
				timed_out = True
				ProcessTree(proc).kill()
				break
			if failfast and PytestWorkstealRunner.__advance_failfast(proc, log_path, now, state):
				killed_ff = True
				break
			time.sleep(0.05)
		if timed_out or killed_ff or None is not state[3]:
			time.sleep(0.25)
		return (1 if killed_ff else (proc.returncode if None is not proc.returncode else -1), timed_out)
	# 2026-12-24 "Fix full-anchor 900s timeout ceiling and cold-subprocess bottleneck in worktree-land": https://github.com/dmitry-ai/harness/issues/897
	# @used-by :meth:`PytestWorkstealRunner.run_for_parallel()`
	# @used-by :meth:`PytestWorkstealRunner.run_for_suite()`
	# @used-by :meth:`test_suite_timeout_and_impact_guard.SuiteTimeoutAndImpactGuardTests.test_01_compute_suite_timeout_and_graceful_failfast_drain()`
	@staticmethod
	def compute_suite_timeout(module_timeout: float, module_count: int, *, suite_timeout: float | None=None) -> float:
		base = float(module_timeout)
		if None is not suite_timeout and 0.0 < float(suite_timeout):
			r = float(suite_timeout)
		elif 1 >= module_count:
			r = base
		else:
			r = max(base, min(1800.0, base * (6.0 if 100 <= module_count else 3.0)))
		return r
	# @used-by :func:`agent_tools.pytest_worksteal_runner.resolve_runner_mode()`
	# @used-by :meth:`Df.Harness.TestRunner.ParallelRunner.ParallelRunner.__execute_selected_runner()`
	# @used-by :meth:`Df.Harness.TestRunner.SuiteRunner.SuiteRunner.__execute_suite_targets()`
	# @used-by :meth:`test_df_harness_s11_wave2b.DfHarnessS11Wave2bTests.test_perf_and_test_runner_classes()`
	# @used-by :meth:`test_wave2_pytest_xdist_and_single_pass_cov.Wave2PytestXdistAndSinglePassCovTests.test_01_resolve_runner_mode_auto_defaults_to_pytest_and_preserves_unittest()`
	@staticmethod
	def resolve_runner_mode(runner: str='auto') -> str:
		req = str(runner or 'auto').strip().lower()
		# 2026-12-20 "Enable pytest-xdist worksteal runner by default with single-pass diff coverage": https://github.com/dmitry-ai/harness/issues/795
		return 'pytest' if req in ('auto', 'pytest') and PytestWorkstealRunner.xdist_available() else 'unittest'
	# 2026-12-23 "Isolate live browser tests into tests/live tier with runner priority control": https://github.com/dmitry-ai/harness/issues/863
	# @used-by :func:`agent_tools.pytest_worksteal_runner.run_pytest_for_parallel()`
	# @used-by :meth:`Df.Harness.TestRunner.ParallelRunner.ParallelRunner.__execute_selected_runner()`
	# @used-by :meth:`test_df_harness_s11_wave2b_perf_runner_cov.DfHarnessS11Wave2bPerfRunnerCovTests.test_runner_process_tree_watchdog_semaphore_and_pytest_modes()`
	@staticmethod
	def run_for_parallel(tests_dir: Path, modules: list[Path], *, workers: int, failfast: bool=True, module_timeout: float=300.0, env_extra: dict[str, str] | None=None, low_priority: bool=True, suite_timeout: float | None=None) -> dict:
		# 2026-12-20 "Enable pytest-xdist worksteal runner by default with single-pass diff coverage": https://github.com/dmitry-ai/harness/issues/795
		# 2026-12-24 "Fix full-anchor 900s timeout ceiling and cold-subprocess bottleneck in worktree-land": https://github.com/dmitry-ai/harness/issues/897
		eff_timeout = PytestWorkstealRunner.compute_suite_timeout(module_timeout, len(modules), suite_timeout=suite_timeout)
		raw = PytestWorkstealRunner(tests_dir, modules, workers=workers, failfast=failfast, timeout=eff_timeout, env_extra=env_extra, low_priority=low_priority).run()
		ok = bool(raw['ok'])
		mod_durs = dict(raw.get('module_durations') or {})
		slowest = sorted(({'duration': dur, 'module': mod} for mod, dur in mod_durs.items()), key=lambda x: -x['duration'])[:10]
		status_line = f"Ran {raw['total_tests']} tests in {raw['elapsed']:.3f}s\n" + ('OK' if ok else 'FAILED')
		return {'duration_seconds': raw['elapsed'], 'exit_code': 0 if ok else 1, 'failed_module': raw.get('failed_module'), 'failure_output': '' if ok else PytestWorkstealRunner.__extract_failure_output(raw['output']), 'module_durations': mod_durs, 'ok': ok, 'passed_modules': len(modules) if ok else 0, 'runner': 'pytest', 'slowest_modules': slowest, 'summary': status_line, 'timed_out': raw['timed_out'], 'total_modules': len(modules), 'total_tests': raw['total_tests'], 'valid': ok, 'workers': workers}
	# 2026-12-23 "Isolate live browser tests into tests/live tier with runner priority control": https://github.com/dmitry-ai/harness/issues/863
	# @used-by :func:`agent_tools.pytest_worksteal_runner.run_pytest_for_suite()`
	# @used-by :meth:`Df.Harness.TestRunner.SuiteRunner.SuiteRunner.__execute_suite_targets()`
	# @used-by :meth:`test_df_harness_s11_wave2b_perf_runner_cov.DfHarnessS11Wave2bPerfRunnerCovTests.test_runner_process_tree_watchdog_semaphore_and_pytest_modes()`
	# @used-by :meth:`test_suite_timeout_and_impact_guard.SuiteTimeoutAndImpactGuardTests.test_01_compute_suite_timeout_and_graceful_failfast_drain()`
	@staticmethod
	def run_for_suite(base: Path, ordered: list[Path], *, workers: int, failfast: bool=True, module_timeout: float=300.0, env_extra: dict[str, str] | None=None, low_priority: bool=True, suite_timeout: float | None=None) -> dict:
		# 2026-12-20 "Enable pytest-xdist worksteal runner by default with single-pass diff coverage": https://github.com/dmitry-ai/harness/issues/795
		# 2026-12-24 "Fix full-anchor 900s timeout ceiling and cold-subprocess bottleneck in worktree-land": https://github.com/dmitry-ai/harness/issues/897
		eff_timeout = PytestWorkstealRunner.compute_suite_timeout(module_timeout, len(ordered), suite_timeout=suite_timeout)
		raw = PytestWorkstealRunner(base, ordered, workers=workers, failfast=failfast, timeout=eff_timeout, env_extra=env_extra, low_priority=low_priority).run()
		ok = bool(raw['ok'])
		mod_durs = dict(raw.get('module_durations') or {})
		failed_mods = sorted({Path(m).stem for m in PytestWorkstealRunner.__FAILED_MOD_RE.findall(raw['output'] or '')})
		failed_cnt = 0 if ok or raw['timed_out'] else max(1, len(failed_mods))
		st = 'timeout' if raw['timed_out'] else ('passed' if ok else 'failed')
		res = [{'elapsed': raw['elapsed'], 'module': raw.get('failed_module') or 'pytest-xdist', 'output': raw['output'], 'returncode': raw['returncode'], 'skipped': raw['skipped_tests'], 'status': st, 'tests': raw['total_tests']}]
		return {'cancelled_modules': 0, 'elapsed': raw['elapsed'], 'exit_code': 0 if ok else 1, 'failed_modules': failed_cnt, 'failfast': bool(failfast), 'module_durations': mod_durs, 'module_timeout': float(module_timeout), 'ok': ok, 'passed_modules': len(ordered) if ok else 0, 'results': res, 'runner': 'pytest', 'scheduled_order': [m.relative_to(base).as_posix() for m in ordered], 'skipped_tests': raw['skipped_tests'], 'tests_dir': base.as_posix(), 'timed_out_modules': 1 if raw['timed_out'] else 0, 'total_modules': len(ordered), 'total_tests': raw['total_tests'], 'workers': workers}
	# 2026-12-12 "Harden live OpenCode self-hosting latency and worker isolation": https://github.com/dmitry-ai/harness/issues/695
	# @used-by :meth:`Df.Harness.Git.LandBootstrapPolicy.LandBootstrapPolicy.run_suite()`
	# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.__run_anchor_live_cov()`
	# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.__run_recorded_exec()`
	# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.__run_subset_with_cov_and_live()`
	# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__run_preflight_cov()`
	# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__run_single_pass_cov()`
	# @used-by :meth:`Df.Harness.Tdd.DiffCoverage.DiffCoverage.run_trace()`
	# @used-by :meth:`Df.Harness.TestRunner.ParallelRunner.ParallelRunner.__spawn_and_wait_module()`
	# @used-by :meth:`Df.Harness.TestRunner.SuiteRunner.SuiteRunner.__execute_module_proc()`
	# @used-by :meth:`PytestWorkstealRunner.run()`
	# @used-by :meth:`test_opencode_turn_scanner_and_runner_env.OpenCodeTurnScannerAndRunnerEnvTests.test_05_strip_host_env_keeps_xdg_variables_when_no_opencode_markers_present()`
	@staticmethod
	def strip_host_env(env: Mapping[str, str]) -> dict[str, str]:
		drop = PytestWorkstealRunner.HOST_ENV_STRIP | (PytestWorkstealRunner.HOST_XDG_STRIP if any((k.upper().startswith('OPENCODE') for k in env)) else frozenset())
		return {k: v for k, v in env.items() if k.upper() not in drop}
	# @used-by :func:`agent_tools.pytest_worksteal_runner.xdist_available()`
	# @used-by :meth:`PytestWorkstealRunner.resolve_runner_mode()`
	# @used-by :meth:`test_df_harness_s11_wave2b_perf_runner_cov.DfHarnessS11Wave2bPerfRunnerCovTests.test_runner_process_tree_watchdog_semaphore_and_pytest_modes()`
	@staticmethod
	def xdist_available() -> bool:
		return None is not importlib.util.find_spec('pytest') and None is not importlib.util.find_spec('xdist')
