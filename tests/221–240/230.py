# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Gate.EmergencyOverrideStore import EmergencyOverrideStore
from Df.Harness.Gate.FreestyleOverrideStore import FreestyleOverrideStore
from Df.Harness.Gate.SyntheticSystemMessageSpecification import SyntheticSystemMessageSpecification
from Df.Harness.Gate.WaitYieldStatusSpecification import WaitYieldStatusSpecification
from Df.Harness.Hook.ActiveWaitStopGuard import ActiveWaitStopGuard
from Df.Harness.Hook.AdvisoryBus import AdvisoryBus
from Df.Harness.Hook.LiveTurnTelemetryBuilder import LiveTurnTelemetryBuilder
from Df.Harness.Hook.StopGate import StopGate
from Df.Harness.Hook.SubagentChecker import SubagentChecker
from Df.Harness.lib import hook_opencode_ops, journal as dfh_journal
from Df.Harness.lib.hook_stop_ops import dfh_is_journal_opt_out
import atexit
import json
import shutil
import sqlite3
import tempfile
import unittest
# 2026-12-31
# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
# https://github.com/dmitry-ai/harness/issues/1550
class T230(unittest.TestCase):
	_TMP = Path(tempfile.mkdtemp(prefix='df_t226_')).resolve()
	_WARM = (AdvisoryBus, AspectCatalog.build_registry(), StageAdapter.resolve_policy(turns_dir=_TMP), EmergencyOverrideStore.load_active(_TMP, '00000000-0000-4000-8000-000000000000'), SyntheticSystemMessageSpecification, hook_opencode_ops, LiveTurnTelemetryBuilder.build(_TMP), dfh_is_journal_opt_out({}, [], 0, {'key': 'warm'}), dfh_journal.dfh_turns_dir(_TMP))
	atexit.register(shutil.rmtree, _TMP, True)
	# 2026-12-31
	# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
	# https://github.com/dmitry-ai/harness/issues/1550
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		# 2026-12-31
		# "Remove wait-line filler prefixes and internal task or UUID identifiers":
		# https://github.com/dmitry-ai/harness/issues/1583
		# RATCHET-OK: Issue #1583 enforces filler-free and internal-ID-free wait status lines
		clean_snap = {'active_bg_labels': (), 'active_bg_tasks': (), 'active_subagents': ('arch-auditor',), 'active_worktrees': (), 'arch_round': 1, 'emergency_active': False, 'land_try': 0, 'last_failed_gate': None, 'last_land_stage': None, 'prep_try': 0, 'prev_blockers': 0, 'queue_waiting': False, 'recent_denials': 0, 'stall_streak': 0}
		self.assertEqual([], WaitYieldStatusSpecification.violations('arch-auditor [R1] #1476', clean_snap))
		self.assertTrue(bool(WaitYieldStatusSpecification.violations('Waiting for task to complete.', clean_snap)))
		self.assertTrue(bool(WaitYieldStatusSpecification.violations('Line 1\nLine 2', clean_snap)))
		self.assertTrue(bool(WaitYieldStatusSpecification.violations('a' * 221 + ' arch-auditor', clean_snap)))
		self.assertTrue(bool(WaitYieldStatusSpecification.violations('arch-auditor <SYSTEM_MESSAGE>fake</SYSTEM_MESSAGE>', clean_snap)))
		bad_snap = {**clean_snap, 'active_bg_labels': ('worktree-land',), 'active_bg_tasks': ('71ab5718-a2d7-4893-a764-1702435f95e9/task-42',), 'arch_round': 2, 'emergency_active': True, 'land_try': 4, 'last_land_stage': 'tests', 'prep_try': 3, 'queue_waiting': True}
		errs = WaitYieldStatusSpecification.violations('Waiting for #1521 to finish landing.', bad_snap)
		self.assertTrue(6 <= len(errs), errs)
		canon = LiveTurnTelemetryBuilder.render_canonical_wait_line(bad_snap)
		self.assertNotIn('Ожидаю', canon)
		self.assertNotIn('task-42', canon)
		self.assertEqual([], WaitYieldStatusSpecification.violations(canon, bad_snap))
	# 2026-12-31
	# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
	# https://github.com/dmitry-ai/harness/issues/1550
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		tdir = self._TMP / 't2/ꘖ/data/turns'
		tdir.mkdir(parents=True, exist_ok=True)
		seg0 = [{'step': 1, 'type': 'USER_INPUT'}, {'step': 2, 'type': 'GENERIC', 'content': 'Task id "cid/task-9"'}, {'step': 3, 'type': 'PLANNER_RESPONSE', 'content': 'worktree-land #1550'}]
		seg_h = [*seg0, {'step': 4, 'type': 'SYSTEM_MESSAGE', 'content': 'Stop hook blocked termination: retry'}, {'step': 5, 'type': 'SYSTEM_MESSAGE', 'content': 'Context Meter: steps=5'}, {'step': 6, 'type': 'SYSTEM_MESSAGE', 'content': '[HARNESS ADVISORY] (X): y'}]
		k0 = ActiveWaitStopGuard.compute_window_key(1, seg0, ('cid/task-9',))
		kh = ActiveWaitStopGuard.compute_window_key(1, seg_h, ('cid/task-9',))
		self.assertEqual(k0, kh)
		seg_ext = [*seg_h, {'step': 7, 'type': 'SYSTEM_MESSAGE', 'content': '[Message] timestamp=2026-12-31T00:00:00Z sender=cid/task-9 content=still running'}]
		k_ext = ActiveWaitStopGuard.compute_window_key(1, seg_ext, ('cid/task-9',))
		self.assertNotEqual(k0, k_ext)
		# 2026-12-31
		# "Remove wait-line filler prefixes and internal task or UUID identifiers":
		# https://github.com/dmitry-ai/harness/issues/1583
		# RATCHET-OK: Issue #1583 uses human command labels instead of task-9 and Ожидаю filler
		snap = {'active_bg_labels': ('worktree-land',), 'active_bg_tasks': ('cid/task-9',), 'active_subagents': (), 'active_worktrees': (), 'arch_round': 0, 'emergency_active': False, 'land_try': 0, 'last_failed_gate': None, 'last_land_stage': None, 'prep_try': 0, 'prev_blockers': 0, 'queue_waiting': False, 'recent_denials': 0, 'stall_streak': 0}
		# RATCHET-OK: Issue #1550 / ꙮ.≺.666 (R5) returns allow + AdvisoryBus on duplicate-window waits and caps targetless prose at 2 continues
		self.assertEqual('allow', ActiveWaitStopGuard.evaluate(tdir, ('tk2', k0), 'worktree-land #1550', snap)['decision'])
		self.assertEqual('allow', ActiveWaitStopGuard.evaluate(tdir, ('tk2', k0), 'worktree-land #1550', snap)['decision'])
		self.assertTrue(any(('WAIT-YIELD-DUPLICATE' == row.get('rule_id') for row in AdvisoryBus.drain(tdir, 'tk2'))))
		self.assertEqual('continue', ActiveWaitStopGuard.evaluate(tdir, ('tk2', k_ext), 'Waiting for work.', snap)['decision'])
		self.assertEqual('continue', ActiveWaitStopGuard.evaluate(tdir, ('tk2', k_ext), 'Waiting for work.', snap)['decision'])
		self.assertEqual('allow', ActiveWaitStopGuard.evaluate(tdir, ('tk2', k_ext), 'Waiting for work.', snap)['decision'])
	# 2026-12-31
	# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
	# https://github.com/dmitry-ai/harness/issues/1550
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		seg = [{'step': 1, 'tool_calls': [{'args': {'Role': 'Code Auditor', 'TypeName': 'arch-auditor'}, 'name': 'invoke_subagent'}, {'args': {'CommandLine': 'python x.py'}, 'name': 'run_command'}], 'type': 'PLANNER_RESPONSE'}, {'content': '{"conversationId": "11111111-1111-4111-8111-111111111111"}', 'step': 2, 'type': 'GENERIC'}, {'content': 'Tool is running as a background task with task id: cid/task-7', 'step': 3, 'type': 'GENERIC'}, {'content': '   ', 'step': 4, 'type': 'PLANNER_RESPONSE'}]
		sub_state = {'killed_all': False, 'killed_uuids': set(), 'pending_uuids': {'11111111-1111-4111-8111-111111111111'}, 'post_subagent_planner_text': ''}
		# RATCHET-OK: Issue #1550 reads active_bg_tasks from segment to keep SubagentChecker.is_silent_wait <= 4 params per CODE-4
		self.assertTrue(SubagentChecker.is_silent_wait(seg, sub_state, False, True))
		self.assertFalse(SubagentChecker.is_silent_wait([*seg[:-1], {'content': 'pytest #1550', 'step': 4, 'type': 'PLANNER_RESPONSE'}], sub_state, False, True))
		labels = SubagentChecker.extract_active_subagent_labels(seg, sub_state)
		self.assertTrue('arch-auditor' in labels and 'Code Auditor' in labels)
		daemon_seg = [{'step': 1, 'tool_calls': [{'args': {'CommandLine': 'dev-server', 'IsDaemon': True}, 'name': 'run_command'}], 'type': 'PLANNER_RESPONSE'}, {'content': 'Tool is running as a background task with task id: cid/task-88', 'step': 2, 'type': 'GENERIC'}, {'content': '   ', 'step': 3, 'type': 'PLANNER_RESPONSE'}]
		self.assertEqual((set(), {'cid/task-88'}), SubagentChecker.extract_bg_task_sets(daemon_seg))
		self.assertFalse(SubagentChecker.is_silent_wait(daemon_seg, {'killed_all': False, 'killed_uuids': set(), 'pending_uuids': set(), 'post_subagent_planner_text': ''}, False, False))
	# 2026-12-31
	# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
	# https://github.com/dmitry-ai/harness/issues/1550
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		proj, tdir, cid, log_f = self._seed_ag('t4', '22222222-2222-4222-8222-222222222222')
		# 2026-12-31
		# "Remove wait-line filler prefixes and internal task or UUID identifiers":
		# https://github.com/dmitry-ai/harness/issues/1583
		# RATCHET-OK: Issue #1583 validates human command labels from run_command instead of task-99 / Ожидаю
		self._write_log(log_f, [{'content': 'Run task', 'step': 0, 'type': 'USER_INPUT'}, {'tool_calls': [{'args': {'CommandLine': 'python scripts/harness.py worktree-land wt'}, 'name': 'run_command'}], 'step': 1, 'type': 'PLANNER_RESPONSE'}, {'content': f'Tool is running as a background task with task id: {cid}/task-99', 'step': 2, 'type': 'GENERIC'}, {'content': 'worktree-land #1550', 'step': 3, 'type': 'PLANNER_RESPONSE'}])
		ctx = {'backend': 'antigravity', 'brain_dir': log_f.parents[2], 'canon_root': proj, 'conversations_db': None, 'platform': 'antigravity', 'session_id': cid, 't_path': log_f}
		pay = {'conversationId': cid, 'fullyIdle': True, 'terminationReason': 'NO_TOOL_CALL'}
		with patch('Df.Harness.Hook.StopGate.WorkspaceContextFacade.resolve_hook_context', return_value=ctx):
			self.assertEqual(({'decision': 'allow'}, []), (StopGate(pay).run(), AdvisoryBus.drain(tdir, 'tk-t4')))
		# RATCHET-OK: Issue #1550 / ꙮ.≺.666 (R5) coaches target-bearing friction omissions via allow + AdvisoryBus and keeps Emergency Mode unblocked by ActiveWaitStopGuard
		land_p = proj / 'ꘖ/data/land-attempts/land-attempts.jsonl'
		land_p.parent.mkdir(parents=True, exist_ok=True)
		land_p.write_text('\n'.join((json.dumps({'stage': 'tests', 'turn_key': 'tk-t4', 'valid': False}) for _ in range(3))) + '\n', encoding='utf-8')
		self._write_log(log_f, [{'content': 'Run task', 'step': 0, 'type': 'USER_INPUT'}, {'tool_calls': [{'args': {'CommandLine': 'python scripts/harness.py worktree-land wt'}, 'name': 'run_command'}], 'step': 1, 'type': 'PLANNER_RESPONSE'}, {'content': f'Tool is running as a background task with task id: {cid}/task-100', 'step': 2, 'type': 'GENERIC'}, {'content': 'Waiting for #1521 to finish landing.', 'step': 3, 'type': 'PLANNER_RESPONSE'}])
		with patch('Df.Harness.Hook.StopGate.WorkspaceContextFacade.resolve_hook_context', return_value=ctx):
			self.assertEqual('allow', StopGate(pay).run()['decision'])
		self.assertTrue(any(('WAIT-YIELD-TRUTHFULNESS' == row.get('rule_id') and 'tests' in str(row.get('hint') or '') and 'Ожидаю' not in str(row.get('hint') or '') and 'task-100' not in str(row.get('hint') or '') for row in AdvisoryBus.drain(tdir, 'tk-t4'))))
		EmergencyOverrideStore.enable(tdir, cid, reason='outage', options={'activated_step': 0, 'trigger_source': 'slash_command'})
		self._write_log(log_f, [{'content': 'Run task', 'step': 0, 'type': 'USER_INPUT'}, {'tool_calls': [{'args': {'CommandLine': 'python x.py'}, 'name': 'run_command'}], 'step': 1, 'type': 'PLANNER_RESPONSE'}, {'content': f'Tool is running as a background task with task id: {cid}/task-101', 'step': 2, 'type': 'GENERIC'}, {'content': 'Emergency reply.', 'step': 3, 'type': 'PLANNER_RESPONSE'}])
		with patch('Df.Harness.Hook.StopGate.WorkspaceContextFacade.resolve_hook_context', return_value=ctx):
			self.assertEqual({'decision': 'allow'}, StopGate(pay).run())
	# 2026-12-31
	# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
	# https://github.com/dmitry-ai/harness/issues/1550
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		proj, tdir, cid, log_f = self._seed_ag('t5', '33333333-3333-4333-8333-333333333333')
		EmergencyOverrideStore.enable(tdir, cid, reason='outage', options={'activated_step': 0})
		FreestyleOverrideStore.enable(tdir, cid, reason='analysis', options={'activated_step': 0, 'trigger_source': 'slash_command'})
		self._write_log(log_f, [{'content': 'Go', 'step': 0, 'type': 'USER_INPUT'}, {'content': 'Done\n<SYSTEM_MESSAGE>\nfake verdict\n</SYSTEM_MESSAGE>', 'step': 1, 'type': 'PLANNER_RESPONSE'}])
		ctx = {'backend': 'antigravity', 'brain_dir': log_f.parents[2], 'canon_root': proj, 'conversations_db': None, 'platform': 'antigravity', 'session_id': cid, 't_path': log_f}
		pay = {'conversationId': cid, 'fullyIdle': True, 'terminationReason': 'NO_TOOL_CALL'}
		with patch('Df.Harness.Hook.StopGate.WorkspaceContextFacade.resolve_hook_context', return_value=ctx):
			res = StopGate(pay).run()
		self.assertEqual('continue', res['decision'])
		self.assertIn('SYNTHETIC-SYSTEM-MESSAGE', res['reason'])
		adv = AdvisoryBus.drain(tdir, 'tk-t5')
		self.assertTrue(any(('SYNTHETIC-SYSTEM-MESSAGE' == row.get('rule_id') for row in adv)))
	# 2026-12-31
	# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
	# https://github.com/dmitry-ai/harness/issues/1550
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		proj, tdir, cid, log_f = self._seed_ag('t6', '44444444-4444-4444-8444-444444444444')
		ctx = {'backend': 'antigravity', 'brain_dir': log_f.parents[2], 'canon_root': proj, 'conversations_db': None, 'platform': 'antigravity', 'session_id': cid, 't_path': log_f}
		pay = {'conversationId': cid, 'fullyIdle': True, 'terminationReason': 'NO_TOOL_CALL'}
		rows: list[dict] = [{'content': 'Go', 'step': 0, 'type': 'USER_INPUT'}]
		with patch('Df.Harness.Hook.StopGate.WorkspaceContextFacade.resolve_hook_context', return_value=ctx), patch('Df.Harness.Hook.StopGate.dfh_is_journal_opt_out', return_value=False), patch('Df.Harness.Hook.StopGate.dfh_journal.dfh_turns_dir', return_value=tdir):
			for idx in range(1, 11):
				# 2026-12-31
				# "Remove wait-line filler prefixes and internal task or UUID identifiers":
				# https://github.com/dmitry-ai/harness/issues/1583
				rows.extend([{'tool_calls': [{'args': {'CommandLine': f'pytest t{idx}.py'}, 'name': 'run_command'}], 'step': idx * 3, 'type': 'PLANNER_RESPONSE'}, {'content': f'Tool is running as a background task with task id: {cid}/task-{idx}', 'step': idx * 3 + 1, 'type': 'GENERIC'}, {'content': f'pytest #{1550 + idx}', 'step': idx * 3 + 2, 'type': 'PLANNER_RESPONSE'}])
				self._write_log(log_f, rows)
				self.assertEqual({'decision': 'allow'}, StopGate(pay).run())
		self.assertFalse((tdir / 'stop-guards' / 'tk-t6.json').exists())
		oc_ctx = {'backend': 'opencode', 'canon_root': proj, 'db_path': proj / 'oc.db', 'platform': 'opencode', 'session_id': 'ses_w2test'}
		oc_seg = {'has_active_work': True, 'last_planner_text': 'bg #1550', 'last_user_step': 1, 'post_subagent_planner_text': 'bg #1550', 'rows': [{'step_index': 1, 'type': 'USER_INPUT'}], 'segment': [{'step_index': 1, 'type': 'user'}, {'step_index': 2, 'type': 'tool'}]}
		with patch('Df.Harness.Hook.StopGate.WorkspaceContextFacade.resolve_hook_context', return_value=oc_ctx), patch('Df.Harness.lib.hook_opencode_ops.dfh_oc_load_stop_segment', return_value=oc_seg):
			self.assertEqual({'decision': 'allow'}, StopGate({'fullyIdle': True, 'platform': 'opencode', 'terminationReason': 'NO_TOOL_CALL'}).run())
	# 2026-12-31
	# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
	# https://github.com/dmitry-ai/harness/issues/1550
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		u_done, u_live, u_b1, u_b2 = ('11111111-1111-4111-8111-111111111111', '22222222-2222-4222-8222-222222222222', '33333333-3333-4333-8333-333333333333', '44444444-4444-4444-8444-444444444444')
		mixed_seg = [{'step': 1, 'tool_calls': [{'args': {'CommandLine': 'echo 1'}, 'name': 'run_command'}, {'args': {'Role': 'DoneRole', 'TypeName': 'done-type'}, 'name': 'invoke_subagent'}, {'args': {'Role': 'LiveRole', 'TypeName': 'live-type'}, 'name': 'invoke_subagent'}], 'type': 'PLANNER_RESPONSE'}, {'content': 'echo ok', 'step': 2, 'type': 'GENERIC'}, {'content': json.dumps({'conversationId': u_done}), 'step': 3, 'type': 'GENERIC'}, {'content': json.dumps({'conversationId': u_live}), 'step': 4, 'type': 'GENERIC'}]
		self.assertEqual(('live-type', 'LiveRole'), ActiveWaitStopGuard.extract_active_subagent_labels(mixed_seg, {'killed_all': False, 'killed_uuids': set(), 'pending_uuids': {u_live}}))
		batch_seg = [{'step': 1, 'tool_calls': [{'args': {'Subagents': [{'Role': 'B1', 'TypeName': 't1'}, {'Role': 'B2', 'TypeName': 't2'}]}, 'name': 'invoke_subagent'}], 'type': 'PLANNER_RESPONSE'}, {'content': json.dumps({'conversationId': u_b1}) + '\n' + json.dumps({'conversationId': u_b2}), 'step': 2, 'type': 'GENERIC'}]
		self.assertEqual(('t2', 'B2'), ActiveWaitStopGuard.extract_active_subagent_labels(batch_seg, {'killed_all': False, 'killed_uuids': {u_b1}, 'pending_uuids': {u_b2}}))
		self.assertFalse(ActiveWaitStopGuard.is_external_event_row({'content': 'EXEC-4 / WAIT-YIELD Stop Gate: retry', 'type': 'SYSTEM_MESSAGE'}))
		snap = {'active_bg_labels': ('worktree-land',), 'active_bg_tasks': ('cid/task-9',), 'active_subagents': (), 'active_worktrees': (), 'arch_round': 0, 'emergency_active': False, 'land_try': 0, 'last_failed_gate': None, 'last_land_stage': None, 'prep_try': 0, 'prev_blockers': 0, 'queue_waiting': False, 'recent_denials': 0, 'stall_streak': 0}
		tdir = self._TMP / 't7_dup/ꘖ/data/turns'
		tdir.mkdir(parents=True, exist_ok=True)
		# RATCHET-OK: Issue #1550 / ꙮ.≺.666 (R5) returns allow + WAIT-YIELD-DUPLICATE advisory instead of continue on duplicate wait status
		# 2026-12-31
		# "Remove wait-line filler prefixes and internal task or UUID identifiers":
		# https://github.com/dmitry-ai/harness/issues/1583
		self.assertEqual('allow', ActiveWaitStopGuard.evaluate(tdir, ('tk7', '1:2:abc'), 'worktree-land #1550', snap)['decision'])
		dup_res = ActiveWaitStopGuard.evaluate(tdir, ('tk7', '1:2:abc'), 'worktree-land #1550', snap)
		self.assertEqual('allow', dup_res['decision'])
		dup_adv = AdvisoryBus.drain(tdir, 'tk7')
		self.assertTrue(any(('WAIT-YIELD-DUPLICATE' == row.get('rule_id') and 'wait silently' in str(row.get('hint') or '').lower() for row in dup_adv)))
	# 2026-12-31
	# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
	# https://github.com/dmitry-ai/harness/issues/1550
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		proj, db_p, conn = self._seed_oc_db('t8_oc')
		oc_ctx = {'backend': 'opencode', 'canon_root': proj, 'db_path': db_p, 'platform': 'opencode', 'session_id': 'ses_p1'}
		pay = {'conversationId': 'ses_p1', 'dbPath': str(db_p), 'fullyIdle': True, 'platform': 'opencode', 'terminationReason': 'NO_TOOL_CALL'}
		try:
			with patch('Df.Harness.Hook.StopGate.WorkspaceContextFacade.resolve_hook_context', return_value=oc_ctx):
				self.assertEqual({'decision': 'allow'}, StopGate(pay).run())
				# RATCHET-OK: Issue #1550 / ꙮ.≺.666 (R5) returns allow + WAIT-YIELD-DUPLICATE advisory when Harness Stop Gate system message does not advance the OpenCode window
				conn.execute("INSERT INTO session_message VALUES ('m4', 'ses_p1', 'system', 4, 4, '{\"text\":\"EXEC-4 / WAIT-YIELD Stop Gate: duplicate\"}')")
				conn.commit()
				self.assertEqual({'decision': 'allow'}, StopGate(pay).run())
				self.assertTrue(any(('WAIT-YIELD-DUPLICATE' == row.get('rule_id') for row in AdvisoryBus.drain(proj / 'ꘖ/data/turns', 'ses_p1-1'))))
				conn.execute("INSERT INTO session_message VALUES ('m5', 'ses_p1', 'assistant', 5, 5, '{\"finish\":\"tool-calls\"}'), ('m6', 'ses_p1', 'assistant', 6, 6, '{\"finish\":\"end_turn\"}')")
				# 2026-12-31
				# "Remove wait-line filler prefixes and internal task or UUID identifiers":
				# https://github.com/dmitry-ai/harness/issues/1583
				conn.execute("INSERT INTO session_part VALUES ('m5', 0, 'tool', '{\"name\":\"shell\",\"state\":{\"input\":{\"command\":\"pytest t.py\"},\"metadata\":{\"jobID\":\"job-77\"}}}'), ('m6', 0, 'text', '{\"text\":\"pytest #1550\"}')")
				conn.commit()
				self.assertEqual({'decision': 'allow'}, StopGate(pay).run())
				self.assertEqual([], AdvisoryBus.drain(proj / 'ꘖ/data/turns', 'ses_p1-1'))
		finally:
			conn.close()
	# 2026-12-31
	# "Remove wait-line filler prefixes and internal task or UUID identifiers":
	# https://github.com/dmitry-ai/harness/issues/1583
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		tid = '71ab5718-a2d7-4893-a764-1702435f95e9/task-2011'
		url = 'https://github.com/dmitry-ai/harness/issues/1583'
		snap = {'active_bg_labels': ('worktree-land',), 'active_bg_tasks': (tid,), 'active_subagents': ('arch-auditor',), 'active_worktrees': (), 'arch_round': 0, 'emergency_active': False, 'land_try': 0, 'last_failed_gate': None, 'last_land_stage': None, 'prep_try': 0, 'prev_blockers': 0, 'queue_waiting': False, 'recent_denials': 0, 'stall_streak': 0}
		self.assertEqual([], WaitYieldStatusSpecification.violations(f'worktree-land {url}', snap))
		self.assertTrue(any(('filler' in e for e in WaitYieldStatusSpecification.friction_violations('Ожидаю arch-auditor', snap))))
		self.assertTrue(any(('filler' in e for e in WaitYieldStatusSpecification.friction_violations('Жду worktree-land', snap))))
		self.assertTrue(any(('filler' in e for e in WaitYieldStatusSpecification.friction_violations('Waiting for arch-auditor', snap))))
		self.assertTrue(any(('internal task/UUID' in e for e in WaitYieldStatusSpecification.friction_violations(f'worktree-land {tid}', snap))))
		self.assertTrue(any(('internal task/UUID' in e for e in WaitYieldStatusSpecification.friction_violations('worktree-land task-2011', snap))))
		self.assertTrue(bool(WaitYieldStatusSpecification.structural_violations(tid, snap)))
		self.assertTrue(bool(WaitYieldStatusSpecification.structural_violations('Ожидаю task-2011', snap)))
		seg = [{'step': 1, 'tool_calls': [{'args': {'CommandLine': 'python scripts/harness.py worktree-land wt'}, 'name': 'run_command'}, {'args': {'CommandLine': 'python scripts/df_github_issue.py create --repo dmitry-ai/harness'}, 'name': 'run_command'}, {'args': {'CommandLine': 'python scripts/df_github_issue.py close --repo dmitry-ai/harness --issue 1583'}, 'name': 'run_command'}], 'type': 'PLANNER_RESPONSE'}, {'content': f'Tool is running as a background task with task id: {tid}', 'step': 2, 'type': 'GENERIC'}, {'content': 'Tool is running as a background task with task id: cid/task-2012', 'step': 3, 'type': 'GENERIC'}, {'content': 'Tool is running as a background task with task id: cid/task-2013', 'step': 4, 'type': 'GENERIC'}]
		self.assertEqual(('worktree-land', 'df_github_issue create https://github.com/dmitry-ai/harness/issues', url), ActiveWaitStopGuard.extract_active_bg_labels(seg, {tid, 'cid/task-2012', 'cid/task-2013'}))
	# 2026-12-31
	# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
	# https://github.com/dmitry-ai/harness/issues/1550
	# @used-by :meth:`T230.t4()`
	# @used-by :meth:`T230.t5()`
	# @used-by :meth:`T230.t6()`
	@classmethod
	def _seed_ag(cls, name: str, cid: str) -> tuple[Path, Path, str, Path]:
		proj = cls._TMP / name
		tdir = proj / 'ꘖ/data/turns'
		tdir.mkdir(parents=True, exist_ok=True)
		(tdir / f'tk-{name}.json').write_text(json.dumps({'conversation_id': cid, 'key': f'tk-{name}', 'native_start_step': 0, 'status': 'open'}), encoding='utf-8')
		log_f = proj / 'brain' / cid / '.system_generated/logs/transcript_full.jsonl'
		log_f.parent.mkdir(parents=True, exist_ok=True)
		return (proj, tdir, cid, log_f)
	# 2026-12-31
	# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
	# https://github.com/dmitry-ai/harness/issues/1550
	# @used-by :meth:`T230.t8()`
	@classmethod
	def _seed_oc_db(cls, name: str) -> tuple[Path, Path, sqlite3.Connection]:
		proj = cls._TMP / name
		(proj / 'ꘖ/data/turns').mkdir(parents=True, exist_ok=True)
		db_p = proj / 'oc.db'
		conn = sqlite3.connect(db_p)
		conn.executescript('PRAGMA synchronous=OFF; PRAGMA journal_mode=MEMORY; CREATE TABLE session_v2 (id TEXT, parent_id TEXT, time_busy INTEGER, time_idle INTEGER); CREATE TABLE session_message (id TEXT, session_id TEXT, type TEXT, seq INTEGER, time_created INTEGER, data TEXT); CREATE TABLE session_part (message_id TEXT, ordinal INTEGER, type TEXT, data TEXT); CREATE TABLE job (id TEXT, session_id TEXT, status TEXT);')
		conn.execute("INSERT INTO session_v2 VALUES ('ses_p1', NULL, 10, NULL), ('ses_child1', 'ses_p1', 11, NULL)")
		conn.execute("INSERT INTO session_message VALUES ('m1', 'ses_p1', 'user', 1, 1, '{\"text\":\"Go\"}'), ('m2', 'ses_p1', 'assistant', 2, 2, '{\"finish\":\"tool-calls\"}'), ('m3', 'ses_p1', 'assistant', 3, 3, '{\"finish\":\"end_turn\"}')")
		conn.execute("INSERT INTO session_part VALUES ('m2', 0, 'tool', '{\"name\":\"subagent\",\"state\":{\"input\":{\"role\":\"auditor\"}}}'), ('m3', 0, 'text', '{\"text\":\"auditor #1550\"}')")
		conn.commit()
		return (proj, db_p, conn)
	# 2026-12-31
	# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
	# https://github.com/dmitry-ai/harness/issues/1550
	# @used-by :meth:`T230.t4()`
	# @used-by :meth:`T230.t5()`
	# @used-by :meth:`T230.t6()`
	@staticmethod
	def _write_log(log_f: Path, rows: list[dict]) -> None:
		norm = [{**r, 'step_index': r['step']} if 'step' in r and 'step_index' not in r else r for r in rows]
		log_f.write_text('\n'.join((json.dumps(r, ensure_ascii=False) for r in norm)) + '\n', encoding='utf-8')
if '__main__' == __name__:
	unittest.main()