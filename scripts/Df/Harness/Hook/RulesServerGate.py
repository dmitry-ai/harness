# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
class RulesServerGate:
	# @used-by :func:`check_rules_and_server_gate._evaluate_payload()`
	# @used-by tests/141–160/154.py::T154::t6
	# @used-by tests/201–220/209.py::T209::t4
	# @used-by tests/201–220/209.py::T209::t8
	# @used-by tests/201–220/216.py::T216::t7
	# @used-by tests/201–220/217.py::T217::t3
	# @used-by tests/201–220/219.py
	# @used-by tests/201–220/219.py::T219::t4
	# @used-by tests/201–220/219.py::T219::t5
	# @used-by tests/201–220/220.py
	# @used-by tests/201–220/220.py::T220::t4
	# @used-by tests/201–220/220.py::T220::t5
	# @used-by tests/21–40/26.py::T26::t2
	# @used-by tests/21–40/36.py
	# @used-by tests/21–40/36.py::T36::t13
	# @used-by tests/21–40/36.py::T36::t17
	# @used-by tests/221–240/226.py::T226::t4
	# @used-by tests/61–80/68.py
	# @used-by tests/61–80/68.py::T68::t8
	def __init__(self, payload: dict) -> None:
		self.__payload = payload
	# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
	# @used-by :meth:`RulesServerGate.__flush_telemetry()`
	def __flush_issue_first_receipt(self, name: str, args: dict, decision: dict) -> None:
		# 2026-12-31
		# "Normalize cross-platform shell PreToolUse composition pipeline":
		# https://github.com/dmitry-ai/harness/issues/1491
		from Df.Harness.Command.ShellCallNormalizer import ShellCallNormalizer
		if 'allow' == decision.get('decision') and ShellCallNormalizer.is_shell_tool(name) and isinstance(self.__payload, dict) and self.__payload:
			from Df.Harness.Gate.PreToolDecisionComposer import PreToolDecisionComposer
			from Df.Harness.Issue.IssueFirstPreToolReceipt import IssueFirstPreToolReceipt
			eff_name = ShellCallNormalizer.canonical_tool_name(name)
			eff_args = ShellCallNormalizer.normalize_args(name, PreToolDecisionComposer.effective_args(args, decision))
			IssueFirstPreToolReceipt.record_allowed_call(eff_name, eff_args, self.__payload, decision)
	# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
	# 2026-12-09 "Retire turn_budget PreToolGate into post-allow TurnTelemetryRecorder facade": https://github.com/dmitry-ai/harness/issues/642
	# @used-by :meth:`RulesServerGate.__run_pipeline()`
	def __flush_telemetry(self, name: str, args: dict, decision: dict) -> None:
		# 2026-12-31
		# "Normalize cross-platform shell PreToolUse composition pipeline":
		# https://github.com/dmitry-ai/harness/issues/1491
		from Df.Harness.Command.ShellCallNormalizer import ShellCallNormalizer
		if 'allow' == decision.get('decision') and (name in ('edit_file', 'invoke_subagent', 'write_file') or ShellCallNormalizer.is_shell_tool(name)):
			from Df.Harness.Gate.PreToolDecisionComposer import PreToolDecisionComposer
			from Df.Harness.Gate.TurnTelemetryRecorder import TurnTelemetryRecorder
			eff_args = PreToolDecisionComposer.effective_args(args, decision)
			TurnTelemetryRecorder.record_allowed_telemetry(name, eff_args, self.__payload)
		# 2026-12-27 "Persist PreToolUse Issue-First receipts to eliminate TOCTOU drift": https://github.com/dmitry-ai/harness/issues/1031
		self.__flush_issue_first_receipt(name, args, decision)
	# 2026-12-27 "Scope PreToolUse gate pipelines under a shared TranscriptSpanReader session": https://github.com/dmitry-ai/harness/issues/1044
	# @used-by :meth:`RulesServerGate.__run_strict()`
	def __run_pipeline(self, name: str, args: dict, pending: dict) -> dict:
		from agent_tools.gates import run_pre_tool_gates
		# 2026-12-20 "Support Python data-model Xref edges and linked-worktree full-suite guard": https://github.com/dmitry-ai/harness/issues/796
		# 2026-12-23 "Register markdown_slop builtin gate and remove embedded RulesServerGate hook": https://github.com/dmitry-ai/harness/issues/859
		# 2026-12-26 "Wire SCOPE-1 policy overrides into PreToolUse and hook gate pipelines": https://github.com/dmitry-ai/harness/issues/983
		r = self.__apply_failfast(name, args, run_pre_tool_gates(name, args, self.__payload, record_stall=False, pending_deferrals=pending), cwd=self.__payload.get('cwd'), payload=self.__payload)
		# 2026-12-31
		# "Defer PreToolUse advisory flush across RulesServerGate fail-fast":
		# https://github.com/dmitry-ai/harness/issues/1519
		if 'allow' == r.get('decision') and pending.get('advisories'):
			from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
			r = PreToolRegistry.flush_deferred_advisories(r, pending)
		self.__flush_pending_deferrals(r, pending)
		self.__flush_telemetry(name, args, r)
		return r
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :meth:`RulesServerGate.run()`
	def __run_strict(self, name: str, args: dict) -> dict:
		# 2026-12-31
		# "Normalize cross-platform shell PreToolUse composition pipeline":
		# https://github.com/dmitry-ai/harness/issues/1491
		from Df.Harness.Command.ShellCallNormalizer import ShellCallNormalizer
		from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
		# 2026-12-27 "Scope PreToolUse gate pipelines under a shared TranscriptSpanReader session": https://github.com/dmitry-ai/harness/issues/1044
		from Df.Harness.Hook.TranscriptSpanReader import TranscriptSpanReader
		pending: dict = {}
		if name not in PreToolRegistry.BUILTIN_TOOLS_MANIFEST['stall_circuit'] and (not ShellCallNormalizer.is_shell_tool(name)):
			with TranscriptSpanReader.session():
				r = self.__run_pipeline(name, args, pending)
		else:
			from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
			from Df.Harness.Gate.PreToolDecisionComposer import PreToolDecisionComposer
			from Df.Harness.Gate.StallCircuitGate import StallCircuitGate
			with ActiveTurnPointer.scoped_turn_context(), TranscriptSpanReader.session():
				r = self.__run_pipeline(name, args, pending)
				eff_name = ShellCallNormalizer.canonical_tool_name(name)
				eff_args = ShellCallNormalizer.normalize_args(name, PreToolDecisionComposer.effective_args(args, r))
				StallCircuitGate().record_outcome(eff_name, eff_args, self.__payload, r, denied_gate=StallCircuitGate.extract_denied_gate(r.get('reason')), denied_reason=r.get('reason'))
		return r
	# 2026-12-02 "Implement StallCircuitState and StallCircuitGate zero-progress loop detector": https://github.com/dmitry-ai/harness/issues/537
	# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
	# @used-by :func:`check_rules_and_server_gate._evaluate_payload()`
	# @used-by tests/141–160/154.py::T154::t6
	# @used-by tests/201–220/209.py::T209::t4
	# @used-by tests/201–220/209.py::T209::t8
	# @used-by tests/201–220/216.py::T216::t7
	# @used-by tests/201–220/217.py::T217::t3
	# @used-by tests/201–220/219.py
	# @used-by tests/201–220/219.py::T219::t4
	# @used-by tests/201–220/219.py::T219::t5
	# @used-by tests/201–220/220.py
	# @used-by tests/201–220/220.py::T220::t4
	# @used-by tests/201–220/220.py::T220::t5
	# @used-by tests/21–40/26.py::T26::t2
	# @used-by tests/21–40/36.py
	# @used-by tests/21–40/36.py::T36::t13
	# @used-by tests/21–40/36.py::T36::t17
	# @used-by tests/221–240/226.py::T226::t4
	# @used-by tests/61–80/68.py
	# @used-by tests/61–80/68.py::T68::t8
	def run(self) -> dict:
		# 2026-12-30
		# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
		# https://github.com/dmitry-ai/harness/issues/1304
		from Df.Harness.Gate.FreestyleReadOnlyGuard import FreestyleReadOnlyGuard
		tool_call = self.__payload.get('toolCall', {})
		name, args = (tool_call.get('name', ''), tool_call.get('args', {}))
		if FreestyleReadOnlyGuard.is_fast_path_payload(self.__payload):
			from agent_tools.gates import run_pre_tool_gates
			r = run_pre_tool_gates(name, args, self.__payload, record_stall=False)
		else:
			r = self.__run_strict(name, args)
		return r
	# 2026-12-20 "Support Python data-model Xref edges and linked-worktree full-suite guard": https://github.com/dmitry-ai/harness/issues/796
	# @used-by :meth:`RulesServerGate.__run_pipeline()`
	@staticmethod
	def __apply_failfast(name: str, args: dict, decision: dict, cwd: str | None=None, *, payload: dict | None=None) -> dict:
		# 2026-12-31
		# "Normalize cross-platform shell PreToolUse composition pipeline":
		# https://github.com/dmitry-ai/harness/issues/1491
		from Df.Harness.Command.ShellCallNormalizer import ShellCallNormalizer
		r = decision
		if ShellCallNormalizer.is_shell_tool(name) and 'allow' == decision.get('decision'):
			# 2026-12-31
			# "Rewrite compound test commands in FailfastGate":
			# https://github.com/dmitry-ai/harness/issues/1548
			from Df.Harness.Gate.FailfastGate import FailfastGate
			from Df.Harness.Gate.PreToolDecisionComposer import PreToolDecisionComposer
			from agent_tools.failfast_gate import evaluate_pre_tool_use_test_failfast
			eff_args = ShellCallNormalizer.normalize_args(name, PreToolDecisionComposer.effective_args(args, decision))
			ff_err, ff_overwrite = evaluate_pre_tool_use_test_failfast(name, eff_args, cwd=cwd)
			# 2026-12-26 "Wire SCOPE-1 policy overrides into PreToolUse and hook gate pipelines": https://github.com/dmitry-ai/harness/issues/983
			if ff_err or ff_overwrite:
				from Df.Harness.Aspect.StageAdapter import StageAdapter
				from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
				if not GateEnforcementPolicy.allows_hook_gate('test_failfast', StageAdapter.resolve_policy_for_pre_tool(payload), surface='shell'):
					cmd_key = ShellCallNormalizer.primary_cmd_key(args)
					r = {'decision': 'deny', 'reason': f'REJECTED ({FailfastGate.NAME}): {ff_err}'} if ff_err else PreToolDecisionComposer.merge_allow(decision, {'decision': 'allow', 'overwrite': ff_overwrite, 'reason': f'{FailfastGate.NAME}: Normalized test command fail-fast and WaitMsBeforeAsync.'}, cmd_key=cmd_key)
		return r
	# 2026-12-02 "Enforce GateEnforcementPolicy with standalone FILE-6 guard and journal telemetry": https://github.com/dmitry-ai/harness/issues/525
	# @used-by :meth:`RulesServerGate.__run_pipeline()`
	@staticmethod
	def __flush_pending_deferrals(decision: dict, pending_deferrals: dict) -> None:
		if 'allow' == decision.get('decision') and pending_deferrals.get('gates'):
			from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
			GateEnforcementPolicy.flush_deferred_pre_tools(pending_deferrals)