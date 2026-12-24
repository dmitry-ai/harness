# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from statistics import median
from typing import Any
from Df.Harness.Perf.TimesheetCommon import TimesheetCommon
from Df.Harness.lib.path_resolve import dfh_var_value
from Df.Harness.lib.storage import dfh_data_dir_for
import json
import os
import time
# 2026-12-07 "Implement hook timing log repository and SQLite millisecond timeline adapter": https://github.com/dmitry-ai/harness/issues/562
class HookTimingLogRepository:
	BACKUP_FILENAME = 'hook-timings.jsonl.1'
	# 2026-12-08 "Add conditional diagnostic fields to HookTimingLogRepository and hook runner telemetry": https://github.com/dmitry-ai/harness/issues/597
	# 2026-12-22 "Implement event-typed fail-closed watchdog timeout policy in hook runner": https://github.com/dmitry-ai/harness/issues/837
	# 2026-12-24 "Raise hook watchdog budget with worktree self-repair allowlist and fast watchdog tests": https://github.com/dmitry-ai/harness/issues/879
	DIAGNOSTIC_DECISIONS = ('terminate', 'error', 'timeout_fallback', 'timeout_deny', 'timeout_recovery_allow', 'timeout_self_repair_allow')
	LOG_FILENAME = 'hook-timings.jsonl'
	MAX_BYTES = 2_097_152
	MAX_DIAGNOSTIC_CHARS = 400
	OPTIONAL_DIAGNOSTIC_FIELDS = ('cwd', 'detail')
	SCHEMA_FIELDS = ('ts', 'script', 'event', 'conversation_id', 'elapsed_ms', 'decision', 'snapshot_sha')
	# @used-by :meth:`Df.Harness.Gate.RefusalBannerSpecification.RefusalBannerSpecification.__has_timeout_denial()`
	# @used-by :meth:`Df.Harness.Gate.SubagentConcurrencyPreToolGate.SubagentConcurrencyPreToolGate.__has_harness_self_repair_context()`
	# @used-by :meth:`Df.Harness.Perf.CommandIncidentClassifier.CommandIncidentClassifier.collect_turn_timeout_incidents()`
	# @used-by :meth:`Df.Harness.Perf.TelemetryBackfillCli.TelemetryBackfillCli.__hook_index()`
	# @used-by :meth:`Df.Harness.Perf.TimesheetBuilder.TimesheetBuilder.__load_hook_timings()`
	# @used-by :meth:`test_hook_timing_diagnostics.HookTimingDiagnosticsTests.test_01_repository_diagnostic_constants_and_conditional_enrichment()`
	# @used-by :meth:`test_hook_timing_diagnostics.HookTimingDiagnosticsTests.test_02_launcher_renderer_and_runner_capture_terminate_and_error_diagnostics()`
	# @used-by :meth:`test_hook_timing_diagnostics.HookTimingDiagnosticsTests.test_03_watchdog_timeout_fallback_preserves_detail_override_over_lkg_reason()`
	# @used-by :meth:`test_perf_sqlite_and_hook_telemetry.PerfSqliteAndHookTelemetryTests.test_01_hook_timing_repository_append_rotate_query_and_summarize()`
	# @used-by :meth:`test_perf_sqlite_and_hook_telemetry.PerfSqliteAndHookTelemetryTests.test_02_launcher_runner_logs_hook_timings_fail_open_rotates_and_handles_concurrency()`
	# @used-by :meth:`test_perf_sqlite_and_hook_telemetry.PerfSqliteAndHookTelemetryTests.test_04_timesheet_builder_joins_sqlite_milliseconds_and_hook_timings_including_post_reply_stop()`
	# @used-by :meth:`test_snapshot_promote_incident_observability.SnapshotPromoteIncidentObservabilityTests.test_02_fallback_spike_surfaces_warning_without_blocking_merge_and_turn_timeouts_surface()`
	# @used-by :meth:`test_snapshot_promote_incident_observability.SnapshotPromoteIncidentObservabilityTests.test_03_repeated_infra_failures_trigger_crash_auditor_while_single_occurrence_does_not()`
	# @used-by :meth:`test_snapshot_promote_incident_observability.SnapshotPromoteIncidentObservabilityTests.test_04_worktree_merger_e2e_fallback_spike_warns_without_blocking_and_row_window_works()`
	# @used-by :meth:`test_snapshot_promote_incident_observability.SnapshotPromoteIncidentObservabilityTests.test_05_turn_scanner_window_priority_stage_disclosure_recovery_parity_truncation_and_ps_vars()`
	# @used-by :meth:`test_watchdog_event_typed_fail_closed.WatchdogEventTypedFailClosedTests.test_01_pretool_mutating_dispatch_and_malformed_json_fail_closed()`
	# @used-by :meth:`test_watchdog_event_typed_fail_closed.WatchdogEventTypedFailClosedTests.test_02_pretool_readonly_and_recovery_allowlist_pass_while_chaining_denied()`
	# @used-by :meth:`test_watchdog_event_typed_fail_closed.WatchdogEventTypedFailClosedTests.test_03_pre_invocation_emits_empty_json_and_stop_never_emits_deny()`
	# @used-by :meth:`test_watchdog_worktree_self_repair_and_quota.WatchdogWorktreeSelfRepairAndQuotaTests.test_04_subagent_concurrency_harness_self_repair_quota_carveout()`
	def __init__(self, store_dir: str | Path | None=None, *, max_bytes: int=MAX_BYTES) -> None:
		self.__store_dir = HookTimingLogRepository.__resolve_store(store_dir)
		self.__max_bytes = max(1, int(max_bytes))
	# 2026-12-08 "Add conditional diagnostic fields to HookTimingLogRepository and hook runner telemetry": https://github.com/dmitry-ai/harness/issues/597
	# @used-by :meth:`HookTimingLogRepository.append_record()`
	@classmethod
	def __build_payload(cls, record: dict[str, Any]) -> dict[str, Any]:
		payload = {k: record.get(k) for k in cls.SCHEMA_FIELDS}
		if str(payload.get('decision') or '') in cls.DIAGNOSTIC_DECISIONS:
			for key in cls.OPTIONAL_DIAGNOSTIC_FIELDS:
				raw = record.get(key)
				norm = str(raw).strip()[:cls.MAX_DIAGNOSTIC_CHARS] if None is not raw else ''
				if norm:
					payload[key] = norm
		return payload
	# @used-by :meth:`HookTimingLogRepository.query()`
	@staticmethod
	def __matches(rec: dict[str, Any], cid: str | None, start_ts: float | None, end_ts: float | None) -> bool:
		r = True
		if None is not cid:
			rec_cid = str(rec.get('conversation_id') or '').strip().lower()
			r = rec_cid == cid
		if r and (None is not start_ts or None is not end_ts):
			rec_ts = TimesheetCommon.parse_iso_ts(rec.get('ts'))
			if None is rec_ts:
				r = False
			else:
				r = (None is start_ts or rec_ts >= start_ts) and (None is end_ts or rec_ts <= end_ts)
		return r
	# @used-by :meth:`HookTimingLogRepository.query()`
	@staticmethod
	def __read_file(path: Path) -> list[dict[str, Any]]:
		r: list[dict[str, Any]] = []
		if path.is_file():
			try:
				raw = path.read_text(encoding='utf-8', errors='replace')
			except OSError:
				raw = ''
			for line in raw.splitlines():
				if line.strip():
					try:
						obj = json.loads(line)
					except ValueError:
						obj = None
					if isinstance(obj, dict):
						r.append(obj)
		return r
	# @used-by :meth:`HookTimingLogRepository.__init__()`
	@staticmethod
	def __resolve_store(store_dir: str | Path | None) -> Path:
		env_store = os.environ.get('HARNESS_RUNTIME_STORE', '').strip()
		if None is not store_dir:
			r = Path(store_dir).resolve()
		elif env_store:
			r = Path(env_store).resolve()
		else:
			r = (dfh_data_dir_for(Path(dfh_var_value('HARNESS_CODE')).resolve()) / 'runtime-snapshots').resolve()
		return r
	# @used-by :meth:`HookTimingLogRepository.summarize()`
	@staticmethod
	def __summarize_bucket(items: list[dict[str, Any]], *, include_decisions: bool=False) -> dict[str, Any]:
		vals = [float(x.get('elapsed_ms') or 0.0) for x in items]
		total_ms = round(sum(vals), 3)
		r: dict[str, Any] = {'count': len(items), 'total_ms': total_ms, 'total_s': round(total_ms / 1000.0, 3), 'median_ms': round(float(median(vals)), 3) if vals else 0.0, 'max_ms': round(max(vals), 3) if vals else 0.0}
		if include_decisions:
			decs: dict[str, int] = {}
			for item in items:
				key = str(item.get('decision') or 'unknown')
				decs[key] = decs.get(key, 0) + 1
			r['decisions'] = dict(sorted(decs.items()))
		return r
	# @used-by :meth:`HookTimingLogRepository.append_record()`
	@staticmethod
	def __write_locked_nt(fd: int, line: bytes) -> bool:
		import msvcrt
		locked = False
		for _ in range(25):
			try:
				os.lseek(fd, 0, os.SEEK_SET)
				msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
				locked = True
				break
			except OSError:
				time.sleep(0.002)
		if locked:
			try:
				os.lseek(fd, 0, os.SEEK_END)
				os.write(fd, line)
			finally:
				os.lseek(fd, 0, os.SEEK_SET)
				msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
		return locked
	# @used-by :meth:`test_hook_timing_diagnostics.HookTimingDiagnosticsTests.test_01_repository_diagnostic_constants_and_conditional_enrichment()`
	# @used-by :meth:`test_perf_sqlite_and_hook_telemetry.PerfSqliteAndHookTelemetryTests.test_01_hook_timing_repository_append_rotate_query_and_summarize()`
	# @used-by :meth:`test_perf_sqlite_and_hook_telemetry.PerfSqliteAndHookTelemetryTests.test_04_timesheet_builder_joins_sqlite_milliseconds_and_hook_timings_including_post_reply_stop()`
	# @used-by :meth:`test_snapshot_promote_incident_observability.SnapshotPromoteIncidentObservabilityTests.test_02_fallback_spike_surfaces_warning_without_blocking_merge_and_turn_timeouts_surface()`
	# @used-by :meth:`test_snapshot_promote_incident_observability.SnapshotPromoteIncidentObservabilityTests.test_03_repeated_infra_failures_trigger_crash_auditor_while_single_occurrence_does_not()`
	# @used-by :meth:`test_snapshot_promote_incident_observability.SnapshotPromoteIncidentObservabilityTests.test_04_worktree_merger_e2e_fallback_spike_warns_without_blocking_and_row_window_works()`
	# @used-by :meth:`test_snapshot_promote_incident_observability.SnapshotPromoteIncidentObservabilityTests.test_05_turn_scanner_window_priority_stage_disclosure_recovery_parity_truncation_and_ps_vars()`
	# @used-by :meth:`test_watchdog_worktree_self_repair_and_quota.WatchdogWorktreeSelfRepairAndQuotaTests.test_04_subagent_concurrency_harness_self_repair_quota_carveout()`
	def append_record(self, record: dict[str, Any]) -> bool:
		r = False
		try:
			self.__store_dir.mkdir(parents=True, exist_ok=True)
			self.rotate_if_needed()
			# 2026-12-08 "Add conditional diagnostic fields to HookTimingLogRepository and hook runner telemetry": https://github.com/dmitry-ai/harness/issues/597
			payload = self.__build_payload(record)
			line = (json.dumps(payload, ensure_ascii=True, separators=(',', ':')) + '\n').encode('utf-8')
			flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND | getattr(os, 'O_BINARY', 0)
			fd = os.open(str(self.log_path()), flags, 0o666)
			try:
				if 'nt' == os.name:
					r = HookTimingLogRepository.__write_locked_nt(fd, line)
				else:
					os.write(fd, line)
					r = True
			finally:
				os.close(fd)
		except OSError:
			r = False
		return r
	# @used-by :meth:`HookTimingLogRepository.query()`
	# @used-by :meth:`HookTimingLogRepository.rotate_if_needed()`
	# @used-by :meth:`test_perf_sqlite_and_hook_telemetry.PerfSqliteAndHookTelemetryTests.test_01_hook_timing_repository_append_rotate_query_and_summarize()`
	def backup_path(self) -> Path:
		return self.__store_dir / self.BACKUP_FILENAME
	# @used-by :meth:`HookTimingLogRepository.append_record()`
	# @used-by :meth:`HookTimingLogRepository.query()`
	# @used-by :meth:`HookTimingLogRepository.rotate_if_needed()`
	# @used-by :meth:`test_hook_timing_diagnostics.HookTimingDiagnosticsTests.test_01_repository_diagnostic_constants_and_conditional_enrichment()`
	# @used-by :meth:`test_perf_sqlite_and_hook_telemetry.PerfSqliteAndHookTelemetryTests.test_01_hook_timing_repository_append_rotate_query_and_summarize()`
	def log_path(self) -> Path:
		return self.__store_dir / self.LOG_FILENAME
	# @used-by :meth:`Df.Harness.Gate.RefusalBannerSpecification.RefusalBannerSpecification.__has_timeout_denial()`
	# @used-by :meth:`Df.Harness.Gate.SubagentConcurrencyPreToolGate.SubagentConcurrencyPreToolGate.__has_harness_self_repair_context()`
	# @used-by :meth:`Df.Harness.Perf.CommandIncidentClassifier.CommandIncidentClassifier.collect_turn_timeout_incidents()`
	# @used-by :meth:`Df.Harness.Perf.TelemetryBackfillCli.TelemetryBackfillCli.__hook_index()`
	# @used-by :meth:`Df.Harness.Perf.TimesheetBuilder.TimesheetBuilder.__load_hook_timings()`
	# @used-by :meth:`test_hook_timing_diagnostics.HookTimingDiagnosticsTests.test_01_repository_diagnostic_constants_and_conditional_enrichment()`
	# @used-by :meth:`test_hook_timing_diagnostics.HookTimingDiagnosticsTests.test_02_launcher_renderer_and_runner_capture_terminate_and_error_diagnostics()`
	# @used-by :meth:`test_hook_timing_diagnostics.HookTimingDiagnosticsTests.test_03_watchdog_timeout_fallback_preserves_detail_override_over_lkg_reason()`
	# @used-by :meth:`test_perf_sqlite_and_hook_telemetry.PerfSqliteAndHookTelemetryTests.test_01_hook_timing_repository_append_rotate_query_and_summarize()`
	# @used-by :meth:`test_perf_sqlite_and_hook_telemetry.PerfSqliteAndHookTelemetryTests.test_02_launcher_runner_logs_hook_timings_fail_open_rotates_and_handles_concurrency()`
	# @used-by :meth:`test_watchdog_event_typed_fail_closed.WatchdogEventTypedFailClosedTests.test_01_pretool_mutating_dispatch_and_malformed_json_fail_closed()`
	# @used-by :meth:`test_watchdog_event_typed_fail_closed.WatchdogEventTypedFailClosedTests.test_02_pretool_readonly_and_recovery_allowlist_pass_while_chaining_denied()`
	# @used-by :meth:`test_watchdog_event_typed_fail_closed.WatchdogEventTypedFailClosedTests.test_03_pre_invocation_emits_empty_json_and_stop_never_emits_deny()`
	def query(self, *, conversation_id: str | None=None, start_ts: float | None=None, end_ts: float | None=None) -> list[dict[str, Any]]:
		norm_cid = str(conversation_id).strip().lower() if conversation_id else None
		rows = HookTimingLogRepository.__read_file(self.backup_path()) + HookTimingLogRepository.__read_file(self.log_path())
		matched = [rec for rec in rows if HookTimingLogRepository.__matches(rec, norm_cid, start_ts, end_ts)]
		matched.sort(key=lambda item: str(item.get('ts') or ''))
		return matched
	# @used-by :meth:`HookTimingLogRepository.append_record()`
	def rotate_if_needed(self) -> bool:
		r = False
		lp = self.log_path()
		try:
			if lp.is_file() and self.__max_bytes <= lp.stat().st_size:
				os.replace(lp, self.backup_path())
				r = True
		except OSError:
			r = False
		return r
	# @used-by :meth:`Df.Harness.Perf.AntigravityTimesheetAnalyzer.AntigravityTimesheetAnalyzer.__build_hooks_section()`
	# @used-by :meth:`Df.Harness.Perf.TelemetryBackfillCli.TelemetryBackfillCli.__match_hooks()`
	# @used-by :meth:`Df.Harness.Perf.TimesheetBuilder.TimesheetBuilder.__load_hook_timings()`
	# @used-by :meth:`test_hook_timing_diagnostics.HookTimingDiagnosticsTests.test_01_repository_diagnostic_constants_and_conditional_enrichment()`
	# @used-by :meth:`test_perf_sqlite_and_hook_telemetry.PerfSqliteAndHookTelemetryTests.test_01_hook_timing_repository_append_rotate_query_and_summarize()`
	@staticmethod
	def summarize(records: list[dict[str, Any]]) -> dict[str, Any]:
		by_event: dict[str, list[dict[str, Any]]] = {}
		by_script: dict[str, list[dict[str, Any]]] = {}
		for rec in records:
			by_event.setdefault(str(rec.get('event') or 'Unknown'), []).append(rec)
			by_script.setdefault(str(rec.get('script') or 'unknown'), []).append(rec)
		total_ms = round(sum((float(x.get('elapsed_ms') or 0.0) for x in records)), 3)
		ev_sum = {k: HookTimingLogRepository.__summarize_bucket(v, include_decisions=True) for k, v in sorted(by_event.items())}
		sc_sum = {k: HookTimingLogRepository.__summarize_bucket(v) for k, v in sorted(by_script.items())}
		return {'total_count': len(records), 'total_ms': total_ms, 'total_s': round(total_ms / 1000.0, 3), 'by_event': ev_sum, 'by_script': sc_sum, 'invocations': list(records)}
