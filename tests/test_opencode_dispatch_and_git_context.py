# 2026-12-12 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
import hashlib
import json
import sqlite3
import unittest
from test_agent_tools import TemporaryCase
from Df.Harness.Arch.DispatchAborter import DispatchAborter
from Df.Harness.Arch.Enforcement import Enforcement
from Df.Harness.Arch.ReviewCli import ReviewCli
from Df.Harness.Arch.ReviewIndexRepository import ReviewIndexRepository
from Df.Harness.Arch.ReviewPackageState import ReviewPackageState
from Df.Harness.Git.AgentContextDetector import AgentContextDetector
from Df.Harness.Git.LandingLease import LandingLease
from Df.Harness.Platform.Antigravity.RetryableProofError import RetryableProofError
from Df.Harness.Review.InputReceiptBuilder import InputReceiptBuilder
# 2026-12-12 "Integrate OpenCode into Harness metadata and agent context resolution": https://github.com/dmitry-ai/harness/issues/691
class OpenCodeDispatchAndGitContextTests(TemporaryCase):
	# @used-by :meth:`OpenCodeDispatchAndGitContextTests.test_01_dispatch_aborter_opencode_native_proof_and_valid_verdict_guard()`
	# @used-by :meth:`OpenCodeDispatchAndGitContextTests.test_02_dispatch_aborter_crashed_opencode_fallback_guards()`
	# @used-by :meth:`OpenCodeDispatchAndGitContextTests.test_04_r2_remediations_deadlock_duality_role_spoof_and_hardening()`
	@staticmethod
	def _init_db(db_path: Path) -> sqlite3.Connection:
		db_path.parent.mkdir(parents=True, exist_ok=True)
		conn = sqlite3.connect(db_path)
		conn.execute('CREATE TABLE session_v2 (id TEXT PRIMARY KEY, project_id TEXT, parent_id TEXT, directory TEXT, title TEXT, version TEXT, agent TEXT, model TEXT, tokens_input INTEGER DEFAULT 0, tokens_output INTEGER DEFAULT 0, tokens_reasoning INTEGER DEFAULT 0, tokens_cache_read INTEGER DEFAULT 0, tokens_cache_write INTEGER DEFAULT 0, time_created INTEGER, time_updated INTEGER, time_busy INTEGER, time_idle INTEGER, idle_outcome TEXT)')
		conn.execute('CREATE TABLE session_message (id TEXT PRIMARY KEY, session_id TEXT, type TEXT, seq INTEGER, time_created INTEGER, time_updated INTEGER, data TEXT)')
		conn.execute('CREATE TABLE session_part (message_id TEXT, session_id TEXT, ordinal INTEGER, type TEXT, call_id TEXT, time_created INTEGER, time_updated INTEGER, data TEXT, PRIMARY KEY (message_id, ordinal))')
		conn.execute('CREATE TABLE job (id TEXT PRIMARY KEY, session_id TEXT, kind TEXT, status TEXT)')
		return conn
	# @used-by :meth:`OpenCodeDispatchAndGitContextTests.test_01_dispatch_aborter_opencode_native_proof_and_valid_verdict_guard()`
	# @used-by :meth:`OpenCodeDispatchAndGitContextTests.test_02_dispatch_aborter_crashed_opencode_fallback_guards()`
	# @used-by :meth:`OpenCodeDispatchAndGitContextTests.test_04_r2_remediations_deadlock_duality_role_spoof_and_hardening()`
	@staticmethod
	def _put_session(conn: sqlite3.Connection, sid: str, directory: str, *, parent_id: str | None=None, agent: str='build', busy: int | None=None, idle: int | None=1797075100000, outcome: str | None='succeeded') -> None:
		mod_s = json.dumps({'id': 'gemini-4-neon', 'providerID': 'google-ai-plan', 'variant': 'high'})
		conn.execute('INSERT INTO session_v2 VALUES (?,?,?,?,?,?,?,?,0,0,0,0,0,?,?,?,?,?)', (sid, 'proj1', parent_id, directory, 't', '2.5.1', agent, mod_s, 1797075000000, 1797075100000, busy, idle, outcome))
	# @used-by :meth:`OpenCodeDispatchAndGitContextTests.test_01_dispatch_aborter_opencode_native_proof_and_valid_verdict_guard()`
	# @used-by :meth:`OpenCodeDispatchAndGitContextTests.test_02_dispatch_aborter_crashed_opencode_fallback_guards()`
	# @used-by :meth:`OpenCodeDispatchAndGitContextTests.test_03_agent_context_detector_landing_lease_enforcement_and_review_input_env()`
	# @used-by :meth:`OpenCodeDispatchAndGitContextTests.test_04_r2_remediations_deadlock_duality_role_spoof_and_hardening()`
	def _seed_dispatched_package(self, proj: Path, parent_id: str, suffix: str) -> tuple[str, str, dict]:
		pkg_dir = ReviewIndexRepository.arch_dir(proj) / 'packages'
		pkg_dir.mkdir(parents=True, exist_ok=True)
		pkg = {'declared_patterns': ['Adapter'], 'issue_url': 'https://github.com/dmitry-ai/harness/issues/691', 'parent_id': parent_id, 'review_mode': 'falsifier', 'schema_version': 1, 'spec_validation': {'idiom_exceptions': [], 'issues': [], 'participants': ['OpenCodeCrashVerifier'], 'patterns': ['Adapter'], 'specs': [{'category': 'Structural', 'pattern': 'Adapter'}], 'valid': True}, 'subject_kind': 'code_diff', 'subject_sha256': hashlib.sha256(suffix.encode()).hexdigest()}
		raw = (json.dumps(pkg, indent=2) + '\n').encode('utf-8')
		pkg_sha = hashlib.sha256(raw).hexdigest()
		pkg_rel = f'\ua616/data/arch-reviews/packages/code_diff-{suffix}-{pkg_sha[:16]}.json'
		(proj / pkg_rel).write_bytes(raw)
		# @used-by :meth:`OpenCodeDispatchAndGitContextTests._seed_dispatched_package()`
		def _seed(idx: dict) -> tuple[None, bool]:
			idx.setdefault('packages', {})[pkg_sha] = {'issue_url': pkg['issue_url'], 'package': pkg_rel, 'package_sha256': pkg_sha, 'parent_id': parent_id, 'state': ReviewPackageState.DISPATCHED, 'subject_kind': 'code_diff', 'subject_sha256': pkg['subject_sha256']}
			return (None, True)
		ReviewIndexRepository.locked_update(proj, _seed)
		return (pkg_rel, pkg_sha, pkg)
	# @used-by :mod:`unittest`
	def test_01_dispatch_aborter_opencode_native_proof_and_valid_verdict_guard(self):
		proj = (self.root / 'proj1').resolve()
		proj.mkdir()
		db = self.root / 'oc1/opencode.db'
		conn = self._init_db(db)
		try:
			self._put_session(conn, 'ses_Par1', proj.as_posix())
			self._put_session(conn, 'ses_RevOk', proj.as_posix(), parent_id='ses_Par1', agent='arch-auditor')
			self._put_session(conn, 'ses_RevVerdict', proj.as_posix(), parent_id='ses_Par1', agent='arch-auditor')
			pkg_rel, pkg_sha, pkg = self._seed_dispatched_package(proj, 'ses_Par1', 'p1')
			valid_verdict = json.dumps({'declared_patterns': ['Adapter'], 'findings': [{'description': 'Need fix', 'id': 'F1', 'rule_id': 'arch-2:contract_mismatch', 'severity': 'significant', 'status': 'open', 'symbol': 'X', 'target': 'scripts/Df/Harness/Arch/DispatchAborter.py', 'violation_class': 'other'}], 'package': pkg_rel, 'package_sha256': pkg_sha, 'pattern_checks': [{'category': 'Structural', 'evidence': 'Checked', 'outcome': 'grounded', 'overengineering_risk': 'low', 'participants_verified': True, 'pattern': 'Adapter'}], 'result': 'needs_changes', 'review_mode': 'falsifier', 'schema_version': 1, 'subject_kind': 'code_diff', 'subject_sha256': pkg['subject_sha256'], 'summary': 'Needs changes'})
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('m1', 'ses_RevVerdict', 'assistant', 1, 1797075010000, 1797075011000, json.dumps({'finish': 'stop'})))
			conn.execute('INSERT INTO session_part VALUES (?,?,?,?,?,?,?,?)', ('m1', 'ses_RevVerdict', 0, 'text', None, 1797075010000, 1797075010000, json.dumps({'text': valid_verdict, 'type': 'text'})))
			conn.commit()
		finally:
			conn.close()
		bad_proof = {'agent_name': 'arch-auditor', 'executor_metadata': {'role': 'ARCH'}, 'final_response': 'garbled', 'native_log': str(db), 'parent_id': 'ses_Par1', 'review_inputs': [{'package': pkg_rel, 'package_sha256': pkg_sha}], 'reviewer_id': 'ses_RevVerdict', 'surface': 'opencode-ui'}
		with self.assertRaises(ValueError):
			DispatchAborter(proj, proof_fn=lambda *a, **k: bad_proof).abort(pkg_rel, parent_id='ses_Par1', reviewer_id='ses_RevVerdict', reason='provider timeout')
		spoof_proof = {**bad_proof, 'agent_name': 'af-worker', 'reviewer_id': 'ses_RevOk'}
		with self.assertRaises(ValueError):
			DispatchAborter(proj, proof_fn=lambda *a, **k: spoof_proof).abort(pkg_rel, parent_id='ses_Par1', reviewer_id='ses_RevOk', reason='spoof')
		ok_proof = {**bad_proof, 'reviewer_id': 'ses_RevOk'}
		res = DispatchAborter(proj, proof_fn=lambda *a, **k: ok_proof).abort(pkg_rel, parent_id='ses_Par1', reviewer_id='ses_RevOk', reason='truncated output')
		self.assertTrue(res['aborted'])
		self.assertEqual(res['evidence_mode'], 'native_proof')
	# @used-by :mod:`unittest`
	def test_02_dispatch_aborter_crashed_opencode_fallback_guards(self):
		proj = (self.root / 'proj2').resolve()
		proj.mkdir()
		db = self.root / 'oc2/data/opencode/opencode.db'
		pkg_rel, pkg_sha, _ = self._seed_dispatched_package(proj, 'ses_Par2', 'p2')
		pkg_name = Path(pkg_rel).name
		conn = self._init_db(db)
		try:
			self._put_session(conn, 'ses_Par2', proj.as_posix())
			self._put_session(conn, 'ses_RevCrash', proj.as_posix(), parent_id='ses_Par2', agent='arch-auditor', busy=100, idle=200, outcome='failed')
			self._put_session(conn, 'ses_RevLive', proj.as_posix(), parent_id='ses_Par2', agent='arch-auditor', busy=300, idle=200, outcome=None)
			self._put_session(conn, 'ses_RevWrongPkg', proj.as_posix(), parent_id='ses_Par2', agent='arch-auditor', busy=100, idle=200, outcome='failed')
			self._put_session(conn, 'ses_RevNonArch', proj.as_posix(), parent_id='ses_Par2', agent='af-worker', busy=100, idle=200, outcome='failed')
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('pm1', 'ses_Par2', 'assistant', 1, 100, 100, json.dumps({'finish': 'tool-calls'})))
			for idx, (cid, agent, prompt) in enumerate((('ses_RevCrash', 'arch-auditor', f'Audit {pkg_name}'), ('ses_RevLive', 'arch-auditor', f'Audit {pkg_name}'), ('ses_RevWrongPkg', 'arch-auditor', 'Audit other-package.json'), ('ses_RevNonArch', 'af-worker', f'Audit {pkg_name}'))):
				conn.execute('INSERT INTO session_part VALUES (?,?,?,?,?,?,?,?)', ('pm1', 'ses_Par2', idx, 'tool', f'c{idx}', 100, 100, json.dumps({'name': 'subagent', 'state': {'input': {'agent': agent, 'prompt': prompt}, 'metadata': {'sessionID': cid}, 'status': 'completed'}, 'type': 'tool'})))
			conn.commit()
		finally:
			conn.close()
		fail_proof = lambda *a, **k: (_ for _ in ()).throw(ValueError('no final assistant response'))
		with mock.patch('Df.Harness.Meta.MetricsSummarizer.MetricsSummarizer.resolve_target', return_value=('opencode', db, 'A6.O')):
			with self.assertRaises(RetryableProofError):
				DispatchAborter(proj, proof_fn=fail_proof).abort(pkg_rel, parent_id='ses_Par2', reviewer_id='ses_RevLive', reason='still live', platform='opencode')
			with self.assertRaises(ValueError):
				DispatchAborter(proj, proof_fn=fail_proof).abort(pkg_rel, parent_id='ses_Par2', reviewer_id='ses_RevWrongPkg', reason='wrong pkg', platform='opencode')
			with self.assertRaises(ValueError):
				DispatchAborter(proj, proof_fn=fail_proof).abort(pkg_rel, parent_id='ses_Par2', reviewer_id='ses_RevNonArch', reason='wrong role', platform='opencode')
			res = DispatchAborter(proj, proof_fn=fail_proof).abort(pkg_rel, parent_id='ses_Par2', reviewer_id='ses_RevCrash', reason='crashed', platform='opencode')
		self.assertTrue(res['aborted'])
		self.assertEqual(res['evidence_mode'], 'crashed_trace')
	# @used-by :mod:`unittest`
	def test_03_agent_context_detector_landing_lease_enforcement_and_review_input_env(self):
		self.assertTrue(AgentContextDetector(env={'OPENCODE_SESSION_ID': 'ses_Abc123'}, ancestor_names=[]).detect())
		self.assertTrue(AgentContextDetector(env={'OPENCODE_INSTANCE': 'A6.O'}, ancestor_names=[]).detect())
		self.assertTrue(AgentContextDetector(env={'OPENCODE_ACCOUNT': 'A6'}, ancestor_names=[]).detect())
		self.assertTrue(AgentContextDetector(env={}, ancestor_names=['opencode.exe']).detect())
		self.assertTrue(AgentContextDetector(env={}, ancestor_names=['opencode-cli.exe']).detect())
		self.assertFalse(AgentContextDetector(env={}, ancestor_names=['pwsh.exe']).detect())
		clean_env = {'OPENCODE_SESSION_ID': 'ses_EnvOnly99'}
		with mock.patch.dict('os.environ', clean_env, clear=True):
			# 2026-12-14 "Complete cross-repo arch Evaluator scoping and retire BoundWorkspaceResolver": https://github.com/dmitry-ai/harness/issues/725
			self.assertIn('ses_envonly99', Enforcement._Enforcement__resolve_commit_cids(None, repo_root=self.root))
			lease = LandingLease(self.root, leases_dir=self.root / 'leases')
			self.assertTrue(lease.status()['owner'].startswith('ses_EnvOnly9') if 'owner' in lease.status() else lease.acquire()['owner'].startswith('ses_EnvOnly9'))
			proj = (self.root / 'proj3').resolve()
			proj.mkdir()
			pkg_rel, _, _ = self._seed_dispatched_package(proj, 'ses_Par3', 'p3')
			cli_in = ReviewCli._ReviewCli__exec_arch_review_input(SimpleNamespace(package=pkg_rel, parent=None, project=proj, reviewer=None))
			self.assertEqual(cli_in['reviewer_id'], 'ses_EnvOnly99')
			fake_pkg = {'claims': [], 'evidence_inputs': [], 'job_id': 'j1', 'kb_inputs': [], 'parent_id': 'ses_Par3', 'requests': [], 'response': {'text': 'hi'}, 'risk': 'significant'}
			rev_in = InputReceiptBuilder(proj, pkg_rel, package_reader=lambda *a: fake_pkg).build()
			self.assertEqual(rev_in['reviewer_id'], 'ses_EnvOnly99')
	# @used-by :mod:`unittest`
	def test_04_r2_remediations_deadlock_duality_role_spoof_and_hardening(self):
		from Df.Harness.Arch.OpenCodeCrashVerifier import OpenCodeCrashVerifier
		proj = (self.root / 'proj4').resolve()
		proj.mkdir()
		db = self.root / 'oc4/data/opencode/opencode.db'
		pkg_rel, pkg_sha, pkg = self._seed_dispatched_package(proj, 'ses_Par4', 'p4')
		pkg_name = Path(pkg_rel).name
		valid_verdict = json.dumps({'declared_patterns': ['Adapter'], 'findings': [{'description': 'Fix', 'id': 'F1', 'rule_id': 'arch-2:contract_mismatch', 'severity': 'significant', 'status': 'open', 'symbol': 'X', 'target': 'scripts/Df/Harness/Arch/DispatchAborter.py', 'violation_class': 'other'}], 'package': pkg_rel, 'package_sha256': pkg_sha, 'pattern_checks': [{'category': 'Structural', 'evidence': 'ok', 'outcome': 'grounded', 'overengineering_risk': 'low', 'participants_verified': True, 'pattern': 'Adapter'}], 'result': 'needs_changes', 'review_mode': 'falsifier', 'schema_version': 1, 'subject_kind': 'code_diff', 'subject_sha256': pkg['subject_sha256'], 'summary': 'Needs changes'})
		receipt = json.dumps({'arch_review_input': 1, 'package': pkg_rel, 'package_sha256': pkg_sha, 'parent_id': 'ses_Par4', 'project_root': proj.as_posix(), 'reviewer_id': 'ses_RevWithReceipt', 'verified': True})
		conn = self._init_db(db)
		try:
			self._put_session(conn, 'ses_Par4', proj.as_posix())
			self._put_session(conn, 'ses_RevNoReceipt', proj.as_posix(), parent_id='ses_Par4', agent='arch-auditor', busy=100, idle=200, outcome='succeeded')
			self._put_session(conn, 'ses_RevWithReceipt', proj.as_posix(), parent_id='ses_Par4', agent='arch-auditor', busy=100, idle=200, outcome='succeeded')
			self._put_session(conn, 'ses_RevSpoofSess', proj.as_posix(), parent_id='ses_Par4', agent='general', busy=100, idle=200, outcome='failed')
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('pm4', 'ses_Par4', 'assistant', 1, 100, 100, json.dumps({'finish': 'tool-calls'})))
			for idx, cid in enumerate(('ses_RevNoReceipt', 'ses_RevWithReceipt', 'ses_RevSpoofSess')):
				conn.execute('INSERT INTO session_part VALUES (?,?,?,?,?,?,?,?)', ('pm4', 'ses_Par4', idx, 'tool', f'c{idx}', 100, 100, json.dumps({'name': 'subagent', 'state': {'input': {'agent': 'arch-auditor', 'prompt': f'Audit {pkg_name}'}, 'metadata': {'sessionID': cid}, 'status': 'completed'}, 'type': 'tool'})))
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('m_nr', 'ses_RevNoReceipt', 'assistant', 1, 110, 120, json.dumps({'finish': 'stop'})))
			conn.execute('INSERT INTO session_part VALUES (?,?,?,?,?,?,?,?)', ('m_nr', 'ses_RevNoReceipt', 0, 'text', None, 110, 110, json.dumps({'text': valid_verdict, 'type': 'text'})))
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('m_wr', 'ses_RevWithReceipt', 'assistant', 1, 110, 120, json.dumps({'finish': 'stop'})))
			conn.execute('INSERT INTO session_part VALUES (?,?,?,?,?,?,?,?)', ('m_wr', 'ses_RevWithReceipt', 0, 'tool', 'sh1', 110, 110, json.dumps({'name': 'shell', 'state': {'input': {'command': f'python harness.py arch-review-input --package {pkg_name}'}, 'metadata': {'exit': 0}, 'output': receipt, 'status': 'completed'}, 'type': 'tool'})))
			conn.execute('INSERT INTO session_part VALUES (?,?,?,?,?,?,?,?)', ('m_wr', 'ses_RevWithReceipt', 1, 'text', None, 115, 115, '{malformed json'))
			conn.execute('INSERT INTO session_part VALUES (?,?,?,?,?,?,?,?)', ('m_wr', 'ses_RevWithReceipt', 2, 'text', None, 116, 116, json.dumps({'text': valid_verdict, 'type': 'text'})))
			conn.commit()
		finally:
			conn.close()
		self.assertEqual(OpenCodeCrashVerifier.extract_response_texts(db, 'ses_RevWithReceipt'), [valid_verdict])
		fail_proof = lambda *a, **k: (_ for _ in ()).throw(ValueError('proof failed'))
		with mock.patch('Df.Harness.Meta.MetricsSummarizer.MetricsSummarizer.resolve_target', return_value=(None, db, 'A6.O')):
			with self.assertRaises(ValueError):
				DispatchAborter(proj, proof_fn=fail_proof).abort(pkg_rel, parent_id='ses_Par4', reviewer_id='ses_RevSpoofSess', reason='spoof')
			with self.assertRaises(ValueError):
				DispatchAborter(proj, proof_fn=fail_proof).abort(pkg_rel, parent_id='ses_Par4', reviewer_id='ses_revwithreceipt', reason='has valid receipt+verdict')
			res = DispatchAborter(proj, proof_fn=fail_proof).abort(pkg_rel, parent_id='ses_Par4', reviewer_id='ses_revnoreceipt', reason='missing review-input receipt')
		self.assertTrue(res['aborted'])
		self.assertEqual(res['evidence_mode'], 'crashed_trace')
if '__main__' == __name__:
	unittest.main()
