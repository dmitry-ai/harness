# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-07 "Add artifact-scoped epistemic convergence ledger and non-locking remediation gate": https://github.com/dmitry-ai/harness/issues/573
from __future__ import annotations
from collections.abc import Mapping
from datetime import datetime, timezone
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any
import hashlib
import json
import math
import subprocess
from Df.Harness.Arch.DeltaPinnedAudit import DeltaPinnedAudit
from Df.Harness.Arch.FindingScopeSpecification import FindingScopeSpecification
from Df.Harness.Arch.FindingSignatureNormalizer import FindingSignatureNormalizer
from Df.Harness.Arch.RemediationPolicy import RemediationPolicy
from Df.Harness.Arch.ReviewPackageState import ReviewPackageState
_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
class ConvergenceLedger:
	CONTEXT_ROTATION_REQUIRED = 'CONTEXT_ROTATION_REQUIRED'
	CONVERGING = 'CONVERGING'
	DELTA_VERIFY = 'DELTA_VERIFY'
	HARD_BLOCKED = 'HARD_BLOCKED'
	LOW_NOVELTY_RATIO = 0.98
	MAX_ADAPTIVE_ROUNDS = 8
	OPEN = 'OPEN'
	REPEAT_STREAK_LIMIT = 2
	# @used-by :meth:`ConvergenceLedger.record_verdict()`
	@staticmethod
	def __apply_approved(entry: dict[str, Any], pkg_sha: str, review_id: str, parent_id: str, now_iso: str) -> None:
		entry.update({'state': ConvergenceLedger.OPEN, 'effective_rounds': 0, 'repeat_streak': 0, 'last_signatures': [], 'remediation': None, 'thrash_reasons': [], 'rotation_pending': False, 'base_approved_sha256': pkg_sha, 'last_approved_sha256': pkg_sha, 'last_review_id': review_id, 'last_parent_id': parent_id, 'updated_at': now_iso})
	# @used-by :meth:`ConvergenceLedger.record_verdict()`
	@staticmethod
	def __apply_needs_changes(index: Mapping[str, Any], entry: dict[str, Any], pkg: Mapping[str, Any], verdict: Mapping[str, Any], pkg_sha: str, review_id: str, parent_id: str, now_iso: str) -> None:
		round_idx = int(entry.get('total_rounds') or 0) + 1
		mod_hashes = dict(pkg.get('module_hashes') or {})
		ConvergenceLedger.__init_round1_baseline(entry, round_idx, mod_hashes, verdict.get('findings') or ())
		classified = DeltaPinnedAudit.classify_late_discoveries(verdict.get('findings') or (), round_index=round_idx, round1_module_hashes=entry.get('round1_module_hashes') or {}, current_module_hashes=mod_hashes, round1_flagged_modules=entry.get('round1_flagged_modules') or ())
		all_sigs, active_sigs, late_only = ConvergenceLedger.__split_signatures(classified)
		still_open = ConvergenceLedger.__open_artifact_sigs(index, str(entry.get('artifact_key') or ''))
		metrics = ConvergenceLedger.__compute_convergence_metrics(entry, pkg, all_sigs, active_sigs, late_only, mod_hashes, still_open)
		dv = DeltaPinnedAudit.evaluate_delta_verify(verdict, pkg_sha)
		clean_hashes = DeltaPinnedAudit.compute_clean_module_hashes(mod_hashes, verdict.get('findings') or ())
		ConvergenceLedger.__commit_needs_changes_state(entry, pkg, pkg_sha, review_id, parent_id, now_iso, round_idx, metrics, dv, clean_hashes)
	# @used-by :meth:`ConvergenceLedger.__compute_convergence_metrics()`
	@staticmethod
	def __artifact_hash_and_text(pkg: Mapping[str, Any], mod_hashes: dict[str, str]) -> tuple[str, str]:
		raw_txt = str(pkg.get('spec_text') or pkg.get('response_text') or '')
		norm_txt = ' '.join(raw_txt.split())
		basis = json.dumps({'text': norm_txt, 'modules': sorted(mod_hashes.items())}, sort_keys=True, ensure_ascii=False)
		return (hashlib.sha256(basis.encode('utf-8')).hexdigest(), norm_txt)
	# @used-by :meth:`ConvergenceLedger.record_verdict()`
	@staticmethod
	def __base_commit_sha(target_repo: str | None) -> str | None:
		r: str | None = None
		if target_repo and (Path(target_repo) / '.git').exists():
			try:
				proc = subprocess.run(['git', '--no-optional-locks', '-C', target_repo, 'rev-parse', 'HEAD'], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=10, check=False, creationflags=_NO_WINDOW)
				r = proc.stdout.strip() if 0 == proc.returncode and proc.stdout.strip() else None
			except (OSError, subprocess.SubprocessError):
				r = None
		return r
	# @used-by :meth:`ConvergenceLedger.__apply_needs_changes()`
	@staticmethod
	def __commit_needs_changes_state(entry: dict[str, Any], pkg: Mapping[str, Any], pkg_sha: str, review_id: str, parent_id: str, now_iso: str, round_idx: int, m: dict[str, Any], dv: dict[str, Any], clean_hashes: dict[str, str]) -> None:
		entry.update({'total_rounds': round_idx, 'effective_rounds': m['effective_rounds'], 'max_rounds': m['max_rounds'], 'repeat_streak': m['repeat_streak'], 'last_signatures': sorted(m['all_sigs']), 'resolved_signatures': sorted(m['resolved']), 'seen_artifact_hashes': m['seen_hashes'][-32:], 'last_norm_text': m['norm_txt'], 'last_module_hashes': dict(pkg.get('module_hashes') or {}), 'last_review_id': review_id, 'last_parent_id': parent_id, 'thrash_reasons': m['thrash_reasons'], 'updated_at': now_iso})
		if clean_hashes:
			entry['clean_module_hashes'] = clean_hashes
		if m['thrash_reasons']:
			repo_p = Path(pkg['target_repo']) if pkg.get('target_repo') else None
			decision = RemediationPolicy.decide(entry, kind=str(pkg.get('subject_kind') or 'design'), participant_count=m['participant_count'], audit_clusters=pkg.get('audit_clusters') or (), thrash_reasons=m['thrash_reasons'], repeat_set=m['repeat_set'], regression_set=m['regression_set'], repo=repo_p)
			entry['state'] = decision['state']
			entry['remediation'] = decision
			entry['rotation_pending'] = ConvergenceLedger.CONTEXT_ROTATION_REQUIRED == decision['state']
		else:
			entry['state'] = ConvergenceLedger.DELTA_VERIFY if dv['eligible'] else ConvergenceLedger.CONVERGING
			entry['remediation'] = None
			if dv['eligible']:
				entry['base_approved_sha256'] = dv['base_approved_sha256']
	# @used-by :meth:`ConvergenceLedger.__apply_needs_changes()`
	@staticmethod
	def __compute_convergence_metrics(entry: dict[str, Any], pkg: Mapping[str, Any], all_sigs: set[str], active_sigs: set[str], late_only: bool, mod_hashes: dict[str, str], still_open: set[str]) -> dict[str, Any]:
		prev_sigs = set(entry.get('last_signatures') or ())
		resolved = set(entry.get('resolved_signatures') or ()) | (prev_sigs - all_sigs - still_open)
		repeat_set = active_sigs & prev_sigs
		regression_set = active_sigs & (resolved - prev_sigs)
		repeat_streak = int(entry.get('repeat_streak') or 0) + 1 if repeat_set else 0
		art_hash, norm_txt = ConvergenceLedger.__artifact_hash_and_text(pkg, mod_hashes)
		seen_hashes = list(entry.get('seen_artifact_hashes') or ())
		hash_cycle = art_hash in seen_hashes
		if not hash_cycle:
			seen_hashes.append(art_hash)
		low_nov = ConvergenceLedger.__is_low_novelty(entry, norm_txt, mod_hashes, repeat_set)
		p_count = max(len(mod_hashes), len(DeltaPinnedAudit.select_cluster_candidates(pkg.get('modules') or {}, pkg.get('declared_participants') or ())))
		max_rounds = min(ConvergenceLedger.MAX_ADAPTIVE_ROUNDS, 3 + math.ceil(math.log2(max(2, 1 + p_count))))
		eff_rounds = int(entry.get('effective_rounds') or 0) + (0 if late_only else 1)
		reasons = ConvergenceLedger.__thrash_reasons(regression_set, repeat_streak, hash_cycle, low_nov, eff_rounds, max_rounds)
		return {'all_sigs': all_sigs, 'resolved': resolved, 'repeat_set': repeat_set, 'regression_set': regression_set, 'repeat_streak': repeat_streak, 'seen_hashes': seen_hashes, 'norm_txt': norm_txt, 'participant_count': p_count, 'max_rounds': max_rounds, 'effective_rounds': eff_rounds, 'thrash_reasons': reasons}
	# @used-by :meth:`ConvergenceLedger.__apply_needs_changes()`
	@staticmethod
	def __init_round1_baseline(entry: dict[str, Any], round_idx: int, mod_hashes: dict[str, str], findings: Any) -> None:
		if 1 == round_idx and (not entry.get('round1_module_hashes')) and mod_hashes:
			entry['round1_module_hashes'] = dict(mod_hashes)
			flagged = {rel for f in findings or () if isinstance(f, Mapping) and 'open' == f.get('status') for rel in mod_hashes if FindingScopeSpecification.target_matches(f.get('target'), rel)}
			entry['round1_flagged_modules'] = sorted(flagged)
	# @used-by :meth:`ConvergenceLedger.__compute_convergence_metrics()`
	@staticmethod
	def __is_low_novelty(entry: Mapping[str, Any], norm_txt: str, mod_hashes: dict[str, str], repeat_set: set[str]) -> bool:
		prev_txt = str(entry.get('last_norm_text') or '')
		same_mods = mod_hashes == dict(entry.get('last_module_hashes') or {})
		return bool(repeat_set) and bool(prev_txt) and same_mods and ConvergenceLedger.LOW_NOVELTY_RATIO <= SequenceMatcher(None, prev_txt, norm_txt).ratio()
	# @used-by :meth:`ConvergenceLedger.__apply_needs_changes()`
	@staticmethod
	def __open_artifact_sigs(index: Mapping[str, Any], key: str) -> set[str]:
		out: set[str] = set()
		for f in index.get('open_findings') or ():
			if isinstance(f, Mapping) and 'open' == f.get('status') and ConvergenceLedger.artifact_key(f.get('issue_url'), str(f.get('subject_kind') or 'design'), target_repo=f.get('target_repo')) == key:
				out.add(FindingSignatureNormalizer.signature(f))
		return out
	# @used-by :meth:`ConvergenceLedger.__apply_needs_changes()`
	@staticmethod
	def __split_signatures(classified: list[dict[str, Any]]) -> tuple[set[str], set[str], bool]:
		open_f = [f for f in classified if 'open' == f.get('status')]
		blocking = [f for f in open_f if f.get('severity') in ('significant', 'critical')]
		target_f = blocking if blocking else open_f
		all_sigs = {str(f.get('canonical_signature') or FindingSignatureNormalizer.signature(f)) for f in target_f}
		late_sigs = {str(f.get('canonical_signature') or FindingSignatureNormalizer.signature(f)) for f in target_f if f.get('late_discovery')}
		active_sigs = all_sigs - late_sigs
		return (all_sigs, active_sigs, bool(all_sigs) and (not active_sigs))
	# @used-by :meth:`ConvergenceLedger.__compute_convergence_metrics()`
	@staticmethod
	def __thrash_reasons(regression_set: set[str], repeat_streak: int, hash_cycle: bool, low_nov: bool, eff_rounds: int, max_rounds: int) -> list[str]:
		out: list[str] = []
		if regression_set:
			out.append('oscillation_regression')
		if ConvergenceLedger.REPEAT_STREAK_LIMIT <= repeat_streak:
			out.append('repeat_stagnation')
		if hash_cycle:
			out.append('cyclic_artifact_hash')
		if low_nov:
			out.append('low_novelty_resubmission')
		if max_rounds <= eff_rounds:
			out.append('adaptive_ceiling_exceeded')
		return out
	# @used-by :meth:`ConvergenceLedger.__open_artifact_sigs()`
	# @used-by :meth:`ConvergenceLedger.check_dispatch_allowed()`
	# @used-by :meth:`ConvergenceLedger.check_prepare_allowed()`
	# @used-by :meth:`ConvergenceLedger.consume_rotation_on_prepare()`
	# @used-by :meth:`ConvergenceLedger.delta_context_for_prepare()`
	# @used-by :meth:`ConvergenceLedger.record_verdict()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__persist_review_index()`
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
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__apply_dispatches()`
	@staticmethod
	def check_dispatch_allowed(index: Mapping[str, Any], package_refs: tuple[str, ...] | list[str], *, parent_id: str | None=None) -> dict[str, Any]:
		r: dict[str, Any] = {'allowed': True, 'reason': None, 'state': ConvergenceLedger.OPEN}
		ledgers = index.get('convergence_ledgers') or {}
		for ref in package_refs:
			found = ReviewPackageState.find_package(index, ref)
			if None is found:
				continue
			pkg_sha, pkg_entry = found
			pending = ReviewPackageState.pending_dispatched(index, parent_id=parent_id or pkg_entry.get('parent_id'), issue_url=pkg_entry.get('issue_url'), subject_kind=pkg_entry.get('subject_kind'), exclude_pkg_sha=pkg_sha)
			if pending:
				r = {'allowed': False, 'state': 'DISPATCHED', 'reason': f"An arch-auditor package ({pending[0].get('package')}) is already DISPATCHED in this scope; record its verdict with arch-record-review or abort it with arch-abort-dispatch."}
				break
			key = ConvergenceLedger.artifact_key(pkg_entry.get('issue_url'), str(pkg_entry.get('subject_kind') or 'design'), target_repo=pkg_entry.get('target_repo'))
			led = ledgers.get(key) if isinstance(ledgers, Mapping) else None
			if isinstance(led, Mapping) and ConvergenceLedger.HARD_BLOCKED == led.get('state'):
				r = {'allowed': False, 'state': ConvergenceLedger.HARD_BLOCKED, 'reason': f'HARD_BLOCKED on {key}; stop dispatching arch-auditor and prepare a structured --blocked-report.'}
				break
		return r
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__prepare_convergence_guard()`
	# @used-by :meth:`Df.Harness.Gate.EpistemicConvergenceGate.EpistemicConvergenceGate.__check_ledger_prepare()`
	@staticmethod
	def check_prepare_allowed(index: Mapping[str, Any], *, issue_url: str | None, kind: str, parent_id: str | None=None, target_repo: str | None=None, repo: Path | None=None, participant_count: int=0, cached_approval: bool=False, compaction_count: int=0) -> dict[str, Any]:
		if cached_approval:
			r: dict[str, Any] = {'allowed': True, 'reason': None, 'state': ConvergenceLedger.OPEN, 'unblock': 'cached_approval'}
		elif RemediationPolicy.should_rotate_for_compaction(compaction_count):
			r = {'allowed': False, 'state': ConvergenceLedger.CONTEXT_ROTATION_REQUIRED, 'action': 'compaction_context_rotation', 'reason': f'CONTEXT_ROTATION_REQUIRED: Context compaction count ({compaction_count}) reached threshold ({RemediationPolicy.COMPACTION_ROTATION_THRESHOLD}); rotate to a clean context while keeping the artifact convergence ledger intact.'}
		else:
			key = ConvergenceLedger.artifact_key(issue_url, kind, target_repo=target_repo)
			ledgers = index.get('convergence_ledgers') or {}
			entry = ledgers.get(key) if isinstance(ledgers, Mapping) else None
			r = ConvergenceLedger.__evaluate_entry_prepare(entry, key, kind, parent_id, repo, participant_count)
		return r
	# @used-by :meth:`ConvergenceLedger.check_prepare_allowed()`
	@staticmethod
	def __evaluate_entry_prepare(entry: Any, key: str, kind: str, parent_id: str | None, repo: Path | None, participant_count: int) -> dict[str, Any]:
		if not isinstance(entry, Mapping):
			r: dict[str, Any] = {'allowed': True, 'reason': None, 'state': ConvergenceLedger.OPEN, 'unblock': None}
		elif ConvergenceLedger.HARD_BLOCKED == entry.get('state'):
			r = {'allowed': False, 'state': ConvergenceLedger.HARD_BLOCKED, 'reason': f"HARD_BLOCKED on {key}: post-rotation thrashing persisted ({', '.join(entry.get('thrash_reasons') or ())}); prepare a structured --blocked-report."}
		elif ConvergenceLedger.CONTEXT_ROTATION_REQUIRED == entry.get('state'):
			unblock = ConvergenceLedger.__check_unblock_condition(entry, kind, parent_id, repo, participant_count)
			if None is not unblock:
				r = {'allowed': True, 'reason': None, 'state': ConvergenceLedger.CONVERGING, 'unblock': unblock}
			else:
				rem = entry.get('remediation') or {}
				r = {'allowed': False, 'state': ConvergenceLedger.CONTEXT_ROTATION_REQUIRED, 'action': rem.get('action'), 'reason': f"CONTEXT_ROTATION_REQUIRED on {key} ({rem.get('action')}): {rem.get('message')}"}
		else:
			r = {'allowed': True, 'reason': None, 'state': str(entry.get('state') or ConvergenceLedger.OPEN), 'unblock': None}
		return r
	# @used-by :meth:`ConvergenceLedger.__evaluate_entry_prepare()`
	@staticmethod
	def __check_unblock_condition(entry: Mapping[str, Any], kind: str, parent_id: str | None, repo: Path | None, participant_count: int) -> str | None:
		last_p = str(entry.get('last_parent_id') or '').strip().lower()
		cur_p = str(parent_id or '').strip().lower()
		rem = entry.get('remediation') or {}
		if cur_p and last_p and cur_p != last_p:
			r: str | None = 'context_rotation'
		elif 'design' == kind and 'split_design_into_child_tasks' == rem.get('action') and 0 < participant_count <= RemediationPolicy.DESIGN_SPLIT_THRESHOLD:
			r = 'design_split'
		elif 'code_diff' == kind and RemediationPolicy.has_new_behavioral_test(repo, str(rem.get('blocked_test_fingerprint') or '')):
			r = 'red_first_test'
		else:
			r = None
		return r
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__register_package_index()`
	@staticmethod
	def consume_rotation_on_prepare(index: dict[str, Any], *, issue_url: str | None, kind: str, parent_id: str | None, target_repo: str | None=None, unblock: str | None=None) -> None:
		ledgers = index.get('convergence_ledgers')
		key = ConvergenceLedger.artifact_key(issue_url, kind, target_repo=target_repo)
		entry = ledgers.get(key) if isinstance(ledgers, dict) else None
		if isinstance(entry, dict):
			last_p = str(entry.get('last_parent_id') or '').strip().lower()
			cur_p = str(parent_id or '').strip().lower()
			rotated = bool(cur_p and last_p and cur_p != last_p and (ConvergenceLedger.CONTEXT_ROTATION_REQUIRED == entry.get('state') or entry.get('rotation_pending')))
			if rotated:
				entry['rotation_epoch'] = max(int(entry.get('rotation_epoch') or 0), 1)
				entry['effective_rounds'] = 0
				entry['repeat_streak'] = 0
				entry['state'] = ConvergenceLedger.CONVERGING
				entry['remediation'] = None
				entry['rotation_pending'] = False
			elif unblock in ('design_split', 'red_first_test'):
				entry['state'] = ConvergenceLedger.CONVERGING
				entry['repeat_streak'] = 0
				entry['remediation'] = None
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__prepare_convergence_guard()`
	@staticmethod
	def delta_context_for_prepare(index: Mapping[str, Any], *, issue_url: str | None, kind: str, module_hashes: Mapping[str, str], target_repo: str | None=None) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if 'code_diff' == kind and module_hashes:
			key = ConvergenceLedger.artifact_key(issue_url, kind, target_repo=target_repo)
			ledgers = index.get('convergence_ledgers') or {}
			entry = ledgers.get(key) if isinstance(ledgers, Mapping) else None
			if isinstance(entry, Mapping) and ConvergenceLedger.DELTA_VERIFY == entry.get('state') and entry.get('base_approved_sha256'):
				open_f = [f for f in index.get('open_findings') or () if isinstance(f, Mapping) and 'open' == f.get('status') and str(f.get('issue_url') or '').strip().lower() == str(issue_url or '').strip().lower()]
				r = DeltaPinnedAudit.build_delta_verify_context(module_hashes, base_approved_sha256=str(entry['base_approved_sha256']), clean_module_hashes=entry.get('clean_module_hashes') or {}, open_findings=open_f)
		return r
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__persist_review_index()`
	@staticmethod
	def record_verdict(index: dict[str, Any], pkg: Mapping[str, Any], verdict: Mapping[str, Any], *, review_id: str, package_sha256: str, parent_id: str, now_iso: str | None=None) -> dict[str, Any]:
		kind = str(pkg.get('subject_kind') or 'design')
		key = ConvergenceLedger.artifact_key(pkg.get('issue_url'), kind, target_repo=pkg.get('target_repo'))
		ledgers = index.setdefault('convergence_ledgers', {})
		entry = ledgers.setdefault(key, {'artifact_key': key, 'issue_url': pkg.get('issue_url'), 'subject_kind': kind, 'target_repo': pkg.get('target_repo'), 'state': ConvergenceLedger.OPEN, 'total_rounds': 0, 'effective_rounds': 0, 'max_rounds': 4, 'repeat_streak': 0, 'rotation_epoch': 0, 'rotation_pending': False, 'last_signatures': [], 'resolved_signatures': [], 'seen_artifact_hashes': [], 'clean_module_hashes': {}, 'base_approved_sha256': None, 'remediation': None, 'thrash_reasons': []})
		stamp = now_iso or datetime.now(timezone.utc).isoformat()
		commit_sha = ConvergenceLedger.__base_commit_sha(pkg.get('target_repo'))
		if None is not commit_sha:
			entry['base_commit_sha'] = commit_sha
		if 'approved' == verdict.get('result'):
			ConvergenceLedger.__apply_approved(entry, package_sha256, review_id, parent_id, stamp)
		else:
			ConvergenceLedger.__apply_needs_changes(index, entry, pkg, verdict, package_sha256, review_id, parent_id, stamp)
		return dict(entry)
