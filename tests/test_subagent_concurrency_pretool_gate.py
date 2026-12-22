# 2026-12-21 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-21 "Enforce subagent concurrency cap, 5h quota floor, and weekly uniform-pacing guard": https://github.com/dmitry-ai/harness/issues/810
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
import json
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
# @used-by :meth:`SubagentConcurrencyPreToolGateTests.test_01_exempt_auditors_and_upwork_reviewers_always_allowed()`
# @used-by :meth:`SubagentConcurrencyPreToolGateTests.test_02_quota_5h_floor_and_weekly_uniform_pacing_block_workers()`
# @used-by :meth:`SubagentConcurrencyPreToolGateTests.test_03_same_step_burst_ramp_and_running_count_enforce_max_concurrent()`
# @used-by :meth:`SubagentConcurrencyPreToolGateTests.test_04_quota_cache_ttl_and_fail_open_when_daemon_unavailable()`
def _quota_payload(*, rem_5h: float=0.80, rem_weekly: float=0.80, reset_weekly_iso: str='2026-12-26T12:00:00Z') -> dict:
	return {'quota_summary': {'response': {'groups': [{'displayName': 'Gemini Models', 'buckets': [{'bucketId': 'gemini-5h', 'remainingFraction': rem_5h, 'resetTime': '2026-12-21T23:00:00Z', 'window': '5h'}, {'bucketId': 'gemini-weekly', 'remainingFraction': rem_weekly, 'resetTime': reset_weekly_iso, 'window': 'weekly'}]}]}}}
# @used-by :meth:`SubagentConcurrencyPreToolGateTests.test_01_exempt_auditors_and_upwork_reviewers_always_allowed()`
# @used-by :meth:`SubagentConcurrencyPreToolGateTests.test_02_quota_5h_floor_and_weekly_uniform_pacing_block_workers()`
# @used-by :meth:`SubagentConcurrencyPreToolGateTests.test_03_same_step_burst_ramp_and_running_count_enforce_max_concurrent()`
# @used-by :meth:`SubagentConcurrencyPreToolGateTests.test_04_quota_cache_ttl_and_fail_open_when_daemon_unavailable()`
def _seed_project(base: Path) -> tuple[Path, dict]:
	root = base / 'proj'
	(root / '\ua616/data/turns').mkdir(parents=True, exist_ok=True)
	return (root, {'conversationId': 'conv-810-test', 'cwd': str(root)})
