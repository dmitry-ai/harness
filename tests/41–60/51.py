# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Harness.Command import CommandParser as _warm_cp
from Df.Harness.Completion.JournalReconciler import JournalReconciler
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer as _warm_atp
from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy as _warm_gep
from Df.Harness.Gate.LiteOverrideStore import LiteOverrideStore as _warm_los
from Df.Harness.Gate.StopChecksGate import StopChecksGate as _warm_sc
from Df.Harness.Hook.ContinuationGuard import ContinuationGuard as _warm_cg
from Df.Harness.Hook.EmergencyCapturer import EmergencyCapturer as _warm_ec
from Df.Harness.Hook.StopGate import StopGate
from Df.Harness.Hook.SubagentChecker import SubagentChecker
from Df.Harness.Hook.WorkspaceContextFacade import WorkspaceContextFacade
from Df.Harness.Platform.Antigravity.TurnScanner import TurnScanner
from Df.Harness.Tdd.EventsExtractor import EventsExtractor
from Df.Harness.Tdd.OutcomeParser import OutcomeParser as _warm_op
from Df.Harness.lib import completion_checks, hook_opencode_ops as _warm_oc, hook_runtime_ops as _warm_hr, hook_subagent_ops, hook_trace_cache, journal as _warm_j, path_resolve, trace_common, turn_routing_ops as _warm_tr
from Df.Harness.lib.hook_pre_invocation_ops import dfh_expected_turn_key
# 2026-12-28
# "Preserve emergency_mode completion provenance in dfh_resolve_sync_provenance":
# https://github.com/dmitry-ai/harness/issues/1170
from Df.Harness.lib.journal_sync_ops import dfh_resolve_sync_provenance
from agent_tools import cli_output_json as _warm_coj, gates as _warm_gates, path_registry as _warm_pr, source_grounding as _warm_sg
from agent_tools.platforms import trace_common as legacy_trace_common
import json
import sqlite3
import tempfile
import unittest
# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
class T51(unittest.TestCase):
	_CID = 'dc74ef1d-283f-42ae-9d9c-164bf87948ed'
	_SUB_A = '14db7a1b-b1ce-4cb7-ac6c-27718b1081e2'
	_SUB_B = '24db7a1b-b1ce-4cb7-ac6c-27718b1081e3'
	_WARM = (WorkspaceContextFacade, _warm_atp, _warm_cg, _warm_coj, _warm_cp, _warm_ec, _warm_gates, _warm_gep, _warm_hr, _warm_j, _warm_los, _warm_oc, _warm_op, _warm_pr, _warm_sc, _warm_sg, _warm_tr, path_resolve.dfh_load_registry())
	# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		self.assertFalse(hasattr(trace_common, 'dfh_is_waiting_status_stub'))
		self.assertFalse(hasattr(legacy_trace_common, 'is_waiting_status_stub'))
		for attr in ('_WAIT_STUB_EN_RE', '_WAIT_STUB_FENCE_RE', '_WAIT_STUB_QUOTE_RE', '_WAIT_STUB_RU_BG_RE', '_WAIT_STUB_RU_RE'):
			self.assertFalse(hasattr(trace_common, attr), attr)
		en_stub = 'Waiting for the remaining 2 subagents to complete their review.'
		self.assertEqual([], completion_checks.dfh_intermediate_or_language_issues([{'text': 'Implement the fix.'}], en_stub))
		ru_err = completion_checks.dfh_intermediate_or_language_issues([{'text': 'Реализуй 555'}], 'I dispatched arch-auditor while waiting for its verdict.')
		self.assertTrue(any(('TEXT-1:' in e for e in ru_err)) and (not any(('FILE-3 / REVIEW-1:' in e for e in ru_err))))
	# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			base = [{'step_index': 0, 'type': 'USER_INPUT', 'content': 'Реализуй 555'}, {'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'invoke_subagent', 'args': {'TypeName': 'arch-auditor'}}]}, {'step_index': 2, 'type': 'GENERIC', 'content': json.dumps({'conversationId': self._SUB_A})}]
			# 2026-12-31
			# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
			# https://github.com/dmitry-ai/harness/issues/1550
			# RATCHET-OK: Issue #1550 allows a single-line status naming arch-auditor while rejecting targetless wait prose
			_, b1, p1 = self._seed_stop_fixture(root / 'c1', [*base, {'step_index': 3, 'type': 'PLANNER_RESPONSE', 'content': 'Waiting for work.'}], sub_running=True)
			self.assertEqual('continue', StopGate(p1, backend_override=b1, settings_fn=lambda: {}).run()['decision'])
			_, b2, p2 = self._seed_stop_fixture(root / 'c1', base, sub_running=True)
			self.assertEqual('allow', StopGate(p2, backend_override=b2, settings_fn=lambda: {}).run()['decision'])
	# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		seg_dup = [{'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'invoke_subagent', 'args': {}}, {'name': 'invoke_subagent', 'args': {}}]}, {'type': 'GENERIC', 'content': json.dumps({'conversationId': self._SUB_A})}, {'type': 'GENERIC', 'content': json.dumps({'conversationId': self._SUB_B})}, {'type': 'SYSTEM_MESSAGE', 'content': f'[Message] timestamp=2026-12-27T09:00:00Z sender={self._SUB_A} content=msg1'}, {'type': 'SYSTEM_MESSAGE', 'content': f'[Message] timestamp=2026-12-27T09:01:00Z sender={self._SUB_A} content=msg2'}, {'type': 'GENERIC', 'content': f'<SYSTEM_MESSAGE>Subagent completed sender={self._SUB_B}</SYSTEM_MESSAGE>'}]
		st_dup = hook_subagent_ops.dfh_extract_segment_subagent_state(seg_dup)
		self.assertTrue(SubagentChecker(st_dup, self._CID, None).run())
		seg_wake = [{'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'invoke_subagent', 'args': {}}]}, {'type': 'GENERIC', 'content': json.dumps({'conversationId': self._SUB_A})}, {'type': 'SYSTEM_MESSAGE', 'content': f'[Message] timestamp=2026-12-27T09:00:00Z sender=system content=Subagent {self._SUB_A} has gone idle.'}]
		self.assertFalse(SubagentChecker(hook_subagent_ops.dfh_extract_segment_subagent_state(seg_wake), self._CID, None).run())
		seg_wake.append({'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'send_message', 'args': {'Recipient': self._SUB_A}}]})
		self.assertTrue(SubagentChecker(hook_subagent_ops.dfh_extract_segment_subagent_state(seg_wake), self._CID, None).run())
		seg_wake.append({'type': 'SYSTEM_MESSAGE', 'content': f'[Message] timestamp=2026-12-27T09:05:00Z sender=system content=Subagent {self._SUB_A} has gone idle.'})
		self.assertFalse(SubagentChecker(hook_subagent_ops.dfh_extract_segment_subagent_state(seg_wake), self._CID, None).run())
	# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			sc = self._make_scanner(root, root / 'missing.db', {})
			seg_rows = [{'step_index': 520, 'type': 'PLANNER_RESPONSE', 'content': 'I dispatched arch-auditor while waiting for its verdict.'}]
			# 2026-12-28
			# "Remove unused segment accumulator parameter in Antigravity TurnScanner":
			# https://github.com/dmitry-ai/harness/issues/1164
			self._write_turn_state(root, 0, {'journal_required': True, 'prepared': None, 'status': 'open'})
			self.assertTrue(sc._TurnScanner__should_defer_segment(0, 521, seg_rows))
			self.assertEqual((False, None), sc._TurnScanner__resolve_segment_completion(0, 521, seg_rows))
			self._write_turn_state(root, 0, {'journal_required': True, 'prepared': {'response_sha256': 'a' * 64}, 'status': 'prepared'})
			with patch('Df.Harness.Hook.SubagentChecker.dfh_query_summary_children') as q_mock:
				self.assertEqual((True, seg_rows[-1]['content']), sc._TurnScanner__resolve_segment_completion(0, 521, seg_rows))
				self._write_turn_state(root, 0, {'journal_required': True, 'prepared': None, 'status': 'open'})
				sc_rec = self._make_scanner(root, root / 'missing.db', {f'{self._CID}-0': ({'request_ids': [f'{self._CID}-0']}, 1)})
				self.assertEqual((True, seg_rows[-1]['content']), sc_rec._TurnScanner__resolve_segment_completion(0, 521, seg_rows))
				self.assertEqual(0, q_mock.call_count)
	# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / 'ꙮ').mkdir(parents=True)
			t0 = {'aborted': False, 'completed': True, 'completion_step': 4, 'final_step': 4, 'owned': True, 'requests': [{'id': f'{self._CID}-0', 'text': 'hi'}], 'response': 'bad', 'start_step': 0, 'turn_id': f'ag-{self._CID}-0'}
			t1 = {'aborted': False, 'completed': False, 'completion_step': None, 'final_step': None, 'owned': True, 'requests': [{'id': f'{self._CID}-5', 'text': 'next'}], 'response': None, 'start_step': 5, 'turn_id': f'ag-{self._CID}-5'}
			native_fail = {'active_turn_id': t1['turn_id'], 'conversation_id': self._CID, 'native_backend': str(root), 'platform': 'antigravity', 'primary': True, 'source_file': str(root / 'tx.jsonl'), 'turns': [t0, t1]}
			val_fail = {'admission_failure': {'detail': 'gate'}, 'exec5_check': {'verified': True}, 'journal': str(root / 'ꙮ'), 'key': 'k-fail', 'prepared': None, 'status': 'open'}
			conflicts: list = []
			ops = {'conflict': lambda *a, **k: (conflicts.append(a), {'status': 'conflict', 'turn_key': 'k-fail'})[1], 'state': lambda *a, **k: (root / 'k-fail.json', val_fail)}
			with patch('Df.Harness.Completion.JournalReconciler.dfh_ensure_project_journal_upgraded'), patch('Df.Harness.Completion.JournalReconciler.dfh_canonicalize_root_dir', return_value=root):
				res_fail = JournalReconciler(root, self._CID, preloaded_native=native_fail, _ops=ops).run()
				native_merged = {**native_fail, 'turns': [{**t0, 'completed': False, 'requests': [t0['requests'][0], t1['requests'][0]], 'response': None}]}
				res_merged = JournalReconciler(root, self._CID, preloaded_native=native_merged, _ops=ops).run()
			self.assertTrue((not res_fail['valid']) and 1 == len(conflicts) and res_merged['valid'] and [] == res_merged['turns'])
	# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		seg = [{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'invoke_subagent', 'args': {}}, {'name': 'invoke_subagent', 'args': {}}]}, {'step_index': 2, 'type': 'GENERIC', 'content': json.dumps({'conversationId': self._SUB_A})}, {'step_index': 3, 'type': 'GENERIC', 'content': json.dumps({'conversationId': self._SUB_B})}, {'step_index': 4, 'type': 'SYSTEM_MESSAGE', 'content': f'[Message] timestamp=2026-12-27T09:00:00Z sender={self._SUB_A} content=a1'}, {'step_index': 5, 'type': 'SYSTEM_MESSAGE', 'content': f'[Message] timestamp=2026-12-27T09:01:00Z sender={self._SUB_A} content=a2'}, {'step_index': 6, 'type': 'PLANNER_RESPONSE', 'content': 'Interim reply.'}]
		self.assertTrue(EventsExtractor.antigravity_segment_is_interrupted(seg))
		seg.append({'step_index': 7, 'type': 'SYSTEM_MESSAGE', 'content': f'[Message] timestamp=2026-12-27T09:02:00Z sender=system content=Subagent {self._SUB_B} has gone idle.'})
		seg.append({'step_index': 8, 'type': 'PLANNER_RESPONSE', 'content': 'Final reply.'})
		self.assertFalse(EventsExtractor.antigravity_segment_is_interrupted(seg))
	# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			# 2026-12-31
			# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
			# https://github.com/dmitry-ai/harness/issues/1550
			# RATCHET-OK: Issue #1550 caps stuck targetless active-wait rejections at 2 via ActiveWaitStopGuard before degrading to allow without EmergencyCapturer
			base = [{'step_index': 0, 'type': 'USER_INPUT', 'content': 'Реализуй 555'}, {'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'invoke_subagent', 'args': {'TypeName': 'arch-auditor'}}]}, {'step_index': 2, 'type': 'GENERIC', 'content': json.dumps({'conversationId': self._SUB_A})}, {'step_index': 3, 'type': 'PLANNER_RESPONSE', 'content': 'Still working.'}]
			_, b1, p1 = self._seed_stop_fixture(root / 'obey', [*base, {'step_index': 4, 'type': 'PLANNER_RESPONSE', 'content': ''}], sub_running=True)
			self.assertEqual('allow', StopGate(p1, backend_override=b1, settings_fn=lambda: {}).run()['decision'])
			_, b2, p2 = self._seed_stop_fixture(root / 'obey', base, sub_running=True)
			with patch('Df.Harness.Hook.EmergencyCapturer.dfh_record_emergency_locked') as rec_mock:
				self.assertEqual('continue', StopGate(p2, backend_override=b2, settings_fn=lambda: {}).run()['decision'])
				self.assertEqual('continue', StopGate({**p2, 'continuationActive': True, 'executionNum': 2}, backend_override=b2, settings_fn=lambda: {}).run()['decision'])
				self.assertEqual('allow', StopGate({**p2, 'continuationActive': True, 'executionNum': 3}, backend_override=b2, settings_fn=lambda: {}).run()['decision'])
				self.assertEqual(0, rec_mock.call_count)
	# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			sc = self._make_scanner(root, root / 'missing.db', {})
			seg_rows = [{'step_index': 520, 'type': 'PLANNER_RESPONSE', 'content': 'Opted-out final reply.'}]
			# 2026-12-28
			# "Remove unused segment accumulator parameter in Antigravity TurnScanner":
			# https://github.com/dmitry-ai/harness/issues/1164
			self.assertEqual((True, 'Opted-out final reply.'), sc._TurnScanner__resolve_segment_completion(0, 521, seg_rows))
			self._write_turn_state(root, 0, {'aspect_policy': {'effective': {'grants': {'file3.journal_required': ['chat_reply']}}}, 'prepared': None, 'status': 'open'})
			self.assertEqual((True, 'Opted-out final reply.'), sc._TurnScanner__resolve_segment_completion(0, 521, seg_rows))
			self._write_turn_state(root, 0, {'admission_failure': {'detail': 'gate'}, 'prepared': None, 'status': 'open'})
			self.assertEqual((True, 'Opted-out final reply.'), sc._TurnScanner__resolve_segment_completion(0, 521, seg_rows))
			# 2027-01-01
			# "Preserve active-wait turn boundaries on retryable preparation failures":
			# https://github.com/dmitry-ai/harness/issues/1605
			self._write_turn_state(root, 0, {'admission_failure': {'detail': 'gate'}, 'prepared': None, 'requests': [{'native_step': 0}, {'native_step': 521}], 'status': 'open'})
			self.assertEqual((False, None), sc._TurnScanner__resolve_segment_completion(0, 521, seg_rows))
			seg_sub = [{'step_index': 518, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'invoke_subagent', 'args': {}}]}, {'step_index': 519, 'type': 'GENERIC', 'content': json.dumps({'conversationId': self._SUB_A})}, {'step_index': 520, 'type': 'PLANNER_RESPONSE', 'content': 'Dispatched while waiting.'}]
			self._write_turn_state(root, 0, {'journal_required': True, 'prepared': None, 'status': 'open'})
			self.assertEqual((False, None), sc._TurnScanner__resolve_segment_completion(0, 521, seg_sub))
			self._write_turn_state(root, 0, {'prepared': None, 'readiness_check': {'verified': False}, 'status': 'open'})
			self.assertEqual((False, None), sc._TurnScanner__resolve_segment_completion(0, 521, seg_sub))
			self._write_turn_state(root, 0, {'admission_failure': {'detail': 'gate'}, 'prepared': None, 'status': 'open'})
			self.assertEqual((False, None), sc._TurnScanner__resolve_segment_completion(0, 521, seg_sub))
	# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		seg_prior_wake = [{'type': 'SYSTEM_MESSAGE', 'content': f'[Message] timestamp=2026-12-27T09:00:00Z sender={self._SUB_A} content=r1'}, {'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'send_message', 'args': {'Recipient': self._SUB_A}}]}]
		st_pw = hook_subagent_ops.dfh_extract_segment_subagent_state(seg_prior_wake)
		self.assertTrue(1 == st_pw['spawned'] and SubagentChecker(st_pw, self._CID, None).run())
		seg_prior_new = [{'type': 'SYSTEM_MESSAGE', 'content': f'[Message] timestamp=2026-12-27T09:00:00Z sender={self._SUB_A} content=old'}, {'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'invoke_subagent', 'args': {}}]}, {'type': 'GENERIC', 'content': json.dumps({'conversationId': self._SUB_B})}]
		self.assertTrue(SubagentChecker(hook_subagent_ops.dfh_extract_segment_subagent_state(seg_prior_new), self._CID, None).run())
		seg_batch = [{'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'invoke_subagent', 'args': {}}, {'name': 'invoke_subagent', 'args': {}}]}, {'type': 'GENERIC', 'content': json.dumps({'conversationId': self._SUB_A})}, {'type': 'GENERIC', 'content': json.dumps({'conversationId': self._SUB_B})}, {'type': 'SYSTEM_MESSAGE', 'content': f'[Message] timestamp=2026-12-27T09:00:00Z sender={self._SUB_A} content=ok\n[Message] timestamp=2026-12-27T09:00:01Z sender=system content=Subagent {self._SUB_B} has gone idle.'}]
		self.assertFalse(SubagentChecker(hook_subagent_ops.dfh_extract_segment_subagent_state(seg_batch), self._CID, None).run())
	# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			tk, _ = self._write_turn_state(root, 0, {'journal_required': True, 'prepared': None, 'status': 'open'})
			scratch = (root / 'ꘖ/data/scratch' / f'answer-{tk}.md').as_posix()
			seg_open = [{'step_index': 1, 'type': 'SYSTEM_MESSAGE', 'content': f'Harness PreInvocation: turn-begin initialized (turn_key={tk}, scratch_answer={scratch}).'}, {'step_index': 2, 'type': 'PLANNER_RESPONSE', 'content': 'Interim reply.'}]
			self.assertTrue(EventsExtractor.antigravity_segment_is_interrupted(seg_open))
			self._write_turn_state(root, 0, {'aspect_policy': {'effective': {'grants': {'file3.journal_required': ['chat_reply']}}}, 'prepared': None, 'status': 'open'})
			self.assertFalse(EventsExtractor.antigravity_segment_is_interrupted(seg_open))
	# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		raw_rows = [{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'invoke_subagent', 'args': {}}, {'name': 'invoke_subagent', 'args': {}}]}, {'step_index': 2, 'type': 'GENERIC', 'content': json.dumps({'conversationId': self._SUB_A})}, {'step_index': 3, 'type': 'GENERIC', 'content': json.dumps({'conversationId': self._SUB_B})}, {'step_index': 4, 'type': 'SYSTEM_MESSAGE', 'content': f'[Message] timestamp=2026-12-27T09:00:00Z sender={self._SUB_A} content=a1'}, {'step_index': 5, 'type': 'PLANNER_RESPONSE', 'content': 'Interim reply.'}]
		proxies = hook_trace_cache.dfh_parse_jsonl_bytes(('\n'.join((json.dumps(r) for r in raw_rows)) + '\n').encode('utf-8'))
		self.assertTrue((not isinstance(proxies[0], dict)) and EventsExtractor.antigravity_segment_is_interrupted(proxies))
		opt_ts = {'aspect_policy': {'effective': {'grants': {'file3.journal_required': ['chat_reply']}}}, 'prepared': None, 'status': 'open'}
		rc_ts = {'prepared': None, 'readiness_check': {'verified': False}, 'status': 'open'}
		no_final = [{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'read_file', 'args': {'Path': 'a.py'}}]}]
		self.assertTrue(SubagentChecker.is_segment_deferred(no_final, {'has_next_user': True, 'turn_state': opt_ts}))
		self.assertTrue(SubagentChecker.is_segment_deferred(no_final, {'has_next_user': True, 'turn_state': rc_ts}))
		self.assertFalse(SubagentChecker.is_segment_deferred(proxies, {'has_next_user': True, 'turn_state': opt_ts}))
		# 2027-01-01
		# "Preserve active-wait turn boundaries on retryable preparation failures":
		# https://github.com/dmitry-ai/harness/issues/1605
		self.assertTrue(SubagentChecker.is_segment_deferred(proxies, {'has_next_user': True, 'turn_state': rc_ts}))
		self.assertTrue(SubagentChecker.is_segment_deferred(proxies, {'has_next_user': True, 'turn_state': {'admission_failure': {'detail': 'doc4'}, 'prepared': None, 'status': 'open'}}))
	# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			fail_prep = [{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': 'python harness.py answer-prepare "."'}}]}, {'step_index': 2, 'type': 'GENERIC', 'content': 'Command exited with code 2.\n{"valid": false}'}, {'step_index': 3, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'invoke_subagent', 'args': {}}]}, {'step_index': 4, 'type': 'GENERIC', 'content': json.dumps({'conversationId': self._SUB_A})}, {'step_index': 5, 'type': 'PLANNER_RESPONSE', 'content': 'Working.'}]
			self.assertTrue(EventsExtractor.antigravity_segment_is_interrupted(fail_prep))
			self.assertTrue(SubagentChecker.is_segment_deferred(fail_prep, {'has_next_user': False, 'session_id': self._CID}))
			tk, _ = self._write_turn_state(root, 0, {'emergency_capture': {'journal_steps': [1]}, 'journal_record': {'journal_steps': [1]}, 'prepared': None, 'status': 'open'})
			scratch = (root / 'ꘖ/data/scratch' / f'answer-{tk}.md').as_posix()
			seg_em = [{'step_index': 1, 'type': 'SYSTEM_MESSAGE', 'content': f'Harness PreInvocation: turn-begin initialized (turn_key={tk}, scratch_answer={scratch}).'}, {'step_index': 2, 'type': 'PLANNER_RESPONSE', 'content': 'Emergency captured.'}]
			self.assertFalse(EventsExtractor.antigravity_segment_is_interrupted(seg_em))
			tgt = root / 'target'
			self._write_turn_state(tgt, 0, {'conversation_id': self._CID, 'journal_required': True, 'native_start_step': 0, 'prepared': None, 'status': 'open'})
			self._write_turn_state(root, 0, {'conversation_id': self._CID, 'handed_off_to': {'project_root': str(tgt)}, 'native_start_step': 0, 'status': 'handed_off'})
			self.assertFalse(EventsExtractor.antigravity_segment_is_interrupted(seg_em))
	# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		prep_ts = {'journal_required': True, 'prepared': {'body_sha256': 'abc'}, 'status': 'prepared'}
		seg_bg = [{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': 'dev'}}]}, {'step_index': 2, 'type': 'GENERIC', 'content': 'Tool is running as a background task with task id: cid/task-99'}, {'step_index': 3, 'type': 'PLANNER_RESPONSE', 'content': 'Ready reply.'}]
		self.assertFalse(SubagentChecker.is_segment_deferred(seg_bg, {'has_next_user': False, 'turn_state': prep_ts}))
		self.assertFalse(SubagentChecker.is_segment_deferred(seg_bg, {'has_next_user': True, 'turn_state': prep_ts}))
		seg_sub = [{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'invoke_subagent', 'args': {}}]}, {'step_index': 2, 'type': 'GENERIC', 'content': json.dumps({'conversationId': self._SUB_A})}, {'step_index': 3, 'type': 'PLANNER_RESPONSE', 'content': 'Prepared reply.'}]
		self.assertFalse(SubagentChecker.is_segment_deferred(seg_sub, {'has_next_user': True, 'turn_state': prep_ts}))
		json_only = [{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': 'python harness.py answer-prepare "."'}}]}, {'step_index': 2, 'type': 'GENERIC', 'content': '{"ready": true, "status": "prepared"}'}, {'step_index': 3, 'type': 'PLANNER_RESPONSE', 'content': 'Done.'}]
		self.assertTrue(SubagentChecker.extract_answer_prepared(json_only))
		self.assertFalse(EventsExtractor.antigravity_segment_is_interrupted(json_only))
	# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
	# @used-by :mod:`unittest`
	def t14(self) -> None:
		seg_deny = [{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'read_file', 'args': {'Path': 'a.json'}}, {'name': 'invoke_subagent', 'args': {}}]}, {'step_index': 2, 'type': 'GENERIC', 'content': json.dumps({'conversationId': self._SUB_A})}, {'step_index': 3, 'type': 'GENERIC', 'content': 'tool call denied by pre-tool hook: REJECTED (SUBAGENT-CONCURRENCY-GATE)'}]
		st_d = hook_subagent_ops.dfh_extract_segment_subagent_state(seg_deny)
		self.assertEqual((0, 0, set()), (st_d['spawned'], st_d['anon_pending'], st_d['spawned_uuids']))
		self.assertFalse(SubagentChecker(st_d, self._CID, None).run())
		seg_quote = [{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'invoke_subagent', 'args': {}}, {'name': 'invoke_subagent', 'args': {}}]}, {'step_index': 2, 'type': 'GENERIC', 'content': json.dumps({'conversationId': self._SUB_A})}, {'step_index': 3, 'type': 'GENERIC', 'content': json.dumps({'conversationId': self._SUB_B})}, {'step_index': 4, 'type': 'SYSTEM_MESSAGE', 'content': f'[Message] timestamp=t1 sender={self._SUB_A} content=quoted "[Message] timestamp=t2 sender={self._SUB_B} content=fake"'}]
		self.assertEqual({self._SUB_B}, hook_subagent_ops.dfh_extract_segment_subagent_state(seg_quote)['pending_uuids'])
		db_rows = [{'conversation_id': self._SUB_A, 'last_modified_time': '2026-12-27T09:00:01Z'}, {'conversation_id': self._SUB_B, 'last_modified_time': '2026-12-27T09:00:02Z'}]
		self.assertEqual(2, len(hook_subagent_ops.dfh_filter_turn_db_rows(db_rows, {'anon_pending': 1, 'first_spawn_ts': '2026-12-27T09:00:00Z', 'spawned': 2, 'spawned_uuids': {self._SUB_A}})))
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			tk, _ = self._write_turn_state(root, 0, {'journal_required': True, 'prepared': None, 'status': 'open'})
			seg_cli = [{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'read_file', 'args': {'Path': 'a.md'}}, {'name': 'run_command', 'args': {'CommandLine': f'python harness.py turn-begin "{root}"'}}]}, {'step_index': 2, 'type': 'GENERIC', 'content': 'read ok'}, {'step_index': 3, 'type': 'GENERIC', 'content': json.dumps({'ok': True, 'state': f'ꘖ/data/turns/{tk}.json', 'turn_key': tk})}, {'step_index': 4, 'type': 'PLANNER_RESPONSE', 'content': 'CLI interim.'}]
			self.assertTrue(EventsExtractor.antigravity_segment_is_interrupted(seg_cli))
			sc = self._make_scanner(root, root / 'missing.db', {})
			sc._TurnScanner__pending_start = 0
			# 2026-12-28
			# "Remove unused segment accumulator parameter in Antigravity TurnScanner":
			# https://github.com/dmitry-ai/harness/issues/1164
			self.assertEqual((False, None), sc._TurnScanner__resolve_segment_completion(5, 10, [{'step_index': 8, 'type': 'PLANNER_RESPONSE', 'content': 'Mid chain.'}]))
	# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
	# @used-by :mod:`unittest`
	def t15(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			bg = [{'step_index': 0, 'type': 'USER_INPUT', 'content': 'run'}, {'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': 'pytest'}}]}]
			_, b3, p3 = self._seed_stop_fixture(root / 'c3', bg, sub_running=False)
			self.assertEqual('allow', StopGate(p3, backend_override=b3, settings_fn=lambda: {}).run()['decision'])
			_, b4, p4 = self._seed_stop_fixture(root / 'c3', [*bg, {'step_index': 2, 'type': 'PLANNER_RESPONSE', 'content': 'Running tests in background.'}], sub_running=False)
			self.assertEqual('continue', StopGate(p4, backend_override=b4, settings_fn=lambda: {}).run()['decision'])
	# 2026-12-27
	# "Guard unprepared intermediate segments from conflict release in JournalReconciler":
	# https://github.com/dmitry-ai/harness/issues/1073
	# @used-by :mod:`unittest`
	def t16(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root, tx = (Path(td).resolve(), Path(td).resolve() / 'tx.jsonl')
			(root / 'ꙮ').mkdir(parents=True)
			tx.write_text('\n'.join((json.dumps({'step_index': 4, 'type': 'PLANNER_RESPONSE'}), json.dumps({'blob': 'x' * 70000, 'step_index': 7, 'type': 'CHECKPOINT'}), '{"step_index": 8, "broken')) + '\n', encoding='utf-8')
			t0 = {'aborted': False, 'completed': True, 'completion_step': 4, 'final_step': 4, 'owned': True, 'requests': [{'id': f'{self._CID}-0', 'text': 'hi'}], 'response': 'interim', 'start_step': 0, 'turn_id': f'ag-{self._CID}-0'}
			val = {'exec5_check': {'verified': True}, 'journal': str(root / 'ꙮ'), 'journal_required': True, 'key': 'k-mid', 'prepared': None, 'recovered_after_delivery': False, 'status': 'open'}
			calls: list[str] = []
			ops = {'conflict': lambda *a, **k: (calls.append('c'), {'status': 'conflict', 'turn_key': 'k-mid'})[1], 'record': lambda *a, **k: (calls.append('r'), (_ for _ in ()).throw(ValueError('unprepared')))[1], 'state': lambda *a, **k: (root / 'k-mid.json', dict(val))}
			nat = {'active_turn_id': None, 'conversation_id': self._CID, 'native_backend': str(root), 'platform': 'antigravity', 'primary': True, 'source_file': str(tx), 'turns': [t0]}
			with patch('Df.Harness.Completion.JournalReconciler.dfh_ensure_project_journal_upgraded'), patch('Df.Harness.Completion.JournalReconciler.dfh_canonicalize_root_dir', return_value=root), patch('Df.Harness.Journal.LivenessProbe.LivenessProbe.classify_antigravity_liveness', return_value='running_live'):
				r_tx = JournalReconciler(root, self._CID, preloaded_native=nat, _ops=ops).run()
				r_end = JournalReconciler(root, self._CID, preloaded_native={**nat, 'source_file': str(root / 'missing.jsonl')}, _ops=ops).run()
				r_adopt = JournalReconciler(root, self._CID, adopt_conflict=True, preloaded_native=nat, _ops=ops).run()
			self.assertEqual((True, [], t0['turn_id'], [t0['turn_id']]), (r_tx['valid'], r_tx['turns'], r_tx['pending_native_turn'], r_tx['deferred_unprepared_turns']))
			self.assertEqual((False, 'conflict', False, ['r', 'c', 'r', 'c']), (r_end['valid'], r_end['turns'][0]['status'], r_adopt['valid'], calls))
	# 2026-12-27
	# "Guard unprepared intermediate segments from conflict release in JournalReconciler":
	# https://github.com/dmitry-ai/harness/issues/1073
	# @used-by :mod:`unittest`
	def t17(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root, tx, db_f, tx_live = (Path(td).resolve(), Path(td).resolve() / 'tx.jsonl', Path(td).resolve() / 'opencode.db', Path(td).resolve() / 'live.jsonl')
			(root / 'ꙮ').mkdir(parents=True)
			tx.write_text('\n'.join((json.dumps({'step_index': 4, 'type': 'PLANNER_RESPONSE'}), json.dumps({'step_index': 5, 'type': 'USER_INPUT'}), json.dumps({'step_index': 6, 'type': 'PLANNER_RESPONSE'}))) + '\n', encoding='utf-8')
			tx_live.write_text('\n'.join((json.dumps({'step_index': 4, 'type': 'PLANNER_RESPONSE'}), json.dumps({'step_index': 7, 'type': 'CHECKPOINT'}))) + '\n', encoding='utf-8')
			db_f.write_bytes(b'SQLite format 3\x00' + b'{"step_index":9,"type":"CHECKPOINT"}\n')
			t0 = {'aborted': False, 'completed': True, 'completion_step': 4, 'final_step': 4, 'owned': True, 'requests': [{'id': f'{self._CID}-0', 'text': 'hi'}], 'response': 'done', 'start_step': 0, 'turn_id': f'ag-{self._CID}-0'}
			t1 = {'aborted': False, 'completed': False, 'completion_step': None, 'final_step': None, 'owned': True, 'requests': [{'id': f'{self._CID}-5', 'text': 'next'}], 'response': None, 'start_step': 5, 'turn_id': f'ag-{self._CID}-5'}
			val = {'exec5_check': {'verified': True}, 'journal': str(root / 'ꙮ'), 'journal_required': True, 'key': 'k-sup', 'prepared': None, 'recovered_after_delivery': False, 'status': 'open'}
			ops = {'conflict': lambda *a, **k: {'status': 'conflict', 'turn_key': 'k-sup'}, 'record': lambda *a, **k: (_ for _ in ()).throw(ValueError('unprepared')), 'state': lambda *a, **k: (root / 'k-sup.json', dict(val))}
			base = {'active_turn_id': None, 'conversation_id': self._CID, 'native_backend': str(root), 'platform': 'antigravity', 'primary': True, 'source_file': str(tx), 'turns': [t0]}
			with patch('Df.Harness.Completion.JournalReconciler.dfh_ensure_project_journal_upgraded'), patch('Df.Harness.Completion.JournalReconciler.dfh_canonicalize_root_dir', return_value=root), patch('Df.Harness.Journal.LivenessProbe.LivenessProbe.classify_antigravity_liveness', return_value='running_live'):
				r_ui, r_sup, r_oc = (JournalReconciler(root, self._CID, preloaded_native=base, _ops=ops).run(), JournalReconciler(root, self._CID, preloaded_native={**base, 'active_turn_id': t1['turn_id'], 'source_file': str(tx_live), 'turns': [t0, t1]}, _ops=ops).run(), JournalReconciler(root, self._CID, preloaded_native={**base, 'platform': 'opencode', 'source_file': str(db_f)}, _ops=ops).run())
				with patch('Df.Harness.Journal.ConflictReconcileCompatibility.ConflictReconcileCompatibility.resolve_delivered_suffix_turn', return_value=(t0, 'tampered')):
					r_suf = JournalReconciler(root, self._CID, preloaded_native={**base, 'source_file': str(tx_live)}, _ops=ops).run()
			with patch('Df.Harness.Completion.JournalReconciler.dfh_ensure_project_journal_upgraded'), patch('Df.Harness.Completion.JournalReconciler.dfh_canonicalize_root_dir', return_value=root), patch('Df.Harness.Journal.LivenessProbe.LivenessProbe.classify_antigravity_liveness', return_value='idle_has_completed_turns'):
				r_idle = JournalReconciler(root, self._CID, preloaded_native={**base, 'source_file': str(tx_live)}, _ops=ops).run()
			self.assertEqual((False, False, False, False, False), (r_ui['valid'], r_sup['valid'], r_oc['valid'], r_suf['valid'], r_idle['valid']))
	# 2026-12-28
	# "Preserve emergency_mode completion provenance in dfh_resolve_sync_provenance":
	# https://github.com/dmitry-ai/harness/issues/1170
	# @used-by :mod:`unittest`
	def t18(self) -> None:
		em = {'completion_provenance': 'emergency_mode', 'prepared': None, 'recovered_after_delivery': True}
		cap = {'completion_provenance': 'stop_gate_emergency_capture', 'prepared': None, 'recovered_after_delivery': True}
		self.assertEqual('emergency_mode', dfh_resolve_sync_provenance(em, adopt_conflict=False))
		self.assertEqual('recovered_native', dfh_resolve_sync_provenance(em, adopt_conflict=True))
		self.assertEqual('stop_gate_emergency_capture', dfh_resolve_sync_provenance(cap, adopt_conflict=False))
	# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
	# @used-by :meth:`T51.t15()`
	# @used-by :meth:`T51.t2()`
	# @used-by :meth:`T51.t7()`
	@classmethod
	def _seed_stop_fixture(cls, root: Path, rows: list[dict], *, sub_running: bool=True) -> tuple[Path, Path, dict]:
		proj, backend = (root / 'proj', root / 'ag')
		(proj / 'ꘖ/data/turns').mkdir(parents=True, exist_ok=True)
		(proj / 'ꙮ').mkdir(parents=True, exist_ok=True)
		t_path = backend / 'brain' / cls._CID / '.system_generated/logs/transcript_full.jsonl'
		t_path.parent.mkdir(parents=True, exist_ok=True)
		t_path.write_text('\n'.join((json.dumps(r) for r in rows)) + '\n', encoding='utf-8')
		db_path = backend / 'conversation_summaries.db'
		if sub_running and (not db_path.is_file()):
			conn = sqlite3.connect(db_path)
			conn.execute('PRAGMA synchronous=OFF')
			conn.execute('CREATE TABLE conversation_summaries (conversation_id TEXT, parent_conversation_id TEXT, status TEXT, not_fully_idle INTEGER, killed INTEGER, last_modified_time TEXT)')
			conn.execute('INSERT INTO conversation_summaries VALUES (?,?,?,?,?,?)', (cls._SUB_A, cls._CID, 'CASCADE_RUN_STATUS_RUNNING', 1, 0, '2026-12-27T09:00:00Z'))
			conn.commit()
			conn.close()
		payload = {'continuationActive': False, 'conversationId': cls._CID, 'cwd': str(proj), 'error': False, 'fullyIdle': False, 'hookEventName': 'Stop', 'terminationReason': 'NO_TOOL_CALL', 'transcriptPath': str(t_path), 'workspacePaths': [str(proj)]}
		return (proj, backend, payload)
	# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
	# @used-by :meth:`T51.t14()`
	# @used-by :meth:`T51.t4()`
	# @used-by :meth:`T51.t8()`
	@classmethod
	def _make_scanner(cls, root: Path, db: Path, j_groups: dict) -> TurnScanner:
		sc = TurnScanner.__new__(TurnScanner)
		sc._TurnScanner__root_p = root
		sc._TurnScanner__backend = root / 'ag'
		sc._TurnScanner__conversation_id = cls._CID
		sc._TurnScanner__paths = {'conversations_db': str(db)}
		sc._TurnScanner__journal_groups = j_groups
		sc._TurnScanner__summary = {'killed': 0, 'last_user_input_step_index': 521, 'not_fully_idle': 0, 'status': 'CASCADE_RUN_STATUS_IDLE'}
		sc._TurnScanner__statuses = {0: (14, 3), 520: (15, 3), 521: (14, 3), 525: (15, 3)}
		sc._TurnScanner__jdir = root / 'ꙮ'
		return sc
	# 2026-12-27 "Harden turn lifecycle gating and journal reservation preservation": https://github.com/dmitry-ai/harness/issues/1003
	# @used-by :meth:`T51.t10()`
	# @used-by :meth:`T51.t12()`
	# @used-by :meth:`T51.t14()`
	# @used-by :meth:`T51.t4()`
	# @used-by :meth:`T51.t8()`
	@classmethod
	def _write_turn_state(cls, root: Path, start: int, state: dict) -> tuple[str, Path]:
		tk = dfh_expected_turn_key(root / 'ag', cls._CID, start)
		t_file = root / 'ꘖ/data/turns' / f'{tk}.json'
		t_file.parent.mkdir(parents=True, exist_ok=True)
		t_file.write_text(json.dumps({'key': tk, **state}), encoding='utf-8')
		return (tk, t_file)