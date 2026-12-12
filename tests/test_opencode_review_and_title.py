# 2026-12-12 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest.mock import patch
import base64
import hashlib
import json
import os
import sqlite3
import subprocess
import threading
import unittest
from test_agent_tools import TemporaryCase
from Df.Harness.lib.request_binding import dfh_text_project_id
from Df.Harness.lib.shadow_hooks import SHADOW_TITLE_HOOK
from agent_tools import platforms
# 2026-12-12 "Implement OpenCode review provenance and platform adapter modules": https://github.com/dmitry-ai/harness/issues/689
class OpenCodeReviewAndTitleTests(TemporaryCase):
	# @used-by :meth:`OpenCodeReviewAndTitleTests._seed_review_db()`
	# @used-by :meth:`OpenCodeReviewAndTitleTests.test_01_executor_metadata_primary_and_child_inherit_or_explicit()`
	# @used-by :meth:`OpenCodeReviewAndTitleTests.test_03_tool_trace_reader_and_token_summarizer()`
	# @used-by :meth:`OpenCodeReviewAndTitleTests.test_04_title_syncer_http_patch_basic_auth_idempotent_and_loopback_guard()`
	# @used-by :meth:`OpenCodeReviewAndTitleTests.test_06_tool_trace_tokens_and_title_fail_closed()`
	@staticmethod
	def _init_db(db_path: Path) -> sqlite3.Connection:
		db_path.parent.mkdir(parents=True, exist_ok=True)
		conn = sqlite3.connect(db_path)
		conn.execute('CREATE TABLE session_v2 (id TEXT PRIMARY KEY, project_id TEXT, parent_id TEXT, directory TEXT, title TEXT, version TEXT, agent TEXT, model TEXT, tokens_input INTEGER DEFAULT 0, tokens_output INTEGER DEFAULT 0, tokens_reasoning INTEGER DEFAULT 0, tokens_cache_read INTEGER DEFAULT 0, tokens_cache_write INTEGER DEFAULT 0, time_created INTEGER, time_updated INTEGER, time_busy INTEGER, time_idle INTEGER, idle_outcome TEXT)')
		conn.execute('CREATE TABLE session_message (id TEXT PRIMARY KEY, session_id TEXT, type TEXT, seq INTEGER, time_created INTEGER, time_updated INTEGER, data TEXT)')
		conn.execute('CREATE TABLE session_part (message_id TEXT, session_id TEXT, ordinal INTEGER, type TEXT, call_id TEXT, time_created INTEGER, time_updated INTEGER, data TEXT, PRIMARY KEY (message_id, ordinal))')
		return conn
	# @used-by :meth:`OpenCodeReviewAndTitleTests.test_01_executor_metadata_primary_and_child_inherit_or_explicit()`
	# @used-by :meth:`OpenCodeReviewAndTitleTests.test_02_review_prover_and_proof_verifier_roundtrip_and_isolation()`
	# @used-by :meth:`OpenCodeReviewAndTitleTests.test_03_tool_trace_reader_and_token_summarizer()`
	# @used-by :meth:`OpenCodeReviewAndTitleTests.test_04_title_syncer_http_patch_basic_auth_idempotent_and_loopback_guard()`
	# @used-by :meth:`OpenCodeReviewAndTitleTests.test_05_review_prover_digest_invariance_and_completion_hardening()`
	# @used-by :meth:`OpenCodeReviewAndTitleTests.test_05b_review_prover_errored_write_and_nonzero_review_input_fail_closed()`
	# @used-by :meth:`OpenCodeReviewAndTitleTests.test_06_tool_trace_tokens_and_title_fail_closed()`
	# @used-by :meth:`OpenCodeReviewAndTitleTests.test_07_review_prover_recovers_truncated_shell_receipt_file_and_header_fallback()`
	# @used-by :meth:`OpenCodeReviewAndTitleTests.test_08_review_prover_truncated_midline_prefixed_and_correspondence_guards()`
	# @used-by :meth:`OpenCodeReviewAndTitleTests.test_09_review_prover_rejects_junction_ancestors_and_dotdot_in_saved_shell_out()`
	@staticmethod
	def _init_workspace(proj: Path) -> None:
		tp = proj / '\ua616/data/text-project.json'
		tp.parent.mkdir(parents=True, exist_ok=True)
		tp.write_text(json.dumps({'id': dfh_text_project_id(proj), 'kind': 'client_text_workspace', 'project_root': proj.as_posix(), 'schema_version': 1}), encoding='utf-8')
	# @used-by :meth:`OpenCodeReviewAndTitleTests._seed_review_db()`
	# @used-by :meth:`OpenCodeReviewAndTitleTests.test_01_executor_metadata_primary_and_child_inherit_or_explicit()`
	# @used-by :meth:`OpenCodeReviewAndTitleTests.test_03_tool_trace_reader_and_token_summarizer()`
	# @used-by :meth:`OpenCodeReviewAndTitleTests.test_05_review_prover_digest_invariance_and_completion_hardening()`
	# @used-by :meth:`OpenCodeReviewAndTitleTests.test_06_tool_trace_tokens_and_title_fail_closed()`
	@staticmethod
	def _put_msg(conn: sqlite3.Connection, mid: str, sid: str, mtype: str, seq: int, tc: int, data: dict, tu: int | None=None) -> None:
		conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', (mid, sid, mtype, seq, tc, tu or tc, json.dumps(data, ensure_ascii=False)))
	# @used-by :meth:`OpenCodeReviewAndTitleTests._seed_review_db()`
	# @used-by :meth:`OpenCodeReviewAndTitleTests.test_01_executor_metadata_primary_and_child_inherit_or_explicit()`
	# @used-by :meth:`OpenCodeReviewAndTitleTests.test_03_tool_trace_reader_and_token_summarizer()`
	# @used-by :meth:`OpenCodeReviewAndTitleTests.test_06_tool_trace_tokens_and_title_fail_closed()`
	@staticmethod
	def _put_part(conn: sqlite3.Connection, mid: str, sid: str, ordinal: int, ptype: str, data: dict, call_id: str | None=None, tc: int=1797075000000) -> None:
		conn.execute('INSERT INTO session_part VALUES (?,?,?,?,?,?,?,?)', (mid, sid, ordinal, ptype, call_id, tc, tc + 50, json.dumps(data, ensure_ascii=False)))
	# @used-by :meth:`OpenCodeReviewAndTitleTests._seed_review_db()`
	# @used-by :meth:`OpenCodeReviewAndTitleTests.test_01_executor_metadata_primary_and_child_inherit_or_explicit()`
	# @used-by :meth:`OpenCodeReviewAndTitleTests.test_03_tool_trace_reader_and_token_summarizer()`
	# @used-by :meth:`OpenCodeReviewAndTitleTests.test_04_title_syncer_http_patch_basic_auth_idempotent_and_loopback_guard()`
	# @used-by :meth:`OpenCodeReviewAndTitleTests.test_06_tool_trace_tokens_and_title_fail_closed()`
	@staticmethod
	def _put_session(conn: sqlite3.Connection, sid: str, directory: str, *, parent_id: str | None=None, agent: str='build', model: dict | None=None, title: str='1', outcome: str | None='succeeded', tc: int=1797075000000) -> None:
		mod_s = json.dumps(model or {'id': 'gemini-4-neon', 'providerID': 'google-ai-plan', 'variant': 'xhigh'})
		conn.execute('INSERT INTO session_v2 VALUES (?,?,?,?,?,?,?,?,0,0,0,0,0,?,?,?,?,?)', (sid, 'proj1', parent_id, directory, title, '2.5.1', agent, mod_s, tc, tc + 1000, None, tc + 1000 if outcome else None, outcome))
	# @used-by :meth:`OpenCodeReviewAndTitleTests.test_02_review_prover_and_proof_verifier_roundtrip_and_isolation()`
	# @used-by :meth:`OpenCodeReviewAndTitleTests.test_05_review_prover_digest_invariance_and_completion_hardening()`
	# @used-by :meth:`OpenCodeReviewAndTitleTests.test_05b_review_prover_errored_write_and_nonzero_review_input_fail_closed()`
	# @used-by :meth:`OpenCodeReviewAndTitleTests.test_07_review_prover_recovers_truncated_shell_receipt_file_and_header_fallback()`
	# @used-by :meth:`OpenCodeReviewAndTitleTests.test_08_review_prover_truncated_midline_prefixed_and_correspondence_guards()`
	# @used-by :meth:`OpenCodeReviewAndTitleTests.test_09_review_prover_rejects_junction_ancestors_and_dotdot_in_saved_shell_out()`
	def _seed_review_db(self, db: Path, proj: Path, pkg_rel: str, pkg_sha: str, *, bad_tool: dict | None=None) -> None:
		mod = {'id': 'gemini-4-neon', 'providerID': 'google-ai-plan', 'variant': 'xhigh'}
		conn = self._init_db(db)
		try:
			self._put_session(conn, 'ses_par1', proj.as_posix(), model=mod)
			self._put_msg(conn, 'u1', 'ses_par1', 'user', 1, 1797075001000, {'metadata': {'model': {'modelID': 'gemini-4-neon', 'providerID': 'google-ai-plan', 'variant': 'xhigh'}}, 'text': 'Audit package'})
			self._put_msg(conn, 'a1', 'ses_par1', 'assistant', 2, 1797075002000, {'agent': 'build', 'finish': 'tool-calls', 'model': mod})
			prompt = f'Run harness.py arch-review-input --package {pkg_rel} and return approved or needs_changes JSON.'
			self._put_part(conn, 'a1', 'ses_par1', 0, 'tool', {'id': 'c_spawn', 'name': 'subagent', 'state': {'content': [{'text': 'Spawned sessionID: ses_rev1', 'type': 'text'}], 'input': {'agent': 'arch-auditor', 'prompt': prompt}, 'metadata': {'sessionID': 'ses_rev1'}, 'status': 'completed'}, 'type': 'tool'}, call_id='c_spawn')
			self._put_session(conn, 'ses_rev1', proj.as_posix(), parent_id='ses_par1', agent='arch-auditor', model=mod)
			self._put_msg(conn, 'ru1', 'ses_rev1', 'user', 1, 1797075002500, {'text': prompt})
			self._put_msg(conn, 'ra1', 'ses_rev1', 'assistant', 2, 1797075003000, {'agent': 'arch-auditor', 'finish': 'tool-calls', 'model': mod})
			receipt = json.dumps({'arch_review_input': 1, 'package': pkg_rel, 'package_sha256': pkg_sha, 'parent_id': 'ses_par1', 'project_root': proj.as_posix(), 'reviewer_id': 'ses_rev1', 'verified': True})
			self._put_part(conn, 'ra1', 'ses_rev1', 0, 'tool', {'id': 'rc1', 'name': 'shell', 'state': {'content': [{'text': receipt, 'type': 'text'}], 'input': {'command': f'python harness.py arch-review-input {proj.as_posix()} --package {pkg_rel}'}, 'metadata': {'exit': 0}, 'status': 'completed'}, 'type': 'tool'}, call_id='rc1')
			if None is not bad_tool:
				self._put_part(conn, 'ra1', 'ses_rev1', 1, 'tool', bad_tool, call_id='rc_bad')
			self._put_msg(conn, 'ra2', 'ses_rev1', 'assistant', 3, 1797075004000, {'agent': 'arch-auditor', 'finish': 'stop', 'model': mod})
			self._put_part(conn, 'ra2', 'ses_rev1', 0, 'text', {'text': '{"result":"approved","findings":[]}', 'type': 'text'})
			self._put_msg(conn, 'ri1', 'ses_rev1', 'idle', 4, 1797075004100, {'outcome': 'succeeded'})
			conn.commit()
		finally:
			conn.close()
	# @used-by :meth:`OpenCodeReviewAndTitleTests.test_04_title_syncer_http_patch_basic_auth_idempotent_and_loopback_guard()`
	@staticmethod
	def _start_patch_server() -> tuple[HTTPServer, list[dict]]:
		seen: list[dict] = []
		class Handler(BaseHTTPRequestHandler):
			# @used-by :meth:`OpenCodeReviewAndTitleTests._start_patch_server()`
			def do_PATCH(self):
				length = int(self.headers.get('Content-Length') or 0)
				body = self.rfile.read(length).decode('utf-8')
				seen.append({'auth': self.headers.get('Authorization'), 'body': json.loads(body), 'path': self.path})
				self.send_response(204)
				self.end_headers()
			# @used-by :meth:`OpenCodeReviewAndTitleTests._start_patch_server()`
			def log_message(self, *_args):
				return None
		server = HTTPServer(('127.0.0.1', 0), Handler)
		threading.Thread(target=server.serve_forever, daemon=True).start()
		return (server, seen)
	# @used-by :mod:`unittest`
	def test_01_executor_metadata_primary_and_child_inherit_or_explicit(self):
		proj = (self.root / 'proj').resolve()
		self._init_workspace(proj)
		db = self.root / 'opencode.db'
		mod = {'id': 'gemini-4-neon', 'providerID': 'google-ai-plan', 'variant': 'xhigh'}
		conn = self._init_db(db)
		try:
			self._put_session(conn, 'ses_par1', proj.as_posix(), model=mod)
			self._put_msg(conn, 'u1', 'ses_par1', 'user', 1, 1797075001000, {'metadata': {'model': {'modelID': 'gemini-4-neon', 'providerID': 'google-ai-plan', 'variant': 'xhigh'}}, 'text': 'hi'})
			self._put_msg(conn, 'a1', 'ses_par1', 'assistant', 2, 1797075002000, {'agent': 'build', 'finish': 'tool-calls', 'model': mod})
			self._put_part(conn, 'a1', 'ses_par1', 0, 'tool', {'id': 'c1', 'name': 'subagent', 'state': {'content': [{'text': 'sessionID: ses_inh1', 'type': 'text'}], 'input': {'agent': 'arch-auditor', 'prompt': 'audit'}, 'status': 'completed'}, 'type': 'tool'}, call_id='c1')
			self._put_part(conn, 'a1', 'ses_par1', 1, 'tool', {'id': 'c2', 'name': 'subagent', 'state': {'content': [{'text': 'sessionID: ses_mis1', 'type': 'text'}], 'input': {'agent': 'upwork-aa', 'model': 'google-ai-plan/gemini-4-flash#low', 'prompt': 'check'}, 'status': 'completed'}, 'type': 'tool'}, call_id='c2')
			self._put_session(conn, 'ses_inh1', proj.as_posix(), parent_id='ses_par1', agent='arch-auditor', model=mod)
			self._put_msg(conn, 'ia1', 'ses_inh1', 'assistant', 2, 1797075003000, {'agent': 'arch-auditor', 'finish': 'stop', 'model': mod})
			self._put_session(conn, 'ses_mis1', proj.as_posix(), parent_id='ses_par1', agent='upwork-aa', model=mod)
			self._put_msg(conn, 'ma1', 'ses_mis1', 'assistant', 2, 1797075003000, {'agent': 'upwork-aa', 'finish': 'stop', 'model': mod})
			conn.commit()
		finally:
			conn.close()
		oc = platforms.adapter('opencode')
		prim = oc.native_executor_metadata(proj, 'ses_par1', role='primary', backend=db)
		self.assertEqual('opencode-ui', prim['surface'])
		self.assertEqual('verified', prim['verification']['status'])
		self.assertEqual('google-ai-plan/gemini-4-neon', prim['observed']['model'])
		self.assertEqual('xhigh', prim['observed']['effort'])
		inh = oc.native_executor_metadata(proj, 'ses_inh1', role='ARCH', parent_id='ses_par1', backend=db)
		self.assertEqual('verified', inh['verification']['status'])
		self.assertEqual('inherit', inh['requested']['selection'])
		mis = oc.native_executor_metadata(proj, 'ses_mis1', role='AA', parent_id='ses_par1', backend=db)
		self.assertEqual('mismatch', mis['verification']['status'])
		self.assertEqual('explicit-parent-spawn', mis['requested']['selection'])
	# @used-by :mod:`unittest`
	def test_02_review_prover_and_proof_verifier_roundtrip_and_isolation(self):
		proj = (self.root / 'proj').resolve()
		self._init_workspace(proj)
		pkg_bytes = b'{"package":"ok"}\n'
		pkg_sha = hashlib.sha256(pkg_bytes).hexdigest()
		pkg_rel = f'\ua616/data/arch-reviews/packages/pkg-{pkg_sha[:16]}.json'
		pkg_p = proj / pkg_rel
		pkg_p.parent.mkdir(parents=True, exist_ok=True)
		pkg_p.write_bytes(pkg_bytes)
		db = self.root / 'oc/opencode.db'
		self._seed_review_db(db, proj, pkg_rel, pkg_sha)
		oc = platforms.adapter('opencode')
		proof = oc.native_review_proof(proj, 'ses_par1', 'ses_rev1', backend=db, role='ARCH')
		self.assertEqual('opencode-ui', proof['surface'])
		self.assertEqual('{"result":"approved","findings":[]}', proof['final_response'])
		self.assertEqual(pkg_sha, proof['review_inputs'][0]['package_sha256'])
		fake_cfg = {'platforms': {'opencode': {'adapter': 'opencode', 'enabled': True, 'instances': {'A0.O': {'enabled': True, 'primary': True, 'system_paths': {'data_dir': db.parent.as_posix(), 'db_path': db.as_posix()}}}}}}
		with patch('agent_tools.platforms.opencode.settings', return_value=fake_cfg):
			verified = oc.verify_native_proof(proj, proof, package=pkg_p.name)
		self.assertEqual(proof['final_response_sha256'], verified['final_response_sha256'])
		db_bad = self.root / 'oc_bad/opencode.db'
		self._seed_review_db(db_bad, proj, pkg_rel, pkg_sha, bad_tool={'id': 'rc_bad', 'name': 'write', 'state': {'input': {'content': 'x', 'path': (proj / 'mut.py').as_posix()}, 'status': 'completed'}, 'type': 'tool'})
		with self.assertRaisesRegex(ValueError, 'isolation violated'):
			oc.native_review_proof(proj, 'ses_par1', 'ses_rev1', backend=db_bad, role='ARCH')
		cand = proj / '\ua616/data/scratch/answer-test.md'
		cand.parent.mkdir(parents=True, exist_ok=True)
		cand.write_text('\n'.join((f'line {i}' for i in range(1, 61))) + '\n', encoding='utf-8')
		db_part = self.root / 'oc_part/opencode.db'
		self._seed_review_db(db_part, proj, pkg_rel, pkg_sha, bad_tool={'id': 'rc_bad', 'name': 'read', 'state': {'input': {'limit': 10, 'offset': 5, 'path': cand.as_posix()}, 'status': 'completed'}, 'type': 'tool'})
		with self.assertRaisesRegex(ValueError, 'partial/truncated read'):
			oc.native_review_proof(proj, 'ses_par1', 'ses_rev1', backend=db_part, role='ARCH')
	# @used-by :mod:`unittest`
	def test_03_tool_trace_reader_and_token_summarizer(self):
		proj = (self.root / 'proj').resolve()
		self._init_workspace(proj)
		db = self.root / 'oc_trace/opencode.db'
		conn = self._init_db(db)
		try:
			self._put_session(conn, 'ses_tr1', proj.as_posix())
			self._put_msg(conn, 'a1', 'ses_tr1', 'assistant', 2, 1797075002000, {'agent': 'build', 'finish': 'tool-calls', 'tokens': {'cache': {'read': 400, 'write': 0}, 'input': 100, 'output': 50, 'reasoning': 20}})
			self._put_part(conn, 'a1', 'ses_tr1', 0, 'tool', {'id': 'call_1', 'name': 'shell', 'state': {'content': [{'text': 'ok', 'type': 'text'}], 'input': {'command': 'echo ok'}, 'metadata': {'exit': 0}, 'status': 'completed'}, 'time': {'completed': 1797075002200, 'created': 1797075002100}, 'type': 'tool'}, call_id='call_1')
			self._put_part(conn, 'a1', 'ses_tr1', 1, 'tool', {'id': 'call_2', 'name': 'read', 'state': {'error': {'message': 'not found'}, 'input': {'path': 'missing.py'}, 'status': 'error'}, 'time': {'completed': 1797075002400, 'created': 1797075002300}, 'type': 'tool'}, call_id='call_2')
			conn.commit()
		finally:
			conn.close()
		oc = platforms.adapter('opencode')
		fake_cfg = {'platforms': {'opencode': {'adapter': 'opencode', 'enabled': True, 'instances': {'A0.O': {'enabled': True, 'primary': True, 'system_paths': {'data_dir': db.parent.as_posix(), 'db_path': db.as_posix()}}}}}}
		with patch('agent_tools.platforms.opencode.settings', return_value=fake_cfg):
			trace = oc.native_tool_trace(proj, {'call_ids': ['call_1', 'call_2'], 'conversation_id': 'ses_tr1', 'native_db_path': db.as_posix()})
		self.assertEqual('opencode-ui', trace['surface'])
		self.assertEqual(2, len(trace['events']))
		self.assertTrue(trace['events'][0]['successful'])
		self.assertFalse(trace['events'][1]['successful'])
		summary = oc.summarize([db])
		self.assertEqual('opencode-ui', summary['surface'])
		self.assertEqual(1, summary['generations'])
		self.assertEqual(100, summary['tokens']['input_tokens']['complete_total'])
		self.assertEqual(400, summary['tokens']['cache_read_tokens']['complete_total'])
		self.assertEqual(50, summary['tokens']['output_tokens']['complete_total'])
		self.assertEqual({'read': 1, 'shell': 1}, summary['tools'])
	# @used-by :mod:`unittest`
	def test_04_title_syncer_http_patch_basic_auth_idempotent_and_loopback_guard(self):
		proj = (self.root / 'proj').resolve()
		self._init_workspace(proj)
		db = self.root / 'oc_title/opencode.db'
		svc = self.root / 'oc_title/service.json'
		conn = self._init_db(db)
		try:
			self._put_session(conn, 'ses_t1', proj.as_posix(), title='Old title')
			conn.commit()
		finally:
			conn.close()
		server, seen = self._start_patch_server()
		try:
			svc.write_text(json.dumps({'password': 'secret123', 'pid': os.getpid(), 'url': f'http://127.0.0.1:{server.server_port}'}), encoding='utf-8')
			oc = platforms.adapter('opencode')
			paths = {'db_path': db, 'service_json': svc}
			res = oc.update_conversation_title('ses_t1', '448, 449', paths=paths)
			self.assertTrue(res['synced'] and res['changed'])
			self.assertEqual(('/api/session/ses_t1', {'title': '448, 449'}), (seen[0]['path'], seen[0]['body']))
			self.assertEqual('Basic ' + base64.b64encode(b'opencode:secret123').decode('ascii'), seen[0]['auth'])
			same = oc.update_conversation_title('ses_t1', 'Old title', paths=paths)
			self.assertEqual((True, False, 'already_up_to_date', 1), (same['synced'], same['changed'], same['reason'], len(seen)))
			svc.write_text(json.dumps({'password': 'secret123', 'pid': os.getpid(), 'url': 'http://example.com:8080'}), encoding='utf-8')
			bad = oc.update_conversation_title('ses_t1', '448, 449', paths=paths)
			self.assertFalse(bad['synced'])
			self.assertEqual('non_loopback_url', bad['reason'])
			prev_hook = SHADOW_TITLE_HOOK[0]
			SHADOW_TITLE_HOOK[0] = lambda cid, title, **kw: {'changed': False, 'conversation_id': cid, 'reason': 'shadow', 'synced': True, 'title': title}
			try:
				self.assertEqual('shadow', oc.update_conversation_title('ses_t1', '448, 449', paths=paths)['reason'])
			finally:
				SHADOW_TITLE_HOOK[0] = prev_hook
		finally:
			server.shutdown()
			server.server_close()
	# @used-by :mod:`unittest`
	def test_05_review_prover_digest_invariance_and_completion_hardening(self):
		proj = (self.root / 'proj').resolve()
		self._init_workspace(proj)
		pkg_bytes = b'{"package":"ok"}\n'
		pkg_sha = hashlib.sha256(pkg_bytes).hexdigest()
		pkg_rel = f'\ua616/data/arch-reviews/packages/pkg-{pkg_sha[:16]}.json'
		pkg_p = proj / pkg_rel
		pkg_p.parent.mkdir(parents=True, exist_ok=True)
		pkg_p.write_bytes(pkg_bytes)
		db = self.root / 'oc_inv/opencode.db'
		self._seed_review_db(db, proj, pkg_rel, pkg_sha)
		oc = platforms.adapter('opencode')
		proof = oc.native_review_proof(proj, 'ses_par1', 'ses_rev1', backend=db, role='ARCH')
		conn = sqlite3.connect(db)
		try:
			conn.execute("UPDATE session_v2 SET title='Renamed', time_updated=9999999999999 WHERE id='ses_rev1'")
			conn.commit()
		finally:
			conn.close()
		fake_cfg = {'platforms': {'opencode': {'adapter': 'opencode', 'enabled': True, 'instances': {'A0.O': {'enabled': True, 'primary': True, 'system_paths': {'data_dir': db.parent.as_posix()}}}}}}
		with patch('agent_tools.platforms.opencode.settings', return_value=fake_cfg):
			self.assertEqual(proof['native_log_sha256'], oc.verify_native_proof(proj, proof, package=pkg_p.name)['native_log_sha256'])
			with self.assertRaisesRegex(ValueError, 'immutable KB review package'):
				oc.verify_native_proof(proj, proof, package='other.json')
		conn = sqlite3.connect(db)
		try:
			self._put_msg(conn, 'ra_err', 'ses_rev1', 'assistant', 5, 1797075005000, {'error': {'type': 'aborted'}, 'finish': 'error'})
			conn.commit()
		finally:
			conn.close()
		with self.assertRaisesRegex(ValueError, 'idle completion'):
			oc.native_review_proof(proj, 'ses_par1', 'ses_rev1', backend=db, role='ARCH')
	# @used-by :mod:`unittest`
	def test_05b_review_prover_errored_write_and_nonzero_review_input_fail_closed(self):
		proj = (self.root / 'proj').resolve()
		self._init_workspace(proj)
		pkg_bytes = b'{"package":"ok"}\n'
		pkg_sha = hashlib.sha256(pkg_bytes).hexdigest()
		pkg_rel = f'\ua616/data/arch-reviews/packages/pkg-{pkg_sha[:16]}.json'
		pkg_p = proj / pkg_rel
		pkg_p.parent.mkdir(parents=True, exist_ok=True)
		pkg_p.write_bytes(pkg_bytes)
		oc = platforms.adapter('opencode')
		db_err = self.root / 'oc_errw/opencode.db'
		self._seed_review_db(db_err, proj, pkg_rel, pkg_sha, bad_tool={'id': 'rc_bad', 'name': 'write', 'state': {'error': {'message': 'denied'}, 'input': {'content': 'x', 'path': (proj / 'mut.py').as_posix()}, 'status': 'error'}, 'type': 'tool'})
		with self.assertRaisesRegex(ValueError, 'isolation violated'):
			oc.native_review_proof(proj, 'ses_par1', 'ses_rev1', backend=db_err, role='ARCH')
		db_nz = self.root / 'oc_nz/opencode.db'
		self._seed_review_db(db_nz, proj, pkg_rel, pkg_sha)
		conn = sqlite3.connect(db_nz)
		try:
			conn.execute("UPDATE session_part SET data=replace(data, '\"exit\": 0', '\"exit\": 1') WHERE call_id='rc1'")
			conn.commit()
		finally:
			conn.close()
		with self.assertRaisesRegex(ValueError, 'review-input'):
			oc.native_review_proof(proj, 'ses_par1', 'ses_rev1', backend=db_nz, role='ARCH')
	# @used-by :mod:`unittest`
	def test_06_tool_trace_tokens_and_title_fail_closed(self):
		proj = (self.root / 'proj').resolve()
		self._init_workspace(proj)
		db = self.root / 'oc_fail/opencode.db'
		conn = self._init_db(db)
		try:
			self._put_session(conn, 'ses_f1', proj.as_posix())
			self._put_msg(conn, 'a1', 'ses_f1', 'assistant', 2, 1797075002000, {'finish': 'tool-calls', 'tokens': {'cache': {'read': 10}, 'input': 20, 'output': 5}})
			self._put_part(conn, 'a1', 'ses_f1', 0, 'tool', {'id': 'c_nz', 'name': 'shell', 'state': {'content': [{'text': 'fail', 'type': 'text'}], 'input': {'command': 'exit 1'}, 'metadata': {'exit': 1}, 'status': 'completed'}, 'type': 'tool'}, call_id='c_nz')
			self._put_part(conn, 'a1', 'ses_f1', 1, 'tool', {'id': 'c_run', 'name': 'shell', 'state': {'input': {'command': 'sleep 9'}, 'status': 'running'}, 'type': 'tool'}, call_id='c_run')
			conn.commit()
		finally:
			conn.close()
		oc = platforms.adapter('opencode')
		fake_cfg = {'platforms': {'opencode': {'adapter': 'opencode', 'enabled': True, 'instances': {'A0.O': {'enabled': True, 'primary': True, 'system_paths': {'data_dir': db.parent.as_posix(), 'db_path': db.as_posix()}}}}}}
		with patch('agent_tools.platforms.opencode.settings', return_value=fake_cfg):
			tr = oc.native_tool_trace(proj, {'call_ids': ['c_nz'], 'conversation_id': 'ses_f1', 'native_profile_home': db.parent.as_posix()})
			self.assertFalse(tr['events'][0]['successful'])
			self.assertIn('native_profile_home', tr)
			with self.assertRaisesRegex(ValueError, 'no matched completed part'):
				oc.native_tool_trace(proj, {'call_ids': ['c_run'], 'conversation_id': 'ses_f1', 'native_db_path': db.as_posix()})
		summary = oc.summarize([db, db], session_ids=['ses_f1'])
		self.assertEqual(1, summary['generations'])
		self.assertEqual(1, summary['duplicate_records_ignored'])
		self.assertEqual({'shell': 2}, summary['tools'])
		missing = oc.update_conversation_title('ses_f1', 'New Title', paths={'db_path': db, 'service_json': self.root / 'missing.json'})
		self.assertFalse(missing['synced'])
		self.assertEqual('service_unavailable', missing['reason'])
		with self.assertRaisesRegex(ValueError, 'ses_'):
			oc.update_conversation_title('bad-id', 'Title', paths={'db_path': db})
		with self.assertRaisesRegex(ValueError, 'Unknown executor role'):
			oc.native_executor_metadata(proj, 'ses_f1', role='BAD', backend=db)
	# 2026-12-12 "Recover truncated OpenCode shell review-input receipts in ReviewProver": https://github.com/dmitry-ai/harness/issues/694
	# @used-by :mod:`unittest`
	def test_07_review_prover_recovers_truncated_shell_receipt_file_and_header_fallback(self):
		proj = (self.root / 'proj').resolve()
		self._init_workspace(proj)
		pkg_bytes = b'{"package":"truncated"}\n'
		pkg_sha = hashlib.sha256(pkg_bytes).hexdigest()
		pkg_rel = f'\ua616/data/arch-reviews/packages/pkg-{pkg_sha[:16]}.json'
		pkg_p = proj / pkg_rel
		pkg_p.parent.mkdir(parents=True, exist_ok=True)
		pkg_p.write_bytes(pkg_bytes)
		db = self.root / 'oc_trunc/opencode.db'
		self._seed_review_db(db, proj, pkg_rel, pkg_sha)
		out_f = db.parent / 'shell/abc/sh_1.out'
		out_f.parent.mkdir(parents=True, exist_ok=True)
		full_txt = json.dumps({'arch_review_input': 1, 'verified': True, 'project_root': proj.as_posix(), 'package': pkg_rel, 'package_sha256': pkg_sha, 'parent_id': 'ses_par1', 'reviewer_id': 'ses_rev1', 'content': {'big': 'x' * 50}}, ensure_ascii=False, indent=2)
		out_f.write_text(full_txt, encoding='utf-8')
		trunc_txt = full_txt[:full_txt.index('"content"')] + f'"content": {{\n[lines 10-90 of 100 cut (60 KB); full output saved to {out_f}]\n}}\n'
		cmd = f'python harness.py arch-review-input "{proj.as_posix()}" --package "{pkg_rel}" --parent "ses_par1" --reviewer "ses_rev1"'
		set_part = lambda txt: (c := sqlite3.connect(db), c.execute("UPDATE session_part SET data=? WHERE call_id='rc1'", (json.dumps({'id': 'rc1', 'name': 'shell', 'state': {'content': [{'text': txt, 'type': 'text'}], 'input': {'command': cmd}, 'metadata': {'exit': 0, 'truncated': True}, 'status': 'completed'}, 'type': 'tool'}, ensure_ascii=False),)), c.commit(), c.close())
		set_part(trunc_txt)
		oc = platforms.adapter('opencode')
		self.assertEqual(pkg_sha, oc.native_review_proof(proj, 'ses_par1', 'ses_rev1', backend=db, role='ARCH', write=False)['review_inputs'][0]['package_sha256'])
		out_f.unlink()
		self.assertEqual(pkg_sha, oc.native_review_proof(proj, 'ses_par1', 'ses_rev1', backend=db, role='ARCH', write=False)['review_inputs'][0]['package_sha256'])
		esc_f = self.root / 'outside.out'
		esc_f.write_text(full_txt, encoding='utf-8')
		set_part(f'[lines 1-9 of 10 cut (5 KB); full output saved to {esc_f}]')
		with self.assertRaisesRegex(ValueError, 'review-input'):
			oc.native_review_proof(proj, 'ses_par1', 'ses_rev1', backend=db, role='ARCH', write=False)
	# 2026-12-12 "Recover truncated OpenCode shell review-input receipts in ReviewProver": https://github.com/dmitry-ai/harness/issues/694
	# @used-by :mod:`unittest`
	def test_08_review_prover_truncated_midline_prefixed_and_correspondence_guards(self):
		proj = (self.root / 'proj').resolve()
		self._init_workspace(proj)
		pkg_bytes = b'{"package":"midline"}\n'
		pkg_sha = hashlib.sha256(pkg_bytes).hexdigest()
		pkg_rel = f'\ua616/data/arch-reviews/packages/pkg-{pkg_sha[:16]}.json'
		(proj / pkg_rel).parent.mkdir(parents=True, exist_ok=True)
		(proj / pkg_rel).write_bytes(pkg_bytes)
		db = self.root / 'oc_mid/opencode.db'
		self._seed_review_db(db, proj, pkg_rel, pkg_sha)
		full_txt = json.dumps({'arch_review_input': 1, 'verified': True, 'project_root': proj.as_posix(), 'package': pkg_rel, 'package_sha256': pkg_sha, 'parent_id': 'ses_par1', 'reviewer_id': 'ses_rev1', 'content': {'big': 'y' * 50}}, ensure_ascii=False, indent=2)
		cmd = f'python harness.py arch-review-input "{proj.as_posix()}" --package "{pkg_rel}" --parent "ses_par1" --reviewer "ses_rev1"'
		set_part = lambda txt: (c := sqlite3.connect(db), c.execute("UPDATE session_part SET data=? WHERE call_id='rc1'", (json.dumps({'id': 'rc1', 'name': 'shell', 'state': {'content': [{'text': txt, 'type': 'text'}], 'input': {'command': cmd}, 'metadata': {'exit': 0, 'truncated': True}, 'status': 'completed'}, 'type': 'tool'}, ensure_ascii=False),)), c.commit(), c.close())
		prefixed = '{"other": 1, "content": {"x": 1}}\n' + full_txt[:full_txt.index('"content"')] + '"content": {\n[part of lines 36-8087 of 8612 cut (1.1 MB); full output saved to C:\\missing\\sh_1.out]\n}\n'
		set_part(prefixed)
		oc = platforms.adapter('opencode')
		self.assertEqual(pkg_sha, oc.native_review_proof(proj, 'ses_par1', 'ses_rev1', backend=db, role='ARCH', write=False)['review_inputs'][0]['package_sha256'])
		out_f = db.parent / 'shell/sub/sh_2.out'
		out_f.parent.mkdir(parents=True, exist_ok=True)
		out_f.write_text(full_txt, encoding='utf-8')
		set_part(full_txt[:40] + f'\n[part of line 2 of 10 cut (9 KB); full output saved to {out_f}]\n' + full_txt[-12:])
		self.assertEqual(pkg_sha, oc.native_review_proof(proj, 'ses_par1', 'ses_rev1', backend=db, role='ARCH', write=False)['review_inputs'][0]['package_sha256'])
		out_f.write_text('{"unrelated": true}\n' + full_txt, encoding='utf-8')
		with self.assertRaisesRegex(ValueError, 'review-input'):
			oc.native_review_proof(proj, 'ses_par1', 'ses_rev1', backend=db, role='ARCH', write=False)
		set_part(f'prefix\n[part of line 2 of 10 cut (9 KB); full output saved to shell/sub/sh_2.out]\nsuffix')
		with self.assertRaisesRegex(ValueError, 'review-input'):
			oc.native_review_proof(proj, 'ses_par1', 'ses_rev1', backend=db, role='ARCH', write=False)
	# 2026-12-12 "Recover truncated OpenCode shell review-input receipts in ReviewProver": https://github.com/dmitry-ai/harness/issues/694
	# @used-by :mod:`unittest`
	def test_09_review_prover_rejects_junction_ancestors_and_dotdot_in_saved_shell_out(self):
		proj = (self.root / 'proj').resolve()
		self._init_workspace(proj)
		pkg_bytes = b'{"package":"junc"}\n'
		pkg_sha = hashlib.sha256(pkg_bytes).hexdigest()
		pkg_rel = f'\ua616/data/arch-reviews/packages/pkg-{pkg_sha[:16]}.json'
		(proj / pkg_rel).parent.mkdir(parents=True, exist_ok=True)
		(proj / pkg_rel).write_bytes(pkg_bytes)
		db = self.root / 'oc_junc/opencode.db'
		self._seed_review_db(db, proj, pkg_rel, pkg_sha)
		full_txt = json.dumps({'arch_review_input': 1, 'verified': True, 'project_root': proj.as_posix(), 'package': pkg_rel, 'package_sha256': pkg_sha, 'parent_id': 'ses_par1', 'reviewer_id': 'ses_rev1', 'content': {'big': 'z' * 50}}, ensure_ascii=False, indent=2)
		real_sub = db.parent / 'shell/real_sub'
		real_sub.mkdir(parents=True, exist_ok=True)
		(real_sub / 'sh_j.out').write_text(full_txt, encoding='utf-8')
		junc_sub = db.parent / 'shell/junc_sub'
		subprocess.run(['cmd', '/c', 'mklink', '/J', str(junc_sub), str(real_sub)], check=True, capture_output=True, stdin=subprocess.DEVNULL, timeout=30)
		cmd = f'python harness.py arch-review-input "{proj.as_posix()}" --package "{pkg_rel}" --parent "ses_par1" --reviewer "ses_rev1"'
		set_part = lambda p_str: (c := sqlite3.connect(db), c.execute("UPDATE session_part SET data=? WHERE call_id='rc1'", (json.dumps({'id': 'rc1', 'name': 'shell', 'state': {'content': [{'text': full_txt[:40] + f'\n[part of line 2 of 10 cut (9 KB); full output saved to {p_str}]\n' + full_txt[-12:], 'type': 'text'}], 'input': {'command': cmd}, 'metadata': {'exit': 0, 'truncated': True}, 'status': 'completed'}, 'type': 'tool'}, ensure_ascii=False),)), c.commit(), c.close())
		oc = platforms.adapter('opencode')
		set_part(str(junc_sub / 'sh_j.out'))
		with self.assertRaisesRegex(ValueError, 'review-input'):
			oc.native_review_proof(proj, 'ses_par1', 'ses_rev1', backend=db, role='ARCH', write=False)
		set_part(str(real_sub / '..' / 'real_sub' / 'sh_j.out'))
		with self.assertRaisesRegex(ValueError, 'review-input'):
			oc.native_review_proof(proj, 'ses_par1', 'ses_rev1', backend=db, role='ARCH', write=False)
if '__main__' == __name__:
	unittest.main()
