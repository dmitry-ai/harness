# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any
from agent_tools.landing_lease import _pid_is_alive
from agent_tools.storage import locked, replace_bytes
import json
import os
import threading
import time
import uuid
# 2026-12-29
# "Enforce fail-closed host worker admission and barriered duration confirmation":
# https://github.com/dmitry-ai/harness/issues/1259
class WorkerSlotQueue:
	BARRIER_LEASE = '.barrier.lease'
	FULL_SUITE_LEASE = '.full-suite.lease'
	LOCK_NAME = '.slots.lock'
	WAITERS_DIR = '.waiters'
	# 2026-12-29
	# "Enforce fail-closed host worker admission and barriered duration confirmation":
	# https://github.com/dmitry-ai/harness/issues/1259
	# @used-by :meth:`Df.Harness.TestRunner.WorkerSemaphore.WorkerSemaphore.acquire()`
	# @used-by :meth:`Df.Harness.TestRunner.WorkerSemaphore.WorkerSemaphore.exclusive_barrier()`
	# @used-by :meth:`Df.Harness.TestRunner.WorkerSemaphore.WorkerSemaphore.full_suite_slot()`
	# @used-by tests/121–140/135.py::T135::t1
	# @used-by tests/121–140/135.py::T135::t2
	# @used-by tests/121–140/135.py::T135::t3
	# @used-by tests/121–140/135.py::T135::t7
	# @used-by tests/121–140/135.py::T135::t8
	def __init__(self, slots_dir: Path, *, clock_fn: Callable[[], float] | None=None, sleep_fn: Callable[[float], None] | None=None) -> None:
		self.__sdir = Path(slots_dir).resolve()
		self.__clock_fn = clock_fn
		self.__sleep_fn = sleep_fn if None is not sleep_fn else time.sleep
	# 2026-12-29
	# "Enforce fail-closed host worker admission and barriered duration confirmation":
	# https://github.com/dmitry-ai/harness/issues/1259
	# @used-by :meth:`WorkerSlotQueue.acquire_barrier()`
	# @used-by :meth:`WorkerSlotQueue.acquire_full_suite()`
	# @used-by :meth:`WorkerSlotQueue.acquire_slots()`
	def __enqueue_waiter(self, owner: str, kind: str, wait_timeout: float) -> Path:
		wdir = self.__sdir / WorkerSlotQueue.WAITERS_DIR
		wdir.mkdir(parents=True, exist_ok=True)
		wall = self.__wall()
		wf = wdir / f'{int(wall * 1_000_000):020d}-{uuid.uuid4().hex[:6]}-{owner}.json'
		payload = {'enqueued_at': wall, 'expires_at': wall + max(30.0, float(wait_timeout) + 5.0), 'kind': kind, 'owner': owner, 'pid': os.getpid()}
		with locked(self.__sdir / WorkerSlotQueue.LOCK_NAME):
			replace_bytes(wf, (json.dumps(payload, ensure_ascii=False, indent='\t', sort_keys=True) + '\n').encode('utf-8'))
		return wf
	# 2026-12-29
	# "Enforce fail-closed host worker admission and barriered duration confirmation":
	# https://github.com/dmitry-ai/harness/issues/1259
	# @used-by :meth:`WorkerSlotQueue.__wait_barrier_drain()`
	# @used-by :meth:`WorkerSlotQueue.__wait_step()`
	# @used-by :meth:`WorkerSlotQueue.acquire_barrier()`
	# @used-by :meth:`WorkerSlotQueue.acquire_full_suite()`
	# @used-by :meth:`WorkerSlotQueue.acquire_slots()`
	def __now(self) -> float:
		return float(self.__clock_fn()) if None is not self.__clock_fn else time.monotonic()
	# 2026-12-29
	# "Enforce fail-closed host worker admission and barriered duration confirmation":
	# https://github.com/dmitry-ai/harness/issues/1259
	# @used-by :meth:`WorkerSlotQueue.acquire_barrier()`
	# @used-by :meth:`WorkerSlotQueue.acquire_full_suite()`
	# @used-by :meth:`WorkerSlotQueue.acquire_slots()`
	def __remove_waiter_locked(self, wf: Path) -> None:
		try:
			with locked(self.__sdir / WorkerSlotQueue.LOCK_NAME):
				wf.unlink(missing_ok=True)
		except OSError:
			pass
	# 2026-12-29
	# "Enforce fail-closed host worker admission and barriered duration confirmation":
	# https://github.com/dmitry-ai/harness/issues/1259
	# @used-by :meth:`WorkerSlotQueue.acquire_barrier()`
	def __try_claim_barrier(self, owner: str, ttl_s: float, wf: Path) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		with locked(self.__sdir / WorkerSlotQueue.LOCK_NAME):
			now = self.__wall()
			wdir, sf = (self.__sdir / WorkerSlotQueue.WAITERS_DIR, self.__sdir / WorkerSlotQueue.BARRIER_LEASE)
			if WorkerSlotQueue.__is_head_waiter(wdir, owner, ('barrier',), now) and (not WorkerSlotQueue.__named_lease_alive(sf, now)):
				payload = {'acquired_at': now, 'expires_at': now + ttl_s, 'owner': owner, 'pid': os.getpid()}
				replace_bytes(sf, (json.dumps(payload, ensure_ascii=False, indent='\t', sort_keys=True) + '\n').encode('utf-8'))
				wf.unlink(missing_ok=True)
				r = {'owner': owner, 'reentrant': False, 'reserved': True, 'slot_file': sf.as_posix()}
		return r
	# 2026-12-29
	# "Enforce fail-closed host worker admission and barriered duration confirmation":
	# https://github.com/dmitry-ai/harness/issues/1259
	# @used-by :meth:`WorkerSlotQueue.acquire_full_suite()`
	def __try_claim_full_suite(self, owner: str, ttl_s: float, wf: Path) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		with locked(self.__sdir / WorkerSlotQueue.LOCK_NAME):
			now = self.__wall()
			wdir, sf = (self.__sdir / WorkerSlotQueue.WAITERS_DIR, self.__sdir / WorkerSlotQueue.FULL_SUITE_LEASE)
			if WorkerSlotQueue.__is_head_waiter(wdir, owner, ('full_suite',), now) and (not WorkerSlotQueue.__named_lease_alive(sf, now)):
				payload = {'acquired_at': now, 'expires_at': now + ttl_s, 'owner': owner, 'pid': os.getpid()}
				replace_bytes(sf, (json.dumps(payload, ensure_ascii=False, indent='\t', sort_keys=True) + '\n').encode('utf-8'))
				wf.unlink(missing_ok=True)
				r = {'owner': owner, 'reentrant': False, 'reserved': True, 'slot_file': sf.as_posix()}
		return r
	# 2026-12-29
	# "Enforce fail-closed host worker admission and barriered duration confirmation":
	# https://github.com/dmitry-ai/harness/issues/1259
	# @used-by :meth:`WorkerSlotQueue.acquire_slots()`
	def __try_reserve_slots(self, owner: str, req: int, cap: int, ctx: tuple[float, Path]) -> dict[str, Any] | None:
		r, (ttl_s, wf) = (None, ctx)
		with locked(self.__sdir / WorkerSlotQueue.LOCK_NAME):
			now = self.__wall()
			wdir, bar = (self.__sdir / WorkerSlotQueue.WAITERS_DIR, self.__sdir / WorkerSlotQueue.BARRIER_LEASE)
			if (not WorkerSlotQueue.__named_lease_alive(bar, now)) and WorkerSlotQueue.__is_head_waiter(wdir, owner, ('barrier', 'slots'), now):
				used = WorkerSlotQueue.__count_live_slots(self.__sdir, now)
				free = max(0, cap - used)
				if 0 < free:
					fair = cap - max(2, cap // 3) if 6 <= cap and 0 == used else free
					granted = min(req, free, fair)
					sf = self.__sdir / f'{owner}.json'
					payload = {'acquired_at': now, 'expires_at': now + ttl_s, 'owner': owner, 'pid': os.getpid(), 'slots': granted}
					replace_bytes(sf, (json.dumps(payload, ensure_ascii=False, indent='\t', sort_keys=True) + '\n').encode('utf-8'))
					wf.unlink(missing_ok=True)
					r = {'granted': granted, 'max_slots': cap, 'owner': owner, 'requested': req, 'reserved': True, 'slot_file': sf.as_posix()}
		return r
	# 2026-12-29
	# "Enforce fail-closed host worker admission and barriered duration confirmation":
	# https://github.com/dmitry-ai/harness/issues/1259
	# @used-by :meth:`WorkerSlotQueue.acquire_barrier()`
	def __wait_barrier_drain(self, lease: dict[str, Any], ttl_s: float, deadline: float, poll_s: float) -> bool:
		drained, sf = (False, Path(str(lease['slot_file'])))
		while True:
			with locked(self.__sdir / WorkerSlotQueue.LOCK_NAME):
				now = self.__wall()
				if not WorkerSlotQueue.__renew_owned_unlocked(sf, str(lease['owner']), now, ttl_s):
					drained = False
					break
				drained = 0 == WorkerSlotQueue.__count_live_slots(self.__sdir, now)
			if drained or self.__now() >= deadline:
				break
			self.__wait_step(deadline, poll_s)
		return drained
	# 2026-12-29
	# "Enforce fail-closed host worker admission and barriered duration confirmation":
	# https://github.com/dmitry-ai/harness/issues/1259
	# @used-by :meth:`WorkerSlotQueue.__wait_barrier_drain()`
	# @used-by :meth:`WorkerSlotQueue.acquire_barrier()`
	# @used-by :meth:`WorkerSlotQueue.acquire_full_suite()`
	# @used-by :meth:`WorkerSlotQueue.acquire_slots()`
	def __wait_step(self, deadline: float, poll_s: float) -> None:
		rem = max(0.01, deadline - self.__now())
		self.__sleep_fn(min(max(0.01, float(poll_s)), rem))
	# 2026-12-29
	# "Enforce fail-closed host worker admission and barriered duration confirmation":
	# https://github.com/dmitry-ai/harness/issues/1259
	# @used-by :meth:`WorkerSlotQueue.__enqueue_waiter()`
	# @used-by :meth:`WorkerSlotQueue.__try_claim_barrier()`
	# @used-by :meth:`WorkerSlotQueue.__try_claim_full_suite()`
	# @used-by :meth:`WorkerSlotQueue.__try_reserve_slots()`
	# @used-by :meth:`WorkerSlotQueue.__wait_barrier_drain()`
	# @used-by :meth:`WorkerSlotQueue.renew_named()`
	def __wall(self) -> float:
		return float(self.__clock_fn()) if None is not self.__clock_fn else time.time()
	# 2026-12-29
	# "Enforce fail-closed host worker admission and barriered duration confirmation":
	# https://github.com/dmitry-ai/harness/issues/1259
	# @used-by :meth:`Df.Harness.TestRunner.WorkerSemaphore.WorkerSemaphore.exclusive_barrier()`
	# @used-by tests/121–140/135.py::T135::t3
	# @used-by tests/121–140/135.py::T135::t7
	def acquire_barrier(self, owner: str, *, ttl_s: float=60.0, timeout: float=60.0, poll_interval: float=0.1) -> dict[str, Any]:
		eff_ttl, deadline = (max(1.0, float(ttl_s)), self.__now() + max(0.0, float(timeout)))
		wf, lease = (self.__enqueue_waiter(owner, 'barrier', timeout), None)
		try:
			lease = self.__try_claim_barrier(owner, eff_ttl, wf)
			while None is lease and self.__now() < deadline:
				self.__wait_step(deadline, poll_interval)
				lease = self.__try_claim_barrier(owner, eff_ttl, wf)
		finally:
			if None is lease:
				self.__remove_waiter_locked(wf)
		if None is lease:
			raise TimeoutError(f'Timed out waiting for exclusive barrier in {self.__sdir} after {float(timeout):.1f}s')
		try:
			if not self.__wait_barrier_drain(lease, eff_ttl, deadline, poll_interval):
				raise TimeoutError(f'Timed out draining active worker slots for exclusive barrier in {self.__sdir} after {float(timeout):.1f}s')
		except BaseException:
			self.release_named(lease)
			raise
		return lease
	# 2026-12-29
	# "Enforce fail-closed host worker admission and barriered duration confirmation":
	# https://github.com/dmitry-ai/harness/issues/1259
	# @used-by :meth:`Df.Harness.TestRunner.WorkerSemaphore.WorkerSemaphore.full_suite_slot()`
	# @used-by tests/121–140/135.py::T135::t8
	def acquire_full_suite(self, owner: str, *, ttl_s: float=120.0, timeout: float=180.0, poll_interval: float=0.1) -> dict[str, Any]:
		eff_ttl, deadline = (max(1.0, float(ttl_s)), self.__now() + max(0.0, float(timeout)))
		wf, lease = (self.__enqueue_waiter(owner, 'full_suite', timeout), None)
		try:
			lease = self.__try_claim_full_suite(owner, eff_ttl, wf)
			while None is lease and self.__now() < deadline:
				self.__wait_step(deadline, poll_interval)
				lease = self.__try_claim_full_suite(owner, eff_ttl, wf)
		finally:
			if None is lease:
				self.__remove_waiter_locked(wf)
		if None is lease:
			raise TimeoutError(f'Timed out waiting for full-suite slot in {self.__sdir} after {float(timeout):.1f}s')
		return lease
	# 2026-12-29
	# "Enforce fail-closed host worker admission and barriered duration confirmation":
	# https://github.com/dmitry-ai/harness/issues/1259
	# @used-by :meth:`Df.Harness.TestRunner.WorkerSemaphore.WorkerSemaphore.acquire()`
	# @used-by tests/121–140/135.py::T135::t1
	# @used-by tests/121–140/135.py::T135::t2
	# @used-by tests/121–140/135.py::T135::t3
	# @used-by tests/121–140/135.py::T135::t7
	def acquire_slots(self, owner: str, requested: int, cap: int, opts: Mapping[str, float] | None=None) -> dict[str, Any]:
		cfg = opts or {}
		eff_ttl, wait_to, poll_s = (max(1.0, float(cfg.get('ttl_s', 120.0))), max(0.0, float(cfg.get('wait_timeout', 30.0))), float(cfg.get('poll_interval', 0.1)))
		deadline = self.__now() + wait_to
		wf, lease = (self.__enqueue_waiter(owner, 'slots', wait_to), None)
		try:
			lease = self.__try_reserve_slots(owner, requested, cap, (eff_ttl, wf))
			while None is lease and self.__now() < deadline:
				self.__wait_step(deadline, poll_s)
				lease = self.__try_reserve_slots(owner, requested, cap, (eff_ttl, wf))
		finally:
			if None is lease:
				self.__remove_waiter_locked(wf)
		if None is lease:
			raise TimeoutError(f'Timed out waiting for worker slots in {self.__sdir} after {wait_to:.1f}s')
		return lease
	# 2026-12-29
	# "Enforce fail-closed host worker admission and barriered duration confirmation":
	# https://github.com/dmitry-ai/harness/issues/1259
	# @used-by :meth:`Df.Harness.TestRunner.WorkerSemaphore.WorkerSemaphore.__guarded_named_lease()`
	# @used-by :meth:`WorkerSlotQueue.acquire_barrier()`
	# @used-by tests/121–140/135.py::T135::t3
	# @used-by tests/121–140/135.py::T135::t8
	def release_named(self, lease: dict[str, Any] | None) -> bool:
		r, raw_file = (False, lease.get('slot_file') if isinstance(lease, dict) else None)
		if raw_file:
			sf = Path(str(raw_file))
			try:
				with locked(self.__sdir / WorkerSlotQueue.LOCK_NAME):
					if sf.is_file():
						try:
							raw = json.loads(sf.read_text(encoding='utf-8'))
						except (OSError, ValueError):
							raw = {}
						if not isinstance(raw, dict) or lease.get('owner') == raw.get('owner'):
							sf.unlink(missing_ok=True)
				r = True
			except OSError:
				r = False
		return r
	# 2026-12-29
	# "Enforce fail-closed host worker admission and barriered duration confirmation":
	# https://github.com/dmitry-ai/harness/issues/1259
	# @used-by :meth:`Df.Harness.TestRunner.WorkerSemaphore.WorkerSemaphore.__start_named_heartbeat()`
	# @used-by tests/121–140/135.py::T135::t3
	def renew_named(self, lease: dict[str, Any] | None, ttl_s: float, *, stop_ev: threading.Event | None=None) -> bool:
		r, raw_file = (False, lease.get('slot_file') if isinstance(lease, dict) else None)
		if raw_file:
			sf = Path(str(raw_file))
			try:
				with locked(self.__sdir / WorkerSlotQueue.LOCK_NAME):
					if None is stop_ev or not stop_ev.is_set():
						r = WorkerSlotQueue.__renew_owned_unlocked(sf, str(lease.get('owner') or ''), self.__wall(), ttl_s)
			except (OSError, TypeError, ValueError):
				r = False
		return r
	# 2026-12-29
	# "Enforce fail-closed host worker admission and barriered duration confirmation":
	# https://github.com/dmitry-ai/harness/issues/1259
	# @used-by :meth:`WorkerSlotQueue.__try_reserve_slots()`
	# @used-by :meth:`WorkerSlotQueue.__wait_barrier_drain()`
	@staticmethod
	def __count_live_slots(sdir: Path, now: float) -> int:
		return sum((WorkerSlotQueue.read_live_slots(p, now) for p in sorted(sdir.glob('*.json')) if not p.name.startswith('.')))
	# 2026-12-29
	# "Enforce fail-closed host worker admission and barriered duration confirmation":
	# https://github.com/dmitry-ai/harness/issues/1259
	# @used-by :meth:`WorkerSlotQueue.__try_claim_barrier()`
	# @used-by :meth:`WorkerSlotQueue.__try_claim_full_suite()`
	# @used-by :meth:`WorkerSlotQueue.__try_reserve_slots()`
	@staticmethod
	def __is_head_waiter(wdir: Path, owner: str, kinds: tuple[str, ...], now: float) -> bool:
		r = True
		if wdir.is_dir():
			for wf in sorted(wdir.glob('*.json')):
				alive, w_kind, w_owner = WorkerSlotQueue.__read_waiter(wf, now)
				if not alive:
					wf.unlink(missing_ok=True)
				elif w_kind in kinds:
					r = owner == w_owner
					break
		return r
	# 2026-12-29
	# "Enforce fail-closed host worker admission and barriered duration confirmation":
	# https://github.com/dmitry-ai/harness/issues/1259
	# @used-by :meth:`WorkerSlotQueue.__try_claim_barrier()`
	# @used-by :meth:`WorkerSlotQueue.__try_claim_full_suite()`
	# @used-by :meth:`WorkerSlotQueue.__try_reserve_slots()`
	@staticmethod
	def __named_lease_alive(path: Path, now: float) -> bool:
		r = False
		if path.is_file():
			try:
				raw = json.loads(path.read_text(encoding='utf-8'))
				if isinstance(raw, dict):
					exp, pid = (float(raw.get('expires_at') or 0.0), raw.get('pid'))
					r = now < exp and (not isinstance(pid, int) or _pid_is_alive(pid))
			except (OSError, TypeError, ValueError):
				r = False
			if not r:
				path.unlink(missing_ok=True)
		return r
	# 2026-12-29
	# "Enforce fail-closed host worker admission and barriered duration confirmation":
	# https://github.com/dmitry-ai/harness/issues/1259
	# @used-by :meth:`WorkerSlotQueue.__is_head_waiter()`
	@staticmethod
	def __read_waiter(path: Path, now: float) -> tuple[bool, str, str]:
		r = (False, '', '')
		try:
			raw = json.loads(path.read_text(encoding='utf-8'))
			if isinstance(raw, dict):
				exp, pid = (float(raw.get('expires_at') or 0.0), raw.get('pid'))
				if now < exp and (not isinstance(pid, int) or _pid_is_alive(pid)):
					r = (True, str(raw.get('kind') or ''), str(raw.get('owner') or ''))
		except (OSError, TypeError, ValueError):
			r = (False, '', '')
		return r
	# 2026-12-29
	# "Enforce fail-closed host worker admission and barriered duration confirmation":
	# https://github.com/dmitry-ai/harness/issues/1259
	# @used-by :meth:`WorkerSlotQueue.__wait_barrier_drain()`
	# @used-by :meth:`WorkerSlotQueue.renew_named()`
	@staticmethod
	def __renew_owned_unlocked(sf: Path, owner: str, now: float, ttl_s: float) -> bool:
		r = False
		if sf.is_file():
			try:
				raw = json.loads(sf.read_text(encoding='utf-8'))
				if isinstance(raw, dict) and owner == raw.get('owner'):
					raw['expires_at'] = now + max(1.0, float(ttl_s))
					replace_bytes(sf, (json.dumps(raw, ensure_ascii=False, indent='\t', sort_keys=True) + '\n').encode('utf-8'))
					r = True
			except (OSError, TypeError, ValueError):
				r = False
		return r
	# 2026-12-29
	# "Enforce fail-closed host worker admission and barriered duration confirmation":
	# https://github.com/dmitry-ai/harness/issues/1259
	# @used-by :meth:`WorkerSlotQueue.__count_live_slots()`
	@staticmethod
	def read_live_slots(path: Path, now: float) -> int:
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
