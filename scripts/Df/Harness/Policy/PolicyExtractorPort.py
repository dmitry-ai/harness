# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Implement stateless loopback daemon policy adapters and report validator": https://github.com/dmitry-ai/harness/issues/851
from __future__ import annotations
from typing import Any, Protocol, runtime_checkable
@runtime_checkable
class PolicyExtractorPort(Protocol):
	# @used-by :meth:`test_daemon_policy_adapters.DaemonPolicyAdaptersTests.test_03_antigravity_adapter_discovers_light_model_caches_by_pid_and_calls_get_model_response()`
	def extract(self, prompt: str, *, timeout: float=2.0) -> dict[str, Any]:
		...