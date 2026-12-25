# 2026-12-25 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-25 "Wire AppRegistry into PreToolUse and staged gate pipelines": https://github.com/dmitry-ai/harness/issues/925
from __future__ import annotations
NAME = 'APP-ASPECTS-GATE'
PRIORITY = 135
TOOLS = frozenset({'edit_file', 'run_command', 'write_file'})
# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__load_builtin_entry()`
# @used-by :meth:`test_app_registry_and_boundaries.AppRegistryAndBoundariesTests.test_08_app_aspect_pretool_and_select_before_io()`
def check(name: str, args: dict, payload: dict | None=None) -> str | None:
	from Df.Harness.App.AppAspectPreToolGate import AppAspectPreToolGate
	return AppAspectPreToolGate.check(name, args, payload)