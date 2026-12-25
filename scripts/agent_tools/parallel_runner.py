# 2026-11-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.TestRunner.ParallelRunner import ParallelRunner
from .worker_semaphore import worker_slot_budget
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
# @used-by unused
def default_worker_count(module_count: int) -> int:
	return ParallelRunner.default_worker_count(module_count)
# @used-by unused
def discover_test_modules(tests_dir: Path | str, *, pattern: str='test_*.py', modules: list[str] | tuple[str, ...] | None=None, timings: dict[str, float] | None=None) -> list[Path]:
	return ParallelRunner.discover_modules(tests_dir, pattern=pattern, modules=modules, timings=timings)
# 2026-11-23
# "Add parallel fail-fast test runner and worktree-aware TDD support":
# https://github.com/dmitry-ai/harness/issues/159
# 2026-12-07 "Add PytestReceiptPlugin, TDD/worktree receipts, and migrate remaining consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
# @used-by :meth:`Df.Harness.Git.LandSuiteRunner.LandSuiteRunner.__default_anchor_run()`
# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__run_full_anchor()`
# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__run_post_preflight()`
# @used-by :meth:`Df.Harness.Git.WorktreeRebaseVerifier.WorktreeRebaseVerifier.__run_single_pass_cov()`
def run_parallel_tests(tests_dir: Path | str, *, workers: int | None=None, pattern: str='test_*.py', modules: list[str] | tuple[str, ...] | None=None, failfast: bool=True, buffer_output: bool=True, module_timeout: float=300.0, timings_file: Path | None=None, runner: str='auto', env_extra: dict[str, str] | None=None, emit_receipt: bool=True, suite_timeout: float | None=None) -> dict:
	# 2026-12-24 "Fix full-anchor 900s timeout ceiling and cold-subprocess bottleneck in worktree-land": https://github.com/dmitry-ai/harness/issues/897
	return ParallelRunner(tests_dir, workers=workers, pattern=pattern, modules=modules, failfast=failfast, buffer_output=buffer_output, module_timeout=module_timeout, timings_file=timings_file, runner=runner, env_extra=env_extra, slot_budget_fn=worker_slot_budget, emit_receipt=emit_receipt, suite_timeout=suite_timeout).run()
