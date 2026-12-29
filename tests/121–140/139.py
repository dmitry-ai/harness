# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Core.Git.GitBatchBlobReader import GitBatchBlobReader
from Df.Harness.Gate.LandedRepoResolutionSpecification import LandedRepoResolutionSpecification
from Df.Harness.Git.BatchReplayEngine import BatchReplayEngine
from Df.Harness.Git.BatchWorktreeLander import BatchWorktreeLander
from Df.Harness.Git.CooperativeBatchCoordinator import CooperativeBatchCoordinator
from Df.Harness.Git.DirtyMainChecker import DirtyMainChecker
from Df.Harness.Git.LandAttemptLedger import LandAttemptLedger
from Df.Harness.Git.LandTimeoutEscalationSpecification import LandTimeoutEscalationSpecification
from Df.Harness.Git.LandingLease import LandingLease
from Df.Harness.Git.LandingQueue import LandingQueue
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.Git.WorktreeDiffBaseSpecification import WorktreeDiffBaseSpecification
from Df.Harness.Git.WorktreeLander import WorktreeLander
from Df.Harness.Git.WorktreeMerger import WorktreeMerger
from Df.Harness.Git.WorktreeRebaseVerifier import WorktreeRebaseVerifier
from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
from Df.Harness.Tdd.Enforcement import Enforcement
from Df.Harness.Tdd.OutcomeParser import OutcomeParser
from Df.Harness.Xref.Engine import Engine
from Df.Harness.lib.cli_registry_defs import dfh_add_registered_parsers
from Df.Harness.lib.cli_registry_handlers import dfh_exec_worktree_land
# 2026-12-29
# "Pre-warm T124 SQLite fixture creation to eliminate duration jitter":
# https://github.com/dmitry-ai/harness/issues/1293
from Df.Harness.lib.storage import dfh_locked, dfh_replace_bytes
from agent_tools.worktree_flow import dispatch_worktree_land
import argparse
import atexit
import os
import tempfile
import unittest
_TD_139 = tempfile.TemporaryDirectory()
atexit.register(_TD_139.cleanup)
_TMP_139 = Path(_TD_139.name).resolve()
for _tname in (f't{i}' for i in range(1, 16)):
	(_TMP_139 / _tname).mkdir(parents=True, exist_ok=True)
