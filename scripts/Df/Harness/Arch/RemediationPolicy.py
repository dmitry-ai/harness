# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-07 "Add artifact-scoped epistemic convergence ledger and non-locking remediation gate": https://github.com/dmitry-ai/harness/issues/573
from __future__ import annotations
from collections.abc import Collection, Mapping, Sequence
from pathlib import Path
from typing import Any
class RemediationPolicy:
	DESIGN_SPLIT_THRESHOLD = 8
	# 2026-12-08 "Implement worktree single-pass audit, factual claim verifier, and ADR precedent store": https://github.com/dmitry-ai/harness/issues/613
	# @used-by :meth:`RemediationPolicy.decide()`
	@staticmethod
	def __build_adr_card(entry: Mapping[str, Any], normative_findings: Sequence[Mapping[str, Any]], round_idx: int) -> dict[str, Any]:
		from Df.Harness.Arch.FindingSignatureNormalizer import FindingSignatureNormalizer
		items = [{'id': f.get('id'), 'target': f.get('target'), 'symbol': f.get('symbol'), 'violation_class': f.get('violation_class'), 'precedent_key': FindingSignatureNormalizer.precedent_key(f), 'auditor_thesis': str(f.get('description') or '')[:300]} for f in normative_findings[:8]]
		return {'artifact_key': entry.get('artifact_key'), 'issue_url': entry.get('issue_url'), 'round_index': round_idx, 'disputed_findings': items, 'suggested_command': 'harness.py arch-record-adr-precedent'}
	# @used-by :meth:`RemediationPolicy.decide()`
	@staticmethod
	def __build_ledger(entry: Mapping[str, Any], thrash_reasons: Sequence[str], repeat_set: Collection[str], regression_set: Collection[str]) -> dict[str, Any]:
		return {'artifact_key': entry.get('artifact_key'), 'thrash_reasons': list(thrash_reasons), 'unresolved_signatures': sorted(repeat_set), 'regression_signatures': sorted(regression_set), 'tried_hashes': list(entry.get('seen_artifact_hashes') or ())[-8:], 'last_review_id': entry.get('last_review_id')}
	# 2026-12-22 "Implement Lyapunov pivot divergence trigger and clean-head builder gate": https://github.com/dmitry-ai/harness/issues/827
	# @used-by :meth:`RemediationPolicy.decide()`
	@staticmethod
	def __pivot_decision(entry: Mapping[str, Any], ledger: dict[str, Any], divergence: Mapping[str, Any]) -> dict[str, Any]:
		if 1 <= int(entry.get('pivot_count') or 0):
			r: dict[str, Any] = {'state': 'PIVOT_ESCALATION_READY', 'action': 'pivot_escalation_ready', 'anti_repeat_ledger': ledger, 'divergence': dict(divergence), 'message': 'Post-pivot divergence detected after MAX_AUTO_PIVOTS_PER_ARTIFACT (1): finish all sibling tasks first, then present the escalation card to the user.'}
		else:
			r = {'state': 'STRATEGIC_PIVOT_REQUIRED', 'action': 'strategic_pivot_required', 'anti_repeat_ledger': ledger, 'divergence': dict(divergence), 'message': 'Lyapunov divergence detected: run harness.py arch-prepare-pivot, invoke sterile arch-strategist, and commit via harness.py arch-record-pivot before re-running arch-prepare.'}
		return r
	# 2026-12-08 "Implement worktree single-pass audit, factual claim verifier, and ADR precedent store": https://github.com/dmitry-ai/harness/issues/613
	# 2026-12-14 "Remove HARD_BLOCKED and USER_ADR_REQUIRED round-cap locks from convergence gates": https://github.com/dmitry-ai/harness/issues/726
	# 2026-12-22 "Implement ReviewerIsolationPreToolGate and Tier-0 anti-strawman enforcement": https://github.com/dmitry-ai/harness/issues/816
	# 2026-12-22 "Implement Lyapunov pivot divergence trigger and clean-head builder gate": https://github.com/dmitry-ai/harness/issues/827
	# @used-by :meth:`Df.Harness.Arch.ConvergenceLedger.ConvergenceLedger.__commit_needs_changes_state()`
	# @used-by :meth:`test_arch_convergence_contracts.ArchConvergenceContractsTests.test_02_user_adr_and_hard_blocked_never_rotate_and_child_subagent_delegates()`
	# @used-by :meth:`test_arch_m92_wt2_isolation_gate.ArchM92Wt2IsolationGateTests.test_03_paradigm_matrix_tier0_strawman_rejection_and_remediation_stagnation()`
	# @used-by :meth:`test_arch_pivot_divergence_and_builder_gate.ArchPivotDivergenceAndBuilderGateTests.test_05_remediation_escalation_and_cli_pivot_builder_flag_roundtrip()`
	# @used-by :meth:`test_convergence_unlimited_rounds.ConvergenceUnlimitedRoundsTests.test_01_rounds_1_to_5_and_normative_disagreement_stay_converging()`
	@staticmethod
	def decide(entry: Mapping[str, Any], *, kind: str, participant_count: int, audit_clusters: Sequence[Sequence[str]], thrash_reasons: Sequence[str], repeat_set: Collection[str], regression_set: Collection[str], repo: Path | None=None, normative_findings: Sequence[Mapping[str, Any]]=(), round_idx: int=0, divergence: Mapping[str, Any] | None=None) -> dict[str, Any]:
		ledger = RemediationPolicy.__build_ledger(entry, thrash_reasons, repeat_set, regression_set)
		# 2026-12-08 "Remove TurnCompactionAdapter and CONTEXT_ROTATION_REQUIRED blocks from convergence gates": https://github.com/dmitry-ai/harness/issues/630
		if isinstance(divergence, Mapping) and True is divergence.get('diverged'):
			r = RemediationPolicy.__pivot_decision(entry, ledger, divergence)
		elif 2 <= int(entry.get('repeat_streak') or 0):
			r: dict[str, Any] = {'state': 'CONVERGING', 'action': 'revise_paradigm_or_record_adr', 'anti_repeat_ledger': ledger, 'message': 'Stagnation threshold reached (repeat_streak >= 2): revise the selected architectural paradigm rather than tuning weights, or obtain explicit user authorization and record harness.py arch-record-adr-precedent.'}
		elif 'design' == kind and RemediationPolicy.DESIGN_SPLIT_THRESHOLD < participant_count:
			r = {'state': 'CONVERGING', 'action': 'split_design_into_child_tasks', 'suggested_clusters': [list(c) for c in audit_clusters], 'anti_repeat_ledger': ledger, 'message': 'Resolve autonomously inside the active turn: split oversized design (> 8 modules) into bounded child tasks (<= 8 modules) or delegate to a child self subagent (invoke_subagent) without re-submitting tried hashes in the Anti-Repeat Ledger.'}
		elif 'code_diff' == kind:
			r = {'state': 'CONVERGING', 'action': 'add_red_first_test_or_delegate_self', 'anti_repeat_ledger': ledger, 'message': 'Resolve autonomously inside the active turn: add a behavioral Red-First test under tests/, split the subtask, or delegate the fix to a child self subagent (invoke_subagent) without calling --blocked-report or re-submitting tried artifact hashes.'}
		else:
			r = {'state': 'CONVERGING', 'action': 'anti_repeat_guidance', 'anti_repeat_ledger': ledger, 'message': 'Resolve autonomously inside the active turn (behavioral test, subtask split, or child self subagent via invoke_subagent) without re-submitting tried artifact hashes in the Anti-Repeat Ledger.'}
		if (not entry.get('adr_escalated')) and 2 <= round_idx and normative_findings:
			r['adr_escalation_card'] = RemediationPolicy.__build_adr_card(entry, normative_findings, round_idx)
		return r
