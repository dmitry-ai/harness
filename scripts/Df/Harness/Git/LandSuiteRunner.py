# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Implement AstDiffImpactSelector and LandSuiteRunner for selective worktree landings": https://github.com/dmitry-ai/harness/issues/865
# 2026-12-26 "Dismantle retired selective test caches and test-timings persistence": https://github.com/dmitry-ai/harness/issues/955
from __future__ import annotations
from collections.abc import Callable
from pathlib import Path
# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
from Df.Harness.Receipt.PerTestDurationPlugin import PerTestDurationPlugin
from Df.Harness.Tdd.PerTestDurationGate import PerTestDurationGate
# 2026-12-29
# "Enforce fail-closed host worker admission and barriered duration confirmation":
# https://github.com/dmitry-ai/harness/issues/1259
from Df.Harness.TestRunner.WorkerSemaphore import WorkerSemaphore
import os
import tempfile
class LandSuiteRunner:
	# 2026-12-31
	# "De-flake small untouched duration breaches in LandSuiteRunner":
	# https://github.com/dmitry-ai/harness/issues/1554
	MAX_UNTOUCHED_DEFLAKE_COUNT: int = 5
	# 2026-12-26 "Dismantle retired selective test caches and test-timings persistence": https://github.com/dmitry-ai/harness/issues/955
	# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__run_land_checks()`
	# @used-by tests/121–140/135.py::T135::t6
	# @used-by tests/121–140/135.py::T135::t7
	# @used-by tests/181–200/182.py::T182::t12
	# @used-by tests/181–200/182.py::T182::t8
	# @used-by tests/1–20/5.py::T5::t4
	# @used-by tests/1–20/5.py::T5::t7
	def __init__(self, wt_path: Path, target_branch: str, *, workers: int | None, suite_timeout: float | None=None) -> None:
		self.__wt_path, self.__target_branch = (Path(wt_path).resolve(), target_branch)
		self.__workers, self.__suite_timeout = (workers, suite_timeout)
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by :meth:`LandSuiteRunner.run_suite()`
	def __apply_duration_gate(self, tests_dir: Path, dur_dir: Path, ok: bool, res: dict | None, *, cov_valid: bool=True) -> tuple[bool, dict | None]:
		if (not isinstance(res, dict)) or (not ok) or (not cov_valid):
			r: tuple[bool, dict | None] = (ok, res)
		else:
			# 2026-12-26 "Dismantle retired selective test caches and test-timings persistence": https://github.com/dmitry-ai/harness/issues/955
			expected = max(0, int(res.get('total_tests') or 0))
			dur_ok, viol, tel = PerTestDurationGate.evaluate(self.__wt_path, tests_dir, dur_dir, total_tests=expected, base_ref=self.__target_branch)
			out = {**res, **tel}
			# 2026-12-30
			# "Harden PerTestDurationGate overflow confirmation and untouched contention recovery":
			# https://github.com/dmitry-ai/harness/issues/1398
			if dur_ok:
				r = (True, out)
			# 2026-12-31
			# "De-flake small untouched duration breaches in LandSuiteRunner":
			# https://github.com/dmitry-ai/harness/issues/1554
			elif LandSuiteRunner.__can_retry_untouched(tel):
				r = self.__retry_untouched_breaches(tests_dir, out, list(tel['untouched_breaches']), viol)
			else:
				r = (False, LandSuiteRunner.__fail_duration_result(out, viol))
		return r
	# @used-by :meth:`LandSuiteRunner.run_suite()`
	def __default_anchor_run(self, tests_dir: Path, dur_env: dict[str, str] | None) -> tuple[bool, int, dict | None, dict]:
		from agent_tools.parallel_runner import run_parallel_tests
		# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
		res = run_parallel_tests(tests_dir, workers=self.__workers, failfast=True, env_extra=dur_env, emit_receipt=False, suite_timeout=self.__suite_timeout)
		return (bool(res.get('ok')), 1, res, {'checked_functions': 0, 'uncovered': [], 'valid': True})
	# 2026-12-30
	# "Harden PerTestDurationGate overflow confirmation and untouched contention recovery":
	# https://github.com/dmitry-ai/harness/issues/1398
	# @used-by :meth:`LandSuiteRunner.__apply_duration_gate()`
	def __retry_untouched_breaches(self, tests_dir: Path, out: dict, untouched_nids: list[str], viol: list[str]) -> tuple[bool, dict]:
		try:
			rem = PerTestDurationGate.reconfirm_nodeids(tests_dir, untouched_nids)
		except TimeoutError as exc:
			out.update({'error': str(exc), 'exit_code': 1, 'failed_module': out.get('failed_module'), 'failure_output': str(exc), 'failure_stage': 'transient_host_contention', 'ok': False, 'ratchet_violations': viol, 'valid': False})
			r: tuple[bool, dict] = (False, out)
		else:
			if not rem:
				out.update({'confirmed_breaches': {}, 'host_contention_recovered': True, 'untouched_breaches': {}})
				r = (True, out)
			else:
				out['confirmed_breaches'] = rem
				r = (False, LandSuiteRunner.__fail_duration_result(out, viol))
		return r
	# 2026-12-26 "Dismantle retired selective test caches and test-timings persistence": https://github.com/dmitry-ai/harness/issues/955
	# @used-by tests/121–140/135.py::T135::t6
	# @used-by tests/121–140/135.py::T135::t7
	# @used-by tests/181–200/182.py::T182::t12
	# @used-by tests/181–200/182.py::T182::t8
	# @used-by tests/1–20/5.py::T5::t4
	# @used-by tests/1–20/5.py::T5::t7
	def run_suite(self, tests_dir: Path, *, anchor_fn: Callable | None=None) -> tuple[bool, int, dict | None, dict]:
		# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
		with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as dur_td:
			dur_dir = Path(dur_td)
			dur_env = {PerTestDurationPlugin.SHARDS_DIR_ENV: str(dur_dir)}
			exec_fn = anchor_fn if None is not anchor_fn else (lambda env: self.__default_anchor_run(tests_dir, env))
			# 2026-12-29
			# "Enforce fail-closed host worker admission and barriered duration confirmation":
			# https://github.com/dmitry-ai/harness/issues/1259
			try:
				with WorkerSemaphore.full_suite_slot():
					ok, runs, res, cov = exec_fn(dur_env)
					ok, res = self.__apply_duration_gate(tests_dir, dur_dir, ok, res, cov_valid=bool((cov or {}).get('valid', True)))
			except TimeoutError as exc:
				ok, runs, res, cov = (False, 0, {'error': str(exc), 'exit_code': 1, 'failed_module': None, 'failure_output': str(exc), 'failure_stage': 'worker_slot_timeout', 'ok': False, 'timed_out': True, 'valid': False}, {'checked_functions': 0, 'uncovered': [], 'valid': False})
		return (ok, runs, LandSuiteRunner.__stamp(res), cov)
	# 2026-12-31
	# "De-flake small untouched duration breaches in LandSuiteRunner":
	# https://github.com/dmitry-ai/harness/issues/1554
	# @used-by :meth:`LandSuiteRunner.__apply_duration_gate()`
	@staticmethod
	def __can_retry_untouched(tel: dict) -> bool:
		untouched = tel.get('untouched_breaches')
		return (not tel.get('touched_breaches')) and bool(untouched) and (PerTestDurationGate.CANARY_PROBE_SIZE < int(tel.get('candidate_count') or 0) or LandSuiteRunner.MAX_UNTOUCHED_DEFLAKE_COUNT >= len(untouched))
	# 2026-12-30
	# "Harden PerTestDurationGate overflow confirmation and untouched contention recovery":
	# https://github.com/dmitry-ai/harness/issues/1398
	# @used-by :meth:`LandSuiteRunner.__apply_duration_gate()`
	# @used-by :meth:`LandSuiteRunner.__retry_untouched_breaches()`
	@staticmethod
	def __fail_duration_result(out: dict, viol: list[str]) -> dict:
		first_nid = next(iter(out.get('confirmed_breaches') or ()), '')
		failed_mod = Path(first_nid.split('::', 1)[0]).stem if first_nid else out.get('failed_module')
		out.update({'error': '; '.join(viol), 'exit_code': 1, 'failed_module': failed_mod, 'failure_output': '\n'.join(viol), 'failure_stage': 'duration_ratchet', 'ok': False, 'ratchet_violations': viol, 'valid': False})
		return out
	# 2026-12-26 "Dismantle retired selective test caches and test-timings persistence": https://github.com/dmitry-ai/harness/issues/955
	# @used-by :meth:`LandSuiteRunner.run_suite()`
	@staticmethod
	def __stamp(res: dict | None) -> dict | None:
		return {**res, 'selection_mode': 'full_anchor'} if isinstance(res, dict) else res
	# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__run_preflight_cov()`
	# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__run_single_pass_cov()`
	# @used-by tests/1–20/5.py::T5::t4
	@staticmethod
	def compose_env_overlays(cov_overlay: dict[str, str] | None, extra_overlay: dict[str, str] | None) -> dict[str, str] | None:
		if None is extra_overlay:
			r = cov_overlay
		elif None is cov_overlay:
			r = extra_overlay
		else:
			split_pp = lambda d: [p for p in d.get('PYTHONPATH', '').split(os.pathsep) if p]
			ext_parts = split_pp(extra_overlay)
			# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
			merged = {**cov_overlay, **extra_overlay}
			pp_parts = list(dict.fromkeys([*ext_parts[:1], *split_pp(cov_overlay), *ext_parts[1:]]))
			if pp_parts:
				merged['PYTHONPATH'] = os.pathsep.join(pp_parts)
			else:
				merged.pop('PYTHONPATH', None)
			r = merged
		return r