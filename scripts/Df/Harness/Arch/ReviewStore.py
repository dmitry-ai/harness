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
# 2026-12-31
# "Enforce pending dispatched review checks with dead-reviewer auto-abort":
# https://github.com/dmitry-ai/harness/issues/1576
from Df.Harness.Arch.DeadDispatchReaper import DeadDispatchReaper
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
	# @used-by :meth:`Df.Harness.Arch.ReviewCli.ReviewCli.__exec_arch_record_review()`
	def __init__(self, root: Path, *, auth_fn: Callable[..., dict[str, Any]] | None=None) -> None:
		self.__root = Path(root)
		self.__auth_fn = ReviewStore.authenticate_report if None is auth_fn else auth_fn
	# @used-by :func:`agent_tools.arch.review_store.record_arch_review()`
	# @used-by :meth:`Df.Harness.Arch.ReviewCli.ReviewCli.__exec_arch_record_review()`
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
	@staticmethod
	def abort_dispatch(root: Path, package_ref: str, *, parent_id: str, reviewer_id: str, reason: str, native_evidence: Path | None=None, wait_timeout: float=0.0, platform: str | None=None, instance: str | None=None, proof_fn: Callable[..., dict[str, Any]] | None=None, repo: Path | None=None) -> dict[str, Any]:
		from Df.Harness.Arch.DispatchAborter import DispatchAborter
		return DispatchAborter(root, proof_fn=proof_fn, repo=repo).abort(package_ref, parent_id=parent_id, reviewer_id=reviewer_id, reason=reason, native_evidence=native_evidence, wait_timeout=wait_timeout, platform=platform, instance=instance)
	# 2026-12-14 "Implement ReviewStorageRouter and route ReviewStore to owning storage_root": https://github.com/dmitry-ai/harness/issues/722
	# 2026-12-22 "Implement round-sliced review proofs and expected_package_sha256 binding": https://github.com/dmitry-ai/harness/issues/817
	# @used-by :func:`agent_tools.arch.review_store._authenticate_arch_report()`
	# @used-by :meth:`ReviewStore.__init__()`
	# @used-by tests/201–220/204.py::T204::t10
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
		# 2026-12-31 "Unwrap Markdown-fenced JSON verdicts with SHA-256 verification":
		# https://github.com/dmitry-ai/harness/issues/1580
		if not VerdictDecoder.matches_authenticated_digest(report_bytes, proof.get('final_response_sha256')):
			raise ValueError(VerdictDecoder.diagnose_digest_mismatch(report_bytes, proof.get('final_response_sha256')))
		return proof
	# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
	# @used-by :meth:`Df.Harness.Arch.ReviewCli.ReviewCli.__exec_arch_dispatch()`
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
	# @used-by tests/21–40/24.py::T24::t4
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
	# @used-by unused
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
	# @used-by :meth:`Df.Harness.Arch.ReviewCli.ReviewCli.__exec_arch_prepare()`
	# @used-by tests/221–240/234.py
	# @used-by tests/221–240/234.py::T234::t4
	# @used-by tests/221–240/234.py::T234::t5
	# @used-by tests/61–80/70.py::T70::t10
	# @used-by tests/61–80/70.py::T70::t7
	@staticmethod
	def prepare_package(root: Path, parent_id: str, *, kind: str, response_text: str | None=None, spec_text: str | None=None, repo: Path | None=None, files: list[str] | None=None, issue_url: str | None=None, platform: str | None=None, instance: str | None=None, backend: Path | None=None, delta_context: dict[str, Any] | None=None, compaction_count: int=0, remediation_log: Sequence[Any] | None=None, strict_code_diff_files: bool=False, require_remediation: bool=False, pivot_builder_id: str | None=None) -> dict[str, Any]:
		if kind not in ReviewStore.__VALID_KINDS:
			raise ValueError(f'Unsupported architecture review subject kind: {kind}')
		# 2026-12-14 "Implement ReviewStorageRouter and route ReviewStore to owning storage_root": https://github.com/dmitry-ai/harness/issues/722
		sess_root, store_root, eff_repo = ReviewStorageRouter.resolve_prepare_roots(root, parent_id, kind=kind, repo=repo, issue_url=issue_url, platform=platform, instance=instance, backend=backend)
		# 2026-12-31
		# "Enforce pending dispatched review checks with dead-reviewer auto-abort":
		# https://github.com/dmitry-ai/harness/issues/1576
		DeadDispatchReaper.enforce_pending_dispatched(store_root, parent_id, {'issue_url': issue_url, 'kind': kind}, {'instance': instance, 'platform': platform, 'repo': eff_repo, 'sess_root': sess_root})
		target_repo, modules = (ReviewStore.__normalize_repo(eff_repo), ReviewStore.__collect_modules(eff_repo, files))
		merged_idx, idx_roots = ReviewStore.__merged_index(store_root)
		# 2026-12-20 "Filter comment-only diffs and harden Tier-0 architecture preflight": https://github.com/dmitry-ai/harness/issues/798
		spec_text, unified, require_unified = ReviewStore.__resolve_spec_context(kind, spec_text, issue_url, merged_idx, idx_roots, sess_root, store_root, eff_repo, modules)
		# 2026-12-22 "Implement M-92 compact review input projection and ModuleBlobStore": https://github.com/dmitry-ai/harness/issues/815
		# 2026-12-22 "Implement Lyapunov pivot divergence trigger and clean-head builder gate": https://github.com/dmitry-ai/harness/issues/827
		# 2026-12-27 "Enforce Round 2 spec-scope retention and Harness regression test guards": https://github.com/dmitry-ai/harness/issues/1037
		art = PrePrepareStaticGate.prepare_artifacts(kind, spec_text=spec_text, response_text=response_text, repo=eff_repo, modules=modules, root=store_root, unified_design=unified, require_unified_spec=require_unified, strict_code_diff_files=strict_code_diff_files, remediation_errors=ReviewStore.__remediation_errors(store_root, kind=kind, issue_url=issue_url, target_repo=target_repo, remediation_log=remediation_log, require_remediation=require_remediation), ledger_entry={**((ReviewIndexRepository.load(store_root).get('convergence_ledgers') or {}).get(ConvergenceLedger.artifact_key(issue_url, kind, target_repo=target_repo)) or {}), 'issue_url': issue_url, 'remediation_log': list(remediation_log or ()), 'scoped_boundary_ruling': ScopedBoundaryRulingSpecification.ruling_for_artifact(merged_idx, issue_url=issue_url, kind=kind, target_repo=target_repo)})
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
	@staticmethod
	def read_review_input(root: Path, package_rel: str, *, parent_id: str | None=None, reviewer_id: str | None=None, repo: Path | None=None, full: bool=False) -> dict[str, Any]:
		# 2026-12-14 "Implement ReviewStorageRouter and route ReviewStore to owning storage_root": https://github.com/dmitry-ai/harness/issues/722
		store_root, sess_root, pkg_path, canon_rel, pkg_sha, pkg = ReviewStorageRouter.locate_package(root, package_rel, repo=repo, parent_id=parent_id)
		store_pp = project_paths(store_root, exact_root=True)
		# 2026-12-08 "Implement ReviewLedgerWriter and bounded Round 2 delta convergence": https://github.com/dmitry-ai/harness/issues/611
		# 2026-12-22 "Implement M-92 compact review input projection and ModuleBlobStore": https://github.com/dmitry-ai/harness/issues/815
		contract = {'canonical_rule_ids': sorted(ReviewValidator.CANONICAL_RULE_IDS), 'round2_out_of_scope_severity': 'minor'}
		return {'arch_review_input': 1, 'verified': True, 'project_root': store_pp.root.as_posix(), 'storage_root': store_pp.root.as_posix(), 'session_root': sess_root.as_posix(), 'package': canon_rel, 'package_abspath': pkg_path.as_posix(), 'package_sha256': pkg_sha, 'parent_id': parent_id or pkg.get('parent_id'), 'reviewer_id': reviewer_id, 'report_contract': contract, 'content': ReviewInputProjector.project(store_root, pkg, full=full)}
