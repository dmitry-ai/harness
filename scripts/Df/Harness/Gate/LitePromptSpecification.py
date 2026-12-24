# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Retire legacy regex consent and journal opt-out parsers into AspectCatalog": https://github.com/dmitry-ai/harness/issues/874
from __future__ import annotations
from collections.abc import Sequence
import re
class LitePromptSpecification:
	DEFERRAL_RE = re.compile(r'(?is)(?:continuation\.md|\b(?:defer|phased|next\s+turn|later\s+turn|subsequent\s+turn|split\s+across\s+turns)\b|\bphase\s*1\b.*\b(?:phase\s*2|later|next|defer|continuation)|\u043f\u043e\u044d\u0442\u0430\u043f\u043d|\u043e\u0442\u043b\u043e\u0436\u0438\u0442|\u043f\u0435\u0440\u0435\u043d\u0435\u0441\u0442\u0438\s+(?:\u0432|\u043d\u0430)\s+(?:\u0441\u043b\u0435\u0434\u0443\u044e\u0449|\u0434\u0440\u0443\u0433|\u043e\u0442\u0434\u0435\u043b\u044c\u043d)|\u0441\u043b\u0435\u0434\u0443\u044e\u0449\w*\s+(?:\u0445\u043e\u0434|\u043f\u0440\u043e\u0445\u043e\u0434)|\u0444\u0430\u0437\w*\s*1\b.*\u0444\u0430\u0437\w*\s*2)')
	PARKING_RE = re.compile(r'(?is)(?:confirm\s+when\s+.*(?:fix(?:es)?|patch(?:es)?|blocker|harness|hook|bug)\s+.*(?:applied|resolved|fixed|done|ready)|wait\s+for\s+.*(?:harness|hook|blocker)\s+fix|\u043f\u043e\u0434\u0442\u0432\u0435\u0440\u0434\w*[,\s]+\u043a\u043e\u0433\u0434\u0430\s+.*(?:\u0438\u0441\u043f\u0440\u0430\u0432\u043b\u0435\u043d|\u0431\u043b\u043e\u043a\u0435\u0440|\u0445\u0443\u043a|harness).*(?:\u043f\u0440\u0438\u043c\u0435\u043d|\u0443\u0441\u0442\u0440\u0430\u043d|\u0433\u043e\u0442\u043e\u0432)|(?:\u043f\u0440\u043e\u0434\u043e\u043b\u0436\u0438\u0442\u044c|\u0432\u043e\u0437\u043e\u0431\u043d\u043e\u0432\u0438\u0442\u044c)\s+\u043f\u043e\u0441\u043b\u0435\s+(?:\u0438\u0441\u043f\u0440\u0430\u0432\u043b\u0435\u043d|\u043f\u043e\u0447\u0438\u043d\u043a|\u0443\u0441\u0442\u0440\u0430\u043d\u0435\u043d))')
	RECOMMENDED_RE = re.compile(r'(?i)(?:\(\s*(?:recommended|\u0440\u0435\u043a\u043e\u043c\u0435\u043d\u0434\u0443\u0435\u0442\u0441\u044f|\u0440\u0435\u043a\u043e\u043c\u0435\u043d\u0434\u0443\u0435\u043c\u044b\u0439)\s*\)|\brecommended\b)')
	__FORBIDDEN_LITE_PROMPT_RE = re.compile(r'(?is)(?:(?:bypass|disable|skip)\s+(?:the\s+)?stop\s+gate|\bpause\b[^.]{0,80}\buntil\b|\bwait\b[^.]{0,80}\buntil\b|\bpark(?:ing|ed)?\b|\bpermanent(?:ly)?\b|\u043f\u043e\u0441\u0442\u043e\u044f\u043d\u043d\w*|(?:\u043e\u0431\u043e\u0439\u0442\u0438|\u043e\u0431\u0445\u043e\u0434\w*|\u043e\u0442\u043a\u043b\u044e\u0447\w*|\u043f\u0440\u043e\u043f\u0443\u0441\u0442\w*)\s+stop\s+gate|(?:\u043f\u043e\u0434\u043e\u0436\u0434\w*|\u0436\u0434\u0430\u0442\u044c|\u043f\u0430\u0443\u0437\w*|\u043f\u0440\u0438\u043e\u0441\u0442\u0430\u043d\u043e\u0432\w*)[^.]{0,80}(?:(?<![\w-])\u043f\u043e\u043a\u0430(?![\w-])|(?<![\w-])\u0434\u043e(?![\w-])))')
	__LITE_TOKEN_RE = re.compile(r'(?i)(?<![\w-])(?:lite|\u043b\u0430\u0439\u0442\w*|\u043e\u0431\u043b\u0435\u0433\u0447[\u0435\u0451]\u043d\u043d\w*)(?![\w-])')
	__NEGATIVE_RE = re.compile(r"(?im)(?:^\s*(?:A\d+:\s*)?(?:no|nope|nah|not|skip|decline|reject|deny|cancel|revoke|stop(?!\s+gate\b)|\u043d\u0435\u0442|\u043d\u0435\u0430|\u043e\u0442\u043a\u043b\u043e\u043d\w*|\u043e\u0442\u043c\u0435\u043d\w*|\u043e\u0442\u043a\u0430\u0437\w*|\u0437\u0430\u043f\u0440\u0435\u0442\w*|\u0432\u044b\u043a\u043b\u044e\u0447\w*|\u043e\u0442\u043e\u0437\u0432\w*|\u043e\u0442\u0437\u044b\u0432\w*)(?![\w-])|\b(?:no|nope|nah|do\s+not|don't|dont|never|cannot|can't|cant|not|without|skip|refuse|decline|reject|deny|forbid|disable[ds]?|disallow(?:ed)?|cancel(?:ed|led)?|abort(?:ed)?|withdraw(?:n)?|hold\s+off|instead\s+of|revoke[ds]?|(?:keep|leave|turn|switch)\s+(?:\S+\s+){0,5}off|stop(?!\s+gate\b))\b|(?<![\w-])(?:lite|\u043b\u0430\u0439\u0442\w*|\u043e\u0431\u043b\u0435\u0433\u0447[\u0435\u0451]\u043d\u043d\w*)(?:\s+\S+){0,4}\s+off\b|(?<![\w-])\u043d\u0435\s+|(?<![\w-])(?:\u043e\u0442\u043a\u043b\u043e\u043d\w*|\u0437\u0430\u043f\u0440\u0435\u0442\w*|\u0437\u0430\u043f\u0440\u0435\u0449\w*|\u043e\u0442\u043a\u0430\u0437\w*|\u043e\u0442\u043c\u0435\u043d\w*|\u043e\u0442\u043a\u043b\u044e\u0447\w*|\u0432\u044b\u043a\u043b\u044e\u0447\w*|\u043e\u0442\u043e\u0437\u0432\w*|\u043e\u0442\u0437\u044b\u0432\w*|\u0432\u043c\u0435\u0441\u0442\u043e|\u0431\u0435\u0437\s+(?:\S+\s+){0,2}(?:lite|\u043b\u0430\u0439\u0442\w*|\u043e\u0431\u043b\u0435\u0433\u0447[\u0435\u0451]\u043d\u043d\w*)|\u043d\u0435\u0442|\u043d\u0435\u0430)(?![\w-]))")
	__ONE_SHOT_SCOPE_RE = re.compile(r'(?i)(?:one[- ]shot|per[- ]turn|single[- ]turn|this\s+turn|current\s+turn|\u043e\u0434\u043d\u043e\u0440\u0430\u0437\w*|\u043d\u0430\s+(?:\u044d\u0442\u043e\u0442|\u0442\u0435\u043a\u0443\u0449\w*)\s+\u0445\u043e\u0434|\u0434\u043b\u044f\s+\u0442\u0435\u043a\u0443\u0449\w*\s+\u0445\u043e\u0434)')
	__STRICT_OR_DECLINE_OPT_RE = re.compile(r"(?i)(?:(?<![\w-])(?:strict|\u0441\u0442\u0440\u043e\u0433\w*)(?![\w-])|\bdecline\b|\bdo\s+not\s+enable\b|\bdon't\s+enable\b|\bno,\s*|\u043d\u0435\s+\u0432\u043a\u043b\u044e\u0447\w*|\u043e\u0442\u043a\u043b\u043e\u043d\w*|\u043e\u0442\u043a\u0430\u0437\w*)")
	__STRICT_PREF_RE = re.compile(r'(?i)(?:(?<![\w-])(?:strict|\u0441\u0442\u0440\u043e\u0433\w*)(?![\w-])(?!\s+(?:mode\s+)?resumes?\b)|\b(?:normal|default|full|standard|current)\s+mode\b(?!\s+resumes?\b)|(?<![\w-])(?:\u043e\u0431\u044b\u0447\u043d\w*|\u043f\u043e\u043b\u043d\w*|\u0441\u0442\u0430\u043d\u0434\u0430\u0440\u0442\w*|\u0442\u0435\u043a\u0443\u0449\w*)\s+\u0440\u0435\u0436\u0438\u043c\w*)')
	# @used-by :meth:`LitePromptSpecification.__is_strict_option()`
	# @used-by :meth:`LitePromptSpecification.is_sanctioned_lite_prompt()`
	@classmethod
	def __is_lite_option(cls, option: str) -> bool:
		return bool(cls.__LITE_TOKEN_RE.search(option) and (not cls.__is_refusal(option)))
	# @used-by :meth:`LitePromptSpecification.__is_lite_option()`
	@classmethod
	def __is_refusal(cls, text: str) -> bool:
		return bool(cls.__NEGATIVE_RE.search(text) or cls.__STRICT_PREF_RE.search(text))
	# @used-by :meth:`LitePromptSpecification.is_sanctioned_lite_prompt()`
	@classmethod
	def __is_strict_option(cls, option: str) -> bool:
		return bool(cls.__STRICT_OR_DECLINE_OPT_RE.search(option) and (not cls.__is_lite_option(option)))
	# @used-by :meth:`LitePromptSpecification.is_sanctioned_lite_prompt()`
	@classmethod
	def __is_undisclosed_deferral(cls, option: str) -> bool:
		return bool(cls.RECOMMENDED_RE.search(option) and cls.DEFERRAL_RE.search(option))
	# @used-by :meth:`Df.Harness.Gate.AskQuestionGate.AskQuestionGate.__check_item()`
	# @used-by :meth:`test_lite_override_store_and_cli.LiteOverrideStoreAndCliTests.test_ask_question_gate_allows_sanctioned_lite_prompt_and_keeps_blocks()`
	# @used-by :meth:`test_lite_override_store_and_cli.LiteOverrideStoreAndCliTests.test_r1_f3_f4_f5_f6_prompt_hardening_store_invariants_cli_errors_and_evidence_scanners()`
	# @used-by :meth:`test_lite_override_store_and_cli.LiteOverrideStoreAndCliTests.test_r2_multiline_ru_parking_and_good_blocker_prompts()`
	# @used-by :meth:`test_stage4c_contract_cleanup.Stage4cContractCleanupTests.test_02_lite_prompt_specification_and_ask_question_gate_preserve_prompt_rules()`
	@classmethod
	def is_sanctioned_lite_prompt(cls, question: str, options: Sequence[str]) -> bool:
		q_text = str(question or '').strip()
		opts = [str(opt or '').strip() for opt in (options or ()) if str(opt or '').strip()]
		combined = '\n'.join((q_text, *opts))
		if 2 > len(opts) or cls.PARKING_RE.search(combined) or cls.__FORBIDDEN_LITE_PROMPT_RE.search(combined) or any((cls.__is_undisclosed_deferral(opt) for opt in opts)):
			r = False
		else:
			lite_opts = [opt for opt in opts if cls.__is_lite_option(opt)]
			strict_opts = [opt for opt in opts if cls.__is_strict_option(opt)]
			all_clean = len(opts) == len(lite_opts) + len(strict_opts)
			no_rec_lite = not any((cls.RECOMMENDED_RE.search(opt) for opt in lite_opts))
			has_scope = bool(cls.__ONE_SHOT_SCOPE_RE.search(q_text) or any((cls.__ONE_SHOT_SCOPE_RE.search(opt) for opt in lite_opts)))
			r = bool(cls.__LITE_TOKEN_RE.search(q_text) and lite_opts and strict_opts and all_clean and no_rec_lite and has_scope)
		return r