# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Implement ReviewLedgerWriter and bounded Round 2 delta convergence": https://github.com/dmitry-ai/harness/issues/611
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
from Df.Harness.Arch.ConvergenceLedger import ConvergenceLedger
from Df.Harness.Arch.DeltaPinnedAudit import DeltaPinnedAudit
from Df.Harness.Arch.FindingScopeSpecification import FindingScopeSpecification
# 2026-12-27
# "Harden SpecScopeShrinkageSpecification against scope-exclusion bypasses using frozen blobs":
# https://github.com/dmitry-ai/harness/issues/1093
from Df.Harness.Arch.ModuleBlobStore import ModuleBlobStore
# 2026-12-31
# "Enforce MutationSurfaceAuditor atomicity_checks in arch-auditor":
# https://github.com/dmitry-ai/harness/issues/1483
from Df.Harness.Arch.MutationSurfaceAuditor import MutationSurfaceAuditor
from Df.Harness.Arch.RepoReceiptSpecification import RepoReceiptSpecification
from Df.Harness.Arch.ReviewIndexRepository import ReviewIndexRepository
from Df.Harness.Arch.ReviewPackageState import ReviewPackageState
# 2026-12-22 "Implement PivotSupersessionSpecification and ScopedBoundaryRulingSpecification with hash integration": https://github.com/dmitry-ai/harness/issues/822
from Df.Harness.Arch.ScopedBoundaryRulingSpecification import ScopedBoundaryRulingSpecification
from agent_tools.path_registry import project_paths
from agent_tools.storage import write_immutable_bytes
class ReviewLedgerWriter:
	__BLOCKING_SEVERITIES = frozenset({'critical', 'significant'})
	# @used-by :meth:`ReviewLedgerWriter.persist_review_index()`
	@staticmethod
	def __append_advisory_backlog(index: dict[str, Any], advisory: list[dict[str, Any]], pkg: Mapping[str, Any], rev_entry: Mapping[str, Any]) -> list[dict[str, Any]]:
		stored: list[dict[str, Any]] = []
		if advisory:
			bucket = index.setdefault('advisory_backlog', [])
			for item in advisory:
				rec = {**item, 'review_id': rev_entry['review_id'], 'package': rev_entry['package'], 'issue_url': pkg.get('issue_url'), 'subject_kind': pkg.get('subject_kind'), 'recorded_at': rev_entry['recorded_at']}
				bucket.append(rec)
				stored.append(rec)
		return stored
	# 2026-12-08 "Implement worktree single-pass audit, factual claim verifier, and ADR precedent store": https://github.com/dmitry-ai/harness/issues/613
	# 2026-12-22 "Implement PivotSupersessionSpecification and ScopedBoundaryRulingSpecification with hash integration": https://github.com/dmitry-ai/harness/issues/822
	# @used-by :meth:`ReviewLedgerWriter.__evaluate_round2_scope()`
	@staticmethod
	def __evaluate_precedent_verdict(index: Mapping[str, Any], pkg: Mapping[str, Any], verdict: Mapping[str, Any], orig_f: list[dict[str, Any]]) -> tuple[str, str, list[dict[str, Any]], list[dict[str, Any]]] | None:
		return ScopedBoundaryRulingSpecification.evaluate_verdict_override(index, pkg, verdict, orig_f)
	# 2026-12-22 "Implement PivotSupersessionSpecification and ScopedBoundaryRulingSpecification with hash integration": https://github.com/dmitry-ai/harness/issues/822
	# @used-by :meth:`ReviewLedgerWriter.persist_review_index()`
	# @used-by tests/201–220/207.py::T207::t7
	@staticmethod
	def __evaluate_round2_scope(index: Mapping[str, Any], pkg: Mapping[str, Any], verdict: Mapping[str, Any]) -> tuple[str, str, list[dict[str, Any]], list[dict[str, Any]]]:
		raw_res = str(verdict['result'])
		orig_f = [dict(f) for f in verdict.get('findings') or () if isinstance(f, Mapping)]
		prec_res = ReviewLedgerWriter.__evaluate_precedent_verdict(index, pkg, verdict, orig_f)
		if None is not prec_res and 'approved' == prec_res[0]:
			r = prec_res
		else:
			work_f, pre_adv = (prec_res[2], prec_res[3]) if None is not prec_res else (orig_f, [])
			key = ConvergenceLedger.artifact_key(pkg.get('issue_url'), str(pkg.get('subject_kind') or 'design'), target_repo=pkg.get('target_repo'))
			entry = (index.get('convergence_ledgers') or {}).get(key)
			round_idx = int(entry.get('total_rounds') or 0) + 1 if isinstance(entry, Mapping) else 1
			dv_ctx = pkg.get('delta_verify_context') if isinstance(pkg.get('delta_verify_context'), Mapping) else {}
			# 2026-12-08 "Harden unified design supersession and Round 2 convergence gates": https://github.com/dmitry-ai/harness/issues/616
			can_scope = 'needs_changes' == raw_res and 2 <= round_idx and isinstance(entry, Mapping) and (dv_ctx.get('audit_mode') in ('DELTA_VERIFY', 'DELTA_CHECKLIST') or entry.get('state') in (ConvergenceLedger.DELTA_VERIFY, ConvergenceLedger.CONVERGING))
			if can_scope:
				d_res, d_prov, d_kept, d_adv = ReviewLedgerWriter.__partition_delta_verdict(pkg, entry, verdict, work_f)
				r = (d_res, d_prov, d_kept, [*pre_adv, *d_adv])
			else:
				r = (raw_res, 'direct_verdict', work_f, pre_adv)
		# 2026-12-31
		# "Enforce MutationSurfaceAuditor atomicity_checks in arch-auditor":
		# https://github.com/dmitry-ai/harness/issues/1483
		return ReviewLedgerWriter.__guard_atomicity_promotion(pkg, verdict, r, orig_f)
	# 2026-12-31
	# "Enforce MutationSurfaceAuditor atomicity_checks in arch-auditor":
	# https://github.com/dmitry-ai/harness/issues/1483
	# @used-by :meth:`ReviewLedgerWriter.__evaluate_round2_scope()`
	@staticmethod
	def __guard_atomicity_promotion(pkg: Mapping[str, Any], verdict: Mapping[str, Any], cand: tuple[str, str, list[dict[str, Any]], list[dict[str, Any]]], orig_f: list[dict[str, Any]]) -> tuple[str, str, list[dict[str, Any]], list[dict[str, Any]]]:
		blocked = 'approved' == cand[0] and 'needs_changes' == str(verdict.get('result')) and bool(MutationSurfaceAuditor.validate_verdict({**dict(verdict), 'result': 'approved'}, pkg))
		return ('needs_changes', 'direct_verdict', orig_f, []) if blocked else cand
	# @used-by :meth:`ReviewLedgerWriter.persist_review_index()`
	@staticmethod
	def __is_duplicate_review(index: Mapping[str, Any], rev_entry: Mapping[str, Any]) -> bool:
		return any((isinstance(r, Mapping) and r.get('review_id') == rev_entry['review_id'] and r.get('package_sha256') == rev_entry['package_sha256'] for r in index.get('reviews') or ()))
	# @used-by :meth:`ReviewLedgerWriter.__evaluate_round2_scope()`
	@staticmethod
	def __partition_delta_verdict(pkg: Mapping[str, Any], entry: Mapping[str, Any], verdict: Mapping[str, Any], orig_f: list[dict[str, Any]]) -> tuple[str, str, list[dict[str, Any]], list[dict[str, Any]]]:
		cur_txt = str(pkg.get('spec_text') or pkg.get('response_text') or '')
		spec_diff = DeltaPinnedAudit.build_spec_diff(str(entry.get('last_spec_text') or ''), cur_txt)
		changed = DeltaPinnedAudit.compute_round2_changed_targets(pkg, entry, spec_diff)
		neighbors = (pkg.get('impact_manifest') or {}).get('target_neighbors') or {}
		prior_sigs = set(entry.get('cycle_open_sigs') or ()) | set(entry.get('last_signatures') or ())
		coparts = DeltaPinnedAudit.design_coparticipants(pkg, changed)
		# 2026-12-08 "Harden unified design supersession and Round 2 convergence gates": https://github.com/dmitry-ai/harness/issues/616
		kept, adv = DeltaPinnedAudit.partition_round2_scope(orig_f, changed_targets=changed, target_neighbors=neighbors, round1_sigs=prior_sigs, all_targets=DeltaPinnedAudit.package_targets(pkg), design_coparticipants=coparts, clean_module_hashes=entry.get('clean_module_hashes') or {}, current_module_hashes=pkg.get('module_hashes') or {})
		has_block = any(('open' == f.get('status') and f.get('severity') in ReviewLedgerWriter.__BLOCKING_SEVERITIES for f in kept))
		verdict_grounded = DeltaPinnedAudit.evaluate_delta_verify({**dict(verdict), 'findings': []}, str(pkg.get('subject_sha256') or ''))['eligible']
		if not (adv and verdict_grounded):
			r = ('needs_changes', 'direct_verdict', orig_f, [])
		elif has_block:
			r = ('needs_changes', 'direct_verdict', kept, adv)
		else:
			r = ('approved', 'delta_scoped_convergence', kept, adv)
		return r
	# @used-by :meth:`ReviewLedgerWriter.persist_review_index()`
	@staticmethod
	def __record_review_entry(index: dict[str, Any], rev_entry: dict[str, Any], *, effective_result: str, raw_result: str) -> int | None:
		ReviewPackageState.mark_recorded(index, rev_entry['package_sha256'], result=effective_result, raw_result=raw_result, review_id=rev_entry['review_id'], recorded_at=rev_entry['recorded_at'])
		dur_ms = ReviewPackageState.audit_duration_ms(index, rev_entry['package_sha256'])
		rev_entry['audit_duration_ms'] = dur_ms
		index.setdefault('reviews', []).append(rev_entry)
		return dur_ms
	# @used-by :meth:`ReviewLedgerWriter.persist_review_index()`
	@staticmethod
	def __update_approved_state(root: Path, index: dict[str, Any], pkg: Mapping[str, Any], verdict: Mapping[str, Any], rev_entry: Mapping[str, Any]) -> list[str]:
		rev_id, recorded_at = (rev_entry['review_id'], rev_entry['recorded_at'])
		owner = rev_entry.get('parent_id') or pkg.get('parent_id')
		patterns = [c['pattern'] for c in verdict.get('pattern_checks') or () if isinstance(c, Mapping) and c.get('pattern')]
		subj_sha, target_repo = (pkg['subject_sha256'], pkg.get('target_repo'))
		unit_extra: dict[str, Any] = {'arch_unit_hashes': list(pkg['arch_unit_hashes'])} if 'response' == pkg['subject_kind'] and isinstance(pkg.get('arch_unit_hashes'), list) else {}
		if True is pkg.get('unified_design'):
			unit_extra['unified_design'] = True
		index['approved_subjects'][subj_sha] = {'kind': pkg['subject_kind'], 'review_id': rev_id, 'parent_id': owner, 'package': verdict['package'], 'response_sha256': pkg.get('response_sha256'), 'issue_url': pkg.get('issue_url'), 'target_repo': target_repo, 'patterns': patterns, 'recorded_at': recorded_at, **unit_extra}
		scope = ReviewLedgerWriter.module_scope(root, target_repo, pkg.get('issue_url'))
		cached: list[str] = []
		covered_rels: set[str] = set()
		for rel, digest in (pkg.get('module_hashes') or {}).items():
			mod_key = f'{scope}::{rel}' if scope else rel
			index['approved_modules'][mod_key] = {'sha256': digest, 'review_id': rev_id, 'parent_id': owner, 'package': verdict['package'], 'issue_url': pkg.get('issue_url'), 'target_repo': target_repo, 'patterns': patterns, 'recorded_at': recorded_at}
			cached.append(mod_key)
			covered_rels.add(rel)
		# 2026-12-08 "Harden unified design supersession and Round 2 convergence gates": https://github.com/dmitry-ai/harness/issues/616
		# 2026-12-17 "Supersede resolved findings on approved verdicts and auto-collect code_diff files in arch-prepare": https://github.com/dmitry-ai/harness/issues/771
		resolved_f = [f for f in verdict.get('findings') or () if isinstance(f, Mapping) and 'resolved' == f.get('status')]
		index['open_findings'] = [f for f in index.get('open_findings') or () if not FindingScopeSpecification.is_superseded_by_approval(f, pkg, owner, covered_rels, {}, roots=(root,), resolved_findings=resolved_f)]
		return sorted(cached)
	# 2026-12-22 "Implement PivotSupersessionSpecification and ScopedBoundaryRulingSpecification with hash integration": https://github.com/dmitry-ai/harness/issues/822
	# @used-by :meth:`ReviewLedgerWriter.persist_review_index()`
	@staticmethod
	def __update_rejected_state(index: dict[str, Any], pkg: Mapping[str, Any], findings: Sequence[Mapping[str, Any]], rev_entry: Mapping[str, Any], verdict: Mapping[str, Any]) -> None:
		subj_sha = pkg['subject_sha256']
		owner = rev_entry.get('parent_id') or pkg.get('parent_id')
		covered_rels = set((pkg.get('module_hashes') or {}).keys())
		kept = [f for f in index.get('open_findings') or () if not FindingScopeSpecification.is_superseded_by_rejection(f, pkg, owner, {}, covered_rels=covered_rels)]
		waive_ok = ScopedBoundaryRulingSpecification.verdict_allows_waiver(verdict)
		for item in findings or ():
			if isinstance(item, Mapping) and 'open' == item.get('status'):
				scoped = {**dict(item), 'review_id': rev_entry['review_id'], 'parent_id': owner, 'reviewer_id': rev_entry['reviewer_id'], 'subject_sha256': subj_sha, 'subject_kind': pkg['subject_kind'], 'issue_url': pkg.get('issue_url'), 'target_repo': pkg.get('target_repo'), 'recorded_at': rev_entry['recorded_at']}
				if not (waive_ok and ScopedBoundaryRulingSpecification.is_waived(index, scoped)):
					kept.append(scoped if waive_ok else {**scoped, 'ruling_waiver_blocked': True})
		index['open_findings'] = kept
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.mark_packages_dispatched()`
	@staticmethod
	def apply_dispatches(index: dict[str, Any], package_refs: Sequence[str], parent_id: str | None=None) -> tuple[dict[str, Any], bool]:
		chk = ConvergenceLedger.check_dispatch_allowed(index, list(package_refs), parent_id=parent_id)
		if not chk['allowed']:
			r = ({'allowed': False, 'reason': chk['reason'], 'state': chk['state'], 'package_sha256': None, 'matched_count': 0}, False)
		else:
			seen: set[str] = set()
			matched: list[tuple[str, dict[str, Any]]] = []
			mutated = False
			for ref in package_refs:
				found = ReviewPackageState.find_package(index, ref)
				if None is not found and found[0] not in seen:
					seen.add(found[0])
					matched.append(found)
					if None is not ReviewPackageState.mark_dispatched(index, found[0]):
						mutated = True
			first = matched[0] if matched else None
			r = ({'allowed': True, 'package_sha256': first[0] if None is not first else None, 'state': first[1].get('state') if None is not first else None, 'matched_count': len(matched)}, mutated)
		return r
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__is_cached()`
	# @used-by :meth:`ReviewLedgerWriter.__update_approved_state()`
	@staticmethod
	def module_scope(root: Path, target_repo: str | None, issue_url: str | None) -> str | None:
		r: str | None = None
		if None is not target_repo:
			try:
				is_local = Path(target_repo).resolve().is_relative_to(Path(root).resolve())
			except (OSError, ValueError):
				is_local = False
			if not is_local:
				r = RepoReceiptSpecification.issue_slug(issue_url) or str(target_repo).casefold()
		return r
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.record_review()`
	# @used-by tests/61–80/70.py::T70::t15
	@staticmethod
	def persist_review_index(root: Path, pkg: Mapping[str, Any], verdict: Mapping[str, Any], rev_entry: dict[str, Any]) -> dict[str, Any]:
		# @used-by :meth:`ReviewLedgerWriter.persist_review_index()`
		def _apply(index: dict[str, Any]) -> tuple[dict[str, Any], bool]:
			key = ConvergenceLedger.artifact_key(pkg.get('issue_url'), str(pkg.get('subject_kind') or 'design'), target_repo=pkg.get('target_repo'))
			if ReviewLedgerWriter.__is_duplicate_review(index, rev_entry):
				existing = dict((index.get('convergence_ledgers') or {}).get(key) or {})
				dur = ReviewPackageState.audit_duration_ms(index, rev_entry['package_sha256'])
				res: tuple[dict[str, Any], bool] = ({'cached_modules': [], 'open_findings': list(index.get('open_findings') or ()), 'convergence': existing, 'result': rev_entry['result'], 'raw_result': verdict['result'], 'approval_provenance': 'duplicate_replay', 'advisory_backlog': [], 'audit_duration_ms': dur}, False)
			else:
				eff_res, prov, kept_f, adv = ReviewLedgerWriter.__evaluate_round2_scope(index, pkg, verdict)
				rev_entry.update({'result': eff_res, 'raw_result': verdict['result'], 'approval_provenance': prov})
				dur = ReviewLedgerWriter.__record_review_entry(index, rev_entry, effective_result=eff_res, raw_result=verdict['result'])
				owners = RepoReceiptSpecification.review_owners(index)
				index['open_findings'] = [{**f, 'parent_id': FindingScopeSpecification.finding_owner(f, owners) or None} for f in index.get('open_findings') or () if isinstance(f, dict)]
				stored_adv = ReviewLedgerWriter.__append_advisory_backlog(index, adv, pkg, rev_entry)
				cached = ReviewLedgerWriter.__update_approved_state(root, index, pkg, verdict, rev_entry) if 'approved' == eff_res else []
				if 'approved' != eff_res:
					ReviewLedgerWriter.__update_rejected_state(index, pkg, kept_f, rev_entry, verdict)
				# 2026-12-27
				# "Harden SpecScopeShrinkageSpecification against scope-exclusion bypasses using frozen blobs":
				# https://github.com/dmitry-ai/harness/issues/1093
				conv = ConvergenceLedger.record_verdict(index, ModuleBlobStore.attach_storage_root(root, pkg), verdict, review_id=rev_entry['review_id'], package_sha256=rev_entry['package_sha256'], parent_id=str(rev_entry.get('parent_id') or pkg.get('parent_id') or ''), now_iso=rev_entry['recorded_at'], effective_result=eff_res, findings_override=kept_f)
				res = ({'cached_modules': cached, 'open_findings': list(index.get('open_findings') or ()), 'convergence': conv, 'result': eff_res, 'raw_result': verdict['result'], 'approval_provenance': prov, 'advisory_backlog': stored_adv, 'audit_duration_ms': dur}, True)
			return res
		return ReviewIndexRepository.locked_update(root, _apply)
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.prepare_package()`
	@staticmethod
	def register_package_index(root: Path, raw: bytes, pkg_sha: str, payload: dict[str, Any], cached: bool, *, unblock: str | None=None) -> tuple[str, str]:
		# @used-by :meth:`ReviewLedgerWriter.register_package_index()`
		def _apply(index: dict[str, Any]) -> tuple[tuple[str, str], bool]:
			pp = project_paths(root, exact_root=True)
			target = write_immutable_bytes(ReviewIndexRepository.arch_dir(root) / 'packages' / f"{payload['subject_kind']}-{payload['subject_sha256'][:16]}-{pkg_sha[:16]}.json", raw, diff_error='Immutable architecture review package differs')
			pkg_rel = target.relative_to(pp.root).as_posix() if target.is_relative_to(pp.root) else target.as_posix()
			state = ReviewPackageState.register_package(index, pkg_rel, pkg_sha, payload, cached_approval=cached)
			ConvergenceLedger.consume_rotation_on_prepare(index, issue_url=payload.get('issue_url'), kind=payload['subject_kind'], parent_id=payload.get('parent_id'), target_repo=payload.get('target_repo'), unblock=unblock)
			return ((pkg_rel, state), True)
		return ReviewIndexRepository.locked_update(root, _apply)
