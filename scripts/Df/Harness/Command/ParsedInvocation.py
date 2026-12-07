# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from dataclasses import dataclass
from Df.Harness.Command.AnchorSpan import AnchorSpan
from Df.Harness.Command.ShellToken import ShellToken
from Df.Harness.Command.WrapperInvocation import WrapperInvocation
# 2026-12-07 "Implement Df.Harness.Command dialect shell lexer and CPython CLI parser": https://github.com/dmitry-ai/harness/issues/564
@dataclass(frozen=True)
class ParsedInvocation:
	raw_segment: str
	span: AnchorSpan
	tokens: tuple[ShellToken, ...]
	argv: tuple[str, ...]
	executable: str
	raw_executable: str
	wrappers: tuple[WrapperInvocation, ...]
	env_overrides: tuple[tuple[str, str], ...]
	is_python: bool
	is_non_exec: bool
	python_target_kind: str
	python_target: str
	python_flags: tuple[str, ...]
	x_options: tuple[str, ...]
	w_options: tuple[str, ...]
	args: tuple[str, ...]
	redirects: tuple[tuple[str, str], ...]
	has_heredoc: bool
	is_inside_loop: bool
