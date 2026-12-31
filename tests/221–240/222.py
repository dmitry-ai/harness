# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Hook.LiveTurnTelemetryBuilder import LiveTurnTelemetryBuilder
from Df.Harness.lib.hook_budget_ops import dfh_evaluate_hot_hook_transitive_budgets
from Df.Harness.lib.hook_pre_invocation_ops import dfh_format_turn_begin_message
import atexit
import json
import pre_invocation_oc_fast
import shutil
import tempfile
import unittest
# 2026-12-31
# "Add pure-stdlib LiveTurnTelemetryBuilder and PreInvocation Status Facts injection":
# https://github.com/dmitry-ai/harness/issues/1534
class T222(unittest.TestCase):
	_TMP = Path(tempfile.mkdtemp(prefix='df_t221_')).resolve()
	_WT = Path(__file__).resolve().parents[2]
	atexit.register(shutil.rmtree, _TMP, True)
	# 2026-12-31
	# "Add pure-stdlib LiveTurnTelemetryBuilder and PreInvocation Status Facts injection":
	# https://github.com/dmitry-ai/harness/issues/1534
	# @used-by :meth:`T222.t2()`
	# @used-by :meth:`T222.t3()`
	# @used-by :meth:`T222.t4()`
	def _seed_friction_env(self, name: str) -> tuple[Path, Path]:
		root = self._TMP / name
		tdir = root / 'ꘖ/data/turns'
		tdir.mkdir(parents=True, exist_ok=True)
		(root / 'ꘖ/data/arch-reviews').mkdir(parents=True, exist_ok=True)
		(root / 'ꘖ/data/land-attempts').mkdir(parents=True, exist_ok=True)
		(root / 'ꘖ/data/repo-leases/abc-tickets').mkdir(parents=True, exist_ok=True)
		(root / 'ꘖ/data/worktrees/slice-1534').mkdir(parents=True, exist_ok=True)
		(root / 'ꘖ/data/arch-reviews/index.json').write_text(json.dumps({'convergence_ledgers': {'k1': {'last_parent_id': 'cid-1', 'last_signatures': ['s1', 's2'], 'state': 'CONVERGING', 'total_rounds': 2}}}), encoding='utf-8')
		(root / 'ꘖ/data/land-attempts/land-attempts.jsonl').write_text(json.dumps({'stage': 'duration_ratchet', 'turn_key': 'tk1', 'valid': False}) + '\n' + json.dumps({'stage': 'tests', 'turn_key': 'tk1', 'valid': False}) + '\n', encoding='utf-8')
		(root / 'ꘖ/data/repo-leases/abc-tickets/q1.json').write_text(json.dumps({'status': 'queued', 'ticket_id': 'q1'}), encoding='utf-8')
		(tdir / 'tk1-stall.json').write_text(json.dumps({'consecutive_denials': 3, 'turn_key': 'tk1'}), encoding='utf-8')
		(tdir / 'tk1-unresolved-actions.json').write_text(json.dumps({'entries': {'a1': {'resolved': False}, 'a2': {'resolved': True}}}), encoding='utf-8')
		(tdir / 'cid-1-emergency.json').write_text(json.dumps({'status': 'active'}), encoding='utf-8')
		(tdir / 'tk1.json').write_text(json.dumps({'created_at': '2026-12-31T10:00:00+00:00', 'last_failed_prepare_gate': 'doc4', 'prepare_attempts': 2}), encoding='utf-8')
		return (root, tdir)
	# 2026-12-31
	# "Add pure-stdlib LiveTurnTelemetryBuilder and PreInvocation Status Facts injection":
	# https://github.com/dmitry-ai/harness/issues/1534
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		tdir = self._TMP / 'clean/ꘖ/data/turns'
		tdir.mkdir(parents=True, exist_ok=True)
		snap = LiveTurnTelemetryBuilder.build(tdir, 'tk0', 'cid-0')
		self.assertFalse(LiveTurnTelemetryBuilder.has_friction(snap))
		self.assertEqual('', LiveTurnTelemetryBuilder.format_status_facts(snap))
		self.assertEqual(0, snap['arch_round'])
		self.assertEqual(0, snap['land_try'])
		self.assertEqual(0, snap['prep_try'])
		self.assertFalse(snap['emergency_active'])
		self.assertFalse(snap['queue_waiting'])
	# 2026-12-31
	# "Add pure-stdlib LiveTurnTelemetryBuilder and PreInvocation Status Facts injection":
	# https://github.com/dmitry-ai/harness/issues/1534
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		_, tdir = self._seed_friction_env('t2')
		snap = LiveTurnTelemetryBuilder.build(tdir, 'tk1', 'cid-1', runtime={'active_bg_tasks': ('task-42',), 'active_subagents': ('arch-auditor',), 'now_ts': 1798715700.0})
		self.assertTrue(LiveTurnTelemetryBuilder.has_friction(snap))
		self.assertEqual(2, snap['arch_round'])
		self.assertEqual(2, snap['prev_blockers'])
		self.assertEqual(3, snap['land_try'])
		self.assertEqual('tests', snap['last_land_stage'])
		self.assertTrue(snap['queue_waiting'])
		self.assertEqual(2, snap['prep_try'])
		self.assertEqual('doc4', snap['last_failed_gate'])
		self.assertEqual(1, snap['recent_denials'])
		self.assertEqual(3, snap['stall_streak'])
		self.assertTrue(snap['emergency_active'])
		self.assertEqual('01ч15м', snap['elapsed_hm'])
		self.assertIn('slice-1534', snap['active_worktrees'])
	# 2026-12-31
	# "Add pure-stdlib LiveTurnTelemetryBuilder and PreInvocation Status Facts injection":
	# https://github.com/dmitry-ai/harness/issues/1534
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		_, tdir = self._seed_friction_env('t3')
		snap = LiveTurnTelemetryBuilder.build(tdir, 'tk1', 'cid-1', runtime={'active_bg_tasks': ('task-99',), 'now_ts': 1798715700.0})
		line = LiveTurnTelemetryBuilder.render_canonical_wait_line(snap, target='#1534')
		self.assertLessEqual(len(line), 220)
		self.assertNotIn('\n', line)
		self.assertIn('#1534', line)
		self.assertIn('𝗘', line)
		self.assertIn('R2', line)
		self.assertIn('3', line)
		self.assertIn('tests', line)
		self.assertIn('01ч15м', line)
	# 2026-12-31
	# "Add pure-stdlib LiveTurnTelemetryBuilder and PreInvocation Status Facts injection":
	# https://github.com/dmitry-ai/harness/issues/1534
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		root, tdir = self._seed_friction_env('t4')
		snap = LiveTurnTelemetryBuilder.build(tdir, 'tk1', 'cid-1', runtime={'now_ts': 1798715700.0})
		sf_path = LiveTurnTelemetryBuilder.write_status_facts_sidecar(tdir, 'tk1', snap)
		self.assertIsNotNone(sf_path)
		self.assertTrue(sf_path.is_file())
		inj1 = pre_invocation_oc_fast.format_covered_injection_fast(tdir, 'tk1')
		msg1 = inj1['injectSteps'][0]['systemMessage']['systemMessage']
		self.assertIn('Status Facts:', msg1)
		self.assertIn('land_try=3', msg1)
		self.assertEqual({}, pre_invocation_oc_fast.format_covered_injection_fast(tdir, 'tk1'))
		begin_msg = dfh_format_turn_begin_message(root, {'conversation_id': 'cid-1', 'turn_key': 'tk1'})['injectSteps'][0]['systemMessage']['systemMessage']
		self.assertIn('Status Facts:', begin_msg)
	# 2026-12-31
	# "Add pure-stdlib LiveTurnTelemetryBuilder and PreInvocation Status Facts injection":
	# https://github.com/dmitry-ai/harness/issues/1534
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		clean_root = self._TMP / 't5_clean'
		(clean_root / 'ꘖ/data/turns').mkdir(parents=True, exist_ok=True)
		begin_clean = dfh_format_turn_begin_message(clean_root, {'conversation_id': 'cid-clean', 'turn_key': 'tkclean'})['injectSteps'][0]['systemMessage']['systemMessage']
		self.assertNotIn('Status Facts:', begin_clean)
		self.assertEqual([], dfh_evaluate_hot_hook_transitive_budgets(self._WT, ('scripts/check_pre_invocation.py', 'scripts/pre_invocation_oc_fast.py', 'scripts/Df/Harness/Hook/PreInvocationGate.py')))
	# 2026-12-31
	# "Add pure-stdlib LiveTurnTelemetryBuilder and PreInvocation Status Facts injection":
	# https://github.com/dmitry-ai/harness/issues/1534
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		root = self._TMP / 't6_edge'
		tdir = root / 'ꘖ/data/turns'
		tdir.mkdir(parents=True, exist_ok=True)
		qdir = root / 'ꘖ/data/repo-leases/r1-tickets'
		qdir.mkdir(parents=True, exist_ok=True)
		for idx in range(70):
			(qdir / f'{idx:020d}-old.json').write_text(json.dumps({'status': 'completed'}), encoding='utf-8')
		(qdir / f'{99:020d}-new.json').write_text(json.dumps({'status': 'queued'}), encoding='utf-8')
		(root / 'ꘖ/data/land-attempts').mkdir(parents=True, exist_ok=True)
		(root / 'ꘖ/data/land-attempts/land-attempts.jsonl').write_text(json.dumps({'stage': 'tests', 'turn_key': '', 'valid': False}) + '\n', encoding='utf-8')
		(root / 'ꘖ/data/arch-reviews').mkdir(parents=True, exist_ok=True)
		(root / 'ꘖ/data/arch-reviews/index.json').write_text(json.dumps({'convergence_ledgers': {'a': {'last_parent_id': '', 'state': 'CONVERGING', 'total_rounds': 3}, 'b': {'last_parent_id': 'cid-6', 'state': 'CONVERGING', 'total_rounds': 'corrupt'}}}), encoding='utf-8')
		(tdir / 'tk6.json').write_text(json.dumps({'readiness_check': {'gate_id': 'links', 'verified': False}}), encoding='utf-8')
		snap = LiveTurnTelemetryBuilder.build(tdir, 'tk6', 'cid-6')
		self.assertTrue(snap['queue_waiting'])
		self.assertEqual(0, snap['land_try'])
		self.assertEqual(0, snap['arch_round'])
		self.assertEqual('links', snap['last_failed_gate'])
if '__main__' == __name__:
	unittest.main()