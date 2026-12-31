# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from typing import Any
# 2026-12-31
# "Normalize cross-platform shell PreToolUse composition pipeline":
# https://github.com/dmitry-ai/harness/issues/1491
class ShellCallNormalizer:
	CMD_KEYS = ('CommandLine', 'command', 'cmd')
	SHELL_TOOLS = frozenset({'bash', 'exec', 'exec_command', 'run_command', 'shell'})
	# 2026-12-31
	# "Normalize cross-platform shell PreToolUse composition pipeline":
	# https://github.com/dmitry-ai/harness/issues/1491
	# @used-by :meth:`Df.Harness.Gate.PreToolPostAllowRecorder.PreToolPostAllowRecorder.__record_issue_first_receipt()`
	# @used-by :meth:`Df.Harness.Gate.PreToolPostAllowRecorder.PreToolPostAllowRecorder.record_stall_outcome()`
	# @used-by :meth:`Df.Harness.Gate.PreToolPostAllowRecorder.PreToolPostAllowRecorder.record_unresolved_action()`
	# @used-by :meth:`Df.Harness.Gate.TurnTelemetryRecorder.TurnTelemetryRecorder.record_allowed_step_telemetry()`
	# @used-by :meth:`Df.Harness.Hook.RulesServerGate.RulesServerGate.__flush_issue_first_receipt()`
	# @used-by :meth:`Df.Harness.Hook.RulesServerGate.RulesServerGate.__run_strict()`
	# @used-by tests/201–220/209.py::T209::t1
	@classmethod
	def canonical_tool_name(cls, name: str | None) -> str:
		raw = str(name or '').strip()
		return 'run_command' if raw in cls.SHELL_TOOLS else raw
	# 2026-12-31
	# "Normalize cross-platform shell PreToolUse composition pipeline":
	# https://github.com/dmitry-ai/harness/issues/1491
	# @used-by :func:`agent_tools.gates.subprocess_hygiene.check()`
	# @used-by :meth:`Df.Harness.Gate.LegacyPowerShellGate.LegacyPowerShellGate.check()`
	# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__is_priority0_emergency_cli()`
	# @used-by :meth:`Df.Harness.Gate.ServerHygieneGate.ServerHygieneGate.check()`
	# @used-by :meth:`Df.Harness.Gate.TurnTelemetryRecorder.TurnTelemetryRecorder.__collect_write_targets()`
	# @used-by :meth:`ShellCallNormalizer.normalize_args()`
	@classmethod
	def extract_command(cls, args: Mapping[str, Any] | None) -> str:
		src = args if isinstance(args, Mapping) else {}
		return next((val for key in cls.CMD_KEYS if isinstance((val := src.get(key)), str) and val.strip()), '')
	# 2026-12-31
	# "Normalize cross-platform shell PreToolUse composition pipeline":
	# https://github.com/dmitry-ai/harness/issues/1491
	# @used-by :func:`agent_tools.gates.subprocess_hygiene.check()`
	# @used-by :meth:`Df.Harness.Aspect.FailfastMutator.FailfastMutator.mutate()`
	# @used-by :meth:`Df.Harness.Gate.ExternalWriteGate.ExternalWriteGate.check()`
	# @used-by :meth:`Df.Harness.Gate.FailfastGate.FailfastGate.evaluate()`
	# @used-by :meth:`Df.Harness.Gate.IssueFirstPreToolGate.IssueFirstPreToolGate.check()`
	# @used-by :meth:`Df.Harness.Gate.JournalWriteGate.JournalWriteGate.__policy_allows_journal()`
	# @used-by :meth:`Df.Harness.Gate.JournalWriteGate.JournalWriteGate.check()`
	# @used-by :meth:`Df.Harness.Gate.LegacyPowerShellGate.LegacyPowerShellGate.check()`
	# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__run_chain()`
	# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__tool_matches()`
	# @used-by :meth:`Df.Harness.Gate.ServerHygieneGate.ServerHygieneGate.check()`
	# @used-by :meth:`Df.Harness.Gate.SubprocessHygienePreToolGate.SubprocessHygienePreToolGate.check()`
	# @used-by :meth:`Df.Harness.Gate.TddPreToolGate.TddPreToolGate.check()`
	# @used-by :meth:`Df.Harness.Gate.TurnTelemetryRecorder.TurnTelemetryRecorder.__collect_write_targets()`
	# @used-by :meth:`Df.Harness.Hook.RulesServerGate.RulesServerGate.__apply_failfast()`
	# @used-by :meth:`Df.Harness.Hook.RulesServerGate.RulesServerGate.__flush_issue_first_receipt()`
	# @used-by :meth:`Df.Harness.Hook.RulesServerGate.RulesServerGate.__flush_telemetry()`
	# @used-by :meth:`Df.Harness.Hook.RulesServerGate.RulesServerGate.__run_strict()`
	# @used-by :meth:`ShellCallNormalizer.normalize_args()`
	# @used-by tests/201–220/209.py::T209::t1
	@classmethod
	def is_shell_tool(cls, name: str | None) -> bool:
		return str(name or '').strip() in cls.SHELL_TOOLS
	# 2026-12-31
	# "Normalize cross-platform shell PreToolUse composition pipeline":
	# https://github.com/dmitry-ai/harness/issues/1491
	# @used-by :meth:`Df.Harness.Gate.ExternalWriteGate.ExternalWriteGate.check()`
	# @used-by :meth:`Df.Harness.Gate.FailfastGate.FailfastGate.evaluate()`
	# @used-by :meth:`Df.Harness.Gate.IssueFirstPreToolGate.IssueFirstPreToolGate.check()`
	# @used-by :meth:`Df.Harness.Gate.JournalWriteGate.JournalWriteGate.check()`
	# @used-by :meth:`Df.Harness.Gate.PreToolPostAllowRecorder.PreToolPostAllowRecorder.__record_issue_first_receipt()`
	# @used-by :meth:`Df.Harness.Gate.PreToolPostAllowRecorder.PreToolPostAllowRecorder.record_stall_outcome()`
	# @used-by :meth:`Df.Harness.Gate.PreToolPostAllowRecorder.PreToolPostAllowRecorder.record_unresolved_action()`
	# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__run_chain()`
	# @used-by :meth:`Df.Harness.Gate.ServerHygieneGate.ServerHygieneGate.check()`
	# @used-by :meth:`Df.Harness.Gate.SubprocessHygienePreToolGate.SubprocessHygienePreToolGate.check()`
	# @used-by :meth:`Df.Harness.Gate.TddPreToolGate.TddPreToolGate.check()`
	# @used-by :meth:`Df.Harness.Gate.TurnTelemetryRecorder.TurnTelemetryRecorder.record_allowed_step_telemetry()`
	# @used-by :meth:`Df.Harness.Hook.RulesServerGate.RulesServerGate.__apply_failfast()`
	# @used-by :meth:`Df.Harness.Hook.RulesServerGate.RulesServerGate.__flush_issue_first_receipt()`
	# @used-by :meth:`Df.Harness.Hook.RulesServerGate.RulesServerGate.__run_strict()`
	# @used-by tests/201–220/209.py::T209::t1
	@classmethod
	def normalize_args(cls, name: str, args: Mapping[str, Any] | None) -> dict[str, Any]:
		out = dict(args) if isinstance(args, Mapping) else {}
		if cls.is_shell_tool(name) and (not isinstance(out.get('CommandLine'), str) or (not out['CommandLine'].strip())):
			cmd = cls.extract_command(out)
			if cmd:
				out['CommandLine'] = cmd
		return out
	# 2026-12-31
	# "Normalize cross-platform shell PreToolUse composition pipeline":
	# https://github.com/dmitry-ai/harness/issues/1491
	# @used-by :meth:`Df.Harness.Gate.FailfastGate.FailfastGate.evaluate()`
	# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__run_chain()`
	# @used-by :meth:`Df.Harness.Gate.SubprocessHygienePreToolGate.SubprocessHygienePreToolGate.__check_shell()`
	# @used-by :meth:`Df.Harness.Hook.RulesServerGate.RulesServerGate.__apply_failfast()`
	# @used-by tests/201–220/209.py::T209::t1
	@classmethod
	def primary_cmd_key(cls, args: Mapping[str, Any] | None) -> str:
		src = args if isinstance(args, Mapping) else {}
		return next((key for key in cls.CMD_KEYS if key in src and isinstance(src.get(key), str)), 'CommandLine')