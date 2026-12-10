# 2026-11-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.Arch.Enforcement import Enforcement
# 2026-12-02 "Implement ResponseUnitDigestSpecification for granular response receipt caching": https://github.com/dmitry-ai/harness/issues/514
from Df.Harness.Arch.ResponseUnitDigestSpecification import ResponseUnitDigestSpecification
from Df.Harness.Arch.SpecValidator import SpecValidator
from Df.Harness.Arch.TriggerClassifier import TriggerClassifier
# 2026-11-27 "Reorganize Harness scripts into single-class Mage2Pro modules": https://github.com/dmitry-ai/harness/issues/338
class Evaluator:
	# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
	# 2026-12-10 "Fix pure-triage boundary regressions F-5 and F-6 blocking #657 at HARD_MAX_ROUNDS": https://github.com/dmitry-ai/harness/issues/659
	# @used-by :meth:`Evaluator.evaluate_response()`
	@staticmethod
	def __evaluate_active_response(root: Path | None, ws_root: Path | None, turn: dict[str, Any] | None, turn_state: dict[str, Any] | None, text: str, trig: dict[str, Any], conversation_id: str | None, *, blocked_report: bool=False) -> tuple[list[str], list[str]]:
		from Df.Harness.Arch.ParadigmInvariantSpecification import ParadigmInvariantSpecification
		from Df.Harness.Arch.ReadOnlyTurnSpecification import ReadOnlyTurnSpecification
		is_ro = blocked_report or ReadOnlyTurnSpecification.is_readonly_turn(ws_root, turn, turn_state)
		patterns, violations = Evaluator.__evaluate_tier0(text, trig)
		if is_ro:
			pinv = ParadigmInvariantSpecification.evaluate('design', text, workspace_root=ws_root, strict=False)
			violations.extend((f'ARCH-1 ({v})' for v in pinv['violations']))
		if not blocked_report:
			violations.extend(Evaluator.__response_receipt_violations(root, text, bool(trig['significant']), conversation_id or Evaluator.context_conversation_id(turn, turn_state), skip_llm_receipt=is_ro))
		return (patterns, violations)
	# 2026-12-10 "Fix pure-triage boundary regressions F-5 and F-6 blocking #657 at HARD_MAX_ROUNDS": https://github.com/dmitry-ai/harness/issues/659
	# @used-by :meth:`Evaluator.__evaluate_active_response()`
	@staticmethod
	def __evaluate_tier0(text: str, trig: dict[str, Any]) -> tuple[list[str], list[str]]:
		violations, patterns = ([], [])
		if trig['triggered']:
			spec_res = SpecValidator().validate(text, require_full_fields=False)
			patterns = list(spec_res['patterns'])
			violations.extend((f"ARCH-1 ({it['code']}): {it['message']}" for it in spec_res['issues']))
			# 2026-12-07 "Implement triage split and zero-subprocess regression genealogy": https://github.com/dmitry-ai/harness/issues/579
			if trig.get('regression_escalated') and spec_res.get('idiom_exceptions') and (not patterns):
				violations.append('ARCH-1 (REGRESSION_IDIOM_BYPASS_FORBIDDEN): Module or sibling cluster has repeat defect regressions; idiom_exception alone is forbidden.')
		return (patterns, violations)
	# 2026-12-01 "Implement FindingScopeSpec and conversation-scoped open_findings enforcement": https://github.com/dmitry-ai/harness/issues/459
	# 2026-12-01 "Scope open arch-auditor findings to owning conversation and targets": https://github.com/dmitry-ai/harness/issues/419
	# 2026-12-02 "Implement ResponseUnitDigestSpecification for granular response receipt caching": https://github.com/dmitry-ai/harness/issues/514
	# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
	# @used-by :meth:`Evaluator.__evaluate_active_response()`
	@staticmethod
	def __response_receipt_violations(root: Path | None, response: str, significant: bool, conversation_id: str | None, *, skip_llm_receipt: bool=False) -> list[str]:
		r: list[str] = []
		if None is not root:
			root_p = Path(root).resolve()
			idx_paths = Enforcement.arch_index_paths(root_p, None)
			index, roots = Enforcement.load_merged_index(idx_paths)
			for item in Enforcement.blocking_findings(index, conversation_id=conversation_id):
				fid, sev, desc = (item.get('id'), item.get('severity'), item.get('description'))
				r.append(f'ARCH-2 (OPEN_ARCH_FINDING): Open arch-auditor finding {fid} ({sev}): {desc}')
			if significant and (not skip_llm_receipt) and Enforcement.is_arch_governed(root_p, None, {}, idx_paths):
				# 2026-12-02 "Scope TriggerClassifier and TurnAuditor to workspace repos and guard RepoLinkResolver OSError": https://github.com/dmitry-ai/harness/issues/443
				# 2026-12-07 "Implement parent-child DesignProxyEvaluator for commits and completion reports": https://github.com/dmitry-ai/harness/issues/576
				if not ResponseUnitDigestSpecification(response, roots=roots, workspace_root=root_p).is_satisfied_by(index, conversation_id, allow_design_proxy=True):
					r.append('ARCH-2 (MISSING_ARCH_AUDIT_RECEIPT): Significant architectural response requires an approved arch-auditor receipt matching response_sha256; run arch-prepare --kind response, invoke arch-auditor, and record with arch-record-review.')
		return r
	# 2026-12-01 "Scope open arch-auditor findings to owning conversation and targets": https://github.com/dmitry-ai/harness/issues/419
	# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
	# @used-by :func:`agent_tools.arch.evaluator.check_runner_architecture()`
	# @used-by :meth:`test_arch_finding_scope.FindingScopeTests.test_response_gates_isolate_foreign_conversation_findings()`
	# @used-by :meth:`test_df_harness_s11_wave2e_arch.DfHarnessArchWave2eTests.test_evaluator_checks_response_receipts_and_runner()`
	@staticmethod
	def check_runner(runner) -> None:
		chk = Evaluator().evaluate_response(runner.root, runner.turn, runner.response, blocked_report=bool(getattr(runner, 'blocked_report', False)), conversation_id=Evaluator.context_conversation_id(getattr(runner, 'native', None), getattr(runner, 'value', None)), turn_state=getattr(runner, 'value', None))
		runner.value['arch_audit_check'] = chk
		if not chk['verified']:
			runner._fail_gate('architecture', '; '.join(chk['violations']))
	# 2026-12-01 "Scope open arch-auditor findings to owning conversation and targets": https://github.com/dmitry-ai/harness/issues/419
	# @used-by :meth:`Df.Harness.Gate.AnswerChecksGate.AnswerChecksGate.__architecture_messages()`
	# @used-by :meth:`Evaluator.__evaluate_active_response()`
	# @used-by :meth:`Evaluator.check_runner()`
	@staticmethod
	def context_conversation_id(*sources: Any) -> str | None:
		return next((str(src['conversation_id']) for src in sources if isinstance(src, dict) and src.get('conversation_id')), None)
	# 2026-12-01 "Scope open arch-auditor findings to owning conversation and targets": https://github.com/dmitry-ai/harness/issues/419
	# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
	# @used-by :func:`agent_tools.arch.evaluator.evaluate_response_architecture()`
	# @used-by :meth:`Evaluator.check_runner()`
	# @used-by :meth:`test_arch_design_proxy.ArchDesignProxyTests.test_03_response_proxy_approves_completed_work_only_and_never_short_circuits_explicit_prepare()`
	# @used-by :meth:`test_arch_finding_scope.FindingScopeTests.test_blocking_findings_resolves_legacy_review_owners_from_raw_index()`
	# @used-by :meth:`test_arch_finding_scope.FindingScopeTests.test_code_diff_owner_write_remediation_and_disjoint_worktree_commits()`
	# @used-by :meth:`test_arch_finding_supersession.FindingSupersessionTests.test_code_diff_full_lifecycle_through_pretool_commit_and_stop_gate()`
	# @used-by :meth:`test_arch_readonly_and_design_draft.ArchReadOnlyAndDesignDraftTests.test_02_evaluator_skips_llm_receipt_on_readonly_and_fails_closed_on_synthetic()`
	# @used-by :meth:`test_df_harness_s11_wave2e_arch.DfHarnessArchWave2eTests.test_evaluator_checks_response_receipts_and_runner()`
	# @used-by :meth:`test_noncode_audit_false_positives.NonCodeAuditFalsePositivesTests.test_host_os_audit_does_not_trigger_arch_or_turn_auditor_while_real_repo_defects_still_do()`
	# @used-by :meth:`test_noncode_audit_false_positives.NonCodeAuditFalsePositivesTests.test_response_unit_digest_ignores_external_host_os_section_with_workspace_root()`
	# @used-by :meth:`test_readonly_arch_triggers_and_provenance.ReadOnlyArchTriggersTests.test_genuine_arch_proposals_stay_significant_and_cached_across_prose_edits()`
	# @used-by :meth:`test_readonly_arch_triggers_and_provenance.ReadOnlyArchTriggersTests.test_non_architectural_readonly_m_responses_do_not_trigger_significant()`
	# @used-by :meth:`test_readonly_arch_triggers_and_provenance.ReadOnlyArchTriggersTests.test_r1_f1_f2_f3_f4_f5_spec_bypasses_subheadings_and_doc5_solution_caching()`
	# @used-by :meth:`test_readonly_triage_and_blocked_tier0_arch.ReadOnlyTriageAndBlockedTier0ArchTests.test_04_evaluator_runs_tier0_on_blocked_report_without_llm_receipt_or_finding_lock()`
	# @used-by :meth:`test_readonly_triage_and_blocked_tier0_arch.ReadOnlyTriageAndBlockedTier0ArchTests.test_08_trailing_blank_lines_and_commonmark_tilde_four_backtick_fences()`
	# @used-by :meth:`test_response_unit_digest_specification.ResponseUnitDigestSpecificationTests.test_arch_titled_doc5_containers_and_approved_ancestor_intro_stay_cached()`
	# @used-by :meth:`test_response_unit_digest_specification.ResponseUnitDigestSpecificationTests.test_atomic_m_arch_units_and_ungrounded_ancestor_slices_fail_closed()`
	# @used-by :meth:`test_response_unit_digest_specification.ResponseUnitDigestSpecificationTests.test_legacy_flat_doc5_and_non_chimera_lazy_package_extraction()`
	# @used-by :meth:`test_response_unit_digest_specification.ResponseUnitDigestSpecificationTests.test_mutations_to_leaf_unit_problem_context_or_ancestor_slices_fail_closed()`
	# @used-by :meth:`test_response_unit_digest_specification.ResponseUnitDigestSpecificationTests.test_non_architectural_prose_edits_and_preamble_reuse_approved_receipt()`
	# @used-by :meth:`test_response_unit_digest_specification.ResponseUnitDigestSpecificationTests.test_preamble_candidate_metadata_header_and_missing_legacy_package()`
	# @used-by :meth:`test_triage_split_and_regression_genealogy.TriageSplitAndRegressionGenealogyTests.test_02a_mixed_turn_and_builders_enforce_fatigue_and_skip_arch_receipts()`
	# @used-by :meth:`test_upwork_intake_and_blocked_report_e2e.UpworkIntakeAndBlockedReportE2ETests.test_04_adversarial_silent_blocked_report_client_prose_and_tier0_arch()`
	def evaluate_response(self, root: Path | None, turn: dict[str, Any] | None, response: str | None, *, blocked_report: bool=False, conversation_id: str | None=None, turn_state: dict[str, Any] | None=None) -> dict[str, Any]:
		text = response or ''
		# 2026-12-02 "Scope TriggerClassifier and TurnAuditor to workspace repos and guard RepoLinkResolver OSError": https://github.com/dmitry-ai/harness/issues/443
		ws_root = Path(root).resolve() if None is not root else None
		trig = TriggerClassifier.classify_markdown(text, is_issue=False, is_parent_issue=False, workspace_root=ws_root)
		# 2026-12-10 "Fix pure-triage boundary regressions F-5 and F-6 blocking #657 at HARD_MAX_ROUNDS": https://github.com/dmitry-ai/harness/issues/659
		patterns, violations = Evaluator.__evaluate_active_response(root, ws_root, turn, turn_state, text, trig, conversation_id, blocked_report=blocked_report)
		return {'verified': not violations, 'triggered': bool(trig['triggered']), 'significant': False if blocked_report else bool(trig['significant']), 'reasons': list(trig['reasons']), 'patterns': patterns, 'violations': violations}
