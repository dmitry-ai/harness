# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from contextlib import contextmanager
# 2026-12-23 "Harden pytest narrowing guards and host browser slot scheduling": https://github.com/dmitry-ai/harness/issues/862
from contextvars import ContextVar
from pathlib import Path
from typing import Any
from agent_tools.landing_lease import _pid_is_alive
from agent_tools.path_registry import project_paths
from agent_tools.runtime import PRIMARY
from agent_tools.storage import locked, replace_bytes
import json
import os
import threading
import time
import uuid
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
class WorkerSemaphore:
	# 2026-12-23 "Harden pytest narrowing guards and host browser slot scheduling": https://github.com/dmitry-ai/harness/issues/862
	__BROWSER_LEASE_NAME = '.browser-slot.lease'
	__BROWSER_LOCK_NAME = '.browser-slot.lock'
	_HELD_BROWSER_DIRS: ContextVar[tuple[str, ...]] = ContextVar('harness_browser_slot_dirs', default=())
	# 2026-12-20 "Stabilize parallel test worker isolation across cleanup locks and canary probes": https://github.com/dmitry-ai/harness/issues/794
	# @used-by :func:`agent_tools.worker_semaphore.acquire_worker_slots()`
	# @used-by :meth:`WorkerSemaphore.slot_budget()`
	# @used-by :meth:`test_df_harness_s11_wave2b.DfHarnessS11Wave2bTests.test_perf_and_test_runner_classes()`
	# @used-by :meth:`test_df_harness_s11_wave2b_perf_runner_cov.DfHarnessS11Wave2bPerfRunnerCovTests.test_runner_process_tree_watchdog_semaphore_and_pytest_modes()`
	# @used-by :meth:`test_w1a_narrow_flags_and_browser_slot.W1aNarrowFlagsAndBrowserSlotTests.test_03_worker_semaphore_browser_slot_is_reentrant_isolated_from_json_and_recovers_dead_pid()`
	# @used-by :meth:`test_wave1_worker_isolation.Wave1WorkerIsolationTests.test_02_worker_semaphore_fair_share_heartbeat_and_barrier()`
	def __init__(self, requested: int, *, max_slots: int | None=None, slots_dir: Path | str | None=None, ttl_s: float=120.0, wait_timeout: float=30.0, poll_interval: float=0.1) -> None:
		self.__requested = requested
		self.__max_slots = max_slots
		self.__slots_dir = slots_dir
		self.__ttl_s = ttl_s
		self.__wait_timeout = wait_timeout
		self.__poll_interval = poll_interval
	# @used-by :func:`agent_tools.worker_semaphore.acquire_worker_slots()`
	# @used-by :meth:`WorkerSemaphore.slot_budget()`
	# @used-by :meth:`test_df_harness_s11_wave2b.DfHarnessS11Wave2bTests.test_perf_and_test_runner_classes()`
	# @used-by :meth:`test_df_harness_s11_wave2b_perf_runner_cov.DfHarnessS11Wave2bPerfRunnerCovTests.test_runner_process_tree_watchdog_semaphore_and_pytest_modes()`
	# @used-by :meth:`test_w1a_narrow_flags_and_browser_slot.W1aNarrowFlagsAndBrowserSlotTests.test_03_worker_semaphore_browser_slot_is_reentrant_isolated_from_json_and_recovers_dead_pid()`
	# @used-by :meth:`test_wave1_worker_isolation.Wave1WorkerIsolationTests.test_02_worker_semaphore_fair_share_heartbeat_and_barrier()`
	def acquire(self) -> dict[str, Any]:
		req = max(1, int(self.__requested))
		cap = max(1, int(self.__max_slots)) if None is not self.__max_slots else WorkerSemaphore.default_max_slots()
		sdir = WorkerSemaphore.__resolve_slots_dir(self.__slots_dir)
		owner = f'w-{os.getpid()}-{uuid.uuid4().hex[:8]}'
		eff_ttl = max(1.0, float(self.__ttl_s))
		deadline = time.monotonic() + max(0.0, float(self.__wait_timeout))
		lease = WorkerSemaphore.__try_reserve_once(sdir, owner, req, cap, eff_ttl)
		while None is lease and time.monotonic() < deadline:
			time.sleep(min(max(0.01, float(self.__poll_interval)), max(0.01, deadline - time.monotonic())))
			lease = WorkerSemaphore.__try_reserve_once(sdir, owner, req, cap, eff_ttl)
		return lease if None is not lease else {'granted': 1, 'max_slots': cap, 'owner': owner, 'requested': req, 'reserved': False, 'slot_file': None}
	# 2026-12-23 "Harden pytest narrowing guards and host browser slot scheduling": https://github.com/dmitry-ai/harness/issues/862
	# @used-by :meth:`WorkerSemaphore.browser_slot()`
	@staticmethod
	def __acquire_browser_lease(sdir: Path, ttl_s: float, timeout: float, poll_interval: float) -> dict[str, Any]:
		sdir.mkdir(parents=True, exist_ok=True)
		owner = f'b-{os.getpid()}-{uuid.uuid4().hex[:8]}'
		deadline = time.monotonic() + max(0.0, float(timeout))
		lease = WorkerSemaphore.__try_reserve_browser(sdir, owner, ttl_s)
		while None is lease and time.monotonic() < deadline:
			time.sleep(min(max(0.01, float(poll_interval)), max(0.01, deadline - time.monotonic())))
			lease = WorkerSemaphore.__try_reserve_browser(sdir, owner, ttl_s)
		if None is lease:
			raise TimeoutError(f'Timed out waiting for browser slot in {sdir} after {float(timeout):.1f}s')
		return lease
	# 2026-12-23 "Harden pytest narrowing guards and host browser slot scheduling": https://github.com/dmitry-ai/harness/issues/862
	# @used-by :meth:`WorkerSemaphore.__try_reserve_browser()`
	@staticmethod
	def __browser_lease_alive(path: Path, now: float) -> bool:
		r = False
		try:
			raw = json.loads(path.read_text(encoding='utf-8'))
			if isinstance(raw, dict):
				exp, pid = (float(raw.get('expires_at') or 0.0), raw.get('pid'))
				r = now < exp and (not isinstance(pid, int) or _pid_is_alive(pid))
		except (OSError, TypeError, ValueError):
			r = False
		return r
	# @used-by :meth:`WorkerSemaphore.__try_reserve_once()`
	@staticmethod
	def __read_live_slots(path: Path, now: float) -> int:
		r = 0
		try:
			raw = json.loads(path.read_text(encoding='utf-8'))
			if isinstance(raw, dict):
				exp, slots, pid = (float(raw.get('expires_at') or 0.0), int(raw.get('slots') or 0), raw.get('pid'))
				if now < exp and 0 < slots and (not isinstance(pid, int) or _pid_is_alive(pid)):
					r = slots
		except (OSError, TypeError, ValueError):
			r = 0
		if 0 == r:
			try:
				path.unlink(missing_ok=True)
			except OSError:
				pass
		return r
	# 2026-12-23 "Harden pytest narrowing guards and host browser slot scheduling": https://github.com/dmitry-ai/harness/issues/862
	# @used-by :meth:`WorkerSemaphore.browser_slot()`
	@staticmethod
	def __release_browser_lease(lease: dict[str, Any]) -> None:
		sf = Path(str(lease['slot_file']))
		try:
			with locked(sf.parent / WorkerSemaphore.__BROWSER_LOCK_NAME):
				if sf.is_file():
					try:
						raw = json.loads(sf.read_text(encoding='utf-8'))
					except (OSError, ValueError):
						raw = {}
					if not isinstance(raw, dict) or lease.get('owner') == raw.get('owner'):
						sf.unlink(missing_ok=True)
		except OSError:
			pass
	# 2026-12-23 "Harden pytest narrowing guards and host browser slot scheduling": https://github.com/dmitry-ai/harness/issues/862
	# @used-by :meth:`WorkerSemaphore.__start_browser_heartbeat()`
	@staticmethod
	def __renew_browser_lease(lease: dict[str, Any], ttl_s: float, stop_ev: threading.Event) -> bool:
		sf, r = (Path(str(lease['slot_file'])), False)
		try:
			with locked(sf.parent / WorkerSemaphore.__BROWSER_LOCK_NAME):
				if (not stop_ev.is_set()) and sf.is_file():
					raw = json.loads(sf.read_text(encoding='utf-8'))
					if isinstance(raw, dict) and lease.get('owner') == raw.get('owner'):
						raw['expires_at'] = time.time() + max(1.0, float(ttl_s))
						replace_bytes(sf, (json.dumps(raw, ensure_ascii=False, indent='\t', sort_keys=True) + '\n').encode('utf-8'))
						r = True
		except (OSError, TypeError, ValueError):
			r = False
		return r
	# @used-by :meth:`WorkerSemaphore.acquire()`
	# @used-by :meth:`WorkerSemaphore.browser_slot()`
	# @used-by :meth:`WorkerSemaphore.exclusive_barrier()`
	@staticmethod
	def __resolve_slots_dir(slots_dir: Path | str | None) -> Path:
		return WorkerSemaphore.default_slots_dir() if None is slots_dir else Path(slots_dir).resolve()
	# 2026-12-23 "Harden pytest narrowing guards and host browser slot scheduling": https://github.com/dmitry-ai/harness/issues/862
	# @used-by :meth:`WorkerSemaphore.browser_slot()`
	@staticmethod
	def __start_browser_heartbeat(lease: dict[str, Any], ttl_s: float, interval_s: float | None=None) -> tuple[threading.Event, threading.Thread]:
		stop_ev, eff_ttl = (threading.Event(), max(1.0, float(ttl_s)))
		iv = max(0.02, float(interval_s)) if None is not interval_s else min(15.0, max(0.05, eff_ttl / 3.0))
		# @used-by :meth:`WorkerSemaphore.__start_browser_heartbeat()`
		def _loop() -> None:
			while not stop_ev.wait(iv):
				if not WorkerSemaphore.__renew_browser_lease(lease, eff_ttl, stop_ev):
					break
		th = threading.Thread(target=_loop, daemon=True)
		th.start()
		return (stop_ev, th)
	# 2026-12-20 "Stabilize parallel test worker isolation across cleanup locks and canary probes": https://github.com/dmitry-ai/harness/issues/794
	# @used-by :meth:`WorkerSemaphore.slot_budget()`
	@staticmethod
	def __start_heartbeat(lease: dict[str, Any], ttl_s: float, interval_s: float | None=None) -> tuple[threading.Event, threading.Thread] | None:
		r: tuple[threading.Event, threading.Thread] | None = None
		if isinstance(lease, dict) and lease.get('reserved') and lease.get('slot_file'):
			stop_ev = threading.Event()
			eff_ttl = max(1.0, float(ttl_s))
			iv = max(0.02, float(interval_s)) if None is not interval_s else min(30.0, max(0.05, eff_ttl / 3.0))
			# @used-by :meth:`WorkerSemaphore.__start_heartbeat()`
			def _loop() -> None:
				while not stop_ev.wait(iv):
					if not WorkerSemaphore.renew(lease, eff_ttl, stop_ev=stop_ev):
						break
			th = threading.Thread(target=_loop, daemon=True)
			th.start()
			r = (stop_ev, th)
		return r
	# 2026-12-23 "Harden pytest narrowing guards and host browser slot scheduling": https://github.com/dmitry-ai/harness/issues/862
	# @used-by :meth:`WorkerSemaphore.__acquire_browser_lease()`
	@staticmethod
	def __try_reserve_browser(sdir: Path, owner: str, ttl_s: float) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		with locked(sdir / WorkerSemaphore.__BROWSER_LOCK_NAME):
			now, sf = (time.time(), sdir / WorkerSemaphore.__BROWSER_LEASE_NAME)
			if not WorkerSemaphore.__browser_lease_alive(sf, now):
				payload = {'acquired_at': now, 'expires_at': now + ttl_s, 'owner': owner, 'pid': os.getpid()}
				replace_bytes(sf, (json.dumps(payload, ensure_ascii=False, indent='\t', sort_keys=True) + '\n').encode('utf-8'))
				r = {'owner': owner, 'reentrant': False, 'reserved': True, 'slot_file': sf.as_posix()}
		return r
	# @used-by :meth:`WorkerSemaphore.acquire()`
	@staticmethod
	def __try_reserve_once(sdir: Path, owner: str, req: int, cap: int, ttl_s: float) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		with locked(sdir / '.slots.lock'):
			now = time.time()
			used = sum((WorkerSemaphore.__read_live_slots(p, now) for p in sorted(sdir.glob('*.json'))))
			free = max(0, cap - used)
			if 0 < free:
				# 2026-12-20 "Stabilize parallel test worker isolation across cleanup locks and canary probes": https://github.com/dmitry-ai/harness/issues/794
				fair = cap - max(2, cap // 3) if 6 <= cap and 0 == used else free
				granted = min(req, free, fair)
				slot_file = sdir / f'{owner}.json'
				payload = {'acquired_at': now, 'expires_at': now + ttl_s, 'owner': owner, 'pid': os.getpid(), 'slots': granted}
				replace_bytes(slot_file, (json.dumps(payload, ensure_ascii=False, indent='\t', sort_keys=True) + '\n').encode('utf-8'))
				r = {'granted': granted, 'max_slots': cap, 'owner': owner, 'requested': req, 'reserved': True, 'slot_file': slot_file.as_posix()}
		return r
	# 2026-12-23 "Harden pytest narrowing guards and host browser slot scheduling": https://github.com/dmitry-ai/harness/issues/862
	# @used-by :meth:`Df.Harness.Text.Browser.ChromePipeRunner.ChromePipeRunner.run()`
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeSettingsPipeRunner.ChromeSettingsPipeRunner.__execute()`
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeSettingsSyncer.ChromeSettingsSyncer.sync()`
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeWorkspaceRestarter.ChromeWorkspaceRestarter.restart()`
	# @used-by :meth:`Df.Harness.Text.Browser.HeadlessShell.HeadlessShell.__enter__()`
	# @used-by :meth:`live.test_live_chrome_extension_installer.LiveChromeExtensionInstallerTests._assert_harness_ping()`
	# @used-by :meth:`live.test_live_chrome_extension_installer.LiveChromeExtensionInstallerTests._assert_persisted()`
	# @used-by :meth:`live.test_live_chrome_ua_extension.LiveChromeUaExtensionTests.test_01_live_chrome_loads_extension_from_unicode_path_and_syncs_http_js_and_app_version()`
	# @used-by :meth:`live.test_live_chrome_ua_extension.LiveChromeUaExtensionTests.test_02_dynamic_feed_update_propagates_to_http_and_js()`
	# @used-by :meth:`test_w1a_narrow_flags_and_browser_slot.W1aNarrowFlagsAndBrowserSlotTests.test_03_worker_semaphore_browser_slot_is_reentrant_isolated_from_json_and_recovers_dead_pid()`
	@staticmethod
	def browser_slot(*, slots_dir: Path | str | None=None, timeout: float=180.0, ttl_s: float=60.0, poll_interval: float=0.1, heartbeat_interval: float | None=None):
		# @used-by :meth:`WorkerSemaphore.browser_slot()`
		@contextmanager
		def _ctx():
			sdir = WorkerSemaphore.__resolve_slots_dir(slots_dir)
			key, held = (sdir.as_posix().lower(), WorkerSemaphore._HELD_BROWSER_DIRS.get())
			if key in held:
				yield {'owner': 'reentrant', 'reentrant': True, 'reserved': True, 'slot_file': (sdir / WorkerSemaphore.__BROWSER_LEASE_NAME).as_posix()}
			else:
				eff_ttl = max(1.0, float(ttl_s))
				lease = WorkerSemaphore.__acquire_browser_lease(sdir, eff_ttl, timeout, poll_interval)
				hb = WorkerSemaphore.__start_browser_heartbeat(lease, eff_ttl, heartbeat_interval)
				tok = WorkerSemaphore._HELD_BROWSER_DIRS.set(held + (key,))
				try:
					yield lease
				finally:
					WorkerSemaphore._HELD_BROWSER_DIRS.reset(tok)
					hb[0].set()
					hb[1].join(timeout=2.0)
					WorkerSemaphore.__release_browser_lease(lease)
		return _ctx()
	# @used-by :func:`agent_tools.worker_semaphore.default_max_slots()`
	# @used-by :meth:`Df.Harness.Tdd.DiffCoverage.DiffCoverage.run_trace()`
	# @used-by :meth:`Df.Harness.TestRunner.ParallelRunner.ParallelRunner.default_worker_count()`
	# @used-by :meth:`WorkerSemaphore.acquire()`
	# @used-by :meth:`test_wave1_worker_isolation.Wave1WorkerIsolationTests.test_02_worker_semaphore_fair_share_heartbeat_and_barrier()`
	@staticmethod
	def default_max_slots() -> int:
		raw = str(os.environ.get('HARNESS_MAX_TEST_WORKERS') or '').strip()
		# 2026-12-20 "Stabilize parallel test worker isolation across cleanup locks and canary probes": https://github.com/dmitry-ai/harness/issues/794
		return int(raw) if raw.isdigit() and 0 < int(raw) else min(10, max(4, (os.cpu_count() or 4) - 2))
	# @used-by :func:`agent_tools.worker_semaphore.default_slots_dir()`
	# @used-by :meth:`WorkerSemaphore.__resolve_slots_dir()`
	@staticmethod
	def default_slots_dir() -> Path:
		return project_paths(PRIMARY).data_dir / 'test-worker-slots'
	# 2026-12-20 "Stabilize parallel test worker isolation across cleanup locks and canary probes": https://github.com/dmitry-ai/harness/issues/794
	# @used-by :func:`Df.Harness.lib.snapshot_canary_ops.dfh_canary_barrier_ctx()`
	# @used-by :meth:`test_wave1_worker_isolation.Wave1WorkerIsolationTests.test_02_worker_semaphore_fair_share_heartbeat_and_barrier()`
	@staticmethod
	def exclusive_barrier(*, slots_dir: Path | str | None=None, timeout: float=60.0):
		# @used-by :meth:`WorkerSemaphore.exclusive_barrier()`
		@contextmanager
		def _bar():
			sdir = WorkerSemaphore.__resolve_slots_dir(slots_dir)
			sdir.mkdir(parents=True, exist_ok=True)
			lock_path = sdir / '.canary-barrier.lock'
			with locked(lock_path, timeout=timeout):
				yield lock_path
		return _bar()
	# @used-by :func:`agent_tools.worker_semaphore.release_worker_slots()`
	# @used-by :meth:`WorkerSemaphore.slot_budget()`
	# @used-by :meth:`test_df_harness_s11_wave2b.DfHarnessS11Wave2bTests.test_perf_and_test_runner_classes()`
	# @used-by :meth:`test_df_harness_s11_wave2b_perf_runner_cov.DfHarnessS11Wave2bPerfRunnerCovTests.test_runner_process_tree_watchdog_semaphore_and_pytest_modes()`
	# @used-by :meth:`test_w1a_narrow_flags_and_browser_slot.W1aNarrowFlagsAndBrowserSlotTests.test_03_worker_semaphore_browser_slot_is_reentrant_isolated_from_json_and_recovers_dead_pid()`
	# @used-by :meth:`test_wave1_worker_isolation.Wave1WorkerIsolationTests.test_02_worker_semaphore_fair_share_heartbeat_and_barrier()`
	@staticmethod
	def release(lease: dict[str, Any] | None) -> bool:
		r = False
		raw_file = lease.get('slot_file') if isinstance(lease, dict) else None
		if raw_file:
			sf = Path(str(raw_file))
			try:
				# 2026-12-20 "Stabilize parallel test worker isolation across cleanup locks and canary probes": https://github.com/dmitry-ai/harness/issues/794
				if sf.parent.is_dir():
					with locked(sf.parent / '.slots.lock'):
						sf.unlink(missing_ok=True)
				else:
					sf.unlink(missing_ok=True)
				r = True
			except OSError:
				r = False
		return r
	# 2026-12-20 "Stabilize parallel test worker isolation across cleanup locks and canary probes": https://github.com/dmitry-ai/harness/issues/794
	# @used-by :meth:`WorkerSemaphore.__start_heartbeat()`
	# @used-by :meth:`test_wave1_worker_isolation.Wave1WorkerIsolationTests.test_02_worker_semaphore_fair_share_heartbeat_and_barrier()`
	@staticmethod
	def renew(lease: dict[str, Any] | None, ttl_s: float=120.0, *, stop_ev: threading.Event | None=None) -> bool:
		r = False
		raw_file = lease.get('slot_file') if isinstance(lease, dict) else None
		if raw_file:
			sf = Path(str(raw_file))
			try:
				with locked(sf.parent / '.slots.lock'):
					if (None is stop_ev or not stop_ev.is_set()) and sf.is_file():
						raw = json.loads(sf.read_text(encoding='utf-8'))
						if isinstance(raw, dict):
							raw['expires_at'] = time.time() + max(1.0, float(ttl_s))
							replace_bytes(sf, (json.dumps(raw, ensure_ascii=False, indent='\t', sort_keys=True) + '\n').encode('utf-8'))
							r = True
			except (OSError, TypeError, ValueError):
				r = False
		return r
	# @used-by :func:`agent_tools.worker_semaphore.worker_slot_budget()`
	# @used-by :meth:`Df.Harness.Tdd.DiffCoverage.DiffCoverage.run_trace()`
	# @used-by :meth:`Df.Harness.TestRunner.ParallelRunner.ParallelRunner.run()`
	# @used-by :meth:`Df.Harness.TestRunner.SuiteRunner.SuiteRunner.__execute_suite_targets()`
	# @used-by :meth:`test_wave1_worker_isolation.Wave1WorkerIsolationTests.test_02_worker_semaphore_fair_share_heartbeat_and_barrier()`
	# @used-by :meth:`test_wt1_2_runner_priority_and_preflight_cov.RunnerPriorityAndPreflightCovTests.test_05_preflight_uses_parallel_runner_semaphore_and_unittest_fallback()`
	@staticmethod
	def slot_budget(requested: int, *, max_slots: int | None=None, slots_dir: Path | str | None=None, ttl_s: float=120.0, wait_timeout: float=30.0, poll_interval: float=0.1, acquire_fn=None, heartbeat_interval: float | None=None):
		# @used-by :meth:`WorkerSemaphore.slot_budget()`
		@contextmanager
		def _ctx():
			req = max(1, int(requested))
			nested = None is slots_dir and '1' == os.environ.get('HARNESS_TEST_IN_WORKER')
			acq = acquire_fn if None is not acquire_fn else (lambda r_val, **kw: WorkerSemaphore(r_val, **kw).acquire())
			lease = {'granted': req, 'max_slots': req, 'owner': 'nested-worker', 'requested': req, 'reserved': False, 'slot_file': None} if nested else acq(req, max_slots=max_slots, slots_dir=slots_dir, ttl_s=ttl_s, wait_timeout=wait_timeout, poll_interval=poll_interval)
			# 2026-12-20 "Stabilize parallel test worker isolation across cleanup locks and canary probes": https://github.com/dmitry-ai/harness/issues/794
			hb = None if nested else WorkerSemaphore.__start_heartbeat(lease, ttl_s, heartbeat_interval)
			try:
				yield lease
			finally:
				if None is not hb:
					hb[0].set()
					hb[1].join(timeout=2.0)
				WorkerSemaphore.release(lease)
		return _ctx()
