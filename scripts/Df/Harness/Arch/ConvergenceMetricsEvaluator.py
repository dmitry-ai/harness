# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Decompose DesignProxyEvaluator and ConvergenceLedger for CODE-4 headroom": https://github.com/dmitry-ai/harness/issues/615
from __future__ import annotations
from collections.abc import Mapping, Sequence
from difflib import SequenceMatcher
from typing import Any
import hashlib
import json
from Df.Harness.Arch.AdrPrecedentStore import AdrPrecedentStore
from Df.Harness.Arch.DeltaPinnedAudit import DeltaPinnedAudit
from Df.Harness.Arch.FindingScopeSpecification import FindingScopeSpecification
from Df.Harness.Arch.FindingSignatureNormalizer import FindingSignatureNormalizer
# 2026-12-22 "Implement PivotSupersessionSpecification and ScopedBoundaryRulingSpecification with hash integration": https://github.com/dmitry-ai/harness/issues/822
from Df.Harness.Arch.ScopedBoundaryRulingSpecification import ScopedBoundaryRulingSpecification
class ConvergenceMetricsEvaluator:
	LOW_NOVELTY_RATIO = 0.98
	MAX_BONUS_ROUNDS = 1
	MAX_ROUNDS = 2
	REPEAT_STREAK_LIMIT = 2
	# @used-by :meth:`ConvergenceMetricsEvaluator.compute_metrics()`
	@staticmethod
	def __artifact_hash_and_text(pkg: Mapping[str, Any], mod_hashes: dict[str, str]) -> tuple[str, str]:
		raw_txt = str(pkg.get('spec_text') or pkg.get('response_text') or '')
		# 2026-12-14 "Enforce artifact-hash anti-ping-pong and guarded sibling supersession lifecycle": https://github.com/dmitry-ai/harness/issues/733
		# 2026-12-22 "Implement PivotSupersessionSpecification and ScopedBoundaryRulingSpecification with hash integration": https://github.com/dmitry-ai/harness/issues/822
		return ConvergenceMetricsEvaluator.artifact_hash(raw_txt, mod_hashes, pkg.get('accepted_adr_precedents') or (), scoped_boundary_ruling=pkg.get('scoped_boundary_ruling'))
	# @used-by :meth:`ConvergenceMetricsEvaluator.compute_metrics()`
	@staticmethod
	def __grants_bonus_round(entry: Mapping[str, Any], pkg: Mapping[str, Any], round_idx: int, prev_spec: str, classified: Sequence[Mapping[str, Any]], prev_sigs: set[str], repeat_set: set[str]) -> bool:
		r = False
		if 2 == round_idx and 0 == int(entry.get('rotation_epoch') or 0) and (not repeat_set):
			spec_diff = DeltaPinnedAudit.build_spec_diff(prev_spec, str(pkg.get('spec_text') or pkg.get('response_text') or ''))
			changed = DeltaPinnedAudit.compute_round2_changed_targets(pkg, entry, spec_diff)
			r = DeltaPinnedAudit.has_new_in_changed(classified, changed_targets=changed, prev_sigs=prev_sigs)
		return r
	# @used-by :meth:`ConvergenceMetricsEvaluator.compute_metrics()`
	@staticmethod
	def __is_low_novelty(entry: Mapping[str, Any], norm_txt: str, mod_hashes: dict[str, str], repeat_set: set[str], *, low_novelty_ratio: float=LOW_NOVELTY_RATIO) -> bool:
		prev_txt = str(entry.get('last_norm_text') or '')
		same_mods = mod_hashes == dict(entry.get('last_module_hashes') or {})
		return bool(repeat_set) and bool(prev_txt) and same_mods and low_novelty_ratio <= SequenceMatcher(None, prev_txt, norm_txt).ratio()
	# @used-by :meth:`ConvergenceMetricsEvaluator.compute_metrics()`
	@staticmethod
	def __thrash_reasons(regression_set: set[str], repeat_streak: int, hash_cycle: bool, low_nov: bool, eff_rounds: int, max_rounds: int, *, repeat_streak_limit: int=REPEAT_STREAK_LIMIT) -> list[str]:
		out: list[str] = []
		if regression_set:
			out.append('oscillation_regression')
		if repeat_streak_limit <= repeat_streak:
			out.append('repeat_stagnation')
		if hash_cycle:
			out.append('cyclic_artifact_hash')
		if low_nov:
			out.append('low_novelty_resubmission')
		if max_rounds <= eff_rounds:
			out.append('adaptive_ceiling_exceeded')
		return out
	# 2026-12-14 "Enforce artifact-hash anti-ping-pong and guarded sibling supersession lifecycle": https://github.com/dmitry-ai/harness/issues/733
	# 2026-12-22 "Implement PivotSupersessionSpecification and ScopedBoundaryRulingSpecification with hash integration": https://github.com/dmitry-ai/harness/issues/822
	# @used-by :meth:`ConvergenceMetricsEvaluator.__artifact_hash_and_text()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__prepare_convergence_guard()`
	# @used-by :meth:`test_arch_pivot_supersession_and_boundary_ruling.ArchPivotSupersessionAndBoundaryRulingTests.test_03_scoped_boundary_ruling_changes_subject_digest_and_artifact_hash_without_code_edit()`
	@staticmethod
	def artifact_hash(raw_text: str, mod_hashes: Mapping[str, str], adr_precedents: Sequence[Mapping[str, Any]]=(), *, scoped_boundary_ruling: Mapping[str, Any] | None=None) -> tuple[str, str]:
		norm_txt = ' '.join(str(raw_text or '').split())
		adr_keys = sorted((str(p.get('precedent_key') or '') for p in (adr_precedents or ()) if isinstance(p, Mapping) and p.get('precedent_key')))
		ruling_sha = ScopedBoundaryRulingSpecification.ruling_digest(scoped_boundary_ruling)
		payload: dict[str, Any] = {'text': norm_txt, 'modules': sorted(mod_hashes.items()), 'adr_precedents': adr_keys, **({'scoped_boundary_ruling': ruling_sha} if None is not ruling_sha else {})}
		basis = json.dumps(payload, sort_keys=True, ensure_ascii=False)
		return (hashlib.sha256(basis.encode('utf-8')).hexdigest(), norm_txt)
	# @used-by :meth:`Df.Harness.Arch.ConvergenceLedger.ConvergenceLedger.__apply_needs_changes()`
	# @used-by :meth:`test_arch_evaluator_and_ledger_decomposition.ArchEvaluatorAndLedgerDecompositionTests.test_02_convergence_metrics_evaluator_tracks_baseline_bonus_and_thrash()`
	@staticmethod
	def compute_metrics(entry: dict[str, Any], pkg: Mapping[str, Any], round_idx: int, prev_spec: str, classified: Sequence[Mapping[str, Any]], all_sigs: set[str], active_sigs: set[str], late_only: bool, mod_hashes: dict[str, str], still_open: set[str], *, max_rounds_base: int=MAX_ROUNDS, max_bonus_rounds: int=MAX_BONUS_ROUNDS, repeat_streak_limit: int=REPEAT_STREAK_LIMIT, low_novelty_ratio: float=LOW_NOVELTY_RATIO) -> dict[str, Any]:
		prev_sigs = set(entry.get('last_signatures') or ())
		resolved = set(entry.get('resolved_signatures') or ()) | (prev_sigs - all_sigs - still_open)
		repeat_set, regression_set = (active_sigs & prev_sigs, active_sigs & (resolved - prev_sigs))
		repeat_streak = int(entry.get('repeat_streak') or 0) + 1 if repeat_set else 0
		art_hash, norm_txt = ConvergenceMetricsEvaluator.__artifact_hash_and_text(pkg, mod_hashes)
		seen_hashes = list(entry.get('seen_artifact_hashes') or ())
		hash_cycle = art_hash in seen_hashes
		if not hash_cycle:
			seen_hashes.append(art_hash)
		low_nov = ConvergenceMetricsEvaluator.__is_low_novelty(entry, norm_txt, mod_hashes, repeat_set, low_novelty_ratio=low_novelty_ratio)
		p_count = max(len(mod_hashes), len(DeltaPinnedAudit.select_cluster_candidates(pkg.get('modules') or {}, pkg.get('declared_participants') or ())))
		bonus = ConvergenceMetricsEvaluator.__grants_bonus_round(entry, pkg, round_idx, prev_spec, classified, prev_sigs, repeat_set)
		max_rounds = max(max_rounds_base + (max_bonus_rounds if bonus else 0), int(entry.get('max_rounds') or max_rounds_base))
		eff_rounds = int(entry.get('effective_rounds') or 0) + (0 if late_only else 1)
		reasons = ConvergenceMetricsEvaluator.__thrash_reasons(set() if bonus else regression_set, repeat_streak, hash_cycle, low_nov, eff_rounds, max_rounds, repeat_streak_limit=repeat_streak_limit)
		return {'all_sigs': all_sigs, 'resolved': resolved, 'repeat_set': repeat_set, 'regression_set': regression_set, 'repeat_streak': repeat_streak, 'seen_hashes': seen_hashes, 'norm_txt': norm_txt, 'participant_count': p_count, 'max_rounds': max_rounds, 'effective_rounds': eff_rounds, 'thrash_reasons': reasons, 'normative': AdrPrecedentStore.has_normative_disagreement(classified)}
	# @used-by :meth:`Df.Harness.Arch.ConvergenceLedger.ConvergenceLedger.__apply_needs_changes()`
	# @used-by :meth:`test_arch_evaluator_and_ledger_decomposition.ArchEvaluatorAndLedgerDecompositionTests.test_02_convergence_metrics_evaluator_tracks_baseline_bonus_and_thrash()`
	@staticmethod
	def split_signatures(classified: list[dict[str, Any]]) -> tuple[set[str], set[str], bool]:
		open_f = [f for f in classified if 'open' == f.get('status')]
		blocking = [f for f in open_f if f.get('severity') in ('significant', 'critical')]
		target_f = blocking if blocking else open_f
		all_sigs = {str(f.get('canonical_signature') or FindingSignatureNormalizer.signature(f)) for f in target_f}
		late_sigs = {str(f.get('canonical_signature') or FindingSignatureNormalizer.signature(f)) for f in target_f if f.get('late_discovery')}
		active_sigs = all_sigs - late_sigs
		return (all_sigs, active_sigs, bool(all_sigs) and (not active_sigs))
	# @used-by :meth:`Df.Harness.Arch.ConvergenceLedger.ConvergenceLedger.__apply_needs_changes()`
	# @used-by :meth:`test_arch_evaluator_and_ledger_decomposition.ArchEvaluatorAndLedgerDecompositionTests.test_02_convergence_metrics_evaluator_tracks_baseline_bonus_and_thrash()`
	@staticmethod
	def update_cycle_baseline(entry: dict[str, Any], round_idx: int, pkg: Mapping[str, Any], pkg_sha: str, findings: Sequence[Mapping[str, Any]]) -> None:
		all_targets = DeltaPinnedAudit.package_targets(pkg)
		flagged = {rel for f in findings or () if isinstance(f, Mapping) and 'open' == f.get('status') for rel in all_targets if FindingScopeSpecification.target_matches(f.get('target'), rel)}
		if 1 == round_idx:
			entry['round1_package_sha256'] = pkg_sha
			entry['round1_module_hashes'] = dict(pkg.get('module_hashes') or {})
			entry['round1_flagged_modules'] = sorted(flagged)
			entry['round1_findings'] = [DeltaPinnedAudit.compact_finding(f) for f in findings or () if isinstance(f, Mapping) and 'open' == f.get('status')]
		entry['cycle_flagged_modules'] = sorted(set(entry.get('cycle_flagged_modules') or ()) | flagged)
		entry['cycle_open_sigs'] = sorted(set(entry.get('cycle_open_sigs') or ()) | FindingSignatureNormalizer.normalize_findings(findings or (), only_open=True))
		entry['last_spec_text'] = str(pkg.get('spec_text') or pkg.get('response_text') or '')
