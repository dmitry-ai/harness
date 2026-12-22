# 2026-12-22 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from contextlib import closing
from pathlib import Path
import json
import sqlite3
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WT_ROOT / 'scripts'))
# 2026-12-22 "Implement cross-platform code-worker role and quota-gated flat orchestration": https://github.com/dmitry-ai/harness/issues/820
class ArchM92Wt5CodeWorkerRoleTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_native_role_generates_opencode_codex_code_worker_and_ag_exclude_default_components(self) -> None:
		from Df.Harness.Arch.NativeRole import NativeRole
		from Df.Harness.lib.native_ag_plan import dfh_role_values, dfh_shared_native_outputs
		runtime_doc = json.loads((WT_ROOT / 'runtime.json').read_text(encoding='utf-8'))
		self.assertEqual('self', runtime_doc['platforms']['antigravity']['roles']['BUILDER']['agent'])
		self.assertEqual('code-worker', runtime_doc['platforms']['codex']['roles']['BUILDER']['agent'])
		self.assertEqual('code-worker', runtime_doc['platforms']['opencode']['roles']['BUILDER']['agent'])
		pol = runtime_doc['delegation_policy']
		self.assertEqual(2, pol['max_concurrent_workers'])
		self.assertEqual(0.25, pol['min_parallel_quota_fraction'])
		self.assertTrue(pol['enforce_weekly_uniform_pacing'])
		codex_roles = {role: name for role, name, _, _ in dfh_role_values(WT_ROOT)}
		self.assertEqual('code-worker', codex_roles.get('BUILDER'))
		outputs = dfh_shared_native_outputs(WT_ROOT)
		ag_aud = outputs[WT_ROOT / 'agents/arch-auditor.md']
		self.assertIn('excludeDefaultComponents: true\n', ag_aud)
		self.assertEqual(ag_aud, (WT_ROOT / 'agents/arch-auditor.md').read_text(encoding='utf-8'))
		oc_bw = outputs[WT_ROOT / 'platforms/opencode/agents/code-worker.md']
		self.assertIn('name: code-worker\n', oc_bw)
		self.assertIn('action: edit\n    resource: "*"\n    effect: allow', oc_bw)
		self.assertIn('action: shell\n    resource: "*"\n    effect: allow', oc_bw)
		self.assertIn('action: subagent\n    resource: "*"\n    effect: deny', oc_bw)
		self.assertEqual(oc_bw, (WT_ROOT / 'platforms/opencode/agents/code-worker.md').read_text(encoding='utf-8'))
		cx_bw = outputs[WT_ROOT / 'platforms/codex/agents/code-worker.toml']
		self.assertIn('name = "code-worker"\n', cx_bw)
		self.assertEqual(cx_bw, (WT_ROOT / 'platforms/codex/agents/code-worker.toml').read_text(encoding='utf-8'))
		ag_out: dict[Path, str] = {}
		NativeRole().populate_antigravity(ag_out, WT_ROOT, WT_ROOT, runtime_doc['platforms']['antigravity'])
		self.assertIn('excludeDefaultComponents: true\n', ag_out[WT_ROOT / 'agents/arch-auditor.md'])
	# @used-by :mod:`unittest`
	def test_02_worker_role_classifier_maps_cross_platform_roles_and_excludes_builder_from_aa_audit(self) -> None:
		from Df.Harness.Receipt.WorkerRoleClassifier import WorkerRoleClassifier
		self.assertEqual('BUILDER', WorkerRoleClassifier.classify_role('codex', 'root/code-worker.toml'))
		self.assertEqual('BUILDER', WorkerRoleClassifier.classify_role('opencode', 'code-worker'))
		self.assertEqual('SELF', WorkerRoleClassifier.classify_role('antigravity', 'self'))
		self.assertEqual('AA', WorkerRoleClassifier.classify_role('codex', 'agents/upwork-aa.toml'))
		self.assertEqual('AF', WorkerRoleClassifier.classify_role('opencode', 'af-worker'))
		self.assertEqual('ARCH', WorkerRoleClassifier.classify_role('antigravity', 'arch-auditor'))
		self.assertEqual('STRATEGIST', WorkerRoleClassifier.classify_role('opencode', 'arch-strategist'))
		self.assertTrue(WorkerRoleClassifier.is_builder_agent('code-worker', platform='opencode'))
		self.assertTrue(WorkerRoleClassifier.is_builder_agent('root/code-worker', platform='codex'))
		self.assertTrue(WorkerRoleClassifier.is_builder_agent('self', platform='antigravity'))
		self.assertFalse(WorkerRoleClassifier.is_builder_agent('upwork-aa', platform='opencode'))
		self.assertFalse(WorkerRoleClassifier.is_builder_agent('arch-auditor', platform='antigravity'))
		self.assertFalse(WorkerRoleClassifier.is_aa_child('codex', 'root/code-worker', aa_hint=True))
		self.assertFalse(WorkerRoleClassifier.is_aa_child('opencode', 'code-worker', aa_hint=True))
		self.assertTrue(WorkerRoleClassifier.is_aa_child('codex', 'root/upwork-aa', aa_hint=False))
		self.assertTrue(WorkerRoleClassifier.is_aa_child('opencode', 'upwork-aa', aa_hint=False))
		self.assertTrue(WorkerRoleClassifier.is_aa_child('antigravity', 'self', aa_hint=False))
		self.assertFalse(WorkerRoleClassifier.is_aa_child('antigravity', 'arch-auditor', aa_hint=True))
		self.assertIsNone(WorkerRoleClassifier.spawn_step_bucket('{"agent": "code-worker"}'))
		self.assertEqual('af_subagent_steps', WorkerRoleClassifier.spawn_step_bucket('{"agent": "af-worker"}'))
		self.assertEqual('aa_subagent_steps', WorkerRoleClassifier.spawn_step_bucket('{"agent": "upwork-aa"}'))
	# @used-by :mod:`unittest`
	def test_03_opencode_turn_scanner_and_receipt_adapter_handle_code_worker_cleanly(self) -> None:
		from Df.Harness.Platform.OpenCode.TurnScanner import TurnScanner
		from Df.Harness.Receipt.ReceiptEventAdapter import ReceiptEventAdapter
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			cand = root / 'draft.md'
			cand.write_text('\n'.join((f'line {i}' for i in range(1, 200))) + '\n', encoding='utf-8')
			db_p = root / 'opencode.db'
			with closing(sqlite3.connect(db_p)) as conn:
				conn.execute('CREATE TABLE session_v2 (id TEXT PRIMARY KEY, parent_id TEXT, directory TEXT, agent TEXT, model TEXT, time_created INTEGER, time_updated INTEGER)')
				conn.execute('CREATE TABLE session_message (id TEXT PRIMARY KEY, session_id TEXT, type TEXT, seq INTEGER, data TEXT, time_created INTEGER, time_updated INTEGER)')
				conn.execute('CREATE TABLE session_part (id TEXT PRIMARY KEY, message_id TEXT, session_id TEXT, type TEXT, ordinal INTEGER, call_id TEXT, time_created INTEGER, time_updated INTEGER, data TEXT)')
				conn.execute("INSERT INTO session_v2 VALUES ('ses_p', NULL, ?, 'build', '', 1000, 5000)", (str(root),))
				conn.execute("INSERT INTO session_v2 VALUES ('ses_bw', 'ses_p', ?, 'code-worker', '', 2000, 4000)", (str(root),))
				conn.execute("INSERT INTO session_message VALUES ('m1','ses_p','user',1,?,1000,1000)", (json.dumps({'text': 'Run task'}),))
				conn.execute("INSERT INTO session_message VALUES ('m2','ses_p','assistant',2,?,2000,2500)", (json.dumps({'finish': 'tool-calls'}),))
				conn.execute("INSERT INTO session_part VALUES ('p1','m2','ses_p','tool',0,'c1',2000,2500,?)", (json.dumps({'name': 'subagent', 'state': {'status': 'completed', 'input': {'agent': 'code-worker', 'prompt': 'Edit worktree'}, 'metadata': {'sessionID': 'ses_bw'}}}),))
				conn.execute("INSERT INTO session_message VALUES ('m3','ses_p','assistant',3,?,4500,4500)", (json.dumps({'finish': 'stop'}),))
				conn.execute("INSERT INTO session_part VALUES ('p2','m3','ses_p','text',0,NULL,4500,4500,?)", (json.dumps({'text': 'Done.'}),))
				conn.execute("INSERT INTO session_message VALUES ('m4','ses_p','idle',4,?,5000,5000)", (json.dumps({'outcome': 'succeeded'}),))
				conn.execute("INSERT INTO session_message VALUES ('bm1','ses_bw','assistant',1,?,2500,3000)", (json.dumps({'finish': 'tool-calls'}),))
				conn.execute("INSERT INTO session_part VALUES ('bp1','bm1','ses_bw','tool',0,'bc1',2500,3000,?)", (json.dumps({'name': 'read', 'state': {'status': 'completed', 'input': {'path': str(cand), 'offset': 1, 'limit': 10}}}),))
				conn.commit()
			scan = TurnScanner(root, 'ses_p', backend=db_p).scan()
			turn = scan['turns'][0]
			self.assertEqual([], turn['delegation']['aa_partial_read_violations'])
			self.assertEqual(0, turn['delegation']['aa_subagent_step_count'])
			self.assertEqual(1, turn['delegation']['subagent_step_count'])
			tdd_merged = ReceiptEventAdapter.merge_tdd_events([], [{'kind': 'test_run', 'platform': 'opencode', 'conversation_id': 'ses_p', 'actor_conversation_id': 'ses_bw', 'exit_code': 0, 'passed': 1, 'failed': 0, 'ts': '2026-12-22T00:00:05Z'}], step_timestamps={2: '2026-12-22T00:00:02Z'}, default_step=2)
			self.assertEqual(1, len(tdd_merged))
			self.assertEqual('ses_bw', tdd_merged[0].get('subagent_id'))
	# @used-by :mod:`unittest`
	def test_04_docs_preserve_810_quota_guards_and_document_quota_gated_flat_orchestration(self) -> None:
		deleg = (WT_ROOT / 'rules/07-review-and-delegation.md').read_text(encoding='utf-8')
		skill = (WT_ROOT / 'skills/df-architecture/SKILL.md').read_text(encoding='utf-8')
		self.assertIn('SUBAGENT-CONCURRENCY-GATE', deleg)
		self.assertIn('remainingFraction >= time_remaining_fraction', deleg)
		self.assertIn('code-worker', deleg)
		self.assertIn('BatchWorktreeLander', deleg)
		self.assertIn('code-worker', skill)
		self.assertIn('excludeDefaultComponents: true', skill)
	# @used-by :mod:`unittest`
	def test_05_opencode_subagent_code_worker_enforces_subagent_concurrency_gate(self) -> None:
		from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
		from Df.Harness.Gate.SubagentConcurrencyPreToolGate import SubagentConcurrencyPreToolGate
		from agent_tools.gates import subagent_concurrency
		self.assertIn('subagent', PreToolRegistry.BUILTIN_TOOLS_MANIFEST['subagent_concurrency'])
		self.assertIn('subagent', subagent_concurrency.TOOLS)
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			db_p = root / 'opencode.db'
			with closing(sqlite3.connect(db_p)) as conn:
				conn.execute('CREATE TABLE session_v2 (id TEXT PRIMARY KEY, parent_id TEXT)')
				conn.execute('CREATE TABLE session_message (id TEXT PRIMARY KEY, session_id TEXT, type TEXT, seq INTEGER)')
				conn.execute("INSERT INTO session_v2 VALUES ('ses_p', NULL),('ses_w1', 'ses_p'),('ses_w2', 'ses_p'),('ses_done', 'ses_p')")
				conn.execute("INSERT INTO session_message VALUES ('m1','ses_w1','assistant',1),('m2','ses_w2','assistant',1),('m3','ses_done','idle',2)")
				conn.commit()
			gate = SubagentConcurrencyPreToolGate(quota_fn=lambda: {'buckets': [{'window': '5h', 'remainingFraction': 0.8}]})
			self.assertIsNone(gate.check('subagent', {'subagent_type': 'arch-auditor', 'prompt': 'Audit'}, {'sessionId': 'ses_p', 'dbPath': str(db_p)}))
			err_cap = gate.check('subagent', {'subagent_type': 'code-worker', 'prompt': 'Edit'}, {'sessionId': 'ses_p', 'dbPath': str(db_p)})
			self.assertIsNotNone(err_cap)
			self.assertIn('max_concurrent_workers=2', err_cap)
			low_gate = SubagentConcurrencyPreToolGate(quota_fn=lambda: {'buckets': [{'window': '5h', 'remainingFraction': 0.1}]})
			err_q = low_gate.check('subagent', {'agent': 'code-worker', 'prompt': 'Edit'}, {'sessionId': 'ses_p'})
			self.assertIsNotNone(err_q)
			self.assertIn('5h quota', err_q)
if '__main__' == __name__:
	unittest.main()