# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from typing import Any
from Df.Harness.Xref.Js.Lexer import Lexer as JsLexer
# 2026-12-27
# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
# https://github.com/dmitry-ai/harness/issues/1088
class JsTypeContextTracker:
	__ASI_CONT_CUR = frozenset({'&', ':', '?', '|'})
	__ASI_CONT_PREV = frozenset({'&', '(', ',', ':', '<', '=', '=>', '?', '[', '{', '|'})
	__CLOSE_MAP = {')': '(', '>': '<', ']': '[', '}': '{'}
	__EXPR_CONT_KWS = frozenset({'await', 'case', 'delete', 'extends', 'in', 'instanceof', 'new', 'of', 'return', 'throw', 'typeof', 'yield'})
	__FIELD_MODS = frozenset({'*', 'abstract', 'accessor', 'async', 'declare', 'get', 'override', 'private', 'protected', 'public', 'readonly', 'set', 'static'})
	__FWD_DELTA = {'(': 1, ')': -1, '[': 1, ']': -1, '{': 1, '}': -1}
	__REV_DELTA = {'(': -1, ')': 1, '[': -1, ']': 1, '{': -1, '}': 1}
	__VAR_DECL_KWS = frozenset({'const', 'let', 'var'})
	# 2026-12-27
	# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
	# https://github.com/dmitry-ai/harness/issues/1088
	# @used-by :meth:`JsTypeContextTracker.is_ternary_colon()`
	@classmethod
	def __has_closing_ternary_colon(cls, toks: list[tuple[str, str, int]], col_i: int, arrow_i: int) -> bool:
		d, q_bal, i, r = (0, 0, col_i + 1, False)
		while i < len(toks) and 0 <= d and (not r):
			t = toks[i][1]
			d += cls.__FWD_DELTA.get(t, 0)
			if 0 == d and t not in cls.__FWD_DELTA:
				asi = i > arrow_i + 1 and toks[i][2] > toks[i - 1][2] and toks[i - 1][1] not in cls.__ASI_CONT_PREV and t not in cls.__ASI_CONT_CUR
				if t in (';', ',') or asi:
					break
				if cls.__is_ternary_q(toks, i):
					q_bal += 1
				elif ':' == t:
					if 0 < q_bal:
						q_bal -= 1
					else:
						r = i > arrow_i
						break
			i += 1
		return r
	# 2026-12-27
	# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
	# https://github.com/dmitry-ai/harness/issues/1088
	# @used-by :meth:`JsTypeContextTracker.is_ternary_colon()`
	@classmethod
	def __has_open_ternary_q(cls, toks: list[tuple[str, str, int]], open_p: int) -> bool:
		d, q_bal, i, r = (0, 0, open_p - 1, False)
		while 0 <= i and 0 <= d and (not r):
			t = toks[i][1]
			d += cls.__REV_DELTA.get(t, 0)
			if 0 == d and t not in cls.__REV_DELTA:
				if t in (';', '=', ',', '=>'):
					break
				if ':' == t:
					q_bal += 1
				elif cls.__is_ternary_q(toks, i):
					r = 0 == q_bal
					q_bal -= 1
			i -= 1
		return r
	# 2026-12-27
	# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
	# https://github.com/dmitry-ai/harness/issues/1088
	# @used-by :meth:`JsTypeContextTracker.__is_type_prefix()`
	@staticmethod
	def __inside_angle_type(toks: list[tuple[str, str, int]], comma_i: int) -> bool:
		depths, i, r = ({')': 0, ']': 0, '}': 0, '>': 0}, comma_i - 1, False)
		op_map = {'(': ')', '[': ']', '{': '}', '<': '>'}
		while 0 <= i:
			t = toks[i][1]
			if '<' == t and 0 == sum(depths.values()):
				r = 0 < i and 'word' == toks[i - 1][0]
				break
			if 0 == sum(depths.values()) and t in ('(', '[', '{', ';', '='):
				break
			if t in depths:
				depths[t] += 1
			elif t in op_map and 0 < depths[op_map[t]]:
				depths[op_map[t]] -= 1
			i -= 1
		return r
	# 2026-12-27
	# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
	# https://github.com/dmitry-ai/harness/issues/1088
	# @used-by :meth:`JsTypeContextTracker.is_class_member_start()`
	@classmethod
	def __is_asi_stmt_end(cls, toks: list[tuple[str, str, int]], j: int) -> bool:
		kind, txt, ln = toks[j]
		postfix = 0 < j and txt in ('+', '-') and txt == toks[j - 1][1] and ln == toks[j - 1][2]
		return kind in ('regex', 'str') or txt.isdigit() or txt in (')', '>', ']') or postfix or ('word' == kind and txt not in cls.__EXPR_CONT_KWS)
	# 2026-12-27
	# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
	# https://github.com/dmitry-ai/harness/issues/1088
	# @used-by :meth:`JsTypeContextTracker.split_param_segs()`
	@staticmethod
	def __is_balanced_generic(toks: list[tuple[str, str, int]], lt_i: int, close_p: int) -> bool:
		gt = JsLexer.match_delim(toks, lt_i, '<', '>')
		valid_end = gt < close_p and '>' == toks[gt][1] and (gt + 1 == close_p or toks[gt + 1][1] in ('(', ')', ',', '.', '>', '[', ']', '{', '}'))
		return valid_end and (not any(('=' == toks[m][1] for m in range(lt_i + 1, gt))))
	# 2026-12-27
	# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
	# https://github.com/dmitry-ai/harness/issues/1088
	# @used-by :meth:`JsTypeContextTracker.__is_type_prefix()`
	@staticmethod
	def __is_direct_type_tok(toks: list[tuple[str, str, int]], j: int) -> bool:
		t = toks[j][1] if 0 <= j else ''
		return t in ('<', 'as', 'satisfies') or (t in ('|', '&') and (0 == j or t != toks[j - 1][1]))
	# 2026-12-27
	# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
	# https://github.com/dmitry-ai/harness/issues/1088
	# @used-by :meth:`JsTypeContextTracker.skip_ret_type()`
	@staticmethod
	def __is_ret_stop(toks: list[tuple[str, str, int]], i: int, for_arrow: bool) -> bool:
		t = toks[i][1]
		if for_arrow:
			r = t in ('=>', ';', ',', ')', '}')
		else:
			r = t in (';', '}') or ('{' == t and toks[i - 1][1] not in (':', '|', '&', '=>'))
		return r
	# 2026-12-27
	# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
	# https://github.com/dmitry-ai/harness/issues/1088
	# @used-by :meth:`JsTypeContextTracker.__has_closing_ternary_colon()`
	# @used-by :meth:`JsTypeContextTracker.__has_open_ternary_q()`
	@staticmethod
	def __is_ternary_q(toks: list[tuple[str, str, int]], i: int) -> bool:
		return '?' == toks[i][1] and (0 == i or '?' != toks[i - 1][1]) and (i + 1 >= len(toks) or toks[i + 1][1] not in ('.', '?', ':'))
	# 2026-12-27
	# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
	# https://github.com/dmitry-ai/harness/issues/1088
	# @used-by :meth:`JsTypeContextTracker.__is_type_prefix()`
	@classmethod
	def __is_type_alias_eq(cls, toks: list[tuple[str, str, int]], eq_i: int) -> bool:
		j = eq_i - 1
		if 0 <= j and '>' == toks[j][1]:
			j = cls.back_match_delim(toks, j, '<', '>') - 1
		return 1 <= j and 'word' == toks[j][0] and 'type' == toks[j - 1][1] and toks[j - 1][2] == toks[j][2] and (2 > j or '.' != toks[j - 2][1])
	# 2026-12-27
	# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
	# https://github.com/dmitry-ai/harness/issues/1088
	# @used-by :meth:`JsTypeContextTracker.is_ts_type_arrow()`
	@classmethod
	def __is_type_prefix(cls, toks: list[tuple[str, str, int]], j: int, scope_k: str) -> bool:
		t = toks[j][1] if 0 <= j else ''
		if cls.__is_direct_type_tok(toks, j):
			r = True
		elif ',' == t:
			r = cls.__inside_angle_type(toks, j)
		elif '=' == t:
			r = cls.__is_type_alias_eq(toks, j)
		else:
			r = ':' == t and (cls.__is_var_type_colon(toks, j) or ('class' == scope_k and cls.is_class_field_type_colon(toks, j)))
		return r
	# 2026-12-27
	# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
	# https://github.com/dmitry-ai/harness/issues/1088
	# @used-by :meth:`JsTypeContextTracker.__is_type_prefix()`
	# @used-by :meth:`JsTypeContextTracker.collect_type_parens()`
	@classmethod
	def __is_var_type_colon(cls, toks: list[tuple[str, str, int]], col_i: int) -> bool:
		j = col_i - 1
		if 0 <= j and toks[j][1] in ('?', '!'):
			j -= 1
		return 1 <= j and 'word' == toks[j][0] and toks[j - 1][1] in cls.__VAR_DECL_KWS
	# 2026-12-27
	# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
	# https://github.com/dmitry-ai/harness/issues/1088
	# @used-by :meth:`JsTypeContextTracker.is_class_member_start()`
	@classmethod
	def __step_back_field_mods(cls, toks: list[tuple[str, str, int]], start: int) -> int:
		j = start
		while 0 <= j:
			if toks[j][1] in cls.__FIELD_MODS and (0 == j or '.' != toks[j - 1][1]):
				j -= 1
			else:
				k = cls.back_match_delim(toks, j, '(', ')') - 1 if ')' == toks[j][1] else j
				if 0 <= k and 'word' == toks[k][0]:
					while 2 <= k and '.' == toks[k - 1][1] and 'word' == toks[k - 2][0]:
						k -= 2
				if 1 <= k and '@' == toks[k - 1][1]:
					j = k - 2
				else:
					break
		return j
	# 2026-12-27
	# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
	# https://github.com/dmitry-ai/harness/issues/1088
	# @used-by :meth:`JsTypeContextTracker.mark_type_expr()`
	# @used-by :meth:`JsTypeContextTracker.skip_ret_type()`
	# @used-by :meth:`JsTypeContextTracker.split_param_segs()`
	@classmethod
	def __update_depths(cls, tok: str, depths: dict[str, int], *, allow_angle: bool) -> None:
		if tok in depths and ('<' != tok or allow_angle):
			depths[tok] += 1
		elif tok in cls.__CLOSE_MAP and 0 < depths[cls.__CLOSE_MAP[tok]]:
			depths[cls.__CLOSE_MAP[tok]] -= 1
	# 2026-12-27
	# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
	# https://github.com/dmitry-ai/harness/issues/1088
	# @used-by :meth:`Df.Harness.Gate.JsOverrideContextResolver.JsOverrideContextResolver.__typed_lhs_var()`
	# @used-by :meth:`Df.Harness.Gate.JsOverrideContextResolver.JsOverrideContextResolver.is_amd_callback()`
	# @used-by :meth:`Df.Harness.Gate.JsOverrideContextResolver.JsOverrideContextResolver.step_back_decorator()`
	# @used-by :meth:`Df.Harness.Gate.PhpJsMemberOrderScanner.PhpJsMemberOrderScanner.__js_step_back_dec()`
	# @used-by :meth:`Df.Harness.Tdd.MemberOrderRefactorSpecification.MemberOrderRefactorSpecification.__js_step_back_dec()`
	# @used-by :meth:`JsTypeContextTracker.__is_type_alias_eq()`
	# @used-by :meth:`JsTypeContextTracker.__step_back_field_mods()`
	# @used-by :meth:`JsTypeContextTracker.is_class_field_type_colon()`
	@staticmethod
	def back_match_delim(toks: list[tuple[str, str, int]], close_i: int, op: str, cl: str) -> int:
		depth, i, r = (0, close_i, -1)
		while 0 <= i:
			t = toks[i][1]
			depth += 1 if cl == t else (-1 if op == t else 0)
			if 0 == depth:
				r = i
				break
			i -= 1
		return r
	# 2026-12-27
	# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
	# https://github.com/dmitry-ai/harness/issues/1088
	# @used-by :meth:`Df.Harness.Gate.JsFuncParamsScanner.JsFuncParamsScanner.__init_state()`
	@classmethod
	def collect_type_parens(cls, toks: list[tuple[str, str, int]]) -> set[int]:
		out, i, n = (set(), 0, len(toks))
		while i < n:
			kind, txt, ln = toks[i]
			prev = toks[i - 1][1] if 0 < i else ''
			if 'word' == kind and 'type' == txt and '.' != prev and i + 1 < n and 'word' == toks[i + 1][0] and ln == toks[i + 1][2]:
				j = JsLexer.match_delim(toks, i + 2, '<', '>') + 1 if i + 2 < n and '<' == toks[i + 2][1] else i + 2
				i = cls.mark_type_expr(toks, j + 1, frozenset({';', '}'}), out) if j < n and '=' == toks[j][1] else i + 1
			elif 'punct' == kind and ':' == txt and cls.__is_var_type_colon(toks, i):
				i = cls.mark_type_expr(toks, i + 1, frozenset({';', '=', ',', '}'}), out)
			else:
				i += 1
		return out
	# 2026-12-27
	# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
	# https://github.com/dmitry-ai/harness/issues/1088
	# @used-by :meth:`Df.Harness.Gate.JsFuncParamsScanner.JsFuncParamsScanner.__step_word_or_paren()`
	# @used-by :meth:`JsTypeContextTracker.__is_type_prefix()`
	@classmethod
	def is_class_field_type_colon(cls, toks: list[tuple[str, str, int]], col_i: int) -> bool:
		j = col_i - 2 if 1 <= col_i and toks[col_i - 1][1] in ('!', '?') else col_i - 1
		if 0 <= j and toks[j][0] in ('str', 'word'):
			name_i = j
		elif 0 <= j and ']' == toks[j][1]:
			name_i = cls.back_match_delim(toks, j, '[', ']')
		else:
			name_i = -1
		return 0 <= name_i and cls.is_class_member_start(toks, name_i)
	# 2026-12-27
	# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
	# https://github.com/dmitry-ai/harness/issues/1088
	# @used-by :meth:`Df.Harness.Gate.JsFuncParamsScanner.JsFuncParamsScanner.__record_method()`
	# @used-by :meth:`Df.Harness.Gate.PhpJsMemberOrderScanner.PhpJsMemberOrderScanner.__js_step_class_member()`
	# @used-by :meth:`Df.Harness.Tdd.MemberOrderRefactorSpecification.MemberOrderRefactorSpecification.__js_step_member()`
	# @used-by :meth:`JsTypeContextTracker.is_class_field_type_colon()`
	@classmethod
	def is_class_member_start(cls, toks: list[tuple[str, str, int]], name_i: int) -> bool:
		j = name_i - 2 if 0 < name_i and toks[name_i - 1][1] in ('#', '*') else name_i - 1
		j = cls.__step_back_field_mods(toks, j)
		return 0 > j or toks[j][1] in ('{', ';', '}') or (toks[j][2] < toks[j + 1][2] and cls.__is_asi_stmt_end(toks, j))
	# 2026-12-27
	# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
	# https://github.com/dmitry-ai/harness/issues/1088
	# @used-by :meth:`Df.Harness.Gate.JsFuncParamsScanner.JsFuncParamsScanner.__record_arrow()`
	@classmethod
	def is_ternary_colon(cls, toks: list[tuple[str, str, int]], open_p: int, col_i: int, arrow_i: int) -> bool:
		return arrow_i < len(toks) and '=>' == toks[arrow_i][1] and cls.__has_open_ternary_q(toks, open_p) and (not cls.__has_closing_ternary_colon(toks, col_i, arrow_i))
	# 2026-12-27
	# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
	# https://github.com/dmitry-ai/harness/issues/1088
	# @used-by :meth:`Df.Harness.Gate.JsFuncParamsScanner.JsFuncParamsScanner.__record_arrow()`
	@classmethod
	def is_ts_type_arrow(cls, st: dict[str, Any], toks: list[tuple[str, str, int]], open_p: int) -> bool:
		in_iface = any(('interface' == f[0] for f in st['stack']))
		if open_p in st['type_parens'] or in_iface:
			r = True
		else:
			scope_k = st['stack'][-1][0] if st['stack'] and 0 == st['p_depth'] else ''
			j = open_p - 1
			while 0 <= j and toks[j][1] in ('(', 'readonly'):
				j -= 1
			r = cls.__is_type_prefix(toks, j, scope_k)
		return r
	# 2026-12-27
	# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
	# https://github.com/dmitry-ai/harness/issues/1088
	# @used-by :meth:`Df.Harness.Gate.JsFuncParamsScanner.JsFuncParamsScanner.__step_word_or_paren()`
	# @used-by :meth:`JsTypeContextTracker.collect_type_parens()`
	@classmethod
	def mark_type_expr(cls, toks: list[tuple[str, str, int]], start: int, stop_toks: frozenset[str], out: set[int]) -> int:
		depths, i, n = ({'(': 0, '<': 0, '[': 0, '{': 0}, start, len(toks))
		while i < n:
			t = toks[i][1]
			top = 0 == sum(depths.values())
			if top and (t in stop_toks or (i > start and toks[i][2] > toks[i - 1][2] and toks[i - 1][1] not in cls.__ASI_CONT_PREV and t not in cls.__ASI_CONT_CUR)):
				break
			if '(' == t:
				out.add(i)
			cls.__update_depths(t, depths, allow_angle=True)
			i += 1
		return i
	# 2026-12-27
	# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
	# https://github.com/dmitry-ai/harness/issues/1088
	# @used-by :meth:`Df.Harness.Gate.JsFuncParamsScanner.JsFuncParamsScanner.__record_arrow()`
	# @used-by :meth:`Df.Harness.Gate.JsFuncParamsScanner.JsFuncParamsScanner.__record_function()`
	# @used-by :meth:`Df.Harness.Gate.JsFuncParamsScanner.JsFuncParamsScanner.__record_method()`
	# @used-by :meth:`Df.Harness.Gate.PhpJsMemberOrderScanner.PhpJsMemberOrderScanner.__js_method_end()`
	# @used-by :meth:`Df.Harness.Tdd.MemberOrderRefactorSpecification.MemberOrderRefactorSpecification.__js_step_member()`
	@classmethod
	def skip_ret_type(cls, toks: list[tuple[str, str, int]], idx: int, seen_parens: set[int], *, for_arrow: bool) -> int:
		n = len(toks)
		if idx >= n or ':' != toks[idx][1] or (for_arrow and idx + 1 < n and 'word' == toks[idx + 1][0] and 'async' == toks[idx + 1][1]):
			r = idx
		else:
			depths, i = ({'(': 0, '<': 0, '[': 0, '{': 0}, idx + 1)
			while i < n:
				t = toks[i][1]
				asi = (not for_arrow) and i > idx + 1 and toks[i][2] > toks[i - 1][2] and toks[i - 1][1] not in cls.__ASI_CONT_PREV and t not in cls.__ASI_CONT_CUR and '{' != t
				if 0 == sum(depths.values()) and (asi or cls.__is_ret_stop(toks, i, for_arrow)):
					break
				if '(' == t:
					seen_parens.add(i)
				cls.__update_depths(t, depths, allow_angle=True)
				i += 1
			r = i
		return r
	# 2026-12-27
	# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
	# https://github.com/dmitry-ai/harness/issues/1088
	# @used-by :meth:`Df.Harness.Gate.JsFuncParamsScanner.JsFuncParamsScanner.__count_params()`
	@classmethod
	def split_param_segs(cls, toks: list[tuple[str, str, int]], open_p: int, close_p: int, seen_parens: set[int]) -> list[tuple[int, int]]:
		segs, seg_s, mode = ([], open_p + 1, 0)
		depths = {'(': 0, '<': 0, '[': 0, '{': 0}
		for k in range(open_p + 1, close_p + 1):
			t = toks[k][1] if k < close_p else ','
			top = 0 == sum(depths.values())
			if ',' == t and top:
				if seg_s < k:
					segs.append((seg_s, k))
				seg_s, mode = (k + 1, 0)
			elif ':' == t and top and 0 == mode:
				mode = 1
			elif '=' == t and top:
				mode = 2
			else:
				if '(' == t and 1 == mode:
					seen_parens.add(k)
				cls.__update_depths(t, depths, allow_angle=2 != mode or ('<' == t and cls.__is_balanced_generic(toks, k, close_p)))
		return segs
