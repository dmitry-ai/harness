# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext
from Df.Harness.Analysis.Claim.SafeArithmetic import SafeArithmetic
import re
_ALLOWED_CONSTANTS = frozenset({'100', '1000', '1024', '60', '24', '3600'})
# 2026-12-29
# "Verify ungrounded prose inline arithmetic across exact and approximate operators":
# https://github.com/dmitry-ai/harness/issues/1276
_APPROX_REL_TOL = Decimal('0.05')
_HYPHEN_RANGE_RE = re.compile(r'^\d+-\d+$')
_NUM_EXPR_TOK = '-?\\d+(?:[ \\u00a0\\u202f]\\d{3})*(?:[.,]\\d+)*'
_INLINE_EQ_RE = re.compile('(?<![A-Za-z0-9_./])' + f'((?:\\(\\s*)*{_NUM_EXPR_TOK}(?:\\s*\\))*(?:\\s*[+\\-*/\\u2212\\u00d7\\u00f7]\\s*(?:\\(\\s*)*{_NUM_EXPR_TOK}(?:\\s*\\))*)+)' + '\\s*(=|\\u2248|~=|\\u2245)\\s*' + f'({_NUM_EXPR_TOK})(\\s*%)?')
_UNIT_FACTORS: dict[str, tuple[int, ...]] = {'day': (86400,), 'days': (86400,), 'g': (1000000000,), 'gb': (1000000000, 1073741824), 'gib': (1073741824,), 'h': (3600,), 'hour': (3600,), 'hours': (3600,), 'hr': (3600,), 'hrs': (3600,), 'k': (1000,), 'kb': (1000, 1024), 'kib': (1024,), 'm': (1000000,), 'mb': (1000000, 1048576), 'mib': (1048576,), 'min': (60,), 'mins': (60,), 'minute': (60,), 'minutes': (60,), 's': (1000,), 'sec': (1000,), 'second': (1000,), 'seconds': (1000,), 'tb': (1000000000000, 1099511627776), 'tib': (1099511627776,)}
_UNIT_TOK_RE = re.compile(r'^\s*([A-Za-z]{1,8})\b')
# 2026-11-26 "Move analysis workflow classes into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/380
class InlineCalcVerifier:
	# @used-by :func:`agent_tools.claims.extract_verified_inline_calc_numbers()`
	# @used-by :meth:`Df.Harness.Analysis.Claim.NumericGrounding.NumericGrounding.__compute()`
	# @used-by :meth:`Df.Harness.Analysis.Claim.StructureAuditor.StructureAuditor.__check_numbers()`
	# @used-by tests/121–140/140.py::T140::t1
	# @used-by tests/121–140/140.py::T140::t2
	# @used-by tests/121–140/140.py::T140::t3
	def __init__(self, text: str, grounded_nums: set[str]) -> None:
		self.__text = text
		self.__grounded = grounded_nums
		# 2026-12-29
		# "Verify ungrounded prose inline arithmetic across exact and approximate operators":
		# https://github.com/dmitry-ai/harness/issues/1276
		self.__code_spans: tuple[tuple[int, int], ...] = ()
	# 2026-12-29
	# "Verify ungrounded prose inline arithmetic across exact and approximate operators":
	# https://github.com/dmitry-ai/harness/issues/1276
	# @used-by :meth:`InlineCalcVerifier.__unit_scaled_matches()`
	# @used-by :meth:`InlineCalcVerifier.__verify_equation()`
	def __approx_rel_matches(self, computed: Decimal, stated_raw: str, is_pct: bool) -> bool:
		stated = self.__parse_decimal(stated_raw)
		r = False
		if None is not stated:
			cands = [computed, computed * Decimal(100)] if is_pct else [computed]
			with localcontext() as ctx:
				ctx.prec = 50
				r = any((abs(cand - stated) <= abs(cand) * _APPROX_REL_TOL for cand in cands))
		return r
	# @used-by :meth:`InlineCalcVerifier.__unit_scaled_matches()`
	# @used-by :meth:`InlineCalcVerifier.__verify_equation()`
	def __decimal_matches(self, computed: Decimal, stated_raw: str, is_approx: bool, is_pct: bool) -> bool:
		clean, stated = self.__parse_clean_decimal(stated_raw)
		r = False
		if None is not stated:
			q = Decimal(1).scaleb(-(len(clean.split('.')[1]) if '.' in clean else 0))
			cands = [computed, computed * Decimal(100)] if is_pct else [computed]
			with localcontext() as ctx:
				ctx.prec = 50
				r = any((cand.quantize(q, rounding=ROUND_HALF_UP) == stated or cand == stated or (is_approx and abs(cand - stated) <= q) for cand in cands))
		return r
	# @used-by :meth:`InlineCalcVerifier.__process_match()`
	def __expand_lhs(self, lhs: str, expanded: set[str]) -> None:
		for sp_m in re.finditer('\\b(\\d{1,3}(?:[ \\u00a0\\u202f]\\d{3})+(?:[.,]\\d+)?)\\b', lhs):
			sp_parts = re.findall('\\d+(?:[.,]\\d+)?', sp_m.group(1))
			if sp_parts and all((p.replace(',', '.') in expanded or p.replace(',', '') in expanded for p in sp_parts)):
				expanded.add(re.sub('[ \\u00a0\\u202f]', '', sp_m.group(1)).replace(',', '.'))
	# 2026-12-29
	# "Verify ungrounded prose inline arithmetic across exact and approximate operators":
	# https://github.com/dmitry-ai/harness/issues/1276
	# @used-by :meth:`InlineCalcVerifier.__process_match()`
	def __in_code_span(self, start: int, end: int) -> bool:
		return any((cs <= start and end <= ce for cs, ce in self.__code_spans))
	# 2026-12-29
	# "Verify ungrounded prose inline arithmetic across exact and approximate operators":
	# https://github.com/dmitry-ai/harness/issues/1276
	# @used-by :meth:`InlineCalcVerifier.__process_match()`
	def __is_hyphen_range(self, lhs: str, val: Decimal, rhs_raw: str) -> bool:
		r = False
		if None is not _HYPHEN_RANGE_RE.fullmatch(lhs.strip()) and Decimal(0) > val:
			stated = self.__parse_decimal(rhs_raw)
			r = None is not stated and Decimal(0) < stated
		return r
	# @used-by :meth:`InlineCalcVerifier.extract()`
	def __process_match(self, m: re.Match, expanded: set[str], verified: set[str], errors: list[str]) -> None:
		lhs, op_sym, rhs_raw, pct_suf = (m.group(1), m.group(2), m.group(3), bool(m.group(4)))
		self.__expand_lhs(lhs, expanded)
		val, lit_tokens = SafeArithmetic(lhs).evaluate()
		# 2026-12-29
		# "Verify ungrounded prose inline arithmetic across exact and approximate operators":
		# https://github.com/dmitry-ai/harness/issues/1276
		if None is not val and 2 <= len(lit_tokens):
			all_grounded = self.__all_grounded(lit_tokens, expanded)
			if all_grounded or ((not self.__in_code_span(m.start(), m.end())) and (not self.__is_hyphen_range(lhs, val, rhs_raw))):
				self.__verify_equation(val, (lhs, op_sym, rhs_raw, pct_suf, m.end()), all_grounded, (verified, errors))
	# @used-by :meth:`InlineCalcVerifier.__verify_equation()`
	def __record_rhs(self, rhs_raw: str, verified: set[str]) -> None:
		clean_rhs = re.sub('(?<=\\d)[ \\u00a0\\u202f](?=\\d{3}(?!\\d))', '', rhs_raw.strip())
		norm_dot = clean_rhs.replace(',', '.')
		no_comma = re.sub('(?<=\\d),(?=\\d{3}(?!\\d))', '', clean_rhs).replace(',', '.')
		verified.update((norm_dot, no_comma))
		verified.update(norm_dot.split('.'))
		verified.update(no_comma.split('.'))
		for sub_tok in re.findall('\\d+(?:[.,]\\d+)*', rhs_raw):
			verified.add(sub_tok.replace(',', '.'))
			verified.add(sub_tok.replace(',', ''))
	# 2026-12-29
	# "Verify ungrounded prose inline arithmetic across exact and approximate operators":
	# https://github.com/dmitry-ai/harness/issues/1276
	# @used-by :meth:`InlineCalcVerifier.__verify_equation()`
	def __unit_scaled_matches(self, val: Decimal, rhs_raw: str, flags: tuple[bool, bool], match_end: int) -> bool:
		is_approx, pct_suf = flags
		m_tok = _UNIT_TOK_RE.match(self.__text[match_end:])
		factors = _UNIT_FACTORS.get(m_tok.group(1).lower(), ()) if None is not m_tok else ()
		r = False
		if factors:
			with localcontext() as ctx:
				ctx.prec = 50
				r = any((self.__decimal_matches(val / Decimal(f), rhs_raw, is_approx, pct_suf) or (is_approx and self.__approx_rel_matches(val / Decimal(f), rhs_raw, pct_suf)) for f in factors))
		return r
	# 2026-12-29
	# "Verify ungrounded prose inline arithmetic across exact and approximate operators":
	# https://github.com/dmitry-ai/harness/issues/1276
	# @used-by :meth:`InlineCalcVerifier.__process_match()`
	def __verify_equation(self, val: Decimal, parts: tuple[str, str, str, bool, int], all_grounded: bool, out: tuple[set[str], list[str]]) -> None:
		lhs, op_sym, rhs_raw, pct_suf, match_end = parts
		verified, errors = out
		is_approx = '=' != op_sym
		if self.__decimal_matches(val, rhs_raw, is_approx, pct_suf):
			if all_grounded:
				self.__record_rhs(rhs_raw, verified)
		elif not ((is_approx and self.__approx_rel_matches(val, rhs_raw, pct_suf)) or ((not all_grounded) and self.__unit_scaled_matches(val, rhs_raw, (is_approx, pct_suf), match_end))):
			with localcontext() as ctx:
				ctx.prec = 28
				exp_s = str(val.normalize())
			errors.append(f'derived_calc mismatch: "{lhs.strip()} {op_sym} {rhs_raw}" evaluates to {exp_s}, not {rhs_raw}')
	# @used-by :func:`agent_tools.claims.extract_verified_inline_calc_numbers()`
	# @used-by :meth:`Df.Harness.Analysis.Claim.NumericGrounding.NumericGrounding.__compute()`
	# @used-by :meth:`Df.Harness.Analysis.Claim.StructureAuditor.StructureAuditor.__check_numbers()`
	# @used-by tests/121–140/140.py::T140::t1
	# @used-by tests/121–140/140.py::T140::t2
	# @used-by tests/121–140/140.py::T140::t3
	def extract(self) -> tuple[set[str], list[str]]:
		verified: set[str] = set()
		errors: list[str] = []
		if isinstance(self.__text, str) and self.__text:
			# 2026-12-29
			# "Verify ungrounded prose inline arithmetic across exact and approximate operators":
			# https://github.com/dmitry-ai/harness/issues/1276
			self.__code_spans = self.__find_code_spans(self.__text)
			expanded = set(self.__grounded)
			for g in list(self.__grounded):
				expanded.add(g.replace(',', ''))
				expanded.add(g.replace(',', '.'))
			for m in _INLINE_EQ_RE.finditer(self.__text):
				self.__process_match(m, expanded, verified, errors)
		return (verified, errors)
	# 2026-12-29
	# "Verify ungrounded prose inline arithmetic across exact and approximate operators":
	# https://github.com/dmitry-ai/harness/issues/1276
	# @used-by :meth:`InlineCalcVerifier.__process_match()`
	@staticmethod
	def __all_grounded(lit_tokens: set[str], expanded: set[str]) -> bool:
		return all((tok in expanded or tok.replace(',', '') in expanded or tok in _ALLOWED_CONSTANTS for tok in lit_tokens))
	# 2026-12-29
	# "Verify ungrounded prose inline arithmetic across exact and approximate operators":
	# https://github.com/dmitry-ai/harness/issues/1276
	# @used-by :meth:`InlineCalcVerifier.__find_code_spans()`
	@staticmethod
	def __find_closing_fence(text: str, start: int, fence: str) -> int:
		flen, length, pos, r = (len(fence), len(text), start, -1)
		while pos < length:
			cand = text.find(fence, pos)
			if 0 > cand:
				break
			end_c = cand + flen
			left_ok = cand == start or '`' != text[cand - 1]
			right_ok = end_c == length or '`' != text[end_c]
			if left_ok and right_ok:
				r = cand
				break
			pos = end_c
		return r
	# 2026-12-29
	# "Verify ungrounded prose inline arithmetic across exact and approximate operators":
	# https://github.com/dmitry-ai/harness/issues/1276
	# @used-by :meth:`InlineCalcVerifier.extract()`
	@staticmethod
	def __find_code_spans(text: str) -> tuple[tuple[int, int], ...]:
		spans: list[tuple[int, int]] = []
		idx, length = (0, len(text))
		while idx < length:
			pos = text.find('`', idx)
			if 0 > pos:
				break
			end_open = pos
			while end_open < length and '`' == text[end_open]:
				end_open += 1
			fence = text[pos:end_open]
			close = InlineCalcVerifier.__find_closing_fence(text, end_open, fence)
			if 0 > close:
				idx = end_open
			else:
				spans.append((pos, close + len(fence)))
				idx = close + len(fence)
		return tuple(spans)
	# 2026-12-29
	# "Verify ungrounded prose inline arithmetic across exact and approximate operators":
	# https://github.com/dmitry-ai/harness/issues/1276
	# @used-by :meth:`InlineCalcVerifier.__decimal_matches()`
	# @used-by :meth:`InlineCalcVerifier.__parse_decimal()`
	@staticmethod
	def __parse_clean_decimal(stated_raw: str) -> tuple[str, Decimal | None]:
		clean = re.sub('(?<=\\d)[ \\u00a0\\u202f](?=\\d{3}(?!\\d))', '', stated_raw.strip())
		clean = re.sub('(?<=\\d),(?=\\d{3}(?!\\d))', '', clean).replace(',', '.')
		try:
			stated: Decimal | None = Decimal(clean)
		except InvalidOperation:
			stated = None
		return (clean, stated)
	# 2026-12-29
	# "Verify ungrounded prose inline arithmetic across exact and approximate operators":
	# https://github.com/dmitry-ai/harness/issues/1276
	# @used-by :meth:`InlineCalcVerifier.__approx_rel_matches()`
	# @used-by :meth:`InlineCalcVerifier.__is_hyphen_range()`
	@staticmethod
	def __parse_decimal(stated_raw: str) -> Decimal | None:
		return InlineCalcVerifier.__parse_clean_decimal(stated_raw)[1]