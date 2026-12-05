# 2026-11-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import hashlib
import json
# 2026-12-02 "Implement ResponseUnitDigestSpecification for granular response receipt caching": https://github.com/dmitry-ai/harness/issues/514
from Df.Harness.Arch.Enforcement import Enforcement
from Df.Harness.Arch.FindingScopeSpecification import FindingScopeSpecification
# 2026-12-05 "Scope design findings by worktree and add HALF_OPEN lite recovery": https://github.com/dmitry-ai/harness/issues/547
from Df.Harness.Arch.LiteRecoveryCoordinator import LiteRecoveryCoordinator
from Df.Harness.Arch.RepoReceiptSpecification import RepoReceiptSpecification
from Df.Harness.Arch.ResponseUnitDigestSpecification import ResponseUnitDigestSpecification
# 2026-12-05 "Detect fenced JSON verdicts and unblock deadlocked dispatched packages": https://github.com/dmitry-ai/harness/issues/542
from Df.Harness.Arch.ReviewIndexRepository import ReviewIndexRepository
# 2026-12-02 "Add ReviewPackageState lifecycle tracking in ReviewStore": https://github.com/dmitry-ai/harness/issues/519
from Df.Harness.Arch.ReviewPackageState import ReviewPackageState
from Df.Harness.Arch.ReviewValidator import ReviewValidator
from Df.Harness.Arch.SpecValidator import SpecValidator
# 2026-12-02 "Implement ThrashCircuitState and ArchThrashGate anti-thrashing circuit breaker": https://github.com/dmitry-ai/harness/issues/520
from Df.Harness.Arch.ThrashCircuitState import ThrashCircuitState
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
	# @used-by :func:`test_arch_finding_supersession.record()`
	# @used-by :func:`test_arch_thrash_circuit_breaker._record_verdict()`
	# @used-by :func:`test_arch_thrash_circuit_breaker._record_verdict_specs()`
	# @used-by :func:`test_cross_repo_arch_audit._record()`
	# @used-by :func:`test_review_package_state._record_verdict()`
	# @used-by :meth:`Df.Harness.Arch.ReviewCli.ReviewCli.__exec_arch_record_review()`
	# @used-by :meth:`test_antigravity_child_parent_binding_549.AntigravityChildParentBindingTests.test_01_child_subagent_arch_prepare_and_record_review_roundtrip()`
	# @used-by :meth:`test_arch_cross_issue_design_isolation.CrossIssueDesignIsolationTests.__record()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_abort_dispatch_blocks_same_package_consumed_reviewer_replay()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_abort_dispatch_unblocks_thrash_gate_and_reenters_lifecycle()`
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
	# 2026-11-28 "Recognize cross-repo approved arch-auditor receipts in Enforcement.verify_staged": https://github.com/dmitry-ai/harness/issues/467
	# 2026-12-02 "Implement ResponseUnitDigestSpecification for granular response receipt caching": https://github.com/dmitry-ai/harness/issues/514
	# 2026-12-02 "Scope TriggerClassifier and TurnAuditor to workspace repos and guard RepoLinkResolver OSError": https://github.com/dmitry-ai/harness/issues/443
	# @used-by :meth:`ReviewStore.__probe_command_package()`
	# @used-by :meth:`ReviewStore.prepare_package()`
	@staticmethod
	def __build_package_payload(kind: str, parent_id: str, response_text: str | None, spec_text: str | None, modules: dict[str, dict[str, Any]], issue_url: str | None, target_repo: str | None=None, *, workspace_root: Path | None=None) -> dict[str, Any]:
		subj_sha = ReviewStore.__subject_digest(kind, response_text, spec_text, modules, issue_url, target_repo=target_repo)
		spec_src = spec_text if None is not spec_text else (response_text or '')
		spec_res = SpecValidator().validate(spec_src, require_full_fields='response' != kind)
		unit_extra = {'arch_unit_hashes': ResponseUnitDigestSpecification.extract_units(response_text, workspace_root=workspace_root)['unit_hashes']} if 'response' == kind and None is not response_text else {}
		return {'schema_version': 1, 'review_mode': 'falsifier', 'subject_kind': kind, 'subject_sha256': subj_sha, 'parent_id': parent_id, 'issue_url': issue_url, 'target_repo': target_repo, 'response_text': response_text, 'response_sha256': hashlib.sha256(response_text.encode('utf-8')).hexdigest() if None is not response_text else None, 'spec_text': spec_text, 'declared_participants': list(spec_res['participants']), 'spec_validation': spec_res, 'modules': modules, 'module_hashes': {k: v['sha256'] for k, v in modules.items()}, **unit_extra}
	# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
	# @used-by :meth:`ReviewStore.__probe_command_package()`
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
	# @used-by :meth:`ReviewStore.__probe_command_package()`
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
	# @used-by :meth:`ReviewStore.check_prepare_command_thrash()`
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
	# @used-by :meth:`ReviewStore.__probe_command_package()`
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
	# 2026-12-02 "Implement ThrashCircuitState and ArchThrashGate anti-thrashing circuit breaker": https://github.com/dmitry-ai/harness/issues/520
	# 2026-12-05 "Detect fenced JSON verdicts and unblock deadlocked dispatched packages": https://github.com/dmitry-ai/harness/issues/542
	# @used-by :meth:`ReviewStore.record_review()`
	@staticmethod
	def __persist_review_index(root: Path, pkg: dict[str, Any], verdict: dict[str, Any], rev_entry: dict[str, Any]) -> tuple[list[str], list[dict[str, Any]]]:
		# @used-by :meth:`ReviewStore.__persist_review_index()`
		def _apply(index: dict[str, Any]) -> tuple[tuple[list[str], list[dict[str, Any]]], bool]:
			if ThrashCircuitState.record_review_transition(index, pkg, verdict, rev_entry):
				res: tuple[tuple[list[str], list[dict[str, Any]]], bool] = (([], list(index.get('open_findings') or ())), False)
			else:
				owners = RepoReceiptSpecification.review_owners(index)
				index['open_findings'] = [{**f, 'parent_id': FindingScopeSpecification.finding_owner(f, owners) or None} for f in index.get('open_findings') or () if isinstance(f, dict)]
				if 'approved' == verdict['result']:
					cached = ReviewStore.__update_approved_state(root, index, pkg, verdict, rev_entry)
				else:
					cached = []
					ReviewStore.__update_rejected_state(index, pkg, verdict, rev_entry)
				res = ((cached, list(index.get('open_findings') or ())), True)
			return res
		return ReviewIndexRepository.locked_update(root, _apply)
	# 2026-12-02 "Implement ThrashCircuitState and ArchThrashGate anti-thrashing circuit breaker": https://github.com/dmitry-ai/harness/issues/520
	# @used-by :meth:`ReviewStore.check_prepare_command_thrash()`
	@staticmethod
	def __probe_command_package(root: Path, merged_idx: dict[str, Any], idx_roots: list[Path], *, parent_id: str | None, issue_url: str | None, subject_kind: str | None, repo: Path | None, files: list[str] | None, response_file: Path | None, spec_file: Path | None) -> tuple[bool, str | None]:
		r: tuple[bool, str | None] = (False, None)
		if subject_kind in ReviewStore.__VALID_KINDS:
			try:
				resp_txt = response_file.read_bytes().decode('utf-8', errors='replace') if None is not response_file and response_file.is_file() else None
				spec_txt = spec_file.read_bytes().decode('utf-8', errors='replace') if None is not spec_file and spec_file.is_file() else None
				target_repo = ReviewStore.__normalize_repo(repo)
				modules = ReviewStore.__collect_modules(repo, files)
				payload = ReviewStore.__build_package_payload(subject_kind, parent_id or '', resp_txt, spec_txt, modules, issue_url, target_repo=target_repo, workspace_root=Path(root).resolve())
				pkg_sha = hashlib.sha256(json_data(payload)).hexdigest()
				cached = ReviewStore.__is_cached(root, merged_idx, payload['subject_sha256'], modules, issue_url=issue_url, target_repo=target_repo, kind=subject_kind, response_text=resp_txt, parent_id=parent_id, roots=idx_roots)
				r = (cached, pkg_sha)
			except (OSError, ValueError):
				r = (False, None)
		return r
	# 2026-12-02 "Add ReviewPackageState lifecycle tracking in ReviewStore": https://github.com/dmitry-ai/harness/issues/519
	# 2026-12-02 "Implement ThrashCircuitState and ArchThrashGate anti-thrashing circuit breaker": https://github.com/dmitry-ai/harness/issues/520
	# 2026-12-05 "Detect fenced JSON verdicts and unblock deadlocked dispatched packages": https://github.com/dmitry-ai/harness/issues/542
	# 2026-12-05 "Scope design findings by worktree and add HALF_OPEN lite recovery": https://github.com/dmitry-ai/harness/issues/547
	# @used-by :meth:`ReviewStore.prepare_package()`
	@staticmethod
	def __register_package_index(root: Path, raw: bytes, pkg_sha: str, payload: dict[str, Any], cached: bool) -> tuple[str, str]:
		# @used-by :meth:`ReviewStore.__register_package_index()`
		def _apply(index: dict[str, Any]) -> tuple[tuple[str, str], bool]:
			guard_err = ThrashCircuitState.check_prepare_allowed(index, parent_id=payload.get('parent_id'), issue_url=payload.get('issue_url'), subject_kind=payload['subject_kind'], pkg_sha=pkg_sha, cached_approval=cached, project_root=root)
			if None is not guard_err:
				raise ValueError(guard_err)
			sk = ReviewPackageState.scope_key(payload.get('parent_id'), payload.get('issue_url'), payload['subject_kind'])
			circ = ThrashCircuitState.get_circuit(index, sk)
			if (not cached) and ThrashCircuitState.TRIPPED_LOCKED == circ.get('state'):
				tk = LiteRecoveryCoordinator.find_eligible_turn_key(root, payload.get('parent_id'), index, sk)
				if None is tk or (not ReviewPackageState.can_enter_recovery(index, pkg_sha)):
					raise ValueError(LiteRecoveryCoordinator.format_tripped_guidance(sk, circ, action='prepare'))
				ThrashCircuitState.begin_lite_recovery(index, sk, turn_key=tk, recovery_package_sha256=pkg_sha)
			pp = project_paths(root, exact_root=True)
			target = write_immutable_bytes(ReviewIndexRepository.arch_dir(root) / 'packages' / f"{payload['subject_kind']}-{payload['subject_sha256'][:16]}-{pkg_sha[:16]}.json", raw, diff_error='Immutable architecture review package differs')
			pkg_rel = target.relative_to(pp.root).as_posix() if target.is_relative_to(pp.root) else target.as_posix()
			# 2026-12-01 "Clear superseded null-issue response findings in ReviewStore.__update_approved_state": https://github.com/dmitry-ai/harness/issues/491
			state = ReviewPackageState.register_package(index, pkg_rel, pkg_sha, payload, cached_approval=cached)
			if cached and ThrashCircuitState.HALF_OPEN == circ.get('state') and pkg_sha == circ.get('recovery_package_sha256') and ReviewPackageState.CACHED == state:
				ThrashCircuitState.complete_cached_recovery(index, sk, pkg_sha)
			return ((pkg_rel, state), True)
		return ReviewIndexRepository.locked_update(root, _apply)
	# @used-by :meth:`ReviewStore.__build_package_payload()`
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
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_abort_dispatch_unblocks_thrash_gate_and_reenters_lifecycle()`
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
	# 2026-12-02 "Implement ThrashCircuitState and ArchThrashGate anti-thrashing circuit breaker": https://github.com/dmitry-ai/harness/issues/520
	# 2026-12-05 "Scope design findings by worktree and add HALF_OPEN lite recovery": https://github.com/dmitry-ai/harness/issues/547
	# @used-by :meth:`Df.Harness.Gate.ArchThrashGate.ArchThrashGate.__check_command()`
	@staticmethod
	def check_prepare_command_thrash(root: Path, parent_id: str | None, *, issue_url: str | None=None, subject_kind: str | None=None, repo: Path | None=None, files: list[str] | None=None, response_file: Path | None=None, spec_file: Path | None=None, bound_lite_turn_key: str | None=None) -> str | None:
		merged_idx, idx_roots = ReviewStore.__merged_index(root)
		cached, pkg_sha = ReviewStore.__probe_command_package(root, merged_idx, idx_roots, parent_id=parent_id, issue_url=issue_url, subject_kind=subject_kind, repo=repo, files=files, response_file=response_file, spec_file=spec_file)
		return None if cached else ThrashCircuitState.check_prepare_allowed(ReviewIndexRepository.load(root), parent_id=parent_id, issue_url=issue_url, subject_kind=subject_kind, pkg_sha=pkg_sha, cached_approval=False, project_root=root, bound_lite_turn_key=bound_lite_turn_key)
	# 2026-12-02 "Implement ThrashCircuitState and ArchThrashGate anti-thrashing circuit breaker": https://github.com/dmitry-ai/harness/issues/520
	# 2026-12-05 "Detect fenced JSON verdicts and unblock deadlocked dispatched packages": https://github.com/dmitry-ai/harness/issues/542
	# 2026-12-05 "Scope design findings by worktree and add HALF_OPEN lite recovery": https://github.com/dmitry-ai/harness/issues/547
	# @used-by :meth:`Df.Harness.Gate.ArchThrashGate.ArchThrashGate.__eval_governed_write()`
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_r3_f1_reverse_cross_repo_and_stale_worktree_write_isolation()`
	@staticmethod
	def check_write_thrash(root: Path, parent_id: str | None, rel_path: str, old_text: str | None, new_text: str | None, *, read_index: dict[str, Any] | None=None, repo_root: Path | None=None, repo_slug: str | None=None, bound_lite_turn_key: str | None=None) -> str | None:
		r = ThrashCircuitState.tripped_write_message(read_index, parent_id, rel_path, repo_root=repo_root, repo_slug=repo_slug, project_root=root, bound_lite_turn_key=bound_lite_turn_key)
		if None is r and (ReviewIndexRepository.index_path(root).is_file() or ((not ThrashCircuitState.is_codec_path(rel_path)) and ThrashCircuitState.is_escape_churn_edit(old_text, new_text))):
			r = ReviewIndexRepository.locked_update(root, lambda idx: ThrashCircuitState.evaluate_write_thrash(idx, parent_id, rel_path, old_text, new_text, repo_root=repo_root, repo_slug=repo_slug, store_root=root, bound_lite_turn_key=bound_lite_turn_key))
		return r
	# 2026-12-01 "Clear superseded null-issue response findings in ReviewStore.__update_approved_state": https://github.com/dmitry-ai/harness/issues/491
	# 2026-12-02 "Add ReviewPackageState lifecycle tracking in ReviewStore": https://github.com/dmitry-ai/harness/issues/519
	# 2026-12-02 "Implement ThrashCircuitState and ArchThrashGate anti-thrashing circuit breaker": https://github.com/dmitry-ai/harness/issues/520
	# @used-by :func:`agent_tools.arch.review_store.inspect_arch_status()`
	# @used-by :meth:`Df.Harness.Arch.ReviewCli.ReviewCli.__exec_arch_check()`
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_review_store_blocks_uncached_prepare_on_dispatched_or_tripped_and_allows_cached()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_abort_dispatch_blocks_cross_package_and_unknown_surface_replay()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_abort_dispatch_refuses_to_discard_valid_needs_changes_verdict()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_abort_dispatch_unblocks_thrash_gate_and_reenters_lifecycle()`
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
		return {'valid': not issues, 'approved_module_count': len(index.get('approved_modules') or {}), 'approved_subject_count': len(index.get('approved_subjects') or {}), 'blocking_findings': blocking, 'dispatched_packages': ReviewPackageState.all_dispatched(index, parent_id=parent_id, issue_url=issue_url), 'tripped_circuits': ThrashCircuitState.tripped_scopes(index, parent_id=parent_id), 'issues': issues, 'approved_modules': index.get('approved_modules') or {}, 'approved_subjects': index.get('approved_subjects') or {}}
	# 2026-12-02 "Implement ThrashCircuitState and ArchThrashGate anti-thrashing circuit breaker": https://github.com/dmitry-ai/harness/issues/520
	# @used-by :meth:`test_arch_cross_issue_design_isolation.CrossIssueDesignIsolationTests.test_04_half_open_lifecycle_pinning_cached_promotion_and_abort()`
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_progress_aware_circuit_allows_monotonic_convergence_and_resets_on_approval()`
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_progress_aware_circuit_trips_on_stall_oscillation_regression_half_open_and_ceiling()`
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_r1_remediation_escape_extraction_worktree_store_and_idempotent_replay()`
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_r3_f2_external_repo_escape_churn_no_untracked_index_and_counter_isolation()`
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_review_store_blocks_uncached_prepare_on_dispatched_or_tripped_and_allows_cached()`
	@staticmethod
	def inspect_thrash_state(root: Path, *, parent_id: str | None=None) -> dict[str, Any]:
		index = ReviewIndexRepository.load(root)
		return {'dispatched_packages': ReviewPackageState.all_dispatched(index, parent_id=parent_id), 'tripped_circuits': ThrashCircuitState.tripped_scopes(index, parent_id=parent_id), 'thrash_circuits': dict(index.get('thrash_circuits') or {}), 'escape_churn': dict(index.get('escape_churn') or {})}
	# 2026-12-02 "Implement ThrashCircuitState and ArchThrashGate anti-thrashing circuit breaker": https://github.com/dmitry-ai/harness/issues/520
	# @used-by :meth:`test_arch_cross_issue_design_isolation.CrossIssueDesignIsolationTests.test_04_half_open_lifecycle_pinning_cached_promotion_and_abort()`
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_arch_thrash_gate_command_blocks_uncached_and_allows_cached_prepare()`
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_r2_f2_crlf_probe_global_cli_flags_and_py_flags()`
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_review_store_blocks_uncached_prepare_on_dispatched_or_tripped_and_allows_cached()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_abort_dispatch_blocks_codex_spoofed_agent_type_on_completed_paths()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_abort_dispatch_blocks_cross_package_and_unknown_surface_replay()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_abort_dispatch_blocks_same_package_consumed_reviewer_replay()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_abort_dispatch_crashed_antigravity_and_codex_fallback_guards()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_abort_dispatch_refuses_to_discard_valid_needs_changes_verdict()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_abort_dispatch_trips_circuit_after_max_consecutive_aborts_and_cli_registers_command()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_abort_dispatch_unblocks_thrash_gate_and_reenters_lifecycle()`
	@staticmethod
	def mark_package_dispatched(root: Path, package_ref: str, *, parent_id: str | None=None) -> dict[str, Any]:
		return ReviewStore.mark_packages_dispatched(root, (package_ref,), parent_id=parent_id)
	# 2026-12-02 "Implement ThrashCircuitState and ArchThrashGate anti-thrashing circuit breaker": https://github.com/dmitry-ai/harness/issues/520
	# 2026-12-05 "Detect fenced JSON verdicts and unblock deadlocked dispatched packages": https://github.com/dmitry-ai/harness/issues/542
	# @used-by :meth:`Df.Harness.Gate.ArchThrashGate.ArchThrashGate.__check_dispatch()`
	# @used-by :meth:`ReviewStore.mark_package_dispatched()`
	@staticmethod
	def mark_packages_dispatched(root: Path, package_refs: Sequence[str], *, parent_id: str | None=None) -> dict[str, Any]:
		r: dict[str, Any] = {'allowed': True, 'package_sha256': None, 'state': None, 'matched_count': 0}
		if ReviewIndexRepository.index_path(root).is_file() and package_refs:
			r = ReviewIndexRepository.locked_update(root, lambda idx: ThrashCircuitState.apply_dispatches(idx, package_refs, parent_id=parent_id))
		return r
	# 2026-12-02 "Implement ThrashCircuitState and ArchThrashGate anti-thrashing circuit breaker": https://github.com/dmitry-ai/harness/issues/520
	# 2026-12-05 "Allow child subagent parent binding in Antigravity ReviewProver": https://github.com/dmitry-ai/harness/issues/549
	# @used-by :func:`agent_tools.arch.review_store.prepare_arch_package()`
	# @used-by :func:`test_arch_finding_supersession.record()`
	# @used-by :meth:`Df.Harness.Arch.ReviewCli.ReviewCli.__exec_arch_prepare()`
	# @used-by :meth:`test_antigravity_child_parent_binding_549.AntigravityChildParentBindingTests.test_01_child_subagent_arch_prepare_and_record_review_roundtrip()`
	# @used-by :meth:`test_antigravity_child_parent_binding_549.AntigravityChildParentBindingTests.test_03_fail_closed_on_foreign_ancestor_mismatched_workspace_cycle_and_empty_top_level()`
	# @used-by :meth:`test_arch_cross_issue_design_isolation.CrossIssueDesignIsolationTests.__trip_design_scope()`
	# @used-by :meth:`test_arch_cross_issue_design_isolation.CrossIssueDesignIsolationTests.test_04_half_open_lifecycle_pinning_cached_promotion_and_abort()`
	# @used-by :meth:`test_arch_finding_supersession.FindingSupersessionTests.test_review_store_collect_modules_preserves_dotfile_and_forwards_rejection_covered_rels()`
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_arch_thrash_gate_command_blocks_uncached_and_allows_cached_prepare()`
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_arch_thrash_gate_invoke_subagent_dispatch_blocking_and_non_arch_ignore()`
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_arch_thrash_gate_write_and_edit_escape_churn_codec_exemption_and_tripped_lock()`
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_progress_aware_circuit_allows_monotonic_convergence_and_resets_on_approval()`
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_progress_aware_circuit_trips_on_stall_oscillation_regression_half_open_and_ceiling()`
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_r1_remediation_escape_extraction_worktree_store_and_idempotent_replay()`
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_r1_remediation_spec_file_cache_idempotent_prepare_chained_cmd_and_multi_pkg_prompt()`
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_r2_f1_f4_atomic_multi_ref_dispatch_nested_v2_and_backtick_sha()`
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_r2_f2_crlf_probe_global_cli_flags_and_py_flags()`
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_r2_f3_stale_worktree_and_cross_repo_write_lock()`
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_r3_f1_reverse_cross_repo_and_stale_worktree_write_isolation()`
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_r3_f2_external_repo_escape_churn_no_untracked_index_and_counter_isolation()`
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_r3_f3_v2_nested_prefix_root_and_write_index_context()`
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_review_store_blocks_uncached_prepare_on_dispatched_or_tripped_and_allows_cached()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.__prepare_design()`
	# @used-by :meth:`test_cross_repo_arch_audit.CrossRepoArchAuditTests.test_arch_role_allows_downward_target_repo_only_and_blocks_ancestors_and_aa()`
	# @used-by :meth:`test_cross_repo_arch_audit.CrossRepoArchAuditTests.test_pre_tool_use_and_verify_staged_scope_receipts_and_findings_by_slug()`
	# @used-by :meth:`test_cross_repo_arch_audit.CrossRepoArchAuditTests.test_pre_tool_use_isolates_foreign_cwd_and_null_issue_receipts()`
	# @used-by :meth:`test_cross_repo_arch_audit.CrossRepoArchAuditTests.test_review_store_scopes_cross_repo_module_cache_and_finding_clearing()`
	# @used-by :meth:`test_df_harness_s11_wave2e_arch.DfHarnessArchWave2eTests.test_enforcement_preserves_gates_and_395_participants()`
	# @used-by :meth:`test_df_harness_s11_wave2e_arch.DfHarnessArchWave2eTests.test_evaluator_checks_response_receipts_and_runner()`
	# @used-by :meth:`test_noncode_audit_false_positives.NonCodeAuditFalsePositivesTests.test_response_unit_digest_ignores_external_host_os_section_with_workspace_root()`
	# @used-by :meth:`test_readonly_arch_triggers_and_provenance.ReadOnlyArchTriggersTests.test_genuine_arch_proposals_stay_significant_and_cached_across_prose_edits()`
	# @used-by :meth:`test_readonly_arch_triggers_and_provenance.ReadOnlyArchTriggersTests.test_r1_f1_f2_f3_f4_f5_spec_bypasses_subheadings_and_doc5_solution_caching()`
	# @used-by :meth:`test_response_unit_digest_specification.ResponseUnitDigestSpecificationTests.test_legacy_flat_doc5_and_non_chimera_lazy_package_extraction()`
	# @used-by :meth:`test_response_unit_digest_specification.ResponseUnitDigestSpecificationTests.test_non_architectural_prose_edits_and_preamble_reuse_approved_receipt()`
	# @used-by :meth:`test_review_package_state.ReviewPackageStateTests.test_cached_approval_persists_terminal_cached_state_without_deadlock()`
	# @used-by :meth:`test_review_package_state.ReviewPackageStateTests.test_full_lifecycle_frozen_dispatched_recorded_and_inspect_status()`
	# @used-by :meth:`test_review_package_state.ReviewPackageStateTests.test_reprepare_preserves_dispatched_and_recorded_unless_superseded_by_cached()`
	# @used-by :meth:`test_review_package_state.ReviewPackageStateTests.test_scope_key_and_pending_dispatched_isolation()`
	# @used-by :meth:`test_review_package_state.ReviewPackageStateTests.test_terminal_recorded_and_cached_invariants_in_register_package()`
	@staticmethod
	def prepare_package(root: Path, parent_id: str, *, kind: str, response_text: str | None=None, spec_text: str | None=None, repo: Path | None=None, files: list[str] | None=None, issue_url: str | None=None, platform: str | None=None, instance: str | None=None, backend: Path | None=None) -> dict[str, Any]:
		if kind not in ReviewStore.__VALID_KINDS:
			raise ValueError(f'Unsupported architecture review subject kind: {kind}')
		ParentBindingSpecification.validate_if_present(root, parent_id, platform=platform, instance=instance, backend=backend, role='ARCH')
		target_repo = ReviewStore.__normalize_repo(repo)
		modules = ReviewStore.__collect_modules(repo, files)
		payload = ReviewStore.__build_package_payload(kind, parent_id, response_text, spec_text, modules, issue_url, target_repo=target_repo, workspace_root=Path(root).resolve())
		raw = json_data(payload)
		pkg_sha = hashlib.sha256(raw).hexdigest()
		subj_sha = payload['subject_sha256']
		# 2026-12-02 "Implement ResponseUnitDigestSpecification for granular response receipt caching": https://github.com/dmitry-ai/harness/issues/514
		merged_idx, idx_roots = ReviewStore.__merged_index(root)
		cached = ReviewStore.__is_cached(root, merged_idx, subj_sha, modules, issue_url=issue_url, target_repo=target_repo, kind=kind, response_text=response_text, parent_id=parent_id, roots=idx_roots)
		# 2026-12-02 "Add ReviewPackageState lifecycle tracking in ReviewStore": https://github.com/dmitry-ai/harness/issues/519
		pkg_rel, pkg_state = ReviewStore.__register_package_index(root, raw, pkg_sha, payload, cached)
		return {'valid': True, 'package': pkg_rel, 'package_sha256': pkg_sha, 'subject_kind': kind, 'subject_sha256': subj_sha, 'cached_approval': cached, 'package_state': pkg_state, 'module_hashes': payload['module_hashes']}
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
	# @used-by :func:`test_arch_finding_supersession.record()`
	# @used-by :func:`test_arch_thrash_circuit_breaker._record_verdict()`
	# @used-by :func:`test_arch_thrash_circuit_breaker._record_verdict_specs()`
	# @used-by :func:`test_cross_repo_arch_audit._record()`
	# @used-by :func:`test_review_package_state._record_verdict()`
	# @used-by :meth:`Df.Harness.Arch.ReviewCli.ReviewCli.__exec_arch_record_review()`
	# @used-by :meth:`test_antigravity_child_parent_binding_549.AntigravityChildParentBindingTests.test_01_child_subagent_arch_prepare_and_record_review_roundtrip()`
	# @used-by :meth:`test_arch_cross_issue_design_isolation.CrossIssueDesignIsolationTests.__record()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_abort_dispatch_blocks_same_package_consumed_reviewer_replay()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_abort_dispatch_unblocks_thrash_gate_and_reenters_lifecycle()`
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
		cached, open_f = ReviewStore.__persist_review_index(self.__root, pkg, verdict, {'review_id': rev_id, 'parent_id': parent_id, 'reviewer_id': reviewer_id, 'package': pkg_rel, 'package_sha256': pkg_sha, 'verdict': v_rel, 'verdict_sha256': v_sha, 'result': verdict['result'], 'subject_kind': pkg['subject_kind'], 'subject_sha256': pkg['subject_sha256'], 'recorded_at': rec_at})
		return {'valid': True, 'review_id': rev_id, 'result': verdict['result'], 'verdict': v_rel, 'verdict_sha256': v_sha, 'package': pkg_rel, 'package_sha256': pkg_sha, 'cached_modules': cached, 'open_findings': open_f, 'native_proof': proof.get('proof')}
