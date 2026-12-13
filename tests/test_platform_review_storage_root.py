# 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-14 "Propagate storage_root across platform review provers and verifiers": https://github.com/dmitry-ai/harness/issues/717
from __future__ import annotations
from contextlib import closing
from pathlib import Path
from typing import override
import hashlib
import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
TESTS = WT_ROOT / 'tests'
for _p in (str(SCRIPTS), str(TESTS)):
	if _p not in sys.path:
		sys.path.insert(0, _p)
from Df.Harness.Arch.OpenCodeCrashVerifier import OpenCodeCrashVerifier
from Df.Harness.Platform.Antigravity.ProofVerifier import ProofVerifier as AgProofVerifier
from Df.Harness.Platform.Antigravity.ReviewProver import ReviewProver as AgReviewProver
from Df.Harness.Platform.Codex.ProofVerifier import ProofVerifier as CodexProofVerifier
from Df.Harness.Platform.Codex.ReviewProver import ReviewProver as CodexReviewProver
from Df.Harness.Platform.OpenCode.ProofVerifier import ProofVerifier as OcProofVerifier
from Df.Harness.Platform.OpenCode.ReviewProver import ReviewProver as OcReviewProver
from test_continuation_binding import wire
_TOP_ID = '11111111-1111-4111-8111-111111111111'
_CHILD_ID = '22222222-2222-4222-8222-222222222222'
_REV_1 = '33333333-3333-4333-8333-333333333333'
_REV_2 = '44444444-4444-4444-8444-444444444444'
# @used-by :meth:`PlatformReviewStorageRootTests.setUp()`
def _git(repo: Path, *args: str) -> None:
	subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=True)
# @used-by :meth:`PlatformReviewStorageRootTests._seed_ag_backend()`
def _user_step_payload(text: str) -> bytes:
	return wire(19, wire(2, text.encode('utf-8')))
