# 2026-12-12 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from pathlib import Path
from unittest import mock
import hashlib
import json
import sqlite3
import unittest
from test_agent_tools import TemporaryCase
import check_pre_invocation
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
from Df.Harness.Gate.HookStartupBudgetSpecification import HookStartupBudgetSpecification
from Df.Harness.Gate.TurnBeginCommandSpecification import TurnBeginCommandSpecification
from Df.Harness.Hook.PreInvocationGate import PreInvocationGate
from Df.Harness.Hook.StopGate import StopGate
from Df.Harness.Hook.WorkspaceContextFacade import WorkspaceContextFacade
from Df.Harness.lib.completion_core import dfh_turn_key
from Df.Harness.lib.hook_pre_invocation_ops import dfh_expected_turn_key, dfh_format_turn_begin_message
# 2026-12-12 "Support OpenCode sessions in Harness lifecycle and PreToolUse hooks": https://github.com/dmitry-ai/harness/issues/692
class OpenCodeLifecycleHooksTests(TemporaryCase):
	# @used-by :meth:`OpenCodeLifecycleHooksTests._seed_stop_db()`
	# @used-by :meth:`OpenCodeLifecycleHooksTests.test_01_workspace_context_facade_opencode_primary_child_and_untracked()`
	# @used-by :meth:`OpenCodeLifecycleHooksTests.test_02_pre_invocation_gate_opencode_turn_begin_pointer_and_dedup()`
	# @used-by :meth:`OpenCodeLifecycleHooksTests.test_05_opencode_handoff_routing_and_pre_tool_use_no_typeerror()`
	# @used-by :meth:`OpenCodeLifecycleHooksTests.test_06_stop_gate_lingering_job_finish_parity_and_instance_fallback()`
	@staticmethod
	def _init_db(db_path: Path) -> sqlite3.Connection:
		db_path.parent.mkdir(parents=True, exist_ok=True)
		conn = sqlite3.connect(db_path)
		conn.execute('CREATE TABLE session_v2 (id TEXT PRIMARY KEY, project_id TEXT, parent_id TEXT, directory TEXT, title TEXT, version TEXT, agent TEXT, model TEXT, tokens_input INTEGER DEFAULT 0, tokens_output INTEGER DEFAULT 0, tokens_reasoning INTEGER DEFAULT 0, tokens_cache_read INTEGER DEFAULT 0, tokens_cache_write INTEGER DEFAULT 0, time_created INTEGER, time_updated INTEGER, time_busy INTEGER, time_idle INTEGER, idle_outcome TEXT)')
		conn.execute('CREATE TABLE session_message (id TEXT PRIMARY KEY, session_id TEXT, type TEXT, seq INTEGER, time_created INTEGER, time_updated INTEGER, data TEXT)')
		conn.execute('CREATE TABLE session_part (message_id TEXT, session_id TEXT, ordinal INTEGER, type TEXT, call_id TEXT, time_created INTEGER, time_updated INTEGER, data TEXT, PRIMARY KEY (message_id, ordinal))')
		conn.execute('CREATE TABLE job (id TEXT PRIMARY KEY, session_id TEXT, kind TEXT, status TEXT)')
		return conn
	# @used-by :meth:`OpenCodeLifecycleHooksTests._seed_stop_db()`
	# @used-by :meth:`OpenCodeLifecycleHooksTests.test_01_workspace_context_facade_opencode_primary_child_and_untracked()`
	# @used-by :meth:`OpenCodeLifecycleHooksTests.test_02_pre_invocation_gate_opencode_turn_begin_pointer_and_dedup()`
	# @used-by :meth:`OpenCodeLifecycleHooksTests.test_05_opencode_handoff_routing_and_pre_tool_use_no_typeerror()`
	# @used-by :meth:`OpenCodeLifecycleHooksTests.test_06_stop_gate_lingering_job_finish_parity_and_instance_fallback()`
	@staticmethod
	def _put_session(conn: sqlite3.Connection, sid: str, directory: str, *, parent_id: str | None=None, busy: int | None=100, idle: int | None=200, outcome: str | None='succeeded') -> None:
		mod_s = json.dumps({'id': 'gemini-4-neon', 'providerID': 'google-ai-plan', 'variant': 'high'})
		conn.execute('INSERT INTO session_v2 VALUES (?,?,?,?,?,?,?,?,0,0,0,0,0,?,?,?,?,?)', (sid, 'proj1', parent_id, directory, '1', '2.5.1', 'build', mod_s, 100, 200, busy, idle, outcome))
	# @used-by :mod:`unittest`
	def test_01_workspace_context_facade_opencode_primary_child_and_untracked(self):
		proj = (self.root / 'tracked_proj').resolve()
		(proj / '\ua616/data/turns').mkdir(parents=True)
		untracked = (self.root / 'plain_dir').resolve()
		untracked.mkdir()
		db = self.root / 'OpenCode-A6/data/opencode/opencode.db'
		conn = self._init_db(db)
		try:
			self._put_session(conn, 'ses_Prim01', proj.as_posix())
			self._put_session(conn, 'ses_Child02', proj.as_posix(), parent_id='ses_Prim01')
			conn.commit()
		finally:
			conn.close()
		pay_prim = {'conversationId': 'ses_prim01', 'cwd': str(proj), 'dbPath': str(db), 'instance': 'A6.O', 'platform': 'opencode', 'sessionId': 'ses_prim01'}
		err, ctx = WorkspaceContextFacade.resolve_pre_invocation(pay_prim)
		self.assertIsNone(err)
		self.assertIsNotNone(ctx)
		self.assertEqual(ctx['platform'], 'opencode')
		self.assertEqual(ctx['conversation_id'], 'ses_Prim01')
		self.assertEqual(ctx['db_path'], db.resolve())
		self.assertEqual(ctx['backend'], db.parent.resolve())
		self.assertIsNone(WorkspaceContextFacade.resolve_hook_context(pay_prim))
		hctx = WorkspaceContextFacade.resolve_hook_context(pay_prim, allow_opencode=True)
		self.assertIsNotNone(hctx)
		self.assertEqual(hctx['platform'], 'opencode')
		self.assertEqual(hctx['session_id'], 'ses_Prim01')
		self.assertEqual(hctx['conversation_id'], 'ses_Prim01')
		self.assertEqual(hctx['db_path'], db.resolve())
		pay_child = {**pay_prim, 'conversationId': 'ses_Child02', 'sessionId': 'ses_Child02'}
		self.assertEqual(WorkspaceContextFacade.resolve_pre_invocation(pay_child), (None, None))
		self.assertIsNone(WorkspaceContextFacade.resolve_hook_context(pay_child, allow_opencode=True))
		pay_untr = {**pay_prim, 'cwd': str(untracked)}
		self.assertEqual(WorkspaceContextFacade.resolve_pre_invocation(pay_untr), (None, None))
		self.assertIsNone(WorkspaceContextFacade.resolve_hook_context(pay_untr, allow_opencode=True))
	# @used-by :mod:`unittest`
	def test_02_pre_invocation_gate_opencode_turn_begin_pointer_and_dedup(self):
		proj = (self.root / 'proj_pre').resolve()
		turns_dir = proj / '\ua616/data/turns'
		turns_dir.mkdir(parents=True)
		db = self.root / 'OpenCode-A6/data/opencode/opencode.db'
		conn = self._init_db(db)
		try:
			self._put_session(conn, 'ses_Pre01', proj.as_posix())
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('u1', 'ses_Pre01', 'user', 1, 100, 100, json.dumps({'text': 'Run checks'})))
			conn.commit()
		finally:
			conn.close()
		tk = dfh_expected_turn_key(db.parent, 'ses_Pre01', 1, platform='opencode')
		self.assertEqual(tk, dfh_turn_key({'conversation_id': 'ses_Pre01', 'native_backend': str(db.parent.resolve()), 'platform': 'opencode'}, {'turn_id': 'oc-ses_Pre01-1'}))
		calls: list[tuple] = []
		# @used-by :meth:`OpenCodeLifecycleHooksTests.test_02_pre_invocation_gate_opencode_turn_begin_pointer_and_dedup()`
		def _fake_begin(root, cid, *, platform=None, backend=None):
			calls.append((root, cid, platform, backend))
			(turns_dir / f'{tk}.json').write_text(json.dumps({'conversation_id': cid, 'key': tk, 'native_backend': str(backend), 'native_start_step': 1, 'native_turn_id': f'oc-{cid}-1', 'platform': platform, 'status': 'open'}), encoding='utf-8')
			return {'conversation_id': cid, 'role': 'primary', 'status': 'open', 'turn_key': tk}
		pay = {'conversationId': 'ses_pre01', 'cwd': str(proj), 'dbPath': str(db), 'instance': 'A6.O', 'platform': 'opencode', 'sessionId': 'ses_pre01'}
		self.assertIsNone(check_pre_invocation._try_fast_exit(pay))
		with mock.patch.object(check_pre_invocation, '_lazy_begin', side_effect=_fake_begin):
			out = check_pre_invocation.evaluate_pre_invocation_payload(pay)
		self.assertEqual(len(calls), 1)
		self.assertEqual(calls[0][1:3], ('ses_Pre01', 'opencode'))
		self.assertEqual(TurnBeginCommandSpecification.evaluate_message(out, expected_turn_key=tk, expected_conversation_id='ses_Pre01'), [])
		msg = out['injectSteps'][0]['systemMessage']['systemMessage']
		self.assertIn('--platform opencode', msg)
		ptr = ActiveTurnPointer.read(turns_dir, 'ses_Pre01')
		self.assertIsNotNone(ptr)
		self.assertEqual(ptr['platform'], 'opencode')
		self.assertEqual(ptr['session_id'], 'ses_Pre01')
		self.assertEqual(ptr['turn_id'], 'oc-ses_Pre01-1')
		self.assertEqual(ptr['db_path'], str(db.resolve()))
		with mock.patch.object(check_pre_invocation, '_lazy_begin', side_effect=_fake_begin):
			self.assertEqual(check_pre_invocation.evaluate_pre_invocation_payload(pay), {})
		self.assertEqual(len(calls), 1)
		self.assertEqual(PreInvocationGate(pay, begin_fn=_fake_begin).run(), {})
		self.assertIsNone(check_pre_invocation._try_fast_exit({'conversationId': '11111111-1111-1111-1111-111111111111', 'cwd': str(proj)}))
	# @used-by :meth:`OpenCodeLifecycleHooksTests.test_03_stop_gate_opencode_unprepared_prepared_silent_wait_and_opt_out()`
	def _seed_stop_db(self, db: Path, proj: Path) -> None:
		conn = self._init_db(db)
		try:
			self._put_session(conn, 'ses_Stop1', proj.as_posix())
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('u1', 'ses_Stop1', 'user', 1, 100, 100, json.dumps({'text': 'Do work'})))
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('a1', 'ses_Stop1', 'assistant', 2, 110, 120, json.dumps({'finish': 'stop'})))
			conn.execute('INSERT INTO session_part VALUES (?,?,?,?,?,?,?,?)', ('a1', 'ses_Stop1', 0, 'text', None, 110, 110, json.dumps({'text': 'Exact final answer.', 'type': 'text'})))
			self._put_session(conn, 'ses_Wait1', proj.as_posix())
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('wu1', 'ses_Wait1', 'user', 1, 100, 100, json.dumps({'text': 'Run bg'})))
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('wa1', 'ses_Wait1', 'assistant', 2, 110, 120, json.dumps({'finish': 'tool-calls'})))
			conn.execute('INSERT INTO session_part VALUES (?,?,?,?,?,?,?,?)', ('wa1', 'ses_Wait1', 0, 'text', None, 110, 110, json.dumps({'text': 'Launching background reviewer...', 'type': 'text'})))
			conn.execute('INSERT INTO session_part VALUES (?,?,?,?,?,?,?,?)', ('wa1', 'ses_Wait1', 1, 'tool', 'c1', 110, 110, json.dumps({'name': 'subagent', 'state': {'status': 'completed'}, 'type': 'tool'})))
			conn.execute('INSERT INTO job VALUES (?,?,?,?)', ('j1', 'ses_Wait1', 'subagent', 'running'))
			self._put_session(conn, 'ses_BgSh1', proj.as_posix())
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('bu1', 'ses_BgSh1', 'user', 1, 100, 100, json.dumps({'text': 'Run shell'})))
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('ba1', 'ses_BgSh1', 'assistant', 2, 110, 120, json.dumps({'finish': 'stop'})))
			conn.execute('INSERT INTO session_part VALUES (?,?,?,?,?,?,?,?)', ('ba1', 'ses_BgSh1', 0, 'text', None, 110, 110, json.dumps({'text': 'Intermediate note.', 'type': 'text'})))
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('ba2', 'ses_BgSh1', 'assistant', 3, 130, 140, json.dumps({'finish': 'tool-calls'})))
			conn.execute('INSERT INTO session_part VALUES (?,?,?,?,?,?,?,?)', ('ba2', 'ses_BgSh1', 0, 'tool', 'c2', 130, 130, json.dumps({'name': 'shell', 'state': {'input': {'background': True, 'command': 'pytest'}, 'status': 'running'}, 'type': 'tool'})))
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('ba3', 'ses_BgSh1', 'assistant', 4, 150, 160, json.dumps({'error': {'name': 'AbortError'}, 'finish': 'stop'})))
			conn.execute('INSERT INTO session_part VALUES (?,?,?,?,?,?,?,?)', ('ba3', 'ses_BgSh1', 0, 'text', None, 150, 150, json.dumps({'text': 'Errored partial text', 'type': 'text'})))
			conn.execute('INSERT INTO job VALUES (?,?,?,?)', ('j2', 'ses_BgSh1', 'shell', 'running'))
			self._put_session(conn, 'ses_Opt1', proj.as_posix())
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('ou1', 'ses_Opt1', 'user', 1, 100, 100, json.dumps({'text': 'Ответь кратко без журналирования'})))
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('oa1', 'ses_Opt1', 'assistant', 2, 110, 120, json.dumps({'finish': 'stop'})))
			conn.execute('INSERT INTO session_part VALUES (?,?,?,?,?,?,?,?)', ('oa1', 'ses_Opt1', 0, 'text', None, 110, 110, json.dumps({'text': 'Ok', 'type': 'text'})))
			conn.commit()
		finally:
			conn.close()
	# @used-by :mod:`unittest`
	def test_03_stop_gate_opencode_unprepared_prepared_silent_wait_and_opt_out(self):
		proj = (self.root / 'proj_stop').resolve()
		turns_dir = proj / '\ua616/data/turns'
		turns_dir.mkdir(parents=True)
		db = self.root / 'OpenCode-A6/data/opencode/opencode.db'
		self._seed_stop_db(db, proj)
		base = {'cwd': str(proj), 'dbPath': str(db), 'error': False, 'fullyIdle': True, 'instance': 'A6.O', 'platform': 'opencode', 'terminationReason': 'NO_TOOL_CALL'}
		res_unprep = StopGate({**base, 'conversationId': 'ses_Stop1', 'sessionId': 'ses_Stop1'}).run()
		self.assertEqual(res_unprep['decision'], 'continue')
		self.assertEqual(StopGate({**base, 'conversationId': 'ses_Wait1', 'sessionId': 'ses_Wait1'}).run()['decision'], 'allow')
		self.assertEqual(StopGate({**base, 'conversationId': 'ses_BgSh1', 'sessionId': 'ses_BgSh1'}).run()['decision'], 'allow')
		# 2026-12-24 "Retire legacy regex consent and journal opt-out parsers into AspectCatalog": https://github.com/dmitry-ai/harness/issues/874
		tk_opt = dfh_expected_turn_key(db.parent, 'ses_Opt1', 1, platform='opencode')
		(turns_dir / f'{tk_opt}.json').write_text(json.dumps({'aspect_policy': {'effective': {'grants': {'file3.journal_required': ['any']}, 'restrictions': {}}, 'policy_sha256': 'opt-1', 'presets': []}, 'conversation_id': 'ses_Opt1', 'key': tk_opt, 'native_backend': str(db.parent.resolve()), 'native_start_step': 1, 'native_turn_id': 'oc-ses_Opt1-1', 'platform': 'opencode', 'status': 'open'}), encoding='utf-8')
		self.assertEqual(StopGate({**base, 'conversationId': 'ses_Opt1', 'sessionId': 'ses_Opt1'}).run()['decision'], 'allow')
		tk = dfh_expected_turn_key(db.parent, 'ses_Stop1', 1, platform='opencode')
		ans_file = proj / '\ua66e/\u227a/1\u201320/1.md'
		ans_file.parent.mkdir(parents=True)
		ans_file.write_text('Exact final answer.', encoding='utf-8')
		body_sha = hashlib.sha256('Exact final answer.'.encode('utf-8')).hexdigest()
		(turns_dir / f'{tk}.json').write_text(json.dumps({'conversation_id': 'ses_Stop1', 'key': tk, 'native_backend': str(db.parent.resolve()), 'native_start_step': 1, 'native_turn_id': 'oc-ses_Stop1-1', 'platform': 'opencode', 'prepared': {'body_sha256': body_sha, 'response_file': str(ans_file), 'response_sha256': body_sha}, 'readiness_check': {'verified': True}, 'status': 'prepared'}), encoding='utf-8')
		self.assertEqual(StopGate({**base, 'conversationId': 'ses_Stop1', 'sessionId': 'ses_Stop1'}).run()['decision'], 'allow')
		(turns_dir / f'{tk}.json').write_text(json.dumps({'conversation_id': 'ses_Stop1', 'key': tk, 'native_backend': str(db.parent.resolve()), 'native_start_step': 1, 'native_turn_id': 'oc-ses_Stop1-1', 'platform': 'opencode', 'prepared': {'body_sha256': '0' * 64, 'response_file': str(ans_file), 'response_sha256': '0' * 64}, 'readiness_check': {'verified': True}, 'status': 'prepared'}), encoding='utf-8')
		ans_file.write_text('Different prepared text.', encoding='utf-8')
		self.assertEqual(StopGate({**base, 'conversationId': 'ses_Stop1', 'sessionId': 'ses_Stop1'}).run()['decision'], 'continue')
		ag_pay, ag_be = self._seed_ag_stop_fixture(proj)
		self.assertEqual(StopGate(ag_pay, backend_override=ag_be).run()['decision'], 'allow')
	# @used-by :meth:`OpenCodeLifecycleHooksTests.test_03_stop_gate_opencode_unprepared_prepared_silent_wait_and_opt_out()`
	def _seed_ag_stop_fixture(self, proj: Path) -> tuple[dict, Path]:
		cid = '11111111-1111-1111-1111-111111111111'
		be = (self.root / 'ag_be').resolve()
		logs = be / f'brain/{cid}/.system_generated/logs'
		logs.mkdir(parents=True)
		(logs / 'transcript_full.jsonl').write_text('', encoding='utf-8')
		conn = sqlite3.connect(be / 'conversation_summaries.db')
		try:
			conn.execute('CREATE TABLE conversation_summaries (conversation_id TEXT PRIMARY KEY, parent_conversation_id TEXT)')
			conn.execute('INSERT INTO conversation_summaries VALUES (?, NULL)', (cid,))
			conn.commit()
		finally:
			conn.close()
		return ({'conversationId': cid, 'cwd': str(proj), 'error': False, 'fullyIdle': True, 'terminationReason': 'NO_TOOL_CALL', 'transcriptPath': str(logs / 'transcript_full.jsonl')}, be)
	# @used-by :mod:`unittest`
	def test_04_turn_begin_command_spec_and_startup_budget(self):
		proj = (self.root / 'proj_spec').resolve()
		proj.mkdir()
		ag_msg = dfh_format_turn_begin_message(proj, {'conversation_id': '11111111-1111-1111-1111-111111111111', 'turn_key': 'a' * 40})
		oc_msg = dfh_format_turn_begin_message(proj, {'conversation_id': 'ses_Spec01', 'turn_key': 'b' * 40}, platform='opencode')
		self.assertEqual(TurnBeginCommandSpecification.evaluate_message(ag_msg, expected_turn_key='a' * 40, expected_conversation_id='11111111-1111-1111-1111-111111111111'), [])
		self.assertEqual(TurnBeginCommandSpecification.evaluate_message(oc_msg, expected_turn_key='b' * 40, expected_conversation_id='ses_Spec01'), [])
		bad_msg = {'injectSteps': [{'systemMessage': {'systemMessage': oc_msg['injectSteps'][0]['systemMessage']['systemMessage'].replace('--platform opencode', '--platform codex')}}]}
		self.assertTrue(TurnBeginCommandSpecification.evaluate_message(bad_msg, expected_turn_key='b' * 40, expected_conversation_id='ses_Spec01'))
		repo = Path(__file__).resolve().parents[1]
		for rel in HookStartupBudgetSpecification.TARGET_RULES:
			p = repo / rel
			if p.is_file():
				self.assertEqual(HookStartupBudgetSpecification.evaluate_source(rel, p.read_text(encoding='utf-8')), [], rel)
	# @used-by :mod:`unittest`
	def test_05_opencode_handoff_routing_and_pre_tool_use_no_typeerror(self):
		launcher = (self.root / 'launcher_oc').resolve()
		daily = (self.root / 'daily_oc').resolve()
		l_turns, d_turns = (launcher / '\ua616/data/turns', daily / '\ua616/data/turns')
		l_turns.mkdir(parents=True)
		d_turns.mkdir(parents=True)
		db = self.root / 'OpenCode-A6/data/opencode/opencode.db'
		conn = self._init_db(db)
		try:
			self._put_session(conn, 'ses_Hand01', launcher.as_posix())
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('u1', 'ses_Hand01', 'user', 1, 100, 100, json.dumps({'text': '/upwork-init https://www.upwork.com/jobs/~0123'})))
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('u2', 'ses_Hand01', 'user', 3, 200, 200, json.dumps({'text': 'Continue analysis'})))
			conn.commit()
		finally:
			conn.close()
		tk1 = dfh_expected_turn_key(db.parent, 'ses_Hand01', 1, platform='opencode')
		(l_turns / f'{tk1}.json').write_text(json.dumps({'conversation_id': 'ses_Hand01', 'handed_off_to': {'project_root': str(daily)}, 'key': tk1, 'native_backend': str(db.parent.resolve()), 'native_start_step': 1, 'native_turn_id': 'oc-ses_Hand01-1', 'platform': 'opencode', 'status': 'handed_off'}), encoding='utf-8')
		calls: list[tuple] = []
		tk2 = dfh_expected_turn_key(db.parent, 'ses_Hand01', 3, platform='opencode')
		# @used-by :meth:`OpenCodeLifecycleHooksTests.test_05_opencode_handoff_routing_and_pre_tool_use_no_typeerror()`
		def _fake_begin(root, cid, *, platform=None, backend=None):
			calls.append((root, cid, platform))
			(d_turns / f'{tk2}.json').write_text(json.dumps({'conversation_id': cid, 'key': tk2, 'native_backend': str(backend), 'native_start_step': 3, 'native_turn_id': f'oc-{cid}-3', 'platform': platform, 'status': 'open'}), encoding='utf-8')
			return {'conversation_id': cid, 'role': 'primary', 'status': 'open', 'turn_key': tk2}
		pay = {'conversationId': 'ses_Hand01', 'cwd': str(launcher), 'dbPath': str(db), 'instance': 'A6.O', 'platform': 'opencode', 'sessionId': 'ses_Hand01'}
		self.assertIsNone(check_pre_invocation._try_fast_exit(pay))
		with mock.patch.object(check_pre_invocation, '_lazy_begin', side_effect=_fake_begin):
			out = check_pre_invocation.evaluate_pre_invocation_payload(pay)
		self.assertEqual(calls, [(daily, 'ses_Hand01', 'opencode')])
		self.assertIn(daily.as_posix(), out['injectSteps'][0]['systemMessage']['systemMessage'])
		ptr_l = ActiveTurnPointer.read(l_turns, 'ses_Hand01')
		self.assertIsNotNone(ptr_l)
		self.assertEqual(ptr_l['handoff_target_root'], str(daily))
		import check_rules_and_server_gate
		j_pay = {'conversationId': 'ses_Hand01', 'cwd': str(daily), 'dbPath': str(db), 'platform': 'opencode', 'sessionId': 'ses_Hand01', 'toolCall': {'args': {'Path': str(daily / '\ua66e/\u227b/1\u201320/1.md')}, 'name': 'write_file'}}
		res = check_rules_and_server_gate._evaluate_payload(j_pay)
		self.assertEqual(res['decision'], 'deny')
	# @used-by :mod:`unittest`
	def test_06_stop_gate_lingering_job_finish_parity_and_instance_fallback(self):
		from Df.Harness.lib.hook_opencode_ops import dfh_oc_load_stop_segment, dfh_resolve_opencode_hook_db
		proj = (self.root / 'proj_f234').resolve()
		(proj / '\ua616/data/turns').mkdir(parents=True)
		db = self.root / 'OpenCode-A6/data/opencode/opencode.db'
		conn = self._init_db(db)
		try:
			self._put_session(conn, 'ses_Ling1', proj.as_posix())
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('lu1', 'ses_Ling1', 'user', 1, 100, 100, json.dumps({'text': 'Turn 1 bg'})))
			conn.execute('INSERT INTO job VALUES (?,?,?,?)', ('lj1', 'ses_Ling1', 'shell', 'running'))
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('lu2', 'ses_Ling1', 'user', 5, 200, 200, json.dumps({'text': 'Turn 2'})))
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('la2', 'ses_Ling1', 'assistant', 6, 210, 220, json.dumps({'finish': 'stop'})))
			conn.execute('INSERT INTO session_part VALUES (?,?,?,?,?,?,?,?)', ('la2', 'ses_Ling1', 0, 'text', None, 210, 210, json.dumps({'text': 'Unprepared Turn 2 final answer.', 'type': 'text'})))
			self._put_session(conn, 'ses_Fin1', proj.as_posix())
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('fu1', 'ses_Fin1', 'user', 1, 100, 100, json.dumps({'text': 'Check'})))
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('fa1', 'ses_Fin1', 'assistant', 2, 110, 120, json.dumps({'finish': 'stop'})))
			conn.execute('INSERT INTO session_part VALUES (?,?,?,?,?,?,?,?)', ('fa1', 'ses_Fin1', 0, 'tool', 'tc1', 110, 110, json.dumps({'name': 'read', 'state': {'status': 'completed'}, 'type': 'tool'})))
			conn.execute('INSERT INTO session_part VALUES (?,?,?,?,?,?,?,?)', ('fa1', 'ses_Fin1', 1, 'text', None, 115, 115, json.dumps({'text': 'Final with read tool.', 'type': 'text'})))
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('fa2', 'ses_Fin1', 'assistant', 3, 130, 140, json.dumps({})))
			conn.execute('INSERT INTO session_part VALUES (?,?,?,?,?,?,?,?)', ('fa2', 'ses_Fin1', 0, 'text', None, 130, 130, json.dumps({'text': 'Streaming partial.', 'type': 'text'})))
			conn.commit()
		finally:
			conn.close()
		base = {'cwd': str(proj), 'dbPath': str(db), 'error': False, 'fullyIdle': True, 'instance': 'A6.O', 'platform': 'opencode', 'terminationReason': 'NO_TOOL_CALL'}
		self.assertEqual(StopGate({**base, 'conversationId': 'ses_Ling1', 'sessionId': 'ses_Ling1'}).run()['decision'], 'continue')
		seg = dfh_oc_load_stop_segment(db, 'ses_Fin1')
		self.assertEqual(seg['last_planner_text'], 'Final with read tool.')
		db0 = self.root / 'OpenCode-A0/data/opencode/opencode.db'
		db0.parent.mkdir(parents=True, exist_ok=True)
		db0.write_bytes(b'')
		fake_cfg = {'platforms': {'opencode': {'instances': {'A0.O': {'enabled': True, 'primary': True, 'system_paths': {'data_dir': str(db0.parent)}}, 'A6.O': {'enabled': True, 'system_paths': {'data_dir': str(db.parent)}}}}}}
		_, got_a6 = dfh_resolve_opencode_hook_db({'conversationId': 'ses_NoDb1', 'instance': 'A6.O', 'platform': 'opencode'}, settings_fn=lambda: fake_cfg)
		self.assertEqual(got_a6, db.resolve())
		with mock.patch.dict('os.environ', {'OPENCODE_INSTANCE': 'A6.O'}):
			_, got_a0 = dfh_resolve_opencode_hook_db({'conversationId': 'ses_NoDb1', 'instance': 'A0.O', 'platform': 'opencode'}, settings_fn=lambda: fake_cfg)
		self.assertEqual(got_a0, db0.resolve())
if '__main__' == __name__:
	unittest.main()
