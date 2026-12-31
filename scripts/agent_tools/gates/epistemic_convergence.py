# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-07 "Add artifact-scoped epistemic convergence ledger and non-locking remediation gate": https://github.com/dmitry-ai/harness/issues/573
from __future__ import annotations
NAME = 'EPISTEMIC-CONVERGENCE-GATE'
PRIORITY = 135
# 2026-12-31
# "Remove shell command parsing from EpistemicConvergenceGate":
# https://github.com/dmitry-ai/harness/issues/1584
TOOLS = frozenset({'invoke_subagent', 'send_message', 'subagent'})
# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__load_builtin_entry()`
# @used-by :mod:`agent_tools.gates.epistemic_convergence`
# @used-by tests/221–240/235.py::T235::t1
# @used-by tests/221–240/235.py::T235::t2
# @used-by tests/221–240/235.py::T235::t3
def check(name: str, args: dict, payload: dict) -> str | None:
	if name not in TOOLS:
		r: str | None = None
	elif 'invoke_subagent' == name and 'arch-auditor' != str(args.get('TypeName') or '').strip():
		r = None
	elif 'send_message' == name and 'arch-reviews/packages/' not in str(args.get('Message') or args.get('message') or '').replace('\\', '/').lower():
		r = None
	elif 'subagent' == name and 'arch-auditor' != str(args.get('subagent_type') or args.get('agent') or args.get('TypeName') or '').strip() and 'arch-reviews/packages/' not in str(args.get('prompt') or args.get('Prompt') or '').replace('\\', '/').lower():
		r = None
	else:
		from Df.Harness.Gate.EpistemicConvergenceGate import EpistemicConvergenceGate
		r = EpistemicConvergenceGate.check(name, args, payload)
	return r
__all__ = ['NAME', 'PRIORITY', 'TOOLS', 'check']