class PlatformReviewStorageRootTests(unittest.TestCase):
	# @used-by :meth:`PlatformReviewStorageRootTests.test_01_antigravity_primary_and_child_subagent_split_session_and_storage_root()`
	def _seed_ag_backend(self, pkg_rel_1: str, pkg_rel_2: str) -> Path:
		backend = self.base / 'ag-backend'
		brain, convs = (backend / 'brain', backend / 'conversations')
		for cid in (_TOP_ID, _CHILD_ID, _REV_1, _REV_2):
			(brain / cid / '.system_generated/logs').mkdir(parents=True, exist_ok=True)
		convs.mkdir(parents=True, exist_ok=True)
		with closing(sqlite3.connect(backend / 'conversation_summaries.db')) as conn:
			conn.execute('CREATE TABLE conversation_summaries (conversation_id TEXT PRIMARY KEY, parent_conversation_id TEXT, agent_name TEXT, workspace_uris TEXT, status TEXT, not_fully_idle INTEGER)')
			ws = json.dumps([self.client_p.as_uri()])
			for row in ((_TOP_ID, '', 'main', ws, 'IDLE', 0), (_CHILD_ID, _TOP_ID, 'self', ws, 'IDLE', 0), (_REV_1, _TOP_ID, 'arch-auditor', ws, 'IDLE', 0), (_REV_2, _CHILD_ID, 'arch-auditor', ws, 'IDLE', 0)):
				conn.execute('INSERT INTO conversation_summaries VALUES (?,?,?,?,?,?)', row)
			conn.commit()
		for cid, user_txt, fin in ((_TOP_ID, 'Fix bug', None), (_CHILD_ID, 'Subtask', None), (_REV_1, None, 2), (_REV_2, None, 2)):
			with closing(sqlite3.connect(convs / f'{cid}.db')) as conn:
				conn.execute('CREATE TABLE steps (idx INTEGER PRIMARY KEY, step_type INTEGER, status INTEGER, step_format INTEGER, step_payload BLOB, metadata BLOB)')
				if None is not user_txt:
					conn.execute('INSERT INTO steps VALUES (0, 14, 3, 0, ?, NULL)', (_user_step_payload(user_txt),))
				if None is not fin:
					conn.execute('INSERT INTO steps VALUES (0, 14, 3, 0, NULL, NULL)')
					conn.execute('INSERT INTO steps VALUES (?, 15, 3, 0, NULL, NULL)', (fin,))
				conn.commit()
		p1, p2 = (f'Audit {pkg_rel_1} as independent read-only falsifier.', f'Audit {pkg_rel_2} as independent read-only falsifier.')
		for par_id, rev_id, user_txt, prompt in ((_TOP_ID, _REV_1, 'Fix bug', p1), (_CHILD_ID, _REV_2, 'Subtask', p2)):
			p_rows = [{'step_index': 0, 'type': 'USER_INPUT', 'content': user_txt}, {'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'invoke_subagent', 'args': {'TypeName': 'arch-auditor', 'Prompt': prompt, 'Model': 'inherit'}}]}, {'step_index': 2, 'type': 'GENERIC', 'content': rev_id}]
			(brain / par_id / '.system_generated/logs/transcript_full.jsonl').write_text('\n'.join((json.dumps(r) for r in p_rows)) + '\n', encoding='utf-8')
		for rev_id, prompt, pkg_rel in ((_REV_1, p1, pkg_rel_1), (_REV_2, p2, pkg_rel_2)):
			c_rows = [{'step_index': 0, 'type': 'USER_INPUT', 'content': prompt}, {'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'read_file', 'args': {'Path': str(self.target_repo / 'mod.py')}}]}, {'step_index': 2, 'type': 'PLANNER_RESPONSE', 'content': json.dumps({'result': 'approved', 'package': pkg_rel})}]
			(brain / rev_id / '.system_generated/logs/transcript_full.jsonl').write_text('\n'.join((json.dumps(r) for r in c_rows)) + '\n', encoding='utf-8')
		return backend
	# @used-by :meth:`PlatformReviewStorageRootTests.test_03_opencode_prover_verifier_and_crash_verifier_split_session_and_storage_root()`
	def _seed_oc_db(self, pkg_rel: str, pkg_sha: str) -> Path:
		db = self.base / 'opencode/opencode.db'
		db.parent.mkdir(parents=True, exist_ok=True)
		mod = {'id': 'gemini-4-neon', 'providerID': 'google-ai-plan', 'variant': 'xhigh'}
		prompt = f'Run harness.py arch-review-input --package {pkg_rel} and return approved or needs_changes JSON.'
		receipt = json.dumps({'arch_review_input': 1, 'package': pkg_rel, 'package_sha256': pkg_sha, 'parent_id': 'ses_par1', 'project_root': self.harness_h.as_posix(), 'reviewer_id': 'ses_rev1', 'verified': True})
		tc, mod_s = (1797075000000, json.dumps(mod))
		with closing(sqlite3.connect(db)) as conn:
			conn.execute('CREATE TABLE session_v2 (id TEXT PRIMARY KEY, project_id TEXT, parent_id TEXT, directory TEXT, title TEXT, version TEXT, agent TEXT, model TEXT, tokens_input INTEGER DEFAULT 0, tokens_output INTEGER DEFAULT 0, tokens_reasoning INTEGER DEFAULT 0, tokens_cache_read INTEGER DEFAULT 0, tokens_cache_write INTEGER DEFAULT 0, time_created INTEGER, time_updated INTEGER, time_busy INTEGER, time_idle INTEGER, idle_outcome TEXT)')
			conn.execute('CREATE TABLE session_message (id TEXT PRIMARY KEY, session_id TEXT, type TEXT, seq INTEGER, time_created INTEGER, time_updated INTEGER, data TEXT)')
			conn.execute('CREATE TABLE session_part (message_id TEXT, session_id TEXT, ordinal INTEGER, type TEXT, call_id TEXT, time_created INTEGER, time_updated INTEGER, data TEXT, PRIMARY KEY (message_id, ordinal))')
			conn.execute('INSERT INTO session_v2 VALUES (?,?,?,?,?,?,?,?,0,0,0,0,0,?,?,?,?,?)', ('ses_par1', 'p1', None, self.client_p.as_posix(), '1', '2.5.1', 'build', mod_s, tc, tc + 1000, None, tc + 1000, 'succeeded'))
			conn.execute('INSERT INTO session_v2 VALUES (?,?,?,?,?,?,?,?,0,0,0,0,0,?,?,?,?,?)', ('ses_rev1', 'p1', 'ses_par1', self.client_p.as_posix(), '1', '2.5.1', 'arch-auditor', mod_s, tc, tc + 1000, None, tc + 1000, 'succeeded'))
			msgs = [
				('u1', 'ses_par1', 'user', 1, tc + 1, {'metadata': {'model': {'modelID': 'gemini-4-neon', 'providerID': 'google-ai-plan', 'variant': 'xhigh'}}, 'text': 'Audit'}),
				('a1', 'ses_par1', 'assistant', 2, tc + 2, {'agent': 'build', 'finish': 'tool-calls', 'model': mod}),
				('ru1', 'ses_rev1', 'user', 1, tc + 4, {'text': prompt}),
				('ra1', 'ses_rev1', 'assistant', 2, tc + 5, {'agent': 'arch-auditor', 'finish': 'tool-calls', 'model': mod}),
				('ra2', 'ses_rev1', 'assistant', 3, tc + 9, {'agent': 'arch-auditor', 'finish': 'stop', 'model': mod}),
				('ri1', 'ses_rev1', 'idle', 4, tc + 11, {'outcome': 'succeeded'}),
			]
			for mid, sid, mt, seq, ts, payload in msgs:
				conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', (mid, sid, mt, seq, ts, ts, json.dumps(payload)))
			parts = [
				('a1', 'ses_par1', 0, 'tool', 'c_sp', tc + 2, {'id': 'c_sp', 'name': 'subagent', 'state': {'content': [{'text': 'Spawned sessionID: ses_rev1', 'type': 'text'}], 'input': {'agent': 'arch-auditor', 'prompt': prompt}, 'metadata': {'sessionID': 'ses_rev1'}, 'status': 'completed'}, 'type': 'tool'}),
				('ra1', 'ses_rev1', 0, 'tool', 'rc1', tc + 5, {'id': 'rc1', 'name': 'shell', 'state': {'content': [{'text': receipt, 'type': 'text'}], 'input': {'command': f'python harness.py arch-review-input {self.harness_h.as_posix()} --package {pkg_rel}'}, 'metadata': {'exit': 0}, 'status': 'completed'}, 'type': 'tool'}),
				('ra1', 'ses_rev1', 1, 'tool', 'rc2', tc + 6, {'id': 'rc2', 'name': 'read', 'state': {'input': {'path': str(self.target_repo / 'mod.py')}, 'status': 'completed'}, 'type': 'tool'}),
				('ra1', 'ses_rev1', 2, 'tool', 'rc3', tc + 7, {'id': 'rc3', 'name': 'read', 'state': {'input': {'path': str(self.client_p / 'client_note.md')}, 'status': 'completed'}, 'type': 'tool'}),
				('ra2', 'ses_rev1', 0, 'text', None, tc + 9, {'text': '{"result":"approved","findings":[]}', 'type': 'text'}),
			]
			for mid, sid, ordn, pt, cid, ts, payload in parts:
				conn.execute('INSERT INTO session_part VALUES (?,?,?,?,?,?,?,?)', (mid, sid, ordn, pt, cid, ts, ts + 1, json.dumps(payload)))
			conn.commit()
		return db
	# @used-by :meth:`PlatformReviewStorageRootTests.test_01_antigravity_primary_and_child_subagent_split_session_and_storage_root()`
	# @used-by :meth:`PlatformReviewStorageRootTests.test_02_codex_review_prover_and_verifier_split_session_and_storage_root()`
	# @used-by :meth:`PlatformReviewStorageRootTests.test_03_opencode_prover_verifier_and_crash_verifier_split_session_and_storage_root()`
	def _seed_package(self, store_root: Path, target_repo: Path, parent_id: str) -> tuple[str, str, dict]:
		pkg = {'schema_version': 1, 'review_mode': 'falsifier', 'subject_kind': 'code_diff', 'parent_id': parent_id, 'target_repo': target_repo.as_posix()}
		raw = (json.dumps(pkg, ensure_ascii=False, sort_keys=True) + '\n').encode('utf-8')
		sha = hashlib.sha256(raw).hexdigest()
		rel = f'\ua616/data/arch-reviews/packages/code_diff-1234567890abcdef-{sha[:16]}.json'
		p = store_root / rel
		p.parent.mkdir(parents=True, exist_ok=True)
		p.write_bytes(raw)
		idx_p = store_root / '\ua616/data/arch-reviews/index.json'
		idx_data = json.loads(idx_p.read_text(encoding='utf-8')) if idx_p.is_file() else {'packages': {}}
		idx_data.setdefault('packages', {})[sha] = {'package': rel, 'state': 'DISPATCHED', 'parent_id': parent_id}
		idx_p.write_text(json.dumps(idx_data), encoding='utf-8')
		return (rel, sha, pkg)
	# @used-by :meth:`unittest.TestCase.setUp()`
	# @used-by :mod:`unittest`
	# @see :meth:`unittest.TestCase.setUp()`
	@override
	def setUp(self) -> None:
		self.tmp = tempfile.TemporaryDirectory()
		self.addCleanup(self.tmp.cleanup)
		self.base = Path(self.tmp.name).resolve()
		self.client_p = self.base / 'projects/client_p'
		self.client_p.mkdir(parents=True)
		(self.client_p / 'client_note.md').write_text('# client\n', encoding='utf-8')
		self.harness_h = self.base / 'projects/harness_h'
		self.target_repo = self.harness_h / '\u2c0f/\u227b/\u2655/\u26ef'
		self.target_repo.mkdir(parents=True)
		(self.target_repo / 'mod.py').write_text('x = 1\n', encoding='utf-8')
		(self.harness_h / 'sibling_secret.txt').write_text('secret\n', encoding='utf-8')
		self.foreign_p = self.base / 'projects/foreign_proj'
		self.foreign_p.mkdir(parents=True)
		(self.foreign_p / 'secret.txt').write_text('foreign\n', encoding='utf-8')
		_git(self.target_repo, 'init', '-b', 'main')
		_git(self.target_repo, 'config', 'user.email', 'test@example.com')
		_git(self.target_repo, 'config', 'user.name', 'Test')
		_git(self.target_repo, 'add', '.')
		_git(self.target_repo, 'commit', '-m', 'init')
	# @used-by :mod:`unittest`
	def test_01_antigravity_primary_and_child_subagent_split_session_and_storage_root(self) -> None:
		pkg_rel_1, _, _ = self._seed_package(self.harness_h, self.target_repo, _TOP_ID)
		pkg_rel_2, _, _ = self._seed_package(self.harness_h, self.target_repo, _CHILD_ID)
		backend = self._seed_ag_backend(pkg_rel_1, pkg_rel_2)
		for par_id, rev_id, pkg_rel in ((_TOP_ID, _REV_1, pkg_rel_1), (_CHILD_ID, _REV_2, pkg_rel_2)):
			proof = AgReviewProver(self.client_p, par_id, rev_id, backend=backend, role='ARCH', storage_root=self.harness_h).run()
			self.assertEqual(self.client_p.as_posix(), proof.get('session_root'))
			self.assertEqual(self.harness_h.as_posix(), proof.get('storage_root'))
			self.assertTrue((self.harness_h / proof['proof']).is_file())
			self.assertTrue((self.harness_h / proof['authored_response']).is_file())
			self.assertFalse((self.client_p / '\ua616').exists())
			ops = {'proof_paths': lambda _n: {'backend_dir': backend, 'instance': None}}
			verified = AgProofVerifier(self.client_p, proof, package=Path(pkg_rel).name, storage_root=self.harness_h, _ops=ops).run()
			self.assertEqual(proof['final_response_sha256'], verified['final_response_sha256'])
			with self.assertRaises(ValueError):
				AgProofVerifier(self.client_p, {**proof, 'storage_root': self.client_p.as_posix()}, package=Path(pkg_rel).name, storage_root=self.harness_h, _ops=ops).run()
	# @used-by :mod:`unittest`
	def test_02_codex_review_prover_and_verifier_split_session_and_storage_root(self) -> None:
		pkg_rel, pkg_sha, _ = self._seed_package(self.harness_h, self.target_repo, _TOP_ID)
		verdict_json = json.dumps({'result': 'approved', 'package': pkg_rel})
		cx_home = self.base / 'codex-home'
		sess = cx_home / 'sessions/2026/12/14'
		sess.mkdir(parents=True, exist_ok=True)
		p_path, c_path = (sess / f'{_TOP_ID}.jsonl', sess / f'{_REV_1}.jsonl')
		prompt = f'Audit {pkg_rel} in {self.harness_h.as_posix()} as independent read-only falsifier.'
		receipt = {'arch_review_input': 1, 'verified': True, 'project_root': self.harness_h.as_posix(), 'package': pkg_rel, 'package_sha256': pkg_sha, 'parent_id': _TOP_ID, 'reviewer_id': _REV_1}
		p_rows = [
			{'type': 'session_meta', 'payload': {'id': _TOP_ID, 'cwd': str(self.client_p), 'source': 'vscode'}},
			{'type': 'turn_context', 'payload': {'model': 'gpt-5-codex', 'effort': 'high', 'cwd': str(self.client_p)}},
			{'type': 'response_item', 'payload': {'type': 'message', 'role': 'user', 'content': [{'type': 'input_text', 'text': 'Audit'}]}},
			{'type': 'response_item', 'payload': {'type': 'function_call', 'name': 'collaboration.spawn_agent', 'call_id': 'sp1', 'arguments': json.dumps({'task_name': 'arch-auditor', 'message': prompt})}},
		]
		c_rows = [
			{'type': 'session_meta', 'payload': {'id': _REV_1, 'cwd': str(self.client_p), 'source': {'subagent': {'thread_spawn': {'parent_thread_id': _TOP_ID, 'agent_path': '/root/arch-auditor'}}}}},
			{'type': 'turn_context', 'payload': {'model': 'gpt-5-codex', 'effort': 'high'}},
			{'type': 'response_item', 'payload': {'type': 'custom_tool_call', 'call_id': 'c1', 'name': 'exec', 'input': f'python harness.py arch-review-input "{self.harness_h}" --package "{pkg_rel}"'}},
			{'type': 'response_item', 'payload': {'type': 'custom_tool_call_output', 'call_id': 'c1', 'output': [{'type': 'input_text', 'text': json.dumps(receipt)}]}},
			{'type': 'response_item', 'payload': {'type': 'function_call', 'call_id': 'c2', 'name': 'read_file', 'arguments': json.dumps({'Path': str(self.target_repo / 'mod.py')})}},
			{'type': 'event_msg', 'payload': {'type': 'task_complete', 'last_agent_message': verdict_json}},
		]
		p_path.write_text('\n'.join((json.dumps(r) for r in p_rows)) + '\n', encoding='utf-8')
		c_path.write_text('\n'.join((json.dumps(r) for r in c_rows)) + '\n', encoding='utf-8')
		with closing(sqlite3.connect(cx_home / 'state_1.sqlite')) as conn:
			conn.execute('CREATE TABLE threads (id TEXT PRIMARY KEY, rollout_path TEXT, agent_path TEXT)')
			conn.execute('INSERT INTO threads VALUES (?,?,?)', (_TOP_ID, str(p_path), None))
			conn.execute('INSERT INTO threads VALUES (?,?,?)', (_REV_1, str(c_path), '/root/arch-auditor'))
			conn.commit()
		proof = CodexReviewProver(self.client_p, _TOP_ID, _REV_1, backend=cx_home, role='ARCH', storage_root=self.harness_h).run()
		self.assertEqual(self.client_p.as_posix(), proof.get('session_root'))
		self.assertEqual(self.harness_h.as_posix(), proof.get('storage_root'))
		self.assertTrue((self.harness_h / proof['proof']).is_file())
		self.assertFalse((self.client_p / '\ua616').exists())
		ops = {'extract_platform_homes': lambda *_a, **_kw: {'C1': str(cx_home)}}
		verified = CodexProofVerifier(self.client_p, proof, package=Path(pkg_rel).name, storage_root=self.harness_h, _ops=ops).run()
		self.assertEqual(proof['final_response_sha256'], verified['final_response_sha256'])
		with self.assertRaises(ValueError):
			CodexProofVerifier(self.client_p, {**proof, 'session_root': self.harness_h.as_posix()}, package=Path(pkg_rel).name, storage_root=self.harness_h, _ops=ops).run()
	# @used-by :mod:`unittest`
	def test_03_opencode_prover_verifier_and_crash_verifier_split_session_and_storage_root(self) -> None:
		pkg_rel, pkg_sha, pkg = self._seed_package(self.harness_h, self.target_repo, 'ses_par1')
		db = self._seed_oc_db(pkg_rel, pkg_sha)
		proof = OcReviewProver(self.client_p, 'ses_par1', 'ses_rev1', backend=db, role='ARCH', storage_root=self.harness_h).run()
		self.assertEqual(self.client_p.as_posix(), proof.get('session_root'))
		self.assertEqual(self.harness_h.as_posix(), proof.get('storage_root'))
		self.assertTrue((self.harness_h / proof['proof']).is_file())
		self.assertFalse((self.client_p / '\ua616').exists())
		ops = {'platform_settings': lambda _name: {'instances': {'OC1': {'enabled': True, 'system_paths': {'db_path': str(db)}}}}}
		verified = OcProofVerifier(self.client_p, proof, package=Path(pkg_rel).name, storage_root=self.harness_h, _ops=ops).run()
		self.assertEqual(proof['final_response_sha256'], verified['final_response_sha256'])
		with self.assertRaises(ValueError):
			OcProofVerifier(self.client_p, {**proof, 'storage_root': self.client_p.as_posix()}, package=Path(pkg_rel).name, storage_root=self.harness_h, _ops=ops).run()
		rejected: list[list[str]] = []
		OpenCodeCrashVerifier.verify_crashed(self.client_p, 'ses_par1', 'ses_rev1', pkg, pkg_rel, pkg_sha, db, None, reject_verdict_fn=lambda texts, *_a: rejected.append(list(texts)), storage_root=self.harness_h)
		self.assertEqual(1, len(rejected))
		inverted: list[list[str]] = []
		OpenCodeCrashVerifier.verify_crashed(self.harness_h, 'ses_par1', 'ses_rev1', pkg, pkg_rel, pkg_sha, db, None, reject_verdict_fn=lambda texts, *_a: inverted.append(list(texts)))
		self.assertEqual(0, len(inverted))
		with closing(sqlite3.connect(db)) as conn:
			conn.execute('INSERT INTO session_part VALUES (?,?,?,?,?,?,?,?)', ('ra1', 'ses_rev1', 3, 'tool', 'rc4', 1797075000012, 1797075000013, json.dumps({'id': 'rc4', 'name': 'read', 'state': {'input': {'path': str(self.foreign_p / 'secret.txt')}, 'status': 'completed'}, 'type': 'tool'})))
			conn.commit()
		rejected_2: list[list[str]] = []
		OpenCodeCrashVerifier.verify_crashed(self.client_p, 'ses_par1', 'ses_rev1', pkg, pkg_rel, pkg_sha, db, None, reject_verdict_fn=lambda texts, *_a: rejected_2.append(list(texts)), storage_root=self.harness_h)
		self.assertEqual(0, len(rejected_2))
if '__main__' == __name__:
	unittest.main()
