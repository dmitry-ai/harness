# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Implement stateless loopback daemon policy adapters and report validator": https://github.com/dmitry-ai/harness/issues/851
from __future__ import annotations
from typing import Any, Protocol, runtime_checkable
@runtime_checkable
class PolicyExtractorPort(Protocol):
	# 2026-12-24 "Raise daemon policy extraction timeout and wire PreToolUse pending retry": https://github.com/dmitry-ai/harness/issues/892
	# @used-by :meth:`test_daemon_policy_adapters.DaemonPolicyAdaptersTests.test_03_antigravity_adapter_discovers_light_model_caches_by_pid_and_calls_get_model_response()`
	# @used-by :meth:`test_daemon_policy_adapters.DaemonPolicyAdaptersTests.test_04_opencode_adapter_uses_loopback_basic_auth_and_rejects_non_loopback()`
	# @used-by :meth:`test_policy_timeout_and_pretool_retry.PolicyTimeoutAndPretoolRetryTests.test_04_r1_fixes_shared_ask_question_deadline_fail_closed_retry_cas_and_port_default()`
	def extract(self, prompt: str, *, timeout: float=12.0) -> dict[str, Any]:
		...