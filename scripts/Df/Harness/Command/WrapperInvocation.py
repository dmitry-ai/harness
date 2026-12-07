# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from dataclasses import dataclass
# 2026-12-07 "Implement Df.Harness.Command dialect shell lexer and CPython CLI parser": https://github.com/dmitry-ai/harness/issues/564
@dataclass(frozen=True)
class WrapperInvocation:
	kind: str
	raw_tokens: tuple[str, ...]
	env_overrides: tuple[tuple[str, str], ...] = ()
