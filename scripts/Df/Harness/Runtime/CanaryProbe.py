# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
# 2026-12-08 "Remove runtime.py PATH shim side-effect and isolate CanaryProbe temp-repo git from shim": https://github.com/dmitry-ai/harness/issues/627
from Df.Core.Git.SystemGitResolver import SystemGitResolver
# 2026-12-23 "Replace wall-clock canary thresholds with deterministic CanaryStructuralBudget": https://github.com/dmitry-ai/harness/issues/838
from Df.Harness.Runtime.CanaryStructuralBudget import CanaryStructuralBudget
# 2026-12-06 "Add hook startup and manifest specifications to StagedGates and CanaryProbe": https://github.com/dmitry-ai/harness/issues/559
from Df.Harness.lib.snapshot_canary_ops import CANARY_PROBE, NO_WINDOW, dfh_canary_barrier_ctx, dfh_run_hook_spec_canary, dfh_run_large_transcript_latency_canary
import json
import subprocess
import sys
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
class CanaryProbe:
	# 2026-12-06 "Add hook startup and manifest specifications to StagedGates and CanaryProbe": https://github.com/dmitry-ai/harness/issues/559
	# 2026-12-20 "Stabilize parallel test worker isolation across cleanup locks and canary probes": https://github.com/dmitry-ai/harness/issues/794
	# 2026-12-23 "Replace wall-clock canary thresholds with deterministic CanaryStructuralBudget": https://github.com/dmitry-ai/harness/issues/838
	# 2026-12-24 "Remove default canary barrier lock and inject hang timeout overrides": https://github.com/dmitry-ai/harness/issues/880
	# @used-by :func:`Df.Harness.lib.runtime_snapshot_ops.dfh_validate_staged_release()`
	# @used-by :func:`agent_tools.snapshot_canary.run_pre_tool_use_canary()`
	# @used-by :meth:`test_canary_structural_budget.CanaryStructuralBudgetTests.test_01_budget_spec_constants_and_predicates_are_deterministic()`
	# @used-by :meth:`test_canary_structural_budget_live.CanaryStructuralBudgetLiveTests.test_06_live_worktree_passes_structural_canary_with_zero_scratch_opens_and_rescans()`
	# @used-by :meth:`test_canary_structural_budget_regressions.CanaryStructuralBudgetRegressionsTests.test_05_in_probe_hang_watchdog_aborts_literal_hang_and_rejects_promotion()`
	# @used-by :meth:`test_hook_startup_and_manifest_specs.HookStartupAndManifestSpecsTests.test_06_canary_probe_passes_live_checkout_and_rejects_spec_regressions()`
	# @used-by :meth:`test_native_git_shim_and_pwsh_lock_finder.NativeGitShimAndPwshLockFinderTests.test_14_canary_probe_succeeds_even_with_shim_dir_on_path()`
	# @used-by :meth:`test_native_git_shim_and_pwsh_lock_finder.NativeGitShimAndPwshLockFinderTests.test_15_system_git_resolver_and_canary_probe_from_shim_cwd()`
	# @used-by :meth:`test_wave1_worker_isolation.Wave1WorkerIsolationTests.test_03_canary_probe_separates_wall_clock_and_uses_worker_barrier()`
	def __init__(self, staging: Path, *, max_seconds: float | None=None, max_subprocesses: int=CanaryStructuralBudget.MAX_SUBPROCESSES, committed_files: int=CanaryStructuralBudget.COMMITTED_FILES, large_canary_fn: Any=None, spec_canary_fn: Any=None, enforce_wall_clock: bool=False, hang_timeout_seconds: float=CanaryStructuralBudget.IN_PROBE_HANG_WATCHDOG_SECONDS, serialize: bool=False) -> None:
		_ = (max_seconds, enforce_wall_clock)
		self.__staging = Path(staging).resolve()
		self.__max_subprocesses = max_subprocesses
		self.__committed_files = committed_files
		self.__large_canary_fn = large_canary_fn
		self.__spec_canary_fn = spec_canary_fn
		self.__hang_timeout_seconds = hang_timeout_seconds
		self.__serialize = serialize
	# 2026-12-24 "Remove default canary barrier lock and inject hang timeout overrides": https://github.com/dmitry-ai/harness/issues/880
	# @used-by :meth:`CanaryProbe.run()`
	def __run_pre_tool_probe(self) -> tuple[bool, str]:
		real_git = SystemGitResolver.resolve() or 'git'
		budget_json = json.dumps(CanaryStructuralBudget.build_budget_dict(max_subprocesses=self.__max_subprocesses, hang_timeout_seconds=self.__hang_timeout_seconds), sort_keys=True)
		timeout_s = max(CanaryStructuralBudget.SUBPROCESS_TIMEOUT_SECONDS, float(self.__hang_timeout_seconds) * 3.0)
		try:
			with dfh_canary_barrier_ctx(serialize=self.__serialize):
				proc = subprocess.run([sys.executable, '-I', '-c', CANARY_PROBE, str(self.__staging), budget_json, str(self.__committed_files), real_git], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout_s, check=False, creationflags=NO_WINDOW)
			r = CanaryStructuralBudget.evaluate_probe_output(proc.returncode, proc.stdout, proc.stderr, include_subprocesses=True, max_subprocesses=self.__max_subprocesses)
		except subprocess.TimeoutExpired:
			r = (False, f'PreToolUse canary exceeded subprocess timeout ({timeout_s:g}s)')
		return r
	# 2026-12-06 "Add hook startup and manifest specifications to StagedGates and CanaryProbe": https://github.com/dmitry-ai/harness/issues/559
	# 2026-12-24 "Remove default canary barrier lock and inject hang timeout overrides": https://github.com/dmitry-ai/harness/issues/880
	# @used-by :func:`Df.Harness.lib.runtime_snapshot_ops.dfh_validate_staged_release()`
	# @used-by :func:`agent_tools.snapshot_canary.run_pre_tool_use_canary()`
	# @used-by :meth:`test_canary_structural_budget.CanaryStructuralBudgetTests.test_01_budget_spec_constants_and_predicates_are_deterministic()`
	# @used-by :meth:`test_canary_structural_budget_live.CanaryStructuralBudgetLiveTests.test_06_live_worktree_passes_structural_canary_with_zero_scratch_opens_and_rescans()`
	# @used-by :meth:`test_canary_structural_budget_regressions.CanaryStructuralBudgetRegressionsTests.test_05_in_probe_hang_watchdog_aborts_literal_hang_and_rejects_promotion()`
	# @used-by :meth:`test_hook_startup_and_manifest_specs.HookStartupAndManifestSpecsTests.test_06_canary_probe_passes_live_checkout_and_rejects_spec_regressions()`
	# @used-by :meth:`test_native_git_shim_and_pwsh_lock_finder.NativeGitShimAndPwshLockFinderTests.test_14_canary_probe_succeeds_even_with_shim_dir_on_path()`
	# @used-by :meth:`test_native_git_shim_and_pwsh_lock_finder.NativeGitShimAndPwshLockFinderTests.test_15_system_git_resolver_and_canary_probe_from_shim_cwd()`
	# @used-by :meth:`test_wave1_worker_isolation.Wave1WorkerIsolationTests.test_03_canary_probe_separates_wall_clock_and_uses_worker_barrier()`
	def run(self) -> tuple[bool, str]:
		ok, detail = self.__run_pre_tool_probe()
		if not ok:
			r = (False, detail)
		else:
			ok_l, detail_l = self.__large_canary_fn(self.__staging) if None is not self.__large_canary_fn else dfh_run_large_transcript_latency_canary(self.__staging, hang_timeout_seconds=self.__hang_timeout_seconds, serialize=self.__serialize)
			if not ok_l:
				r = (False, detail_l)
			else:
				spec_fn = self.__spec_canary_fn or dfh_run_hook_spec_canary
				r = spec_fn(self.__staging)
		return r
