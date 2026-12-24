# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-12-24 "Retire legacy regex consent and journal opt-out parsers into AspectCatalog": https://github.com/dmitry-ai/harness/issues/874
from Df.Harness.Gate.LitePromptSpecification import LitePromptSpecification
import re
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
class AskQuestionGate:
	NAME = 'SCOPE-2-ASK-QUESTION-GATE'
	PRIORITY = 97
	TOOLS = frozenset({'ask_question'})
	__EXPLICIT_STOP_RE = re.compile(r'(?i)(?:stop\s+(?:the|this)\s+turn|end\s+(?:the|this)\s+turn|return\s+control|pause\s+(?:the|this)\s+turn|\u043e\u0441\u0442\u0430\u043d\u043e\u0432\w*\s+\u0445\u043e\u0434|\u0437\u0430\u0432\u0435\u0440\u0448\w*\s+\u0445\u043e\u0434\s+\u0431\u0435\u0437|\u0432\u0435\u0440\u043d\w*\s+\u0443\u043f\u0440\u0430\u0432\u043b\u0435\u043d\u0438)')
	__STOP_GATE_RE = re.compile(r'(?i)stop\s+gate')
	# @used-by :meth:`AskQuestionGate.check()`
	@staticmethod
	def __check_item(item: dict) -> str | None:
		q_text = str(item.get('question') or '')
		opts = [str(opt or '') for opt in (item.get('options') or ())]
		combined = '\n'.join((q_text, *opts))
		# 2026-12-24 "Retire legacy regex consent and journal opt-out parsers into AspectCatalog": https://github.com/dmitry-ai/harness/issues/874
		is_bypass = bool(LitePromptSpecification.PARKING_RE.search(combined) or AskQuestionGate.__STOP_GATE_RE.search(combined))
		if is_bypass and (not LitePromptSpecification.is_sanctioned_lite_prompt(q_text, opts)):
			r: str | None = 'SCOPE-2-ASK-QUESTION-GATE: Do not use ask_question to park a blocked turn or bypass Stop Gate; document the blocker in \ua616/data/continuation.md and exit via harness.py answer-prepare --blocked-report.'
		elif any((AskQuestionGate.__is_undisclosed_deferral(opt) for opt in opts)):
			r = 'SCOPE-2-ASK-QUESTION-GATE: Do not recommend undisclosed mid-turn scope deferral (continuation.md / phased cutoff) under (Recommended); execute the full explicit request or explicitly warn that the turn will stop and return control before completing remaining items.'
		else:
			r = None
		return r
	# @used-by :meth:`AskQuestionGate.__check_item()`
	@staticmethod
	def __is_undisclosed_deferral(option: str) -> bool:
		return bool(LitePromptSpecification.RECOMMENDED_RE.search(option) and LitePromptSpecification.DEFERRAL_RE.search(option) and (not AskQuestionGate.__EXPLICIT_STOP_RE.search(option)))
	# @used-by :func:`agent_tools.gates.ask_question_gate.check()`
	# @used-by :meth:`test_df_harness_s11_wave2b.DfHarnessS11Wave2bTests.test_gate_classes_enforce_python_and_pretool_checks()`
	# @used-by :meth:`test_df_harness_s11_wave2b_gate.DfHarnessS11Wave2bGateTests.test_gate_analyzers_and_checkers()`
	# @used-by :meth:`test_lite_override_store_and_cli.LiteOverrideStoreAndCliTests.test_ask_question_gate_allows_sanctioned_lite_prompt_and_keeps_blocks()`
	# @used-by :meth:`test_lite_override_store_and_cli.LiteOverrideStoreAndCliTests.test_r1_f3_f4_f5_f6_prompt_hardening_store_invariants_cli_errors_and_evidence_scanners()`
	# @used-by :meth:`test_lite_override_store_and_cli.LiteOverrideStoreAndCliTests.test_r2_multiline_ru_parking_and_good_blocker_prompts()`
	# @used-by :meth:`test_stage4c_contract_cleanup.Stage4cContractCleanupTests.test_02_lite_prompt_specification_and_ask_question_gate_preserve_prompt_rules()`
	def check(self, name: str, args: dict, payload: dict | None=None) -> str | None:
		r: str | None = None
		if 'ask_question' == name:
			questions = (args or {}).get('questions')
			if isinstance(questions, list):
				for item in questions:
					if isinstance(item, dict):
						hit = AskQuestionGate.__check_item(item)
						if None is not hit:
							r = hit
							break
		return r
