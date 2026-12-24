# 2026-11-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.TestRunner.SuiteRunner import SuiteRunner
from .worker_semaphore import worker_slot_budget
# 2026-11-26 "Create Df/Harness library for shared Harness helpers": https://github.com/dmitry-ai/harness/issues/379
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
# @used-by :meth:`test_df_harness_lib_s10.DfHarnessLibS10Tests.test_harness_callers_delegate_to_df_harness_helpers()`
def _default_workers() -> int:
	return SuiteRunner.default_workers()
# @used-by unused
def discover_test_modules(tests_dir: Path | str | None=None, *, pattern: str='test_*.py', modules: list[str] | tuple[str, ...] | None=None) -> tuple[Path, list[Path]]:
	return SuiteRunner.discover_modules(tests_dir, pattern=pattern, modules=modules)
# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_format_run_tests()`
def format_text_report(report: dict) -> str:
	return SuiteRunner.format_text(report)
# 2026-11-23
# "Add parallel fail-fast run-tests runner with module timeouts and TDD gate registration":
# https://github.com/dmitry-ai/harness/issues/160
# 2026-12-20 "Enable pytest-xdist worksteal runner by default with single-pass diff coverage": https://github.com/dmitry-ai/harness/issues/795
# 2026-12-24 "Forward --suite-timeout through run-tests CLI and SuiteRunner": https://github.com/dmitry-ai/harness/issues/907
# 2026-12-25 "Implement per-module subgraph verification cache and test duration ratchet": https://github.com/dmitry-ai/harness/issues/910
# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_run_tests()`
# @used-by :meth:`test_run_tests_suite_timeout_forwarding.RunTestsSuiteTimeoutForwardingTests.test_01_run_tests_cli_and_suite_runner_forward_suite_timeout()`
# @used-by :meth:`test_worker_semaphore_and_xdist.WorkerSemaphoreAndXdistTests.test_nested_worker_slot_budget_skips_self_throttling_against_parent_lease()`
# @used-by :meth:`test_worker_semaphore_and_xdist.WorkerSemaphoreAndXdistTests.test_pytest_worksteal_runner_and_cli_runner_option()`
def run_test_suite(tests_dir: Path | str | None=None, *, workers: int | None=None, module_timeout: float=300.0, failfast: bool=True, pattern: str='test_*.py', modules: list[str] | tuple[str, ...] | None=None, runner: str='auto', timings_file: Path | None=None, suite_timeout: float | None=None, no_module_cache: bool=False) -> dict:
	return SuiteRunner(tests_dir, workers=workers, module_timeout=module_timeout, failfast=failfast, pattern=pattern, modules=modules, runner=runner, slot_budget_fn=worker_slot_budget, timings_file=timings_file, suite_timeout=suite_timeout, no_module_cache=no_module_cache).run()
