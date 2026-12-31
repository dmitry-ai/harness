# 2026-11-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from typing import Any
# 2026-12-08 "Extract zero-dependency leaf review contracts for Upwork and arch validators": https://github.com/dmitry-ai/harness/issues/637
from Df.Harness.Arch.ArchReportContract import ARCH_FINDING_CLASSES, ARCH_FINDING_SEVERITIES, ARCH_FINDING_STATUSES, ARCH_FINDING_TEXT_FIELDS, ARCH_RESULTS
# 2026-12-31
# "Enforce MutationSurfaceAuditor atomicity_checks in arch-auditor":
# https://github.com/dmitry-ai/harness/issues/1483
from Df.Harness.Arch.MutationSurfaceAuditor import MutationSurfaceAuditor
# 2026-12-07 "Implement taxonomic paradigm invariants and executable contract locks": https://github.com/dmitry-ai/harness/issues/581
from Df.Harness.Arch.ParadigmInvariantSpecification import ParadigmInvariantSpecification
# 2026-11-27 "Reorganize Harness scripts into single-class Mage2Pro modules": https://github.com/dmitry-ai/harness/issues/338
class ReviewValidator:
	# 2026-12-08 "Implement ReviewLedgerWriter and bounded Round 2 delta convergence": https://github.com/dmitry-ai/harness/issues/611
	CANONICAL_RULE_IDS = frozenset({
		'arch-1:idiom_exception_invalid',
		'arch-1:missing_pattern',
		'arch-1:overengineering',
		'arch-1:participant_mismatch',
		'arch-1:pattern_washing',
		# 2026-12-14 "Implement acyclic Arch proxy enforcement for read-only paradigm invariants and contrast replay": https://github.com/dmitry-ai/harness/issues/724
		'arch-1:strawman_alternative',
		'arch-1:suboptimal_paradigm',
		# 2026-12-29
		# "Enforce operational atomicity and resource-leak rejection in Tier-0 preflight and arch-auditor":
		# https://github.com/dmitry-ai/harness/issues/1232
		'arch-2:atomicity_or_resource_leak',
		# 2026-12-31
		# "Add author_style_divergence defect class to arch-auditor contract":
		# https://github.com/dmitry-ai/harness/issues/1465
		'arch-2:author_style_divergence',
		'arch-2:contract_mismatch',
		'arch-2:data_flow_defect',
		'arch-2:external_spec_conformance',
		'arch-2:isolation_breach',
		'arch-2:liveness_no_self_lock',
		# 2026-12-29
		# "Enforce semantic unit-test quality gate and exempt one-shot Magento DataPatches":
		# https://github.com/dmitry-ai/harness/issues/1235
		'arch-2:meaningless_or_harmful_test',
		'arch-2:producer_consumer_roundtrip',
		'arch-2:runtime_budget',
		'arch-2:source_of_truth_boundary',
		'code-4:budget_exceeded',
		# 2026-12-27 "Add bundled_concerns defect class to ArchReportContract and ReviewValidator": https://github.com/dmitry-ai/harness/issues/1048
		'exec-5:bundled_concerns',
		'other',
	})
	__OUTCOMES = frozenset({'grounded', 'missing_pattern', 'overengineered', 'pattern_washing', 'suboptimal_paradigm'})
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
			# 2026-12-08 "Extract zero-dependency leaf review contracts for Upwork and arch validators": https://github.com/dmitry-ai/harness/issues/637
			r = [f'findings[{idx}].{fld} must be a non-empty string' for fld in ARCH_FINDING_TEXT_FIELDS if not isinstance(item.get(fld), str) or not item[fld].strip()]
			r.extend((f'findings[{idx}].{opt} must be a non-empty string when provided' for opt in ('symbol', 'rule_id') if None is not item.get(opt) and ((not isinstance(item.get(opt), str)) or (not item[opt].strip()))))
			# 2026-12-08 "Implement ReviewLedgerWriter and bounded Round 2 delta convergence": https://github.com/dmitry-ai/harness/issues/611
			raw_rid = item.get('rule_id')
			if isinstance(raw_rid, str) and raw_rid.strip() and raw_rid.strip().lower() not in ReviewValidator.CANONICAL_RULE_IDS:
				r.append(f'findings[{idx}].rule_id must be a canonical rule_id from ReviewValidator.CANONICAL_RULE_IDS')
			# 2026-12-08 "Extract zero-dependency leaf review contracts for Upwork and arch validators": https://github.com/dmitry-ai/harness/issues/637
			for fld, allowed, msg in (('violation_class', ARCH_FINDING_CLASSES, 'is invalid'), ('severity', ARCH_FINDING_SEVERITIES, 'is invalid'), ('status', ARCH_FINDING_STATUSES, 'must be open or resolved')):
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
		# 2026-12-08 "Extract zero-dependency leaf review contracts for Upwork and arch validators": https://github.com/dmitry-ai/harness/issues/637
		if verdict.get('result') not in ARCH_RESULTS:
			r.append('result must be approved or needs_changes')
		if not isinstance(verdict.get('summary'), str) or not verdict['summary'].strip():
			r.append('summary must be a non-empty string')
		return r
	# 2026-12-07 "Implement taxonomic paradigm invariants and executable contract locks": https://github.com/dmitry-ai/harness/issues/581
	# @used-by :meth:`ReviewValidator.validate()`
	def __validate_invariant_checks(self, verdict: dict[str, Any], package: dict[str, Any] | None) -> list[str]:
		req = isinstance(package, dict) and True is package.get('paradigm_invariants_required')
		checks = verdict.get('invariant_checks')
		r: list[str] = []
		if None is checks:
			if req:
				r.append('invariant_checks is required when package.paradigm_invariants_required is true')
		elif not isinstance(checks, list):
			r.append('invariant_checks must be a JSON list')
		else:
			seen: set[str] = set()
			for idx, item in enumerate(checks):
				r.extend(self.__validate_invariant_item(idx, item, verdict.get('result'), seen))
			if req:
				missing = [inv for inv in ParadigmInvariantSpecification.CANONICAL_INVARIANTS if inv not in seen]
				if missing:
					r.append(f"invariant_checks missing required canonical invariant(s): {', '.join(missing)}")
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
	# @used-by tests/121–140/129.py::T129::t6
	# @used-by tests/121–140/129.py::T129::t9
	# @used-by tests/201–220/204.py::T204::t1
	# @used-by tests/201–220/207.py::T207::t5
	# @used-by tests/201–220/207.py::T207::t6
	# @used-by tests/61–80/74.py::T74::t1
	# @used-by tests/61–80/74.py::T74::t2
	# @used-by tests/61–80/74.py::T74::t3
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
			# 2026-12-07 "Implement taxonomic paradigm invariants and executable contract locks": https://github.com/dmitry-ai/harness/issues/581
			r.extend(self.__validate_invariant_checks(verdict, package))
			# 2026-12-31
			# "Enforce MutationSurfaceAuditor atomicity_checks in arch-auditor":
			# https://github.com/dmitry-ai/harness/issues/1483
			r.extend(MutationSurfaceAuditor.validate_verdict(verdict, package))
		return r
	# 2026-12-07 "Implement taxonomic paradigm invariants and executable contract locks": https://github.com/dmitry-ai/harness/issues/581
	# @used-by :meth:`ReviewValidator.__validate_invariant_checks()`
	@staticmethod
	def __validate_invariant_item(idx: int, item: Any, result: Any, seen: set[str]) -> list[str]:
		if not isinstance(item, dict):
			r = [f'invariant_checks[{idx}] must be a JSON object']
		else:
			r = []
			inv, status, ev = (item.get('invariant'), item.get('status'), item.get('evidence'))
			if inv not in ParadigmInvariantSpecification.CANONICAL_INVARIANTS:
				r.append(f'invariant_checks[{idx}].invariant is invalid')
			elif inv in seen:
				r.append(f'invariant_checks[{idx}].invariant duplicates {inv}')
			else:
				seen.add(inv)
			if status not in ParadigmInvariantSpecification.INVARIANT_STATUSES:
				r.append(f'invariant_checks[{idx}].status must be satisfied, violated, or not_applicable')
			if not isinstance(ev, str) or not ev.strip():
				r.append(f'invariant_checks[{idx}].evidence must be a non-empty string')
			if 'approved' == result and 'violated' == status:
				r.append(f'approved verdict conflicts with invariant_checks[{idx}] ({inv} is violated)')
		return r
