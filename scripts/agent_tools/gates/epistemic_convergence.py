# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-07 "Add artifact-scoped epistemic convergence ledger and non-locking remediation gate": https://github.com/dmitry-ai/harness/issues/573
from __future__ import annotations
NAME = 'EPISTEMIC-CONVERGENCE-GATE'
PRIORITY = 135
# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
TOOLS = frozenset({'invoke_subagent', 'run_command', 'send_message', 'subagent'})
# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__load_builtin_entry()`
# @used-by :meth:`test_arch_epistemic_convergence.EpistemicConvergenceTests.test_07_gate_enforces_compaction_rotation_via_recovery_receipt()`
# @used-by :meth:`test_arch_m92_wt4_warm_continuation.ArchM92Wt4WarmContinuationTests.test_03_epistemic_and_review_prompt_gates_intercept_send_message_and_opencode_subagent()`
# @used-by :meth:`test_arch_m92_wt4_warm_continuation.ArchM92Wt4WarmContinuationTests.test_05_r1_fixes_warm_abort_slice_compaction_detection_dispatch_gate_and_child_report()`
# @used-by :meth:`test_arch_m92_wt4_warm_continuation.ArchM92Wt4WarmContinuationTests.test_06_r2_fixes_ag_missing_receipt_abort_and_live_upward_send_message()`
# @used-by :mod:`agent_tools.gates.epistemic_convergence`
def check(name: str, args: dict, payload: dict) -> str | None:
	cmd_s = str(args.get('CommandLine') or '')
	if 'run_command' == name and 'arch-prepare' not in cmd_s and 'arch-dispatch' not in cmd_s:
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
