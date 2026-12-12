# 2026-12-12 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from pathlib import Path
import json
import sqlite3
import unittest
from test_agent_tools import TemporaryCase
from agent_tools import platforms
# 2026-12-12 "Implement OpenCode SQLite TurnScanner and platform adapter core": https://github.com/dmitry-ai/harness/issues/688
class OpenCodeTurnScannerTests(TemporaryCase):
	# @used-by :meth:`OpenCodeTurnScannerTests._seed_multi_turn_db()`
	# @used-by :meth:`OpenCodeTurnScannerTests.test_01_adapter_native_requests_and_require_current_binding()`
	# @used-by :meth:`OpenCodeTurnScannerTests.test_03_turn_scanner_tool_effects_tdd_issue_first_and_subagent_bfs()`
	# @used-by :meth:`OpenCodeTurnScannerTests.test_04_synthetic_background_result_not_treated_as_user_turn()`
	# @used-by :meth:`OpenCodeTurnScannerTests.test_05_mid_turn_steered_user_message_merges_into_active_turn()`
	# @used-by :meth:`OpenCodeTurnScannerTests.test_06_metadata_exit_and_denied_shell_or_patch_isolation()`
	# @used-by :meth:`OpenCodeTurnScannerTests.test_07_post_idle_resumption_bg_shell_and_top_level_session_isolation()`
	@staticmethod
	def _init_db(db_path: Path) -> sqlite3.Connection:
		db_path.parent.mkdir(parents=True, exist_ok=True)
		conn = sqlite3.connect(db_path)
		conn.execute('CREATE TABLE session_v2 (id TEXT PRIMARY KEY, project_id TEXT, parent_id TEXT, directory TEXT, title TEXT, version TEXT, agent TEXT, model TEXT, tokens_input INTEGER DEFAULT 0, tokens_output INTEGER DEFAULT 0, tokens_reasoning INTEGER DEFAULT 0, tokens_cache_read INTEGER DEFAULT 0, tokens_cache_write INTEGER DEFAULT 0, time_created INTEGER, time_updated INTEGER, time_busy INTEGER, time_idle INTEGER, idle_outcome TEXT)')
		conn.execute('CREATE TABLE session_message (id TEXT PRIMARY KEY, session_id TEXT, type TEXT, seq INTEGER, time_created INTEGER, time_updated INTEGER, data TEXT)')
		conn.execute('CREATE TABLE session_part (message_id TEXT, session_id TEXT, ordinal INTEGER, type TEXT, call_id TEXT, time_created INTEGER, time_updated INTEGER, data TEXT, PRIMARY KEY (message_id, ordinal))')
		return conn
	# @used-by :meth:`OpenCodeTurnScannerTests.test_01_adapter_native_requests_and_require_current_binding()`
	# @used-by :meth:`OpenCodeTurnScannerTests.test_02_turn_scanner_multi_turn_completion_abort_and_compaction()`
	# @used-by :meth:`OpenCodeTurnScannerTests.test_03_turn_scanner_tool_effects_tdd_issue_first_and_subagent_bfs()`
	# @used-by :meth:`OpenCodeTurnScannerTests.test_04_synthetic_background_result_not_treated_as_user_turn()`
	# @used-by :meth:`OpenCodeTurnScannerTests.test_05_mid_turn_steered_user_message_merges_into_active_turn()`
	# @used-by :meth:`OpenCodeTurnScannerTests.test_06_metadata_exit_and_denied_shell_or_patch_isolation()`
	# @used-by :meth:`OpenCodeTurnScannerTests.test_07_post_idle_resumption_bg_shell_and_top_level_session_isolation()`
	@staticmethod
	def _init_workspace(proj: Path) -> None:
		from Df.Harness.lib.request_binding import dfh_text_project_id
		tp = proj / '\ua616/data/text-project.json'
		tp.parent.mkdir(parents=True, exist_ok=True)
		tp.write_text(json.dumps({'id': dfh_text_project_id(proj), 'kind': 'client_text_workspace', 'project_root': proj.as_posix(), 'schema_version': 1}), encoding='utf-8')
	# @used-by :meth:`OpenCodeTurnScannerTests._seed_multi_turn_db()`
	# @used-by :meth:`OpenCodeTurnScannerTests.test_01_adapter_native_requests_and_require_current_binding()`
	# @used-by :meth:`OpenCodeTurnScannerTests.test_03_turn_scanner_tool_effects_tdd_issue_first_and_subagent_bfs()`
	# @used-by :meth:`OpenCodeTurnScannerTests.test_04_synthetic_background_result_not_treated_as_user_turn()`
	# @used-by :meth:`OpenCodeTurnScannerTests.test_05_mid_turn_steered_user_message_merges_into_active_turn()`
	# @used-by :meth:`OpenCodeTurnScannerTests.test_06_metadata_exit_and_denied_shell_or_patch_isolation()`
	# @used-by :meth:`OpenCodeTurnScannerTests.test_07_post_idle_resumption_bg_shell_and_top_level_session_isolation()`
	@staticmethod
	def _put_msg(conn: sqlite3.Connection, mid: str, sid: str, mtype: str, seq: int, tc: int, data: dict, tu: int | None=None) -> None:
		conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', (mid, sid, mtype, seq, tc, tu or tc, json.dumps(data, ensure_ascii=False)))
	# @used-by :meth:`OpenCodeTurnScannerTests._seed_multi_turn_db()`
	# @used-by :meth:`OpenCodeTurnScannerTests.test_03_turn_scanner_tool_effects_tdd_issue_first_and_subagent_bfs()`
	# @used-by :meth:`OpenCodeTurnScannerTests.test_04_synthetic_background_result_not_treated_as_user_turn()`
	# @used-by :meth:`OpenCodeTurnScannerTests.test_05_mid_turn_steered_user_message_merges_into_active_turn()`
	# @used-by :meth:`OpenCodeTurnScannerTests.test_06_metadata_exit_and_denied_shell_or_patch_isolation()`
	# @used-by :meth:`OpenCodeTurnScannerTests.test_07_post_idle_resumption_bg_shell_and_top_level_session_isolation()`
	@staticmethod
	def _put_part(conn: sqlite3.Connection, _pid: str, mid: str, sid: str, ordinal: int, ptype: str, data: dict, call_id: str | None=None, tc: int=1797075000000) -> None:
		conn.execute('INSERT INTO session_part VALUES (?,?,?,?,?,?,?,?)', (mid, sid, ordinal, ptype, call_id, tc, tc, json.dumps(data, ensure_ascii=False)))
	# @used-by :meth:`OpenCodeTurnScannerTests._seed_multi_turn_db()`
	# @used-by :meth:`OpenCodeTurnScannerTests.test_01_adapter_native_requests_and_require_current_binding()`
	# @used-by :meth:`OpenCodeTurnScannerTests.test_03_turn_scanner_tool_effects_tdd_issue_first_and_subagent_bfs()`
	# @used-by :meth:`OpenCodeTurnScannerTests.test_04_synthetic_background_result_not_treated_as_user_turn()`
	# @used-by :meth:`OpenCodeTurnScannerTests.test_05_mid_turn_steered_user_message_merges_into_active_turn()`
	# @used-by :meth:`OpenCodeTurnScannerTests.test_06_metadata_exit_and_denied_shell_or_patch_isolation()`
	# @used-by :meth:`OpenCodeTurnScannerTests.test_07_post_idle_resumption_bg_shell_and_top_level_session_isolation()`
	@staticmethod
	def _put_session(conn: sqlite3.Connection, sid: str, directory: str, *, parent_id: str | None=None, agent: str='build', model: dict | None=None, outcome: str | None='succeeded', tc: int=1797075000000, tu: int=1797075100000) -> None:
		mod_s = json.dumps(model or {'id': 'gemini-4-neon', 'providerID': 'google-ai-plan', 'variant': 'xhigh'})
		conn.execute('INSERT INTO session_v2 VALUES (?,?,?,?,?,?,?,?,0,0,0,0,0,?,?,?,?,?)', (sid, 'proj1', parent_id, directory, '1', '2.5.1', agent, mod_s, tc, tu, None, tu if outcome else None, outcome))
	# @used-by :meth:`OpenCodeTurnScannerTests.test_02_turn_scanner_multi_turn_completion_abort_and_compaction()`
	def _seed_multi_turn_db(self, db: Path, proj: Path, foo: Path) -> None:
		model = {'id': 'gemini-4-neon', 'providerID': 'google-ai-plan', 'variant': 'xhigh'}
		conn = self._init_db(db)
		try:
			self._put_session(conn, 'ses_multi1', proj.as_posix(), outcome=None)
			self._put_msg(conn, 'u1', 'ses_multi1', 'user', 1, 1797075001000, {'text': 'First request'})
			self._put_msg(conn, 'a1', 'ses_multi1', 'assistant', 2, 1797075002000, {'agent': 'build', 'finish': 'tool-calls', 'model': model, 'time': {'completed': 1797075003000, 'created': 1797075002000}})
			self._put_part(conn, 'p1', 'a1', 'ses_multi1', 0, 'tool', {'id': 'c1', 'name': 'read', 'state': {'content': [{'text': '1: x = 1', 'type': 'text'}], 'input': {'path': foo.as_posix()}, 'status': 'completed'}, 'type': 'tool'}, call_id='c1', tc=1797075002500)
			self._put_msg(conn, 'cp1', 'ses_multi1', 'compaction', 3, 1797075004000, {'reason': 'auto', 'status': 'completed', 'summary': 'summary'})
			self._put_msg(conn, 'a2', 'ses_multi1', 'assistant', 4, 1797075005000, {'agent': 'build', 'finish': 'tool-calls', 'model': model, 'time': {'completed': 1797075006000, 'created': 1797075005000}})
			self._put_part(conn, 'p2', 'a2', 'ses_multi1', 0, 'tool', {'id': 'c2', 'name': 'read', 'state': {'content': [{'text': '1: x = 1', 'type': 'text'}], 'input': {'path': foo.as_posix()}, 'status': 'completed'}, 'type': 'tool'}, call_id='c2', tc=1797075005500)
			self._put_part(conn, 'p3', 'a2', 'ses_multi1', 1, 'tool', {'id': 'c3', 'name': 'shell', 'state': {'content': [{'text': '{}', 'type': 'text'}], 'input': {'command': 'python harness.py recover-checkpoint .'}, 'status': 'completed'}, 'type': 'tool'}, call_id='c3', tc=1797075005800)
			self._put_msg(conn, 'a3', 'ses_multi1', 'assistant', 5, 1797075007000, {'agent': 'build', 'finish': 'stop', 'model': model, 'time': {'completed': 1797075008000, 'created': 1797075007000}}, tu=1797075008000)
			self._put_part(conn, 'p4', 'a3', 'ses_multi1', 0, 'reasoning', {'text': 'thinking...', 'type': 'reasoning'})
			self._put_part(conn, 'p5', 'a3', 'ses_multi1', 1, 'text', {'text': 'Done turn 1.', 'type': 'text'})
			self._put_msg(conn, 'i1', 'ses_multi1', 'idle', 6, 1797075008100, {'outcome': 'succeeded'})
			self._put_msg(conn, 'u2', 'ses_multi1', 'user', 7, 1797075010000, {'text': 'Aborted turn'})
			self._put_msg(conn, 'a4', 'ses_multi1', 'assistant', 8, 1797075011000, {'agent': 'build', 'finish': 'tool-calls', 'model': model})
			self._put_msg(conn, 'i2', 'ses_multi1', 'idle', 9, 1797075012000, {'outcome': 'interrupted'})
			self._put_msg(conn, 'u3', 'ses_multi1', 'user', 10, 1797075020000, {'text': 'Active turn'})
			self._put_msg(conn, 'a5', 'ses_multi1', 'assistant', 11, 1797075021000, {'agent': 'build', 'finish': 'tool-calls', 'model': model})
			self._put_part(conn, 'p6', 'a5', 'ses_multi1', 0, 'tool', {'id': 'c4', 'name': 'shell', 'state': {'input': {'command': 'echo hi'}, 'status': 'running'}, 'type': 'tool'}, call_id='c4')
			conn.commit()
		finally:
			conn.close()
	# @used-by :mod:`unittest`
	def test_01_adapter_native_requests_and_require_current_binding(self):
		proj = (self.root / 'proj').resolve()
		other = (self.root / 'other').resolve()
		self._init_workspace(proj)
		other.mkdir()
		db = self.root / 'opencode.db'
		conn = self._init_db(db)
		try:
			self._put_session(conn, 'ses_main1', proj.as_posix())
			self._put_msg(conn, 'm1', 'ses_main1', 'user', 1, 1797075001000, {'text': 'Analyze project', 'time': {'created': 1797075001000}})
			self._put_session(conn, 'ses_other1', other.as_posix())
			self._put_msg(conn, 'm2', 'ses_other1', 'user', 1, 1797075002000, {'text': 'Other work', 'time': {'created': 1797075002000}})
			conn.commit()
		finally:
			conn.close()
		oc = platforms.adapter('opencode')
		reqs = oc.native_requests(proj, 'ses_main1', backend=db)
		self.assertEqual(1, len(reqs))
		self.assertEqual('opencode:ses_main1:1', reqs[0]['id'])
		self.assertEqual('Analyze project', reqs[0]['text'])
		self.assertEqual('opencode-ui', reqs[0]['surface'])
		self.assertEqual(str(db.resolve()), reqs[0]['native_db_path'])
		bound = oc.require_current_binding(proj, 'ses_main1', backend=db)
		self.assertEqual('opencode-session-dir', bound['kind'])
		self.assertEqual(str(proj), bound['root'])
		with self.assertRaisesRegex(ValueError, 'bound to another project'):
			oc.require_current_binding(proj, 'ses_other1', backend=db)
	# @used-by :mod:`unittest`
	def test_02_turn_scanner_multi_turn_completion_abort_and_compaction(self):
		proj = (self.root / 'proj').resolve()
		self._init_workspace(proj)
		foo = proj / 'foo.py'
		foo.write_text('x = 1\n', encoding='utf-8')
		db = self.root / 'opencode.db'
		self._seed_multi_turn_db(db, proj, foo)
		scan = platforms.adapter('opencode').native_answers(proj, 'ses_multi1', backend=db)
		self.assertEqual('opencode', scan['platform'])
		self.assertTrue(scan['primary'])
		self.assertEqual(3, len(scan['turns']))
		t1, t2, t3 = scan['turns']
		self.assertTrue(t1['completed'])
		self.assertFalse(t1['aborted'])
		self.assertEqual('Done turn 1.', t1['response'])
		self.assertEqual('google-ai-plan/gemini-4-neon', t1['model'])
		self.assertEqual('xhigh', t1['effort'])
		self.assertTrue(t1['request_timestamp'].endswith('Z'))
		self.assertTrue(t1['response_timestamp'].endswith('Z'))
		self.assertTrue(t1['compaction']['occurred'])
		self.assertTrue(t1['compaction']['recovered_in_trace'])
		self.assertEqual([], t1['compaction']['evicted_unreread_files'])
		self.assertFalse(t2['completed'])
		self.assertTrue(t2['aborted'])
		self.assertFalse(t3['completed'])
		self.assertFalse(t3['aborted'])
		self.assertEqual(t3['turn_id'], scan['active_turn_id'])
	# @used-by :mod:`unittest`
	def test_03_turn_scanner_tool_effects_tdd_issue_first_and_subagent_bfs(self):
		proj = (self.root / 'repo').resolve()
		self._init_workspace(proj)
		db = self.root / 'opencode.db'
		conn = self._init_db(db)
		try:
			self._put_session(conn, 'ses_par1', proj.as_posix())
			self._put_msg(conn, 'u1', 'ses_par1', 'user', 1, 1797075001000, {'text': 'Implement feature'})
			self._put_msg(conn, 'a1', 'ses_par1', 'assistant', 2, 1797075002000, {'agent': 'build', 'finish': 'tool-calls'})
			iss_out = json.dumps({'action': 'create', 'number': 99, 'ok': True, 'repo': 'dmitry-ai/demo', 'state': 'open', 'url': 'https://github.com/dmitry-ai/demo/issues/99'})
			self._put_part(conn, 'p1', 'a1', 'ses_par1', 0, 'tool', {'id': 'c1', 'name': 'shell', 'state': {'content': [{'text': iss_out, 'type': 'text'}], 'input': {'command': 'python df_github_issue.py create --repo dmitry-ai/demo --title X --body-file b.md'}, 'status': 'completed'}, 'type': 'tool'}, call_id='c1')
			self._put_part(conn, 'p2', 'a1', 'ses_par1', 1, 'tool', {'id': 'c2', 'name': 'write', 'state': {'content': [{'text': 'ok', 'type': 'text'}], 'input': {'content': 'import unittest\n', 'path': (proj / 'tests/test_x.py').as_posix()}, 'status': 'completed'}, 'type': 'tool'}, call_id='c2')
			self._put_part(conn, 'p3', 'a1', 'ses_par1', 2, 'tool', {'id': 'c3', 'name': 'edit', 'state': {'content': [{'text': 'ok', 'type': 'text'}], 'input': {'newString': 'y = 2', 'oldString': 'y = 1', 'path': (proj / 'mod.py').as_posix()}, 'status': 'completed'}, 'type': 'tool'}, call_id='c3')
			self._put_part(conn, 'p4', 'a1', 'ses_par1', 3, 'tool', {'id': 'c4', 'name': 'write', 'state': {'error': {'message': 'REJECTED (EXEC-5-ISSUE-FIRST-GATE): blocked', 'type': 'unknown'}, 'input': {'content': 'bad = 1', 'path': (proj / 'denied.py').as_posix()}, 'status': 'error'}, 'type': 'tool'}, call_id='c4')
			self._put_part(conn, 'p5', 'a1', 'ses_par1', 4, 'tool', {'id': 'c5', 'name': 'patch', 'state': {'content': [{'text': 'ok', 'type': 'text'}], 'input': {'patchText': '*** Begin Patch\n*** Update File: a.py\n*** Move to: b.py\n*** End Patch'}, 'status': 'completed'}, 'type': 'tool'}, call_id='c5')
			self._put_part(conn, 'p6', 'a1', 'ses_par1', 5, 'tool', {'id': 'c6', 'name': 'subagent', 'state': {'content': [{'text': 'Spawned sessionID: ses_child1', 'type': 'text'}], 'input': {'agent': 'arch-auditor', 'prompt': 'audit'}, 'status': 'completed'}, 'type': 'tool'}, call_id='c6')
			self._put_msg(conn, 'a2', 'ses_par1', 'assistant', 3, 1797075005000, {'agent': 'build', 'finish': 'stop'})
			self._put_part(conn, 'p7', 'a2', 'ses_par1', 0, 'text', {'text': 'Feature implemented.', 'type': 'text'})
			self._put_msg(conn, 'i1', 'ses_par1', 'idle', 4, 1797075006000, {'outcome': 'succeeded'})
			self._put_session(conn, 'ses_child1', proj.as_posix(), parent_id='ses_par1', agent='arch-auditor')
			self._put_msg(conn, 'cu1', 'ses_child1', 'user', 1, 1797075003000, {'text': 'audit'})
			self._put_msg(conn, 'ca1', 'ses_child1', 'assistant', 2, 1797075003500, {'agent': 'arch-auditor', 'finish': 'tool-calls'})
			self._put_part(conn, 'cp1', 'ca1', 'ses_child1', 0, 'tool', {'id': 'cc1', 'name': 'shell', 'state': {'content': [{'text': 'M mod.py', 'type': 'text'}], 'input': {'command': 'git status'}, 'status': 'completed'}, 'type': 'tool'}, call_id='cc1')
			conn.commit()
		finally:
			conn.close()
		scan = platforms.adapter('opencode').native_answers(proj, 'ses_par1', backend=db)
		self.assertTrue(scan['has_subagent_threads'])
		t1 = scan['turns'][0]
		self.assertTrue(t1['completed'])
		self.assertIn((proj / 'mod.py').as_posix(), t1['touched_files'])
		self.assertIn('a.py', t1['touched_files'])
		self.assertIn('b.py', t1['touched_files'])
		tdd_paths = [str(ev.get('path') or '') for ev in t1['tdd_events'] if 'file_write' == ev.get('kind')]
		self.assertTrue(any((p.endswith('mod.py') for p in tdd_paths)))
		self.assertFalse(any((p.endswith('denied.py') for p in tdd_paths)))
		self.assertTrue(any((99 == act.get('number') for act in t1['issue_actions'])))
		self.assertTrue(any(('ses_child1' == v.get('subagent_id') for v in t1['exec5_violations'])))
		self.assertEqual(1, t1['delegation']['subagent_step_count'])
	# @used-by :mod:`unittest`
	def test_04_synthetic_background_result_not_treated_as_user_turn(self):
		proj = (self.root / 'proj').resolve()
		self._init_workspace(proj)
		db = self.root / 'opencode.db'
		conn = self._init_db(db)
		try:
			self._put_session(conn, 'ses_bg1', proj.as_posix())
			self._put_msg(conn, 'u1', 'ses_bg1', 'user', 1, 1797075001000, {'text': 'Run bg'})
			bg_iss = json.dumps({'action': 'fetch', 'number': 77, 'ok': True, 'repo': 'dmitry-ai/demo', 'state': 'open', 'url': 'https://github.com/dmitry-ai/demo/issues/77'})
			self._put_msg(conn, 's1', 'ses_bg1', 'synthetic', 2, 1797075002000, {'metadata': {'shellID': 'sh_1', 'source': 'shell'}, 'text': f'<background-result kind="shell" id="sh_1">\n{bg_iss}\n</background-result>'})
			self._put_msg(conn, 'a1', 'ses_bg1', 'assistant', 3, 1797075003000, {'agent': 'build', 'finish': 'stop'})
			self._put_part(conn, 'p1', 'a1', 'ses_bg1', 0, 'text', {'text': 'Completed after bg.', 'type': 'text'})
			self._put_msg(conn, 'i1', 'ses_bg1', 'idle', 4, 1797075004000, {'outcome': 'succeeded'})
			conn.commit()
		finally:
			conn.close()
		scan = platforms.adapter('opencode').native_answers(proj, 'ses_bg1', backend=db)
		self.assertEqual(1, len(scan['turns']))
		self.assertEqual('Completed after bg.', scan['turns'][0]['response'])
		self.assertTrue(any((77 == act.get('number') for act in scan['turns'][0]['issue_actions'])))
	# @used-by :mod:`unittest`
	def test_05_mid_turn_steered_user_message_merges_into_active_turn(self):
		proj = (self.root / 'proj').resolve()
		self._init_workspace(proj)
		db = self.root / 'opencode.db'
		conn = self._init_db(db)
		try:
			self._put_session(conn, 'ses_steer1', proj.as_posix())
			self._put_msg(conn, 'u1', 'ses_steer1', 'user', 1, 1797075001000, {'text': 'Start task'})
			self._put_msg(conn, 'a1', 'ses_steer1', 'assistant', 2, 1797075002000, {'agent': 'build', 'finish': 'tool-calls'})
			self._put_msg(conn, 'u2', 'ses_steer1', 'user', 3, 1797075003000, {'text': 'Also check X'})
			self._put_msg(conn, 'a2', 'ses_steer1', 'assistant', 4, 1797075004000, {'agent': 'build', 'finish': 'stop'})
			self._put_part(conn, 'p1', 'a2', 'ses_steer1', 0, 'text', {'text': 'Done both.', 'type': 'text'})
			self._put_msg(conn, 'i1', 'ses_steer1', 'idle', 5, 1797075005000, {'outcome': 'succeeded'})
			conn.commit()
		finally:
			conn.close()
		scan = platforms.adapter('opencode').native_answers(proj, 'ses_steer1', backend=db)
		self.assertEqual(1, len(scan['turns']))
		self.assertTrue(scan['turns'][0]['completed'])
		self.assertEqual(['Start task', 'Also check X'], [r['text'] for r in scan['turns'][0]['requests']])
	# @used-by :mod:`unittest`
	def test_06_metadata_exit_and_denied_shell_or_patch_isolation(self):
		proj = (self.root / 'repo').resolve()
		self._init_workspace(proj)
		db = self.root / 'opencode.db'
		conn = self._init_db(db)
		try:
			self._put_session(conn, 'ses_exit1', proj.as_posix())
			self._put_msg(conn, 'u1', 'ses_exit1', 'user', 1, 1797075001000, {'text': 'Run tests'})
			self._put_msg(conn, 'a1', 'ses_exit1', 'assistant', 2, 1797075002000, {'agent': 'build', 'finish': 'tool-calls'})
			self._put_part(conn, 'p1', 'a1', 'ses_exit1', 0, 'tool', {'id': 'c1', 'name': 'shell', 'state': {'content': [{'text': '3 passed in 0.2s', 'type': 'text'}], 'input': {'command': 'pytest -x tests/test_a.py'}, 'metadata': {'exit': 0}, 'status': 'completed'}, 'type': 'tool'}, call_id='c1')
			self._put_part(conn, 'p2', 'a1', 'ses_exit1', 1, 'tool', {'id': 'c2', 'name': 'shell', 'state': {'error': {'message': 'REJECTED (EXEC-5-GIT-GATE)'}, 'input': {'command': 'git commit -m bad && gh repo create dmitry-ai/fake'}, 'status': 'error'}, 'type': 'tool'}, call_id='c2')
			self._put_part(conn, 'p3', 'a1', 'ses_exit1', 2, 'tool', {'id': 'c3', 'name': 'patch', 'state': {'error': {'message': 'REJECTED (EXEC-5-ISSUE-FIRST-GATE)'}, 'input': {'patchText': '*** Begin Patch\n*** Update File: blocked.py\n*** End Patch'}, 'status': 'error'}, 'type': 'tool'}, call_id='c3')
			self._put_msg(conn, 'a2', 'ses_exit1', 'assistant', 3, 1797075003000, {'agent': 'build', 'finish': 'stop'})
			self._put_part(conn, 'p4', 'a2', 'ses_exit1', 0, 'text', {'text': 'Checked.', 'type': 'text'})
			self._put_msg(conn, 'i1', 'ses_exit1', 'idle', 4, 1797075004000, {'outcome': 'succeeded'})
			conn.commit()
		finally:
			conn.close()
		t1 = platforms.adapter('opencode').native_answers(proj, 'ses_exit1', backend=db)['turns'][0]
		cmds = [ev for ev in t1['tdd_events'] if 'command' == ev.get('kind')]
		self.assertEqual(1, len(cmds))
		self.assertEqual(0, cmds[0]['outcome']['exit_code'])
		self.assertTrue(cmds[0]['outcome']['is_pass'])
		self.assertFalse(any(('blocked.py' in p for p in t1['touched_files'])))
		self.assertEqual([], t1['issue_first_events'])
	# @used-by :mod:`unittest`
	def test_07_post_idle_resumption_bg_shell_and_top_level_session_isolation(self):
		proj = (self.root / 'proj').resolve()
		self._init_workspace(proj)
		db = self.root / 'opencode.db'
		conn = self._init_db(db)
		try:
			self._put_session(conn, 'ses_unrel_top', proj.as_posix(), parent_id=None)
			self._put_msg(conn, 'tu1', 'ses_unrel_top', 'user', 1, 1797075000100, {'text': 'Other chat'})
			self._put_msg(conn, 'ta1', 'ses_unrel_top', 'assistant', 2, 1797075000200, {'agent': 'build', 'finish': 'tool-calls'})
			self._put_part(conn, 'tp1', 'ta1', 'ses_unrel_top', 0, 'tool', {'id': 'tc1', 'name': 'shell', 'state': {'content': [{'text': 'M x', 'type': 'text'}], 'input': {'command': 'git status'}, 'status': 'completed'}, 'type': 'tool'}, call_id='tc1')
			self._put_session(conn, 'ses_res1', proj.as_posix(), outcome=None)
			self._put_msg(conn, 'u1', 'ses_res1', 'user', 1, 1797075001000, {'text': 'Run bg test'})
			self._put_msg(conn, 'a1', 'ses_res1', 'assistant', 2, 1797075002000, {'agent': 'build', 'finish': 'tool-calls'})
			self._put_part(conn, 'p1', 'a1', 'ses_res1', 0, 'tool', {'id': 'c1', 'name': 'shell', 'state': {'content': [{'text': 'Command moved to background', 'type': 'text'}], 'input': {'command': 'pytest -x tests/test_bg.py'}, 'metadata': {'shellID': 'sh_bg9', 'status': 'running'}, 'status': 'completed'}, 'type': 'tool'}, call_id='c1')
			self._put_part(conn, 'p2', 'a1', 'ses_res1', 1, 'tool', {'id': 'c2', 'name': 'subagent', 'state': {'content': [{'text': 'Mentions ses_unrel_top', 'type': 'text'}], 'input': {'agent': 'general', 'prompt': 'check'}, 'status': 'completed'}, 'type': 'tool'}, call_id='c2')
			self._put_msg(conn, 'i1', 'ses_res1', 'idle', 3, 1797075003000, {'outcome': 'succeeded'})
			self._put_msg(conn, 's1', 'ses_res1', 'synthetic', 4, 1797075004000, {'metadata': {'exit': 0, 'shellID': 'sh_bg9', 'source': 'shell'}, 'text': '<background-result kind="shell" id="sh_bg9">\n2 passed in 0.4s\n</background-result>'})
			sub_fake_iss = json.dumps({'action': 'create', 'number': 404, 'ok': True, 'repo': 'dmitry-ai/demo', 'state': 'open', 'url': 'https://github.com/dmitry-ai/demo/issues/404'})
			self._put_msg(conn, 's2', 'ses_res1', 'synthetic', 5, 1797075004500, {'metadata': {'childID': 'ses_unrel_top', 'source': 'subagent'}, 'text': f'<background-result kind="subagent">\n{sub_fake_iss}\n</background-result>'})
			self._put_msg(conn, 'a2', 'ses_res1', 'assistant', 6, 1797075005000, {'agent': 'build', 'finish': 'error'})
			self._put_part(conn, 'p3', 'a2', 'ses_res1', 0, 'text', {'text': 'partial error text', 'type': 'text'})
			conn.commit()
		finally:
			conn.close()
		scan = platforms.adapter('opencode').native_answers(proj, 'ses_res1', backend=db)
		self.assertEqual(1, len(scan['turns']))
		t1 = scan['turns'][0]
		self.assertEqual(t1['turn_id'], scan['active_turn_id'])
		self.assertIsNone(t1['response'])
		self.assertFalse(t1['completed'])
		cmds = [ev for ev in t1['tdd_events'] if 'command' == ev.get('kind')]
		self.assertEqual(0, cmds[0]['outcome']['exit_code'])
		self.assertTrue(cmds[0]['outcome']['is_pass'])
		self.assertEqual([], t1['exec5_violations'])
		self.assertFalse(any((404 == act.get('number') for act in t1['issue_actions'])))
if '__main__' == __name__:
	unittest.main()
