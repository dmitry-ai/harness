# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Implement POLICY provenance verification and circuit breaker": https://github.com/dmitry-ai/harness/issues/849
from __future__ import annotations
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any
from Df.Harness.Arch.StrategistTracePolicy import StrategistTracePolicy
from Df.Harness.Aspect.AspectRegistry import AspectRegistry
from Df.Harness.Aspect.AspectSpec import AspectSpec
from Df.Harness.Aspect.Polarity import Polarity
import json
class SubagentPolicyVerifierAdapter:
	PLATFORM_ALIASES = {'antigravity': 'antigravity', 'antigravity-ui': 'antigravity', 'codex': 'codex', 'codex-ui': 'codex', 'opencode': 'opencode', 'opencode-ui': 'opencode'}
	VALID_ACTIONS = frozenset({'GRANT', 'RESTRICT', 'REVOKE'})
	VALID_LIFETIMES = frozenset({'conversation', 'turn'})
	VALID_PRESETS = frozenset({'lite'})
	VALID_SOURCE_KINDS = frozenset({'clarification', 'user_input'})
	# @used-by :meth:`test_policy_provenance_and_circuit_breaker.PolicyProvenanceAndCircuitBreakerTests.test_03_subagent_policy_verifier_adapter_enforces_waivable_schema_and_native_proof()`
	# @used-by :meth:`test_policy_provenance_and_circuit_breaker.PolicyProvenanceAndCircuitBreakerTests.test_05_bare_workspace_policy_identity_role_guard_and_strict_types()`
	def __init__(self, registry: AspectRegistry, *, project_root: Path, parent_id: str, reviewer_id: str, platform: str | None='antigravity', backend: Path | None=None, instance: str | None=None, wait_timeout: float=0.0, storage_root: Path | None=None, raw_report: Mapping[str, Any] | None=None, proof_fn: Callable[..., dict[str, Any]] | None=None) -> None:
		self.__registry = registry
		self.__project_root = Path(project_root).resolve()
		self.__parent_id = str(parent_id or '').strip()
		self.__reviewer_id = str(reviewer_id or '').strip()
		self.__platform = self.__normalize_platform(platform)
		self.__backend = backend
		self.__instance = instance
		self.__wait_timeout = float(wait_timeout or 0.0)
		self.__storage_root = Path(storage_root).resolve() if None is not storage_root else None
		self.__raw_report = dict(raw_report) if isinstance(raw_report, Mapping) else None
		self.__proof_fn = proof_fn
	# @used-by :meth:`SubagentPolicyVerifierAdapter.__init__()`
	@classmethod
	def __normalize_platform(cls, raw: str | None) -> str | None:
		if None is raw or (not str(raw).strip()):
			r: str | None = None
		else:
			key = str(raw).strip().lower()
			if key not in cls.PLATFORM_ALIASES:
				raise ValueError(f'Unsupported policy verifier platform: {raw!r}')
			r = cls.PLATFORM_ALIASES[key]
		return r
	# @used-by :meth:`SubagentPolicyVerifierAdapter.verify()`
	def __obtain_native_proof(self, expected_sha: str) -> dict[str, Any]:
		if None is not self.__proof_fn:
			r = self.__proof_fn(project_root=self.__project_root, parent_id=self.__parent_id, reviewer_id=self.__reviewer_id, platform=self.__platform, storage_root=self.__storage_root, role='POLICY', expected_package_sha256=expected_sha)
		else:
			from Df.Harness.Meta.MetricsSummarizer import MetricsSummarizer
			r = MetricsSummarizer.native_review_proof(self.__project_root, self.__parent_id, self.__reviewer_id, backend=self.__backend, write=True, platform=self.__platform, instance=self.__instance, wait_timeout=self.__wait_timeout, role='POLICY', storage_root=self.__storage_root, expected_package_sha256=expected_sha)
		return r
	# @used-by :meth:`SubagentPolicyVerifierAdapter.verify()`
	@staticmethod
	def __parse_bare_json(raw_text: Any) -> dict[str, Any]:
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
	# @used-by :meth:`SubagentPolicyVerifierAdapter.__validate_delta()`
	@staticmethod
	def __validate_action_polarity(action: str, spec: AspectSpec) -> None:
		if 'GRANT' == action and Polarity.DEFAULT_ENFORCED != spec.polarity:
			raise ValueError(f'GRANT is only valid for DEFAULT_ENFORCED aspects (got {spec.id!r} with {spec.polarity.value})')
		if 'RESTRICT' == action and Polarity.OPT_IN_RESTRICTION != spec.polarity:
			raise ValueError(f'RESTRICT is only valid for OPT_IN_RESTRICTION aspects (got {spec.id!r} with {spec.polarity.value})')
	# @used-by :meth:`SubagentPolicyVerifierAdapter.validate_report()`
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
	# @used-by :meth:`SubagentPolicyVerifierAdapter.__validate_delta()`
	@classmethod
	def __validate_delta_meta(cls, raw: Mapping[str, Any]) -> tuple[str, int, str, str]:
		lifetime = str(raw.get('lifetime') or '').strip().lower()
		step = raw.get('native_step')
		src = str(raw.get('source_kind') or '').strip().lower()
		quote = str(raw.get('quote') or '').strip()
		if lifetime not in cls.VALID_LIFETIMES:
			raise ValueError(f'Unsupported policy delta lifetime: {lifetime!r}')
		if isinstance(step, bool) or (not isinstance(step, int)) or 0 > step:
			raise ValueError(f'Policy delta native_step must be a non-negative integer (got {step!r})')
		if src not in cls.VALID_SOURCE_KINDS:
			raise ValueError(f'Unsupported policy delta source_kind: {src!r}')
		if not quote:
			raise ValueError('Policy delta quote must be non-empty')
		return (lifetime, step, src, quote)
	# @used-by :meth:`SubagentPolicyVerifierAdapter.__validate_delta()`
	@staticmethod
	def __validate_surfaces(raw_surfaces: Any, spec: AspectSpec) -> list[str]:
		if not isinstance(raw_surfaces, list) or (not raw_surfaces) or any((not isinstance(s, str) for s in raw_surfaces)):
			raise ValueError(f'Policy delta surfaces must be a non-empty list of strings for {spec.id!r}')
		out = [s.strip() for s in raw_surfaces]
		allow_any = 'any' in spec.allowed_surfaces
		if any(((not s) or ((not allow_any) and s not in spec.allowed_surfaces) for s in out)):
			raise ValueError(f'Policy delta surfaces {out!r} violate allowed_surfaces {sorted(spec.allowed_surfaces)!r} for {spec.id!r}')
		return sorted(set(out))
	# @used-by :meth:`SubagentPolicyVerifierAdapter.verify()`
	# @used-by :meth:`test_policy_provenance_and_circuit_breaker.PolicyProvenanceAndCircuitBreakerTests.test_03_subagent_policy_verifier_adapter_enforces_waivable_schema_and_native_proof()`
	# @used-by :meth:`test_policy_provenance_and_circuit_breaker.PolicyProvenanceAndCircuitBreakerTests.test_05_bare_workspace_policy_identity_role_guard_and_strict_types()`
	@classmethod
	def validate_report(cls, report: Mapping[str, Any], *, expected_package_sha256: str, registry: AspectRegistry) -> dict[str, Any]:
		if not isinstance(report, Mapping) or 1 != report.get('schema_version'):
			raise ValueError('PolicyDeltaReport requires schema_version: 1')
		if str(report.get('package_sha256') or '').strip() != expected_package_sha256:
			raise ValueError('PolicyDeltaReport package_sha256 does not match frozen policy package')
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
	# @used-by :meth:`test_policy_provenance_and_circuit_breaker.PolicyProvenanceAndCircuitBreakerTests.test_03_subagent_policy_verifier_adapter_enforces_waivable_schema_and_native_proof()`
	# @used-by :meth:`test_policy_provenance_and_circuit_breaker.PolicyProvenanceAndCircuitBreakerTests.test_05_bare_workspace_policy_identity_role_guard_and_strict_types()`
	def verify(self, package_path: Path, package_doc: Mapping[str, Any]) -> dict[str, Any]:
		exp_sha = str(package_doc.get('package_sha256') or '').strip()
		if not exp_sha:
			raise ValueError('Policy package missing package_sha256')
		proof = self.__obtain_native_proof(exp_sha)
		if not StrategistTracePolicy.is_policy(StrategistTracePolicy.infer_role(proof)):
			raise ValueError('Native proof does not belong to POLICY role')
		parsed = self.__parse_bare_json(proof.get('final_response'))
		if None is not self.__raw_report and dict(self.__raw_report) != parsed:
			raise ValueError('Provided PolicyDeltaReport file differs from authenticated native policy-verifier response')
		validated = self.validate_report(parsed, expected_package_sha256=exp_sha, registry=self.__registry)
		return {'native_proof': proof, 'package': str(package_path), 'report': validated}