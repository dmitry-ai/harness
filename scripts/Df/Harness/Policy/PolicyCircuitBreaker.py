# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Implement POLICY provenance verification and circuit breaker": https://github.com/dmitry-ai/harness/issues/849
from __future__ import annotations
from collections.abc import Mapping
from typing import Any
import hashlib
import json
class PolicyCircuitBreaker:
	# @used-by :meth:`Df.Harness.Policy.PolicyCompilerService.PolicyCompilerService.compile_turn_policy()`
	# @used-by :meth:`test_policy_provenance_and_circuit_breaker.PolicyProvenanceAndCircuitBreakerTests.test_03_policy_circuit_breaker_blocks_unchanged_retries_and_opens_on_change()`
	@staticmethod
	def check(existing_policy: Mapping[str, Any] | None, *, requests_sha256: str, clarifications_sha256: str, registry_version: str) -> dict[str, Any]:
		ckey = PolicyCircuitBreaker.compute_key(requests_sha256, clarifications_sha256, registry_version)
		hit = isinstance(existing_policy, Mapping) and existing_policy.get('circuit_key') == ckey and (not bool(existing_policy.get('policy_verification_required')))
		if hit:
			r: dict[str, Any] = {'allowed': False, 'cached': True, 'circuit_key': ckey, 'policy_sha256': existing_policy.get('policy_sha256'), 'reason': 'PolicyCircuitBreaker: Policy already compiled for identical (requests_sha256, clarifications_sha256, registry_version); reuse cached aspect_policy.'}
		else:
			r = {'allowed': True, 'cached': False, 'circuit_key': ckey, 'policy_sha256': None, 'reason': None}
		return r
	# @used-by :meth:`PolicyCircuitBreaker.check()`
	# @used-by :meth:`test_policy_provenance_and_circuit_breaker.PolicyProvenanceAndCircuitBreakerTests.test_03_policy_circuit_breaker_blocks_unchanged_retries_and_opens_on_change()`
	@staticmethod
	def compute_key(requests_sha256: str, clarifications_sha256: str, registry_version: str) -> str:
		payload = json.dumps({'clarifications_sha256': str(clarifications_sha256 or ''), 'registry_version': str(registry_version or ''), 'requests_sha256': str(requests_sha256 or '')}, sort_keys=True, separators=(',', ':'))
		return hashlib.sha256(payload.encode('utf-8')).hexdigest()