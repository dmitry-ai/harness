# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
from collections.abc import Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
# 2026-12-31
# "Attach incremental turn-hygiene preflight summary in WorktreeLander":
# https://github.com/dmitry-ai/harness/issues/1559
import json
import os
import time
# 2026-12-29
# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
# https://github.com/dmitry-ai/harness/issues/1272
from Df.Harness.Git.CooperativeBatchCoordinator import CooperativeBatchCoordinator
from Df.Harness.Git.DirtyMainChecker import DirtyMainChecker
from Df.Harness.Git.LandAttemptLedger import LandAttemptLedger
# 2026-12-23 "Enforce land timeout escalation and isolated attempt telemetry": https://github.com/dmitry-ai/harness/issues/866
from Df.Harness.Git.LandTimeoutEscalationSpecification import LandTimeoutEscalationSpecification
from Df.Harness.Git.LandingLease import LandingLease
from Df.Harness.Git.LandingQueue import LandingQueue
from Df.Harness.Git.LandingTicket import LandingTicket
# 2026-12-31
# "Resolve main-checkout generated-manifest deadlocks via safe restore specification":
# https://github.com/dmitry-ai/harness/issues/1490
from Df.Harness.Git.MainGeneratedManifestCleaner import MainGeneratedManifestCleaner
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.Git.WorktreeDiffBaseSpecification import WorktreeDiffBaseSpecification
from Df.Harness.Git.WorktreeMerger import WorktreeMerger
from Df.Harness.Git.WorktreeRebaseVerifier import WorktreeRebaseVerifier
from Df.Harness.Issue.SessionDetector import SessionDetector
from Df.Harness.Issue.TurnScopeResolver import TurnScopeResolver
from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
# 2026-12-14 "Enforce TDD land parity and verified worktree_land receipts in WorktreeLander": https://github.com/dmitry-ai/harness/issues/741
from Df.Harness.Tdd.Enforcement import Enforcement
# 2026-12-25 "Add targeted_bootstrap landing mode for sub-100ms suite migration": https://github.com/dmitry-ai/harness/issues/932
from Df.Harness.Tdd.OutcomeParser import OutcomeParser
from Df.Harness.lib.worktree import dfh_fail_land
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
class WorktreeLander:
	# @used-by :func:`agent_tools.worktree_land_flow.execute_optimistic_worktree_land()`
	# @used-by :func:`agent_tools.worktree_land_flow.execute_worktree_land_opts()`
	# @used-by :meth:`WorktreeLander.land_single_under_lease()`
	# @used-by tests/121–140/139.py::T139::t4
	# @used-by tests/121–140/139.py::T139::t9
	# @used-by tests/61–80/63.py::T63::t18
	def __init__(self, main_repo: Path, wt_path: Path, branch: str, cfg: dict, *, max_optimistic_retries: int=2) -> None:
		_ = max_optimistic_retries
		self.__main_repo = main_repo
		self.__wt_path = wt_path
		self.__branch = branch
		self.__cfg = cfg
	# 2026-12-23 "Implement AstDiffImpactSelector and LandSuiteRunner for selective worktree landings": https://github.com/dmitry-ai/harness/issues/865
	# @used-by :meth:`WorktreeLander.__record_land_receipt()`
	def __build_land_receipt_payload(self, tr: dict, test_runs: int, started_ts: str | None) -> dict:
		# 2026-12-26 "Dismantle retired selective test caches and test-timings persistence": https://github.com/dmitry-ai/harness/issues/955
		payload: dict = {'main_repo': str(self.__main_repo), 'worktree_path': str(self.__wt_path), 'branch': self.__branch, 'ok': True, 'test_runs': test_runs, 'exit_code': 0}
		if started_ts:
			payload['started_ts'] = started_ts
		if tr.get('selection_mode'):
			payload['selection_mode'] = tr['selection_mode']
		return payload
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	# @used-by :meth:`WorktreeLander.land()`
	def __enqueue_ticket(self, queue: LandingQueue) -> LandingTicket:
		cfg = self.__cfg
		plat, primary_cid, active_cid, turn_key = WorktreeLander.__capture_identity(self.__main_repo, cfg.get('turn_key'))
		head_sha = RepoGate(self.__wt_path).git('rev-parse', 'HEAD').decode('utf-8', errors='replace').strip() if (self.__wt_path / '.git').exists() else ''
		opts = {k: cfg.get(k) for k in LandingTicket.OPTION_KEYS if k in cfg}
		return queue.enqueue({'actor_conversation_id': active_cid, 'branch': self.__branch, 'conversation_id': primary_cid, 'head_sha': head_sha, 'options': opts, 'owner': cfg.get('owner') or f'pid-{os.getpid()}', 'pid': os.getpid(), 'platform': plat, 'turn_key': turn_key, 'worktree_path': str(self.__wt_path)})
	# @used-by :meth:`WorktreeLander.land_single_under_lease()`
	def __land_under_lease(self, *, check_dirty_worktree: bool=True) -> dict:
		cfg = self.__cfg
		if check_dirty_worktree and RepoGate(self.__wt_path).git('status', '--porcelain').strip():
			r = dfh_fail_land(self.__main_repo, self.__wt_path, self.__branch, 'dirty_worktree', 'Worktree has uncommitted changes')
		else:
			# 2026-12-31
			# "Resolve main-checkout generated-manifest deadlocks via safe restore specification":
			# https://github.com/dmitry-ai/harness/issues/1490
			MainGeneratedManifestCleaner(self.__main_repo, git_exec_fn=cfg.get('git_exec_fn')).clean_dirty_generated()
			if DirtyMainChecker(self.__main_repo, self.__branch).find_blocking():
				r = dfh_fail_land(self.__main_repo, self.__wt_path, self.__branch, 'dirty_main', 'Main checkout has uncommitted changes')
			else:
				# 2026-12-26 "Dismantle retired selective test caches and test-timings persistence": https://github.com/dmitry-ai/harness/issues/955
				err, test_runs, test_res, plan = WorktreeRebaseVerifier(self.__main_repo, self.__wt_path, self.__branch, cfg['target_branch'], run_tests=cfg['run_tests'], workers=cfg['workers'], no_tests_reason=cfg['no_tests_reason'], git_exec_fn=cfg.get('git_exec_fn'), polyglot_test_fn=cfg.get('polyglot_test_fn'), suite_timeout=cfg.get('suite_timeout')).verify()
				eff_health = bool(plan['should_run_post_health']) if None is not plan else cfg['run_tests']
				r = err if None is not err else WorktreeMerger(self.__main_repo, self.__wt_path, self.__branch, cfg['target_branch'], run_tests=eff_health, push=cfg['push'], remove=cfg['remove'], test_runs=test_runs, test_res=test_res, post_merge_fn=cfg['post_merge_fn'], promote_snapshot=cfg['promote_snapshot'], snapshot_store=cfg['snapshot_store'], tag=cfg['tag'], plan=plan, git_exec_fn=cfg.get('git_exec_fn'), cleanup_fn=cfg.get('cleanup_fn'), health_fn=cfg.get('health_fn')).merge()
		return r
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	# @used-by :meth:`WorktreeLander.land()`
	def __preflight(self) -> dict | None:
		cfg = self.__cfg
		if RepoGate(self.__wt_path).git('status', '--porcelain').strip():
			r: dict | None = self.__annotate(dfh_fail_land(self.__main_repo, self.__wt_path, self.__branch, 'dirty_worktree', 'Worktree has uncommitted changes'), land_mode='cooperative_batch', optimistic_retries=0, total_test_runs=0)
		else:
			parity = Enforcement.verify_worktree_land_parity(self.__main_repo, self.__wt_path, target_branch=cfg['target_branch'])
			if not parity['verified']:
				r = self.__annotate(dfh_fail_land(self.__main_repo, self.__wt_path, self.__branch, 'tdd_parity', '; '.join(parity['violations'][:3])), land_mode='cooperative_batch', optimistic_retries=0, total_test_runs=0)
			else:
				esc = LandTimeoutEscalationSpecification.check_preflight(self.__main_repo, self.__wt_path, self.__branch, target_branch=cfg['target_branch'], workers=cfg.get('workers'), ledger_path=cfg.get('land_attempts_path'), turn_key=cfg.get('turn_key'))
				if None is not esc:
					r = esc
				elif (self.__wt_path / '.git').exists() or None is not cfg.get('git_exec_fn'):
					ok_mt, mt_msg = WorktreeDiffBaseSpecification(self.__wt_path, cfg['target_branch'], head_ref=self.__branch, git_exec_fn=cfg.get('git_exec_fn')).probe_merge_tree()
					r = None if ok_mt else self.__annotate(dfh_fail_land(self.__main_repo, self.__wt_path, self.__branch, 'rebase', mt_msg), land_mode='cooperative_batch', optimistic_retries=0, total_test_runs=0)
				else:
					r = None
		return r
	# 2026-12-14 "Enforce TDD land parity and verified worktree_land receipts in WorktreeLander": https://github.com/dmitry-ai/harness/issues/741
	# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
	# @used-by :meth:`WorktreeLander.land_single_under_lease()`
	# @used-by tests/61–80/63.py::T63::t18
	def __record_land_receipt(self, res: dict, *, started_ts: str | None=None, ticket: LandingTicket | None=None) -> None:
		# 2026-12-25 "Add targeted_bootstrap landing mode for sub-100ms suite migration": https://github.com/dmitry-ai/harness/issues/932
		# 2026-12-28
		# "Resolve clean non-tested worktree landings in UnresolvedActionLedger":
		# https://github.com/dmitry-ai/harness/issues/1135
		verified = OutcomeParser.is_verified_land_result(res)
		if verified or (isinstance(res, dict) and True is res.get('valid') and True is res.get('landed')):
			# 2026-12-29
			# "Fix rotated worktree landing deadlock in LandedRepoResolutionSpecification":
			# https://github.com/dmitry-ai/harness/issues/1210
			from Df.Harness.Gate.LandedRepoResolutionSpecification import LandedRepoResolutionSpecification
			tdir = ExecutionReceiptRepository.resolve_turns_dir(self.__wt_path)
			target_p = self.__wt_path if None is not tdir else self.__main_repo
			kind = ExecutionReceiptRepository.WORKTREE_LAND_KIND if verified else ExecutionReceiptRepository.WORKTREE_MERGE_KIND
			# 2026-12-29
			# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
			# https://github.com/dmitry-ai/harness/issues/1272
			id_kw = {'actor_conversation_id': ticket.actor_conversation_id or None, 'conversation_id': ticket.conversation_id or None, 'platform': ticket.platform or None, 'skip_session_lookup': True, 'turn_key': ticket.turn_key or None} if None is not ticket and ticket.conversation_id else {}
			rec = ExecutionReceiptRepository.record(kind, self.__build_land_receipt_payload(res['test_result'] if verified else {}, int(res.get('test_runs') or 0), started_ts), target_path=target_p, from_runner=True, **id_kw)
			LandedRepoResolutionSpecification.mirror_landing(tdir or ExecutionReceiptRepository.resolve_turns_dir(self.__main_repo), rec)
	# @used-by :func:`agent_tools.worktree_land_flow.execute_optimistic_worktree_land()`
	# @used-by :func:`agent_tools.worktree_land_flow.execute_worktree_land_opts()`
	# @used-by tests/121–140/139.py::T139::t4
	# @used-by tests/121–140/139.py::T139::t9
	def land(self) -> dict:
		# 2026-12-29
		# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
		# https://github.com/dmitry-ai/harness/issues/1272
		pre_err = self.__preflight()
		if None is not pre_err:
			r = pre_err
		else:
			q = LandingQueue(self.__main_repo, leases_dir=self.__cfg.get('leases_dir'), clock=self.__cfg.get('clock'))
			ticket = self.__enqueue_ticket(q)
			r = WorktreeLander.__drive_ticket(self.__main_repo, q, ticket, self.__cfg)
		return r
	# 2026-12-23 "Implement AstDiffImpactSelector and LandSuiteRunner for selective worktree landings": https://github.com/dmitry-ai/harness/issues/865
	# @used-by :meth:`WorktreeLander.__preflight()`
	# @used-by :meth:`WorktreeLander.land_single_under_lease()`
	@staticmethod
	def __annotate(res: dict, *, land_mode: str, optimistic_retries: int, total_test_runs: int) -> dict:
		res['land_mode'] = land_mode
		res['optimistic_retries'] = optimistic_retries
		res['test_runs'] = total_test_runs
		tr = res.get('test_result')
		if isinstance(tr, dict) and tr.get('selection_mode'):
			res['selection_mode'] = tr['selection_mode']
		return res
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	# @used-by :meth:`WorktreeLander.__enqueue_ticket()`
	@staticmethod
	def __capture_identity(main_repo: Path, turn_key: str | None) -> tuple[str, str, str, str]:
		plat, active_cid = SessionDetector().detect()
		primary_cid = TurnScopeResolver.resolve_primary_cid(plat, active_cid) if active_cid else ''
		eff_tk = LandAttemptLedger.resolve_turn_key(main_repo, turn_key)
		return (plat, primary_cid or active_cid, active_cid, eff_tk)
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	# @used-by :meth:`WorktreeLander.land()`
	# @used-by :meth:`WorktreeLander.wait_for_ticket()`
	@classmethod
	def __drive_ticket(cls, main_repo: Path, queue: LandingQueue, ticket: LandingTicket, cfg: Mapping[str, Any]) -> dict:
		lease_mgr = LandingLease(main_repo, owner=cfg.get('owner'), leases_dir=cfg.get('leases_dir'), clock=cfg.get('clock'))
		state = cls.__init_wait_state(lease_mgr, cfg)
		r: dict | None = None
		while None is r:
			cur = queue.get_ticket(ticket.ticket_id)
			if None is cur or cur.is_terminal():
				r = cls.__terminal_payload(main_repo, ticket, cur)
			else:
				r = cls.__try_lead_ticket(main_repo, queue, cur, state) if lease_mgr.status()['free'] else None
				if None is r and (not cls.__wait_step(lease_mgr, state)):
					r = cls.__pending_or_timeout(main_repo, queue, cur, cfg)
		return r
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	# @used-by :meth:`WorktreeLander.__drive_ticket()`
	@staticmethod
	def __init_wait_state(lease_mgr: LandingLease, cfg: Mapping[str, Any]) -> dict[str, Any]:
		clk, shell_b = (cfg.get('clock'), cfg.get('shell_wait_budget'))
		wait_s = max(0.0, float(shell_b if None is not shell_b else cfg.get('wait_timeout', 600.0)))
		now_v = clk.monotonic() if None is not clk else time.monotonic()
		return {'cfg': cfg, 'clk': clk, 'deadline': now_v + wait_s, 'last_ep': int(lease_mgr.status()['queue_epoch']), 'lease_mgr': lease_mgr, 'poll_s': max(0.01, float(cfg.get('poll_interval', 0.5))), 'shell_b': shell_b, 'wait_s': wait_s}
	# 2026-12-31
	# "Attach incremental turn-hygiene preflight summary in WorktreeLander":
	# https://github.com/dmitry-ai/harness/issues/1559
	# @used-by :meth:`WorktreeLander.__turn_hygiene_preflight()`
	@staticmethod
	def __load_turn_state_safe(tdir: Path | None, tk_id: str) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if None is not tdir and tk_id:
			sf = tdir / f'{tk_id}.json'
			if sf.is_file() and (not sf.is_symlink()):
				try:
					raw = json.loads(sf.read_text(encoding='utf-8'))
					r = raw if isinstance(raw, dict) else None
				except (OSError, ValueError):
					r = None
		return r
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	# @used-by :meth:`WorktreeLander.__drive_ticket()`
	@staticmethod
	def __pending_or_timeout(main_repo: Path, queue: LandingQueue, ticket: LandingTicket, cfg: Mapping[str, Any]) -> dict:
		is_budget = None is not cfg.get('shell_wait_budget')
		stage = 'queued_pending' if is_budget else 'lease_timeout'
		pos = queue.position_of(ticket.ticket_id)
		msg = f'Ticket {ticket.ticket_id} still queued at position {pos}; resume with --wait-ticket {ticket.ticket_id}' if is_budget else 'Timed out waiting for FIFO landing lease'
		out = dfh_fail_land(main_repo, Path(ticket.worktree_path), ticket.branch, stage, msg)
		out.update({'land_mode': 'cooperative_batch', 'position': pos, 'ticket_id': ticket.ticket_id})
		return out
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	# @used-by :meth:`WorktreeLander.__drive_ticket()`
	# @used-by :meth:`WorktreeLander.__try_lead_ticket()`
	# @used-by :meth:`WorktreeLander.wait_for_ticket()`
	@staticmethod
	def __terminal_payload(main_repo: Path, ticket: LandingTicket, cur: LandingTicket | None) -> dict:
		if None is not cur and isinstance(cur.result, dict):
			r = dict(cur.result)
			r.setdefault('ticket_id', cur.ticket_id)
		else:
			err = cur.error if None is not cur and cur.error else f'Landing ticket not found: {ticket.ticket_id}'
			r = dfh_fail_land(main_repo, Path(ticket.worktree_path), ticket.branch, 'ticket_not_found' if None is cur else 'land_failed', err)
			r['ticket_id'] = ticket.ticket_id
		return r
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	# @used-by :meth:`WorktreeLander.__drive_ticket()`
	@classmethod
	def __try_lead_ticket(cls, main_repo: Path, queue: LandingQueue, ticket: LandingTicket, state: Mapping[str, Any]) -> dict | None:
		r: dict | None = None
		try:
			with state['lease_mgr'].hold(timeout=0.0):
				cur = queue.get_ticket(ticket.ticket_id)
				if None is cur or cur.is_terminal():
					r = cls.__terminal_payload(main_repo, ticket, cur)
				else:
					done = CooperativeBatchCoordinator(main_repo, queue, state['cfg']).drain_for_ticket(ticket.ticket_id)
					if None is done or done.is_terminal():
						r = cls.__terminal_payload(main_repo, ticket, done)
		except TimeoutError:
			r = None
		return r
	# 2026-12-31
	# "Attach incremental turn-hygiene preflight summary in WorktreeLander":
	# https://github.com/dmitry-ai/harness/issues/1559
	# @used-by :meth:`WorktreeLander.land_single_under_lease()`
	@staticmethod
	def __turn_hygiene_preflight(main_repo: Path, wt_path: Path, ticket: LandingTicket, res: dict) -> dict[str, Any]:
		cleaned = bool(res.get('removed')) or (not wt_path.exists())
		tdir = ExecutionReceiptRepository.resolve_turns_dir(wt_path) or ExecutionReceiptRepository.resolve_turns_dir(main_repo)
		st = WorktreeLander.__load_turn_state_safe(tdir, str(ticket.turn_key or '').strip()) or {}
		ifc, tc = (st.get('issue_first_check') or {}, st.get('tdd_check') or {})
		if_ok, tdd_ok = (False is not ifc.get('verified', True), False is not tc.get('verified', True))
		warns: list[str] = []
		if not if_ok:
			warns.append(f"issue_first: {'; '.join((str(v) for v in (ifc.get('violations') or ())[:2])) or 'unverified'}")
		if not tdd_ok:
			warns.append(f"tdd: {'; '.join((str(v) for v in (tc.get('violations') or ())[:2])) or 'unverified'}")
		if not cleaned:
			warns.append(f'worktree_cleanup: {wt_path.name} still exists on disk')
		return {'clean': not warns, 'issue_first_ok': if_ok, 'tdd_ok': tdd_ok, 'warnings': warns, 'worktree_cleaned': cleaned}
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	# @used-by :meth:`WorktreeLander.__drive_ticket()`
	@staticmethod
	def __wait_step(lease_mgr: LandingLease, state: dict[str, Any]) -> bool:
		clk = state['clk']
		now_fn = clk.monotonic if None is not clk else time.monotonic
		rem = state['deadline'] - now_fn()
		if 0 >= rem:
			r = False
		else:
			(clk.sleep if None is not clk else time.sleep)(min(state['poll_s'], rem))
			if None is state['shell_b'] and (ep := int(lease_mgr.status()['queue_epoch'])) > state['last_ep']:
				state['last_ep'] = ep
				state['deadline'] = max(state['deadline'], now_fn() + state['wait_s'])
			r = True
		return r
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	# @used-by :meth:`Df.Harness.Git.CooperativeBatchCoordinator.CooperativeBatchCoordinator.__default_single_land()`
	# @used-by tests/201–220/208.py::T208::t11
	# @used-by tests/201–220/208.py::T208::t6
	@classmethod
	def land_single_under_lease(cls, main_repo: Path, ticket: LandingTicket, cfg: Mapping[str, Any]) -> dict:
		started_ts = datetime.now(timezone.utc).isoformat()
		eff_cfg = {**cfg, **ticket.options}
		wt_p = Path(ticket.worktree_path).resolve()
		lander = cls(main_repo, wt_p, ticket.branch, eff_cfg)
		raw = LandTimeoutEscalationSpecification.run_guarded(main_repo, wt_p, ticket.branch, target_branch=eff_cfg['target_branch'], workers=eff_cfg.get('workers'), run_fn=lambda: lander.__land_under_lease(check_dirty_worktree=True), ledger_path=eff_cfg.get('land_attempts_path'), turn_key=ticket.turn_key or eff_cfg.get('turn_key'))
		res = cls.__annotate(raw, land_mode='cooperative_batch', optimistic_retries=0, total_test_runs=int(raw.get('test_runs') or 0))
		res['ticket_id'] = ticket.ticket_id
		lander.__record_land_receipt(res, started_ts=started_ts, ticket=ticket)
		# 2026-12-31
		# "Attach incremental turn-hygiene preflight summary in WorktreeLander":
		# https://github.com/dmitry-ai/harness/issues/1559
		if res.get('valid') and res.get('landed'):
			res['turn_hygiene_preflight'] = cls.__turn_hygiene_preflight(main_repo, wt_p, ticket, res)
		return res
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	# @used-by :func:`agent_tools.worktree_land_flow.execute_wait_ticket()`
	# @used-by tests/121–140/139.py::T139::t4
	# @used-by tests/121–140/139.py::T139::t7
	@classmethod
	def wait_for_ticket(cls, main_repo: Path, ticket_id: str, cfg: Mapping[str, Any]) -> dict:
		repo_p = Path(main_repo).resolve()
		q = LandingQueue(repo_p, leases_dir=cfg.get('leases_dir'), clock=cfg.get('clock'))
		cur = q.get_ticket(ticket_id)
		if None is cur:
			r = dfh_fail_land(repo_p, repo_p, '', 'ticket_not_found', f'Landing ticket not found: {ticket_id}')
			r['ticket_id'] = ticket_id
		elif cur.is_terminal():
			r = cls.__terminal_payload(repo_p, cur, cur)
		else:
			r = cls.__drive_ticket(repo_p, q, cur, cfg)
		return r