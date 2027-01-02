# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Harness.Arch.PivotDivergenceSpecification import PivotDivergenceSpecification
from Df.Harness.Gate.ActivePivotIndexReader import ActivePivotIndexReader
from Df.Harness.Gate.EpistemicConvergenceGate import EpistemicConvergenceGate
from Df.Harness.Gate.QuotaCachePolicy import QuotaCachePolicy
# 2026-12-27
# "Expand Harness self-repair pacing bypass to active gate blockers":
# https://github.com/dmitry-ai/harness/issues/1108
from Df.Harness.Gate.SelfRepairContextSpecification import SelfRepairContextSpecification
from Df.Harness.Gate.SubagentConcurrencyPreToolGate import SubagentConcurrencyPreToolGate
import json
import tempfile
import unittest
# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
class T11(unittest.TestCase):
	# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			tdir = root / 'ꘖ/data/turns'
			tdir.mkdir(parents=True, exist_ok=True)
			p7 = T11._ag_payload(root, 'A7', '11111111-1111-1111-1111-111111111111')
			p6 = T11._ag_payload(root, 'A6', '22222222-2222-2222-2222-222222222222')
			g7 = SubagentConcurrencyPreToolGate(now_fn=lambda: 1798329600.0, quota_fn=lambda: T11._groups_quota(0.05, 0.80), running_fn=lambda _p, _c: 0)
			self.assertIsNotNone(g7.check('invoke_subagent', {'Model': 'Gemini Neon (High)', 'TypeName': 'self'}, p7))
			self.assertTrue((tdir / 'subagent-concurrency/quota-cache-A7.json').is_file())
			self.assertFalse((tdir / 'subagent-concurrency/quota-cache.json').exists())
			g6 = SubagentConcurrencyPreToolGate(now_fn=lambda: 1798329605.0, quota_fn=lambda: T11._groups_quota(0.95, 0.95), running_fn=lambda _p, _c: 0)
			self.assertIsNone(g6.check('invoke_subagent', {'Model': 'Gemini Neon (High)', 'TypeName': 'self'}, p6))
			self.assertTrue((tdir / 'subagent-concurrency/quota-cache-A6.json').is_file())
	# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / 'ꘖ/data/turns').mkdir(parents=True, exist_ok=True)
			q_mixed = T11._groups_quota(0.90, 0.90, 0.02, 0.01, reset_iso='2026-12-27T00:00:00Z')
			p_gem = T11._ag_payload(root, 'A6', '33333333-3333-3333-3333-333333333333', model='gemini-4-neon')
			gate = SubagentConcurrencyPreToolGate(now_fn=lambda: 1798156800.0, quota_fn=lambda: q_mixed, running_fn=lambda _p, _c: 0)
			self.assertIsNone(gate.check('invoke_subagent', {'Model': 'inherit', 'TypeName': 'self'}, p_gem))
			err_3p = gate.check('invoke_subagent', {'Model': 'Claude Sonnet 4.5', 'TypeName': 'self'}, p_gem)
			self.assertIsNotNone(err_3p)
			self.assertIn('5h quota', str(err_3p))
			g_legacy = SubagentConcurrencyPreToolGate(now_fn=lambda: 1798156800.0, quota_fn=lambda: {'buckets': [{'remainingFraction': 0.10, 'window': '5h'}]}, running_fn=lambda _p, _c: 0)
			p_leg = T11._ag_payload(root, 'A5', '44444444-4444-4444-4444-444444444444', model='gemini-4-neon')
			self.assertIsNotNone(g_legacy.check('invoke_subagent', {'Model': 'pro', 'TypeName': 'self'}, p_leg))
	# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / 'ꘖ/data/turns').mkdir(parents=True, exist_ok=True)
			cid, now_ts = ('55555555-5555-5555-5555-555555555555', 1798156800.0)
			p7 = T11._ag_payload(root, 'A7', cid, model='gemini-4-neon')
			q_paced = T11._groups_quota(0.80, 0.55, reset_iso='2026-12-31T00:00:00Z')
			g_no_piv = SubagentConcurrencyPreToolGate(now_fn=lambda: now_ts, quota_fn=lambda: q_paced, running_fn=lambda _p, _c: 0)
			self.assertIsNotNone(g_no_piv.check('invoke_subagent', {'Model': 'inherit', 'TypeName': 'self'}, p7))
			T11._seed_pivot_index(root, cid)
			g_piv = SubagentConcurrencyPreToolGate(now_fn=lambda: now_ts, quota_fn=lambda: q_paced, running_fn=lambda _p, _c: 0)
			self.assertIsNone(g_piv.check('invoke_subagent', {'Model': 'inherit', 'TypeName': 'self'}, p7))
			g_two = SubagentConcurrencyPreToolGate(now_fn=lambda: now_ts + 20.0, quota_fn=lambda: q_paced, running_fn=lambda _p, _c: 1)
			self.assertIsNotNone(g_two.check('invoke_subagent', {'Model': 'inherit', 'TypeName': 'self'}, p7))
			g_breach = SubagentConcurrencyPreToolGate(now_fn=lambda: now_ts + 100.0, quota_fn=lambda: T11._groups_quota(0.08, 0.55, reset_iso='2026-12-31T00:00:00Z'), running_fn=lambda _p, _c: 0)
			self.assertIsNotNone(g_breach.check('invoke_subagent', {'Model': 'inherit', 'TypeName': 'self'}, p7))
	# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			pid, entry = ('66666666-6666-6666-6666-666666666666', {'pivot_recorded_at': '2026-12-26T00:00:00+00:00', 'state': 'PIVOT_BUILDER_REQUIRED'})
			n_ctx = {'instance': 'A7', 'model': 'gemini-4-neon', 'platform': 'antigravity'}
			self.assertIsNotNone(PivotDivergenceSpecification.verify_pivot_builder(root, entry, builder_id=pid, parent_id=pid, native_ctx=n_ctx))
			T11._write_cache(root, 'A6', 1000.0, T11._groups_quota(0.05, 0.02))
			with patch('time.time', return_value=1010.0):
				self.assertIsNotNone(PivotDivergenceSpecification.verify_pivot_builder(root, entry, builder_id=pid, parent_id=pid, native_ctx=n_ctx))
			T11._write_cache(root, 'A7', 900.0, T11._groups_quota(0.05, 0.02))
			with patch('time.time', return_value=1010.0):
				self.assertIsNotNone(PivotDivergenceSpecification.verify_pivot_builder(root, entry, builder_id=pid, parent_id=pid, native_ctx=n_ctx))
			T11._write_cache(root, 'A7', 1000.0, T11._groups_quota(0.50, 0.40, 0.01, 0.01))
			with patch('time.time', return_value=1010.0):
				self.assertIsNotNone(PivotDivergenceSpecification.verify_pivot_builder(root, entry, builder_id=pid, parent_id=pid, native_ctx=n_ctx))
	# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			pid, entry = ('77777777-7777-7777-7777-777777777777', {'pivot_recorded_at': '2026-12-26T00:00:00+00:00', 'state': 'PIVOT_BUILDER_REQUIRED'})
			n_ctx = {'instance': 'A7', 'model': 'gemini-4-neon', 'platform': 'antigravity'}
			T11._write_cache(root, 'A7', 1000.0, T11._groups_quota(0.08, 0.40))
			with patch('time.time', return_value=1010.0):
				self.assertIsNone(PivotDivergenceSpecification.verify_pivot_builder(root, entry, builder_id=pid, parent_id=pid, native_ctx=n_ctx))
			T11._write_cache(root, 'A7', 1000.0, T11._groups_quota(0.50, 0.04))
			with patch('time.time', return_value=1010.0):
				self.assertIsNone(PivotDivergenceSpecification.verify_pivot_builder(root, entry, builder_id=pid, parent_id=pid, native_ctx=n_ctx))
			# 2026-12-31
			# "Remove shell command parsing from EpistemicConvergenceGate":
			# https://github.com/dmitry-ai/harness/issues/1584
			self.assertNotIn('run_command', EpistemicConvergenceGate.TOOLS)
	# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / 'ꘖ/data/turns').mkdir(parents=True, exist_ok=True)
			p7 = T11._ag_payload(root, 'A7', '88888888-8888-8888-8888-888888888888')
			seen: dict = {}
			with patch('Df.Harness.Platform.Antigravity.DaemonQuotaClient.DaemonQuotaClient') as mock_cli:
				mock_cli.side_effect = lambda **kw: (seen.update(kw) or mock_cli.return_value)
				mock_cli.return_value.run.return_value = T11._groups_quota(0.90, 0.90)
				gate = SubagentConcurrencyPreToolGate(now_fn=lambda: 1798329600.0, running_fn=lambda _p, _c: 0)
				self.assertIsNone(gate.check('invoke_subagent', {'Model': 'Gemini Neon (High)', 'TypeName': 'self'}, p7))
			self.assertEqual('A7', seen.get('instance'))
			self.assertIsNotNone(seen.get('backend'))
	# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		self.assertEqual('3p', QuotaCachePolicy.classify_model_family('o1-pro'))
		self.assertEqual('3p', QuotaCachePolicy.classify_model_family('openai/gpt-5-pro'))
		self.assertEqual('gemini', QuotaCachePolicy.classify_model_family('pro'))
		q_disp = {'quota_summary': {'quotaSummary': {'groups': [{'buckets': [{'remainingFraction': 0.88, 'window': '5h'}], 'displayName': 'Gemini Models'}, {'buckets': [{'remainingFraction': 0.02, 'window': '5h'}], 'displayName': 'Claude and GPT models'}]}}}
		self.assertEqual(0.88, QuotaCachePolicy.extract_buckets(q_disp, model_family='gemini')[0])
		self.assertEqual(0.02, QuotaCachePolicy.extract_buckets(q_disp, model_family='3p')[0])
		self.assertEqual('A0', QuotaCachePolicy.resolve_instance_key(transcript_path='C:/Users/alice/.gemini/antigravity/brain/11111111-1111-1111-1111-111111111111/.system_generated/logs/transcript_full.jsonl'))
		with tempfile.TemporaryDirectory() as td, patch('Df.Harness.Platform.Antigravity.DaemonQuotaClient.DaemonQuotaClient') as mock_cli:
			root = Path(td).resolve()
			(root / 'ꘖ/data/turns').mkdir(parents=True, exist_ok=True)
			gate = SubagentConcurrencyPreToolGate(now_fn=lambda: 1798329600.0, running_fn=lambda _p, _c: 0)
			self.assertIsNone(gate.check('subagent', {'agent': 'code-worker'}, {'cwd': str(root), 'dbPath': str(root / 'OpenCode-A6/opencode.db'), 'sessionId': 'ses_abc123'}))
			mock_cli.assert_not_called()
	# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root, cid, piv_ts, now_ts = (Path(td).resolve(), '99999999-9999-9999-9999-999999999999', '2026-12-26T00:00:00+00:00', 1798329600.0)
			(root / 'ꘖ/data/turns').mkdir(parents=True, exist_ok=True)
			p7 = T11._ag_payload(root, 'A7', cid)
			tx = Path(p7['transcriptPath'])
			tx.parent.mkdir(parents=True, exist_ok=True)
			tx.write_text(json.dumps({'model': 'gemini-4-neon', 'tool_calls': [{'args': {'model': 'claude-opus'}, 'name': 'x'}], 'type': 'PLANNER_RESPONSE'}) + '\n' + json.dumps({'content': 'x' * 280000, 'type': 'GENERIC'}) + '\n', encoding='utf-8')
			self.assertEqual('gemini', QuotaCachePolicy.resolve_model_family([{'Model': 'inherit', 'TypeName': 'self'}], p7, t_path=tx))
			T11._write_cache(root, 'A7', now_ts, T11._groups_quota(0.90, 0.90, 0.01, 0.01))
			with patch('time.time', return_value=now_ts + 10.0):
				self.assertIsNotNone(PivotDivergenceSpecification.verify_pivot_builder(root, {'pivot_recorded_at': piv_ts, 'state': 'PIVOT_BUILDER_REQUIRED'}, builder_id=cid, parent_id=cid, native_ctx={'instance': 'A7'}))
			T11._seed_pivot_index(root, cid)
			self.assertIsNotNone(SubagentConcurrencyPreToolGate(now_fn=lambda: now_ts + 100.0, quota_fn=lambda: T11._groups_quota(0.05, 0.40), running_fn=lambda _p, _c: 0).check('invoke_subagent', {'Model': 'inherit', 'TypeName': 'self'}, p7))
			# 2026-12-26 "Implement TurnSanitizer retirement and QuotaCachePolicy pivot-breach TTL": https://github.com/dmitry-ai/harness/issues/974
			with patch('time.time', return_value=now_ts + 130.0):
				self.assertIsNone(PivotDivergenceSpecification.verify_pivot_builder(root, {'pivot_recorded_at': piv_ts, 'state': 'PIVOT_BUILDER_REQUIRED'}, builder_id=cid, parent_id=cid, native_ctx={'instance': 'A7'}))
				self.assertIsNotNone(PivotDivergenceSpecification.verify_pivot_builder(root, {'pivot_recorded_at': '2026-12-27T00:00:00+00:00', 'state': 'PIVOT_BUILDER_REQUIRED'}, builder_id=cid, parent_id=cid, native_ctx={'instance': 'A7'}))
			with patch('time.time', return_value=now_ts + 170.0):
				self.assertIsNotNone(PivotDivergenceSpecification.verify_pivot_builder(root, {'pivot_recorded_at': piv_ts, 'state': 'PIVOT_BUILDER_REQUIRED'}, builder_id=cid, parent_id=cid, native_ctx={'instance': 'A7'}))
	# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		self.assertEqual('opencode-A6', QuotaCachePolicy.resolve_instance_key(db_path='C:/Users/dfedi/AppData/Roaming/OpenCode-A6/opencode.db'))
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / 'ꘖ/data/turns').mkdir(parents=True, exist_ok=True)
			cid, piv_ts, now_ts = ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa', '2026-12-26T00:00:00+00:00', 1798329600.0)
			p7 = T11._ag_payload(root, 'A7', cid, model='gemini-4-neon')
			T11._seed_pivot_index(root, cid)
			g_for = SubagentConcurrencyPreToolGate(now_fn=lambda: now_ts, quota_fn=lambda: T11._groups_quota(0.90, 0.90, 0.01, 0.01), running_fn=lambda _p, _c: 0)
			self.assertIsNotNone(g_for.check('invoke_subagent', {'Model': 'Claude Sonnet 4.5', 'TypeName': 'self'}, p7))
			with patch('time.time', return_value=now_ts + 10.0):
				self.assertIsNotNone(PivotDivergenceSpecification.verify_pivot_builder(root, {'pivot_recorded_at': piv_ts, 'state': 'PIVOT_BUILDER_REQUIRED'}, builder_id=cid, parent_id=cid, native_ctx={'instance': 'A7'}))
			g_real = SubagentConcurrencyPreToolGate(now_fn=lambda: now_ts + 100.0, quota_fn=lambda: T11._groups_quota(0.05, 0.40), running_fn=lambda _p, _c: 0)
			self.assertIsNotNone(g_real.check('invoke_subagent', {'Model': 'inherit', 'TypeName': 'self'}, p7))
			# 2026-12-26 "Implement TurnSanitizer retirement and QuotaCachePolicy pivot-breach TTL": https://github.com/dmitry-ai/harness/issues/974
			pb_fp = QuotaCachePolicy.pivot_breach_path(root / 'ꘖ/data/turns', cid)
			self.assertTrue(pb_fp.is_file())
			T11._write_cache(root, 'A7', now_ts + 120.0, T11._groups_quota(0.95, 0.95, 0.01, 0.01))
			with patch('time.time', return_value=now_ts + 130.0):
				self.assertIsNotNone(PivotDivergenceSpecification.verify_pivot_builder(root, {'pivot_recorded_at': piv_ts, 'state': 'PIVOT_BUILDER_REQUIRED'}, builder_id=cid, parent_id=cid, native_ctx={'instance': 'A7'}))
			self.assertFalse(pb_fp.exists())
	# 2026-12-26 "Implement TurnSanitizer retirement and QuotaCachePolicy pivot-breach TTL": https://github.com/dmitry-ai/harness/issues/974
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			tdir = root / 'ꘖ/data/turns'
			tdir.mkdir(parents=True, exist_ok=True)
			cid, piv_ts, now_ts = ('cccccccc-cccc-cccc-cccc-cccccccccccc', '2026-12-26T00:00:00+00:00', 1798329600.0)
			entry = {'pivot_recorded_at': piv_ts, 'state': 'PIVOT_BUILDER_REQUIRED'}
			QuotaCachePolicy.record_pivot_breach(tdir, cid, 'A7', pivot_recorded_at=piv_ts, parent_family='gemini', workers=[{'Model': 'inherit'}], data=T11._groups_quota(0.05, 0.40), now_ts=now_ts + 100.0)
			pb_fp = QuotaCachePolicy.pivot_breach_path(tdir, cid)
			T11._write_cache(root, 'A7', now_ts + 120.0, T11._groups_quota(0.06, 0.40))
			with patch('time.time', return_value=now_ts + 130.0):
				self.assertIsNone(PivotDivergenceSpecification.verify_pivot_builder(root, entry, builder_id=cid, parent_id=cid, native_ctx={'instance': 'A7'}))
			self.assertTrue(pb_fp.is_file())
			pb_doc = json.loads(pb_fp.read_text(encoding='utf-8'))
			pb_doc.pop('recorded_at', None)
			pb_fp.write_text(json.dumps(pb_doc), encoding='utf-8')
			with patch('time.time', return_value=now_ts + 190.0):
				self.assertIsNotNone(PivotDivergenceSpecification.verify_pivot_builder(root, entry, builder_id=cid, parent_id=cid, native_ctx={'instance': 'A7'}))
	# 2026-12-27 "Check Harness arch-reviews index in QuotaCachePolicy.active_pivot_recorded_at for cross-project pivots": https://github.com/dmitry-ai/harness/issues/1034
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			client, harness_rt = (Path(td).resolve() / 'client', Path(td).resolve() / 'harness')
			(client / 'ꘖ/data/turns').mkdir(parents=True, exist_ok=True)
			cid, other = ('dddddddd-dddd-dddd-dddd-dddddddddddd', 'eeeeeeee-eeee-eeee-eeee-eeeeeeeeeeee')
			T11._seed_pivot_index(harness_rt, cid)
			p_own = T11._ag_payload(client, 'A6', cid, model='gemini-4-neon')
			p_oth = T11._ag_payload(client, 'A6', other, model='gemini-4-neon')
			gate = SubagentConcurrencyPreToolGate(now_fn=lambda: 1798329600.0, quota_fn=lambda: T11._groups_quota(0.95, 0.30, reset_iso='2027-01-01T00:00:00Z'), running_fn=lambda _p, _c: 0)
			with patch.object(ActivePivotIndexReader, 'harness_root', return_value=harness_rt):
				self.assertIsNone(gate.check('invoke_subagent', {'Model': 'inherit', 'TypeName': 'self'}, p_own))
				self.assertIsNotNone(gate.check('invoke_subagent', {'Model': 'inherit', 'TypeName': 'self'}, p_oth))
				self.assertIsNone(QuotaCachePolicy.active_pivot_recorded_at(client / 'ꘖ/data/turns', '', [{'TypeName': 'self'}]))
			self.assertIsNone(QuotaCachePolicy.active_pivot_recorded_at(client / 'ꘖ/data/turns', cid, [{'TypeName': 'self'}]))
	# 2026-12-27 "Check Harness arch-reviews index in QuotaCachePolicy.active_pivot_recorded_at for cross-project pivots": https://github.com/dmitry-ai/harness/issues/1034
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			client, harness_rt = (Path(td).resolve() / 'client', Path(td).resolve() / 'harness')
			for d in (client / 'ꘖ/data/turns', harness_rt / 'ꘖ/data/turns'):
				d.mkdir(parents=True, exist_ok=True)
			idx_p = harness_rt / 'ꘖ/data/arch-reviews/index.json'
			idx_p.parent.mkdir(parents=True, exist_ok=True)
			idx_p.write_text(json.dumps({'convergence_ledgers': {'k': {'pivot_recorded_at': '2026-12-27T00:00:00+00:00', 'state': 'PIVOT_BUILDER_REQUIRED'}}}), encoding='utf-8')
			cid = 'ffffffff-ffff-ffff-ffff-ffffffffffff'
			with patch.object(ActivePivotIndexReader, 'harness_root', return_value=harness_rt):
				self.assertIsNone(ActivePivotIndexReader.find_active_pivot(client / 'ꘖ/data/turns', cid))
				with patch('json.loads', side_effect=AssertionError('must skip json.loads')) as m_loads:
					self.assertIsNone(ActivePivotIndexReader.find_active_pivot(client / 'ꘖ/data/turns', cid))
					idx_p.write_text('{"convergence_ledgers":{}}', encoding='utf-8')
					self.assertIsNone(ActivePivotIndexReader.find_active_pivot(harness_rt / 'ꘖ/data/turns', cid))
					m_loads.assert_not_called()
			self.assertIsNotNone(ActivePivotIndexReader.harness_root())
	# 2026-12-27
	# "Expand Harness self-repair pacing bypass to active gate blockers":
	# https://github.com/dmitry-ai/harness/issues/1108
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			cli, hrn = (Path(td).resolve() / 'client/ꘖ/data/turns', Path(td).resolve() / 'harness/ꘖ/data/turns')
			for d in (cli, hrn):
				d.mkdir(parents=True)
			cid, tk = ('99999999-1111-4111-8111-111111111111', 'a' * 40)
			(cli / f'{tk}.json').write_text(json.dumps({'conversation_id': cid, 'key': tk, 'started_at': '2026-12-27T00:00:00+00:00', 'status': 'open'}), encoding='utf-8')
			(hrn / 'execution-receipts.jsonl').write_text(json.dumps({'action': 'create', 'conversation_id': cid, 'kind': 'issue_action', 'number': 999, 'repo': 'dmitry-ai/harness', 'state': 'open', 'ts': '2026-12-27T00:01:00+00:00'}) + '\n', encoding='utf-8')
			(cli / f'{tk}-unresolved-actions.json').write_text(json.dumps({'conversation_id': cid, 'entries': {'file:x': {'denied_at': '2026-12-27T00:02:00+00:00', 'gate_name': 'EXEC-2-TDD-GATE', 'resolved': False}}, 'turn_key': tk}), encoding='utf-8')
			with patch.object(SelfRepairContextSpecification, 'harness_turns_dir', return_value=hrn):
				self.assertTrue(SelfRepairContextSpecification.has_self_repair_context(cid, cli, {'self_repair_repo': 'dmitry-ai/harness'}))
				gate = SubagentConcurrencyPreToolGate(now_fn=lambda: 1798329600.0, quota_fn=lambda: T11._groups_quota(0.90, 0.20, reset_iso='2027-01-01T00:00:00Z'), running_fn=lambda _p, _c: 0)
				self.assertIsNone(gate.check('invoke_subagent', {'Model': 'inherit', 'TypeName': 'self'}, T11._ag_payload(Path(td) / 'client', 'A6', cid, model='gemini-4-neon')))
	# 2026-12-27
	# "Expand Harness self-repair pacing bypass to active gate blockers":
	# https://github.com/dmitry-ai/harness/issues/1108
	# @used-by :mod:`unittest`
	def t14(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			cli, hrn = (Path(td).resolve() / 'client/ꘖ/data/turns', Path(td).resolve() / 'harness/ꘖ/data/turns')
			for d in (cli, hrn):
				d.mkdir(parents=True)
			cid, tk = ('88888888-1111-4111-8111-111111111111', 'b' * 40)
			(cli / f'{tk}.json').write_text(json.dumps({'conversation_id': cid, 'key': tk, 'started_at': '2026-12-27T00:00:00+00:00', 'status': 'open'}), encoding='utf-8')
			rec = {'action': 'create', 'conversation_id': cid, 'kind': 'issue_action', 'number': 998, 'repo': 'dmitry-ai/harness', 'state': 'open', 'ts': '2026-12-27T00:01:00+00:00'}
			(hrn / 'execution-receipts.jsonl').write_text(json.dumps(rec) + '\n', encoding='utf-8')
			(cli / f'{tk}-unresolved-actions.json').write_text(json.dumps({'conversation_id': cid, 'entries': {'file:x': {'denied_at': '2026-12-27T00:02:00+00:00', 'gate_name': 'EXEC-2-TDD-GATE', 'resolved': False}}, 'turn_key': tk}), encoding='utf-8')
			with patch.dict('os.environ', {'HARNESS_RUNTIME_STORE': str(Path(td) / 'rt')}), patch.object(SelfRepairContextSpecification, 'harness_turns_dir', return_value=hrn):
				low = SubagentConcurrencyPreToolGate(now_fn=lambda: 1798329600.0, quota_fn=lambda: T11._groups_quota(0.90, 0.04, reset_iso='2027-01-01T00:00:00Z'), running_fn=lambda _p, _c: 0)
				self.assertIsNotNone(low.check('invoke_subagent', {'Model': 'inherit', 'TypeName': 'self'}, T11._ag_payload(Path(td) / 'client', 'A6', cid, model='gemini-4-neon')))
				(cli / f'{tk}-unresolved-actions.json').write_text(json.dumps({'conversation_id': cid, 'entries': {'file:x': {'denied_at': '2026-12-27T00:02:00+00:00', 'gate_name': 'EXEC-2-TDD-GATE', 'resolved': True}}, 'turn_key': tk}), encoding='utf-8')
				self.assertFalse(SelfRepairContextSpecification.has_self_repair_context(cid, cli, {'self_repair_repo': 'dmitry-ai/harness'}))
				(cli / f'{tk}-unresolved-actions.json').write_text(json.dumps({'conversation_id': cid, 'entries': {'file:x': {'denied_at': '2026-12-27T00:02:00+00:00', 'gate_name': 'EXEC-2-TDD-GATE', 'resolved': False}}, 'turn_key': tk}), encoding='utf-8')
				(hrn / 'execution-receipts.jsonl').write_text(json.dumps(rec) + '\n' + json.dumps({**rec, 'action': 'close', 'state': 'closed', 'ts': '2026-12-27T00:03:00+00:00'}) + '\n', encoding='utf-8')
				self.assertFalse(SelfRepairContextSpecification.has_self_repair_context(cid, cli, {'self_repair_repo': 'dmitry-ai/harness'}))
	# 2026-12-27
	# "Expand Harness self-repair pacing bypass to active gate blockers":
	# https://github.com/dmitry-ai/harness/issues/1108
	# @used-by :mod:`unittest`
	def t15(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			l_t, t_root, h_meta = (base / 'launch/ꘖ/data/turns', base / 'target', base / 'hmeta')
			t_t, h_t = (t_root / 'ꘖ/data/turns', h_meta / 'ꘖ/data/turns')
			for d in (l_t, t_t, h_t):
				d.mkdir(parents=True)
			cid, tk = ('77777777-1111-4111-8111-111111111111', 'c' * 40)
			(l_t / f'{cid}-active-context.json').write_text(json.dumps({'conversation_id': cid, 'handoff_target_root': str(t_root), 'role': 'primary', 'turn_key': tk}), encoding='utf-8')
			(t_t / f'{tk}.json').write_text(json.dumps({'conversation_id': cid, 'key': tk, 'started_at': '2026-12-27T00:00:00+00:00', 'status': 'open'}), encoding='utf-8')
			(t_t / f'{tk}-unresolved-actions.json').write_text(json.dumps({'conversation_id': cid, 'entries': {'file:y': {'denied_at': '2026-12-27T00:02:00+00:00', 'gate_name': 'EXEC-2-TDD-GATE', 'resolved': False}}, 'turn_key': tk}), encoding='utf-8')
			(h_t / 'execution-receipts.jsonl').write_text(json.dumps({'action': 'create', 'conversation_id': cid, 'kind': 'issue_action', 'number': 997, 'repo': 'dmitry-ai/harness', 'state': 'open', 'ts': '2026-12-27T00:01:00+00:00'}) + '\n', encoding='utf-8')
			with patch('Df.Harness.Gate.SelfRepairContextSpecification.__file__', str(base / 'relocated/spec.py')), patch('Df.Harness.lib.path_resolve.dfh_var_value', return_value=str(h_meta)):
				self.assertEqual(h_t.resolve(), SelfRepairContextSpecification.harness_turns_dir())
				self.assertTrue(SelfRepairContextSpecification.has_self_repair_context(cid, l_t, {'self_repair_repo': 'dmitry-ai/harness'}))
	# 2027-01-02
	# "Route Gate and TurnStatePerimeterCheck runtime lookups to V3 contours (Slice B2)":
	# https://github.com/dmitry-ai/harness/issues/1711
	# @used-by :mod:`unittest`
	def t15(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			now_ts = 1798329600.0
			fp = root / 'ꘖ/Ⰿ/♕/turns/subagent-concurrency/quota-cache-A7.json'
			fp.parent.mkdir(parents=True, exist_ok=True)
			fp.write_text(json.dumps({'data': T11._groups_quota(0.05, 0.80), 'fetched_at': now_ts}), encoding='utf-8')
			self.assertIsNone(QuotaCachePolicy.verify_pivot_parent_fallback([root], '15151515-1711-4151-8151-000000000015', {'instance': 'A7', 'model': 'gemini-4-neon'}, now_ts=now_ts))
	# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
	# @used-by :meth:`T11.t1()`
	# @used-by :meth:`T11.t11()`
	# @used-by :meth:`T11.t13()`
	# @used-by :meth:`T11.t14()`
	# @used-by :meth:`T11.t2()`
	# @used-by :meth:`T11.t3()`
	# @used-by :meth:`T11.t6()`
	# @used-by :meth:`T11.t8()`
	# @used-by :meth:`T11.t9()`
	@staticmethod
	def _ag_payload(root: Path, instance: str, cid: str, *, model: str | None=None) -> dict:
		tx = root / f'profiles/Antigravity-{instance}/home/.gemini/antigravity/brain/{cid}/.system_generated/logs/transcript_full.jsonl'
		r = {'conversationId': cid, 'cwd': str(root), 'transcriptPath': str(tx)}
		if None is not model:
			r['model'] = model
		return r
	# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
	# @used-by :meth:`T11.t1()`
	# @used-by :meth:`T11.t10()`
	# @used-by :meth:`T11.t11()`
	# @used-by :meth:`T11.t13()`
	# @used-by :meth:`T11.t14()`
	# @used-by :meth:`T11.t15()`
	# @used-by :meth:`T11.t2()`
	# @used-by :meth:`T11.t3()`
	# @used-by :meth:`T11.t4()`
	# @used-by :meth:`T11.t5()`
	# @used-by :meth:`T11.t6()`
	# @used-by :meth:`T11.t8()`
	# @used-by :meth:`T11.t9()`
	@staticmethod
	def _groups_quota(g5: float, gwk: float, p5: float=0.9, pwk: float=0.9, *, reset_iso: str='2026-12-31T00:00:00Z') -> dict:
		return {'quota_summary': {'response': {'groups': [{'buckets': [{'bucketId': 'gemini-5h', 'remainingFraction': g5, 'resetTime': reset_iso, 'window': '5h'}, {'bucketId': 'gemini-weekly', 'remainingFraction': gwk, 'resetTime': reset_iso, 'window': 'weekly'}], 'label': 'Gemini Models'}, {'buckets': [{'bucketId': '3p-5h', 'remainingFraction': p5, 'resetTime': reset_iso, 'window': '5h'}, {'bucketId': '3p-weekly', 'remainingFraction': pwk, 'resetTime': reset_iso, 'window': 'weekly'}], 'label': 'Claude and GPT models'}]}}}
	# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
	# @used-by :meth:`T11.t11()`
	# @used-by :meth:`T11.t3()`
	# @used-by :meth:`T11.t8()`
	# @used-by :meth:`T11.t9()`
	@staticmethod
	def _seed_pivot_index(root: Path, parent_cid: str) -> None:
		idx_p = root / 'ꘖ/data/arch-reviews/index.json'
		idx_p.parent.mkdir(parents=True, exist_ok=True)
		doc = {'convergence_ledgers': {'code_diff:https://github.com/dmitry-ai/harness/issues/938': {'active_pivot_id': 'strat:1', 'pivot_recorded_at': '2026-12-26T00:00:00+00:00', 'state': 'PIVOT_BUILDER_REQUIRED'}}, 'packages': {'sha1': {'parent_id': parent_cid, 'subject_kind': 'pivot'}}, 'pivots': {'strat:1': {'package_sha256': 'sha1'}}}
		idx_p.write_text(json.dumps(doc), encoding='utf-8')
	# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
	# @used-by :meth:`T11.t10()`
	# @used-by :meth:`T11.t4()`
	# @used-by :meth:`T11.t5()`
	# @used-by :meth:`T11.t8()`
	# @used-by :meth:`T11.t9()`
	@staticmethod
	def _write_cache(root: Path, instance: str, fetched_at: float, data: dict) -> Path:
		fp = root / f'ꘖ/data/turns/subagent-concurrency/quota-cache-{instance}.json'
		fp.parent.mkdir(parents=True, exist_ok=True)
		fp.write_text(json.dumps({'data': data, 'fetched_at': fetched_at}), encoding='utf-8')
		return fp
