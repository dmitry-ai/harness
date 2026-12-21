# 2026-11-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
# 2026-12-21 "Isolate live shell probe working directory from workspace root": https://github.com/dmitry-ai/harness/issues/782
NAME = 'SUBPROCESS-HYGIENE-GATE'
PRIORITY = 125
TOOLS = frozenset({'write_file', 'edit_file', 'run_command'})
# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__load_builtin_entry()`
def check(name: str, args: dict, payload: dict | None=None) -> str | None:
	if 'run_command' == name and '>' not in str((args or {}).get('CommandLine') or ''):
		r: str | None = None
	else:
		from Df.Harness.Gate.SubprocessHygienePreToolGate import SubprocessHygienePreToolGate
		r = SubprocessHygienePreToolGate().check(name, args, payload)
	return r
