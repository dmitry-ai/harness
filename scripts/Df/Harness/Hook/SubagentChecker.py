# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
# 2027-01-01
# "Preserve active-wait turn boundaries on retryable preparation failures":
# https://github.com/dmitry-ai/harness/issues/1605
from Df.Harness.Hook.SegmentDeferralSpecification import SegmentDeferralSpecification
from Df.Harness.lib.hook_subagent_ops import dfh_collect_generic_outputs, dfh_extract_segment_subagent_state, dfh_filter_turn_db_rows, dfh_is_row_running, dfh_parse_tool_call_args, dfh_query_summary_children, dfh_tail_planner_text
import json
import re
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
class SubagentChecker:
	__BG_ENDED_RE = re.compile(r'Task\s+id\s+"([^"]+)"\s+(?:finished|canceled|cancelled|terminated|killed)\b', re.IGNORECASE)
	__BG_SENDER_RE = re.compile(r'\bsender=([A-Za-z0-9_./:-]+/task-\d+)\b', re.IGNORECASE)
	__PRE_INV_SCRATCH_RE = re.compile(r'scratch_answer=([^,\)]+?)/answer-([a-f0-9]{40})\.md')
	__TERMINAL_STATUSES = frozenset({'conflict', 'delivered', 'handed_off'})
	# @used-by :func:`Df.Harness.lib.hook_subagent_ops.dfh_evaluate_schedule_subagent_block()`
	# @used-by :func:`agent_tools.stop_subagent_check.has_running_subagents()`
	# @used-by :meth:`Df.Harness.Hook.StopGate.StopGate.__build_ag_state_context()`
	# @used-by :meth:`Df.Harness.Journal.ConflictReconcileCompatibility.ConflictReconcileCompatibility.__has_segment_active_wait()`
	# @used-by :meth:`SubagentChecker.__is_unrecorded_deferred()`
	# @used-by tests/41–60/51.py::T51::t14
	# @used-by tests/41–60/51.py::T51::t3
	# @used-by tests/41–60/51.py::T51::t9
	def __init__(self, state: dict, session_id: str, conversations_db: Path | None=None) -> None:
		self.__state = state
		self.__session_id = session_id
		self.__conversations_db = conversations_db
	# @used-by :func:`Df.Harness.lib.hook_subagent_ops.dfh_evaluate_schedule_subagent_block()`
	# @used-by :func:`agent_tools.stop_subagent_check.has_running_subagents()`
	# @used-by :meth:`Df.Harness.Hook.StopGate.StopGate.__build_ag_state_context()`
	# @used-by :meth:`Df.Harness.Journal.ConflictReconcileCompatibility.ConflictReconcileCompatibility.__has_segment_active_wait()`
	# @used-by :meth:`SubagentChecker.__is_unrecorded_deferred()`
	# @used-by tests/41–60/51.py::T51::t14
	# @used-by tests/41–60/51.py::T51::t3
	# @used-by tests/41–60/51.py::T51::t9
	def run(self) -> bool:
		st = self.__state
		# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
		if (not self.__has_any_work(st)) or st.get('killed_all'):
			r = False
		else:
			db_rows = dfh_query_summary_children(self.__conversations_db, self.__session_id)
			matched = dfh_filter_turn_db_rows(db_rows, st) if db_rows else []
			killed = set(st.get('killed_uuids') or ())
			active_rows = [row for row in matched if row['conversation_id'] not in killed]
			if any((dfh_is_row_running(row) for row in active_rows)):
				r = True
			else:
				r = self.__has_unmatched_pending(st, killed, {row['conversation_id'] for row in matched})
		return r
	# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
	# @used-by :meth:`SubagentChecker.run()`
	@staticmethod
	def __has_any_work(st: dict) -> bool:
		return 0 < int(st.get('spawned') or 0) or bool(st.get('pending_uuids')) or 0 < int(st.get('anon_pending') or 0)
	# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
	# @used-by :meth:`SubagentChecker.is_turn_state_opt_out_or_terminal()`
	@staticmethod
	def __has_journal_policy_opt_out(turn_state: Mapping[str, Any]) -> bool:
		ap = turn_state.get('aspect_policy')
		if not isinstance(ap, Mapping):
			r = False
		else:
			presets = ap.get('presets')
			unrestricted = isinstance(presets, (list, tuple, set, frozenset)) and 'unrestricted' in presets
			eff = ap.get('effective')
			grants = eff.get('grants') if isinstance(eff, Mapping) else None
			surfs = grants.get('file3.journal_required') if isinstance(grants, Mapping) else None
			r = unrestricted or (isinstance(surfs, list) and any((isinstance(s, str) and s.strip() in ('any', 'chat_reply') for s in surfs)))
		return r
	# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
	# @used-by :meth:`SubagentChecker.run()`
	@staticmethod
	def __has_unmatched_pending(st: dict, killed: set[str], matched_ids: set[str]) -> bool:
		if 'pending_uuids' in st or 'anon_pending' in st:
			pending = (set(st.get('pending_uuids') or ()) - killed) - matched_ids
			extra_matched = len(matched_ids - set(st.get('spawned_uuids') or ()))
			r = bool(pending) or 0 < max(0, int(st.get('anon_pending') or 0) - extra_matched)
		else:
			r = len(matched_ids) < int(st.get('spawned') or 0) and SubagentChecker.has_pending_in_segment(st)
		return r
	# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
	# @used-by :meth:`SubagentChecker.__row_has_passing_prepare()`
	@staticmethod
	def __is_passing_prepare_output(matched: list[str]) -> bool:
		from Df.Harness.Tdd.OutcomeParser import OutcomeParser
		from agent_tools.cli_output_json import extract_top_level_json_objects, top_level_json_has_failure
		if not matched:
			r = False
		else:
			joined = '\n'.join(matched)
			out = OutcomeParser(matched).parse()
			rc = out.get('exit_code')
			objs, _ = extract_top_level_json_objects(joined)
			json_ok = any((isinstance(o, Mapping) and (True is o.get('ready') or 'prepared' == o.get('status')) for o in objs))
			r = (not out.get('is_failure')) and (not top_level_json_has_failure(joined)) and (0 == rc or (None is rc and (bool(out.get('is_pass')) or json_ok)))
		return r
	# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
	# @used-by :meth:`SubagentChecker.__is_unrecorded_deferred()`
	@classmethod
	def __is_prepared_segment(cls, seg_rows: Sequence[Mapping[str, Any]], info: Mapping[str, Any], turn_state: Mapping[str, Any] | None) -> bool:
		if isinstance(turn_state, Mapping):
			r = bool(turn_state.get('prepared')) or cls.__is_turn_recorded(turn_state)
		elif 'answer_prepared' in info:
			r = bool(info['answer_prepared'])
		else:
			r = cls.extract_answer_prepared(seg_rows)
		return r
	# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
	# @used-by :meth:`SubagentChecker.__is_prepared_segment()`
	# @used-by :meth:`SubagentChecker.is_segment_deferred()`
	# @used-by :meth:`SubagentChecker.is_turn_state_opt_out_or_terminal()`
	@staticmethod
	def __is_turn_recorded(turn_state: Mapping[str, Any] | None) -> bool:
		return isinstance(turn_state, Mapping) and (bool(turn_state.get('journal_record')) or bool(turn_state.get('emergency_capture')))
	# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
	# @used-by :meth:`SubagentChecker.is_segment_deferred()`
	@classmethod
	def __is_unrecorded_deferred(cls, seg_rows: Sequence[Mapping[str, Any]], info: Mapping[str, Any], turn_state: Mapping[str, Any] | None) -> bool:
		closed = False is not info.get('has_next_user')
		has_final = cls.has_final_planner_text(seg_rows)
		if closed and (not has_final):
			r = True
		elif (has_final and cls.__is_prepared_segment(seg_rows, info, turn_state)) or cls.is_turn_state_opt_out_or_terminal(turn_state):
			r = False
		else:
			active_bg = info['active_bg_tasks'] if None is not info.get('active_bg_tasks') else cls.extract_active_bg_tasks(seg_rows)
			if active_bg:
				r = True
			else:
				sub_state = dfh_extract_segment_subagent_state(seg_rows)
				# 2027-01-01
				# "Preserve active-wait turn boundaries on retryable preparation failures":
				# https://github.com/dmitry-ai/harness/issues/1605
				r = (cls.has_pending_in_segment(sub_state) or SegmentDeferralSpecification.allows_open_turn_deferral(cls.is_open_unprepared_turn_state(turn_state), turn_state, info.get('next_user_step'))) if closed else cls(sub_state, str(info.get('session_id') or ''), info.get('conversations_db')).run()
		return r
	# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
	# @used-by :meth:`SubagentChecker.__resolve_turn_state_from_segment()`
	@classmethod
	def __resolve_cli_turn_begin_state(cls, seg_rows: Sequence[Mapping[str, Any]], pos: int, row: Mapping[str, Any]) -> dict[str, Any] | None:
		raw_calls = row.get('tool_calls')
		r: dict[str, Any] | None = None
		if raw_calls:
			outs = dfh_collect_generic_outputs(seg_rows[pos + 1:])
			for c_pos, call in enumerate(raw_calls):
				if isinstance(call, Mapping) and 'run_command' == call.get('name'):
					matched = [outs[c_pos]] if c_pos < len(outs) else outs
					r = cls.__state_from_turn_begin_call(call, matched)
					if None is not r:
						break
		return r
	# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
	# @used-by :meth:`SubagentChecker.is_segment_deferred()`
	@classmethod
	def __resolve_turn_state_from_segment(cls, seg_rows: Sequence[Mapping[str, Any]]) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		for pos, row in enumerate(seg_rows or ()):
			if not isinstance(row, Mapping):
				continue
			if row.get('type') in ('EPHEMERAL_MESSAGE', 'SYSTEM_MESSAGE') and row.get('content'):
				m = cls.__PRE_INV_SCRATCH_RE.search(str(row.get('content')))
				if m:
					r = cls.load_turn_state_json(Path(m.group(1)).parent / 'turns' / f'{m.group(2)}.json')
					break
			elif row.get('tool_calls'):
				r = cls.__resolve_cli_turn_begin_state(seg_rows, pos, row)
				if None is not r:
					break
		return r
	# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
	# @used-by :meth:`SubagentChecker.extract_answer_prepared()`
	@classmethod
	def __row_has_passing_prepare(cls, seg_rows: Sequence[Mapping[str, Any]], pos: int, row: Mapping[str, Any]) -> bool:
		from Df.Harness.Command.CommandParser import CommandParser
		calls = [c for c in (row.get('tool_calls') or ()) if isinstance(c, Mapping)]
		r = False
		if any(('run_command' == c.get('name') for c in calls)):
			outs = dfh_collect_generic_outputs(seg_rows[pos + 1:])
			for c_pos, call in enumerate(calls):
				cmd = str(dfh_parse_tool_call_args(call.get('args', {})).get('CommandLine') or '') if 'run_command' == call.get('name') else ''
				hit = CommandParser.classify_harness_tool(cmd) if cmd else None
				if None is not hit and 'answer-prepare' == hit[1] and cls.__is_passing_prepare_output([outs[c_pos]] if c_pos < len(outs) else outs):
					r = True
					break
		return r
	# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
	# @used-by :meth:`SubagentChecker.extract_bg_task_sets()`
	@classmethod
	def __scan_bg_calls(cls, calls: list[Mapping[str, Any]], outs: list[str], targets: tuple[set[str], set[str]]) -> None:
		from Df.Harness.Tdd.OutcomeParser import OutcomeParser
		active_bg, active_daemons = targets
		for c_pos, call in enumerate(calls):
			cname = str(call.get('name') or '')
			if 'run_command' == cname:
				# 2026-12-31
				# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
				# https://github.com/dmitry-ai/harness/issues/1550
				cargs = dfh_parse_tool_call_args(call.get('args', {}))
				bucket = active_daemons if True is cargs.get('IsDaemon') else active_bg
				matched = [outs[c_pos]] if c_pos < len(outs) else outs
				for out_s in matched:
					bucket.update(OutcomeParser.extract_bg_task_ids(out_s))
			elif 'manage_task' == cname:
				cargs = dfh_parse_tool_call_args(call.get('args', {}))
				if 'kill' == str(cargs.get('Action') or '').strip().lower() and (kill_tid := str(cargs.get('TaskId') or '').strip()):
					active_bg.discard(kill_tid)
					active_daemons.discard(kill_tid)
	# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
	# @used-by :meth:`SubagentChecker.extract_bg_task_sets()`
	@classmethod
	def __scan_bg_status(cls, row: Mapping[str, Any], targets: tuple[set[str], set[str]]) -> None:
		active_bg, active_daemons = targets
		if (active_bg or active_daemons) and row.get('type') in ('SYSTEM_MESSAGE', 'EPHEMERAL_MESSAGE', 'GENERIC') and row.get('content'):
			c_str = str(row.get('content'))
			for m_e in cls.__BG_ENDED_RE.finditer(c_str):
				tid = m_e.group(1).strip()
				active_bg.discard(tid)
				active_daemons.discard(tid)
			for m_s in cls.__BG_SENDER_RE.finditer(c_str):
				tid = m_s.group(1).strip()
				active_bg.discard(tid)
				active_daemons.discard(tid)
	# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
	# @used-by :meth:`SubagentChecker.__resolve_cli_turn_begin_state()`
	@classmethod
	def __state_from_turn_begin_call(cls, call: Mapping[str, Any], matched: list[str]) -> dict[str, Any] | None:
		from agent_tools.cli_output_json import extract_top_level_json_objects
		cmd = str(dfh_parse_tool_call_args(call.get('args', {})).get('CommandLine') or '')
		r: dict[str, Any] | None = None
		if matched and 'turn-begin' in cmd.lower():
			root_arg = cls.__turn_begin_root_arg(cmd)
			if root_arg:
				objs, _ = extract_top_level_json_objects('\n'.join(matched))
				for obj in objs:
					r = cls.__turn_state_from_obj(root_arg, obj)
					if None is not r:
						break
		return r
	# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
	# @used-by :meth:`SubagentChecker.__state_from_turn_begin_call()`
	@staticmethod
	def __turn_begin_root_arg(cmd: str) -> str:
		from Df.Harness.Command.CommandParser import CommandParser
		r = ''
		for iv in CommandParser.parse_all(cmd):
			if ('harness', 'turn-begin') == CommandParser.classify_invocation(iv):
				r = next((a for a in iv.args[1:] if a and (not a.startswith('-'))), '')
				if r:
					break
		return r
	# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
	# @used-by :meth:`SubagentChecker.__state_from_turn_begin_call()`
	@classmethod
	def __turn_state_from_obj(cls, root_arg: str, obj: Any) -> dict[str, Any] | None:
		from Df.Harness.lib import journal as dfh_journal
		r: dict[str, Any] | None = None
		if isinstance(obj, Mapping):
			st_rel = str(obj.get('state') or '').strip()
			if st_rel:
				cand = Path(st_rel) if Path(st_rel).is_absolute() else (Path(root_arg) / st_rel)
				r = cls.load_turn_state_json(cand)
			elif (tk := str(obj.get('turn_key') or '').strip()):
				r = cls.load_turn_state_json(dfh_journal.dfh_turns_dir(Path(root_arg).resolve()) / f'{tk}.json')
		return r
	# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
	# @used-by :meth:`Df.Harness.Journal.ConflictReconcileCompatibility.ConflictReconcileCompatibility.__has_segment_active_wait()`
	# @used-by :meth:`SubagentChecker.__is_unrecorded_deferred()`
	@classmethod
	def extract_active_bg_tasks(cls, seg_rows: Sequence[Mapping[str, Any]]) -> set[str]:
		# 2026-12-31
		# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
		# https://github.com/dmitry-ai/harness/issues/1550
		return cls.extract_bg_task_sets(seg_rows)[0]
	# 2026-12-31
	# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
	# https://github.com/dmitry-ai/harness/issues/1550
	# @used-by :meth:`Df.Harness.Hook.StopGate.StopGate.__build_ag_state_context()`
	# @used-by tests/221–240/230.py::T230::t3
	@staticmethod
	def extract_active_subagent_labels(seg_rows: Sequence[Mapping[str, Any]], sub_state: Mapping[str, Any]) -> tuple[str, ...]:
		from Df.Harness.Hook.ActiveWaitStopGuard import ActiveWaitStopGuard
		return ActiveWaitStopGuard.extract_active_subagent_labels(seg_rows, sub_state)
	# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
	# @used-by :meth:`SubagentChecker.__is_prepared_segment()`
	# @used-by tests/41–60/51.py::T51::t13
	@classmethod
	def extract_answer_prepared(cls, seg_rows: Sequence[Mapping[str, Any]]) -> bool:
		r = False
		for pos, row in enumerate(seg_rows or ()):
			if isinstance(row, Mapping) and cls.__row_has_passing_prepare(seg_rows, pos, row):
				r = True
				break
		return r
	# 2026-12-31
	# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
	# https://github.com/dmitry-ai/harness/issues/1550
	# @used-by :meth:`Df.Harness.Hook.StopGate.StopGate.__build_ag_state_context()`
	# @used-by :meth:`SubagentChecker.extract_active_bg_tasks()`
	# @used-by :meth:`SubagentChecker.is_silent_wait()`
	# @used-by tests/221–240/230.py::T230::t3
	@classmethod
	def extract_bg_task_sets(cls, seg_rows: Sequence[Mapping[str, Any]]) -> tuple[set[str], set[str]]:
		active_bg, active_daemons = (set(), set())
		for pos, row in enumerate(seg_rows or ()):
			if isinstance(row, Mapping):
				cls.__scan_bg_status(row, (active_bg, active_daemons))
				calls = [c for c in (row.get('tool_calls') or ()) if isinstance(c, Mapping)]
				if calls and any((c.get('name') in ('manage_task', 'run_command') for c in calls)):
					outs = dfh_collect_generic_outputs(seg_rows[pos + 1:]) if any(('run_command' == c.get('name') for c in calls)) else []
					cls.__scan_bg_calls(calls, outs, (active_bg, active_daemons))
		return (active_bg, active_daemons)
	# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
	# @used-by :meth:`SubagentChecker.__is_unrecorded_deferred()`
	@staticmethod
	def has_final_planner_text(seg_rows: Sequence[Mapping[str, Any]]) -> bool:
		last = seg_rows[-1] if seg_rows else {}
		return isinstance(last, Mapping) and 'PLANNER_RESPONSE' == last.get('type') and (not last.get('tool_calls')) and bool(str(last.get('content') or '').strip())
	# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
	# @used-by :meth:`Df.Harness.Journal.ConflictReconcileCompatibility.ConflictReconcileCompatibility.__has_segment_active_wait()`
	# @used-by :meth:`SubagentChecker.__has_unmatched_pending()`
	# @used-by :meth:`SubagentChecker.__is_unrecorded_deferred()`
	@staticmethod
	def has_pending_in_segment(state: dict) -> bool:
		if state.get('killed_all'):
			r = False
		elif 'pending_uuids' in state or 'anon_pending' in state:
			pending = set(state.get('pending_uuids') or ()) - set(state.get('killed_uuids') or ())
			r = bool(pending) or 0 < int(state.get('anon_pending') or 0)
		else:
			done = len(set(state.get('completed_uuids') or ()) | set(state.get('killed_uuids') or ())) + int(state.get('legacy_completed') or 0)
			r = done < int(state.get('spawned') or 0)
		return r
	# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
	# @used-by :meth:`Df.Harness.Completion.JournalReconciler.JournalReconciler.__defer_unprepared_segment()`
	# @used-by :meth:`SubagentChecker.__is_unrecorded_deferred()`
	@classmethod
	def is_open_unprepared_turn_state(cls, turn_state: Mapping[str, Any] | None) -> bool:
		return isinstance(turn_state, Mapping) and 'open' == turn_state.get('status') and (not turn_state.get('prepared')) and (not cls.is_turn_state_opt_out_or_terminal(turn_state))
	# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
	# @used-by :meth:`Df.Harness.Platform.Antigravity.TurnScanner.TurnScanner.__should_defer_segment()`
	# @used-by :meth:`Df.Harness.Tdd.EventsExtractor.EventsExtractor.antigravity_segment_is_interrupted()`
	# @used-by tests/41–60/51.py::T51::t11
	# @used-by tests/41–60/51.py::T51::t12
	# @used-by tests/41–60/51.py::T51::t13
	@classmethod
	def is_segment_deferred(cls, seg_rows: Sequence[Mapping[str, Any]], ctx: Mapping[str, Any] | None=None) -> bool:
		info = ctx if isinstance(ctx, Mapping) else {}
		j_entry = info.get('journal_entry')
		if None is not j_entry:
			req_ids = j_entry[0].get('request_ids', [])
			req_id = str(info.get('req_id') or '')
			r = bool(req_ids) and bool(req_id) and req_id != req_ids[-1]
		else:
			turn_state = info['turn_state'] if None is not info.get('turn_state') else cls.__resolve_turn_state_from_segment(seg_rows)
			r = False if cls.__is_turn_recorded(turn_state) else cls.__is_unrecorded_deferred(seg_rows, info, turn_state)
		return r
	# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
	# @used-by :meth:`Df.Harness.Hook.StopGate.StopGate.__build_ag_state_context()`
	# @used-by tests/221–240/230.py::T230::t3
	@staticmethod
	def is_silent_wait(segment: Sequence[Mapping[str, Any]], sub_state: Mapping[str, Any], has_sub: bool, fully_idle: Any) -> bool:
		if has_sub:
			r = not str(sub_state.get('post_subagent_planner_text') or '').strip()
		else:
			# 2026-12-31
			# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
			# https://github.com/dmitry-ai/harness/issues/1550
			active_bg, active_daemons = SubagentChecker.extract_bg_task_sets(segment)
			eff_bg = bool(active_bg) or (False is fully_idle and (not active_daemons))
			r = (not dfh_tail_planner_text(segment)) if eff_bg else False
		return r
	# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
	# @used-by :meth:`SubagentChecker.__is_unrecorded_deferred()`
	# @used-by :meth:`SubagentChecker.is_open_unprepared_turn_state()`
	@classmethod
	def is_turn_state_opt_out_or_terminal(cls, turn_state: Mapping[str, Any] | None) -> bool:
		# 2027-01-01
		# "Preserve active-wait turn boundaries on retryable preparation failures":
		# https://github.com/dmitry-ai/harness/issues/1605
		return isinstance(turn_state, Mapping) and (False is turn_state.get('journal_required') or turn_state.get('status') in cls.__TERMINAL_STATUSES or cls.__is_turn_recorded(turn_state) or cls.__has_journal_policy_opt_out(turn_state))
	# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
	# @used-by :meth:`Df.Harness.Platform.Antigravity.TurnScanner.TurnScanner.__load_segment_turn_state()`
	# @used-by :meth:`SubagentChecker.__resolve_turn_state_from_segment()`
	# @used-by :meth:`SubagentChecker.__turn_state_from_obj()`
	@staticmethod
	def load_turn_state_json(path: Path) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if path.is_file():
			try:
				loaded = json.loads(path.read_text(encoding='utf-8'))
				r = loaded if isinstance(loaded, dict) else None
			except (OSError, ValueError):
				r = None
		return r