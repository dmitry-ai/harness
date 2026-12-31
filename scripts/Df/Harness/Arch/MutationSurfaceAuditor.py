# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
from Df.Harness.Arch.ArchReportContract import ARCH_ATOMICITY_CHECK_FIELDS
from Df.Harness.Arch.ResourceAtomicitySpecification import ResourceAtomicitySpecification
# 2026-12-31
# "Enforce MutationSurfaceAuditor atomicity_checks in arch-auditor":
# https://github.com/dmitry-ai/harness/issues/1483
class MutationSurfaceAuditor:
	__BOOL_FIELDS = ('durability_fsync', 'failure_rollback', 'resource_cleanup')
	# 2026-12-31
	# "Enforce MutationSurfaceAuditor atomicity_checks in arch-auditor":
	# https://github.com/dmitry-ai/harness/issues/1483
	# @used-by :meth:`MutationSurfaceAuditor.__required_sites()`
	# @used-by :meth:`MutationSurfaceAuditor.__validate_item()`
	@staticmethod
	def __normalize_path(raw: Any) -> str:
		return str(raw or '').strip().replace('\\', '/').lstrip('./')
	# 2026-12-31
	# "Enforce MutationSurfaceAuditor atomicity_checks in arch-auditor":
	# https://github.com/dmitry-ai/harness/issues/1483
	# @used-by :meth:`MutationSurfaceAuditor.contract_payload()`
	# @used-by :meth:`MutationSurfaceAuditor.validate_verdict()`
	@classmethod
	def __required_sites(cls, package: Mapping[str, Any] | None) -> list[tuple[str, int]]:
		raw = package.get('mutation_and_resource_surface') if isinstance(package, Mapping) else None
		out: set[tuple[str, int]] = set()
		if isinstance(raw, list):
			for it in raw:
				if isinstance(it, Mapping):
					fp, ln = (cls.__normalize_path(it.get('file')), it.get('line'))
					if fp and isinstance(ln, int) and (not isinstance(ln, bool)) and 0 < ln:
						out.add((fp, ln))
		return sorted(out)
	# 2026-12-31
	# "Enforce MutationSurfaceAuditor atomicity_checks in arch-auditor":
	# https://github.com/dmitry-ai/harness/issues/1483
	# @used-by :meth:`MutationSurfaceAuditor.__validate_item()`
	@classmethod
	def __validate_bool_fields(cls, idx: int, item: Mapping[str, Any], result: Any, label: str) -> list[str]:
		r: list[str] = []
		for fld in cls.__BOOL_FIELDS:
			val = item.get(fld)
			if not isinstance(val, bool):
				r.append(f'atomicity_checks[{idx}].{fld} must be boolean')
			elif 'approved' == result and True is not val:
				r.append(f'approved verdict conflicts with atomicity_checks[{idx}] ({label} has unverified {fld})')
		return r
	# 2026-12-31
	# "Enforce MutationSurfaceAuditor atomicity_checks in arch-auditor":
	# https://github.com/dmitry-ai/harness/issues/1483
	# @used-by :meth:`MutationSurfaceAuditor.validate_verdict()`
	@classmethod
	def __validate_item(cls, idx: int, item: Any, result: Any, seen: set[tuple[str, int]]) -> list[str]:
		if not isinstance(item, Mapping):
			r = [f'atomicity_checks[{idx}] must be a JSON object']
		else:
			fp, ln, ev = (cls.__normalize_path(item.get('file')), item.get('line'), item.get('evidence'))
			valid_ln = isinstance(ln, int) and (not isinstance(ln, bool)) and 0 < ln
			r = ([f'atomicity_checks[{idx}].file must be a non-empty string'] if not fp else []) + ([f'atomicity_checks[{idx}].line must be a positive integer'] if not valid_ln else [])
			if fp and valid_ln:
				if (site := (fp, ln)) in seen:
					r.append(f'atomicity_checks[{idx}] duplicates {fp}:{ln}')
				else:
					seen.add(site)
			if not isinstance(ev, str) or not ev.strip():
				r.append(f'atomicity_checks[{idx}].evidence must be a non-empty string')
			r.extend(cls.__validate_bool_fields(idx, item, result, f'{fp}:{ln}' if fp and valid_ln else f'item {idx}'))
		return r
	# 2026-12-31
	# "Enforce MutationSurfaceAuditor atomicity_checks in arch-auditor":
	# https://github.com/dmitry-ai/harness/issues/1483
	# @used-by :meth:`Df.Harness.Arch.ReviewInputProjector.ReviewInputProjector.__attach_atomicity_contract()`
	@classmethod
	def contract_payload(cls, surface: Sequence[Mapping[str, Any]]) -> dict[str, Any] | None:
		sites = cls.__required_sites({'mutation_and_resource_surface': list(surface)})
		return {'fields': list(ARCH_ATOMICITY_CHECK_FIELDS), 'required': True, 'site_count': len(sites)} if sites else None
	# 2026-12-31
	# "Enforce MutationSurfaceAuditor atomicity_checks in arch-auditor":
	# https://github.com/dmitry-ai/harness/issues/1483
	# @used-by :meth:`Df.Harness.Arch.ReviewContextEnricher.ReviewContextEnricher.collect_extras()`
	# @used-by tests/201–220/207.py::T207::t6
	# @used-by tests/201–220/207.py::T207::t7
	@staticmethod
	def extract(repo: Path | None, target_rels: Sequence[str]) -> list[dict[str, Any]]:
		seen: set[tuple[str, int, str]] = set()
		out: list[dict[str, Any]] = []
		for item in ResourceAtomicitySpecification.extract_mutation_surface(repo, target_rels):
			key = (str(item.get('file') or ''), int(item.get('line') or 0), str(item.get('kind') or ''))
			if key not in seen:
				seen.add(key)
				out.append(item)
		return sorted(out, key=lambda it: (str(it.get('file') or ''), int(it.get('line') or 0), str(it.get('kind') or '')))
	# 2026-12-31
	# "Enforce MutationSurfaceAuditor atomicity_checks in arch-auditor":
	# https://github.com/dmitry-ai/harness/issues/1483
	# @used-by :meth:`Df.Harness.Arch.ReviewLedgerWriter.ReviewLedgerWriter.__guard_atomicity_promotion()`
	# @used-by :meth:`Df.Harness.Arch.ReviewValidator.ReviewValidator.validate()`
	@classmethod
	def validate_verdict(cls, verdict: Mapping[str, Any], package: Mapping[str, Any] | None) -> list[str]:
		req_sites, checks, result = (cls.__required_sites(package), verdict.get('atomicity_checks'), verdict.get('result'))
		r: list[str] = []
		if None is checks:
			if req_sites and 'approved' == result:
				r.append('atomicity_checks is required when package.mutation_and_resource_surface is non-empty')
		elif not isinstance(checks, list):
			r.append('atomicity_checks must be a JSON list')
		else:
			seen: set[tuple[str, int]] = set()
			for idx, item in enumerate(checks):
				r.extend(cls.__validate_item(idx, item, result, seen))
			if req_sites and 'approved' == result:
				missing = [f'{f}:{ln}' for f, ln in req_sites if (f, ln) not in seen]
				if missing:
					r.append(f"atomicity_checks missing required mutation_and_resource_surface site(s): {', '.join(missing[:10])}")
		return r