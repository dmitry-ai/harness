# 2026-12-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-02 "Implement StallCircuitState and StallCircuitGate zero-progress loop detector": https://github.com/dmitry-ai/harness/issues/537
from __future__ import annotations
from pathlib import Path
# 2026-12-08 "Add RecoveryExemptionPolicy and migrate StallCircuitGate to ActiveTurnPointer": https://github.com/dmitry-ai/harness/issues/639
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
from Df.Harness.Gate.RecoveryExemptionPolicy import RecoveryExemptionPolicy
from Df.Harness.Gate.StallCircuitState import StallCircuitState
import re
_GATE_NAME_RE = re.compile(r'^REJECTED\s*\(([^)]+)\)\s*:', re.I)
# @used-by :mod:`agent_tools.gates.stall_circuit`
class StallCircuitGate:
	NAME = 'STALL-CIRCUIT-GATE'
	PRIORITY = 5
	TOOLS = frozenset({'edit_file', 'invoke_subagent', 'run_command', 'write_file'})
	# @used-by :func:`agent_tools.gates.stall_circuit.check()`
	# @used-by :meth:`Df.Harness.Aspect.Observers.StallCircuitObserver.StallCircuitObserver.on_decision()`
	# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__record_stall_outcome()`
	# @used-by :meth:`Df.Harness.Hook.RulesServerGate.RulesServerGate.run()`
	# @used-by :meth:`test_stall_circuit_breaker.StallCircuitBreakerTests.test_read_only_untracked_and_child_conversations_skip_with_zero_files()`
	# @used-by :meth:`test_upwork_workflow_roundtrip_and_cold_budget.UpworkWorkflowRoundtripAndColdBudgetTests.test_02_recovery_exemptions_cygwin_pwsh_utf8_and_stall_circuit_denial_isolation()`
	# @used-by :meth:`test_upwork_workflow_roundtrip_and_cold_budget.UpworkWorkflowRoundtripAndColdBudgetTests.test_03_upwork_150_plus_calls_rework_round_and_probe_error_hydration_e2e()`
	def __init__(self, *, backend_override: Path | None=None, settings_fn=None, max_consecutive_denials: int=StallCircuitState.MAX_CONSECUTIVE_IDENTICAL_DENIALS) -> None:
		self.__backend_override = backend_override
		self.__settings_fn = settings_fn
		self.__max_denials = max_consecutive_denials
	# 2026-12-08 "Add RecoveryExemptionPolicy and migrate StallCircuitGate to ActiveTurnPointer": https://github.com/dmitry-ai/harness/issues/639
	# @used-by :meth:`StallCircuitGate.check()`
	# @used-by :meth:`StallCircuitGate.record_outcome()`
	def __resolve_state(self, name: str, args: dict | None, payload: dict | None) -> StallCircuitState | None:
		r: StallCircuitState | None = None
		if name in StallCircuitGate.TOOLS and isinstance(payload, dict) and (not RecoveryExemptionPolicy.is_recovery_exempt(name, args or {})):
			binding = ActiveTurnPointer.resolve_turn_context(payload, backend_override=self.__backend_override, settings_fn=self.__settings_fn)
			if None is not binding:
				r = StallCircuitState(binding['turns_dir'], binding['turn_key'], binding['session_id'], max_consecutive_denials=self.__max_denials)
		return r
	# @used-by :func:`agent_tools.gates.stall_circuit.check()`
	# @used-by :meth:`test_stall_circuit_breaker.StallCircuitBreakerTests.test_read_only_untracked_and_child_conversations_skip_with_zero_files()`
	# @used-by :meth:`test_upwork_workflow_roundtrip_and_cold_budget.UpworkWorkflowRoundtripAndColdBudgetTests.test_02_recovery_exemptions_cygwin_pwsh_utf8_and_stall_circuit_denial_isolation()`
	# @used-by :meth:`test_upwork_workflow_roundtrip_and_cold_budget.UpworkWorkflowRoundtripAndColdBudgetTests.test_03_upwork_150_plus_calls_rework_round_and_probe_error_hydration_e2e()`
	def check(self, name: str, args: dict, payload: dict | None=None) -> str | None:
		state = self.__resolve_state(name, args, payload)
		return state.check_allowed() if None is not state else None
	# @used-by :meth:`Df.Harness.Hook.RulesServerGate.RulesServerGate.run()`
	# @used-by :meth:`StallCircuitGate.record_outcome()`
	@staticmethod
	def extract_denied_gate(reason: str | None) -> str | None:
		m = _GATE_NAME_RE.search(str(reason or '').strip())
		return m.group(1).strip() if None is not m else None
	# @used-by :meth:`Df.Harness.Aspect.Observers.StallCircuitObserver.StallCircuitObserver.on_decision()`
	# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__record_stall_outcome()`
	# @used-by :meth:`Df.Harness.Hook.RulesServerGate.RulesServerGate.run()`
	# @used-by :meth:`test_stall_circuit_breaker.StallCircuitBreakerTests.test_read_only_untracked_and_child_conversations_skip_with_zero_files()`
	# @used-by :meth:`test_upwork_workflow_roundtrip_and_cold_budget.UpworkWorkflowRoundtripAndColdBudgetTests.test_02_recovery_exemptions_cygwin_pwsh_utf8_and_stall_circuit_denial_isolation()`
	# @used-by :meth:`test_upwork_workflow_roundtrip_and_cold_budget.UpworkWorkflowRoundtripAndColdBudgetTests.test_03_upwork_150_plus_calls_rework_round_and_probe_error_hydration_e2e()`
	def record_outcome(self, name: str, args: dict, payload: dict | None, decision: dict, *, denied_gate: str | None=None, denied_reason: str | None=None) -> None:
		state = self.__resolve_state(name, args, payload)
		if None is not state and isinstance(decision, dict):
			verdict = decision.get('decision')
			if 'allow' == verdict:
				state.record_progress()
			elif 'deny' == verdict:
				gate = denied_gate or StallCircuitGate.extract_denied_gate(decision.get('reason'))
				if gate and StallCircuitGate.NAME != gate:
					state.record_denial(gate, denied_reason or str(decision.get('reason') or ''))
