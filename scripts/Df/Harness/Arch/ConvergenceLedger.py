# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-07 "Add artifact-scoped epistemic convergence ledger and non-locking remediation gate": https://github.com/dmitry-ai/harness/issues/573
# 2026-12-08 "Implement ReviewLedgerWriter and bounded Round 2 delta convergence": https://github.com/dmitry-ai/harness/issues/611
from __future__ import annotations
from collections.abc import Mapping, Sequence
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import json
import sqlite3
# 2026-12-08 "Implement worktree single-pass audit, factual claim verifier, and ADR precedent store": https://github.com/dmitry-ai/harness/issues/613
from Df.Harness.Arch.AdrPrecedentStore import AdrPrecedentStore
# 2026-12-08 "Decompose DesignProxyEvaluator and ConvergenceLedger for CODE-4 headroom": https://github.com/dmitry-ai/harness/issues/615
from Df.Harness.Arch.ConvergenceMetricsEvaluator import ConvergenceMetricsEvaluator
from Df.Harness.Arch.DeltaPinnedAudit import DeltaPinnedAudit
from Df.Harness.Arch.FindingSignatureNormalizer import FindingSignatureNormalizer
from Df.Harness.Arch.RemediationPolicy import RemediationPolicy
from Df.Harness.Arch.ReviewPackageState import ReviewPackageState
# 2026-12-08 "Remove TurnCompactionAdapter and CONTEXT_ROTATION_REQUIRED blocks from convergence gates": https://github.com/dmitry-ai/harness/issues/630
class ConvergenceLedger:
	CONVERGING = 'CONVERGING'
	DELTA_VERIFY = 'DELTA_VERIFY'
	LOW_NOVELTY_RATIO = 0.98
	MAX_AUTO_PIVOTS_PER_ARTIFACT = 1
	MAX_BONUS_ROUNDS = 1
	MAX_ROUNDS = 2
	# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
	MAX_WARM_ROUNDS = 2
	OPEN = 'OPEN'
	# 2026-12-22 "Implement Lyapunov pivot divergence trigger and clean-head builder gate": https://github.com/dmitry-ai/harness/issues/827
	PIVOT_BUILDER_REQUIRED = 'PIVOT_BUILDER_REQUIRED'
	PIVOT_ESCALATION_READY = 'PIVOT_ESCALATION_READY'
	REPEAT_STREAK_LIMIT = 2
	STRATEGIC_PIVOT_REQUIRED = 'STRATEGIC_PIVOT_REQUIRED'
	WARM_CACHE_TTL_SECONDS = 600
	WARM_REWRITE_RATIO_LIMIT = 0.5
	# 2026-12-14 "Remove HARD_BLOCKED and USER_ADR_REQUIRED round-cap locks from convergence gates": https://github.com/dmitry-ai/harness/issues/726
	__COMPACT_TYPES = frozenset({'checkpoint', 'compacted', 'context_compacted'})
	__LEGACY_RETIRED_STATES = frozenset({'CONTEXT_ROTATION_REQUIRED', 'HARD_BLOCKED', 'USER_ADR_REQUIRED'})
	# 2026-12-22 "Implement M-92 compact review input projection and ModuleBlobStore": https://github.com/dmitry-ai/harness/issues/815
	# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
	# @used-by :meth:`ConvergenceLedger.record_verdict()`
	@staticmethod
	def __apply_approved(entry: dict[str, Any], pkg: Mapping[str, Any], pkg_sha: str, review_id: str, parent_id: str, now_iso: str) -> None:
		mod_hashes = dict(pkg.get('module_hashes') or {})
		spec_txt = str(pkg.get('spec_text') or pkg.get('response_text') or '') or None
		entry.update({'state': ConvergenceLedger.OPEN, 'total_rounds': 0, 'effective_rounds': 0, 'max_rounds': ConvergenceLedger.MAX_ROUNDS, 'rotation_epoch': 0, 'repeat_streak': 0, 'rounds_since_pivot': 0, 'pivot_base_sloc': 0, 'blocking_counts_history': [], 'divergence': None, 'failed_boundary_class': None, 'pivot_target_sloc_cap': None, 'banned_boundary_classes': [], 'last_signatures': [], 'resolved_signatures': [], 'seen_artifact_hashes': [], 'last_spec_text': None, 'round1_package_sha256': None, 'round1_findings': [], 'round1_module_hashes': {}, 'round1_flagged_modules': [], 'cycle_open_sigs': [], 'cycle_flagged_modules': [], 'remediation': None, 'thrash_reasons': [], 'rotation_pending': False, 'clean_module_hashes': mod_hashes, 'last_approved_module_hashes': mod_hashes, 'last_approved_spec_text': spec_txt, 'base_approved_sha256': pkg_sha, 'last_approved_sha256': pkg_sha, 'last_review_id': review_id, 'last_parent_id': parent_id, 'active_reviewer_id': None, 'warm_rounds_used': 0, 'last_reviewer_final_step': None, 'last_verdict_at': None, 'reviewer_compacted': False, 'updated_at': now_iso})
	# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
	# @used-by :meth:`ConvergenceLedger.record_verdict()`
	@staticmethod
	def __apply_warm_state(entry: dict[str, Any], index: Mapping[str, Any], review_id: str, now_iso: str, *, reviewer_id: str | None=None, reviewer_final_step: int | None=None) -> None:
		eff_rev, eff_step, compacted = ConvergenceLedger.__resolve_warm_reviewer(index, review_id, reviewer_id, reviewer_final_step)
		if eff_rev:
			prev_rev, eff_low = (str(entry.get('active_reviewer_id') or '').strip().lower(), eff_rev.lower())
			prior_seen = prev_rev != eff_low and any((isinstance(r, Mapping) and str(r.get('reviewer_id') or '').strip().lower() == eff_low and r.get('review_id') != review_id for r in (*(index.get('reviews') or ()), *(index.get('aborted_dispatches') or ()))))
			used = ConvergenceLedger.MAX_WARM_ROUNDS if prior_seen else (int(entry.get('warm_rounds_used') or 0) + 1 if prev_rev == eff_low else 0)
			next_active = None if compacted or ConvergenceLedger.MAX_WARM_ROUNDS <= used else eff_rev
			entry.update({'active_reviewer_id': next_active, 'warm_rounds_used': used, 'last_reviewer_final_step': eff_step, 'last_verdict_at': now_iso, 'reviewer_compacted': compacted})
	# 2026-12-08 "Decompose DesignProxyEvaluator and ConvergenceLedger for CODE-4 headroom": https://github.com/dmitry-ai/harness/issues/615
	# @used-by :meth:`ConvergenceLedger.record_verdict()`
	@staticmethod
	def __apply_needs_changes(index: Mapping[str, Any], entry: dict[str, Any], pkg: Mapping[str, Any], verdict: Mapping[str, Any], pkg_sha: str, review_id: str, parent_id: str, now_iso: str, *, findings_override: Sequence[Mapping[str, Any]] | None=None) -> None:
		round_idx = int(entry.get('total_rounds') or 0) + 1
		mod_hashes = dict(pkg.get('module_hashes') or {})
		raw_f = list(findings_override) if None is not findings_override else list(verdict.get('findings') or ())
		# 2026-12-08 "Implement worktree single-pass audit, factual claim verifier, and ADR precedent store": https://github.com/dmitry-ai/harness/issues/613
		eff_findings = AdrPrecedentStore.filter_uncovered_findings(index, raw_f)
		prev_spec = str(entry.get('last_spec_text') or '')
		ConvergenceMetricsEvaluator.update_cycle_baseline(entry, round_idx, pkg, pkg_sha, eff_findings)
		classified = DeltaPinnedAudit.classify_late_discoveries(eff_findings, round_index=round_idx, round1_module_hashes=entry.get('round1_module_hashes') or {}, current_module_hashes=mod_hashes, round1_flagged_modules=entry.get('round1_flagged_modules') or ())
		all_sigs, active_sigs, late_only = ConvergenceMetricsEvaluator.split_signatures(classified)
		still_open = ConvergenceLedger.__open_artifact_sigs(index, str(entry.get('artifact_key') or ''))
		prev_sigs = set(entry.get('last_signatures') or ())
		metrics = ConvergenceMetricsEvaluator.compute_metrics(entry, pkg, round_idx, prev_spec, classified, all_sigs, active_sigs, late_only, mod_hashes, still_open, max_rounds_base=ConvergenceLedger.MAX_ROUNDS, max_bonus_rounds=ConvergenceLedger.MAX_BONUS_ROUNDS, repeat_streak_limit=ConvergenceLedger.REPEAT_STREAK_LIMIT, low_novelty_ratio=ConvergenceLedger.LOW_NOVELTY_RATIO)
		dv = DeltaPinnedAudit.evaluate_delta_verify({**dict(verdict), 'findings': eff_findings}, pkg_sha)
		clean_hashes = DeltaPinnedAudit.compute_clean_module_hashes(mod_hashes, eff_findings)
		ConvergenceLedger.__commit_needs_changes_state(entry, pkg, pkg_sha, review_id, parent_id, now_iso, round_idx, metrics, dv, clean_hashes, eff_findings, prev_sigs)
	# 2026-12-08 "Remove TurnCompactionAdapter and CONTEXT_ROTATION_REQUIRED blocks from convergence gates": https://github.com/dmitry-ai/harness/issues/630
	# 2026-12-14 "Remove HARD_BLOCKED and USER_ADR_REQUIRED round-cap locks from convergence gates": https://github.com/dmitry-ai/harness/issues/726
	# @used-by :meth:`ConvergenceLedger.consume_rotation_on_prepare()`
	@staticmethod
	def __can_rotate(entry: Mapping[str, Any], parent_id: str | None, unblock: str | None) -> bool:
		last_p = str(entry.get('last_parent_id') or '').strip().lower()
		cur_p = str(parent_id or '').strip().lower()
		return 'cached_approval' != unblock and bool(cur_p) and bool(last_p) and cur_p != last_p and bool(entry.get('remediation'))
	# 2026-12-14 "Remove HARD_BLOCKED and USER_ADR_REQUIRED round-cap locks from convergence gates": https://github.com/dmitry-ai/harness/issues/726
	# 2026-12-22 "Implement Lyapunov pivot divergence trigger and clean-head builder gate": https://github.com/dmitry-ai/harness/issues/827
	# @used-by :meth:`ConvergenceLedger.__apply_needs_changes()`
	@staticmethod
	def __commit_needs_changes_state(entry: dict[str, Any], pkg: Mapping[str, Any], pkg_sha: str, review_id: str, parent_id: str, now_iso: str, round_idx: int, m: dict[str, Any], dv: dict[str, Any], clean_hashes: dict[str, str], eff_findings: Sequence[Mapping[str, Any]], prev_sigs: set[str]) -> None:
		from Df.Harness.Arch.PivotDivergenceSpecification import PivotDivergenceSpecification
		entry.update({'total_rounds': round_idx, 'effective_rounds': m['effective_rounds'], 'max_rounds': m['max_rounds'], 'repeat_streak': m['repeat_streak'], 'last_signatures': sorted(m['all_sigs']), 'resolved_signatures': sorted(m['resolved']), 'seen_artifact_hashes': m['seen_hashes'][-32:], 'last_norm_text': m['norm_txt'], 'last_module_hashes': dict(pkg.get('module_hashes') or {}), 'last_review_id': review_id, 'last_parent_id': parent_id, 'thrash_reasons': m['thrash_reasons'], 'updated_at': now_iso})
		if clean_hashes:
			entry['clean_module_hashes'] = clean_hashes
		piv_div = PivotDivergenceSpecification.apply_needs_changes_divergence(entry, pkg, m, eff_findings, prev_sigs)
		if (not m['thrash_reasons']) and None is piv_div:
			entry.update({'state': ConvergenceLedger.DELTA_VERIFY if dv['eligible'] else ConvergenceLedger.CONVERGING, 'remediation': None})
			if dv['eligible']:
				entry['base_approved_sha256'] = dv['base_approved_sha256']
		else:
			repo_p = Path(pkg['target_repo']) if pkg.get('target_repo') else None
			decision = RemediationPolicy.decide(entry, kind=str(pkg.get('subject_kind') or 'design'), participant_count=m['participant_count'], audit_clusters=pkg.get('audit_clusters') or (), thrash_reasons=m['thrash_reasons'], repeat_set=m['repeat_set'], regression_set=m['regression_set'], repo=repo_p, normative_findings=m['normative'], round_idx=round_idx, divergence=piv_div)
			# 2026-12-08 "Remove TurnCompactionAdapter and CONTEXT_ROTATION_REQUIRED blocks from convergence gates": https://github.com/dmitry-ai/harness/issues/630
			entry.update({'state': decision['state'], 'remediation': decision, 'rotation_pending': False})
	# 2026-12-08 "Remove TurnCompactionAdapter and CONTEXT_ROTATION_REQUIRED blocks from convergence gates": https://github.com/dmitry-ai/harness/issues/630
	# 2026-12-14 "Remove HARD_BLOCKED and USER_ADR_REQUIRED round-cap locks from convergence gates": https://github.com/dmitry-ai/harness/issues/726
	# 2026-12-14 "Enforce artifact-hash anti-ping-pong and guarded sibling supersession lifecycle": https://github.com/dmitry-ai/harness/issues/733
	# 2026-12-22 "Implement Lyapunov pivot divergence trigger and clean-head builder gate": https://github.com/dmitry-ai/harness/issues/827
	# @used-by :meth:`ConvergenceLedger.check_prepare_allowed()`
	@staticmethod
	def __evaluate_entry_prepare(entry: Any, *, artifact_hash: str | None=None, store_root: Path | None=None, sess_root: Path | None=None, pivot_builder_id: str | None=None, parent_id: str | None=None, native_ctx: Mapping[str, Any] | None=None) -> dict[str, Any]:
		from Df.Harness.Arch.PivotDivergenceSpecification import PivotDivergenceSpecification
		if not isinstance(entry, Mapping):
			r: dict[str, Any] = {'allowed': True, 'reason': None, 'state': ConvergenceLedger.OPEN, 'unblock': None}
		elif None is not (piv := PivotDivergenceSpecification.evaluate_prepare_state(entry, store_root=store_root, sess_root=sess_root, pivot_builder_id=pivot_builder_id, parent_id=parent_id, native_ctx=native_ctx)):
			r = piv
		elif None is not artifact_hash and artifact_hash in (entry.get('seen_artifact_hashes') or ()):
			r = {'allowed': False, 'reason': 'Identical rejected artifact hash already failed arch-auditor (ping-pong resubmission blocked); modify code or spec, decompose into bounded child tasks, or delegate remediation to a self subagent before re-running arch-prepare (never exit via --blocked-report).', 'state': ConvergenceLedger.CONVERGING, 'unblock': None}
		else:
			st = ConvergenceLedger.CONVERGING if entry.get('state') in ConvergenceLedger.__LEGACY_RETIRED_STATES else str(entry.get('state') or ConvergenceLedger.OPEN)
			r = {'allowed': True, 'reason': None, 'state': st, 'unblock': None}
		return r
	# @used-by :meth:`ConvergenceLedger.delta_context_for_prepare()`
	@staticmethod
	def __has_existing_package(index: Mapping[str, Any], subject_sha256: str | None, key: str) -> bool:
		return bool(subject_sha256) and any((isinstance(item, Mapping) and item.get('subject_sha256') == subject_sha256 and ReviewPackageState.ABORTED != item.get('state') and ConvergenceLedger.artifact_key(item.get('issue_url'), str(item.get('subject_kind') or 'design'), target_repo=item.get('target_repo')) == key for item in (index.get('packages') or {}).values()))
	# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
	# @used-by :meth:`ConvergenceLedger.detect_proof_compaction()`
	@staticmethod
	def __jsonl_compacted(log_p: Path) -> bool:
		r = False
		try:
			for ln in log_p.read_text(encoding='utf-8', errors='replace').splitlines():
				if ln.strip().startswith('{') and any((tok in ln.lower() for tok in ConvergenceLedger.__COMPACT_TYPES)):
					row = json.loads(ln)
					rt = str(row.get('type') or '').lower() if isinstance(row, dict) else ''
					pt = str(row['payload'].get('type') or '').lower() if isinstance(row, dict) and isinstance(row.get('payload'), dict) else ''
					if rt in ConvergenceLedger.__COMPACT_TYPES or (rt in ('event_msg', 'response_item') and pt in ConvergenceLedger.__COMPACT_TYPES):
						r = True
						break
		except (OSError, ValueError):
			r = False
		return r
	# @used-by :meth:`ConvergenceLedger.__apply_needs_changes()`
	@staticmethod
	def __open_artifact_sigs(index: Mapping[str, Any], key: str) -> set[str]:
		return {FindingSignatureNormalizer.signature(f) for f in index.get('open_findings') or () if isinstance(f, Mapping) and 'open' == f.get('status') and ConvergenceLedger.artifact_key(f.get('issue_url'), str(f.get('subject_kind') or 'design'), target_repo=f.get('target_repo')) == key}
	# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
	# @used-by :meth:`ConvergenceLedger.detect_proof_compaction()`
	@staticmethod
	def __sqlite_compacted(log_p: Path, reviewer_id: Any, final_step: Any) -> bool:
		sid = str(reviewer_id or '').strip()
		has_step = isinstance(final_step, int) and (not isinstance(final_step, bool))
		r = False
		if sid:
			try:
				with closing(sqlite3.connect(log_p.resolve().as_uri() + '?mode=ro', uri=True, timeout=0.5)) as conn:
					sql = "SELECT 1 FROM session_message WHERE LOWER(session_id)=LOWER(?) AND type='compaction'" + (' AND seq<=? LIMIT 1' if has_step else ' LIMIT 1')
					r = None is not conn.execute(sql, (sid, final_step) if has_step else (sid,)).fetchone()
			except (OSError, sqlite3.Error):
				r = False
		return r
	# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
	# @used-by :meth:`ConvergenceLedger.__apply_warm_state()`
	@staticmethod
	def __resolve_warm_reviewer(index: Mapping[str, Any], review_id: str, reviewer_id: str | None, reviewer_final_step: int | None) -> tuple[str | None, int | None, bool]:
		matched = next((it for it in reversed(index.get('reviews') or ()) if isinstance(it, Mapping) and it.get('review_id') == review_id), None)
		eff_rev = str(reviewer_id or (matched.get('reviewer_id') if None is not matched else '') or (review_id.split(':', 1)[0] if ':' in review_id else '')).strip() or None
		raw_step = reviewer_final_step if None is not reviewer_final_step else (matched.get('reviewer_final_step') if None is not matched else None)
		compacted = bool(matched.get('reviewer_compacted')) if None is not matched else False
		return (eff_rev, raw_step if isinstance(raw_step, int) and (not isinstance(raw_step, bool)) else None, compacted)
	# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
	# @used-by :meth:`ConvergenceLedger.evaluate_warm_continuation()`
	@staticmethod
	def __warm_reset_reason(entry: Mapping[str, Any], module_hashes: Mapping[str, str] | None, now_iso: str | None, reviewer_compacted: bool) -> str | None:
		checks = ((ConvergenceLedger.OPEN == entry.get('state'), 'artifact_open'), (reviewer_compacted or bool(entry.get('reviewer_compacted')), 'reviewer_compacted'), (ConvergenceLedger.MAX_WARM_ROUNDS <= int(entry.get('warm_rounds_used') or 0), 'max_warm_rounds_reached'), (not str(entry.get('active_reviewer_id') or '').strip(), 'no_active_reviewer'), (ConvergenceLedger.__warm_ttl_expired(entry.get('last_verdict_at'), now_iso), 'cache_ttl_expired'), (None is not module_hashes and ConvergenceLedger.WARM_REWRITE_RATIO_LIMIT < ConvergenceLedger.__warm_rewrite_ratio(entry.get('last_module_hashes') or {}, module_hashes), 'module_rewrite_exceeded'))
		return next((msg for cond, msg in checks if cond), None)
	# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
	# @used-by :meth:`ConvergenceLedger.__warm_reset_reason()`
	@staticmethod
	def __warm_rewrite_ratio(prev_h: Mapping[str, str], cur_h: Mapping[str, str]) -> float:
		union = set(prev_h) | set(cur_h)
		return sum((1 for k in union if prev_h.get(k) != cur_h.get(k))) / len(union) if union else 0.0
	# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
	# @used-by :meth:`ConvergenceLedger.__warm_reset_reason()`
	@staticmethod
	def __warm_ttl_expired(last_verdict_at: Any, now_iso: str | None) -> bool:
		r = True
		if isinstance(last_verdict_at, str) and last_verdict_at.strip():
			try:
				prev_dt = datetime.fromisoformat(last_verdict_at.strip().replace('Z', '+00:00'))
				now_dt = datetime.fromisoformat(now_iso.strip().replace('Z', '+00:00')) if isinstance(now_iso, str) and now_iso.strip() else datetime.now(timezone.utc)
				r = ConvergenceLedger.WARM_CACHE_TTL_SECONDS < (now_dt - prev_dt).total_seconds()
			except ValueError:
				r = True
		return r
	# @used-by :meth:`ConvergenceLedger.__has_existing_package()`
	# @used-by :meth:`ConvergenceLedger.__open_artifact_sigs()`
	# @used-by :meth:`ConvergenceLedger.check_prepare_allowed()`
	# @used-by :meth:`ConvergenceLedger.consume_rotation_on_prepare()`
	# @used-by :meth:`ConvergenceLedger.delta_context_for_prepare()`
	# @used-by :meth:`ConvergenceLedger.evaluate_warm_continuation()`
	# @used-by :meth:`ConvergenceLedger.open_blocking_finding_ids()`
	# @used-by :meth:`ConvergenceLedger.record_verdict()`
	# @used-by :meth:`ConvergenceLedger.round_start_step_for_reviewer()`
	# @used-by :meth:`Df.Harness.Arch.PivotSupersessionSpecification.PivotSupersessionSpecification.__matches_scope()`
	# @used-by :meth:`Df.Harness.Arch.ReviewCli.ReviewCli.__exec_arch_record_adr_precedent()`
	# @used-by :meth:`Df.Harness.Arch.ReviewLedgerWriter.ReviewLedgerWriter.__evaluate_round2_scope()`
	# @used-by :meth:`Df.Harness.Arch.ReviewLedgerWriter.ReviewLedgerWriter.persist_review_index()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.prepare_package()`
	# @used-by :meth:`Df.Harness.Arch.ScopedBoundaryRulingSpecification.ScopedBoundaryRulingSpecification.__finding_artifact_key()`
	# @used-by :meth:`Df.Harness.Arch.ScopedBoundaryRulingSpecification.ScopedBoundaryRulingSpecification.filter_unwaived_finding_ids()`
	# @used-by :meth:`Df.Harness.Arch.ScopedBoundaryRulingSpecification.ScopedBoundaryRulingSpecification.ruling_for_artifact()`
	# @used-by :meth:`Df.Harness.Arch.StrategicPivotPackager.StrategicPivotPackager.__compact_prior_findings()`
	# @used-by :meth:`Df.Harness.Arch.StrategicPivotPackager.StrategicPivotPackager.__failed_boundary_class()`
	# @used-by :meth:`Df.Harness.Arch.StrategicPivotPackager.StrategicPivotPackager.prepare_pivot()`
	# @used-by :meth:`test_arch_clean_slate_cegar_pivot.ArchCleanSlateCegarPivotReplayTests.test_01_replay_778_r1_to_r15_divergence_rollback_supersession_and_boundary_ruling()`
	# @used-by :meth:`test_arch_clean_slate_cegar_pivot.ArchCleanSlateCegarPivotReplayTests.test_02_replay_778_r16_to_r21_post_pivot_clean_builder_converges_without_false_reset()`
	# @used-by :meth:`test_arch_clean_slate_cegar_pivot.ArchCleanSlateCegarPivotReplayTests.test_03_replay_502_shell_regex_thrashing_caught_early_with_true_norm_conflict_escalation()`
	# @used-by :meth:`test_arch_clean_slate_cegar_pivot.ArchCleanSlateCegarPivotReplayTests.test_05_negative_security_matrix_envelope_spoof_builder_and_invariant_waiver_blocks()`
	# @used-by :meth:`test_arch_convergence_contracts.ArchConvergenceContractsTests.test_02_user_adr_and_hard_blocked_never_rotate_and_child_subagent_delegates()`
	# @used-by :meth:`test_arch_m92_wt1_projector_and_blobs.ArchM92Wt1ProjectorAndBlobsTests.test_05_per_file_diff_cap_removal_diff_and_adr_precedent_exclusion()`
	# @used-by :meth:`test_arch_m92_wt4_warm_continuation.ArchM92Wt4WarmContinuationTests.test_07_r2_fixes_opencode_and_codex_compaction_detectors()`
	# @used-by :meth:`test_arch_pivot_divergence_and_builder_gate.ArchPivotDivergenceAndBuilderGateTests.test_02_convergence_ledger_captures_merge_base_transitions_on_linked_worktree_and_honors_ruling()`
	# @used-by :meth:`test_arch_pivot_divergence_and_builder_gate.ArchPivotDivergenceAndBuilderGateTests.test_04_epistemic_gate_blocks_pivot_required_and_verifies_writable_builder_receipt()`
	# @used-by :meth:`test_arch_pivot_divergence_and_builder_gate.ArchPivotDivergenceAndBuilderGateTests.test_07_r1_review_store_post_pivot_caps_and_approval_reset()`
	# @used-by :meth:`test_arch_pivot_supersession_and_boundary_ruling.ArchPivotSupersessionAndBoundaryRulingTests.test_01_pivot_supersession_marks_deleted_and_reset_module_findings_non_blocking()`
	# @used-by :meth:`test_arch_pivot_supersession_and_boundary_ruling.ArchPivotSupersessionAndBoundaryRulingTests.test_03_scoped_boundary_ruling_changes_subject_digest_and_artifact_hash_without_code_edit()`
	# @used-by :meth:`test_arch_pivot_supersession_and_boundary_ruling.ArchPivotSupersessionAndBoundaryRulingTests.test_04_ruling_downgrades_out_of_scope_vectors_on_r1_and_r2_but_never_waives_data_flow_or_violated_invariant()`
	# @used-by :meth:`test_arch_pivot_supersession_and_boundary_ruling.ArchPivotSupersessionAndBoundaryRulingTests.test_05_r1_isolation_pattern_gate_and_violated_persistence()`
	# @used-by :meth:`test_arch_pivot_supersession_and_boundary_ruling.ArchPivotSupersessionAndBoundaryRulingTests.test_06_r1_r2_delta_composition_pivot_scope_and_remediation()`
	# @used-by :meth:`test_arch_strategic_pivot_store_and_reset.ArchStrategicPivotStoreAndResetTests.test_01_sterile_packager_builds_blob_diffs_and_verified_pivot_input()`
	# @used-by :meth:`test_arch_strategic_pivot_store_and_reset.ArchStrategicPivotStoreAndResetTests.test_02_tier0_validator_checks_boundary_classes_ast_reuse_and_spec_under_50ms()`
	# @used-by :meth:`test_arch_strategic_pivot_store_and_reset.ArchStrategicPivotStoreAndResetTests.test_04_strategic_pivot_store_atomic_record_supersession_ruling_and_builder_prompt()`
	# @used-by :meth:`test_arch_strategic_pivot_store_and_reset.ArchStrategicPivotStoreAndResetTests.test_05_true_norm_conflict_and_cli_registration_roundtrip()`
	# @used-by :meth:`test_arch_strategic_pivot_store_and_reset.ArchStrategicPivotStoreAndResetTests.test_06_r1_fixes_declared_alt_parsing_parent_turn_isolation_and_atomic_precondition_guard()`
	# @used-by :meth:`test_arch_worktree_claims_and_adr_precedents.ArchWorktreeClaimsAndAdrPrecedentsTests.test_04b_post_round2_normative_escalation_and_adr_unblock_lifecycle()`
	# @used-by :meth:`test_arch_worktree_claims_and_adr_precedents.ArchWorktreeClaimsAndAdrPrecedentsTests.test_05_cli_commands_registration_and_protocol_parity()`
	# @used-by :meth:`test_convergence_sibling_supersession_and_not_planned.ConvergenceSiblingAndNotPlannedTests.test_01_anti_ping_pong_hash_block_and_dead_post_adr_bonus_removed()`
	# @used-by :meth:`test_convergence_unlimited_rounds.ConvergenceUnlimitedRoundsTests.test_01_rounds_1_to_5_and_normative_disagreement_stay_converging()`
	# @used-by :meth:`test_convergence_unlimited_rounds.ConvergenceUnlimitedRoundsTests.test_02_legacy_retired_lock_states_unblocked_while_single_flight_enforced()`
	# @used-by :meth:`test_paradigm_invariants_and_contract_locks.ParadigmInvariantsAndContractLocksTests.test_04_executable_contract_locks_roundtrip_subtasks_1_to_4()`
	# @used-by :meth:`test_tier0_symbol_contract_verifier.Tier0SymbolContractVerifierTests.test_05_resolve_default_repo_acyclic_kind_scoping_and_convergence_key_roundtrip()`
	@staticmethod
	def artifact_key(issue_url: str | None, kind: str, *, target_repo: str | None=None) -> str:
		norm_iss = str(issue_url or '').strip().lower()
		norm_repo = str(target_repo or '').strip().replace('\\', '/').rstrip('/').casefold()
		if norm_iss and 'code_diff' == kind and norm_repo:
			r = f'{norm_iss}::{kind}::{norm_repo}'
		elif norm_iss:
			r = f'{norm_iss}::{kind}'
		else:
			r = f"no-issue::{norm_repo or 'local'}::{kind}"
		return r
	# 2026-12-14 "Remove HARD_BLOCKED and USER_ADR_REQUIRED round-cap locks from convergence gates": https://github.com/dmitry-ai/harness/issues/726
	# @used-by :meth:`Df.Harness.Arch.ReviewLedgerWriter.ReviewLedgerWriter.apply_dispatches()`
	@staticmethod
	def check_dispatch_allowed(index: Mapping[str, Any], package_refs: tuple[str, ...] | list[str], *, parent_id: str | None=None) -> dict[str, Any]:
		r: dict[str, Any] = {'allowed': True, 'reason': None, 'state': ConvergenceLedger.OPEN}
		for ref in package_refs:
			found = ReviewPackageState.find_package(index, ref)
			if None is found:
				continue
			pkg_sha, pkg_entry = found
			pending = ReviewPackageState.pending_dispatched(index, parent_id=parent_id or pkg_entry.get('parent_id'), issue_url=pkg_entry.get('issue_url'), subject_kind=pkg_entry.get('subject_kind'), exclude_pkg_sha=pkg_sha)
			if pending:
				r = {'allowed': False, 'state': 'DISPATCHED', 'reason': f"An arch-auditor package ({pending[0].get('package')}) is already DISPATCHED in this scope; record its verdict with arch-record-review or abort it with arch-abort-dispatch."}
				break
		return r
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__prepare_convergence_guard()`
	# @used-by :meth:`Df.Harness.Gate.EpistemicConvergenceGate.EpistemicConvergenceGate.__check_ledger_prepare()`
	# @used-by :meth:`test_arch_epistemic_convergence.EpistemicConvergenceTests.test_04_design_split_and_compaction_guard()`
	# @used-by :meth:`test_convergence_unlimited_rounds.ConvergenceUnlimitedRoundsTests.test_02_legacy_retired_lock_states_unblocked_while_single_flight_enforced()`
	@staticmethod
	def check_prepare_allowed(index: Mapping[str, Any], *, issue_url: str | None, kind: str, parent_id: str | None=None, target_repo: str | None=None, repo: Path | None=None, participant_count: int=0, cached_approval: bool=False, compaction_count: int=0, artifact_hash: str | None=None, store_root: Path | None=None, sess_root: Path | None=None, pivot_builder_id: str | None=None, native_ctx: Mapping[str, Any] | None=None) -> dict[str, Any]:
		# 2026-12-08 "Remove TurnCompactionAdapter and CONTEXT_ROTATION_REQUIRED blocks from convergence gates": https://github.com/dmitry-ai/harness/issues/630
		if cached_approval:
			r: dict[str, Any] = {'allowed': True, 'reason': None, 'state': ConvergenceLedger.OPEN, 'unblock': 'cached_approval'}
		else:
			key = ConvergenceLedger.artifact_key(issue_url, kind, target_repo=target_repo)
			ledgers = index.get('convergence_ledgers') or {}
			entry = ledgers.get(key) if isinstance(ledgers, Mapping) else None
			# 2026-12-14 "Enforce artifact-hash anti-ping-pong and guarded sibling supersession lifecycle": https://github.com/dmitry-ai/harness/issues/733
			r = ConvergenceLedger.__evaluate_entry_prepare(entry, artifact_hash=artifact_hash, store_root=store_root, sess_root=sess_root, pivot_builder_id=pivot_builder_id, parent_id=parent_id, native_ctx=native_ctx)
		return r
	# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
	# @used-by :meth:`Df.Harness.Arch.DispatchAborter.DispatchAborter.__commit_abort()`
	@staticmethod
	def clear_active_reviewer(index: dict[str, Any], *, reviewer_id: str | None=None, artifact_key: str | None=None) -> bool:
		mutated, rev_low = (False, str(reviewer_id or '').strip().lower())
		for key, entry in (index.get('convergence_ledgers') or {}).items():
			if isinstance(entry, dict) and (None is artifact_key or key == artifact_key):
				cur_rev = str(entry.get('active_reviewer_id') or '').strip().lower()
				if cur_rev and ((not rev_low) or cur_rev == rev_low):
					entry.update({'active_reviewer_id': None, 'last_reviewer_final_step': None})
					mutated = True
		return mutated
	# @used-by :meth:`Df.Harness.Arch.ReviewLedgerWriter.ReviewLedgerWriter.register_package_index()`
	# @used-by :meth:`test_arch_convergence_contracts.ArchConvergenceContractsTests.test_02_user_adr_and_hard_blocked_never_rotate_and_child_subagent_delegates()`
	# @used-by :meth:`test_convergence_unlimited_rounds.ConvergenceUnlimitedRoundsTests.test_02_legacy_retired_lock_states_unblocked_while_single_flight_enforced()`
	@staticmethod
	def consume_rotation_on_prepare(index: dict[str, Any], *, issue_url: str | None, kind: str, parent_id: str | None, target_repo: str | None=None, unblock: str | None=None) -> None:
		from Df.Harness.Arch.PivotDivergenceSpecification import PivotDivergenceSpecification
		key = ConvergenceLedger.artifact_key(issue_url, kind, target_repo=target_repo)
		PivotDivergenceSpecification.capture_prepare_base_sha(index, key=key, issue_url=issue_url, kind=kind, target_repo=target_repo)
		entry = (index.get('convergence_ledgers') or {}).get(key) if isinstance(index.get('convergence_ledgers'), dict) else None
		if isinstance(entry, dict) and ConvergenceLedger.__can_rotate(entry, parent_id, unblock):
			entry.update({'rotation_epoch': int(entry.get('rotation_epoch') or 0) + 1, 'repeat_streak': 0, 'state': ConvergenceLedger.CONVERGING, 'remediation': None, 'rotation_pending': False})
		elif isinstance(entry, dict) and ConvergenceLedger.PIVOT_BUILDER_REQUIRED == entry.get('state') and 'pivot_builder_verified' == unblock:
			entry.update({'state': ConvergenceLedger.CONVERGING, 'remediation': None})
	# 2026-12-22 "Implement M-92 compact review input projection and ModuleBlobStore": https://github.com/dmitry-ai/harness/issues/815
	# @used-by :meth:`ConvergenceLedger.delta_context_for_prepare()`
	@staticmethod
	def __post_approval_delta_context(entry: Mapping[str, Any], module_hashes: Mapping[str, str], cur_text: str, remediation_log: Sequence[Any] | None) -> dict[str, Any] | None:
		prev_h = entry.get('last_approved_module_hashes') or {}
		prev_spec = str(entry.get('last_approved_spec_text') or '')
		if entry.get('last_approved_sha256') and (prev_h or prev_spec):
			spec_diff = DeltaPinnedAudit.build_spec_diff(prev_spec, cur_text)
			r: dict[str, Any] | None = DeltaPinnedAudit.build_delta_verify_context(module_hashes, base_approved_sha256=entry.get('last_approved_sha256'), clean_module_hashes=prev_h, prev_module_hashes=prev_h, round_index=1, audit_mode='DELTA_VERIFY', spec_diff=spec_diff, remediation_log=remediation_log or ())
		else:
			r = None
		return r
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__prepare_convergence_guard()`
	@staticmethod
	def delta_context_for_prepare(index: Mapping[str, Any], *, issue_url: str | None, kind: str, module_hashes: Mapping[str, str], target_repo: str | None=None, cur_text: str='', subject_sha256: str | None=None, cached_approval: bool=False, remediation_log: Sequence[Any] | None=None) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		key = ConvergenceLedger.artifact_key(issue_url, kind, target_repo=target_repo)
		ledgers = index.get('convergence_ledgers') or {}
		entry = ledgers.get(key) if isinstance(ledgers, Mapping) else None
		if (not cached_approval) and isinstance(entry, Mapping) and (not ConvergenceLedger.__has_existing_package(index, subject_sha256, key)):
			if ConvergenceLedger.OPEN != entry.get('state') and 1 <= int(entry.get('total_rounds') or 0):
				open_f = [f for f in index.get('open_findings') or () if isinstance(f, Mapping) and 'open' == f.get('status') and ConvergenceLedger.artifact_key(f.get('issue_url'), str(f.get('subject_kind') or 'design'), target_repo=f.get('target_repo')) == key]
				mode = 'DELTA_VERIFY' if ConvergenceLedger.DELTA_VERIFY == entry.get('state') and entry.get('base_approved_sha256') else 'DELTA_CHECKLIST'
				spec_diff = DeltaPinnedAudit.build_spec_diff(str(entry.get('last_spec_text') or ''), cur_text)
				prev_h = entry.get('last_module_hashes') or entry.get('round1_module_hashes') or {}
				r = DeltaPinnedAudit.build_delta_verify_context(module_hashes, base_approved_sha256=entry.get('base_approved_sha256'), clean_module_hashes=entry.get('clean_module_hashes') or {}, prev_module_hashes=prev_h, round_index=int(entry.get('total_rounds') or 0) + 1, audit_mode=mode, round1_findings=entry.get('round1_findings') or (), spec_diff=spec_diff, remediation_log=remediation_log or (), open_findings=open_f)
			elif ConvergenceLedger.OPEN == entry.get('state'):
				r = ConvergenceLedger.__post_approval_delta_context(entry, module_hashes, cur_text, remediation_log)
		return r
	# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.record_review()`
	# @used-by :meth:`test_arch_m92_wt4_warm_continuation.ArchM92Wt4WarmContinuationTests.test_07_r2_fixes_opencode_and_codex_compaction_detectors()`
	@staticmethod
	def detect_proof_compaction(proof: Mapping[str, Any]) -> bool:
		r = bool(proof.get('compacted')) or 0 < int(proof.get('compaction_count') or 0)
		raw_log = proof.get('native_log')
		if (not r) and isinstance(raw_log, (str, Path)) and str(raw_log).strip() and (log_p := Path(raw_log)).is_file():
			suf = log_p.suffix.lower()
			if 'opencode-ui' == proof.get('surface') or suf in ('.db', '.sqlite', '.sqlite3'):
				r = ConvergenceLedger.__sqlite_compacted(log_p, proof.get('reviewer_id'), proof.get('final_step'))
			elif '.jsonl' == suf:
				r = ConvergenceLedger.__jsonl_compacted(log_p)
		return r
	# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__prepare_convergence_guard()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__validate_dispatch_target()`
	# @used-by :meth:`Df.Harness.Gate.EpistemicConvergenceGate.EpistemicConvergenceGate.__warm_block_reason()`
	# @used-by :meth:`test_arch_m92_wt4_warm_continuation.ArchM92Wt4WarmContinuationTests.test_01_convergence_ledger_warm_lifecycle_ttl_compaction_rewrite_and_cap()`
	@staticmethod
	def evaluate_warm_continuation(index: Mapping[str, Any], *, issue_url: str | None, kind: str, target_repo: str | None=None, module_hashes: Mapping[str, str] | None=None, now_iso: str | None=None, reviewer_compacted: bool=False) -> dict[str, Any]:
		key = ConvergenceLedger.artifact_key(issue_url, kind, target_repo=target_repo)
		ledgers = index.get('convergence_ledgers') or {}
		entry = ledgers.get(key) if isinstance(ledgers, Mapping) else None
		if not isinstance(entry, Mapping):
			r: dict[str, Any] = {'eligible': False, 'active_reviewer_id': None, 'warm_rounds_used': 0, 'max_warm_rounds': ConvergenceLedger.MAX_WARM_ROUNDS, 'last_reviewer_final_step': None, 'reset_reason': 'no_active_reviewer'}
		else:
			reason = ConvergenceLedger.__warm_reset_reason(entry, module_hashes, now_iso, reviewer_compacted)
			active = str(entry.get('active_reviewer_id') or '').strip() or None
			r = {'eligible': None is reason, 'active_reviewer_id': active if None is reason else None, 'warm_rounds_used': int(entry.get('warm_rounds_used') or 0), 'max_warm_rounds': ConvergenceLedger.MAX_WARM_ROUNDS, 'last_reviewer_final_step': entry.get('last_reviewer_final_step') if None is reason else None, 'reset_reason': reason}
		return r
	# 2026-12-22 "Implement M-92 compact review input projection and ModuleBlobStore": https://github.com/dmitry-ai/harness/issues/815
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__remediation_errors()`
	# @used-by :meth:`test_arch_m92_wt1_projector_and_blobs.ArchM92Wt1ProjectorAndBlobsTests.test_05_per_file_diff_cap_removal_diff_and_adr_precedent_exclusion()`
	# @used-by :meth:`test_arch_pivot_divergence_and_builder_gate.ArchPivotDivergenceAndBuilderGateTests.test_02_convergence_ledger_captures_merge_base_transitions_on_linked_worktree_and_honors_ruling()`
	@staticmethod
	def open_blocking_finding_ids(index: Mapping[str, Any], *, issue_url: str | None, kind: str, target_repo: str | None=None) -> list[str]:
		from Df.Harness.Arch.ScopedBoundaryRulingSpecification import ScopedBoundaryRulingSpecification
		key = ConvergenceLedger.artifact_key(issue_url, kind, target_repo=target_repo)
		entry = (index.get('convergence_ledgers') or {}).get(key)
		if isinstance(entry, Mapping) and 1 <= int(entry.get('total_rounds') or 0):
			r = sorted({str(f.get('id') or '').strip() for f in index.get('open_findings') or () if isinstance(f, Mapping) and 'open' == f.get('status') and f.get('severity') in ('critical', 'significant') and (not ScopedBoundaryRulingSpecification.is_waived(index, f)) and ConvergenceLedger.artifact_key(f.get('issue_url'), str(f.get('subject_kind') or 'design'), target_repo=f.get('target_repo')) == key and str(f.get('id') or '').strip()})
		else:
			r = []
		return r
	# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
	# @used-by :meth:`Df.Harness.Arch.ReviewLedgerWriter.ReviewLedgerWriter.persist_review_index()`
	# @used-by :meth:`test_arch_m92_wt4_warm_continuation.ArchM92Wt4WarmContinuationTests.test_01_convergence_ledger_warm_lifecycle_ttl_compaction_rewrite_and_cap()`
	# @used-by :meth:`test_arch_m92_wt4_warm_continuation.ArchM92Wt4WarmContinuationTests.test_07_r2_fixes_opencode_and_codex_compaction_detectors()`
	@staticmethod
	def record_verdict(index: dict[str, Any], pkg: Mapping[str, Any], verdict: Mapping[str, Any], *, review_id: str, package_sha256: str, parent_id: str, now_iso: str | None=None, effective_result: str | None=None, findings_override: Sequence[Mapping[str, Any]] | None=None, reviewer_id: str | None=None, reviewer_final_step: int | None=None) -> dict[str, Any]:
		kind = str(pkg.get('subject_kind') or 'design')
		key = ConvergenceLedger.artifact_key(pkg.get('issue_url'), kind, target_repo=pkg.get('target_repo'))
		ledgers = index.setdefault('convergence_ledgers', {})
		entry = ledgers.setdefault(key, {'artifact_key': key, 'issue_url': pkg.get('issue_url'), 'subject_kind': kind, 'target_repo': pkg.get('target_repo'), 'state': ConvergenceLedger.OPEN, 'total_rounds': 0, 'effective_rounds': 0, 'max_rounds': ConvergenceLedger.MAX_ROUNDS, 'repeat_streak': 0, 'rotation_epoch': 0, 'rotation_pending': False, 'last_signatures': [], 'resolved_signatures': [], 'seen_artifact_hashes': [], 'clean_module_hashes': {}, 'base_approved_sha256': None, 'remediation': None, 'thrash_reasons': []})
		from Df.Harness.Arch.PivotDivergenceSpecification import PivotDivergenceSpecification
		stamp = now_iso or datetime.now(timezone.utc).isoformat()
		PivotDivergenceSpecification.resolve_repo_shas(entry, pkg.get('target_repo'))
		eff = effective_result if None is not effective_result else verdict.get('result')
		if 'approved' == eff:
			ConvergenceLedger.__apply_approved(entry, pkg, package_sha256, review_id, parent_id, stamp)
		else:
			ConvergenceLedger.__apply_needs_changes(index, entry, pkg, verdict, package_sha256, review_id, parent_id, stamp, findings_override=findings_override)
			ConvergenceLedger.__apply_warm_state(entry, index, review_id, stamp, reviewer_id=reviewer_id, reviewer_final_step=reviewer_final_step)
		return dict(entry)
	# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
	# @used-by :meth:`Df.Harness.Arch.DispatchAborter.DispatchAborter.__verify_abort_eligibility()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__build_auth_kwargs()`
	@staticmethod
	def round_start_step_for_reviewer(index: Mapping[str, Any], *, issue_url: str | None, kind: str, target_repo: str | None=None, reviewer_id: str) -> int | None:
		entry = (index.get('convergence_ledgers') or {}).get(ConvergenceLedger.artifact_key(issue_url, kind, target_repo=target_repo))
		active = str(entry.get('active_reviewer_id') or '').strip().lower() if isinstance(entry, Mapping) else ''
		step = entry.get('last_reviewer_final_step') if isinstance(entry, Mapping) else None
		return step if active and active == str(reviewer_id or '').strip().lower() and isinstance(step, int) and (not isinstance(step, bool)) else None
	# 2026-12-08 "Implement worktree single-pass audit, factual claim verifier, and ADR precedent store": https://github.com/dmitry-ai/harness/issues/613
	# @used-by :meth:`Df.Harness.Arch.AdrPrecedentStore.AdrPrecedentStore.record_precedent()`
	@staticmethod
	def unblock_by_adr_precedent(index: dict[str, Any], artifact_key: str, *, precedent_key: str) -> dict[str, Any]:
		entry = (index.get('convergence_ledgers') or {}).get(artifact_key)
		if isinstance(entry, dict):
			keys = list(dict.fromkeys([*(entry.get('post_adr_precedent_keys') or ()), precedent_key]))
			# 2026-12-14 "Enforce artifact-hash anti-ping-pong and guarded sibling supersession lifecycle": https://github.com/dmitry-ai/harness/issues/733
			entry.pop('post_adr_bonus_rounds', None)
			entry.update({'state': ConvergenceLedger.CONVERGING, 'remediation': None, 'rotation_pending': False, 'adr_escalated': True, 'repeat_streak': 0, 'post_adr_precedent_keys': keys, 'max_rounds': max(int(entry.get('max_rounds') or ConvergenceLedger.MAX_ROUNDS), int(entry.get('effective_rounds') or 0) + 1)})
			r = dict(entry)
		else:
			r = {}
		return r
