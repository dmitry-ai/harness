# 2026-11-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
from pathlib import Path
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
from Df.Harness.Gate.StopChecksGate import StopChecksGate
STOP_GATES = StopChecksGate.STOP_GATES
# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
# @used-by :meth:`Df.Harness.Hook.StopGate.StopGate.__select_matched_decision()`
# @used-by :mod:`agent_tools.gates.stop_checks`
# @used-by :mod:`agent_tools.gates`
def run_stop_gates(state: dict, *, turns_dir: Path | None=None) -> dict | None:
	return StopChecksGate().run(state, turns_dir=turns_dir)
__all__ = ['STOP_GATES', 'run_stop_gates']
