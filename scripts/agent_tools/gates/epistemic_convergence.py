# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-07 "Add artifact-scoped epistemic convergence ledger and non-locking remediation gate": https://github.com/dmitry-ai/harness/issues/573
from __future__ import annotations
NAME = 'EPISTEMIC-CONVERGENCE-GATE'
PRIORITY = 135
TOOLS = frozenset({'invoke_subagent', 'run_command'})
# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__load_builtin_entry()`
# @used-by :meth:`test_arch_epistemic_convergence.EpistemicConvergenceTests.test_07_gate_enforces_compaction_rotation_via_recovery_receipt()`
# @used-by :mod:`agent_tools.gates.epistemic_convergence`
def check(name: str, args: dict, payload: dict) -> str | None:
	if 'run_command' == name and 'arch-prepare' not in str(args.get('CommandLine') or ''):
		r: str | None = None
	elif 'invoke_subagent' == name and 'arch-auditor' != str(args.get('TypeName') or '').strip():
		r = None
	else:
		from Df.Harness.Gate.EpistemicConvergenceGate import EpistemicConvergenceGate
		r = EpistemicConvergenceGate.check(name, args, payload)
	return r
__all__ = ['NAME', 'PRIORITY', 'TOOLS', 'check']
