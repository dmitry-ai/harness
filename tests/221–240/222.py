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
		wt_ok = root / 'ꘖ/data/worktrees/slice-1534'
		wt_ok.mkdir(parents=True, exist_ok=True)
		(root / 'ꘖ/data/worktrees/foreign-wt').mkdir(parents=True, exist_ok=True)
		# 2026-12-31
		# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
		# https://github.com/dmitry-ai/harness/issues/1550
		(root / 'ꘖ/data/arch-reviews/index.json').write_text(json.dumps({'convergence_ledgers': {'k1': {'last_parent_id': 'cid-1', 'last_signatures': ['s1', 's2'], 'state': 'CONVERGING', 'target_repo': str(wt_ok), 'total_rounds': 2}, 'k_stale': {'last_parent_id': 'cid-1', 'last_signatures': ['s9'], 'state': 'CONVERGING', 'target_repo': str(root / 'ꘖ/data/worktrees/deleted-wt'), 'total_rounds': 9}, 'k_open': {'last_parent_id': 'cid-1', 'last_signatures': ['s5'], 'state': 'OPEN', 'target_repo': str(wt_ok), 'total_rounds': 5}}}), encoding='utf-8')
		(root / 'ꘖ/data/land-attempts/land-attempts.jsonl').write_text(json.dumps({'stage': 'duration_ratchet', 'turn_key': 'tk1', 'valid': False}) + '\n' + json.dumps({'stage': 'tests', 'turn_key': 'tk1', 'valid': False}) + '\n', encoding='utf-8')
		(root / 'ꘖ/data/repo-leases/abc-tickets/q1.json').write_text(json.dumps({'conversation_id': 'cid-1', 'status': 'queued', 'ticket_id': 'q1', 'turn_key': 'tk1', 'worktree_path': str(wt_ok)}), encoding='utf-8')
		(root / 'ꘖ/data/repo-leases/abc-tickets/q_other.json').write_text(json.dumps({'conversation_id': 'cid-other', 'status': 'queued', 'ticket_id': 'q2', 'turn_key': 'tk-other', 'worktree_path': str(root / 'ꘖ/data/worktrees/foreign-wt')}), encoding='utf-8')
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
		# RATCHET-OK: Issue #1550 / ꙮ.≺.666 (R4) scopes arch_round, queue_waiting, and active_worktrees to the active turn/session and drops elapsed_hm
		# 2026-12-31
		# "Remove wait-line filler prefixes and internal task or UUID identifiers":
		# https://github.com/dmitry-ai/harness/issues/1583
		# RATCHET-OK: Issue #1583 sanitizes internal task/UUID IDs from active_subagents and Status Facts bg= labels
		raw_tid = '71ab5718-a2d7-4893-a764-1702435f95e9/task-42'
		snap = LiveTurnTelemetryBuilder.build(tdir, 'tk1', 'cid-1', runtime={'active_bg_labels': ('worktree-land',), 'active_bg_tasks': (raw_tid,), 'active_subagents': ('arch-auditor', '71ab5718-a2d7-4893-a764-1702435f95e9')})
		self.assertTrue(LiveTurnTelemetryBuilder.has_friction(snap))
		self.assertEqual((2, 2, 3, 'tests'), (snap['arch_round'], snap['prev_blockers'], snap['land_try'], snap['last_land_stage']))
		self.assertEqual((True, 2, 'doc4', 1, 3, True), (snap['queue_waiting'], snap['prep_try'], snap['last_failed_gate'], snap['recent_denials'], snap['stall_streak'], snap['emergency_active']))
		self.assertEqual(('worktree-land',), snap['active_bg_labels'])
		self.assertEqual(('arch-auditor',), snap['active_subagents'])
		facts = LiveTurnTelemetryBuilder.format_status_facts(snap)
		self.assertIn('bg=worktree-land', facts)
		self.assertNotIn('task-42', facts)
		self.assertNotIn('71ab5718', facts)
		self.assertNotIn('elapsed_hm', snap)
		self.assertIn('slice-1534', snap['active_worktrees'])
		self.assertNotIn('foreign-wt', snap['active_worktrees'])
	# 2026-12-31
	# "Add pure-stdlib LiveTurnTelemetryBuilder and PreInvocation Status Facts injection":
	# https://github.com/dmitry-ai/harness/issues/1534
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		_, tdir = self._seed_friction_env('t3')
		# RATCHET-OK: Issue #1550 / ꙮ.≺.666 (R4) drops elapsed_hm from render_canonical_wait_line()
		# 2026-12-31
		# "Remove wait-line filler prefixes and internal task or UUID identifiers":
		# https://github.com/dmitry-ai/harness/issues/1583
		# RATCHET-OK: Issue #1583 removes Ожидаю filler prefix and internal task/UUID IDs from render_canonical_wait_line()
		raw_tid = '71ab5718-a2d7-4893-a764-1702435f95e9/task-99'
		snap = LiveTurnTelemetryBuilder.build(tdir, 'tk1', 'cid-1', runtime={'active_bg_labels': ('worktree-land',), 'active_bg_tasks': (raw_tid,)})
		line = LiveTurnTelemetryBuilder.render_canonical_wait_line(snap)
		self.assertLessEqual(len(line), 220)
		self.assertNotIn('\n', line)
		self.assertTrue(line.startswith('worktree-land ['))
		self.assertNotIn('Ожидаю', line)
		self.assertNotIn('task-99', line)
		self.assertNotIn('71ab5718', line)
		self.assertIn('𝗘', line)
		self.assertIn('R2', line)
		self.assertIn('3', line)
		self.assertIn('tests', line)
		self.assertNotIn('ход ', line)
		self.assertTrue(LiveTurnTelemetryBuilder.render_canonical_wait_line(snap, target=raw_tid).startswith('worktree-land ['))
	# 2026-12-31
	# "Add pure-stdlib LiveTurnTelemetryBuilder and PreInvocation Status Facts injection":
	# https://github.com/dmitry-ai/harness/issues/1534
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		root, tdir = self._seed_friction_env('t4')
		# RATCHET-OK: Issue #1550 / ꙮ.≺.666 (R4) removes dead write_status_facts_sidecar() while keeping stable Status Facts in turn-begin
		self.assertFalse(hasattr(LiveTurnTelemetryBuilder, 'write_status_facts_sidecar'))
		# 2026-12-31
		# "Remove unused _maybe_status_facts_line helper from pre_invocation_oc_fast":
		# https://github.com/dmitry-ai/harness/issues/1563
		self.assertFalse(hasattr(pre_invocation_oc_fast, '_maybe_status_facts_line'))
		self.assertEqual({}, pre_invocation_oc_fast.format_covered_injection_fast(tdir, 'tk1'))
		begin_msg = dfh_format_turn_begin_message(root, {'conversation_id': 'cid-1', 'turn_key': 'tk1'})['injectSteps'][0]['systemMessage']['systemMessage']
		self.assertIn('Status Facts:', begin_msg)
		self.assertIn('land_try=3', begin_msg)
		self.assertIn('arch_round=R2(blockers=2)', begin_msg)
		self.assertNotIn('elapsed=', begin_msg)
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
		wt_dv = root / 'ꘖ/data/worktrees/dv-1550'
		wt_dv.mkdir(parents=True, exist_ok=True)
		# RATCHET-OK: Issue #1550 / ꙮ.≺.666 (R4) ignores foreign unowned queued tickets and recognizes DELTA_VERIFY ledgers with existing target_repo
		(qdir / f'{99:020d}-foreign.json').write_text(json.dumps({'status': 'queued'}), encoding='utf-8')
		(root / 'ꘖ/data/land-attempts').mkdir(parents=True, exist_ok=True)
		(root / 'ꘖ/data/land-attempts/land-attempts.jsonl').write_text(json.dumps({'stage': 'tests', 'turn_key': '', 'valid': False}) + '\n', encoding='utf-8')
		(root / 'ꘖ/data/arch-reviews').mkdir(parents=True, exist_ok=True)
		(root / 'ꘖ/data/arch-reviews/index.json').write_text(json.dumps({'convergence_ledgers': {'a': {'last_parent_id': '', 'last_signatures': ['s1'], 'state': 'CONVERGING', 'total_rounds': 3}, 'b': {'last_parent_id': 'cid-6', 'last_signatures': [], 'state': 'CONVERGING', 'total_rounds': 4}, 'c': {'last_parent_id': 'cid-6', 'last_signatures': ['f1'], 'state': 'DELTA_VERIFY', 'target_repo': str(wt_dv), 'total_rounds': 2}}}), encoding='utf-8')
		(tdir / 'tk6.json').write_text(json.dumps({'readiness_check': {'gate_id': 'links', 'verified': False}}), encoding='utf-8')
		snap = LiveTurnTelemetryBuilder.build(tdir, 'tk6', 'cid-6')
		self.assertEqual((False, 0, 2, 1, 'links'), (snap['queue_waiting'], snap['land_try'], snap['arch_round'], snap['prev_blockers'], snap['last_failed_gate']))
		self.assertIn('dv-1550', snap['active_worktrees'])
if '__main__' == __name__:
	unittest.main()