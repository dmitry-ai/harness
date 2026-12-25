# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Implement stateless loopback daemon policy adapters and report validator": https://github.com/dmitry-ai/harness/issues/851
from __future__ import annotations
from typing import Any, Protocol, runtime_checkable
@runtime_checkable
class PolicyExtractorPort(Protocol):
	# 2026-12-24 "Raise daemon policy extraction timeout and wire PreToolUse pending retry": https://github.com/dmitry-ai/harness/issues/892
	# @used-by unused
	def extract(self, prompt: str, *, timeout: float=12.0) -> dict[str, Any]:
		...