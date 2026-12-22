# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Implement leaf review contracts and non-waivable ReviewPromptPreToolGate": https://github.com/dmitry-ai/harness/issues/632
from __future__ import annotations
NAME = 'REVIEW-PROMPT-GATE'
PRIORITY = 45
# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
TOOLS = frozenset({'invoke_subagent', 'send_message', 'subagent'})
# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__load_builtin_entry()`
# @used-by :meth:`test_arch_m92_wt4_warm_continuation.ArchM92Wt4WarmContinuationTests.test_03_epistemic_and_review_prompt_gates_intercept_send_message_and_opencode_subagent()`
# @used-by :meth:`test_arch_m92_wt4_warm_continuation.ArchM92Wt4WarmContinuationTests.test_05_r1_fixes_warm_abort_slice_compaction_detection_dispatch_gate_and_child_report()`
# @used-by :meth:`test_arch_m92_wt4_warm_continuation.ArchM92Wt4WarmContinuationTests.test_06_r2_fixes_ag_missing_receipt_abort_and_live_upward_send_message()`
# @used-by :meth:`test_arch_strategist_role_and_envelope.ArchStrategistRoleAndEnvelopeTests.test_04_review_prompt_pre_tool_gate_enforces_strategist_envelope_across_surfaces_and_hook_budget()`
# @used-by :meth:`test_review_prompt_gate.ReviewPromptGateTests.test_03_pre_tool_gate_classifies_scopes_and_allows_non_review_subagents()`
def check(name: str, args: dict, payload: dict | None=None) -> str | None:
	has_subs = isinstance(args, dict) and bool(args.get('Subagents'))
	type_name = str(args.get('TypeName') or '').strip() if isinstance(args, dict) else ''
	if name not in TOOLS or (not isinstance(args, dict)):
		r: str | None = None
	elif 'invoke_subagent' == name and (not has_subs) and type_name in ('af-worker', 'browser', 'research'):
		r = None
	elif 'send_message' == name and 'arch-reviews/packages/' not in str(args.get('Message') or args.get('message') or '').replace('\\', '/').lower():
		r = None
	# 2026-12-22 "Register cross-platform arch-strategist role and PivotPromptEnvelopeSpecification": https://github.com/dmitry-ai/harness/issues/823
	elif 'subagent' == name and str(args.get('subagent_type') or args.get('agent') or args.get('TypeName') or '').strip() not in ('arch-auditor', 'arch-strategist') and 'arch-reviews/packages/' not in str(args.get('prompt') or args.get('Prompt') or '').replace('\\', '/').lower():
		r = None
	else:
		from Df.Harness.Gate.ReviewPromptPreToolGate import ReviewPromptPreToolGate
		r = ReviewPromptPreToolGate().check(name, args, payload)
	return r
