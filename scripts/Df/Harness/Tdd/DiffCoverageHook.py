# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
import json
import os
import sys
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
# @used-by :mod:`agent_tools.tdd.diff_coverage_hook`
class DiffCoverageHook:
	SITE_HOOK_CODE = """import atexit, json, os, sys, threading, uuid
_raw_t = os.environ.get('HARNESS_DIFF_COV_TARGETS') or ''
_out_d = os.environ.get('HARNESS_DIFF_COV_DIR') or ''
_req_b = (os.environ.get('HARNESS_DIFF_COV_BACKEND') or 'auto').strip().lower()
if _raw_t and _out_d:
	_targets = set(json.loads(_raw_t))
	_target_names = {os.path.basename(p).lower() for p in _targets}
	_cache = {}
	_hits = set()
	_mon_id = None
	def _norm(p):
		v = _cache.get(p)
		if None is v:
			v = os.path.normcase(os.path.realpath(p))
			_cache[p] = v
		return v
	def _line_tr(frame, event, _arg):
		if 'line' == event:
			_hits.add((_norm(frame.f_code.co_filename), frame.f_lineno))
		return _line_tr
	def _call_tr(frame, event, _arg):
		r = None
		if 'call' == event and '<module>' != frame.f_code.co_name:
			fn = frame.f_code.co_filename
			if fn and os.path.basename(fn).lower() in _target_names and _norm(fn) in _targets:
				np = _norm(fn)
				_hits.add((np, frame.f_code.co_firstlineno))
				_hits.add((np, frame.f_lineno))
				r = _line_tr
		return r
	def _install_monitoring():
		global _mon_id
		ok = False
		mon = getattr(sys, 'monitoring', None)
		if None is not mon and 'settrace' != _req_b:
			for tid in (2, 3, 4, 5):
				if None is mon.get_tool(tid):
					try:
						mon.use_tool_id(tid, 'harness_diff_cov')
						_mon_id = tid
						break
					except ValueError:
						continue
			if None is not _mon_id:
				def _on_start(code, _offset):
					if '<module>' != code.co_name:
						fn = code.co_filename
						if fn and os.path.basename(fn).lower() in _target_names and _norm(fn) in _targets:
							_hits.add((_norm(fn), code.co_firstlineno))
					return mon.DISABLE
				mon.register_callback(_mon_id, mon.events.PY_START, _on_start)
				mon.set_events(_mon_id, mon.events.PY_START)
				ok = True
		return ok
	def _flush():
		if None is not _mon_id:
			try:
				mon = sys.monitoring
				mon.set_events(_mon_id, 0)
				mon.register_callback(_mon_id, mon.events.PY_START, None)
				mon.free_tool_id(_mon_id)
			except Exception:
				pass
		if _hits:
			dest = os.path.join(_out_d, f'{os.getpid()}-{uuid.uuid4().hex[:8]}.json')
			with open(dest, 'w', encoding='utf-8') as fh:
				json.dump(sorted(_hits), fh)
	atexit.register(_flush)
	if not _install_monitoring():
		sys.settrace(_call_tr)
		threading.settrace(_call_tr)
"""
	# @used-by :func:`agent_tools.tdd.diff_coverage_hook.prepare_single_pass_coverage_env()`
	# @used-by :meth:`Df.Harness.Git.LandBootstrapPolicy.LandBootstrapPolicy.run_suite()`
	# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.__run_anchor_live_cov()`
	# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.__run_subset_with_cov_and_live()`
	# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__run_preflight_cov()`
	# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__run_single_pass_cov()`
	# @used-by :meth:`Df.Harness.Tdd.DiffCoverage.DiffCoverage.run_trace()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tdd.DfHarnessS11Wave2bTddTests.test_tdd_diff_executability_and_coverage()`
	# @used-by :meth:`test_tdd_receipts_and_command_consumers.TestTddReceiptsAndCommandConsumers.test_runners_and_diff_coverage_receipt_isolation()`
	# @used-by :meth:`test_wave1_worker_isolation.Wave1WorkerIsolationTests.test_04_diff_coverage_hook_overlay_strips_host_env_and_bounds_run_trace()`
	def __init__(self, repo_root: Path, added_funcs: dict[str, list[dict[str, Any]]], work_dir: Path, *, trace_backend: str='auto') -> None:
		self.__repo_root = repo_root
		self.__added_funcs = added_funcs
		self.__work_dir = work_dir
		self.__trace_backend = trace_backend
	# @used-by :func:`agent_tools.tdd.diff_coverage_hook.prepare_single_pass_coverage_env()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tdd.DfHarnessS11Wave2bTddTests.test_tdd_diff_executability_and_coverage()`
	# @used-by :meth:`test_tdd_receipts_and_command_consumers.TestTddReceiptsAndCommandConsumers.test_runners_and_diff_coverage_receipt_isolation()`
	def prepare_env(self) -> tuple[dict[str, str], Path]:
		# 2026-12-20 "Stabilize parallel test worker isolation across cleanup locks and canary probes": https://github.com/dmitry-ai/harness/issues/794
		overlay, cov_dir = self.prepare_env_overlay(base_pythonpath=os.environ.get('PYTHONPATH', ''))
		return ({**os.environ, **overlay}, cov_dir)
	# 2026-12-20 "Stabilize parallel test worker isolation across cleanup locks and canary probes": https://github.com/dmitry-ai/harness/issues/794
	# @used-by :meth:`Df.Harness.Git.LandBootstrapPolicy.LandBootstrapPolicy.run_suite()`
	# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.__run_anchor_live_cov()`
	# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.__run_subset_with_cov_and_live()`
	# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__run_preflight_cov()`
	# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__run_single_pass_cov()`
	# @used-by :meth:`Df.Harness.Tdd.DiffCoverage.DiffCoverage.run_trace()`
	# @used-by :meth:`DiffCoverageHook.prepare_env()`
	# @used-by :meth:`test_wave1_worker_isolation.Wave1WorkerIsolationTests.test_04_diff_coverage_hook_overlay_strips_host_env_and_bounds_run_trace()`
	def prepare_env_overlay(self, *, base_pythonpath: str | None=None) -> tuple[dict[str, str], Path]:
		targets = [os.path.normcase(os.path.realpath(str(self.__repo_root / rel))) for rel in sorted(self.__added_funcs)]
		site_dir = self.__work_dir / 'site'
		cov_dir = self.__work_dir / 'cov'
		site_dir.mkdir(parents=True, exist_ok=True)
		cov_dir.mkdir(parents=True, exist_ok=True)
		(site_dir / 'sitecustomize.py').write_text(DiffCoverageHook.SITE_HOOK_CODE, encoding='utf-8')
		prev_pp = base_pythonpath or ''
		backend_tag = 'settrace' if 'sys.settrace' == DiffCoverageHook.resolve_trace_backend(self.__trace_backend) else 'monitoring'
		# 2026-12-07 "Add PytestReceiptPlugin, TDD/worktree receipts, and migrate remaining consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
		overlay = {'PYTHONPATH': f'{site_dir}{os.pathsep}{prev_pp}' if prev_pp else str(site_dir), 'HARNESS_DIFF_COV_TARGETS': json.dumps(targets), 'HARNESS_DIFF_COV_DIR': str(cov_dir), 'HARNESS_DIFF_COV_BACKEND': backend_tag, 'HARNESS_RECEIPT_SUPPRESS': '1', 'HARNESS_TEST_IN_WORKER': '1', 'HARNESS_TEST_NO_FSYNC': '1', 'GIT_OPTIONAL_LOCKS': '0', 'PYTHONDONTWRITEBYTECODE': '1'}
		return (overlay, cov_dir)
	# @used-by :func:`agent_tools.tdd.diff_coverage_hook.resolve_trace_backend()`
	# @used-by :meth:`Df.Harness.Tdd.DiffCoverage.DiffCoverage.evaluate_collected()`
	# @used-by :meth:`DiffCoverageHook.prepare_env_overlay()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tdd.DfHarnessS11Wave2bTddTests.test_tdd_diff_executability_and_coverage()`
	@staticmethod
	def resolve_trace_backend(trace_backend: str='auto') -> str:
		req = (trace_backend or 'auto').strip().lower()
		if 'settrace' == req:
			r = 'sys.settrace'
		else:
			r = 'sys.monitoring' if hasattr(sys, 'monitoring') else 'sys.settrace'
		return r
	# 2026-12-21 "Lower xdist worker priority and pre-flight Xref diff coverage": https://github.com/dmitry-ai/harness/issues/802
	# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__run_added_cov_suite()`
	# @used-by :meth:`test_wt1_2_runner_priority_and_preflight_cov.RunnerPriorityAndPreflightCovTests.test_04_worktree_rebase_verifier_runs_full_suite_without_diff_coverage_overlay_after_preflight_passes()`
	# @used-by :meth:`test_wt1_2_runner_priority_and_preflight_cov.RunnerPriorityAndPreflightCovTests.test_07_mod_role_external_runner_tags_and_preflight_fanout_cap()`
	@staticmethod
	def should_run_preflight(targeted_count: int, total_count: int) -> bool:
		cap = min(32, total_count // 4)
		return 0 < targeted_count <= cap
