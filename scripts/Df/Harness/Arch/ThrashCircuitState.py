# 2026-12-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-02 "Implement ThrashCircuitState and ArchThrashGate anti-thrashing circuit breaker": https://github.com/dmitry-ai/harness/issues/520
from __future__ import annotations
from collections.abc import Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
# 2026-12-05 "Detect fenced JSON verdicts and unblock deadlocked dispatched packages": https://github.com/dmitry-ai/harness/issues/542
from Df.Harness.Arch.EscapeChurnTracker import EscapeChurnTracker
# 2026-12-05 "Scope design findings by worktree and add HALF_OPEN lite recovery": https://github.com/dmitry-ai/harness/issues/547
from Df.Harness.Arch.LiteRecoveryCoordinator import LiteRecoveryCoordinator
from Df.Harness.Arch.RepoReceiptSpecification import RepoReceiptSpecification
from Df.Harness.Arch.ReviewPackageState import ReviewPackageState
# 2026-12-05 "Allow continuation blocked reports and progress-aware ThrashCircuitState": https://github.com/dmitry-ai/harness/issues/548
from Df.Harness.Arch.VerdictProgressTracker import VerdictProgressTracker
class ThrashCircuitState:
	# 2026-12-05 "Scope design findings by worktree and add HALF_OPEN lite recovery": https://github.com/dmitry-ai/harness/issues/547
	HALF_OPEN = 'HALF_OPEN'
	# 2026-12-05 "Detect fenced JSON verdicts and unblock deadlocked dispatched packages": https://github.com/dmitry-ai/harness/issues/542
	MAX_CONSECUTIVE_ABORTS = 2
	MAX_CONSECUTIVE_ESCAPE_EDITS = EscapeChurnTracker.MAX_CONSECUTIVE_ESCAPE_EDITS
	MAX_CONSECUTIVE_REJECTIONS = 2
	# 2026-12-05 "Allow continuation blocked reports and progress-aware ThrashCircuitState": https://github.com/dmitry-ai/harness/issues/548
	MAX_PROGRESSING_REJECTIONS = 4
	OPEN = 'OPEN'
	TRIPPED_LOCKED = 'TRIPPED_LOCKED'
	VALID_STATES = frozenset({HALF_OPEN, OPEN, TRIPPED_LOCKED, 'WARN_1'})
	WARN_1 = 'WARN_1'
	__LOCKED_STATES = frozenset({HALF_OPEN, TRIPPED_LOCKED})
	__VERDICT_TRANSITIONS: dict[str, dict[str, str]] = {
		HALF_OPEN: {'approved': OPEN, 'needs_changes': TRIPPED_LOCKED},
		OPEN: {'approved': OPEN, 'needs_changes': WARN_1},
		TRIPPED_LOCKED: {'approved': OPEN, 'needs_changes': TRIPPED_LOCKED},
		WARN_1: {'approved': OPEN, 'needs_changes': TRIPPED_LOCKED},
	}
	# 2026-12-05 "Allow continuation blocked reports and progress-aware ThrashCircuitState": https://github.com/dmitry-ai/harness/issues/548
	# @used-by :meth:`ThrashCircuitState.record_verdict()`
	@staticmethod
	def __next_rejection_state(cur_state: str, prev: dict[str, Any], cnt: int, verdict_snapshot: dict[str, Any] | None) -> tuple[str, str, dict[str, Any]]:
		progressing = ThrashCircuitState.WARN_1 == cur_state and VerdictProgressTracker.has_monotonic_progress(prev, verdict_snapshot)
		if progressing and ThrashCircuitState.MAX_PROGRESSING_REJECTIONS > cnt:
			next_state, reason = (ThrashCircuitState.WARN_1, '')
		elif ThrashCircuitState.MAX_PROGRESSING_REJECTIONS <= cnt:
			next_state = ThrashCircuitState.TRIPPED_LOCKED
			reason = str(prev.get('tripped_reason') or 'consecutive_needs_changes') if ThrashCircuitState.TRIPPED_LOCKED == cur_state else ('max_progressing_rejections' if progressing else 'consecutive_needs_changes')
		else:
			next_state = ThrashCircuitState.TRIPPED_LOCKED if ThrashCircuitState.MAX_CONSECUTIVE_REJECTIONS <= cnt else ThrashCircuitState.__VERDICT_TRANSITIONS.get(cur_state, {}).get('needs_changes', ThrashCircuitState.WARN_1)
			reason = str(prev.get('tripped_reason') or 'consecutive_needs_changes') if ThrashCircuitState.TRIPPED_LOCKED == cur_state else 'consecutive_needs_changes'
		return (next_state, reason, VerdictProgressTracker.state_extra(prev, verdict_snapshot, progressing=progressing))
	# @used-by :meth:`ThrashCircuitState.__scopes_by_states()`
	# @used-by :meth:`ThrashCircuitState.locked_scopes_for_file()`
	# @used-by :meth:`ThrashCircuitState.merge_scoped_index()`
	# @used-by :meth:`ThrashCircuitState.package_matches_repo()`
	# @used-by :meth:`ThrashCircuitState.repo_scope_id()`
	@staticmethod
	def __norm(value: Any) -> str:
		return str(value or '').strip().lower()
	# @used-by :meth:`ThrashCircuitState.__package_locked_scope()`
	# @used-by :meth:`ThrashCircuitState.locked_scopes_for_file()`
	@staticmethod
	def __norm_path(value: Any) -> str:
		return str(value or '').strip().replace('\\', '/').lstrip('./')
	# 2026-12-05 "Scope design findings by worktree and add HALF_OPEN lite recovery": https://github.com/dmitry-ai/harness/issues/547
	# @used-by :meth:`ThrashCircuitState.locked_scopes_for_file()`
	@staticmethod
	def __package_locked_scope(entry: Any, locked: dict[str, dict[str, Any]], norm_rel: str, repo_root: Path | None, eff_slug: str, cross_repo: bool) -> str | None:
		r: str | None = None
		if isinstance(entry, dict) and ThrashCircuitState.package_matches_repo(entry, repo_root, repo_slug=eff_slug, cross_repo=cross_repo):
			sk = str(entry.get('scope_key') or ReviewPackageState.scope_key(entry.get('parent_id'), entry.get('issue_url'), entry.get('subject_kind')))
			if sk in locked and any((norm_rel == ThrashCircuitState.__norm_path(k).lower() for k in (entry.get('module_hashes') or {}).keys())):
				r = sk
		return r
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
			(terminal if found[1].get('state') in (ReviewPackageState.RECORDED, ReviewPackageState.CACHED) else active).append(found)
		return (active, terminal)
	# 2026-12-05 "Scope design findings by worktree and add HALF_OPEN lite recovery": https://github.com/dmitry-ai/harness/issues/547
	# @used-by :meth:`ThrashCircuitState.__scopes_by_states()`
	@staticmethod
	def __scope_matches(sk: Any, entry: Any, states: frozenset[str], pid: str | None) -> bool:
		ok = isinstance(entry, dict) and entry.get('state') in states
		return ok and (None is pid or str(sk).startswith(f'{pid}::'))
	# 2026-12-05 "Scope design findings by worktree and add HALF_OPEN lite recovery": https://github.com/dmitry-ai/harness/issues/547
	# @used-by :meth:`ThrashCircuitState.locked_scopes_for_file()`
	# @used-by :meth:`ThrashCircuitState.tripped_scopes()`
	@staticmethod
	def __scopes_by_states(index: dict[str, Any], states: frozenset[str], *, parent_id: str | None=None) -> list[dict[str, Any]]:
		circuits = index.get('thrash_circuits') if isinstance(index, dict) else None
		pid = None if None is parent_id else ThrashCircuitState.__norm(parent_id)
		items = circuits.items() if isinstance(circuits, dict) else ()
		out = [{**entry, 'scope_key': str(sk)} for sk, entry in items if ThrashCircuitState.__scope_matches(sk, entry, states, pid)]
		return sorted(out, key=lambda it: (str(it.get('updated_at') or ''), str(it.get('scope_key') or '')))
	# @used-by :meth:`ThrashCircuitState.begin_lite_recovery()`
	# @used-by :meth:`ThrashCircuitState.complete_cached_recovery()`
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
	# 2026-12-05 "Scope design findings by worktree and add HALF_OPEN lite recovery": https://github.com/dmitry-ai/harness/issues/547
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__register_package_index()`
	@staticmethod
	def begin_lite_recovery(index: dict[str, Any], scope_key: str, *, turn_key: str, recovery_package_sha256: str, updated_at: str | None=None) -> dict[str, Any]:
		circuits = index.setdefault('thrash_circuits', {})
		prev = circuits.get(scope_key) if isinstance(circuits.get(scope_key), dict) else {}
		circuits[scope_key] = {**prev, 'scope_key': scope_key, 'state': ThrashCircuitState.HALF_OPEN, 'recovery_package_sha256': recovery_package_sha256, 'recovery_turn_key': str(turn_key).strip(), 'updated_at': updated_at or ThrashCircuitState.__utc_now(), **LiteRecoveryCoordinator.consumed_extra(prev, turn_key)}
		return circuits[scope_key]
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
	# 2026-12-05 "Scope design findings by worktree and add HALF_OPEN lite recovery": https://github.com/dmitry-ai/harness/issues/547
	# @used-by :meth:`ThrashCircuitState.__validate_active_dispatches()`
	# @used-by :meth:`ThrashCircuitState.apply_dispatches()`
	@staticmethod
	def check_dispatch_allowed(index: dict[str, Any], pkg_sha: str, entry: dict[str, Any], *, parent_id: str | None=None) -> str | None:
		eff_parent, iss, kind = (entry.get('parent_id') or parent_id, entry.get('issue_url'), entry.get('subject_kind'))
		sk = ReviewPackageState.scope_key(eff_parent, iss, kind)
		pending = ReviewPackageState.pending_dispatched(index, parent_id=eff_parent, issue_url=iss, subject_kind=kind, exclude_pkg_sha=pkg_sha)
		if pending:
			names = ', '.join((str(p.get('package') or p.get('package_sha256') or '') for p in pending[:3]))
			r: str | None = f'ARCH-THRASH-GATE: Duplicate arch-auditor dispatch blocked while earlier package(s) ({names}) remain dispatched in scope "{sk}"; record the prior verdict via harness.py arch-record-review first.'
		else:
			r = LiteRecoveryCoordinator.check_dispatch_recovery(sk, ThrashCircuitState.get_circuit(index, sk), pkg_sha, entry)
		return r
	# 2026-12-05 "Scope design findings by worktree and add HALF_OPEN lite recovery": https://github.com/dmitry-ai/harness/issues/547
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__register_package_index()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.check_prepare_command_thrash()`
	@staticmethod
	def check_prepare_allowed(index: dict[str, Any], *, parent_id: str | None, issue_url: str | None, subject_kind: str | None, pkg_sha: str | None, cached_approval: bool, project_root: Path | str | None=None, bound_lite_turn_key: str | None=None) -> str | None:
		r: str | None = None
		if not cached_approval:
			pending = ReviewPackageState.pending_dispatched(index, parent_id=parent_id, issue_url=issue_url, subject_kind=subject_kind, exclude_pkg_sha=pkg_sha)
			sk = ReviewPackageState.scope_key(parent_id, issue_url, subject_kind)
			if pending:
				names = ', '.join((str(p.get('package') or p.get('package_sha256') or '') for p in pending[:3]))
				r = f'ARCH-THRASH-GATE: Unrecorded dispatched architecture package(s) in scope "{sk}" ({names}); call harness.py arch-record-review before freezing a new uncached package.'
			else:
				r = LiteRecoveryCoordinator.check_prepare_recovery(index, sk, ThrashCircuitState.get_circuit(index, sk), pkg_sha, project_root=project_root, parent_id=parent_id, bound_lite_turn_key=bound_lite_turn_key, max_rej=ThrashCircuitState.MAX_CONSECUTIVE_REJECTIONS, max_ab=ThrashCircuitState.MAX_CONSECUTIVE_ABORTS)
		return r
	# 2026-12-05 "Scope design findings by worktree and add HALF_OPEN lite recovery": https://github.com/dmitry-ai/harness/issues/547
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__register_package_index()`
	@staticmethod
	def complete_cached_recovery(index: dict[str, Any], scope_key: str, recovery_package_sha256: str, *, updated_at: str | None=None) -> dict[str, Any]:
		circuits = index.setdefault('thrash_circuits', {})
		prev = circuits.get(scope_key) if isinstance(circuits.get(scope_key), dict) else {}
		circuits[scope_key] = {'scope_key': scope_key, 'state': ThrashCircuitState.OPEN, 'consecutive_rejections': 0, 'consecutive_aborts': 0, 'last_result': 'cached_recovery', 'last_package_sha256': recovery_package_sha256, 'updated_at': updated_at or ThrashCircuitState.__utc_now(), **LiteRecoveryCoordinator.consumed_extra(prev)}
		return circuits[scope_key]
	# 2026-12-05 "Detect fenced JSON verdicts and unblock deadlocked dispatched packages": https://github.com/dmitry-ai/harness/issues/542
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_r3_f2_external_repo_escape_churn_no_untracked_index_and_counter_isolation()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_abort_dispatch_trips_circuit_after_max_consecutive_aborts_and_cli_registers_command()`
	@staticmethod
	def escape_key(parent_id: str | None, rel_path: str, *, repo_scope: str | None=None) -> str:
		return EscapeChurnTracker.escape_key(parent_id, rel_path, repo_scope=repo_scope)
	# 2026-12-05 "Scope design findings by worktree and add HALF_OPEN lite recovery": https://github.com/dmitry-ai/harness/issues/547
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.check_write_thrash()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_abort_dispatch_trips_circuit_after_max_consecutive_aborts_and_cli_registers_command()`
	@staticmethod
	def evaluate_write_thrash(index: dict[str, Any], parent_id: str | None, rel_path: str, old_text: str | None, new_text: str | None, *, repo_root: Path | None=None, repo_slug: str | None=None, store_root: Path | None=None, bound_lite_turn_key: str | None=None) -> tuple[str | None, bool]:
		cross = None is not store_root and None is not repo_root and ThrashCircuitState.canonical_repo_root(store_root).as_posix().casefold() != ThrashCircuitState.canonical_repo_root(repo_root).as_posix().casefold()
		msg = ThrashCircuitState.tripped_write_message(index, parent_id, rel_path, repo_root=repo_root, repo_slug=repo_slug, cross_repo=cross, project_root=store_root, bound_lite_turn_key=bound_lite_turn_key)
		if None is not msg:
			r: tuple[str | None, bool] = (msg, False)
		elif EscapeChurnTracker.is_codec_path(rel_path):
			r = (None, False)
		else:
			r = EscapeChurnTracker.evaluate_escape_churn(index, parent_id, rel_path, old_text, new_text, repo_scope=ThrashCircuitState.repo_scope_id(repo_root, repo_slug))
		return r
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__register_package_index()`
	# @used-by :meth:`ThrashCircuitState.check_dispatch_allowed()`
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
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_thrash_circuit_state_transitions_scope_isolation_and_escape_detection()`
	@staticmethod
	def is_tripped(index: dict[str, Any], scope_key: str) -> bool:
		return ThrashCircuitState.TRIPPED_LOCKED == ThrashCircuitState.get_circuit(index, scope_key).get('state')
	# 2026-12-05 "Scope design findings by worktree and add HALF_OPEN lite recovery": https://github.com/dmitry-ai/harness/issues/547
	# @used-by :meth:`ThrashCircuitState.tripped_scope_for_file()`
	# @used-by :meth:`ThrashCircuitState.tripped_write_message()`
	@staticmethod
	def locked_scopes_for_file(index: dict[str, Any], parent_id: str | None, rel_path: str, *, repo_root: Path | None=None, repo_slug: str | None=None, cross_repo: bool=False) -> list[dict[str, Any]]:
		locked = {t['scope_key']: t for t in ThrashCircuitState.__scopes_by_states(index, ThrashCircuitState.__LOCKED_STATES, parent_id=parent_id)} if ThrashCircuitState.__norm(parent_id) else {}
		found: dict[str, dict[str, Any]] = {}
		if locked:
			norm_rel, eff_slug = (ThrashCircuitState.__norm_path(rel_path).lower(), ThrashCircuitState.__norm(repo_slug) or ThrashCircuitState.resolve_repo_slug(repo_root) or '')
			pkgs = index.get('packages') if isinstance(index, dict) else None
			for entry in (pkgs.values() if isinstance(pkgs, dict) else ()):
				if None is not (sk := ThrashCircuitState.__package_locked_scope(entry, locked, norm_rel, repo_root, eff_slug, cross_repo)):
					found[sk] = locked[sk]
		return sorted(found.values(), key=lambda it: (str(it.get('updated_at') or ''), str(it.get('scope_key') or '')))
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
	# @used-by :meth:`ThrashCircuitState.__package_locked_scope()`
	# @used-by :meth:`ThrashCircuitState.merge_scoped_index()`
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
	# 2026-12-05 "Scope design findings by worktree and add HALF_OPEN lite recovery": https://github.com/dmitry-ai/harness/issues/547
	# @used-by :meth:`Df.Harness.Arch.DispatchAborter.DispatchAborter.__commit_abort()`
	# @used-by :meth:`test_arch_cross_issue_design_isolation.CrossIssueDesignIsolationTests.test_06_half_open_abort_and_pretool_registry_deferral_plumbing()`
	@staticmethod
	def record_abort(index: dict[str, Any], scope_key: str, *, reviewer_id: str | None=None, package_sha256: str | None=None, aborted_at: str | None=None) -> dict[str, Any]:
		circuits = index.setdefault('thrash_circuits', {})
		prev = circuits.get(scope_key) if isinstance(circuits.get(scope_key), dict) else {}
		cur_state = str(prev.get('state') or ThrashCircuitState.OPEN)
		is_half, ab_cnt = (ThrashCircuitState.HALF_OPEN == cur_state, int(prev.get('consecutive_aborts') or 0) + 1)
		next_state = ThrashCircuitState.TRIPPED_LOCKED if (is_half or ThrashCircuitState.TRIPPED_LOCKED == cur_state or ThrashCircuitState.MAX_CONSECUTIVE_ABORTS < ab_cnt) else cur_state
		reason = 'half_open_recovery_aborted' if is_half else str(prev.get('tripped_reason') or 'consecutive_aborted_dispatches')
		base = {k: v for k, v in prev.items() if k not in ('recovery_package_sha256', 'recovery_turn_key')}
		circuits[scope_key] = {**base, 'scope_key': scope_key, 'state': next_state, 'consecutive_rejections': int(prev.get('consecutive_rejections') or 0), 'consecutive_aborts': ab_cnt, 'last_abort_reviewer_id': reviewer_id, 'last_abort_package_sha256': package_sha256, 'updated_at': aborted_at or ThrashCircuitState.__utc_now(), **({'tripped_reason': reason} if ThrashCircuitState.TRIPPED_LOCKED == next_state else {})}
		return circuits[scope_key]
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
			# 2026-12-05 "Allow continuation blocked reports and progress-aware ThrashCircuitState": https://github.com/dmitry-ai/harness/issues/548
			ThrashCircuitState.record_verdict(index, scope, verdict['result'], review_id=rev_entry['review_id'], package_sha256=rev_entry['package_sha256'], recorded_at=rev_entry['recorded_at'], verdict_snapshot=VerdictProgressTracker.snapshot(verdict))
		return dup
	# 2026-12-05 "Detect fenced JSON verdicts and unblock deadlocked dispatched packages": https://github.com/dmitry-ai/harness/issues/542
	# 2026-12-05 "Scope design findings by worktree and add HALF_OPEN lite recovery": https://github.com/dmitry-ai/harness/issues/547
	# 2026-12-05 "Allow continuation blocked reports and progress-aware ThrashCircuitState": https://github.com/dmitry-ai/harness/issues/548
	# @used-by :meth:`ThrashCircuitState.record_review_transition()`
	# @used-by :meth:`test_arch_cross_issue_design_isolation.CrossIssueDesignIsolationTests.test_06_half_open_abort_and_pretool_registry_deferral_plumbing()`
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_progress_aware_circuit_trips_on_stall_oscillation_regression_half_open_and_ceiling()`
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_thrash_circuit_state_transitions_scope_isolation_and_escape_detection()`
	@staticmethod
	def record_verdict(index: dict[str, Any], scope_key: str, result: str, *, review_id: str | None=None, package_sha256: str | None=None, recorded_at: str | None=None, verdict_snapshot: dict[str, Any] | None=None) -> dict[str, Any]:
		circuits = index.setdefault('thrash_circuits', {})
		prev = circuits.get(scope_key) if isinstance(circuits.get(scope_key), dict) else {}
		if review_id and package_sha256 and prev.get('last_review_id') == review_id and prev.get('last_package_sha256') == package_sha256:
			entry: dict[str, Any] = dict(prev)
		else:
			cur_state, stamp, consumed = (str(prev.get('state') or ThrashCircuitState.OPEN), recorded_at or ThrashCircuitState.__utc_now(), LiteRecoveryCoordinator.consumed_extra(prev))
			if 'approved' == result:
				next_state = ThrashCircuitState.__VERDICT_TRANSITIONS.get(cur_state, {}).get('approved', ThrashCircuitState.OPEN)
				entry = {'scope_key': scope_key, 'state': next_state, 'consecutive_rejections': 0, 'consecutive_aborts': 0, 'last_result': 'approved', 'last_review_id': review_id, 'last_package_sha256': package_sha256, 'updated_at': stamp, **consumed}
			else:
				cnt = int(prev.get('consecutive_rejections') or 0) + 1
				next_state, reason, prog_extra = ThrashCircuitState.__next_rejection_state(cur_state, prev, cnt, verdict_snapshot)
				entry = {'scope_key': scope_key, 'state': next_state, 'consecutive_rejections': cnt, 'consecutive_aborts': int(prev.get('consecutive_aborts') or 0), 'last_result': result, 'last_review_id': review_id, 'last_package_sha256': package_sha256, 'updated_at': stamp, **consumed, **prog_extra, **({'tripped_reason': reason} if ThrashCircuitState.TRIPPED_LOCKED == next_state else {})}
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
		entry: dict[str, Any] = {'scope_key': scope_key, 'state': ThrashCircuitState.OPEN, 'consecutive_rejections': 0, 'consecutive_aborts': 0, 'updated_at': updated_at or ThrashCircuitState.__utc_now(), **({'reset_reason': reason} if reason else {})}
		circuits[scope_key] = entry
		return entry
	# @used-by :meth:`Df.Harness.Gate.ArchThrashGate.ArchThrashGate.__eval_governed_write()`
	# @used-by :meth:`ThrashCircuitState.locked_scopes_for_file()`
	# @used-by :meth:`ThrashCircuitState.merge_scoped_index()`
	# @used-by :meth:`ThrashCircuitState.package_matches_repo()`
	# @used-by :meth:`ThrashCircuitState.repo_scope_id()`
	@staticmethod
	def resolve_repo_slug(repo_root: Path | None) -> str | None:
		r = RepoReceiptSpecification.repo_slug(repo_root) if None is not repo_root else None
		if None is r and None is not repo_root:
			canon = ThrashCircuitState.canonical_repo_root(repo_root)
			r = RepoReceiptSpecification.repo_slug(canon) if canon != Path(repo_root).resolve() else None
		return r
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_r1_remediation_escape_extraction_worktree_store_and_idempotent_replay()`
	@staticmethod
	def tripped_scope_for_file(index: dict[str, Any], parent_id: str | None, rel_path: str, *, repo_root: Path | None=None, repo_slug: str | None=None, cross_repo: bool=False) -> dict[str, Any] | None:
		hits = [c for c in ThrashCircuitState.locked_scopes_for_file(index, parent_id, rel_path, repo_root=repo_root, repo_slug=repo_slug, cross_repo=cross_repo) if ThrashCircuitState.TRIPPED_LOCKED == c.get('state')]
		return hits[0] if hits else None
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.inspect_status()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.inspect_thrash_state()`
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_thrash_circuit_state_transitions_scope_isolation_and_escape_detection()`
	@staticmethod
	def tripped_scopes(index: dict[str, Any], *, parent_id: str | None=None) -> list[dict[str, Any]]:
		return ThrashCircuitState.__scopes_by_states(index, frozenset({ThrashCircuitState.TRIPPED_LOCKED}), parent_id=parent_id)
	# 2026-12-05 "Scope design findings by worktree and add HALF_OPEN lite recovery": https://github.com/dmitry-ai/harness/issues/547
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.check_write_thrash()`
	# @used-by :meth:`ThrashCircuitState.evaluate_write_thrash()`
	# @used-by :meth:`test_arch_cross_issue_design_isolation.CrossIssueDesignIsolationTests.test_05_transcript_bound_and_multi_scope_write_gating()`
	@staticmethod
	def tripped_write_message(index: dict[str, Any] | None, parent_id: str | None, rel_path: str, *, repo_root: Path | None=None, repo_slug: str | None=None, cross_repo: bool=False, project_root: Path | str | None=None, bound_lite_turn_key: str | None=None) -> str | None:
		return LiteRecoveryCoordinator.check_write_recovery(index, ThrashCircuitState.locked_scopes_for_file(index, parent_id, rel_path, repo_root=repo_root, repo_slug=repo_slug, cross_repo=cross_repo), parent_id, rel_path, project_root=project_root, bound_lite_turn_key=bound_lite_turn_key) if isinstance(index, dict) else None
