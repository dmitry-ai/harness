# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Add RecoveryExemptionPolicy and migrate StallCircuitGate to ActiveTurnPointer": https://github.com/dmitry-ai/harness/issues/639
from __future__ import annotations
from typing import Any
from Df.Harness.Command.CommandParser import CommandParser
from Df.Harness.Command.ShellLexer import ShellLexer
_AGENT_DIRS = frozenset({'\ua616', '.agents'})
_SAFE_PYTHON_FLAGS = frozenset({'-B', '-E', '-I', '-O', '-OO', '-S', '-X', '-b', '-bb', '-s', '-u', '-v', '-x'})
_SHELL_FORBIDDEN_CHARS = frozenset({'&', "'", ';', '<', '>', '^', '|', '\u2018', '\u2019', '\u201a', '\u201b', '\u201c', '\u201d', '\u201e'})
_SHELL_UNSAFE_SEQS = ('$(', "$'", '`', '\\"', "\\'")
class RecoveryExemptionPolicy:
	# @used-by :meth:`RecoveryExemptionPolicy.is_recovery_command()`
	@staticmethod
	def __has_shell_metachars(cmd: str) -> bool:
		return any((seq in cmd for seq in _SHELL_UNSAFE_SEQS)) or any((ch in _SHELL_FORBIDDEN_CHARS for ch in cmd)) or RecoveryExemptionPolicy.__has_unquoted_parens(cmd)
	# @used-by :meth:`RecoveryExemptionPolicy.__has_shell_metachars()`
	@staticmethod
	def __has_unquoted_parens(cmd: str) -> bool:
		r, in_dq = (False, False)
		for ch in cmd:
			if '"' == ch:
				in_dq = not in_dq
			elif (not in_dq) and ch in ('(', ')'):
				r = True
				break
		return r or in_dq
	# @used-by :meth:`RecoveryExemptionPolicy.is_recovery_command()`
	@staticmethod
	def __is_clean_prefix_token(tok: str) -> bool:
		return '"' not in tok or (2 <= len(tok) and '"' == tok[0] and '"' == tok[-1] and '"' not in tok[1:-1])
	# @used-by :meth:`RecoveryExemptionPolicy.is_recovery_exempt()`
	# @used-by :meth:`test_recovery_exemption_policy.RecoveryExemptionPolicyTests.test_02_recovery_command_allows_clean_cygwin_and_pwsh_utf8_and_rejects_metachars_and_ps51()`
	@classmethod
	def is_recovery_command(cls, args: dict[str, Any] | None) -> bool:
		cmd = str((args or {}).get('CommandLine') or (args or {}).get('command') or '').strip()
		r = False
		if cmd and '\n' not in cmd and '\r' not in cmd and (not cls.__has_shell_metachars(cmd)) and CommandParser.is_clean_harness_recovery(cmd):
			inv = CommandParser.parse_first(cmd)
			toks = ShellLexer(cmd).tokenize()
			if None is not inv and (not inv.wrappers) and (not inv.env_overrides) and (not inv.w_options) and set(inv.python_flags).issubset(_SAFE_PYTHON_FLAGS):
				r = all(('word' == t.kind and cls.__is_clean_prefix_token(t.raw) for t in toks))
		return r
	# @used-by :meth:`Df.Harness.Gate.StallCircuitGate.StallCircuitGate.__resolve_state()`
	# @used-by :meth:`Df.Harness.Gate.TurnTelemetryRecorder.TurnTelemetryRecorder.record_allowed_step_telemetry()`
	# @used-by :meth:`test_recovery_exemption_policy.RecoveryExemptionPolicyTests.test_01_recovery_write_allows_continuation_and_any_scratch_md_and_rejects_traversal_and_non_md()`
	# @used-by :meth:`test_recovery_exemption_policy.RecoveryExemptionPolicyTests.test_02_recovery_command_allows_clean_cygwin_and_pwsh_utf8_and_rejects_metachars_and_ps51()`
	# @used-by :meth:`test_tdd_receipts_and_command_consumers.TestTddReceiptsAndCommandConsumers.test_cdp_bypass_trace_review_and_gate_consumers_quine_safe()`
	# @used-by :meth:`test_turn_budget_pretool_gate.TurnBudgetPreToolGateTests.test_pre_tool_gate_recovery_exemptions_pass_through_when_tripped_and_reject_chaining()`
	# @used-by :meth:`test_turn_budget_pretool_gate.TurnBudgetPreToolGateTests.test_pre_tool_gate_recovery_exemptions_reject_attached_flags_glued_quotes_substitution_and_redirection()`
	# @used-by :meth:`test_upwork_workflow_roundtrip_and_cold_budget.UpworkWorkflowRoundtripAndColdBudgetTests.test_02_recovery_exemptions_cygwin_pwsh_utf8_and_stall_circuit_denial_isolation()`
	@classmethod
	def is_recovery_exempt(cls, name: str, args: dict[str, Any] | None) -> bool:
		eff_args = args or {}
		if 'run_command' == name:
			r = cls.is_recovery_command(eff_args)
		elif name in ('edit_file', 'write_file'):
			r = cls.is_recovery_write(eff_args)
		else:
			r = False
		return r
	# @used-by :meth:`RecoveryExemptionPolicy.is_recovery_exempt()`
	# @used-by :meth:`test_recovery_exemption_policy.RecoveryExemptionPolicyTests.test_01_recovery_write_allows_continuation_and_any_scratch_md_and_rejects_traversal_and_non_md()`
	@staticmethod
	def is_recovery_write(args: dict[str, Any] | None) -> bool:
		eff_args = args or {}
		raw = str(eff_args.get('Path') or eff_args.get('path') or eff_args.get('TargetFile') or '').strip()
		norm = raw.replace('\\', '/').lower()
		parts = [p for p in norm.split('/') if p and '.' != p]
		is_cont = 3 <= len(parts) and parts[-3] in _AGENT_DIRS and ('data', 'continuation.md') == tuple(parts[-2:])
		is_scratch = 4 <= len(parts) and parts[-4] in _AGENT_DIRS and ('data', 'scratch') == tuple(parts[-3:-1]) and parts[-1].endswith('.md') and 3 < len(parts[-1])
		return bool(norm) and '\x00' not in norm and (not norm.endswith('/')) and '..' not in parts and (is_cont or is_scratch)