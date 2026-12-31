# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-12-21 "Implement conditional one-line clean companion tracks and Command-Line Hygiene audit": https://github.com/dmitry-ai/harness/issues/808
from Df.Harness.Grounding.CommandHygieneAuditSpecification import CommandHygieneAuditSpecification
from Df.Harness.Grounding.HeadingTreeParser import HeadingTreeParser
from Df.Harness.Grounding.StandaloneProblemSchema import StandaloneProblemSchema
import re
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
_COMPANION_ORDER = ('culprit', 'test_escape', 'journal_reporting')
_CULPRIT_RE = re.compile(r'(?i)(?:виновник\w*|кто\s+(?:конкретно\s+)?(?:похерил|сломал|вн[её]с|вызвал|испортил|уронил|допустил|запустил|выкатил|пропустил)|автор\w*\s+(?:регресси\w*|дефект\w*|сбо\w*|баг\w*|ошибк\w*|коммит\w*|поломк\w*|изменени\w*)|атрибуци\w*\s+(?:виновник\w*|автор\w*|происхождени\w*|внесени\w*|изменени\w*)|источник\w*\s+внесени\w*|происхождени\w*\s+(?:дефект\w*|регресси\w*|сбо\w*|ошибк\w*|поломк\w*)|culprit\w*|who\s+(?:specifically\s+)?(?:broke|introduced|caused|shipped|triggered|merged|promoted)|(?:change|provenance|fault|culprit|blame)\s+attribution|introducing\s+(?:commit|agent|change|actor|pr|issue)|regression\s+(?:author|origin|provenance))')
_JOURNAL_RE = re.compile(r'(?i)(?:журнал\w*|ꙮ|\bfile-3\b|\bturn-reservations(?:\.json)?\b|\bstop[- ]?(?:gate|hook|хук)\b|в\s+обход\s+журнал\w*|обход\w*\s+(?:журнал\w*|протокол\w*\s+фиксации|отч[её]тност\w*)|(?:контур|аудит|целостност\w*|нарушени\w*)\s+(?:журнал\w*|отч[её]тност\w*|наблюдаемост\w*|фиксаци\w*)|\bjournal(?:ing|ed)?\b|\bunjournaled\b|\bbypass(?:ed|ing)?\s+(?:the\s+)?journal\b|(?:reporting|observability)\s+(?:integrity|audit|bypass|gap|failure))')
_TEST_ESCAPE_RE = re.compile(r'(?i)(?:почему\s+[^\n.!?]{0,70}(?:тест\w*|проверк\w*|гейт\w*|линтер\w*|ci\b)|(?:тест\w*|автотест\w*|проверк\w*|гейт\w*|линтер\w*|ci\b)[^\n.!?]{0,50}не\s+(?:помешал\w*|поймал\w*|предотвратил\w*|остановил\w*|заблокировал\w*|выявил\w*|упал\w*|обнаружил\w*|сработал\w*)|(?:пробел\w*|пропуск\w*|утечк\w*|слеп\w*\s+зон\w*)\s+(?:в\s+|мимо\s+|через\s+)?(?:тест\w*|проверк\w*|покрыти\w*|гейт\w*)|покрыти\w*\s+тест\w*|why\s+[^\n.!?]{0,70}(?:tests?|test\s+suite|checks?|gates?|linters?|ci\b)|(?:tests?|test\s+suite|checks?|gates?|linters?|verification)\s+(?:escape|gap|blind\s*spot|miss(?:ed)?|did\s+not|didn[\'’]t|failed\s+to)|missed\s+by\s+(?:existing\s+)?(?:tests?|checks?|gates?|ci\b)|verification\s+(?:escape|gap|blind\s*spot))')
_TRACK_LABELS = {
	'culprit': 'Culprit & Provenance Attribution (who/what specifically introduced or caused the problem)',
	'journal_reporting': 'Journal & Reporting Integrity (whether outputs/reports bypassed Journal ꙮ / FILE-3 or broke observability)',
	'test_escape': 'Test & Verification Escape (why existing tests, checks, or gates failed to catch or block the culprit)',
}
_TRACK_RES = {'culprit': _CULPRIT_RE, 'journal_reporting': _JOURNAL_RE, 'test_escape': _TEST_ESCAPE_RE}
class ProblemTrackAuditor:
	# @used-by :func:`agent_tools.problem_tracks.companion_track_issues()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Doc5SchemaCheck.Doc5SchemaCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Completion.BlockedReportPolicySpecification.BlockedReportPolicySpecification.__extract_doc5_issue_urls()`
	def __init__(self, blocks: list[dict]) -> None:
		self.__blocks = blocks
	# 2026-11-28 "Implement hierarchical mixed-turn DOC-5 parser and problem-issue specification": https://github.com/dmitry-ai/harness/issues/428
	# 2026-12-21 "Implement conditional one-line clean companion tracks and Command-Line Hygiene audit": https://github.com/dmitry-ai/harness/issues/808
	# @used-by :func:`agent_tools.problem_tracks.companion_track_issues()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Doc5SchemaCheck.Doc5SchemaCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Completion.BlockedReportPolicySpecification.BlockedReportPolicySpecification.__extract_doc5_issue_urls()`
	def audit(self) -> list[str]:
		core = [blk for blk in self.__blocks if 'command_hygiene' != (blk.get('companion_track') or CommandHygieneAuditSpecification.classify_companion_track(str(blk.get('header') or '')))]
		matches = [self.__block_track_matches(blk) for blk in core]
		track_indices = {name: [idx for idx, m in enumerate(matches) if name in m] for name in _COMPANION_ORDER}
		errs: list[str] = []
		if 4 > len(core):
			errs.append(f'DOC-5 / df-analysis: Complex problem analysis must include at least 4 separate ## 0..## 4 analyses (Primary Problem + separate Culprit/Provenance, Test & Verification Escape, and Journal & Reporting Integrity analyses; found {len(core)})')
		for name in _COMPANION_ORDER:
			if not track_indices[name]:
				errs.append(f'DOC-5 / df-analysis: Missing separate ## 0..## 4 companion analysis for {_TRACK_LABELS[name]}')
		if 4 <= len(core) and all(track_indices.values()) and (not self.__has_distinct_assignment(track_indices)):
			errs.append('DOC-5 / df-analysis: Culprit/Provenance, Test & Verification Escape, and Journal & Reporting Integrity must each occupy a distinct ## 0..## 4 analysis separate from the Primary Problem and from each other')
		return errs
	# @used-by :meth:`ProblemTrackAuditor.__block_track_matches()`
	@staticmethod
	def __block_scope_text(block: dict) -> str:
		secs = block.get('sections') or {}
		s0, s1 = (secs.get(0, ('', '')), secs.get(1, ('', '')))
		return '\n'.join((str(block.get('header') or ''), str(s0[0] or ''), str(s1[0] or ''), str(s1[1] or ''), str(block.get('clean_body') or '')))
	# 2026-12-21 "Implement conditional one-line clean companion tracks and Command-Line Hygiene audit": https://github.com/dmitry-ai/harness/issues/808
	# @used-by :meth:`ProblemTrackAuditor.audit()`
	@classmethod
	def __block_track_matches(cls, block: dict) -> set[str]:
		comp = block.get('companion_track') or CommandHygieneAuditSpecification.classify_companion_track(str(block.get('header') or ''))
		if comp in _TRACK_RES:
			r = {comp}
		elif 'command_hygiene' == comp:
			r = {'command_hygiene'}
		else:
			scope = cls.__block_scope_text(block)
			r = {name for name, pat in _TRACK_RES.items() if pat.search(scope)}
		return r
	# @used-by :meth:`ProblemTrackAuditor.audit()`
	@staticmethod
	def __has_distinct_assignment(track_indices: dict[str, list[int]]) -> bool:
		return any((ic != it and ic != ij and it != ij for ic in track_indices['culprit'] for it in track_indices['test_escape'] for ij in track_indices['journal_reporting']))
	# @used-by :func:`agent_tools.problem_tracks.extract_problem_blocks()`
	@classmethod
	def extract_blocks(cls, text: str, _mask_fn=None, _top_head_re=None) -> list[dict]:
		return StandaloneProblemSchema(HeadingTreeParser(text).parse()).extract()['blocks']
