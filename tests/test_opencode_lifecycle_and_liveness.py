# 2026-12-12 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from test_agent_tools import TemporaryCase
from Df.Harness.Completion.TurnReceiptRepository import TurnReceiptRepository
from Df.Harness.Journal.LivenessProbe import LivenessProbe
from Df.Harness.lib.completion_commands import _resolve_cli_turn_context, dfh_check_answer
from Df.Harness.lib.completion_core import dfh_native_scan, dfh_native_stat_fingerprint
from Df.Harness.lib.completion_recovery import dfh_issue_first_check_turn
from Df.Harness.lib.journal_integrity_ops import _group_steps_for_cid, dfh_collect_conversation_journal_steps
from Df.Harness.lib.journal_reservations import dfh_reserve_turn_steps
from Df.Harness.lib.journal_sync_ops import _is_native_idle_for_sync, _native_sync_skip_reason
from Df.Harness.lib.request_binding import dfh_text_project_id
from Df.Harness.lib.shadow_hooks import SHADOW_TITLE_HOOK
from agent_tools import completion as completion_mod
import json
import os
import sqlite3
import unittest
# 2026-12-12 "Wire OpenCode into Harness turn completion lifecycle and liveness probing": https://github.com/dmitry-ai/harness/issues/690
class OpenCodeLifecycleAndLivenessTests(TemporaryCase):
	# @used-by :meth:`OpenCodeLifecycleAndLivenessTests.test_01_cli_completion_ops_turn_begin_prepare_and_title_sync()`
	# @used-by :meth:`OpenCodeLifecycleAndLivenessTests.test_03_liveness_probe_and_journal_sync_classify_opencode_four_states()`
	# @used-by :meth:`OpenCodeLifecycleAndLivenessTests.test_04_prune_stale_open_reservations_and_mixed_case_run_probe()`
	# @used-by :meth:`OpenCodeLifecycleAndLivenessTests.test_05_active_child_multiturn_system_notice_and_tool_tail_edge_cases()`
	# @used-by :meth:`OpenCodeLifecycleAndLivenessTests.test_06_env_session_check_answer_readonly_turn_and_journal_sync()`
	# @used-by :meth:`OpenCodeLifecycleAndLivenessTests.test_07_running_shell_job_mixed_case_steps_unknown_platform_and_scanner_settings()`
	@staticmethod
	def _init_db(db_path: Path) -> sqlite3.Connection:
		db_path.parent.mkdir(parents=True, exist_ok=True)
		conn = sqlite3.connect(db_path)
		conn.execute('CREATE TABLE session_v2 (id TEXT PRIMARY KEY, project_id TEXT, parent_id TEXT, directory TEXT, title TEXT, version TEXT, agent TEXT, model TEXT, tokens_input INTEGER DEFAULT 0, tokens_output INTEGER DEFAULT 0, tokens_reasoning INTEGER DEFAULT 0, tokens_cache_read INTEGER DEFAULT 0, tokens_cache_write INTEGER DEFAULT 0, time_created INTEGER, time_updated INTEGER, time_busy INTEGER, time_idle INTEGER, idle_outcome TEXT)')
		conn.execute('CREATE TABLE session_message (id TEXT PRIMARY KEY, session_id TEXT, type TEXT, seq INTEGER, time_created INTEGER, time_updated INTEGER, data TEXT)')
		conn.execute('CREATE TABLE session_part (message_id TEXT, session_id TEXT, ordinal INTEGER, type TEXT, call_id TEXT, time_created INTEGER, time_updated INTEGER, data TEXT, PRIMARY KEY (message_id, ordinal))')
		return conn
	# @used-by :meth:`OpenCodeLifecycleAndLivenessTests.test_01_cli_completion_ops_turn_begin_prepare_and_title_sync()`
	# @used-by :meth:`OpenCodeLifecycleAndLivenessTests.test_02_turn_receipt_repository_and_group_steps_for_cid()`
	# @used-by :meth:`OpenCodeLifecycleAndLivenessTests.test_03_liveness_probe_and_journal_sync_classify_opencode_four_states()`
	# @used-by :meth:`OpenCodeLifecycleAndLivenessTests.test_04_prune_stale_open_reservations_and_mixed_case_run_probe()`
	# @used-by :meth:`OpenCodeLifecycleAndLivenessTests.test_05_active_child_multiturn_system_notice_and_tool_tail_edge_cases()`
	# @used-by :meth:`OpenCodeLifecycleAndLivenessTests.test_06_env_session_check_answer_readonly_turn_and_journal_sync()`
	# @used-by :meth:`OpenCodeLifecycleAndLivenessTests.test_07_running_shell_job_mixed_case_steps_unknown_platform_and_scanner_settings()`
	@staticmethod
	def _init_workspace(proj: Path) -> None:
		tp = proj / '\ua616/data/text-project.json'
		tp.parent.mkdir(parents=True, exist_ok=True)
		tp.write_text(json.dumps({'id': dfh_text_project_id(proj), 'kind': 'client_text_workspace', 'project_root': proj.as_posix(), 'schema_version': 1}), encoding='utf-8')
	# @used-by :meth:`OpenCodeLifecycleAndLivenessTests.test_01_cli_completion_ops_turn_begin_prepare_and_title_sync()`
	# @used-by :meth:`OpenCodeLifecycleAndLivenessTests.test_03_liveness_probe_and_journal_sync_classify_opencode_four_states()`
	# @used-by :meth:`OpenCodeLifecycleAndLivenessTests.test_05_active_child_multiturn_system_notice_and_tool_tail_edge_cases()`
	# @used-by :meth:`OpenCodeLifecycleAndLivenessTests.test_06_env_session_check_answer_readonly_turn_and_journal_sync()`
	# @used-by :meth:`OpenCodeLifecycleAndLivenessTests.test_07_running_shell_job_mixed_case_steps_unknown_platform_and_scanner_settings()`
	@staticmethod
	def _put_msg(conn: sqlite3.Connection, mid: str, sid: str, mtype: str, seq: int, tc: int, data: object) -> None:
		raw = data if isinstance(data, str) else json.dumps(data, ensure_ascii=False)
		conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', (mid, sid, mtype, seq, tc, tc, raw))
	# @used-by :meth:`OpenCodeLifecycleAndLivenessTests.test_03_liveness_probe_and_journal_sync_classify_opencode_four_states()`
	# @used-by :meth:`OpenCodeLifecycleAndLivenessTests.test_05_active_child_multiturn_system_notice_and_tool_tail_edge_cases()`
	# @used-by :meth:`OpenCodeLifecycleAndLivenessTests.test_06_env_session_check_answer_readonly_turn_and_journal_sync()`
	@staticmethod
	def _put_part(conn: sqlite3.Connection, mid: str, sid: str, ordinal: int, ptype: str, data: object) -> None:
		raw = data if isinstance(data, str) else json.dumps(data, ensure_ascii=False)
		conn.execute('INSERT INTO session_part VALUES (?,?,?,?,?,?,?,?)', (mid, sid, ordinal, ptype, None, 1797075000000, 1797075000000, raw))
	# @used-by :meth:`OpenCodeLifecycleAndLivenessTests.test_01_cli_completion_ops_turn_begin_prepare_and_title_sync()`
	# @used-by :meth:`OpenCodeLifecycleAndLivenessTests.test_03_liveness_probe_and_journal_sync_classify_opencode_four_states()`
	# @used-by :meth:`OpenCodeLifecycleAndLivenessTests.test_04_prune_stale_open_reservations_and_mixed_case_run_probe()`
	# @used-by :meth:`OpenCodeLifecycleAndLivenessTests.test_05_active_child_multiturn_system_notice_and_tool_tail_edge_cases()`
	# @used-by :meth:`OpenCodeLifecycleAndLivenessTests.test_06_env_session_check_answer_readonly_turn_and_journal_sync()`
	# @used-by :meth:`OpenCodeLifecycleAndLivenessTests.test_07_running_shell_job_mixed_case_steps_unknown_platform_and_scanner_settings()`
	@staticmethod
	def _put_session(conn: sqlite3.Connection, sid: str, directory: str, *, parent_id: str | None=None, time_busy: int | None=None, time_idle: int | None=None, outcome: str | None=None, title: str='Old') -> None:
		mod = json.dumps({'id': 'gemini-4-neon', 'providerID': 'google-ai-plan', 'variant': 'xhigh'})
		conn.execute('INSERT INTO session_v2 VALUES (?,?,?,?,?,?,?,?,0,0,0,0,0,?,?,?,?,?)', (sid, 'p1', parent_id, directory, title, '2.5.1', 'build', mod, 1797075000000, 1797075001000, time_busy, time_idle, outcome))
	# @used-by :mod:`unittest`
	def test_01_cli_completion_ops_turn_begin_prepare_and_title_sync(self):
		proj = (self.root / 'proj').resolve()
		self._init_workspace(proj)
		db = self.root / 'oc/opencode.db'
		conn = self._init_db(db)
		try:
			self._put_session(conn, 'ses_LiveCase9', proj.as_posix(), time_busy=1797075001000)
			self._put_msg(conn, 'u1', 'ses_LiveCase9', 'user', 1, 1797075001000, {'text': 'hello'})
			conn.commit()
		finally:
			conn.close()
		seen_titles: list[tuple[str, str]] = []
		prev_hook = SHADOW_TITLE_HOOK[0]
		SHADOW_TITLE_HOOK[0] = lambda cid, title, **kw: (seen_titles.append((cid, title)), {'changed': True, 'conversation_id': cid, 'synced': True, 'title': title})[1]
		try:
			with patch.dict(os.environ, {'OPENCODE_SESSION_ID': ' ses_LiveCase9 '}, clear=False), patch('agent_tools.platforms.antigravity.update_conversation_title', side_effect=AssertionError('must not route OpenCode to Antigravity')):
				native = dfh_native_scan(proj, platform='opencode', backend=db)
				self.assertEqual('opencode', native['platform'])
				self.assertIsNotNone(dfh_native_stat_fingerprint(native))
				args = SimpleNamespace(command='answer-prepare', conversation=None, platform='opencode', project=str(proj), response_file=None, turn_key=None)
				self.assertEqual(('ses_LiveCase9', None), _resolve_cli_turn_context(args, {}))
				beg = completion_mod.begin(proj, platform='opencode', backend=db)
				self.assertTrue(beg['ok'])
				self.assertEqual('ses_LiveCase9', beg['conversation_id'])
				self.assertEqual([('ses_LiveCase9', '1')], seen_titles)
				prep = completion_mod.prepare(proj, '# 1. Result\n\nDone.  \n', platform='opencode', backend=db)
				self.assertEqual('prepared', prep['status'])
				synced = completion_mod.sync_conversation_title(proj, platform='opencode', backend=db)
				self.assertTrue(synced['synced'])
				self.assertEqual('ses_LiveCase9', synced['conversation_id'])
		finally:
			SHADOW_TITLE_HOOK[0] = prev_hook
	# @used-by :mod:`unittest`
	def test_02_turn_receipt_repository_and_group_steps_for_cid(self):
		proj = (self.root / 'proj').resolve()
		self._init_workspace(proj)
		tdir = proj / '\ua616/data/turns'
		tdir.mkdir(parents=True, exist_ok=True)
		tk_ok, tk_bad = ('a' * 40, 'b' * 40)
		(tdir / f'{tk_ok}.json').write_text(json.dumps({'conversation_id': 'ses_AbC123', 'key': tk_ok, 'platform': 'opencode', 'project_root': proj.as_posix(), 'role': 'primary', 'status': 'open'}), encoding='utf-8')
		(tdir / f'{tk_bad}.json').write_text(json.dumps({'conversation_id': 'not-a-ses-id', 'key': tk_bad, 'platform': 'opencode', 'project_root': proj.as_posix(), 'role': 'primary', 'status': 'open'}), encoding='utf-8')
		repo = TurnReceiptRepository(proj)
		self.assertEqual('ses_AbC123', repo.resolve_conversation_id(tk_ok, expected_platform='opencode'))
		with self.assertRaisesRegex(ValueError, 'lacks a valid conversation_id'):
			repo.resolve_conversation_id(tk_bad, expected_platform='opencode')
		groups = [(1, {'request_ids': ['opencode:ses_AbC123:1'], 'steps': [1]}), (2, {'request_ids': [], 'steps': [2], 'turn': 'oc-ses_abc123-2'}), (3, {'request_ids': ['opencode:ses_Other:1'], 'steps': [3]})]
		self.assertEqual({1, 2}, _group_steps_for_cid(proj / '\ua66e', 'ses_abc123', lambda _j, **_kw: groups))
	# @used-by :mod:`unittest`
	def test_03_liveness_probe_and_journal_sync_classify_opencode_four_states(self):
		proj = (self.root / 'proj').resolve()
		self._init_workspace(proj)
		db = self.root / 'oc_live/opencode.db'
		conn = self._init_db(db)
		try:
			self._put_session(conn, 'ses_run1', proj.as_posix(), time_busy=2000, time_idle=1000, outcome=None)
			self._put_session(conn, 'ses_done1', proj.as_posix(), time_busy=1000, time_idle=2000, outcome='succeeded')
			self._put_msg(conn, 'du1', 'ses_done1', 'user', 1, 1000, {'text': 'q'})
			self._put_msg(conn, 'da1', 'ses_done1', 'assistant', 2, 1500, {'finish': 'stop'})
			self._put_part(conn, 'da1', 'ses_done1', 0, 'text', {'text': 'Answer text'})
			self._put_msg(conn, 'di1', 'ses_done1', 'idle', 3, 2000, {})
			self._put_session(conn, 'ses_ab1', proj.as_posix(), time_busy=1000, time_idle=2000, outcome='interrupted')
			conn.commit()
		finally:
			conn.close()
		base = {'native_backend': db.parent.as_posix(), 'native_start_step': 1, 'platform': 'opencode', 'status': 'open'}
		self.assertEqual(LivenessProbe.STATE_RUNNING_LIVE, LivenessProbe.classify_opencode_liveness(base, 'ses_run1'))
		self.assertEqual(LivenessProbe.STATE_IDLE_HAS_COMPLETED, LivenessProbe.classify_opencode_liveness(base, 'ses_done1'))
		self.assertEqual(LivenessProbe.STATE_IDLE_NO_COMPLETED, LivenessProbe.classify_opencode_liveness(base, 'ses_ab1'))
		self.assertEqual(LivenessProbe.STATE_MISSING_OR_KILLED, LivenessProbe.classify_opencode_liveness(base, 'ses_gone1'))
		self.assertEqual(LivenessProbe.STATE_SUMMARY_DB_UNAVAILABLE, LivenessProbe.classify_opencode_liveness({**base, 'native_backend': (self.root / 'no_db').as_posix()}, 'ses_gone1'))
		self.assertFalse(_is_native_idle_for_sync(base, 'ses_run1'))
		self.assertTrue(_is_native_idle_for_sync(base, 'ses_done1'))
		self.assertIsNone(_native_sync_skip_reason(base, 'ses_done1'))
		self.assertEqual('conversation_not_idle', _native_sync_skip_reason(base, 'ses_run1'))
		self.assertEqual(LivenessProbe.STATE_IDLE_NO_COMPLETED, _native_sync_skip_reason(base, 'ses_ab1'))
		self.assertIsNone(_native_sync_skip_reason({**base, 'status': 'prepared'}, 'ses_ab1'))
	# @used-by :mod:`unittest`
	def test_04_prune_stale_open_reservations_and_mixed_case_run_probe(self):
		proj = (self.root / 'proj').resolve()
		self._init_workspace(proj)
		db = self.root / 'oc_prune/opencode.db'
		conn = self._init_db(db)
		try:
			self._put_session(conn, 'ses_RunMix2', proj.as_posix(), time_busy=2000, time_idle=1000, outcome=None)
			self._put_session(conn, 'ses_AbMix2', proj.as_posix(), time_busy=1000, time_idle=2000, outcome='failed')
			conn.commit()
		finally:
			conn.close()
		tdir, jdir = (proj / '\ua616/data/turns', proj / '\ua66e')
		tdir.mkdir(parents=True, exist_ok=True)
		jdir.mkdir(parents=True, exist_ok=True)
		tk_run, tk_ab = ('c' * 40, 'd' * 40)
		st_run = {'conversation_id': 'ses_RunMix2', 'key': tk_run, 'native_backend': db.parent.as_posix(), 'native_start_step': 1, 'platform': 'opencode', 'status': 'open'}
		st_ab = {'conversation_id': 'ses_AbMix2', 'key': tk_ab, 'native_backend': db.parent.as_posix(), 'native_start_step': 1, 'platform': 'opencode', 'status': 'open'}
		(tdir / f'{tk_run}.json').write_text(json.dumps(st_run), encoding='utf-8')
		(tdir / f'{tk_ab}.json').write_text(json.dumps(st_ab), encoding='utf-8')
		dfh_reserve_turn_steps(jdir, tk_run, 'ses_RunMix2', ['opencode:ses_RunMix2:1'])
		dfh_reserve_turn_steps(jdir, tk_ab, 'ses_AbMix2', ['opencode:ses_AbMix2:1'])
		err, live = LivenessProbe(tk_run, {'conversation_id': 'ses_RunMix2', 'request_ids': ['opencode:ses_RunMix2:1'], 'steps': [1]}, 2, set(), {tk_run: st_run}, {'ses_runmix2': 1}, require_empty=False, turn_reason_fn=lambda *_a: None).run()
		self.assertIsNone(err)
		self.assertEqual('ses_RunMix2', live['conversation_id'])
		self.assertTrue(LivenessProbe.is_conversation_running_live(tk_run, {'conversation_id': 'ses_RunMix2'}, {tk_run: st_run}))
		self.assertFalse(LivenessProbe.is_conversation_running_live(tk_ab, {'conversation_id': 'ses_AbMix2'}, {tk_ab: st_ab}))
		pruned = LivenessProbe.prune_stale_open_reservations(proj, jdir, folder_fn=lambda _r: tdir, read_fn=lambda p: json.loads(p.read_text(encoding='utf-8')))
		self.assertEqual([tk_ab], pruned)
		self.assertEqual('abandoned', json.loads((tdir / f'{tk_ab}.json').read_text(encoding='utf-8'))['status'])
		self.assertEqual('open', json.loads((tdir / f'{tk_run}.json').read_text(encoding='utf-8'))['status'])
	# @used-by :mod:`unittest`
	def test_05_active_child_multiturn_system_notice_and_tool_tail_edge_cases(self):
		proj = (self.root / 'proj').resolve()
		self._init_workspace(proj)
		db = self.root / 'oc_edge/opencode.db'
		conn = self._init_db(db)
		try:
			self._put_session(conn, 'ses_ParLive', proj.as_posix(), time_busy=1000, time_idle=2000, outcome='succeeded')
			self._put_session(conn, 'ses_SubLive', proj.as_posix(), parent_id='ses_ParLive', time_busy=2500, time_idle=None, outcome=None)
			self._put_session(conn, 'ses_Multi1', proj.as_posix(), time_busy=4000, time_idle=5000, outcome='interrupted')
			self._put_msg(conn, 'm1u', 'ses_Multi1', 'user', 1, 1000, {'text': 't1'})
			self._put_msg(conn, 'm1a', 'ses_Multi1', 'assistant', 2, 1500, {'finish': 'stop'})
			self._put_part(conn, 'm1a', 'ses_Multi1', 0, 'text', {'text': 'Turn 1 answer'})
			self._put_msg(conn, 'm1s', 'ses_Multi1', 'system', 3, 1800, {'text': 'notice'})
			self._put_msg(conn, 'm1i', 'ses_Multi1', 'idle', 4, 2000, {'outcome': 'succeeded'})
			self._put_msg(conn, 'm2u', 'ses_Multi1', 'user', 5, 4000, {'text': 't2'})
			self._put_msg(conn, 'm2i', 'ses_Multi1', 'idle', 6, 5000, {'outcome': 'interrupted'})
			self._put_session(conn, 'ses_ToolEnd', proj.as_posix(), time_busy=1000, time_idle=2000, outcome='succeeded')
			self._put_msg(conn, 'te1', 'ses_ToolEnd', 'assistant', 2, 1500, {'finish': 'end_turn'})
			self._put_part(conn, 'te1', 'ses_ToolEnd', 0, 'text', {'text': 'interim'})
			self._put_part(conn, 'te1', 'ses_ToolEnd', 1, 'tool', {'name': 'bash'})
			self._put_msg(conn, 'te2', 'ses_ToolEnd', 'idle', 3, 2000, '[]')
			conn.commit()
		finally:
			conn.close()
		base = {'native_backend': db.parent.as_posix(), 'native_start_step': 1, 'platform': 'opencode', 'status': 'open'}
		self.assertEqual(LivenessProbe.STATE_RUNNING_LIVE, LivenessProbe.classify_opencode_liveness(base, 'ses_ParLive'))
		self.assertEqual(LivenessProbe.STATE_IDLE_HAS_COMPLETED, LivenessProbe.classify_opencode_liveness(base, 'ses_Multi1'))
		self.assertEqual(LivenessProbe.STATE_IDLE_NO_COMPLETED, LivenessProbe.classify_opencode_liveness({**base, 'native_start_step': 5}, 'ses_Multi1'))
		self.assertEqual(LivenessProbe.STATE_IDLE_NO_COMPLETED, LivenessProbe.classify_opencode_liveness(base, 'ses_ToolEnd'))
	# @used-by :mod:`unittest`
	def test_06_env_session_check_answer_readonly_turn_and_journal_sync(self):
		proj = (self.root / 'proj').resolve()
		self._init_workspace(proj)
		db = self.root / 'oc_sync/opencode.db'
		conn = self._init_db(db)
		try:
			self._put_session(conn, 'ses_SyncCase7', proj.as_posix(), time_busy=1797075001000)
			self._put_msg(conn, 'u1', 'ses_SyncCase7', 'user', 1, 1797075001000, {'text': 'hello'})
			conn.commit()
		finally:
			conn.close()
		prev_hook = SHADOW_TITLE_HOOK[0]
		SHADOW_TITLE_HOOK[0] = lambda cid, title, **kw: {'changed': True, 'conversation_id': cid, 'synced': True, 'title': title}
		try:
			with patch.dict(os.environ, {'OPENCODE_SESSION_ID': ' ses_SyncCase7 '}, clear=False):
				self.assertTrue(completion_mod.begin(proj, platform='opencode', backend=db)['ok'])
				self.assertTrue(dfh_check_answer(proj, '# 1. Result\n\nDone.  \n', platform='opencode', backend=db)['valid'])
				self.assertTrue(dfh_issue_first_check_turn(proj, platform='opencode', backend=db)['valid'])
				self.assertEqual('prepared', completion_mod.prepare(proj, '# 1. Result\n\nDone.  \n', platform='opencode', backend=db)['status'])
				c2 = sqlite3.connect(db)
				try:
					self._put_msg(c2, 'a1', 'ses_SyncCase7', 'assistant', 2, 1797075002000, {'finish': 'stop'})
					self._put_part(c2, 'a1', 'ses_SyncCase7', 0, 'text', {'text': '# 1. Result\n\nDone.  \n'})
					self._put_msg(c2, 'i1', 'ses_SyncCase7', 'idle', 3, 1797075003000, {'outcome': 'succeeded'})
					c2.execute("UPDATE session_v2 SET time_idle=1797075003000, idle_outcome='succeeded' WHERE id='ses_SyncCase7'")
					c2.commit()
				finally:
					c2.close()
				jsync = completion_mod.sync(proj, platform='opencode', backend=db)
				self.assertEqual(1, len(jsync['turns']))
				self.assertEqual('delivered', jsync['turns'][0]['status'])
		finally:
			SHADOW_TITLE_HOOK[0] = prev_hook
	# @used-by :mod:`unittest`
	def test_07_running_shell_job_mixed_case_steps_unknown_platform_and_scanner_settings(self):
		proj = (self.root / 'proj').resolve()
		self._init_workspace(proj)
		db = self.root / 'oc_f14/opencode.db'
		conn = self._init_db(db)
		try:
			conn.execute('CREATE TABLE job (notification_id TEXT PRIMARY KEY, id TEXT, session_id TEXT, child_session_id TEXT, kind TEXT, status TEXT)')
			self._put_session(conn, 'ses_JobWait1', proj.as_posix(), time_busy=1000, time_idle=2000, outcome='succeeded')
			self._put_msg(conn, 'ju1', 'ses_JobWait1', 'user', 1, 1000, {'text': 'run bg'})
			conn.execute("INSERT INTO job VALUES ('n1', 'sh_1', 'ses_JobWait1', NULL, 'shell', 'running')")
			self._put_session(conn, 'ses_CfgScan1', proj.as_posix(), time_busy=1000)
			self._put_msg(conn, 'cu1', 'ses_CfgScan1', 'user', 1, 1000, {'text': 'hello cfg'})
			conn.commit()
		finally:
			conn.close()
		base = {'native_backend': db.parent.as_posix(), 'native_start_step': 1, 'platform': 'opencode', 'status': 'open'}
		self.assertEqual(LivenessProbe.STATE_RUNNING_LIVE, LivenessProbe.classify_opencode_liveness(base, 'ses_JobWait1'))
		c2 = sqlite3.connect(db)
		try:
			c2.execute("UPDATE job SET status='completed' WHERE id='sh_1'")
			c2.commit()
		finally:
			c2.close()
		self.assertEqual(LivenessProbe.STATE_IDLE_NO_COMPLETED, LivenessProbe.classify_opencode_liveness(base, 'ses_JobWait1'))
		groups = [(1, {'request_ids': ['opencode:ses_AbC123:1'], 'steps': [1]}), (2, {'request_ids': [], 'steps': [2], 'turn': 'oc-ses_AbC123-2'})]
		self.assertEqual({1, 2}, _group_steps_for_cid(proj / '\ua66e', 'ses_AbC123', lambda _j, **_kw: groups))
		tdir = proj / '\ua616/data/turns'
		tdir.mkdir(parents=True, exist_ok=True)
		(tdir / ('e' * 40 + '.json')).write_text(json.dumps({'conversation_id': 'ses_AbC123', 'key': 'e' * 40, 'status': 'open', 'reserved_journal_steps': [3]}), encoding='utf-8')
		self.assertEqual([1, 2, 3], dfh_collect_conversation_journal_steps(tdir, proj / '\ua66e', 'ses_AbC123', iter_groups_fn=lambda _j, **_kw: groups, iter_res_fn=lambda _j: {'e' * 40: {'conversation_id': 'ses_AbC123', 'steps': [3]}}, read_fn=lambda p: json.loads(p.read_text(encoding='utf-8')), same_j_fn=lambda _a, _b: True))
		self.assertEqual(LivenessProbe.STATE_NOT_IDLE, LivenessProbe.classify_platform_liveness({'platform': 'codex', 'status': 'open'}, '11111111-1111-4111-8111-111111111111'))
		fake_cfg = {'platforms': {'opencode': {'adapter': 'opencode', 'enabled': True, 'instances': {'A0.O': {'enabled': True, 'primary': True, 'system_paths': {'data_dir': db.parent.as_posix(), 'db_path': db.as_posix()}}}}}}
		self.assertEqual('ses_CfgScan1', dfh_native_scan(proj, 'ses_CfgScan1', platform='opencode', ops={'settings': lambda: fake_cfg})['conversation_id'])
if '__main__' == __name__:
	unittest.main()
