# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from Df.Harness.Git.BatchReplayEngine import BatchReplayEngine
from Df.Harness.Git.BatchWorktreeLander import BatchWorktreeLander
from Df.Harness.Git.LandingQueue import LandingQueue
from Df.Harness.Git.LandingTicket import LandingTicket
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.Git.WorktreeDiffBaseSpecification import WorktreeDiffBaseSpecification
# 2026-12-29
# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
# https://github.com/dmitry-ai/harness/issues/1272
class CooperativeBatchCoordinator:
	MAX_BATCH_SIZE = 8
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__try_lead_ticket()`
	# @used-by tests/121–140/139.py::T139::t15
	# @used-by tests/121–140/139.py::T139::t2
	# @used-by tests/121–140/139.py::T139::t3
	# @used-by tests/121–140/139.py::T139::t7
	# @used-by tests/121–140/139.py::T139::t8
	def __init__(self, main_repo: Path, queue: LandingQueue, cfg: Mapping[str, Any], *, hooks: Mapping[str, Any] | None=None) -> None:
		self.__main_repo = Path(main_repo).resolve()
		self.__queue = queue
		self.__cfg = dict(cfg)
		h = dict(hooks or {})
		self.__batch_fn = h.get('batch_land_fn') or self.__default_batch_land
		self.__probe_fn = h.get('probe_merge_fn') or self.__default_probe_merge
		self.__semantic_fn = h.get('semantic_files_fn') or self.__default_semantic_files
		self.__single_fn = h.get('single_land_fn') or self.__default_single_land
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	# @used-by :meth:`CooperativeBatchCoordinator.__init__()`
	def __default_batch_land(self, tickets: list[LandingTicket]) -> dict[str, Any]:
		t0 = tickets[0]
		meta = {Path(t.worktree_path).resolve().as_posix().casefold(): {'actor_conversation_id': t.actor_conversation_id, 'conversation_id': t.conversation_id, 'platform': t.platform, 'turn_key': t.turn_key} for t in tickets}
		eff_cfg = {**self.__cfg, **t0.options, 'land_mode': 'cooperative_batch', 'record_ledger': False, 'ticket_meta': meta, 'under_lease': True}
		return BatchWorktreeLander([t.worktree_path for t in tickets], eff_cfg).land()
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	# @used-by :meth:`CooperativeBatchCoordinator.__init__()`
	def __default_probe_merge(self, ticket: LandingTicket) -> tuple[bool, str]:
		target_br = str(ticket.options.get('target_branch') or self.__cfg.get('target_branch') or 'main')
		return WorktreeDiffBaseSpecification(Path(ticket.worktree_path), target_br, head_ref=ticket.branch, git_exec_fn=self.__cfg.get('git_exec_fn')).probe_merge_tree()
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	# @used-by :meth:`CooperativeBatchCoordinator.__init__()`
	def __default_semantic_files(self, ticket: LandingTicket) -> set[str] | None:
		wt = Path(ticket.worktree_path).resolve()
		target_br = str(ticket.options.get('target_branch') or self.__cfg.get('target_branch') or 'main')
		r: set[str] | None = None
		if (wt / '.git').is_file():
			try:
				base = WorktreeDiffBaseSpecification(wt, target_br, head_ref=ticket.branch, git_exec_fn=self.__cfg.get('git_exec_fn')).resolve()
				mb = RepoGate(self.__main_repo).git('merge-base', base, ticket.branch).decode('utf-8', errors='replace').strip()
				if mb:
					r = BatchReplayEngine(self.__main_repo, git_exec_fn=self.__cfg.get('git_exec_fn')).classify_files(mb, ticket.branch)[0]
			except (OSError, RuntimeError):
				r = None
		return r
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	# @used-by :meth:`CooperativeBatchCoordinator.__init__()`
	def __default_single_land(self, ticket: LandingTicket) -> dict[str, Any]:
		from Df.Harness.Git.WorktreeLander import WorktreeLander
		return WorktreeLander.land_single_under_lease(self.__main_repo, ticket, self.__cfg)
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	# @used-by :meth:`CooperativeBatchCoordinator.__run_batch_or_bisect()`
	# @used-by :meth:`CooperativeBatchCoordinator.drain_for_ticket()`
	def __execute_group(self, tickets: list[LandingTicket]) -> None:
		if 1 == len(tickets):
			self.__run_single(tickets[0])
		elif 1 < len(tickets):
			self.__run_batch_or_bisect(tickets)
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	# @used-by :meth:`CooperativeBatchCoordinator.drain_for_ticket()`
	def __requeue_uncompleted(self, claimed: list[LandingTicket]) -> None:
		for ticket in claimed:
			cur = self.__queue.get_ticket(ticket.ticket_id)
			if None is not cur and 'running' == cur.status:
				self.__queue.complete_ticket(ticket.ticket_id, 'queued')
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	# @used-by :meth:`CooperativeBatchCoordinator.__execute_group()`
	def __run_batch_or_bisect(self, tickets: list[LandingTicket]) -> None:
		res = self.__batch_fn(tickets)
		if isinstance(res, dict) and res.get('valid') and res.get('landed'):
			tot = len(tickets)
			for idx, ticket in enumerate(tickets):
				proj = CooperativeBatchCoordinator.project_ticket_result(res, ticket, idx, tot)
				self.__queue.complete_ticket(ticket.ticket_id, 'landed', result=proj)
		else:
			mid = len(tickets) // 2
			self.__execute_group(tickets[:mid])
			self.__execute_group(tickets[mid:])
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	# @used-by :meth:`CooperativeBatchCoordinator.__execute_group()`
	def __run_single(self, ticket: LandingTicket) -> None:
		res = self.__single_fn(ticket)
		ok = isinstance(res, dict) and bool(res.get('valid')) and bool(res.get('landed'))
		status = 'landed' if ok else 'failed'
		err = None if ok else str((res or {}).get('error') or (res or {}).get('stage') or 'land_failed')
		self.__queue.complete_ticket(ticket.ticket_id, status, result=res if isinstance(res, dict) else {'error': err, 'landed': False, 'valid': False}, error=err)
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	# @used-by :meth:`CooperativeBatchCoordinator.drain_for_ticket()`
	def __select_batch(self, queued: list[LandingTicket]) -> list[LandingTicket]:
		anchor = queued[0]
		selected = [anchor]
		used = self.__semantic_fn(anchor)
		if None is not used and self.__probe_fn(anchor)[0]:
			a_key, used_set = (anchor.options_key(), set(used))
			for cand in queued[1:]:
				if CooperativeBatchCoordinator.MAX_BATCH_SIZE <= len(selected):
					break
				if cand.options_key() == a_key:
					c_files = self.__semantic_fn(cand)
					if None is not c_files and (not (c_files & used_set)) and self.__probe_fn(cand)[0]:
						selected.append(cand)
						used_set.update(c_files)
		return selected
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__try_lead_ticket()`
	# @used-by tests/121–140/139.py::T139::t15
	# @used-by tests/121–140/139.py::T139::t2
	# @used-by tests/121–140/139.py::T139::t3
	# @used-by tests/121–140/139.py::T139::t7
	# @used-by tests/121–140/139.py::T139::t8
	def drain_for_ticket(self, ticket_id: str) -> LandingTicket | None:
		self.__queue.reconcile_running()
		cur = self.__queue.get_ticket(ticket_id)
		while None is not cur and (not cur.is_terminal()):
			queued = self.__queue.list_queued()
			if not queued:
				break
			claimed = self.__queue.claim_batch([t.ticket_id for t in self.__select_batch(queued)])
			if not claimed:
				break
			try:
				self.__execute_group(claimed)
			finally:
				self.__requeue_uncompleted(claimed)
			cur = self.__queue.get_ticket(ticket_id)
		return cur
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	# @used-by :meth:`CooperativeBatchCoordinator.__run_batch_or_bisect()`
	@staticmethod
	def project_ticket_result(batch_res: Mapping[str, Any], ticket: LandingTicket, idx: int, total: int) -> dict[str, Any]:
		tips = list(batch_res.get('tip_shas') or ())
		tags = list(batch_res.get('tags') or ())
		head = tips[idx] if idx < len(tips) else batch_res.get('head')
		tag = tags[idx] if idx < len(tags) else batch_res.get('tag')
		out = {k: v for k, v in batch_res.items() if k not in ('branches', 'worktrees')}
		out.update({'batch': True, 'batch_size': int(total), 'branch': ticket.branch, 'head': head, 'land_mode': 'cooperative_batch', 'tag': tag, 'tags': [tag] if tag else [], 'ticket_id': ticket.ticket_id, 'worktree': ticket.worktree_path})
		return out