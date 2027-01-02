# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from typing import Any, ClassVar
# 2026-12-29
# "Persist resumable FIFO landing tickets with LandingLease heartbeat":
# https://github.com/dmitry-ai/harness/issues/1271
@dataclass(frozen=True)
class LandingTicket:
	OPTION_KEYS: ClassVar[tuple[str, ...]] = ('no_tests_reason', 'promote_snapshot', 'push', 'remove', 'run_tests', 'tag', 'target_branch')
	TERMINAL_STATUSES: ClassVar[frozenset[str]] = frozenset({'cancelled', 'failed', 'landed'})
	VALID_STATUSES: ClassVar[frozenset[str]] = frozenset({'cancelled', 'failed', 'landed', 'queued', 'running'})
	ticket_id: str
	repo: str
	worktree_path: str
	branch: str
	head_sha: str
	owner: str
	pid: int
	status: str = 'queued'
	options: dict[str, Any] = field(default_factory=dict)
	conversation_id: str = ''
	actor_conversation_id: str = ''
	platform: str = ''
	turn_key: str = ''
	leader_pid: int | None = None
	created_at: float = 0.0
	updated_at: float = 0.0
	result: dict[str, Any] | None = None
	error: str | None = None
	# 2026-12-29
	# "Persist resumable FIFO landing tickets with LandingLease heartbeat":
	# https://github.com/dmitry-ai/harness/issues/1271
	# @used-by :meth:`Df.Harness.Git.CooperativeBatchCoordinator.CooperativeBatchCoordinator.drain_for_ticket()`
	# @used-by :meth:`Df.Harness.Git.LandingQueue.LandingQueue.enqueue()`
	# @used-by :meth:`Df.Harness.Git.LandingQueue.LandingQueue.position_of()`
	# @used-by :meth:`Df.Harness.Git.LandingQueue.LandingQueue.wait_ticket()`
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__drive_ticket()`
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__try_lead_ticket()`
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.wait_for_ticket()`
	# @used-by tests/121–140/129.py::T129::t15
	def is_terminal(self) -> bool:
		return self.status in LandingTicket.TERMINAL_STATUSES
	# 2026-12-29
	# "Persist resumable FIFO landing tickets with LandingLease heartbeat":
	# https://github.com/dmitry-ai/harness/issues/1271
	# @used-by :meth:`Df.Harness.Git.CooperativeBatchCoordinator.CooperativeBatchCoordinator.__select_batch()`
	# @used-by tests/121–140/129.py::T129::t15
	def options_key(self) -> tuple[tuple[str, Any], ...]:
		norm = LandingTicket.normalize_options(self.options)
		return tuple(((k, norm[k]) for k in LandingTicket.OPTION_KEYS))
	# 2026-12-29
	# "Persist resumable FIFO landing tickets with LandingLease heartbeat":
	# https://github.com/dmitry-ai/harness/issues/1271
	# @used-by :meth:`Df.Harness.Git.LandingQueue.LandingQueue.__write_ticket_unlocked()`
	# @used-by tests/121–140/129.py::T129::t15
	# @used-by tests/241–260/258.py::T258::t10
	def to_dict(self) -> dict[str, Any]:
		return {'actor_conversation_id': self.actor_conversation_id, 'branch': self.branch, 'conversation_id': self.conversation_id, 'created_at': float(self.created_at), 'error': self.error, 'head_sha': self.head_sha, 'leader_pid': self.leader_pid, 'options': LandingTicket.normalize_options(self.options), 'owner': self.owner, 'pid': int(self.pid), 'platform': self.platform, 'repo': self.repo, 'result': dict(self.result) if isinstance(self.result, dict) else None, 'status': self.status, 'ticket_id': self.ticket_id, 'turn_key': self.turn_key, 'updated_at': float(self.updated_at), 'worktree_path': self.worktree_path}
	# 2026-12-29
	# "Persist resumable FIFO landing tickets with LandingLease heartbeat":
	# https://github.com/dmitry-ai/harness/issues/1271
	# @used-by :meth:`Df.Harness.Git.LandingQueue.LandingQueue.claim_batch()`
	# @used-by :meth:`Df.Harness.Git.LandingQueue.LandingQueue.complete_ticket()`
	# @used-by :meth:`Df.Harness.Git.LandingQueue.LandingQueue.reconcile_running()`
	def with_updates(self, **changes: Any) -> LandingTicket:
		st = changes.get('status')
		if None is not st and str(st) not in LandingTicket.VALID_STATUSES:
			raise ValueError(f'Invalid landing ticket status: {st}')
		return replace(self, **changes)
	# 2026-12-29
	# "Persist resumable FIFO landing tickets with LandingLease heartbeat":
	# https://github.com/dmitry-ai/harness/issues/1271
	# @used-by :meth:`Df.Harness.Git.LandingQueue.LandingQueue.__read_ticket_file()`
	# @used-by tests/121–140/129.py::T129::t15
	@classmethod
	def from_dict(cls, raw: Mapping[str, Any]) -> LandingTicket:
		st = str(raw.get('status') or 'queued').strip()
		if st not in cls.VALID_STATUSES:
			raise ValueError(f'Invalid landing ticket status: {st}')
		raw_res, raw_lpid = (raw.get('result'), raw.get('leader_pid'))
		lpid = int(raw_lpid) if isinstance(raw_lpid, int) and (not isinstance(raw_lpid, bool)) else None
		opts = cls.normalize_options(raw.get('options') if isinstance(raw.get('options'), Mapping) else None)
		return cls(ticket_id=str(raw.get('ticket_id') or '').strip(), repo=str(raw.get('repo') or '').strip(), worktree_path=str(raw.get('worktree_path') or '').strip(), branch=str(raw.get('branch') or '').strip(), head_sha=str(raw.get('head_sha') or '').strip(), owner=str(raw.get('owner') or '').strip(), pid=int(raw.get('pid') or 0), status=st, options=opts, conversation_id=str(raw.get('conversation_id') or '').strip(), actor_conversation_id=str(raw.get('actor_conversation_id') or '').strip(), platform=str(raw.get('platform') or '').strip().lower(), turn_key=str(raw.get('turn_key') or '').strip(), leader_pid=lpid, created_at=float(raw.get('created_at') or 0.0), updated_at=float(raw.get('updated_at') or 0.0), result=dict(raw_res) if isinstance(raw_res, Mapping) else None, error=str(raw['error']) if None is not raw.get('error') else None)
	# 2026-12-29
	# "Persist resumable FIFO landing tickets with LandingLease heartbeat":
	# https://github.com/dmitry-ai/harness/issues/1271
	# @used-by :meth:`Df.Harness.Git.LandingQueue.LandingQueue.enqueue()`
	# @used-by :meth:`LandingTicket.from_dict()`
	# @used-by :meth:`LandingTicket.options_key()`
	# @used-by :meth:`LandingTicket.to_dict()`
	@staticmethod
	def normalize_options(options: Mapping[str, Any] | None) -> dict[str, Any]:
		src = options if isinstance(options, Mapping) else {}
		raw_ntr, raw_ps = (src.get('no_tests_reason'), src.get('promote_snapshot'))
		return {'no_tests_reason': str(raw_ntr).strip() if None is not raw_ntr and str(raw_ntr).strip() else None, 'promote_snapshot': bool(raw_ps) if None is not raw_ps else None, 'push': bool(src.get('push', False)), 'remove': bool(src.get('remove', True)), 'run_tests': bool(src.get('run_tests', True)), 'tag': bool(src.get('tag', False)), 'target_branch': str(src.get('target_branch') or 'main').strip() or 'main'}
