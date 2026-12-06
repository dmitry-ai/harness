# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
# 2026-12-07 "Implement hook timing log repository and SQLite millisecond timeline adapter": https://github.com/dmitry-ai/harness/issues/562
from Df.Harness.Perf.AntigravitySqliteTimelineAdapter import AntigravitySqliteTimelineAdapter
from Df.Harness.Perf.AntigravityTimesheetAnalyzer import AntigravityTimesheetAnalyzer
from Df.Harness.Perf.CodexTimesheetAnalyzer import CodexTimesheetAnalyzer
from Df.Harness.Perf.HookTimingLogRepository import HookTimingLogRepository
from Df.Harness.Perf.TimesheetCommon import TimesheetCommon
import json
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
class TimesheetBuilder:
	# 2026-12-07 "Implement hook timing log repository and SQLite millisecond timeline adapter": https://github.com/dmitry-ai/harness/issues/562
	# @used-by :func:`agent_tools.perf.timesheet.build_timesheet()`
	# @used-by :meth:`TimesheetBuilder.run_cli()`
	# @used-by :meth:`test_df_harness_s11_wave2b.DfHarnessS11Wave2bTests.test_perf_and_test_runner_classes()`
	# @used-by :meth:`test_df_harness_s11_wave2b_meta.DfHarnessS11Wave2bMetaTests.test_perf_classes_profile_and_build_timesheets()`
	# @used-by :meth:`test_perf_sqlite_and_hook_telemetry.PerfSqliteAndHookTelemetryTests.test_04_timesheet_builder_joins_sqlite_milliseconds_and_hook_timings_including_post_reply_stop()`
	def __init__(self, trace_path: str | Path, *, conversation_id: str | None=None, summary_db: str | Path | None=None, conversation_db: str | Path | None=None, timing_store_dir: str | Path | None=None, turn_start_step: int | None=None, turn_end_step: int | None=None, top_gaps_limit: int=10) -> None:
		self.__trace_path = Path(trace_path).resolve()
		self.__conversation_id = conversation_id
		self.__summary_db = summary_db
		self.__conversation_db = conversation_db
		self.__timing_store_dir = timing_store_dir
		self.__turn_start_step = turn_start_step
		self.__turn_end_step = turn_end_step
		self.__top_gaps_limit = top_gaps_limit
	# @used-by :func:`agent_tools.perf.timesheet.build_timesheet()`
	# @used-by :meth:`TimesheetBuilder.run_cli()`
	# @used-by :meth:`test_df_harness_s11_wave2b.DfHarnessS11Wave2bTests.test_perf_and_test_runner_classes()`
	# @used-by :meth:`test_df_harness_s11_wave2b_meta.DfHarnessS11Wave2bMetaTests.test_perf_classes_profile_and_build_timesheets()`
	# @used-by :meth:`test_perf_sqlite_and_hook_telemetry.PerfSqliteAndHookTelemetryTests.test_04_timesheet_builder_joins_sqlite_milliseconds_and_hook_timings_including_post_reply_stop()`
	def build(self) -> dict[str, Any]:
		digest, all_rows = TimesheetCommon(self.__trace_path).load_jsonl_rows()
		surface = TimesheetBuilder.__detect_surface(all_rows)
		cid = TimesheetBuilder.__infer_conversation_id(surface, all_rows, self.__trace_path, self.__conversation_id)
		rows = TimesheetBuilder.__slice_rows(surface, all_rows, self.__turn_start_step, self.__turn_end_step)
		if 'codex' == surface:
			body = CodexTimesheetAnalyzer(rows, top_gaps_limit=self.__top_gaps_limit).analyze()
		else:
			sdb = Path(self.__summary_db) if self.__summary_db else None
			u_ts, m_ts = TimesheetCommon.read_summary_timestamps(sdb, cid)
			# 2026-12-07 "Implement hook timing log repository and SQLite millisecond timeline adapter": https://github.com/dmitry-ai/harness/issues/562
			conv_db = Path(self.__conversation_db) if self.__conversation_db else AntigravitySqliteTimelineAdapter.resolve_conversation_db(self.__trace_path, cid, summary_db=sdb)
			sqlite_steps = AntigravitySqliteTimelineAdapter(conv_db).read_steps() if None is not conv_db else {}
			hook_timings = self.__load_hook_timings(cid, all_rows, rows, sqlite_steps)
			body = AntigravityTimesheetAnalyzer(rows, last_user_ts=u_ts, last_mod_ts=m_ts, top_gaps_limit=self.__top_gaps_limit, sqlite_steps=sqlite_steps, hook_timings=hook_timings).analyze()
		return {'schema_version': 1, 'valid': True, 'surface': surface, 'conversation_id': cid, 'trace_file': self.__trace_path.as_posix(), 'trace_sha256': digest, 'step_count': len(rows), 'slice': {'start_step': self.__turn_start_step, 'end_step': self.__turn_end_step}, **body}
	# @used-by :meth:`TimesheetBuilder.build()`
	@staticmethod
	def __detect_surface(rows: list[dict[str, Any]]) -> str:
		first = rows[0] if rows else {}
		return 'codex' if 'session_meta' == first.get('type') or ('timestamp' in first and 'payload' in first) else 'antigravity'
	# 2026-12-07 "Implement hook timing log repository and SQLite millisecond timeline adapter": https://github.com/dmitry-ai/harness/issues/562
	# @used-by :meth:`TimesheetBuilder.__load_hook_timings()`
	@staticmethod
	def __hook_time_window(all_rows: list[dict[str, Any]], rows: list[dict[str, Any]], sqlite_steps: dict[int, dict[str, Any]], turn_end_step: int | None) -> tuple[float | None, float | None]:
		t_start = TimesheetBuilder.__row_epoch(rows[0], sqlite_steps) if rows else None
		t_end = TimesheetBuilder.__row_epoch(rows[-1], sqlite_steps, end=True) if rows else None
		if None is t_start:
			r: tuple[float | None, float | None] = (None, None)
		else:
			nxt_ep = TimesheetBuilder.__next_step_epoch(all_rows, rows[-1], sqlite_steps, turn_end_step)
			win_end = nxt_ep if None is not nxt_ep else (t_end + 60.0 if None is not t_end else None)
			r = (t_start - 15.0, win_end)
		return r
	# @used-by :meth:`TimesheetBuilder.build()`
	@staticmethod
	def __infer_conversation_id(surface: str, rows: list[dict[str, Any]], trace_path: Path, explicit: str | None) -> str | None:
		if explicit:
			r: str | None = explicit
		elif 'codex' == surface:
			meta = next((row.get('payload') for row in rows if 'session_meta' == row.get('type') and isinstance(row.get('payload'), dict)), {})
			r = meta.get('id') if isinstance(meta.get('id'), str) else None
		elif 'logs' == trace_path.parent.name and '.system_generated' == trace_path.parent.parent.name:
			r = trace_path.parent.parent.parent.name
		else:
			r = None
		return r
	# 2026-12-07 "Implement hook timing log repository and SQLite millisecond timeline adapter": https://github.com/dmitry-ai/harness/issues/562
	# @used-by :meth:`TimesheetBuilder.build()`
	def __load_hook_timings(self, cid: str | None, all_rows: list[dict[str, Any]], rows: list[dict[str, Any]], sqlite_steps: dict[int, dict[str, Any]]) -> dict[str, Any]:
		if not cid:
			recs: list[dict[str, Any]] = []
		else:
			win_start, win_end = TimesheetBuilder.__hook_time_window(all_rows, rows, sqlite_steps, self.__turn_end_step)
			recs = HookTimingLogRepository(self.__timing_store_dir).query(conversation_id=cid, start_ts=win_start, end_ts=win_end)
		return HookTimingLogRepository.summarize(recs)
	# 2026-12-07 "Implement hook timing log repository and SQLite millisecond timeline adapter": https://github.com/dmitry-ai/harness/issues/562
	# @used-by :meth:`TimesheetBuilder.__hook_time_window()`
	@staticmethod
	def __next_step_epoch(all_rows: list[dict[str, Any]], last_row: dict[str, Any], sqlite_steps: dict[int, dict[str, Any]], turn_end_step: int | None) -> float | None:
		r: float | None = None
		last_i = last_row.get('step_index')
		if None is not turn_end_step and isinstance(last_i, int):
			nxt_row = next((x for x in all_rows if isinstance(x.get('step_index'), int) and int(x['step_index']) > last_i), None)
			if None is not nxt_row:
				r = TimesheetBuilder.__row_epoch(nxt_row, sqlite_steps)
		return r
	# @used-by :meth:`TimesheetBuilder.__hook_time_window()`
	# @used-by :meth:`TimesheetBuilder.__next_step_epoch()`
	@staticmethod
	def __row_epoch(row: dict[str, Any], sqlite_steps: dict[int, dict[str, Any]], *, end: bool=False) -> float | None:
		idx = row.get('step_index')
		sq = sqlite_steps.get(idx) if isinstance(idx, int) else None
		ep = sq.get('completed_epoch' if end else 'created_epoch') if None is not sq else None
		return ep if None is not ep else TimesheetCommon.parse_iso_ts(row.get('created_at'))
	# @used-by :meth:`TimesheetBuilder.build()`
	@staticmethod
	def __slice_rows(surface: str, rows: list[dict[str, Any]], start_step: int | None, end_step: int | None) -> list[dict[str, Any]]:
		if None is start_step and None is end_step:
			r = rows
		elif 'codex' == surface:
			lo = max(0, int(start_step)) if None is not start_step else 0
			hi = int(end_step) + 1 if None is not end_step else len(rows)
			r = rows[lo:hi]
		else:
			r = [row for pos, row in enumerate(rows) if (None is start_step or int(row.get('step_index', pos)) >= start_step) and (None is end_step or int(row.get('step_index', pos)) <= end_step)]
		return r
	# @used-by :func:`agent_tools.perf.timesheet.run_perf_timesheet_cli()`
	# @used-by :meth:`test_df_harness_s11_wave2b_perf_runner_cov.DfHarnessS11Wave2bPerfRunnerCovTests.test_perf_analyzers_and_timesheet_cli()`
	@staticmethod
	def run_cli(args) -> dict[str, Any]:
		src = TimesheetCommon.resolve_trace_source(trace=args.trace, conversation=args.conversation, project=args.project, journal_step=args.journal_step, instance=args.instance, platform=args.platform, summary_db=args.summary_db, turn_start_step=args.turn_start_step)
		# 2026-12-07 "Implement hook timing log repository and SQLite millisecond timeline adapter": https://github.com/dmitry-ai/harness/issues/562
		report = TimesheetBuilder(src['trace_path'], conversation_id=src['conversation_id'], summary_db=src['summary_db'], conversation_db=getattr(args, 'conversation_db', None), timing_store_dir=getattr(args, 'timing_store', None), turn_start_step=src['turn_start_step'], turn_end_step=args.turn_end_step, top_gaps_limit=args.top_gaps).build()
		if None is not args.output:
			out_p = Path(args.output).resolve()
			out_p.parent.mkdir(parents=True, exist_ok=True)
			out_p.write_text(json.dumps(report, ensure_ascii=False, indent='\t') + '\n', encoding='utf-8')
			report['output_file'] = out_p.as_posix()
		return report
