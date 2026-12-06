# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections import Counter
from typing import Any
from Df.Core.lib.array.first import df_first, df_last
# 2026-12-07 "Implement hook timing log repository and SQLite millisecond timeline adapter": https://github.com/dmitry-ai/harness/issues/562
from Df.Harness.Perf.HookTimingLogRepository import HookTimingLogRepository
from Df.Harness.Perf.TimesheetCommon import TimesheetCommon
from Df.Harness.lib.platform import dfh_timesheet_add_cat
from agent_tools.platforms.trace_common import parse_tool_args
import re
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
class AntigravityTimesheetAnalyzer:
	__BG_DONE_RE = re.compile(r'sender=(\S+)\b[\s\S]*?Task id "([^"]+)" finished with result:')
	__BG_LAUNCH_RE = re.compile(r'Tool is running as a background task with task id:\s*(\S+)')
	__COMPLETED_AT_RE = re.compile(r'Completed At:\s*(\S+)')
	__CREATED_AT_RE = re.compile(r'Created At:\s*(\S+)')
	__ERR_RE = re.compile(r'Encountered error in step execution|failed to read file|cannot find the file|Command exited with code [1-9]', re.I)
	__TRUNC_RE = re.compile(r"tool's output was truncated|truncated due to being too long", re.I)
	# 2026-12-07 "Implement hook timing log repository and SQLite millisecond timeline adapter": https://github.com/dmitry-ai/harness/issues/562
	# @used-by :func:`agent_tools.perf.timesheet_ag.analyze_antigravity_rows()`
	# @used-by :meth:`Df.Harness.Perf.TimesheetBuilder.TimesheetBuilder.build()`
	# @used-by :meth:`test_df_harness_s11_wave2b.DfHarnessS11Wave2bTests.test_perf_and_test_runner_classes()`
	# @used-by :meth:`test_df_harness_s11_wave2b_meta.DfHarnessS11Wave2bMetaTests.test_perf_classes_profile_and_build_timesheets()`
	# @used-by :meth:`test_df_harness_s11_wave2b_perf_runner_cov.DfHarnessS11Wave2bPerfRunnerCovTests.test_perf_analyzers_and_timesheet_cli()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tail_cov.DfHarnessS11Wave2bTailCovTests.test_perf_ag_timesheet_and_parallel_runner_timeout()`
	def __init__(self, rows: list[dict[str, Any]], *, last_user_ts: str | None=None, last_mod_ts: str | None=None, top_gaps_limit: int=10, sqlite_steps: dict[int, dict[str, Any]] | None=None, hook_timings: dict[str, Any] | None=None) -> None:
		self.__rows = rows
		self.__last_user_ts = last_user_ts
		self.__last_mod_ts = last_mod_ts
		self.__top_gaps_limit = top_gaps_limit
		self.__sqlite_steps = sqlite_steps or {}
		self.__hook_timings = hook_timings
	# @used-by :func:`agent_tools.perf.timesheet_ag.analyze_antigravity_rows()`
	# @used-by :meth:`Df.Harness.Perf.TimesheetBuilder.TimesheetBuilder.build()`
	# @used-by :meth:`test_df_harness_s11_wave2b.DfHarnessS11Wave2bTests.test_perf_and_test_runner_classes()`
	# @used-by :meth:`test_df_harness_s11_wave2b_meta.DfHarnessS11Wave2bMetaTests.test_perf_classes_profile_and_build_timesheets()`
	# @used-by :meth:`test_df_harness_s11_wave2b_perf_runner_cov.DfHarnessS11Wave2bPerfRunnerCovTests.test_perf_analyzers_and_timesheet_cli()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tail_cov.DfHarnessS11Wave2bTailCovTests.test_perf_ag_timesheet_and_parallel_runner_timeout()`
	def analyze(self) -> dict[str, Any]:
		# 2026-12-07 "Implement hook timing log repository and SQLite millisecond timeline adapter": https://github.com/dmitry-ai/harness/issues/562
		st = AntigravityTimesheetAnalyzer.__init_ag_state(self.__sqlite_steps)
		done_map = AntigravityTimesheetAnalyzer.__bg_match_records(self.__rows, self.__sqlite_steps)
		for idx, row in enumerate(self.__rows):
			rtype = row.get('type')
			if 'PLANNER_RESPONSE' == rtype:
				AntigravityTimesheetAnalyzer.__process_planner_step(idx, row, self.__rows, done_map, st)
			elif 'CHECKPOINT' == rtype:
				AntigravityTimesheetAnalyzer.__record_checkpoint(idx, row, self.__rows, st)
			else:
				AntigravityTimesheetAnalyzer.__record_generic_step(idx, row, st)
		return AntigravityTimesheetAnalyzer.__build_ag_result(self.__rows, st, self.__last_user_ts, self.__last_mod_ts, self.__top_gaps_limit, self.__hook_timings)
	# 2026-12-07 "Implement hook timing log repository and SQLite millisecond timeline adapter": https://github.com/dmitry-ai/harness/issues/562
	# @used-by :meth:`AntigravityTimesheetAnalyzer.__build_ag_result()`
	@staticmethod
	def __ag_timestamps(rows: list[dict[str, Any]], last_user_ts: str | None, last_mod_ts: str | None, sqlite_steps: dict[int, dict[str, Any]]) -> dict[str, Any]:
		ts_vals = [t for r in rows if None is not (t := AntigravityTimesheetAnalyzer.__step_created_ts(r, sqlite_steps))]
		t_start, t_last, t_mod = (df_first(ts_vals), df_last(ts_vals), TimesheetCommon.parse_iso_ts(last_mod_ts))
		first_row, last_row = (df_first(rows), df_last(rows))
		sq_last = AntigravityTimesheetAnalyzer.__sqlite_row(last_row, sqlite_steps) or {}
		has_sq = any((None is not (AntigravityTimesheetAnalyzer.__sqlite_row(r, sqlite_steps) or {}).get('created_epoch') for r in rows))
		return {'source': 'sqlite_steps_metadata' if has_sq else 'transcript_jsonl', 'start_utc': AntigravityTimesheetAnalyzer.__step_iso(first_row, sqlite_steps), 'last_step_start_utc': AntigravityTimesheetAnalyzer.__step_iso(last_row, sqlite_steps), 'last_step_completed_utc': sq_last.get('completed_at'), 'db_last_user_input_time': last_user_ts, 'last_modified_utc': last_mod_ts, 'total_span_to_last_step_s': AntigravityTimesheetAnalyzer.__span_s(t_start, t_last), 'total_span_to_last_modified_s': AntigravityTimesheetAnalyzer.__span_s(t_start, t_mod), 'exact_span_s': AntigravityTimesheetAnalyzer.__span_s(t_start, sq_last.get('completed_epoch'))}
	# 2026-12-07 "Implement hook timing log repository and SQLite millisecond timeline adapter": https://github.com/dmitry-ai/harness/issues/562
	# @used-by :meth:`AntigravityTimesheetAnalyzer.analyze()`
	@staticmethod
	def __bg_match_records(rows: list[dict[str, Any]], sqlite_steps: dict[int, dict[str, Any]]) -> dict[str, dict[str, Any]]:
		done_map: dict[str, dict[str, Any]] = {}
		for row in rows:
			if 'SYSTEM_MESSAGE' == row.get('type'):
				content = str(row.get('content') or '')
				m = AntigravityTimesheetAnalyzer.__BG_DONE_RE.search(content)
				if None is not m:
					done_map[m.group(1)] = {'done_step': row.get('step_index'), 'done_ts': AntigravityTimesheetAnalyzer.__step_created_ts(row, sqlite_steps), 'content': content}
		return done_map
	# 2026-12-07 "Implement hook timing log repository and SQLite millisecond timeline adapter": https://github.com/dmitry-ai/harness/issues/562
	# @used-by :meth:`AntigravityTimesheetAnalyzer.analyze()`
	@staticmethod
	def __build_ag_result(rows: list[dict[str, Any]], st: dict[str, Any], last_user_ts: str | None, last_mod_ts: str | None, top_gaps_limit: int, hook_timings: dict[str, Any] | None) -> dict[str, Any]:
		cold_n = sum((1 for s in st['switches'] if s['cold_cache']))
		net_tests = round(st['sync_test_s'] + sum((b['idle_wait_s'] for b in st['bg_waits'])), 3)
		return {
			'timestamps': AntigravityTimesheetAnalyzer.__ag_timestamps(rows, last_user_ts, last_mod_ts, st['sqlite_steps']),
			'models': {'planner_steps_by_model': dict(sorted(st['model_steps'].items())), 'model_switches': st['switches'], 'cold_switch_count': cold_n, 'cold_switch_uncached_input_tokens': st['cold_tokens'], 'same_model_cache_misses': st['same_misses'], 'peak_context_tokens': st['peak_tokens'], 'peak_context_step': st['peak_step']},
			'tokens': {'fresh_input_tokens': st['tokens']['fresh_input_tokens'], 'cache_read_tokens': st['tokens']['cache_read_tokens'], 'output_tokens': st['tokens']['output_tokens'], 'plan_mode_output_tokens': st['plan_tokens'], 'unreported_records': st['unreported']},
			'checkpoints': st['checkpoints'],
			'tools': {'tool_calls_total': sum(st['tools'].values()), 'tool_calls_by_name': dict(sorted(st['tools'].items(), key=lambda kv: (-kv[1], kv[0]))), 'error_results_count': st['errors'], 'truncated_outputs': st['truncated']},
			'commands': {'categories': dict(sorted(st['cats'].items())), 'bg_test_waits': st['bg_waits'], 'net_wall_time_blocked_on_tests_s': net_tests},
			'hooks': AntigravityTimesheetAnalyzer.__build_hooks_section(rows, st['sqlite_steps'], hook_timings),
			'top_gaps': TimesheetCommon.compute_top_gaps(st['events'], limit=top_gaps_limit),
		}
	# 2026-12-07 "Implement hook timing log repository and SQLite millisecond timeline adapter": https://github.com/dmitry-ai/harness/issues/562
	# @used-by :meth:`AntigravityTimesheetAnalyzer.__build_ag_result()`
	@staticmethod
	def __build_hooks_section(rows: list[dict[str, Any]], sqlite_steps: dict[int, dict[str, Any]], hook_timings: dict[str, Any] | None) -> dict[str, Any]:
		base = hook_timings if None is not hook_timings else HookTimingLogRepository.summarize([])
		sq_total, sq_by_step = AntigravityTimesheetAnalyzer.__sqlite_hook_decisions(rows, sqlite_steps)
		return {**base, 'sqlite_hook_decisions_total': sq_total, 'sqlite_hook_decisions_by_step': sq_by_step}
	# 2026-12-07 "Implement hook timing log repository and SQLite millisecond timeline adapter": https://github.com/dmitry-ai/harness/issues/562
	# @used-by :meth:`AntigravityTimesheetAnalyzer.__record_tool_call()`
	@staticmethod
	def __command_wall_and_bg(idx: int, tool_pos: int, rows: list[dict[str, Any]], cmd: str, done_map: dict[str, dict[str, Any]], sqlite_steps: dict[int, dict[str, Any]]) -> tuple[float, dict[str, Any] | None]:
		call_step, call_ts, res_idx = (rows[idx].get('step_index'), AntigravityTimesheetAnalyzer.__step_created_ts(rows[idx], sqlite_steps), idx + 1 + tool_pos)
		nxt = rows[res_idx] if res_idx < len(rows) and 'GENERIC' == rows[res_idx].get('type') else None
		nxt_txt = str(nxt.get('content') or '') if nxt else ''
		m_bg = AntigravityTimesheetAnalyzer.__BG_LAUNCH_RE.search(nxt_txt)
		return AntigravityTimesheetAnalyzer.__resolve_bg_wait(res_idx, rows, call_step, call_ts, m_bg.group(1), cmd, done_map, sqlite_steps) if None is not m_bg else (AntigravityTimesheetAnalyzer.__sync_generic_dur(call_ts, nxt, nxt_txt, sqlite_steps), None)
	# @used-by :meth:`AntigravityTimesheetAnalyzer.__resolve_bg_wait()`
	@staticmethod
	def __extract_step_end_ts(row: dict[str, Any], sqlite_steps: dict[int, dict[str, Any]]) -> float | None:
		sq = AntigravityTimesheetAnalyzer.__sqlite_row(row, sqlite_steps)
		if None is not sq and None is not sq.get('completed_epoch'):
			r: float | None = sq['completed_epoch']
		else:
			matches = AntigravityTimesheetAnalyzer.__COMPLETED_AT_RE.findall(str(row.get('content') or ''))
			r = TimesheetCommon.parse_iso_ts(matches[-1]) if matches else AntigravityTimesheetAnalyzer.__step_created_ts(row, sqlite_steps)
		return r
	# 2026-12-07 "Implement hook timing log repository and SQLite millisecond timeline adapter": https://github.com/dmitry-ai/harness/issues/562
	# @used-by :meth:`AntigravityTimesheetAnalyzer.analyze()`
	@staticmethod
	def __init_ag_state(sqlite_steps: dict[int, dict[str, Any]]) -> dict[str, Any]:
		return {'cats': {}, 'bg_waits': [], 'checkpoints': [], 'cold_tokens': 0, 'errors': 0, 'events': [], 'last_model': None, 'model_steps': Counter(), 'plan_tokens': 0, 'peak_step': None, 'peak_tokens': 0, 'same_misses': [], 'sqlite_steps': sqlite_steps, 'switches': [], 'sync_test_s': 0.0, 'tokens': Counter(), 'tools': Counter(), 'truncated': [], 'unreported': 0}
	# @used-by :meth:`AntigravityTimesheetAnalyzer.analyze()`
	@staticmethod
	def __process_planner_step(idx: int, row: dict[str, Any], rows: list[dict[str, Any]], done_map: dict[str, dict[str, Any]], st: dict[str, Any]) -> None:
		step_idx, model = (int(row.get('step_index', idx)), str(row.get('model') or 'unknown'))
		st['model_steps'][model] += 1
		AntigravityTimesheetAnalyzer.__record_tokens_and_switches(step_idx, row, model, st)
		calls = [c for c in (row.get('tool_calls') or ()) if isinstance(c, dict)]
		for tpos, call in enumerate(calls):
			AntigravityTimesheetAnalyzer.__record_tool_call(idx, tpos, call, rows, done_map, st)
		if any(('exit_plan_mode' == c.get('name') for c in calls)) and isinstance(row.get('output_tokens'), int):
			st['plan_tokens'] += row['output_tokens']
		summary = ', '.join((str(c.get('name')) for c in calls)) or 'final_or_text'
		# 2026-12-07 "Implement hook timing log repository and SQLite millisecond timeline adapter": https://github.com/dmitry-ai/harness/issues/562
		st['events'].append((step_idx, AntigravityTimesheetAnalyzer.__step_created_ts(row, st['sqlite_steps']), 'PLANNER_RESPONSE', model, summary))
	# @used-by :meth:`AntigravityTimesheetAnalyzer.analyze()`
	@staticmethod
	def __record_checkpoint(idx: int, row: dict[str, Any], rows: list[dict[str, Any]], st: dict[str, Any]) -> None:
		# 2026-12-07 "Implement hook timing log repository and SQLite millisecond timeline adapter": https://github.com/dmitry-ai/harness/issues/562
		t0 = AntigravityTimesheetAnalyzer.__step_created_ts(row, st['sqlite_steps'])
		t1 = AntigravityTimesheetAnalyzer.__step_created_ts(rows[idx + 1], st['sqlite_steps']) if idx + 1 < len(rows) else None
		dur = round(max(0.0, t1 - t0), 3) if None is not t0 and None is not t1 else None
		in_t = row.get('input_tokens') if isinstance(row.get('input_tokens'), int) else 0
		cr_t = row.get('cache_read_tokens') if isinstance(row.get('cache_read_tokens'), int) else 0
		ctx = in_t + cr_t
		if ctx > st['peak_tokens']:
			st['peak_tokens'], st['peak_step'] = (ctx, int(row.get('step_index', idx)))
		st['checkpoints'].append({'step': int(row.get('step_index', idx)), 'at': row.get('created_at'), 'dur_s': dur, 'pre_step_tokens': ctx or None})
		st['events'].append((int(row.get('step_index', idx)), t0, 'CHECKPOINT', None, 'context_compaction'))
	# @used-by :meth:`AntigravityTimesheetAnalyzer.analyze()`
	@staticmethod
	def __record_generic_step(idx: int, row: dict[str, Any], st: dict[str, Any]) -> None:
		content, step_idx = (str(row.get('content') or ''), int(row.get('step_index', idx)))
		if AntigravityTimesheetAnalyzer.__ERR_RE.search(content):
			st['errors'] += 1
		if AntigravityTimesheetAnalyzer.__TRUNC_RE.search(content) or 15000 <= len(content):
			st['truncated'].append({'step': step_idx, 'chars': len(content), 'truncated_marker': bool(AntigravityTimesheetAnalyzer.__TRUNC_RE.search(content))})
		first_ln = content.splitlines()[0] if content.splitlines() else ''
		# 2026-12-07 "Implement hook timing log repository and SQLite millisecond timeline adapter": https://github.com/dmitry-ai/harness/issues/562
		st['events'].append((step_idx, AntigravityTimesheetAnalyzer.__step_created_ts(row, st['sqlite_steps']), str(row.get('type') or 'GENERIC'), None, first_ln))
	# @used-by :meth:`AntigravityTimesheetAnalyzer.__record_tokens_and_switches()`
	@staticmethod
	def __record_model_switch(step_idx: int, model: str, in_t: int, cr_t: int, st: dict[str, Any]) -> None:
		prev = st['last_model']
		if None is not prev and model != prev:
			cold = 0 == cr_t
			st['switches'].append({'step': step_idx, 'from_model': prev, 'to_model': model, 'cold_cache': cold, 'input_tokens': in_t, 'cache_read_tokens': cr_t})
			if cold:
				st['cold_tokens'] += in_t
		elif None is not prev and model == prev and 0 == cr_t:
			st['same_misses'].append({'step': step_idx, 'model': model, 'input_tokens': in_t})
	# @used-by :meth:`AntigravityTimesheetAnalyzer.__process_planner_step()`
	@staticmethod
	def __record_tokens_and_switches(step_idx: int, row: dict[str, Any], model: str, st: dict[str, Any]) -> None:
		in_t, cr_t, out_t = (row.get('input_tokens'), row.get('cache_read_tokens'), row.get('output_tokens'))
		if all((isinstance(v, int) and 0 <= v for v in (in_t, cr_t, out_t))):
			st['tokens']['fresh_input_tokens'] += in_t
			st['tokens']['cache_read_tokens'] += cr_t
			st['tokens']['output_tokens'] += out_t
			if in_t + cr_t > st['peak_tokens']:
				st['peak_tokens'], st['peak_step'] = (in_t + cr_t, step_idx)
			AntigravityTimesheetAnalyzer.__record_model_switch(step_idx, model, in_t, cr_t, st)
		else:
			st['unreported'] += 1
		st['last_model'] = model
	# @used-by :meth:`AntigravityTimesheetAnalyzer.__process_planner_step()`
	@staticmethod
	def __record_tool_call(idx: int, tool_pos: int, call: dict[str, Any], rows: list[dict[str, Any]], done_map: dict[str, dict[str, Any]], st: dict[str, Any]) -> None:
		name = str(call.get('name') or 'unknown')
		st['tools'][name] += 1
		if name.endswith('run_command'):
			cmd = str(parse_tool_args(call.get('args', {})).get('CommandLine') or '')
			cat = TimesheetCommon.classify_command(cmd)
			# 2026-12-07 "Implement hook timing log repository and SQLite millisecond timeline adapter": https://github.com/dmitry-ai/harness/issues/562
			wall_s, bg_info = AntigravityTimesheetAnalyzer.__command_wall_and_bg(idx, tool_pos, rows, cmd, done_map, st['sqlite_steps'])
			AntigravityTimesheetAnalyzer.add_cat(st['cats'], cat, wall_s)
			if None is not bg_info and 'test_runs' == cat:
				st['bg_waits'].append(bg_info)
			elif 'test_runs' == cat:
				st['sync_test_s'] += wall_s
	# @used-by :meth:`AntigravityTimesheetAnalyzer.__command_wall_and_bg()`
	@staticmethod
	def __resolve_bg_wait(idx: int, rows: list[dict[str, Any]], call_step: Any, call_ts: float | None, task_id: str, cmd: str, done_map: dict[str, dict[str, Any]], sqlite_steps: dict[int, dict[str, Any]]) -> tuple[float, dict[str, Any] | None]:
		done = done_map.get(task_id)
		if None is done or None is call_ts or None is done.get('done_ts'):
			r: tuple[float, dict[str, Any] | None] = (0.0, None)
		else:
			wall_s = round(max(0.0, done['done_ts'] - call_ts), 3)
			done_pos = next((j for j in range(idx + 1, len(rows)) if rows[j].get('step_index') == done['done_step']), len(rows))
			# 2026-12-07 "Implement hook timing log repository and SQLite millisecond timeline adapter": https://github.com/dmitry-ai/harness/issues/562
			prev_end = AntigravityTimesheetAnalyzer.__extract_step_end_ts(rows[done_pos - 1], sqlite_steps) if done_pos - 1 > idx else call_ts
			idle_s = round(max(0.0, done['done_ts'] - (prev_end if None is not prev_end else call_ts)), 3)
			tests_n, runner_s = TimesheetCommon.parse_test_output(done['content'])
			r = (wall_s, {'call_step': call_step, 'bg_task': task_id, 'done_step': done['done_step'], 'wall_s': wall_s, 'idle_wait_s': idle_s, 'overlapped_work_s': round(max(0.0, wall_s - idle_s), 3), 'tests_count': tests_n, 'runner_s': runner_s, 'command': cmd[:160]})
		return r
	# 2026-12-07 "Implement hook timing log repository and SQLite millisecond timeline adapter": https://github.com/dmitry-ai/harness/issues/562
	# @used-by :meth:`AntigravityTimesheetAnalyzer.__ag_timestamps()`
	@staticmethod
	def __span_s(t0: float | None, t1: float | None) -> float | None:
		return TimesheetCommon.round_opt(t1 - t0) if None is not t0 and None is not t1 else None
	# @used-by :meth:`AntigravityTimesheetAnalyzer.__build_hooks_section()`
	@staticmethod
	def __sqlite_hook_decisions(rows: list[dict[str, Any]], sqlite_steps: dict[int, dict[str, Any]]) -> tuple[int, dict[str, list[dict[str, Any]]]]:
		total, by_step = (0, {})
		for row in rows:
			sq = AntigravityTimesheetAnalyzer.__sqlite_row(row, sqlite_steps)
			decs = (sq or {}).get('hook_decisions') or ()
			if decs:
				total += len(decs)
				by_step[str(row.get('step_index'))] = list(decs)
		return (total, by_step)
	# @used-by :meth:`AntigravityTimesheetAnalyzer.__ag_timestamps()`
	# @used-by :meth:`AntigravityTimesheetAnalyzer.__extract_step_end_ts()`
	# @used-by :meth:`AntigravityTimesheetAnalyzer.__sqlite_hook_decisions()`
	# @used-by :meth:`AntigravityTimesheetAnalyzer.__sqlite_step_dur()`
	# @used-by :meth:`AntigravityTimesheetAnalyzer.__step_created_ts()`
	# @used-by :meth:`AntigravityTimesheetAnalyzer.__step_iso()`
	@staticmethod
	def __sqlite_row(row: dict[str, Any] | None, sqlite_steps: dict[int, dict[str, Any]]) -> dict[str, Any] | None:
		idx = row.get('step_index') if isinstance(row, dict) else None
		return sqlite_steps.get(idx) if isinstance(idx, int) else None
	# @used-by :meth:`AntigravityTimesheetAnalyzer.__sync_generic_dur()`
	@staticmethod
	def __sqlite_step_dur(nxt: dict[str, Any] | None, sqlite_steps: dict[int, dict[str, Any]]) -> float | None:
		sq = AntigravityTimesheetAnalyzer.__sqlite_row(nxt, sqlite_steps)
		r: float | None = None
		if None is not sq and None is not sq.get('completed_epoch'):
			t0 = sq['started_epoch'] if None is not sq.get('started_epoch') else sq.get('created_epoch')
			if None is not t0:
				r = round(max(0.0, sq['completed_epoch'] - t0), 3)
		return r
	# @used-by :meth:`AntigravityTimesheetAnalyzer.__ag_timestamps()`
	# @used-by :meth:`AntigravityTimesheetAnalyzer.__bg_match_records()`
	# @used-by :meth:`AntigravityTimesheetAnalyzer.__command_wall_and_bg()`
	# @used-by :meth:`AntigravityTimesheetAnalyzer.__extract_step_end_ts()`
	# @used-by :meth:`AntigravityTimesheetAnalyzer.__process_planner_step()`
	# @used-by :meth:`AntigravityTimesheetAnalyzer.__record_checkpoint()`
	# @used-by :meth:`AntigravityTimesheetAnalyzer.__record_generic_step()`
	# @used-by :meth:`AntigravityTimesheetAnalyzer.__sync_generic_dur()`
	@staticmethod
	def __step_created_ts(row: dict[str, Any], sqlite_steps: dict[int, dict[str, Any]]) -> float | None:
		sq = AntigravityTimesheetAnalyzer.__sqlite_row(row, sqlite_steps)
		return sq['created_epoch'] if None is not sq and None is not sq.get('created_epoch') else TimesheetCommon.parse_iso_ts(row.get('created_at'))
	# @used-by :meth:`AntigravityTimesheetAnalyzer.__ag_timestamps()`
	@staticmethod
	def __step_iso(row: dict[str, Any] | None, sqlite_steps: dict[int, dict[str, Any]]) -> str | None:
		sq = AntigravityTimesheetAnalyzer.__sqlite_row(row, sqlite_steps) or {}
		return sq.get('created_at') or (row.get('created_at') if isinstance(row, dict) else None)
	# @used-by :meth:`AntigravityTimesheetAnalyzer.__command_wall_and_bg()`
	@staticmethod
	def __sync_generic_dur(call_ts: float | None, nxt: dict[str, Any] | None, nxt_txt: str, sqlite_steps: dict[int, dict[str, Any]]) -> float:
		# 2026-12-07 "Implement hook timing log repository and SQLite millisecond timeline adapter": https://github.com/dmitry-ai/harness/issues/562
		sq_dur = AntigravityTimesheetAnalyzer.__sqlite_step_dur(nxt, sqlite_steps)
		if None is not sq_dur:
			r = sq_dur
		else:
			c_starts, c_ends = (AntigravityTimesheetAnalyzer.__CREATED_AT_RE.findall(nxt_txt), AntigravityTimesheetAnalyzer.__COMPLETED_AT_RE.findall(nxt_txt))
			t0 = TimesheetCommon.parse_iso_ts(c_starts[0]) if c_starts else call_ts
			t1 = TimesheetCommon.parse_iso_ts(c_ends[-1]) if c_ends else (AntigravityTimesheetAnalyzer.__step_created_ts(nxt, sqlite_steps) if nxt else None)
			r = round(max(0.0, t1 - t0), 3) if None is not t0 and None is not t1 else 0.0
		return r
	# @used-by :func:`agent_tools.perf.timesheet_ag._add_cat()`
	# @used-by :meth:`AntigravityTimesheetAnalyzer.__record_tool_call()`
	@staticmethod
	def add_cat(cats: dict[str, dict[str, Any]], cat: str, wall_s: float) -> None:
		dfh_timesheet_add_cat(cats, cat, wall_s)
