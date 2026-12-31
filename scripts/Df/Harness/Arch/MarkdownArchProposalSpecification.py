# 2026-12-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-02 "Tighten TriggerClassifier significance for non-architectural read-only responses": https://github.com/dmitry-ai/harness/issues/522
from __future__ import annotations
from collections.abc import Callable, Sequence
from Df.Harness.Issue.RepoLocator import V2_CODE_RELS
import re
_CODE_FIX_TARGET_PAT = (
	r'(?:regex(?:es)?|parser(?:s)?|quoting|escap(?:e|ing)|heuristic(?:s)?|fallback(?:s)?|matcher(?:s)?|classifier(?:s)?|path(?:s)?|token(?:s|izer)?|filter(?:s)?'
	r'|\u043f\u0430\u0440\u0441\u0435\u0440\w*|\u0440\u0435\u0433\u0443\u043b\u044f\u0440\w*|\u044d\u043a\u0440\u0430\u043d\u0438\u0440\u043e\u0432\u0430\u043d\w*|\u044d\u0432\u0440\u0438\u0441\u0442\u0438\u043a\w*|\u043c\u0430\u0442\u0447\u0435\u0440\w*|\u043a\u043b\u0430\u0441\u0441\u0438\u0444\u0438\u043a\u0430\u0442\u043e\u0440\w*|\u043f\u0443\u0442\u044c|\u043f\u0443\u0442\u0435\u0439|\u0442\u043e\u043a\u0435\u043d\w*|\u0444\u0438\u043b\u044c\u0442\u0440\w*)'
)
_WS_CODE_PFX = '|'.join((re.escape(f'{p}/') for p in ('code', *V2_CODE_RELS)))
_STRUCT_TARGET_PAT = (
	r'(?:(?:\*\*|__)?`?(?:\[[^\]]+\]\(https://github\.com/[^)\s]+/blob/[^)\s]+\)'
	rf'|\[[^\]]+\]\((?:\./|\ua616/data/worktrees/[^/\s]+/|{_WS_CODE_PFX})?(?:scripts/|src/|app/|lib/)[^)\s]+\)'
	r'|<?https://github\.com/[^/\s]+/[^/\s]+/blob/[^/\s]+/'
	rf'|(?:\./|\ua616/data/worktrees/[^/\s]+/|{_WS_CODE_PFX})?(?:scripts/|src/|app/|lib/)'
	r'|(?:PreToolUse|ANSWER_GATES|STOP_GATES|cli_registry|staged_gates|gates/__init__|hooks\.json)`?(?:\*\*|__)?\b'
	r'|(?:files?|class(?:es)?|protocols?|abc|interfaces?|modules?|gates?|hooks?|registr(?:y|ies)|subsystems?|pipelines?|middleware|dispatchers?|routers?|layers?|adapters?|facades?|prox(?:y|ies)|strateg(?:y|ies)|specifications?|validators?|auditors?|stores?|services?|engines?|handlers?|polic(?:y|ies)|circuit[^\S\r\n]+breakers?|subagents?|checks?|enforcement|validation|routing|\u0444\u0430\u0439\u043b\w*|\u043c\u043e\u0434\u0443\u043b\w*|\u043a\u043b\u0430\u0441\u0441\w*|\u0433\u0435\u0439\u0442\w*|\u0445\u0443\u043a\w*|\u0440\u0435\u0435\u0441\u0442\u0440\w*|\u043f\u043e\u0434\u0441\u0438\u0441\u0442\u0435\u043c\w*|\u043f\u0430\u0439\u043f\u043b\u0430\u0439\u043d\w*|\u043a\u043e\u043d\u0432\u0435\u0439\u0435\u0440\w*|\u0441\u043b\u043e[\u0439\u044f]\w*|\u0430\u0434\u0430\u043f\u0442\u0435\u0440\w*|\u0444\u0430\u0441\u0430\u0434\w*|\u043f\u0440\u043e\u043a\u0441\u0438|\u0441\u0442\u0440\u0430\u0442\u0435\u0433\u0438\w*|\u0441\u043f\u0435\u0446\u0438\u0444\u0438\u043a\u0430\u0446\w*|\u0432\u0430\u043b\u0438\u0434\u0430\u0442\u043e\u0440\w*|\u0430\u0443\u0434\u0438\u0442\u043e\u0440\w*|\u0445\u0440\u0430\u043d\u0438\u043b\u0438\u0449\w*|\u0441\u0435\u0440\u0432\u0438\u0441\w*|\u0434\u0432\u0438\u0436\w*|\u043e\u0431\u0440\u0430\u0431\u043e\u0442\u0447\u0438\u043a\w*|\u043f\u043e\u043b\u0438\u0442\u0438\u043a\w*|\u0441\u0443\u0431\u0430\u0433\u0435\u043d\u0442\w*|\u043f\u0440\u043e\u0432\u0435\u0440\u043a\w*|\u043c\u0430\u0440\u0448\u0440\u0443\u0442\u0438\u0437\u0430\u0446\w*)`?(?:\*\*|__)?\b))'
)
class MarkdownArchProposalSpecification:
	# 2026-12-07 "Scope regression genealogy triggers and test paths in response proxy": https://github.com/dmitry-ai/harness/issues/582
	__CODE_FIX_RE = re.compile(rf'(?i)\b(?:patch(?:es|ing)?|fix(?:es|ing)?|repair(?:s|ing)?|harden(?:s|ing)?|hotfix(?:es|ing)?|tweak(?:s|ing)?|adjust(?:s|ing)?|исправить|исправлять|исправь(?:те)?|исправим|исправляем|исправляет|починить|чинить|почини(?:те)?|починим|чиним|чинит|подкрутить|подкручивать|подкрути(?:те)?|подкрутим|подкручиваем|поправить|поправлять|поправь(?:те)?|поправим|поправляем|запатчить|патчить|запатч(?:ь|ьте)?|запатчим|патчим)\b(?!\s+ли\b)((?:[^\S\r\n]+(?:`[^`\r\n]+`|[^\s,;:!?\[\]]+(?<!\.))){{0,4}})[^\S\r\n]+(?:{_STRUCT_TARGET_PAT}|(?:\*\*|__)?`?{_CODE_FIX_TARGET_PAT}`?(?:\*\*|__)?\b)')
	__CREATE_STRUCT_RE = re.compile(rf'(?i)\b(?:add(?:ing|s)?|build(?:ing|s)?|creat(?:e|ing|es)|extract(?:ing|s)?|mov(?:e|ing|es)|migrat(?:e|ing|es)|modif(?:y|ying|ies)|updat(?:e|ing|es)|extend(?:ing|s)?|replac(?:e|ing|es)|delegat(?:e|ing|es)|wrap(?:ping|s)?|hook(?:ing|s)?|добавить|добавля\w*|добавим|добавь|создать|создава\w*|создадим|создай|построить|построим|вынести|выноси\w*|вынесем|выделить|выделя\w*|выделим|перенести|переноси\w*|перенесем|заменить|заменя\w*|заменим|расширить|расширя\w*|расширим|изменить|изменя\w*|изменим|обновить?|обновля\w*|обновим|доработать|дорабатыва\w*|доработае[мт])((?:[^\S\r\n]+(?:`[^`\r\n]+`|[^\s,;:!?\[\]]+(?<!\.))){{0,4}})[^\S\r\n]+{_STRUCT_TARGET_PAT}')
	__DESIGN_VERB_RE = re.compile(r'(?i)(?:\b(?:implement(?:ing|s)?|introduc(?:e|ing|es)|refactor(?:ing|s)?|redesign(?:ing|s)?|decompos(?:e|ing|es)|architect(?:ing|s)?|decoupl(?:e|ing|es)|rewir(?:e|ing|es)|rewrit(?:e|ing|es)|restructur(?:e|ing|es)|split(?:ting|s)?\s+into|реализовать|реализу\w*|внедрить|внедри\w*|внедря\w*|перепроектировать|перепроектиру\w*|декомпозировать|декомпозиру\w*|переписать|перепиш\w*|рефакторинг|рефактор\w*|отрефактор\w*)\b|\b(?:should|must|will|needs?\s+to|ought\s+to|(?<!\bneed\s)(?<!\bneeds\s)(?<!\bought\s)to)\s+be\s+(?:implemented|introduced|refactored|redesigned|decomposed|decoupled|rewired|rewritten|restructured|extracted|wired|registered|integrated|migrated|moved|replaced|created|added)\b)')
	__FENCE_RE = re.compile(r'```[\s\S]*?```')
	__FIX_NOUN_PREFIX_RE = re.compile(r'(?i)(?:^|[\s,;(])(?:the|a|an|this|that|these|those|our|its|your|my|existing|prior|previous|current|applied|landed|local|small|quick|band-aid|targeted|minimal|proposed|whether|if|inspect|review|audit|read|check|verify|analyze|analyse|describe|explain|summarize|report|document|list|show|проверить|проверьте|проверим|проверка|инспектировать|прочитать|читать|анализировать|изучить|описать|показать),?(?:[^\S\r\n]+(?!(?:and|or|to|then|that|which|и|или|чтобы)\b)[A-Za-zА-Яа-яЁё0-9_`-]+){0,2}[^\S\r\n]+$')
	__NEG_PREFIX_RE = re.compile(r"(?i)(?:^|[\s,;(])(?:not|never|without|no|don't|do\s+not|avoid|skip|no\s+need\s+to|not\s+needed\s+to|instead\s+of|rather\s+than|не|без|не\s+(?:требуется|нужно|стоит|следует|надо)|избега\w*|вместо)\s+(?:to\s+)?$")
	__OP_OBJECT_RE = re.compile(r'(?i)\b(?:github\s+issue|issues?|tickets?|reports?|comments?|notes?|logs?|lines?|backups?|checklists?|summar(?:y|ies)|тикет\w*|отч[её]т\w*|комментар\w*|заметк\w*|лог\w*|строк\w*|копи\w*)\s+(?:referencing|mentioning|summarizing|for|from|about|on|of|regarding|для|по|из|об?)\b')
	__WIRE_STRUCT_RE = re.compile(rf'(?i)\b(?:wir(?:e|ing|es)|register(?:ing|s)?|integrat(?:e|ing|es)|подключить|подключа\w*|подключим|зарегистрировать|зарегистриру\w*|интегрировать|интегриру\w*)((?:[^\S\r\n]+(?:\*\*|__)?(?:`[^`\r\n]+`|[\w./()-]+(?<!\.))(?:\*\*|__)?){{0,4}})[^\S\r\n]+(?:into|in|to|в|к)[^\S\r\n]+(?:[^\s,;:!?.()\[\]]+[^\S\r\n]+){{0,2}}{_STRUCT_TARGET_PAT}')
	# 2026-12-07 "Scope regression genealogy triggers and test paths in response proxy": https://github.com/dmitry-ai/harness/issues/582
	# @used-by :meth:`Df.Harness.Arch.TriggerClassifier.TriggerClassifier.__eval_m_sections_genealogy()`
	# @used-by :meth:`MarkdownArchProposalSpecification.__evaluate_non_issue_sections()`
	def is_affirmative_code_fix(self, section_text: str) -> bool:
		txt = self.__FENCE_RE.sub('', section_text or '')
		return self.__has_affirmative_match(self.__CODE_FIX_RE, txt, check_op_group=True, extra_reject_re=self.__FIX_NOUN_PREFIX_RE)
	# @used-by :meth:`Df.Harness.Arch.AuditReportReceiptLedger.AuditReportReceiptLedger.__has_proposal_prose()`
	# @used-by :meth:`Df.Harness.Arch.ResponseUnitDigestSpecification.ResponseUnitDigestSpecification.__has_affirmative_m_line()`
	# @used-by :meth:`Df.Harness.Arch.ResponseUnitDigestSpecification.ResponseUnitDigestSpecification.__matches_unit_pred()`
	# @used-by :meth:`Df.Harness.Arch.TriggerClassifier.TriggerClassifier.__eval_m_sections_genealogy()`
	# @used-by :meth:`MarkdownArchProposalSpecification.__evaluate_non_issue_sections()`
	def is_satisfied_by(self, section_text: str, signals: Sequence[str] | None=None) -> bool:
		if signals and 'class_decl' in signals:
			r = True
		else:
			txt = self.__FENCE_RE.sub('', section_text or '')
			r = self.__has_affirmative_match(self.__DESIGN_VERB_RE, txt) or self.__has_affirmative_match(self.__CREATE_STRUCT_RE, txt, check_op_group=True) or self.__has_affirmative_match(self.__WIRE_STRUCT_RE, txt)
		return r
	# 2026-12-07 "Scope regression genealogy triggers and test paths in response proxy": https://github.com/dmitry-ai/harness/issues/582
	# @used-by :meth:`MarkdownArchProposalSpecification.evaluate_sections()`
	@classmethod
	def __evaluate_non_issue_sections(cls, sections: Sequence[str], scan_fn: Callable[[str], list[str]], regression_escalated: bool, regression_escalated_sections: Sequence[bool] | None) -> tuple[bool, bool]:
		spec = cls()
		agg_hits: set[str] = set()
		any_sec_esc = False
		for idx, sec in enumerate(sections):
			sec_esc = bool(regression_escalated_sections[idx]) if None is not regression_escalated_sections and idx < len(regression_escalated_sections) else regression_escalated
			hits = scan_fn(sec)
			if hits and (spec.is_satisfied_by(sec, hits) or (sec_esc and spec.is_affirmative_code_fix(sec))):
				agg_hits.update(hits)
				if sec_esc:
					any_sec_esc = True
		return (True, True) if any_sec_esc else (2 <= len(agg_hits), 3 <= len(agg_hits))
	# 2026-12-07 "Scope regression genealogy triggers and test paths in response proxy": https://github.com/dmitry-ai/harness/issues/582
	# @used-by :meth:`MarkdownArchProposalSpecification.is_affirmative_code_fix()`
	# @used-by :meth:`MarkdownArchProposalSpecification.is_satisfied_by()`
	@classmethod
	def __has_affirmative_match(cls, pat: re.Pattern[str], text: str, *, check_op_group: bool=False, extra_reject_re: re.Pattern[str] | None=None) -> bool:
		r, pos = (False, 0)
		m = pat.search(text, pos)
		while None is not m:
			line_start = text.rfind('\n', 0, m.start()) + 1
			pfx = text[max(line_start, m.start() - 64):m.start()]
			if cls.__NEG_PREFIX_RE.search(pfx) or (None is not extra_reject_re and extra_reject_re.search(pfx)):
				pos = m.start() + 1
			elif check_op_group and m.lastindex and cls.__OP_OBJECT_RE.search(m.group(1) or ''):
				pos = m.start() + 1
			else:
				r = True
				break
			m = pat.search(text, pos)
		return r
	# 2026-12-07 "Implement triage split and zero-subprocess regression genealogy": https://github.com/dmitry-ai/harness/issues/579
	# 2026-12-07 "Scope regression genealogy triggers and test paths in response proxy": https://github.com/dmitry-ai/harness/issues/582
	# @used-by :meth:`Df.Harness.Arch.TriggerClassifier.TriggerClassifier.__classify_markdown_sections()`
	@classmethod
	def evaluate_sections(cls, sections: Sequence[str], scan_fn: Callable[[str], list[str]], *, is_issue: bool=False, regression_escalated: bool=False, regression_escalated_sections: Sequence[bool] | None=None) -> tuple[bool, bool]:
		if is_issue:
			m_hits = scan_fn('\n'.join(sections))
			esc = regression_escalated and bool(sections)
			r = (2 <= len(m_hits) or esc, 3 <= len(m_hits) or esc)
		else:
			r = cls.__evaluate_non_issue_sections(sections, scan_fn, regression_escalated, regression_escalated_sections)
		return r
