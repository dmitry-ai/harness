# 2026-12-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-02 "Implement ThrashCircuitState and ArchThrashGate anti-thrashing circuit breaker": https://github.com/dmitry-ai/harness/issues/520
from __future__ import annotations
from collections.abc import Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
# 2026-12-05 "Detect fenced JSON verdicts and unblock deadlocked dispatched packages": https://github.com/dmitry-ai/harness/issues/542
from Df.Harness.Arch.EscapeChurnTracker import EscapeChurnTracker
from Df.Harness.Arch.RepoReceiptSpecification import RepoReceiptSpecification
from Df.Harness.Arch.ReviewPackageState import ReviewPackageState
class ThrashCircuitState:
	# 2026-12-05 "Detect fenced JSON verdicts and unblock deadlocked dispatched packages": https://github.com/dmitry-ai/harness/issues/542
	MAX_CONSECUTIVE_ABORTS = 2
	MAX_CONSECUTIVE_ESCAPE_EDITS = EscapeChurnTracker.MAX_CONSECUTIVE_ESCAPE_EDITS
	MAX_CONSECUTIVE_REJECTIONS = 2
	OPEN = 'OPEN'
	TRIPPED_LOCKED = 'TRIPPED_LOCKED'
	VALID_STATES = frozenset({OPEN, TRIPPED_LOCKED, 'WARN_1'})
	WARN_1 = 'WARN_1'
	__VERDICT_TRANSITIONS: dict[str, dict[str, str]] = {
		OPEN: {'approved': OPEN, 'needs_changes': WARN_1},
		TRIPPED_LOCKED: {'approved': OPEN, 'needs_changes': TRIPPED_LOCKED},
		WARN_1: {'approved': OPEN, 'needs_changes': TRIPPED_LOCKED},
	}
	# @used-by :meth:`ThrashCircuitState.merge_scoped_index()`
	# @used-by :meth:`ThrashCircuitState.package_matches_repo()`
	# @used-by :meth:`ThrashCircuitState.repo_scope_id()`
	# @used-by :meth:`ThrashCircuitState.tripped_scope_for_file()`
	# @used-by :meth:`ThrashCircuitState.tripped_scopes()`
	@staticmethod
	def __norm(value: Any) -> str:
		return str(value or '').strip().lower()
	# @used-by :meth:`ThrashCircuitState.tripped_scope_for_file()`
	@staticmethod
	def __norm_path(value: Any) -> str:
		return str(value or '').strip().replace('\\', '/').lstrip('./')
	# @used-by :meth:`ThrashCircuitState.apply_dispatches()`
	@staticmethod
	def __resolve_dispatch_targets(index: dict[str, Any], package_refs: Sequence[str]) -> tuple[list[tuple[str, dict[str, Any]]], list[tuple[str, dict[str, Any]]]]:
		seen: set[str] = set()
		active: list[tuple[str, dict[str, Any]]] = []
		terminal: list[tuple[str, dict[str, Any]]] = []
		for ref in package_refs:
			found = ReviewPackageState.find_package(index, ref)
			if None is found or found[0] in seen:
				continue
			seen.add(found[0])
			if found[1].get('state') in (ReviewPackageState.RECORDED, ReviewPackageState.CACHED):
				terminal.append(found)
			else:
				active.append(found)
		return (active, terminal)
	# @used-by :meth:`ThrashCircuitState.record_abort()`
	# @used-by :meth:`ThrashCircuitState.record_verdict()`
	# @used-by :meth:`ThrashCircuitState.reset_scope()`
	@staticmethod
	def __utc_now() -> str:
		return datetime.now(timezone.utc).isoformat()
	# @used-by :meth:`ThrashCircuitState.apply_dispatches()`
	@staticmethod
	def __validate_active_dispatches(index: dict[str, Any], active: list[tuple[str, dict[str, Any]]], parent_id: str | None) -> tuple[str, dict[str, Any], str] | None:
		r: tuple[str, dict[str, Any], str] | None = None
		seen_scopes: dict[str, str] = {}
		for pkg_sha, entry in active:
			sk = ReviewPackageState.scope_key(entry.get('parent_id') or parent_id, entry.get('issue_url'), entry.get('subject_kind'))
			if sk in seen_scopes:
				r = (pkg_sha, entry, f'ARCH-THRASH-GATE: Prompt references multiple active packages in scope "{sk}"; dispatch one frozen package at a time.')
				break
			seen_scopes[sk] = pkg_sha
			err = ThrashCircuitState.check_dispatch_allowed(index, pkg_sha, entry, parent_id=parent_id)
			if None is not err:
				r = (pkg_sha, entry, err)
				break
		return r
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.mark_packages_dispatched()`
	@staticmethod
	def apply_dispatches(index: dict[str, Any], package_refs: Sequence[str], *, parent_id: str | None=None) -> tuple[dict[str, Any], bool]:
		active, terminal = ThrashCircuitState.__resolve_dispatch_targets(index, package_refs)
		total = len(active) + len(terminal)
		if active:
			fail = ThrashCircuitState.__validate_active_dispatches(index, active, parent_id)
			if None is not fail:
				r: tuple[dict[str, Any], bool] = ({'allowed': False, 'package_sha256': fail[0], 'state': fail[1].get('state'), 'reason': fail[2], 'matched_count': total}, False)
			else:
				mutated = any([None is not ReviewPackageState.mark_dispatched(index, sha) for sha, _ in active])
				r = ({'allowed': True, 'package_sha256': active[0][0], 'state': active[0][1].get('state'), 'matched_count': total}, mutated)
		elif terminal:
			fail_t = next(((sha, ent, err) for sha, ent in terminal if None is not (err := ThrashCircuitState.check_dispatch_allowed(index, sha, ent, parent_id=parent_id))), None)
			r = ({'allowed': False, 'package_sha256': fail_t[0], 'state': fail_t[1].get('state'), 'reason': fail_t[2], 'matched_count': total}, False) if None is not fail_t else ({'allowed': True, 'package_sha256': terminal[0][0], 'state': terminal[0][1].get('state'), 'matched_count': total}, False)
		else:
			r = ({'allowed': True, 'package_sha256': None, 'state': None, 'matched_count': 0}, False)
		return r
	# @used-by :meth:`ThrashCircuitState.evaluate_write_thrash()`
	# @used-by :meth:`ThrashCircuitState.package_matches_repo()`
	# @used-by :meth:`ThrashCircuitState.repo_scope_id()`
	# @used-by :meth:`ThrashCircuitState.resolve_repo_slug()`
	@staticmethod
	def canonical_repo_root(repo: Path) -> Path:
		res = Path(repo).resolve()
		if 3 < len(res.parents) and 'worktrees' == res.parent.name and 'data' == res.parents[1].name:
			r = res.parents[4] if 4 < len(res.parents) and '_' == res.parents[3].name else res.parents[3]
		else:
			r = res.parents[3] if 4 <= len(res.parts) and ('\u2c0f', '\u227b', '\u2655', '\u26ef') == res.parts[-4:] else res
		return r
	# @used-by :meth:`ThrashCircuitState.__validate_active_dispatches()`
	# @used-by :meth:`ThrashCircuitState.apply_dispatches()`
	@staticmethod
	def check_dispatch_allowed(index: dict[str, Any], pkg_sha: str, entry: dict[str, Any], *, parent_id: str | None=None) -> str | None:
		eff_parent = entry.get('parent_id') or parent_id
		iss, kind = (entry.get('issue_url'), entry.get('subject_kind'))
		sk = ReviewPackageState.scope_key(eff_parent, iss, kind)
		pending = ReviewPackageState.pending_dispatched(index, parent_id=eff_parent, issue_url=iss, subject_kind=kind, exclude_pkg_sha=pkg_sha)
		if ThrashCircuitState.is_tripped(index, sk):
			r: str | None = f'ARCH-THRASH-GATE: Cannot dispatch arch-auditor for scope "{sk}" while ThrashCircuitState == {ThrashCircuitState.TRIPPED_LOCKED}; redesign from scratch, save continuation.md and finalize with --blocked-report, or ask the user for one-shot lite mode.'
		elif pending:
			names = ', '.join((str(p.get('package') or p.get('package_sha256') or '') for p in pending[:3]))
			r = f'ARCH-THRASH-GATE: Duplicate arch-auditor dispatch blocked while earlier package(s) ({names}) remain dispatched in scope "{sk}"; record the prior verdict via harness.py arch-record-review first.'
		else:
			r = None
		return r
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__register_package_index()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.check_prepare_command_thrash()`
	@staticmethod
	def check_prepare_allowed(index: dict[str, Any], *, parent_id: str | None, issue_url: str | None, subject_kind: str | None, pkg_sha: str | None, cached_approval: bool) -> str | None:
		r: str | None = None
		if not cached_approval:
			pending = ReviewPackageState.pending_dispatched(index, parent_id=parent_id, issue_url=issue_url, subject_kind=subject_kind, exclude_pkg_sha=pkg_sha)
			sk = ReviewPackageState.scope_key(parent_id, issue_url, subject_kind)
			if pending:
				names = ', '.join((str(p.get('package') or p.get('package_sha256') or '') for p in pending[:3]))
				r = f'ARCH-THRASH-GATE: Unrecorded dispatched architecture package(s) in scope "{sk}" ({names}); call harness.py arch-record-review before freezing a new uncached package.'
			elif ThrashCircuitState.is_tripped(index, sk):
				# 2026-12-05 "Detect fenced JSON verdicts and unblock deadlocked dispatched packages": https://github.com/dmitry-ai/harness/issues/542
				circ = ThrashCircuitState.get_circuit(index, sk)
				if 'consecutive_aborted_dispatches' == circ.get('tripped_reason'):
					cnt = int(circ.get('consecutive_aborts') or (ThrashCircuitState.MAX_CONSECUTIVE_ABORTS + 1))
					r = f'ARCH-THRASH-GATE: ThrashCircuitState == {ThrashCircuitState.TRIPPED_LOCKED} for scope "{sk}" after {cnt} consecutive aborted dispatches; stop retrying, redesign from scratch, save continuation.md and finalize with --blocked-report, or ask the user for one-shot lite mode.'
				else:
					cnt = int(circ.get('consecutive_rejections') or ThrashCircuitState.MAX_CONSECUTIVE_REJECTIONS)
					r = f'ARCH-THRASH-GATE: ThrashCircuitState == {ThrashCircuitState.TRIPPED_LOCKED} for scope "{sk}" after {cnt} consecutive needs_changes verdicts; stop retrying, redesign from scratch, save continuation.md and finalize with --blocked-report, or ask the user for one-shot lite mode.'
		return r
	# 2026-12-05 "Detect fenced JSON verdicts and unblock deadlocked dispatched packages": https://github.com/dmitry-ai/harness/issues/542
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_r3_f2_external_repo_escape_churn_no_untracked_index_and_counter_isolation()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_abort_dispatch_trips_circuit_after_max_consecutive_aborts_and_cli_registers_command()`
	@staticmethod
	def escape_key(parent_id: str | None, rel_path: str, *, repo_scope: str | None=None) -> str:
		return EscapeChurnTracker.escape_key(parent_id, rel_path, repo_scope=repo_scope)
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.check_write_thrash()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_abort_dispatch_trips_circuit_after_max_consecutive_aborts_and_cli_registers_command()`
	@staticmethod
	def evaluate_write_thrash(index: dict[str, Any], parent_id: str | None, rel_path: str, old_text: str | None, new_text: str | None, *, repo_root: Path | None=None, repo_slug: str | None=None, store_root: Path | None=None) -> tuple[str | None, bool]:
		cross = None is not store_root and None is not repo_root and ThrashCircuitState.canonical_repo_root(store_root).as_posix().casefold() != ThrashCircuitState.canonical_repo_root(repo_root).as_posix().casefold()
		msg = ThrashCircuitState.tripped_write_message(index, parent_id, rel_path, repo_root=repo_root, repo_slug=repo_slug, cross_repo=cross)
		if None is not msg:
			r: tuple[str | None, bool] = (msg, False)
		elif EscapeChurnTracker.is_codec_path(rel_path):
			r = (None, False)
		else:
			r = EscapeChurnTracker.evaluate_escape_churn(index, parent_id, rel_path, old_text, new_text, repo_scope=ThrashCircuitState.repo_scope_id(repo_root, repo_slug))
		return r
	# @used-by :meth:`ThrashCircuitState.check_prepare_allowed()`
	# @used-by :meth:`ThrashCircuitState.is_tripped()`
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_thrash_circuit_state_transitions_scope_isolation_and_escape_detection()`
	@staticmethod
	def get_circuit(index: dict[str, Any], scope_key: str) -> dict[str, Any]:
		circuits = index.get('thrash_circuits') if isinstance(index, dict) else None
		entry = circuits.get(scope_key) if isinstance(circuits, dict) else None
		return dict(entry) if isinstance(entry, dict) else {'state': ThrashCircuitState.OPEN, 'consecutive_rejections': 0, 'consecutive_aborts': 0}
	# 2026-12-05 "Detect fenced JSON verdicts and unblock deadlocked dispatched packages": https://github.com/dmitry-ai/harness/issues/542
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.check_write_thrash()`
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_thrash_circuit_state_transitions_scope_isolation_and_escape_detection()`
	@staticmethod
	def is_codec_path(rel_path: str) -> bool:
		return EscapeChurnTracker.is_codec_path(rel_path)
	# 2026-12-05 "Detect fenced JSON verdicts and unblock deadlocked dispatched packages": https://github.com/dmitry-ai/harness/issues/542
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.check_write_thrash()`
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_r1_remediation_escape_extraction_worktree_store_and_idempotent_replay()`
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_thrash_circuit_state_transitions_scope_isolation_and_escape_detection()`
	@staticmethod
	def is_escape_churn_edit(old_text: str | None, new_text: str | None) -> bool:
		return EscapeChurnTracker.is_escape_churn_edit(old_text, new_text)
	# 2026-12-05 "Detect fenced JSON verdicts and unblock deadlocked dispatched packages": https://github.com/dmitry-ai/harness/issues/542
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_record_review_rejects_fenced_json_input_with_clear_error()`
	@staticmethod
	def is_escape_extraction_edit(old_text: str | None, new_text: str | None) -> bool:
		return EscapeChurnTracker.is_escape_extraction_edit(old_text, new_text)
	# @used-by :meth:`ThrashCircuitState.check_dispatch_allowed()`
	# @used-by :meth:`ThrashCircuitState.check_prepare_allowed()`
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_thrash_circuit_state_transitions_scope_isolation_and_escape_detection()`
	@staticmethod
	def is_tripped(index: dict[str, Any], scope_key: str) -> bool:
		return ThrashCircuitState.TRIPPED_LOCKED == ThrashCircuitState.get_circuit(index, scope_key).get('state')
	# @used-by :meth:`Df.Harness.Gate.ArchThrashGate.ArchThrashGate.__load_scoped_thrash_index()`
	@staticmethod
	def merge_scoped_index(merged: dict[str, Any], data: dict[str, Any], repo_root: Path | None, *, repo_slug: str | None=None, cross_repo: bool=False) -> None:
		eff_slug = ThrashCircuitState.__norm(repo_slug) or ThrashCircuitState.resolve_repo_slug(repo_root) or ''
		kept_scopes: set[str] = set()
		for sha, entry in (data.get('packages') or {}).items():
			if isinstance(entry, dict) and ThrashCircuitState.package_matches_repo(entry, repo_root, repo_slug=eff_slug, cross_repo=cross_repo):
				merged['packages'][sha] = entry
				kept_scopes.add(str(entry.get('scope_key') or ReviewPackageState.scope_key(entry.get('parent_id'), entry.get('issue_url'), entry.get('subject_kind'))))
		for sk, circ in (data.get('thrash_circuits') or {}).items():
			if sk in kept_scopes:
				merged['thrash_circuits'][sk] = circ
	# @used-by :meth:`ThrashCircuitState.merge_scoped_index()`
	# @used-by :meth:`ThrashCircuitState.tripped_scope_for_file()`
	@staticmethod
	def package_matches_repo(entry: dict[str, Any], repo_root: Path | None, *, repo_slug: str | None=None, cross_repo: bool=False) -> bool:
		t_raw = str(entry.get('target_repo') or '').strip()
		e_repo = ThrashCircuitState.canonical_repo_root(Path(t_raw)).as_posix().casefold() if t_raw else None
		c_repo = ThrashCircuitState.canonical_repo_root(repo_root).as_posix().casefold() if None is not repo_root else None
		e_slug = RepoReceiptSpecification.issue_slug(entry.get('issue_url'))
		c_slug = ThrashCircuitState.__norm(repo_slug) or (ThrashCircuitState.resolve_repo_slug(repo_root) if None is repo_slug else None)
		if (None is not c_repo and e_repo == c_repo) or (None is not c_slug and e_slug == c_slug):
			r = True
		elif cross_repo:
			r = False
		else:
			r = (None is c_repo or None is e_repo or e_repo == c_repo) and (None is c_slug or None is e_slug or e_slug == c_slug)
		return r
	# 2026-12-05 "Detect fenced JSON verdicts and unblock deadlocked dispatched packages": https://github.com/dmitry-ai/harness/issues/542
	# @used-by :meth:`Df.Harness.Arch.DispatchAborter.DispatchAborter.__commit_abort()`
	@staticmethod
	def record_abort(index: dict[str, Any], scope_key: str, *, reviewer_id: str | None=None, package_sha256: str | None=None, aborted_at: str | None=None) -> dict[str, Any]:
		circuits = index.setdefault('thrash_circuits', {})
		prev = circuits.get(scope_key) if isinstance(circuits.get(scope_key), dict) else {}
		cur_state = str(prev.get('state') or ThrashCircuitState.OPEN)
		rej_cnt = int(prev.get('consecutive_rejections') or 0)
		ab_cnt = int(prev.get('consecutive_aborts') or 0) + 1
		tripped_now = ThrashCircuitState.MAX_CONSECUTIVE_ABORTS < ab_cnt
		next_state = ThrashCircuitState.TRIPPED_LOCKED if (ThrashCircuitState.TRIPPED_LOCKED == cur_state or tripped_now) else cur_state
		reason_extra = {'tripped_reason': str(prev.get('tripped_reason') or 'consecutive_aborted_dispatches')} if ThrashCircuitState.TRIPPED_LOCKED == next_state else {}
		entry = {**prev, 'scope_key': scope_key, 'state': next_state, 'consecutive_rejections': rej_cnt, 'consecutive_aborts': ab_cnt, 'last_abort_reviewer_id': reviewer_id, 'last_abort_package_sha256': package_sha256, 'updated_at': aborted_at or ThrashCircuitState.__utc_now(), **reason_extra}
		circuits[scope_key] = entry
		return entry
	# 2026-12-05 "Detect fenced JSON verdicts and unblock deadlocked dispatched packages": https://github.com/dmitry-ai/harness/issues/542
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_thrash_circuit_state_transitions_scope_isolation_and_escape_detection()`
	@staticmethod
	def record_file_edit(index: dict[str, Any], parent_id: str | None, rel_path: str, is_escape_edit: bool, *, reset_tripped: bool=False, updated_at: str | None=None, repo_scope: str | None=None) -> dict[str, Any]:
		return EscapeChurnTracker.record_file_edit(index, parent_id, rel_path, is_escape_edit, reset_tripped=reset_tripped, updated_at=updated_at, repo_scope=repo_scope)
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__persist_review_index()`
	@staticmethod
	def record_review_transition(index: dict[str, Any], pkg: dict[str, Any], verdict: dict[str, Any], rev_entry: dict[str, Any]) -> bool:
		reviews = index.setdefault('reviews', [])
		dup = any((isinstance(r, dict) and r.get('review_id') == rev_entry['review_id'] and r.get('package_sha256') == rev_entry['package_sha256'] for r in reviews))
		if not dup:
			reviews.append(rev_entry)
			ReviewPackageState.mark_recorded(index, rev_entry['package_sha256'], result=verdict['result'], review_id=rev_entry['review_id'], recorded_at=rev_entry['recorded_at'])
			scope = ReviewPackageState.scope_key(rev_entry.get('parent_id') or pkg.get('parent_id'), pkg.get('issue_url'), pkg.get('subject_kind'))
			ThrashCircuitState.record_verdict(index, scope, verdict['result'], review_id=rev_entry['review_id'], package_sha256=rev_entry['package_sha256'], recorded_at=rev_entry['recorded_at'])
		return dup
	# @used-by :meth:`ThrashCircuitState.record_review_transition()`
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_thrash_circuit_state_transitions_scope_isolation_and_escape_detection()`
	@staticmethod
	def record_verdict(index: dict[str, Any], scope_key: str, result: str, *, review_id: str | None=None, package_sha256: str | None=None, recorded_at: str | None=None) -> dict[str, Any]:
		circuits = index.setdefault('thrash_circuits', {})
		prev = circuits.get(scope_key) if isinstance(circuits.get(scope_key), dict) else {}
		if review_id and package_sha256 and prev.get('last_review_id') == review_id and prev.get('last_package_sha256') == package_sha256:
			entry: dict[str, Any] = dict(prev)
		else:
			cur_state = str(prev.get('state') or ThrashCircuitState.OPEN)
			stamp = recorded_at or ThrashCircuitState.__utc_now()
			# 2026-12-05 "Detect fenced JSON verdicts and unblock deadlocked dispatched packages": https://github.com/dmitry-ai/harness/issues/542
			if 'approved' == result:
				next_state = ThrashCircuitState.__VERDICT_TRANSITIONS.get(cur_state, {}).get('approved', ThrashCircuitState.OPEN)
				entry = {'scope_key': scope_key, 'state': next_state, 'consecutive_rejections': 0, 'consecutive_aborts': 0, 'last_result': 'approved', 'last_review_id': review_id, 'last_package_sha256': package_sha256, 'updated_at': stamp}
			else:
				cnt = int(prev.get('consecutive_rejections') or 0) + 1
				ab_cnt = int(prev.get('consecutive_aborts') or 0)
				next_state = ThrashCircuitState.TRIPPED_LOCKED if ThrashCircuitState.MAX_CONSECUTIVE_REJECTIONS <= cnt else ThrashCircuitState.__VERDICT_TRANSITIONS.get(cur_state, {}).get('needs_changes', ThrashCircuitState.WARN_1)
				reason = str(prev.get('tripped_reason') or 'consecutive_needs_changes') if ThrashCircuitState.TRIPPED_LOCKED == cur_state else 'consecutive_needs_changes'
				entry = {'scope_key': scope_key, 'state': next_state, 'consecutive_rejections': cnt, 'consecutive_aborts': ab_cnt, 'last_result': result, 'last_review_id': review_id, 'last_package_sha256': package_sha256, 'updated_at': stamp, **({'tripped_reason': reason} if ThrashCircuitState.TRIPPED_LOCKED == next_state else {})}
			circuits[scope_key] = entry
		return entry
	# @used-by :meth:`ThrashCircuitState.evaluate_write_thrash()`
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_r3_f2_external_repo_escape_churn_no_untracked_index_and_counter_isolation()`
	@staticmethod
	def repo_scope_id(repo_root: Path | None, repo_slug: str | None=None) -> str | None:
		r = ThrashCircuitState.__norm(repo_slug) or ThrashCircuitState.resolve_repo_slug(repo_root)
		return r if None is not r else (ThrashCircuitState.canonical_repo_root(repo_root).as_posix().casefold() if None is not repo_root else None)
	# @used-by :func:`test_arch_finding_supersession.reset_thrash()`
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_review_store_blocks_uncached_prepare_on_dispatched_or_tripped_and_allows_cached()`
	@staticmethod
	def reset_scope(index: dict[str, Any], scope_key: str, *, reason: str='', updated_at: str | None=None) -> dict[str, Any]:
		circuits = index.setdefault('thrash_circuits', {})
		# 2026-12-05 "Detect fenced JSON verdicts and unblock deadlocked dispatched packages": https://github.com/dmitry-ai/harness/issues/542
		entry: dict[str, Any] = {'scope_key': scope_key, 'state': ThrashCircuitState.OPEN, 'consecutive_rejections': 0, 'consecutive_aborts': 0, 'updated_at': updated_at or ThrashCircuitState.__utc_now()}
		if reason:
			entry['reset_reason'] = reason
		circuits[scope_key] = entry
		return entry
	# @used-by :meth:`Df.Harness.Gate.ArchThrashGate.ArchThrashGate.__check_write()`
	# @used-by :meth:`ThrashCircuitState.merge_scoped_index()`
	# @used-by :meth:`ThrashCircuitState.package_matches_repo()`
	# @used-by :meth:`ThrashCircuitState.repo_scope_id()`
	# @used-by :meth:`ThrashCircuitState.tripped_scope_for_file()`
	@staticmethod
	def resolve_repo_slug(repo_root: Path | None) -> str | None:
		r = RepoReceiptSpecification.repo_slug(repo_root) if None is not repo_root else None
		if None is r and None is not repo_root:
			canon = ThrashCircuitState.canonical_repo_root(repo_root)
			r = RepoReceiptSpecification.repo_slug(canon) if canon != Path(repo_root).resolve() else None
		return r
	# @used-by :meth:`ThrashCircuitState.tripped_write_message()`
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_r1_remediation_escape_extraction_worktree_store_and_idempotent_replay()`
	@staticmethod
	def tripped_scope_for_file(index: dict[str, Any], parent_id: str | None, rel_path: str, *, repo_root: Path | None=None, repo_slug: str | None=None, cross_repo: bool=False) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		tripped = {t['scope_key']: t for t in ThrashCircuitState.tripped_scopes(index, parent_id=parent_id)} if ThrashCircuitState.__norm(parent_id) else {}
		if tripped:
			norm_rel = ThrashCircuitState.__norm_path(rel_path).lower()
			eff_slug = ThrashCircuitState.__norm(repo_slug) or ThrashCircuitState.resolve_repo_slug(repo_root) or ''
			pkgs = index.get('packages') if isinstance(index, dict) else None
			for entry in (pkgs.values() if isinstance(pkgs, dict) else ()):
				if not isinstance(entry, dict) or (not ThrashCircuitState.package_matches_repo(entry, repo_root, repo_slug=eff_slug, cross_repo=cross_repo)):
					continue
				sk = str(entry.get('scope_key') or ReviewPackageState.scope_key(entry.get('parent_id'), entry.get('issue_url'), entry.get('subject_kind')))
				mod_keys = {ThrashCircuitState.__norm_path(k).lower() for k in (entry.get('module_hashes') or {}).keys()}
				if sk in tripped and norm_rel in mod_keys:
					r = tripped[sk]
					break
		return r
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.inspect_status()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.inspect_thrash_state()`
	# @used-by :meth:`ThrashCircuitState.tripped_scope_for_file()`
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_thrash_circuit_state_transitions_scope_isolation_and_escape_detection()`
	@staticmethod
	def tripped_scopes(index: dict[str, Any], *, parent_id: str | None=None) -> list[dict[str, Any]]:
		circuits = index.get('thrash_circuits') if isinstance(index, dict) else None
		pid = None if None is parent_id else ThrashCircuitState.__norm(parent_id)
		out: list[dict[str, Any]] = []
		for sk, entry in (circuits.items() if isinstance(circuits, dict) else ()):
			if isinstance(entry, dict) and ThrashCircuitState.TRIPPED_LOCKED == entry.get('state') and (None is pid or str(sk).startswith(f'{pid}::')):
				out.append({**entry, 'scope_key': str(sk)})
		return sorted(out, key=lambda it: (str(it.get('updated_at') or ''), str(it.get('scope_key') or '')))
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.check_write_thrash()`
	# @used-by :meth:`ThrashCircuitState.evaluate_write_thrash()`
	@staticmethod
	def tripped_write_message(index: dict[str, Any] | None, parent_id: str | None, rel_path: str, *, repo_root: Path | None=None, repo_slug: str | None=None, cross_repo: bool=False) -> str | None:
		tripped = ThrashCircuitState.tripped_scope_for_file(index, parent_id, rel_path, repo_root=repo_root, repo_slug=repo_slug, cross_repo=cross_repo) if isinstance(index, dict) else None
		sk = tripped['scope_key'] if None is not tripped else None
		return f'ARCH-THRASH-GATE: Editing "{rel_path}" is blocked because ThrashCircuitState == {ThrashCircuitState.TRIPPED_LOCKED} for scope "{sk}"; redesign from scratch, save continuation.md and finalize with --blocked-report, or ask the user for one-shot lite mode.' if None is not sk else None
