# 2026-11-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
from .answer_checks import run_answer_gates
from .stop_checks import run_stop_gates
_BUILTIN_TOOLS_MANIFEST = PreToolRegistry.BUILTIN_TOOLS_MANIFEST
# @used-by :mod:`agent_tools.gates`
def discover_pre_tool_gates(*, tool_name: str | None=None, extra_dirs: list[Path] | tuple[Path, ...] | None=None) -> list[dict]:
	return PreToolRegistry.discover(tool_name=tool_name, extra_dirs=extra_dirs, pkg_name=__name__, pkg_dir=Path(__file__).resolve().parent)
# 2026-12-02 "Implement StallCircuitState and StallCircuitGate zero-progress loop detector": https://github.com/dmitry-ai/harness/issues/537
# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
# @used-by :meth:`Df.Harness.Hook.RulesServerGate.RulesServerGate.__run_pipeline()`
# @used-by :meth:`Df.Harness.Hook.RulesServerGate.RulesServerGate.run()`
# @used-by :mod:`agent_tools.gates`
def run_pre_tool_gates(name: str, args: dict, payload: dict, *, extra_dirs: list[Path] | tuple[Path, ...] | None=None, record_stall: bool=True, pending_deferrals: dict | None=None) -> dict:
	return PreToolRegistry(pkg_name=__name__, pkg_dir=Path(__file__).resolve().parent).run(name, args, payload, extra_dirs=extra_dirs, record_stall=record_stall, pending_deferrals=pending_deferrals)
__all__ = ['_BUILTIN_TOOLS_MANIFEST', 'discover_pre_tool_gates', 'run_answer_gates', 'run_pre_tool_gates', 'run_stop_gates']
