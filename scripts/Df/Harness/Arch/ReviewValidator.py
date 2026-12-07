# 2026-11-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from typing import Any
# 2026-11-27 "Reorganize Harness scripts into single-class Mage2Pro modules": https://github.com/dmitry-ai/harness/issues/338
class ReviewValidator:
	__FINDING_CLASSES = frozenset({'missing_pattern', 'other', 'overengineering', 'participant_mismatch', 'pattern_washing'})
	__FINDING_SEVERITIES = frozenset({'critical', 'minor', 'significant'})
	__FINDING_STATUSES = frozenset({'open', 'resolved'})
	__OUTCOMES = frozenset({'grounded', 'missing_pattern', 'overengineered', 'pattern_washing'})
	__RESULTS = frozenset({'approved', 'needs_changes'})
	__RISKS = frozenset({'high', 'low', 'medium'})
	__VALID_CATS = frozenset({'Architectural', 'Behavioral', 'Concurrency', 'Creational', 'Structural', 'idiom_exception'})
	# @used-by :meth:`ReviewValidator.__validate_pattern_check()`
	def __approval_conflict(self, idx: int, result: Any, item: dict[str, Any]) -> str | None:
		out_v, risk_v, pv = (item.get('outcome'), item.get('overengineering_risk'), item.get('participants_verified'))
		bad = 'approved' == result and ('grounded' != out_v or True is not pv or 'high' == risk_v)
		return f'approved verdict conflicts with pattern_checks[{idx}] (outcome={out_v}, participants_verified={pv}, overengineering_risk={risk_v})' if bad else None
	# 2026-12-07 "Add canonical finding signatures and delta-pinned audit clustering": https://github.com/dmitry-ai/harness/issues/572
	# @used-by :meth:`ReviewValidator.validate()`
	def __validate_finding(self, idx: int, item: Any) -> list[str]:
		if not isinstance(item, dict):
			r = [f'findings[{idx}] must be a JSON object']
		else:
			r = [f'findings[{idx}].{fld} must be a non-empty string' for fld in ('id', 'target', 'description') if not isinstance(item.get(fld), str) or not item[fld].strip()]
			r.extend((f'findings[{idx}].{opt} must be a non-empty string when provided' for opt in ('symbol', 'rule_id') if None is not item.get(opt) and ((not isinstance(item.get(opt), str)) or (not item[opt].strip()))))
			for fld, allowed, msg in (('violation_class', ReviewValidator.__FINDING_CLASSES, 'is invalid'), ('severity', ReviewValidator.__FINDING_SEVERITIES, 'is invalid'), ('status', ReviewValidator.__FINDING_STATUSES, 'must be open or resolved')):
				if item.get(fld) not in allowed:
					r.append(f'findings[{idx}].{fld} {msg}')
		return r
	# @used-by :meth:`ReviewValidator.validate()`
	def __validate_header(self, verdict: dict[str, Any], package_rel: str, package_sha256: str) -> list[str]:
		r: list[str] = []
		if 1 != verdict.get('schema_version'):
			r.append('schema_version must equal 1')
		if 'falsifier' != verdict.get('review_mode'):
			r.append('review_mode must equal falsifier')
		if package_rel and verdict.get('package') != package_rel:
			r.append('package path does not match frozen review package')
		if package_sha256 and verdict.get('package_sha256') != package_sha256:
			r.append('package_sha256 does not match frozen review package')
		if verdict.get('result') not in ReviewValidator.__RESULTS:
			r.append('result must be approved or needs_changes')
		if not isinstance(verdict.get('summary'), str) or not verdict['summary'].strip():
			r.append('summary must be a non-empty string')
		return r
	# @used-by :meth:`ReviewValidator.validate()`
	def __validate_pattern_check(self, idx: int, item: Any, *, result: Any) -> list[str]:
		r: list[str] = []
		if not isinstance(item, dict):
			r.append(f'pattern_checks[{idx}] must be a JSON object')
		else:
			for fld in ('pattern', 'evidence'):
				if not isinstance(item.get(fld), str) or not item[fld].strip():
					r.append(f'pattern_checks[{idx}].{fld} must be a non-empty string')
			if item.get('category') not in ReviewValidator.__VALID_CATS:
				r.append(f'pattern_checks[{idx}].category is not a valid catalog category')
			if not isinstance(item.get('participants_verified'), bool):
				r.append(f'pattern_checks[{idx}].participants_verified must be boolean')
			if item.get('overengineering_risk') not in ReviewValidator.__RISKS or item.get('outcome') not in ReviewValidator.__OUTCOMES:
				r.append(f'pattern_checks[{idx}] has invalid overengineering_risk or outcome')
			conflict = self.__approval_conflict(idx, result, item)
			if None is not conflict:
				r.append(conflict)
		return r
	# @used-by :meth:`ReviewValidator.validate()`
	def __validate_result_semantics(self, result: Any, findings: Any) -> list[str]:
		r: list[str] = []
		if not isinstance(findings, list):
			r.append('findings must be a JSON list')
		else:
			open_items = [f for f in findings if isinstance(f, dict) and 'open' == f.get('status')]
			blocking = [f for f in open_items if f.get('severity') in ('significant', 'critical')]
			if 'approved' == result and blocking:
				r.append('approved verdict cannot contain open significant or critical findings')
			if 'needs_changes' == result and (not open_items):
				r.append('needs_changes verdict must include at least one open finding')
		return r
	# @used-by :meth:`Df.Harness.Arch.DispatchAborter.DispatchAborter.__reject_if_valid_verdict()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.record_review()`
	# @used-by :meth:`test_arch_delta_pinned_audit.DeltaPinnedAuditTests.test_01_finding_signature_normalizer_and_validator_symbol_rule_id()`
	# @used-by :meth:`test_arch_review_cli.ArchReviewCliTests.test_validator_rejects_pattern_washing_and_rubber_stamp_approvals()`
	# @used-by :meth:`test_df_harness_s11_wave2e_arch.DfHarnessArchWave2eTests.test_review_validator_and_facade_alias()`
	def validate(self, verdict: Any, package: dict[str, Any] | None=None, *, package_rel: str='', package_sha256: str='') -> list[str]:
		if not isinstance(verdict, dict):
			r = ['verdict must be a JSON object']
		else:
			r = self.__validate_header(verdict, package_rel, package_sha256)
			checks = verdict.get('pattern_checks')
			if not isinstance(checks, list) or not checks:
				r.append('pattern_checks must be a non-empty JSON list')
			else:
				for idx, item in enumerate(checks):
					r.extend(self.__validate_pattern_check(idx, item, result=verdict.get('result')))
			findings = verdict.get('findings')
			r.extend(self.__validate_result_semantics(verdict.get('result'), findings))
			if isinstance(findings, list):
				for idx, item in enumerate(findings):
					r.extend(self.__validate_finding(idx, item))
		return r
