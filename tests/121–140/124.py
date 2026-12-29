# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
from Df.Harness.Journal.OpenCodeLiveness import OpenCodeLiveness
# 2026-12-29
# "Fix OpenCode DaemonPolicyAdapter for Rune 2.6.7 response contract":
# https://github.com/dmitry-ai/harness/issues/1221
from Df.Harness.Platform.OpenCode.DaemonPolicyAdapter import DaemonPolicyAdapter
from Df.Harness.Platform.OpenCode.TurnScanner import TurnScanner
from Df.Harness.Runtime.SettingsLoader import SettingsLoader as _warm_sl
from agent_tools import issue_first_gate as _warm_ifg
import atexit
import io
import json
import shutil
import sqlite3
import tempfile
import unittest
import urllib.error
# 2026-12-29
# "Extract OpenCode SessionLivenessHelper for single-turn completion":
# https://github.com/dmitry-ai/harness/issues/1220
class T124(unittest.TestCase):
	_MODEL = json.dumps({'id': 'gemini-4-neon', 'providerID': 'google-ai-plan', 'variant': 'xhigh'})
	_TMP = Path(tempfile.mkdtemp(prefix='df_t124_')).resolve()
	_WARM = (_warm_ifg, _warm_sl().run())
	atexit.register(shutil.rmtree, _TMP, True)
	# 2026-12-29
	# "Fix OpenCode DaemonPolicyAdapter for Rune 2.6.7 response contract":
	# https://github.com/dmitry-ai/harness/issues/1221
	# @used-by :meth:`T124.t5()`
	# @used-by :meth:`T124.t6()`
	@staticmethod
	def _fake_opener(replies: list[tuple[int, str]], seen: list[tuple[str, dict]]):
		it = iter(replies)
		# @used-by :meth:`T124._fake_opener()`
		def _open(req, timeout=None):
			seen.append((req.full_url, json.loads(req.data.decode('utf-8'))))
			status, body = next(it)
			if 400 <= status:
				raise urllib.error.HTTPError(req.full_url, status, f'HTTP {status}', {}, io.BytesIO(body.encode('utf-8')))
			return type('_R', (), {'__enter__': lambda s: s, '__exit__': lambda *a: False, 'read': lambda s: body.encode('utf-8'), 'status': status})()
		return type('_Op', (), {'open': staticmethod(_open)})()
	# 2026-12-29
	# "Extract OpenCode SessionLivenessHelper for single-turn completion":
	# https://github.com/dmitry-ai/harness/issues/1220
	# @used-by :meth:`T124.t1()`
	# @used-by :meth:`T124.t2()`
	# @used-by :meth:`T124.t3()`
	# @used-by :meth:`T124.t4()`
	@classmethod
	def _seed_db(cls, name: str, spec: dict) -> tuple[Path, Path]:
		ws = cls._TMP / name
		ws.mkdir(parents=True, exist_ok=True)
		db_p = ws / 'opencode.db'
		with closing(sqlite3.connect(db_p)) as conn:
			conn.executescript('PRAGMA synchronous=OFF; PRAGMA journal_mode=MEMORY; CREATE TABLE session_v2 (id TEXT PRIMARY KEY, parent_id TEXT, directory TEXT, agent TEXT, model TEXT, time_created INTEGER, time_busy INTEGER, time_idle INTEGER, idle_outcome TEXT); CREATE TABLE session_message (id TEXT PRIMARY KEY, session_id TEXT, type TEXT, seq INTEGER, time_created INTEGER, time_updated INTEGER, data TEXT); CREATE TABLE session_part (message_id TEXT, session_id TEXT, ordinal INTEGER, type TEXT, call_id TEXT, time_created INTEGER, time_updated INTEGER, data TEXT); CREATE TABLE job (id TEXT PRIMARY KEY, session_id TEXT, status TEXT);')
			for row in spec.get('sessions', ()):
				conn.execute('INSERT INTO session_v2 VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)', (row[0], row[1], str(ws), row[2], row[3], row[4], row[5], row[6], row[7]))
			for row in spec.get('messages', ()):
				conn.execute('INSERT INTO session_message VALUES (?, ?, ?, ?, ?, ?, ?)', (row[0], row[1], row[2], row[3], row[4], row[5], json.dumps(row[6])))
			for row in spec.get('parts', ()):
				conn.execute('INSERT INTO session_part VALUES (?, ?, ?, ?, ?, ?, ?, ?)', (row[0], row[1], row[2], row[3], row[4], row[5], row[6], json.dumps(row[7])))
			for row in spec.get('jobs', ()):
				conn.execute('INSERT INTO job VALUES (?, ?, ?)', row)
			conn.commit()
		return (ws, db_p)
	# 2026-12-29
	# "Extract OpenCode SessionLivenessHelper for single-turn completion":
	# https://github.com/dmitry-ai/harness/issues/1220
	# @used-by :meth:`T124.t1()`
	# @used-by :meth:`T124.t2()`
	# @used-by :meth:`T124.t3()`
	# @used-by :meth:`T124.t4()`
	@classmethod
	def _turn_spec(cls, sid: str, *, busy: int | None=1000, idle: int | None=2000, outcome: str | None='succeeded') -> dict:
		return {
			'messages': [('m1', sid, 'user', 1, 1000, 1000, {'text': 'go'}), ('m2', sid, 'assistant', 2, 1100, 1900, {'finish': 'stop', 'time': {'completed': 1900, 'created': 1100}})],
			'parts': [('m2', sid, 0, 'text', None, 1100, 1900, {'text': 'Done reply'})],
			'sessions': [(sid, None, 'build', cls._MODEL, 1000, busy, idle, outcome)],
		}
	# 2026-12-29
	# "Extract OpenCode SessionLivenessHelper for single-turn completion":
	# https://github.com/dmitry-ai/harness/issues/1220
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		for tag, out_val in (('ok', 'succeeded'), ('empty', '')):
			sid = f'ses_wt5a_{tag}'
			ws, db_p = self._seed_db(f't1_{tag}', self._turn_spec(sid, outcome=out_val))
			self.assertEqual('idle_has_completed_turns', OpenCodeLiveness.classify({'native_backend': str(db_p)}, sid, 1))
			res = TurnScanner(ws, sid, backend=db_p).scan()
			turn = res['turns'][0]
			self.assertEqual((True, False, 2, None), (turn['completed'], turn['aborted'], turn['completion_step'], res['active_turn_id']))
	# 2026-12-29
	# "Extract OpenCode SessionLivenessHelper for single-turn completion":
	# https://github.com/dmitry-ai/harness/issues/1220
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		for tag in ('failed', 'interrupted'):
			sid = f'ses_wt5a_{tag}'
			ws, db_p = self._seed_db(f't2_{tag}', self._turn_spec(sid, outcome=tag))
			self.assertEqual('idle_no_completed_turns', OpenCodeLiveness.classify({'native_backend': str(db_p)}, sid, 1))
			t_fail = TurnScanner(ws, sid, backend=db_p).scan()['turns'][0]
			self.assertEqual((False, True, 2), (t_fail['completed'], t_fail['aborted'], t_fail['completion_step']))
		ws_e, db_e = self._seed_db('t2_no_resp', {'messages': [('m1', 'ses_wt5a_nr', 'user', 1, 1000, 1000, {'text': 'go'})], 'sessions': [('ses_wt5a_nr', None, 'build', self._MODEL, 1000, 1000, 2000, '')]})
		self.assertEqual('idle_no_completed_turns', OpenCodeLiveness.classify({'native_backend': str(db_e)}, 'ses_wt5a_nr', 1))
		self.assertFalse(TurnScanner(ws_e, 'ses_wt5a_nr', backend=db_e).scan()['turns'][0]['completed'])
		ws_n, db_n = self._seed_db('t2_no_idle', self._turn_spec('ses_wt5a_ni', busy=None, idle=None, outcome=None))
		self.assertEqual('not_idle', OpenCodeLiveness.classify({'native_backend': str(db_n)}, 'ses_wt5a_ni', 1))
		self.assertFalse(TurnScanner(ws_n, 'ses_wt5a_ni', backend=db_n).scan()['turns'][0]['completed'])
	# 2026-12-29
	# "Extract OpenCode SessionLivenessHelper for single-turn completion":
	# https://github.com/dmitry-ai/harness/issues/1220
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		sp_c = self._turn_spec('ses_wt5a_p')
		sp_c['sessions'].append(('ses_wt5a_c', 'ses_wt5a_p', 'arch-auditor', self._MODEL, 1200, 1200, None, None))
		ws_c, db_c = self._seed_db('t3_child', sp_c)
		self.assertEqual('running_live', OpenCodeLiveness.classify({'native_backend': str(db_c)}, 'ses_wt5a_p', 1))
		self.assertFalse(TurnScanner(ws_c, 'ses_wt5a_p', backend=db_c).scan()['turns'][0]['completed'])
		ws_j, db_j = self._seed_db('t3_job', {**self._turn_spec('ses_wt5a_j'), 'jobs': [('j1', 'ses_wt5a_j', 'running')]})
		self.assertEqual('running_live', OpenCodeLiveness.classify({'native_backend': str(db_j)}, 'ses_wt5a_j', 1))
		self.assertFalse(TurnScanner(ws_j, 'ses_wt5a_j', backend=db_j).scan()['turns'][0]['completed'])
		sp_b = self._turn_spec('ses_wt5a_b')
		sp_b['parts'].insert(0, ('m2', 'ses_wt5a_b', 0, 'tool', 'c1', 1100, 1200, {'name': 'shell', 'state': {'input': {'command': 'sleep 1'}, 'metadata': {'shellID': 'sh1'}, 'status': 'completed'}}))
		ws_b, db_b = self._seed_db('t3_bg', sp_b)
		self.assertFalse(TurnScanner(ws_b, 'ses_wt5a_b', backend=db_b).scan()['turns'][0]['completed'])
	# 2026-12-29
	# "Extract OpenCode SessionLivenessHelper for single-turn completion":
	# https://github.com/dmitry-ai/harness/issues/1220
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		ws_u, db_u = self._seed_db('t4_unk', self._turn_spec('ses_wt5a_unk', outcome='cancelled'))
		self.assertEqual('idle_no_completed_turns', OpenCodeLiveness.classify({'native_backend': str(db_u)}, 'ses_wt5a_unk', 1))
		t_u = TurnScanner(ws_u, 'ses_wt5a_unk', backend=db_u).scan()['turns'][0]
		self.assertEqual((False, True), (t_u['completed'], t_u['aborted']))
		sp_bg = self._turn_spec('ses_wt5a_bg2')
		sp_bg['parts'].insert(0, ('m2', 'ses_wt5a_bg2', 0, 'tool', 'c1', 1100, 1200, {'name': 'shell', 'state': {'input': {'command': 'sleep 1'}, 'metadata': {'shellID': 'sh2'}, 'status': 'completed'}}))
		ws_bg, db_bg = self._seed_db('t4_bg_open', sp_bg)
		self.assertEqual('running_live', OpenCodeLiveness.classify({'native_backend': str(db_bg)}, 'ses_wt5a_bg2', 1))
		sp_bg['messages'].append(('m3', 'ses_wt5a_bg2', 'synthetic', 3, 1500, 1500, {'metadata': {'shellID': 'sh2', 'source': 'shell'}, 'text': 'done'}))
		ws_bg2, db_bg2 = self._seed_db('t4_bg_done', sp_bg)
		self.assertEqual('idle_has_completed_turns', OpenCodeLiveness.classify({'native_backend': str(db_bg2)}, 'ses_wt5a_bg2', 1))
		self.assertTrue(TurnScanner(ws_bg2, 'ses_wt5a_bg2', backend=db_bg2).scan()['turns'][0]['completed'])
		sp_err = self._turn_spec('ses_wt5a_err')
		sp_err['messages'][1] = ('m2', 'ses_wt5a_err', 'assistant', 2, 1100, 1900, {'error': {'message': 'boom'}, 'finish': 'stop'})
		ws_e, db_e = self._seed_db('t4_err', sp_err)
		self.assertEqual('idle_no_completed_turns', OpenCodeLiveness.classify({'native_backend': str(db_e)}, 'ses_wt5a_err', 1))
		self.assertFalse(TurnScanner(ws_e, 'ses_wt5a_err', backend=db_e).scan()['turns'][0]['completed'])
	# 2026-12-29
	# "Fix OpenCode DaemonPolicyAdapter for Rune 2.6.7 response contract":
	# https://github.com/dmitry-ai/harness/issues/1221
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		seen: list[tuple[str, dict]] = []
		rune_body = json.dumps({'data': {'model': {'id': 'gemini-helium', 'providerID': 'google-ai-plan'}, 'text': '{"ok":true}'}})
		legacy_body = json.dumps({'text': 'legacy-ok'})
		svc = {'password': 'pw', 'url': 'http://127.0.0.1:28907'}
		with patch('urllib.request.build_opener', return_value=self._fake_opener([(200, rune_body), (200, legacy_body)], seen)):
			r1 = DaemonPolicyAdapter(service=svc).extract('hi')
			r2 = DaemonPolicyAdapter(service=svc).extract('hi2')
		self.assertEqual(('{"ok":true}', 'google-ai-plan/gemini-helium', 'legacy-ok'), (r1['raw_text'], r1['model'], r2['raw_text']))
		self.assertEqual([{'prompt': 'hi'}, {'prompt': 'hi2'}], [b for _, b in seen])
		svc_f = self._TMP / 't5_svc.json'
		svc_f.write_text(json.dumps(svc), encoding='utf-8')
		cids: list[str | None] = []
		with patch('Df.Harness.lib.oc_db.dfh_oc_paths', side_effect=lambda *a, **k: (cids.append(k.get('conversation_id')), {'service_json': str(svc_f)})[1]), patch('urllib.request.build_opener', return_value=self._fake_opener([(200, rune_body), (200, rune_body)], [])):
			DaemonPolicyAdapter(conversation_id='ses_cid1').extract('p1')
			DaemonPolicyAdapter(_ops={'conversation_id': 'ses_cid2'}).extract('p2')
		self.assertEqual(['ses_cid1', 'ses_cid2'], cids)
	# 2026-12-29
	# "Fix OpenCode DaemonPolicyAdapter for Rune 2.6.7 response contract":
	# https://github.com/dmitry-ai/harness/issues/1221
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		seen: list[tuple[str, dict]] = []
		svc = {'password': 'pw', 'url': 'http://127.0.0.1:28907'}
		ok_body = json.dumps({'data': {'text': 'fallback-ok'}})
		with patch('urllib.request.build_opener', return_value=self._fake_opener([(404, ''), (404, ''), (200, ok_body)], seen)):
			res = DaemonPolicyAdapter(service=svc, model={'id': 'bad-m', 'providerID': 'google-ai-plan'}).extract('hi')
		self.assertEqual('fallback-ok', res['raw_text'])
		self.assertEqual([('http://127.0.0.1:28907/api/experimental/generate/text', {'model': {'id': 'bad-m', 'providerID': 'google-ai-plan'}, 'prompt': 'hi'}), ('http://127.0.0.1:28907/api/experimental/generate/text', {'prompt': 'hi'}), ('http://127.0.0.1:28907/api/experimental/generate', {'prompt': 'hi'})], seen)
		with self.assertRaises(ValueError):
			DaemonPolicyAdapter(service={'url': 'http://example.com:28907'}).extract('hi')
		seen500: list[tuple[str, dict]] = []
		with patch('urllib.request.build_opener', return_value=self._fake_opener([(500, 'err')], seen500)), self.assertRaises(RuntimeError):
			DaemonPolicyAdapter(service=svc).extract('hi')
		self.assertEqual(1, len(seen500))
if '__main__' == __name__:
	unittest.main()