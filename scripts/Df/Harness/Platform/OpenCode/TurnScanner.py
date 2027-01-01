# 2026-12-12 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.Git.IssueActionExtractor import IssueActionExtractor
# 2027-01-01
# "Preserve active-wait turn boundaries on retryable preparation failures":
# https://github.com/dmitry-ai/harness/issues/1605
from Df.Harness.Hook.SegmentDeferralSpecification import SegmentDeferralSpecification
# 2026-12-29
# "Extract OpenCode SessionLivenessHelper for single-turn completion":
# https://github.com/dmitry-ai/harness/issues/1220
from Df.Harness.Platform.OpenCode.SessionLivenessHelper import SessionLivenessHelper
from Df.Harness.Platform.OpenCode.TurnArtifactAdapter import TurnArtifactAdapter
# 2026-12-26 "Anchor subagent trace events to per-child interaction steps across TurnScanners": https://github.com/dmitry-ai/harness/issues/981
from Df.Harness.Platform.SubagentAnchorResolver import SubagentAnchorResolver
# 2026-12-22 "Implement cross-platform code-worker role and quota-gated flat orchestration": https://github.com/dmitry-ai/harness/issues/820
from Df.Harness.Receipt.WorkerRoleClassifier import WorkerRoleClassifier
from Df.Harness.lib.issue import dfh_is_df_issue_command_text
from Df.Harness.lib.oc_db import dfh_ms_to_iso, dfh_oc_append_exit_code, dfh_oc_child_sessions, dfh_oc_extract_subagent_session_ids, dfh_oc_format_model, dfh_oc_part_output_text, dfh_oc_paths, dfh_oc_request_scope, dfh_oc_session_messages_and_parts
from Df.Harness.lib.request_binding import dfh_completion_project_id
from Df.Harness.lib.trace_effects import dfh_collect_subagent_bfs, dfh_init_turn_accumulator, dfh_record_normalized_tool_effects, dfh_summarize_turn_activity
import json
# 2026-12-12 "Implement OpenCode SQLite TurnScanner and platform adapter core": https://github.com/dmitry-ai/harness/issues/688
_FINAL_FINISH_VALUES = frozenset({'end_turn', 'length', 'stop'})
class TurnScanner:
	# @used-by :func:`Df.Harness.lib.completion_core._scan_native_for_platform()`
	# @used-by :func:`agent_tools.platforms.opencode.native_answers()`
	# @used-by tests/121–140/124.py::T124::t1
	# @used-by tests/121–140/124.py::T124::t10
	# @used-by tests/121–140/124.py::T124::t11
	# @used-by tests/121–140/124.py::T124::t12
	# @used-by tests/121–140/124.py::T124::t2
	# @used-by tests/121–140/124.py::T124::t3
	# @used-by tests/121–140/124.py::T124::t4
	def __init__(self, root, conversation_id: str, *, backend=None, instance=None, _ops: dict[str, Any] | None=None) -> None:
		self.__ops = _ops or {}
		self.__root = root
		self.__root_p = Path(root).resolve()
		self.__conversation_id = conversation_id
		self.__paths = dfh_oc_paths(backend, instance=instance, conversation_id=conversation_id, settings_fn=self.__ops.get('settings'))
		self.__db_path = Path(self.__paths['db_path']).resolve()
		self.__init_scan_state()
	# @used-by :meth:`TurnScanner.__scan_messages()`
	def __append_steered_user(self, seq: int, cur: dict[str, Any], acc: dict[str, Any]) -> None:
		acc['all_request_steps'].append(seq)
		if seq in self.__requests:
			cur['requests'].append(self.__requests[seq])
		# 2027-01-01
		# "Preserve active-wait turn boundaries on retryable preparation failures":
		# https://github.com/dmitry-ai/harness/issues/1605
		self.__reopen_if_resumed(cur)
		if cur['response']:
			cur['response'], cur['final_step'], cur['response_timestamp'] = (None, None, None)
	# @used-by :meth:`TurnScanner.__scan_assistant_msg()`
	def __collect_assistant_parts(self, seq: int, msg_id: str, cur: dict[str, Any], acc: dict[str, Any]) -> tuple[str, bool]:
		text_chunks: list[str] = []
		has_tool = False
		for part in self.__parts_by_msg.get(msg_id, ()):
			ptype = part.get('type')
			if 'tool' == ptype:
				has_tool = True
				self.__record_tool_part(seq, part, cur, acc)
			elif 'text' == ptype:
				pdata = part.get('data') if isinstance(part.get('data'), dict) else {}
				txt = pdata.get('text')
				if isinstance(txt, str) and txt:
					text_chunks.append(txt)
		return (''.join(text_chunks), has_tool)
	# @used-by :meth:`TurnScanner.__finalize_turn()`
	def __collect_subagent_bfs(self, t_idx: int, turn: dict[str, Any], acc: dict[str, Any]) -> None:
		visited = {self.__conversation_id}
		is_last = t_idx == len(self.__turn_entries) - 1
		if not self.__child:
			unclaimed = [c['id'] for c in self.__db_children if c.get('id') and c['id'] not in self.__completed_turn_sub_ids]
			seeds = [(cid, False, self.__conversation_id) for cid in acc['spawned_child_ids']]
			if is_last:
				seeds.extend(((cid, False, self.__conversation_id) for cid in unclaimed))
			if seeds:
				# 2026-12-26 "Anchor subagent trace events to per-child interaction steps across TurnScanners": https://github.com/dmitry-ai/harness/issues/981
				anchors = dict(acc.get('spawned_child_anchors') or ())
				anchors.pop(self.__conversation_id.lower(), None)
				fb = acc['subagent_steps'][-1] if acc['subagent_steps'] else (acc['tool_steps'][-1] if acc['tool_steps'] else turn['start_step'])
				visited = dfh_collect_subagent_bfs(self.__conversation_id, self.__root_p, seeds, lambda sid, depth, hint, parent: self.__resolve_subagent_child(sid, parent, anchors, fb, turn, acc), acc['aa_partial_read_violations'])
				SubagentAnchorResolver.sort_issue_first_events(acc['issue_first_events'])
		self.__completed_turn_sub_ids.update(visited - {self.__conversation_id})
	# @used-by :meth:`TurnScanner.__scan_active_msg()`
	# @used-by :meth:`TurnScanner.__scan_messages()`
	def __complete_turn(self, seq: int, outcome: str, ts: str | None, cur: dict[str, Any]) -> None:
		cur['completion_step'] = seq
		if 'succeeded' != outcome:
			cur['aborted'], cur['completed'] = (True, False)
		else:
			cur['aborted'] = False
			cur['completed'] = bool(cur['response'] and None is not cur['final_step'])
			if cur['completed'] and None is cur['response_timestamp'] and ts:
				cur['response_timestamp'] = ts
	# @used-by :meth:`TurnScanner.scan()`
	def __finalize_turn(self, t_idx: int, turn: dict[str, Any], acc: dict[str, Any]) -> None:
		turn['owned'] = bool(turn['requests']) and len(turn['requests']) == len(acc['all_request_steps'])
		self.__collect_subagent_bfs(t_idx, turn, acc)
		from agent_tools.issue_first_gate import resolve_unmapped_code_writes
		resolve_unmapped_code_writes(acc)
		# 2026-12-14 "Track positive primary inspection steps across platform turn scanners": https://github.com/dmitry-ai/harness/issues/718
		turn['compaction'], turn['delegation'] = dfh_summarize_turn_activity(acc['checkpoint_steps'], acc['tool_steps'], acc['subagent_steps'], acc['aa_subagent_steps'], acc['af_subagent_steps'], acc['kb_persistence_steps'], acc['transcript_read_steps'], acc['tool_records'], acc['file_reads'], acc['file_writes'], svc_steps=acc['completion_service_steps'], aa_part_errs=acc['aa_partial_read_violations'], inspection_steps=acc['inspection_steps'])
	# 2026-12-16 "Filter non-shell tool outputs from TurnScanner issue action extraction": https://github.com/dmitry-ai/harness/issues/769
	# @used-by :meth:`TurnScanner.__handle_synthetic_msg()`
	def __handle_bg_shell_synthetic(self, seq: int, stxt: str, meta: dict[str, Any], cur: dict[str, Any], acc: dict[str, Any]) -> None:
		out_full = dfh_oc_append_exit_code(stxt, meta)
		sh_id = str(meta.get('shellID') or meta.get('jobID') or '').strip()
		pending = acc['bg_shell_index'].pop(sh_id, None) if sh_id else None
		if None is pending or dfh_is_df_issue_command_text(pending[1]):
			cur['issue_actions'].extend(({**act, 'step': seq} for act in IssueActionExtractor([out_full]).extract()))
		if None is not pending:
			c_step, c_cmd, c_cwd, tdd_ev = pending
			if None is not tdd_ev:
				from agent_tools.tdd_gate import parse_command_outcome
				tdd_ev['outcome'] = parse_command_outcome(out_full)
			from agent_tools.issue_first_gate import build_turn_shell_issue_events
			acc['issue_first_events'].extend(build_turn_shell_issue_events(c_step, c_cmd, [out_full], cwd=c_cwd))
	# @used-by :meth:`TurnScanner.__scan_active_msg()`
	def __handle_synthetic_msg(self, seq: int, data: dict[str, Any], cur: dict[str, Any], acc: dict[str, Any]) -> None:
		meta = data.get('metadata') if isinstance(data.get('metadata'), dict) else {}
		source = str(meta.get('source') or '').strip().lower()
		stxt = str(data.get('text') or '')
		if 'subagent' == source:
			for key in ('childID', 'sessionID'):
				cid = str(meta.get(key) or '').strip()
				if cid and cid != self.__conversation_id:
					# 2026-12-26 "Anchor subagent trace events to per-child interaction steps across TurnScanners": https://github.com/dmitry-ai/harness/issues/981
					SubagentAnchorResolver.record(acc.setdefault('spawned_child_anchors', {}), cid, seq, acc['spawned_child_ids'])
		elif 'shell' == source and stxt:
			self.__handle_bg_shell_synthetic(seq, stxt, meta, cur, acc)
	# @used-by :meth:`TurnScanner.__init__()`
	def __init_scan_state(self) -> None:
		# 2026-12-29
		# "Extract OpenCode SessionLivenessHelper for single-turn completion":
		# https://github.com/dmitry-ai/harness/issues/1220
		self.__session, self.__messages, self.__parts_by_msg, self.__db_children = ({}, [], {}, [])
		self.__child, self.__scope_active, self.__scope_binding, self.__expected_job_id = (False, False, None, None)
		self.__requests, self.__turn_entries, self.__current_turn, self.__completed_turn_sub_ids = ({}, [], None, set())
	# @used-by :meth:`TurnScanner.scan()`
	def __load_context(self) -> None:
		self.__session, self.__messages, self.__parts_by_msg = dfh_oc_session_messages_and_parts(self.__db_path, self.__conversation_id)
		self.__child = bool(self.__session.get('parent_id'))
		self.__db_children = [] if self.__child else dfh_oc_child_sessions(self.__db_path, self.__conversation_id)
		self.__expected_job_id = dfh_completion_project_id(self.__root)
		selected, self.__scope_active, self.__scope_binding = dfh_oc_request_scope(self.__root, self.__session, self.__messages, identifier=self.__expected_job_id)
		self.__requests = {seq: {'id': f'opencode:{self.__conversation_id}:{seq}', 'native_step': seq, 'project_binding': binding, 'text': text} for seq, text, binding in selected}
	# @used-by :meth:`TurnScanner.__record_tool_part()`
	def __record_bg_shell_if_pending(self, seq: int, name: str, raw_args: dict[str, Any], state: dict[str, Any], tdd_ev: dict[str, Any] | None, acc: dict[str, Any]) -> None:
		if 'shell' == name:
			meta = state.get('metadata') if isinstance(state.get('metadata'), dict) else {}
			sh_id = str(meta.get('shellID') or meta.get('jobID') or '').strip()
			if sh_id and None is meta.get('exit'):
				cmd = str(raw_args.get('command') or '')
				cwd_raw = str(raw_args.get('workdir') or '').strip()
				acc['bg_shell_index'][sh_id] = (seq, cmd, Path(cwd_raw) if cwd_raw else self.__root_p, tdd_ev)
	# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
	# @used-by :meth:`TurnScanner.__record_tool_part()`
	# @used-by :meth:`TurnScanner.__visit_one_subagent_part()`
	def __record_denied_write(self, step: int, name: str, raw_args: dict[str, Any], acc: dict[str, Any], sub_id: str='') -> None:
		if name in ('edit', 'write') or name.endswith(('edit_file', 'multi_replace_file_content', 'replace_file_content', 'write_file', 'write_to_file')):
			raw_p = str(raw_args.get('Path') or raw_args.get('TargetFile') or raw_args.get('AbsolutePath') or raw_args.get('path') or '').strip()
			if raw_p:
				from agent_tools.shell_audit import normalize_host_path
				cand = normalize_host_path(raw_p)
				full = cand.resolve() if cand.is_absolute() else (self.__root_p / cand).resolve()
				acc.setdefault('denied_writes', []).append((int(step), full.as_posix().lower(), sub_id.strip().lower()))
	# @used-by :meth:`TurnScanner.__record_tool_part()`
	def __record_subagent_spawns(self, seq: int, name: str, raw_args: dict[str, Any], state: dict[str, Any], out_full: str, acc: dict[str, Any]) -> None:
		if 'subagent' == name:
			meta = state.get('metadata') if isinstance(state.get('metadata'), dict) else {}
			blob = '\n'.join((str(meta.get('sessionID') or ''), str(raw_args.get('sessionID') or ''), out_full))
			for sid in dfh_oc_extract_subagent_session_ids(blob, exclude=self.__conversation_id):
				# 2026-12-26 "Anchor subagent trace events to per-child interaction steps across TurnScanners": https://github.com/dmitry-ai/harness/issues/981
				SubagentAnchorResolver.record(acc.setdefault('spawned_child_anchors', {}), sid, seq, acc['spawned_child_ids'])
	# @used-by :meth:`TurnScanner.__collect_assistant_parts()`
	def __record_tool_part(self, seq: int, part: dict[str, Any], cur: dict[str, Any], acc: dict[str, Any]) -> None:
		pdata = part.get('data') if isinstance(part.get('data'), dict) else {}
		name = str(pdata.get('name') or '')
		state = pdata.get('state') if isinstance(pdata.get('state'), dict) else {}
		raw_args = state.get('input') if isinstance(state.get('input'), dict) else {}
		out_full = dfh_oc_part_output_text(pdata)
		outs = [out_full] if out_full else []
		if seq not in acc['tool_steps']:
			acc['tool_steps'].append(seq)
		acc['tool_records'].append({'outputs': [out_full[:4000]] if out_full else [], 'step': seq, 'tools': [name]})
		if 'error' == state.get('status'):
			# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
			self.__record_denied_write(seq, name, raw_args, acc)
		else:
			cur['issue_actions'].extend(({**act, 'step': seq} for act in IssueActionExtractor.extract_for_calls([{'name': name, 'args': raw_args}], outs)))
			# 2026-12-26 "Anchor subagent trace events to per-child interaction steps across TurnScanners": https://github.com/dmitry-ai/harness/issues/981
			self.__record_subagent_spawns(seq, name, raw_args, state, out_full, acc)
			# 2026-12-12 "Harden live OpenCode self-hosting latency and worker isolation": https://github.com/dmitry-ai/harness/issues/695
			tdd_ev = dfh_record_normalized_tool_effects(self.__root_p, seq, name, raw_args, json.dumps(raw_args, ensure_ascii=False), acc, extra_violation={'call_id': part.get('call_id')}, track_turn_steps=True, cmd_outputs=outs, sub_step=self.__part_ordinal(part), shell_violations_fn=self.__ops.get('shell_violations_fn'))
			self.__record_bg_shell_if_pending(seq, name, raw_args, state, tdd_ev, acc)
	# @used-by :meth:`TurnScanner.__collect_subagent_bfs()`
	def __resolve_subagent_child(self, sub_id: str, expected_parent: str, anchors: dict[str, int | None], fallback: int, turn: dict[str, Any], acc: dict[str, Any]):
		r = None
		try:
			c_sess, c_msgs, c_parts = dfh_oc_session_messages_and_parts(self.__db_path, sub_id)
		except ValueError:
			c_sess, c_msgs, c_parts = (None, [], {})
		if None is not c_sess and c_sess.get('parent_id') == expected_parent:
			# 2026-12-26 "Anchor subagent trace events to per-child interaction steps across TurnScanners": https://github.com/dmitry-ai/harness/issues/981
			anchor = SubagentAnchorResolver.resolve(anchors, sub_id, expected_parent, fallback)
			SubagentAnchorResolver.record(anchors, sub_id, anchor)
			pre_children = [c['id'] for c in dfh_oc_child_sessions(self.__db_path, sub_id) if c.get('id')]
			# 2026-12-22 "Implement cross-platform code-worker role and quota-gated flat orchestration": https://github.com/dmitry-ai/harness/issues/820
			is_aa = WorkerRoleClassifier.is_aa_child('opencode', c_sess.get('agent'), aa_hint=bool(acc['aa_subagent_steps']))
			norm_rows = self.__normalized_child_read_rows(c_msgs, c_parts)
			r = (norm_rows, is_aa, pre_children, lambda sid, _rows: self.__visit_subagent_parts(sid, c_msgs, c_parts, anchor, turn, acc))
		return r
	# @used-by :meth:`TurnScanner.__scan_messages()`
	def __scan_active_msg(self, mtype: str, seq: int, msg: dict[str, Any], ts: str | None, cur: dict[str, Any], acc: dict[str, Any]) -> None:
		data = msg.get('data') if isinstance(msg.get('data'), dict) else {}
		if 'idle' == mtype:
			self.__complete_turn(seq, str(data.get('outcome') or 'succeeded').strip().lower(), ts, cur)
		elif mtype in ('assistant', 'compaction', 'synthetic'):
			self.__reopen_if_resumed(cur)
			if 'assistant' == mtype:
				self.__scan_assistant_msg(seq, msg, cur, acc)
			elif 'compaction' == mtype:
				acc['checkpoint_steps'].append(seq)
			else:
				self.__handle_synthetic_msg(seq, data, cur, acc)
	# @used-by :meth:`TurnScanner.__scan_active_msg()`
	def __scan_assistant_msg(self, seq: int, msg: dict[str, Any], cur: dict[str, Any], acc: dict[str, Any]) -> None:
		data = msg.get('data') if isinstance(msg.get('data'), dict) else {}
		m_str, e_str = dfh_oc_format_model(data.get('model'))
		cur['model'] = m_str or cur['model']
		cur['effort'] = e_str or cur['effort']
		t_info = data.get('time') if isinstance(data.get('time'), dict) else {}
		ts = dfh_ms_to_iso(t_info.get('completed') or msg.get('time_updated') or msg.get('time_created'))
		# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
		step_ts = dfh_ms_to_iso(msg.get('time_created') or t_info.get('created')) or ts
		if step_ts:
			acc['step_timestamps'][seq] = step_ts
		joined, has_tool = self.__collect_assistant_parts(seq, str(msg['id']), cur, acc)
		finish = str(data.get('finish') or '').strip().lower()
		# 2026-12-29
		# "Extract OpenCode SessionLivenessHelper for single-turn completion":
		# https://github.com/dmitry-ai/harness/issues/1220
		if joined.strip() and finish in _FINAL_FINISH_VALUES and (not data.get('error')) and (not has_tool or 'stop' == finish):
			cur['response'], cur['final_step'] = (joined, seq)
			cur['response_timestamp'] = ts or cur['response_timestamp']
	# @used-by :meth:`TurnScanner.scan()`
	def __scan_messages(self) -> None:
		cur: dict[str, Any] | None = None
		acc: dict[str, Any] | None = None
		for msg in self.__messages:
			mtype, seq, ts = (str(msg.get('type') or ''), int(msg.get('seq') or 0), dfh_ms_to_iso(msg.get('time_created')))
			if 'user' == mtype:
				# 2027-01-01
				# "Preserve active-wait turn boundaries on retryable preparation failures":
				# https://github.com/dmitry-ai/harness/issues/1605
				if SegmentDeferralSpecification.opencode_is_steered_user(cur, acc, msg.get('time_created'), (seq in self.__requests, self.__db_children)):
					self.__append_steered_user(seq, cur, acc)
				else:
					if None is not cur and None is cur['completion_step'] and cur['response'] and None is not cur['final_step']:
						self.__complete_turn(int(cur['final_step']), 'succeeded', cur['response_timestamp'], cur)
					cur, acc = self.__start_turn(seq, ts)
					acc['start_ms'] = msg.get('time_created')
			elif None is not cur and None is not acc:
				self.__scan_active_msg(mtype, seq, msg, ts, cur, acc)
		# 2026-12-29
		# "Extract OpenCode SessionLivenessHelper for single-turn completion":
		# https://github.com/dmitry-ai/harness/issues/1220
		if None is not (tail := SessionLivenessHelper.resolve_idle_tail(self.__db_path, self.__session, cur, acc)):
			self.__complete_turn(tail[0], tail[1], tail[2], cur)
		self.__current_turn = cur
	# @used-by :meth:`TurnScanner.__scan_messages()`
	def __start_turn(self, seq: int, ts: str | None) -> tuple[dict[str, Any], dict[str, Any]]:
		sess_model, sess_effort = dfh_oc_format_model(self.__session.get('model'))
		# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
		cur: dict[str, Any] = {'aborted': False, 'completed': False, 'completion_step': None, 'conversation_id': self.__conversation_id, 'denied_writes': [], 'effort': sess_effort, 'exec5_violations': [], 'final_step': None, 'http_fetch_violations': [], 'issue_actions': [], 'issue_first_events': [], 'model': sess_model, 'request_timestamp': ts, 'requests': [self.__requests[seq]] if seq in self.__requests else [], 'response': None, 'response_timestamp': None, 'start_step': seq, 'step_timestamps': {seq: ts} if ts else {}, 'tdd_events': [], 'touched_files': [], 'turn_id': f'oc-{self.__conversation_id}-{seq}'}
		# 2026-12-26 "Anchor subagent trace events to per-child interaction steps across TurnScanners": https://github.com/dmitry-ai/harness/issues/981
		acc = dfh_init_turn_accumulator(extra={'all_request_steps': [seq], 'bg_shell_index': {}, 'denied_writes': cur['denied_writes'], 'exec5_violations': cur['exec5_violations'], 'http_fetch_violations': cur['http_fetch_violations'], 'issue_first_events': cur['issue_first_events'], 'spawned_child_anchors': {}, 'spawned_child_ids': [], 'step_timestamps': cur['step_timestamps'], 'tdd_events': cur['tdd_events'], 'touched_files': cur['touched_files']})
		self.__turn_entries.append((cur, acc))
		return (cur, acc)
	# @used-by :meth:`TurnScanner.__visit_subagent_parts()`
	def __visit_one_subagent_part(self, sub_id: str, part: dict[str, Any], sub_pos: int, anchor: int, turn: dict[str, Any], acc: dict[str, Any]) -> list[str]:
		pdata = part.get('data') if isinstance(part.get('data'), dict) else {}
		state = pdata.get('state') if isinstance(pdata.get('state'), dict) else {}
		s_name, s_args = (str(pdata.get('name') or ''), state.get('input') if isinstance(state.get('input'), dict) else {})
		r: list[str] = []
		if 'error' == state.get('status'):
			# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
			self.__record_denied_write(anchor, s_name, s_args, acc, sub_id=sub_id)
		else:
			out_full = dfh_oc_part_output_text(pdata)
			outs = [out_full] if out_full else []
			for act in IssueActionExtractor.extract_for_calls([{'name': s_name, 'args': s_args}], outs):
				act_sub = {**act, 'step': anchor, 'subagent_id': sub_id}
				if act_sub not in turn['issue_actions']:
					turn['issue_actions'].append(act_sub)
			dfh_record_normalized_tool_effects(self.__root_p, anchor, s_name, s_args, json.dumps(s_args, ensure_ascii=False), acc, extra_violation={'subagent_id': sub_id}, cmd_outputs=outs, sub_step=sub_pos, shell_violations_fn=self.__ops.get('shell_violations_fn'))
			r = self.__extract_child_grand_ids(s_name, s_args, state, out_full, sub_id)
		return r
	# @used-by :meth:`TurnScanner.__resolve_subagent_child()`
	def __visit_subagent_parts(self, sub_id: str, c_msgs: list[dict[str, Any]], c_parts: dict[str, list[dict[str, Any]]], anchor: int, turn: dict[str, Any], acc: dict[str, Any]) -> list[str]:
		grand_ids: list[str] = []
		sub_pos = 0
		for msg in c_msgs:
			for part in c_parts.get(str(msg['id']), ()):
				if 'tool' == part.get('type'):
					grand_ids.extend(self.__visit_one_subagent_part(sub_id, part, sub_pos, anchor, turn, acc))
					sub_pos += 1
		return grand_ids
	# @used-by :func:`Df.Harness.lib.completion_core._scan_native_for_platform()`
	# @used-by :func:`agent_tools.platforms.opencode.native_answers()`
	# @used-by tests/121–140/124.py::T124::t1
	# @used-by tests/121–140/124.py::T124::t10
	# @used-by tests/121–140/124.py::T124::t11
	# @used-by tests/121–140/124.py::T124::t12
	# @used-by tests/121–140/124.py::T124::t2
	# @used-by tests/121–140/124.py::T124::t3
	# @used-by tests/121–140/124.py::T124::t4
	def scan(self) -> dict[str, Any]:
		self.__load_context()
		self.__scan_messages()
		for t_idx, (turn, acc) in enumerate(self.__turn_entries):
			turn['turn_index'] = t_idx + 1
			self.__finalize_turn(t_idx, turn, acc)
		# 2026-12-20 "Implement platform turn artifact replay adapters across Antigravity Codex and OpenCode": https://github.com/dmitry-ai/harness/issues/790
		out: dict[str, Any] = {'active_turn_id': self.__current_turn['turn_id'] if self.__current_turn and (None is self.__current_turn['completion_step']) else None, 'binding_diagnostic': {'active': self.__scope_active, 'binding': self.__scope_binding, 'expected_job_id': self.__expected_job_id, 'expected_root': str(self.__root_p)}, 'conversation_id': self.__conversation_id, 'has_subagent_threads': bool(self.__completed_turn_sub_ids or self.__db_children), 'native_backend': str(self.__paths['data_dir']), 'platform': 'opencode', 'primary': not self.__child, 'source_file': str(self.__db_path), 'turns': TurnArtifactAdapter.attach_turns([turn for turn, _ in self.__turn_entries], self.__messages, self.__parts_by_msg, conversation_id=self.__conversation_id, session_dir=self.__session.get('directory') or self.__root_p)}
		if self.__paths.get('instance'):
			out['instance'] = self.__paths['instance']
		return out
	# @used-by :meth:`TurnScanner.__visit_one_subagent_part()`
	@staticmethod
	def __extract_child_grand_ids(s_name: str, s_args: dict[str, Any], state: dict[str, Any], out_full: str, sub_id: str) -> list[str]:
		if 'subagent' != s_name:
			r: list[str] = []
		else:
			meta = state.get('metadata') if isinstance(state.get('metadata'), dict) else {}
			r = dfh_oc_extract_subagent_session_ids('\n'.join((str(meta.get('sessionID') or ''), str(s_args.get('sessionID') or ''), out_full)), exclude=sub_id)
		return r
	# @used-by :meth:`TurnScanner.__normalized_child_read_rows()`
	@staticmethod
	def __normalize_read_part(part: dict[str, Any]) -> dict[str, Any] | None:
		pdata = part.get('data') if 'tool' == part.get('type') else None
		state = pdata.get('state') if isinstance(pdata, dict) and 'read' == pdata.get('name') else None
		r: dict[str, Any] | None = None
		if isinstance(state, dict) and 'error' != state.get('status'):
			inp = state.get('input') or {}
			pos_int = lambda k: inp[k] if int is type(inp.get(k)) and 0 < inp[k] else None
			start, lim = (pos_int('offset'), pos_int('limit'))
			args: dict[str, Any] = {'Path': str(inp.get('path') or '')}
			if None is not lim:
				base = 1 if None is start else start
				args['StartLine'], args['EndLine'] = (base, base + lim - 1)
			elif None is not start:
				args['StartLine'] = start
			r = {'args': args, 'name': 'read_file'}
		return r
	# @used-by :meth:`TurnScanner.__resolve_subagent_child()`
	@classmethod
	def __normalized_child_read_rows(cls, child_msgs: list[dict[str, Any]], child_parts: dict[str, list[dict[str, Any]]]) -> list[dict[str, Any]]:
		rows: list[dict[str, Any]] = []
		for msg in child_msgs:
			calls = [c for p in child_parts.get(str(msg['id']), ()) for c in (cls.__normalize_read_part(p),) if None is not c]
			if calls:
				rows.append({'tool_calls': calls})
		return rows
	# 2026-12-12 "Harden live OpenCode self-hosting latency and worker isolation": https://github.com/dmitry-ai/harness/issues/695
	# @used-by :meth:`TurnScanner.__record_tool_part()`
	@staticmethod
	def __part_ordinal(part: dict[str, Any]) -> int | None:
		raw = part.get('ordinal')
		return raw if isinstance(raw, int) and (not isinstance(raw, bool)) else None
	# @used-by :meth:`TurnScanner.__append_steered_user()`
	# @used-by :meth:`TurnScanner.__scan_active_msg()`
	@staticmethod
	def __reopen_if_resumed(cur: dict[str, Any]) -> None:
		# 2026-12-29
		# "Extract OpenCode SessionLivenessHelper for single-turn completion":
		# https://github.com/dmitry-ai/harness/issues/1220
		if None is not cur['completion_step']:
			cur.update({'aborted': False, 'completed': False, 'completion_step': None, 'final_step': None, 'response': None, 'response_timestamp': None})
