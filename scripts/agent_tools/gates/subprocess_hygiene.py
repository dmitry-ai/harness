# 2026-11-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-12-31
# "Rewrite shell nul redirections in SubprocessHygienePreToolGate":
# https://github.com/dmitry-ai/harness/issues/1552
from Df.Harness.Command.ShellCallNormalizer import ShellCallNormalizer
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
# 2026-12-21 "Isolate live shell probe working directory from workspace root": https://github.com/dmitry-ai/harness/issues/782
NAME = 'SUBPROCESS-HYGIENE-GATE'
PRIORITY = 125
# 2026-12-31
# "Rewrite shell nul redirections in SubprocessHygienePreToolGate":
# https://github.com/dmitry-ai/harness/issues/1552
TOOLS = ShellCallNormalizer.SHELL_TOOLS | frozenset({'edit_file', 'write_file'})
# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__load_builtin_entry()`
def check(name: str, args: dict, payload: dict | None=None) -> str | dict | None:
	# 2026-12-31
	# "Rewrite shell nul redirections in SubprocessHygienePreToolGate":
	# https://github.com/dmitry-ai/harness/issues/1552
	if ShellCallNormalizer.is_shell_tool(name) and '>' not in ShellCallNormalizer.extract_command(args or {}):
		r: str | dict | None = None
	else:
		from Df.Harness.Gate.SubprocessHygienePreToolGate import SubprocessHygienePreToolGate
		r = SubprocessHygienePreToolGate().check(name, args, payload)
	return r
