# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Callable
from Df.Harness.Gate.FailfastGate import FailfastGate
from Df.Harness.Tdd.CodeClassifier import CodeClassifier
from Df.Harness.Tdd.CommandInspector import CommandInspector
from Df.Harness.Tdd.Exemption import Exemption
from Df.Harness.Tdd.WorktreeScope import WorktreeScope
from agent_tools.shell_audit import _split_shell_segments, normalize_host_path
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
# @used-by :mod:`agent_tools.tdd.evaluator`
class Evaluator:
	# 2026-12-24 "Memoize WorktreeScope extraction and scope caches in PreToolUse TDD path": https://github.com/dmitry-ai/harness/issues/877
	__TERMINAL_STATES = frozenset({'LANDED', 'RETIRED'})
	# 2026-12-24 "Memoize WorktreeScope extraction and scope caches in PreToolUse TDD path": https://github.com/dmitry-ai/harness/issues/877
	# @used-by :func:`agent_tools.tdd.evaluator.evaluate_tdd_events()`
	# @used-by :func:`test_tdd_same_step_and_retired_worktree._scan_both_paths()`
	# @used-by :meth:`Df.Harness.Tdd.Enforcement.Enforcement.__load_pre_tool_tdd_state()`
	# @used-by :meth:`Df.Harness.Tdd.TddCheckpointProjection.TddCheckpointProjection.__evaluate_events()`
	# @used-by :meth:`Df.Harness.Tdd.WorktreeLandParityChecker.WorktreeLandParityChecker.verify()`
	# @used-by :meth:`test_code_fanout_gates.CodeFanoutGatesTests.test_antigravity_ps_deleted_worktree_commit_rebase_and_land_green()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tail_cov.DfHarnessS11Wave2bTailCovTests.test_tdd_enforcement_evaluator_events_and_worktree()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tdd.DfHarnessS11Wave2bTddTests.test_tdd_enforcement_evaluator_events_and_guards()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tdd_cov2.DfHarnessS11Wave2bTddCov2Tests.test_evaluator_and_events_extractor_with_bg_tasks()`
	# @used-by :meth:`test_opencode_pretool_latency_and_cache.OpenCodePreToolLatencyAndCacheTests.test_01_scoped_snapshot_opens_sqlite_once_across_issue_first_and_tdd()`
	# @used-by :meth:`test_opencode_turn_scanner_and_runner_env.OpenCodeTurnScannerAndRunnerEnvTests.test_01_turn_scanner_propagates_part_ordinal_as_sub_step_for_same_message_tdd_ordering()`
	# @used-by :meth:`test_opencode_turn_scanner_and_runner_env.OpenCodeTurnScannerAndRunnerEnvTests.test_02_pretool_fast_sqlite_scanner_avoids_turn_scanner_and_preserves_sub_step_and_subagent_isolation()`
	# @used-by :meth:`test_pretool_incremental_projection.PreToolIncrementalProjectionTests.test_01_worktree_scope_prefilter_lru_cache_scoped_split_and_landed_state()`
	# @used-by :meth:`test_pretool_incremental_projection.PreToolIncrementalProjectionTests.test_02_tdd_checkpoint_delta_bg_task_safety_and_truncation_invalidation()`
	# @used-by :meth:`test_pretool_incremental_projection.PreToolIncrementalProjectionTests.test_07_tdd_partial_commit_preserves_write_classification_and_tail_receipts()`
	# @used-by :meth:`test_tdd_commit_reset_and_rebase.TddCommitResetAndRebaseTests.test_git_rebase_conflict_allows_resolution_and_enforces_full_green()`
	# @used-by :meth:`test_tdd_commit_reset_and_rebase.TddCommitResetAndRebaseTests.test_git_rebase_conflict_before_any_write_and_with_ps_var_in_pretool_enforcement()`
	# @used-by :meth:`test_tdd_commit_reset_and_rebase.TddCommitResetAndRebaseTests.test_variable_wt_commit_resets_scope_and_blocks_untested_second_commit()`
	# @used-by :meth:`test_tdd_compound_rebase_conflict.TddCompoundRebaseConflictTests.test_02_evaluator_enters_rebase_conflict_on_compound_ps_rebase_exit_zero_and_clears_on_continue()`
	# @used-by :meth:`test_tdd_compound_rebase_conflict.TddCompoundRebaseConflictTests.test_03_compound_abort_clears_or_prevents_rebase_conflict_and_preserves_red_gate()`
	# @used-by :meth:`test_tdd_compound_rebase_conflict.TddCompoundRebaseConflictTests.test_04_readonly_rebase_inspection_and_unresolved_continue_keep_rebase_conflict()`
	# @used-by :meth:`test_tdd_count_repo_test_files_cache.TddCountRepoTestFilesCacheTests.test_03_evaluator_evaluate_activates_scoped_scope_cache_across_test_commands()`
	# @used-by :meth:`test_tdd_php_runner.TddPhpRunnerTests.test_evaluator_full_green_after_php_vendor_bin_phpunit()`
	# @used-by :meth:`test_tdd_same_step_ordering.TddSameStepOrderingTests.test_01_same_step_parallel_test_edit_and_run_command_rejected_while_next_step_verifies_red()`
	# @used-by :meth:`test_tdd_same_step_ordering.TddSameStepOrderingTests.test_02_turn_scanner_child_trace_and_subagent_same_step_race_rejection_parity()`
	# @used-by :meth:`test_tdd_same_step_ordering.TddSameStepOrderingTests.test_03_evaluator_keeps_primary_sub_seq_zero_distinct_from_subagent_one()`
	# @used-by :meth:`test_tdd_same_step_ordering.TddSameStepOrderingTests.test_04_subagent_distinct_rows_and_merged_receipt_ordering()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_02_receipt_adapter_preserves_subsecond_step_boundary_and_blocks_same_step_race()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_06_f2_f3_f4_wrapper_opencode_subagent_race_and_same_second_tie_break()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_07_r2_opencode_pretool_start_ts_subagent_multirow_and_dirty_tail()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_08_r2_same_second_attribute_matching_without_blind_bijection()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_09_r3_opencode_creation_ts_consumed_cmds_worktree_land_anchor_and_scoring()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_11_r4_generic_rows_full_suite_targets_and_multi_receipt_land_dirty_tail()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_12_r4_subagent_anchor_step_and_events_extractor_skips_generic_timestamps()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_13_r5_pretool_subagent_spawn_run_tests_argv_and_custom_wrapper_penalty()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_14_r6_local_subagent_actor_nontest_guard_and_watchdog_single_file_promotion()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_15_r7_dir_argv_opencode_primary_subagent_and_custom_wrapper_compat()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_16_r8_command_parser_wrappers_and_receipt_enrichment()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_17_r8_subagent_steps_opencode_isolation_and_child_trace_generic_skip()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_18_r9_standard_runners_compound_wrapper_and_classify_invocation()`
	# @used-by :meth:`test_tdd_worktree_cmd_scope.TddWorktreeCmdScopeTests.test_deleted_worktree_set_location_red_run_remains_verified()`
	# @used-by :meth:`test_tdd_worktree_land_green.TddWorktreeLandGreenTests.test_evaluator_worktree_land_green_and_compound_soundness()`
	# @used-by :meth:`test_tdd_worktree_land_green.TddWorktreeLandGreenTests.test_targeted_bootstrap_zero_test_receipt_and_merger_health_skip()`
	# @used-by :meth:`test_tdd_write_classification_and_retired_worktree.TddWriteClassificationAndRetiredWorktreeTests.test_02_post_green_comment_edit_and_new_test_file_survive_retroactive_used_by_commit()`
	# @used-by :meth:`test_tdd_write_classification_and_retired_worktree.TddWriteClassificationAndRetiredWorktreeTests.test_03_worktree_cleanup_retires_unmerged_scope_while_merged_land_does_not_retire()`
	# @used-by :meth:`test_tdd_write_classification_and_retired_worktree.TddWriteClassificationAndRetiredWorktreeTests.test_05_live_worktree_land_suppresses_cleanup_receipt_and_retire_resets_scope_and_main_repo()`
	# @used-by :meth:`test_tdd_write_classification_and_retired_worktree.TddWriteClassificationAndRetiredWorktreeTests.test_06_causal_window_1s_ties_denied_write_barriers_and_heuristic_override()`
	# @used-by :meth:`test_tdd_write_classification_and_retired_worktree.TddWriteClassificationAndRetiredWorktreeTests.test_07_opencode_write_only_cleanup_anchor_mixed_case_subagent_and_skip_lookup()`
	# @used-by :meth:`test_tdd_write_classification_and_retired_worktree.TddWriteClassificationAndRetiredWorktreeTests.test_09_r2_f1_f2_f3_denied_steal_cleanup_future_and_handoff_turns_dir()`
	# @used-by :meth:`test_tdd_write_classification_and_retired_worktree.TddWriteClassificationAndRetiredWorktreeTests.test_10_r3_f1_f2_opencode_failed_cleanup_exit_and_unmapped_future_denied()`
	# @used-by :meth:`test_tdd_write_classification_and_retired_worktree.TddWriteClassificationAndRetiredWorktreeTests.test_11_r5_f1_f2_long_earlier_denied_step_and_write_only_cleanup_fallback()`
	def __init__(self, events: list[dict], *, require_final_full_green: bool=True, project_root: Path | None=None, is_exempt_fn: Callable | None=None, initial_state: dict | None=None) -> None:
		self.__events, self.__require_final_full_green = (events, require_final_full_green)
		self.__project_root, self.__is_exempt_fn = (project_root, is_exempt_fn if None is not is_exempt_fn else Exemption.is_write_event_exempt)
		self.__initial_state = initial_state
	# @used-by :func:`agent_tools.tdd.evaluator.evaluate_tdd_events()`
	# @used-by :func:`test_tdd_same_step_and_retired_worktree._scan_both_paths()`
	# @used-by :meth:`Df.Harness.Tdd.Enforcement.Enforcement.__load_pre_tool_tdd_state()`
	# @used-by :meth:`Df.Harness.Tdd.WorktreeLandParityChecker.WorktreeLandParityChecker.verify()`
	# @used-by :meth:`test_code_fanout_gates.CodeFanoutGatesTests.test_antigravity_ps_deleted_worktree_commit_rebase_and_land_green()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tail_cov.DfHarnessS11Wave2bTailCovTests.test_tdd_enforcement_evaluator_events_and_worktree()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tdd.DfHarnessS11Wave2bTddTests.test_tdd_enforcement_evaluator_events_and_guards()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tdd_cov2.DfHarnessS11Wave2bTddCov2Tests.test_evaluator_and_events_extractor_with_bg_tasks()`
	# @used-by :meth:`test_opencode_pretool_latency_and_cache.OpenCodePreToolLatencyAndCacheTests.test_01_scoped_snapshot_opens_sqlite_once_across_issue_first_and_tdd()`
	# @used-by :meth:`test_opencode_turn_scanner_and_runner_env.OpenCodeTurnScannerAndRunnerEnvTests.test_01_turn_scanner_propagates_part_ordinal_as_sub_step_for_same_message_tdd_ordering()`
	# @used-by :meth:`test_opencode_turn_scanner_and_runner_env.OpenCodeTurnScannerAndRunnerEnvTests.test_02_pretool_fast_sqlite_scanner_avoids_turn_scanner_and_preserves_sub_step_and_subagent_isolation()`
	# @used-by :meth:`test_pretool_incremental_projection.PreToolIncrementalProjectionTests.test_01_worktree_scope_prefilter_lru_cache_scoped_split_and_landed_state()`
	# @used-by :meth:`test_pretool_incremental_projection.PreToolIncrementalProjectionTests.test_02_tdd_checkpoint_delta_bg_task_safety_and_truncation_invalidation()`
	# @used-by :meth:`test_pretool_incremental_projection.PreToolIncrementalProjectionTests.test_07_tdd_partial_commit_preserves_write_classification_and_tail_receipts()`
	# @used-by :meth:`test_tdd_commit_reset_and_rebase.TddCommitResetAndRebaseTests.test_git_rebase_conflict_allows_resolution_and_enforces_full_green()`
	# @used-by :meth:`test_tdd_commit_reset_and_rebase.TddCommitResetAndRebaseTests.test_git_rebase_conflict_before_any_write_and_with_ps_var_in_pretool_enforcement()`
	# @used-by :meth:`test_tdd_commit_reset_and_rebase.TddCommitResetAndRebaseTests.test_variable_wt_commit_resets_scope_and_blocks_untested_second_commit()`
	# @used-by :meth:`test_tdd_compound_rebase_conflict.TddCompoundRebaseConflictTests.test_02_evaluator_enters_rebase_conflict_on_compound_ps_rebase_exit_zero_and_clears_on_continue()`
	# @used-by :meth:`test_tdd_compound_rebase_conflict.TddCompoundRebaseConflictTests.test_03_compound_abort_clears_or_prevents_rebase_conflict_and_preserves_red_gate()`
	# @used-by :meth:`test_tdd_compound_rebase_conflict.TddCompoundRebaseConflictTests.test_04_readonly_rebase_inspection_and_unresolved_continue_keep_rebase_conflict()`
	# @used-by :meth:`test_tdd_count_repo_test_files_cache.TddCountRepoTestFilesCacheTests.test_03_evaluator_evaluate_activates_scoped_scope_cache_across_test_commands()`
	# @used-by :meth:`test_tdd_php_runner.TddPhpRunnerTests.test_evaluator_full_green_after_php_vendor_bin_phpunit()`
	# @used-by :meth:`test_tdd_same_step_ordering.TddSameStepOrderingTests.test_01_same_step_parallel_test_edit_and_run_command_rejected_while_next_step_verifies_red()`
	# @used-by :meth:`test_tdd_same_step_ordering.TddSameStepOrderingTests.test_02_turn_scanner_child_trace_and_subagent_same_step_race_rejection_parity()`
	# @used-by :meth:`test_tdd_same_step_ordering.TddSameStepOrderingTests.test_03_evaluator_keeps_primary_sub_seq_zero_distinct_from_subagent_one()`
	# @used-by :meth:`test_tdd_same_step_ordering.TddSameStepOrderingTests.test_04_subagent_distinct_rows_and_merged_receipt_ordering()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_02_receipt_adapter_preserves_subsecond_step_boundary_and_blocks_same_step_race()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_06_f2_f3_f4_wrapper_opencode_subagent_race_and_same_second_tie_break()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_07_r2_opencode_pretool_start_ts_subagent_multirow_and_dirty_tail()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_08_r2_same_second_attribute_matching_without_blind_bijection()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_09_r3_opencode_creation_ts_consumed_cmds_worktree_land_anchor_and_scoring()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_11_r4_generic_rows_full_suite_targets_and_multi_receipt_land_dirty_tail()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_12_r4_subagent_anchor_step_and_events_extractor_skips_generic_timestamps()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_13_r5_pretool_subagent_spawn_run_tests_argv_and_custom_wrapper_penalty()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_14_r6_local_subagent_actor_nontest_guard_and_watchdog_single_file_promotion()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_15_r7_dir_argv_opencode_primary_subagent_and_custom_wrapper_compat()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_16_r8_command_parser_wrappers_and_receipt_enrichment()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_17_r8_subagent_steps_opencode_isolation_and_child_trace_generic_skip()`
	# @used-by :meth:`test_tdd_watchdog_receipt_and_wt_scope.TddWatchdogReceiptAndWtScopeTests.test_18_r9_standard_runners_compound_wrapper_and_classify_invocation()`
	# @used-by :meth:`test_tdd_worktree_cmd_scope.TddWorktreeCmdScopeTests.test_deleted_worktree_set_location_red_run_remains_verified()`
	# @used-by :meth:`test_tdd_worktree_land_green.TddWorktreeLandGreenTests.test_evaluator_worktree_land_green_and_compound_soundness()`
	# @used-by :meth:`test_tdd_worktree_land_green.TddWorktreeLandGreenTests.test_targeted_bootstrap_zero_test_receipt_and_merger_health_skip()`
	# @used-by :meth:`test_tdd_write_classification_and_retired_worktree.TddWriteClassificationAndRetiredWorktreeTests.test_02_post_green_comment_edit_and_new_test_file_survive_retroactive_used_by_commit()`
	# @used-by :meth:`test_tdd_write_classification_and_retired_worktree.TddWriteClassificationAndRetiredWorktreeTests.test_03_worktree_cleanup_retires_unmerged_scope_while_merged_land_does_not_retire()`
	# @used-by :meth:`test_tdd_write_classification_and_retired_worktree.TddWriteClassificationAndRetiredWorktreeTests.test_05_live_worktree_land_suppresses_cleanup_receipt_and_retire_resets_scope_and_main_repo()`
	# @used-by :meth:`test_tdd_write_classification_and_retired_worktree.TddWriteClassificationAndRetiredWorktreeTests.test_06_causal_window_1s_ties_denied_write_barriers_and_heuristic_override()`
	# @used-by :meth:`test_tdd_write_classification_and_retired_worktree.TddWriteClassificationAndRetiredWorktreeTests.test_07_opencode_write_only_cleanup_anchor_mixed_case_subagent_and_skip_lookup()`
	# @used-by :meth:`test_tdd_write_classification_and_retired_worktree.TddWriteClassificationAndRetiredWorktreeTests.test_09_r2_f1_f2_f3_denied_steal_cleanup_future_and_handoff_turns_dir()`
	# @used-by :meth:`test_tdd_write_classification_and_retired_worktree.TddWriteClassificationAndRetiredWorktreeTests.test_10_r3_f1_f2_opencode_failed_cleanup_exit_and_unmapped_future_denied()`
	# @used-by :meth:`test_tdd_write_classification_and_retired_worktree.TddWriteClassificationAndRetiredWorktreeTests.test_11_r5_f1_f2_long_earlier_denied_step_and_write_only_cleanup_fallback()`
	def evaluate(self) -> dict:
		return self.evaluate_with_state()[0]
	# 2026-12-24 "Memoize WorktreeScope extraction and scope caches in PreToolUse TDD path": https://github.com/dmitry-ai/harness/issues/877
	# @used-by :meth:`Df.Harness.Tdd.TddCheckpointProjection.TddCheckpointProjection.__evaluate_events()`
	# @used-by :meth:`Evaluator.evaluate()`
	def evaluate_with_state(self) -> tuple[dict, dict]:
		scopes, orders, violations, failfast_warnings = self.__init_eval_state()
		exempt_cache: dict[tuple[str, str], bool] = {}
		# 2026-12-23 "Memoize CodeClassifier test count and scan test directories first": https://github.com/dmitry-ai/harness/issues/852
		with CodeClassifier.scoped_scope_cache(), WorktreeScope.scoped_split_cache():
			for order, _, ev in Evaluator.__order_tdd_events(self.__events):
				kind, step = (ev.get('kind'), order[0])
				if 'file_write' == kind:
					self.__apply_file_write_event(ev, step, order, scopes, orders, violations, exempt_cache)
				elif 'command' == kind:
					Evaluator.__apply_command_event(ev, step, order, scopes, orders, failfast_warnings)
				# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
				elif 'worktree_cleanup' == kind:
					Evaluator.__retire_worktree_scope(ev, scopes, orders, violations)
			if self.__require_final_full_green:
				violations.extend(self.__collect_final_green_violations(scopes, orders, exempt_cache))
		res = {'scopes': scopes, 'verified': not violations, 'violations': violations, **({'failfast_warnings': failfast_warnings} if failfast_warnings else {})}
		return (res, {'failfast_warnings': failfast_warnings, 'orders': orders, 'scopes': scopes, 'violations': violations})
	# @used-by :meth:`Evaluator.evaluate_with_state()`
	def __apply_file_write_event(self, ev: dict, step: int, order: tuple[int, int, int], scopes: dict[str, dict], orders: dict[str, dict], violations: list[str], exempt_cache: dict[tuple[str, str], bool]) -> None:
		cls = ev.get('classification')
		fpath = str(ev.get('path') or '')
		scope_str = WorktreeScope.resolve_key(fpath, str(ev.get('scope') or ''))
		# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
		non_exec = ev.get('non_executable') if isinstance(ev.get('non_executable'), bool) else None
		if 'test' == cls and scope_str:
			self.__apply_test_file_event(fpath, scope_str, step, order, scopes, orders, exempt_cache, non_exec)
		elif 'production' == cls and scope_str:
			self.__apply_prod_file_event(fpath, scope_str, step, order, scopes, orders, violations, exempt_cache, non_exec)
	# 2026-11-28 "Reset TDD cycle on variable worktree commits and support rebase conflict state": https://github.com/dmitry-ai/harness/issues/441
	# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
	# @used-by :meth:`Evaluator.__apply_file_write_event()`
	def __apply_prod_file_event(self, fpath: str, scope_str: str, step: int, order: tuple[int, int, int], scopes: dict[str, dict], orders: dict[str, dict], violations: list[str], exempt_cache: dict[tuple[str, str], bool], non_exec: bool | None=None) -> None:
		existing = scopes.get(scope_str)
		if True is non_exec:
			Evaluator.__record_exempt_edit(scopes, orders, scope_str, fpath, step, 'production')
		elif None is not existing and existing['state'] in ('RED_VERIFIED', 'GREEN_IMPLEMENTING', 'REBASE_CONFLICT'):
			st, st_ord = (existing, orders[scope_str])
			if False is non_exec:
				st_ord['last_non_exempt_prod'] = order
			else:
				st_ord['unverified_prod_writes'].append((fpath, order))
			Evaluator.__apply_prod_write(st, st_ord, fpath, step, order, violations)
		elif None is non_exec and self.__is_exempt_cached(fpath, scope_str, exempt_cache):
			Evaluator.__record_exempt_edit(scopes, orders, scope_str, fpath, step, 'production')
		else:
			st, st_ord = Evaluator.__ensure_scope(scopes, orders, scope_str)
			st_ord['last_non_exempt_prod'] = order
			Evaluator.__apply_prod_write(st, st_ord, fpath, step, order, violations)
	# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
	# @used-by :meth:`Evaluator.__apply_file_write_event()`
	def __apply_test_file_event(self, fpath: str, scope_str: str, step: int, order: tuple[int, int, int], scopes: dict[str, dict], orders: dict[str, dict], exempt_cache: dict[tuple[str, str], bool], non_exec: bool | None=None) -> None:
		if True is non_exec or (self.__require_final_full_green and None is non_exec and self.__is_exempt_cached(fpath, scope_str, exempt_cache)):
			Evaluator.__record_exempt_edit(scopes, orders, scope_str, fpath, step, 'test')
		else:
			st, st_ord = Evaluator.__ensure_scope(scopes, orders, scope_str)
			Evaluator.__apply_test_write(st, st_ord, fpath, step, order)
	# @used-by :meth:`Evaluator.evaluate_with_state()`
	def __collect_final_green_violations(self, scopes: dict[str, dict], orders: dict[str, dict], exempt_cache: dict[tuple[str, str], bool]) -> list[str]:
		return [f"EXEC-2 TDD-FULL-GATE: Repository \"{sk}\" has production code edits (last edit at step {st['last_code_edit_step']}) without a subsequent passing (GREEN) full test suite run. Run the full test suite and verify all tests pass." for sk, st in sorted(scopes.items()) if self.__scope_needs_final_full_green(sk, st, orders[sk], exempt_cache)]
	# @used-by :meth:`Evaluator.__scope_needs_final_full_green()`
	def __has_non_exempt_prod(self, sk: str, st_ord: dict, exempt_cache: dict[tuple[str, str], bool], *, min_order: tuple[int, int, int] | None=None) -> bool:
		known = st_ord['last_non_exempt_prod']
		if None is not known and (None is min_order or known >= min_order):
			r = True
		else:
			r = any((not self.__is_exempt_cached(fp, sk, exempt_cache) for fp, ord_ in st_ord['unverified_prod_writes'] if None is min_order or ord_ >= min_order))
		return r
	# 2026-12-24 "Memoize WorktreeScope extraction and scope caches in PreToolUse TDD path": https://github.com/dmitry-ai/harness/issues/877
	# @used-by :meth:`Evaluator.evaluate_with_state()`
	def __init_eval_state(self) -> tuple[dict[str, dict], dict[str, dict], list[str], list[str]]:
		if None is self.__initial_state:
			r: tuple[dict[str, dict], dict[str, dict], list[str], list[str]] = ({}, {}, [], [])
		else:
			import copy
			st = self.__initial_state
			r = (copy.deepcopy(st.get('scopes') or {}), copy.deepcopy(st.get('orders') or {}), list(st.get('violations') or ()), list(st.get('failfast_warnings') or ()))
		return r
	# @used-by :meth:`Evaluator.__apply_prod_file_event()`
	# @used-by :meth:`Evaluator.__apply_test_file_event()`
	# @used-by :meth:`Evaluator.__has_non_exempt_prod()`
	def __is_exempt_cached(self, fpath: str, scope_str: str, cache: dict[tuple[str, str], bool]) -> bool:
		key = (scope_str, fpath)
		if key not in cache:
			cache[key] = self.__is_exempt_fn(fpath, str(WorktreeScope.canonical_scope_path(scope_str)), project_root=self.__project_root)
		return cache[key]
	# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
	# @used-by :meth:`Evaluator.__collect_final_green_violations()`
	def __scope_needs_final_full_green(self, sk: str, st: dict, st_ord: dict, exempt_cache: dict[tuple[str, str], bool]) -> bool:
		last_edit_ord, full_green_ord = (st_ord['last_code_edit'], st_ord['last_full_green'])
		if st['state'] in Evaluator.__TERMINAL_STATES or (not st['any_prod_edit']) or (None is not full_green_ord and (None is last_edit_ord or full_green_ord > last_edit_ord)):
			r = False
		elif None is full_green_ord or (None is not st_ord['last_test_edit'] and st_ord['last_test_edit'] >= full_green_ord):
			r = self.__has_non_exempt_prod(sk, st_ord, exempt_cache)
		else:
			r = self.__has_non_exempt_prod(sk, st_ord, exempt_cache, min_order=full_green_ord)
		return r
	# 2026-11-28 "Reset TDD cycle on variable worktree commits and support rebase conflict state": https://github.com/dmitry-ai/harness/issues/441
	# @used-by :meth:`Evaluator.evaluate_with_state()`
	@staticmethod
	def __apply_command_event(ev: dict, step: int, order: tuple[int, int, int], scopes: dict[str, dict], orders: dict[str, dict], failfast_warnings: list[str]) -> None:
		outcome = ev.get('outcome') or {}
		if ev.get('is_git_commit') and outcome.get('exit_code') in (0, None):
			Evaluator.__apply_commit_reset(ev.get('commit_scope'), scopes, orders, ev=ev)
		if ev.get('git_rebase_action'):
			Evaluator.__apply_rebase_event(ev, outcome, scopes, orders)
		t_info = ev.get('test_info') or {}
		if t_info.get('is_test_cmd') and (not t_info.get('rigged_failure')):
			if t_info.get('is_full_suite'):
				Evaluator.__collect_failfast_warnings(str(ev.get('cmd') or ''), step, failfast_warnings)
			Evaluator.__apply_test_cmd_to_scopes(ev, step, order, scopes, orders, outcome, t_info)
	# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
	# @used-by :meth:`Evaluator.__apply_command_event()`
	@staticmethod
	def __apply_commit_reset(c_scope: str | None, scopes: dict[str, dict], orders: dict[str, dict], *, ev: dict | None=None) -> None:
		for sk, st in scopes.items():
			if st['state'] not in Evaluator.__TERMINAL_STATES and WorktreeScope.scope_matches_commit(sk, c_scope, ev):
				st.update({'cycle_green_step': None, 'cycle_had_prod_edit': False, 'red_cmd': None, 'red_step': None, 'state': 'IDLE', 'written_test_step': None})
				orders[sk]['written_test'] = None
	# 2026-11-28 "Reset TDD cycle on variable worktree commits and support rebase conflict state": https://github.com/dmitry-ai/harness/issues/441
	# @used-by :meth:`Evaluator.__apply_prod_file_event()`
	@staticmethod
	def __apply_prod_write(st: dict, st_ord: dict, fpath: str, step: int, order: tuple[int, int, int], violations: list[str]) -> None:
		st['any_prod_edit'] = True
		if fpath not in st['touched_prod_files']:
			st['touched_prod_files'].append(fpath)
		if st['state'] in ('RED_VERIFIED', 'GREEN_IMPLEMENTING'):
			st['state'] = 'GREEN_IMPLEMENTING'
		elif 'REBASE_CONFLICT' != st['state']:
			msg = f'EXEC-2 TDD-RED-GATE: Production code "{fpath}" edited at step {step} after writing test(s), but no failing (RED) test run was observed after the test edit. Run the new test and observe it fail before writing production code.' if 'TEST_WRITTEN' == st['state'] else f'EXEC-2 TDD-RED-GATE: Production code "{fpath}" edited at step {step} without first writing a test and observing it fail (RED).'
			# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
			if st['state'] in Evaluator.__TERMINAL_STATES:
				st['state'] = 'IDLE'
			violations.append(msg)
		st['cycle_had_prod_edit'], st['last_prod_edit_step'], st['last_code_edit_step'], st_ord['last_code_edit'] = (True, step, step, order)
	# 2026-11-28 "Reset TDD cycle on variable worktree commits and support rebase conflict state": https://github.com/dmitry-ai/harness/issues/441
	# 2026-12-14 "Detect git rebase conflicts in compound PowerShell commands with exit code 0 in OutcomeParser": https://github.com/dmitry-ai/harness/issues/727
	# @used-by :meth:`Evaluator.__apply_command_event()`
	@staticmethod
	def __apply_rebase_event(ev: dict, outcome: dict, scopes: dict[str, dict], orders: dict[str, dict]) -> None:
		act, r_scope, has_conf = (ev.get('git_rebase_action'), ev.get('rebase_scope'), bool(outcome.get('has_rebase_conflict')))
		if has_conf and act in ('start', 'continue', 'skip'):
			Evaluator.__enter_rebase_conflict(ev, r_scope, scopes, orders)
		elif ('abort' == act or ((not has_conf) and (act in ('continue', 'skip') or ('start' == act and bool(outcome.get('has_rebase_done')))))) and outcome.get('exit_code') in (0, None):
			Evaluator.__exit_rebase_conflict(ev, r_scope, scopes)
	# 2026-12-24 "Memoize WorktreeScope extraction and scope caches in PreToolUse TDD path": https://github.com/dmitry-ai/harness/issues/877
	# @used-by :meth:`Evaluator.__apply_command_event()`
	@staticmethod
	def __apply_test_cmd_to_scopes(ev: dict, step: int, order: tuple[int, int, int], scopes: dict[str, dict], orders: dict[str, dict], outcome: dict, t_info: dict) -> None:
		for sk, st in scopes.items():
			if st['state'] not in Evaluator.__TERMINAL_STATES and Evaluator.command_matches_scope(ev, sk, set(st['written_tests'])):
				Evaluator.__update_scope_from_test_cmd(sk, st, orders[sk], ev, step, order, outcome, t_info)
	# @used-by :meth:`Evaluator.__apply_test_file_event()`
	@staticmethod
	def __apply_test_write(st: dict, st_ord: dict, fpath: str, step: int, order: tuple[int, int, int]) -> None:
		if fpath not in st['written_tests']:
			st['written_tests'].append(fpath)
		if st['state'] in ('IDLE', 'LANDED', 'RETIRED', 'TEST_WRITTEN'):
			st['state'] = 'TEST_WRITTEN'
			st['written_test_step'] = step
			st_ord['written_test'] = order
		st['last_code_edit_step'], st_ord['last_code_edit'], st_ord['last_test_edit'] = (step, order, order)
	# @used-by :meth:`Evaluator.__apply_command_event()`
	@staticmethod
	def __collect_failfast_warnings(cmd_text: str, step: int, failfast_warnings: list[str]) -> None:
		for seg in _split_shell_segments(cmd_text):
			miss = FailfastGate.missing_failfast_flag(seg.strip())
			if None is not miss:
				warn = f'EXEC-2 fail-fast advisory: Full-suite command at step {step} ({miss[0]}) omitted "{miss[1]}"; prefer fail-fast or harness.py run-tests.'
				if warn not in failfast_warnings:
					failfast_warnings.append(warn)
				break
	# @used-by :meth:`Evaluator.command_matches_scope()`
	@staticmethod
	def __cwd_matches_scope(cwd_p: Path | None, scope_p: Path, scope_key: str, scope_main_key: str, is_full_cmd: bool) -> bool:
		r = False
		if None is not cwd_p:
			cwd_scope = CodeClassifier.resolve_code_scope(cwd_p)
			direct = cwd_scope.as_posix().lower() == scope_key or cwd_p.is_relative_to(scope_p) or scope_p.is_relative_to(cwd_p)
			r = direct or (is_full_cmd and Evaluator.git_main_repo_root(cwd_scope).as_posix().lower() == scope_main_key)
		return r
	# @used-by :meth:`Evaluator.__apply_prod_file_event()`
	# @used-by :meth:`Evaluator.__apply_test_file_event()`
	# @used-by :meth:`Evaluator.__enter_rebase_conflict()`
	# @used-by :meth:`Evaluator.__record_exempt_edit()`
	@staticmethod
	def __ensure_scope(scopes: dict[str, dict], orders: dict[str, dict], scope_str: str) -> tuple[dict, dict]:
		return (scopes.setdefault(scope_str, Evaluator.__fresh_scope_state()), orders.setdefault(scope_str, Evaluator.__fresh_order_state()))
	# 2026-11-28 "Reset TDD cycle on variable worktree commits and support rebase conflict state": https://github.com/dmitry-ai/harness/issues/441
	# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
	# @used-by :meth:`Evaluator.__apply_rebase_event()`
	@staticmethod
	def __enter_rebase_conflict(ev: dict, r_scope: str | None, scopes: dict[str, dict], orders: dict[str, dict]) -> None:
		matched = [st for sk, st in scopes.items() if st['state'] not in Evaluator.__TERMINAL_STATES and WorktreeScope.scope_matches_commit(sk, r_scope, ev)]
		if not matched:
			sk = WorktreeScope.resolve_command_scope_key(r_scope, ev)
			if sk:
				matched = [Evaluator.__ensure_scope(scopes, orders, sk)[0]]
		for st in matched:
			st['state'] = 'REBASE_CONFLICT'
	# 2026-11-28 "Reset TDD cycle on variable worktree commits and support rebase conflict state": https://github.com/dmitry-ai/harness/issues/441
	# @used-by :meth:`Evaluator.__apply_rebase_event()`
	@staticmethod
	def __exit_rebase_conflict(ev: dict, r_scope: str | None, scopes: dict[str, dict]) -> None:
		for sk, st in scopes.items():
			if 'REBASE_CONFLICT' == st['state'] and WorktreeScope.scope_matches_commit(sk, r_scope, ev):
				st['state'] = 'IDLE'
	# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
	# @used-by :meth:`Evaluator.__ensure_scope()`
	# @used-by :meth:`Evaluator.__retire_worktree_scope()`
	@staticmethod
	def __fresh_order_state() -> dict:
		return {'last_code_edit': None, 'last_full_green': None, 'last_non_exempt_prod': None, 'last_test_edit': None, 'unverified_prod_writes': [], 'written_test': None}
	# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
	# @used-by :meth:`Evaluator.__ensure_scope()`
	# @used-by :meth:`Evaluator.__retire_worktree_scope()`
	@staticmethod
	def __fresh_scope_state(state: str='IDLE') -> dict:
		return {'any_prod_edit': False, 'cycle_green_step': None, 'cycle_had_prod_edit': False, 'exempt_edits': [], 'last_code_edit_step': None, 'last_full_green_step': None, 'last_prod_edit_step': None, 'red_cmd': None, 'red_step': None, 'state': state, 'touched_prod_files': [], 'written_test_step': None, 'written_tests': []}
	# @used-by :meth:`Evaluator.evaluate_with_state()`
	@staticmethod
	def __order_tdd_events(events: list[dict] | tuple[dict, ...] | None) -> list[tuple[tuple[int, int, int], int, dict]]:
		sub_ids: dict[str, int] = {}
		tagged: list[tuple[tuple[int, int, int], int, dict]] = []
		for idx, ev in enumerate(events or ()):
			step = int(ev.get('step', 0))
			raw_sub = ev.get('sub_step')
			sub_step = int(raw_sub) if isinstance(raw_sub, int) and (not isinstance(raw_sub, bool)) else -1
			# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
			cid = str(ev.get('subagent_id') or '').strip().lower()
			# 2026-12-13 "Set sub_step call ordinal on Antigravity TDD events in EventsExtractor": https://github.com/dmitry-ai/harness/issues/708
			# 2026-12-14 "Enforce causal test-receipt alignment and symmetric worktree TDD scoping": https://github.com/dmitry-ai/harness/issues/740
			sub_seq = sub_ids.setdefault(cid, len(sub_ids) + 1) if cid else 0
			tagged.append(((step, sub_seq, sub_step + 1_000_000 if ev.get('from_receipt') and (not ev.get('same_step_concurrent')) else sub_step), idx, ev))
		tagged.sort(key=lambda item: (item[0], item[1]))
		return tagged
	# @used-by :meth:`Evaluator.__apply_prod_file_event()`
	# @used-by :meth:`Evaluator.__apply_test_file_event()`
	@staticmethod
	def __record_exempt_edit(scopes: dict[str, dict], orders: dict[str, dict], scope_str: str, fpath: str, step: int, cls: str) -> None:
		st, _ = Evaluator.__ensure_scope(scopes, orders, scope_str)
		entry = {'classification': cls, 'path': fpath, 'step': step}
		if entry not in st['exempt_edits']:
			st['exempt_edits'].append(entry)
	# 2026-12-24 "Memoize WorktreeScope extraction and scope caches in PreToolUse TDD path": https://github.com/dmitry-ai/harness/issues/877
	# @used-by :meth:`Evaluator.__update_scope_from_test_cmd()`
	@staticmethod
	def __record_full_green(sk: str, st: dict, st_ord: dict, step: int, order: tuple[int, int, int], wt_green: bool) -> None:
		st['last_full_green_step'] = step
		st_ord['last_full_green'] = order
		if wt_green and None is not WorktreeScope.split_key(sk)[1]:
			st['state'] = 'LANDED'
	# 2026-11-27 "Recognize passing worktree-land full test runs in TDD-FULL-GATE": https://github.com/dmitry-ai/harness/issues/398
	# @used-by :meth:`Evaluator.command_matches_scope()`
	@staticmethod
	def __resolve_event_target_scopes(targets: list[str], cwd_p: Path | None) -> list[Path]:
		r: list[Path] = []
		for tp in targets:
			try:
				cand = normalize_host_path(tp)
				full = cand.resolve() if cand.is_absolute() else ((cwd_p / cand).resolve() if cwd_p else cand.resolve())
				probe = full / '_wt_scope_probe' if (not full.exists()) and None is not WorktreeScope.extract_worktree_scope_id(full) else full
				r.append(CodeClassifier.resolve_code_scope(probe))
			except OSError:
				continue
		return r
	# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
	# @used-by :meth:`Evaluator.evaluate_with_state()`
	@staticmethod
	def __retire_worktree_scope(ev: dict, scopes: dict[str, dict], orders: dict[str, dict], violations: list[str]) -> None:
		wt_raw, main_raw, ev_sk = (str(ev.get('worktree_path') or '').strip(), str(ev.get('main_repo') or '').strip(), str(ev.get('scope_key') or '').strip())
		wt_id = WorktreeScope.extract_worktree_scope_id(wt_raw) or (WorktreeScope.split_key(ev_sk)[1] if ev_sk else None)
		if None is not wt_id:
			for sk in list(scopes):
				if WorktreeScope.scope_matches_worktree(sk, wt_id, wt_path=wt_raw or None, main_repo=main_raw or None):
					scopes[sk], orders[sk] = (Evaluator.__fresh_scope_state('RETIRED'), Evaluator.__fresh_order_state())
			matched = set(WorktreeScope.match_worktree_violations(violations, wt_raw or None, wt_id=wt_id, main_repo=main_raw or None))
			violations[:] = [msg for msg in violations if msg not in matched]
	# 2026-11-27 "Recognize passing worktree-land full test runs in TDD-FULL-GATE": https://github.com/dmitry-ai/harness/issues/398
	# @used-by :meth:`Evaluator.__update_scope_from_test_cmd()`
	@staticmethod
	def __scope_is_ordinary_full(sk: str, ev: dict, t_info: dict) -> bool:
		has_land = bool(t_info.get('has_worktree_land'))
		has_ord = bool(t_info.get('has_ordinary_test', not t_info.get('worktree_land_only')))
		r = bool(t_info['ordinary_full_suite']) if 'ordinary_full_suite' in t_info else ((not has_land) and bool(t_info.get('is_full_suite')))
		if has_ord and (not r):
			r = bool(CommandInspector(str(ev.get('cmd') or ''), scope_root=WorktreeScope.canonical_scope_path(sk)).classify_test_command().get('ordinary_full_suite'))
		return r
	# @used-by :meth:`Evaluator.command_matches_scope()`
	@staticmethod
	def __scopes_overlap(resolved_scopes: list[Path], scope_p: Path, scope_key: str, scope_main_key: str, is_full_cmd: bool) -> bool:
		direct = any((rs.as_posix().lower() == scope_key or rs.is_relative_to(scope_p) or scope_p.is_relative_to(rs) for rs in resolved_scopes))
		return direct or (is_full_cmd and any((Evaluator.git_main_repo_root(rs).as_posix().lower() == scope_main_key for rs in resolved_scopes)))
	# 2026-11-27 "Recognize passing worktree-land full test runs in TDD-FULL-GATE": https://github.com/dmitry-ai/harness/issues/398
	# @used-by :meth:`Evaluator.__apply_test_cmd_to_scopes()`
	@staticmethod
	def __update_scope_from_test_cmd(sk: str, st: dict, st_ord: dict, ev: dict, step: int, order: tuple[int, int, int], outcome: dict, t_info: dict) -> None:
		has_land = bool(t_info.get('has_worktree_land'))
		wt_green = has_land and bool(outcome.get('worktree_land_full_green'))
		red_blocked = bool(t_info.get('worktree_land_only')) or bool(outcome.get('worktree_land_failed')) or (has_land and (not outcome.get('has_fail_log')))
		if (not red_blocked) and outcome.get('is_failure') and 'TEST_WRITTEN' == st['state'] and None is not st_ord['written_test'] and order > st_ord['written_test']:
			st['state'], st['red_step'], st['red_cmd'] = ('RED_VERIFIED', step, ev.get('cmd'))
		elif (wt_green or ((not t_info.get('worktree_land_only')) and outcome.get('is_pass'))) and None is not st_ord['last_code_edit'] and order > st_ord['last_code_edit']:
			st['cycle_green_step'] = step
			if wt_green or Evaluator.__scope_is_ordinary_full(sk, ev, t_info):
				Evaluator.__record_full_green(sk, st, st_ord, step, order, wt_green)
	# 2026-11-27 "Recognize passing worktree-land full test runs in TDD-FULL-GATE": https://github.com/dmitry-ai/harness/issues/398
	# @used-by :func:`agent_tools.tdd.evaluator._command_matches_scope()`
	# @used-by :meth:`Evaluator.__apply_test_cmd_to_scopes()`
	@staticmethod
	def command_matches_scope(event: dict, scope_str: str, written_test_files: set[str]) -> bool:
		t_info = event.get('test_info') or {}
		outcome = event.get('outcome') or {}
		is_full_cmd = bool(t_info.get('is_full_suite'))
		if False is WorktreeScope.worktree_command_matches(event, scope_str, is_full_cmd):
			r = False
		else:
			scope_p = WorktreeScope.canonical_scope_path(scope_str)
			scope_key = scope_p.as_posix().lower()
			scope_main_key = Evaluator.git_main_repo_root(scope_p).as_posix().lower()
			cmd_norm = CodeClassifier.norm_posix(str(event.get('cmd') or '')).lower()
			cwd_raw = event.get('cwd')
			cwd_p = Path(cwd_raw).resolve() if cwd_raw else None
			extra_repo = outcome.get('worktree_land_main_repo') if outcome.get('worktree_land_full_green') else None
			targets = list(t_info.get('target_paths') or ()) + ([str(extra_repo)] if extra_repo else [])
			resolved_scopes = Evaluator.__resolve_event_target_scopes(targets, cwd_p)
			r = Evaluator.__scopes_overlap(resolved_scopes, scope_p, scope_key, scope_main_key, is_full_cmd) or any((Path(tf).name.lower() in cmd_norm or Path(tf).stem.lower() in cmd_norm for tf in written_test_files)) or scope_key in cmd_norm or ((not resolved_scopes) and Evaluator.__cwd_matches_scope(cwd_p, scope_p, scope_key, scope_main_key, is_full_cmd))
		return r
	# @used-by :func:`agent_tools.tdd.evaluator._git_main_repo_root()`
	# @used-by :meth:`Evaluator.__cwd_matches_scope()`
	# @used-by :meth:`Evaluator.__scopes_overlap()`
	# @used-by :meth:`Evaluator.command_matches_scope()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tdd_cov2.DfHarnessS11Wave2bTddCov2Tests.test_evaluator_and_events_extractor_with_bg_tasks()`
	@staticmethod
	def git_main_repo_root(repo: Path) -> Path:
		r = repo.resolve()
		dot_git = r / '.git'
		if dot_git.is_file():
			try:
				txt = dot_git.read_text(encoding='utf-8', errors='replace').strip()
				if txt.lower().startswith('gitdir:'):
					gitdir = normalize_host_path(txt.split(':', 1)[1].strip())
					if not gitdir.is_absolute():
						gitdir = (r / gitdir).resolve()
					if 'worktrees' == gitdir.parent.name and '.git' == gitdir.parent.parent.name:
						r = gitdir.parent.parent.parent.resolve()
			except OSError:
				pass
		return r
