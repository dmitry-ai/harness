# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Harness.Git.LandAttemptLedger import LandAttemptLedger
from Df.Harness.Git.LandTimeoutEscalationSpecification import LandTimeoutEscalationSpecification
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.Receipt.PerTestDurationPlugin import PerTestDurationPlugin
from Df.Harness.Tdd.TestLayoutSpecification import TestLayoutSpecification
from Df.Harness.TestRunner.UnittestDurationRunner import UnittestDurationRunner
import os
import tempfile
import unittest
# 2026-12-30
# "Implement local warm anti-jitter retries in duration test runners":
# https://github.com/dmitry-ai/harness/issues/1396
class T182(unittest.TestCase):
	# 2026-12-30
	# "Implement local warm anti-jitter retries in duration test runners":
	# https://github.com/dmitry-ai/harness/issues/1396
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		self.assertEqual(2, PerTestDurationPlugin.MAX_LOCAL_RETRIES)
		pl = PerTestDurationPlugin(shards_dir=None)
		logged, seen_next = ([], [])
		item = SimpleNamespace(ihook=SimpleNamespace(pytest_runtest_logfinish=lambda **_k: None, pytest_runtest_logreport=lambda report: logged.append(report), pytest_runtest_logstart=lambda **_k: None), location=('t.py', 1, 't1'), nodeid='tests/1–20/1.py::T1::t1')
		durs = iter((0.15, 0.02))
		# @used-by :meth:`T182.t1()`
		def _proto(it, *, log=True, nextitem=None):
			seen_next.append((log, nextitem))
			rep = SimpleNamespace(duration=next(durs), longrepr=None, nodeid=it.nodeid, outcome='passed', when='call')
			pl.record_report(rep)
			return [rep]
		with patch('_pytest.runner.runtestprotocol', side_effect=_proto):
			self.assertTrue(pl.pytest_runtest_protocol(item, 'next-item'))
		self.assertEqual([(False, None), (False, None)], seen_next)
		self.assertTrue(1 == len(logged) and 'passed' == logged[0].outcome)
	# 2026-12-30
	# "Implement local warm anti-jitter retries in duration test runners":
	# https://github.com/dmitry-ai/harness/issues/1396
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		pl = PerTestDurationPlugin(shards_dir=None)
		logged, calls = ([], [])
		item = SimpleNamespace(ihook=SimpleNamespace(pytest_runtest_logfinish=lambda **_k: None, pytest_runtest_logreport=lambda report: logged.append(report), pytest_runtest_logstart=lambda **_k: None), location=('t.py', 1, 't2'), nodeid='tests/1–20/1.py::T1::t2')
		# @used-by :meth:`T182.t2()`
		def _slow(it, *, log=True, nextitem=None):
			calls.append(nextitem)
			rep = SimpleNamespace(duration=0.14, longrepr=None, nodeid=it.nodeid, outcome='passed', when='call')
			pl.record_report(rep)
			return [rep]
		with patch('_pytest.runner.runtestprotocol', side_effect=_slow):
			self.assertTrue(pl.pytest_runtest_protocol(item, 'nxt'))
		self.assertEqual([None, None, 'nxt'], calls)
		self.assertTrue(1 == len(logged) and 'failed' == logged[0].outcome and 'PER-TEST-DURATION-GATE' in str(logged[0].longrepr))
		with tempfile.TemporaryDirectory() as td:
			self.assertIsNone(PerTestDurationPlugin(shards_dir=Path(td)).pytest_runtest_protocol(item, 'nxt'))
	# 2026-12-30
	# "Implement local warm anti-jitter retries in duration test runners":
	# https://github.com/dmitry-ai/harness/issues/1396
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		self.assertEqual(2, UnittestDurationRunner.MAX_LOCAL_RETRIES)
		tdir = Path(__file__).resolve().parents[1]
		ticks = iter((1.0, 1.16, 2.0, 2.02))
		rc = UnittestDurationRunner.run_nodeids(tdir, ['tests/1–20/1.py::T1::t2'], shards_dir=None, perf_counter_fn=lambda: next(ticks))
		self.assertEqual(0, rc)
	# 2026-12-30
	# "Implement local warm anti-jitter retries in duration test runners":
	# https://github.com/dmitry-ai/harness/issues/1396
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		tdir = Path(__file__).resolve().parents[1]
		slow_ticks = iter((1.0, 1.15, 2.0, 2.14, 3.0, 3.13))
		self.assertEqual(1, UnittestDurationRunner.run_nodeids(tdir, ['tests/1–20/1.py::T1::t2'], shards_dir=None, perf_counter_fn=lambda: next(slow_ticks)))
		fail_ticks = iter((1.0, 1.25))
		with patch.object(TestLayoutSpecification, 'is_test_method_name', return_value=False):
			self.assertEqual(1, UnittestDurationRunner.run_nodeids(tdir, ['tests/1–20/1.py::T1::t2'], shards_dir=None, perf_counter_fn=lambda: next(fail_ticks)))
	# 2026-12-30
	# "Add active sibling repair deduplication to LandTimeoutEscalationSpecification":
	# https://github.com/dmitry-ai/harness/issues/1397
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		self.assertEqual((2700, 'awaiting_active_repair_worktree'), (LandTimeoutEscalationSpecification.ACTIVE_REPAIR_TTL_SECONDS, LandTimeoutEscalationSpecification.AWAITING_REPAIR_STAGE))
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			wt, sib, lp = (root / 'wt', root / 'sib', root / 'la.jsonl')
			wt.mkdir()
			(sib / '.git').mkdir(parents=True)
			(sib / '.git/index').write_text('x', encoding='utf-8')
			os.utime(sib / '.git/index', (1_700_000_000, 1_700_000_000))
			porc = f'worktree {root.as_posix()}\nbranch refs/heads/main\n\nworktree {wt.as_posix()}\nbranch refs/heads/task/a\n\nworktree {sib.as_posix()}\nbranch refs/heads/task/fix\n'.encode()
			with patch.object(RepoGate, 'run_read', side_effect=lambda a, check=False: SimpleNamespace(returncode=0, stdout=porc if 'worktree' == a[0] else (b'1699990000\n' if 'log' == a[0] else (b' M scripts/Df/Harness/Tdd/PerTestDurationGate.py\n' if 'status' == a[0] else b'')))), patch.object(LandTimeoutEscalationSpecification, 'CLOCK_FN', staticmethod(lambda: 1_700_001_000.0)):
				for stg in ('transient_host_contention', 'awaiting_active_repair_worktree'):
					LandTimeoutEscalationSpecification.run_guarded(root, wt, 'task/a', target_branch='main', workers=2, run_fn=lambda s=stg: {'error': s, 'landed': False, 'stage': s, 'valid': False}, ledger_path=lp, turn_key='tk')
				self.assertEqual([], LandAttemptLedger.read_recent(root, ledger_path=lp))
				for _ in range(2):
					LandTimeoutEscalationSpecification.run_guarded(root, wt, 'task/a', target_branch='main', workers=2, run_fn=lambda: {'error': 'slow', 'landed': False, 'stage': 'duration_ratchet', 'test_result': {'failed_module': '46', 'ok': False}, 'valid': False}, ledger_path=lp, turn_key='tk')
				res = LandTimeoutEscalationSpecification.check_preflight(root, wt, 'task/a', target_branch='main', workers=2, ledger_path=lp)
		self.assertTrue(None is not res and 'awaiting_active_repair_worktree' == res['stage'] and 'task/fix' == res['active_repair_branch'])
	# 2026-12-30
	# "Add active sibling repair deduplication to LandTimeoutEscalationSpecification":
	# https://github.com/dmitry-ai/harness/issues/1397
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			wt, sib, lp = (root / 'wt', root / 'sib', root / 'la.jsonl')
			wt.mkdir()
			(sib / '.git').mkdir(parents=True)
			(sib / '.git/index').write_text('x', encoding='utf-8')
			os.utime(sib / '.git/index', (1_700_000_000, 1_700_000_000))
			porc = f'worktree {sib.as_posix()}\nbranch refs/heads/task/stale\n'.encode()
			with patch.object(RepoGate, 'run_read', side_effect=lambda a, check=False: SimpleNamespace(returncode=0, stdout=porc if 'worktree' == a[0] else (b'1700000000\n' if 'log' == a[0] else (b' M scripts/Df/Harness/Tdd/PerTestDurationGate.py\n' if 'status' == a[0] else b'')))), patch.object(LandTimeoutEscalationSpecification, 'CLOCK_FN', staticmethod(lambda: 1_700_003_600.0)):
				for _ in range(2):
					LandTimeoutEscalationSpecification.run_guarded(root, wt, 'task/a', target_branch='main', workers=2, run_fn=lambda: {'error': 'slow', 'landed': False, 'stage': 'duration_ratchet', 'test_result': {'failed_module': '46', 'ok': False}, 'valid': False}, ledger_path=lp, turn_key='tk')
				res = LandTimeoutEscalationSpecification.check_preflight(root, wt, 'task/a', target_branch='main', workers=2, ledger_path=lp)
		self.assertTrue(None is not res and LandTimeoutEscalationSpecification.ESCALATION_STAGE == res['stage'])
if '__main__' == __name__:
	unittest.main()