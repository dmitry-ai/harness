# 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from typing import Any
from Df.Harness.lib.grounding_md import dfh_mask_fenced_lines
import re
# 2026-12-14 "Implement typed epistemic and Pareto candidate admissibility core": https://github.com/dmitry-ai/harness/issues/720
class CandidateItemParser:
	__AGAINST_RE = re.compile(r'(?i)(?:доводы\s+против|аргументы\s+против|(?:^|[\s(*_-])против\s*[:—–-]|arguments?\s+against|counterevidence|cons\s*[:—–-])')
	__BOLD_BULLET_FIELD_RE = re.compile(r'^\s*(?:[-*+]|\d+[.)])\s+(?:\*\*|__)[^*\n]+?(?:\*\*|__)\s*[:—]')
	__FIELD_LINE_RE = re.compile(r'^\s*(?:[-*+]|\d+[.)])?\s*(?:\*\*|__)?([A-Za-z_ Ѐ-ӿ]+?)(?:\*\*|__)?\s*(?:\([^)\n]{1,40}\)|(?:in|в)\s+%)?\s*[:—]\s*(?:\*\*|__)?\s*(.*?)\s*$')
	__FOR_RE = re.compile(r'(?i)(?:доводы\s+за|аргументы\s+за|(?:^|[\s(*_-])за\s*[:—–-]|arguments?\s+for|evidence\s+for|pros\s*[:—–-])')
	__HEAD_LINE_RE = re.compile(r'^ {0,3}#{1,6}\s+')
	__HYP_ID_RE = re.compile(r'(?i)\b((?:H|Г)(?:-[A-Za-z0-9]+)*-\d+)\b')
	__ID_RE = re.compile(r'(?i)\b((?:H|M|Г|М)(?:-[A-Za-z0-9]+)*-\d+)\b')
	__INLINE_PATTERNS = (
		('winning_axis', re.compile(r'(?i)(?:^|[;—–.\s])(?:\*\*|__)?(?:winning\s+axis|выигрышная\s+ось|ось\s+преимущества)(?:\*\*|__)?\s*(?:\([^)\n]{1,40}\))?\s*:\s*([^;\n]+)')),
		('switch_condition', re.compile(r'(?i)(?:^|[;—–.\s])(?:\*\*|__)?(?:switch\s+condition|условие\s+(?:выбора|переключения))(?:\*\*|__)?\s*(?:\([^)\n]{1,40}\))?\s*:\s*([^;\n]+)')),
		('why_no_fork', re.compile(r'(?i)(?:^|[;—–.\s])(?:\*\*|__)?(?:why\s+no\s+fork|почему\s+без\s+развилки|обоснование\s+единственного\s+решения)(?:\*\*|__)?\s*(?:\([^)\n]{1,40}\))?\s*:\s*([^;\n]+)')),
		('target_cause', re.compile(r'(?i)(?:^|[;—–.\s])(?:\*\*|__)?(?:target\s+causes?|целев(?:ая|ые)\s+причин[аы])(?:\*\*|__)?\s*:\s*([^;\n]+)')),
	)
	__ITEM_START_RE = re.compile(r'(?i)^(?: {0,3}#{2,6}\s+|(?:[-*+]|\d+[.)])\s+(?:\*\*|__|`)*(?:(?:H|M|Г|М)(?:-[A-Za-z0-9]+)*-\d+|(?:гипотеза|hypothesis|способ|метод|method|solution)\s*\d+)\b)')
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
		'адресует': 'target_cause',
		'аргументы против': 'against',
		'вероятность': 'score',
		'выигрышная ось': 'winning_axis',
		'дискриминирующая проверка': 'discriminating_check',
		'доводы против': 'against',
		'доказательство': 'proof',
		'обоснование единственного решения': 'why_no_fork',
		'ось преимущества': 'winning_axis',
		'оценка': 'score',
		'оценка аналитика': 'score',
		'оценка правдоподобности': 'score',
		'подтверждение': 'proof',
		'почему без развилки': 'why_no_fork',
		'правдоподобность': 'score',
		'проверка для верификации': 'discriminating_check',
		'режим': 'mode',
		'статус': 'status',
		'суть': 'essence',
		'условие выбора': 'switch_condition',
		'условие переключения': 'switch_condition',
		'целевая причина': 'target_cause',
		'целевые причины': 'target_cause',
		'экспертная оценка': 'score',
		'экспертная оценка правдоподобности': 'score',
		'экспертная правдоподобность': 'score',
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
		'верифицирована': 'verified',
		'выбран': 'selected',
		'выбрана': 'selected',
		'выбранный': 'selected',
		'гипотеза': 'hypothesis',
		'доказана': 'verified',
		'доказано': 'verified',
		'жизнеспособна': 'viable',
		'жизнеспособный': 'viable',
		'опровергнута': 'refuted',
		'опровергнуто': 'refuted',
		'отвергнут': 'rejected',
		'отклонен': 'rejected',
		'отклонён': 'rejected',
		'подтверждена': 'verified',
		'подтверждено': 'verified',
		'профилактический': 'preventive',
	}
	__STOP_FIELD_KEYS = frozenset({
		'applicability', 'applicability conditions', 'arguments for', 'category', 'collaboration', 'consequences',
		'evidence for', 'for', 'idiom_exception', 'intent', 'native construct', 'observable verification',
		'participants', 'pattern', 'pros', 'rationale', 'verification', 'verification criterion',
		'аргументы за', 'взаимодействие', 'доводы за', 'за',
		'исключение идиомы', 'категория', 'критерий проверки', 'наблюдаемый критерий проверки',
		'назначение', 'нативный механизм', 'обоснование', 'паттерн',
		'последствия', 'условия применимости', 'участники',
	})
	__TITLE_REJECTED_RE = re.compile(r'(?i)[\(\[]\s*(?:rejected|declined|excluded|отклон[ёе]н\w*|отвергнут\w*)\s*[\)\]]')
	__VERBATIM_RE = re.compile(r'```|^\s*>\s*\S|«[^»]{4,}»|"[^"\n]{4,}"|`[^`\n]{3,}`', re.M)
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
		if up.startswith('Г'):
			r = 'H' + up[1:]
		elif up.startswith('М'):
			r = 'M' + up[1:]
		else:
			r = up
		return r
	# @used-by :meth:`Df.Harness.Aspect.Checks.Doc3MethodsCheck.Doc3MethodsCheck.__evaluate_problem_blocks()`
	# @used-by :meth:`Df.Harness.Aspect.Providers.HeadingTreeProvider.HeadingTreeProvider.block_entries()`
	# @used-by :meth:`Df.Harness.Aspect.Providers.HeadingTreeProvider.HeadingTreeProvider.general_items()`
	@classmethod
	def parse_items(cls, raw_items: list[tuple[str, str]], *, kind: str) -> list[dict[str, Any]]:
		return [cls.__build_candidate(label, body, kind) for label, body in (raw_items or ())]
	# @used-by :meth:`Df.Harness.Aspect.Checks.Doc3MethodsCheck.Doc3MethodsCheck.__eval_methods()`
	# @used-by :meth:`Df.Harness.Aspect.Providers.HeadingTreeProvider.HeadingTreeProvider.block_hyp_regime()`
	# @used-by :meth:`Df.Harness.Aspect.Providers.HeadingTreeProvider.HeadingTreeProvider.eval_causes()`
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