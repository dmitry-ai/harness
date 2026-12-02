# 2026-12-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-02 "Implement one-shot lite lease store and user-authorized CLI commands": https://github.com/dmitry-ai/harness/issues/524
from __future__ import annotations
from collections.abc import Sequence
from typing import Any
import re
# @used-by :meth:`Df.Harness.Gate.AskQuestionGate.AskQuestionGate.__check_item()`
# @used-by :meth:`Df.Harness.Gate.AskQuestionGate.AskQuestionGate.__is_undisclosed_deferral()`
# @used-by :meth:`Df.Harness.Gate.LiteOverrideCli.LiteOverrideCli.__activate_if_consented()`
class LiteModeAuthorizationSpecification:
	DEFERRAL_RE = re.compile(r'(?is)(?:continuation\.md|\b(?:defer|phased|next\s+turn|later\s+turn|subsequent\s+turn|split\s+across\s+turns)\b|\bphase\s*1\b.*\b(?:phase\s*2|later|next|defer|continuation)|\u043f\u043e\u044d\u0442\u0430\u043f\u043d|\u043e\u0442\u043b\u043e\u0436\u0438\u0442|\u043f\u0435\u0440\u0435\u043d\u0435\u0441\u0442\u0438\s+(?:\u0432|\u043d\u0430)\s+(?:\u0441\u043b\u0435\u0434\u0443\u044e\u0449|\u0434\u0440\u0443\u0433|\u043e\u0442\u0434\u0435\u043b\u044c\u043d)|\u0441\u043b\u0435\u0434\u0443\u044e\u0449\w*\s+(?:\u0445\u043e\u0434|\u043f\u0440\u043e\u0445\u043e\u0434)|\u0444\u0430\u0437\w*\s*1\b.*\u0444\u0430\u0437\w*\s*2)')
	PARKING_RE = re.compile(r'(?is)(?:confirm\s+when\s+.*(?:fix(?:es)?|patch(?:es)?|blocker|harness|hook|bug)\s+.*(?:applied|resolved|fixed|done|ready)|wait\s+for\s+.*(?:harness|hook|blocker)\s+fix|\u043f\u043e\u0434\u0442\u0432\u0435\u0440\u0434\w*[,\s]+\u043a\u043e\u0433\u0434\u0430\s+.*(?:\u0438\u0441\u043f\u0440\u0430\u0432\u043b\u0435\u043d|\u0431\u043b\u043e\u043a\u0435\u0440|\u0445\u0443\u043a|harness).*(?:\u043f\u0440\u0438\u043c\u0435\u043d|\u0443\u0441\u0442\u0440\u0430\u043d|\u0433\u043e\u0442\u043e\u0432)|(?:\u043f\u0440\u043e\u0434\u043e\u043b\u0436\u0438\u0442\u044c|\u0432\u043e\u0437\u043e\u0431\u043d\u043e\u0432\u0438\u0442\u044c)\s+\u043f\u043e\u0441\u043b\u0435\s+(?:\u0438\u0441\u043f\u0440\u0430\u0432\u043b\u0435\u043d|\u043f\u043e\u0447\u0438\u043d\u043a|\u0443\u0441\u0442\u0440\u0430\u043d\u0435\u043d))')
	RECOMMENDED_RE = re.compile(r'(?i)(?:\(\s*(?:recommended|\u0440\u0435\u043a\u043e\u043c\u0435\u043d\u0434\u0443\u0435\u0442\u0441\u044f|\u0440\u0435\u043a\u043e\u043c\u0435\u043d\u0434\u0443\u0435\u043c\u044b\u0439)\s*\)|\brecommended\b)')
	__ANS_HEADER_RE = re.compile(r'^\s*(A\d+):\s*(.*)$', re.I)
	__ANS_IDX_RE = re.compile(r'^A(\d+)$', re.I)
	__BARE_AFFIRMATIVE_RE = re.compile(r'(?i)^\s*(?:yes|yep|yeah|ok|okay|sure|agreed|confirmed|approve[ds]?|allow(?:ed)?|authorize[ds]?|enable[ds]?|activate[ds]?|grant(?:ed)?|\u0434\u0430|\u043e\u043a|\u0445\u043e\u0440\u043e\u0448\u043e|\u0441\u043e\u0433\u043b\u0430\u0441\u0435\u043d|\u0441\u043e\u0433\u043b\u0430\u0441\u043d\u0430|\u0440\u0430\u0437\u0440\u0435\u0448\u0430\w*|\u043e\u0434\u043e\u0431\u0440\u044f\w*|\u043f\u043e\u0434\u0442\u0432\u0435\u0440\u0436\u0434\u0430\w*)(?:[\s,!.;]+(?:yes|ok|okay|sure|please|go\s+ahead|agreed|confirmed|\u0434\u0430|\u043e\u043a|\u0445\u043e\u0440\u043e\u0448\u043e|\u043f\u043e\u0436\u0430\u043b\u0443\u0439\u0441\u0442\u0430|\u0440\u0430\u0437\u0440\u0435\u0448\u0430\w*|\u043e\u0434\u043e\u0431\u0440\u044f\w*|\u043f\u043e\u0434\u0442\u0432\u0435\u0440\u0436\u0434\u0430\w*|\u0441\u043e\u0433\u043b\u0430\u0441\u0435\u043d|\u0441\u043e\u0433\u043b\u0430\u0441\u043d\u0430)){0,2}[\s!.]*$')
	__DIAGNOSTIC_META_RE = re.compile(r'(?i)(?:\b(?:add|audit|bug|build|check|confirm\s+that|create|debug|describe|design|diff|document|ensure|error|explain|fails?|failing|fix|implement|inspect|investigate|issue|only\s+with|pr|refactor|review|sidecar|subcommand|summarize|support|test|update|verify|when\s+enabling|whether|why|wire|write)\b|\u0431\u0430\u0433|\u0434\u043e\u0431\u0430\u0432\w*|\u0438\u0441\u043f\u0440\u0430\u0432\w*|\u043a\u043e\u043c\u0430\u043d\u0434\w*|\u043d\u0430\u043f\u0438\u0448\w*|\u043e\u0431\u0437\u043e\u0440\w*|\u043e\u0431\u043d\u043e\u0432\w*|\u043e\u0448\u0438\u0431\u043a\w*|\u043f\u043e\u0447\u0435\u043c\u0443|\u043f\u0440\u043e\u0432\u0435\u0440\w*|\u0440\u0435\u0430\u043b\u0438\u0437\w*|\u0440\u0435\u0432\u044c\u044e|\u0441\u043e\u0437\u0434\u0430\w*)')
	__EXPLICIT_LITE_CONSENT_RE = re.compile(r'(?i)(?:(?:^|[\s,;:(\[])(?:yes|yep|yeah|ok|okay|sure|agreed|confirmed|approve[ds]?|allow(?:ed)?|authorize[ds]?|enable[ds]?|activate[ds]?|grant(?:ed)?|turn\s+on|switch\s+to|\u0434\u0430|\u043e\u043a|\u0445\u043e\u0440\u043e\u0448\u043e|\u0441\u043e\u0433\u043b\u0430\u0441\u0435\u043d|\u0441\u043e\u0433\u043b\u0430\u0441\u043d\u0430|\u0440\u0430\u0437\u0440\u0435\u0448\u0430\w*|\u0440\u0430\u0437\u0440\u0435\u0448\u0438\w*|\u043e\u0434\u043e\u0431\u0440\u044f\w*|\u043f\u043e\u0434\u0442\u0432\u0435\u0440\u0436\u0434\u0430\w*|\u0432\u043a\u043b\u044e\u0447\w*|\u0430\u043a\u0442\u0438\u0432\u0438\u0440\w*|\u043f\u0435\u0440\u0435\u043a\u043b\u044e\u0447\w*|\u0438\u0441\u043f\u043e\u043b\u044c\u0437\u0443\w*|\u0434\u0430\u0432\u0430\u0439\w*)(?![\w-])[\s,:-]+(?:(?:a|an|the|one[- ]shot|per[- ]turn|temporary|mode|override|for|to|in|with|on|\u043e\u0434\u043d\u043e\u0440\u0430\u0437\w*|\u0440\u0435\u0436\u0438\u043c\w*|\u043d\u0430|\u0432|\u0434\u043b\u044f|\u0432\u043a\u043b\u044e\u0447\w*|\u0438\u0441\u043f\u043e\u043b\u044c\u0437\w*)(?![\w-])[\s,:-]*){0,4}(?<![\w-])(?:lite|\u043b\u0430\u0439\u0442\w*|\u043e\u0431\u043b\u0435\u0433\u0447[\u0435\u0451]\u043d\u043d\w*)(?![\w-])(?!\s+(?:theme|plan|tier|edition|version|model|app|ui|dashboard|catalog)\b)|\buse\s+(?:one[- ]shot\s+)?lite(?![\w-])(?:\s+(?:mode|override))?\b(?!\s+(?:theme|plan|tier|edition|version|model|app|ui|dashboard|catalog)\b)|^\s*(?<![\w-])(?:lite|\u043b\u0430\u0439\u0442\w*|\u043e\u0431\u043b\u0435\u0433\u0447[\u0435\u0451]\u043d\u043d\w*)(?![\w-])(?!\s+(?:theme|plan|tier|edition|version|model|app|ui|dashboard|catalog)\b)(?:\s+(?:mode|override|\u0440\u0435\u0436\u0438\u043c\w*))?(?:\s+is|\s*[:\u2014-])?\s+(?:approved|allowed|authorized|enabled|granted|confirmed|\u0440\u0430\u0437\u0440\u0435\u0448\w*|\u043e\u0434\u043e\u0431\u0440\w*|\u0432\u043a\u043b\u044e\u0447\w*|\u043f\u043e\u0434\u0442\u0432\u0435\u0440\u0436\u0434\w*)(?![\w-]))')
	__FORBIDDEN_LITE_PROMPT_RE = re.compile(r'(?is)(?:(?:bypass|disable|skip)\s+(?:the\s+)?stop\s+gate|\bpause\b[^.]{0,80}\buntil\b|\bwait\b[^.]{0,80}\buntil\b|\bpark(?:ing|ed)?\b|\bpermanent(?:ly)?\b|\u043f\u043e\u0441\u0442\u043e\u044f\u043d\u043d\w*|(?:\u043e\u0431\u043e\u0439\u0442\u0438|\u043e\u0431\u0445\u043e\u0434\w*|\u043e\u0442\u043a\u043b\u044e\u0447\w*|\u043f\u0440\u043e\u043f\u0443\u0441\u0442\w*)\s+stop\s+gate|(?:\u043f\u043e\u0434\u043e\u0436\u0434\w*|\u0436\u0434\u0430\u0442\u044c|\u043f\u0430\u0443\u0437\w*|\u043f\u0440\u0438\u043e\u0441\u0442\u0430\u043d\u043e\u0432\w*)[^.]{0,80}(?:(?<![\w-])\u043f\u043e\u043a\u0430(?![\w-])|(?<![\w-])\u0434\u043e(?![\w-])))')
	__HARNESS_LITE_CONTEXT_RE = re.compile(r'(?i)(?:one[- ]shot|per[- ]turn|single[- ]turn|this\s+turn|current\s+turn|\b(?:lite|one[- ]shot|per[- ]turn|harness)\s+override\b|\bharness\b|\u043e\u0434\u043d\u043e\u0440\u0430\u0437\w*|\u043d\u0430\s+(?:\u044d\u0442\u043e\u0442|\u0442\u0435\u043a\u0443\u0449\w*)\s+\u0445\u043e\u0434|\u0434\u043b\u044f\s+(?:\u044d\u0442\u043e\u0433\u043e|\u0442\u0435\u043a\u0443\u0449\w*)\s+\u0445\u043e\u0434)')
	__LITE_AUTH_ASK_RE = re.compile(r'(?i)(?:\b(?:approve|allow|authorize|enable|activate|grant|turn\s+on|switch\s+to|use)\b|(?<![\w-])(?:\u0440\u0430\u0437\u0440\u0435\u0448\w*|\u043e\u0434\u043e\u0431\u0440\w*|\u0432\u043a\u043b\u044e\u0447\w*|\u0430\u043a\u0442\u0438\u0432\u0438\u0440\w*|\u043f\u0435\u0440\u0435\u043a\u043b\u044e\u0447\w*|\u0438\u0441\u043f\u043e\u043b\u044c\u0437\w*)(?![\w-]))')
	__LITE_TOKEN_RE = re.compile(r'(?i)(?<![\w-])(?:lite|\u043b\u0430\u0439\u0442\w*|\u043e\u0431\u043b\u0435\u0433\u0447[\u0435\u0451]\u043d\u043d\w*)(?![\w-])')
	__NEGATIVE_RE = re.compile(r"(?im)(?:^\s*(?:A\d+:\s*)?(?:no|nope|nah|not|skip|decline|reject|deny|cancel|revoke|stop(?!\s+gate\b)|\u043d\u0435\u0442|\u043d\u0435\u0430|\u043e\u0442\u043a\u043b\u043e\u043d\w*|\u043e\u0442\u043c\u0435\u043d\w*|\u043e\u0442\u043a\u0430\u0437\w*|\u0437\u0430\u043f\u0440\u0435\u0442\w*|\u0432\u044b\u043a\u043b\u044e\u0447\w*|\u043e\u0442\u043e\u0437\u0432\w*|\u043e\u0442\u0437\u044b\u0432\w*)(?![\w-])|\b(?:no|nope|nah|do\s+not|don't|dont|never|cannot|can't|cant|not|without|skip|refuse|decline|reject|deny|forbid|disable[ds]?|disallow(?:ed)?|cancel(?:ed|led)?|abort(?:ed)?|withdraw(?:n)?|hold\s+off|instead\s+of|revoke[ds]?|(?:keep|leave|turn|switch)\s+(?:\S+\s+){0,5}off|stop(?!\s+gate\b))\b|(?<![\w-])(?:lite|\u043b\u0430\u0439\u0442\w*|\u043e\u0431\u043b\u0435\u0433\u0447[\u0435\u0451]\u043d\u043d\w*)(?:\s+\S+){0,4}\s+off\b|(?<![\w-])\u043d\u0435\s+|(?<![\w-])(?:\u043e\u0442\u043a\u043b\u043e\u043d\w*|\u0437\u0430\u043f\u0440\u0435\u0442\w*|\u0437\u0430\u043f\u0440\u0435\u0449\w*|\u043e\u0442\u043a\u0430\u0437\w*|\u043e\u0442\u043c\u0435\u043d\w*|\u043e\u0442\u043a\u043b\u044e\u0447\w*|\u0432\u044b\u043a\u043b\u044e\u0447\w*|\u043e\u0442\u043e\u0437\u0432\w*|\u043e\u0442\u0437\u044b\u0432\w*|\u0432\u043c\u0435\u0441\u0442\u043e|\u0431\u0435\u0437\s+(?:\S+\s+){0,2}(?:lite|\u043b\u0430\u0439\u0442\w*|\u043e\u0431\u043b\u0435\u0433\u0447[\u0435\u0451]\u043d\u043d\w*)|\u043d\u0435\u0442|\u043d\u0435\u0430)(?![\w-]))")
	__ONE_SHOT_SCOPE_RE = re.compile(r'(?i)(?:one[- ]shot|per[- ]turn|single[- ]turn|this\s+turn|current\s+turn|\u043e\u0434\u043d\u043e\u0440\u0430\u0437\w*|\u043d\u0430\s+(?:\u044d\u0442\u043e\u0442|\u0442\u0435\u043a\u0443\u0449\w*)\s+\u0445\u043e\u0434|\u0434\u043b\u044f\s+\u0442\u0435\u043a\u0443\u0449\w*\s+\u0445\u043e\u0434)')
	__REQUEST_LITE_CONSENT_RE = re.compile(r'(?i)(?:^|(?:[.!]\s+|[;\n]\s*))(?:(?:(?:yes|yep|yeah|ok|okay|sure|please|\u0434\u0430|\u043e\u043a|\u0445\u043e\u0440\u043e\u0448\u043e|\u043f\u043e\u0436\u0430\u043b\u0443\u0439\u0441\u0442\u0430)[,:\s]+)?(?:approve[ds]?|allow(?:ed)?|authorize[ds]?|enable[ds]?|activate[ds]?|grant(?:ed)?|turn\s+on|switch\s+to|use|\u0440\u0430\u0437\u0440\u0435\u0448\u0430\w*|\u0440\u0430\u0437\u0440\u0435\u0448\u0438\w*|\u043e\u0434\u043e\u0431\u0440\u044f\w*|\u043f\u043e\u0434\u0442\u0432\u0435\u0440\u0436\u0434\u0430\w*|\u0432\u043a\u043b\u044e\u0447\w*|\u0430\u043a\u0442\u0438\u0432\u0438\u0440\w*|\u043f\u0435\u0440\u0435\u043a\u043b\u044e\u0447\w*|\u0438\u0441\u043f\u043e\u043b\u044c\u0437\u0443\w*|\u0434\u0430\u0432\u0430\u0439\w*)(?![\w-])[\s,:-]+(?:(?:a|an|the|one[- ]shot|per[- ]turn|temporary|mode|override|for|to|in|with|on|\u043e\u0434\u043d\u043e\u0440\u0430\u0437\w*|\u0440\u0435\u0436\u0438\u043c\w*|\u043d\u0430|\u0432|\u0434\u043b\u044f|\u0432\u043a\u043b\u044e\u0447\w*|\u0438\u0441\u043f\u043e\u043b\u044c\u0437\w*)(?![\w-])[\s,:-]*){0,4}(?<![\w-])(?:lite|\u043b\u0430\u0439\u0442\w*|\u043e\u0431\u043b\u0435\u0433\u0447[\u0435\u0451]\u043d\u043d\w*)(?![\w-])(?!\s+(?:theme|plan|tier|edition|version|model|app|ui|dashboard|catalog)\b)|(?<![\w-])(?:lite|\u043b\u0430\u0439\u0442\w*|\u043e\u0431\u043b\u0435\u0433\u0447[\u0435\u0451]\u043d\u043d\w*)(?![\w-])(?!\s+(?:theme|plan|tier|edition|version|model|app|ui|dashboard|catalog)\b)(?:\s+(?:mode|override|\u0440\u0435\u0436\u0438\u043c\w*))?(?:\s+is|\s*[:\u2014-])?\s+(?:approved|allowed|authorized|enabled|granted|confirmed|\u0440\u0430\u0437\u0440\u0435\u0448\w*|\u043e\u0434\u043e\u0431\u0440\w*|\u0432\u043a\u043b\u044e\u0447\w*|\u043f\u043e\u0434\u0442\u0432\u0435\u0440\u0436\u0434\w*)(?![\w-]))')
	__SENT_SPLIT_RE = re.compile(r'(?:[.!?](?=\s|$)|[;\n])+')
	__STRICT_OR_DECLINE_OPT_RE = re.compile(r"(?i)(?:(?<![\w-])(?:strict|\u0441\u0442\u0440\u043e\u0433\w*)(?![\w-])|\bdecline\b|\bdo\s+not\s+enable\b|\bdon't\s+enable\b|\bno,\s*|\u043d\u0435\s+\u0432\u043a\u043b\u044e\u0447\w*|\u043e\u0442\u043a\u043b\u043e\u043d\w*|\u043e\u0442\u043a\u0430\u0437\w*)")
	__STRICT_PREF_RE = re.compile(r'(?i)(?:(?<![\w-])(?:strict|\u0441\u0442\u0440\u043e\u0433\w*)(?![\w-])(?!\s+(?:mode\s+)?resumes?\b)|\b(?:normal|default|full|standard|current)\s+mode\b(?!\s+resumes?\b)|(?<![\w-])(?:\u043e\u0431\u044b\u0447\u043d\w*|\u043f\u043e\u043b\u043d\w*|\u0441\u0442\u0430\u043d\u0434\u0430\u0440\u0442\w*|\u0442\u0435\u043a\u0443\u0449\w*)\s+\u0440\u0435\u0436\u0438\u043c\w*)')
	__SUBORDINATE_RE = re.compile(r'(?i)(?:\b(?:if|when|whenever|unless|that|which)\b|(?<![\w-])(?:\u0447\u0442\u043e\u0431\w*|\u0435\u0441\u043b\u0438|\u043a\u043e\u0433\u0434\u0430)(?![\w-]))')
	__TASK_FRAME_RE = re.compile(r'(?i)(?:\b(?:add|audit|bug|build|create|debug|describe|design|diff|document|ensure|explain|fix|implement|inspect|investigate|issue|pr|refactor|review|sidecar|subcommand|summarize|support|test|update|verify|why|wire|write)\b|\u0431\u0430\u0433|\u0434\u043e\u0431\u0430\u0432\w*|\u0438\u0441\u043f\u0440\u0430\u0432\w*|\u043a\u043e\u043c\u0430\u043d\u0434\w*|\u043d\u0430\u043f\u0438\u0448\w*|\u043e\u0431\u0437\u043e\u0440\w*|\u043e\u0431\u043d\u043e\u0432\w*|\u043f\u043e\u0447\u0435\u043c\u0443|\u0440\u0435\u0430\u043b\u0438\u0437\w*|\u0440\u0435\u0432\u044c\u044e|\u0441\u043e\u0437\u0434\u0430\w*)')
	# @used-by :meth:`LiteModeAuthorizationSpecification.__collect_events()`
	@staticmethod
	def __collect_clarifications(turn: dict[str, Any] | None, turn_state: dict[str, Any] | None) -> list[dict[str, Any]]:
		raw = (turn or {}).get('clarifications') or (turn_state or {}).get('clarifications') or ()
		return [item for item in raw if isinstance(item, dict)]
	# @used-by :meth:`LiteModeAuthorizationSpecification.find_consent()`
	@classmethod
	def __collect_events(cls, turn: dict[str, Any] | None, turn_state: dict[str, Any] | None) -> list[tuple[int, int, str, Any]]:
		events: list[tuple[int, int, str, Any]] = []
		seq = 0
		for req in (turn or {}).get('requests') or ():
			if isinstance(req, dict):
				st = req.get('native_step')
				events.append((st if isinstance(st, int) and (not isinstance(st, bool)) else -1, seq, 'req', req))
				seq += 1
		for row in cls.__iter_answers(cls.__collect_clarifications(turn, turn_state)):
			st = row[0].get('answer_step')
			events.append((st if isinstance(st, int) and (not isinstance(st, bool)) else -1, seq, 'clar', row))
			seq += 1
		return sorted(events, key=lambda it: (it[0], it[1]))
	# @used-by :meth:`LiteModeAuthorizationSpecification.find_consent()`
	@classmethod
	def __evaluate_clarification(cls, item: dict[str, Any], ans_id: str, ans_text: str, q_text: str) -> tuple[str, dict[str, Any] | None]:
		if cls.__is_affirmative_answer(ans_text, q_text):
			r: tuple[str, dict[str, Any] | None] = ('consent', {'answer_id': ans_id, 'answer_step': item.get('answer_step'), 'ask_step': item.get('ask_step'), 'authorized': True, 'request_id': None, 'source': 'clarifications', 'text': ans_text.strip()})
		elif cls.__is_refusal(ans_text) and (cls.__LITE_TOKEN_RE.search(q_text) or cls.__LITE_TOKEN_RE.search(ans_text) or cls.__STRICT_PREF_RE.search(ans_text)):
			r = ('refuse', None)
		else:
			r = ('ignore', None)
		return r
	# @used-by :meth:`LiteModeAuthorizationSpecification.find_consent()`
	@classmethod
	def __evaluate_request(cls, req: dict[str, Any]) -> tuple[str, dict[str, Any] | None]:
		txt = str(req.get('text') or '').strip()
		if not txt:
			r: tuple[str, dict[str, Any] | None] = ('ignore', None)
		elif cls.__STRICT_PREF_RE.search(txt) or (cls.__NEGATIVE_RE.search(txt) and cls.__LITE_TOKEN_RE.search(txt)):
			r = ('refuse', None)
		elif '?' not in txt and (not cls.__DIAGNOSTIC_META_RE.search(txt)) and (not cls.__SUBORDINATE_RE.search(txt)) and (not cls.__NEGATIVE_RE.search(txt)) and cls.__REQUEST_LITE_CONSENT_RE.search(txt) and cls.__HARNESS_LITE_CONTEXT_RE.search(txt):
			r = ('consent', {'answer_id': None, 'answer_step': req.get('native_step'), 'ask_step': None, 'authorized': True, 'request_id': req.get('id'), 'source': 'requests', 'text': txt})
		else:
			r = ('ignore', None)
		return r
	# @used-by :meth:`LiteModeAuthorizationSpecification.__evaluate_clarification()`
	@classmethod
	def __is_affirmative_answer(cls, ans_text: str, q_text: str) -> bool:
		clean = ans_text.strip()
		q_diag = cls.__is_diagnostic_question(q_text)
		has_ctx = bool(cls.__HARNESS_LITE_CONTEXT_RE.search(q_text) or cls.__HARNESS_LITE_CONTEXT_RE.search(clean))
		q_lite = bool(cls.__is_auth_question(q_text)) and (not q_diag) and has_ctx
		invalid = any((not clean, '?' in clean, q_diag, not has_ctx, cls.__is_refusal(clean), bool(cls.__DIAGNOSTIC_META_RE.search(clean)), bool(cls.__SUBORDINATE_RE.search(clean))))
		if invalid:
			r = False
		elif cls.__EXPLICIT_LITE_CONSENT_RE.search(clean):
			r = True
		else:
			r = bool(q_lite and cls.__BARE_AFFIRMATIVE_RE.search(clean))
		return r
	# @used-by :meth:`LiteModeAuthorizationSpecification.__is_affirmative_answer()`
	@classmethod
	def __is_auth_question(cls, q_text: str) -> bool:
		clauses = [part.strip() for part in cls.__SENT_SPLIT_RE.split(q_text or '') if part.strip()]
		lite_clauses = [part for part in clauses if cls.__LITE_TOKEN_RE.search(part)]
		return any((cls.__LITE_AUTH_ASK_RE.search(part) and (not cls.__DIAGNOSTIC_META_RE.search(part)) for part in lite_clauses))
	# @used-by :meth:`LiteModeAuthorizationSpecification.__is_affirmative_answer()`
	@classmethod
	def __is_diagnostic_question(cls, q_text: str) -> bool:
		clauses = [part.strip() for part in cls.__SENT_SPLIT_RE.split(q_text or '') if part.strip()]
		lite_clauses = [part for part in clauses if cls.__LITE_TOKEN_RE.search(part)]
		targets = lite_clauses if lite_clauses else clauses
		return bool(cls.__TASK_FRAME_RE.search(q_text or '')) or any((cls.__DIAGNOSTIC_META_RE.search(part) for part in targets))
	# @used-by :meth:`LiteModeAuthorizationSpecification.__is_strict_option()`
	# @used-by :meth:`LiteModeAuthorizationSpecification.is_sanctioned_lite_prompt()`
	@classmethod
	def __is_lite_option(cls, option: str) -> bool:
		return bool(cls.__LITE_TOKEN_RE.search(option) and (not cls.__is_refusal(option)))
	# @used-by :meth:`LiteModeAuthorizationSpecification.__evaluate_clarification()`
	# @used-by :meth:`LiteModeAuthorizationSpecification.__is_affirmative_answer()`
	# @used-by :meth:`LiteModeAuthorizationSpecification.__is_lite_option()`
	@classmethod
	def __is_refusal(cls, text: str) -> bool:
		return bool(cls.__NEGATIVE_RE.search(text) or cls.__STRICT_PREF_RE.search(text))
	# @used-by :meth:`LiteModeAuthorizationSpecification.is_sanctioned_lite_prompt()`
	@classmethod
	def __is_strict_option(cls, option: str) -> bool:
		return bool(cls.__STRICT_OR_DECLINE_OPT_RE.search(option) and (not cls.__is_lite_option(option)))
	# @used-by :meth:`LiteModeAuthorizationSpecification.is_sanctioned_lite_prompt()`
	@classmethod
	def __is_undisclosed_deferral(cls, option: str) -> bool:
		return bool(cls.RECOMMENDED_RE.search(option) and cls.DEFERRAL_RE.search(option))
	# @used-by :meth:`LiteModeAuthorizationSpecification.__collect_events()`
	@classmethod
	def __iter_answers(cls, clars: list[dict[str, Any]]) -> list[tuple[dict[str, Any], str, str, str]]:
		rows: list[tuple[dict[str, Any], str, str, str]] = []
		for item in clars:
			if None is item.get('answer_step'):
				continue
			questions = [str(q or '') for q in (item.get('questions') or ())]
			answers = [a for a in (item.get('answers') or ()) if isinstance(a, dict)]
			if not answers and str(item.get('raw_output') or '').strip():
				answers = cls.__parse_raw_answers(str(item.get('raw_output') or ''))
			for ans in answers:
				aid = str(ans.get('id') or 'A1').strip() or 'A1'
				rows.append((item, aid, str(ans.get('text') or ''), cls.__question_for_answer(questions, aid)))
		return rows
	# @used-by :meth:`LiteModeAuthorizationSpecification.__iter_answers()`
	@classmethod
	def __parse_raw_answers(cls, raw_output: str) -> list[dict[str, str]]:
		items: list[dict[str, str]] = []
		for line in (raw_output or '').splitlines():
			m = cls.__ANS_HEADER_RE.match(line)
			if m:
				items.append({'id': m.group(1).upper(), 'text': m.group(2)})
			elif items:
				items[-1]['text'] = f"{items[-1]['text']}\n{line}" if items[-1]['text'] else line
		return [{'id': it['id'], 'text': it['text'].strip()} for it in items]
	# @used-by :meth:`LiteModeAuthorizationSpecification.__iter_answers()`
	@classmethod
	def __question_for_answer(cls, questions: list[str], ans_id: str) -> str:
		m = cls.__ANS_IDX_RE.match(ans_id)
		if m and 0 <= (idx := int(m.group(1)) - 1) < len(questions):
			r = questions[idx]
		elif (not m) and 1 == len(questions):
			r = questions[0]
		else:
			r = ''
		return r
	# @used-by :meth:`Df.Harness.Gate.LiteOverrideCli.LiteOverrideCli.__activate_if_consented()`
	# @used-by :meth:`LiteModeAuthorizationSpecification.is_satisfied_by()`
	# @used-by :meth:`test_cross_gate_readonly_and_lite_regressions.CrossGateReadOnlyAndLiteRegressionsTests.test_04_lite_isolation_consent_and_post_turn_auto_expiration()`
	# @used-by :meth:`test_lite_override_store_and_cli.LiteOverrideStoreAndCliTests.test_authorization_spec_accepts_explicit_consent_en_and_ru()`
	# @used-by :meth:`test_lite_override_store_and_cli.LiteOverrideStoreAndCliTests.test_authorization_spec_rejects_missing_unrelated_and_refusals()`
	# @used-by :meth:`test_lite_override_store_and_cli.LiteOverrideStoreAndCliTests.test_r1_f1_f2_authorization_multi_answer_boundaries_strict_and_chronology()`
	# @used-by :meth:`test_lite_override_store_and_cli.LiteOverrideStoreAndCliTests.test_r2_f1_f2_f3_refusals_task_requests_and_multiline_ru_parking()`
	# @used-by :meth:`test_lite_override_store_and_cli.LiteOverrideStoreAndCliTests.test_r3_f1_f2_clarification_gates_off_polarity_and_domain_lite_mode()`
	# @used-by :meth:`test_lite_override_store_and_cli.LiteOverrideStoreAndCliTests.test_r4_f1_f2_f3_domain_clarifications_mid_negations_and_blocker_prompts()`
	# @used-by :meth:`test_lite_override_store_and_cli.LiteOverrideStoreAndCliTests.test_r5_f1_f2_f3_sentence_bounds_revocations_and_domain_overrides()`
	@classmethod
	def find_consent(cls, turn: dict[str, Any] | None, turn_state: dict[str, Any] | None=None) -> dict[str, Any] | None:
		consent: dict[str, Any] | None = None
		for _, _, kind, payload in cls.__collect_events(turn, turn_state):
			action, rec = cls.__evaluate_request(payload) if 'req' == kind else cls.__evaluate_clarification(*payload)
			if 'consent' == action:
				consent = rec
			elif 'refuse' == action:
				consent = None
		return consent
	# @used-by :meth:`Df.Harness.Gate.AskQuestionGate.AskQuestionGate.__check_item()`
	# @used-by :meth:`test_lite_override_store_and_cli.LiteOverrideStoreAndCliTests.test_ask_question_gate_allows_sanctioned_lite_prompt_and_keeps_blocks()`
	# @used-by :meth:`test_lite_override_store_and_cli.LiteOverrideStoreAndCliTests.test_r1_f3_f4_f5_f6_prompt_hardening_store_invariants_cli_errors_and_evidence_scanners()`
	# @used-by :meth:`test_lite_override_store_and_cli.LiteOverrideStoreAndCliTests.test_r2_f1_f2_f3_refusals_task_requests_and_multiline_ru_parking()`
	# @used-by :meth:`test_lite_override_store_and_cli.LiteOverrideStoreAndCliTests.test_r4_f1_f2_f3_domain_clarifications_mid_negations_and_blocker_prompts()`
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
	# @used-by :meth:`test_lite_override_store_and_cli.LiteOverrideStoreAndCliTests.test_authorization_spec_accepts_explicit_consent_en_and_ru()`
	# @used-by :meth:`test_lite_override_store_and_cli.LiteOverrideStoreAndCliTests.test_authorization_spec_rejects_missing_unrelated_and_refusals()`
	@classmethod
	def is_satisfied_by(cls, turn: dict[str, Any] | None, turn_state: dict[str, Any] | None=None) -> bool:
		return None is not cls.find_consent(turn, turn_state)