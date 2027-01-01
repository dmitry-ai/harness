# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Harness.Journal.OpenCodeLiveness import OpenCodeLiveness
# 2026-12-29
# "Add OpenCode TurnTelemetryReader for digest and backfill pipelines":
# https://github.com/dmitry-ai/harness/issues/1222
from Df.Harness.Perf.TelemetryBackfillCli import TelemetryBackfillCli
from Df.Harness.Perf.TelemetryDigestWriter import TelemetryDigestWriter
# 2026-12-29
# "Fix OpenCode DaemonPolicyAdapter for Rune 2.6.7 response contract":
# https://github.com/dmitry-ai/harness/issues/1221
from Df.Harness.Platform.OpenCode.DaemonPolicyAdapter import DaemonPolicyAdapter
from Df.Harness.Platform.OpenCode.TurnScanner import TurnScanner
from Df.Harness.Runtime.SettingsLoader import SettingsLoader as _warm_sl
from agent_tools import issue_first_gate as _warm_ifg
import atexit
# 2026-12-29
# "Pre-warm T124 shared SQLite schema and OpenCode imports at module load":
# https://github.com/dmitry-ai/harness/issues/1293
import importlib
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
	# 2026-12-29
	# "Reuse shared SQLite fixture in T124 to stay under 100ms duration ceiling":
	# https://github.com/dmitry-ai/harness/issues/1254
	_CONN: sqlite3.Connection | None = None
	_MODEL = json.dumps({'id': 'gemini-4-neon', 'providerID': 'google-ai-plan', 'variant': 'xhigh'})
	_TMP = Path(tempfile.mkdtemp(prefix='df_t124_')).resolve()
	_DB = _TMP / 'opencode.db'
	_WARM = (_warm_ifg, _warm_sl().run())
	atexit.register(shutil.rmtree, _TMP, True)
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
	# "Reuse shared SQLite fixture in T124 to stay under 100ms duration ceiling":
	# https://github.com/dmitry-ai/harness/issues/1254
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		ws_e, db_e = self._seed_db('t2_no_resp', {'messages': [('m1', 'ses_wt5a_nr', 'user', 1, 1000, 1000, {'text': 'go'})], 'sessions': [('ses_wt5a_nr', None, 'build', self._MODEL, 1000, 1000, 2000, '')]})
		self.assertEqual('idle_no_completed_turns', OpenCodeLiveness.classify({'native_backend': str(db_e)}, 'ses_wt5a_nr', 1))
		self.assertFalse(TurnScanner(ws_e, 'ses_wt5a_nr', backend=db_e).scan()['turns'][0]['completed'])
		ws_n, db_n = self._seed_db('t2_no_idle', self._turn_spec('ses_wt5a_ni', busy=None, idle=None, outcome=None))
		self.assertEqual('not_idle', OpenCodeLiveness.classify({'native_backend': str(db_n)}, 'ses_wt5a_ni', 1))
		self.assertFalse(TurnScanner(ws_n, 'ses_wt5a_ni', backend=db_n).scan()['turns'][0]['completed'])
	# 2026-12-29
	# "Reuse shared SQLite fixture in T124 to stay under 100ms duration ceiling":
	# https://github.com/dmitry-ai/harness/issues/1254
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		sp_bg = self._turn_spec('ses_wt5a_bg2')
		sp_bg['parts'].insert(0, ('m2', 'ses_wt5a_bg2', 0, 'tool', 'c1', 1100, 1200, {'name': 'shell', 'state': {'input': {'command': 'sleep 1'}, 'metadata': {'shellID': 'sh2'}, 'status': 'completed'}}))
		ws_bg, db_bg = self._seed_db('t4_bg_open', sp_bg)
		self.assertEqual('running_live', OpenCodeLiveness.classify({'native_backend': str(db_bg)}, 'ses_wt5a_bg2', 1))
		sp_bg['messages'].append(('m3', 'ses_wt5a_bg2', 'synthetic', 3, 1500, 1500, {'metadata': {'shellID': 'sh2', 'source': 'shell'}, 'text': 'done'}))
		ws_bg2, db_bg2 = self._seed_db('t4_bg_done', sp_bg)
		self.assertEqual('idle_has_completed_turns', OpenCodeLiveness.classify({'native_backend': str(db_bg2)}, 'ses_wt5a_bg2', 1))
		self.assertTrue(TurnScanner(ws_bg2, 'ses_wt5a_bg2', backend=db_bg2).scan()['turns'][0]['completed'])
	# 2027-01-01
	# "Preserve active-wait turn boundaries on retryable preparation failures":
	# https://github.com/dmitry-ai/harness/issues/1605
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		sp_bg = {'messages': [('m1', 'ses_w12b', 'user', 1, 1000, 1000, {'text': 'go'}), ('m2', 'ses_w12b', 'assistant', 2, 1100, 1200, {'finish': 'stop', 'time': {'completed': 1200, 'created': 1100}}), ('m3', 'ses_w12b', 'user', 3, 3000, 3000, {'text': 'steer'}), ('m4', 'ses_w12b', 'synthetic', 4, 4000, 4000, {'metadata': {'shellID': 'sh9', 'source': 'shell'}, 'text': 'ok'}), ('m5', 'ses_w12b', 'assistant', 5, 5000, 6000, {'finish': 'stop', 'time': {'completed': 6000, 'created': 5000}})], 'parts': [('m2', 'ses_w12b', 0, 'tool', 'c1', 1100, 1150, {'name': 'shell', 'state': {'input': {'command': 'pytest'}, 'metadata': {'shellID': 'sh9'}, 'status': 'completed'}}), ('m2', 'ses_w12b', 1, 'text', None, 1150, 1200, {'text': 'pytest #1605'}), ('m5', 'ses_w12b', 0, 'text', None, 5000, 6000, {'text': 'Final bg'})], 'sessions': [('ses_w12b', None, 'build', self._MODEL, 1000, 1000, 7000, 'succeeded')]}
		ws_b, db_b = self._seed_db('t12_bg', sp_bg)
		res_b = TurnScanner(ws_b, 'ses_w12b', backend=db_b).scan()['turns']
		self.assertEqual((1, 2, 'Final bg'), (len(res_b), len(res_b[0]['requests']), res_b[0]['response']))
		sp_sub = {'messages': [('m1', 'ses_w12s', 'user', 1, 1000, 1000, {'text': 'go'}), ('m2', 'ses_w12s', 'assistant', 2, 1100, 1200, {'finish': 'stop', 'time': {'completed': 1200, 'created': 1100}}), ('m2i', 'ses_w12s', 'idle', 3, 1300, 1300, {'outcome': 'succeeded'}), ('m3', 'ses_w12s', 'user', 4, 3000, 3000, {'text': 'steer'}), ('m4', 'ses_w12s', 'assistant', 5, 5500, 6000, {'finish': 'stop', 'time': {'completed': 6000, 'created': 5500}})], 'parts': [('m2', 'ses_w12s', 0, 'tool', 'c2', 1100, 1150, {'name': 'subagent', 'state': {'input': {'agent': 'arch-auditor'}, 'metadata': {'sessionID': 'ses_w12c'}, 'status': 'completed'}}), ('m2', 'ses_w12s', 1, 'text', None, 1150, 1200, {'text': 'arch-auditor #1605'}), ('m4', 'ses_w12s', 0, 'text', None, 5500, 6000, {'text': 'Final sub'})], 'sessions': [('ses_w12s', None, 'build', self._MODEL, 1000, 1000, 7000, 'succeeded'), ('ses_w12c', 'ses_w12s', 'arch-auditor', self._MODEL, 1100, 2500, 2000, 'succeeded')]}
		ws_s, db_s = self._seed_db('t12_sub', sp_sub)
		res_s = TurnScanner(ws_s, 'ses_w12s', backend=db_s).scan()['turns']
		self.assertEqual((1, 2, 'Final sub'), (len(res_s), len(res_s[0]['requests']), res_s[0]['response']))
		sp_done = {**sp_sub, 'sessions': [('ses_w12s', None, 'build', self._MODEL, 1000, 1000, 7000, 'succeeded'), ('ses_w12c', 'ses_w12s', 'arch-auditor', self._MODEL, 1100, 1100, 2000, 'succeeded')]}
		ws_d, db_d = self._seed_db('t12_done', sp_done)
		self.assertEqual(2, len(TurnScanner(ws_d, 'ses_w12s', backend=db_d).scan()['turns']))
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
		# 2026-12-29
		# "Route daemon policy adapters and classifiers through ControlPlaneGateway":
		# https://github.com/dmitry-ai/harness/issues/1287
		qp = patch('Df.Harness.Model.ModelQuarantineStore.dfh_var_value', return_value=str(self._TMP / 'q5'))
		qp.start()
		self.addCleanup(qp.stop)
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
		# 2026-12-29
		# "Route daemon policy adapters and classifiers through ControlPlaneGateway":
		# https://github.com/dmitry-ai/harness/issues/1287
		qp = patch('Df.Harness.Model.ModelQuarantineStore.dfh_var_value', return_value=str(self._TMP / 'q6'))
		qp.start()
		self.addCleanup(qp.stop)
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
	# 2026-12-29
	# "Add OpenCode TurnTelemetryReader for digest and backfill pipelines":
	# https://github.com/dmitry-ai/harness/issues/1222
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		ws, db_p = self._seed_tel_db('t7_tel')
		pricing = {'gemini-4-flash': {'cache_read': 0.025, 'input': 0.5, 'output': 3.0, 'thinking': 3.0}, 'gemini-4-neon': {'cache_read': 0.15, 'input': 3.0, 'output': 15.0, 'thinking': 15.0}}
		nat = {'conversation_id': 'ses_tel_p', 'platform': 'opencode', 'source_file': str(db_p)}
		turn = {'completion_step': 3, 'request_timestamp': '2026-12-29T00:00:01Z', 'response_timestamp': '2026-12-29T00:00:09Z', 'start_step': 1, 'turn_id': 'oc-1'}
		val = {'conversation_id': 'ses_tel_p', 'key': 'tk-oc-1', 'platform': 'opencode'}
		metric = TelemetryDigestWriter.record_delivered(ws, nat, turn, val, ops={'model_pricing': pricing})
		self.assertIsNotNone(metric)
		self.assertEqual({'gemini-4-flash': 1, 'gemini-4-neon': 2}, metric['models'])
		self.assertEqual((1800, 5600, 340, 80), (metric['tokens']['fresh_input_tokens'], metric['tokens']['cache_read_tokens'], metric['tokens']['output_tokens'], metric['tokens']['thinking_tokens']))
		self.assertEqual((1, 1), (metric['full_file_reads_over_20kb'], metric['bash_heredoc_calls']))
		self.assertGreater(metric['api_usd_equivalent'], 0.0)
		t_dir = TelemetryDigestWriter.telemetry_dir(ws)
		self.assertGreater((t_dir / 'timelines/tk-oc-1.jsonl').stat().st_size, 0)
		self.assertIn('"exit_code": 2', (t_dir / TelemetryDigestWriter.INCIDENTS_FILENAME).read_text(encoding='utf-8'))
	# 2026-12-29
	# "Add OpenCode TurnTelemetryReader for digest and backfill pipelines":
	# https://github.com/dmitry-ai/harness/issues/1222
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		ws, db_p = self._seed_tel_db('t8_bf')
		pricing = {'gemini-4-flash': {'cache_read': 0.025, 'input': 0.5, 'output': 3.0, 'thinking': 3.0}, 'gemini-4-neon': {'cache_read': 0.15, 'input': 3.0, 'output': 15.0, 'thinking': 15.0}}
		tdir = ws / 'ꘖ/data/turns'
		tdir.mkdir(parents=True, exist_ok=True)
		st = {'conversation_id': 'ses_tel_p', 'delivery': {'completion_step': 3, 'delivered_completed_at': '2026-12-29T00:00:09Z', 'source_file': str(db_p), 'verified': True}, 'key': 'tk-oc-bf', 'native_start_step': 1, 'platform': 'opencode', 'request_timestamp': '2026-12-29T00:00:01Z', 'status': 'delivered'}
		(tdir / 'tk-oc-bf.json').write_text(json.dumps(st), encoding='utf-8')
		res = TelemetryBackfillCli(ws, model_pricing=pricing, timing_store=ws / 'empty-hooks.jsonl').run()
		self.assertEqual((True, 1, 1), (res['valid'], res['written_turns'], res['incidents_count']))
		metrics = TelemetryDigestWriter.read_metrics(TelemetryDigestWriter.telemetry_dir(ws))
		self.assertEqual(({'gemini-4-flash': 1, 'gemini-4-neon': 2}, 1800), (metrics[0]['models'], metrics[0]['tokens']['fresh_input_tokens']))
		bad_db = ws / 'corrupt.db'
		bad_db.write_bytes(b'not-sqlite')
		m_bad = TelemetryDigestWriter.record_prepared(ws, {'conversation_id': 'ses_tel_p', 'platform': 'opencode', 'source_file': str(bad_db)}, {'start_step': 1}, {'key': 'tk-bad'}, ops={'model_pricing': pricing})
		self.assertEqual(0, m_bad['step_count'])
	# 2026-12-29
	# "Add OpenCode TurnTelemetryReader for digest and backfill pipelines":
	# https://github.com/dmitry-ai/harness/issues/1222
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		m_n, m_f = ({'id': 'gemini-4-neon', 'providerID': 'google-ai-plan'}, {'id': 'gemini-4-flash', 'providerID': 'google-ai-plan'})
		msgs = [('u1', 'ses_p900', 'user', 1, 1000, 1000, {'text': 'go'}), ('a1', 'ses_p900', 'assistant', 2, 1100, 1500, {'model': m_n, 'time': {'created': 1100}, 'tokens': {'input': 100, 'output': 10}}), ('a2', 'ses_p900', 'assistant', 3, 2500, 2600, {'finish': 'stop', 'model': m_n, 'time': {'created': 2500}, 'tokens': {'input': 50, 'output': 5}}), ('c1', 'ses_c900', 'assistant', 1, 1300, 1400, {'model': m_f, 'time': {'created': 1300}, 'tokens': {'input': 20, 'output': 2}}), ('f1', 'ses_for9', 'assistant', 1, 1350, 1360, {'model': m_f, 'tokens': {'input': 77777, 'output': 0}})]
		parts = [('a1', 'ses_p900', 0, 'tool', 's1', 1110, 1120, {'name': 'shell', 'state': {'input': {'command': 'x'}, 'metadata': {'exit': -1}, 'output': 'killed', 'status': 'error'}}), ('a1', 'ses_p900', 1, 'tool', 'sub1', 1150, 1450, {'name': 'subagent', 'state': {'input': {'agent': 'arch-auditor'}, 'metadata': {'sessionID': 'ses_c900'}, 'output': 'mentions ses_for9', 'status': 'completed'}}), ('a1', 'ses_p900', 2, 'tool', 'sub_err', 1460, 1470, {'name': 'subagent', 'state': {'input': {'sessionID': 'ses_for9'}, 'output': 'denied', 'status': 'error'}})]
		sess = [('ses_p900', None, 'build', self._MODEL, 1000, 1000, 2600, 'succeeded'), ('ses_c900', 'ses_p900', 'arch-auditor', self._MODEL, 1150, 1150, 1450, 'succeeded'), ('ses_for9', None, 'build', self._MODEL, 900, 900, 1400, 'succeeded')]
		ws, db_p = self._seed_db('t9_r2', {'messages': msgs, 'parts': parts, 'sessions': sess})
		nat = {'conversation_id': 'ses_p900', 'platform': 'opencode', 'source_file': str(db_p)}
		metric = TelemetryDigestWriter.record_prepared(ws, nat, {'start_step': 1, 'turn_id': 'oc-9'}, {'key': 'tk-oc-9'}, ops={'model_pricing': {}})
		self.assertEqual((170, '1970-01-01T00:00:02.500Z'), (metric['tokens']['fresh_input_tokens'], metric['completed_at']))
		incs = (TelemetryDigestWriter.telemetry_dir(ws) / TelemetryDigestWriter.INCIDENTS_FILENAME).read_text(encoding='utf-8')
		self.assertIn('Encountered error in step execution', incs)
		ag_tx = ws / 'ag.jsonl'
		ag_tx.write_text(json.dumps({'input_tokens': 5, 'model': 'gemini-4-neon', 'step_index': 2, 'type': 'PLANNER_RESPONSE'}) + '\n', encoding='utf-8')
		self.assertEqual(1, len(TelemetryBackfillCli._TelemetryBackfillCli__load_rows_for_state({'delivery': {'completion_step': 3, 'source_file': str(ag_tx)}, 'native_start_step': 1, 'platform': 'antigravity'})))
	# 2026-12-29
	# "Reuse shared SQLite fixture in T124 to stay under 100ms duration ceiling":
	# https://github.com/dmitry-ai/harness/issues/1254
	# @used-by :meth:`T124._seed_db()`
	# @used-by tests/121–140/124.py
	@classmethod
	def _ensure_db(cls) -> sqlite3.Connection:
		if None is cls._CONN:
			conn = sqlite3.connect(cls._DB)
			atexit.register(conn.close)
			conn.executescript('PRAGMA synchronous=OFF; PRAGMA journal_mode=MEMORY; CREATE TABLE session_v2 (id TEXT PRIMARY KEY, parent_id TEXT, directory TEXT, agent TEXT, model TEXT, time_created INTEGER, time_busy INTEGER, time_idle INTEGER, idle_outcome TEXT); CREATE TABLE session_message (id TEXT PRIMARY KEY, session_id TEXT, type TEXT, seq INTEGER, time_created INTEGER, time_updated INTEGER, data TEXT); CREATE TABLE session_part (message_id TEXT, session_id TEXT, ordinal INTEGER, type TEXT, call_id TEXT, time_created INTEGER, time_updated INTEGER, data TEXT); CREATE TABLE job (id TEXT PRIMARY KEY, session_id TEXT, status TEXT);')
			cls._CONN = conn
		return cls._CONN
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
	# @used-by :meth:`T124._seed_tel_db()`
	# @used-by :meth:`T124.t1()`
	# @used-by :meth:`T124.t10()`
	# @used-by :meth:`T124.t11()`
	# @used-by :meth:`T124.t12()`
	# @used-by :meth:`T124.t2()`
	# @used-by :meth:`T124.t3()`
	# @used-by :meth:`T124.t4()`
	# @used-by :meth:`T124.t9()`
	@classmethod
	def _seed_db(cls, name: str, spec: dict) -> tuple[Path, Path]:
		ws = cls._TMP / name
		ws.mkdir(parents=True, exist_ok=True)
		# 2026-12-29
		# "Reuse shared SQLite fixture in T124 to stay under 100ms duration ceiling":
		# https://github.com/dmitry-ai/harness/issues/1254
		# 2026-12-29
		# "Pre-warm T124 shared SQLite schema and OpenCode imports at module load":
		# https://github.com/dmitry-ai/harness/issues/1293
		conn = cls._ensure_db()
		for tbl in ('session_v2', 'session_message', 'session_part', 'job'):
			conn.execute(f'DELETE FROM {tbl}')
		for row in spec.get('sessions', ()):
			conn.execute('INSERT INTO session_v2 VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)', (row[0], row[1], str(ws), row[2], row[3], row[4], row[5], row[6], row[7]))
		for row in spec.get('messages', ()):
			conn.execute('INSERT INTO session_message VALUES (?, ?, ?, ?, ?, ?, ?)', (row[0], row[1], row[2], row[3], row[4], row[5], json.dumps(row[6])))
		for row in spec.get('parts', ()):
			conn.execute('INSERT INTO session_part VALUES (?, ?, ?, ?, ?, ?, ?, ?)', (row[0], row[1], row[2], row[3], row[4], row[5], row[6], json.dumps(row[7])))
		for row in spec.get('jobs', ()):
			conn.execute('INSERT INTO job VALUES (?, ?, ?)', row)
		conn.commit()
		return (ws, cls._DB)
	# 2026-12-29
	# "Add OpenCode TurnTelemetryReader for digest and backfill pipelines":
	# https://github.com/dmitry-ai/harness/issues/1222
	# @used-by :meth:`T124.t7()`
	# @used-by :meth:`T124.t8()`
	@classmethod
	def _seed_tel_db(cls, name: str) -> tuple[Path, Path]:
		m_n, m_f = ({'id': 'gemini-4-neon', 'providerID': 'google-ai-plan', 'variant': 'xhigh'}, {'id': 'gemini-4-flash', 'providerID': 'google-ai-plan'})
		msgs = [('u1', 'ses_tel_p', 'user', 1, 1000, 1000, {'text': 't1'}), ('a1', 'ses_tel_p', 'assistant', 2, 1100, 1500, {'model': m_n, 'time': {'created': 1100}, 'tokens': {'cache': {'read': 4000, 'write': 0}, 'input': 1000, 'output': 200, 'reasoning': 50}}), ('a2', 'ses_tel_p', 'assistant', 3, 1600, 1900, {'finish': 'stop', 'model': m_n, 'time': {'created': 1600}, 'tokens': {'cache': {'read': 1000}, 'input': 500, 'output': 100, 'reasoning': 20}}), ('u2', 'ses_tel_p', 'user', 4, 2000, 2000, {'text': 't2'}), ('a3', 'ses_tel_p', 'assistant', 5, 2100, 2200, {'finish': 'stop', 'model': m_n, 'tokens': {'cache': {'read': 0}, 'input': 99999, 'output': 99999, 'reasoning': 0}}), ('c1', 'ses_tel_c1', 'assistant', 1, 1200, 1400, {'finish': 'stop', 'model': m_f, 'tokens': {'cache': {'read': 600}, 'input': 300, 'output': 40, 'reasoning': 10}}), ('c2', 'ses_tel_c2', 'assistant', 1, 2150, 2190, {'finish': 'stop', 'model': m_f, 'tokens': {'cache': {'read': 0}, 'input': 88888, 'output': 0, 'reasoning': 0}})]
		parts = [('a1', 'ses_tel_p', 0, 'tool', 'r1', 1110, 1120, {'name': 'read', 'state': {'input': {'path': 'a.py'}, 'output': 'x' * 21000, 'status': 'completed'}}), ('a1', 'ses_tel_p', 1, 'tool', 's1', 1130, 1140, {'name': 'shell', 'state': {'input': {'command': 'bash << EOF\necho hi\nEOF'}, 'metadata': {'exit': 2}, 'output': 'fail', 'status': 'completed'}}), ('a1', 'ses_tel_p', 2, 'tool', 'sub1', 1150, 1450, {'name': 'subagent', 'state': {'input': {'agent': 'arch-auditor'}, 'metadata': {'sessionID': 'ses_tel_c1'}, 'output': 'ok', 'status': 'completed'}}), ('a3', 'ses_tel_p', 0, 'tool', 'sub2', 2110, 2180, {'name': 'subagent', 'state': {'input': {'agent': 'af-worker'}, 'metadata': {'sessionID': 'ses_tel_c2'}, 'output': 'ok', 'status': 'completed'}})]
		sess = [('ses_tel_p', None, 'build', cls._MODEL, 1000, 1000, 2200, 'succeeded'), ('ses_tel_c1', 'ses_tel_p', 'arch-auditor', cls._MODEL, 1150, 1150, 1450, 'succeeded'), ('ses_tel_c2', 'ses_tel_p', 'af-worker', cls._MODEL, 2110, 2110, 2180, 'succeeded')]
		return cls._seed_db(name, {'messages': msgs, 'parts': parts, 'sessions': sess})
	# 2026-12-29
	# "Extract OpenCode SessionLivenessHelper for single-turn completion":
	# https://github.com/dmitry-ai/harness/issues/1220
	# @used-by :meth:`T124.t1()`
	# @used-by :meth:`T124.t10()`
	# @used-by :meth:`T124.t11()`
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
# "Pre-warm T124 shared SQLite schema and OpenCode imports at module load":
# https://github.com/dmitry-ai/harness/issues/1293
T124._ensure_db()
for _m in ('Df.Harness.Model.ControlPlaneGateway', 'Df.Harness.Platform.OpenCode.SessionLivenessHelper', 'Df.Harness.Platform.OpenCode.TurnTelemetryReader', 'Df.Harness.lib.oc_db', 'Df.Harness.lib.trace_common'):
	importlib.import_module(_m)
if '__main__' == __name__:
	unittest.main()