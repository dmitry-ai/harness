# 2026-12-25 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-25 "Wire AppRegistry into PreToolUse and staged gate pipelines": https://github.com/dmitry-ai/harness/issues/925
from __future__ import annotations
NAME = 'APP-ASPECTS-GATE'
PRIORITY = 135
# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
TOOLS = frozenset({'apply_patch', 'bash', 'edit', 'edit_file', 'exec_command', 'multi_replace_file_content', 'patch', 'replace_file_content', 'run_command', 'shell', 'write', 'write_file', 'write_to_file'})
# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__load_builtin_entry()`
def check(name: str, args: dict, payload: dict | None=None) -> str | None:
	from Df.Harness.App.AppAspectPreToolGate import AppAspectPreToolGate
	return AppAspectPreToolGate.check(name, args, payload)