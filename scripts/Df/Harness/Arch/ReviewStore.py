# 2026-11-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import hashlib
import json
# 2026-12-02 "Implement ResponseUnitDigestSpecification for granular response receipt caching": https://github.com/dmitry-ai/harness/issues/514
# 2026-12-07 "Add artifact-scoped epistemic convergence ledger and non-locking remediation gate": https://github.com/dmitry-ai/harness/issues/573
from Df.Harness.Arch.ConvergenceLedger import ConvergenceLedger
from Df.Harness.Arch.Enforcement import Enforcement
from Df.Harness.Arch.FindingScopeSpecification import FindingScopeSpecification
# 2026-12-07 "Add Tier-0 static preflight and transitive impact manifest to arch-prepare": https://github.com/dmitry-ai/harness/issues/571
from Df.Harness.Arch.PrePrepareStaticGate import PrePrepareStaticGate
# 2026-12-07 "Remove ARCH-THRASH-GATE and ThrashCircuitState circuit breaker": https://github.com/dmitry-ai/harness/issues/569
from Df.Harness.Arch.RepoReceiptSpecification import RepoReceiptSpecification
from Df.Harness.Arch.ResponseUnitDigestSpecification import ResponseUnitDigestSpecification
# 2026-12-05 "Detect fenced JSON verdicts and unblock deadlocked dispatched packages": https://github.com/dmitry-ai/harness/issues/542
from Df.Harness.Arch.ReviewIndexRepository import ReviewIndexRepository
# 2026-12-02 "Add ReviewPackageState lifecycle tracking in ReviewStore": https://github.com/dmitry-ai/harness/issues/519
from Df.Harness.Arch.ReviewPackageState import ReviewPackageState
from Df.Harness.Arch.ReviewValidator import ReviewValidator
from Df.Harness.Arch.SpecValidator import SpecValidator
# 2026-12-07 "Remove ARCH-THRASH-GATE and ThrashCircuitState circuit breaker": https://github.com/dmitry-ai/harness/issues/569
from Df.Harness.Arch.TriggerClassifier import TriggerClassifier
# 2026-12-05 "Detect fenced JSON verdicts and unblock deadlocked dispatched packages": https://github.com/dmitry-ai/harness/issues/542
from Df.Harness.Arch.VerdictDecoder import VerdictDecoder
# 2026-12-05 "Allow child subagent parent binding in Antigravity ReviewProver": https://github.com/dmitry-ai/harness/issues/549
from Df.Harness.Platform.Antigravity.ParentBindingSpecification import ParentBindingSpecification
from Df.Harness.lib.path_template import dfh_is_linked
from agent_tools.path_registry import project_paths
from agent_tools.research import inside, json_data
from agent_tools.storage import write_immutable_bytes
# 2026-11-27 "Reorganize Harness scripts into single-class Mage2Pro modules": https://github.com/dmitry-ai/harness/issues/338
class ReviewStore:
	__VALID_KINDS = frozenset({'code_diff', 'design', 'response'})
	# @used-by :func:`agent_tools.arch.review_store.record_arch_review()`
	# @used-by :func:`test_arch_epistemic_convergence._record()`
	# @used-by :func:`test_arch_finding_supersession.record()`
	# @used-by :func:`test_cross_repo_arch_audit._record()`
	# @used-by :func:`test_review_package_state._record_verdict()`
	# @used-by :meth:`Df.Harness.Arch.ReviewCli.ReviewCli.__exec_arch_record_review()`
	# @used-by :meth:`test_antigravity_child_parent_binding_549.AntigravityChildParentBindingTests.test_01_child_subagent_arch_prepare_and_record_review_roundtrip()`
	# @used-by :meth:`test_arch_design_proxy.ArchDesignProxyTests.__record_approved()`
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
	# 2026-12-07 "Remove ARCH-THRASH-GATE and ThrashCircuitState circuit breaker": https://github.com/dmitry-ai/harness/issues/569
	# 2026-12-07 "Add artifact-scoped epistemic convergence ledger and non-locking remediation gate": https://github.com/dmitry-ai/harness/issues/573
	# @used-by :meth:`ReviewStore.mark_packages_dispatched()`
	@staticmethod
	def __apply_dispatches(index: dict[str, Any], package_refs: Sequence[str], parent_id: str | None=None) -> tuple[dict[str, Any], bool]:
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
	# 2026-11-28 "Recognize cross-repo approved arch-auditor receipts in Enforcement.verify_staged": https://github.com/dmitry-ai/harness/issues/467
	# 2026-12-02 "Implement ResponseUnitDigestSpecification for granular response receipt caching": https://github.com/dmitry-ai/harness/issues/514
	# 2026-12-02 "Scope TriggerClassifier and TurnAuditor to workspace repos and guard RepoLinkResolver OSError": https://github.com/dmitry-ai/harness/issues/443
	# 2026-12-07 "Add Tier-0 static preflight and transitive impact manifest to arch-prepare": https://github.com/dmitry-ai/harness/issues/571
	# 2026-12-07 "Add canonical finding signatures and delta-pinned audit clustering": https://github.com/dmitry-ai/harness/issues/572
	# 2026-12-07 "Implement Tier-0 static symbol contract compiler for arch-prepare": https://github.com/dmitry-ai/harness/issues/575
	# @used-by :meth:`ReviewStore.prepare_package()`
	@staticmethod
	def __build_package_payload(kind: str, parent_id: str, response_text: str | None, spec_text: str | None, modules: dict[str, dict[str, Any]], issue_url: str | None, target_repo: str | None=None, *, workspace_root: Path | None=None, artifacts: dict[str, Any] | None=None, delta_context: dict[str, Any] | None=None) -> dict[str, Any]:
		subj_sha = ReviewStore.__subject_digest(kind, response_text, spec_text, modules, issue_url, target_repo=target_repo)
		art = artifacts or {}
		spec_src = spec_text if None is not spec_text else (response_text or '')
		spec_res = art['spec_validation'] if 'spec_validation' in art else SpecValidator().validate(spec_src, require_full_fields='response' != kind)
		extras = PrePrepareStaticGate.artifact_extras(kind, art)
		if 'response' == kind and None is not response_text:
			extras['arch_unit_hashes'] = ResponseUnitDigestSpecification.extract_units(response_text, workspace_root=workspace_root)['unit_hashes']
		if delta_context:
			extras['delta_verify_context'] = delta_context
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
			scope = ReviewStore.__module_scope(root, target_repo, issue_url)
			by_subj = subject_sha in (index.get('approved_subjects') or {})
			by_mods = bool(modules) and all(((approved_mods.get(f'{scope}::{rel}' if scope else rel) or {}).get('sha256') == meta['sha256'] for rel, meta in modules.items()))
			r = by_subj or by_mods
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
	# @used-by :meth:`ReviewStore.__is_cached()`
	# @used-by :meth:`ReviewStore.__update_approved_state()`
	@staticmethod
	def __module_scope(root: Path, target_repo: str | None, issue_url: str | None) -> str | None:
		r: str | None = None
		if None is not target_repo:
			try:
				is_local = Path(target_repo).resolve().is_relative_to(Path(root).resolve())
			except (OSError, ValueError):
				is_local = False
			if not is_local:
				r = RepoReceiptSpecification.issue_slug(issue_url) or str(target_repo).casefold()
		return r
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
	# @used-by :meth:`ReviewStore.record_review()`
	@staticmethod
	def __load_verified_package(root: Path, verdict: dict[str, Any]) -> tuple[str, str, dict[str, Any]]:
		pkg_rel = str(verdict.get('package') or '').strip()
		if not pkg_rel:
			raise ValueError('Arch-auditor verdict must specify package path')
		pp = project_paths(root, exact_root=True)
		pkg_path = inside(pp.root, pkg_rel)
		# 2026-12-05 "Detect fenced JSON verdicts and unblock deadlocked dispatched packages": https://github.com/dmitry-ai/harness/issues/542
		if not pkg_path.is_file() or not pkg_path.resolve().is_relative_to((ReviewIndexRepository.arch_dir(root) / 'packages').resolve()):
			raise ValueError(f'Frozen architecture review package not found: {pkg_rel}')
		raw = pkg_path.read_bytes()
		return (pkg_rel, hashlib.sha256(raw).hexdigest(), json.loads(raw.decode('utf-8')))
	# 2026-12-01 "Clear superseded null-issue response findings in ReviewStore.__update_approved_state": https://github.com/dmitry-ai/harness/issues/491
	# 2026-12-02 "Add ReviewPackageState lifecycle tracking in ReviewStore": https://github.com/dmitry-ai/harness/issues/519
	# 2026-12-05 "Detect fenced JSON verdicts and unblock deadlocked dispatched packages": https://github.com/dmitry-ai/harness/issues/542
	# 2026-12-07 "Remove ARCH-THRASH-GATE and ThrashCircuitState circuit breaker": https://github.com/dmitry-ai/harness/issues/569
	# 2026-12-07 "Add artifact-scoped epistemic convergence ledger and non-locking remediation gate": https://github.com/dmitry-ai/harness/issues/573
	# @used-by :meth:`ReviewStore.record_review()`
	@staticmethod
	def __persist_review_index(root: Path, pkg: dict[str, Any], verdict: dict[str, Any], rev_entry: dict[str, Any]) -> tuple[list[str], list[dict[str, Any]], dict[str, Any]]:
		# @used-by :meth:`ReviewStore.__persist_review_index()`
		def _apply(index: dict[str, Any]) -> tuple[tuple[list[str], list[dict[str, Any]], dict[str, Any]], bool]:
			if ReviewStore.__record_review_entry(index, verdict, rev_entry):
				key = ConvergenceLedger.artifact_key(pkg.get('issue_url'), str(pkg.get('subject_kind') or 'design'), target_repo=pkg.get('target_repo'))
				existing = dict((index.get('convergence_ledgers') or {}).get(key) or {})
				res: tuple[tuple[list[str], list[dict[str, Any]], dict[str, Any]], bool] = (([], list(index.get('open_findings') or ()), existing), False)
			else:
				owners = RepoReceiptSpecification.review_owners(index)
				index['open_findings'] = [{**f, 'parent_id': FindingScopeSpecification.finding_owner(f, owners) or None} for f in index.get('open_findings') or () if isinstance(f, dict)]
				if 'approved' == verdict['result']:
					cached = ReviewStore.__update_approved_state(root, index, pkg, verdict, rev_entry)
				else:
					cached = []
					ReviewStore.__update_rejected_state(index, pkg, verdict, rev_entry)
				conv = ConvergenceLedger.record_verdict(index, pkg, verdict, review_id=rev_entry['review_id'], package_sha256=rev_entry['package_sha256'], parent_id=str(rev_entry.get('parent_id') or pkg.get('parent_id') or ''), now_iso=rev_entry['recorded_at'])
				res = ((cached, list(index.get('open_findings') or ()), conv), True)
			return res
		return ReviewIndexRepository.locked_update(root, _apply)
	# 2026-12-07 "Add artifact-scoped epistemic convergence ledger and non-locking remediation gate": https://github.com/dmitry-ai/harness/issues/573
	# @used-by :meth:`ReviewStore.prepare_package()`
	@staticmethod
	def __prepare_convergence_guard(root: Path, *, kind: str, parent_id: str, issue_url: str | None, target_repo: str | None, repo: Path | None, modules: dict[str, dict[str, Any]], participant_count: int, cached: bool, compaction_count: int, delta_context: dict[str, Any] | None) -> tuple[dict[str, Any], dict[str, Any] | None]:
		local_idx = ReviewIndexRepository.load(root)
		chk = ConvergenceLedger.check_prepare_allowed(local_idx, issue_url=issue_url, kind=kind, parent_id=parent_id, target_repo=target_repo, repo=repo, participant_count=participant_count, cached_approval=cached, compaction_count=compaction_count)
		if not chk['allowed']:
			raise ValueError(f"EPISTEMIC-CONVERGENCE-GATE ({chk['state']}): {chk['reason']}")
		mod_hashes = {k: v['sha256'] for k, v in modules.items()}
		eff_delta = delta_context if None is not delta_context else ConvergenceLedger.delta_context_for_prepare(local_idx, issue_url=issue_url, kind=kind, module_hashes=mod_hashes, target_repo=target_repo)
		return (chk, eff_delta)
	# 2026-12-07 "Remove ARCH-THRASH-GATE and ThrashCircuitState circuit breaker": https://github.com/dmitry-ai/harness/issues/569
	# @used-by :meth:`ReviewStore.__persist_review_index()`
	@staticmethod
	def __record_review_entry(index: dict[str, Any], verdict: dict[str, Any], rev_entry: dict[str, Any]) -> bool:
		reviews = index.setdefault('reviews', [])
		dup = any((isinstance(r, dict) and r.get('review_id') == rev_entry['review_id'] and r.get('package_sha256') == rev_entry['package_sha256'] for r in reviews))
		if not dup:
			reviews.append(rev_entry)
			ReviewPackageState.mark_recorded(index, rev_entry['package_sha256'], result=verdict['result'], review_id=rev_entry['review_id'], recorded_at=rev_entry['recorded_at'])
		return dup
	# 2026-12-02 "Add ReviewPackageState lifecycle tracking in ReviewStore": https://github.com/dmitry-ai/harness/issues/519
	# 2026-12-05 "Detect fenced JSON verdicts and unblock deadlocked dispatched packages": https://github.com/dmitry-ai/harness/issues/542
	# 2026-12-07 "Remove ARCH-THRASH-GATE and ThrashCircuitState circuit breaker": https://github.com/dmitry-ai/harness/issues/569
	# 2026-12-07 "Add artifact-scoped epistemic convergence ledger and non-locking remediation gate": https://github.com/dmitry-ai/harness/issues/573
	# @used-by :meth:`ReviewStore.prepare_package()`
	@staticmethod
	def __register_package_index(root: Path, raw: bytes, pkg_sha: str, payload: dict[str, Any], cached: bool, *, unblock: str | None=None) -> tuple[str, str]:
		# @used-by :meth:`ReviewStore.__register_package_index()`
		def _apply(index: dict[str, Any]) -> tuple[tuple[str, str], bool]:
			pp = project_paths(root, exact_root=True)
			target = write_immutable_bytes(ReviewIndexRepository.arch_dir(root) / 'packages' / f"{payload['subject_kind']}-{payload['subject_sha256'][:16]}-{pkg_sha[:16]}.json", raw, diff_error='Immutable architecture review package differs')
			pkg_rel = target.relative_to(pp.root).as_posix() if target.is_relative_to(pp.root) else target.as_posix()
			# 2026-12-01 "Clear superseded null-issue response findings in ReviewStore.__update_approved_state": https://github.com/dmitry-ai/harness/issues/491
			state = ReviewPackageState.register_package(index, pkg_rel, pkg_sha, payload, cached_approval=cached)
			ConvergenceLedger.consume_rotation_on_prepare(index, issue_url=payload.get('issue_url'), kind=payload['subject_kind'], parent_id=payload.get('parent_id'), target_repo=payload.get('target_repo'), unblock=unblock)
			return ((pkg_rel, state), True)
		return ReviewIndexRepository.locked_update(root, _apply)
	# @used-by :meth:`ReviewStore.__build_package_payload()`
	# @used-by :meth:`ReviewStore.prepare_package()`
	@staticmethod
	def __subject_digest(kind: str, response_text: str | None, spec_text: str | None, modules: dict[str, dict[str, Any]], issue_url: str | None, target_repo: str | None=None) -> str:
		basis: dict[str, Any] = {'kind': kind, 'issue_url': issue_url, 'response_sha256': hashlib.sha256(response_text.encode('utf-8')).hexdigest() if None is not response_text else None, 'spec_sha256': hashlib.sha256(spec_text.encode('utf-8')).hexdigest() if None is not spec_text else None, 'module_hashes': {k: v['sha256'] for k, v in sorted(modules.items())}}
		if None is not target_repo:
			basis['target_repo'] = target_repo
		return hashlib.sha256(json_data(basis)).hexdigest()
	# 2026-12-01 "Implement FindingScopeSpec and conversation-scoped open_findings enforcement": https://github.com/dmitry-ai/harness/issues/459
	# 2026-12-01 "Clear superseded null-issue response findings in ReviewStore.__update_approved_state": https://github.com/dmitry-ai/harness/issues/491
	# @used-by :meth:`ReviewStore.__persist_review_index()`
	@staticmethod
	def __update_approved_state(root: Path, index: dict[str, Any], pkg: dict[str, Any], verdict: dict[str, Any], rev_entry: dict[str, Any]) -> list[str]:
		rev_id, recorded_at = (rev_entry['review_id'], rev_entry['recorded_at'])
		owner = rev_entry.get('parent_id') or pkg.get('parent_id')
		patterns = [c['pattern'] for c in verdict.get('pattern_checks') or () if isinstance(c, dict) and c.get('pattern')]
		subj_sha = pkg['subject_sha256']
		target_repo = pkg.get('target_repo')
		# 2026-12-02 "Implement ResponseUnitDigestSpecification for granular response receipt caching": https://github.com/dmitry-ai/harness/issues/514
		unit_extra = {'arch_unit_hashes': list(pkg['arch_unit_hashes'])} if 'response' == pkg['subject_kind'] and isinstance(pkg.get('arch_unit_hashes'), list) else {}
		index['approved_subjects'][subj_sha] = {'kind': pkg['subject_kind'], 'review_id': rev_id, 'parent_id': owner, 'package': verdict['package'], 'response_sha256': pkg.get('response_sha256'), 'issue_url': pkg.get('issue_url'), 'target_repo': target_repo, 'patterns': patterns, 'recorded_at': recorded_at, **unit_extra}
		scope = ReviewStore.__module_scope(root, target_repo, pkg.get('issue_url'))
		cached: list[str] = []
		covered_rels: set[str] = set()
		for rel, digest in (pkg.get('module_hashes') or {}).items():
			mod_key = f'{scope}::{rel}' if scope else rel
			index['approved_modules'][mod_key] = {'sha256': digest, 'review_id': rev_id, 'parent_id': owner, 'package': verdict['package'], 'issue_url': pkg.get('issue_url'), 'target_repo': target_repo, 'patterns': patterns, 'recorded_at': recorded_at}
			cached.append(mod_key)
			covered_rels.add(rel)
		index['open_findings'] = [f for f in index.get('open_findings') or () if not FindingScopeSpecification.is_superseded_by_approval(f, pkg, owner, covered_rels, {})]
		return sorted(cached)
	# 2026-12-01 "Implement FindingScopeSpec and conversation-scoped open_findings enforcement": https://github.com/dmitry-ai/harness/issues/459
	# 2026-12-01 "Clear superseded null-issue response findings in ReviewStore.__update_approved_state": https://github.com/dmitry-ai/harness/issues/491
	# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
	# @used-by :meth:`ReviewStore.__persist_review_index()`
	@staticmethod
	def __update_rejected_state(index: dict[str, Any], pkg: dict[str, Any], verdict: dict[str, Any], rev_entry: dict[str, Any]) -> None:
		subj_sha = pkg['subject_sha256']
		owner = rev_entry.get('parent_id') or pkg.get('parent_id')
		covered_rels = set((pkg.get('module_hashes') or {}).keys())
		kept = [f for f in index.get('open_findings') or () if not FindingScopeSpecification.is_superseded_by_rejection(f, pkg, owner, {}, covered_rels=covered_rels)]
		for item in verdict.get('findings') or ():
			if isinstance(item, dict) and 'open' == item.get('status'):
				kept.append({**item, 'review_id': rev_entry['review_id'], 'parent_id': owner, 'reviewer_id': rev_entry['reviewer_id'], 'subject_sha256': subj_sha, 'subject_kind': pkg['subject_kind'], 'issue_url': pkg.get('issue_url'), 'target_repo': pkg.get('target_repo'), 'recorded_at': rev_entry['recorded_at']})
		index['open_findings'] = kept
	# 2026-12-05 "Detect fenced JSON verdicts and unblock deadlocked dispatched packages": https://github.com/dmitry-ai/harness/issues/542
	# @used-by :meth:`Df.Harness.Arch.ReviewCli.ReviewCli.__exec_arch_abort_dispatch()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_abort_dispatch_reenters_lifecycle()`
	@staticmethod
	def abort_dispatch(root: Path, package_ref: str, *, parent_id: str, reviewer_id: str, reason: str, native_evidence: Path | None=None, wait_timeout: float=0.0, platform: str | None=None, instance: str | None=None, proof_fn: Callable[..., dict[str, Any]] | None=None) -> dict[str, Any]:
		from Df.Harness.Arch.DispatchAborter import DispatchAborter
		return DispatchAborter(root, proof_fn=proof_fn).abort(package_ref, parent_id=parent_id, reviewer_id=reviewer_id, reason=reason, native_evidence=native_evidence, wait_timeout=wait_timeout, platform=platform, instance=instance)
	# @used-by :func:`agent_tools.arch.review_store._authenticate_arch_report()`
	# @used-by :meth:`ReviewStore.__init__()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_authenticate_report_diagnoses_fenced_native_response()`
	# @used-by :meth:`test_df_harness_s11_wave2e_arch.DfHarnessArchWave2eTests.test_review_store_roundtrip_auth_and_patch_seam()`
	@staticmethod
	def authenticate_report(root: Path, parent_id: str, reviewer_id: str, report_bytes: bytes, pkg_name: str, *, native_evidence: Path | None, wait_timeout: float, platform: str | None, instance: str | None) -> dict[str, Any]:
		from agent_tools import metrics
		if None is not native_evidence:
			raw_ev = json.loads(Path(native_evidence).read_text(encoding='utf-8'))
			proof = metrics.verify_native_proof(root, raw_ev, package=pkg_name)
		else:
			proof = metrics.native_review_proof(root, parent_id, reviewer_id, write=True, platform=platform, instance=instance, wait_timeout=wait_timeout, role='ARCH')
		# 2026-12-05 "Detect fenced JSON verdicts and unblock deadlocked dispatched packages": https://github.com/dmitry-ai/harness/issues/542
		if hashlib.sha256(report_bytes).hexdigest() != proof.get('final_response_sha256'):
			raise ValueError(VerdictDecoder.diagnose_digest_mismatch(report_bytes, proof.get('final_response_sha256')))
		return proof
	# 2026-12-01 "Clear superseded null-issue response findings in ReviewStore.__update_approved_state": https://github.com/dmitry-ai/harness/issues/491
	# 2026-12-02 "Add ReviewPackageState lifecycle tracking in ReviewStore": https://github.com/dmitry-ai/harness/issues/519
	# 2026-12-07 "Remove ARCH-THRASH-GATE and ThrashCircuitState circuit breaker": https://github.com/dmitry-ai/harness/issues/569
	# @used-by :func:`agent_tools.arch.review_store.inspect_arch_status()`
	# @used-by :meth:`Df.Harness.Arch.ReviewCli.ReviewCli.__exec_arch_check()`
	# @used-by :meth:`test_arch_thrash_gate_removed.ArchThrashGateRemovedTests.test_02_review_store_allows_consecutive_rejections_without_tripped_lock()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_abort_dispatch_blocks_cross_package_and_unknown_surface_replay()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_abort_dispatch_reenters_lifecycle()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_abort_dispatch_refuses_to_discard_valid_needs_changes_verdict()`
	# @used-by :meth:`test_review_package_state.ReviewPackageStateTests.test_cached_approval_persists_terminal_cached_state_without_deadlock()`
	# @used-by :meth:`test_review_package_state.ReviewPackageStateTests.test_full_lifecycle_frozen_dispatched_recorded_and_inspect_status()`
	# @used-by :meth:`test_review_package_state.ReviewPackageStateTests.test_reprepare_preserves_dispatched_and_recorded_unless_superseded_by_cached()`
	@staticmethod
	def inspect_status(root: Path, *, repo: Path | None=None, response_text: str | None=None, issue_url: str | None=None, parent_id: str | None=None) -> dict[str, Any]:
		index = ReviewIndexRepository.load(root)
		owners = RepoReceiptSpecification.review_owners(index)
		blocking = [f for f in index.get('open_findings') or () if 'open' == f.get('status') and f.get('severity') in ('significant', 'critical') and (None is issue_url or f.get('issue_url') == issue_url) and (None is parent_id or FindingScopeSpecification.applies_to_response(f, parent_id, owners))]
		issues = [f"Open arch-auditor finding {f.get('id')} ({f.get('severity')}): {f.get('description')}" for f in blocking]
		if None is not response_text:
			spec_res = SpecValidator().validate(response_text, require_full_fields=False)
			issues.extend([f"ARCH-1 ({it['code']}): {it['message']}" for it in spec_res['issues']])
		# 2026-12-07 "Add artifact-scoped epistemic convergence ledger and non-locking remediation gate": https://github.com/dmitry-ai/harness/issues/573
		return {'valid': not issues, 'approved_module_count': len(index.get('approved_modules') or {}), 'approved_subject_count': len(index.get('approved_subjects') or {}), 'blocking_findings': blocking, 'dispatched_packages': ReviewPackageState.all_dispatched(index, parent_id=parent_id, issue_url=issue_url), 'convergence_ledgers': index.get('convergence_ledgers') or {}, 'issues': issues, 'approved_modules': index.get('approved_modules') or {}, 'approved_subjects': index.get('approved_subjects') or {}}
	# @used-by :meth:`test_arch_convergence_contracts.ArchConvergenceContractsTests.test_04_dispatch_aborter_antigravity_trace_defect_duality()`
	# @used-by :meth:`test_arch_convergence_contracts.ArchConvergenceContractsTests.test_05_dispatch_aborter_codex_missing_review_input_duality()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_abort_dispatch_blocks_codex_spoofed_agent_type_on_completed_paths()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_abort_dispatch_blocks_cross_package_and_unknown_surface_replay()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_abort_dispatch_blocks_same_package_consumed_reviewer_replay()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_abort_dispatch_crashed_antigravity_and_codex_fallback_guards()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_abort_dispatch_reenters_lifecycle()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_abort_dispatch_refuses_to_discard_valid_needs_changes_verdict()`
	# @used-by :meth:`test_paradigm_invariants_and_contract_locks.ParadigmInvariantsAndContractLocksTests.test_02_review_validator_delta_pinned_audit_and_dispatch_aborter_suboptimal_paradigm()`
	@staticmethod
	def mark_package_dispatched(root: Path, package_ref: str, *, parent_id: str | None=None) -> dict[str, Any]:
		return ReviewStore.mark_packages_dispatched(root, (package_ref,), parent_id=parent_id)
	# 2026-12-05 "Detect fenced JSON verdicts and unblock deadlocked dispatched packages": https://github.com/dmitry-ai/harness/issues/542
	# 2026-12-07 "Remove ARCH-THRASH-GATE and ThrashCircuitState circuit breaker": https://github.com/dmitry-ai/harness/issues/569
	# 2026-12-07 "Add artifact-scoped epistemic convergence ledger and non-locking remediation gate": https://github.com/dmitry-ai/harness/issues/573
	# @used-by :meth:`Df.Harness.Gate.EpistemicConvergenceGate.EpistemicConvergenceGate.__check_dispatch()`
	# @used-by :meth:`ReviewStore.mark_package_dispatched()`
	@staticmethod
	def mark_packages_dispatched(root: Path, package_refs: Sequence[str], *, parent_id: str | None=None) -> dict[str, Any]:
		r: dict[str, Any] = {'allowed': True, 'package_sha256': None, 'state': None, 'matched_count': 0}
		if ReviewIndexRepository.index_path(root).is_file() and package_refs:
			r = ReviewIndexRepository.locked_update(root, lambda idx: ReviewStore.__apply_dispatches(idx, package_refs, parent_id=parent_id))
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
	# @used-by :meth:`test_arch_convergence_contracts.ArchConvergenceContractsTests.test_04_dispatch_aborter_antigravity_trace_defect_duality()`
	# @used-by :meth:`test_arch_convergence_contracts.ArchConvergenceContractsTests.test_05_dispatch_aborter_codex_missing_review_input_duality()`
	# @used-by :meth:`test_arch_delta_pinned_audit.DeltaPinnedAuditTests.test_02_partition_clusters_filters_non_paths_and_balances_boundaries()`
	# @used-by :meth:`test_arch_design_proxy.ArchDesignProxyTests.test_01_child_issue_proxy_approves_compliant_commit_and_blocks_undeclared_edges_and_cross_issue_leaks()`
	# @used-by :meth:`test_arch_design_proxy.ArchDesignProxyTests.test_02_pre_tool_strict_diff_precedence_and_zero_subprocess_guard()`
	# @used-by :meth:`test_arch_design_proxy.ArchDesignProxyTests.test_03_response_proxy_approves_completed_work_only_and_never_short_circuits_explicit_prepare()`
	# @used-by :meth:`test_arch_design_proxy.ArchDesignProxyTests.test_04_comment_only_xref_updates_do_not_trigger_design_proxy_mismatch()`
	# @used-by :meth:`test_arch_design_proxy.ArchDesignProxyTests.test_05_legacy_package_fallback_avoids_full_repo_manifest_build()`
	# @used-by :meth:`test_arch_epistemic_convergence.EpistemicConvergenceTests.test_01_replay_a388_556_converges_and_routes_r3_to_delta_verify()`
	# @used-by :meth:`test_arch_epistemic_convergence.EpistemicConvergenceTests.test_02_replay_a330_561_40_modules_disjoint_stays_converging()`
	# @used-by :meth:`test_arch_epistemic_convergence.EpistemicConvergenceTests.test_03_oscillation_repeat_hash_cycle_low_novelty_and_late_discovery_exemption()`
	# @used-by :meth:`test_arch_epistemic_convergence.EpistemicConvergenceTests.test_04_design_split_and_compaction_guard()`
	# @used-by :meth:`test_arch_epistemic_convergence.EpistemicConvergenceTests.test_05_code_diff_red_test_unblock_and_rotation_cap()`
	# @used-by :meth:`test_arch_epistemic_convergence.EpistemicConvergenceTests.test_06_gate_never_locks_writes_enforces_single_flight_and_zero_lite_ask()`
	# @used-by :meth:`test_arch_epistemic_convergence.EpistemicConvergenceTests.test_07_gate_enforces_compaction_rotation_via_recovery_receipt()`
	# @used-by :meth:`test_arch_finding_supersession.FindingSupersessionTests.test_review_store_collect_modules_preserves_dotfile_and_forwards_rejection_covered_rels()`
	# @used-by :meth:`test_arch_pre_prepare_static_gate.PrePrepareStaticGateTests.test_01_incomplete_design_spec_fails_tier0_without_package_or_index_mutation()`
	# @used-by :meth:`test_arch_pre_prepare_static_gate.PrePrepareStaticGateTests.test_02_syntax_and_single_class_module_violations_fail_tier0()`
	# @used-by :meth:`test_arch_pre_prepare_static_gate.PrePrepareStaticGateTests.test_03_breaking_symbol_removal_blocks_omitted_consumer_and_passes_when_covered()`
	# @used-by :meth:`test_arch_pre_prepare_static_gate.PrePrepareStaticGateTests.test_04_transitive_consumers_used_by_and_cycles_in_impact_manifest()`
	# @used-by :meth:`test_arch_thrash_gate_removed.ArchThrashGateRemovedTests.test_02_review_store_allows_consecutive_rejections_without_tripped_lock()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.__prepare_design()`
	# @used-by :meth:`test_cross_repo_arch_audit.CrossRepoArchAuditTests.test_arch_role_allows_downward_target_repo_only_and_blocks_ancestors_and_aa()`
	# @used-by :meth:`test_cross_repo_arch_audit.CrossRepoArchAuditTests.test_pre_tool_use_and_verify_staged_scope_receipts_and_findings_by_slug()`
	# @used-by :meth:`test_cross_repo_arch_audit.CrossRepoArchAuditTests.test_pre_tool_use_isolates_foreign_cwd_and_null_issue_receipts()`
	# @used-by :meth:`test_cross_repo_arch_audit.CrossRepoArchAuditTests.test_review_store_scopes_cross_repo_module_cache_and_finding_clearing()`
	# @used-by :meth:`test_df_harness_s11_wave2e_arch.DfHarnessArchWave2eTests.test_enforcement_preserves_gates_and_395_participants()`
	# @used-by :meth:`test_df_harness_s11_wave2e_arch.DfHarnessArchWave2eTests.test_evaluator_checks_response_receipts_and_runner()`
	# @used-by :meth:`test_external_spec_memento_and_kb_credit.ExternalSpecMementoAndKbCreditTests.test_02_memento_hydrator_filters_code_spans_caps_payload_and_fails_closed()`
	# @used-by :meth:`test_noncode_audit_false_positives.NonCodeAuditFalsePositivesTests.test_response_unit_digest_ignores_external_host_os_section_with_workspace_root()`
	# @used-by :meth:`test_paradigm_invariants_and_contract_locks.ParadigmInvariantsAndContractLocksTests.test_01_paradigm_matrix_taxonomic_orthogonality_invariants_and_scoped_activation()`
	# @used-by :meth:`test_paradigm_invariants_and_contract_locks.ParadigmInvariantsAndContractLocksTests.test_02_review_validator_delta_pinned_audit_and_dispatch_aborter_suboptimal_paradigm()`
	# @used-by :meth:`test_readonly_arch_triggers_and_provenance.ReadOnlyArchTriggersTests.test_genuine_arch_proposals_stay_significant_and_cached_across_prose_edits()`
	# @used-by :meth:`test_readonly_arch_triggers_and_provenance.ReadOnlyArchTriggersTests.test_r1_f1_f2_f3_f4_f5_spec_bypasses_subheadings_and_doc5_solution_caching()`
	# @used-by :meth:`test_response_unit_digest_specification.ResponseUnitDigestSpecificationTests.test_legacy_flat_doc5_and_non_chimera_lazy_package_extraction()`
	# @used-by :meth:`test_response_unit_digest_specification.ResponseUnitDigestSpecificationTests.test_non_architectural_prose_edits_and_preamble_reuse_approved_receipt()`
	# @used-by :meth:`test_review_package_state.ReviewPackageStateTests.test_cached_approval_persists_terminal_cached_state_without_deadlock()`
	# @used-by :meth:`test_review_package_state.ReviewPackageStateTests.test_full_lifecycle_frozen_dispatched_recorded_and_inspect_status()`
	# @used-by :meth:`test_review_package_state.ReviewPackageStateTests.test_reprepare_preserves_dispatched_and_recorded_unless_superseded_by_cached()`
	# @used-by :meth:`test_review_package_state.ReviewPackageStateTests.test_scope_key_and_pending_dispatched_isolation()`
	# @used-by :meth:`test_review_package_state.ReviewPackageStateTests.test_terminal_recorded_and_cached_invariants_in_register_package()`
	# @used-by :meth:`test_tier0_symbol_contract_verifier.Tier0SymbolContractVerifierTests.test_01_spec_validator_and_preprepare_extract_link6_blob_paths()`
	# @used-by :meth:`test_tier0_symbol_contract_verifier.Tier0SymbolContractVerifierTests.test_04_impact_manifest_builder_derives_deterministic_allowed_cross_imports()`
	# @used-by :meth:`test_tier0_symbol_contract_verifier.Tier0SymbolContractVerifierTests.test_05_resolve_default_repo_acyclic_kind_scoping_and_convergence_key_roundtrip()`
	@staticmethod
	def prepare_package(root: Path, parent_id: str, *, kind: str, response_text: str | None=None, spec_text: str | None=None, repo: Path | None=None, files: list[str] | None=None, issue_url: str | None=None, platform: str | None=None, instance: str | None=None, backend: Path | None=None, delta_context: dict[str, Any] | None=None, compaction_count: int=0) -> dict[str, Any]:
		if kind not in ReviewStore.__VALID_KINDS:
			raise ValueError(f'Unsupported architecture review subject kind: {kind}')
		ParentBindingSpecification.validate_if_present(root, parent_id, platform=platform, instance=instance, backend=backend, role='ARCH')
		eff_repo = RepoReceiptSpecification.resolve_default_repo(root, repo, kind=kind)
		target_repo, modules = (ReviewStore.__normalize_repo(eff_repo), ReviewStore.__collect_modules(eff_repo, files))
		# 2026-12-07 "Implement external specification Memento hydration and HTTP-only KB auto-credit": https://github.com/dmitry-ai/harness/issues/577
		art = PrePrepareStaticGate.prepare_artifacts(kind, spec_text=spec_text, response_text=response_text, repo=eff_repo, modules=modules, root=root)
		subj_sha = ReviewStore.__subject_digest(kind, response_text, spec_text, modules, issue_url, target_repo=target_repo)
		merged_idx, idx_roots = ReviewStore.__merged_index(root)
		cached = ReviewStore.__is_cached(root, merged_idx, subj_sha, modules, issue_url=issue_url, target_repo=target_repo, kind=kind, response_text=response_text, parent_id=parent_id, roots=idx_roots)
		chk, eff_delta = ReviewStore.__prepare_convergence_guard(root, kind=kind, parent_id=parent_id, issue_url=issue_url, target_repo=target_repo, repo=eff_repo, modules=modules, participant_count=len(art['cluster_candidates']), cached=cached, compaction_count=compaction_count, delta_context=delta_context)
		payload = ReviewStore.__build_package_payload(kind, parent_id, response_text, spec_text, modules, issue_url, target_repo=target_repo, workspace_root=Path(root).resolve(), artifacts=art, delta_context=eff_delta)
		raw = json_data(payload)
		pkg_sha = hashlib.sha256(raw).hexdigest()
		pkg_rel, pkg_state = ReviewStore.__register_package_index(root, raw, pkg_sha, payload, cached, unblock=chk.get('unblock'))
		return {'valid': True, 'package': pkg_rel, 'package_sha256': pkg_sha, 'subject_kind': kind, 'subject_sha256': subj_sha, 'cached_approval': cached, 'package_state': pkg_state, 'module_hashes': payload['module_hashes'], 'impact_manifest': art['impact_manifest'], 'audit_clusters': art['audit_clusters'], 'convergence': chk}
	# @used-by :func:`agent_tools.arch.review_store.read_arch_review_input()`
	# @used-by :meth:`Df.Harness.Arch.ReviewCli.ReviewCli.__exec_arch_review_input()`
	@staticmethod
	def read_review_input(root: Path, package_rel: str, *, parent_id: str | None=None, reviewer_id: str | None=None) -> dict[str, Any]:
		pp = project_paths(root, exact_root=True)
		target = inside(pp.root, package_rel)
		# 2026-12-05 "Detect fenced JSON verdicts and unblock deadlocked dispatched packages": https://github.com/dmitry-ai/harness/issues/542
		if not target.is_file() or not target.resolve().is_relative_to((ReviewIndexRepository.arch_dir(root) / 'packages').resolve()):
			raise ValueError(f'Architecture review package is missing or outside ꘖ/data/arch-reviews/packages: {package_rel}')
		raw = target.read_bytes()
		pkg = json.loads(raw.decode('utf-8'))
		return {'arch_review_input': 1, 'verified': True, 'project_root': pp.root.as_posix(), 'package': target.relative_to(pp.root).as_posix(), 'package_sha256': hashlib.sha256(raw).hexdigest(), 'parent_id': parent_id or pkg.get('parent_id'), 'reviewer_id': reviewer_id, 'content': pkg}
	# @used-by :func:`agent_tools.arch.review_store.record_arch_review()`
	# @used-by :func:`test_arch_epistemic_convergence._record()`
	# @used-by :func:`test_arch_finding_supersession.record()`
	# @used-by :func:`test_cross_repo_arch_audit._record()`
	# @used-by :func:`test_review_package_state._record_verdict()`
	# @used-by :meth:`Df.Harness.Arch.ReviewCli.ReviewCli.__exec_arch_record_review()`
	# @used-by :meth:`test_antigravity_child_parent_binding_549.AntigravityChildParentBindingTests.test_01_child_subagent_arch_prepare_and_record_review_roundtrip()`
	# @used-by :meth:`test_arch_design_proxy.ArchDesignProxyTests.__record_approved()`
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
	def record_review(self, report_bytes: bytes, *, parent_id: str, reviewer_id: str, native_evidence: Path | None=None, wait_timeout: float=0.0, platform: str | None=None, instance: str | None=None) -> dict[str, Any]:
		# 2026-12-05 "Detect fenced JSON verdicts and unblock deadlocked dispatched packages": https://github.com/dmitry-ai/harness/issues/542
		verdict = VerdictDecoder.parse_verdict_bytes(report_bytes)
		pkg_rel, pkg_sha, pkg = ReviewStore.__load_verified_package(self.__root, verdict)
		issues = ReviewValidator().validate(verdict, pkg, package_rel=pkg_rel, package_sha256=pkg_sha)
		if issues:
			raise ValueError('Invalid arch-auditor verdict: ' + '; '.join(issues))
		proof = self.__auth_fn(self.__root, parent_id, reviewer_id, report_bytes, Path(pkg_rel).name, native_evidence=native_evidence, wait_timeout=wait_timeout, platform=platform, instance=instance)
		v_sha = hashlib.sha256(report_bytes).hexdigest()
		pp = project_paths(self.__root, exact_root=True)
		v_path = write_immutable_bytes(ReviewIndexRepository.arch_dir(self.__root) / 'verdicts' / f'{reviewer_id}-{v_sha[:16]}.json', report_bytes, diff_error='Immutable arch-auditor verdict differs')
		v_rel = v_path.relative_to(pp.root).as_posix() if v_path.is_relative_to(pp.root) else v_path.as_posix()
		rec_at = datetime.now(timezone.utc).isoformat()
		rev_id = f'{reviewer_id}:{v_sha[:12]}'
		# 2026-12-07 "Add artifact-scoped epistemic convergence ledger and non-locking remediation gate": https://github.com/dmitry-ai/harness/issues/573
		cached, open_f, conv = ReviewStore.__persist_review_index(self.__root, pkg, verdict, {'review_id': rev_id, 'parent_id': parent_id, 'reviewer_id': reviewer_id, 'package': pkg_rel, 'package_sha256': pkg_sha, 'verdict': v_rel, 'verdict_sha256': v_sha, 'result': verdict['result'], 'subject_kind': pkg['subject_kind'], 'subject_sha256': pkg['subject_sha256'], 'recorded_at': rec_at})
		return {'valid': True, 'review_id': rev_id, 'result': verdict['result'], 'verdict': v_rel, 'verdict_sha256': v_sha, 'package': pkg_rel, 'package_sha256': pkg_sha, 'cached_modules': cached, 'open_findings': open_f, 'convergence': conv, 'native_proof': proof.get('proof')}
