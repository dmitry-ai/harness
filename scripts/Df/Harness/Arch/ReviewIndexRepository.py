# 2026-12-05 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-05 "Detect fenced JSON verdicts and unblock deadlocked dispatched packages": https://github.com/dmitry-ai/harness/issues/542
from __future__ import annotations
from collections.abc import Callable
from pathlib import Path
from typing import Any
from agent_tools.path_registry import project_paths
from agent_tools.research import json_data
from agent_tools.storage import locked, replace_bytes
import json
class ReviewIndexRepository:
	# @used-by :meth:`Df.Harness.Arch.ModuleBlobStore.ModuleBlobStore.__blob_dir()`
	# @used-by :meth:`Df.Harness.Arch.ReviewLedgerWriter.ReviewLedgerWriter.register_package_index()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStorageRouter.ReviewStorageRouter.__resolve_unlinked_pkg_path()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.record_review()`
	# @used-by :meth:`Df.Harness.Arch.StrategicPivotPackager.StrategicPivotPackager.__freeze_pivot_payload()`
	# @used-by :meth:`Df.Harness.Arch.StrategicPivotStore.StrategicPivotStore.__persist_report_bytes()`
	# @used-by :meth:`Df.Harness.Arch.WorktreePivotResetter.WorktreePivotResetter.__archive_and_reset()`
	# @used-by :meth:`ReviewIndexRepository.index_path()`
	# @used-by :meth:`test_opencode_dispatch_and_git_context.OpenCodeDispatchAndGitContextTests._seed_dispatched_package()`
	@staticmethod
	def arch_dir(root: Path) -> Path:
		return project_paths(root, exact_root=True).data_dir / 'arch-reviews'
	# @used-by :meth:`Df.Harness.Arch.NotPlannedArchiver.NotPlannedArchiver.__select_unlinked_index_root()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStorageRouter.ReviewStorageRouter.__find_indexed_entry()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__merged_index()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.mark_packages_dispatched()`
	# @used-by :meth:`Df.Harness.Arch.StrategicPivotStore.StrategicPivotStore.__find_pivot_record()`
	# @used-by :meth:`Df.Harness.Gate.EpistemicConvergenceGate.EpistemicConvergenceGate.__load_store_index()`
	# @used-by :meth:`Df.Harness.Gate.ReviewerIsolationPreToolGate.ReviewerIsolationPreToolGate.__active_package_target_roots()`
	# @used-by :meth:`Df.Harness.Issue.ParentRequirementSpecification.ParentRequirementSpecification.__select_unlinked_store()`
	# @used-by :meth:`ReviewIndexRepository.load()`
	# @used-by :meth:`ReviewIndexRepository.locked_update()`
	# @used-by :meth:`test_arch_clean_slate_cegar_pivot.ArchCleanSlateCegarPivotReplayTests.test_07_pivot_escalation_scoping_malformed_index_and_storage_router_roundtrip()`
	# @used-by :meth:`test_arch_pivot_supersession_and_boundary_ruling.ArchPivotSupersessionAndBoundaryRulingTests.test_04_ruling_downgrades_out_of_scope_vectors_on_r1_and_r2_but_never_waives_data_flow_or_violated_invariant()`
	# @used-by :meth:`test_arch_worktree_claims_and_adr_precedents.ArchWorktreeClaimsAndAdrPrecedentsTests.test_03_unified_worktree_code_diff_with_spec_runs_full_design_invariants_and_satisfies_proxy()`
	# @used-by :meth:`test_failfast_parent_requirement_guard.FailFastParentRequirementGuardTests.test_02_create_blocks_active_not_planned_slot_overlap_and_admits_root_problem_or_closed_parent()`
	# @used-by :meth:`test_failfast_parent_requirement_guard.FailFastParentRequirementGuardTests.test_07_r2_f6_f2_no_local_clone_and_consumable_backed_parent_without_project_root()`
	@staticmethod
	def index_path(root: Path) -> Path:
		return ReviewIndexRepository.arch_dir(root) / 'index.json'
	# @used-by :meth:`Df.Harness.Arch.DispatchAborter.DispatchAborter.__verify_abort_eligibility()`
	# @used-by :meth:`Df.Harness.Arch.NotPlannedArchiver.NotPlannedArchiver.check_close_preflight()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStorageRouter.ReviewStorageRouter.__find_indexed_entry()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__build_auth_kwargs()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__prepare_convergence_guard()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__remediation_errors()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.inspect_status()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.prepare_package()`
	# @used-by :meth:`Df.Harness.Arch.StrategicPivotPackager.StrategicPivotPackager.prepare_pivot()`
	# @used-by :meth:`Df.Harness.Arch.StrategicPivotStore.StrategicPivotStore.__find_pivot_record()`
	# @used-by :meth:`Df.Harness.Arch.StrategicPivotStore.StrategicPivotStore.record_pivot()`
	# @used-by :meth:`Df.Harness.Gate.EpistemicConvergenceGate.EpistemicConvergenceGate.__load_store_index()`
	# @used-by :meth:`Df.Harness.Gate.ReviewerIsolationPreToolGate.ReviewerIsolationPreToolGate.__active_package_target_roots()`
	# @used-by :meth:`Df.Harness.Issue.ParentRequirementSpecification.ParentRequirementSpecification.__check_not_planned_overlap()`
	# @used-by :meth:`ReviewIndexRepository.locked_update()`
	# @used-by :meth:`test_arch_clean_slate_cegar_pivot.ArchCleanSlateCegarPivotReplayTests.test_01_replay_778_r1_to_r15_divergence_rollback_supersession_and_boundary_ruling()`
	# @used-by :meth:`test_arch_cli_and_gate_storage_routing.ArchCliAndGateStorageRoutingTests.test_01_adr_precedent_consent_in_client_and_persistence_in_storage_root()`
	# @used-by :meth:`test_arch_cli_and_gate_storage_routing.ArchCliAndGateStorageRoutingTests.test_02a_abort_dispatch_without_and_with_repo_and_opencode_crash()`
	# @used-by :meth:`test_arch_cli_and_gate_storage_routing.ArchCliAndGateStorageRoutingTests.test_04_epistemic_convergence_gate_cross_root_dispatch_prepare_unindexed_and_linked_repo()`
	# @used-by :meth:`test_arch_pivot_divergence_and_builder_gate.ArchPivotDivergenceAndBuilderGateTests.test_02_convergence_ledger_captures_merge_base_transitions_on_linked_worktree_and_honors_ruling()`
	# @used-by :meth:`test_arch_pivot_divergence_and_builder_gate.ArchPivotDivergenceAndBuilderGateTests.test_07_r1_review_store_post_pivot_caps_and_approval_reset()`
	# @used-by :meth:`test_arch_pivot_supersession_and_boundary_ruling.ArchPivotSupersessionAndBoundaryRulingTests.test_05_r1_isolation_pattern_gate_and_violated_persistence()`
	# @used-by :meth:`test_arch_pivot_supersession_and_boundary_ruling.ArchPivotSupersessionAndBoundaryRulingTests.test_06_r1_r2_delta_composition_pivot_scope_and_remediation()`
	# @used-by :meth:`test_arch_strategic_pivot_store_and_reset.ArchStrategicPivotStoreAndResetTests.test_01_sterile_packager_builds_blob_diffs_and_verified_pivot_input()`
	# @used-by :meth:`test_arch_strategic_pivot_store_and_reset.ArchStrategicPivotStoreAndResetTests.test_04_strategic_pivot_store_atomic_record_supersession_ruling_and_builder_prompt()`
	# @used-by :meth:`test_arch_unified_supersession_and_delta_checklist.ArchUnifiedSupersessionAndDeltaChecklistTests.test_01_unified_design_code_diff_supersedes_same_and_parent_design_findings_only_on_covered_modules()`
	# @used-by :meth:`test_arch_worktree_claims_and_adr_precedents.ArchWorktreeClaimsAndAdrPrecedentsTests.test_03_unified_worktree_code_diff_with_spec_runs_full_design_invariants_and_satisfies_proxy()`
	# @used-by :meth:`test_arch_worktree_claims_and_adr_precedents.ArchWorktreeClaimsAndAdrPrecedentsTests.test_04b_post_round2_normative_escalation_and_adr_unblock_lifecycle()`
	# @used-by :meth:`test_design_proxy_worktree_sibling_isolation.DesignProxyWorktreeSiblingIsolationTests.test_02_untracked_r2_edit_and_disjoint_worktree_unified_design_isolation()`
	# @used-by :meth:`test_design_proxy_worktree_sibling_isolation.DesignProxyWorktreeSiblingIsolationTests.test_03_empty_turn_urls_after_sibling_close_preserves_worktree_policy_and_main_guard()`
	@staticmethod
	def load(root: Path) -> dict[str, Any]:
		path = ReviewIndexRepository.index_path(root)
		if path.is_file():
			r = json.loads(path.read_text(encoding='utf-8'))
			# 2026-12-08 "Implement worktree single-pass audit, factual claim verifier, and ADR precedent store": https://github.com/dmitry-ai/harness/issues/613
			if isinstance(r, dict):
				r.setdefault('accepted_adr_precedents', {})
		else:
			r = {'schema_version': 1, 'packages': {}, 'reviews': [], 'approved_modules': {}, 'approved_subjects': {}, 'open_findings': [], 'accepted_adr_precedents': {}}
		return r
	# @used-by :meth:`Df.Harness.Arch.AdrPrecedentStore.AdrPrecedentStore.record_precedent()`
	# @used-by :meth:`Df.Harness.Arch.DispatchAborter.DispatchAborter.__commit_abort()`
	# @used-by :meth:`Df.Harness.Arch.ModuleBlobStore.ModuleBlobStore.gc_unreferenced()`
	# @used-by :meth:`Df.Harness.Arch.NotPlannedArchiver.NotPlannedArchiver.archive_on_not_planned_close()`
	# @used-by :meth:`Df.Harness.Arch.ReviewLedgerWriter.ReviewLedgerWriter.persist_review_index()`
	# @used-by :meth:`Df.Harness.Arch.ReviewLedgerWriter.ReviewLedgerWriter.register_package_index()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.mark_packages_dispatched()`
	# @used-by :meth:`Df.Harness.Arch.StrategicPivotPackager.StrategicPivotPackager.__register_pivot_package()`
	# @used-by :meth:`Df.Harness.Arch.StrategicPivotStore.StrategicPivotStore.__apply_pivot_commit()`
	# @used-by :meth:`test_arch_clean_slate_cegar_pivot.ArchCleanSlateCegarPivotReplayTests.test_02_replay_778_r16_to_r21_post_pivot_clean_builder_converges_without_false_reset()`
	# @used-by :meth:`test_arch_clean_slate_cegar_pivot.ArchCleanSlateCegarPivotReplayTests.test_05_negative_security_matrix_envelope_spoof_builder_and_invariant_waiver_blocks()`
	# @used-by :meth:`test_arch_clean_slate_cegar_pivot.ArchCleanSlateCegarPivotReplayTests.test_06_controlled_pivot_escalation_policy_and_sibling_closure_integration()`
	# @used-by :meth:`test_arch_clean_slate_cegar_pivot.ArchCleanSlateCegarPivotReplayTests.test_07_pivot_escalation_scoping_malformed_index_and_storage_router_roundtrip()`
	# @used-by :meth:`test_arch_pivot_divergence_and_builder_gate.ArchPivotDivergenceAndBuilderGateTests.__set_ledger_entry()`
	# @used-by :meth:`test_arch_pivot_supersession_and_boundary_ruling.ArchPivotSupersessionAndBoundaryRulingTests.test_03_scoped_boundary_ruling_changes_subject_digest_and_artifact_hash_without_code_edit()`
	# @used-by :meth:`test_arch_pivot_supersession_and_boundary_ruling.ArchPivotSupersessionAndBoundaryRulingTests.test_04_ruling_downgrades_out_of_scope_vectors_on_r1_and_r2_but_never_waives_data_flow_or_violated_invariant()`
	# @used-by :meth:`test_arch_pivot_supersession_and_boundary_ruling.ArchPivotSupersessionAndBoundaryRulingTests.test_05_r1_isolation_pattern_gate_and_violated_persistence()`
	# @used-by :meth:`test_arch_pivot_supersession_and_boundary_ruling.ArchPivotSupersessionAndBoundaryRulingTests.test_06_r1_r2_delta_composition_pivot_scope_and_remediation()`
	# @used-by :meth:`test_arch_same_issue_worktree_supersession.ArchSameIssueWorktreeSupersessionTests.test_01_deleted_worktree_code_diff_findings_superseded_by_later_same_issue_approval()`
	# @used-by :meth:`test_arch_strategic_pivot_store_and_reset.ArchStrategicPivotStoreAndResetTests.test_01_sterile_packager_builds_blob_diffs_and_verified_pivot_input()`
	# @used-by :meth:`test_arch_strategic_pivot_store_and_reset.ArchStrategicPivotStoreAndResetTests.test_04_strategic_pivot_store_atomic_record_supersession_ruling_and_builder_prompt()`
	# @used-by :meth:`test_arch_strategic_pivot_store_and_reset.ArchStrategicPivotStoreAndResetTests.test_06_r1_fixes_declared_alt_parsing_parent_turn_isolation_and_atomic_precondition_guard()`
	# @used-by :meth:`test_opencode_dispatch_and_git_context.OpenCodeDispatchAndGitContextTests._seed_dispatched_package()`
	@staticmethod
	def locked_update(root: Path, mutator: Callable[[dict[str, Any]], tuple[Any, bool]]) -> Any:
		idx_path = ReviewIndexRepository.index_path(root)
		idx_path.parent.mkdir(parents=True, exist_ok=True)
		with locked(idx_path.with_suffix('.lock')):
			index = ReviewIndexRepository.load(root)
			r, mutated = mutator(index)
			if mutated:
				replace_bytes(idx_path, json_data(index))
		return r