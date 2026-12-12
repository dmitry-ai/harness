# 2026-12-12 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from pathlib import Path
from unittest import mock
import json
import sqlite3
import unittest
from test_agent_tools import TemporaryCase
from Df.Harness.Issue.SessionDetector import SessionDetector
from Df.Harness.Issue.TurnScopeResolver import TurnScopeResolver
from Df.Harness.Meta.Blocks import Blocks
from Df.Harness.Meta.Builders import Builders
from Df.Harness.Meta.MetricsSummarizer import MetricsSummarizer
from Df.Harness.Meta.TimestampFormatter import TimestampFormatter
# 2026-12-12 "Integrate OpenCode into Harness metadata and agent context resolution": https://github.com/dmitry-ai/harness/issues/691
class OpenCodeMetadataAndArchTests(TemporaryCase):
	# @used-by :meth:`OpenCodeMetadataAndArchTests._seed_multihop_db()`
	# @used-by :meth:`OpenCodeMetadataAndArchTests.test_06_r2_cross_instance_and_empty_platform_resolution()`
	# @used-by :meth:`OpenCodeMetadataAndArchTests.test_08_r3_explicit_instance_scoping_and_none_hint()`
	@staticmethod
	def _init_db(db_path: Path) -> sqlite3.Connection:
		db_path.parent.mkdir(parents=True, exist_ok=True)
		conn = sqlite3.connect(db_path)
		conn.execute('CREATE TABLE session_v2 (id TEXT PRIMARY KEY, project_id TEXT, parent_id TEXT, directory TEXT, title TEXT, version TEXT, agent TEXT, model TEXT, tokens_input INTEGER DEFAULT 0, tokens_output INTEGER DEFAULT 0, tokens_reasoning INTEGER DEFAULT 0, tokens_cache_read INTEGER DEFAULT 0, tokens_cache_write INTEGER DEFAULT 0, time_created INTEGER, time_updated INTEGER, time_busy INTEGER, time_idle INTEGER, idle_outcome TEXT)')
		conn.execute('CREATE TABLE session_message (id TEXT PRIMARY KEY, session_id TEXT, type TEXT, seq INTEGER, time_created INTEGER, time_updated INTEGER, data TEXT)')
		conn.execute('CREATE TABLE session_part (message_id TEXT, session_id TEXT, ordinal INTEGER, type TEXT, call_id TEXT, time_created INTEGER, time_updated INTEGER, data TEXT, PRIMARY KEY (message_id, ordinal))')
		return conn
	# @used-by :meth:`OpenCodeMetadataAndArchTests._seed_multihop_db()`
	@staticmethod
	def _put_msg(conn: sqlite3.Connection, mid: str, sid: str, mtype: str, seq: int, tc: int, data: dict, tu: int | None=None) -> None:
		conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', (mid, sid, mtype, seq, tc, tu or tc, json.dumps(data, ensure_ascii=False)))
	# @used-by :meth:`OpenCodeMetadataAndArchTests._seed_multihop_db()`
	@staticmethod
	def _put_part(conn: sqlite3.Connection, mid: str, sid: str, ordinal: int, ptype: str, data: dict, call_id: str | None=None, tc: int=1797075000000) -> None:
		conn.execute('INSERT INTO session_part VALUES (?,?,?,?,?,?,?,?)', (mid, sid, ordinal, ptype, call_id, tc, tc, json.dumps(data, ensure_ascii=False)))
	# @used-by :meth:`OpenCodeMetadataAndArchTests._seed_multihop_db()`
	# @used-by :meth:`OpenCodeMetadataAndArchTests.test_06_r2_cross_instance_and_empty_platform_resolution()`
	# @used-by :meth:`OpenCodeMetadataAndArchTests.test_08_r3_explicit_instance_scoping_and_none_hint()`
	@staticmethod
	def _put_session(conn: sqlite3.Connection, sid: str, directory: str, *, parent_id: str | None=None, title: str='42, 43', agent: str='build', model: dict | None=None, tc: int=1797075000000, tu: int=1797075100000) -> None:
		mod_s = json.dumps(model or {'id': 'gemini-4-neon', 'providerID': 'google-ai-plan', 'variant': 'high'})
		conn.execute('INSERT INTO session_v2 VALUES (?,?,?,?,?,?,?,?,0,0,0,0,0,?,?,?,?,?)', (sid, 'proj1', parent_id, directory, title, '2.5.1', agent, mod_s, tc, tu, None, tu, 'succeeded'))
	# @used-by :meth:`OpenCodeMetadataAndArchTests.test_02_builders_detect_env_github_issue_and_blocks_env_with_conversation()`
	# @used-by :meth:`OpenCodeMetadataAndArchTests.test_03_builders_build_journal_enriches_opencode_metadata()`
	# @used-by :meth:`OpenCodeMetadataAndArchTests.test_04_metrics_summarizer_opencode_sqlite_mixed_rejection_and_instance_scoping()`
	# @used-by :meth:`OpenCodeMetadataAndArchTests.test_05_turn_scope_resolver_opencode_multihop_case_insensitive_and_cycle_safe()`
	# @used-by :meth:`OpenCodeMetadataAndArchTests.test_06_r2_cross_instance_and_empty_platform_resolution()`
	# @used-by :meth:`OpenCodeMetadataAndArchTests.test_07_r2_slice_timestamps_effort_single_conn_and_sqlite_guard()`
	# @used-by :meth:`OpenCodeMetadataAndArchTests.test_08_r3_explicit_instance_scoping_and_none_hint()`
	def _seed_multihop_db(self, db: Path, proj: Path) -> None:
		prim_model = {'id': 'gemini-4-neon', 'providerID': 'google-ai-plan', 'variant': 'xhigh'}
		leaf_model = {'id': 'gemini-4-neon', 'providerID': 'google-ai-plan', 'variant': 'high'}
		conn = self._init_db(db)
		try:
			self._put_session(conn, 'ses_Prim001', proj.as_posix(), title='42, 43', model=prim_model)
			self._put_msg(conn, 'u1', 'ses_Prim001', 'user', 1, 1797075001000, {'text': 'First request'})
			self._put_msg(conn, 'a1', 'ses_Prim001', 'assistant', 2, 1797075002000, {'agent': 'build', 'finish': 'stop', 'model': prim_model, 'tokens': {'cache': {'read': 10}, 'input': 100, 'output': 25}}, tu=1797075005000)
			self._put_msg(conn, 'u2', 'ses_Prim001', 'user', 3, 1797075010000, {'text': 'Second request'})
			self._put_msg(conn, 'a2', 'ses_Prim001', 'assistant', 4, 1797075011000, {'agent': 'build', 'finish': 'stop', 'model': prim_model, 'tokens': {'cache': {'read': 20}, 'input': 200, 'output': 50}}, tu=1797075016000)
			self._put_part(conn, 'a2', 'ses_Prim001', 0, 'tool', {'id': 'c1', 'name': 'shell', 'state': {'status': 'completed'}}, call_id='c1')
			self._put_session(conn, 'ses_Mid002', proj.as_posix(), parent_id='ses_Prim001', title='Mid child', model=prim_model)
			self._put_session(conn, 'ses_Leaf003', proj.as_posix(), parent_id='ses_Mid002', title='Leaf child', model=leaf_model)
			self._put_msg(conn, 'la1', 'ses_Leaf003', 'assistant', 1, 1797075012000, {'agent': 'arch-auditor', 'finish': 'stop', 'model': leaf_model, 'tokens': {'cache': {'read': 5}, 'input': 40, 'output': 15}})
			self._put_part(conn, 'la1', 'ses_Leaf003', 0, 'tool', {'id': 'c2', 'name': 'read', 'state': {'status': 'completed'}}, call_id='c2')
			self._put_session(conn, 'ses_Cyc1', proj.as_posix(), parent_id='ses_Cyc2', title='Cycle 1')
			self._put_session(conn, 'ses_Cyc2', proj.as_posix(), parent_id='ses_Cyc1', title='Cycle 2')
			conn.commit()
		finally:
			conn.close()
	# @used-by :mod:`unittest`
	def test_01_timestamp_formatter_system_display_and_conversation_id(self):
		self.assertEqual(TimestampFormatter.system_display_name('opencode'), 'OpenCode')
		self.assertTrue(TimestampFormatter.is_conversation_id('ses_Prim001_AbC'))
		self.assertTrue(TimestampFormatter.is_conversation_id('12345678-1234-1234-1234-1234567890ab'))
		self.assertFalse(TimestampFormatter.is_conversation_id('not-a-session-id'))
	# @used-by :mod:`unittest`
	def test_02_builders_detect_env_github_issue_and_blocks_env_with_conversation(self):
		proj = (self.root / 'proj').resolve()
		proj.mkdir()
		(proj / '\ua616/data/turns').mkdir(parents=True)
		(proj / '\ua616/project.json').write_text(json.dumps({'name': 'DemoOC'}), encoding='utf-8')
		oc_root = self.root / 'OpenCode-A6'
		db = oc_root / 'data/opencode/opencode.db'
		self._seed_multihop_db(db, proj)
		(proj / '\ua616/data/turns/tk-oc-1.json').write_text(json.dumps({'conversation_id': 'ses_Prim001', 'key': 'tk-oc-1', 'native_start_step': 3, 'native_turn_id': 'oc-ses_Prim001-3', 'platform': 'opencode', 'reserved_journal_steps': [42, 43], 'status': 'open'}), encoding='utf-8')
		env = {'OPENCODE_ACCOUNT': 'A6', 'OPENCODE_DESKTOP_TEST_ROOT': str(oc_root), 'OPENCODE_INSTANCE': 'A6.O', 'OPENCODE_SESSION_ID': 'ses_Leaf003'}
		self.assertEqual(Builders.detect_env_platform(env), ('opencode', 'ses_Leaf003', None))
		self.assertEqual(SessionDetector(env=env).detect(), ('opencode', 'ses_leaf003'))
		meta = Builders(proj, env=env, now='2026-12-12T17:00:00+03:00').build_github_issue(issue_url='https://github.com/dmitry-ai/harness/issues/691')
		self.assertEqual(meta['Agent']['System'], 'OpenCode')
		self.assertEqual(meta['Agent']['Instance'], 'A6.O')
		self.assertEqual(meta['Agent']['Model'], 'google-ai-plan/gemini-4-neon')
		self.assertEqual(meta['Agent']['Effort'], 'high')
		self.assertEqual(meta['Journal']['Conversation'], '42, 43')
		self.assertEqual(meta['Journal']['Step'], [42, 43])
		self.assertEqual(meta['Trace']['Conversation ID'], 'ses_Prim001')
		self.assertEqual(meta['Trace']['Subagent ID'], 'ses_Leaf003')
		self.assertEqual(meta['Trace']['Turn']['Number'], 2)
		self.assertTrue(meta['Trace']['Transcript'].endswith('opencode.db'))
		bound_env = Blocks.env_with_conversation({'ANTIGRAVITY_CONVERSATION_ID': '11111111-1111-1111-1111-111111111111', 'CODEX_THREAD_ID': '22222222-2222-2222-2222-222222222222'}, 'ses_Prim001', proj)
		self.assertEqual(bound_env['OPENCODE_SESSION_ID'], 'ses_Prim001')
		self.assertNotIn('ANTIGRAVITY_CONVERSATION_ID', bound_env)
		self.assertNotIn('CODEX_THREAD_ID', bound_env)
		with self.assertRaises(ValueError):
			Blocks.env_with_conversation({}, 'bad-id', proj)
	# @used-by :mod:`unittest`
	def test_03_builders_build_journal_enriches_opencode_metadata(self):
		proj = (self.root / 'proj_j').resolve()
		jdir = proj / '\ua66e'
		(proj / '\ua616/data/turns').mkdir(parents=True)
		jdir.mkdir(parents=True)
		oc_root = self.root / 'OpenCode-A0'
		db = oc_root / 'data/opencode/opencode.db'
		self._seed_multihop_db(db, proj)
		native = {'conversation_id': 'ses_Prim001', 'instance': 'A0.O', 'native_backend': str(db.parent), 'platform': 'opencode', 'source_file': str(db)}
		turn = {'final_step': 4, 'start_step': 3, 'turn_id': 'oc-ses_Prim001-3'}
		meta = Builders.build_journal(proj, native, turn, journal_dir=jdir, steps=[43], turn_key='tk-j1', conversation_steps=[42, 43])
		self.assertEqual(meta['Agent']['System'], 'OpenCode')
		self.assertEqual(meta['Agent']['Instance'], 'A0.O')
		self.assertEqual(meta['Agent']['Model'], 'google-ai-plan/gemini-4-neon')
		self.assertEqual(meta['Agent']['Effort'], 'xhigh')
		self.assertEqual(meta['Journal']['Conversation'], '42, 43')
		self.assertEqual(meta['Trace']['Conversation ID'], 'ses_Prim001')
		self.assertEqual(meta['Trace']['Turn']['Number'], 2)
		self.assertIn('Request', meta['Time'])
		self.assertIn('Duration', meta['Time'])
	# @used-by :mod:`unittest`
	def test_04_metrics_summarizer_opencode_sqlite_mixed_rejection_and_instance_scoping(self):
		proj = (self.root / 'proj_m').resolve()
		proj.mkdir()
		db = self.root / 'OpenCode-A6/data/opencode/opencode.db'
		self._seed_multihop_db(db, proj)
		full = MetricsSummarizer([db]).summarize()
		self.assertEqual(full['surface'], 'opencode-ui')
		self.assertEqual(full['tokens']['input_tokens']['complete_total'], 340)
		self.assertEqual(full['tokens']['output_tokens']['complete_total'], 90)
		self.assertEqual(full['tokens']['cache_read_tokens']['complete_total'], 35)
		self.assertEqual(full['tools']['shell'], 1)
		self.assertEqual(full['tools']['read'], 1)
		codex_log = self.root / 'rollout.jsonl'
		codex_log.write_text(json.dumps({'payload': {'id': '11111111-1111-1111-1111-111111111111'}, 'type': 'session_meta'}) + '\n', encoding='utf-8')
		with self.assertRaises(ValueError):
			MetricsSummarizer([db, codex_log]).summarize()
		match = {'backend_dir': str(db.parent), 'enabled': True, 'id': 'A6.O', 'platform': 'opencode', 'system_paths': {'data_dir': str(db.parent), 'db_path': str(db)}, 'trace_file': str(db)}
		with mock.patch('agent_tools.runtime.find_conversation_instance', return_value=[match]):
			scoped = MetricsSummarizer.summarize_instance('ses_Prim001')
		self.assertEqual(scoped['surface'], 'opencode-ui')
		self.assertEqual(scoped['tokens']['input_tokens']['complete_total'], 300)
		self.assertEqual(scoped['tokens']['output_tokens']['complete_total'], 75)
		self.assertEqual(scoped['tools'], {'shell': 1})
		self.assertEqual(scoped['instance']['id'], 'A6.O')
	# @used-by :mod:`unittest`
	def test_05_turn_scope_resolver_opencode_multihop_case_insensitive_and_cycle_safe(self):
		proj = (self.root / 'proj_s').resolve()
		proj.mkdir()
		oc_root = self.root / 'OpenCode-A6'
		db = oc_root / 'data/opencode/opencode.db'
		self._seed_multihop_db(db, proj)
		env = {'OPENCODE_DESKTOP_TEST_ROOT': str(oc_root), 'OPENCODE_INSTANCE': 'A6.O'}
		self.assertEqual(TurnScopeResolver.resolve_primary_cid('opencode', 'ses_Leaf003', env=env), 'ses_Prim001')
		self.assertEqual(TurnScopeResolver.resolve_primary_cid('opencode', 'ses_leaf003', env=env), 'ses_Prim001')
		cyc_res = TurnScopeResolver.resolve_primary_cid('opencode', 'ses_Cyc1', env=env)
		self.assertIn(cyc_res, ('ses_Cyc1', 'ses_Cyc2'))
		open_file = proj / 'tk-prim.json'
		targets, rec_cid, plat = TurnScopeResolver([(open_file, 'opencode', 'ses_Prim001')], 'opencode', 'ses_Leaf003', env=env).select()
		self.assertEqual(targets, [open_file])
		self.assertEqual(rec_cid, 'ses_Prim001')
		self.assertEqual(plat, 'opencode')
	# @used-by :mod:`unittest`
	def test_06_r2_cross_instance_and_empty_platform_resolution(self):
		from Df.Harness.Meta.OpenCodeContextReader import OpenCodeContextReader
		from Df.Harness.lib import oc_db
		proj = (self.root / 'proj_r2').resolve()
		proj.mkdir()
		a0_db = self.root / 'OpenCode-A0/data/opencode/opencode.db'
		a6_db = self.root / 'OpenCode-A6/data/opencode/opencode.db'
		self._seed_multihop_db(a0_db, proj)
		conn6 = self._init_db(a6_db)
		try:
			self._put_session(conn6, 'ses_Other6', proj.as_posix(), title='A6 session')
			conn6.commit()
		finally:
			conn6.close()
		caller_env = {'OPENCODE_ACCOUNT': 'A6', 'OPENCODE_DESKTOP_TEST_ROOT': str(self.root / 'OpenCode-A6'), 'OPENCODE_INSTANCE': 'A6.O', 'OPENCODE_SESSION_ID': 'ses_Other6', 'XDG_DATA_HOME': str(self.root / 'OpenCode-A6/data')}
		rebound = Blocks.env_with_conversation(caller_env, 'ses_Prim001', proj)
		self.assertEqual(rebound['OPENCODE_SESSION_ID'], 'ses_Prim001')
		for key in ('OPENCODE_ACCOUNT', 'OPENCODE_DESKTOP_TEST_ROOT', 'OPENCODE_INSTANCE', 'XDG_DATA_HOME'):
			self.assertNotIn(key, rebound)
		fake_cfg = {'platforms': {'opencode': {'adapter': 'opencode', 'instances': {'A0.O': {'enabled': True, 'primary': True, 'system_paths': {'data_dir': str(a0_db.parent), 'db_path': str(a0_db)}}, 'A6.O': {'enabled': True, 'system_paths': {'data_dir': str(a6_db.parent), 'db_path': str(a6_db)}}}}}}
		with mock.patch.object(oc_db, 'SettingsLoader', return_value=mock.Mock(run=mock.Mock(return_value=fake_cfg))):
			ctx = OpenCodeContextReader.collect_issue_ctx(rebound, 'ses_leaf003')
			self.assertEqual(ctx['instance_id'], 'A0.O')
			self.assertEqual(ctx['primary_cid'], 'ses_Prim001')
			self.assertEqual(ctx['subagent_cid'], 'ses_Leaf003')
			self.assertEqual(TurnScopeResolver.resolve_primary_cid('', 'ses_leaf003', env={}), 'ses_Prim001')
			t_open = proj / 'tk-p.json'
			self.assertEqual(TurnScopeResolver([(t_open, 'opencode', 'ses_Prim001')], '', 'ses_leaf003', env={}).select()[:2], ([t_open], 'ses_Prim001'))
			with mock.patch('agent_tools.runtime.find_conversation_instance', return_value=[]), mock.patch('agent_tools.runtime.instance_entry', return_value={'enabled': True, 'id': 'A0.O', 'platform': 'opencode', 'system_paths': {'data_dir': str(a0_db.parent), 'db_path': str(a0_db)}}):
				ci_sum = MetricsSummarizer.summarize_instance('ses_prim001')
			self.assertEqual(ci_sum['tokens']['input_tokens']['complete_total'], 300)
			self.assertEqual(ci_sum['instance']['id'], 'A0.O')
	# @used-by :mod:`unittest`
	def test_07_r2_slice_timestamps_effort_single_conn_and_sqlite_guard(self):
		from Df.Harness.Meta import OpenCodeContextReader as reader_mod
		from Df.Harness.Meta.OpenCodeContextReader import OpenCodeContextReader
		proj = (self.root / 'proj_r2b').resolve()
		proj.mkdir()
		a0_db = self.root / 'OpenCode-A0b/data/opencode/opencode.db'
		self._seed_multihop_db(a0_db, proj)
		info_none = OpenCodeContextReader.extract_info(a0_db, 'ses_Prim001')
		self.assertEqual(info_none['turn_index'], 2)
		self.assertEqual(info_none['request_timestamp'], '2026-12-12T11:30:10.000Z')
		self.assertIsNone(OpenCodeContextReader.extract_info(a0_db, 'ses_Prim001', start_step=999999)['turn_index'])
		sub_ctx = {'effort': None, 'model': 'openai/gpt-4o-mini', 'primary_cid': 'ses_Prim001', 'transcript_path': a0_db, 'turn_index': None}
		OpenCodeContextReader.refine_issue_ctx(sub_ctx, 3)
		self.assertEqual(sub_ctx['turn_index'], 2)
		self.assertIsNone(sub_ctx['effort'])
		opens = 0
		orig_open = reader_mod.dfh_open_readonly_sqlite
		# @used-by :meth:`OpenCodeMetadataAndArchTests.test_07_r2_slice_timestamps_effort_single_conn_and_sqlite_guard()`
		def _counting_open(*a, **k):
			nonlocal opens
			opens += 1
			return orig_open(*a, **k)
		with mock.patch.object(reader_mod, 'dfh_open_readonly_sqlite', side_effect=_counting_open):
			ctx = OpenCodeContextReader.collect_issue_ctx({'OPENCODE_DB_PATH': str(a0_db)}, 'ses_Leaf003')
		self.assertEqual(ctx['primary_cid'], 'ses_Prim001')
		self.assertEqual(opens, 1)
		non_oc = self.root / 'other.sqlite'
		c_other = sqlite3.connect(non_oc)
		c_other.execute('CREATE TABLE threads (id TEXT)')
		c_other.commit()
		c_other.close()
		with self.assertRaises(ValueError):
			MetricsSummarizer([non_oc]).summarize()
		with mock.patch('agent_tools.runtime.instance_entry', return_value={'enabled': True, 'id': 'A6.O', 'platform': 'opencode', 'system_paths': {'data_dir': str(a0_db.parent), 'db_path': str(a0_db), 'home': str(self.root / 'OpenCode-A6/home')}}):
			self.assertEqual(MetricsSummarizer.resolve_target(None, None, 'A6.O')[1], str(a0_db.parent))
	# @used-by :mod:`unittest`
	def test_08_r3_explicit_instance_scoping_and_none_hint(self):
		from Df.Harness.lib.oc_db import dfh_oc_resolve_session_db
		proj = (self.root / 'proj_r3').resolve()
		proj.mkdir()
		a0_db = self.root / 'OpenCode-A0c/data/opencode/opencode.db'
		self._seed_multihop_db(a0_db, proj)
		self.assertIsNone(dfh_oc_resolve_session_db('ses_Prim001', backend=a0_db, instance=None, env=None, settings_fn=lambda: {})[1])
		other_db = self.root / 'OpenCode-Other/data/opencode/opencode.db'
		c_o = self._init_db(other_db)
		try:
			self._put_session(c_o, 'ses_OnlyOther', proj.as_posix())
			c_o.commit()
		finally:
			c_o.close()
		with mock.patch('agent_tools.runtime.find_conversation_instance', return_value=[]), mock.patch('agent_tools.runtime.instance_entry', return_value={'enabled': True, 'id': 'A6.O', 'platform': 'opencode', 'system_paths': {'data_dir': str(other_db.parent), 'db_path': str(other_db)}}):
			with self.assertRaises(ValueError):
				MetricsSummarizer.summarize_instance('ses_prim001', instance='A6.O')
if '__main__' == __name__:
	unittest.main()