_WARM_139 = (dfh_locked, dfh_replace_bytes)
# 2026-12-29
# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
# https://github.com/dmitry-ai/harness/issues/1272
class T139(unittest.TestCase):
	_TMP: Path | None = _TMP_139
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		root = T139._dir('t1')
		stg, calls = (root / 'stg', [])
		eng = BatchReplayEngine(root, git_exec_fn=lambda _r, *a: (calls.append(a) or SimpleNamespace(returncode=0, stderr='', stdout='')))
		bmap = {'m:scripts/a.py': 'def a():\n\treturn 1\n', 'br:scripts/a.py': '# @used-by :func:`x()`\ndef a():\n\treturn 1\n', 'm:scripts/b.py': 'def b():\n\treturn 1\n', 'br:scripts/b.py': 'def b():\n\treturn 2\n'}
		diff_raw = b'M\x00scripts/a.py\x00M\x00scripts/b.py\x00'
		with patch.object(RepoGate, 'run_read', return_value=SimpleNamespace(returncode=0, stdout=diff_raw)), patch.object(GitBatchBlobReader, 'read_batch_text', return_value=bmap):
			sem, xref = eng.classify_files('m', 'br')
		self.assertEqual(({'scripts/b.py'}, {'scripts/a.py'}), (sem, xref))
		self.assertEqual(['scripts/b.py'], BatchReplayEngine.detect_overlaps([{'semantic': {'scripts/b.py'}}, {'semantic': {'scripts/b.py', 'scripts/c.py'}}]))
		# @used-by :meth:`T139.t1()`
		def _git(_self, *a):
			r = b'https://github.com/o/r/issues/1\n' if 'show' == a[0] else (b'scripts/b.py\n' if 'diff' == a[0] and '--cached' in a else (b'' if a[0] in ('diff', 'status') else (b's1\ns2\n' if 'rev-list' == a[0] else b'1' * 40)))
			return r
		with patch.object(RepoGate, 'run_read', return_value=SimpleNamespace(returncode=0, stdout=b'M\x00scripts/b.py\x00')), patch.object(RepoGate, 'git', _git), patch.object(Engine, 'sync_repo'):
			err, counts = eng.replay_worktrees(stg, [{'branch': 'task/b1', 'commits': ['c1'], 'xref_only': {'scripts/a.py'}}], 'main')
			tips = BatchReplayEngine.resolve_tip_shas(stg, 'main', [1, 1])
		self.assertTrue(None is err and [1] == counts and ['s1', 's2'] == tips and any(('cherry-pick' == a[0] for a in calls)))
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		root, clk = (T139._dir('t2'), T139._clock(1_700_000_000.0))
		q = LandingQueue(root, leases_dir=root / 'ls', clock=clk)
		env = (q, clk, root)
		tks = [T139._enqueue(env, f'b{i}', push=True) for i in range(5)]
		t_diff, t_ov = (T139._enqueue(env, 'b_np', push=False), T139._enqueue(env, 'b_ov', push=True))
		batch_runs, single_runs = ([], [])
		sem_map = {t.ticket_id: {f'scripts/f{i}.py'} for i, t in enumerate(tks)}
		sem_map.update({t_diff.ticket_id: {'scripts/diff.py'}, t_ov.ticket_id: {'scripts/f0.py'}})
		hooks = {'batch_land_fn': lambda ts: (batch_runs.append([x.branch for x in ts]) or T139._ok_batch(root, ts)), 'probe_merge_fn': lambda _t: (True, 'tree'), 'semantic_files_fn': lambda t: sem_map[t.ticket_id], 'single_land_fn': lambda t: (single_runs.append(t.branch) or T139._ok_single(root, t))}
		done0 = CooperativeBatchCoordinator(root, q, {'target_branch': 'main'}, hooks=hooks).drain_for_ticket(tks[0].ticket_id)
		self.assertTrue(None is not done0 and 'landed' == done0.status and 1 == len(batch_runs) and 5 == len(batch_runs[0]) and 0 == len(single_runs))
		for idx, tk in enumerate(tks):
			got = q.get_ticket(tk.ticket_id)
			self.assertTrue(None is not got and 'landed' == got.status and OutcomeParser.is_verified_land_result(got.result) and f'2026-12-29--{idx + 1}' == got.result['tag'] and 'cooperative_batch' == got.result['land_mode'])
		self.assertEqual([t_diff.ticket_id, t_ov.ticket_id], [x.ticket_id for x in q.list_queued()])
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		root, clk = (T139._dir('t3'), T139._clock(1_700_000_100.0))
		q = LandingQueue(root, leases_dir=root / 'ls', clock=clk)
		tks = [T139._enqueue((q, clk, root), f'b{i}', push=True) for i in range(4)]
		bad_br, singles = ('task/b2', [])
		# @used-by :meth:`T139.t3()`
		def _batch(ts):
			has_bad = any((bad_br == x.branch for x in ts))
			return {'batch': True, 'error': 'suite fail', 'landed': False, 'stage': 'tests', 'test_runs': 1, 'valid': False} if has_bad else T139._ok_batch(root, ts)
		# @used-by :meth:`T139.t3()`
		def _single(t):
			singles.append(t.branch)
			return {'branch': t.branch, 'error': 'bad test', 'landed': False, 'stage': 'tests', 'test_runs': 1, 'valid': False} if bad_br == t.branch else T139._ok_single(root, t)
		hooks = {'batch_land_fn': _batch, 'probe_merge_fn': lambda _t: (True, 'tree'), 'semantic_files_fn': lambda t: {f'scripts/{t.branch}.py'}, 'single_land_fn': _single}
		CooperativeBatchCoordinator(root, q, {'target_branch': 'main'}, hooks=hooks).drain_for_ticket(tks[0].ticket_id)
		statuses = [q.get_ticket(t.ticket_id).status for t in tks]
		self.assertEqual(['landed', 'landed', 'failed', 'landed'], statuses)
		self.assertEqual(['task/b2', 'task/b3'], singles)
		self.assertEqual('tests', q.get_ticket(tks[2].ticket_id).result['stage'])
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		root, clk = (T139._dir('t4'), T139._clock(1_700_000_200.0))
		wt = root / 'wt1'
		(root / 'ꘖ/data').mkdir(parents=True)
		wt.mkdir()
		cfg = {'clock': clk, 'leases_dir': root / 'ꘖ/data/repo-leases', 'owner': 'o1', 'poll_interval': 0.1, 'push': False, 'remove': True, 'run_tests': True, 'shell_wait_budget': 0.1, 'tag': False, 'target_branch': 'main', 'wait_timeout': 5.0, 'workers': 2}
		with patch.object(RepoGate, 'git', return_value=b''), patch.object(Enforcement, 'verify_worktree_land_parity', return_value={'verified': True, 'violations': []}), patch.object(WorktreeDiffBaseSpecification, 'probe_merge_tree', return_value=(False, 'CONFLICT (content): a.py')):
			res_c = WorktreeLander(root, wt, 'task/c1', {**cfg, 'git_exec_fn': lambda *_a: SimpleNamespace(returncode=0, stderr='', stdout='')}).land()
		self.assertTrue((not res_c['valid']) and 'rebase' == res_c['stage'] and 'CONFLICT' in res_c['error'])
		q = LandingQueue(root, leases_dir=cfg['leases_dir'], clock=clk)
		tk = T139._enqueue((q, clk, root), 'done1', push=False)
		q.complete_ticket(tk.ticket_id, 'landed', result=T139._ok_single(root, tk))
		with patch('Df.Harness.TestRunner.WorkerSemaphore.WorkerSemaphore.full_suite_slot', side_effect=AssertionError('must not acquire slot for terminal ticket')):
			res_done = WorktreeLander.wait_for_ticket(root, tk.ticket_id, cfg)
		self.assertTrue(res_done['valid'] and res_done['landed'])
		tk2 = T139._enqueue((q, clk, root), 'wait2', push=False)
		LandingLease(root, owner='other-leader', leases_dir=cfg['leases_dir'], clock=clk).acquire(wait=False, ttl=60.0)
		res_p = WorktreeLander.wait_for_ticket(root, tk2.ticket_id, cfg)
		self.assertTrue((not res_p['valid']) and 'queued_pending' == res_p['stage'] and tk2.ticket_id == res_p['ticket_id'] and 1 == res_p['position'] and 1 == q.position_of(tk2.ticket_id))
		LandingLease(root, owner='other-leader', leases_dir=cfg['leases_dir'], clock=clk).release()
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		root = T139._dir('t5')
		tdir, wt1, wt2 = (root / 'ꘖ/data/turns', root / 'ꘖ/data/worktrees/w1', root / 'ꘖ/data/worktrees/w2')
		for d in (tdir, wt1, wt2):
			d.mkdir(parents=True)
		meta = {wt1.resolve().as_posix().casefold(): {'actor_conversation_id': 'act-1', 'conversation_id': 'cid-1', 'platform': 'antigravity', 'turn_key': 'tk-1'}, wt2.resolve().as_posix().casefold(): {'actor_conversation_id': 'act-2', 'conversation_id': 'cid-2', 'platform': 'codex', 'turn_key': 'tk-2'}}
		items = [{'branch': 'task/w1', 'wt': wt1}, {'branch': 'task/w2', 'wt': wt2}]
		ok_res = {'landed': True, 'test_result': {'ok': True, 'selection_mode': 'full_anchor', 'total_tests': 3}, 'test_runs': 1, 'valid': True}
		with patch.object(ExecutionReceiptRepository, 'is_suppressed', return_value=False), patch.object(ExecutionReceiptRepository, 'resolve_turns_dir', return_value=tdir):
			BatchWorktreeLander.record_batch_receipts(root, items, ok_res, {'started_ts': '2026-12-29T00:00:00+00:00', 'ticket_meta': meta})
		recs = ExecutionReceiptRepository.query(turns_dir=tdir, kind=ExecutionReceiptRepository.WORKTREE_LAND_KIND)
		mirr = LandedRepoResolutionSpecification.read_worktree_landings(tdir)
		self.assertEqual({('cid-1', 'antigravity', 'tk-1'), ('cid-2', 'codex', 'tk-2')}, {(r['conversation_id'], r['platform'], r['turn_key']) for r in recs})
		self.assertEqual({'cid-1', 'cid-2'}, {m['conversation_id'] for m in mirr})
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		root = T139._dir('t6')
		wt, lp = (root / 'wt1', root / 'land-attempts.jsonl')
		wt.mkdir()
		with patch.object(RepoGate, 'run_read', return_value=SimpleNamespace(returncode=0, stdout=b'')):
			for stg in ('queued_pending', 'worker_slot_timeout'):
				LandTimeoutEscalationSpecification.run_guarded(root, wt, 'task/w1', target_branch='main', workers=2, run_fn=lambda s=stg: {'error': s, 'landed': False, 'stage': s, 'valid': False}, ledger_path=lp, turn_key='tk1')
			self.assertEqual([], LandAttemptLedger.read_recent(root, ledger_path=lp))
			for _ in range(2):
				LandTimeoutEscalationSpecification.run_guarded(root, wt, 'task/w1', target_branch='main', workers=2, run_fn=lambda: {'error': 'slow test', 'landed': False, 'stage': 'duration_ratchet', 'test_result': {'ok': False}, 'valid': False}, ledger_path=lp, turn_key='tk1')
			esc = LandTimeoutEscalationSpecification.run_guarded(root, wt, 'task/w1', target_branch='main', workers=2, run_fn=lambda: {'landed': True, 'valid': True}, ledger_path=lp, turn_key='tk1')
		self.assertEqual(2, len(LandAttemptLedger.read_recent(root, ledger_path=lp)))
		self.assertEqual(LandTimeoutEscalationSpecification.ESCALATION_STAGE, esc['stage'])
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		root, clk = (T139._dir('t7'), T139._clock(1_700_000_300.0))
		(root / 'ꘖ/data').mkdir(parents=True)
		cfg = {'clock': clk, 'leases_dir': root / 'ꘖ/data/repo-leases', 'owner': 'ldr1', 'poll_interval': 0.1, 'push': False, 'remove': True, 'run_tests': False, 'shell_wait_budget': 0.1, 'tag': False, 'target_branch': 'main', 'wait_timeout': 5.0, 'workers': 2}
		q = LandingQueue(root, leases_dir=cfg['leases_dir'], clock=clk)
		tk = T139._enqueue((q, clk, root), 'slot1', push=False)
		to_res = {'error': 'host busy', 'landed': False, 'stage': 'worker_slot_timeout', 'valid': False}
		with patch.object(WorktreeLander, 'land_single_under_lease', return_value=to_res):
			res_to = WorktreeLander.wait_for_ticket(root, tk.ticket_id, cfg)
		self.assertTrue((not res_to['valid']) and 'worker_slot_timeout' == res_to['stage'] and LandingLease(root, leases_dir=cfg['leases_dir'], clock=clk).status()['free'])
		self.assertEqual('failed', q.get_ticket(tk.ticket_id).status)
		tk2 = T139._enqueue((q, clk, root), 'ok1', push=False)
		with self.assertRaises(RuntimeError):
			CooperativeBatchCoordinator(root, q, cfg, hooks={'probe_merge_fn': lambda _t: (True, 't'), 'semantic_files_fn': lambda _t: {'a.py'}, 'single_land_fn': lambda _t: (_ for _ in ()).throw(RuntimeError('boom'))}).drain_for_ticket(tk2.ticket_id)
		self.assertEqual('queued', q.get_ticket(tk2.ticket_id).status)
		with patch.object(LandingLease, 'hold', side_effect=TimeoutError('race')):
			self.assertEqual('queued_pending', WorktreeLander.wait_for_ticket(root, tk2.ticket_id, cfg)['stage'])
		with patch('Df.Harness.TestRunner.WorkerSemaphore.WorkerSemaphore.full_suite_slot', side_effect=AssertionError('must not acquire slot')), patch.object(CooperativeBatchCoordinator, 'drain_for_ticket', side_effect=lambda tid: q.complete_ticket(tid, 'landed', result=T139._ok_single(root, tk2))):
			res_ok = WorktreeLander.wait_for_ticket(root, tk2.ticket_id, cfg)
		self.assertTrue(res_ok['valid'] and res_ok['landed'] and LandingLease(root, leases_dir=cfg['leases_dir'], clock=clk).status()['free'])
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		root, clk = (T139._dir('t8'), T139._clock(1_700_000_400.0))
		(root / 'ꘖ/data').mkdir(parents=True)
		cfg = {'clock': clk, 'leases_dir': root / 'ꘖ/data/repo-leases', 'no_tests_reason': None, 'owner': 'd1', 'poll_interval': 0.1, 'post_merge_fn': None, 'promote_snapshot': False, 'push': False, 'remove': False, 'run_tests': False, 'snapshot_store': None, 'tag': False, 'target_branch': 'main', 'wait_timeout': 1.0, 'workers': 1}
		q = LandingQueue(root, leases_dir=cfg['leases_dir'], clock=clk)
		t1, t2 = (T139._enqueue((q, clk, root), 'd1', push=False), T139._enqueue((q, clk, root), 'd2', push=False))
		for p in (Path(t1.worktree_path), Path(t2.worktree_path)):
			(p / '.git').write_text('gitdir: ../.git\n', encoding='utf-8')
		with patch.object(RepoGate, 'git', return_value=b'mb1\n'), patch.object(WorktreeDiffBaseSpecification, 'resolve', return_value='main'), patch.object(WorktreeDiffBaseSpecification, 'probe_merge_tree', return_value=(True, 'tr')), patch.object(BatchReplayEngine, 'classify_files', side_effect=[({'a.py'}, set()), ({'b.py'}, set())]), patch.object(BatchWorktreeLander, 'land', return_value=T139._ok_batch(root, [t1, t2])):
			done = CooperativeBatchCoordinator(root, q, cfg).drain_for_ticket(t1.ticket_id)
		self.assertTrue(None is not done and 'landed' == done.status)
		t3 = T139._enqueue((q, clk, root), 'd3', push=False)
		with patch.object(WorktreeLander, 'land_single_under_lease', return_value=T139._ok_single(root, t3)) as m_s:
			done3 = CooperativeBatchCoordinator(root, q, cfg).drain_for_ticket(t3.ticket_id)
		self.assertTrue(None is not done3 and 'landed' == done3.status and 1 == m_s.call_count)
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		root, clk = (T139._dir('t9'), T139._clock(1_700_000_500.0))
		wt = root / 'wt-s1'
		wt.mkdir(exist_ok=True)
		cfg = {'clock': clk, 'land_attempts_path': root / 'la.jsonl', 'leases_dir': root / 'ls', 'no_tests_reason': None, 'owner': 'd9', 'poll_interval': 0.1, 'post_merge_fn': None, 'promote_snapshot': False, 'push': False, 'remove': False, 'run_tests': False, 'snapshot_store': None, 'tag': False, 'target_branch': 'main', 'turn_key': 'tk9', 'wait_timeout': 0.2, 'workers': 1}
		ok_s = {'branch': 'task/s1', 'head': '1' * 40, 'land_mode': 'cooperative_batch', 'landed': True, 'main_repo': root.as_posix(), 'pushed': False, 'removed': False, 'tag': None, 'tags': [], 'target_branch': 'main', 'test_result': {'ok': True, 'selection_mode': 'full_anchor', 'total_tests': 1}, 'test_runs': 1, 'valid': True, 'worktree': wt.as_posix()}
		with patch.object(RepoGate, 'git', return_value=b''), patch.object(RepoGate, 'run_read', return_value=SimpleNamespace(returncode=0, stdout=b'')), patch.object(Enforcement, 'verify_worktree_land_parity', return_value={'verified': True, 'violations': []}), patch.object(WorktreeDiffBaseSpecification, 'probe_merge_tree', return_value=(True, 'tr')), patch('Df.Harness.TestRunner.WorkerSemaphore.WorkerSemaphore.full_suite_slot', side_effect=AssertionError('must not acquire slot when run_tests=False')), patch('Df.Harness.Git.WorktreeLander.SessionDetector.detect', return_value=('', '')), patch.object(DirtyMainChecker, 'find_blocking', return_value=[]), patch.object(WorktreeRebaseVerifier, 'verify', return_value=(None, 1, {'ok': True, 'selection_mode': 'full_anchor', 'total_tests': 1}, None)), patch.object(WorktreeMerger, 'merge', return_value=ok_s):
			r1 = WorktreeLander(root, wt, 'task/s1', cfg).land()
		self.assertTrue(r1['valid'] and r1['landed'] and 'cooperative_batch' == r1['land_mode'])
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		root, clk = (T139._dir('t10'), T139._clock(1_700_000_600.0))
		(root / 'ꘖ/data').mkdir(parents=True)
		lp = root / 'la.jsonl'
		cfg = {'clock': clk, 'git_exec_fn': lambda *_a: SimpleNamespace(returncode=1, stderr='', stdout=''), 'land_attempts_path': lp, 'leases_dir': root / 'ꘖ/data/repo-leases', 'no_tests_reason': None, 'owner': 'd10', 'poll_interval': 0.1, 'post_merge_fn': None, 'promote_snapshot': False, 'push': False, 'remove': False, 'run_tests': False, 'snapshot_store': None, 'tag': False, 'target_branch': 'main', 'turn_key': 'tk10', 'wait_timeout': 0.2, 'workers': 1}
		wt_a, wt_b = (root / 'wa', root / 'wb')
		for w in (wt_a, wt_b):
			w.mkdir()
			(w / '.git').write_text('gitdir: ../.git\n', encoding='utf-8')
		LandingLease(root, owner='hold-b', leases_dir=cfg['leases_dir'], clock=clk).acquire(wait=False, ttl=60.0)
		with patch.object(RepoGate, 'git', side_effect=lambda *a: b'' if 'status' == a[0] else (b'task/a\n' if 'rev-parse' == a[0] else (b'mb1\n' if 'merge-base' == a[0] else b'c1\n'))), patch.object(RepoGate, 'run_read', return_value=SimpleNamespace(returncode=0, stdout=b'0' * 40)), patch.object(RepoGate, 'main_repo', return_value=root), patch.object(Enforcement, 'verify_worktree_land_parity', return_value={'verified': True, 'violations': []}), patch.object(BatchReplayEngine, 'classify_files', side_effect=[({'a.py'}, set()), ({'b.py'}, set())]):
			b_to = BatchWorktreeLander([wt_a, wt_b], {**cfg, 'record_ledger': False}).land()
		self.assertEqual('lease_timeout', b_to['stage'])
		self.assertEqual([], LandAttemptLedger.read_recent(root, ledger_path=lp))
		LandingLease(root, owner='hold-b', leases_dir=cfg['leases_dir'], clock=clk).release()
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		root, clk = (T139._dir('t11'), T139._clock(1_700_000_700.0))
		(root / 'ꘖ/data').mkdir(parents=True)
		lp, stg = (root / 'la.jsonl', root / 'stg')
		wt_a, wt_b = (root / 'wa', root / 'wb')
		for w in (wt_a, wt_b):
			w.mkdir()
			(w / '.git').write_text('gitdir: ../.git\n', encoding='utf-8')
		cfg = {'clock': clk, 'git_exec_fn': lambda *_a: SimpleNamespace(returncode=1, stderr='', stdout=''), 'land_attempts_path': lp, 'leases_dir': root / 'ls', 'no_tests_reason': None, 'owner': 'd11', 'poll_interval': 0.1, 'post_merge_fn': None, 'promote_snapshot': False, 'push': False, 'record_ledger': False, 'remove': False, 'run_tests': False, 'snapshot_store': None, 'tag': False, 'target_branch': 'main', 'turn_key': 'tk11', 'under_lease': True, 'wait_timeout': 0.2, 'workers': 1}
		ok_m = {'head': '2' * 40, 'landed': True, 'test_result': {'ok': True, 'selection_mode': 'full_anchor', 'total_tests': 2}, 'test_runs': 1, 'valid': True}
		with patch.object(RepoGate, 'git', side_effect=lambda *a: b'' if 'status' == a[0] else (b'task/a\n' if 'rev-parse' == a[0] else (b'mb1\n' if 'merge-base' == a[0] else b'c1\n'))), patch.object(RepoGate, 'run_read', return_value=SimpleNamespace(returncode=0, stdout=b'1' * 40)), patch.object(RepoGate, 'main_repo', return_value=root), patch.object(Enforcement, 'verify_worktree_land_parity', return_value={'verified': True, 'violations': []}), patch.object(BatchReplayEngine, 'classify_files', side_effect=[({'a.py'}, set()), ({'b.py'}, set())]), patch('Df.Harness.Git.BatchWorktreeLander.WorktreeCreator.begin', return_value={'branch': 'task/stg', 'worktree': str(stg)}), patch.object(BatchReplayEngine, 'replay_worktrees', return_value=(None, [1, 1])), patch('Df.Harness.Git.BatchWorktreeLander.WorktreeRebaseVerifier.verify', return_value=(None, 1, ok_m['test_result'], None)), patch('Df.Harness.Git.BatchWorktreeLander.WorktreeMerger.merge', return_value=dict(ok_m)):
			b_ok = BatchWorktreeLander([wt_a, wt_b], cfg).land()
		rows = LandAttemptLedger.read_recent(root, ledger_path=lp)
		self.assertTrue(b_ok['valid'] and 1 == len(rows) and rows[0]['valid'] and '1' * 40 == rows[0]['main_head_sha'] and '2' * 40 == rows[0]['landed_head_sha'] and wt_b.as_posix() in rows[0]['worktrees'])
	# 2026-12-29
	# "Expose resumable cooperative worktree-land CLI ticket options":
	# https://github.com/dmitry-ai/harness/issues/1273
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		root, clk = (T139._dir('t12'), T139._clock(1_700_000_800.0))
		ldir = root / 'ꘖ/data/repo-leases'
		q = LandingQueue(root, leases_dir=ldir, clock=clk)
		tk = T139._enqueue((q, clk, root), 'res1', push=False)
		q.complete_ticket(tk.ticket_id, 'landed', result=T139._ok_single(root, tk))
		p = argparse.ArgumentParser()
		dfh_add_registered_parsers(p.add_subparsers(dest='cmd'), target_cmd='worktree-land')
		ns0 = p.parse_args(['worktree-land', '--repo', str(root), '--wait-ticket', tk.ticket_id, '--shell-wait-budget', '2.5'])
		self.assertTrue([] == ns0.worktree and root == ns0.repo and 2.5 == ns0.shell_wait_budget and (not hasattr(ns0, 'no_module_cache')))
		with patch('agent_tools.worktree_flow.project_paths', return_value=SimpleNamespace(data_dir=root / 'ꘖ/data')):
			r0 = dfh_exec_worktree_land(ns0)
			gone_wt = root / 'ꘖ/data/worktrees/removed-wt'
			r1 = dfh_exec_worktree_land(p.parse_args(['worktree-land', str(gone_wt), '--wait-ticket', tk.ticket_id]))
		self.assertTrue(r0['valid'] and r0['landed'] and r1['valid'] and r1['landed'])
	# 2026-12-29
	# "Expose resumable cooperative worktree-land CLI ticket options":
	# https://github.com/dmitry-ai/harness/issues/1273
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		root = T139._dir('t13')
		base = {'keep': False, 'no_tests': False, 'no_tests_reason': None, 'owner': 'o', 'push': False, 'record_impact': False, 'remove': False, 'repo': None, 'shell_wait_budget': 3.0, 'suite_timeout': None, 'tag': False, 'target': 'main', 'timeout': 60.0, 'wait_ticket': None, 'workers': 2, 'worktree': []}
		with self.assertRaises(ValueError):
			dispatch_worktree_land(SimpleNamespace(**{**base, 'keep': True, 'remove': True}))
		with self.assertRaises(ValueError):
			dispatch_worktree_land(SimpleNamespace(**base))
		wt = root / 'wt-b'
		wt.mkdir(exist_ok=True)
		(wt / '.git').write_text('gitdir: ../.git\n', encoding='utf-8')
		seen: list[dict] = []
		with patch('agent_tools.worktree_flow.GitRepoGate.main_repo', return_value=root), patch('agent_tools.worktree_flow.ensure_worktree_dir_ignored'), patch('agent_tools.worktree_flow._current_branch', return_value='task/b'), patch('agent_tools.worktree_land_flow.WorktreeLander', side_effect=lambda _m, _w, _b, o: (seen.append(o) or SimpleNamespace(land=lambda: {'landed': False, 'stage': 'queued_pending', 'valid': False}))):
			res = dispatch_worktree_land(SimpleNamespace(**{**base, 'worktree': [wt]}))
		self.assertTrue('queued_pending' == res['stage'] and 1 == len(seen) and 3.0 == seen[0]['shell_wait_budget'])
	# 2026-12-29
	# "Expose resumable cooperative worktree-land CLI ticket options":
	# https://github.com/dmitry-ai/harness/issues/1273
	# @used-by :mod:`unittest`
	def t14(self) -> None:
		root, clk = (T139._dir('t14'), T139._clock(1_700_000_900.0))
		ldir = root / 'ꘖ/data/repo-leases'
		q = LandingQueue(root, leases_dir=ldir, clock=clk)
		tk = T139._enqueue((q, clk, root), 'lead1', push=False)
		ns = SimpleNamespace(keep=False, no_tests=True, no_tests_reason=None, owner='o14', push=False, record_impact=False, remove=False, repo=root, shell_wait_budget=None, suite_timeout=None, tag=False, target='main', timeout=5.0, wait_ticket=tk.ticket_id, workers=1, worktree=[])
		ok_s = {'branch': tk.branch, 'head': tk.head_sha, 'landed': True, 'main_repo': root.as_posix(), 'pushed': False, 'removed': True, 'tag': None, 'tags': [], 'target_branch': 'main', 'test_result': {'ok': True, 'selection_mode': 'full_anchor', 'total_tests': 1}, 'test_runs': 1, 'valid': True, 'worktree': tk.worktree_path}
		with patch('agent_tools.worktree_flow.project_paths', return_value=SimpleNamespace(data_dir=root / 'ꘖ/data')), patch.object(RepoGate, 'git', return_value=b''), patch.object(RepoGate, 'run_read', return_value=SimpleNamespace(returncode=0, stdout=b'')), patch.object(DirtyMainChecker, 'find_blocking', return_value=[]), patch.object(WorktreeRebaseVerifier, 'verify', return_value=(None, 1, ok_s['test_result'], None)), patch.object(WorktreeMerger, 'merge', return_value=ok_s), patch.object(LandTimeoutEscalationSpecification, 'check_preflight', return_value=None), patch.object(LandAttemptLedger, 'record'), patch.object(ExecutionReceiptRepository, 'resolve_turns_dir', return_value=None):
			res = dispatch_worktree_land(ns)
		self.assertTrue(res['valid'] and res['landed'] and 'landed' == q.get_ticket(tk.ticket_id).status)
	# 2026-12-29
	# "Add deterministic contention verification tests for worktree-land components":
	# https://github.com/dmitry-ai/harness/issues/1250
	# @used-by :mod:`unittest`
	def t15(self) -> None:
		root, clk = (T139._dir('t15'), T139._clock(1_700_001_000.0))
		ldir = root / 'ꘖ/data/repo-leases'
		q = LandingQueue(root, leases_dir=ldir, clock=clk, git_read_fn=lambda a: SimpleNamespace(returncode=0 if 'dead0' in str(a) else 1))
		tks = [T139._enqueue((q, clk, root), f'ag{i}', push=True) for i in range(5)]
		q.claim_batch([tks[0].ticket_id], leader_pid=999999)
		batch_sizes: list[int] = []
		hooks = {'batch_land_fn': lambda ts: (batch_sizes.append(len(ts)) or T139._ok_batch(root, ts)), 'probe_merge_fn': lambda _t: (True, 'tr'), 'semantic_files_fn': lambda t: {f'scripts/{t.branch}.py'}, 'single_land_fn': lambda t: T139._ok_single(root, t)}
		with patch('Df.Harness.Git.LandingQueue.dfh_pid_is_alive', return_value=False):
			done = CooperativeBatchCoordinator(root, q, {'target_branch': 'main'}, hooks=hooks).drain_for_ticket(tks[0].ticket_id)
		self.assertTrue(None is not done and 'landed' == done.status and [5] == batch_sizes)
		gone = root / 'ꘖ/data/worktrees/deleted-ag4'
		ns = SimpleNamespace(keep=False, no_tests=False, no_tests_reason=None, owner='ag4', push=True, record_impact=False, remove=False, repo=None, shell_wait_budget=None, suite_timeout=None, tag=True, target='main', timeout=5.0, wait_ticket=tks[4].ticket_id, workers=2, worktree=[gone])
		res = dispatch_worktree_land(ns)
		self.assertTrue(res['valid'] and res['landed'] and '2026-12-29--5' == res['tag'])
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	# @used-by :meth:`T139.t10()`
	# @used-by :meth:`T139.t11()`
	# @used-by :meth:`T139.t12()`
	# @used-by :meth:`T139.t14()`
	# @used-by :meth:`T139.t15()`
	# @used-by :meth:`T139.t2()`
	# @used-by :meth:`T139.t3()`
	# @used-by :meth:`T139.t4()`
	# @used-by :meth:`T139.t7()`
	# @used-by :meth:`T139.t8()`
	# @used-by :meth:`T139.t9()`
	@staticmethod
	def _clock(start: float):
		st = [float(start)]
		# @used-by :meth:`T139._clock()`
		def _adv(sec: float) -> None:
			st[0] += max(0.0, float(sec))
		return SimpleNamespace(advance=_adv, monotonic=lambda: st[0], sleep=_adv, time=lambda: st[0])
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	# @used-by :meth:`T139.t1()`
	# @used-by :meth:`T139.t10()`
	# @used-by :meth:`T139.t11()`
	# @used-by :meth:`T139.t12()`
	# @used-by :meth:`T139.t13()`
	# @used-by :meth:`T139.t14()`
	# @used-by :meth:`T139.t15()`
	# @used-by :meth:`T139.t2()`
	# @used-by :meth:`T139.t3()`
	# @used-by :meth:`T139.t4()`
	# @used-by :meth:`T139.t5()`
	# @used-by :meth:`T139.t6()`
	# @used-by :meth:`T139.t7()`
	# @used-by :meth:`T139.t8()`
	# @used-by :meth:`T139.t9()`
	@classmethod
	def _dir(cls, name: str) -> Path:
		if None is cls._TMP:
			td = tempfile.TemporaryDirectory()
			atexit.register(td.cleanup)
			cls._TMP = Path(td.name).resolve()
		p = cls._TMP / name
		p.mkdir(parents=True, exist_ok=True)
		return p
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	# @used-by :meth:`T139.t12()`
	# @used-by :meth:`T139.t14()`
	# @used-by :meth:`T139.t15()`
	# @used-by :meth:`T139.t2()`
	# @used-by :meth:`T139.t3()`
	# @used-by :meth:`T139.t4()`
	# @used-by :meth:`T139.t7()`
	# @used-by :meth:`T139.t8()`
	@staticmethod
	def _enqueue(env: tuple[LandingQueue, SimpleNamespace, Path], name: str, *, push: bool):
		q, clk, root = env
		clk.advance(0.01)
		wt = root / f'wt-{name}'
		wt.mkdir(exist_ok=True)
		return q.enqueue({'branch': f'task/{name}', 'head_sha': (name.encode().hex() * 10)[:40], 'options': {'push': push, 'remove': True, 'run_tests': True, 'tag': True, 'target_branch': 'main'}, 'owner': f'o-{name}', 'pid': os.getpid(), 'worktree_path': str(wt)})
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	# @used-by :meth:`T139.t15()`
	# @used-by :meth:`T139.t2()`
	# @used-by :meth:`T139.t3()`
	# @used-by :meth:`T139.t8()`
	@staticmethod
	def _ok_batch(root: Path, tickets: list) -> dict:
		return {'batch': True, 'branches': [t.branch for t in tickets], 'head': tickets[-1].head_sha, 'land_mode': 'cooperative_batch', 'landed': True, 'main_repo': root.as_posix(), 'pushed': True, 'removed': True, 'tag': f'2026-12-29--{len(tickets)}', 'tags': [f'2026-12-29--{i + 1}' for i in range(len(tickets))], 'target_branch': 'main', 'test_result': {'ok': True, 'selection_mode': 'full_anchor', 'total_tests': 10}, 'test_runs': 1, 'tip_shas': [t.head_sha for t in tickets], 'valid': True, 'worktrees': [t.worktree_path for t in tickets]}
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	# @used-by :meth:`T139.t12()`
	# @used-by :meth:`T139.t15()`
	# @used-by :meth:`T139.t2()`
	# @used-by :meth:`T139.t3()`
	# @used-by :meth:`T139.t4()`
	# @used-by :meth:`T139.t7()`
	# @used-by :meth:`T139.t8()`
	@staticmethod
	def _ok_single(root: Path, ticket) -> dict:
		return {'branch': ticket.branch, 'head': ticket.head_sha, 'land_mode': 'cooperative_batch', 'landed': True, 'main_repo': root.as_posix(), 'pushed': True, 'removed': True, 'tag': '2026-12-29--1', 'tags': ['2026-12-29--1'], 'target_branch': 'main', 'test_result': {'ok': True, 'selection_mode': 'full_anchor', 'total_tests': 10}, 'test_runs': 1, 'valid': True, 'worktree': ticket.worktree_path}
if '__main__' == __name__:
	unittest.main()