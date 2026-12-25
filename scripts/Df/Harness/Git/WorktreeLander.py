# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
from datetime import datetime, timezone
from pathlib import Path
from Df.Harness.Git.DirtyMainChecker import DirtyMainChecker
# 2026-12-23 "Implement AstDiffImpactSelector and LandSuiteRunner for selective worktree landings": https://github.com/dmitry-ai/harness/issues/865
from Df.Harness.Git.LandSuiteRunner import LandSuiteRunner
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
	# @used-by :meth:`test_df_harness_s11_wave2c_git.DfHarnessS11Wave2CGitTests.test_worktree_flow_guard_and_land()`
	# @used-by :meth:`test_df_harness_s11_wave2c_git.DfHarnessS11Wave2CGitTests.test_worktree_helper_branches_lease_and_fifo()`
	# @used-by :meth:`test_phase1_verification_cache.Phase1VerificationCacheTests.test_01_single_lander_phase2_retry_hits_cache_and_records_receipt()`
	# @used-by :meth:`test_suite_timeout_and_impact_guard.SuiteTimeoutAndImpactGuardTests.test_03_worktree_land_cli_defaults_record_impact_false_and_routes_suite_timeout()`
	# @used-by :meth:`test_tdd_worktree_land_green.TddWorktreeLandGreenTests.test_targeted_bootstrap_fail_closed_and_proof_roundtrip()`
	# @used-by :meth:`test_tdd_worktree_land_parity.TddWorktreeLandParityTests.test_01_worktree_land_blocks_on_target_worktree_tdd_red_violation()`
	# @used-by :meth:`test_tdd_worktree_land_parity.TddWorktreeLandParityTests.test_02_sibling_violation_and_non_agent_cli_do_not_block_and_receipt_recorded()`
	# @used-by :meth:`test_tdd_worktree_land_parity.TddWorktreeLandParityTests.test_03_no_tests_override_on_executable_diff_does_not_forge_worktree_land_receipt()`
	# @used-by :meth:`test_tdd_worktree_land_parity.TddWorktreeLandParityTests.test_04_merge_base_ignores_newer_main_commits_and_sibling_prefix_does_not_collide()`
	# @used-by :meth:`test_tdd_worktree_land_parity.TddWorktreeLandParityTests.test_05_opencode_mixed_case_session_id_and_none_test_result_guard()`
	# @used-by :meth:`test_w3_selective_land_runner.W3SelectiveLandRunnerTests.test_05_worktree_lander_and_batch_lander_dual_channel_proof_and_selective_counter()`
	# @used-by :meth:`test_w4_land_timeout_escalation.W4LandTimeoutEscalationTests.test_04_worktree_lander_and_batch_lander_record_attempts_and_block_on_escalation()`
	def __init__(self, main_repo: Path, wt_path: Path, branch: str, cfg: dict, *, max_optimistic_retries: int=2) -> None:
		self.__main_repo = main_repo
		self.__wt_path = wt_path
		self.__branch = branch
		self.__cfg = cfg
		self.__retries = max(0, int(max_optimistic_retries))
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
		if isinstance(tr, dict):
			if tr.get('selection_mode'):
				res['selection_mode'] = tr['selection_mode']
			if tr.get('impact_proof_sha256'):
				res['impact_proof_sha256'] = tr['impact_proof_sha256']
		return res
	# @used-by :meth:`WorktreeLander.__phase2_commit()`
	# @used-by :meth:`WorktreeLander.__run_optimistic_loop()`
	def __branch_sha(self) -> str:
		return RepoGate(self.__main_repo).git('rev-parse', self.__cfg['target_branch']).decode('utf-8', errors='replace').strip()
	# 2026-12-23 "Implement AstDiffImpactSelector and LandSuiteRunner for selective worktree landings": https://github.com/dmitry-ai/harness/issues/865
	# @used-by :meth:`WorktreeLander.__record_land_receipt()`
	def __build_land_receipt_payload(self, tr: dict, test_runs: int, started_ts: str | None) -> dict:
		payload: dict = {'main_repo': str(self.__main_repo), 'worktree_path': str(self.__wt_path), 'branch': self.__branch, 'ok': True, 'phase1_cached': bool(tr.get('phase1_cached')), 'test_runs': test_runs, 'exit_code': 0}
		if started_ts:
			payload['started_ts'] = started_ts
		for k in ('selection_mode', 'impact_proof_sha256'):
			if tr.get(k):
				payload[k] = tr[k]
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
			# 2026-12-23 "Implement AstDiffImpactSelector and LandSuiteRunner for selective worktree landings": https://github.com/dmitry-ai/harness/issues/865
			# 2026-12-24 "Fix full-anchor 900s timeout ceiling and cold-subprocess bottleneck in worktree-land": https://github.com/dmitry-ai/harness/issues/897
			err, test_runs, test_res, plan = WorktreeRebaseVerifier(self.__main_repo, self.__wt_path, self.__branch, cfg['target_branch'], run_tests=cfg['run_tests'], workers=cfg['workers'], no_tests_reason=cfg['no_tests_reason'], git_exec_fn=cfg.get('git_exec_fn'), polyglot_test_fn=cfg.get('polyglot_test_fn'), force_full_anchor=bool(cfg.get('force_full_anchor')), impact_index_path=cfg.get('impact_index_path'), record_impact=bool(cfg.get('record_impact', False)), suite_timeout=cfg.get('suite_timeout')).verify()
			eff_health = bool(plan['should_run_post_health']) if None is not plan else cfg['run_tests']
			r = err if None is not err else WorktreeMerger(self.__main_repo, self.__wt_path, self.__branch, cfg['target_branch'], run_tests=eff_health, push=cfg['push'], remove=cfg['remove'], test_runs=test_runs, test_res=test_res, post_merge_fn=cfg['post_merge_fn'], promote_snapshot=cfg['promote_snapshot'], snapshot_store=cfg['snapshot_store'], tag=cfg['tag'], plan=plan, git_exec_fn=cfg.get('git_exec_fn'), cleanup_fn=cfg.get('cleanup_fn'), health_fn=cfg.get('health_fn')).merge()
			LandSuiteRunner.finalize_landed_impact_index(self.__main_repo, r, impact_index_path=cfg.get('impact_index_path'))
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
					merged = WorktreeMerger(self.__main_repo, self.__wt_path, self.__branch, cfg['target_branch'], run_tests=eff_health, push=cfg['push'], remove=cfg['remove'], test_runs=total_test_runs, test_res=test_res, post_merge_fn=cfg['post_merge_fn'], promote_snapshot=cfg['promote_snapshot'], snapshot_store=cfg['snapshot_store'], tag=cfg['tag'], plan=plan, git_exec_fn=cfg.get('git_exec_fn'), cleanup_fn=cfg.get('cleanup_fn'), health_fn=cfg.get('health_fn')).merge()
					LandSuiteRunner.finalize_landed_impact_index(self.__main_repo, merged, impact_index_path=cfg.get('impact_index_path'))
					r = (False, self.__annotate(merged, land_mode='optimistic', optimistic_retries=attempt, total_test_runs=total_test_runs))
			finally:
				LandingLease(self.__main_repo, owner=lease['owner'], leases_dir=cfg['leases_dir']).release()
		return r
	# 2026-12-14 "Enforce TDD land parity and verified worktree_land receipts in WorktreeLander": https://github.com/dmitry-ai/harness/issues/741
	# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
	# @used-by :meth:`WorktreeLander.land()`
	# @used-by :meth:`test_tdd_worktree_land_green.TddWorktreeLandGreenTests.test_targeted_bootstrap_fail_closed_and_proof_roundtrip()`
	# @used-by :meth:`test_tdd_worktree_land_parity.TddWorktreeLandParityTests.test_05_opencode_mixed_case_session_id_and_none_test_result_guard()`
	def __record_land_receipt(self, res: dict, *, started_ts: str | None=None) -> None:
		# 2026-12-25 "Add targeted_bootstrap landing mode for sub-100ms suite migration": https://github.com/dmitry-ai/harness/issues/932
		if OutcomeParser.is_verified_land_result(res):
			target_p = self.__wt_path if None is not ExecutionReceiptRepository.resolve_turns_dir(self.__wt_path) else self.__main_repo
			# 2026-12-23 "Implement tree-addressed Phase1VerificationCache preserving TDD-FULL-GATE receipts (WT-5)": https://github.com/dmitry-ai/harness/issues/841
			# 2026-12-23 "Implement AstDiffImpactSelector and LandSuiteRunner for selective worktree landings": https://github.com/dmitry-ai/harness/issues/865
			ExecutionReceiptRepository.record('worktree_land', self.__build_land_receipt_payload(res['test_result'], int(res.get('test_runs') or 0), started_ts), target_path=target_p, from_runner=True)
	# @used-by :meth:`WorktreeLander.land()`
	def __run_optimistic_loop(self) -> dict:
		total_runs, r, last_plan = (0, None, None)
		cfg = self.__cfg
		for attempt in range(self.__retries):
			tested_sha = self.__branch_sha()
			# 2026-12-23 "Implement AstDiffImpactSelector and LandSuiteRunner for selective worktree landings": https://github.com/dmitry-ai/harness/issues/865
			# 2026-12-24 "Fix full-anchor 900s timeout ceiling and cold-subprocess bottleneck in worktree-land": https://github.com/dmitry-ai/harness/issues/897
			err, runs, test_res, plan = WorktreeRebaseVerifier(self.__main_repo, self.__wt_path, self.__branch, cfg['target_branch'], run_tests=cfg['run_tests'], workers=cfg['workers'], no_tests_reason=cfg['no_tests_reason'], git_exec_fn=cfg.get('git_exec_fn'), polyglot_test_fn=cfg.get('polyglot_test_fn'), force_full_anchor=bool(cfg.get('force_full_anchor')), impact_index_path=cfg.get('impact_index_path'), record_impact=bool(cfg.get('record_impact', False)), suite_timeout=cfg.get('suite_timeout')).verify()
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
	# @used-by :meth:`test_df_harness_s11_wave2c_git.DfHarnessS11Wave2CGitTests.test_worktree_flow_guard_and_land()`
	# @used-by :meth:`test_df_harness_s11_wave2c_git.DfHarnessS11Wave2CGitTests.test_worktree_helper_branches_lease_and_fifo()`
	# @used-by :meth:`test_phase1_verification_cache.Phase1VerificationCacheTests.test_01_single_lander_phase2_retry_hits_cache_and_records_receipt()`
	# @used-by :meth:`test_suite_timeout_and_impact_guard.SuiteTimeoutAndImpactGuardTests.test_03_worktree_land_cli_defaults_record_impact_false_and_routes_suite_timeout()`
	# @used-by :meth:`test_tdd_worktree_land_parity.TddWorktreeLandParityTests.test_01_worktree_land_blocks_on_target_worktree_tdd_red_violation()`
	# @used-by :meth:`test_tdd_worktree_land_parity.TddWorktreeLandParityTests.test_02_sibling_violation_and_non_agent_cli_do_not_block_and_receipt_recorded()`
	# @used-by :meth:`test_tdd_worktree_land_parity.TddWorktreeLandParityTests.test_03_no_tests_override_on_executable_diff_does_not_forge_worktree_land_receipt()`
	# @used-by :meth:`test_tdd_worktree_land_parity.TddWorktreeLandParityTests.test_04_merge_base_ignores_newer_main_commits_and_sibling_prefix_does_not_collide()`
	# @used-by :meth:`test_w3_selective_land_runner.W3SelectiveLandRunnerTests.test_05_worktree_lander_and_batch_lander_dual_channel_proof_and_selective_counter()`
	# @used-by :meth:`test_w4_land_timeout_escalation.W4LandTimeoutEscalationTests.test_04_worktree_lander_and_batch_lander_record_attempts_and_block_on_escalation()`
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
				r = LandTimeoutEscalationSpecification.run_guarded(self.__main_repo, self.__wt_path, self.__branch, target_branch=self.__cfg['target_branch'], workers=self.__cfg['workers'], run_fn=self.__run_optimistic_loop, ledger_path=self.__cfg.get('land_attempts_path'), turn_key=self.__cfg.get('turn_key'), impact_index_path=self.__cfg.get('impact_index_path'))
		# 2026-12-07 "Add PytestReceiptPlugin, TDD/worktree receipts, and migrate remaining consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
		# 2026-12-14 "Enforce TDD land parity and verified worktree_land receipts in WorktreeLander": https://github.com/dmitry-ai/harness/issues/741
		self.__record_land_receipt(r, started_ts=started_ts)
		return r