# @used-by :mod:`unittest`
class SubagentConcurrencyPreToolGateTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_exempt_auditors_and_upwork_reviewers_always_allowed(self) -> None:
		from Df.Harness.Gate.SubagentConcurrencyPreToolGate import SubagentConcurrencyPreToolGate
		with tempfile.TemporaryDirectory() as td:
			_, payload = _seed_project(Path(td))
			low_q = _quota_payload(rem_5h=0.05, rem_weekly=0.10, reset_weekly_iso='2026-12-28T00:00:00Z')
			gate = SubagentConcurrencyPreToolGate(now_fn=lambda: 1797854400.0, quota_fn=lambda: low_q, running_fn=lambda _p, _c: 9)
			for args in (
				{'Prompt': 'Audit package x.json', 'Role': 'Auditor', 'TypeName': 'arch-auditor'},
				{'Prompt': 'Extract evidence', 'Role': 'Worker', 'TypeName': 'af-worker'},
				{'Prompt': 'Inspect browser', 'Role': 'Browser', 'TypeName': 'browser'},
				{'Prompt': 'Verify review-input package C:/proj/pkg.json', 'Role': 'Upwork Reviewer', 'TypeName': 'self'},
			):
				self.assertIsNone(gate.check('invoke_subagent', args, payload), args)
	# @used-by :mod:`unittest`
	def test_02_quota_5h_floor_and_weekly_uniform_pacing_block_workers(self) -> None:
		from Df.Harness.Gate.SubagentConcurrencyPreToolGate import SubagentConcurrencyPreToolGate
		# now = 2026-12-21T12:00:00Z (1797854400); reset = 2026-12-26T12:00:00Z -> 5d/7d = 71.4% of week remaining
		now_ts = 1797854400.0
		with tempfile.TemporaryDirectory() as td:
			_, payload = _seed_project(Path(td))
			worker = {'Prompt': 'Implement WT-2.1', 'Role': 'Worker', 'TypeName': 'self'}
			low_5h = _quota_payload(rem_5h=0.20, rem_weekly=0.90)
			g_5h = SubagentConcurrencyPreToolGate(now_fn=lambda: now_ts, quota_fn=lambda: low_5h, running_fn=lambda _p, _c: 0)
			err_5h = g_5h.check('invoke_subagent', worker, payload)
			self.assertIsNotNone(err_5h)
			self.assertIn('5h quota', err_5h or '')
			ahead_weekly = _quota_payload(rem_5h=0.75, rem_weekly=0.58)
			g_wk = SubagentConcurrencyPreToolGate(now_fn=lambda: now_ts + 120.0, quota_fn=lambda: ahead_weekly, running_fn=lambda _p, _c: 0)
			err_wk = g_wk.check('invoke_subagent', worker, payload)
			self.assertIsNotNone(err_wk)
			self.assertIn('weekly quota', err_wk or '')
			surplus_weekly = _quota_payload(rem_5h=0.75, rem_weekly=0.80)
			g_ok = SubagentConcurrencyPreToolGate(now_fn=lambda: now_ts + 240.0, quota_fn=lambda: surplus_weekly, running_fn=lambda _p, _c: 0)
			self.assertIsNone(g_ok.check('invoke_subagent', worker, payload))
	# @used-by :mod:`unittest`
	def test_03_same_step_burst_ramp_and_running_count_enforce_max_concurrent(self) -> None:
		from Df.Harness.Gate.SubagentConcurrencyPreToolGate import SubagentConcurrencyPreToolGate
		now_box = [1797854400.0]
		surplus = _quota_payload(rem_5h=0.85, rem_weekly=0.90)
		with tempfile.TemporaryDirectory() as td:
			_, payload = _seed_project(Path(td))
			worker = {'Prompt': 'Implement module', 'Role': 'Worker', 'TypeName': 'self'}
			gate = SubagentConcurrencyPreToolGate(now_fn=lambda: now_box[0], quota_fn=lambda: surplus, running_fn=lambda _p, _c: 0)
			self.assertIsNone(gate.check('invoke_subagent', worker, payload))
			self.assertIsNone(gate.check('invoke_subagent', worker, payload))
			err_3rd = gate.check('invoke_subagent', worker, payload)
			self.assertIsNotNone(err_3rd)
			self.assertIn('max_concurrent_workers=2', err_3rd or '')
			now_box[0] += 20.0
			self.assertIsNone(gate.check('invoke_subagent', worker, payload))
			batch_3 = {'Subagents': [worker, worker, worker]}
			err_batch = gate.check('invoke_subagent', batch_3, payload)
			self.assertIsNotNone(err_batch)
			gate_busy = SubagentConcurrencyPreToolGate(now_fn=lambda: now_box[0] + 60.0, quota_fn=lambda: surplus, running_fn=lambda _p, _c: 2)
			self.assertIsNotNone(gate_busy.check('invoke_subagent', worker, payload))
	# @used-by :mod:`unittest`
	def test_04_quota_cache_ttl_and_fail_open_when_daemon_unavailable(self) -> None:
		from Df.Harness.Gate.SubagentConcurrencyPreToolGate import SubagentConcurrencyPreToolGate
		now_box = [1797854400.0]
		calls = [0]
		# @used-by :meth:`SubagentConcurrencyPreToolGateTests.test_04_quota_cache_ttl_and_fail_open_when_daemon_unavailable()`
		def _q() -> dict:
			calls[0] += 1
			return _quota_payload(rem_5h=0.85, rem_weekly=0.90)
		with tempfile.TemporaryDirectory() as td:
			_, payload = _seed_project(Path(td))
			worker = {'Prompt': 'Work', 'Role': 'Worker', 'TypeName': 'self'}
			gate = SubagentConcurrencyPreToolGate(now_fn=lambda: now_box[0], quota_fn=_q, running_fn=lambda _p, _c: 0)
			self.assertIsNone(gate.check('invoke_subagent', worker, payload))
			now_box[0] += 20.0
			self.assertIsNone(gate.check('invoke_subagent', worker, payload))
			self.assertEqual(1, calls[0])
			now_box[0] += 65.0
			self.assertIsNone(gate.check('invoke_subagent', worker, payload))
			self.assertEqual(2, calls[0])
			gate_none = SubagentConcurrencyPreToolGate(now_fn=lambda: now_box[0] + 20.0, quota_fn=lambda: None, running_fn=lambda _p, _c: 0)
			self.assertIsNone(gate_none.check('invoke_subagent', worker, payload))
			with patch('Df.Harness.Platform.Antigravity.DaemonQuotaClient.DaemonQuotaClient.run', return_value=None):
				gate_def = SubagentConcurrencyPreToolGate(now_fn=lambda: now_box[0] + 90.0, running_fn=lambda _p, _c: 0)
				self.assertIsNone(gate_def.check('invoke_subagent', worker, payload))
			from Df.Harness.lib.hook_runtime_ops import dfh_iter_turn_state_files
			self.assertEqual([], list(dfh_iter_turn_state_files(Path(td) / 'proj/\ua616/data/turns')))
	# @used-by :mod:`unittest`
	def test_05_registry_non_waivable_policy_and_runtime_json_config(self) -> None:
		from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
		from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
		self.assertIn('subagent_concurrency', PreToolRegistry.BUILTIN_TOOLS_MANIFEST)
		# 2026-12-22 "Implement cross-platform code-worker role and quota-gated flat orchestration": https://github.com/dmitry-ai/harness/issues/820
		self.assertEqual(frozenset({'invoke_subagent', 'subagent'}), PreToolRegistry.BUILTIN_TOOLS_MANIFEST['subagent_concurrency'])
		self.assertIn('subagent_concurrency', GateEnforcementPolicy.NON_WAIVABLE_PRE_TOOL_MODULES)
		self.assertFalse(GateEnforcementPolicy.can_defer_pre_tool_module('subagent_concurrency'))
		gates = PreToolRegistry.discover(tool_name='invoke_subagent')
		self.assertTrue(any(('SUBAGENT-CONCURRENCY-GATE' == g['name'] for g in gates)), gates)
		rt = json.loads((WT_ROOT / 'runtime.json').read_text(encoding='utf-8'))
		pol = rt.get('delegation_policy') or {}
		self.assertEqual(2, pol.get('max_concurrent_workers'))
		self.assertEqual(0.25, pol.get('min_parallel_quota_fraction'))
		self.assertTrue(pol.get('enforce_weekly_uniform_pacing'))
		with patch('Df.Harness.Gate.SubagentConcurrencyPreToolGate.SubagentConcurrencyPreToolGate.check', return_value='blocked by quota'):
			dec = PreToolRegistry().run('invoke_subagent', {'Prompt': 'Worker task', 'TypeName': 'self'}, {'cwd': str(WT_ROOT)}, record_stall=False)
			self.assertEqual('deny', dec['decision'])
			self.assertIn('SUBAGENT-CONCURRENCY-GATE', dec['reason'])
	# @used-by :mod:`unittest`
	def test_06_r1_sqlite_live_children_flat_and_paired_weekly_buckets_locator_and_runtime_exempt(self) -> None:
		import sqlite3
		from Df.Harness.Gate.SubagentConcurrencyPreToolGate import SubagentConcurrencyPreToolGate
		now_ts = 1797854400.0
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj = base / 'proj'
			deep_wt = proj / '\ua616/data/worktrees/wt-demo/a/b/c/d/e'
			deep_wt.mkdir(parents=True)
			(proj / '\ua616/data/turns').mkdir(parents=True)
			parent_cid = '11111111-2222-3333-4444-555555555555'
			be = base / 'backend'
			tx = be / 'brain' / parent_cid / '.system_generated/logs/transcript_full.jsonl'
			tx.parent.mkdir(parents=True)
			tx.write_text('{}\n', encoding='utf-8')
			db_p = be / 'conversation_summaries.db'
			from contextlib import closing
			with closing(sqlite3.connect(db_p)) as conn:
				conn.execute('CREATE TABLE conversation_summaries (conversation_id TEXT, parent_conversation_id TEXT, status TEXT, not_fully_idle INTEGER, killed INTEGER, last_modified_time TEXT)')
				conn.execute("INSERT INTO conversation_summaries VALUES ('c1', ?, 'RUNNING', 1, 0, '')", (parent_cid,))
				conn.execute("INSERT INTO conversation_summaries VALUES ('c2', ?, 'RUNNING', 1, 0, '')", (parent_cid,))
				conn.execute("INSERT INTO conversation_summaries VALUES ('c3', ?, 'CASCADE_RUN_STATUS_IDLE', 0, 0, '')", (parent_cid,))
				conn.commit()
			surplus_flat = {'buckets': [{'bucketId': 'gemini-5h', 'remainingFraction': 0.85, 'window': '5h'}, {'bucketId': 'gemini-weekly', 'remainingFraction': 0.90, 'resetTime': '2026-12-26T12:00:00Z', 'window': 'weekly'}]}
			payload_deep = {'transcriptPath': str(tx), 'workspacePaths': [deep_wt.as_uri()]}
			worker = {'Prompt': 'Build feature', 'Role': 'Worker', 'TypeName': 'self'}
			gate_db = SubagentConcurrencyPreToolGate(now_fn=lambda: now_ts, quota_fn=lambda: surplus_flat)
			err_db = gate_db.check('invoke_subagent', worker, payload_deep)
			self.assertIsNotNone(err_db)
			self.assertIn('2 active + 1 requested', err_db or '')
			paired_q = {'groups': [
				{'buckets': [{'bucketId': 'g1-weekly', 'remainingFraction': 0.30, 'resetTime': '2026-12-22T12:00:00Z', 'window': 'weekly'}]},
				{'buckets': [{'bucketId': 'g2-weekly', 'remainingFraction': 0.90, 'resetTime': '2026-12-27T12:00:00Z', 'window': 'weekly'}]},
			]}
			gate_pair = SubagentConcurrencyPreToolGate(now_fn=lambda: now_ts + 120.0, quota_fn=lambda: paired_q, running_fn=lambda _p, _c: 0)
			self.assertIsNone(gate_pair.check('invoke_subagent', worker, payload_deep))
			from agent_tools.gates import subagent_concurrency as sc_mod
			self.assertFalse(hasattr(sc_mod, '_FAST_EXEMPT'))
	# @used-by :mod:`unittest`
	def test_07_stateless_research_payload_avoids_live_daemon_and_review_prompt_import(self) -> None:
		import subprocess
		probe = (
			f'import json, sys; sys.path.insert(0, {str(SCRIPTS)!r}); '
			'from agent_tools.gates import subagent_concurrency as sc; '
			'ok = sc.check("invoke_subagent", {"TypeName": "research", "Role": "Helper", "Prompt": "Inspect files."}, {}); '
			'burst = sc.check("invoke_subagent", {"Subagents": [{"TypeName": "self", "Prompt": "a"}, {"TypeName": "self", "Prompt": "b"}, {"TypeName": "self", "Prompt": "c"}]}, {}); '
			'print(json.dumps({"ok": ok, "burst": None is not burst, "rp": "Df.Harness.Gate.ReviewPromptPreToolGate" in sys.modules, "dq": "Df.Harness.Platform.Antigravity.DaemonQuotaClient" in sys.modules}))'
		)
		proc = subprocess.run([sys.executable, '-I', '-c', probe], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', check=False, timeout=20)
		self.assertEqual(0, proc.returncode, proc.stderr)
		out = json.loads(proc.stdout)
		self.assertIsNone(out['ok'])
		self.assertTrue(out['burst'])
		self.assertFalse(out['rp'])
		self.assertFalse(out['dq'])
		from Df.Harness.Gate.SubagentConcurrencyPreToolGate import SubagentConcurrencyPreToolGate
		low_q = {'groups': [{'buckets': [{'bucketId': 'gemini-5h', 'remainingFraction': 0.10, 'window': '5h'}]}]}
		gate = SubagentConcurrencyPreToolGate(quota_fn=lambda: low_q, running_fn=lambda _p, _c: 0)
		self.assertIsNone(gate.check('invoke_subagent', {'Prompt': 'Audit pkg-inputs.json', 'TypeName': 'self'}, {'sessionId': 'ses_opencode_1'}))
		self.assertIsNotNone(gate.check('invoke_subagent', {'Prompt': 'Build feature', 'TypeName': 'self'}, {'sessionId': 'ses_opencode_1'}))
if '__main__' == __name__:
	unittest.main()