# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
from datetime import datetime, timezone
from pathlib import Path
from Df.Harness.Git.DirtyMainChecker import DirtyMainChecker
# 2026-12-23 "Enforce land timeout escalation and isolated attempt telemetry": https://github.com/dmitry-ai/harness/issues/866
from Df.Harness.Git.LandTimeoutEscalationSpecification import LandTimeoutEscalationSpecification
from Df.Harness.Git.LandingLease import LandingLease
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.Git.WorktreeMerger import WorktreeMerger
from Df.Harness.Git.WorktreeRebaseVerifier import WorktreeRebaseVerifier
from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
# 2026-12-14 "Enforce TDD land parity and verified worktree_land receipts in WorktreeLander": https://github.com/dmitry-ai/harness/issues/741
from Df.Harness.Tdd.Enforcement import Enforcement
# 2026-12-25 "Add targeted_bootstrap landing mode for sub-100ms suite migration": https://github.com/dmitry-ai/harness/issues/932
from Df.Harness.Tdd.OutcomeParser import OutcomeParser
from Df.Harness.lib.worktree import dfh_attach_land_telemetry, dfh_fail_land
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
class WorktreeLander:
	# @used-by :func:`agent_tools.worktree_land_flow.execute_optimistic_worktree_land()`
	# @used-by tests/61–80/63.py::T63::t18
	def __init__(self, main_repo: Path, wt_path: Path, branch: str, cfg: dict, *, max_optimistic_retries: int=2) -> None:
		self.__main_repo = main_repo
		self.__wt_path = wt_path
		self.__branch = branch
		self.__cfg = cfg
		self.__retries = max(0, int(max_optimistic_retries))
	# @used-by :meth:`WorktreeLander.__phase2_commit()`
	# @used-by :meth:`WorktreeLander.__run_optimistic_loop()`
	def __branch_sha(self) -> str:
		return RepoGate(self.__main_repo).git('rev-parse', self.__cfg['target_branch']).decode('utf-8', errors='replace').strip()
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
	# @used-by :meth:`WorktreeLander.__run_optimistic_loop()`
	def __fifo_fallback(self, *, prior_test_runs: int, plan: dict | None=None) -> dict:
		cfg = self.__cfg
		lease_mgr = LandingLease(self.__main_repo, owner=cfg['owner'], leases_dir=cfg['leases_dir'])
		lease = lease_mgr.acquire(wait=True, timeout=cfg['wait_timeout'])
		if not lease['acquired']:
			r = self.__annotate(dfh_fail_land(self.__main_repo, self.__wt_path, self.__branch, 'lease_timeout', 'Timed out waiting for FIFO landing lease', test_runs=prior_test_runs, plan=plan), land_mode='fifo_fallback', optimistic_retries=self.__retries, total_test_runs=prior_test_runs)
		else:
			try:
				raw = self.__land_under_lease(check_dirty_worktree=False)
			finally:
				LandingLease(self.__main_repo, owner=lease['owner'], leases_dir=cfg['leases_dir']).release()
			if 'dirty_main' == raw.get('stage') and None is not plan:
				dfh_attach_land_telemetry(raw, plan)
			r = self.__annotate(raw, land_mode='fifo_fallback', optimistic_retries=self.__retries, total_test_runs=prior_test_runs + int(raw.get('test_runs') or 0))
		return r
	# @used-by :meth:`WorktreeLander.__fifo_fallback()`
	def __land_under_lease(self, *, check_dirty_worktree: bool=True) -> dict:
		cfg = self.__cfg
		if check_dirty_worktree and RepoGate(self.__wt_path).git('status', '--porcelain').strip():
			r = dfh_fail_land(self.__main_repo, self.__wt_path, self.__branch, 'dirty_worktree', 'Worktree has uncommitted changes')
		elif DirtyMainChecker(self.__main_repo, self.__branch).find_blocking():
			r = dfh_fail_land(self.__main_repo, self.__wt_path, self.__branch, 'dirty_main', 'Main checkout has uncommitted changes')
		else:
			# 2026-12-26 "Dismantle retired selective test caches and test-timings persistence": https://github.com/dmitry-ai/harness/issues/955
			err, test_runs, test_res, plan = WorktreeRebaseVerifier(self.__main_repo, self.__wt_path, self.__branch, cfg['target_branch'], run_tests=cfg['run_tests'], workers=cfg['workers'], no_tests_reason=cfg['no_tests_reason'], git_exec_fn=cfg.get('git_exec_fn'), polyglot_test_fn=cfg.get('polyglot_test_fn'), suite_timeout=cfg.get('suite_timeout')).verify()
			eff_health = bool(plan['should_run_post_health']) if None is not plan else cfg['run_tests']
			r = err if None is not err else WorktreeMerger(self.__main_repo, self.__wt_path, self.__branch, cfg['target_branch'], run_tests=eff_health, push=cfg['push'], remove=cfg['remove'], test_runs=test_runs, test_res=test_res, post_merge_fn=cfg['post_merge_fn'], promote_snapshot=cfg['promote_snapshot'], snapshot_store=cfg['snapshot_store'], tag=cfg['tag'], plan=plan, git_exec_fn=cfg.get('git_exec_fn'), cleanup_fn=cfg.get('cleanup_fn'), health_fn=cfg.get('health_fn')).merge()
		return r
	# @used-by :meth:`WorktreeLander.__run_optimistic_loop()`
	def __phase2_commit(self, *, tested_sha: str, attempt: int, total_test_runs: int, test_res: dict | None, plan: dict | None=None) -> tuple[bool, dict | None]:
		cfg = self.__cfg
		lease = LandingLease(self.__main_repo, owner=cfg['owner'], leases_dir=cfg['leases_dir']).acquire(wait=True, timeout=cfg['wait_timeout'])
		if not lease['acquired']:
			r: tuple[bool, dict | None] = (False, self.__annotate(dfh_fail_land(self.__main_repo, self.__wt_path, self.__branch, 'lease_timeout', 'Timed out waiting for FIFO landing lease', test_runs=total_test_runs, test_result=test_res, plan=plan), land_mode='optimistic', optimistic_retries=attempt, total_test_runs=total_test_runs))
		else:
			try:
				if DirtyMainChecker(self.__main_repo, self.__branch).find_blocking():
					r = (False, self.__annotate(dfh_fail_land(self.__main_repo, self.__wt_path, self.__branch, 'dirty_main', 'Main checkout has uncommitted changes', test_runs=total_test_runs, test_result=test_res, plan=plan), land_mode='optimistic', optimistic_retries=attempt, total_test_runs=total_test_runs))
				elif self.__branch_sha() != tested_sha:
					r = (True, None)
				else:
					eff_health = bool(plan['should_run_post_health']) if None is not plan else cfg['run_tests']
					# 2026-12-26 "Dismantle retired selective test caches and test-timings persistence": https://github.com/dmitry-ai/harness/issues/955
					merged = WorktreeMerger(self.__main_repo, self.__wt_path, self.__branch, cfg['target_branch'], run_tests=eff_health, push=cfg['push'], remove=cfg['remove'], test_runs=total_test_runs, test_res=test_res, post_merge_fn=cfg['post_merge_fn'], promote_snapshot=cfg['promote_snapshot'], snapshot_store=cfg['snapshot_store'], tag=cfg['tag'], plan=plan, git_exec_fn=cfg.get('git_exec_fn'), cleanup_fn=cfg.get('cleanup_fn'), health_fn=cfg.get('health_fn')).merge()
					r = (False, self.__annotate(merged, land_mode='optimistic', optimistic_retries=attempt, total_test_runs=total_test_runs))
			finally:
				LandingLease(self.__main_repo, owner=lease['owner'], leases_dir=cfg['leases_dir']).release()
		return r
	# 2026-12-14 "Enforce TDD land parity and verified worktree_land receipts in WorktreeLander": https://github.com/dmitry-ai/harness/issues/741
	# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
	# @used-by :meth:`WorktreeLander.land()`
	# @used-by tests/61–80/63.py::T63::t18
	def __record_land_receipt(self, res: dict, *, started_ts: str | None=None) -> None:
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
			# 2026-12-23 "Implement tree-addressed Phase1VerificationCache preserving TDD-FULL-GATE receipts (WT-5)": https://github.com/dmitry-ai/harness/issues/841
			# 2026-12-23 "Implement AstDiffImpactSelector and LandSuiteRunner for selective worktree landings": https://github.com/dmitry-ai/harness/issues/865
			rec = ExecutionReceiptRepository.record(kind, self.__build_land_receipt_payload(res['test_result'] if verified else {}, int(res.get('test_runs') or 0), started_ts), target_path=target_p, from_runner=True)
			LandedRepoResolutionSpecification.mirror_landing(tdir or ExecutionReceiptRepository.resolve_turns_dir(self.__main_repo), rec)
	# @used-by :meth:`WorktreeLander.land()`
	def __run_optimistic_loop(self) -> dict:
		total_runs, r, last_plan = (0, None, None)
		cfg = self.__cfg
		for attempt in range(self.__retries):
			tested_sha = self.__branch_sha()
			# 2026-12-26 "Dismantle retired selective test caches and test-timings persistence": https://github.com/dmitry-ai/harness/issues/955
			err, runs, test_res, plan = WorktreeRebaseVerifier(self.__main_repo, self.__wt_path, self.__branch, cfg['target_branch'], run_tests=cfg['run_tests'], workers=cfg['workers'], no_tests_reason=cfg['no_tests_reason'], git_exec_fn=cfg.get('git_exec_fn'), polyglot_test_fn=cfg.get('polyglot_test_fn'), suite_timeout=cfg.get('suite_timeout')).verify()
			last_plan = plan
			total_runs += runs
			if None is not err:
				r = self.__annotate(err, land_mode='optimistic', optimistic_retries=attempt, total_test_runs=total_runs)
				break
			collided, outcome = self.__phase2_commit(tested_sha=tested_sha, attempt=attempt, total_test_runs=total_runs, test_res=test_res, plan=plan)
			if not collided:
				r = outcome
				break
		return r if None is not r else self.__fifo_fallback(prior_test_runs=total_runs, plan=last_plan)
	# @used-by :func:`agent_tools.worktree_land_flow.execute_optimistic_worktree_land()`
	def land(self) -> dict:
		# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
		started_ts = datetime.now(timezone.utc).isoformat()
		if RepoGate(self.__wt_path).git('status', '--porcelain').strip():
			r = self.__annotate(dfh_fail_land(self.__main_repo, self.__wt_path, self.__branch, 'dirty_worktree', 'Worktree has uncommitted changes'), land_mode='optimistic', optimistic_retries=0, total_test_runs=0)
		else:
			# 2026-12-14 "Enforce TDD land parity and verified worktree_land receipts in WorktreeLander": https://github.com/dmitry-ai/harness/issues/741
			parity = Enforcement.verify_worktree_land_parity(self.__main_repo, self.__wt_path, target_branch=self.__cfg['target_branch'])
			if not parity['verified']:
				r = self.__annotate(dfh_fail_land(self.__main_repo, self.__wt_path, self.__branch, 'tdd_parity', '; '.join(parity['violations'][:3])), land_mode='optimistic', optimistic_retries=0, total_test_runs=0)
			else:
				# 2026-12-23 "Enforce land timeout escalation and isolated attempt telemetry": https://github.com/dmitry-ai/harness/issues/866
				# 2026-12-26 "Dismantle retired selective test caches and test-timings persistence": https://github.com/dmitry-ai/harness/issues/955
				r = LandTimeoutEscalationSpecification.run_guarded(self.__main_repo, self.__wt_path, self.__branch, target_branch=self.__cfg['target_branch'], workers=self.__cfg['workers'], run_fn=self.__run_optimistic_loop, ledger_path=self.__cfg.get('land_attempts_path'), turn_key=self.__cfg.get('turn_key'))
		# 2026-12-07 "Add PytestReceiptPlugin, TDD/worktree receipts, and migrate remaining consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
		# 2026-12-14 "Enforce TDD land parity and verified worktree_land receipts in WorktreeLander": https://github.com/dmitry-ai/harness/issues/741
		self.__record_land_receipt(r, started_ts=started_ts)
		return r
	# 2026-12-23 "Implement AstDiffImpactSelector and LandSuiteRunner for selective worktree landings": https://github.com/dmitry-ai/harness/issues/865
	# @used-by :meth:`WorktreeLander.__fifo_fallback()`
	# @used-by :meth:`WorktreeLander.__phase2_commit()`
	# @used-by :meth:`WorktreeLander.__run_optimistic_loop()`
	# @used-by :meth:`WorktreeLander.land()`
	@staticmethod
	def __annotate(res: dict, *, land_mode: str, optimistic_retries: int, total_test_runs: int) -> dict:
		res['land_mode'] = land_mode
		res['optimistic_retries'] = optimistic_retries
		res['test_runs'] = total_test_runs
		tr = res.get('test_result')
		if isinstance(tr, dict) and tr.get('selection_mode'):
			res['selection_mode'] = tr['selection_mode']
		return res
