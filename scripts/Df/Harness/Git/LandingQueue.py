# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any
from Df.Harness.Git.LandingLease import LandingLease
from Df.Harness.Git.LandingTicket import LandingTicket
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.lib.process import dfh_pid_is_alive
from agent_tools.path_registry import project_paths
from agent_tools.storage import locked, replace_bytes
import hashlib
import json
import os
import time
import uuid
# 2026-12-29
# "Persist resumable FIFO landing tickets with LandingLease heartbeat":
# https://github.com/dmitry-ai/harness/issues/1271
class LandingQueue:
	# 2026-12-29
	# "Persist resumable FIFO landing tickets with LandingLease heartbeat":
	# https://github.com/dmitry-ai/harness/issues/1271
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.land()`
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.wait_for_ticket()`
	# @used-by tests/121–140/129.py::T129::t15
	# @used-by tests/121–140/129.py::T129::t16
	# @used-by tests/121–140/139.py::T139::t12
	# @used-by tests/121–140/139.py::T139::t14
	# @used-by tests/121–140/139.py::T139::t15
	# @used-by tests/121–140/139.py::T139::t2
	# @used-by tests/121–140/139.py::T139::t3
	# @used-by tests/121–140/139.py::T139::t4
	# @used-by tests/121–140/139.py::T139::t7
	# @used-by tests/121–140/139.py::T139::t8
	# @used-by tests/241–260/257.py::T257::t2
	def __init__(self, repo: Path | str, *, leases_dir: Path | None=None, clock: Any | None=None, git_read_fn: Callable[[list[str]], Any] | None=None) -> None:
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
		self.__dir = base / f'{repo_hash}-tickets'
		self.__lock = self.__dir / '.queue.lock'
		self.__clock = clock
		self.__git_read = git_read_fn
	# 2026-12-29
	# "Persist resumable FIFO landing tickets with LandingLease heartbeat":
	# https://github.com/dmitry-ai/harness/issues/1271
	# @used-by :meth:`LandingQueue.reconcile_running()`
	def __is_ancestor(self, head_sha: str, target_branch: str) -> bool:
		r = False
		if head_sha and target_branch:
			args = ['merge-base', '--is-ancestor', head_sha, target_branch]
			proc = self.__git_read(args) if None is not self.__git_read else RepoGate(self.__main_repo).run_read(args, check=False)
			r = 0 == int(getattr(proc, 'returncode', 1))
		return r
	# 2026-12-29
	# "Persist resumable FIFO landing tickets with LandingLease heartbeat":
	# https://github.com/dmitry-ai/harness/issues/1271
	# @used-by :meth:`LandingQueue.claim_batch()`
	# @used-by :meth:`LandingQueue.enqueue()`
	# @used-by :meth:`LandingQueue.list_queued()`
	# @used-by :meth:`LandingQueue.position_of()`
	# @used-by :meth:`LandingQueue.reconcile_running()`
	def __load_all_unlocked(self) -> list[LandingTicket]:
		out: list[LandingTicket] = []
		if self.__dir.is_dir():
			for fp in sorted(self.__dir.glob('*.json')):
				if not fp.name.startswith('.'):
					item = LandingQueue.__read_ticket_file(fp)
					if None is not item:
						out.append(item)
		return out
	# 2026-12-29
	# "Persist resumable FIFO landing tickets with LandingLease heartbeat":
	# https://github.com/dmitry-ai/harness/issues/1271
	# @used-by :meth:`LandingQueue.wait_ticket()`
	def __now_mono(self) -> float:
		return float(self.__clock.monotonic()) if None is not self.__clock else time.monotonic()
	# 2026-12-29
	# "Persist resumable FIFO landing tickets with LandingLease heartbeat":
	# https://github.com/dmitry-ai/harness/issues/1271
	# @used-by :meth:`LandingQueue.claim_batch()`
	# @used-by :meth:`LandingQueue.complete_ticket()`
	# @used-by :meth:`LandingQueue.enqueue()`
	# @used-by :meth:`LandingQueue.reconcile_running()`
	def __now_wall(self) -> float:
		return float(self.__clock.time()) if None is not self.__clock else time.time()
	# 2026-12-29
	# "Persist resumable FIFO landing tickets with LandingLease heartbeat":
	# https://github.com/dmitry-ai/harness/issues/1271
	# @used-by :meth:`LandingQueue.wait_ticket()`
	def __sleep(self, seconds: float) -> None:
		if None is not self.__clock:
			self.__clock.sleep(seconds)
		else:
			time.sleep(seconds)
	# 2026-12-29
	# "Persist resumable FIFO landing tickets with LandingLease heartbeat":
	# https://github.com/dmitry-ai/harness/issues/1271
	# @used-by :meth:`LandingQueue.claim_batch()`
	# @used-by :meth:`LandingQueue.complete_ticket()`
	# @used-by :meth:`LandingQueue.enqueue()`
	# @used-by :meth:`LandingQueue.reconcile_running()`
	def __write_ticket_unlocked(self, ticket: LandingTicket) -> None:
		self.__dir.mkdir(parents=True, exist_ok=True)
		dest = self.__dir / f'{ticket.ticket_id}.json'
		replace_bytes(dest, (json.dumps(ticket.to_dict(), ensure_ascii=False, indent='\t', sort_keys=True) + '\n').encode('utf-8'))
	# 2026-12-29
	# "Persist resumable FIFO landing tickets with LandingLease heartbeat":
	# https://github.com/dmitry-ai/harness/issues/1271
	# @used-by :meth:`Df.Harness.Git.CooperativeBatchCoordinator.CooperativeBatchCoordinator.drain_for_ticket()`
	# @used-by tests/121–140/129.py::T129::t15
	# @used-by tests/121–140/129.py::T129::t16
	# @used-by tests/121–140/139.py::T139::t15
	def claim_batch(self, ticket_ids: Sequence[str], leader_pid: int | None=None) -> list[LandingTicket]:
		want, eff_pid, claimed = (set(ticket_ids), os.getpid() if None is leader_pid else int(leader_pid), [])
		self.__dir.mkdir(parents=True, exist_ok=True)
		with locked(self.__lock):
			now = self.__now_wall()
			for t in self.__load_all_unlocked():
				if t.ticket_id in want and 'queued' == t.status:
					upd = t.with_updates(leader_pid=eff_pid, status='running', updated_at=now)
					self.__write_ticket_unlocked(upd)
					claimed.append(upd)
		return claimed
	# 2026-12-29
	# "Persist resumable FIFO landing tickets with LandingLease heartbeat":
	# https://github.com/dmitry-ai/harness/issues/1271
	# @used-by :meth:`Df.Harness.Git.CooperativeBatchCoordinator.CooperativeBatchCoordinator.__requeue_uncompleted()`
	# @used-by :meth:`Df.Harness.Git.CooperativeBatchCoordinator.CooperativeBatchCoordinator.__run_batch_or_bisect()`
	# @used-by :meth:`Df.Harness.Git.CooperativeBatchCoordinator.CooperativeBatchCoordinator.__run_single()`
	# @used-by tests/121–140/129.py::T129::t15
	# @used-by tests/121–140/139.py::T139::t12
	# @used-by tests/121–140/139.py::T139::t4
	# @used-by tests/121–140/139.py::T139::t7
	def complete_ticket(self, ticket_id: str, status: str, *, result: dict[str, Any] | None=None, error: str | None=None) -> LandingTicket | None:
		r: LandingTicket | None = None
		self.__dir.mkdir(parents=True, exist_ok=True)
		with locked(self.__lock):
			cur = LandingQueue.__read_ticket_file(self.__dir / f'{ticket_id}.json')
			if None is not cur:
				upd = cur.with_updates(error=error, result=dict(result) if isinstance(result, dict) else None, status=status, updated_at=self.__now_wall())
				self.__write_ticket_unlocked(upd)
				r = upd
		return r
	# 2026-12-29
	# "Persist resumable FIFO landing tickets with LandingLease heartbeat":
	# https://github.com/dmitry-ai/harness/issues/1271
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__enqueue_ticket()`
	# @used-by tests/121–140/129.py::T129::t15
	# @used-by tests/121–140/129.py::T129::t16
	# @used-by tests/121–140/139.py::T139::_enqueue
	# @used-by tests/241–260/257.py::T257::t2
	def enqueue(self, request: Mapping[str, Any]) -> LandingTicket:
		wt_norm = Path(str(request['worktree_path'])).resolve().as_posix()
		head_sha = str(request.get('head_sha') or '').strip()
		self.__dir.mkdir(parents=True, exist_ok=True)
		with locked(self.__lock):
			existing = next((t for t in self.__load_all_unlocked() if (not t.is_terminal()) and wt_norm.casefold() == t.worktree_path.casefold() and head_sha == t.head_sha), None)
			if None is not existing:
				r = existing
			else:
				now = self.__now_wall()
				tid = f'{int(now * 1_000_000):020d}-{uuid.uuid4().hex[:8]}'
				r = LandingTicket(ticket_id=tid, repo=self.__main_repo.as_posix(), worktree_path=wt_norm, branch=str(request.get('branch') or '').strip(), head_sha=head_sha, owner=str(request.get('owner') or f'pid-{os.getpid()}').strip(), pid=int(request.get('pid') or os.getpid()), status='queued', options=LandingTicket.normalize_options(request.get('options') if isinstance(request.get('options'), Mapping) else None), conversation_id=str(request.get('conversation_id') or '').strip(), actor_conversation_id=str(request.get('actor_conversation_id') or '').strip(), platform=str(request.get('platform') or '').strip().lower(), turn_key=str(request.get('turn_key') or '').strip(), created_at=now, updated_at=now)
				self.__write_ticket_unlocked(r)
		return r
	# 2026-12-29
	# "Persist resumable FIFO landing tickets with LandingLease heartbeat":
	# https://github.com/dmitry-ai/harness/issues/1271
	# @used-by :meth:`Df.Harness.Git.CooperativeBatchCoordinator.CooperativeBatchCoordinator.__requeue_uncompleted()`
	# @used-by :meth:`Df.Harness.Git.CooperativeBatchCoordinator.CooperativeBatchCoordinator.drain_for_ticket()`
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__drive_ticket()`
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__try_lead_ticket()`
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.wait_for_ticket()`
	# @used-by :meth:`LandingQueue.wait_ticket()`
	# @used-by tests/121–140/129.py::T129::t16
	# @used-by tests/121–140/139.py::T139::t14
	# @used-by tests/121–140/139.py::T139::t2
	# @used-by tests/121–140/139.py::T139::t3
	# @used-by tests/121–140/139.py::T139::t7
	def get_ticket(self, ticket_id: str) -> LandingTicket | None:
		return LandingQueue.__read_ticket_file(self.__dir / f'{ticket_id}.json')
	# 2026-12-29
	# "Persist resumable FIFO landing tickets with LandingLease heartbeat":
	# https://github.com/dmitry-ai/harness/issues/1271
	# @used-by :meth:`Df.Harness.Git.CooperativeBatchCoordinator.CooperativeBatchCoordinator.drain_for_ticket()`
	# @used-by tests/121–140/129.py::T129::t15
	# @used-by tests/121–140/129.py::T129::t16
	# @used-by tests/121–140/139.py::T139::t2
	def list_queued(self) -> list[LandingTicket]:
		return [t for t in self.__load_all_unlocked() if 'queued' == t.status]
	# 2026-12-29
	# "Persist resumable FIFO landing tickets with LandingLease heartbeat":
	# https://github.com/dmitry-ai/harness/issues/1271
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__pending_or_timeout()`
	# @used-by tests/121–140/129.py::T129::t15
	# @used-by tests/121–140/139.py::T139::t4
	def position_of(self, ticket_id: str) -> int:
		active = [t for t in self.__load_all_unlocked() if not t.is_terminal()]
		return next((i for i, t in enumerate(active, start=1) if ticket_id == t.ticket_id), 0)
	# 2026-12-29
	# "Persist resumable FIFO landing tickets with LandingLease heartbeat":
	# https://github.com/dmitry-ai/harness/issues/1271
	# @used-by :meth:`Df.Harness.Git.CooperativeBatchCoordinator.CooperativeBatchCoordinator.drain_for_ticket()`
	# @used-by tests/121–140/129.py::T129::t16
	def reconcile_running(self) -> list[LandingTicket]:
		updated: list[LandingTicket] = []
		self.__dir.mkdir(parents=True, exist_ok=True)
		with locked(self.__lock):
			now = self.__now_wall()
			for t in self.__load_all_unlocked():
				if 'running' == t.status and (None is t.leader_pid or (not dfh_pid_is_alive(t.leader_pid))):
					target_br = str(t.options.get('target_branch') or 'main')
					if self.__is_ancestor(t.head_sha, target_br):
						upd = t.with_updates(leader_pid=None, result={'branch': t.branch, 'head': t.head_sha, 'landed': True, 'main_repo': t.repo, 'recovered_after_leader_crash': True, 'valid': True, 'worktree': t.worktree_path}, status='landed', updated_at=now)
					else:
						upd = t.with_updates(leader_pid=None, status='queued', updated_at=now)
					self.__write_ticket_unlocked(upd)
					updated.append(upd)
		return updated
	# 2026-12-29
	# "Persist resumable FIFO landing tickets with LandingLease heartbeat":
	# https://github.com/dmitry-ai/harness/issues/1271
	# @used-by tests/121–140/129.py::T129::t15
	def wait_ticket(self, ticket_id: str, *, timeout: float=600.0, poll_interval: float=0.5, lease: LandingLease | None=None) -> tuple[LandingTicket | None, bool]:
		wait_s, timed_out = (max(0.0, float(timeout)), False)
		deadline = self.__now_mono() + wait_s
		last_epoch = int(lease.status()['queue_epoch']) if None is not lease else 0
		cur = self.get_ticket(ticket_id)
		while None is not cur and (not cur.is_terminal()):
			rem = deadline - self.__now_mono()
			if 0 >= rem:
				timed_out = True
				break
			self.__sleep(min(max(0.01, float(poll_interval)), rem))
			cur = self.get_ticket(ticket_id)
			if None is not lease and (ep := int(lease.status()['queue_epoch'])) > last_epoch:
				last_epoch, deadline = (ep, max(deadline, self.__now_mono() + wait_s))
		return (cur, timed_out)
	# 2026-12-29
	# "Persist resumable FIFO landing tickets with LandingLease heartbeat":
	# https://github.com/dmitry-ai/harness/issues/1271
	# @used-by :meth:`LandingQueue.__load_all_unlocked()`
	# @used-by :meth:`LandingQueue.complete_ticket()`
	# @used-by :meth:`LandingQueue.get_ticket()`
	@staticmethod
	def __read_ticket_file(path: Path) -> LandingTicket | None:
		r: LandingTicket | None = None
		if path.is_file():
			try:
				raw = json.loads(path.read_text(encoding='utf-8'))
				if isinstance(raw, dict):
					r = LandingTicket.from_dict(raw)
			except (OSError, TypeError, ValueError):
				r = None
		return r
