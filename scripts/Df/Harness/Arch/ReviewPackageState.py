# 2026-12-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-02 "Add ReviewPackageState lifecycle tracking in ReviewStore": https://github.com/dmitry-ai/harness/issues/519
from __future__ import annotations
from datetime import datetime, timezone
from typing import Any
class ReviewPackageState:
	# 2026-12-05 "Detect fenced JSON verdicts and unblock deadlocked dispatched packages": https://github.com/dmitry-ai/harness/issues/542
	ABORTED = 'aborted'
	CACHED = 'cached'
	DISPATCHED = 'dispatched'
	FROZEN = 'frozen'
	RECORDED = 'recorded'
	VALID_STATES = frozenset({ABORTED, CACHED, DISPATCHED, FROZEN, RECORDED})
	__TRANSITIONS: dict[str, frozenset[str]] = {
		ABORTED: frozenset({CACHED, DISPATCHED, FROZEN, RECORDED}),
		CACHED: frozenset(),
		DISPATCHED: frozenset({ABORTED, CACHED, RECORDED}),
		FROZEN: frozenset({CACHED, DISPATCHED, RECORDED}),
		RECORDED: frozenset(),
	}
	# @used-by :meth:`ReviewPackageState.mark_aborted()`
	# @used-by :meth:`ReviewPackageState.mark_dispatched()`
	# @used-by :meth:`ReviewPackageState.mark_recorded()`
	# @used-by :meth:`ReviewPackageState.register_package()`
	@staticmethod
	def __can_transition(current: Any, target: str) -> bool:
		cur = ReviewPackageState.FROZEN if None is current else str(current)
		return target in ReviewPackageState.__TRANSITIONS.get(cur, frozenset())
	# @used-by :meth:`ReviewPackageState.__to_dispatched_item()`
	# @used-by :meth:`ReviewPackageState.pending_dispatched()`
	@staticmethod
	def __entry_scope_key(entry: dict[str, Any]) -> str:
		raw = entry.get('scope_key')
		return str(raw) if raw else ReviewPackageState.scope_key(entry.get('parent_id'), entry.get('issue_url'), entry.get('subject_kind'))
	# @used-by :meth:`ReviewPackageState.can_enter_recovery()`
	# @used-by :meth:`ReviewPackageState.is_active_recovery()`
	# @used-by :meth:`ReviewPackageState.mark_aborted()`
	# @used-by :meth:`ReviewPackageState.mark_recorded()`
	@staticmethod
	def __lookup_package(index: Any, pkg_sha: str) -> dict[str, Any] | None:
		pkgs = index.get('packages') if isinstance(index, dict) else None
		entry = pkgs.get(pkg_sha) if isinstance(pkgs, dict) else None
		return entry if isinstance(entry, dict) else None
	# @used-by :meth:`ReviewPackageState.all_dispatched()`
	@staticmethod
	def __matches_filter(entry: dict[str, Any], pid: str | None, iss: str | None) -> bool:
		ok_pid = None is pid or ReviewPackageState.__norm(entry.get('parent_id')) == pid
		ok_iss = None is iss or ReviewPackageState.__norm_issue(entry.get('issue_url')) == iss
		return ok_pid and ok_iss
	# 2026-12-02 "Implement ThrashCircuitState and ArchThrashGate anti-thrashing circuit breaker": https://github.com/dmitry-ai/harness/issues/520
	# @used-by :meth:`ReviewPackageState.find_package()`
	# @used-by :meth:`ReviewPackageState.mark_dispatched()`
	@staticmethod
	def __matches_ref(pkg_sha: str, entry: dict[str, Any], norm_ref: str) -> bool:
		marker = 'arch-reviews/packages/'
		ref_low = norm_ref.lower()
		pkg_rel = ReviewPackageState.__norm_path(entry.get('package')).lower()
		ref_tail = ref_low[ref_low.rfind(marker):] if marker in ref_low else ''
		pkg_tail = pkg_rel[pkg_rel.rfind(marker):] if marker in pkg_rel else ''
		by_tail = bool(ref_tail and pkg_tail and ref_tail == pkg_tail)
		return ref_low == pkg_sha.lower() or (bool(pkg_rel) and (ref_low == pkg_rel or ref_low.endswith('/' + pkg_rel) or by_tail))
	# @used-by :meth:`ReviewPackageState.__matches_filter()`
	# @used-by :meth:`ReviewPackageState.__norm_issue()`
	# @used-by :meth:`ReviewPackageState.all_dispatched()`
	# @used-by :meth:`ReviewPackageState.pending_dispatched()`
	# @used-by :meth:`ReviewPackageState.scope_key()`
	@staticmethod
	def __norm(value: Any) -> str:
		return str(value or '').strip().lower()
	# @used-by :meth:`ReviewPackageState.__matches_filter()`
	# @used-by :meth:`ReviewPackageState.all_dispatched()`
	# @used-by :meth:`ReviewPackageState.scope_key()`
	@staticmethod
	def __norm_issue(issue_url: Any) -> str:
		return ReviewPackageState.__norm(issue_url).rstrip('/')
	# @used-by :meth:`ReviewPackageState.__matches_ref()`
	# @used-by :meth:`ReviewPackageState.find_package()`
	# @used-by :meth:`ReviewPackageState.mark_dispatched()`
	@staticmethod
	def __norm_path(value: Any) -> str:
		return str(value or '').strip().replace('\\', '/').lstrip('./')
	# @used-by :meth:`ReviewPackageState.all_dispatched()`
	# @used-by :meth:`ReviewPackageState.find_package()`
	# @used-by :meth:`ReviewPackageState.mark_dispatched()`
	# @used-by :meth:`ReviewPackageState.pending_dispatched()`
	@staticmethod
	def __package_items(index: Any) -> list[tuple[str, dict[str, Any]]]:
		pkgs = index.get('packages') if isinstance(index, dict) else None
		return [(str(k), v) for k, v in pkgs.items() if isinstance(v, dict)] if isinstance(pkgs, dict) else []
	# @used-by :meth:`ReviewPackageState.all_dispatched()`
	# @used-by :meth:`ReviewPackageState.pending_dispatched()`
	@staticmethod
	def __sort_dispatched(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
		return sorted(items, key=lambda it: (str(it.get('dispatched_at') or ''), str(it.get('package_sha256') or '')))
	# @used-by :meth:`ReviewPackageState.all_dispatched()`
	# @used-by :meth:`ReviewPackageState.pending_dispatched()`
	@staticmethod
	def __to_dispatched_item(pkg_sha: str, entry: dict[str, Any]) -> dict[str, Any]:
		return {**entry, 'package_sha256': pkg_sha, 'scope_key': ReviewPackageState.__entry_scope_key(entry)}
	# @used-by :meth:`ReviewPackageState.mark_aborted()`
	# @used-by :meth:`ReviewPackageState.mark_dispatched()`
	# @used-by :meth:`ReviewPackageState.mark_recorded()`
	# @used-by :meth:`ReviewPackageState.register_package()`
	@staticmethod
	def __utc_now() -> str:
		return datetime.now(timezone.utc).isoformat()
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.inspect_status()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.inspect_thrash_state()`
	# @used-by :meth:`test_review_package_state.ReviewPackageStateTests.test_scope_key_and_pending_dispatched_isolation()`
	@staticmethod
	def all_dispatched(index: dict[str, Any], *, parent_id: str | None=None, issue_url: str | None=None) -> list[dict[str, Any]]:
		pid = None if None is parent_id else ReviewPackageState.__norm(parent_id)
		iss = None if None is issue_url else ReviewPackageState.__norm_issue(issue_url)
		out = [ReviewPackageState.__to_dispatched_item(sha, e) for sha, e in ReviewPackageState.__package_items(index) if ReviewPackageState.DISPATCHED == e.get('state') and ReviewPackageState.__matches_filter(e, pid, iss)]
		return ReviewPackageState.__sort_dispatched(out)
	# 2026-12-05 "Scope design findings by worktree and add HALF_OPEN lite recovery": https://github.com/dmitry-ai/harness/issues/547
	# @used-by :meth:`Df.Harness.Arch.LiteRecoveryCoordinator.LiteRecoveryCoordinator.check_prepare_recovery()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__register_package_index()`
	@staticmethod
	def can_enter_recovery(index: dict[str, Any], pkg_sha: str | None) -> bool:
		sha = str(pkg_sha or '').strip()
		if not sha:
			r = False
		else:
			entry = ReviewPackageState.__lookup_package(index, sha)
			r = None is entry or entry.get('state') in (ReviewPackageState.FROZEN, ReviewPackageState.ABORTED)
		return r
	# 2026-12-02 "Implement ThrashCircuitState and ArchThrashGate anti-thrashing circuit breaker": https://github.com/dmitry-ai/harness/issues/520
	# @used-by :meth:`Df.Harness.Arch.DispatchAborter.DispatchAborter.__commit_abort()`
	# @used-by :meth:`Df.Harness.Arch.DispatchAborter.DispatchAborter.__load_dispatched_target()`
	# @used-by :meth:`Df.Harness.Arch.ThrashCircuitState.ThrashCircuitState.__resolve_dispatch_targets()`
	@staticmethod
	def find_package(index: dict[str, Any], package_ref: str) -> tuple[str, dict[str, Any]] | None:
		norm_ref = ReviewPackageState.__norm_path(package_ref)
		r: tuple[str, dict[str, Any]] | None = None
		if norm_ref:
			for pkg_sha, entry in ReviewPackageState.__package_items(index):
				if ReviewPackageState.__matches_ref(pkg_sha, entry, norm_ref):
					r = (pkg_sha, entry)
					break
		return r
	# @used-by :meth:`ReviewPackageState.register_package()`
	# @used-by :meth:`test_review_package_state.ReviewPackageStateTests.test_scope_key_and_pending_dispatched_isolation()`
	@staticmethod
	def initial_state(cached_approval: bool) -> str:
		return ReviewPackageState.CACHED if cached_approval else ReviewPackageState.FROZEN
	# 2026-12-05 "Scope design findings by worktree and add HALF_OPEN lite recovery": https://github.com/dmitry-ai/harness/issues/547
	# @used-by :meth:`Df.Harness.Arch.LiteRecoveryCoordinator.LiteRecoveryCoordinator.check_prepare_recovery()`
	@staticmethod
	def is_active_recovery(index: dict[str, Any], pkg_sha: str | None) -> bool:
		sha = str(pkg_sha or '').strip()
		entry = ReviewPackageState.__lookup_package(index, sha) if sha else None
		return None is not entry and entry.get('state') in (ReviewPackageState.FROZEN, ReviewPackageState.DISPATCHED)
	# 2026-12-05 "Detect fenced JSON verdicts and unblock deadlocked dispatched packages": https://github.com/dmitry-ai/harness/issues/542
	# @used-by :meth:`Df.Harness.Arch.DispatchAborter.DispatchAborter.__commit_abort()`
	@staticmethod
	def mark_aborted(index: dict[str, Any], pkg_sha: str, *, reason: str='', reviewer_id: str | None=None, aborted_at: str | None=None) -> bool:
		entry = ReviewPackageState.__lookup_package(index, pkg_sha)
		r = None is not entry and ReviewPackageState.__can_transition(entry.get('state'), ReviewPackageState.ABORTED)
		if r:
			entry['state'] = ReviewPackageState.ABORTED
			entry['aborted_at'] = aborted_at or ReviewPackageState.__utc_now()
			if reason:
				entry['abort_reason'] = reason
			if None is not reviewer_id:
				entry['aborted_reviewer_id'] = reviewer_id
		return r
	# @used-by :meth:`Df.Harness.Arch.ThrashCircuitState.ThrashCircuitState.apply_dispatches()`
	# @used-by :meth:`test_review_package_state.ReviewPackageStateTests.test_cached_approval_persists_terminal_cached_state_without_deadlock()`
	# @used-by :meth:`test_review_package_state.ReviewPackageStateTests.test_full_lifecycle_frozen_dispatched_recorded_and_inspect_status()`
	# @used-by :meth:`test_review_package_state.ReviewPackageStateTests.test_reprepare_preserves_dispatched_and_recorded_unless_superseded_by_cached()`
	# @used-by :meth:`test_review_package_state.ReviewPackageStateTests.test_scope_key_and_pending_dispatched_isolation()`
	@staticmethod
	def mark_dispatched(index: dict[str, Any], package_ref: str, *, dispatched_at: str | None=None) -> str | None:
		norm_ref = ReviewPackageState.__norm_path(package_ref)
		r: str | None = None
		if norm_ref:
			for pkg_sha, entry in ReviewPackageState.__package_items(index):
				if ReviewPackageState.__matches_ref(pkg_sha, entry, norm_ref):
					if ReviewPackageState.__can_transition(entry.get('state'), ReviewPackageState.DISPATCHED):
						entry['state'] = ReviewPackageState.DISPATCHED
						entry['dispatched_at'] = dispatched_at or ReviewPackageState.__utc_now()
						r = pkg_sha
					break
		return r
	# @used-by :meth:`Df.Harness.Arch.ThrashCircuitState.ThrashCircuitState.record_review_transition()`
	# @used-by :meth:`test_review_package_state.ReviewPackageStateTests.test_cached_approval_persists_terminal_cached_state_without_deadlock()`
	# @used-by :meth:`test_review_package_state.ReviewPackageStateTests.test_scope_key_and_pending_dispatched_isolation()`
	@staticmethod
	def mark_recorded(index: dict[str, Any], pkg_sha: str, *, result: str | None=None, review_id: str | None=None, recorded_at: str | None=None) -> bool:
		entry = ReviewPackageState.__lookup_package(index, pkg_sha)
		r = None is not entry and ReviewPackageState.__can_transition(entry.get('state'), ReviewPackageState.RECORDED)
		if r:
			entry['state'] = ReviewPackageState.RECORDED
			entry['recorded_at'] = recorded_at or ReviewPackageState.__utc_now()
			if None is not result:
				entry['result'] = result
			if None is not review_id:
				entry['review_id'] = review_id
		return r
	# @used-by :meth:`Df.Harness.Arch.ThrashCircuitState.ThrashCircuitState.check_dispatch_allowed()`
	# @used-by :meth:`Df.Harness.Arch.ThrashCircuitState.ThrashCircuitState.check_prepare_allowed()`
	# @used-by :meth:`test_review_package_state.ReviewPackageStateTests.test_scope_key_and_pending_dispatched_isolation()`
	@staticmethod
	def pending_dispatched(index: dict[str, Any], *, parent_id: str | None, issue_url: str | None, subject_kind: str | None, exclude_pkg_sha: str | None=None) -> list[dict[str, Any]]:
		target = ReviewPackageState.scope_key(parent_id, issue_url, subject_kind)
		excl = ReviewPackageState.__norm(exclude_pkg_sha)
		out = [ReviewPackageState.__to_dispatched_item(sha, e) for sha, e in ReviewPackageState.__package_items(index) if ReviewPackageState.DISPATCHED == e.get('state') and ReviewPackageState.__entry_scope_key(e) == target and ((not excl) or sha.lower() != excl)]
		return ReviewPackageState.__sort_dispatched(out)
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__register_package_index()`
	# @used-by :meth:`test_review_package_state.ReviewPackageStateTests.test_terminal_recorded_and_cached_invariants_in_register_package()`
	@staticmethod
	def register_package(index: dict[str, Any], pkg_rel: str, pkg_sha: str, payload: dict[str, Any], *, cached_approval: bool, created_at: str | None=None) -> str:
		pkgs = index.setdefault('packages', {})
		prev = pkgs.get(pkg_sha)
		existing = prev if isinstance(prev, dict) else {}
		prev_state = existing.get('state')
		target = ReviewPackageState.initial_state(cached_approval)
		state = target if (None is prev_state or ReviewPackageState.__can_transition(prev_state, target)) else str(prev_state)
		scope = ReviewPackageState.scope_key(payload.get('parent_id'), payload.get('issue_url'), payload.get('subject_kind'))
		stamp = existing.get('created_at') or created_at or ReviewPackageState.__utc_now()
		pkgs[pkg_sha] = {**existing, 'package': pkg_rel, 'subject_kind': payload['subject_kind'], 'subject_sha256': payload['subject_sha256'], 'parent_id': payload.get('parent_id'), 'issue_url': payload.get('issue_url'), 'target_repo': payload.get('target_repo'), 'module_hashes': payload['module_hashes'], 'state': state, 'scope_key': scope, 'created_at': stamp}
		return state
	# @used-by :func:`test_arch_finding_supersession.reset_thrash()`
	# @used-by :meth:`Df.Harness.Arch.DispatchAborter.DispatchAborter.__commit_abort()`
	# @used-by :meth:`Df.Harness.Arch.FindingScopeSpecification.FindingScopeSpecification.__is_continuation_remediating()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__register_package_index()`
	# @used-by :meth:`Df.Harness.Arch.ThrashCircuitState.ThrashCircuitState.__package_locked_scope()`
	# @used-by :meth:`Df.Harness.Arch.ThrashCircuitState.ThrashCircuitState.__validate_active_dispatches()`
	# @used-by :meth:`Df.Harness.Arch.ThrashCircuitState.ThrashCircuitState.check_dispatch_allowed()`
	# @used-by :meth:`Df.Harness.Arch.ThrashCircuitState.ThrashCircuitState.check_prepare_allowed()`
	# @used-by :meth:`Df.Harness.Arch.ThrashCircuitState.ThrashCircuitState.merge_scoped_index()`
	# @used-by :meth:`Df.Harness.Arch.ThrashCircuitState.ThrashCircuitState.record_review_transition()`
	# @used-by :meth:`ReviewPackageState.__entry_scope_key()`
	# @used-by :meth:`ReviewPackageState.pending_dispatched()`
	# @used-by :meth:`ReviewPackageState.register_package()`
	# @used-by :meth:`test_arch_cross_issue_design_isolation.CrossIssueDesignIsolationTests.test_04_half_open_lifecycle_pinning_cached_promotion_and_abort()`
	# @used-by :meth:`test_arch_cross_issue_design_isolation.CrossIssueDesignIsolationTests.test_05_transcript_bound_and_multi_scope_write_gating()`
	# @used-by :meth:`test_arch_cross_issue_design_isolation.CrossIssueDesignIsolationTests.test_06_half_open_abort_and_pretool_registry_deferral_plumbing()`
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_arch_thrash_gate_invoke_subagent_dispatch_blocking_and_non_arch_ignore()`
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_progress_aware_circuit_allows_monotonic_convergence_and_resets_on_approval()`
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_progress_aware_circuit_trips_on_stall_oscillation_regression_half_open_and_ceiling()`
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_r3_f1_reverse_cross_repo_and_stale_worktree_write_isolation()`
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_review_store_blocks_uncached_prepare_on_dispatched_or_tripped_and_allows_cached()`
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_thrash_circuit_state_transitions_scope_isolation_and_escape_detection()`
	# @used-by :meth:`test_review_package_state.ReviewPackageStateTests.test_cached_approval_persists_terminal_cached_state_without_deadlock()`
	# @used-by :meth:`test_review_package_state.ReviewPackageStateTests.test_scope_key_and_pending_dispatched_isolation()`
	@staticmethod
	def scope_key(parent_id: str | None, issue_url: str | None, subject_kind: str | None) -> str:
		pid = ReviewPackageState.__norm(parent_id)
		iss = ReviewPackageState.__norm_issue(issue_url)
		target = iss if iss else f'kind:{ReviewPackageState.__norm(subject_kind)}'
		return f'{pid}::{target}'
