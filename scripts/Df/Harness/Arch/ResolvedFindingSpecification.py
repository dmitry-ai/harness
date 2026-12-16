# 2026-12-17 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-17 "Supersede resolved findings on approved verdicts and auto-collect code_diff files in arch-prepare": https://github.com/dmitry-ai/harness/issues/771
from __future__ import annotations
from collections.abc import Callable, Mapping, Sequence
from typing import Any
class ResolvedFindingSpecification:
	# @used-by :meth:`ResolvedFindingSpecification.__pair_matches()`
	@staticmethod
	def __norm_text(value: Any) -> str:
		return str(value or '').strip().casefold()
	# @used-by :meth:`ResolvedFindingSpecification.matches()`
	@staticmethod
	def __pair_matches(finding: Mapping[str, Any], resolved: Mapping[str, Any], target_matches_fn: Callable[[Any, str | None], bool]) -> bool:
		f_id, r_id = (ResolvedFindingSpecification.__norm_text(finding.get('id')), ResolvedFindingSpecification.__norm_text(resolved.get('id')))
		f_tgt, r_tgt = (str(finding.get('target') or '').strip(), str(resolved.get('target') or '').strip())
		tgt_ok = (not f_tgt) or (not r_tgt) or f_tgt.casefold() == r_tgt.casefold() or target_matches_fn(f_tgt, r_tgt) or target_matches_fn(r_tgt, f_tgt)
		if f_id and r_id:
			r = f_id == r_id and tgt_ok
		else:
			f_sym, r_sym = (ResolvedFindingSpecification.__norm_text(finding.get('symbol')), ResolvedFindingSpecification.__norm_text(resolved.get('symbol')))
			r = bool(f_tgt) and bool(r_tgt) and tgt_ok and f_sym == r_sym
		return r
	# 2026-12-17 "Supersede resolved findings on approved verdicts and auto-collect code_diff files in arch-prepare": https://github.com/dmitry-ai/harness/issues/771
	# @used-by :meth:`Df.Harness.Arch.FindingScopeSpecification.FindingScopeSpecification.is_superseded_by_approval()`
	@staticmethod
	def matches(finding: Mapping[str, Any], resolved_findings: Sequence[Mapping[str, Any]] | None, *, same_owner: bool, target_matches_fn: Callable[[Any, str | None], bool]) -> bool:
		if (not same_owner) or (not resolved_findings):
			r = False
		else:
			r = any(('resolved' == rf.get('status') and ResolvedFindingSpecification.__pair_matches(finding, rf, target_matches_fn) for rf in resolved_findings if isinstance(rf, Mapping)))
		return r
