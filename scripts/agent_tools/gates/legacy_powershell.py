# 2026-12-17 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Codify PowerShell 5.1 prohibition in shared rules and enforce addon parity":
# https://github.com/dmitry-ai/harness/issues/778
from __future__ import annotations
from Df.Harness.Gate.LegacyPowerShellGate import LegacyPowerShellGate
NAME = LegacyPowerShellGate.NAME
PRIORITY = LegacyPowerShellGate.PRIORITY
TOOLS = LegacyPowerShellGate.TOOLS
# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__load_builtin_entry()`
# @used-by :meth:`test_legacy_powershell_gate.LegacyPowerShellGateTests.test_03_registered_in_pre_tool_registry_and_shim_callable()`
# @used-by :mod:`agent_tools.gates.legacy_powershell`
def check(name: str, args: dict, payload: dict | None=None) -> str | None:
	return LegacyPowerShellGate().check(name, args, payload)
__all__ = ['NAME', 'PRIORITY', 'TOOLS', 'check']
