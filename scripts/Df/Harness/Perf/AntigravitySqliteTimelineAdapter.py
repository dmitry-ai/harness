# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from Df.Harness.lib.ag_wire import dfh_wire_fields
from Df.Harness.lib.trace_common import dfh_open_readonly_sqlite
import sqlite3
# 2026-12-07 "Implement hook timing log repository and SQLite millisecond timeline adapter": https://github.com/dmitry-ai/harness/issues/562
class AntigravitySqliteTimelineAdapter:
	__TS_FIELDS = {1: 'created', 6: 'started', 8: 'completed'}
	# @used-by :meth:`Df.Harness.Completion.JournalReconciler.JournalReconciler.__resolve_sqlite_delivery_timing()`
	# @used-by :meth:`Df.Harness.Perf.TimesheetBuilder.TimesheetBuilder.build()`
	# @used-by :meth:`test_perf_sqlite_and_hook_telemetry.PerfSqliteAndHookTelemetryTests.test_03_sqlite_timeline_adapter_decodes_milliseconds_hook_decisions_and_degrades_cleanly()`
	def __init__(self, db_path: str | Path | None) -> None:
		self.__db_path = Path(db_path).resolve() if None is not db_path else None
	# @used-by :meth:`AntigravitySqliteTimelineAdapter.__decode_metadata()`
	@staticmethod
	def __apply_meta_field(f_no: int, val: bytes, state: dict[str, Any]) -> None:
		ts_key = AntigravitySqliteTimelineAdapter.__TS_FIELDS.get(f_no)
		if None is not ts_key:
			state[ts_key] = AntigravitySqliteTimelineAdapter.__decode_timestamp(val)
		elif 26 == f_no:
			state['done_ts'] = AntigravitySqliteTimelineAdapter.__decode_status_done(val) or state['done_ts']
		elif 34 == f_no:
			item = AntigravitySqliteTimelineAdapter.__decode_hook_decision(val)
			if None is not item:
				state['decisions'].append(item)
	# @used-by :meth:`AntigravitySqliteTimelineAdapter.__apply_meta_field()`
	@staticmethod
	def __decode_hook_decision(blob: bytes) -> dict[str, Any] | None:
		dec, reason = ('', '')
		try:
			for f_no, kind, val in dfh_wire_fields(blob):
				if 4 == f_no and 2 == kind:
					dec = val.decode('utf-8', 'replace').strip()
				elif 5 == f_no and 2 == kind:
					reason = val.decode('utf-8', 'replace').strip()
		except (IndexError, TypeError, ValueError):
			dec = ''
		r: dict[str, Any] | None = None
		if dec:
			r = {'decision': dec, 'reason': reason} if reason else {'decision': dec}
		return r
	# @used-by :meth:`AntigravitySqliteTimelineAdapter.read_steps()`
	@staticmethod
	def __decode_metadata(blob: bytes | None) -> dict[str, Any]:
		state: dict[str, Any] = {'completed': None, 'created': None, 'decisions': [], 'done_ts': None, 'started': None}
		if isinstance(blob, (bytes, bytearray)) and blob:
			try:
				fields = dfh_wire_fields(bytes(blob))
			except (IndexError, TypeError, ValueError):
				fields = []
			for f_no, kind, val in fields:
				if 2 == kind:
					AntigravitySqliteTimelineAdapter.__apply_meta_field(f_no, val, state)
		return AntigravitySqliteTimelineAdapter.__format_meta(state['created'], state['started'], state['completed'] or state['done_ts'], state['decisions'])
	# @used-by :meth:`AntigravitySqliteTimelineAdapter.__apply_meta_field()`
	@staticmethod
	def __decode_status_done(blob: bytes) -> tuple[float, str] | None:
		r: tuple[float, str] | None = None
		try:
			for sf_no, s_kind, s_val in dfh_wire_fields(blob):
				if 1 == sf_no and 2 == s_kind:
					found = AntigravitySqliteTimelineAdapter.__decode_status_item(s_val)
					if None is not found:
						r = found
		except (IndexError, TypeError, ValueError):
			r = None
		return r
	# @used-by :meth:`AntigravitySqliteTimelineAdapter.__decode_status_done()`
	@staticmethod
	def __decode_status_item(blob: bytes) -> tuple[float, str] | None:
		st_code, ts_val = (None, None)
		for x_no, x_kind, x_val in dfh_wire_fields(blob):
			if 1 == x_no and 0 == x_kind:
				st_code = int(x_val)
			elif 2 == x_no and 2 == x_kind:
				ts_val = AntigravitySqliteTimelineAdapter.__decode_timestamp(x_val)
		return ts_val if 3 == st_code else None
	# @used-by :meth:`AntigravitySqliteTimelineAdapter.__apply_meta_field()`
	# @used-by :meth:`AntigravitySqliteTimelineAdapter.__decode_status_item()`
	@staticmethod
	def __decode_timestamp(blob: bytes) -> tuple[float, str] | None:
		secs, nanos = (0, 0)
		try:
			for f_no, kind, val in dfh_wire_fields(blob):
				if 1 == f_no and 0 == kind:
					secs = int(val)
				elif 2 == f_no and 0 == kind:
					nanos = int(val)
		except (IndexError, TypeError, ValueError):
			secs = 0
		r: tuple[float, str] | None = None
		if 0 < secs:
			dt = datetime.fromtimestamp(secs, tz=timezone.utc) + timedelta(microseconds=nanos // 1000)
			r = (secs + (nanos / 1_000_000_000.0), dt.isoformat(timespec='milliseconds').replace('+00:00', 'Z'))
		return r
	# @used-by :meth:`AntigravitySqliteTimelineAdapter.__decode_metadata()`
	@staticmethod
	def __format_meta(created: tuple[float, str] | None, started: tuple[float, str] | None, completed: tuple[float, str] | None, decisions: list[dict[str, Any]]) -> dict[str, Any]:
		c_ep, c_iso = created if None is not created else (None, None)
		s_ep, s_iso = started if None is not started else (None, None)
		e_ep, e_iso = completed if None is not completed else (None, None)
		dur = round(max(0.0, e_ep - c_ep), 3) if None is not c_ep and None is not e_ep else None
		return {'created_at': c_iso, 'created_epoch': c_ep, 'started_at': s_iso, 'started_epoch': s_ep, 'completed_at': e_iso, 'completed_epoch': e_ep, 'duration_s': dur, 'hook_decisions': decisions}
	# @used-by :meth:`AntigravitySqliteTimelineAdapter.read_steps()`
	@staticmethod
	def __has_metadata_column(conn: sqlite3.Connection) -> bool:
		cols = {row[1] for row in conn.execute('PRAGMA table_info(steps)').fetchall()}
		return 'metadata' in cols
	# @used-by :meth:`AntigravitySqliteTimelineAdapter.turn_bounds()`
	# @used-by :meth:`Df.Harness.Perf.TimesheetBuilder.TimesheetBuilder.build()`
	# @used-by :meth:`test_perf_sqlite_and_hook_telemetry.PerfSqliteAndHookTelemetryTests.test_03_sqlite_timeline_adapter_decodes_milliseconds_hook_decisions_and_degrades_cleanly()`
	def read_steps(self, *, start_step: int | None=None, end_step: int | None=None) -> dict[int, dict[str, Any]]:
		r: dict[int, dict[str, Any]] = {}
		if None is not self.__db_path and self.__db_path.is_file():
			try:
				with dfh_open_readonly_sqlite(self.__db_path) as conn:
					if AntigravitySqliteTimelineAdapter.__has_metadata_column(conn):
						for idx, stype, status, blob in conn.execute('SELECT idx, step_type, status, metadata FROM steps ORDER BY idx'):
							i = int(idx)
							if (None is start_step or i >= start_step) and (None is end_step or i <= end_step):
								r[i] = {'step_index': i, 'step_type': int(stype), 'status': int(status), **AntigravitySqliteTimelineAdapter.__decode_metadata(blob)}
			except (OSError, sqlite3.Error):
				r = {}
		return r
	# @used-by :meth:`Df.Harness.Completion.JournalReconciler.JournalReconciler.__resolve_sqlite_delivery_timing()`
	# @used-by :meth:`Df.Harness.Perf.TimesheetBuilder.TimesheetBuilder.build()`
	@staticmethod
	def resolve_conversation_db(trace_path: Path | None, conversation_id: str | None, *, summary_db: Path | None=None, backend_dir: Path | None=None) -> Path | None:
		cid = str(conversation_id or '').strip()
		r: Path | None = None
		if cid:
			cands: list[Path] = []
			if None is not backend_dir:
				cands.append(Path(backend_dir) / 'conversations' / f'{cid}.db')
			if None is not summary_db:
				cands.append(Path(summary_db).resolve().parent / 'conversations' / f'{cid}.db')
			if None is not trace_path:
				tp = Path(trace_path).resolve()
				if 5 <= len(tp.parents) and 'brain' == tp.parents[3].name:
					cands.append(tp.parents[4] / 'conversations' / f'{cid}.db')
			r = next((cand.resolve() for cand in cands if cand.is_file()), None)
		return r
	# @used-by :meth:`Df.Harness.Completion.JournalReconciler.JournalReconciler.__resolve_sqlite_delivery_timing()`
	# @used-by :meth:`test_perf_sqlite_and_hook_telemetry.PerfSqliteAndHookTelemetryTests.test_03_sqlite_timeline_adapter_decodes_milliseconds_hook_decisions_and_degrades_cleanly()`
	def turn_bounds(self, start_step: int, end_step: int) -> dict[str, Any] | None:
		steps = self.read_steps(start_step=start_step, end_step=end_step)
		s_rec, e_rec = (steps.get(int(start_step)), steps.get(int(end_step)))
		r: dict[str, Any] | None = None
		if None is not s_rec and None is not e_rec:
			s_ep, s_iso = (s_rec.get('created_epoch'), s_rec.get('created_at'))
			e_ep = e_rec.get('completed_epoch') if None is not e_rec.get('completed_epoch') else e_rec.get('created_epoch')
			e_iso = e_rec.get('completed_at') if None is not e_rec.get('completed_at') else e_rec.get('created_at')
			if None is not e_iso:
				dur = round(max(0.0, e_ep - s_ep), 3) if None is not s_ep and None is not e_ep else None
				r = {'start_utc': s_iso, 'start_epoch': s_ep, 'completed_utc': e_iso, 'completed_epoch': e_ep, 'duration_s': dur}
		return r
