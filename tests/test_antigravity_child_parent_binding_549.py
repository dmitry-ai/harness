# 2026-12-05 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-05 "Allow child subagent parent binding in Antigravity ReviewProver": https://github.com/dmitry-ai/harness/issues/549
from __future__ import annotations
from pathlib import Path
from typing import override
from unittest.mock import patch
import hashlib
import json
import sqlite3
import sys
import tempfile
import unittest
import uuid
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
TESTS = WT_ROOT / 'tests'
for _p in (str(SCRIPTS), str(TESTS)):
	if _p not in sys.path:
		sys.path.insert(0, _p)
from Df.Harness.Arch.ReviewStore import ReviewStore
from agent_tools.platforms import antigravity
from test_continuation_binding import wire
SPEC = '- **Pattern:** Specification\n- **Category:** Behavioral\n- **Intent:** Verify parent binding eligibility.\n- **Participants:** `ParentBindingSpecification`, `ReviewProver`\n- **Collaboration:** Prover delegates binding checks.\n- **Consequences:** Symmetrical admission.\n'
# @used-by :meth:`AntigravityChildParentBindingTests._seed_conv_db()`
def _user_step_payload(text: str) -> bytes:
	return wire(19, wire(2, text.encode('utf-8')))
class AntigravityChildParentBindingTests(unittest.TestCase):
	# @used-by :meth:`unittest.TestCase.setUp()`
	# @used-by :mod:`unittest`
	# @see :meth:`unittest.TestCase.setUp()`
	@override
	def setUp(self) -> None:
		self.tmp = tempfile.TemporaryDirectory()
		self.addCleanup(self.tmp.cleanup)
		self.root = Path(self.tmp.name).resolve()
		self.proj = self.root / 'proj'
		self.other = self.root / 'other_proj'
		self.proj.mkdir()
		self.other.mkdir()
		self.backend = self.root / 'ag-home/.gemini/antigravity'
		(self.backend / 'conversations').mkdir(parents=True)
		self.top_id = str(uuid.uuid4())
		self.child_id = str(uuid.uuid4())
		self.mid_id = str(uuid.uuid4())
		self.grand_id = str(uuid.uuid4())
	# @used-by :meth:`AntigravityChildParentBindingTests.test_01_child_subagent_arch_prepare_and_record_review_roundtrip()`
	# @used-by :meth:`AntigravityChildParentBindingTests.test_02_multi_hop_ancestor_chain_binds_cleanly()`
	# @used-by :meth:`AntigravityChildParentBindingTests.test_03_fail_closed_on_foreign_ancestor_mismatched_workspace_cycle_and_empty_top_level()`
	# @used-by :meth:`AntigravityChildParentBindingTests.test_04_r1_fixes_cli_symmetry_upwork_workspace_guard_and_null_payload_ancestor()`
	def _seed_conv_db(self, cid: str, *, user_text: str | None=None, final_step: int | None=None) -> None:
		db = self.backend / 'conversations' / f'{cid}.db'
		conn = sqlite3.connect(db)
		try:
			conn.execute('CREATE TABLE IF NOT EXISTS steps(idx INTEGER,step_type INTEGER,status INTEGER,step_format INTEGER,step_payload BLOB,metadata BLOB)')
			conn.execute('DELETE FROM steps')
			if None is not user_text:
				conn.execute('INSERT INTO steps VALUES(0,14,3,0,?,NULL)', (_user_step_payload(user_text),))
			if None is not final_step:
				conn.execute('INSERT INTO steps VALUES(?,15,3,0,NULL,NULL)', (final_step,))
			conn.commit()
		finally:
			conn.close()
	# @used-by :meth:`AntigravityChildParentBindingTests.test_01_child_subagent_arch_prepare_and_record_review_roundtrip()`
	# @used-by :meth:`AntigravityChildParentBindingTests.test_02_multi_hop_ancestor_chain_binds_cleanly()`
	# @used-by :meth:`AntigravityChildParentBindingTests.test_03_fail_closed_on_foreign_ancestor_mismatched_workspace_cycle_and_empty_top_level()`
	# @used-by :meth:`AntigravityChildParentBindingTests.test_04_r1_fixes_cli_symmetry_upwork_workspace_guard_and_null_payload_ancestor()`
	def _seed_summaries(self, rows: list[tuple[str, str, str, list[str]]]) -> None:
		conn = sqlite3.connect(self.backend / 'conversation_summaries.db')
		try:
			conn.execute('CREATE TABLE IF NOT EXISTS conversation_summaries(conversation_id TEXT,parent_conversation_id TEXT,agent_name TEXT,workspace_uris TEXT)')
			conn.execute('DELETE FROM conversation_summaries')
			for cid, pid, agent, uris in rows:
				conn.execute('INSERT INTO conversation_summaries VALUES(?,?,?,?)', (cid, pid, agent, json.dumps(uris)))
			conn.commit()
		finally:
			conn.close()
	# @used-by :meth:`AntigravityChildParentBindingTests.test_01_child_subagent_arch_prepare_and_record_review_roundtrip()`
	# @used-by :meth:`AntigravityChildParentBindingTests.test_02_multi_hop_ancestor_chain_binds_cleanly()`
	# @used-by :meth:`AntigravityChildParentBindingTests.test_03_fail_closed_on_foreign_ancestor_mismatched_workspace_cycle_and_empty_top_level()`
	# @used-by :meth:`AntigravityChildParentBindingTests.test_04_r1_fixes_cli_symmetry_upwork_workspace_guard_and_null_payload_ancestor()`
	def _write_transcript(self, cid: str, rows: list[dict]) -> None:
		log = self.backend / 'brain' / cid / '.system_generated/logs/transcript_full.jsonl'
		log.parent.mkdir(parents=True, exist_ok=True)
		log.write_text('\n'.join((json.dumps(r, ensure_ascii=False) for r in rows)) + '\n', encoding='utf-8')
	# @used-by :mod:`unittest`
	def test_01_child_subagent_arch_prepare_and_record_review_roundtrip(self) -> None:
		self._seed_summaries([
			(self.top_id, '', '', [self.proj.as_uri()]),
			(self.child_id, self.top_id, 'self', [self.proj.as_uri()]),
			(self.grand_id, self.child_id, 'arch-auditor', [self.proj.as_uri()]),
		])
		self._seed_conv_db(self.top_id, user_text='Finish phase 4')
		self._write_transcript(self.top_id, [{'step_index': 0, 'type': 'USER_INPUT', 'content': 'Finish phase 4'}])
		self._seed_conv_db(self.child_id)
		self._write_transcript(self.child_id, [{'step_index': 0, 'type': 'SYSTEM_MESSAGE', 'content': 'Audit design for issue 549'}])
		prep = ReviewStore.prepare_package(self.proj, self.child_id, kind='design', spec_text=SPEC, platform='antigravity', backend=self.backend)
		prompt = f"Audit frozen package {prep['package']} read-only."
		verdict = {'schema_version': 1, 'review_mode': 'falsifier', 'package': prep['package'], 'package_sha256': prep['package_sha256'], 'result': 'approved', 'summary': 'Verified.', 'pattern_checks': [{'pattern': 'Specification', 'category': 'Behavioral', 'participants_verified': True, 'overengineering_risk': 'low', 'outcome': 'grounded', 'evidence': 'Checked.'}], 'findings': []}
		verdict_txt = json.dumps(verdict, ensure_ascii=False)
		self._write_transcript(self.child_id, [
			{'step_index': 0, 'type': 'SYSTEM_MESSAGE', 'content': 'Audit design for issue 549'},
			{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'invoke_subagent', 'args': {'TypeName': 'arch-auditor', 'Model': 'inherit', 'Prompt': prompt}}]},
		])
		self._write_transcript(self.grand_id, [
			{'step_index': 0, 'type': 'SYSTEM_MESSAGE', 'content': prompt},
			{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'content': verdict_txt},
		])
		self._seed_conv_db(self.grand_id, final_step=1)
		proof = antigravity.native_review_proof(self.proj, self.child_id, self.grand_id, backend=self.backend, role='ARCH', write=True)
		self.assertEqual('completed', proof['status'])
		with patch.object(antigravity, '_default_platform_paths', return_value={'backend_dir': str(self.backend)}):
			verified = antigravity.verify_native_proof(self.proj, proof, package=prep['package'])
		self.assertEqual(hashlib.sha256(verdict_txt.encode('utf-8')).hexdigest(), verified['final_response_sha256'])
		rec = ReviewStore(self.proj, auth_fn=lambda *_a, **_kw: proof).record_review(verdict_txt.encode('utf-8'), parent_id=self.child_id, reviewer_id=self.grand_id)
		self.assertEqual('approved', rec['result'])
	# @used-by :mod:`unittest`
	def test_02_multi_hop_ancestor_chain_binds_cleanly(self) -> None:
		self._seed_summaries([
			(self.top_id, '', '', [self.proj.as_uri()]),
			(self.mid_id, self.top_id, 'self', [self.proj.as_uri()]),
			(self.child_id, self.mid_id, 'self', [self.proj.as_uri()]),
			(self.grand_id, self.child_id, 'arch-auditor', [self.proj.as_uri()]),
		])
		self._seed_conv_db(self.top_id, user_text='Start work')
		self._write_transcript(self.top_id, [{'step_index': 0, 'type': 'USER_INPUT', 'content': 'Start work'}])
		self._seed_conv_db(self.mid_id)
		self._write_transcript(self.mid_id, [{'step_index': 0, 'type': 'SYSTEM_MESSAGE', 'content': 'Delegate to child'}])
		self._seed_conv_db(self.child_id)
		prompt = 'Review nested design package'
		self._write_transcript(self.child_id, [
			{'step_index': 0, 'type': 'SYSTEM_MESSAGE', 'content': 'Nested child task'},
			{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'invoke_subagent', 'args': {'TypeName': 'arch-auditor', 'Model': 'inherit', 'Prompt': prompt}}]},
		])
		self._write_transcript(self.grand_id, [
			{'step_index': 0, 'type': 'SYSTEM_MESSAGE', 'content': prompt},
			{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'content': '{"result":"approved"}'},
		])
		self._seed_conv_db(self.grand_id, final_step=1)
		proof = antigravity.native_review_proof(self.proj, self.child_id, self.grand_id, backend=self.backend, role='ARCH', write=False)
		self.assertEqual('completed', proof['status'])
	# @used-by :mod:`unittest`
	def test_03_fail_closed_on_foreign_ancestor_mismatched_workspace_cycle_and_empty_top_level(self) -> None:
		prompt = 'Audit package'
		self._seed_conv_db(self.top_id, user_text='Foreign task')
		self._write_transcript(self.top_id, [{'step_index': 0, 'type': 'USER_INPUT', 'content': 'Foreign task'}])
		self._seed_conv_db(self.child_id)
		self._write_transcript(self.child_id, [
			{'step_index': 0, 'type': 'SYSTEM_MESSAGE', 'content': 'Child prompt'},
			{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'invoke_subagent', 'args': {'TypeName': 'arch-auditor', 'Model': 'inherit', 'Prompt': prompt}}]},
		])
		self._write_transcript(self.grand_id, [
			{'step_index': 0, 'type': 'SYSTEM_MESSAGE', 'content': prompt},
			{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'content': 'ok'},
		])
		self._seed_conv_db(self.grand_id, final_step=1)
		self._seed_summaries([(self.top_id, '', '', [self.other.as_uri()]), (self.child_id, self.top_id, 'self', [self.proj.as_uri()]), (self.grand_id, self.child_id, 'arch-auditor', [self.proj.as_uri()])])
		with self.assertRaises(ValueError):
			ReviewStore.prepare_package(self.proj, self.child_id, kind='design', spec_text=SPEC, platform='antigravity', backend=self.backend)
		with self.assertRaises(ValueError):
			antigravity.native_review_proof(self.proj, self.child_id, self.grand_id, backend=self.backend, role='ARCH', write=False)
		self._seed_summaries([(self.top_id, '', '', [self.proj.as_uri()]), (self.child_id, self.top_id, 'self', [self.other.as_uri()]), (self.grand_id, self.child_id, 'arch-auditor', [self.other.as_uri()])])
		with self.assertRaises(ValueError):
			antigravity.native_review_proof(self.proj, self.child_id, self.grand_id, backend=self.backend, role='ARCH', write=False)
		self._seed_summaries([(self.mid_id, self.child_id, 'self', [self.proj.as_uri()]), (self.child_id, self.mid_id, 'self', [self.proj.as_uri()]), (self.grand_id, self.child_id, 'arch-auditor', [self.proj.as_uri()])])
		with self.assertRaises(ValueError):
			antigravity.native_review_proof(self.proj, self.child_id, self.grand_id, backend=self.backend, role='ARCH', write=False)
		self._seed_summaries([(self.child_id, '', '', [self.proj.as_uri()]), (self.grand_id, self.child_id, 'arch-auditor', [self.proj.as_uri()])])
		with self.assertRaises(ValueError):
			antigravity.native_review_proof(self.proj, self.child_id, self.grand_id, backend=self.backend, role='ARCH', write=False)
	# @used-by :mod:`unittest`
	def test_04_r1_fixes_cli_symmetry_upwork_workspace_guard_and_null_payload_ancestor(self) -> None:
		from Df.Harness.Upwork.CliRunner import CliRunner as UpworkCliRunner
		from Df.Harness.lib.ag_inputs import dfh_antigravity_paths
		prompt = 'Audit package'
		conn = sqlite3.connect(self.backend / 'conversations' / f'{self.top_id}.db')
		try:
			conn.execute('CREATE TABLE IF NOT EXISTS steps(idx INTEGER,step_type INTEGER,status INTEGER,step_format INTEGER,step_payload BLOB,metadata BLOB)')
			conn.execute('DELETE FROM steps')
			conn.execute('INSERT INTO steps VALUES(0,14,3,0,NULL,NULL)')
			conn.commit()
		finally:
			conn.close()
		self._write_transcript(self.top_id, [{'step_index': 0, 'type': 'USER_INPUT', 'content': 'Top prompt in transcript'}])
		self._seed_conv_db(self.child_id)
		self._write_transcript(self.child_id, [{'step_index': 0, 'type': 'SYSTEM_MESSAGE', 'content': 'Child prompt'}, {'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'invoke_subagent', 'args': {'TypeName': 'arch-auditor', 'Model': 'inherit', 'Prompt': prompt}}]}])
		self._write_transcript(self.grand_id, [{'step_index': 0, 'type': 'SYSTEM_MESSAGE', 'content': prompt}, {'step_index': 1, 'type': 'PLANNER_RESPONSE', 'content': 'ok'}])
		self._seed_conv_db(self.grand_id, final_step=1)
		self._seed_summaries([(self.top_id, '', '', [self.proj.as_uri()]), (self.child_id, self.top_id, 'self', [self.proj.as_uri()]), (self.grand_id, self.child_id, 'arch-auditor', [self.proj.as_uri()])])
		proof = antigravity.native_review_proof(self.proj, self.child_id, self.grand_id, backend=self.backend, role='ARCH', write=False)
		self.assertEqual('completed', proof['status'])
		upw_proj = self.root / 'upw_proj'
		(upw_proj / '\ua616').mkdir(parents=True)
		(upw_proj / '\ua616/project.json').write_text(json.dumps({'job_id': '~029999999999'}), encoding='utf-8')
		self._write_transcript(self.top_id, [{'step_index': 0, 'type': 'USER_INPUT', 'content': '/upwork-init https://upwork.com/jobs/~029999999999'}])
		self._write_transcript(self.child_id, [{'step_index': 0, 'type': 'SYSTEM_MESSAGE', 'content': '/upwork-init https://upwork.com/jobs/~029999999999'}, {'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'invoke_subagent', 'args': {'TypeName': 'arch-auditor', 'Model': 'inherit', 'Prompt': prompt}}]}])
		for bad_uris in ([], [self.other.as_uri()]):
			self._seed_summaries([(self.top_id, '', '', [upw_proj.as_uri()]), (self.child_id, self.top_id, 'self', bad_uris), (self.grand_id, self.child_id, 'arch-auditor', [upw_proj.as_uri()])])
			with self.assertRaises(ValueError):
				antigravity.native_review_proof(upw_proj, self.child_id, self.grand_id, backend=self.backend, role='ARCH', write=False)
		self._seed_summaries([(self.top_id, '', '', [self.other.as_uri()]), (self.child_id, self.top_id, 'self', [self.proj.as_uri()])])
		spec_p = self.root / 'spec549.md'
		spec_p.write_text(SPEC, encoding='utf-8')
		ag_paths = dfh_antigravity_paths(backend=self.backend)
		with patch('Df.Harness.Platform.Antigravity.ParentBindingSpecification.dfh_antigravity_paths', return_value=ag_paths):
			self.assertEqual(1, UpworkCliRunner.main(['arch-prepare', str(self.proj), '--parent', self.child_id, '--kind', 'design', '--spec-file', str(spec_p)]))
			self.assertEqual(1, UpworkCliRunner.main(['arch-prepare', str(self.proj), '--parent', self.child_id, '--kind', 'design', '--spec-file', str(spec_p), '--instance', 'A6']))
if '__main__' == __name__:
	unittest.main()