# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Implement stateless loopback daemon policy adapters and report validator": https://github.com/dmitry-ai/harness/issues/851
from __future__ import annotations
from collections.abc import Mapping
from typing import Any
from Df.Harness.Aspect.AspectRegistry import AspectRegistry
from Df.Harness.Aspect.AspectSpec import AspectSpec
from Df.Harness.Aspect.Polarity import Polarity
import json
class PolicyReportValidator:
	VALID_ACTIONS = frozenset({'GRANT', 'RESTRICT', 'REVOKE'})
	VALID_LIFETIMES = frozenset({'conversation', 'turn'})
	# 2026-12-26 "Enable universal SCOPE-1 waivability across Harness and App aspect registries": https://github.com/dmitry-ai/harness/issues/980
	# 2026-12-28
	# "Implement Emergency Mode CLI commands and policy compiler integration":
	# https://github.com/dmitry-ai/harness/issues/1146
	# 2026-12-30 "Reconcile freestyle preset at turn-begin in PolicyCompilerService":
	# https://github.com/dmitry-ai/harness/issues/1301
	# 2026-12-30
	# "Add turn-scoped analytical preset to Control Plane policy compiler":
	# https://github.com/dmitry-ai/harness/issues/1338
	VALID_PRESETS = frozenset({'analytical', 'emergency', 'freestyle', 'lite', 'unrestricted'})
	VALID_SOURCE_KINDS = frozenset({'clarification', 'user_input'})
	# @used-by :meth:`PolicyReportValidator.__validate_delta()`
	@staticmethod
	def __validate_action_polarity(action: str, spec: AspectSpec) -> None:
		if 'GRANT' == action and Polarity.DEFAULT_ENFORCED != spec.polarity:
			raise ValueError(f'GRANT is only valid for DEFAULT_ENFORCED aspects (got {spec.id!r} with {spec.polarity.value})')
		if 'RESTRICT' == action and Polarity.OPT_IN_RESTRICTION != spec.polarity:
			raise ValueError(f'RESTRICT is only valid for OPT_IN_RESTRICTION aspects (got {spec.id!r} with {spec.polarity.value})')
	# @used-by :meth:`PolicyReportValidator.validate_report()`
	@classmethod
	def __validate_delta(cls, raw: Any, waivable_map: Mapping[str, AspectSpec]) -> dict[str, Any]:
		if not isinstance(raw, Mapping):
			raise ValueError('PolicyDeltaReport delta entries must be JSON objects')
		aspect_id = str(raw.get('aspect_id') or '').strip()
		spec = waivable_map.get(aspect_id)
		if None is spec:
			raise ValueError(f'Aspect {aspect_id!r} is not in the closed waivable aspect catalog')
		action = str(raw.get('action') or '').strip().upper()
		if action not in cls.VALID_ACTIONS:
			raise ValueError(f'Unsupported policy delta action: {action!r}')
		cls.__validate_action_polarity(action, spec)
		surfaces = cls.__validate_surfaces(raw.get('surfaces'), spec)
		lifetime, step, src, quote = cls.__validate_delta_meta(raw)
		return {'action': action, 'aspect_id': aspect_id, 'lifetime': lifetime, 'native_step': step, 'quote': quote, 'source_kind': src, 'surfaces': surfaces}
	# @used-by :meth:`PolicyReportValidator.__validate_delta()`
	@classmethod
	def __validate_delta_meta(cls, raw: Mapping[str, Any]) -> tuple[str, int, str, str]:
		lifetime = str(raw.get('lifetime') or '').strip().lower()
		step = raw.get('native_step')
		src = str(raw.get('source_kind') or '').strip().lower()
		raw_quote = raw.get('quote')
		if lifetime not in cls.VALID_LIFETIMES:
			raise ValueError(f'Unsupported policy delta lifetime: {lifetime!r}')
		if int is not type(step) or 0 > step:
			raise ValueError(f'Policy delta native_step must be a non-negative integer (got {step!r})')
		if src not in cls.VALID_SOURCE_KINDS:
			raise ValueError(f'Unsupported policy delta source_kind: {src!r}')
		if not isinstance(raw_quote, str) or (not raw_quote.strip()):
			raise ValueError('Policy delta quote must be a non-empty string')
		return (lifetime, step, src, raw_quote.strip())
	# @used-by :meth:`PolicyReportValidator.validate_report()`
	@staticmethod
	def __validate_header(report: Any, expected_package_sha256: str) -> None:
		if not isinstance(report, Mapping) or int is not type(report.get('schema_version')) or 1 != report.get('schema_version'):
			raise ValueError('PolicyDeltaReport requires integer schema_version: 1')
		if str(report.get('package_sha256') or '').strip() != expected_package_sha256:
			raise ValueError('PolicyDeltaReport package_sha256 does not match frozen policy package')
	# @used-by :meth:`PolicyReportValidator.__validate_delta()`
	@staticmethod
	def __validate_surfaces(raw_surfaces: Any, spec: AspectSpec) -> list[str]:
		if not isinstance(raw_surfaces, list) or (not raw_surfaces) or any((not isinstance(s, str) for s in raw_surfaces)):
			raise ValueError(f'Policy delta surfaces must be a non-empty list of strings for {spec.id!r}')
		out = [s.strip() for s in raw_surfaces]
		allow_any = 'any' in spec.allowed_surfaces
		if any(((not s) or ((not allow_any) and s not in spec.allowed_surfaces) for s in out)):
			raise ValueError(f'Policy delta surfaces {out!r} violate allowed_surfaces {sorted(spec.allowed_surfaces)!r} for {spec.id!r}')
		return sorted(set(out))
	# @used-by :meth:`PolicyReportValidator.validate_raw()`
	@staticmethod
	def parse_bare_json(raw_text: Any) -> dict[str, Any]:
		txt = str(raw_text or '').strip()
		if not txt or (not txt.startswith('{')) or (not txt.endswith('}')) or '```' in txt:
			raise ValueError('PolicyDeltaReport must be a compact bare JSON object without code fences or surrounding prose')
		try:
			parsed = json.loads(txt)
		except ValueError as exc:
			raise ValueError(f'PolicyDeltaReport is not valid JSON: {exc}') from exc
		if not isinstance(parsed, dict):
			raise ValueError('PolicyDeltaReport root must be a JSON object')
		return parsed
	# @used-by :meth:`Df.Harness.Model.ControlPlaneCanaryCorpus.ControlPlaneCanaryCorpus.__run_one()`
	# @used-by :meth:`Df.Harness.Policy.PolicyCompilerService.PolicyCompilerService.__compile_via_extractor()`
	@classmethod
	def validate_raw(cls, raw_text: Any, *, expected_package_sha256: str, registry: AspectRegistry) -> dict[str, Any]:
		return cls.validate_report(cls.parse_bare_json(raw_text), expected_package_sha256=expected_package_sha256, registry=registry)
	# @used-by :meth:`PolicyReportValidator.validate_raw()`
	# @used-by tests/101–120/106.py::T106::t1
	# @used-by tests/141–160/153.py::T153::t1
	# @used-by tests/141–160/153.py::T153::t7
	# @used-by tests/21–40/36.py::T36::t6
	@classmethod
	def validate_report(cls, report: Mapping[str, Any], *, expected_package_sha256: str, registry: AspectRegistry) -> dict[str, Any]:
		cls.__validate_header(report, expected_package_sha256)
		raw_deltas = report.get('deltas')
		raw_presets = report.get('presets', [])
		if not isinstance(raw_deltas, list) or (not isinstance(raw_presets, list)) or any((not isinstance(p, str) for p in raw_presets)):
			raise ValueError('PolicyDeltaReport deltas must be a JSON array and presets must be a JSON array of strings')
		presets = [p.strip().lower() for p in raw_presets]
		if any((p not in cls.VALID_PRESETS for p in presets)):
			raise ValueError(f'Unsupported policy preset in {presets!r}')
		wmap = {s.id: s for s in registry.waivable_specs()}
		deltas = [cls.__validate_delta(item, wmap) for item in raw_deltas]
		return {'deltas': deltas, 'package_sha256': expected_package_sha256, 'presets': sorted(set(presets)), 'schema_version': 1}