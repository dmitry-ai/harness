# 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from typing import Any
from Df.Harness.lib.grounding_md import dfh_mask_fenced_lines
import re
# 2026-12-14 "Implement typed epistemic and Pareto candidate admissibility core": https://github.com/dmitry-ai/harness/issues/720
class CandidateItemParser:
	__AGAINST_RE = re.compile(r'(?i)(?:\u0434\u043e\u0432\u043e\u0434\u044b\s+\u043f\u0440\u043e\u0442\u0438\u0432|\u0430\u0440\u0433\u0443\u043c\u0435\u043d\u0442\u044b\s+\u043f\u0440\u043e\u0442\u0438\u0432|(?:^|[\s(*_-])\u043f\u0440\u043e\u0442\u0438\u0432\s*[:\u2014\u2013-]|arguments?\s+against|counterevidence|cons\s*[:\u2014\u2013-])')
	__BOLD_BULLET_FIELD_RE = re.compile(r'^\s*(?:[-*+]|\d+[.)])\s+(?:\*\*|__)[^*\n]+?(?:\*\*|__)\s*[:\u2014]')
	__FIELD_LINE_RE = re.compile(r'^\s*(?:[-*+]|\d+[.)])?\s*(?:\*\*|__)?([A-Za-z_ \u0400-\u04ff]+?)(?:\*\*|__)?\s*(?:\([^)\n]{1,40}\)|(?:in|\u0432)\s+%)?\s*[:\u2014]\s*(?:\*\*|__)?\s*(.*?)\s*$')
	__FOR_RE = re.compile(r'(?i)(?:\u0434\u043e\u0432\u043e\u0434\u044b\s+\u0437\u0430|\u0430\u0440\u0433\u0443\u043c\u0435\u043d\u0442\u044b\s+\u0437\u0430|(?:^|[\s(*_-])\u0437\u0430\s*[:\u2014\u2013-]|arguments?\s+for|evidence\s+for|pros\s*[:\u2014\u2013-])')
	__HEAD_LINE_RE = re.compile(r'^ {0,3}#{1,6}\s+')
	__HYP_ID_RE = re.compile(r'(?i)\b((?:H|\u0413)(?:-[A-Za-z0-9]+)*-\d+)\b')
	__ID_RE = re.compile(r'(?i)\b((?:H|M|\u0413|\u041c)(?:-[A-Za-z0-9]+)*-\d+)\b')
	__INLINE_PATTERNS = (
		('winning_axis', re.compile(r'(?i)(?:^|[;\u2014\u2013.\s])(?:\*\*|__)?(?:winning\s+axis|\u0432\u044b\u0438\u0433\u0440\u044b\u0448\u043d\u0430\u044f\s+\u043e\u0441\u044c|\u043e\u0441\u044c\s+\u043f\u0440\u0435\u0438\u043c\u0443\u0449\u0435\u0441\u0442\u0432\u0430)(?:\*\*|__)?\s*(?:\([^)\n]{1,40}\))?\s*:\s*([^;\n]+)')),
		('switch_condition', re.compile(r'(?i)(?:^|[;\u2014\u2013.\s])(?:\*\*|__)?(?:switch\s+condition|\u0443\u0441\u043b\u043e\u0432\u0438\u0435\s+(?:\u0432\u044b\u0431\u043e\u0440\u0430|\u043f\u0435\u0440\u0435\u043a\u043b\u044e\u0447\u0435\u043d\u0438\u044f))(?:\*\*|__)?\s*(?:\([^)\n]{1,40}\))?\s*:\s*([^;\n]+)')),
		('why_no_fork', re.compile(r'(?i)(?:^|[;\u2014\u2013.\s])(?:\*\*|__)?(?:why\s+no\s+fork|\u043f\u043e\u0447\u0435\u043c\u0443\s+\u0431\u0435\u0437\s+\u0440\u0430\u0437\u0432\u0438\u043b\u043a\u0438|\u043e\u0431\u043e\u0441\u043d\u043e\u0432\u0430\u043d\u0438\u0435\s+\u0435\u0434\u0438\u043d\u0441\u0442\u0432\u0435\u043d\u043d\u043e\u0433\u043e\s+\u0440\u0435\u0448\u0435\u043d\u0438\u044f)(?:\*\*|__)?\s*(?:\([^)\n]{1,40}\))?\s*:\s*([^;\n]+)')),
		('target_cause', re.compile(r'(?i)(?:^|[;\u2014\u2013.\s])(?:\*\*|__)?(?:target\s+causes?|\u0446\u0435\u043b\u0435\u0432(?:\u0430\u044f|\u044b\u0435)\s+\u043f\u0440\u0438\u0447\u0438\u043d[\u0430\u044b])(?:\*\*|__)?\s*:\s*([^;\n]+)')),
	)
	__ITEM_START_RE = re.compile(r'(?i)^(?: {0,3}#{2,6}\s+|(?:[-*+]|\d+[.)])\s+(?:\*\*|__|`)*(?:(?:H|M|\u0413|\u041c)(?:-[A-Za-z0-9]+)*-\d+|(?:\u0433\u0438\u043f\u043e\u0442\u0435\u0437\u0430|hypothesis|\u0441\u043f\u043e\u0441\u043e\u0431|\u043c\u0435\u0442\u043e\u0434|method|solution)\s*\d+)\b)')
	__KEY_MAP = {
		'addresses': 'target_cause',
		'analyst score': 'score',
		'arguments against': 'against',
		'discriminating check': 'discriminating_check',
		'essence': 'essence',
		'expert plausibility': 'score',
		'expert probability': 'score',
		'expert score': 'score',
		'mode': 'mode',
		'plausibility': 'score',
		'probability': 'score',
		'proof': 'proof',
		'score': 'score',
		'status': 'status',
		'switch condition': 'switch_condition',
		'target cause': 'target_cause',
		'target causes': 'target_cause',
		'why no fork': 'why_no_fork',
		'winning axis': 'winning_axis',
		'\u0430\u0434\u0440\u0435\u0441\u0443\u0435\u0442': 'target_cause',
		'\u0430\u0440\u0433\u0443\u043c\u0435\u043d\u0442\u044b \u043f\u0440\u043e\u0442\u0438\u0432': 'against',
		'\u0432\u0435\u0440\u043e\u044f\u0442\u043d\u043e\u0441\u0442\u044c': 'score',
		'\u0432\u044b\u0438\u0433\u0440\u044b\u0448\u043d\u0430\u044f \u043e\u0441\u044c': 'winning_axis',
		'\u0434\u0438\u0441\u043a\u0440\u0438\u043c\u0438\u043d\u0438\u0440\u0443\u044e\u0449\u0430\u044f \u043f\u0440\u043e\u0432\u0435\u0440\u043a\u0430': 'discriminating_check',
		'\u0434\u043e\u0432\u043e\u0434\u044b \u043f\u0440\u043e\u0442\u0438\u0432': 'against',
		'\u0434\u043e\u043a\u0430\u0437\u0430\u0442\u0435\u043b\u044c\u0441\u0442\u0432\u043e': 'proof',
		'\u043e\u0431\u043e\u0441\u043d\u043e\u0432\u0430\u043d\u0438\u0435 \u0435\u0434\u0438\u043d\u0441\u0442\u0432\u0435\u043d\u043d\u043e\u0433\u043e \u0440\u0435\u0448\u0435\u043d\u0438\u044f': 'why_no_fork',
		'\u043e\u0441\u044c \u043f\u0440\u0435\u0438\u043c\u0443\u0449\u0435\u0441\u0442\u0432\u0430': 'winning_axis',
		'\u043e\u0446\u0435\u043d\u043a\u0430': 'score',
		'\u043e\u0446\u0435\u043d\u043a\u0430 \u0430\u043d\u0430\u043b\u0438\u0442\u0438\u043a\u0430': 'score',
		'\u043e\u0446\u0435\u043d\u043a\u0430 \u043f\u0440\u0430\u0432\u0434\u043e\u043f\u043e\u0434\u043e\u0431\u043d\u043e\u0441\u0442\u0438': 'score',
		'\u043f\u043e\u0434\u0442\u0432\u0435\u0440\u0436\u0434\u0435\u043d\u0438\u0435': 'proof',
		'\u043f\u043e\u0447\u0435\u043c\u0443 \u0431\u0435\u0437 \u0440\u0430\u0437\u0432\u0438\u043b\u043a\u0438': 'why_no_fork',
		'\u043f\u0440\u0430\u0432\u0434\u043e\u043f\u043e\u0434\u043e\u0431\u043d\u043e\u0441\u0442\u044c': 'score',
		'\u043f\u0440\u043e\u0432\u0435\u0440\u043a\u0430 \u0434\u043b\u044f \u0432\u0435\u0440\u0438\u0444\u0438\u043a\u0430\u0446\u0438\u0438': 'discriminating_check',
		'\u0440\u0435\u0436\u0438\u043c': 'mode',
		'\u0441\u0442\u0430\u0442\u0443\u0441': 'status',
		'\u0441\u0443\u0442\u044c': 'essence',
		'\u0443\u0441\u043b\u043e\u0432\u0438\u0435 \u0432\u044b\u0431\u043e\u0440\u0430': 'switch_condition',
		'\u0443\u0441\u043b\u043e\u0432\u0438\u0435 \u043f\u0435\u0440\u0435\u043a\u043b\u044e\u0447\u0435\u043d\u0438\u044f': 'switch_condition',
		'\u0446\u0435\u043b\u0435\u0432\u0430\u044f \u043f\u0440\u0438\u0447\u0438\u043d\u0430': 'target_cause',
		'\u0446\u0435\u043b\u0435\u0432\u044b\u0435 \u043f\u0440\u0438\u0447\u0438\u043d\u044b': 'target_cause',
		'\u044d\u043a\u0441\u043f\u0435\u0440\u0442\u043d\u0430\u044f \u043e\u0446\u0435\u043d\u043a\u0430': 'score',
		'\u044d\u043a\u0441\u043f\u0435\u0440\u0442\u043d\u0430\u044f \u043e\u0446\u0435\u043d\u043a\u0430 \u043f\u0440\u0430\u0432\u0434\u043e\u043f\u043e\u0434\u043e\u0431\u043d\u043e\u0441\u0442\u0438': 'score',
		'\u044d\u043a\u0441\u043f\u0435\u0440\u0442\u043d\u0430\u044f \u043f\u0440\u0430\u0432\u0434\u043e\u043f\u043e\u0434\u043e\u0431\u043d\u043e\u0441\u0442\u044c': 'score',
	}
	__LINK_RE = re.compile(r'\[[^\]]+\]\([^)]+\)|https?://\S+|file://\S+')
	__MODE_MAP = {
		'dominant_paradigm': 'dominant_paradigm',
		'no_remediation_required': 'no_remediation_required',
		'pareto_tradeoff': 'pareto_tradeoff',
		'single_canonical_fix': 'single_canonical_fix',
	}
	__PCT_RE = re.compile(r'\b(\d+(?:[.,]\d+)?)\s*%')
	__STATUS_MAP = {
		'confirmed': 'verified',
		'constraint_violated': 'constraint_violated',
		'declined': 'rejected',
		'disproved': 'refuted',
		'excluded': 'rejected',
		'hypothesis': 'hypothesis',
		'not_found': 'unverified_check',
		'open': 'hypothesis',
		'preventive': 'preventive',
		'proven': 'verified',
		'recommended': 'selected',
		'refuted': 'refuted',
		'rejected': 'rejected',
		'selected': 'selected',
		'unavailable': 'unverified_check',
		'unverified': 'unverified_check',
		'unverified_check': 'unverified_check',
		'verified': 'verified',
		'verified_clean': 'verified_clean',
		'viable': 'viable',
		'winner': 'selected',
		'\u0432\u0435\u0440\u0438\u0444\u0438\u0446\u0438\u0440\u043e\u0432\u0430\u043d\u0430': 'verified',
		'\u0432\u044b\u0431\u0440\u0430\u043d': 'selected',
		'\u0432\u044b\u0431\u0440\u0430\u043d\u0430': 'selected',
		'\u0432\u044b\u0431\u0440\u0430\u043d\u043d\u044b\u0439': 'selected',
		'\u0433\u0438\u043f\u043e\u0442\u0435\u0437\u0430': 'hypothesis',
		'\u0434\u043e\u043a\u0430\u0437\u0430\u043d\u0430': 'verified',
		'\u0434\u043e\u043a\u0430\u0437\u0430\u043d\u043e': 'verified',
		'\u0436\u0438\u0437\u043d\u0435\u0441\u043f\u043e\u0441\u043e\u0431\u043d\u0430': 'viable',
		'\u0436\u0438\u0437\u043d\u0435\u0441\u043f\u043e\u0441\u043e\u0431\u043d\u044b\u0439': 'viable',
		'\u043e\u043f\u0440\u043e\u0432\u0435\u0440\u0433\u043d\u0443\u0442\u0430': 'refuted',
		'\u043e\u043f\u0440\u043e\u0432\u0435\u0440\u0433\u043d\u0443\u0442\u043e': 'refuted',
		'\u043e\u0442\u0432\u0435\u0440\u0433\u043d\u0443\u0442': 'rejected',
		'\u043e\u0442\u043a\u043b\u043e\u043d\u0435\u043d': 'rejected',
		'\u043e\u0442\u043a\u043b\u043e\u043d\u0451\u043d': 'rejected',
		'\u043f\u043e\u0434\u0442\u0432\u0435\u0440\u0436\u0434\u0435\u043d\u0430': 'verified',
		'\u043f\u043e\u0434\u0442\u0432\u0435\u0440\u0436\u0434\u0435\u043d\u043e': 'verified',
		'\u043f\u0440\u043e\u0444\u0438\u043b\u0430\u043a\u0442\u0438\u0447\u0435\u0441\u043a\u0438\u0439': 'preventive',
	}
	__STOP_FIELD_KEYS = frozenset({
		'applicability', 'applicability conditions', 'arguments for', 'category', 'collaboration', 'consequences',
		'evidence for', 'for', 'idiom_exception', 'intent', 'native construct', 'observable verification',
		'participants', 'pattern', 'pros', 'rationale', 'verification', 'verification criterion',
		'\u0430\u0440\u0433\u0443\u043c\u0435\u043d\u0442\u044b \u0437\u0430', '\u0432\u0437\u0430\u0438\u043c\u043e\u0434\u0435\u0439\u0441\u0442\u0432\u0438\u0435', '\u0434\u043e\u0432\u043e\u0434\u044b \u0437\u0430', '\u0437\u0430',
		'\u0438\u0441\u043a\u043b\u044e\u0447\u0435\u043d\u0438\u0435 \u0438\u0434\u0438\u043e\u043c\u044b', '\u043a\u0430\u0442\u0435\u0433\u043e\u0440\u0438\u044f', '\u043a\u0440\u0438\u0442\u0435\u0440\u0438\u0439 \u043f\u0440\u043e\u0432\u0435\u0440\u043a\u0438', '\u043d\u0430\u0431\u043b\u044e\u0434\u0430\u0435\u043c\u044b\u0439 \u043a\u0440\u0438\u0442\u0435\u0440\u0438\u0439 \u043f\u0440\u043e\u0432\u0435\u0440\u043a\u0438',
		'\u043d\u0430\u0437\u043d\u0430\u0447\u0435\u043d\u0438\u0435', '\u043d\u0430\u0442\u0438\u0432\u043d\u044b\u0439 \u043c\u0435\u0445\u0430\u043d\u0438\u0437\u043c', '\u043e\u0431\u043e\u0441\u043d\u043e\u0432\u0430\u043d\u0438\u0435', '\u043f\u0430\u0442\u0442\u0435\u0440\u043d',
		'\u043f\u043e\u0441\u043b\u0435\u0434\u0441\u0442\u0432\u0438\u044f', '\u0443\u0441\u043b\u043e\u0432\u0438\u044f \u043f\u0440\u0438\u043c\u0435\u043d\u0438\u043c\u043e\u0441\u0442\u0438', '\u0443\u0447\u0430\u0441\u0442\u043d\u0438\u043a\u0438',
	})
	__TITLE_REJECTED_RE = re.compile(r'(?i)[\(\[]\s*(?:rejected|declined|excluded|\u043e\u0442\u043a\u043b\u043e\u043d[\u0451\u0435]\u043d\w*|\u043e\u0442\u0432\u0435\u0440\u0433\u043d\u0443\u0442\w*)\s*[\)\]]')
	__VERBATIM_RE = re.compile(r'```|^\s*>\s*\S|\u00ab[^\u00bb]{4,}\u00bb|"[^"\n]{4,}"|`[^`\n]{3,}`', re.M)
	# @used-by :meth:`CandidateItemParser.parse_items()`
	@classmethod
	def __build_candidate(cls, label: str, body: str, kind: str) -> dict[str, Any]:
		plain = cls.__plain_text(body)
		f = cls.__extract_fields(plain)
		base = {'body': body, 'id': cls.extract_id(label), 'kind': kind, 'label': label, 'plain_body': plain}
		flags = {'has_against': bool(cls.__AGAINST_RE.search(plain)), 'has_for': bool(cls.__FOR_RE.search(plain)), 'has_link': bool(cls.__LINK_RE.search(body or '')), 'has_verbatim': bool(cls.__VERBATIM_RE.search(body or ''))}
		typed = {'against_text': f.get('against', ''), 'discriminating_check': f.get('discriminating_check', ''), 'essence': f.get('essence', ''), 'mode': cls.__normalize_mode(f.get('mode', '')), 'proof': f.get('proof', ''), 'proposal_slice': cls.__extract_proposal_slice(plain), 'score_pct': cls.__extract_score(f.get('score', ''), plain), 'status': cls.__normalize_status(f.get('status', ''), label), 'switch_condition': f.get('switch_condition', ''), 'target_causes': cls.__extract_target_causes(f.get('target_cause', '')), 'why_no_fork': f.get('why_no_fork', ''), 'winning_axis': f.get('winning_axis', '')}
		return {**base, **flags, **typed}
	# @used-by :meth:`CandidateItemParser.__extract_fields()`
	@classmethod
	def __collect_line_fields(cls, plain_body: str) -> dict[str, str]:
		parts: dict[str, list[str]] = {}
		cur: str | None = None
		for line in plain_body.splitlines():
			cur = cls.__step_field_line(line, cur, parts)
		return {k: '\n'.join(v).strip() for k, v in parts.items() if any(v)}
	# @used-by :meth:`CandidateItemParser.__build_candidate()`
	# @used-by :meth:`CandidateItemParser.parse_section_directives()`
	@classmethod
	def __extract_fields(cls, plain_body: str) -> dict[str, str]:
		fields = cls.__collect_line_fields(plain_body)
		for key, pat in cls.__INLINE_PATTERNS:
			if key not in fields:
				m_in = pat.search(plain_body)
				if None is not m_in:
					fields[key] = m_in.group(1).strip()
		return fields
	# @used-by :meth:`CandidateItemParser.__build_candidate()`
	@classmethod
	def __extract_proposal_slice(cls, plain_body: str) -> str:
		lines: list[str] = []
		skip_meta = False
		for idx, raw in enumerate(plain_body.splitlines()):
			if 0 == idx and cls.__ITEM_START_RE.match(raw):
				continue
			if cls.__is_proposal_stop(raw, cls.__match_field_header(raw)):
				break
			skip_meta = cls.__step_proposal_line(raw, skip_meta, lines)
		return '\n'.join(lines).strip()
	# @used-by :meth:`CandidateItemParser.__build_candidate()`
	@classmethod
	def __extract_score(cls, score_val: str, plain_body: str) -> float | None:
		m = cls.__PCT_RE.search(score_val or '') or cls.__PCT_RE.search(plain_body or '')
		return float(m.group(1).replace(',', '.')) if None is not m else None
	# @used-by :meth:`CandidateItemParser.__build_candidate()`
	@classmethod
	def __extract_target_causes(cls, raw_val: str) -> tuple[str, ...]:
		out: list[str] = []
		for raw in cls.__HYP_ID_RE.findall(raw_val or ''):
			norm = cls.normalize_id(raw)
			if norm and norm not in out:
				out.append(norm)
		return tuple(out)
	# @used-by :meth:`CandidateItemParser.__extract_proposal_slice()`
	@classmethod
	def __is_proposal_stop(cls, raw: str, matched: tuple[str | None, str] | None) -> bool:
		return bool(cls.__FOR_RE.search(raw) or cls.__AGAINST_RE.search(raw) or (None is not matched and 'score' == matched[0]))
	# @used-by :meth:`CandidateItemParser.__extract_proposal_slice()`
	# @used-by :meth:`CandidateItemParser.__step_field_line()`
	# @used-by :meth:`CandidateItemParser.__step_proposal_line()`
	@classmethod
	def __match_field_header(cls, line: str) -> tuple[str | None, str] | None:
		m = cls.__FIELD_LINE_RE.match(line)
		if None is m:
			r: tuple[str | None, str] | None = None
		else:
			norm = ' '.join(m.group(1).strip().casefold().split())
			if norm in cls.__KEY_MAP:
				r = (cls.__KEY_MAP[norm], m.group(2).strip())
			elif norm in cls.__STOP_FIELD_KEYS or cls.__BOLD_BULLET_FIELD_RE.match(line):
				r = (None, '')
			else:
				r = None
		return r
	# @used-by :meth:`CandidateItemParser.__build_candidate()`
	# @used-by :meth:`CandidateItemParser.parse_section_directives()`
	@classmethod
	def __normalize_mode(cls, raw_val: str) -> str:
		parts = str(raw_val or '').strip().split()
		tok = parts[0].strip('`*"\'.,;:()[]').lower() if parts else ''
		return cls.__MODE_MAP.get(tok, tok)
	# @used-by :meth:`CandidateItemParser.__build_candidate()`
	# @used-by :meth:`CandidateItemParser.parse_section_directives()`
	@classmethod
	def __normalize_status(cls, raw_val: str, label: str='') -> str:
		parts = str(raw_val or '').strip().split()
		tok = parts[0].strip('`*"\'.,;:()[]').lower() if parts else ''
		if tok:
			r = cls.__STATUS_MAP.get(tok, tok)
		elif label and cls.__TITLE_REJECTED_RE.search(label):
			r = 'rejected'
		else:
			r = ''
		return r
	# @used-by :meth:`CandidateItemParser.__build_candidate()`
	@staticmethod
	def __plain_text(body: str) -> str:
		return '\n'.join((ln for _, ln, fenced in dfh_mask_fenced_lines(body or '') if not fenced))
	# @used-by :meth:`CandidateItemParser.__step_field_line()`
	@staticmethod
	def __start_field(matched: tuple[str | None, str], parts: dict[str, list[str]]) -> str | None:
		key, val = matched
		r = key if None is not key and key not in parts else None
		if None is not r:
			parts[r] = [val] if val else []
		return r
	# @used-by :meth:`CandidateItemParser.__collect_line_fields()`
	@classmethod
	def __step_field_line(cls, line: str, cur: str | None, parts: dict[str, list[str]]) -> str | None:
		st = line.strip()
		if (not st) or cls.__HEAD_LINE_RE.match(line):
			r: str | None = None
		elif None is not (matched := cls.__match_field_header(line)):
			r = cls.__start_field(matched, parts)
		else:
			if None is not cur:
				parts[cur].append(st)
			r = cur
		return r
	# @used-by :meth:`CandidateItemParser.__extract_proposal_slice()`
	@classmethod
	def __step_proposal_line(cls, raw: str, skip_meta: bool, lines: list[str]) -> bool:
		matched = cls.__match_field_header(raw)
		if None is not matched:
			r = 'essence' != matched[0]
			if (not r) and matched[1]:
				lines.append(matched[1])
		elif not raw.strip():
			r = False
		else:
			if not skip_meta:
				lines.append(raw)
			r = skip_meta
		return r
	# @used-by :meth:`CandidateItemParser.__build_candidate()`
	@classmethod
	def extract_id(cls, label: str) -> str:
		m = cls.__ID_RE.search(label or '')
		return cls.normalize_id(m.group(1)) if None is not m else ''
	# @used-by :meth:`CandidateItemParser.__extract_target_causes()`
	# @used-by :meth:`CandidateItemParser.extract_id()`
	@staticmethod
	def normalize_id(raw_id: str) -> str:
		up = str(raw_id or '').strip().upper()
		if up.startswith('\u0413'):
			r = 'H' + up[1:]
		elif up.startswith('\u041c'):
			r = 'M' + up[1:]
		else:
			r = up
		return r
	# @used-by :meth:`Df.Harness.Aspect.Checks.Doc3MethodsCheck.Doc3MethodsCheck.__evaluate_problem_blocks()`
	# @used-by :meth:`Df.Harness.Aspect.Providers.HeadingTreeProvider.HeadingTreeProvider.block_entries()`
	# @used-by :meth:`Df.Harness.Aspect.Providers.HeadingTreeProvider.HeadingTreeProvider.general_items()`
	# @used-by :meth:`Df.Harness.Grounding.DfAnalysisValidator.DfAnalysisValidator.__check_problem_sections()`
	# @used-by :meth:`Df.Harness.Grounding.DfAnalysisValidator.DfAnalysisValidator.__validate_general()`
	@classmethod
	def parse_items(cls, raw_items: list[tuple[str, str]], *, kind: str) -> list[dict[str, Any]]:
		return [cls.__build_candidate(label, body, kind) for label, body in (raw_items or ())]
	# @used-by :meth:`Df.Harness.Aspect.Checks.Doc3MethodsCheck.Doc3MethodsCheck.__eval_methods()`
	# @used-by :meth:`Df.Harness.Aspect.Providers.HeadingTreeProvider.HeadingTreeProvider.block_hyp_regime()`
	# @used-by :meth:`Df.Harness.Aspect.Providers.HeadingTreeProvider.HeadingTreeProvider.eval_causes()`
	# @used-by :meth:`Df.Harness.Grounding.DfAnalysisValidator.DfAnalysisValidator.__check_causes()`
	# @used-by :meth:`Df.Harness.Grounding.DfAnalysisValidator.DfAnalysisValidator.__check_methods()`
	@classmethod
	def parse_section_directives(cls, section_body: str) -> dict[str, str]:
		intro: list[str] = []
		for _, raw, fenced in dfh_mask_fenced_lines(section_body or ''):
			if not fenced and cls.__ITEM_START_RE.match(raw):
				break
			if not fenced:
				intro.append(raw)
		fields = cls.__extract_fields('\n'.join(intro))
		return {'mode': cls.__normalize_mode(fields.get('mode', '')), 'status': cls.__normalize_status(fields.get('status', '')), 'why_no_fork': fields.get('why_no_fork', '')}