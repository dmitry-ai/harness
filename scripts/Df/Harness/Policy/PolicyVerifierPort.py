# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Implement POLICY provenance verification and circuit breaker": https://github.com/dmitry-ai/harness/issues/849
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any, Protocol, runtime_checkable
@runtime_checkable
class PolicyVerifierPort(Protocol):
	# @used-by :meth:`test_policy_provenance_and_circuit_breaker.PolicyProvenanceAndCircuitBreakerTests.test_03_subagent_policy_verifier_adapter_enforces_waivable_schema_and_native_proof()`
	def verify(self, package_path: Path, package_doc: Mapping[str, Any]) -> dict[str, Any]:
		...