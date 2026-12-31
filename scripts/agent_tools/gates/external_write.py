# 2026-11-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
# 2026-12-18 "Replace EXTERNAL_WRITE_INTENT_RE with RepoOwnershipSpecification and update EXEC-1/SCOPE-2 rules": https://github.com/dmitry-ai/harness/issues/784
from Df.Harness.Gate.ExternalWriteGate import ExternalWriteGate
NAME = ExternalWriteGate.NAME
PRIORITY = ExternalWriteGate.PRIORITY
TOOLS = ExternalWriteGate.TOOLS
# @used-by :mod:`agent_tools.gates.external_write`
def _upwork_project_root_for_command(cmd: str) -> Path | None:
	return ExternalWriteGate.upwork_project_root_for_command(cmd)
# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__load_builtin_entry()`
# @used-by :mod:`agent_tools.gates.external_write`
# @used-by tests/221–240/237.py::T237::t5
def check(name: str, args: dict, payload: dict | None=None) -> str | None:
	return ExternalWriteGate().check(name, args, payload)
__all__ = ['NAME', 'PRIORITY', 'TOOLS', '_upwork_project_root_for_command', 'check']
