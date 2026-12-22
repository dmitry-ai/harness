# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-07 "Add artifact-scoped epistemic convergence ledger and non-locking remediation gate": https://github.com/dmitry-ai/harness/issues/573
# 2026-12-08 "Implement ReviewLedgerWriter and bounded Round 2 delta convergence": https://github.com/dmitry-ai/harness/issues/611
from __future__ import annotations
from collections.abc import Mapping, Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import subprocess
# 2026-12-08 "Implement worktree single-pass audit, factual claim verifier, and ADR precedent store": https://github.com/dmitry-ai/harness/issues/613
from Df.Harness.Arch.AdrPrecedentStore import AdrPrecedentStore
# 2026-12-08 "Decompose DesignProxyEvaluator and ConvergenceLedger for CODE-4 headroom": https://github.com/dmitry-ai/harness/issues/615
from Df.Harness.Arch.ConvergenceMetricsEvaluator import ConvergenceMetricsEvaluator
from Df.Harness.Arch.DeltaPinnedAudit import DeltaPinnedAudit
from Df.Harness.Arch.FindingSignatureNormalizer import FindingSignatureNormalizer
from Df.Harness.Arch.RemediationPolicy import RemediationPolicy
from Df.Harness.Arch.ReviewPackageState import ReviewPackageState
_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
# 2026-12-08 "Remove TurnCompactionAdapter and CONTEXT_ROTATION_REQUIRED blocks from convergence gates": https://github.com/dmitry-ai/harness/issues/630
class ConvergenceLedger:
	CONVERGING = 'CONVERGING'
	DELTA_VERIFY = 'DELTA_VERIFY'
	LOW_NOVELTY_RATIO = 0.98
	MAX_BONUS_ROUNDS = 1
	MAX_ROUNDS = 2
	OPEN = 'OPEN'
	REPEAT_STREAK_LIMIT = 2
	# 2026-12-14 "Remove HARD_BLOCKED and USER_ADR_REQUIRED round-cap locks from convergence gates": https://github.com/dmitry-ai/harness/issues/726
	__LEGACY_RETIRED_STATES = frozenset({'CONTEXT_ROTATION_REQUIRED', 'HARD_BLOCKED', 'USER_ADR_REQUIRED'})
	# 2026-12-22 "Implement M-92 compact review input projection and ModuleBlobStore": https://github.com/dmitry-ai/harness/issues/815
	# @used-by :meth:`ConvergenceLedger.record_verdict()`
	@staticmethod
	def __apply_approved(entry: dict[str, Any], pkg: Mapping[str, Any], pkg_sha: str, review_id: str, parent_id: str, now_iso: str) -> None:
		mod_hashes = dict(pkg.get('module_hashes') or {})
		spec_txt = str(pkg.get('spec_text') or pkg.get('response_text') or '') or None
		entry.update({'state': ConvergenceLedger.OPEN, 'total_rounds': 0, 'effective_rounds': 0, 'max_rounds': ConvergenceLedger.MAX_ROUNDS, 'rotation_epoch': 0, 'repeat_streak': 0, 'last_signatures': [], 'resolved_signatures': [], 'seen_artifact_hashes': [], 'last_spec_text': None, 'round1_package_sha256': None, 'round1_findings': [], 'round1_module_hashes': {}, 'round1_flagged_modules': [], 'cycle_open_sigs': [], 'cycle_flagged_modules': [], 'remediation': None, 'thrash_reasons': [], 'rotation_pending': False, 'clean_module_hashes': mod_hashes, 'last_approved_module_hashes': mod_hashes, 'last_approved_spec_text': spec_txt, 'base_approved_sha256': pkg_sha, 'last_approved_sha256': pkg_sha, 'last_review_id': review_id, 'last_parent_id': parent_id, 'updated_at': now_iso})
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
		metrics = ConvergenceMetricsEvaluator.compute_metrics(entry, pkg, round_idx, prev_spec, classified, all_sigs, active_sigs, late_only, mod_hashes, still_open, max_rounds_base=ConvergenceLedger.MAX_ROUNDS, max_bonus_rounds=ConvergenceLedger.MAX_BONUS_ROUNDS, repeat_streak_limit=ConvergenceLedger.REPEAT_STREAK_LIMIT, low_novelty_ratio=ConvergenceLedger.LOW_NOVELTY_RATIO)
		dv = DeltaPinnedAudit.evaluate_delta_verify({**dict(verdict), 'findings': eff_findings}, pkg_sha)
		clean_hashes = DeltaPinnedAudit.compute_clean_module_hashes(mod_hashes, eff_findings)
		ConvergenceLedger.__commit_needs_changes_state(entry, pkg, pkg_sha, review_id, parent_id, now_iso, round_idx, metrics, dv, clean_hashes)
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
	# 2026-12-08 "Remove TurnCompactionAdapter and CONTEXT_ROTATION_REQUIRED blocks from convergence gates": https://github.com/dmitry-ai/harness/issues/630
	# 2026-12-14 "Remove HARD_BLOCKED and USER_ADR_REQUIRED round-cap locks from convergence gates": https://github.com/dmitry-ai/harness/issues/726
	# @used-by :meth:`ConvergenceLedger.consume_rotation_on_prepare()`
	@staticmethod
	def __can_rotate(entry: Mapping[str, Any], parent_id: str | None, unblock: str | None) -> bool:
		last_p = str(entry.get('last_parent_id') or '').strip().lower()
		cur_p = str(parent_id or '').strip().lower()
		return 'cached_approval' != unblock and bool(cur_p) and bool(last_p) and cur_p != last_p and bool(entry.get('remediation'))
	# 2026-12-14 "Remove HARD_BLOCKED and USER_ADR_REQUIRED round-cap locks from convergence gates": https://github.com/dmitry-ai/harness/issues/726
	# @used-by :meth:`ConvergenceLedger.__apply_needs_changes()`
	@staticmethod
	def __commit_needs_changes_state(entry: dict[str, Any], pkg: Mapping[str, Any], pkg_sha: str, review_id: str, parent_id: str, now_iso: str, round_idx: int, m: dict[str, Any], dv: dict[str, Any], clean_hashes: dict[str, str]) -> None:
		entry.update({'total_rounds': round_idx, 'effective_rounds': m['effective_rounds'], 'max_rounds': m['max_rounds'], 'repeat_streak': m['repeat_streak'], 'last_signatures': sorted(m['all_sigs']), 'resolved_signatures': sorted(m['resolved']), 'seen_artifact_hashes': m['seen_hashes'][-32:], 'last_norm_text': m['norm_txt'], 'last_module_hashes': dict(pkg.get('module_hashes') or {}), 'last_review_id': review_id, 'last_parent_id': parent_id, 'thrash_reasons': m['thrash_reasons'], 'updated_at': now_iso})
		if clean_hashes:
			entry['clean_module_hashes'] = clean_hashes
		if not m['thrash_reasons']:
			entry.update({'state': ConvergenceLedger.DELTA_VERIFY if dv['eligible'] else ConvergenceLedger.CONVERGING, 'remediation': None})
			if dv['eligible']:
				entry['base_approved_sha256'] = dv['base_approved_sha256']
		else:
			repo_p = Path(pkg['target_repo']) if pkg.get('target_repo') else None
			decision = RemediationPolicy.decide(entry, kind=str(pkg.get('subject_kind') or 'design'), participant_count=m['participant_count'], audit_clusters=pkg.get('audit_clusters') or (), thrash_reasons=m['thrash_reasons'], repeat_set=m['repeat_set'], regression_set=m['regression_set'], repo=repo_p, normative_findings=m['normative'], round_idx=round_idx)
			# 2026-12-08 "Remove TurnCompactionAdapter and CONTEXT_ROTATION_REQUIRED blocks from convergence gates": https://github.com/dmitry-ai/harness/issues/630
			entry.update({'state': decision['state'], 'remediation': decision, 'rotation_pending': False})
	# 2026-12-08 "Remove TurnCompactionAdapter and CONTEXT_ROTATION_REQUIRED blocks from convergence gates": https://github.com/dmitry-ai/harness/issues/630
	# 2026-12-14 "Remove HARD_BLOCKED and USER_ADR_REQUIRED round-cap locks from convergence gates": https://github.com/dmitry-ai/harness/issues/726
	# 2026-12-14 "Enforce artifact-hash anti-ping-pong and guarded sibling supersession lifecycle": https://github.com/dmitry-ai/harness/issues/733
	# @used-by :meth:`ConvergenceLedger.check_prepare_allowed()`
	@staticmethod
	def __evaluate_entry_prepare(entry: Any, *, artifact_hash: str | None=None) -> dict[str, Any]:
		if not isinstance(entry, Mapping):
			r: dict[str, Any] = {'allowed': True, 'reason': None, 'state': ConvergenceLedger.OPEN, 'unblock': None}
		elif None is not artifact_hash and artifact_hash in (entry.get('seen_artifact_hashes') or ()):
			r = {'allowed': False, 'reason': 'Identical rejected artifact hash already failed arch-auditor (ping-pong resubmission blocked); modify code or spec, decompose into bounded child tasks, or delegate remediation to a self subagent before re-running arch-prepare (never exit via --blocked-report).', 'state': ConvergenceLedger.CONVERGING, 'unblock': None}
		elif entry.get('state') in ConvergenceLedger.__LEGACY_RETIRED_STATES:
			r = {'allowed': True, 'reason': None, 'state': ConvergenceLedger.CONVERGING, 'unblock': None}
		else:
			r = {'allowed': True, 'reason': None, 'state': str(entry.get('state') or ConvergenceLedger.OPEN), 'unblock': None}
		return r
	# @used-by :meth:`ConvergenceLedger.delta_context_for_prepare()`
	@staticmethod
	def __has_existing_package(index: Mapping[str, Any], subject_sha256: str | None, key: str) -> bool:
		r = False
		if subject_sha256:
			for item in (index.get('packages') or {}).values():
				if isinstance(item, Mapping) and item.get('subject_sha256') == subject_sha256 and ReviewPackageState.ABORTED != item.get('state') and ConvergenceLedger.artifact_key(item.get('issue_url'), str(item.get('subject_kind') or 'design'), target_repo=item.get('target_repo')) == key:
					r = True
					break
		return r
	# @used-by :meth:`ConvergenceLedger.__apply_needs_changes()`
	@staticmethod
	def __open_artifact_sigs(index: Mapping[str, Any], key: str) -> set[str]:
		out: set[str] = set()
		for f in index.get('open_findings') or ():
			if isinstance(f, Mapping) and 'open' == f.get('status') and ConvergenceLedger.artifact_key(f.get('issue_url'), str(f.get('subject_kind') or 'design'), target_repo=f.get('target_repo')) == key:
				out.add(FindingSignatureNormalizer.signature(f))
		return out
	# @used-by :meth:`ConvergenceLedger.__has_existing_package()`
	# @used-by :meth:`ConvergenceLedger.__open_artifact_sigs()`
	# @used-by :meth:`ConvergenceLedger.check_prepare_allowed()`
	# @used-by :meth:`ConvergenceLedger.consume_rotation_on_prepare()`
	# @used-by :meth:`ConvergenceLedger.delta_context_for_prepare()`
	# @used-by :meth:`ConvergenceLedger.open_blocking_finding_ids()`
	# @used-by :meth:`ConvergenceLedger.record_verdict()`
	# @used-by :meth:`Df.Harness.Arch.ReviewCli.ReviewCli.__exec_arch_record_adr_precedent()`
	# @used-by :meth:`Df.Harness.Arch.ReviewLedgerWriter.ReviewLedgerWriter.__evaluate_round2_scope()`
	# @used-by :meth:`Df.Harness.Arch.ReviewLedgerWriter.ReviewLedgerWriter.persist_review_index()`
	# @used-by :meth:`test_arch_convergence_contracts.ArchConvergenceContractsTests.test_02_user_adr_and_hard_blocked_never_rotate_and_child_subagent_delegates()`
	# @used-by :meth:`test_arch_m92_wt1_projector_and_blobs.ArchM92Wt1ProjectorAndBlobsTests.test_05_per_file_diff_cap_removal_diff_and_adr_precedent_exclusion()`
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
	def check_prepare_allowed(index: Mapping[str, Any], *, issue_url: str | None, kind: str, parent_id: str | None=None, target_repo: str | None=None, repo: Path | None=None, participant_count: int=0, cached_approval: bool=False, compaction_count: int=0, artifact_hash: str | None=None) -> dict[str, Any]:
		# 2026-12-08 "Remove TurnCompactionAdapter and CONTEXT_ROTATION_REQUIRED blocks from convergence gates": https://github.com/dmitry-ai/harness/issues/630
		if cached_approval:
			r: dict[str, Any] = {'allowed': True, 'reason': None, 'state': ConvergenceLedger.OPEN, 'unblock': 'cached_approval'}
		else:
			key = ConvergenceLedger.artifact_key(issue_url, kind, target_repo=target_repo)
			ledgers = index.get('convergence_ledgers') or {}
			entry = ledgers.get(key) if isinstance(ledgers, Mapping) else None
			# 2026-12-14 "Enforce artifact-hash anti-ping-pong and guarded sibling supersession lifecycle": https://github.com/dmitry-ai/harness/issues/733
			r = ConvergenceLedger.__evaluate_entry_prepare(entry, artifact_hash=artifact_hash)
		return r
	# @used-by :meth:`Df.Harness.Arch.ReviewLedgerWriter.ReviewLedgerWriter.register_package_index()`
	# @used-by :meth:`test_arch_convergence_contracts.ArchConvergenceContractsTests.test_02_user_adr_and_hard_blocked_never_rotate_and_child_subagent_delegates()`
	# @used-by :meth:`test_convergence_unlimited_rounds.ConvergenceUnlimitedRoundsTests.test_02_legacy_retired_lock_states_unblocked_while_single_flight_enforced()`
	@staticmethod
	def consume_rotation_on_prepare(index: dict[str, Any], *, issue_url: str | None, kind: str, parent_id: str | None, target_repo: str | None=None, unblock: str | None=None) -> None:
		ledgers = index.get('convergence_ledgers')
		key = ConvergenceLedger.artifact_key(issue_url, kind, target_repo=target_repo)
		entry = ledgers.get(key) if isinstance(ledgers, dict) else None
		# 2026-12-08 "Remove TurnCompactionAdapter and CONTEXT_ROTATION_REQUIRED blocks from convergence gates": https://github.com/dmitry-ai/harness/issues/630
		if isinstance(entry, dict) and ConvergenceLedger.__can_rotate(entry, parent_id, unblock):
			entry['rotation_epoch'] = int(entry.get('rotation_epoch') or 0) + 1
			entry['repeat_streak'] = 0
			entry['state'] = ConvergenceLedger.CONVERGING
			entry['remediation'] = None
			entry['rotation_pending'] = False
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
	# 2026-12-22 "Implement M-92 compact review input projection and ModuleBlobStore": https://github.com/dmitry-ai/harness/issues/815
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__remediation_errors()`
	# @used-by :meth:`test_arch_m92_wt1_projector_and_blobs.ArchM92Wt1ProjectorAndBlobsTests.test_05_per_file_diff_cap_removal_diff_and_adr_precedent_exclusion()`
	@staticmethod
	def open_blocking_finding_ids(index: Mapping[str, Any], *, issue_url: str | None, kind: str, target_repo: str | None=None) -> list[str]:
		key = ConvergenceLedger.artifact_key(issue_url, kind, target_repo=target_repo)
		entry = (index.get('convergence_ledgers') or {}).get(key)
		if isinstance(entry, Mapping) and 1 <= int(entry.get('total_rounds') or 0):
			r = sorted({str(f.get('id') or '').strip() for f in index.get('open_findings') or () if isinstance(f, Mapping) and 'open' == f.get('status') and f.get('severity') in ('critical', 'significant') and (not AdrPrecedentStore.is_covered_by_precedent(index, f)) and ConvergenceLedger.artifact_key(f.get('issue_url'), str(f.get('subject_kind') or 'design'), target_repo=f.get('target_repo')) == key and str(f.get('id') or '').strip()})
		else:
			r = []
		return r
	# @used-by :meth:`Df.Harness.Arch.ReviewLedgerWriter.ReviewLedgerWriter.persist_review_index()`
	@staticmethod
	def record_verdict(index: dict[str, Any], pkg: Mapping[str, Any], verdict: Mapping[str, Any], *, review_id: str, package_sha256: str, parent_id: str, now_iso: str | None=None, effective_result: str | None=None, findings_override: Sequence[Mapping[str, Any]] | None=None) -> dict[str, Any]:
		kind = str(pkg.get('subject_kind') or 'design')
		key = ConvergenceLedger.artifact_key(pkg.get('issue_url'), kind, target_repo=pkg.get('target_repo'))
		ledgers = index.setdefault('convergence_ledgers', {})
		entry = ledgers.setdefault(key, {'artifact_key': key, 'issue_url': pkg.get('issue_url'), 'subject_kind': kind, 'target_repo': pkg.get('target_repo'), 'state': ConvergenceLedger.OPEN, 'total_rounds': 0, 'effective_rounds': 0, 'max_rounds': ConvergenceLedger.MAX_ROUNDS, 'repeat_streak': 0, 'rotation_epoch': 0, 'rotation_pending': False, 'last_signatures': [], 'resolved_signatures': [], 'seen_artifact_hashes': [], 'clean_module_hashes': {}, 'base_approved_sha256': None, 'remediation': None, 'thrash_reasons': []})
		stamp = now_iso or datetime.now(timezone.utc).isoformat()
		commit_sha = ConvergenceLedger.__base_commit_sha(pkg.get('target_repo'))
		if None is not commit_sha:
			entry['base_commit_sha'] = commit_sha
		eff = effective_result if None is not effective_result else verdict.get('result')
		if 'approved' == eff:
			ConvergenceLedger.__apply_approved(entry, pkg, package_sha256, review_id, parent_id, stamp)
		else:
			ConvergenceLedger.__apply_needs_changes(index, entry, pkg, verdict, package_sha256, review_id, parent_id, stamp, findings_override=findings_override)
		return dict(entry)
	# 2026-12-08 "Implement worktree single-pass audit, factual claim verifier, and ADR precedent store": https://github.com/dmitry-ai/harness/issues/613
	# @used-by :meth:`Df.Harness.Arch.AdrPrecedentStore.AdrPrecedentStore.record_precedent()`
	@staticmethod
	def unblock_by_adr_precedent(index: dict[str, Any], artifact_key: str, *, precedent_key: str) -> dict[str, Any]:
		entry = (index.get('convergence_ledgers') or {}).get(artifact_key)
		if isinstance(entry, dict):
			keys = list(entry.get('post_adr_precedent_keys') or ())
			if precedent_key not in keys:
				keys.append(precedent_key)
			eff_r = int(entry.get('effective_rounds') or 0)
			# 2026-12-14 "Enforce artifact-hash anti-ping-pong and guarded sibling supersession lifecycle": https://github.com/dmitry-ai/harness/issues/733
			entry.pop('post_adr_bonus_rounds', None)
			entry.update({'state': ConvergenceLedger.CONVERGING, 'remediation': None, 'rotation_pending': False, 'adr_escalated': True, 'repeat_streak': 0, 'post_adr_precedent_keys': keys, 'max_rounds': max(int(entry.get('max_rounds') or ConvergenceLedger.MAX_ROUNDS), eff_r + 1)})
			r = dict(entry)
		else:
			r = {}
		return r
