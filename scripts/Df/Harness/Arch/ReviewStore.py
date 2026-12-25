# 2026-11-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Mapping, Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import hashlib
import json
# 2026-12-02 "Implement ResponseUnitDigestSpecification for granular response receipt caching": https://github.com/dmitry-ai/harness/issues/514
# 2026-12-07 "Add artifact-scoped epistemic convergence ledger and non-locking remediation gate": https://github.com/dmitry-ai/harness/issues/573
# 2026-12-08 "Implement worktree single-pass audit, factual claim verifier, and ADR precedent store": https://github.com/dmitry-ai/harness/issues/613
from Df.Harness.Arch.AdrPrecedentStore import AdrPrecedentStore
from Df.Harness.Arch.ConvergenceLedger import ConvergenceLedger
# 2026-12-14 "Enforce artifact-hash anti-ping-pong and guarded sibling supersession lifecycle": https://github.com/dmitry-ai/harness/issues/733
from Df.Harness.Arch.ConvergenceMetricsEvaluator import ConvergenceMetricsEvaluator
from Df.Harness.Arch.DesignProxyEvaluator import DesignProxyEvaluator
from Df.Harness.Arch.Enforcement import Enforcement
from Df.Harness.Arch.FindingScopeSpecification import FindingScopeSpecification
# 2026-12-20 "Filter comment-only diffs and harden Tier-0 architecture preflight": https://github.com/dmitry-ai/harness/issues/798
from Df.Harness.Arch.IssueSpecHydrator import IssueSpecHydrator
# 2026-12-22 "Implement M-92 compact review input projection and ModuleBlobStore": https://github.com/dmitry-ai/harness/issues/815
from Df.Harness.Arch.ModuleBlobStore import ModuleBlobStore
# 2026-12-07 "Add Tier-0 static preflight and transitive impact manifest to arch-prepare": https://github.com/dmitry-ai/harness/issues/571
from Df.Harness.Arch.PrePrepareStaticGate import PrePrepareStaticGate
# 2026-12-07 "Remove ARCH-THRASH-GATE and ThrashCircuitState circuit breaker": https://github.com/dmitry-ai/harness/issues/569
from Df.Harness.Arch.RepoReceiptSpecification import RepoReceiptSpecification
from Df.Harness.Arch.ResponseUnitDigestSpecification import ResponseUnitDigestSpecification
# 2026-12-05 "Detect fenced JSON verdicts and unblock deadlocked dispatched packages": https://github.com/dmitry-ai/harness/issues/542
from Df.Harness.Arch.ReviewIndexRepository import ReviewIndexRepository
# 2026-12-22 "Implement M-92 compact review input projection and ModuleBlobStore": https://github.com/dmitry-ai/harness/issues/815
from Df.Harness.Arch.ReviewInputProjector import ReviewInputProjector
# 2026-12-08 "Implement ReviewLedgerWriter and bounded Round 2 delta convergence": https://github.com/dmitry-ai/harness/issues/611
from Df.Harness.Arch.ReviewLedgerWriter import ReviewLedgerWriter
# 2026-12-02 "Add ReviewPackageState lifecycle tracking in ReviewStore": https://github.com/dmitry-ai/harness/issues/519
from Df.Harness.Arch.ReviewPackageState import ReviewPackageState
# 2026-12-14 "Implement ReviewStorageRouter and route ReviewStore to owning storage_root": https://github.com/dmitry-ai/harness/issues/722
from Df.Harness.Arch.ReviewStorageRouter import ReviewStorageRouter
from Df.Harness.Arch.ReviewValidator import ReviewValidator
# 2026-12-22 "Implement PivotSupersessionSpecification and ScopedBoundaryRulingSpecification with hash integration": https://github.com/dmitry-ai/harness/issues/822
from Df.Harness.Arch.ScopedBoundaryRulingSpecification import ScopedBoundaryRulingSpecification
from Df.Harness.Arch.SpecValidator import SpecValidator
# 2026-12-07 "Remove ARCH-THRASH-GATE and ThrashCircuitState circuit breaker": https://github.com/dmitry-ai/harness/issues/569
from Df.Harness.Arch.TriggerClassifier import TriggerClassifier
# 2026-12-05 "Detect fenced JSON verdicts and unblock deadlocked dispatched packages": https://github.com/dmitry-ai/harness/issues/542
from Df.Harness.Arch.VerdictDecoder import VerdictDecoder
from Df.Harness.lib.path_template import dfh_is_linked
from agent_tools.path_registry import project_paths
from agent_tools.research import inside, json_data
from agent_tools.storage import write_immutable_bytes
# 2026-11-27 "Reorganize Harness scripts into single-class Mage2Pro modules": https://github.com/dmitry-ai/harness/issues/338
class ReviewStore:
	__VALID_KINDS = frozenset({'code_diff', 'design', 'response'})
	# @used-by :func:`agent_tools.arch.review_store.record_arch_review()`
	# @used-by :func:`test_arch_bounded_delta_convergence._record()`
	# @used-by :func:`test_arch_epistemic_convergence._record()`
	# @used-by :func:`test_arch_evaluator_cross_repo_and_retire_bound_resolver._record_verdict()`
	# @used-by :func:`test_arch_finding_supersession.record()`
	# @used-by :func:`test_arch_m92_wt1_projector_and_blobs._record()`
	# @used-by :func:`test_arch_unified_supersession_and_delta_checklist._record()`
	# @used-by :func:`test_arch_worktree_claims_and_adr_precedents._record_verdict()`
	# @used-by :func:`test_convergence_sibling_supersession_and_not_planned._record()`
	# @used-by :func:`test_convergence_unlimited_rounds._record()`
	# @used-by :func:`test_cross_project_worktree_arch_index._record()`
	# @used-by :func:`test_cross_repo_arch_audit._record()`
	# @used-by :func:`test_design_proxy_worktree_sibling_isolation._record_approved()`
	# @used-by :func:`test_review_package_state._record_verdict()`
	# @used-by :meth:`Df.Harness.Arch.ReviewCli.ReviewCli.__exec_arch_record_review()`
	# @used-by :meth:`test_antigravity_child_parent_binding_549.AntigravityChildParentBindingTests.test_01_child_subagent_arch_prepare_and_record_review_roundtrip()`
	# @used-by :meth:`test_arch_clean_slate_cegar_pivot.ArchCleanSlateCegarPivotReplayTests.__record()`
	# @used-by :meth:`test_arch_cli_and_gate_storage_routing.ArchCliAndGateStorageRoutingTests.test_01_adr_precedent_consent_in_client_and_persistence_in_storage_root()`
	# @used-by :meth:`test_arch_design_proxy.ArchDesignProxyTests.__record_approved()`
	# @used-by :meth:`test_arch_finding_supersession.FindingSupersessionTests.test_approved_code_diff_clears_explicitly_resolved_findings_without_files_preserving_unrelated()`
	# @used-by :meth:`test_arch_m92_wt3_round_proof_slice.ArchM92Wt3RoundProofSliceTests.test_01_review_store_and_facade_forward_expected_package_sha256_and_round_start_step()`
	# @used-by :meth:`test_arch_m92_wt4_warm_continuation.ArchM92Wt4WarmContinuationTests.test_02_review_store_auto_round_start_step_and_warm_abort_pair_scoping()`
	# @used-by :meth:`test_arch_m92_wt4_warm_continuation.ArchM92Wt4WarmContinuationTests.test_03_epistemic_and_review_prompt_gates_intercept_send_message_and_opencode_subagent()`
	# @used-by :meth:`test_arch_m92_wt4_warm_continuation.ArchM92Wt4WarmContinuationTests.test_05_r1_fixes_warm_abort_slice_compaction_detection_dispatch_gate_and_child_report()`
	# @used-by :meth:`test_arch_pivot_divergence_and_builder_gate.ArchPivotDivergenceAndBuilderGateTests.__record()`
	# @used-by :meth:`test_arch_pivot_divergence_and_builder_gate.ArchPivotDivergenceAndBuilderGateTests.test_07_r1_review_store_post_pivot_caps_and_approval_reset()`
	# @used-by :meth:`test_arch_pivot_supersession_and_boundary_ruling.ArchPivotSupersessionAndBoundaryRulingTests.test_04_ruling_downgrades_out_of_scope_vectors_on_r1_and_r2_but_never_waives_data_flow_or_violated_invariant()`
	# @used-by :meth:`test_arch_pivot_supersession_and_boundary_ruling.ArchPivotSupersessionAndBoundaryRulingTests.test_05_r1_isolation_pattern_gate_and_violated_persistence()`
	# @used-by :meth:`test_arch_pivot_supersession_and_boundary_ruling.ArchPivotSupersessionAndBoundaryRulingTests.test_06_r1_r2_delta_composition_pivot_scope_and_remediation()`
	# @used-by :meth:`test_arch_storage_owner_routing.ArchStorageOwnerRoutingTests.test_01_prepare_input_record_roundtrip_via_repo_writes_zero_files_in_client()`
	# @used-by :meth:`test_arch_storage_owner_routing.ArchStorageOwnerRoutingTests.test_05_unmocked_cross_root_codex_record_review_writes_proof_in_storage_root()`
	# @used-by :meth:`test_arch_storage_owner_routing.ArchStorageOwnerRoutingTests.test_09_r1_f1_to_f4_remoteless_default_canonical_dual_root_linked_repo_and_corrupt_cand()`
	# @used-by :meth:`test_arch_thrash_gate_removed.ArchThrashGateRemovedTests.test_02_review_store_allows_consecutive_rejections_without_tripped_lock()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_abort_dispatch_blocks_same_package_consumed_reviewer_replay()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_abort_dispatch_reenters_lifecycle()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_record_review_rejects_fenced_json_input_with_clear_error()`
	# @used-by :meth:`test_df_harness_s11_wave2e_arch.DfHarnessArchWave2eTests.test_enforcement_preserves_gates_and_395_participants()`
	# @used-by :meth:`test_df_harness_s11_wave2e_arch.DfHarnessArchWave2eTests.test_evaluator_checks_response_receipts_and_runner()`
	# @used-by :meth:`test_df_harness_s11_wave2e_arch.DfHarnessArchWave2eTests.test_review_store_roundtrip_auth_and_patch_seam()`
	# @used-by :meth:`test_noncode_audit_false_positives.NonCodeAuditFalsePositivesTests.test_response_unit_digest_ignores_external_host_os_section_with_workspace_root()`
	# @used-by :meth:`test_readonly_arch_triggers_and_provenance.ReadOnlyArchTriggersTests.test_genuine_arch_proposals_stay_significant_and_cached_across_prose_edits()`
	# @used-by :meth:`test_readonly_arch_triggers_and_provenance.ReadOnlyArchTriggersTests.test_r1_f1_f2_f3_f4_f5_spec_bypasses_subheadings_and_doc5_solution_caching()`
	def __init__(self, root: Path, *, auth_fn: Callable[..., dict[str, Any]] | None=None) -> None:
		self.__root = Path(root)
		self.__auth_fn = ReviewStore.authenticate_report if None is auth_fn else auth_fn
	# 2026-12-14 "Implement acyclic Arch proxy enforcement for read-only paradigm invariants and contrast replay": https://github.com/dmitry-ai/harness/issues/724
	# 2026-12-22 "Implement PivotSupersessionSpecification and ScopedBoundaryRulingSpecification with hash integration": https://github.com/dmitry-ai/harness/issues/822
	# @used-by :meth:`ReviewStore.__build_package_payload()`
	@staticmethod
	def __attach_optional_extras(extras: dict[str, Any], kind: str, response_text: str | None, spec_src: str, *, workspace_root: Path | None, delta_context: dict[str, Any] | None, precedents: Sequence[dict[str, Any]], scoped_boundary_ruling: Mapping[str, Any] | None, session_root: Path | None, storage_root: Path | None) -> None:
		from Df.Harness.Arch.ParadigmInvariantSpecification import ParadigmInvariantSpecification
		if 'response' == kind and None is not response_text:
			extras['arch_unit_hashes'] = ResponseUnitDigestSpecification.extract_units(response_text, workspace_root=workspace_root)['unit_hashes']
		for key, val in (('declared_alternatives', ParadigmInvariantSpecification.extract_declared_alternatives(spec_src)), ('delta_verify_context', delta_context), ('accepted_adr_precedents', list(precedents)), ('scoped_boundary_ruling', dict(scoped_boundary_ruling) if isinstance(scoped_boundary_ruling, Mapping) else None)):
			if val:
				extras[key] = val
		if session_root != storage_root and None not in (session_root, storage_root):
			extras['session_root'] = session_root.as_posix()
			extras['storage_root'] = storage_root.as_posix()
	# 2026-11-28 "Recognize cross-repo approved arch-auditor receipts in Enforcement.verify_staged": https://github.com/dmitry-ai/harness/issues/467
	# 2026-12-02 "Implement ResponseUnitDigestSpecification for granular response receipt caching": https://github.com/dmitry-ai/harness/issues/514
	# 2026-12-02 "Scope TriggerClassifier and TurnAuditor to workspace repos and guard RepoLinkResolver OSError": https://github.com/dmitry-ai/harness/issues/443
	# 2026-12-07 "Add Tier-0 static preflight and transitive impact manifest to arch-prepare": https://github.com/dmitry-ai/harness/issues/571
	# 2026-12-07 "Add canonical finding signatures and delta-pinned audit clustering": https://github.com/dmitry-ai/harness/issues/572
	# 2026-12-07 "Implement Tier-0 static symbol contract compiler for arch-prepare": https://github.com/dmitry-ai/harness/issues/575
	# 2026-12-08 "Implement worktree single-pass audit, factual claim verifier, and ADR precedent store": https://github.com/dmitry-ai/harness/issues/613
	# 2026-12-14 "Implement ReviewStorageRouter and route ReviewStore to owning storage_root": https://github.com/dmitry-ai/harness/issues/722
	# 2026-12-14 "Implement acyclic Arch proxy enforcement for read-only paradigm invariants and contrast replay": https://github.com/dmitry-ai/harness/issues/724
	# 2026-12-22 "Implement PivotSupersessionSpecification and ScopedBoundaryRulingSpecification with hash integration": https://github.com/dmitry-ai/harness/issues/822
	# @used-by :meth:`ReviewStore.prepare_package()`
	@staticmethod
	def __build_package_payload(kind: str, parent_id: str, response_text: str | None, spec_text: str | None, modules: dict[str, dict[str, Any]], issue_url: str | None, target_repo: str | None=None, *, workspace_root: Path | None=None, artifacts: dict[str, Any] | None=None, delta_context: dict[str, Any] | None=None, precedents: Sequence[dict[str, Any]]=(), scoped_boundary_ruling: Mapping[str, Any] | None=None, session_root: Path | None=None, storage_root: Path | None=None) -> dict[str, Any]:
		subj_sha = ReviewStore.__subject_digest(kind, response_text, spec_text, modules, issue_url, target_repo=target_repo, precedents=precedents, scoped_boundary_ruling=scoped_boundary_ruling)
		art = artifacts or {}
		spec_src = spec_text if None is not spec_text else (response_text or '')
		spec_res = art['spec_validation'] if 'spec_validation' in art else SpecValidator().validate(spec_src, require_full_fields='response' != kind)
		extras = PrePrepareStaticGate.artifact_extras(kind, art)
		ReviewStore.__attach_optional_extras(extras, kind, response_text, spec_src, workspace_root=workspace_root, delta_context=delta_context, precedents=precedents, scoped_boundary_ruling=scoped_boundary_ruling, session_root=session_root, storage_root=storage_root)
		return {'schema_version': 1, 'review_mode': 'falsifier', 'subject_kind': kind, 'subject_sha256': subj_sha, 'parent_id': parent_id, 'issue_url': issue_url, 'target_repo': target_repo, 'response_text': response_text, 'response_sha256': hashlib.sha256(response_text.encode('utf-8')).hexdigest() if None is not response_text else None, 'spec_text': spec_text, 'declared_participants': list(spec_res['participants']), 'spec_validation': spec_res, 'modules': modules, 'module_hashes': {k: v['sha256'] for k, v in modules.items()}, **extras}
	# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
	# @used-by :meth:`ReviewStore.prepare_package()`
	@staticmethod
	def __collect_modules(repo: Path | None, files: list[str] | None) -> dict[str, dict[str, Any]]:
		r: dict[str, dict[str, Any]] = {}
		if None is not repo and files:
			repo_p = Path(repo).resolve()
			clf = TriggerClassifier()
			for rel in sorted({ReviewStore.__norm_rel(f) for f in files if f}):
				target = inside(repo_p, rel)
				if not target.is_file():
					raise ValueError(f'Target module does not exist inside repo: {rel}')
				raw = target.read_bytes()
				text = raw.decode('utf-8', errors='replace')
				raw_sym = TriggerClassifier.extract_symbols(text, rel_path=rel)
				syms = {**{k: sorted(raw_sym[k]) for k in ('classes', 'cross_imports', 'functions', 'imports', 'interfaces')}, 'sloc': raw_sym['sloc']}
				r[rel] = {'sha256': hashlib.sha256(raw).hexdigest(), 'symbols': syms, 'trigger': clf.classify_code_change(rel, None, text)}
		return r
	# 2026-11-28 "Recognize cross-repo approved arch-auditor receipts in Enforcement.verify_staged": https://github.com/dmitry-ai/harness/issues/467
	# 2026-12-02 "Implement ResponseUnitDigestSpecification for granular response receipt caching": https://github.com/dmitry-ai/harness/issues/514
	# 2026-12-02 "Scope TriggerClassifier and TurnAuditor to workspace repos and guard RepoLinkResolver OSError": https://github.com/dmitry-ai/harness/issues/443
	# @used-by :meth:`ReviewStore.prepare_package()`
	@staticmethod
	def __is_cached(root: Path, index: dict[str, Any], subject_sha: str, modules: dict[str, dict[str, Any]], *, issue_url: str | None=None, target_repo: str | None=None, kind: str | None=None, response_text: str | None=None, parent_id: str | None=None, roots: list[Path] | tuple[Path, ...]=()) -> bool:
		if 'response' == kind and None is not response_text:
			r = ResponseUnitDigestSpecification(response_text, roots=roots, workspace_root=Path(root).resolve()).is_satisfied_by(index, parent_id)
		else:
			approved_mods = index.get('approved_modules') or {}
			scope = ReviewLedgerWriter.module_scope(root, target_repo, issue_url)
			by_subj = subject_sha in (index.get('approved_subjects') or {})
			by_mods = bool(modules) and all(((approved_mods.get(f'{scope}::{rel}' if scope else rel) or {}).get('sha256') == meta['sha256'] for rel, meta in modules.items()))
			r = by_subj or by_mods
		return r
	# 2026-12-20 "Filter comment-only diffs and harden Tier-0 architecture preflight": https://github.com/dmitry-ai/harness/issues/798
	# @used-by :meth:`ReviewStore.__resolve_spec_context()`
	# @used-by :meth:`test_wave4_tier0_arch_gates.Wave4Tier0ArchGatesTests.test_02_issue_spec_hydrator_auto_hydrates_child_and_parent_and_blocks_missing_worktree_spec()`
	@staticmethod
	def __has_approved_design(issue_url: str | None, index: dict[str, Any], roots: Sequence[Path], repo: Path | None) -> bool:
		norm_u = str(issue_url or '').strip().lower()
		if not norm_u:
			r = False
		else:
			scoped = {norm_u, DesignProxyEvaluator.resolve_parent_issue_url(issue_url, roots, repo).lower()}
			r = any((isinstance(v, dict) and 'design' == v.get('kind') and str(v.get('issue_url') or '').strip().lower() in scoped for v in (index.get('approved_subjects') or {}).values()))
		return r
	# @used-by :meth:`ReviewStore.prepare_package()`
	@staticmethod
	def __merged_index(root: Path) -> tuple[dict[str, Any], list[Path]]:
		idx_paths = Enforcement.arch_index_paths(root, None)
		# 2026-12-05 "Detect fenced JSON verdicts and unblock deadlocked dispatched packages": https://github.com/dmitry-ai/harness/issues/542
		local_idx = ReviewIndexRepository.index_path(root)
		if str(local_idx).lower() not in {str(p).lower() for p in idx_paths}:
			idx_paths = [local_idx, *idx_paths]
		return Enforcement.load_merged_index(idx_paths)
	# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
	# @used-by :meth:`ReviewStore.__collect_modules()`
	@staticmethod
	def __norm_rel(value: str) -> str:
		r = value.strip().replace('\\', '/')
		while r.startswith('./') or r.startswith('/'):
			r = r[2:] if r.startswith('./') else r[1:]
		return r
	# @used-by :meth:`ReviewStore.prepare_package()`
	@staticmethod
	def __normalize_repo(repo: Path | None) -> str | None:
		r: str | None = None
		if None is not repo:
			raw_p = Path(repo)
			if dfh_is_linked(raw_p):
				raise ValueError(f'Linked target_repo refused: {repo}')
			res = raw_p.resolve()
			if not res.is_dir():
				raise ValueError(f'Target repository directory does not exist: {repo}')
			r = res.as_posix()
		return r
	# 2026-12-14 "Implement ReviewStorageRouter and route ReviewStore to owning storage_root": https://github.com/dmitry-ai/harness/issues/722
	# @used-by :meth:`ReviewStore.record_review()`
	@staticmethod
	def __load_verified_package(root: Path, verdict: dict[str, Any], *, repo: Path | None=None, parent_id: str | None=None) -> tuple[Path, Path, str, str, str, dict[str, Any]]:
		pkg_ref = str(verdict.get('package') or '').strip()
		if not pkg_ref:
			raise ValueError('Arch-auditor verdict must specify package path')
		exp_sha = str(verdict.get('package_sha256') or '').strip() or None
		store_root, sess_root, pkg_path, pkg_rel, pkg_sha, pkg = ReviewStorageRouter.locate_package(root, pkg_ref, repo=repo, expected_sha=exp_sha, parent_id=parent_id)
		val_rel = pkg_ref if Path(pkg_ref).is_absolute() and Path(pkg_ref).resolve() == pkg_path else pkg_rel
		return (store_root, sess_root, pkg_rel, val_rel, pkg_sha, pkg)
	# 2026-12-07 "Add artifact-scoped epistemic convergence ledger and non-locking remediation gate": https://github.com/dmitry-ai/harness/issues/573
	# 2026-12-08 "Implement ReviewLedgerWriter and bounded Round 2 delta convergence": https://github.com/dmitry-ai/harness/issues/611
	# 2026-12-22 "Implement PivotSupersessionSpecification and ScopedBoundaryRulingSpecification with hash integration": https://github.com/dmitry-ai/harness/issues/822
	# @used-by :meth:`ReviewStore.prepare_package()`
	@staticmethod
	def __prepare_convergence_guard(root: Path, *, kind: str, parent_id: str, issue_url: str | None, target_repo: str | None, repo: Path | None, modules: dict[str, dict[str, Any]], participant_count: int, cached: bool, compaction_count: int, delta_context: dict[str, Any] | None, cur_text: str, subject_sha256: str, remediation_log: Sequence[Any] | None=None, precedents: Sequence[dict[str, Any]]=(), scoped_boundary_ruling: Mapping[str, Any] | None=None, pivot_builder_id: str | None=None, sess_root: Path | None=None, native_ctx: Mapping[str, Any] | None=None) -> tuple[dict[str, Any], dict[str, Any] | None]:
		local_idx = ReviewIndexRepository.load(root)
		mod_hashes = {k: v['sha256'] for k, v in modules.items()}
		# 2026-12-14 "Enforce artifact-hash anti-ping-pong and guarded sibling supersession lifecycle": https://github.com/dmitry-ai/harness/issues/733
		art_hash = ConvergenceMetricsEvaluator.artifact_hash(cur_text, mod_hashes, precedents, scoped_boundary_ruling=scoped_boundary_ruling)[0]
		chk = ConvergenceLedger.check_prepare_allowed(local_idx, issue_url=issue_url, kind=kind, parent_id=parent_id, target_repo=target_repo, repo=repo, participant_count=participant_count, cached_approval=cached, compaction_count=compaction_count, artifact_hash=art_hash, store_root=root, sess_root=sess_root, pivot_builder_id=pivot_builder_id, native_ctx=native_ctx)
		if not chk['allowed']:
			raise ValueError(f"EPISTEMIC-CONVERGENCE-GATE ({chk['state']}): {chk['reason']}")
		# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
		chk = {**chk, 'warm_continuation': ConvergenceLedger.evaluate_warm_continuation(local_idx, issue_url=issue_url, kind=kind, target_repo=target_repo, module_hashes=mod_hashes)}
		eff_delta = delta_context if None is not delta_context else ConvergenceLedger.delta_context_for_prepare(local_idx, issue_url=issue_url, kind=kind, module_hashes=mod_hashes, target_repo=target_repo, cur_text=cur_text, subject_sha256=subject_sha256, cached_approval=cached, remediation_log=remediation_log)
		return (chk, eff_delta)
	# 2026-12-22 "Implement M-92 compact review input projection and ModuleBlobStore": https://github.com/dmitry-ai/harness/issues/815
	# 2026-12-22 "Implement PivotSupersessionSpecification and ScopedBoundaryRulingSpecification with hash integration": https://github.com/dmitry-ai/harness/issues/822
	# @used-by :meth:`ReviewStore.prepare_package()`
	@staticmethod
	def __remediation_errors(store_root: Path, *, kind: str, issue_url: str | None, target_repo: str | None, remediation_log: Sequence[Any] | None, require_remediation: bool) -> list[str]:
		from Df.Harness.Arch.DeltaPinnedAudit import DeltaPinnedAudit
		local_idx = ReviewIndexRepository.load(store_root)
		open_ids = ScopedBoundaryRulingSpecification.filter_unwaived_finding_ids(local_idx, ConvergenceLedger.open_blocking_finding_ids(local_idx, issue_url=issue_url, kind=kind, target_repo=target_repo), issue_url=issue_url, kind=kind, target_repo=target_repo)
		return DeltaPinnedAudit.validate_remediation_entries(remediation_log, open_ids, require_all=require_remediation)
	# 2026-12-20 "Filter comment-only diffs and harden Tier-0 architecture preflight": https://github.com/dmitry-ai/harness/issues/798
	# @used-by :meth:`ReviewStore.prepare_package()`
	@staticmethod
	def __resolve_spec_context(kind: str, spec_text: str | None, issue_url: str | None, merged_idx: dict[str, Any], idx_roots: Sequence[Path], sess_root: Path, store_root: Path, eff_repo: Path | None, modules: dict[str, dict[str, Any]]) -> tuple[str | None, bool, bool]:
		has_prior = ReviewStore.__has_approved_design(issue_url, merged_idx, idx_roots, eff_repo) if 'code_diff' == kind else False
		eff_spec = IssueSpecHydrator.hydrate(issue_url, (sess_root, store_root, *idx_roots), eff_repo) if 'code_diff' == kind and None is spec_text and issue_url and (not has_prior) else spec_text
		req_uni = 'code_diff' == kind and None is eff_spec and (not has_prior) and IssueSpecHydrator.requires_design_spec(eff_repo, modules)
		return (eff_spec, 'code_diff' == kind and bool(eff_spec and eff_spec.strip()) and (not has_prior), req_uni)
	# 2026-12-08 "Implement worktree single-pass audit, factual claim verifier, and ADR precedent store": https://github.com/dmitry-ai/harness/issues/613
	# 2026-12-22 "Implement PivotSupersessionSpecification and ScopedBoundaryRulingSpecification with hash integration": https://github.com/dmitry-ai/harness/issues/822
	# @used-by :meth:`ReviewStore.__build_package_payload()`
	# @used-by :meth:`ReviewStore.prepare_package()`
	@staticmethod
	def __subject_digest(kind: str, response_text: str | None, spec_text: str | None, modules: dict[str, dict[str, Any]], issue_url: str | None, target_repo: str | None=None, *, precedents: Sequence[dict[str, Any]]=(), scoped_boundary_ruling: Mapping[str, Any] | None=None) -> str:
		basis: dict[str, Any] = {'kind': kind, 'issue_url': issue_url, 'response_sha256': hashlib.sha256(response_text.encode('utf-8')).hexdigest() if None is not response_text else None, 'spec_sha256': hashlib.sha256(spec_text.encode('utf-8')).hexdigest() if None is not spec_text else None, 'module_hashes': {k: v['sha256'] for k, v in sorted(modules.items())}}
		if None is not target_repo:
			basis['target_repo'] = target_repo
		if precedents:
			basis['accepted_adr_precedents'] = sorted((str(p.get('precedent_key') or '') for p in precedents if p.get('precedent_key')))
		ruling_sha = ScopedBoundaryRulingSpecification.ruling_digest(scoped_boundary_ruling)
		if None is not ruling_sha:
			basis['scoped_boundary_ruling'] = ruling_sha
		return hashlib.sha256(json_data(basis)).hexdigest()
	# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
	# @used-by :meth:`ReviewStore.record_review()`
	@staticmethod
	def __build_auth_kwargs(store_root: Path, sess_root: Path, pkg_sha: str, pkg: dict[str, Any], reviewer_id: str, round_start_step: int | None) -> dict[str, Any]:
		eff_start = round_start_step if None is not round_start_step else ConvergenceLedger.round_start_step_for_reviewer(ReviewIndexRepository.load(store_root), issue_url=pkg.get('issue_url'), kind=str(pkg.get('subject_kind') or 'design'), target_repo=pkg.get('target_repo'), reviewer_id=reviewer_id)
		return {'expected_package_sha256': pkg_sha, **({'storage_root': store_root} if store_root != sess_root else {}), **({'round_start_step': eff_start} if None is not eff_start else {})}
	# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
	# @used-by :meth:`ReviewStore.mark_packages_dispatched()`
	@staticmethod
	def __validate_dispatch_target(idx: dict[str, Any], package_refs: Sequence[str], norm_warm: str | None) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		for found in (ReviewPackageState.find_package(idx, ref) for ref in package_refs):
			if None is not found:
				sha, pe = found
				if pe.get('state') in (ReviewPackageState.RECORDED, ReviewPackageState.CACHED):
					r = {'allowed': False, 'reason': f"Package {pe.get('package')} is in terminal state {pe.get('state')} and cannot transition to DISPATCHED.", 'state': pe.get('state'), 'package_sha256': sha, 'matched_count': 0}
				elif norm_warm:
					warm = ConvergenceLedger.evaluate_warm_continuation(idx, issue_url=pe.get('issue_url'), kind=str(pe.get('subject_kind') or 'design'), target_repo=pe.get('target_repo'), module_hashes=pe.get('module_hashes'))
					if (not warm.get('eligible')) or str(warm.get('active_reviewer_id') or '').strip().lower() != norm_warm.lower():
						r = {'allowed': False, 'reason': f"Warm delta continuation blocked ({warm.get('reset_reason') or 'reviewer_mismatch'}): start a cold arch-auditor instead of reusing {norm_warm}.", 'state': pe.get('state'), 'package_sha256': sha, 'matched_count': 0}
				if None is not r:
					break
		return r
	# 2026-12-22 "Implement round-sliced review proofs and expected_package_sha256 binding": https://github.com/dmitry-ai/harness/issues/817
	# @used-by :meth:`ReviewStore.authenticate_report()`
	@staticmethod
	def __verify_native_evidence_slice(proof: dict[str, Any], *, expected_package_sha256: str | None, round_start_step: int | None) -> None:
		if expected_package_sha256:
			saved_sha = proof.get('expected_package_sha256')
			if None is not saved_sha and saved_sha != expected_package_sha256:
				raise ValueError('Native evidence expected_package_sha256 does not match frozen package')
			inputs = proof.get('review_inputs')
			if isinstance(inputs, list) and (not any((isinstance(it, dict) and it.get('package_sha256') == expected_package_sha256 for it in inputs))):
				raise ValueError('Native evidence review_inputs do not verify frozen package_sha256')
		if None is not round_start_step and (proof.get('round_start_step') != round_start_step or (isinstance(proof.get('final_step'), int) and proof['final_step'] <= round_start_step)):
			raise ValueError('Native evidence round_start_step/final_step does not match requested round slice')
	# 2026-12-05 "Detect fenced JSON verdicts and unblock deadlocked dispatched packages": https://github.com/dmitry-ai/harness/issues/542
	# 2026-12-14 "Route arch CLI and convergence gate workflows through ReviewStorageRouter": https://github.com/dmitry-ai/harness/issues/723
	# @used-by :meth:`Df.Harness.Arch.ReviewCli.ReviewCli.__exec_arch_abort_dispatch()`
	# @used-by :meth:`test_arch_cli_and_gate_storage_routing.ArchCliAndGateStorageRoutingTests.test_02a_abort_dispatch_without_and_with_repo_and_opencode_crash()`
	# @used-by :meth:`test_arch_cli_and_gate_storage_routing.ArchCliAndGateStorageRoutingTests.test_02b_abort_dispatch_canonical_dual_repo_and_corrupt_cand_skip()`
	# @used-by :meth:`test_arch_cli_and_gate_storage_routing.ArchCliAndGateStorageRoutingTests.test_05a_r1_f1_f2_real_junction_refusal_in_parser_gate_and_router()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_abort_dispatch_reenters_lifecycle()`
	@staticmethod
	def abort_dispatch(root: Path, package_ref: str, *, parent_id: str, reviewer_id: str, reason: str, native_evidence: Path | None=None, wait_timeout: float=0.0, platform: str | None=None, instance: str | None=None, proof_fn: Callable[..., dict[str, Any]] | None=None, repo: Path | None=None) -> dict[str, Any]:
		from Df.Harness.Arch.DispatchAborter import DispatchAborter
		return DispatchAborter(root, proof_fn=proof_fn, repo=repo).abort(package_ref, parent_id=parent_id, reviewer_id=reviewer_id, reason=reason, native_evidence=native_evidence, wait_timeout=wait_timeout, platform=platform, instance=instance)
	# 2026-12-14 "Implement ReviewStorageRouter and route ReviewStore to owning storage_root": https://github.com/dmitry-ai/harness/issues/722
	# 2026-12-22 "Implement round-sliced review proofs and expected_package_sha256 binding": https://github.com/dmitry-ai/harness/issues/817
	# @used-by :func:`agent_tools.arch.review_store._authenticate_arch_report()`
	# @used-by :meth:`ReviewStore.__init__()`
	# @used-by :meth:`test_arch_m92_wt3_round_proof_slice.ArchM92Wt3RoundProofSliceTests.test_02_native_evidence_branch_enforces_package_sha256_and_round_start_step()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_authenticate_report_diagnoses_fenced_native_response()`
	# @used-by :meth:`test_df_harness_s11_wave2e_arch.DfHarnessArchWave2eTests.test_review_store_roundtrip_auth_and_patch_seam()`
	@staticmethod
	def authenticate_report(root: Path, parent_id: str, reviewer_id: str, report_bytes: bytes, pkg_name: str, *, native_evidence: Path | None, wait_timeout: float, platform: str | None, instance: str | None, storage_root: Path | None=None, expected_package_sha256: str | None=None, round_start_step: int | None=None) -> dict[str, Any]:
		from agent_tools import metrics
		s_kw = {'storage_root': storage_root} if None is not storage_root and str(storage_root).strip() else {}
		if None is not native_evidence:
			raw_ev = json.loads(Path(native_evidence).read_text(encoding='utf-8'))
			proof = metrics.verify_native_proof(root, raw_ev, package=pkg_name, **s_kw)
			ReviewStore.__verify_native_evidence_slice(proof, expected_package_sha256=expected_package_sha256, round_start_step=round_start_step)
		else:
			sl_kw = {k: v for k, v in (('expected_package_sha256', expected_package_sha256), ('round_start_step', round_start_step)) if None is not v}
			proof = metrics.native_review_proof(root, parent_id, reviewer_id, write=True, platform=platform, instance=instance, wait_timeout=wait_timeout, role='ARCH', **s_kw, **sl_kw)
		# 2026-12-05 "Detect fenced JSON verdicts and unblock deadlocked dispatched packages": https://github.com/dmitry-ai/harness/issues/542
		if hashlib.sha256(report_bytes).hexdigest() != proof.get('final_response_sha256'):
			raise ValueError(VerdictDecoder.diagnose_digest_mismatch(report_bytes, proof.get('final_response_sha256')))
		return proof
	# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
	# @used-by :meth:`Df.Harness.Arch.ReviewCli.ReviewCli.__exec_arch_dispatch()`
	# @used-by :meth:`test_arch_m92_wt4_warm_continuation.ArchM92Wt4WarmContinuationTests.test_02_review_store_auto_round_start_step_and_warm_abort_pair_scoping()`
	# @used-by :meth:`test_arch_m92_wt4_warm_continuation.ArchM92Wt4WarmContinuationTests.test_05_r1_fixes_warm_abort_slice_compaction_detection_dispatch_gate_and_child_report()`
	# @used-by :meth:`test_arch_m92_wt4_warm_continuation.ArchM92Wt4WarmContinuationTests.test_06_r2_fixes_ag_missing_receipt_abort_and_live_upward_send_message()`
	@staticmethod
	def dispatch_package(root: Path, package_ref: str, *, parent_id: str | None=None, reviewer_id: str | None=None, repo: Path | None=None) -> dict[str, Any]:
		store_root, sess_root, _pkg_p, pkg_rel, pkg_sha, _pkg = ReviewStorageRouter.locate_package(root, package_ref, repo=repo, parent_id=parent_id)
		res = ReviewStore.mark_packages_dispatched(store_root, (pkg_rel,), parent_id=parent_id, warm_reviewer_id=reviewer_id)
		if (not res.get('allowed', True)) or ReviewPackageState.DISPATCHED != res.get('state'):
			raise ValueError(str(res.get('reason') or f"Package {pkg_rel} cannot transition to DISPATCHED (state: {res.get('state')})"))
		norm_rev = str(reviewer_id or '').strip() or None
		return {'dispatched': True, 'session_root': sess_root.as_posix(), 'storage_root': store_root.as_posix(), 'package': pkg_rel, 'package_sha256': pkg_sha, 'state': res.get('state'), 'warm_reviewer_id': norm_rev}
	# 2026-12-01 "Clear superseded null-issue response findings in ReviewStore.__update_approved_state": https://github.com/dmitry-ai/harness/issues/491
	# 2026-12-02 "Add ReviewPackageState lifecycle tracking in ReviewStore": https://github.com/dmitry-ai/harness/issues/519
	# 2026-12-07 "Remove ARCH-THRASH-GATE and ThrashCircuitState circuit breaker": https://github.com/dmitry-ai/harness/issues/569
	# @used-by :func:`agent_tools.arch.review_store.inspect_arch_status()`
	# @used-by :meth:`Df.Harness.Arch.ReviewCli.ReviewCli.__exec_arch_check()`
	# @used-by :meth:`test_arch_m92_wt4_warm_continuation.ArchM92Wt4WarmContinuationTests.test_02_review_store_auto_round_start_step_and_warm_abort_pair_scoping()`
	# @used-by :meth:`test_arch_m92_wt4_warm_continuation.ArchM92Wt4WarmContinuationTests.test_03_epistemic_and_review_prompt_gates_intercept_send_message_and_opencode_subagent()`
	# @used-by :meth:`test_arch_pivot_supersession_and_boundary_ruling.ArchPivotSupersessionAndBoundaryRulingTests.test_04_ruling_downgrades_out_of_scope_vectors_on_r1_and_r2_but_never_waives_data_flow_or_violated_invariant()`
	# @used-by :meth:`test_arch_same_issue_worktree_supersession.ArchSameIssueWorktreeSupersessionTests.test_01_deleted_worktree_code_diff_findings_superseded_by_later_same_issue_approval()`
	# @used-by :meth:`test_arch_storage_owner_routing.ArchStorageOwnerRoutingTests.test_01_prepare_input_record_roundtrip_via_repo_writes_zero_files_in_client()`
	# @used-by :meth:`test_arch_thrash_gate_removed.ArchThrashGateRemovedTests.test_02_review_store_allows_consecutive_rejections_without_tripped_lock()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_abort_dispatch_blocks_cross_package_and_unknown_surface_replay()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_abort_dispatch_reenters_lifecycle()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_abort_dispatch_refuses_to_discard_valid_needs_changes_verdict()`
	# @used-by :meth:`test_arch_worktree_claims_and_adr_precedents.ArchWorktreeClaimsAndAdrPrecedentsTests.test_04b_post_round2_normative_escalation_and_adr_unblock_lifecycle()`
	# @used-by :meth:`test_review_package_state.ReviewPackageStateTests.test_cached_approval_persists_terminal_cached_state_without_deadlock()`
	# @used-by :meth:`test_review_package_state.ReviewPackageStateTests.test_full_lifecycle_frozen_dispatched_recorded_and_inspect_status()`
	# @used-by :meth:`test_review_package_state.ReviewPackageStateTests.test_reprepare_preserves_dispatched_and_recorded_unless_superseded_by_cached()`
	@staticmethod
	def inspect_status(root: Path, *, repo: Path | None=None, response_text: str | None=None, issue_url: str | None=None, parent_id: str | None=None) -> dict[str, Any]:
		# 2026-12-14 "Implement ReviewStorageRouter and route ReviewStore to owning storage_root": https://github.com/dmitry-ai/harness/issues/722
		store_root = ReviewStorageRouter.resolve_storage_root(root, repo, kind='design', issue_url=issue_url) if None is response_text and (None is not repo or None is not issue_url) else Path(root).resolve()
		index = ReviewIndexRepository.load(store_root)
		# 2026-12-22 "Implement PivotSupersessionSpecification and ScopedBoundaryRulingSpecification with hash integration": https://github.com/dmitry-ai/harness/issues/822
		# 2026-12-22 "Supersede deleted-worktree code_diff findings on same-issue approved receipts": https://github.com/dmitry-ai/harness/issues/829
		from Df.Harness.Arch.Enforcement import Enforcement
		blocking = [f for f in Enforcement.blocking_findings(index, conversation_id=parent_id) if None is issue_url or f.get('issue_url') == issue_url]
		issues = [f"Open arch-auditor finding {f.get('id')} ({f.get('severity')}): {f.get('description')}" for f in blocking]
		if None is not response_text:
			spec_res = SpecValidator().validate(response_text, require_full_fields=False)
			issues.extend([f"ARCH-1 ({it['code']}): {it['message']}" for it in spec_res['issues']])
		# 2026-12-07 "Add artifact-scoped epistemic convergence ledger and non-locking remediation gate": https://github.com/dmitry-ai/harness/issues/573
		return {'valid': not issues, 'storage_root': store_root.as_posix(), 'approved_module_count': len(index.get('approved_modules') or {}), 'approved_subject_count': len(index.get('approved_subjects') or {}), 'blocking_findings': blocking, 'dispatched_packages': ReviewPackageState.all_dispatched(index, parent_id=parent_id, issue_url=issue_url), 'convergence_ledgers': index.get('convergence_ledgers') or {}, 'issues': issues, 'approved_modules': index.get('approved_modules') or {}, 'approved_subjects': index.get('approved_subjects') or {}}
	# @used-by :meth:`test_arch_bounded_delta_convergence.ArchBoundedDeltaConvergenceTests.test_01_review_ledger_writer_and_audit_duration_telemetry()`
	# @used-by :meth:`test_arch_cli_and_gate_storage_routing.ArchCliAndGateStorageRoutingTests.test_02a_abort_dispatch_without_and_with_repo_and_opencode_crash()`
	# @used-by :meth:`test_arch_cli_and_gate_storage_routing.ArchCliAndGateStorageRoutingTests.test_02b_abort_dispatch_canonical_dual_repo_and_corrupt_cand_skip()`
	# @used-by :meth:`test_arch_cli_and_gate_storage_routing.ArchCliAndGateStorageRoutingTests.test_05a_r1_f1_f2_real_junction_refusal_in_parser_gate_and_router()`
	# @used-by :meth:`test_arch_convergence_contracts.ArchConvergenceContractsTests.test_04_dispatch_aborter_antigravity_trace_defect_duality()`
	# @used-by :meth:`test_arch_convergence_contracts.ArchConvergenceContractsTests.test_05_dispatch_aborter_codex_missing_review_input_duality()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_abort_dispatch_blocks_codex_spoofed_agent_type_on_completed_paths()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_abort_dispatch_blocks_cross_package_and_unknown_surface_replay()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_abort_dispatch_blocks_same_package_consumed_reviewer_replay()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_abort_dispatch_crashed_antigravity_and_codex_fallback_guards()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_abort_dispatch_reenters_lifecycle()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_abort_dispatch_refuses_to_discard_valid_needs_changes_verdict()`
	# @used-by :meth:`test_paradigm_invariants_and_contract_locks.ParadigmInvariantsAndContractLocksTests.test_02_review_validator_delta_pinned_audit_and_dispatch_aborter_suboptimal_paradigm()`
	# @used-by :meth:`test_tier0_symbol_contract_verifier.Tier0SymbolContractVerifierTests.test_05_resolve_default_repo_acyclic_kind_scoping_and_convergence_key_roundtrip()`
	@staticmethod
	def mark_package_dispatched(root: Path, package_ref: str, *, parent_id: str | None=None) -> dict[str, Any]:
		return ReviewStore.mark_packages_dispatched(root, (package_ref,), parent_id=parent_id)
	# 2026-12-05 "Detect fenced JSON verdicts and unblock deadlocked dispatched packages": https://github.com/dmitry-ai/harness/issues/542
	# 2026-12-07 "Remove ARCH-THRASH-GATE and ThrashCircuitState circuit breaker": https://github.com/dmitry-ai/harness/issues/569
	# 2026-12-07 "Add artifact-scoped epistemic convergence ledger and non-locking remediation gate": https://github.com/dmitry-ai/harness/issues/573
	# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
	# @used-by :meth:`Df.Harness.Gate.EpistemicConvergenceGate.EpistemicConvergenceGate.__check_dispatch()`
	# @used-by :meth:`Df.Harness.Gate.EpistemicConvergenceGate.EpistemicConvergenceGate.__check_warm_dispatch()`
	# @used-by :meth:`ReviewStore.dispatch_package()`
	# @used-by :meth:`ReviewStore.mark_package_dispatched()`
	@staticmethod
	def mark_packages_dispatched(root: Path, package_refs: Sequence[str], *, parent_id: str | None=None, warm_reviewer_id: str | None=None) -> dict[str, Any]:
		r: dict[str, Any] = {'allowed': True, 'package_sha256': None, 'state': None, 'matched_count': 0}
		if ReviewIndexRepository.index_path(root).is_file() and package_refs:
			norm_warm = str(warm_reviewer_id or '').strip() or None
			# @used-by :meth:`ReviewStore.mark_packages_dispatched()`
			def _apply(idx: dict[str, Any]) -> tuple[dict[str, Any], bool]:
				pre_err = ReviewStore.__validate_dispatch_target(idx, package_refs, norm_warm)
				if None is not pre_err:
					out: tuple[dict[str, Any], bool] = (pre_err, False)
				else:
					res, mut = ReviewLedgerWriter.apply_dispatches(idx, package_refs, parent_id=parent_id)
					pe = (idx.get('packages') or {}).get(res.get('package_sha256')) if res.get('package_sha256') else None
					if res.get('allowed') and ReviewPackageState.DISPATCHED == res.get('state') and isinstance(pe, dict):
						mut = mut or (bool(norm_warm) or 'warm_reviewer_id' in pe)
						pe['warm_reviewer_id'] = norm_warm if norm_warm else pe.pop('warm_reviewer_id', None)
						if None is pe.get('warm_reviewer_id'):
							pe.pop('warm_reviewer_id', None)
					out = (res, mut)
				return out
			r = ReviewIndexRepository.locked_update(root, _apply)
		return r
	# 2026-12-02 "Implement ThrashCircuitState and ArchThrashGate anti-thrashing circuit breaker": https://github.com/dmitry-ai/harness/issues/520
	# 2026-12-05 "Allow child subagent parent binding in Antigravity ReviewProver": https://github.com/dmitry-ai/harness/issues/549
	# 2026-12-07 "Add Tier-0 static preflight and transitive impact manifest to arch-prepare": https://github.com/dmitry-ai/harness/issues/571
	# 2026-12-07 "Add canonical finding signatures and delta-pinned audit clustering": https://github.com/dmitry-ai/harness/issues/572
	# 2026-12-07 "Add artifact-scoped epistemic convergence ledger and non-locking remediation gate": https://github.com/dmitry-ai/harness/issues/573
	# 2026-12-07 "Implement Tier-0 static symbol contract compiler for arch-prepare": https://github.com/dmitry-ai/harness/issues/575
	# @used-by :func:`agent_tools.arch.review_store.prepare_arch_package()`
	# @used-by :func:`test_arch_finding_supersession.record()`
	# @used-by :meth:`Df.Harness.Arch.ReviewCli.ReviewCli.__exec_arch_prepare()`
	# @used-by :meth:`test_antigravity_child_parent_binding_549.AntigravityChildParentBindingTests.test_01_child_subagent_arch_prepare_and_record_review_roundtrip()`
	# @used-by :meth:`test_antigravity_child_parent_binding_549.AntigravityChildParentBindingTests.test_03_fail_closed_on_foreign_ancestor_mismatched_workspace_cycle_and_empty_top_level()`
	# @used-by :meth:`test_arch_bounded_delta_convergence.ArchBoundedDeltaConvergenceTests.test_01_review_ledger_writer_and_audit_duration_telemetry()`
	# @used-by :meth:`test_arch_bounded_delta_convergence.ArchBoundedDeltaConvergenceTests.test_02_canonical_rule_ids_and_report_contract_exposure()`
	# @used-by :meth:`test_arch_bounded_delta_convergence.ArchBoundedDeltaConvergenceTests.test_03_target_neighbors_delta_verify_and_round2_advisory_promotion()`
	# @used-by :meth:`test_arch_bounded_delta_convergence.ArchBoundedDeltaConvergenceTests.test_04_bounded_max_rounds_bonus_hard_cap_and_approval_reset()`
	# @used-by :meth:`test_arch_clean_slate_cegar_pivot.ArchCleanSlateCegarPivotReplayTests.test_01_replay_778_r1_to_r15_divergence_rollback_supersession_and_boundary_ruling()`
	# @used-by :meth:`test_arch_clean_slate_cegar_pivot.ArchCleanSlateCegarPivotReplayTests.test_02_replay_778_r16_to_r21_post_pivot_clean_builder_converges_without_false_reset()`
	# @used-by :meth:`test_arch_clean_slate_cegar_pivot.ArchCleanSlateCegarPivotReplayTests.test_04_replay_556_716_layered_1_to_1_to_1_refinement_zero_false_resets()`
	# @used-by :meth:`test_arch_cli_and_gate_storage_routing.ArchCliAndGateStorageRoutingTests.test_01_adr_precedent_consent_in_client_and_persistence_in_storage_root()`
	# @used-by :meth:`test_arch_cli_and_gate_storage_routing.ArchCliAndGateStorageRoutingTests.test_02a_abort_dispatch_without_and_with_repo_and_opencode_crash()`
	# @used-by :meth:`test_arch_cli_and_gate_storage_routing.ArchCliAndGateStorageRoutingTests.test_02b_abort_dispatch_canonical_dual_repo_and_corrupt_cand_skip()`
	# @used-by :meth:`test_arch_cli_and_gate_storage_routing.ArchCliAndGateStorageRoutingTests.test_04_epistemic_convergence_gate_cross_root_dispatch_prepare_unindexed_and_linked_repo()`
	# @used-by :meth:`test_arch_cli_and_gate_storage_routing.ArchCliAndGateStorageRoutingTests.test_05a_r1_f1_f2_real_junction_refusal_in_parser_gate_and_router()`
	# @used-by :meth:`test_arch_convergence_contracts.ArchConvergenceContractsTests.test_04_dispatch_aborter_antigravity_trace_defect_duality()`
	# @used-by :meth:`test_arch_convergence_contracts.ArchConvergenceContractsTests.test_05_dispatch_aborter_codex_missing_review_input_duality()`
	# @used-by :meth:`test_arch_delta_pinned_audit.DeltaPinnedAuditTests.test_02_partition_clusters_filters_non_paths_and_balances_boundaries()`
	# @used-by :meth:`test_arch_design_proxy.ArchDesignProxyTests.test_01_child_issue_proxy_approves_compliant_commit_and_blocks_undeclared_edges_and_cross_issue_leaks()`
	# @used-by :meth:`test_arch_design_proxy.ArchDesignProxyTests.test_02_pre_tool_strict_diff_precedence_and_zero_subprocess_guard()`
	# @used-by :meth:`test_arch_design_proxy.ArchDesignProxyTests.test_03_response_proxy_approves_completed_work_only_and_never_short_circuits_explicit_prepare()`
	# @used-by :meth:`test_arch_design_proxy.ArchDesignProxyTests.test_04_comment_only_xref_updates_do_not_trigger_design_proxy_mismatch()`
	# @used-by :meth:`test_arch_design_proxy.ArchDesignProxyTests.test_05_legacy_package_fallback_avoids_full_repo_manifest_build()`
	# @used-by :meth:`test_arch_design_proxy.ArchDesignProxyTests.test_06_declared_functional_lib_module_passes_while_class_pattern_washing_stays_blocked()`
	# @used-by :meth:`test_arch_epistemic_convergence.EpistemicConvergenceTests.test_01_replay_a388_556_converges_and_routes_r3_to_delta_verify()`
	# @used-by :meth:`test_arch_epistemic_convergence.EpistemicConvergenceTests.test_02_replay_a330_561_40_modules_disjoint_stays_converging()`
	# @used-by :meth:`test_arch_epistemic_convergence.EpistemicConvergenceTests.test_03_oscillation_repeat_hash_cycle_low_novelty_and_late_discovery_exemption()`
	# @used-by :meth:`test_arch_epistemic_convergence.EpistemicConvergenceTests.test_04_design_split_and_compaction_guard()`
	# @used-by :meth:`test_arch_epistemic_convergence.EpistemicConvergenceTests.test_05_code_diff_red_test_unblock_and_rotation_cap()`
	# @used-by :meth:`test_arch_epistemic_convergence.EpistemicConvergenceTests.test_06_gate_never_locks_writes_enforces_single_flight_and_zero_lite_ask()`
	# @used-by :meth:`test_arch_epistemic_convergence.EpistemicConvergenceTests.test_07_gate_enforces_compaction_rotation_via_recovery_receipt()`
	# @used-by :meth:`test_arch_evaluator_cross_repo_and_retire_bound_resolver.ArchEvaluatorCrossRepoAndRetireBoundResolverTests.test_01_evaluator_unions_touched_repos_and_created_edited_turn_issues()`
	# @used-by :meth:`test_arch_evaluator_cross_repo_and_retire_bound_resolver.ArchEvaluatorCrossRepoAndRetireBoundResolverTests.test_02_evaluator_tempdir_isolation_symlink_refusal_and_blocked_report_liveness()`
	# @used-by :meth:`test_arch_evaluator_cross_repo_and_retire_bound_resolver.ArchEvaluatorCrossRepoAndRetireBoundResolverTests.test_03_enforcement_empty_env_zero_sqlite_source_metadata_and_child_parent_chain()`
	# @used-by :meth:`test_arch_evaluator_cross_repo_and_retire_bound_resolver.ArchEvaluatorCrossRepoAndRetireBoundResolverTests.test_05a_r1_f1_f2_real_junction_index_refusal_and_real_producer_schemas()`
	# @used-by :meth:`test_arch_evaluator_cross_repo_and_retire_bound_resolver.ArchEvaluatorCrossRepoAndRetireBoundResolverTests.test_05b_r1_f3_f4_f5_tempdir_db_isolation_opencode_multi_ide_and_overlay_cold_roundtrip()`
	# @used-by :meth:`test_arch_finding_supersession.FindingSupersessionTests.test_approved_code_diff_clears_explicitly_resolved_findings_without_files_preserving_unrelated()`
	# @used-by :meth:`test_arch_finding_supersession.FindingSupersessionTests.test_review_store_collect_modules_preserves_dotfile_and_forwards_rejection_covered_rels()`
	# @used-by :meth:`test_arch_m92_wt1_projector_and_blobs.ArchM92Wt1ProjectorAndBlobsTests.test_01_module_blob_store_roundtrip_and_gc_on_retired_repo()`
	# @used-by :meth:`test_arch_m92_wt1_projector_and_blobs.ArchM92Wt1ProjectorAndBlobsTests.test_02_review_input_projector_r1_compaction_and_r2_code_diff()`
	# @used-by :meth:`test_arch_m92_wt1_projector_and_blobs.ArchM92Wt1ProjectorAndBlobsTests.test_04_convergence_ledger_post_approval_delta_verify()`
	# @used-by :meth:`test_arch_m92_wt3_round_proof_slice.ArchM92Wt3RoundProofSliceTests.test_01_review_store_and_facade_forward_expected_package_sha256_and_round_start_step()`
	# @used-by :meth:`test_arch_m92_wt3_round_proof_slice.ArchM92Wt3RoundProofSliceTests.test_02_native_evidence_branch_enforces_package_sha256_and_round_start_step()`
	# @used-by :meth:`test_arch_m92_wt4_warm_continuation.ArchM92Wt4WarmContinuationTests.test_02_review_store_auto_round_start_step_and_warm_abort_pair_scoping()`
	# @used-by :meth:`test_arch_m92_wt4_warm_continuation.ArchM92Wt4WarmContinuationTests.test_03_epistemic_and_review_prompt_gates_intercept_send_message_and_opencode_subagent()`
	# @used-by :meth:`test_arch_m92_wt4_warm_continuation.ArchM92Wt4WarmContinuationTests.test_04_arch_dispatch_cli_registration_and_docs_parity()`
	# @used-by :meth:`test_arch_m92_wt4_warm_continuation.ArchM92Wt4WarmContinuationTests.test_05_r1_fixes_warm_abort_slice_compaction_detection_dispatch_gate_and_child_report()`
	# @used-by :meth:`test_arch_m92_wt4_warm_continuation.ArchM92Wt4WarmContinuationTests.test_06_r2_fixes_ag_missing_receipt_abort_and_live_upward_send_message()`
	# @used-by :meth:`test_arch_pivot_divergence_and_builder_gate.ArchPivotDivergenceAndBuilderGateTests.test_02_convergence_ledger_captures_merge_base_transitions_on_linked_worktree_and_honors_ruling()`
	# @used-by :meth:`test_arch_pivot_divergence_and_builder_gate.ArchPivotDivergenceAndBuilderGateTests.test_07_r1_review_store_post_pivot_caps_and_approval_reset()`
	# @used-by :meth:`test_arch_pivot_supersession_and_boundary_ruling.ArchPivotSupersessionAndBoundaryRulingTests.test_03_scoped_boundary_ruling_changes_subject_digest_and_artifact_hash_without_code_edit()`
	# @used-by :meth:`test_arch_pivot_supersession_and_boundary_ruling.ArchPivotSupersessionAndBoundaryRulingTests.test_04_ruling_downgrades_out_of_scope_vectors_on_r1_and_r2_but_never_waives_data_flow_or_violated_invariant()`
	# @used-by :meth:`test_arch_pivot_supersession_and_boundary_ruling.ArchPivotSupersessionAndBoundaryRulingTests.test_05_r1_isolation_pattern_gate_and_violated_persistence()`
	# @used-by :meth:`test_arch_pivot_supersession_and_boundary_ruling.ArchPivotSupersessionAndBoundaryRulingTests.test_06_r1_r2_delta_composition_pivot_scope_and_remediation()`
	# @used-by :meth:`test_arch_pre_prepare_static_gate.PrePrepareStaticGateTests.test_01_incomplete_design_spec_fails_tier0_without_package_or_index_mutation()`
	# @used-by :meth:`test_arch_pre_prepare_static_gate.PrePrepareStaticGateTests.test_02_syntax_and_single_class_module_violations_fail_tier0()`
	# @used-by :meth:`test_arch_pre_prepare_static_gate.PrePrepareStaticGateTests.test_03_breaking_symbol_removal_blocks_omitted_consumer_and_passes_when_covered()`
	# @used-by :meth:`test_arch_pre_prepare_static_gate.PrePrepareStaticGateTests.test_04_transitive_consumers_used_by_and_cycles_in_impact_manifest()`
	# @used-by :meth:`test_arch_storage_owner_routing.ArchStorageOwnerRoutingTests.test_01_prepare_input_record_roundtrip_via_repo_writes_zero_files_in_client()`
	# @used-by :meth:`test_arch_storage_owner_routing.ArchStorageOwnerRoutingTests.test_02_design_by_issue_without_repo_and_response_locality()`
	# @used-by :meth:`test_arch_storage_owner_routing.ArchStorageOwnerRoutingTests.test_03_direct_harness_root_active_session_fallback_and_fail_closed()`
	# @used-by :meth:`test_arch_storage_owner_routing.ArchStorageOwnerRoutingTests.test_04_fresh_dual_repo_meta_ancestor_f8_and_tempdir_isolation()`
	# @used-by :meth:`test_arch_storage_owner_routing.ArchStorageOwnerRoutingTests.test_05_unmocked_cross_root_codex_record_review_writes_proof_in_storage_root()`
	# @used-by :meth:`test_arch_storage_owner_routing.ArchStorageOwnerRoutingTests.test_06_symlink_refusal_and_locate_package_root_with_local_client_index()`
	# @used-by :meth:`test_arch_storage_owner_routing.ArchStorageOwnerRoutingTests.test_07_real_registry_overlay_discovery_roots_and_no_issue_artifact_key()`
	# @used-by :meth:`test_arch_storage_owner_routing.ArchStorageOwnerRoutingTests.test_09_r1_f1_to_f4_remoteless_default_canonical_dual_root_linked_repo_and_corrupt_cand()`
	# @used-by :meth:`test_arch_thrash_gate_removed.ArchThrashGateRemovedTests.test_02_review_store_allows_consecutive_rejections_without_tripped_lock()`
	# @used-by :meth:`test_arch_unified_supersession_and_delta_checklist.ArchUnifiedSupersessionAndDeltaChecklistTests.test_01_unified_design_code_diff_supersedes_same_and_parent_design_findings_only_on_covered_modules()`
	# @used-by :meth:`test_arch_unified_supersession_and_delta_checklist.ArchUnifiedSupersessionAndDeltaChecklistTests.test_02a_round2_delta_checklist_promotes_clean_unrelated_pattern_finding()`
	# @used-by :meth:`test_arch_unified_supersession_and_delta_checklist.ArchUnifiedSupersessionAndDeltaChecklistTests.test_02b_round2_delta_checklist_fails_closed_on_neighbors_ungrounded_and_unclean()`
	# @used-by :meth:`test_arch_unified_supersession_and_delta_checklist.ArchUnifiedSupersessionAndDeltaChecklistTests.test_02c_round2_ungrounded_mixed_verdict_preserves_orig_findings_without_stripping_advisory()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.__prepare_design()`
	# @used-by :meth:`test_arch_worktree_claims_and_adr_precedents.ArchWorktreeClaimsAndAdrPrecedentsTests.test_02a_worktree_policy_cap_and_staged_commit_guard()`
	# @used-by :meth:`test_arch_worktree_claims_and_adr_precedents.ArchWorktreeClaimsAndAdrPrecedentsTests.test_02b_worktree_policy_never_shadows_design_and_tracks_post_allow()`
	# @used-by :meth:`test_arch_worktree_claims_and_adr_precedents.ArchWorktreeClaimsAndAdrPrecedentsTests.test_03_unified_worktree_code_diff_with_spec_runs_full_design_invariants_and_satisfies_proxy()`
	# @used-by :meth:`test_arch_worktree_claims_and_adr_precedents.ArchWorktreeClaimsAndAdrPrecedentsTests.test_04b_post_round2_normative_escalation_and_adr_unblock_lifecycle()`
	# @used-by :meth:`test_arch_worktree_claims_and_adr_precedents.ArchWorktreeClaimsAndAdrPrecedentsTests.test_05_cli_commands_registration_and_protocol_parity()`
	# @used-by :meth:`test_convergence_sibling_supersession_and_not_planned.ConvergenceSiblingAndNotPlannedTests.test_01_anti_ping_pong_hash_block_and_dead_post_adr_bonus_removed()`
	# @used-by :meth:`test_convergence_sibling_supersession_and_not_planned.ConvergenceSiblingAndNotPlannedTests.test_02_sibling_code_diff_supersedes_only_closed_cleaned_sibling()`
	# @used-by :meth:`test_convergence_sibling_supersession_and_not_planned.ConvergenceSiblingAndNotPlannedTests.test_03_not_planned_preflight_blocks_worktree_and_enforces_cap()`
	# @used-by :meth:`test_convergence_sibling_supersession_and_not_planned.ConvergenceSiblingAndNotPlannedTests.test_04_not_planned_ignores_open_approved_ledger_and_refuses_linked_index()`
	# @used-by :meth:`test_convergence_sibling_supersession_and_not_planned.ConvergenceSiblingAndNotPlannedTests.test_05_open_sibling_cleaned_not_superseded_and_real_junction_repo_root_refused()`
	# @used-by :meth:`test_convergence_unlimited_rounds.ConvergenceUnlimitedRoundsTests.test_01_rounds_1_to_5_and_normative_disagreement_stay_converging()`
	# @used-by :meth:`test_convergence_unlimited_rounds.ConvergenceUnlimitedRoundsTests.test_02_legacy_retired_lock_states_unblocked_while_single_flight_enforced()`
	# @used-by :meth:`test_convergence_unlimited_rounds.ConvergenceUnlimitedRoundsTests.test_03_cross_layer_gates_fail_closed_through_round3_and_clear_on_round4()`
	# @used-by :meth:`test_cross_project_worktree_arch_index.CrossProjectWorktreeArchIndexTests.test_01_antigravity_cross_project_worktree_commit_uses_bound_workspace_receipt()`
	# @used-by :meth:`test_cross_project_worktree_arch_index.CrossProjectWorktreeArchIndexTests.test_02_codex_and_opencode_bound_workspace_resolution_and_handoff()`
	# @used-by :meth:`test_cross_project_worktree_arch_index.CrossProjectWorktreeArchIndexTests.test_03_pre_tool_use_cwd_cross_repo_scoping_and_isolation()`
	# @used-by :meth:`test_cross_project_worktree_arch_index.CrossProjectWorktreeArchIndexTests.test_05_dual_repo_design_proxy_roundtrip_dedup_and_cwd_unwrap()`
	# @used-by :meth:`test_cross_project_worktree_arch_index.CrossProjectWorktreeArchIndexTests.test_06_freshness_precedence_and_zero_sqlite_commit_verification()`
	# @used-by :meth:`test_cross_project_worktree_arch_index.CrossProjectWorktreeArchIndexTests.test_07_dual_repo_design_rejects_unlisted_participant_and_fresh_harness_beats_stale_client()`
	# @used-by :meth:`test_cross_repo_arch_audit.CrossRepoArchAuditTests.test_arch_role_allows_downward_target_repo_only_and_blocks_ancestors_and_aa()`
	# @used-by :meth:`test_cross_repo_arch_audit.CrossRepoArchAuditTests.test_pre_tool_use_and_verify_staged_scope_receipts_and_findings_by_slug()`
	# @used-by :meth:`test_cross_repo_arch_audit.CrossRepoArchAuditTests.test_pre_tool_use_isolates_foreign_cwd_and_null_issue_receipts()`
	# @used-by :meth:`test_cross_repo_arch_audit.CrossRepoArchAuditTests.test_review_store_scopes_cross_repo_module_cache_and_finding_clearing()`
	# @used-by :meth:`test_design_proxy_worktree_sibling_isolation.DesignProxyWorktreeSiblingIsolationTests.test_02_untracked_r2_edit_and_disjoint_worktree_unified_design_isolation()`
	# @used-by :meth:`test_design_proxy_worktree_sibling_isolation.DesignProxyWorktreeSiblingIsolationTests.test_03_empty_turn_urls_after_sibling_close_preserves_worktree_policy_and_main_guard()`
	# @used-by :meth:`test_df_harness_s11_wave2e_arch.DfHarnessArchWave2eTests.test_enforcement_preserves_gates_and_395_participants()`
	# @used-by :meth:`test_df_harness_s11_wave2e_arch.DfHarnessArchWave2eTests.test_evaluator_checks_response_receipts_and_runner()`
	# @used-by :meth:`test_external_spec_memento_and_kb_credit.ExternalSpecMementoAndKbCreditTests.test_02_memento_hydrator_filters_code_spans_caps_payload_and_fails_closed()`
	# @used-by :meth:`test_noncode_audit_false_positives.NonCodeAuditFalsePositivesTests.test_response_unit_digest_ignores_external_host_os_section_with_workspace_root()`
	# @used-by :meth:`test_paradigm_invariants_and_contract_locks.ParadigmInvariantsAndContractLocksTests.test_01_paradigm_matrix_taxonomic_orthogonality_invariants_and_scoped_activation()`
	# @used-by :meth:`test_paradigm_invariants_and_contract_locks.ParadigmInvariantsAndContractLocksTests.test_02_review_validator_delta_pinned_audit_and_dispatch_aborter_suboptimal_paradigm()`
	# @used-by :meth:`test_paradigm_proxy_and_contrast_corpus.ParadigmProxyAndContrastCorpusTests.test_03_strawman_contract_adr_precedent_declared_alternatives_and_acyclic_arch()`
	# @used-by :meth:`test_readonly_arch_triggers_and_provenance.ReadOnlyArchTriggersTests.test_genuine_arch_proposals_stay_significant_and_cached_across_prose_edits()`
	# @used-by :meth:`test_readonly_arch_triggers_and_provenance.ReadOnlyArchTriggersTests.test_r1_f1_f2_f3_f4_f5_spec_bypasses_subheadings_and_doc5_solution_caching()`
	# @used-by :meth:`test_response_unit_digest_specification.ResponseUnitDigestSpecificationTests.test_legacy_flat_doc5_and_non_chimera_lazy_package_extraction()`
	# @used-by :meth:`test_response_unit_digest_specification.ResponseUnitDigestSpecificationTests.test_non_architectural_prose_edits_and_preamble_reuse_approved_receipt()`
	# @used-by :meth:`test_review_package_state.ReviewPackageStateTests.test_cached_approval_persists_terminal_cached_state_without_deadlock()`
	# @used-by :meth:`test_review_package_state.ReviewPackageStateTests.test_full_lifecycle_frozen_dispatched_recorded_and_inspect_status()`
	# @used-by :meth:`test_review_package_state.ReviewPackageStateTests.test_reprepare_preserves_dispatched_and_recorded_unless_superseded_by_cached()`
	# @used-by :meth:`test_review_package_state.ReviewPackageStateTests.test_scope_key_and_pending_dispatched_isolation()`
	# @used-by :meth:`test_review_package_state.ReviewPackageStateTests.test_terminal_recorded_and_cached_invariants_in_register_package()`
	# @used-by :meth:`test_tier0_code_budget_and_ast_manifest.Tier0CodeBudgetAndAstManifestTests.test_03_preprepare_specless_code_diff_lazy_ratchet_and_ast_manifest()`
	# @used-by :meth:`test_tier0_symbol_contract_verifier.Tier0SymbolContractVerifierTests.test_01_spec_validator_and_preprepare_extract_link6_blob_paths()`
	# @used-by :meth:`test_tier0_symbol_contract_verifier.Tier0SymbolContractVerifierTests.test_04_impact_manifest_builder_derives_deterministic_allowed_cross_imports()`
	# @used-by :meth:`test_tier0_symbol_contract_verifier.Tier0SymbolContractVerifierTests.test_05_resolve_default_repo_acyclic_kind_scoping_and_convergence_key_roundtrip()`
	# @used-by :meth:`test_wave4_tier0_arch_gates.Wave4Tier0ArchGatesTests.test_02_issue_spec_hydrator_auto_hydrates_child_and_parent_and_blocks_missing_worktree_spec()`
	@staticmethod
	def prepare_package(root: Path, parent_id: str, *, kind: str, response_text: str | None=None, spec_text: str | None=None, repo: Path | None=None, files: list[str] | None=None, issue_url: str | None=None, platform: str | None=None, instance: str | None=None, backend: Path | None=None, delta_context: dict[str, Any] | None=None, compaction_count: int=0, remediation_log: Sequence[Any] | None=None, strict_code_diff_files: bool=False, require_remediation: bool=False, pivot_builder_id: str | None=None) -> dict[str, Any]:
		if kind not in ReviewStore.__VALID_KINDS:
			raise ValueError(f'Unsupported architecture review subject kind: {kind}')
		# 2026-12-14 "Implement ReviewStorageRouter and route ReviewStore to owning storage_root": https://github.com/dmitry-ai/harness/issues/722
		sess_root, store_root, eff_repo = ReviewStorageRouter.resolve_prepare_roots(root, parent_id, kind=kind, repo=repo, issue_url=issue_url, platform=platform, instance=instance, backend=backend)
		target_repo, modules = (ReviewStore.__normalize_repo(eff_repo), ReviewStore.__collect_modules(eff_repo, files))
		merged_idx, idx_roots = ReviewStore.__merged_index(store_root)
		# 2026-12-20 "Filter comment-only diffs and harden Tier-0 architecture preflight": https://github.com/dmitry-ai/harness/issues/798
		spec_text, unified, require_unified = ReviewStore.__resolve_spec_context(kind, spec_text, issue_url, merged_idx, idx_roots, sess_root, store_root, eff_repo, modules)
		# 2026-12-22 "Implement M-92 compact review input projection and ModuleBlobStore": https://github.com/dmitry-ai/harness/issues/815
		# 2026-12-22 "Implement Lyapunov pivot divergence trigger and clean-head builder gate": https://github.com/dmitry-ai/harness/issues/827
		art = PrePrepareStaticGate.prepare_artifacts(kind, spec_text=spec_text, response_text=response_text, repo=eff_repo, modules=modules, root=store_root, unified_design=unified, require_unified_spec=require_unified, strict_code_diff_files=strict_code_diff_files, remediation_errors=ReviewStore.__remediation_errors(store_root, kind=kind, issue_url=issue_url, target_repo=target_repo, remediation_log=remediation_log, require_remediation=require_remediation), ledger_entry=(ReviewIndexRepository.load(store_root).get('convergence_ledgers') or {}).get(ConvergenceLedger.artifact_key(issue_url, kind, target_repo=target_repo)))
		# 2026-12-22 "Implement PivotSupersessionSpecification and ScopedBoundaryRulingSpecification with hash integration": https://github.com/dmitry-ai/harness/issues/822
		precs, ruling = (AdrPrecedentStore.scoped_precedents(merged_idx, targets=list(modules) or list(art['cluster_candidates']), issue_url=issue_url), ScopedBoundaryRulingSpecification.ruling_for_artifact(merged_idx, issue_url=issue_url, kind=kind, target_repo=target_repo))
		subj_sha = ReviewStore.__subject_digest(kind, response_text, spec_text, modules, issue_url, target_repo=target_repo, precedents=precs, scoped_boundary_ruling=ruling)
		cached = ReviewStore.__is_cached(store_root, merged_idx, subj_sha, modules, issue_url=issue_url, target_repo=target_repo, kind=kind, response_text=response_text, parent_id=parent_id, roots=idx_roots)
		cur_txt = spec_text if None is not spec_text else (response_text or '')
		# 2026-12-08 "Implement ReviewLedgerWriter and bounded Round 2 delta convergence": https://github.com/dmitry-ai/harness/issues/611
		# 2026-12-14 "Enforce artifact-hash anti-ping-pong and guarded sibling supersession lifecycle": https://github.com/dmitry-ai/harness/issues/733
		chk, eff_delta = ReviewStore.__prepare_convergence_guard(store_root, kind=kind, parent_id=parent_id, issue_url=issue_url, target_repo=target_repo, repo=eff_repo, modules=modules, participant_count=len(art['cluster_candidates']), cached=cached, compaction_count=compaction_count, delta_context=delta_context, cur_text=cur_txt, subject_sha256=subj_sha, remediation_log=remediation_log, precedents=precs, scoped_boundary_ruling=ruling, pivot_builder_id=pivot_builder_id, sess_root=sess_root, native_ctx={'platform': platform, 'instance': instance, 'backend': str(backend) if None is not backend else None})
		payload = ReviewStore.__build_package_payload(kind, parent_id, response_text, spec_text, modules, issue_url, target_repo=target_repo, workspace_root=sess_root, artifacts=art, delta_context=eff_delta, precedents=precs, scoped_boundary_ruling=ruling, session_root=sess_root, storage_root=store_root)
		raw = json_data(payload)
		pkg_sha = hashlib.sha256(raw).hexdigest()
		pkg_rel, pkg_state = ReviewLedgerWriter.register_package_index(store_root, raw, pkg_sha, payload, cached, unblock=chk.get('unblock'))
		ModuleBlobStore.store_repo_modules(store_root, eff_repo, modules)
		return {'valid': True, 'session_root': sess_root.as_posix(), 'storage_root': store_root.as_posix(), 'package': pkg_rel, 'package_abspath': (project_paths(store_root, exact_root=True).root / pkg_rel).resolve().as_posix(), 'package_sha256': pkg_sha, 'subject_kind': kind, 'subject_sha256': subj_sha, 'cached_approval': cached, 'package_state': pkg_state, 'module_hashes': payload['module_hashes'], 'impact_manifest': art['impact_manifest'], 'audit_clusters': art['audit_clusters'], 'convergence': chk}
	# @used-by :func:`agent_tools.arch.review_store.read_arch_review_input()`
	# @used-by :meth:`Df.Harness.Arch.ReviewCli.ReviewCli.__exec_arch_review_input()`
	# @used-by :meth:`test_arch_bounded_delta_convergence.ArchBoundedDeltaConvergenceTests.test_02_canonical_rule_ids_and_report_contract_exposure()`
	# @used-by :meth:`test_arch_cli_and_gate_storage_routing.ArchCliAndGateStorageRoutingTests.test_05a_r1_f1_f2_real_junction_refusal_in_parser_gate_and_router()`
	# @used-by :meth:`test_arch_m92_wt1_projector_and_blobs.ArchM92Wt1ProjectorAndBlobsTests.test_02_review_input_projector_r1_compaction_and_r2_code_diff()`
	# @used-by :meth:`test_arch_m92_wt1_projector_and_blobs.ArchM92Wt1ProjectorAndBlobsTests.test_04_convergence_ledger_post_approval_delta_verify()`
	# @used-by :meth:`test_arch_storage_owner_routing.ArchStorageOwnerRoutingTests.test_01_prepare_input_record_roundtrip_via_repo_writes_zero_files_in_client()`
	# @used-by :meth:`test_arch_storage_owner_routing.ArchStorageOwnerRoutingTests.test_05_unmocked_cross_root_codex_record_review_writes_proof_in_storage_root()`
	# @used-by :meth:`test_arch_storage_owner_routing.ArchStorageOwnerRoutingTests.test_07_real_registry_overlay_discovery_roots_and_no_issue_artifact_key()`
	# @used-by :meth:`test_arch_storage_owner_routing.ArchStorageOwnerRoutingTests.test_08_agent_tools_facade_and_lazy_phase1_zero_registry_or_glob_calls()`
	# @used-by :meth:`test_paradigm_proxy_and_contrast_corpus.ParadigmProxyAndContrastCorpusTests.test_03_strawman_contract_adr_precedent_declared_alternatives_and_acyclic_arch()`
	@staticmethod
	def read_review_input(root: Path, package_rel: str, *, parent_id: str | None=None, reviewer_id: str | None=None, repo: Path | None=None, full: bool=False) -> dict[str, Any]:
		# 2026-12-14 "Implement ReviewStorageRouter and route ReviewStore to owning storage_root": https://github.com/dmitry-ai/harness/issues/722
		store_root, sess_root, pkg_path, canon_rel, pkg_sha, pkg = ReviewStorageRouter.locate_package(root, package_rel, repo=repo, parent_id=parent_id)
		store_pp = project_paths(store_root, exact_root=True)
		# 2026-12-08 "Implement ReviewLedgerWriter and bounded Round 2 delta convergence": https://github.com/dmitry-ai/harness/issues/611
		# 2026-12-22 "Implement M-92 compact review input projection and ModuleBlobStore": https://github.com/dmitry-ai/harness/issues/815
		contract = {'canonical_rule_ids': sorted(ReviewValidator.CANONICAL_RULE_IDS), 'round2_out_of_scope_severity': 'minor'}
		return {'arch_review_input': 1, 'verified': True, 'project_root': store_pp.root.as_posix(), 'storage_root': store_pp.root.as_posix(), 'session_root': sess_root.as_posix(), 'package': canon_rel, 'package_abspath': pkg_path.as_posix(), 'package_sha256': pkg_sha, 'parent_id': parent_id or pkg.get('parent_id'), 'reviewer_id': reviewer_id, 'report_contract': contract, 'content': ReviewInputProjector.project(store_root, pkg, full=full)}
	# @used-by :func:`agent_tools.arch.review_store.record_arch_review()`
	# @used-by :func:`test_arch_bounded_delta_convergence._record()`
	# @used-by :func:`test_arch_epistemic_convergence._record()`
	# @used-by :func:`test_arch_evaluator_cross_repo_and_retire_bound_resolver._record_verdict()`
	# @used-by :func:`test_arch_finding_supersession.record()`
	# @used-by :func:`test_arch_m92_wt1_projector_and_blobs._record()`
	# @used-by :func:`test_arch_unified_supersession_and_delta_checklist._record()`
	# @used-by :func:`test_arch_worktree_claims_and_adr_precedents._record_verdict()`
	# @used-by :func:`test_convergence_sibling_supersession_and_not_planned._record()`
	# @used-by :func:`test_convergence_unlimited_rounds._record()`
	# @used-by :func:`test_cross_project_worktree_arch_index._record()`
	# @used-by :func:`test_cross_repo_arch_audit._record()`
	# @used-by :func:`test_design_proxy_worktree_sibling_isolation._record_approved()`
	# @used-by :func:`test_review_package_state._record_verdict()`
	# @used-by :meth:`Df.Harness.Arch.ReviewCli.ReviewCli.__exec_arch_record_review()`
	# @used-by :meth:`test_antigravity_child_parent_binding_549.AntigravityChildParentBindingTests.test_01_child_subagent_arch_prepare_and_record_review_roundtrip()`
	# @used-by :meth:`test_arch_clean_slate_cegar_pivot.ArchCleanSlateCegarPivotReplayTests.__record()`
	# @used-by :meth:`test_arch_cli_and_gate_storage_routing.ArchCliAndGateStorageRoutingTests.test_01_adr_precedent_consent_in_client_and_persistence_in_storage_root()`
	# @used-by :meth:`test_arch_design_proxy.ArchDesignProxyTests.__record_approved()`
	# @used-by :meth:`test_arch_finding_supersession.FindingSupersessionTests.test_approved_code_diff_clears_explicitly_resolved_findings_without_files_preserving_unrelated()`
	# @used-by :meth:`test_arch_m92_wt3_round_proof_slice.ArchM92Wt3RoundProofSliceTests.test_01_review_store_and_facade_forward_expected_package_sha256_and_round_start_step()`
	# @used-by :meth:`test_arch_m92_wt4_warm_continuation.ArchM92Wt4WarmContinuationTests.test_02_review_store_auto_round_start_step_and_warm_abort_pair_scoping()`
	# @used-by :meth:`test_arch_m92_wt4_warm_continuation.ArchM92Wt4WarmContinuationTests.test_03_epistemic_and_review_prompt_gates_intercept_send_message_and_opencode_subagent()`
	# @used-by :meth:`test_arch_m92_wt4_warm_continuation.ArchM92Wt4WarmContinuationTests.test_05_r1_fixes_warm_abort_slice_compaction_detection_dispatch_gate_and_child_report()`
	# @used-by :meth:`test_arch_pivot_divergence_and_builder_gate.ArchPivotDivergenceAndBuilderGateTests.__record()`
	# @used-by :meth:`test_arch_pivot_divergence_and_builder_gate.ArchPivotDivergenceAndBuilderGateTests.test_07_r1_review_store_post_pivot_caps_and_approval_reset()`
	# @used-by :meth:`test_arch_pivot_supersession_and_boundary_ruling.ArchPivotSupersessionAndBoundaryRulingTests.test_04_ruling_downgrades_out_of_scope_vectors_on_r1_and_r2_but_never_waives_data_flow_or_violated_invariant()`
	# @used-by :meth:`test_arch_pivot_supersession_and_boundary_ruling.ArchPivotSupersessionAndBoundaryRulingTests.test_05_r1_isolation_pattern_gate_and_violated_persistence()`
	# @used-by :meth:`test_arch_pivot_supersession_and_boundary_ruling.ArchPivotSupersessionAndBoundaryRulingTests.test_06_r1_r2_delta_composition_pivot_scope_and_remediation()`
	# @used-by :meth:`test_arch_storage_owner_routing.ArchStorageOwnerRoutingTests.test_01_prepare_input_record_roundtrip_via_repo_writes_zero_files_in_client()`
	# @used-by :meth:`test_arch_storage_owner_routing.ArchStorageOwnerRoutingTests.test_05_unmocked_cross_root_codex_record_review_writes_proof_in_storage_root()`
	# @used-by :meth:`test_arch_storage_owner_routing.ArchStorageOwnerRoutingTests.test_09_r1_f1_to_f4_remoteless_default_canonical_dual_root_linked_repo_and_corrupt_cand()`
	# @used-by :meth:`test_arch_thrash_gate_removed.ArchThrashGateRemovedTests.test_02_review_store_allows_consecutive_rejections_without_tripped_lock()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_abort_dispatch_blocks_same_package_consumed_reviewer_replay()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_abort_dispatch_reenters_lifecycle()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_record_review_rejects_fenced_json_input_with_clear_error()`
	# @used-by :meth:`test_df_harness_s11_wave2e_arch.DfHarnessArchWave2eTests.test_enforcement_preserves_gates_and_395_participants()`
	# @used-by :meth:`test_df_harness_s11_wave2e_arch.DfHarnessArchWave2eTests.test_evaluator_checks_response_receipts_and_runner()`
	# @used-by :meth:`test_df_harness_s11_wave2e_arch.DfHarnessArchWave2eTests.test_review_store_roundtrip_auth_and_patch_seam()`
	# @used-by :meth:`test_noncode_audit_false_positives.NonCodeAuditFalsePositivesTests.test_response_unit_digest_ignores_external_host_os_section_with_workspace_root()`
	# @used-by :meth:`test_readonly_arch_triggers_and_provenance.ReadOnlyArchTriggersTests.test_genuine_arch_proposals_stay_significant_and_cached_across_prose_edits()`
	# @used-by :meth:`test_readonly_arch_triggers_and_provenance.ReadOnlyArchTriggersTests.test_r1_f1_f2_f3_f4_f5_spec_bypasses_subheadings_and_doc5_solution_caching()`
	def record_review(self, report_bytes: bytes, *, parent_id: str, reviewer_id: str, native_evidence: Path | None=None, wait_timeout: float=0.0, platform: str | None=None, instance: str | None=None, repo: Path | None=None, round_start_step: int | None=None) -> dict[str, Any]:
		# 2026-12-05 "Detect fenced JSON verdicts and unblock deadlocked dispatched packages": https://github.com/dmitry-ai/harness/issues/542
		# 2026-12-14 "Implement ReviewStorageRouter and route ReviewStore to owning storage_root": https://github.com/dmitry-ai/harness/issues/722
		verdict = VerdictDecoder.parse_verdict_bytes(report_bytes)
		store_root, sess_root, pkg_rel, val_rel, pkg_sha, pkg = ReviewStore.__load_verified_package(self.__root, verdict, repo=repo, parent_id=parent_id)
		issues = ReviewValidator().validate(verdict, pkg, package_rel=val_rel, package_sha256=pkg_sha)
		if issues:
			raise ValueError('Invalid arch-auditor verdict: ' + '; '.join(issues))
		# 2026-12-22 "Implement round-sliced review proofs and expected_package_sha256 binding": https://github.com/dmitry-ai/harness/issues/817
		# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
		auth_kw = ReviewStore.__build_auth_kwargs(store_root, sess_root, pkg_sha, pkg, reviewer_id, round_start_step)
		proof = self.__auth_fn(sess_root, parent_id, reviewer_id, report_bytes, Path(pkg_rel).name, native_evidence=native_evidence, wait_timeout=wait_timeout, platform=platform, instance=instance, **auth_kw)
		v_sha = hashlib.sha256(report_bytes).hexdigest()
		pp = project_paths(store_root, exact_root=True)
		v_path = write_immutable_bytes(ReviewIndexRepository.arch_dir(store_root) / 'verdicts' / f'{reviewer_id}-{v_sha[:16]}.json', report_bytes, diff_error='Immutable arch-auditor verdict differs')
		v_rel = v_path.relative_to(pp.root).as_posix() if v_path.is_relative_to(pp.root) else v_path.as_posix()
		rev_id = f'{reviewer_id}:{v_sha[:12]}'
		# 2026-12-08 "Implement ReviewLedgerWriter and bounded Round 2 delta convergence": https://github.com/dmitry-ai/harness/issues/611
		# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
		f_step = proof.get('final_step')
		step_extra: dict[str, Any] = {'reviewer_final_step': f_step} if isinstance(f_step, int) and (not isinstance(f_step, bool)) else {}
		if ConvergenceLedger.detect_proof_compaction(proof):
			step_extra['reviewer_compacted'] = True
		entry: dict[str, Any] = {'review_id': rev_id, 'parent_id': parent_id, 'reviewer_id': reviewer_id, 'package': pkg_rel, 'package_sha256': pkg_sha, 'verdict': v_rel, 'verdict_sha256': v_sha, 'result': verdict['result'], 'subject_kind': pkg['subject_kind'], 'subject_sha256': pkg['subject_sha256'], 'recorded_at': datetime.now(timezone.utc).isoformat(), **step_extra}
		res = ReviewLedgerWriter.persist_review_index(store_root, pkg, verdict, entry)
		return {'valid': True, 'session_root': sess_root.as_posix(), 'storage_root': store_root.as_posix(), 'review_id': rev_id, 'result': res['result'], 'raw_result': res['raw_result'], 'approval_provenance': res['approval_provenance'], 'advisory_backlog': res['advisory_backlog'], 'audit_duration_ms': res['audit_duration_ms'], 'verdict': v_rel, 'verdict_sha256': v_sha, 'package': pkg_rel, 'package_sha256': pkg_sha, 'cached_modules': res['cached_modules'], 'open_findings': res['open_findings'], 'convergence': res['convergence'], 'native_proof': proof.get('proof')}
