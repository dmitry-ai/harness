# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from statistics import median
from typing import Any
# 2026-12-28
# "Migrate hook and ledger JSONL readers to JsonlLineCodec":
# https://github.com/dmitry-ai/harness/issues/1139
from Df.Harness.Codec.JsonlLineCodec import JsonlLineCodec
from Df.Harness.Perf.TimesheetCommon import TimesheetCommon
# 2026-12-31
# "Truncate NUL tails and fsync durable JSONL appenders": https://github.com/dmitry-ai/harness/issues/1436
from Df.Harness.Receipt.AtomicJsonlAppender import AtomicJsonlAppender
from Df.Harness.lib.path_resolve import dfh_var_value
# 2027-01-02
# "Route runtime-snapshots and hook timings to dfh_local_dir_for with legacy current.json bridge (Slice S7)":
# https://github.com/dmitry-ai/harness/issues/1692
from Df.Harness.lib.storage import dfh_local_dir_for
import json
import os
# 2026-12-07 "Implement hook timing log repository and SQLite millisecond timeline adapter": https://github.com/dmitry-ai/harness/issues/562
class HookTimingLogRepository:
	BACKUP_FILENAME = 'hook-timings.jsonl.1'
	# 2026-12-08 "Add conditional diagnostic fields to HookTimingLogRepository and hook runner telemetry": https://github.com/dmitry-ai/harness/issues/597
	# 2026-12-22 "Implement event-typed fail-closed watchdog timeout policy in hook runner": https://github.com/dmitry-ai/harness/issues/837
	# 2026-12-24 "Raise hook watchdog budget with worktree self-repair allowlist and fast watchdog tests": https://github.com/dmitry-ai/harness/issues/879
	# 2026-12-30
	# "Register timeout_analytical_allow decision in hook timing telemetry consumers":
	# https://github.com/dmitry-ai/harness/issues/1361
	DIAGNOSTIC_DECISIONS = ('terminate', 'error', 'timeout_analytical_allow', 'timeout_fallback', 'timeout_deny', 'timeout_recovery_allow', 'timeout_self_repair_allow')
	LOG_FILENAME = 'hook-timings.jsonl'
	MAX_BYTES = 2_097_152
	MAX_DIAGNOSTIC_CHARS = 400
	OPTIONAL_DIAGNOSTIC_FIELDS = ('cwd', 'detail')
	SCHEMA_FIELDS = ('ts', 'script', 'event', 'conversation_id', 'elapsed_ms', 'decision', 'snapshot_sha')
	# @used-by :meth:`Df.Harness.Gate.RefusalBannerSpecification.RefusalBannerSpecification.__has_timeout_denial()`
	# @used-by :meth:`Df.Harness.Gate.SelfRepairContextSpecification.SelfRepairContextSpecification.__has_active_blocker()`
	# @used-by :meth:`Df.Harness.Perf.CommandIncidentClassifier.CommandIncidentClassifier.collect_turn_timeout_incidents()`
	# @used-by :meth:`Df.Harness.Perf.TelemetryBackfillCli.TelemetryBackfillCli.__hook_index()`
	# @used-by :meth:`Df.Harness.Perf.TimesheetBuilder.TimesheetBuilder.__load_hook_timings()`
	# @used-by tests/181–200/197.py::T197::t2
	# @used-by tests/181–200/197.py::T197::t5
	# @used-by tests/241–260/260.py::T260::t11
	# @used-by tests/81–100/99.py::T99::t10
	# @used-by tests/81–100/99.py::T99::t14
	def __init__(self, store_dir: str | Path | None=None, *, max_bytes: int=MAX_BYTES) -> None:
		self.__store_dir = HookTimingLogRepository.__resolve_store(store_dir)
		self.__max_bytes = max(1, int(max_bytes))
	# @used-by tests/181–200/197.py::T197::t2
	# @used-by tests/81–100/99.py::T99::t14
	def append_record(self, record: dict[str, Any]) -> bool:
		r = False
		try:
			self.__store_dir.mkdir(parents=True, exist_ok=True)
			# 2026-12-08 "Add conditional diagnostic fields to HookTimingLogRepository and hook runner telemetry": https://github.com/dmitry-ai/harness/issues/597
			payload = self.__build_payload(record)
			line = (json.dumps(payload, ensure_ascii=True, separators=(',', ':')) + '\n').encode('utf-8')
			# 2026-12-31
			# "Truncate NUL tails and fsync durable JSONL appenders":
			# https://github.com/dmitry-ai/harness/issues/1436
			r = AtomicJsonlAppender.append_bytes(self.log_path(), line, max_bytes=self.__max_bytes, backup_path=self.backup_path())
		except OSError:
			r = False
		return r
	# @used-by :meth:`HookTimingLogRepository.append_record()`
	# @used-by :meth:`HookTimingLogRepository.query()`
	# @used-by :meth:`HookTimingLogRepository.rotate_if_needed()`
	# @used-by tests/181–200/197.py::T197::t5
	def backup_path(self) -> Path:
		return self.__store_dir / self.BACKUP_FILENAME
	# @used-by :meth:`HookTimingLogRepository.append_record()`
	# @used-by :meth:`HookTimingLogRepository.query()`
	# @used-by :meth:`HookTimingLogRepository.rotate_if_needed()`
	# @used-by tests/181–200/197.py::T197::t2
	# @used-by tests/181–200/197.py::T197::t5
	# @used-by tests/241–260/260.py::T260::t11
	def log_path(self) -> Path:
		return self.__store_dir / self.LOG_FILENAME
	# @used-by :meth:`Df.Harness.Gate.RefusalBannerSpecification.RefusalBannerSpecification.__has_timeout_denial()`
	# @used-by :meth:`Df.Harness.Gate.SelfRepairContextSpecification.SelfRepairContextSpecification.__has_active_blocker()`
	# @used-by :meth:`Df.Harness.Perf.CommandIncidentClassifier.CommandIncidentClassifier.collect_turn_timeout_incidents()`
	# @used-by :meth:`Df.Harness.Perf.TelemetryBackfillCli.TelemetryBackfillCli.__hook_index()`
	# @used-by :meth:`Df.Harness.Perf.TimesheetBuilder.TimesheetBuilder.__load_hook_timings()`
	# @used-by tests/181–200/197.py::T197::t2
	# @used-by tests/81–100/99.py::T99::t10
	# @used-by tests/81–100/99.py::T99::t14
	def query(self, *, conversation_id: str | None=None, start_ts: float | None=None, end_ts: float | None=None) -> list[dict[str, Any]]:
		norm_cid = str(conversation_id).strip().lower() if conversation_id else None
		rows = HookTimingLogRepository.__read_file(self.backup_path()) + HookTimingLogRepository.__read_file(self.log_path())
		matched = [rec for rec in rows if HookTimingLogRepository.__matches(rec, norm_cid, start_ts, end_ts)]
		matched.sort(key=lambda item: str(item.get('ts') or ''))
		return matched
	# @used-by tests/181–200/197.py::T197::t5
	def rotate_if_needed(self) -> bool:
		# 2026-12-31
		# "Truncate NUL tails and fsync durable JSONL appenders":
		# https://github.com/dmitry-ai/harness/issues/1436
		try:
			r = AtomicJsonlAppender.rotate_locked(self.log_path(), self.__max_bytes, self.backup_path())
		except OSError:
			r = False
		return r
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
		# 2026-12-28
		# "Migrate hook and ledger JSONL readers to JsonlLineCodec":
		# https://github.com/dmitry-ai/harness/issues/1139
		return JsonlLineCodec.read_file_dicts(path)
	# @used-by :meth:`HookTimingLogRepository.__init__()`
	@staticmethod
	def __resolve_store(store_dir: str | Path | None) -> Path:
		env_store = os.environ.get('HARNESS_RUNTIME_STORE', '').strip()
		if None is not store_dir:
			r = Path(store_dir).resolve()
		elif env_store:
			r = Path(env_store).resolve()
		else:
			# 2027-01-02
			# "Route runtime-snapshots and hook timings to dfh_local_dir_for with legacy current.json bridge (Slice S7)":
			# https://github.com/dmitry-ai/harness/issues/1692
			r = (dfh_local_dir_for(Path(dfh_var_value('HARNESS_CODE')).resolve()) / 'runtime-snapshots').resolve()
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
	# @used-by :meth:`Df.Harness.Perf.AntigravityTimesheetAnalyzer.AntigravityTimesheetAnalyzer.__build_hooks_section()`
	# @used-by :meth:`Df.Harness.Perf.TelemetryBackfillCli.TelemetryBackfillCli.__match_hooks()`
	# @used-by :meth:`Df.Harness.Perf.TimesheetBuilder.TimesheetBuilder.__load_hook_timings()`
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
