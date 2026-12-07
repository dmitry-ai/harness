# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from dataclasses import dataclass
from Df.Harness.Command.AnchorSpan import AnchorSpan
# 2026-12-07 "Implement Df.Harness.Command dialect shell lexer and CPython CLI parser": https://github.com/dmitry-ai/harness/issues/564
@dataclass(frozen=True)
class ShellToken:
	raw: str
	value: str
	kind: str
	quote: str
	span: AnchorSpan
