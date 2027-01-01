# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-12-29
# "Persist resumable FIFO landing tickets with LandingLease heartbeat":
# https://github.com/dmitry-ai/harness/issues/1271
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from typing import Any
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.lib.process import dfh_pid_is_alive
from agent_tools.path_registry import project_paths
from agent_tools.storage import locked, replace_bytes
import hashlib
import json
import os
import threading
import time
DEFAULT_POLL_SECONDS = 2.0
DEFAULT_TTL_SECONDS = 600.0
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
class LandingLease:
	# 2026-12-29
	# "Persist resumable FIFO landing tickets with LandingLease heartbeat":
	# https://github.com/dmitry-ai/harness/issues/1271
	_HELD_LEASE_FILES: ContextVar[tuple[str, ...]] = ContextVar('dfh_held_landing_lease_files', default=())
	# @used-by :func:`agent_tools.landing_lease.acquire_lease()`
	# @used-by :func:`agent_tools.landing_lease.lease_status()`
	# @used-by :func:`agent_tools.landing_lease.release_lease()`
	# @used-by :meth:`Df.Harness.Deploy.DualEnvironmentLease.DualEnvironmentLease.__lease_for()`
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.__run_leased()`
	# @used-by :meth:`Df.Harness.Git.RepoWaiter.RepoWaiter.__probe()`
	# @used-by :meth:`Df.Harness.Git.TransientWaitRunner.TransientWaitRunner.__has_active_lease()`
	# @used-by :meth:`Df.Harness.Git.TransientWaitRunner.TransientWaitRunner.__wait_active_leases()`
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__drive_ticket()`
	# @used-by tests/121–140/129.py::T129::t13
	# @used-by tests/121–140/129.py::T129::t14
	# @used-by tests/121–140/135.py::T135::t9
	# @used-by tests/121–140/139.py::T139::t10
	# @used-by tests/121–140/139.py::T139::t4
	# @used-by tests/121–140/139.py::T139::t7
	# @used-by tests/241–260/257.py::T257::t2
	def __init__(self, repo: Path | str, owner: str | None=None, *, leases_dir: Path | None=None, clock: Any | None=None) -> None:
		resolved = Path(repo).resolve()
		self.__main_repo = RepoGate(resolved).main_repo() if (resolved / '.git').exists() else resolved
		# 2027-01-02
		# "Route LandingLease and LandingQueue to V3 temp leases dir (Slice S4)":
		# https://github.com/dmitry-ai/harness/issues/1678
		if None is not leases_dir:
			base = Path(leases_dir).resolve()
		else:
			pp = project_paths(self.__main_repo)
			base = pp.temp_dir / 'leases' if pp.is_v3 else pp.data_dir / 'repo-leases'
		repo_hash = hashlib.sha256(self.__main_repo.as_posix().lower().encode('utf-8')).hexdigest()[:16]
		self.__path = base / f'{repo_hash}.json'
		# 2026-12-29
		# "Persist resumable FIFO landing tickets with LandingLease heartbeat":
		# https://github.com/dmitry-ai/harness/issues/1271
		self.__clock = clock
		# 2026-12-12 "Integrate OpenCode into Harness metadata and agent context resolution": https://github.com/dmitry-ai/harness/issues/691
		conv = os.environ.get('ANTIGRAVITY_CONVERSATION_ID') or os.environ.get('CODEX_THREAD_ID') or os.environ.get('OPENCODE_SESSION_ID') or ''
		default_owner = f'{conv[:12]}-{os.getpid()}' if conv else f'pid-{os.getpid()}'
		self.__owner = str(owner).strip() if owner and str(owner).strip() else default_owner
	# @used-by :meth:`LandingLease.__try_once()`
	def __enqueue(self, queue: list[dict], now: float, pid: int, ttl: float) -> int:
		idx = next((i for i, q in enumerate(queue) if self.__owner == q.get('owner')), None)
		if None is idx:
			queue.append({'owner': self.__owner, 'pid': pid, 'enqueued_at': now, 'heartbeat_at': now, 'ttl': ttl})
			idx = len(queue) - 1
		else:
			queue[idx].update(pid=pid, heartbeat_at=now, ttl=ttl)
		return idx + 1
	# 2026-12-29
	# "Persist resumable FIFO landing tickets with LandingLease heartbeat":
	# https://github.com/dmitry-ai/harness/issues/1271
	# @used-by :meth:`LandingLease.hold()`
	@contextmanager
	def __hold_acquired(self, lease: dict, ttl: float, pid: int, state: tuple[tuple[str, ...], str]) -> Iterator[dict]:
		hb, tok = (None, None)
		try:
			hb = self.__start_heartbeat(ttl, pid)
			tok = LandingLease._HELD_LEASE_FILES.set(state[0] + (state[1],))
			yield {**lease, 'reentrant': False}
		finally:
			if None is not tok:
				LandingLease._HELD_LEASE_FILES.reset(tok)
			if None is not hb:
				hb[0].set()
				hb[1].join(timeout=2.0)
			self.release()
	# @used-by :meth:`LandingLease.__try_once()`
	# @used-by :meth:`LandingLease.__unqueue()`
	# @used-by :meth:`LandingLease.release()`
	# @used-by :meth:`LandingLease.renew()`
	# @used-by :meth:`LandingLease.status()`
	def __load(self) -> dict:
		repo_str = self.__main_repo.as_posix()
		r = {'version': 1, 'repo': repo_str, 'holder': None, 'queue': [], 'queue_epoch': 0}
		if self.__path.is_file():
			try:
				raw = json.loads(self.__path.read_text(encoding='utf-8'))
				if isinstance(raw, dict):
					# 2026-12-29
					# "Persist resumable FIFO landing tickets with LandingLease heartbeat":
					# https://github.com/dmitry-ai/harness/issues/1271
					r = {'version': 1, 'repo': str(raw.get('repo') or repo_str), 'holder': raw.get('holder'), 'queue': list(raw.get('queue') or []), 'queue_epoch': int(raw.get('queue_epoch') or 0)}
			except (OSError, ValueError):
				pass
		return r
	# 2026-12-29
	# "Persist resumable FIFO landing tickets with LandingLease heartbeat":
	# https://github.com/dmitry-ai/harness/issues/1271
	# @used-by :meth:`LandingLease.acquire()`
	def __now_mono(self) -> float:
		return float(self.__clock.monotonic()) if None is not self.__clock else time.monotonic()
	# 2026-12-29
	# "Persist resumable FIFO landing tickets with LandingLease heartbeat":
	# https://github.com/dmitry-ai/harness/issues/1271
	# @used-by :meth:`LandingLease.acquire()`
	# @used-by :meth:`LandingLease.release()`
	# @used-by :meth:`LandingLease.renew()`
	# @used-by :meth:`LandingLease.status()`
	def __now_wall(self) -> float:
		return float(self.__clock.time()) if None is not self.__clock else time.time()
	# @used-by :meth:`LandingLease.__try_once()`
	# @used-by :meth:`LandingLease.release()`
	# @used-by :meth:`LandingLease.status()`
	def __prune(self, state: dict, now: float) -> None:
		if not self.__is_alive(state.get('holder'), now):
			state['holder'] = None
		state['queue'] = [item for item in (state.get('queue') or []) if self.__is_alive(item, now)]
	# @used-by :meth:`LandingLease.__try_once()`
	# @used-by :meth:`LandingLease.__unqueue()`
	# @used-by :meth:`LandingLease.release()`
	# @used-by :meth:`LandingLease.renew()`
	def __save(self, state: dict) -> None:
		self.__path.parent.mkdir(parents=True, exist_ok=True)
		replace_bytes(self.__path, (json.dumps(state, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
	# 2026-12-29
	# "Persist resumable FIFO landing tickets with LandingLease heartbeat":
	# https://github.com/dmitry-ai/harness/issues/1271
	# @used-by :meth:`LandingLease.acquire()`
	def __sleep(self, seconds: float) -> None:
		if None is not self.__clock:
			self.__clock.sleep(seconds)
		else:
			time.sleep(seconds)
	# 2026-12-29
	# "Persist resumable FIFO landing tickets with LandingLease heartbeat":
	# https://github.com/dmitry-ai/harness/issues/1271
	# @used-by :meth:`LandingLease.__hold_acquired()`
	def __start_heartbeat(self, ttl: float, pid: int) -> tuple[threading.Event, threading.Thread]:
		stop_ev, eff_ttl = (threading.Event(), max(1.0, float(ttl)))
		iv = min(15.0, max(0.05, eff_ttl / 3.0))
		started = threading.Event()
		# @used-by :meth:`LandingLease.__start_heartbeat()`
		def _loop() -> None:
			started.set()
			while not stop_ev.wait(iv):
				if not self.renew(ttl=eff_ttl, pid=pid, stop_ev=stop_ev):
					break
		th = threading.Thread(target=_loop, daemon=True)
		th.start()
		started.wait(timeout=1.0)
		return (stop_ev, th)
	# @used-by :meth:`LandingLease.acquire()`
	def __try_once(self, now: float, pid: int, ttl: float) -> tuple[bool, int, dict]:
		with locked(self.__path.with_suffix('.lock')):
			state = self.__load()
			self.__prune(state, now)
			holder, queue = (state['holder'], state['queue'])
			if isinstance(holder, dict) and self.__owner == holder.get('owner'):
				holder.update(pid=pid, heartbeat_at=now, ttl=ttl)
				acquired, pos = (True, 0)
			elif None is holder and ((not queue) or self.__owner == queue[0].get('owner')):
				state['queue'] = [q for q in queue if self.__owner != q.get('owner')]
				state['holder'] = {'owner': self.__owner, 'pid': pid, 'acquired_at': now, 'heartbeat_at': now, 'ttl': ttl}
				acquired, pos = (True, 0)
			else:
				acquired, pos = (False, self.__enqueue(queue, now, pid, ttl))
			self.__save(state)
		return (acquired, pos, state)
	# @used-by :meth:`LandingLease.__unqueue_quiet()`
	def __unqueue(self) -> None:
		with locked(self.__path.with_suffix('.lock')):
			state = self.__load()
			state['queue'] = [q for q in state['queue'] if self.__owner != q.get('owner')]
			self.__save(state)
	# 2026-12-29
	# "Persist resumable FIFO landing tickets with LandingLease heartbeat":
	# https://github.com/dmitry-ai/harness/issues/1271
	# @used-by :meth:`LandingLease.acquire()`
	def __unqueue_quiet(self) -> None:
		try:
			self.__unqueue()
		except OSError:
			pass
	# @used-by :func:`agent_tools.landing_lease.acquire_lease()`
	# @used-by :meth:`Df.Harness.Deploy.DualEnvironmentLease.DualEnvironmentLease.__try_acquire_locked()`
	# @used-by :meth:`LandingLease.hold()`
	# @used-by tests/121–140/129.py::T129::t13
	# @used-by tests/121–140/129.py::T129::t14
	# @used-by tests/121–140/135.py::T135::t9
	# @used-by tests/121–140/139.py::T139::t10
	# @used-by tests/121–140/139.py::T139::t4
	def acquire(self, *, wait: bool=False, timeout: float=600.0, ttl: float=DEFAULT_TTL_SECONDS, poll_interval: float=DEFAULT_POLL_SECONDS, pid: int | None=None) -> dict:
		eff_pid, eff_ttl, wait_s, timed_out = (os.getpid() if None is pid else int(pid), float(ttl), max(0.0, float(timeout)), False)
		deadline = self.__now_mono() + wait_s
		acquired, pos, state = self.__try_once(self.__now_wall(), eff_pid, eff_ttl)
		last_epoch = int(state.get('queue_epoch') or 0)
		# 2026-12-29
		# "Enforce rollback and atomic commit safety in ProjectionPublisher, LandingLease, and Tier0Index":
		# https://github.com/dmitry-ai/harness/issues/1237
		# 2026-12-29
		# "Persist resumable FIFO landing tickets with LandingLease heartbeat":
		# https://github.com/dmitry-ai/harness/issues/1271
		try:
			while wait and (not acquired):
				rem = deadline - self.__now_mono()
				if 0 >= rem:
					timed_out = True
					break
				self.__sleep(min(max(0.01, float(poll_interval)), rem))
				acquired, pos, state = self.__try_once(self.__now_wall(), eff_pid, eff_ttl)
				if int(state.get('queue_epoch') or 0) > last_epoch:
					last_epoch = int(state.get('queue_epoch') or 0)
					deadline = max(deadline, self.__now_mono() + wait_s)
		finally:
			if wait and (not acquired):
				self.__unqueue_quiet()
		return {'valid': acquired, 'acquired': acquired, 'timed_out': timed_out, 'owner': self.__owner, 'repo': self.__main_repo.as_posix(), 'lease_file': self.__path.as_posix(), 'position': pos, 'holder': state.get('holder'), 'queue_epoch': int(state.get('queue_epoch') or 0), 'queue_length': len(state.get('queue') or [])}
	# 2026-12-29
	# "Persist resumable FIFO landing tickets with LandingLease heartbeat":
	# https://github.com/dmitry-ai/harness/issues/1271
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.__run_leased()`
	# @used-by tests/121–140/129.py::T129::t14
	@contextmanager
	def hold(self, *, timeout: float=600.0, ttl: float=DEFAULT_TTL_SECONDS, poll_interval: float=DEFAULT_POLL_SECONDS, pid: int | None=None) -> Iterator[dict]:
		key, held = (self.__path.as_posix().casefold(), LandingLease._HELD_LEASE_FILES.get())
		if key in held:
			yield {'valid': True, 'acquired': True, 'reentrant': True, 'owner': self.__owner, 'repo': self.__main_repo.as_posix(), 'lease_file': self.__path.as_posix(), 'queue_epoch': self.status()['queue_epoch']}
		else:
			eff_pid = os.getpid() if None is pid else int(pid)
			lease = self.acquire(wait=True, timeout=timeout, ttl=ttl, poll_interval=poll_interval, pid=eff_pid)
			if not lease['acquired']:
				raise TimeoutError(f'Timed out waiting for FIFO landing lease on {self.__main_repo.as_posix()}')
			with self.__hold_acquired(lease, ttl, eff_pid, (held, key)) as active:
				yield active
	# @used-by :func:`agent_tools.landing_lease.release_lease()`
	# @used-by :meth:`Df.Harness.Deploy.DualEnvironmentLease.DualEnvironmentLease.__try_acquire_locked()`
	# @used-by :meth:`Df.Harness.Deploy.DualEnvironmentLease.DualEnvironmentLease.acquire()`
	# @used-by :meth:`Df.Harness.Deploy.DualEnvironmentLease.DualEnvironmentLease.clear_quarantine()`
	# @used-by :meth:`Df.Harness.Deploy.DualEnvironmentLease.DualEnvironmentLease.release()`
	# @used-by :meth:`LandingLease.__hold_acquired()`
	# @used-by tests/121–140/129.py::T129::t13
	# @used-by tests/121–140/129.py::T129::t14
	# @used-by tests/121–140/135.py::T135::t9
	# @used-by tests/121–140/139.py::T139::t10
	# @used-by tests/121–140/139.py::T139::t4
	def release(self, *, force: bool=False) -> dict:
		with locked(self.__path.with_suffix('.lock')):
			state = self.__load()
			self.__prune(state, self.__now_wall())
			holder = state.get('holder')
			released = isinstance(holder, dict) and (force or self.__owner == holder.get('owner'))
			if released:
				state['holder'] = None
				# 2026-12-29
				# "Persist resumable FIFO landing tickets with LandingLease heartbeat":
				# https://github.com/dmitry-ai/harness/issues/1271
				state['queue_epoch'] = int(state.get('queue_epoch') or 0) + 1
			before_q = len(state['queue'])
			state['queue'] = [q for q in state['queue'] if self.__owner != q.get('owner')]
			removed = len(state['queue']) < before_q
			self.__save(state)
		return {'valid': True, 'released': released, 'removed_from_queue': removed, 'owner': self.__owner, 'repo': self.__main_repo.as_posix(), 'holder': state.get('holder'), 'queue_epoch': int(state.get('queue_epoch') or 0), 'queue_length': len(state.get('queue') or [])}
	# 2026-12-29
	# "Persist resumable FIFO landing tickets with LandingLease heartbeat":
	# https://github.com/dmitry-ai/harness/issues/1271
	# @used-by :meth:`LandingLease.__start_heartbeat()`
	# @used-by tests/121–140/129.py::T129::t14
	# @used-by tests/121–140/135.py::T135::t9
	def renew(self, *, ttl: float=DEFAULT_TTL_SECONDS, pid: int | None=None, stop_ev: threading.Event | None=None) -> bool:
		r = False
		try:
			with locked(self.__path.with_suffix('.lock')):
				if None is stop_ev or not stop_ev.is_set():
					state = self.__load()
					holder = state.get('holder')
					if isinstance(holder, dict) and self.__owner == holder.get('owner'):
						holder.update(pid=os.getpid() if None is pid else int(pid), heartbeat_at=self.__now_wall(), ttl=max(1.0, float(ttl)))
						self.__save(state)
						r = True
		except (OSError, TypeError, ValueError):
			r = False
		return r
	# @used-by :func:`agent_tools.landing_lease.lease_status()`
	# @used-by :meth:`Df.Harness.Deploy.DualEnvironmentLease.DualEnvironmentLease.status()`
	# @used-by :meth:`Df.Harness.Git.LandingQueue.LandingQueue.wait_ticket()`
	# @used-by :meth:`Df.Harness.Git.RepoWaiter.RepoWaiter.__probe()`
	# @used-by :meth:`Df.Harness.Git.TransientWaitRunner.TransientWaitRunner.__has_active_lease()`
	# @used-by :meth:`Df.Harness.Git.TransientWaitRunner.TransientWaitRunner.__wait_active_leases()`
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__drive_ticket()`
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__init_wait_state()`
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__wait_step()`
	# @used-by :meth:`LandingLease.hold()`
	# @used-by tests/121–140/129.py::T129::t13
	# @used-by tests/121–140/129.py::T129::t14
	# @used-by tests/121–140/135.py::T135::t9
	# @used-by tests/121–140/139.py::T139::t7
	# @used-by tests/241–260/257.py::T257::t2
	def status(self) -> dict:
		state = self.__load()
		self.__prune(state, self.__now_wall())
		return {'valid': True, 'repo': self.__main_repo.as_posix(), 'lease_file': self.__path.as_posix(), 'free': None is state.get('holder'), 'holder': state.get('holder'), 'queue': state.get('queue') or [], 'queue_epoch': int(state.get('queue_epoch') or 0)}
	# @used-by :meth:`LandingLease.__prune()`
	@staticmethod
	def __is_alive(entry: dict | None, now: float) -> bool:
		r = False
		if isinstance(entry, dict) and entry.get('owner'):
			hb = float(entry.get('heartbeat_at') or entry.get('acquired_at') or entry.get('enqueued_at') or 0.0)
			ttl = max(0.01, float(entry.get('ttl') or DEFAULT_TTL_SECONDS))
			pid = entry.get('pid')
			if now - hb <= ttl:
				r = True if not isinstance(pid, int) else dfh_pid_is_alive(pid)
		return r
