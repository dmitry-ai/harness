# 2026-12-22 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-22 "Implement PivotSupersessionSpecification and ScopedBoundaryRulingSpecification with hash integration": https://github.com/dmitry-ai/harness/issues/822
from __future__ import annotations
from collections.abc import Mapping, Sequence
from datetime import datetime, timezone
from typing import Any
import hashlib
import json
import re
from Df.Harness.Arch.AdrPrecedentStore import AdrPrecedentStore
from Df.Harness.Arch.FindingScopeSpecification import FindingScopeSpecification
class ScopedBoundaryRulingSpecification:
	MAX_RULINGS_PER_ARTIFACT = 1
	NEVER_WAIVABLE_CLASSES = frozenset({'data_flow_defect', 'invariant_violation', 'security_bypass', 'test_ratchet_violation'})
	NEVER_WAIVABLE_PREFIXES = ('code-1:', 'code-2:', 'code-3:', 'code-4:', 'exec-2:', 'link-')
	NEVER_WAIVABLE_RULE_IDS = frozenset({'arch-2:contract_mismatch', 'arch-2:data_flow_defect', 'arch-2:external_spec_conformance', 'arch-2:invariant_violation', 'arch-2:isolation_breach', 'arch-2:liveness_no_self_lock', 'arch-2:producer_consumer_roundtrip', 'arch-2:runtime_budget', 'arch-2:source_of_truth_boundary', 'code-4:budget_exceeded', 'code-4:file_sloc', 'code-4:func_sloc', 'code-4:mccabe'})
	__BLOCKING_SEVERITIES = frozenset({'critical', 'significant'})
	__REQUIRED_LISTS = ('allowed_violation_classes', 'excluded_vector_tags', 'in_scope_guarantees', 'target_scope')
	__REQUIRED_STRINGS = ('artifact_key', 'pivot_id', 'ruling_id')
	__WORD_RE = re.compile(r'[a-z0-9]+')
	# @used-by :meth:`ScopedBoundaryRulingSpecification.__scope_matches()`
	# @used-by :meth:`ScopedBoundaryRulingSpecification.filter_unwaived_finding_ids()`
	# @used-by :meth:`ScopedBoundaryRulingSpecification.is_covered_by_ruling()`
	@staticmethod
	def __finding_artifact_key(finding: Mapping[str, Any]) -> str:
		from Df.Harness.Arch.ConvergenceLedger import ConvergenceLedger
		return ConvergenceLedger.artifact_key(finding.get('issue_url'), str(finding.get('subject_kind') or 'design'), target_repo=finding.get('target_repo'))
	# @used-by :meth:`ScopedBoundaryRulingSpecification.__partition_by_ruling()`
	# @used-by :meth:`ScopedBoundaryRulingSpecification.filter_unwaived_finding_ids()`
	# @used-by :meth:`ScopedBoundaryRulingSpecification.is_covered_by_ruling()`
	@staticmethod
	def __finding_matches_ruling(finding: Mapping[str, Any], ruling: Mapping[str, Any], *, require_exact_scope: bool=True) -> bool:
		rule_id = str(finding.get('rule_id') or '').strip().casefold()
		vcls = str(finding.get('violation_class') or '').strip().casefold()
		if True is finding.get('ruling_waiver_blocked') or ScopedBoundaryRulingSpecification.__is_never_waivable(rule_id) or ScopedBoundaryRulingSpecification.__is_never_waivable(vcls):
			r = False
		else:
			allowed = {str(x).strip().casefold() for x in (ruling.get('allowed_violation_classes') or ()) if str(x or '').strip()}
			class_ok = bool(allowed) and ((bool(rule_id) and rule_id in allowed) or (bool(vcls) and vcls in allowed))
			scopes = [str(s).strip() for s in (ruling.get('target_scope') or ()) if str(s or '').strip()]
			tgt_ok = bool(scopes) and any((FindingScopeSpecification.target_matches(finding.get('target'), sc) for sc in scopes))
			iss_ok = ScopedBoundaryRulingSpecification.__scope_matches(finding, ruling, require_exact_scope=require_exact_scope)
			r = class_ok and tgt_ok and iss_ok and ScopedBoundaryRulingSpecification.__matches_vector_tags(finding, ruling)
		return r
	# @used-by :meth:`ScopedBoundaryRulingSpecification.__finding_matches_ruling()`
	# @used-by :meth:`ScopedBoundaryRulingSpecification.__validate_list_fields()`
	@staticmethod
	def __is_never_waivable(token: str) -> bool:
		tok = str(token or '').strip().casefold()
		return bool(tok) and (tok in ScopedBoundaryRulingSpecification.NEVER_WAIVABLE_RULE_IDS or tok in ScopedBoundaryRulingSpecification.NEVER_WAIVABLE_CLASSES or tok.startswith(ScopedBoundaryRulingSpecification.NEVER_WAIVABLE_PREFIXES) or 'data_flow' in tok or 'invariant' in tok)
	# @used-by :meth:`ScopedBoundaryRulingSpecification.__finding_matches_ruling()`
	@staticmethod
	def __matches_vector_tags(finding: Mapping[str, Any], ruling: Mapping[str, Any]) -> bool:
		tags = [str(t).strip().casefold() for t in (ruling.get('excluded_vector_tags') or ()) if str(t or '').strip()]
		hay = ' '.join((str(finding.get(k) or '') for k in ('description', 'symbol', 'vector_tag'))).casefold()
		hay_toks = set(ScopedBoundaryRulingSpecification.__WORD_RE.findall(hay))
		return bool(tags) and any((tag in hay or (bool(parts := ScopedBoundaryRulingSpecification.__WORD_RE.findall(tag)) and all((p in hay_toks for p in parts))) for tag in tags))
	# @used-by :meth:`ScopedBoundaryRulingSpecification.record_ruling()`
	@staticmethod
	def __normalize_ruling(ruling: Mapping[str, Any]) -> dict[str, Any]:
		return {'ruling_id': str(ruling['ruling_id']).strip(), 'artifact_key': str(ruling['artifact_key']).strip(), 'issue_url': str(ruling.get('issue_url') or '').strip() or None, 'pivot_id': str(ruling['pivot_id']).strip(), 'target_scope': sorted({str(x).strip() for x in ruling['target_scope'] if str(x or '').strip()}), 'in_scope_guarantees': [str(x).strip() for x in ruling['in_scope_guarantees'] if str(x or '').strip()], 'excluded_vector_tags': sorted({str(x).strip() for x in ruling['excluded_vector_tags'] if str(x or '').strip()}), 'allowed_violation_classes': sorted({str(x).strip().casefold() for x in ruling['allowed_violation_classes'] if str(x or '').strip()}), 'recorded_at': str(ruling.get('recorded_at') or datetime.now(timezone.utc).isoformat())}
	# @used-by :meth:`ScopedBoundaryRulingSpecification.evaluate_verdict_override()`
	@staticmethod
	def __partition_by_ruling(findings: Sequence[dict[str, Any]], ruling: Mapping[str, Any] | None, pkg: Mapping[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
		kept: list[dict[str, Any]] = []
		downgraded: list[dict[str, Any]] = []
		for item in findings:
			scoped = {**item, 'issue_url': item.get('issue_url', pkg.get('issue_url')), 'subject_kind': item.get('subject_kind', pkg.get('subject_kind')), 'target_repo': item.get('target_repo', pkg.get('target_repo'))}
			if isinstance(ruling, Mapping) and 'open' == item.get('status') and ScopedBoundaryRulingSpecification.__finding_matches_ruling(scoped, ruling):
				downgraded.append({**item, 'downgraded_by_ruling_id': ruling.get('ruling_id')})
			else:
				kept.append(item)
		return (kept, downgraded)
	# @used-by :meth:`ScopedBoundaryRulingSpecification.__finding_matches_ruling()`
	@staticmethod
	def __scope_matches(finding: Mapping[str, Any], ruling: Mapping[str, Any], *, require_exact_scope: bool) -> bool:
		r_iss = str(ruling.get('issue_url') or '').strip().lower()
		f_iss = str(finding.get('issue_url') or '').strip().lower()
		r_key = str(ruling.get('artifact_key') or '').strip().casefold()
		if not require_exact_scope:
			r = (not r_iss) or (not f_iss) or r_iss == f_iss
		else:
			f_key = ScopedBoundaryRulingSpecification.__finding_artifact_key(finding).casefold()
			r = f_iss == r_iss and ((not r_key) or f_key == r_key)
		return r
	# @used-by :meth:`ScopedBoundaryRulingSpecification.evaluate_verdict_override()`
	@staticmethod
	def __select_override(kept: list[dict[str, Any]], downgraded: list[dict[str, Any]], adr_hit: bool) -> tuple[str, str, list[dict[str, Any]], list[dict[str, Any]]] | None:
		has_block = any(('open' == f.get('status') and f.get('severity') in ScopedBoundaryRulingSpecification.__BLOCKING_SEVERITIES for f in kept))
		if (not has_block) and downgraded:
			r: tuple[str, str, list[dict[str, Any]], list[dict[str, Any]]] | None = ('approved', 'scoped_boundary_ruling', kept, downgraded)
		elif (not has_block) and adr_hit:
			r = ('approved', 'accepted_adr_precedent', kept, [])
		elif downgraded:
			r = ('needs_changes', 'direct_verdict', kept, downgraded)
		else:
			r = None
		return r
	# @used-by :meth:`ScopedBoundaryRulingSpecification.validate_ruling()`
	@staticmethod
	def __validate_list_fields(ruling: Mapping[str, Any]) -> list[str]:
		errs = [f'Missing non-empty ruling list: {k}' for k in ScopedBoundaryRulingSpecification.__REQUIRED_LISTS if not isinstance(ruling.get(k), Sequence) or isinstance(ruling.get(k), (str, bytes)) or (not [x for x in ruling.get(k) or () if str(x or '').strip()])]
		errs.extend((f'Cannot waive invariant or data-flow/CODE-4 class: {tok}' for tok in ruling.get('allowed_violation_classes') or () if ScopedBoundaryRulingSpecification.__is_never_waivable(str(tok))))
		return errs
	# @used-by :meth:`Df.Harness.Arch.ReviewLedgerWriter.ReviewLedgerWriter.__evaluate_precedent_verdict()`
	@staticmethod
	def evaluate_verdict_override(index: Mapping[str, Any], pkg: Mapping[str, Any], verdict: Mapping[str, Any], orig_f: list[dict[str, Any]]) -> tuple[str, str, list[dict[str, Any]], list[dict[str, Any]]] | None:
		r: tuple[str, str, list[dict[str, Any]], list[dict[str, Any]]] | None = None
		inv_bad = any((isinstance(c, Mapping) and 'violated' == c.get('status') for c in verdict.get('invariant_checks') or ()))
		if 'needs_changes' == str(verdict['result']) and (not inv_bad):
			after_adr = AdrPrecedentStore.filter_uncovered_findings(index, orig_f) if index.get('accepted_adr_precedents') else list(orig_f)
			ruling = pkg.get('scoped_boundary_ruling') if isinstance(pkg.get('scoped_boundary_ruling'), Mapping) else ScopedBoundaryRulingSpecification.ruling_for_artifact(index, issue_url=pkg.get('issue_url'), kind=str(pkg.get('subject_kind') or 'design'), target_repo=pkg.get('target_repo'))
			kept, downgraded = ScopedBoundaryRulingSpecification.__partition_by_ruling(after_adr, ruling, pkg) if ScopedBoundaryRulingSpecification.verdict_allows_waiver(verdict) else (after_adr, [])
			r = ScopedBoundaryRulingSpecification.__select_override(kept, downgraded, len(after_adr) < len(orig_f))
		return r
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__remediation_errors()`
	# @used-by :meth:`test_arch_pivot_supersession_and_boundary_ruling.ArchPivotSupersessionAndBoundaryRulingTests.test_06_r1_r2_delta_composition_pivot_scope_and_remediation()`
	@staticmethod
	def filter_unwaived_finding_ids(index: Mapping[str, Any] | None, finding_ids: Sequence[str], *, issue_url: str | None, kind: str, target_repo: str | None=None) -> list[str]:
		ruling = ScopedBoundaryRulingSpecification.ruling_for_artifact(index, issue_url=issue_url, kind=kind, target_repo=target_repo)
		if (not finding_ids) or None is ruling:
			r = list(finding_ids)
		else:
			from Df.Harness.Arch.ConvergenceLedger import ConvergenceLedger
			key = ConvergenceLedger.artifact_key(issue_url, kind, target_repo=target_repo).casefold()
			unwaived = {str(f.get('id') or '').strip() for f in (index or {}).get('open_findings') or () if isinstance(f, Mapping) and 'open' == f.get('status') and ScopedBoundaryRulingSpecification.__finding_artifact_key(f).casefold() == key and (not ScopedBoundaryRulingSpecification.__finding_matches_ruling(f, ruling))}
			r = [fid for fid in finding_ids if fid in unwaived]
		return r
	# @used-by :meth:`ScopedBoundaryRulingSpecification.is_waived()`
	# @used-by :meth:`test_arch_clean_slate_cegar_pivot.ArchCleanSlateCegarPivotReplayTests.test_01_replay_778_r1_to_r15_divergence_rollback_supersession_and_boundary_ruling()`
	# @used-by :meth:`test_arch_pivot_supersession_and_boundary_ruling.ArchPivotSupersessionAndBoundaryRulingTests.test_04_ruling_downgrades_out_of_scope_vectors_on_r1_and_r2_but_never_waives_data_flow_or_violated_invariant()`
	# @used-by :meth:`test_arch_pivot_supersession_and_boundary_ruling.ArchPivotSupersessionAndBoundaryRulingTests.test_05_r1_isolation_pattern_gate_and_violated_persistence()`
	@staticmethod
	def is_covered_by_ruling(index: Mapping[str, Any] | None, finding: Mapping[str, Any], *, ruling: Mapping[str, Any] | None=None) -> bool:
		if isinstance(ruling, Mapping):
			r = ScopedBoundaryRulingSpecification.__finding_matches_ruling(finding, ruling, require_exact_scope=False)
		else:
			rulings = (index or {}).get('scoped_boundary_rulings')
			cand = rulings.get(ScopedBoundaryRulingSpecification.__finding_artifact_key(finding)) if isinstance(rulings, Mapping) and rulings else None
			r = isinstance(cand, Mapping) and ScopedBoundaryRulingSpecification.__finding_matches_ruling(finding, cand, require_exact_scope=True)
		return r
	# @used-by :meth:`Df.Harness.Arch.ConvergenceLedger.ConvergenceLedger.open_blocking_finding_ids()`
	# @used-by :meth:`Df.Harness.Arch.DesignProxyEvaluator.DesignProxyEvaluator.__has_blocking_issue_finding()`
	# @used-by :meth:`Df.Harness.Arch.Enforcement.Enforcement.blocking_findings()`
	# @used-by :meth:`Df.Harness.Arch.ReviewLedgerWriter.ReviewLedgerWriter.__update_rejected_state()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.inspect_status()`
	@staticmethod
	def is_waived(index: Mapping[str, Any] | None, finding: Mapping[str, Any]) -> bool:
		return AdrPrecedentStore.is_covered_by_precedent(index, finding) or ScopedBoundaryRulingSpecification.is_covered_by_ruling(index, finding)
	# @used-by :meth:`Df.Harness.Arch.StrategicPivotStore.StrategicPivotStore.__apply_pivot_commit()`
	# @used-by :meth:`test_arch_clean_slate_cegar_pivot.ArchCleanSlateCegarPivotReplayTests.test_05_negative_security_matrix_envelope_spoof_builder_and_invariant_waiver_blocks()`
	# @used-by :meth:`test_arch_pivot_divergence_and_builder_gate.ArchPivotDivergenceAndBuilderGateTests.test_02_convergence_ledger_captures_merge_base_transitions_on_linked_worktree_and_honors_ruling()`
	# @used-by :meth:`test_arch_pivot_supersession_and_boundary_ruling.ArchPivotSupersessionAndBoundaryRulingTests.test_02_scoped_boundary_ruling_validation_cap_and_never_waivable_invariants()`
	# @used-by :meth:`test_arch_pivot_supersession_and_boundary_ruling.ArchPivotSupersessionAndBoundaryRulingTests.test_03_scoped_boundary_ruling_changes_subject_digest_and_artifact_hash_without_code_edit()`
	# @used-by :meth:`test_arch_pivot_supersession_and_boundary_ruling.ArchPivotSupersessionAndBoundaryRulingTests.test_04_ruling_downgrades_out_of_scope_vectors_on_r1_and_r2_but_never_waives_data_flow_or_violated_invariant()`
	# @used-by :meth:`test_arch_pivot_supersession_and_boundary_ruling.ArchPivotSupersessionAndBoundaryRulingTests.test_05_r1_isolation_pattern_gate_and_violated_persistence()`
	# @used-by :meth:`test_arch_pivot_supersession_and_boundary_ruling.ArchPivotSupersessionAndBoundaryRulingTests.test_06_r1_r2_delta_composition_pivot_scope_and_remediation()`
	@staticmethod
	def record_ruling(index: dict[str, Any], ruling: Mapping[str, Any]) -> dict[str, Any]:
		errs = ScopedBoundaryRulingSpecification.validate_ruling(ruling)
		if errs:
			raise ValueError('Invalid scoped boundary ruling: ' + '; '.join(errs))
		norm = ScopedBoundaryRulingSpecification.__normalize_ruling(ruling)
		bucket = index.setdefault('scoped_boundary_rulings', {})
		akey = norm['artifact_key']
		if akey in bucket:
			raise ValueError(f'Scoped boundary ruling already exists for {akey} (at most {ScopedBoundaryRulingSpecification.MAX_RULINGS_PER_ARTIFACT} per artifact_key)')
		bucket[akey] = norm
		return norm
	# @used-by :meth:`Df.Harness.Arch.ConvergenceMetricsEvaluator.ConvergenceMetricsEvaluator.artifact_hash()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__subject_digest()`
	@staticmethod
	def ruling_digest(ruling: Mapping[str, Any] | None) -> str | None:
		if not isinstance(ruling, Mapping) or (not ruling):
			r: str | None = None
		else:
			basis = {'ruling_id': str(ruling.get('ruling_id') or '').strip(), 'artifact_key': str(ruling.get('artifact_key') or '').strip(), 'pivot_id': str(ruling.get('pivot_id') or '').strip(), 'target_scope': sorted({str(x).strip() for x in (ruling.get('target_scope') or ()) if str(x or '').strip()}), 'in_scope_guarantees': [str(x).strip() for x in (ruling.get('in_scope_guarantees') or ()) if str(x or '').strip()], 'excluded_vector_tags': sorted({str(x).strip() for x in (ruling.get('excluded_vector_tags') or ()) if str(x or '').strip()}), 'allowed_violation_classes': sorted({str(x).strip().casefold() for x in (ruling.get('allowed_violation_classes') or ()) if str(x or '').strip()})}
			r = hashlib.sha256(json.dumps(basis, sort_keys=True, ensure_ascii=False).encode('utf-8')).hexdigest()
		return r
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.prepare_package()`
	# @used-by :meth:`ScopedBoundaryRulingSpecification.evaluate_verdict_override()`
	# @used-by :meth:`ScopedBoundaryRulingSpecification.filter_unwaived_finding_ids()`
	@staticmethod
	def ruling_for_artifact(index: Mapping[str, Any] | None, *, issue_url: str | None, kind: str, target_repo: str | None=None) -> dict[str, Any] | None:
		rulings = (index or {}).get('scoped_boundary_rulings')
		if not isinstance(rulings, Mapping) or (not rulings):
			r: dict[str, Any] | None = None
		else:
			from Df.Harness.Arch.ConvergenceLedger import ConvergenceLedger
			key = ConvergenceLedger.artifact_key(issue_url, kind, target_repo=target_repo)
			cand = rulings.get(key)
			r = dict(cand) if isinstance(cand, Mapping) else None
		return r
	# @used-by :meth:`Df.Harness.Arch.StrategicPivotValidator.StrategicPivotValidator.__check_ruling()`
	# @used-by :meth:`ScopedBoundaryRulingSpecification.record_ruling()`
	# @used-by :meth:`test_arch_clean_slate_cegar_pivot.ArchCleanSlateCegarPivotReplayTests.test_05_negative_security_matrix_envelope_spoof_builder_and_invariant_waiver_blocks()`
	# @used-by :meth:`test_arch_pivot_supersession_and_boundary_ruling.ArchPivotSupersessionAndBoundaryRulingTests.test_02_scoped_boundary_ruling_validation_cap_and_never_waivable_invariants()`
	@staticmethod
	def validate_ruling(ruling: Mapping[str, Any]) -> list[str]:
		if not isinstance(ruling, Mapping):
			errs = ['Scoped boundary ruling must be a JSON object']
		else:
			errs = [f'Missing required ruling field: {k}' for k in ScopedBoundaryRulingSpecification.__REQUIRED_STRINGS if not str(ruling.get(k) or '').strip()]
			errs.extend(ScopedBoundaryRulingSpecification.__validate_list_fields(ruling))
		return errs
	# @used-by :meth:`Df.Harness.Arch.ReviewLedgerWriter.ReviewLedgerWriter.__update_rejected_state()`
	# @used-by :meth:`ScopedBoundaryRulingSpecification.evaluate_verdict_override()`
	@staticmethod
	def verdict_allows_waiver(verdict: Mapping[str, Any]) -> bool:
		inv_bad = any((isinstance(c, Mapping) and 'violated' == c.get('status') for c in verdict.get('invariant_checks') or ()))
		pats = verdict.get('pattern_checks') or ()
		pat_ok = all((isinstance(c, Mapping) and 'grounded' == c.get('outcome') and True is c.get('participants_verified') and 'high' != c.get('overengineering_risk') for c in pats))
		return (not inv_bad) and pat_ok
