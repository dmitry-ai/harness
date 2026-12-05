# 2026-12-05 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-05 "Allow continuation blocked reports and progress-aware ThrashCircuitState": https://github.com/dmitry-ai/harness/issues/548
from __future__ import annotations
from typing import Any
class VerdictProgressTracker:
	__BLOCKING_SEVERITIES = frozenset({'critical', 'significant'})
	__PRIOR_METRIC_KEYS = ('last_blocking_count', 'last_max_severity_rank', 'last_ungrounded_count')
	__SEV_RANK: dict[str, int] = {'critical': 3, 'minor': 1, 'significant': 2}
	# @used-by :meth:`VerdictProgressTracker.__sig_ranks()`
	@staticmethod
	def __finding_identity(item: dict[str, Any]) -> str:
		target = str(item.get('target') or '').strip().replace('\\', '/').lstrip('./').lower()
		vclass = str(item.get('violation_class') or '').strip().lower()
		return f'{target}|{vclass}'
	# @used-by :meth:`VerdictProgressTracker.__sig_ranks()`
	@staticmethod
	def __finding_rank(item: dict[str, Any]) -> int:
		return VerdictProgressTracker.__SEV_RANK.get(str(item.get('severity') or '').strip().lower(), 2)
	# @used-by :meth:`VerdictProgressTracker.has_monotonic_progress()`
	@staticmethod
	def __has_prior_metrics(prev: dict[str, Any]) -> bool:
		return all((k in prev for k in VerdictProgressTracker.__PRIOR_METRIC_KEYS))
	# @used-by :meth:`VerdictProgressTracker.snapshot()`
	@staticmethod
	def __is_grounded_check(item: dict[str, Any]) -> bool:
		outcome = str(item.get('outcome') or '').strip().lower()
		risk = str(item.get('overengineering_risk') or '').strip().lower()
		return 'grounded' == outcome and True is item.get('participants_verified') and 'high' != risk
	# @used-by :meth:`VerdictProgressTracker.__signatures_progress()`
	@staticmethod
	def __no_rank_escalation(cur_sigs: set[str], prev_ranks: dict[str, int], cur_ranks: dict[str, int]) -> bool:
		return all((int(cur_ranks.get(k, 2)) <= int(prev_ranks.get(k, 0)) for k in cur_sigs))
	# @used-by :meth:`VerdictProgressTracker.has_monotonic_progress()`
	@staticmethod
	def __non_regressing_metrics(prev: dict[str, Any], snap: dict[str, Any]) -> bool:
		prev_g, cur_g = (int(prev.get('last_grounded_count') or 0), int(snap.get('grounded_count') or 0))
		prev_u, cur_u = (int(prev.get('last_ungrounded_count') or 0), int(snap.get('ungrounded_count') or 0))
		prev_b, cur_b = (int(prev.get('last_blocking_count') or 0), int(snap.get('blocking_count') or 0))
		prev_s, cur_s = (int(prev.get('last_max_severity_rank') or 0), int(snap.get('max_severity_rank') or 0))
		return prev_g <= cur_g and cur_u <= prev_u and cur_b <= prev_b and cur_s <= prev_s
	# @used-by :meth:`VerdictProgressTracker.snapshot()`
	@staticmethod
	def __open_findings(verdict: dict[str, Any]) -> tuple[list[dict[str, Any]], int]:
		raw = [f for f in (verdict.get('findings') or ()) if isinstance(f, dict) and 'open' == str(f.get('status') or 'open').strip().lower()]
		blocking = [f for f in raw if str(f.get('severity') or '').strip().lower() in VerdictProgressTracker.__BLOCKING_SEVERITIES]
		return (blocking if blocking else raw, len(blocking))
	# @used-by :meth:`VerdictProgressTracker.snapshot()`
	@staticmethod
	def __sig_ranks(items: list[dict[str, Any]]) -> dict[str, int]:
		ranks: dict[str, int] = {}
		for item in items:
			ident, rk = (VerdictProgressTracker.__finding_identity(item), VerdictProgressTracker.__finding_rank(item))
			if rk > ranks.get(ident, 0):
				ranks[ident] = rk
		return ranks
	# @used-by :meth:`VerdictProgressTracker.has_monotonic_progress()`
	@staticmethod
	def __signatures_progress(prev: dict[str, Any], snap: dict[str, Any], prev_sigs: set[str], cur_sigs: set[str]) -> bool:
		hist_sigs = set(prev.get('seen_signatures') or prev_sigs)
		prev_ranks, cur_ranks = (prev.get('last_sig_ranks') or {}, snap.get('sig_ranks') or {})
		narrowed = cur_sigs < prev_sigs and VerdictProgressTracker.__no_rank_escalation(cur_sigs, prev_ranks, cur_ranks)
		return narrowed or cur_sigs.isdisjoint(hist_sigs)
	# @used-by :meth:`Df.Harness.Arch.ThrashCircuitState.ThrashCircuitState.__next_rejection_state()`
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_progress_aware_circuit_rejects_escalation_tier_regression_high_risk_and_ungrounded_growth()`
	@staticmethod
	def has_monotonic_progress(prev: dict[str, Any], snap: dict[str, Any] | None) -> bool:
		r = False
		if isinstance(snap, dict) and VerdictProgressTracker.__has_prior_metrics(prev):
			prev_sigs, cur_sigs = (set(prev.get('last_signatures') or ()), set(snap.get('signatures') or ()))
			if prev_sigs and cur_sigs and len(cur_sigs) <= len(prev_sigs) and VerdictProgressTracker.__non_regressing_metrics(prev, snap):
				r = VerdictProgressTracker.__signatures_progress(prev, snap, prev_sigs, cur_sigs)
		return r
	# @used-by :meth:`Df.Harness.Arch.ThrashCircuitState.ThrashCircuitState.record_review_transition()`
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_progress_aware_circuit_rejects_escalation_tier_regression_high_risk_and_ungrounded_growth()`
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_progress_aware_circuit_trips_on_stall_oscillation_regression_half_open_and_ceiling()`
	@staticmethod
	def snapshot(verdict: dict[str, Any] | None) -> dict[str, Any]:
		v = verdict if isinstance(verdict, dict) else {}
		checks = [c for c in (v.get('pattern_checks') or ()) if isinstance(c, dict)]
		grounded = sum((1 for c in checks if VerdictProgressTracker.__is_grounded_check(c)))
		items, blocking_cnt = VerdictProgressTracker.__open_findings(v)
		ranks = VerdictProgressTracker.__sig_ranks(items)
		return {'signatures': sorted(ranks), 'sig_ranks': ranks, 'blocking_count': blocking_cnt, 'max_severity_rank': max(ranks.values(), default=0), 'grounded_count': grounded, 'ungrounded_count': len(checks) - grounded}
	# @used-by :meth:`Df.Harness.Arch.ThrashCircuitState.ThrashCircuitState.__next_rejection_state()`
	# @used-by :meth:`test_arch_thrash_circuit_breaker.ArchThrashCircuitBreakerTests.test_progress_aware_circuit_rejects_escalation_tier_regression_high_risk_and_ungrounded_growth()`
	@staticmethod
	def state_extra(prev: dict[str, Any], snap: dict[str, Any] | None, *, progressing: bool=False) -> dict[str, Any]:
		if not isinstance(snap, dict):
			r: dict[str, Any] = {}
		else:
			cur_sigs = list(snap.get('signatures') or ())
			seen_sigs = sorted(set(prev.get('seen_signatures') or prev.get('last_signatures') or ()) | set(cur_sigs))
			streak = (int(prev.get('progress_streak') or 0) + 1) if progressing else 0
			r = {'last_signatures': cur_sigs, 'seen_signatures': seen_sigs, 'last_sig_ranks': dict(snap.get('sig_ranks') or {}), 'last_blocking_count': int(snap.get('blocking_count') or 0), 'last_max_severity_rank': int(snap.get('max_severity_rank') or 0), 'last_grounded_count': int(snap.get('grounded_count') or 0), 'last_ungrounded_count': int(snap.get('ungrounded_count') or 0), 'progress_streak': streak}
		return r
