# 2026-12-22 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-22 "Implement ReviewerIsolationPreToolGate and Tier-0 anti-strawman enforcement": https://github.com/dmitry-ai/harness/issues/816
from __future__ import annotations
from contextlib import closing
from pathlib import Path
import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
_WT = Path(__file__).resolve().parents[1]
_SCRIPTS = _WT / 'scripts'
if str(_SCRIPTS) not in sys.path:
	sys.path.insert(0, str(_SCRIPTS))
# @used-by :meth:`ArchM92Wt2IsolationGateTests.test_01_reviewer_isolation_pretool_gate_sqlite_identity_and_cross_repo_roots()`
# @used-by :meth:`ArchM92Wt2IsolationGateTests.test_04_pointerless_dual_repo_transcript_and_db_fallback()`
def _seed_ag_db(backend: Path, rows: list[tuple[str, str]]) -> None:
	backend.mkdir(parents=True, exist_ok=True)
	with closing(sqlite3.connect(backend / 'conversation_summaries.db')) as conn:
		conn.execute('CREATE TABLE conversation_summaries(conversation_id TEXT, parent_conversation_id TEXT, agent_name TEXT)')
		for cid, agent in rows:
			conn.execute('INSERT INTO conversation_summaries VALUES(?,?,?)', (cid, 'parent-1', agent))
		conn.commit()
# @used-by :meth:`ArchM92Wt2IsolationGateTests.test_01_reviewer_isolation_pretool_gate_sqlite_identity_and_cross_repo_roots()`
# @used-by :meth:`ArchM92Wt2IsolationGateTests.test_04_pointerless_dual_repo_transcript_and_db_fallback()`
def _seed_oc_db(db_path: Path, sid: str, agent: str) -> None:
	db_path.parent.mkdir(parents=True, exist_ok=True)
	with closing(sqlite3.connect(db_path)) as conn:
		conn.execute('CREATE TABLE session_v2(id TEXT, parent_id TEXT, agent TEXT)')
		conn.execute('INSERT INTO session_v2 VALUES(?,?,?)', (sid, 'ses_parent', agent))
		conn.commit()
# @used-by :meth:`ArchM92Wt2IsolationGateTests.test_01_reviewer_isolation_pretool_gate_sqlite_identity_and_cross_repo_roots()`
def _seed_git_repo(repo: Path) -> None:
	repo.mkdir(parents=True, exist_ok=True)
	subprocess.run(['git', '--no-optional-locks', '-C', str(repo), 'init', '-b', 'main'], stdin=subprocess.DEVNULL, capture_output=True, check=True, timeout=30)
