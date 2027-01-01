# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from Df.Harness.Codec.PathUriCodec import PathUriCodec
from Df.Harness.Git.IssueActionExtractor import IssueActionExtractor
# 2027-01-01
# "Preserve active-wait turn boundaries on retryable preparation failures":
# https://github.com/dmitry-ai/harness/issues/1605
from Df.Harness.Hook.SegmentDeferralSpecification import SegmentDeferralSpecification
# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
from Df.Harness.Hook.SubagentChecker import SubagentChecker
# 2027-01-01
# "Bound Antigravity TurnScanner foreign sync via IncrementalScanPolicy":
# https://github.com/dmitry-ai/harness/issues/1617
from Df.Harness.Platform.Antigravity.IncrementalScanPolicy import IncrementalScanPolicy
from Df.Harness.Platform.Antigravity.TurnArtifactAdapter import TurnArtifactAdapter
# 2026-12-26 "Anchor subagent trace events to per-child interaction steps across TurnScanners": https://github.com/dmitry-ai/harness/issues/981
from Df.Harness.Platform.SubagentAnchorResolver import SubagentAnchorResolver
# 2026-12-22 "Implement cross-platform code-worker role and quota-gated flat orchestration": https://github.com/dmitry-ai/harness/issues/820
from Df.Harness.Receipt.WorkerRoleClassifier import WorkerRoleClassifier
from Df.Harness.lib.ag_inputs import dfh_antigravity_paths, dfh_conversation_db_path, dfh_extract_subagent_uuids, dfh_native_inputs, dfh_request_scope, dfh_transcript_path, dfh_workspace_context
from Df.Harness.lib.ag_wire import dfh_configuration
from Df.Harness.lib.clarifications_ops import dfh_build_segment_metadata, dfh_merge_segment_metadata
from Df.Harness.lib.journal_core import dfh_journal_pair_dirs, dfh_resolve_journal_dir, dfh_step_file
from Df.Harness.lib.journal_records import dfh_completed_request_group_index
from Df.Harness.lib.request_binding import dfh_completion_project_id
# 2027-01-01
# "Accelerate TurnScanner delivery scans via runtime memoization":
# https://github.com/dmitry-ai/harness/issues/1635
from Df.Harness.lib.runtime_cache import dfh_runtime_scan_memo
from Df.Harness.lib.trace_common import dfh_open_readonly_sqlite, dfh_parse_tool_args, dfh_read_jsonl_objects
from Df.Harness.lib.trace_effects import dfh_collect_subagent_bfs, dfh_init_turn_accumulator, dfh_merge_turn_accumulators, dfh_record_normalized_tool_effects
import json
import re
import sqlite3
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
_SEGMENT_TRANSIENT_KEYS = {'bg_tdd_index'}
class TurnScanner:
	# @used-by :func:`Df.Harness.lib.completion_core._scan_native_for_platform()`
	# @used-by :func:`Df.Harness.lib.hook_pre_invocation_ops._diagnose_no_active_turn()`
	# @used-by :func:`agent_tools.platforms.antigravity.native_answers()`
	# @used-by :func:`agent_tools.platforms.antigravity.native_answers_with_options()`
	# @used-by tests/221–240/230.py::T230::t10
	# @used-by tests/241–260/244.py::T244::t2
	# @used-by tests/241–260/247.py::T247::t4
	def __init__(self, root, conversation_id: str, *, backend=None, instance=None, _ops: dict[str, Any] | None=None) -> None:
		self.__ops, self.__root, self.__root_p, self.__conversation_id = (_ops or {}, root, Path(root).resolve(), conversation_id)
		self.__paths = dfh_antigravity_paths(backend=backend, instance=instance, conversation_id=conversation_id, settings_fn=self.__ops.get('settings'))
		self.__backend = Path(self.__paths['backend_dir']).resolve()
		self.__init_scan_state()
	# @used-by :meth:`TurnScanner.__record_subagent_tool_calls()`
	# @used-by :meth:`TurnScanner.__scan_segment_row()`
	def __collect_outputs(self, rows_slice: list, start_pos: int, *, step_idx=None, file_reads=None) -> list[str]:
		r: list[str] = []
		for cand in rows_slice[start_pos + 1:]:
			if not isinstance(cand, dict):
				continue
			if cand.get('type') in ('PLANNER_RESPONSE', 'USER_INPUT', 'CHECKPOINT'):
				break
			if 'GENERIC' == cand.get('type') and cand.get('content'):
				c_str = str(cand.get('content'))
				# 2026-11-27 "Recognize passing worktree-land full test runs in TDD-FULL-GATE": https://github.com/dmitry-ai/harness/issues/398
				r.append(c_str)
				self.__record_step_output_reads(c_str, step_idx, file_reads)
		return r
	# @used-by :meth:`TurnScanner.__scan_segment()`
	# @used-by tests/21–40/35.py::T35::_run_ag_scenario
	# @used-by tests/21–40/35.py::T35::_run_bg_issue
	def __collect_subagent_bfs(self, position: int, segment: list, seg: dict) -> set[str]:
		r = {self.__conversation_id}
		if seg['subagent_steps']:
			# 2026-12-26 "Anchor subagent trace events to per-child interaction steps across TurnScanners": https://github.com/dmitry-ai/harness/issues/981
			anchors = SubagentAnchorResolver.antigravity_anchors(segment, self.__conversation_id)
			seeds = [(m_uuid, bool(seg['aa_subagent_steps']), self.__conversation_id) for m_uuid in anchors]
			if 1 == len(self.__boundaries) - position:
				seeds.extend(self.__db_child_seeds(seg))
			fb = seg['subagent_steps'][-1]
			r = dfh_collect_subagent_bfs(self.__conversation_id, self.__root_p, seeds, lambda cid, depth, hint, parent: self.__resolve_subagent_child(cid, hint, parent, anchors, fb, seg), seg['aa_partial_read_violations'])
			SubagentAnchorResolver.sort_issue_first_events(seg['issue_first_events'])
		return r
	# @used-by :meth:`TurnScanner.__collect_subagent_bfs()`
	def __db_child_seeds(self, seg: dict) -> list[tuple]:
		r: list[tuple] = []
		try:
			with dfh_open_readonly_sqlite(self.__paths['conversations_db']) as p_conn:
				rows = p_conn.execute('SELECT conversation_id FROM conversation_summaries WHERE parent_conversation_id=?', (self.__conversation_id,)).fetchall()
				r = [(p_row[0], bool(seg['aa_subagent_steps']), self.__conversation_id) for p_row in rows if p_row and p_row[0] and p_row[0] not in self.__completed_turn_cids]
		except Exception:
			r = []
		return r
	# @used-by :meth:`TurnScanner.__scan_segment()`
	def __finalize_segment(self, start: int, end, segment: list, seg: dict, visited_cids: set, seg_models=()) -> dict[str, Any]:
		last = segment[-1] if segment else {}
		final_step = last.get('step_index')
		# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
		# 2026-12-28
		# "Remove unused segment accumulator parameter in Antigravity TurnScanner":
		# https://github.com/dmitry-ai/harness/issues/1164
		completed, resp_text = self.__resolve_segment_completion(start, end, segment)
		start_row = self.__row_by_step.get(start)
		req_ts = start_row.get('created_at') if isinstance(start_row, dict) and isinstance(start_row.get('created_at'), str) and start_row['created_at'].strip() else None
		resp_ts = last.get('created_at') if completed and isinstance(last.get('created_at'), str) and last['created_at'].strip() else None
		seg_meta = dfh_build_segment_metadata(segment, seg_models, dfh_configuration)
		self.__completed_turn_cids.update(visited_cids - {self.__conversation_id})
		return {'conversation_id': self.__conversation_id, 'turn_id': f'ag-{self.__conversation_id}-{start}', 'requests': [self.__requests[start]] if start in self.__requests else [], 'owned': start in self.__requests, 'completed': completed, 'aborted': False, 'response': resp_text, 'start_step': start, 'final_step': final_step if completed else None, 'completion_step': final_step if completed else None, 'request_timestamp': req_ts, 'response_timestamp': resp_ts, **seg_meta, **{k: v for k, v in seg.items() if k not in _SEGMENT_TRANSIENT_KEYS}}
	# @used-by :meth:`TurnScanner.scan()`
	def __group_segments(self) -> list[dict[str, Any]]:
		grouped, pending = ([], [])
		for position, start in enumerate(self.__boundaries):
			# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
			self.__pending_start = pending[0]['start_step'] if pending else None
			turn = self.__scan_segment(position, start)
			if pending and pending[-1]['owned'] != turn['owned']:
				pending = []
			pending.append(turn)
			if turn['completed']:
				grouped.append(self.__merge_pending(pending))
				pending = []
		if pending:
			grouped.append(self.__merge_pending(pending))
		for idx, item in enumerate(grouped, 1):
			item['turn_index'] = idx
		# 2026-12-20 "Implement platform turn artifact replay adapters across Antigravity Codex and OpenCode": https://github.com/dmitry-ai/harness/issues/790
		# 2027-01-01
		# "Bound Antigravity TurnScanner foreign sync via IncrementalScanPolicy":
		# https://github.com/dmitry-ai/harness/issues/1617
		return TurnArtifactAdapter.attach_turns_bounded(grouped, self.__rows, {'brain_dir': self.__paths['brain_dir'], 'conversation_id': self.__conversation_id, 'skipped_starts': frozenset(self.__skipped_starts)})
	# @used-by :meth:`TurnScanner.__scan_segment_row()`
	def __handle_system_message(self, c_str: str, step_idx, seg: dict) -> None:
		from agent_tools.issue_first_bg import handle_antigravity_bg_task_message
		from agent_tools.tdd_gate import parse_command_outcome
		handle_antigravity_bg_task_message(c_str, step_idx, seg, parse_command_outcome)
	# @used-by :meth:`TurnScanner.__init__()`
	def __init_scan_state(self) -> None:
		self.__summary, self.__path, self.__rows, self.__inputs = (None, None, [], [])
		self.__requests, self.__statuses, self.__jdir, self.__journal_groups = ({}, {}, None, {})
		self.__boundaries, self.__completed_turn_cids, self.__row_by_step = ([], set(), {})
		self.__scope_active, self.__scope_binding, self.__expected_job_id, self.__workspace_root = (False, None, None, None)
		# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
		# 2027-01-01
		# "Bound Antigravity TurnScanner foreign sync via IncrementalScanPolicy":
		# https://github.com/dmitry-ai/harness/issues/1617
		# 2027-01-01
		# "Accelerate TurnScanner delivery scans via runtime memoization":
		# https://github.com/dmitry-ai/harness/issues/1635
		self.__pending_start, self.__scan_options, self.__skipped_starts, self.__skip_audits, self.__turns_dir = (None, {}, set(), False, None)
	# @used-by :meth:`TurnScanner.__resolve_segment_completion()`
	def __is_final_idle(self, start: int, last: dict) -> tuple[bool, bool]:
		final_step = last.get('step_index')
		final = 'PLANNER_RESPONSE' == last.get('type') and (not last.get('tool_calls')) and bool(last.get('content', '').strip()) and self.__statuses.get(final_step) in ((15, 3), (15, 5))
		last_user_idx = self.__summary.get('last_user_input_step_index')
		last_db_user = max((idx for idx, (stype, _) in self.__statuses.items() if 14 == stype), default=start)
		idle = 'CASCADE_RUN_STATUS_IDLE' == self.__summary.get('status') and 0 == self.__summary.get('not_fully_idle') and (not self.__summary.get('killed')) and (last_user_idx == start or (0 == start and -1 == last_user_idx)) and last_db_user == start and final_step == max(self.__statuses, default=-1)
		return (final, idle)
	# @used-by :meth:`TurnScanner.scan()`
	def __load_context(self) -> None:
		if not re.fullmatch('[a-f0-9-]{36}', self.__conversation_id):
			raise ValueError('Exact native Antigravity conversation UUID required')
		with dfh_open_readonly_sqlite(self.__paths['conversations_db'], row_factory=sqlite3.Row) as conn:
			summary = conn.execute('SELECT * FROM conversation_summaries WHERE conversation_id=?', (self.__conversation_id,)).fetchone()
			self.__summary = dict(summary) if None is not summary else None
		if None is self.__summary or 'parent_conversation_id' not in self.__summary:
			raise ValueError('Native Antigravity primary/child identity is unavailable')
		read_fn = self.__ops.get('read_jsonl_objects') or dfh_read_jsonl_objects
		self.__path = dfh_transcript_path(self.__paths['brain_dir'], self.__conversation_id)
		self.__rows = read_fn(self.__path, partial_error='Native Antigravity trace has a partial record; retry after flush')
		self.__row_by_step = {row.get('step_index'): row for row in self.__rows if isinstance(row, dict) and isinstance(row.get('step_index'), int)}
		raw_inputs = dfh_native_inputs(self.__backend, self.__conversation_id, paths=self.__paths, include_meta=True)
		self.__inputs = [(index, text) for index, text, _ in raw_inputs]
		self.__expected_job_id = dfh_completion_project_id(self.__root)
		ws_contexts = dfh_workspace_context(self.__backend, self.__conversation_id, paths=self.__paths, settings_fn=self.__ops.get('settings'))
		self.__workspace_root = ws_contexts[-1][1] if ws_contexts and ws_contexts[-1][1] else None
		selected, self.__scope_active, self.__scope_binding = dfh_request_scope(self.__root, self.__conversation_id, self.__backend, inputs=raw_inputs, identifier=self.__expected_job_id, paths=self.__paths, contexts=ws_contexts, settings_fn=self.__ops.get('settings'))
		self.__requests = {index: {'id': f'{self.__conversation_id}-{index}', 'text': text, 'native_step': index, 'project_binding': binding} for index, text, binding in selected}
		self.__load_statuses_and_journal()
	# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
	# @used-by :meth:`TurnScanner.__scan_segment()`
	# @used-by :meth:`TurnScanner.__should_defer_segment()`
	def __load_segment_turn_state(self, start: int) -> dict[str, Any] | None:
		from Df.Harness.lib import journal as dfh_journal
		from Df.Harness.lib.hook_pre_invocation_ops import dfh_expected_turn_key
		from Df.Harness.lib.turn_routing_ops import dfh_resolve_active_turn_state
		backend = getattr(self, '_TurnScanner__backend', None)
		# 2027-01-01
		# "Accelerate TurnScanner delivery scans via runtime memoization":
		# https://github.com/dmitry-ai/harness/issues/1635
		t_dir = getattr(self, '_TurnScanner__turns_dir', None) or dfh_journal.dfh_turns_dir(self.__root_p)
		self.__turns_dir = t_dir
		pending_s = getattr(self, '_TurnScanner__pending_start', None)
		cands = (start,) if None is pending_s or pending_s == start else (start, pending_s)
		r = next((st_d for st in (cands if None is not backend else ()) if None is not (st_d := SubagentChecker.load_turn_state_json(t_dir / f'{dfh_expected_turn_key(backend, self.__conversation_id, st)}.json'))), None)
		if None is r and t_dir.is_dir():
			# 2027-01-01
			# "Preserve active-wait turn boundaries on retryable preparation failures":
			# https://github.com/dmitry-ai/harness/issues/1605
			r = SegmentDeferralSpecification.filter_turn_state_for_start(dfh_resolve_active_turn_state(t_dir, self.__conversation_id, start), start, pending_s)
		return r
	# @used-by :meth:`TurnScanner.__load_context()`
	def __load_statuses_and_journal(self) -> None:
		with dfh_open_readonly_sqlite(dfh_conversation_db_path(self.__backend, self.__conversation_id, paths=self.__paths)) as conn:
			self.__statuses = {index: (kind, status) for index, kind, status in conn.execute('SELECT idx,step_type,status FROM steps')}
		self.__jdir = dfh_resolve_journal_dir(self.__root_p)
		self.__journal_groups = dfh_completed_request_group_index(self.__jdir)
		self.__boundaries = sorted((index for index, _ in self.__inputs))
	# @used-by :meth:`TurnScanner.__group_segments()`
	def __merge_pending(self, items: list[dict]) -> dict[str, Any]:
		return dfh_merge_segment_metadata(dfh_merge_turn_accumulators(items, allow_step_output_recovery=True), items)
	# @used-by :meth:`TurnScanner.__resolve_subagent_child()`
	def __query_child_summary(self, child_cid: str, expected_parent: str) -> tuple[bool, str | None, list[str]]:
		child_agent_name, db_grandchildren, parent_mismatch = (None, [], False)
		try:
			with dfh_open_readonly_sqlite(self.__paths['conversations_db']) as c_conn:
				c_row = c_conn.execute('SELECT parent_conversation_id,agent_name FROM conversation_summaries WHERE conversation_id=?', (child_cid,)).fetchone()
				if None is not c_row:
					if not c_row[0] or c_row[0] != expected_parent:
						parent_mismatch = True
					else:
						child_agent_name = c_row[1]
				if not parent_mismatch:
					db_grandchildren = [row[0] for row in c_conn.execute('SELECT conversation_id FROM conversation_summaries WHERE parent_conversation_id=?', (child_cid,)).fetchall() if row and row[0]]
		except Exception:
			pass
		return (parent_mismatch, child_agent_name, db_grandchildren)
	# 2026-12-13 "Set sub_step call ordinal on Antigravity TDD events in EventsExtractor": https://github.com/dmitry-ai/harness/issues/708
	# @used-by :meth:`TurnScanner.__record_tool_calls()`
	def __record_one_tool_call(self, step_idx: int, call: dict, matched: list[str], seg: dict, *, sub_step: int | None=None) -> None:
		cname = call.get('name', '')
		raw_args = call.get('args', {})
		args = dfh_parse_tool_args(raw_args)
		args_text = json.dumps(args, ensure_ascii=False) if args or isinstance(raw_args, dict) else str(raw_args)
		cev = dfh_record_normalized_tool_effects(self.__root_p, step_idx, cname, raw_args, args_text, seg, track_turn_steps=True, cmd_outputs=matched, sub_step=sub_step, shell_violations_fn=self.__ops.get('shell_violations_fn'))
		if cev and cev.get('outcome', {}).get('background_task_id') and 'bg_tdd_index' in seg:
			seg['bg_tdd_index'][cev['outcome']['background_task_id']] = cev
	# 2026-12-08 "Introduce PathUriCodec and migrate primary Harness path/URI consumers": https://github.com/dmitry-ai/harness/issues/623
	# @used-by :meth:`TurnScanner.__collect_outputs()`
	def __record_step_output_reads(self, c_str: str, step_idx, file_reads) -> None:
		if None is not file_reads and None is not step_idx:
			for step_path in PathUriCodec.iter_step_output_paths(c_str):
				file_reads.append((step_idx, step_path))
	# 2026-12-13 "Set sub_step call ordinal on Antigravity TDD events in EventsExtractor": https://github.com/dmitry-ai/harness/issues/708
	# @used-by :meth:`TurnScanner.__resolve_subagent_child()`
	def __record_subagent_calls(self, child_cid: str, c_rows: list, anchor_step: int, seg: dict) -> tuple:
		sub_bg, sub_ord = ({}, [0])
		for c_pos, c_ev in enumerate(c_rows):
			if isinstance(c_ev, dict):
				self.__visit_subagent_row(child_cid, c_rows, c_pos, c_ev, anchor_step, seg, sub_bg, sub_ord)
		return ()
	# 2026-12-16 "Filter non-shell tool outputs from TurnScanner issue action extraction": https://github.com/dmitry-ai/harness/issues/769
	# @used-by :meth:`TurnScanner.__visit_subagent_row()`
	def __record_subagent_tool_calls(self, child_cid: str, c_rows: list, c_pos: int, c_calls: list[dict], anchor_step: int, seg: dict, sub_bg: dict[str, dict], sub_ord: list[int] | None=None) -> None:
		c_outs = self.__collect_outputs(c_rows, c_pos)
		cur_sub = sub_ord[0] if None is not sub_ord else 0
		for c_idx, c_call in enumerate(c_calls):
			matched = [c_outs[c_idx]] if c_idx < len(c_outs) else c_outs
			# 2026-12-13 "Set sub_step call ordinal on Antigravity TDD events in EventsExtractor": https://github.com/dmitry-ai/harness/issues/708
			# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
			cev = dfh_record_normalized_tool_effects(self.__root_p, anchor_step, c_call.get('name', ''), c_call.get('args', {}), '', seg, extra_violation={'subagent_id': child_cid}, cmd_outputs=matched, sub_step=cur_sub, shell_violations_fn=self.__ops.get('shell_violations_fn'))
			if cev and cev.get('outcome', {}).get('background_task_id'):
				sub_bg[cev['outcome']['background_task_id']] = cev
		for act_item in IssueActionExtractor.extract_for_calls(c_calls, c_outs, bg_index=sub_bg):
			seg['issue_actions'].append({**act_item, 'step': anchor_step, 'subagent_id': child_cid})
		if None is not sub_ord and c_calls:
			sub_ord[0] += 1
	# @used-by :meth:`TurnScanner.__scan_segment_row()`
	def __record_tool_calls(self, step_idx: int, calls: list[dict], outputs: list[str], seg: dict) -> None:
		seg['tool_steps'].append(step_idx)
		# 2026-11-27 "Recognize passing worktree-land full test runs in TDD-FULL-GATE": https://github.com/dmitry-ai/harness/issues/398
		seg['tool_records'].append({'step': step_idx, 'tools': [c.get('name', '') for c in calls], 'outputs': [o[:4000] for o in outputs]})
		# 2027-01-01
		# "Accelerate TurnScanner delivery scans via runtime memoization":
		# https://github.com/dmitry-ai/harness/issues/1635
		if not self.__skip_audits:
			for c_idx, call in enumerate(calls):
				matched = [outputs[c_idx]] if c_idx < len(outputs) else outputs
				# 2026-12-13 "Set sub_step call ordinal on Antigravity TDD events in EventsExtractor": https://github.com/dmitry-ai/harness/issues/708
				# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
				self.__record_one_tool_call(step_idx, call, matched, seg, sub_step=0)
		for act_item in IssueActionExtractor.extract_for_calls(calls, outputs, bg_index=seg.get('bg_tdd_index')):
			seg['issue_actions'].append({**act_item, 'step': step_idx})
	# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
	# 2026-12-28
	# "Remove unused segment accumulator parameter in Antigravity TurnScanner":
	# https://github.com/dmitry-ai/harness/issues/1164
	# @used-by :meth:`TurnScanner.__finalize_segment()`
	# @used-by tests/41–60/51.py::T51::t14
	# @used-by tests/41–60/51.py::T51::t4
	# @used-by tests/41–60/51.py::T51::t8
	def __resolve_segment_completion(self, start: int, end, segment: list) -> tuple[bool, str | None]:
		last = segment[-1] if segment else {}
		final, idle = self.__is_final_idle(start, last)
		req_id = f'{self.__conversation_id}-{start}'
		j_entry = self.__journal_groups.get(req_id)
		# 2026-12-02 "Guard TurnScanner fallback and add PostSubagentProseSpecification in StopGate": https://github.com/dmitry-ai/harness/issues/518
		if self.__should_defer_segment(start, end, segment):
			r = (False, None)
		elif None is not j_entry and (not final):
			completed = None is not end or idle
			_, res_dir = dfh_journal_pair_dirs(self.__jdir)
			res_p = dfh_step_file(res_dir, j_entry[1], directory=self.__jdir)
			r = (completed, res_p.read_bytes().decode('utf-8') if completed and res_p.is_file() else None)
		else:
			completed = bool(final and (None is not end or idle))
			r = (completed, last.get('content') if completed else None)
		return r
	# @used-by :meth:`TurnScanner.__collect_subagent_bfs()`
	def __resolve_subagent_child(self, child_cid: str, is_aa_hint: bool, expected_parent: str, anchors: dict[str, int | None], fallback: int, seg: dict):
		r = None
		child_log = dfh_transcript_path(self.__paths['brain_dir'], child_cid)
		if child_log.is_file():
			parent_mismatch, child_agent_name, db_grandchildren = self.__query_child_summary(child_cid, expected_parent)
			if not parent_mismatch:
				# 2026-12-26 "Anchor subagent trace events to per-child interaction steps across TurnScanners": https://github.com/dmitry-ai/harness/issues/981
				anchor_step = SubagentAnchorResolver.resolve(anchors, child_cid, expected_parent, fallback)
				SubagentAnchorResolver.record(anchors, child_cid, anchor_step)
				read_fn = self.__ops.get('read_jsonl_objects') or dfh_read_jsonl_objects
				try:
					c_rows = read_fn(child_log)
					# 2026-12-22 "Implement cross-platform code-worker role and quota-gated flat orchestration": https://github.com/dmitry-ai/harness/issues/820
					is_aa = WorkerRoleClassifier.is_aa_child('antigravity', child_agent_name, aa_hint=is_aa_hint)
					r = (c_rows, is_aa, db_grandchildren + dfh_extract_subagent_uuids(c_rows), lambda cid, rows: self.__record_subagent_calls(cid, rows, anchor_step, seg))
				except Exception:
					r = ([], False, (), None)
		return r
	# @used-by :meth:`TurnScanner.__group_segments()`
	def __scan_segment(self, position: int, start: int) -> dict[str, Any]:
		end = self.__boundaries[position + 1] if position + 1 < len(self.__boundaries) else None
		segment = [row for row in self.__rows if row.get('step_index', -1) > start and (None is end or row.get('step_index', -1) < end)]
		# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
		seg = dfh_init_turn_accumulator(extra={'issue_actions': [], 'bg_tdd_index': {}})
		seg_models: list[str] = []
		# 2027-01-01
		# "Bound Antigravity TurnScanner foreign sync via IncrementalScanPolicy":
		# https://github.com/dmitry-ai/harness/issues/1617
		min_s = IncrementalScanPolicy.resolve_min_start_step(self.__scan_options)
		if IncrementalScanPolicy.should_skip_delivered(min_s, start, end, {'journal_entry': self.__journal_groups.get(f'{self.__conversation_id}-{start}'), 'pending_start': self.__pending_start}):
			self.__skipped_starts.add(start)
			visited = IncrementalScanPolicy.skipped_visited_cids(self.__conversation_id, segment)
		else:
			# 2027-01-01
			# "Accelerate TurnScanner delivery scans via runtime memoization":
			# https://github.com/dmitry-ai/harness/issues/1635
			st = self.__load_segment_turn_state(start) if self.__scan_options.get('skip_audits_for_prepared') else None
			self.__skip_audits = IncrementalScanPolicy.should_skip_tool_audits(self.__scan_options, st, self.__turns_dir, self.__conversation_id)
			for pos, row in enumerate(segment):
				if isinstance(row, dict):
					self.__scan_segment_row(segment, pos, row, seg, seg_models)
			visited = IncrementalScanPolicy.skipped_visited_cids(self.__conversation_id, segment) if self.__skip_audits else self.__collect_subagent_bfs(position, segment, seg)
		return self.__finalize_segment(start, end, segment, seg, visited, seg_models)
	# 2026-12-07 "Add ExecutionReceiptRepository and migrate Issue-First gate off command regexes": https://github.com/dmitry-ai/harness/issues/565
	# @used-by :meth:`TurnScanner.__scan_segment()`
	def __scan_segment_row(self, segment: list, pos: int, row: dict, seg: dict, seg_models: list[str]) -> None:
		step_idx = row.get('step_index')
		ts_val = row.get('created_at')
		# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
		if isinstance(step_idx, int) and isinstance(ts_val, str) and ts_val.strip() and row.get('type') not in ('EPHEMERAL_MESSAGE', 'GENERIC', 'SYSTEM_MESSAGE'):
			seg['step_timestamps'][step_idx] = ts_val.strip()
		if 'PLANNER_RESPONSE' == row.get('type') and isinstance(row.get('model'), str) and row['model'].strip():
			seg_models.append(row['model'].strip())
		if 'CHECKPOINT' == row.get('type') and isinstance(step_idx, int):
			seg['checkpoint_steps'].append(step_idx)
		# 2027-01-01
		# "Accelerate TurnScanner delivery scans via runtime memoization":
		# https://github.com/dmitry-ai/harness/issues/1635
		if (not self.__skip_audits) and row.get('type') in ('EPHEMERAL_MESSAGE', 'SYSTEM_MESSAGE', 'GENERIC') and row.get('content'):
			self.__handle_system_message(str(row.get('content')), step_idx, seg)
		calls = [c for c in row.get('tool_calls') or () if isinstance(c, dict)]
		if calls and isinstance(step_idx, int):
			self.__record_tool_calls(step_idx, calls, self.__collect_outputs(segment, pos, step_idx=step_idx, file_reads=None if self.__skip_audits else seg['file_reads']), seg)
	# 2026-12-02 "Guard TurnScanner fallback and add PostSubagentProseSpecification in StopGate": https://github.com/dmitry-ai/harness/issues/518
	# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
	# 2026-12-28
	# "Remove unused segment accumulator parameter in Antigravity TurnScanner":
	# https://github.com/dmitry-ai/harness/issues/1164
	# @used-by :meth:`TurnScanner.__resolve_segment_completion()`
	# @used-by tests/41–60/51.py::T51::t4
	def __should_defer_segment(self, start: int, end, segment: list) -> bool:
		req_id = f'{self.__conversation_id}-{start}'
		j_entry = self.__journal_groups.get(req_id)
		turn_state = self.__load_segment_turn_state(start) if None is j_entry else None
		# 2027-01-01
		# "Preserve active-wait turn boundaries on retryable preparation failures":
		# https://github.com/dmitry-ai/harness/issues/1605
		eff_seg = SegmentDeferralSpecification.open_turn_window(getattr(self, '_TurnScanner__rows', None), segment, getattr(self, '_TurnScanner__pending_start', None), (start, end))
		ctx = {'conversations_db': self.__paths['conversations_db'], 'has_next_user': None is not end, 'journal_entry': j_entry, 'next_user_step': end, 'req_id': req_id, 'session_id': self.__conversation_id, 'turn_state': turn_state}
		return SubagentChecker.is_segment_deferred(eff_seg, ctx)
	# @used-by :meth:`TurnScanner.__record_subagent_calls()`
	def __visit_subagent_row(self, child_cid: str, c_rows: list, c_pos: int, c_ev: dict, anchor_step: int, seg: dict, sub_bg: dict[str, dict], sub_ord: list[int] | None=None) -> None:
		# 2026-12-31
		# "Delegate subagent background task completion to BgTaskRecorder":
		# https://github.com/dmitry-ai/harness/issues/1492
		if sub_bg and c_ev.get('type') in ('EPHEMERAL_MESSAGE', 'SYSTEM_MESSAGE', 'GENERIC'):
			self.__handle_subagent_bg_message(c_ev.get('content'), anchor_step, seg, {'bg_index': sub_bg, 'sub_ord': sub_ord, 'subagent_id': child_cid})
		c_calls = [c for c in c_ev.get('tool_calls') or () if isinstance(c, dict)]
		if c_calls:
			self.__record_subagent_tool_calls(child_cid, c_rows, c_pos, c_calls, anchor_step, seg, sub_bg, sub_ord)
	# @used-by :func:`Df.Harness.lib.completion_core._scan_native_for_platform()`
	# @used-by :func:`Df.Harness.lib.hook_pre_invocation_ops._diagnose_no_active_turn()`
	# @used-by :func:`agent_tools.platforms.antigravity.native_answers()`
	# @used-by :func:`agent_tools.platforms.antigravity.native_answers_with_options()`
	# @used-by tests/221–240/230.py::T230::t10
	# @used-by tests/241–260/244.py::T244::t2
	# @used-by tests/241–260/247.py::T247::t4
	def scan(self, *, scan_options: Mapping[str, Any] | None=None) -> dict[str, Any]:
		# 2027-01-01
		# "Bound Antigravity TurnScanner foreign sync via IncrementalScanPolicy":
		# https://github.com/dmitry-ai/harness/issues/1617
		# 2027-01-01
		# "Accelerate TurnScanner delivery scans via runtime memoization":
		# https://github.com/dmitry-ai/harness/issues/1635
		self.__scan_options, self.__skipped_starts, self.__skip_audits = (dict(scan_options) if isinstance(scan_options, Mapping) else {}, set(), False)
		with dfh_runtime_scan_memo():
			self.__load_context()
			grouped = self.__group_segments()
		active = grouped[-1] if grouped and (not grouped[-1]['completed']) else None
		out: dict[str, Any] = {'platform': 'antigravity', 'conversation_id': self.__conversation_id, 'native_backend': str(self.__backend), 'source_file': str(self.__path), 'primary': not bool(self.__summary['parent_conversation_id']), 'turns': grouped, 'active_turn_id': active['turn_id'] if active else None, 'binding_diagnostic': {'active': self.__scope_active, 'binding': self.__scope_binding, 'expected_root': str(self.__root_p), 'expected_job_id': self.__expected_job_id}}
		if self.__paths.get('instance'):
			out['instance'] = self.__paths['instance']
		if self.__workspace_root:
			out['workspace_root'] = self.__workspace_root
		return out
	# 2026-12-31
	# "Delegate subagent background task completion to BgTaskRecorder":
	# https://github.com/dmitry-ai/harness/issues/1492
	# @used-by :meth:`TurnScanner.__visit_subagent_row()`
	@staticmethod
	def __handle_subagent_bg_message(content: Any, anchor_step: int, seg: dict, ctx: dict) -> None:
		if content:
			from Df.Harness.Issue.BgTaskRecorder import BgTaskRecorder
			from agent_tools.tdd_gate import parse_command_outcome
			sub_ord = ctx.get('sub_ord')
			rec_ctx = {'bg_index': ctx['bg_index'], 'parse_outcome': parse_command_outcome, 'sub_step': sub_ord[0] if None is not sub_ord else None, 'subagent_id': ctx['subagent_id']}
			if BgTaskRecorder.record_subagent(str(content), anchor_step, seg, rec_ctx) and None is not sub_ord:
				sub_ord[0] += 1
