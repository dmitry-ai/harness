# 2026-12-20 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Stabilize parallel test worker isolation across cleanup locks and canary probes":
# https://github.com/dmitry-ai/harness/issues/794
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
import json
import os
import sys
import tempfile
import threading
import time
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
# @used-by :mod:`unittest`
class Wave1WorkerIsolationTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_cleanup_lock_scoped_per_workspace_and_preserves_live_upwork(self) -> None:
		from Df.Harness.lib.cleanup_audit_ops import dfh_resolve_cleanup_lock_path
		from Df.Harness.lib.path_resolve import dfh_store_path, dfh_var_value
		with tempfile.TemporaryDirectory() as td:
			ws = Path(td).resolve() / 'isolated_ws'
			ws.mkdir(parents=True)
			resolved = dfh_resolve_cleanup_lock_path({'workspace_root': str(ws)})
			self.assertEqual((ws / '\ua616/data/cleanup.lock').resolve(), resolved.resolve())
			live_upwork = dfh_var_value('UPWORK_ROOT')
			self.assertEqual(dfh_store_path('cleanup_lock').resolve(), dfh_resolve_cleanup_lock_path({'workspace_root': live_upwork}).resolve())
			self.assertEqual(dfh_store_path('cleanup_lock').resolve(), dfh_resolve_cleanup_lock_path(None).resolve())
	# @used-by :mod:`unittest`
	def test_02_worker_semaphore_fair_share_heartbeat_and_barrier(self) -> None:
		from Df.Harness.TestRunner.WorkerSemaphore import WorkerSemaphore
		with patch.dict(os.environ, {}, clear=False):
			os.environ.pop('HARNESS_MAX_TEST_WORKERS', None)
			with patch('os.cpu_count', return_value=12):
				self.assertEqual(10, WorkerSemaphore.default_max_slots())
			with patch('os.cpu_count', return_value=4):
				self.assertEqual(4, WorkerSemaphore.default_max_slots())
		with tempfile.TemporaryDirectory() as td:
			sdir = Path(td).resolve() / 'slots'
			sdir.mkdir(parents=True)
			lease1 = WorkerSemaphore(10, max_slots=10, slots_dir=sdir, ttl_s=60.0).acquire()
			try:
				self.assertEqual(7, lease1['granted'])
				lease2 = WorkerSemaphore(10, max_slots=10, slots_dir=sdir, ttl_s=60.0, wait_timeout=0.1).acquire()
				try:
					self.assertEqual(3, lease2['granted'])
					self.assertTrue(lease2['reserved'])
				finally:
					WorkerSemaphore.release(lease2)
			finally:
				WorkerSemaphore.release(lease1)
			with WorkerSemaphore.slot_budget(2, max_slots=4, slots_dir=sdir, ttl_s=1.0, heartbeat_interval=0.05) as lease:
				slot_file = Path(lease['slot_file'])
				exp1 = float(json.loads(slot_file.read_text(encoding='utf-8'))['expires_at'])
				time.sleep(0.18)
				exp2 = float(json.loads(slot_file.read_text(encoding='utf-8'))['expires_at'])
				self.assertGreater(exp2, exp1)
				stopped_ev = threading.Event()
				stopped_ev.set()
				self.assertFalse(WorkerSemaphore.renew(lease, 60.0, stop_ev=stopped_ev))
				with WorkerSemaphore.exclusive_barrier(slots_dir=sdir, timeout=5.0) as barrier_path:
					self.assertEqual('.canary-barrier.lock', barrier_path.name)
					blocked = []
					# @used-by :meth:`Wave1WorkerIsolationTests.test_02_worker_semaphore_fair_share_heartbeat_and_barrier()`
					def _contender() -> None:
						try:
							with WorkerSemaphore.exclusive_barrier(slots_dir=sdir, timeout=0.15):
								blocked.append('acquired')
						except TimeoutError:
							blocked.append('timeout')
					th = threading.Thread(target=_contender)
					th.start()
					th.join(timeout=2.0)
					self.assertEqual(['timeout'], blocked)
	# 2026-12-23 "Replace wall-clock canary thresholds with deterministic CanaryStructuralBudget": https://github.com/dmitry-ai/harness/issues/838
	# 2026-12-24 "Remove default canary barrier lock and inject hang timeout overrides": https://github.com/dmitry-ai/harness/issues/880
	# @used-by :mod:`unittest`
	def test_03_canary_probe_separates_wall_clock_and_uses_worker_barrier(self) -> None:
		from Df.Harness.Runtime.CanaryProbe import CanaryProbe
		from Df.Harness.lib.snapshot_canary_ops import dfh_canary_barrier_ctx, dfh_is_parallel_worker_env
		with tempfile.TemporaryDirectory() as td:
			st = Path(td).resolve() / 'st'
			(st / 'scripts').mkdir(parents=True)
			slow = 'import json, sys, time\ndef _evaluate_payload(p):\n\ttime.sleep(0.05)\n\treturn {"decision": "allow"}\n'
			(st / 'scripts/check_rules_and_server_gate.py').write_text(slow, encoding='utf-8')
			ok_compat, det_compat = CanaryProbe(st, max_seconds=0.05, enforce_wall_clock=True, large_canary_fn=lambda _p: (True, '{}'), spec_canary_fn=lambda _p: (True, '{}')).run()
			self.assertTrue(ok_compat, det_compat)
			reopen = 'import json, sys\ndef _evaluate_payload(p):\n\ttp = p.get("transcriptPath", "")\n\tif tp:\n\t\tfor _ in range(4):\n\t\t\twith open(tp, "rb") as fh:\n\t\t\t\tfh.read(2)\n\treturn {"decision": "allow"}\n'
			(st / 'scripts/check_rules_and_server_gate.py').write_text(reopen, encoding='utf-8')
			ok_bad, det_bad = CanaryProbe(st, max_seconds=0.05, enforce_wall_clock=False, large_canary_fn=lambda _p: (True, '{}'), spec_canary_fn=lambda _p: (True, '{}')).run()
			self.assertFalse(ok_bad, det_bad)
			self.assertIn('open', det_bad.lower())
		with patch.dict(os.environ, {'HARNESS_TEST_IN_WORKER': '1'}):
			self.assertTrue(dfh_is_parallel_worker_env())
			with patch('Df.Harness.TestRunner.WorkerSemaphore.WorkerSemaphore.exclusive_barrier') as mock_bar:
				with dfh_canary_barrier_ctx():
					pass
				mock_bar.assert_not_called()
				with dfh_canary_barrier_ctx(serialize=True):
					pass
				mock_bar.assert_called_once()
	# @used-by :mod:`unittest`
	def test_04_diff_coverage_hook_overlay_strips_host_env_and_bounds_run_trace(self) -> None:
		from Df.Harness.Tdd.DiffCoverage import DiffCoverage
		from Df.Harness.Tdd.DiffCoverageHook import DiffCoverageHook
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			work = root / 'work'
			added = {'src/demo.py': [{'name': 'f', 'start_line': 1, 'end_line': 2}]}
			with patch.dict(os.environ, {'OPENCODE_CONFIG': '/leak/opencode.json', 'XDG_CONFIG_HOME': '/leak/xdg'}):
				overlay, cov_dir = DiffCoverageHook(root, added, work).prepare_env_overlay()
			self.assertNotIn('OPENCODE_CONFIG', overlay)
			self.assertNotIn('XDG_CONFIG_HOME', overlay)
			self.assertIn('HARNESS_DIFF_COV_TARGETS', overlay)
			self.assertEqual(str(cov_dir), overlay['HARNESS_DIFF_COV_DIR'])
			self.assertTrue((work / 'site/sitecustomize.py').is_file())
		with patch('Df.Harness.TestRunner.WorkerSemaphore.WorkerSemaphore.slot_budget') as mock_budget:
			mock_budget.return_value.__enter__.return_value = {'granted': 2}
			mock_budget.return_value.__exit__.return_value = False
			with patch.dict(os.environ, {'OPENCODE': '1', 'OPENCODE_SESSION_ID': 'sess-leak', 'XDG_CONFIG_HOME': '/leak/xdg'}):
				with patch('subprocess.run') as mock_run:
					mock_run.return_value.returncode = 0
					with tempfile.TemporaryDirectory() as td:
						DiffCoverage.run_trace(Path(td), {}, [Path(td) / 'test_a.py', Path(td) / 'test_b.py'])
					mock_budget.assert_called_once()
					argv = mock_run.call_args[0][0]
					run_env = mock_run.call_args[1]['env']
					self.assertNotIn('OPENCODE', run_env)
					self.assertNotIn('OPENCODE_SESSION_ID', run_env)
					self.assertNotIn('XDG_CONFIG_HOME', run_env)
					if '-n' in argv:
						self.assertEqual('2', argv[argv.index('-n') + 1])
if '__main__' == __name__:
	unittest.main()