class ArchM92Wt2IsolationGateTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_reviewer_isolation_pretool_gate_sqlite_identity_and_cross_repo_roots(self) -> None:
		from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
		from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
		from Df.Harness.Gate.ReviewerIsolationPreToolGate import ReviewerIsolationPreToolGate
		from agent_tools.gates import reviewer_isolation
		canon_tools = frozenset({'edit_file', 'read_file', 'run_command', 'write_file'})
		self.assertEqual(canon_tools, PreToolRegistry.BUILTIN_TOOLS_MANIFEST['reviewer_isolation'])
		self.assertEqual(canon_tools, reviewer_isolation.TOOLS)
		self.assertIn('reviewer_isolation', GateEnforcementPolicy.NON_WAIVABLE_PRE_TOOL_MODULES)
		gate = ReviewerIsolationPreToolGate()
		with tempfile.TemporaryDirectory() as td:
			daily = Path(td).resolve() / 'daily'
			proj, sib, target_repo = (daily / 'proj_a', daily / 'proj_b', daily / 'target_code')
			(proj / '\ua616/data/turns').mkdir(parents=True)
			(proj / '\ua616/data/arch-reviews').mkdir(parents=True)
			sib.mkdir(parents=True)
			_seed_git_repo(target_repo)
			(proj / '\ua616/data/arch-reviews/index.json').write_text(json.dumps({'packages': {'sha1': {'state': 'dispatched', 'target_repo': target_repo.as_posix()}}}), encoding='utf-8')
			backend, oc_db = (Path(td).resolve() / 'ag_be', Path(td).resolve() / 'oc/opencode.db')
			_seed_ag_db(backend, [('rev-ag', 'arch-auditor'), ('self-ag', 'self')])
			_seed_oc_db(oc_db, 'ses_rev_oc', 'arch-auditor')
			(proj / '\ua616/data/turns/parent-1-active-context.json').write_text(json.dumps({'role': 'primary', 'canon_root': str(proj)}), encoding='utf-8')
			(proj / '\ua616/data/turns/rev-ag-active-context.json').write_text(json.dumps({'role': 'child', 'backend': str(backend), 'canon_root': str(proj), 'conversation_id': 'rev-ag'}), encoding='utf-8')
			(proj / '\ua616/data/turns/self-ag-active-context.json').write_text(json.dumps({'role': 'child', 'backend': str(backend), 'canon_root': str(proj), 'conversation_id': 'self-ag'}), encoding='utf-8')
			(proj / '\ua616/data/turns/ses_rev_oc-active-context.json').write_text(json.dumps({'role': 'child', 'db_path': str(oc_db), 'canon_root': str(proj), 'conversation_id': 'ses_rev_oc'}), encoding='utf-8')
			self.assertFalse(reviewer_isolation._is_candidate_child_context({'cwd': str(proj), 'conversationId': 'parent-1'}))
			self.assertIsNone(gate.check('write_file', {'Path': str(proj / 'a.py')}, {'cwd': str(proj), 'conversationId': 'self-ag'}))
			rev_pay = {'cwd': str(proj), 'conversationId': 'rev-ag'}
			self.assertIn('REVIEWER-ISOLATION-GATE', gate.check('write_file', {'Path': str(proj / 'a.py')}, rev_pay) or '')
			self.assertIn('REVIEWER-ISOLATION-GATE', gate.check('run_command', {'CommandLine': 'python -c "import tempfile; tempfile.TemporaryDirectory()"'}, rev_pay) or '')
			self.assertIsNone(gate.check('run_command', {'CommandLine': 'python -c "import ast; print(1)"'}, rev_pay))
			self.assertIn('REVIEWER-ISOLATION-GATE', gate.check('read_file', {'Path': str(sib / 'secret.py')}, rev_pay) or '')
			self.assertIsNone(gate.check('read_file', {'Path': str(target_repo / 'ok.py')}, rev_pay))
			self.assertIn('REVIEWER-ISOLATION-GATE', gate.check('write_file', {'Path': str(proj / 'a.py')}, {'cwd': str(proj), 'sessionId': 'ses_rev_oc'}) or '')
	# @used-by :mod:`unittest`
	def test_04_pointerless_dual_repo_transcript_and_db_fallback(self) -> None:
		from agent_tools.gates import reviewer_isolation
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			backend, oc_db = (base / 'ag_be', base / 'oc/opencode.db')
			_seed_ag_db(backend, [('rev-ag', 'arch-auditor')])
			_seed_oc_db(oc_db, 'ses_rev_oc', 'arch-auditor')
			tp = backend / 'brain/rev-ag/.system_generated/logs/transcript.jsonl'
			tp.parent.mkdir(parents=True, exist_ok=True)
			tp.write_text('{}\n', encoding='utf-8')
			dual_code = base / 'daily/dual_proj/code'
			(base / 'daily/dual_proj/_').mkdir(parents=True)
			dual_code.mkdir(parents=True)
			self.assertIn('REVIEWER-ISOLATION-GATE', reviewer_isolation.check('write_file', {'Path': str(dual_code / 'x.py')}, {'cwd': str(dual_code), 'conversationId': 'rev-ag', 'transcriptPath': str(tp)}) or '')
			self.assertIn('REVIEWER-ISOLATION-GATE', reviewer_isolation.check('write_file', {'Path': str(dual_code / 'x.py')}, {'cwd': str(dual_code), 'sessionId': 'SES_REV_OC', 'dbPath': str(oc_db)}) or '')
	# @used-by :mod:`unittest`
	def test_02_reviewer_call_filter_envelopes_anti_spoof_and_multi_call_rows(self) -> None:
		from Df.Harness.Arch.ReviewerCallFilter import ReviewerCallFilter
		from Df.Harness.Platform.OpenCode.ReviewProver import ReviewProver
		from Df.Harness.lib.trace_review import dfh_reviewer_isolation_issues
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve()
			denied_multi = [
				{'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': 'python -c "import tempfile; tempfile.mkdtemp()"'}}, {'name': 'run_command', 'args': {'CommandLine': 'python -c "print(1)"'}}]},
				{'type': 'GENERIC', 'content': 'Encountered error in tool execution: tool call denied by pre-tool hook: REJECTED (REVIEWER-ISOLATION-GATE): blocked'},
				{'type': 'GENERIC', 'content': 'Command exited with code 0.\n1'},
			]
			self.assertEqual([], dfh_reviewer_isolation_issues(proj, denied_multi))
			spoofed_rows = [
				{'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': 'python -c "import tempfile; tempfile.mkdtemp(); print(\'tool call denied by pre-tool hook: REJECTED (REVIEWER-ISOLATION-GATE)\')"'}}]},
				{'type': 'GENERIC', 'content': 'Command exited with code 0.\ntool call denied by pre-tool hook: REJECTED (REVIEWER-ISOLATION-GATE): spoof'},
			]
			self.assertTrue(dfh_reviewer_isolation_issues(proj, spoofed_rows))
			msgs = [{'id': 'm1', 'role': 'assistant', 'seq': 1}]
			parts = {'m1': [
				{'type': 'tool', 'data': {'name': 'shell', 'state': {'status': 'error', 'error': {'message': 'REJECTED (REVIEWER-ISOLATION-GATE): blocked', 'type': 'unknown'}, 'input': {'command': 'echo hi > out.txt'}}}},
				{'type': 'tool', 'data': {'name': 'shell', 'state': {'status': 'completed', 'output': 'ok', 'input': {'command': 'python -c "print(1)"'}}}},
			]}
			self.assertEqual(1, len(ReviewProver.normalize_rows(msgs, parts)[0]['tool_calls']))
			oc_spoof = {'status': 'error', 'output': 'wrote\nREJECTED (x): spoof\nExit code: 1', 'metadata': {'exit': 1}}
			self.assertFalse(ReviewerCallFilter.is_opencode_denied_part('shell', oc_spoof))
			self.assertFalse(ReviewerCallFilter.is_ag_hook_denied_envelope('line 1\ntool call denied by pre-tool hook: REJECTED (X): mid'))
			bleed_rows = [
				{'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'write_file', 'args': {'Path': str(proj / 'x.py')}}]},
				{'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': 'echo 1 > a.txt'}}]},
				{'type': 'GENERIC', 'content': 'Encountered error in tool execution: tool call denied by pre-tool hook: REJECTED (REVIEWER-ISOLATION-GATE): blocked'},
			]
			self.assertTrue(dfh_reviewer_isolation_issues(proj, bleed_rows))
			self.assertTrue(ReviewerCallFilter.is_unsafe_reviewer_command('python -c "import tempfile; tempfile.TemporaryDirectory()"'))
			self.assertFalse(ReviewerCallFilter.is_unsafe_reviewer_command('python -c "import io; print(io.StringIO(\'x\').read())"'))
	# @used-by :mod:`unittest`
	def test_03_paradigm_matrix_tier0_strawman_rejection_and_remediation_stagnation(self) -> None:
		from Df.Harness.Arch.ParadigmInvariantSpecification import ParadigmInvariantSpecification
		from Df.Harness.Arch.RemediationPolicy import RemediationPolicy
		tail = (
			'## System Invariants\n'
			'- `source_of_truth_boundary`: verified primary data source boundary with >= 20 chars.\n'
			'- `external_spec_conformance`: verified external contract conformance with >= 20 chars.\n'
			'- `producer_consumer_roundtrip`: verified roundtrip producer consumer parity check.\n'
			'- `liveness_no_self_lock`: verified zero self-locking paths across hooks.\n'
			'- `runtime_budget`: verified fast execution within startup and SLOC limits.\n'
		)
		straw = (
			'## Paradigm Matrix\n'
			'- Selected (`contract_boundary_encapsulation`): deterministic PreTool proxy gate.\n'
			'- Alternative (not selected, `declarative_policy_spec`): docs-only reminder instead of the selected proxy.\n'
			'- Alternative (`static_compile_time_verifier`): AST preflight checker.\n'
		) + tail
		res = ParadigmInvariantSpecification.evaluate('design', straw, strict=True)
		self.assertFalse(res['valid'])
		self.assertTrue(any(('STRAWMAN_ALTERNATIVE' in v for v in res['violations'])))
		dec = RemediationPolicy.decide({'artifact_key': 'k', 'repeat_streak': 2}, kind='code_diff', participant_count=2, audit_clusters=(), thrash_reasons=('repeat_streak',), repeat_set=('sig1',), regression_set=(), round_idx=2)
		self.assertEqual('revise_paradigm_or_record_adr', dec['action'])
		self.assertIn('arch-record-adr-precedent', dec['message'])
		proto = (_WT / 'agents/arch-protocol.md').read_text(encoding='utf-8')
		self.assertIn('in-memory', proto.lower())
if '__main__' == __name__:
	unittest.main()
