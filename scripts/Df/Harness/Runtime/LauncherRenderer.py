# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
# 2026-12-07 "Implement hook timing log repository and SQLite millisecond timeline adapter": https://github.com/dmitry-ai/harness/issues/562
from Df.Harness.Perf.HookTimingLogRepository import HookTimingLogRepository
from Df.Harness.lib.runtime_launcher_templates import GIT_HOOK_LAUNCHER_HEADER, GIT_MAIN, HOOK_DISCOVERY, HOOK_MAIN, HOOK_RUNNER_HEADER, HOOK_TIMING, RUNNER_COMMON
from Df.Harness.lib.storage import dfh_data_dir_for
import json
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
class LauncherRenderer:
	# @used-by :func:`Df.Harness.lib.native_ag_plan._plan_ag_runner()`
	# @used-by :func:`Df.Harness.lib.native_opencode_plan.dfh_opencode_plan()`
	# @used-by :func:`Df.Harness.lib.runtime_snapshot_ops.dfh_deploy_git_hooks()`
	# @used-by :func:`agent_tools.runtime_launchers.git_hook_launcher_source()`
	# @used-by :func:`agent_tools.runtime_launchers.harness_hook_runner_source()`
	# @used-by :func:`test_hook_timing_diagnostics._stage_store()`
	# @used-by :func:`test_perf_sqlite_and_hook_telemetry._stage_minimal_hook_store()`
	# @used-by :func:`test_watchdog_event_typed_fail_closed._stage_hung_runner()`
	# @used-by :meth:`test_df_harness_s11_wave2d.DfHarnessS11Wave2DTests.test_runtime_and_shadow_subsystem_classes()`
	# @used-by :meth:`test_hook_timing_diagnostics.HookTimingDiagnosticsTests.test_02_launcher_renderer_and_runner_capture_terminate_and_error_diagnostics()`
	# @used-by :meth:`test_perf_sqlite_and_hook_telemetry.PerfSqliteAndHookTelemetryTests.test_02_launcher_runner_logs_hook_timings_fail_open_rotates_and_handles_concurrency()`
	# @used-by :meth:`test_python315_lazy_imports_launchers.Python315LazyImportsLaunchersTests.test_canonical_hooks_manifest_git_wrapper_runner_and_pre_invocation_emit_lazy_imports()`
	def __init__(self, primary: str | Path, *, store_dir: str | Path | None=None, kind: str='hook_runner') -> None:
		self.__primary = Path(primary).resolve()
		self.__store_dir = store_dir
		self.__kind = kind
	# @used-by :meth:`LauncherRenderer.run()`
	def __resolve_store(self) -> Path:
		return Path(self.__store_dir).resolve() if None is not self.__store_dir else dfh_data_dir_for(self.__primary) / 'runtime-snapshots'
	# @used-by :func:`Df.Harness.lib.native_ag_plan._plan_ag_runner()`
	# @used-by :func:`Df.Harness.lib.native_opencode_plan.dfh_opencode_plan()`
	# @used-by :func:`Df.Harness.lib.runtime_snapshot_ops.dfh_deploy_git_hooks()`
	# @used-by :func:`agent_tools.runtime_launchers.git_hook_launcher_source()`
	# @used-by :func:`agent_tools.runtime_launchers.harness_hook_runner_source()`
	# @used-by :func:`test_hook_timing_diagnostics._stage_store()`
	# @used-by :func:`test_perf_sqlite_and_hook_telemetry._stage_minimal_hook_store()`
	# @used-by :func:`test_watchdog_event_typed_fail_closed._stage_hung_runner()`
	# @used-by :meth:`test_df_harness_s11_wave2d.DfHarnessS11Wave2DTests.test_runtime_and_shadow_subsystem_classes()`
	# @used-by :meth:`test_hook_timing_diagnostics.HookTimingDiagnosticsTests.test_02_launcher_renderer_and_runner_capture_terminate_and_error_diagnostics()`
	# @used-by :meth:`test_perf_sqlite_and_hook_telemetry.PerfSqliteAndHookTelemetryTests.test_02_launcher_runner_logs_hook_timings_fail_open_rotates_and_handles_concurrency()`
	# @used-by :meth:`test_python315_lazy_imports_launchers.Python315LazyImportsLaunchersTests.test_canonical_hooks_manifest_git_wrapper_runner_and_pre_invocation_emit_lazy_imports()`
	def run(self) -> str:
		fb_lit = json.dumps(self.__primary.as_posix(), ensure_ascii=True)
		st_lit = json.dumps(self.__resolve_store().as_posix(), ensure_ascii=True)
		consts = f'FALLBACK_PRIMARY = {fb_lit}\nRUNTIME_STORE = {st_lit}\n'
		if 'git_hook' == self.__kind:
			r = GIT_HOOK_LAUNCHER_HEADER + RUNNER_COMMON + consts + GIT_MAIN
		else:
			# 2026-12-07 "Implement hook timing log repository and SQLite millisecond timeline adapter": https://github.com/dmitry-ai/harness/issues/562
			log_lit = json.dumps(HookTimingLogRepository.LOG_FILENAME, ensure_ascii=True)
			bak_lit = json.dumps(HookTimingLogRepository.BACKUP_FILENAME, ensure_ascii=True)
			fields_lit = repr(tuple(HookTimingLogRepository.SCHEMA_FIELDS))
			# 2026-12-08 "Add conditional diagnostic fields to HookTimingLogRepository and hook runner telemetry": https://github.com/dmitry-ai/harness/issues/597
			opt_lit = repr(tuple(HookTimingLogRepository.OPTIONAL_DIAGNOSTIC_FIELDS))
			dec_lit = repr(tuple(HookTimingLogRepository.DIAGNOSTIC_DECISIONS))
			t_consts = f'TIMING_LOG_FILENAME = {log_lit}\nTIMING_BACKUP_FILENAME = {bak_lit}\nTIMING_MAX_BYTES = {int(HookTimingLogRepository.MAX_BYTES)}\nTIMING_SCHEMA_FIELDS = {fields_lit}\nTIMING_OPTIONAL_DIAGNOSTIC_FIELDS = {opt_lit}\nTIMING_DIAGNOSTIC_DECISIONS = {dec_lit}\nTIMING_MAX_DIAGNOSTIC_CHARS = {int(HookTimingLogRepository.MAX_DIAGNOSTIC_CHARS)}\n'
			r = HOOK_RUNNER_HEADER + RUNNER_COMMON + consts + t_consts + HOOK_DISCOVERY + HOOK_TIMING + HOOK_MAIN
		return r
