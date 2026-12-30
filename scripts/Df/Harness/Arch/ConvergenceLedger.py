# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-07 "Add artifact-scoped epistemic convergence ledger and non-locking remediation gate": https://github.com/dmitry-ai/harness/issues/573
# 2026-12-08 "Implement ReviewLedgerWriter and bounded Round 2 delta convergence": https://github.com/dmitry-ai/harness/issues/611
from __future__ import annotations
from collections.abc import Mapping, Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
# 2026-12-08 "Implement worktree single-pass audit, factual claim verifier, and ADR precedent store": https://github.com/dmitry-ai/harness/issues/613
from Df.Harness.Arch.AdrPrecedentStore import AdrPrecedentStore
# 2026-12-08 "Decompose DesignProxyEvaluator and ConvergenceLedger for CODE-4 headroom": https://github.com/dmitry-ai/harness/issues/615
from Df.Harness.Arch.ConvergenceMetricsEvaluator import ConvergenceMetricsEvaluator
from Df.Harness.Arch.DeltaPinnedAudit import DeltaPinnedAudit
from Df.Harness.Arch.FindingSignatureNormalizer import FindingSignatureNormalizer
from Df.Harness.Arch.RemediationPolicy import RemediationPolicy
from Df.Harness.Arch.ReviewPackageState import ReviewPackageState
# 2026-12-28
# "Extract WarmContinuationEvaluator from ConvergenceLedger for CODE-4 headroom":
# https://github.com/dmitry-ai/harness/issues/1173
from Df.Harness.Arch.WarmContinuationEvaluator import WarmContinuationEvaluator
# 2026-12-28
# "Migrate telemetry and archive JSONL readers to JsonlLineCodec":
# https://github.com/dmitry-ai/harness/issues/1143
from Df.Harness.Codec.JsonlLineCodec import JsonlLineCodec
# 2026-12-08 "Remove TurnCompactionAdapter and CONTEXT_ROTATION_REQUIRED blocks from convergence gates": https://github.com/dmitry-ai/harness/issues/630
class ConvergenceLedger:
	CONVERGING = 'CONVERGING'
	DELTA_VERIFY = 'DELTA_VERIFY'
	LOW_NOVELTY_RATIO = 0.98
	MAX_AUTO_PIVOTS_PER_ARTIFACT = 1
	MAX_BONUS_ROUNDS = 1
	MAX_ROUNDS = 2
	# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
	MAX_WARM_ROUNDS = WarmContinuationEvaluator.MAX_WARM_ROUNDS
	OPEN = 'OPEN'
	# 2026-12-22 "Implement Lyapunov pivot divergence trigger and clean-head builder gate": https://github.com/dmitry-ai/harness/issues/827
	PIVOT_BUILDER_REQUIRED = 'PIVOT_BUILDER_REQUIRED'
	PIVOT_ESCALATION_READY = 'PIVOT_ESCALATION_READY'
	REPEAT_STREAK_LIMIT = 2
	STRATEGIC_PIVOT_REQUIRED = 'STRATEGIC_PIVOT_REQUIRED'
	WARM_CACHE_TTL_SECONDS = WarmContinuationEvaluator.WARM_CACHE_TTL_SECONDS
	WARM_REWRITE_RATIO_LIMIT = WarmContinuationEvaluator.WARM_REWRITE_RATIO_LIMIT
	# 2026-12-14 "Remove HARD_BLOCKED and USER_ADR_REQUIRED round-cap locks from convergence gates": https://github.com/dmitry-ai/harness/issues/726
	__LEGACY_RETIRED_STATES = frozenset({'CONTEXT_ROTATION_REQUIRED', 'HARD_BLOCKED', 'USER_ADR_REQUIRED'})
	# 2026-12-22 "Implement M-92 compact review input projection and ModuleBlobStore": https://github.com/dmitry-ai/harness/issues/815
	# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
	# @used-by :meth:`ConvergenceLedger.record_verdict()`
	@staticmethod
	def __apply_approved(entry: dict[str, Any], pkg: Mapping[str, Any], pkg_sha: str, review_id: str, parent_id: str, now_iso: str) -> None:
		mod_hashes = dict(pkg.get('module_hashes') or {})
		spec_txt = str(pkg.get('spec_text') or pkg.get('response_text') or '') or None
		# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
		entry.update({'state': ConvergenceLedger.OPEN, 'total_rounds': 0, 'effective_rounds': 0, 'max_rounds': ConvergenceLedger.MAX_ROUNDS, 'rotation_epoch': 0, 'repeat_streak': 0, 'rounds_since_pivot': 0, 'pivot_base_sloc': 0, 'blocking_counts_history': [], 'divergence': None, 'failed_boundary_class': None, 'pivot_target_sloc_cap': None, 'banned_boundary_classes': [], 'last_signatures': [], 'resolved_signatures': [], 'seen_artifact_hashes': [], 'last_spec_text': None, 'round1_package_sha256': None, 'round1_findings': [], 'round1_module_hashes': {}, 'round1_flagged_modules': [], 'round1_problem_items': [], 'round1_acceptance_items': [], 'round1_flagged_ast_digests': {}, 'round1_module_ast_digests': {}, 'cycle_open_sigs': [], 'cycle_flagged_modules': [], 'remediation': None, 'thrash_reasons': [], 'rotation_pending': False, 'clean_module_hashes': mod_hashes, 'last_approved_module_hashes': mod_hashes, 'last_approved_spec_text': spec_txt, 'base_approved_sha256': pkg_sha, 'last_approved_sha256': pkg_sha, 'last_review_id': review_id, 'last_parent_id': parent_id, 'active_reviewer_id': None, 'warm_rounds_used': 0, 'last_reviewer_final_step': None, 'last_verdict_at': None, 'reviewer_compacted': False, 'updated_at': now_iso})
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
		# 2026-12-29
		# "Guard r3_repeat_streak against strict blocker convergence in PivotDivergenceSpecification":
		# https://github.com/dmitry-ai/harness/issues/1214
		elif None is not (piv := PivotDivergenceSpecification.evaluate_prepare_state(entry, store_root=store_root, sess_root=sess_root, pivot_builder_id=pivot_builder_id, parent_id=parent_id, native_ctx=native_ctx)) and (not ('strict_conv_repeat_cleared' == piv.get('unblock') and None is not artifact_hash and artifact_hash in (entry.get('seen_artifact_hashes') or ()))):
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
	# @used-by tests/101–120/102.py::T102::t8
	@staticmethod
	def __jsonl_compacted(log_p: Path) -> bool:
		# 2026-12-28
		# "Extract WarmContinuationEvaluator from ConvergenceLedger for CODE-4 headroom":
		# https://github.com/dmitry-ai/harness/issues/1173
		return WarmContinuationEvaluator.is_jsonl_compacted(log_p, iter_rows=JsonlLineCodec.iter_file_dicts)
	# @used-by :meth:`ConvergenceLedger.__apply_needs_changes()`
	@staticmethod
	def __open_artifact_sigs(index: Mapping[str, Any], key: str) -> set[str]:
		return {FindingSignatureNormalizer.signature(f) for f in index.get('open_findings') or () if isinstance(f, Mapping) and 'open' == f.get('status') and ConvergenceLedger.artifact_key(f.get('issue_url'), str(f.get('subject_kind') or 'design'), target_repo=f.get('target_repo')) == key}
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
	# @used-by :meth:`Df.Harness.Arch.ReviewLedgerWriter.ReviewLedgerWriter.__evaluate_round2_scope()`
	# @used-by :meth:`Df.Harness.Arch.ReviewLedgerWriter.ReviewLedgerWriter.persist_review_index()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.prepare_package()`
	# @used-by :meth:`Df.Harness.Arch.ScopedBoundaryRulingSpecification.ScopedBoundaryRulingSpecification.__finding_artifact_key()`
	# @used-by :meth:`Df.Harness.Arch.ScopedBoundaryRulingSpecification.ScopedBoundaryRulingSpecification.filter_unwaived_finding_ids()`
	# @used-by :meth:`Df.Harness.Arch.ScopedBoundaryRulingSpecification.ScopedBoundaryRulingSpecification.ruling_for_artifact()`
	# @used-by :meth:`Df.Harness.Arch.StrategicPivotPackager.StrategicPivotPackager.__compact_prior_findings()`
	# @used-by :meth:`Df.Harness.Arch.StrategicPivotPackager.StrategicPivotPackager.__failed_boundary_class()`
	# @used-by :meth:`Df.Harness.Arch.StrategicPivotPackager.StrategicPivotPackager.prepare_with_options()`
	# @used-by tests/141–160/158.py::T158::t2
	# @used-by tests/61–80/70.py::T70::_seed_store_round1
	# @used-by tests/61–80/70.py::T70::t16
	# @used-by tests/61–80/70.py::T70::t3
	# @used-by tests/81–100/84.py::T84::_eval
	# @used-by tests/81–100/84.py::T84::t3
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
	# @used-by tests/21–40/31.py::T31::t12
	# @used-by tests/21–40/31.py::T31::t13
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
			# 2026-12-29
			# "Guard r3_repeat_streak against strict blocker convergence in PivotDivergenceSpecification":
			# https://github.com/dmitry-ai/harness/issues/1214
			eff_ctx = {**(native_ctx or {}), 'pivots': index.get('pivots')}
			r = ConvergenceLedger.__evaluate_entry_prepare(entry, artifact_hash=artifact_hash, store_root=store_root, sess_root=sess_root, pivot_builder_id=pivot_builder_id, parent_id=parent_id, native_ctx=eff_ctx)
		return r
	# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
	# @used-by :meth:`Df.Harness.Arch.DispatchAborter.DispatchAborter.__commit_abort()`
	# @used-by tests/81–100/84.py::T84::t3
	@staticmethod
	def clear_active_reviewer(index: dict[str, Any], *, reviewer_id: str | None=None, artifact_key: str | None=None) -> bool:
		# 2026-12-28
		# "Extract WarmContinuationEvaluator from ConvergenceLedger for CODE-4 headroom":
		# https://github.com/dmitry-ai/harness/issues/1173
		return WarmContinuationEvaluator.clear_active_reviewer(index, reviewer_id=reviewer_id, artifact_key=artifact_key)
	# @used-by :meth:`Df.Harness.Arch.ReviewLedgerWriter.ReviewLedgerWriter.register_package_index()`
	# @used-by tests/21–40/31.py::T31::t12
	# @used-by tests/21–40/31.py::T31::t13
	@staticmethod
	def consume_rotation_on_prepare(index: dict[str, Any], *, issue_url: str | None, kind: str, parent_id: str | None, target_repo: str | None=None, unblock: str | None=None) -> None:
		from Df.Harness.Arch.PivotDivergenceSpecification import PivotDivergenceSpecification
		key = ConvergenceLedger.artifact_key(issue_url, kind, target_repo=target_repo)
		PivotDivergenceSpecification.capture_prepare_base_sha(index, key=key, issue_url=issue_url, kind=kind, target_repo=target_repo)
		entry = (index.get('convergence_ledgers') or {}).get(key) if isinstance(index.get('convergence_ledgers'), dict) else None
		if isinstance(entry, dict) and ConvergenceLedger.__can_rotate(entry, parent_id, unblock):
			# 2026-12-29
			# "Guard r3_repeat_streak against strict blocker convergence in PivotDivergenceSpecification":
			# https://github.com/dmitry-ai/harness/issues/1214
			entry.update({'rotation_epoch': int(entry.get('rotation_epoch') or 0) + 1, 'repeat_streak': 0, 'state': ConvergenceLedger.CONVERGING, 'remediation': None, 'rotation_pending': False, **({'divergence': None} if 'strict_conv_repeat_cleared' == unblock else {})})
		elif isinstance(entry, dict) and ConvergenceLedger.PIVOT_BUILDER_REQUIRED == entry.get('state') and 'pivot_builder_verified' == unblock:
			entry.update({'state': ConvergenceLedger.CONVERGING, 'remediation': None})
		# 2026-12-29
		# "Guard r3_repeat_streak against strict blocker convergence in PivotDivergenceSpecification":
		# https://github.com/dmitry-ai/harness/issues/1214
		elif isinstance(entry, dict) and 'strict_conv_repeat_cleared' == unblock and entry.get('state') in (ConvergenceLedger.STRATEGIC_PIVOT_REQUIRED, ConvergenceLedger.PIVOT_ESCALATION_READY):
			entry.update({'divergence': None, 'remediation': None, 'state': ConvergenceLedger.CONVERGING})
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
	# @used-by tests/81–100/84.py::T84::t4
	@staticmethod
	def detect_proof_compaction(proof: Mapping[str, Any]) -> bool:
		# 2026-12-28
		# "Extract WarmContinuationEvaluator from ConvergenceLedger for CODE-4 headroom":
		# https://github.com/dmitry-ai/harness/issues/1173
		return WarmContinuationEvaluator.detect_proof_compaction(proof, iter_rows=JsonlLineCodec.iter_file_dicts)
	# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__prepare_convergence_guard()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__validate_dispatch_target()`
	# @used-by :meth:`Df.Harness.Gate.EpistemicConvergenceGate.EpistemicConvergenceGate.__warm_block_reason()`
	# @used-by tests/81–100/84.py::T84::_eval
	@staticmethod
	def evaluate_warm_continuation(index: Mapping[str, Any], *, issue_url: str | None, kind: str, target_repo: str | None=None, module_hashes: Mapping[str, str] | None=None, now_iso: str | None=None, reviewer_compacted: bool=False) -> dict[str, Any]:
		key = ConvergenceLedger.artifact_key(issue_url, kind, target_repo=target_repo)
		ledgers = index.get('convergence_ledgers') or {}
		# 2026-12-28
		# "Extract WarmContinuationEvaluator from ConvergenceLedger for CODE-4 headroom":
		# https://github.com/dmitry-ai/harness/issues/1173
		return WarmContinuationEvaluator.evaluate(ledgers.get(key) if isinstance(ledgers, Mapping) else None, module_hashes=module_hashes, now_iso=now_iso, reviewer_compacted=reviewer_compacted)
	# 2026-12-22 "Implement M-92 compact review input projection and ModuleBlobStore": https://github.com/dmitry-ai/harness/issues/815
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__remediation_errors()`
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
	# @used-by tests/61–80/70.py::T70::t3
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
			# 2026-12-28
			# "Extract WarmContinuationEvaluator from ConvergenceLedger for CODE-4 headroom":
			# https://github.com/dmitry-ai/harness/issues/1173
			WarmContinuationEvaluator.apply_warm_state(entry, index, review_id, {'now_iso': stamp, 'reviewer_final_step': reviewer_final_step, 'reviewer_id': reviewer_id})
		return dict(entry)
	# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
	# @used-by :meth:`Df.Harness.Arch.DispatchAborter.DispatchAborter.__verify_abort_eligibility()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__build_auth_kwargs()`
	# @used-by tests/81–100/84.py::T84::t3
	@staticmethod
	def round_start_step_for_reviewer(index: Mapping[str, Any], *, issue_url: str | None, kind: str, target_repo: str | None=None, reviewer_id: str) -> int | None:
		# 2026-12-28
		# "Extract WarmContinuationEvaluator from ConvergenceLedger for CODE-4 headroom":
		# https://github.com/dmitry-ai/harness/issues/1173
		entry = (index.get('convergence_ledgers') or {}).get(ConvergenceLedger.artifact_key(issue_url, kind, target_repo=target_repo))
		return WarmContinuationEvaluator.round_start_step_for_reviewer(entry, reviewer_id)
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
