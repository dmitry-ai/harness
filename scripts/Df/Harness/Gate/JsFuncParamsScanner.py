# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Sequence
from typing import Any
from Df.Harness.Xref.Js.Lexer import Lexer as JsLexer
import re
# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
class JsFuncParamsScanner:
	__AMD_CALLEES = frozenset({'define', 'require', 'requirejs'})
	__CLOSE_MAP = {')': '(', '>': '<', ']': '[', '}': '{'}
	__CLS_MOD_KWS = frozenset({'*', 'abstract', 'async', 'declare', 'default', 'export', 'get', 'override', 'private', 'protected', 'public', 'readonly', 'set', 'static'})
	__DI_DECS = frozenset({'Autowired', 'Inject', 'Injectable'})
	__MOD_KWS = frozenset({'*', 'abstract', 'async', 'get', 'override', 'private', 'protected', 'public', 'readonly', 'set', 'static'})
	__OVERRIDE_DOC_RE = re.compile(r'(?:@override\b|\{?@inheritdoc\b)', re.I)
	__PARAM_PROP_KWS = frozenset({'private', 'protected', 'public', 'readonly'})
	__SKIP_METHOD_NAMES = frozenset({'await', 'case', 'catch', 'class', 'const', 'default', 'delete', 'do', 'else', 'export', 'extends', 'finally', 'for', 'from', 'function', 'if', 'implements', 'import', 'in', 'instanceof', 'interface', 'let', 'new', 'of', 'return', 'super', 'switch', 'throw', 'try', 'type', 'typeof', 'var', 'void', 'while', 'with', 'yield'})
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`JsFuncParamsScanner.__is_amd_callback()`
	# @used-by :meth:`JsFuncParamsScanner.__is_type_alias_eq()`
	# @used-by :meth:`JsFuncParamsScanner.__step_back_decorator()`
	@staticmethod
	def __back_match_delim(toks: list[tuple[str, str, int]], close_i: int, op: str, cl: str) -> int:
		depth, i, r = (0, close_i, -1)
		while 0 <= i:
			t = toks[i][1]
			depth += 1 if cl == t else (-1 if op == t else 0)
			if 0 == depth:
				r = i
				break
			i -= 1
		return r
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`JsFuncParamsScanner.__mark_block_body()`
	# @used-by :meth:`JsFuncParamsScanner.__record_method()`
	@classmethod
	def __collect_member_meta(cls, toks: list[tuple[str, str, int]], idx: int, lines: list[str], *, for_class: bool=False) -> tuple[bool, bool]:
		mods = cls.__CLS_MOD_KWS if for_class else cls.__MOD_KWS
		has_ov, has_di, j, anchor_ln = (False, False, idx - 1, toks[idx][2])
		while 0 <= j:
			t = toks[j][1]
			if t in mods:
				has_ov = has_ov or 'override' == t
				anchor_ln, j = (toks[j][2], j - 1)
			else:
				dec_end, dec_name = cls.__step_back_decorator(toks, j)
				if -1 != dec_end:
					has_di = has_di or dec_name in cls.__DI_DECS
					anchor_ln, j = (toks[dec_end][2], dec_end - 1)
				else:
					break
		return (has_ov or cls.__has_jsdoc_override(lines, anchor_ln), has_di)
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`JsFuncParamsScanner.__record_arrow()`
	# @used-by :meth:`JsFuncParamsScanner.__record_function()`
	# @used-by :meth:`JsFuncParamsScanner.__record_method()`
	@classmethod
	def __count_params(cls, st: dict[str, Any], open_p: int, close_p: int) -> tuple[int, bool]:
		toks = st['toks']
		segs = cls.__split_param_segs(toks, open_p, close_p, st['seen_parens'])
		if segs and cls.__is_ts_this_param(toks, segs[0][0], segs[0][1]):
			segs = segs[1:]
		has_di_prop = any((cls.__is_di_or_prop_param(toks, s, e) for s, e in segs))
		return (len(segs), has_di_prop)
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`JsFuncParamsScanner.__collect_member_meta()`
	@classmethod
	def __has_jsdoc_override(cls, lines: list[str], anchor_line: int) -> bool:
		end_idx, r = (anchor_line - 2, False)
		if 0 <= end_idx and lines[end_idx].strip().endswith('*/'):
			st = end_idx
			while 0 <= st and (not lines[st].strip().startswith('/*')):
				st -= 1
			if 0 <= st and lines[st].strip().startswith('/**'):
				r = bool(cls.__OVERRIDE_DOC_RE.search('\n'.join(lines[st:end_idx + 1])))
		return r
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`JsFuncParamsScanner.__is_type_prefix()`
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
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`JsFuncParamsScanner.__record_arrow()`
	# @used-by :meth:`JsFuncParamsScanner.__record_function()`
	@classmethod
	def __is_amd_callback(cls, toks: list[tuple[str, str, int]], start_idx: int) -> bool:
		k = start_idx - 1 if 0 < start_idx and 'async' == toks[start_idx - 1][1] else start_idx
		r = False
		if 2 <= k and ',' == toks[k - 1][1] and ']' == toks[k - 2][1]:
			sq = cls.__back_match_delim(toks, k - 2, '[', ']')
			if 2 <= sq and '(' == toks[sq - 1][1] and toks[sq - 2][1] in cls.__AMD_CALLEES and (3 > sq or '.' != toks[sq - 3][1]):
				r = True
			elif 4 <= sq and ',' == toks[sq - 1][1] and 'str' == toks[sq - 2][0] and '(' == toks[sq - 3][1] and 'define' == toks[sq - 4][1] and (5 > sq or '.' != toks[sq - 5][1]):
				r = True
		return r
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`JsFuncParamsScanner.__split_param_segs()`
	@staticmethod
	def __is_balanced_generic(toks: list[tuple[str, str, int]], lt_i: int, close_p: int) -> bool:
		gt = JsLexer.match_delim(toks, lt_i, '<', '>')
		valid_end = gt < close_p and '>' == toks[gt][1] and (gt + 1 == close_p or toks[gt + 1][1] in ('(', ')', ',', '.', '>', '[', ']', '{', '}'))
		return valid_end and (not any(('=' == toks[m][1] for m in range(lt_i + 1, gt))))
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`JsFuncParamsScanner.__count_params()`
	@classmethod
	def __is_di_or_prop_param(cls, toks: list[tuple[str, str, int]], seg_s: int, seg_e: int) -> bool:
		i, r = (seg_s, False)
		while i < seg_e and '@' == toks[i][1]:
			j = i + 1
			while j + 2 < seg_e and '.' == toks[j + 1][1]:
				j += 2
			if j < seg_e and toks[j][1] in cls.__DI_DECS:
				r = True
			i = JsLexer.match_delim(toks, j + 1, '(', ')') + 1 if j + 1 < seg_e and '(' == toks[j + 1][1] else j + 1
		if (not r) and i < seg_e and toks[i][1] in cls.__PARAM_PROP_KWS:
			r = True
		return r
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`JsFuncParamsScanner.__is_type_prefix()`
	@staticmethod
	def __is_direct_type_tok(toks: list[tuple[str, str, int]], j: int) -> bool:
		t = toks[j][1] if 0 <= j else ''
		return t in ('<', 'as', 'satisfies') or (t in ('|', '&') and (0 == j or t != toks[j - 1][1]))
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`JsFuncParamsScanner.__skip_ret_type()`
	@staticmethod
	def __is_ret_stop(toks: list[tuple[str, str, int]], i: int, for_arrow: bool) -> bool:
		t = toks[i][1]
		if for_arrow:
			r = t in ('=>', ';', ',', ')', '}')
		else:
			r = t in (';', '}') or ('{' == t and toks[i - 1][1] not in (':', '|', '&', '=>'))
		return r
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`JsFuncParamsScanner.__count_params()`
	@staticmethod
	def __is_ts_this_param(toks: list[tuple[str, str, int]], seg_s: int, seg_e: int) -> bool:
		return seg_s < seg_e and 'this' == toks[seg_s][1] and (seg_s + 1 == seg_e or ':' == toks[seg_s + 1][1])
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`JsFuncParamsScanner.__record_arrow()`
	@classmethod
	def __is_ts_type_arrow(cls, st: dict[str, Any], toks: list[tuple[str, str, int]], open_p: int) -> bool:
		scope_k = st['stack'][-1][0] if st['stack'] else ''
		j = open_p - 1
		while 0 <= j and toks[j][1] in ('(', 'readonly'):
			j -= 1
		return 'interface' == scope_k or cls.__is_type_prefix(toks, j, scope_k)
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`JsFuncParamsScanner.__is_type_prefix()`
	@classmethod
	def __is_type_alias_eq(cls, toks: list[tuple[str, str, int]], eq_i: int) -> bool:
		j = eq_i - 1
		if 0 <= j and '>' == toks[j][1]:
			j = cls.__back_match_delim(toks, j, '<', '>') - 1
		return 1 <= j and 'word' == toks[j][0] and 'type' == toks[j - 1][1] and (2 > j or '.' != toks[j - 2][1])
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`JsFuncParamsScanner.__is_ts_type_arrow()`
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
			r = ':' == t and ('class' == scope_k or cls.__is_var_type_colon(toks, j))
		return r
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`JsFuncParamsScanner.__is_type_prefix()`
	@staticmethod
	def __is_var_type_colon(toks: list[tuple[str, str, int]], col_i: int) -> bool:
		j = col_i - 1
		if 0 <= j and toks[j][1] in ('?', '!'):
			j -= 1
		return 1 <= j and 'word' == toks[j][0] and toks[j - 1][1] in ('const', 'let', 'var')
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`JsFuncParamsScanner.__step_word_or_paren()`
	@classmethod
	def __mark_block_body(cls, st: dict[str, Any], toks: list[tuple[str, str, int]], idx: int, kind_kw: str) -> None:
		prev = toks[idx - 1][1] if 0 < idx else ''
		if '.' != prev:
			j, n = (idx + 1, len(toks))
			cname = toks[j][1] if j < n and 'word' == toks[j][0] else '<anon>'
			_, has_di = cls.__collect_member_meta(toks, idx, st['lines'], for_class=True) if 'class' == kind_kw else (False, False)
			while j < n and '{' != toks[j][1] and ';' != toks[j][1]:
				j = JsLexer.match_delim(toks, j, '<', '>') + 1 if '<' == toks[j][1] else j + 1
			if j < n and '{' == toks[j][1]:
				st['body_opens'][j] = (kind_kw, cname, has_di)
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`JsFuncParamsScanner.__step_word_or_paren()`
	@classmethod
	def __record_arrow(cls, st: dict[str, Any], toks: list[tuple[str, str, int]], open_p: int) -> None:
		close_p = JsLexer.match_delim(toks, open_p, '(', ')')
		after = cls.__skip_ret_type(toks, close_p + 1, st['seen_parens'], for_arrow=True)
		if after < len(toks) and '=>' == toks[after][1] and (not cls.__is_amd_callback(toks, open_p)) and (not cls.__is_ts_type_arrow(st, toks, open_p)):
			cnt, _ = cls.__count_params(st, open_p, close_p)
			scope = st['stack'][-1][1] if st['stack'] and st['stack'][-1][1] else '<module>'
			st['lambdas'].setdefault(scope, []).append((cnt, toks[open_p][2]))
			if after + 1 < len(toks) and '{' == toks[after + 1][1]:
				st['body_opens'][after + 1] = ('fn', scope, False)
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`JsFuncParamsScanner.__step_word_or_paren()`
	@classmethod
	def __record_function(cls, st: dict[str, Any], toks: list[tuple[str, str, int]], idx: int) -> None:
		j, n = (idx + 1, len(toks))
		j = j + 1 if j < n and '*' == toks[j][1] else j
		name = toks[j][1] if j < n and 'word' == toks[j][0] else ''
		j = j + 1 if name else j
		j = JsLexer.match_delim(toks, j, '<', '>') + 1 if j < n and '<' == toks[j][1] else j
		if j < n and '(' == toks[j][1]:
			st['seen_parens'].add(j)
			close_p = JsLexer.match_delim(toks, j, '(', ')')
			after = cls.__skip_ret_type(toks, close_p + 1, st['seen_parens'], for_arrow=False)
			cnt, _ = cls.__count_params(st, j, close_p)
			exempt = cls.__is_amd_callback(toks, idx)
			cls.__store_entry(st, toks[idx][2], (name, cnt, exempt, after))
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`JsFuncParamsScanner.__step_word_or_paren()`
	@classmethod
	def __record_method(cls, st: dict[str, Any], toks: list[tuple[str, str, int]], idx: int) -> None:
		name, n = (toks[idx][1], len(toks))
		j = JsLexer.match_delim(toks, idx + 1, '<', '>') + 1 if idx + 1 < n and '<' == toks[idx + 1][1] else idx + 1
		if j < n and '(' == toks[j][1] and j not in st['seen_parens']:
			close_p = JsLexer.match_delim(toks, j, '(', ')')
			after = cls.__skip_ret_type(toks, close_p + 1, st['seen_parens'], for_arrow=False)
			prev = toks[idx - 1][1] if 0 < idx else ''
			in_cls = bool(st['stack']) and 'class' == st['stack'][-1][0]
			ok_prev = prev in ('{', ';', '}', ',') or prev in cls.__MOD_KWS or (in_cls and prev not in ('.', 'new', 'return', '=', '(', '?'))
			if ok_prev and after < n and '{' == toks[after][1]:
				st['seen_parens'].add(j)
				cnt, has_prop = cls.__count_params(st, j, close_p)
				has_ov, has_di = cls.__collect_member_meta(toks, idx, st['lines']) if in_cls else (False, False)
				cls_di = st['stack'][-1][2] if in_cls else False
				exempt = in_cls and ((has_prop or has_di or cls_di) if 'constructor' == name else has_ov)
				cls.__store_entry(st, toks[idx][2], (name, cnt, exempt, after))
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`JsFuncParamsScanner.__record_arrow()`
	# @used-by :meth:`JsFuncParamsScanner.__record_function()`
	# @used-by :meth:`JsFuncParamsScanner.__record_method()`
	@classmethod
	def __skip_ret_type(cls, toks: list[tuple[str, str, int]], idx: int, seen_parens: set[int], *, for_arrow: bool) -> int:
		n = len(toks)
		if idx >= n or ':' != toks[idx][1]:
			r = idx
		else:
			depths, i = ({'(': 0, '<': 0, '[': 0, '{': 0}, idx + 1)
			while i < n:
				t = toks[i][1]
				if 0 == sum(depths.values()) and cls.__is_ret_stop(toks, i, for_arrow):
					break
				if '(' == t:
					seen_parens.add(i)
				cls.__update_depths(t, depths, allow_angle=True)
				i += 1
			r = i
		return r
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`JsFuncParamsScanner.__count_params()`
	@classmethod
	def __split_param_segs(cls, toks: list[tuple[str, str, int]], open_p: int, close_p: int, seen_parens: set[int]) -> list[tuple[int, int]]:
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
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`JsFuncParamsScanner.__collect_member_meta()`
	@classmethod
	def __step_back_decorator(cls, toks: list[tuple[str, str, int]], idx: int) -> tuple[int, str]:
		j, r = (idx, (-1, ''))
		if 0 <= j and ')' == toks[j][1]:
			j = cls.__back_match_delim(toks, j, '(', ')') - 1
		if 0 <= j and 'word' == toks[j][0]:
			name = toks[j][1]
			while 2 <= j and '.' == toks[j - 1][1] and 'word' == toks[j - 2][0]:
				j -= 2
			if 1 <= j and '@' == toks[j - 1][1]:
				r = (j - 1, name)
		return r
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`JsFuncParamsScanner.extract()`
	@classmethod
	def __step_word_or_paren(cls, st: dict[str, Any], toks: list[tuple[str, str, int]], i: int) -> None:
		kind, txt, _ = toks[i]
		if 'word' == kind:
			if txt in ('class', 'interface'):
				cls.__mark_block_body(st, toks, i, txt)
			elif 'function' == txt:
				cls.__record_function(st, toks, i)
			elif txt not in cls.__SKIP_METHOD_NAMES:
				cls.__record_method(st, toks, i)
		elif 'punct' == kind and '(' == txt and i not in st['seen_parens']:
			cls.__record_arrow(st, toks, i)
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`JsFuncParamsScanner.__record_function()`
	# @used-by :meth:`JsFuncParamsScanner.__record_method()`
	@staticmethod
	def __store_entry(st: dict[str, Any], lineno: int, meta: tuple[str, int, bool, int]) -> None:
		name, cnt, exempt, after = meta
		scope = st['stack'][-1][1] if st['stack'] and st['stack'][-1][1] else ''
		if name:
			qname = f'{scope}.{name}' if scope else name
			seq = st['seen'].get(qname, 0) + 1
			st['seen'][qname] = seq
			key = qname if 1 == seq else f'{qname}#{seq}'
			st['functions'][key] = {'exempt': exempt, 'lineno': lineno, 'params': cnt}
		else:
			key = scope or '<module>'
			if not exempt:
				st['lambdas'].setdefault(key, []).append((cnt, lineno))
		if after < st['tok_len'] and '{' == st['toks'][after][1]:
			st['body_opens'][after] = ('fn', key, False)
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`JsFuncParamsScanner.__skip_ret_type()`
	# @used-by :meth:`JsFuncParamsScanner.__split_param_segs()`
	@classmethod
	def __update_depths(cls, tok: str, depths: dict[str, int], *, allow_angle: bool) -> None:
		if tok in depths and ('<' != tok or allow_angle):
			depths[tok] += 1
		elif tok in cls.__CLOSE_MAP and 0 < depths[cls.__CLOSE_MAP[tok]]:
			depths[cls.__CLOSE_MAP[tok]] -= 1
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`Df.Harness.Gate.PolyglotFuncParamsAnalyzer.PolyglotFuncParamsAnalyzer.analyze_source()`
	@classmethod
	def extract(cls, source: str, *, tokens: Sequence[tuple[str, str, int]] | None=None) -> dict[str, Any]:
		src = source or ''
		toks = list(tokens) if None is not tokens else JsLexer(src).tokenize()
		st: dict[str, Any] = {'body_opens': {}, 'functions': {}, 'lambdas': {}, 'lines': src.splitlines(), 'seen': {}, 'seen_parens': set(), 'stack': [], 'tok_len': len(toks), 'toks': toks}
		for i, (kind, txt, _) in enumerate(toks):
			if 'punct' == kind and '{' == txt:
				st['stack'].append(st['body_opens'].get(i, ('block', '', False)))
			elif 'punct' == kind and '}' == txt and st['stack']:
				st['stack'].pop()
			else:
				cls.__step_word_or_paren(st, toks, i)
		return {'functions': st['functions'], 'lambdas': st['lambdas']}