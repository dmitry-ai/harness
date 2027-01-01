# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Apps.Magento.Verify.IdeaPhpInspectionRunner import IdeaPhpInspectionRunner
from Df.Harness.Git.LandAttemptLedger import LandAttemptLedger
from Df.Harness.Git.LandSuiteRunner import LandSuiteRunner
from Df.Harness.Git.LandTimeoutEscalationSpecification import LandTimeoutEscalationSpecification
from Df.Harness.Git.LandingLease import LandingLease
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.Tdd.DiffCoverage import DiffCoverage
from Df.Harness.Tdd.PerTestDurationGate import PerTestDurationGate
from Df.Harness.TestRunner.ParallelRunner import ParallelRunner
from Df.Harness.TestRunner.PytestWorkstealRunner import PytestWorkstealRunner
from Df.Harness.TestRunner.SuiteRunner import SuiteRunner
from Df.Harness.TestRunner.WorkerSemaphore import WorkerSemaphore
from Df.Harness.TestRunner.WorkerSlotQueue import WorkerSlotQueue
from git_fixture_cache import FakeClock
import json
import os
import tempfile
import unittest
# 2026-12-29
# "Enforce fail-closed host worker admission and barriered duration confirmation":
# https://github.com/dmitry-ai/harness/issues/1259
class T135(unittest.TestCase):
	# 2026-12-29
	# "Enforce fail-closed host worker admission and barriered duration confirmation":
	# https://github.com/dmitry-ai/harness/issues/1259
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			clk = FakeClock()
			q = WorkerSlotQueue(Path(td), clock_fn=clk.monotonic, sleep_fn=clk.sleep)
			lease_a = q.acquire_slots('w-a', 2, 2, {'poll_interval': 0.1, 'ttl_s': 60.0, 'wait_timeout': 1.0})
			self.assertTrue(lease_a['reserved'] and 2 == lease_a['granted'])
			with self.assertRaises(TimeoutError):
				q.acquire_slots('w-b', 1, 2, {'poll_interval': 0.1, 'ttl_s': 60.0, 'wait_timeout': 0.3})
			self.assertTrue(0 < len(clk.sleeps))
			self.assertEqual([], list((Path(td) / '.waiters').glob('*.json')))
			self.assertTrue(WorkerSemaphore.release(lease_a))
			lease_b = q.acquire_slots('w-b', 1, 2, {'poll_interval': 0.1, 'ttl_s': 60.0, 'wait_timeout': 0.3})
			self.assertTrue(lease_b['reserved'] and 1 == lease_b['granted'])
			WorkerSemaphore.release(lease_b)
	# 2026-12-29
	# "Enforce fail-closed host worker admission and barriered duration confirmation":
	# https://github.com/dmitry-ai/harness/issues/1259
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			sdir, clk = (Path(td), FakeClock())
			(sdir / '.waiters').mkdir(parents=True)
			(sdir / 'w-dead.json').write_text(json.dumps({'acquired_at': clk.time(), 'expires_at': clk.time() + 120.0, 'owner': 'w-dead', 'pid': 999999, 'slots': 4}), encoding='utf-8')
			(sdir / '.waiters/00000000000000000001-w-dead.json').write_text(json.dumps({'enqueued_at': clk.time(), 'expires_at': clk.time() + 120.0, 'kind': 'slots', 'owner': 'w-dead', 'pid': 999999}), encoding='utf-8')
			q = WorkerSlotQueue(sdir, clock_fn=clk.monotonic, sleep_fn=clk.sleep)
			with patch('Df.Harness.TestRunner.WorkerSlotQueue._pid_is_alive', side_effect=lambda pid: pid == os.getpid()):
				lease = q.acquire_slots('w-live', 2, 4, {'poll_interval': 0.1, 'ttl_s': 60.0, 'wait_timeout': 0.5})
			self.assertTrue(lease['reserved'] and 2 == lease['granted'])
			self.assertFalse((sdir / 'w-dead.json').exists())
			self.assertFalse((sdir / '.waiters/00000000000000000001-w-dead.json').exists())
			WorkerSemaphore.release(lease)
	# 2026-12-29
	# "Enforce fail-closed host worker admission and barriered duration confirmation":
	# https://github.com/dmitry-ai/harness/issues/1259
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			sdir, clk = (Path(td), FakeClock())
			q = WorkerSlotQueue(sdir, clock_fn=clk.monotonic, sleep_fn=clk.sleep)
			lease_a = q.acquire_slots('w-a', 1, 2, {'poll_interval': 0.1, 'ttl_s': 60.0, 'wait_timeout': 1.0})
			with self.assertRaises(TimeoutError):
				q.acquire_barrier('bar-1', ttl_s=60.0, timeout=0.2, poll_interval=0.1)
			self.assertFalse((sdir / WorkerSlotQueue.BARRIER_LEASE).exists())
			WorkerSemaphore.release(lease_a)
			bar = q.acquire_barrier('bar-2', ttl_s=60.0, timeout=0.5, poll_interval=0.1)
			self.assertTrue(bar['reserved'] and (sdir / WorkerSlotQueue.BARRIER_LEASE).is_file())
			with self.assertRaises(TimeoutError):
				q.acquire_slots('w-blocked', 1, 2, {'poll_interval': 0.1, 'ttl_s': 60.0, 'wait_timeout': 0.2})
			self.assertTrue(q.renew_named(bar, 60.0))
			self.assertTrue(q.release_named(bar))
			lease_ok = q.acquire_slots('w-ok', 1, 2, {'poll_interval': 0.1, 'ttl_s': 60.0, 'wait_timeout': 0.2})
			self.assertTrue(lease_ok['reserved'])
			WorkerSemaphore.release(lease_ok)
	# 2026-12-29
	# "Enforce fail-closed host worker admission and barriered duration confirmation":
	# https://github.com/dmitry-ai/harness/issues/1259
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			sdir = Path(td).resolve()
			with WorkerSemaphore.full_suite_slot(slots_dir=sdir, timeout=1.0, ttl_s=60.0) as outer:
				self.assertTrue(outer['reserved'] and (not outer['reentrant']))
				with WorkerSemaphore.full_suite_slot(slots_dir=sdir, timeout=0.1, ttl_s=60.0) as inner:
					self.assertTrue(inner['reserved'] and inner['reentrant'])
				with WorkerSemaphore.exclusive_barrier(slots_dir=sdir, timeout=1.0) as b1:
					with WorkerSemaphore.exclusive_barrier(slots_dir=sdir, timeout=0.1) as b2:
						self.assertEqual(b1, b2)
			with patch.object(WorkerSemaphore, 'default_slots_dir', staticmethod(lambda: sdir)):
				with patch.dict(os.environ, {'HARNESS_TEST_IN_WORKER': '1', 'PYTEST_CURRENT_TEST': 'tests/x.py::t1'}):
					with WorkerSemaphore.full_suite_slot(slots_dir=None, timeout=0.1) as nw:
						self.assertEqual('nested-worker', nw['owner'])
					with WorkerSemaphore.exclusive_barrier(slots_dir=None, timeout=0.5) as c1, WorkerSemaphore.exclusive_barrier(slots_dir=None, timeout=0.1) as c2:
						self.assertTrue(sdir / '.canary-barrier.lock' == c1 == c2)
				with patch.dict(os.environ, {'HARNESS_TEST_IN_WORKER': '', 'PYTEST_CURRENT_TEST': 'tests/x.py::t1'}):
					with WorkerSemaphore.exclusive_barrier(slots_dir=None, timeout=0.1) as nb:
						self.assertTrue(str(nb).endswith(WorkerSlotQueue.BARRIER_LEASE))
	# 2026-12-29
	# "Enforce fail-closed host worker admission and barriered duration confirmation":
	# https://github.com/dmitry-ai/harness/issues/1259
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			tdir, events = (T135._seed_min_test(Path(td).resolve()), [])
			ok_suite = {'elapsed': 0.01, 'exit_code': 0, 'failed_modules': 0, 'module_durations': {}, 'module_timeout': 10.0, 'ok': True, 'passed_modules': 1, 'results': [], 'runner': 'pytest', 'skipped_tests': 0, 'timed_out_modules': 0, 'total_modules': 1, 'total_tests': 1, 'workers': 1}
			with patch.object(PytestWorkstealRunner, 'resolve_runner_mode', return_value='pytest'), patch.object(PytestWorkstealRunner, 'run_for_parallel', side_effect=AssertionError('unexpected')), patch.object(PytestWorkstealRunner, 'run_for_suite', return_value=ok_suite), patch.object(PerTestDurationGate, 'evaluate', side_effect=lambda *_a, **_k: (events.append('dur') or (True, [], {}))):
				p_res = ParallelRunner(tdir, workers=2, emit_receipt=False, slot_budget_fn=T135._timeout_ctx).run()
				s_res = SuiteRunner(tdir, workers=2, slot_budget_fn=T135._timeout_ctx).run()
				z_res = ParallelRunner(tdir, workers=2, emit_receipt=False, slot_budget_fn=T135._zero_ctx).run()
				SuiteRunner(tdir, workers=1, runner='pytest', slot_budget_fn=lambda _r: T135._trace_ctx(events)).run()
			with patch.object(WorkerSemaphore, 'slot_budget', staticmethod(T135._timeout_ctx)):
				d_res = DiffCoverage.run_trace(tdir.parent, {'a.py': [{'end_line': 2, 'name': 'f', 'start_line': 1}]}, [tdir / '1–20/1.py'])
			self.assertTrue((not p_res['ok']) and 'worker_slot_timeout' == p_res['failure_stage'] and p_res['timed_out'])
			self.assertTrue((not s_res['ok']) and 'worker_slot_timeout' == s_res['failure_stage'] and s_res['timed_out'])
			self.assertEqual('worker_slot_timeout', z_res['failure_stage'])
			self.assertTrue((not d_res['valid']) and 'worker_slot_timeout' == d_res['failure_stage'] and d_res['timed_out'])
			self.assertEqual(['enter', 'exit', 'dur'], events)
	# 2026-12-29
	# "Enforce fail-closed host worker admission and barriered duration confirmation":
	# https://github.com/dmitry-ai/harness/issues/1259
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root, sdir = (Path(td).resolve(), Path(td).resolve() / 'shards')
			sdir.mkdir()
			payload = {f'tests/1–20/4.py::T4::t{i}': {'call': 0.15, 'setup': 0.0, 'teardown': 0.0, 'total': 0.15} for i in range(1, 31)}
			(sdir / 'w0.json').write_text(json.dumps(payload), encoding='utf-8')
			batches, bar_hits = ([], [])
			ok_all = lambda _t, nids: (batches.append(len(nids)) or {n: {'call': 0.02, 'passed': True, 'setup': 0.0, 'teardown': 0.0, 'total': 0.02} for n in nids})
			with patch.object(PerTestDurationGate, 'BARRIER_FN', staticmethod(lambda: T135._trace_ctx(bar_hits))):
				ok1, v1, tel1 = PerTestDurationGate.evaluate(root, root / 'tests', sdir, total_tests=30, diff_files=(), confirm_fn=ok_all)
				bad_tail = lambda _t, nids: {n: {'call': 0.15 if n.endswith('::t28') else 0.02, 'passed': True, 'setup': 0.0, 'teardown': 0.0, 'total': 0.15 if n.endswith('::t28') else 0.02} for n in nids}
				ok2, v2, tel2 = PerTestDurationGate.evaluate(root, root / 'tests', sdir, total_tests=30, diff_files=(), confirm_fn=bad_tail)
			self.assertTrue(ok1 and (not v1) and tel1['host_contention_recovered'] and [10, 20] == batches and ['enter', 'exit', 'enter', 'exit'] == bar_hits)
			self.assertTrue((not ok2) and 1 == len(v2) and 'tests/1–20/4.py::T4::t28' in tel2['confirmed_breaches'])
			with patch.object(PerTestDurationGate, 'evaluate', staticmethod(lambda *_a, **_k: (False, ['slow'], {'confirmed_breaches': {'tests/1–20/4.py::T4::t28': {'total': 0.15}}}))):
				ok_l, _, res_l, _ = LandSuiteRunner(root, 'main', workers=1).run_suite(root / 'tests', anchor_fn=lambda _e: (True, 1, {'ok': True, 'total_tests': 1}, {'valid': True}))
			self.assertTrue((not ok_l) and '4' == res_l['failed_module'])
	# 2026-12-29
	# "Enforce fail-closed host worker admission and barriered duration confirmation":
	# https://github.com/dmitry-ai/harness/issues/1259
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			sdir, clk = (Path(td).resolve(), FakeClock())
			q = WorkerSlotQueue(sdir, clock_fn=clk.monotonic, sleep_fn=clk.sleep)
			lease = q.acquire_slots('w-a', 1, 2, {'poll_interval': 0.1, 'ttl_s': 60.0, 'wait_timeout': 1.0})
			q_boom = WorkerSlotQueue(sdir, clock_fn=clk.monotonic, sleep_fn=lambda _s: (_ for _ in ()).throw(RuntimeError('abort')))
			with self.assertRaises(RuntimeError):
				q_boom.acquire_barrier('bar-boom', ttl_s=60.0, timeout=0.5, poll_interval=0.1)
			self.assertFalse((sdir / WorkerSlotQueue.BARRIER_LEASE).exists())
			WorkerSemaphore.release(lease)
			with patch.dict(os.environ, {'HARNESS_TEST_IN_WORKER': '1', 'PYTEST_CURRENT_TEST': ''}), patch.object(WorkerSemaphore, 'default_slots_dir', staticmethod(lambda: sdir)):
				with WorkerSemaphore.exclusive_barrier(slots_dir=None, timeout=0.5) as nb:
					self.assertEqual(sdir / '.canary-barrier.lock', nb)
			with patch.object(WorkerSemaphore, 'full_suite_slot', staticmethod(lambda **_k: T135._timeout_ctx(1))):
				ok_fs, _, res_fs, _ = LandSuiteRunner(sdir, 'main', workers=1).run_suite(sdir, anchor_fn=lambda _e: (True, 1, {'ok': True, 'total_tests': 1}, {'valid': True}))
			self.assertTrue((not ok_fs) and 'worker_slot_timeout' == res_fs['failure_stage'])
	# 2026-12-29
	# "Add deterministic contention verification tests for worktree-land components":
	# https://github.com/dmitry-ai/harness/issues/1250
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			sdir, ws, clk = (root / 'slots', root / 'ws', FakeClock(1_700_000_000.0))
			(ws / '.idea/ws--1/.idea').mkdir(parents=True)
			(ws / 'A.php').write_text('<?php\n', encoding='utf-8')
			(root / 'df-idea.jar').write_text('j', encoding='utf-8')
			(root / 'inspect.bat').write_text('b', encoding='utf-8')
			(root / 'prof.xml').write_text('<profile version="1.0"><inspection_tool class="PhpUndefinedVariableInspection" enabled="true" level="ERROR"/></profile>', encoding='utf-8')
			q = WorkerSlotQueue(sdir, clock_fn=clk.monotonic, sleep_fn=clk.sleep)
			fs_a = q.acquire_full_suite('repo-a', ttl_s=60.0, timeout=1.0, poll_interval=0.1)
			opts = {'df_idea_jar': root / 'df-idea.jar', 'inspect_bat': root / 'inspect.bat', 'plugins_dir': root, 'profile_xml': root / 'prof.xml', 'project_root': ws}
			# 2026-12-31
			# "Filter IDEA inspection profiles by com.jetbrains.php and SQL descriptors":
			# https://github.com/dmitry-ai/harness/issues/1449
			with patch('Df.Apps.Magento.Verify.IdeaPhpInspectionRunner.IdeaPluginPruner.prepare_disabled_plugins', return_value={'active': False, 'errors': []}), patch('Df.Apps.Magento.Verify.IdeaPhpInspectionRunner.IdeaPluginPruner.php_and_sql_inspection_ids', return_value={'PhpUndefinedVariableInspection'}):
				r_to = IdeaPhpInspectionRunner(opts=opts, runner_fn=lambda *_a, **_k: (_ for _ in ()).throw(AssertionError('must not launch')), slot_ctx_fn=lambda _t: WorkerSemaphore.full_suite_slot(slots_dir=sdir, timeout=0.2, queue=q)).run_target(ws / 'A.php', timeout=0.2)
			self.assertTrue((not r_to['valid']) and 124 == r_to['exit_code'] and any(('full-suite slot' in e for e in r_to['errors'])) and q.release_named(fs_a))
			(sdir / WorkerSlotQueue.FULL_SUITE_LEASE).write_text(json.dumps({'acquired_at': clk.time(), 'expires_at': clk.time() + 120.0, 'owner': 'dead-fs', 'pid': 999999}), encoding='utf-8')
			with patch('Df.Harness.TestRunner.WorkerSlotQueue._pid_is_alive', side_effect=lambda p: p == os.getpid()):
				fs_b = q.acquire_full_suite('repo-b', ttl_s=60.0, timeout=0.5, poll_interval=0.1)
			self.assertTrue(fs_b['reserved'] and q.release_named(fs_b))
	# 2026-12-29
	# "Add deterministic contention verification tests for worktree-land components":
	# https://github.com/dmitry-ai/harness/issues/1250
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root, clk = (Path(td).resolve(), FakeClock(1_700_000_000.0))
			ldir = root / 'leases'
			a = LandingLease(root, owner='agent-a', leases_dir=ldir, clock=clk)
			b = LandingLease(root, owner='agent-b', leases_dir=ldir, clock=clk)
			self.assertTrue(a.acquire(wait=False, ttl=600.0)['acquired'])
			for _ in range(3):
				clk.advance(250.0)
				self.assertTrue(a.renew(ttl=600.0))
			self.assertFalse(b.acquire(wait=False, ttl=600.0)['acquired'])
			ep0 = int(a.status()['queue_epoch'])
			self.assertTrue(a.release()['released'])
			self.assertEqual(ep0 + 1, int(b.status()['queue_epoch']))
			self.assertTrue(b.acquire(wait=False, ttl=600.0)['acquired'])
			b.release()
	# 2026-12-29
	# "Add deterministic contention verification tests for worktree-land components":
	# https://github.com/dmitry-ai/harness/issues/1250
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root, sdir, lp = (Path(td).resolve(), Path(td).resolve() / 'sh', Path(td).resolve() / 'la.jsonl')
			wt = root / 'wt1'
			sdir.mkdir()
			wt.mkdir()
			(sdir / 'w0.json').write_text(json.dumps({f'tests/1–20/4.py::T4::t{i}': {'call': 0.14, 'setup': 0.0, 'teardown': 0.0, 'total': 0.14} for i in range(1, 29)}), encoding='utf-8')
			ok_cf = lambda _t, nids: {n: {'call': 0.01, 'passed': True, 'setup': 0.0, 'teardown': 0.0, 'total': 0.01} for n in nids}
			with patch.object(PerTestDurationGate, 'BARRIER_FN', staticmethod(lambda: T135._trace_ctx([]))):
				ok1, viol1, tel1 = PerTestDurationGate.evaluate(root, root / 'tests', sdir, total_tests=28, diff_files=(), confirm_fn=ok_cf)
			self.assertTrue(ok1 and (not viol1) and tel1['host_contention_recovered'])
			with patch.object(RepoGate, 'run_read', return_value=SimpleNamespace(returncode=0, stdout=b'')):
				for stg in ('queued_pending', 'worker_slot_timeout'):
					LandTimeoutEscalationSpecification.run_guarded(root, wt, 'task/w', target_branch='main', workers=2, run_fn=lambda s=stg: {'error': s, 'landed': False, 'stage': s, 'valid': False}, ledger_path=lp, turn_key='tk10')
				self.assertEqual([], LandAttemptLedger.read_recent(root, ledger_path=lp))
				for _ in range(2):
					LandTimeoutEscalationSpecification.run_guarded(root, wt, 'task/w', target_branch='main', workers=2, run_fn=lambda: {'error': 'slow', 'landed': False, 'stage': 'duration_ratchet', 'test_result': {'failed_module': '4', 'ok': False}, 'valid': False}, ledger_path=lp, turn_key='tk10')
				esc = LandTimeoutEscalationSpecification.run_guarded(root, wt, 'task/w', target_branch='main', workers=2, run_fn=lambda: {'landed': True, 'valid': True}, ledger_path=lp, turn_key='tk10')
			self.assertEqual(LandTimeoutEscalationSpecification.ESCALATION_STAGE, esc['stage'])
	# 2027-01-01
	# "Honor unrestricted CLI policy in LandTimeoutEscalationSpecification preflight":
	# https://github.com/dmitry-ai/harness/issues/1639
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		from Df.Harness.Gate.EmergencyOverrideStore import EmergencyOverrideStore
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			host_p, iso_p, wt, lp = (base / 'host', base / 'iso', base / 'iso/wt', base / 'iso/la.jsonl')
			tdir = host_p / 'ꘖ/data/turns'
			tdir.mkdir(parents=True)
			wt.mkdir(parents=True)
			cid_em, cid_st = ('11111111-1639-4111-8111-111111111111', '22222222-1639-4222-8222-222222222222')
			for tk, cid in (('tk-em', cid_em), ('tk-st', cid_st)):
				(tdir / f'{tk}.json').write_text(json.dumps({'conversation_id': cid, 'key': tk, 'status': 'open'}), encoding='utf-8')
			EmergencyOverrideStore.enable(tdir, cid_em, reason='outage', options={'trigger_source': 'slash_command'})
			with patch.object(RepoGate, 'run_read', return_value=SimpleNamespace(returncode=0, stdout=b'')):
				for _ in range(2):
					LandAttemptLedger.record(iso_p, worktree=wt, candidate_tree_sha='c', main_head_sha='m', workers=2, res={'error': 'slow', 'landed': False, 'stage': 'duration_ratchet', 'test_result': {'failed_module': '46', 'ok': False}, 'valid': False}, ledger_path=lp, turn_key='tk-st')
				with patch.dict(os.environ, {'ANTIGRAVITY_CONVERSATION_ID': cid_em, 'DF_HARNESS_POLICY_ROOT': str(host_p)}, clear=False):
					iso_r, st_r = (LandTimeoutEscalationSpecification.check_preflight(iso_p, wt, 'task/a', target_branch='main', workers=2, ledger_path=lp), LandTimeoutEscalationSpecification.check_preflight(host_p, wt, 'task/a', target_branch='main', workers=2, ledger_path=lp, turn_key='tk-st'))
				with patch.dict(os.environ, {'ANTIGRAVITY_CONVERSATION_ID': cid_st, 'DF_HARNESS_POLICY_ROOT': str(host_p)}, clear=False):
					em_r = LandTimeoutEscalationSpecification.check_preflight(host_p, wt, 'task/a', target_branch='main', workers=2, ledger_path=lp, turn_key='tk-em')
		self.assertEqual((LandTimeoutEscalationSpecification.ESCALATION_STAGE, LandTimeoutEscalationSpecification.ESCALATION_STAGE, None), (iso_r['stage'], st_r['stage'], em_r))
	# 2026-12-29
	# "Enforce fail-closed host worker admission and barriered duration confirmation":
	# https://github.com/dmitry-ai/harness/issues/1259
	# @used-by :meth:`T135.t5()`
	@staticmethod
	def _seed_min_test(root: Path) -> Path:
		bdir = root / 'tests/1–20'
		bdir.mkdir(parents=True)
		(bdir / '1.py').write_text('import unittest\nclass T1(unittest.TestCase):\n\tdef t1(self):\n\t\tself.assertTrue(True)\n', encoding='utf-8')
		return root / 'tests'
	# 2026-12-29
	# "Enforce fail-closed host worker admission and barriered duration confirmation":
	# https://github.com/dmitry-ai/harness/issues/1259
	# @used-by :meth:`T135.t5()`
	# @used-by :meth:`T135.t7()`
	@staticmethod
	@contextmanager
	def _timeout_ctx(_req: int):
		raise TimeoutError('slot timeout')
		yield {}
	# 2026-12-29
	# "Enforce fail-closed host worker admission and barriered duration confirmation":
	# https://github.com/dmitry-ai/harness/issues/1259
	# @used-by :meth:`T135.t10()`
	# @used-by :meth:`T135.t5()`
	# @used-by :meth:`T135.t6()`
	@staticmethod
	@contextmanager
	def _trace_ctx(events: list[str]):
		events.append('enter')
		try:
			yield {'granted': 1, 'reserved': True}
		finally:
			events.append('exit')
	# 2026-12-29
	# "Enforce fail-closed host worker admission and barriered duration confirmation":
	# https://github.com/dmitry-ai/harness/issues/1259
	# @used-by :meth:`T135.t5()`
	@staticmethod
	@contextmanager
	def _zero_ctx(_req: int):
		yield {'granted': 0, 'reserved': False}
