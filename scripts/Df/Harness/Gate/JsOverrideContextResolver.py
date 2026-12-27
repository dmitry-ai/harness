# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Gate.JsTypeContextTracker import JsTypeContextTracker
from Df.Harness.Xref.Js.Lexer import Lexer as JsLexer
import re
# 2026-12-27
# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
# https://github.com/dmitry-ai/harness/issues/1088
class JsOverrideContextResolver:
	__AMD_CALLEES = frozenset({'define', 'require', 'requirejs'})
	__CLS_MOD_KWS = frozenset({'*', 'abstract', 'async', 'declare', 'default', 'export', 'get', 'override', 'private', 'protected', 'public', 'readonly', 'set', 'static'})
	__DI_DECS = frozenset({'Autowired', 'Inject', 'Injectable'})
	__MOD_KWS = frozenset({'*', 'abstract', 'async', 'get', 'override', 'private', 'protected', 'public', 'readonly', 'set', 'static'})
	__OVERRIDE_DOC_RE = re.compile(r'(?:@override\b|\{?@inheritdoc\b)', re.I)
	# 2026-12-27
	# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
	# https://github.com/dmitry-ai/harness/issues/1088
	# @used-by :meth:`JsOverrideContextResolver.collect_umd_factories()`
	@staticmethod
	def __collect_amd_factory_names(toks: list[tuple[str, str, int]]) -> set[str]:
		names, n = (set(), len(toks))
		for i, (kind, txt, _) in enumerate(toks):
			if 'word' == kind and 'define' == txt and (0 == i or '.' != toks[i - 1][1]) and i + 1 < n and '(' == toks[i + 1][1]:
				args = JsOverrideContextResolver.__top_call_arg_spans(toks, i + 1)
				for idx, (s, e) in enumerate(args):
					if 0 < idx and '[' == toks[args[idx - 1][0]][1] and s + 1 == e and 'word' == toks[s][0] and toks[s][1] not in ('async', 'function'):
						names.add(toks[s][1])
		return names
	# 2026-12-27
	# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
	# https://github.com/dmitry-ai/harness/issues/1088
	# @used-by :meth:`JsOverrideContextResolver.is_wrapper_mixin_cb()`
	@staticmethod
	def __find_enclosing_paren(toks: list[tuple[str, str, int]], start: int) -> int:
		depth, i, r = (0, start, -1)
		while 0 <= i:
			t = toks[i][1]
			if t in (')', ']', '}'):
				depth += 1
			elif t in ('(', '[', '{'):
				if 0 == depth:
					r = i if '(' == t else -1
					break
				depth -= 1
			i -= 1
		return r
	# 2026-12-27
	# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
	# https://github.com/dmitry-ai/harness/issues/1088
	# @used-by :meth:`JsOverrideContextResolver.collect_member_meta()`
	# @used-by :meth:`JsOverrideContextResolver.is_ext_obj_prop_override()`
	# @used-by :meth:`JsOverrideContextResolver.is_proto_override()`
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
	# 2026-12-27
	# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
	# https://github.com/dmitry-ai/harness/issues/1088
	# @used-by :meth:`JsOverrideContextResolver.__iife_factory_arg_idx()`
	@staticmethod
	def __iife_call_arg(toks: list[tuple[str, str, int]], b_end: int, match_pos: int) -> int:
		n, r = (len(toks), -1)
		call_p = b_end + 1 if b_end + 1 < n and '(' == toks[b_end + 1][1] else (b_end + 2 if b_end + 2 < n and ')' == toks[b_end + 1][1] and '(' == toks[b_end + 2][1] else -1)
		if -1 != call_p:
			c_args = JsOverrideContextResolver.__top_call_arg_spans(toks, call_p)
			if match_pos < len(c_args):
				s = c_args[match_pos][0]
				s = s + 1 if s + 1 < c_args[match_pos][1] and 'async' == toks[s][1] else s
				if toks[s][1] in ('(', 'function'):
					r = s
		return r
	# 2026-12-27
	# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
	# https://github.com/dmitry-ai/harness/issues/1088
	# @used-by :meth:`JsOverrideContextResolver.collect_umd_factories()`
	@classmethod
	def __iife_factory_arg_idx(cls, toks: list[tuple[str, str, int]], fn_i: int, amd_names: set[str]) -> tuple[int, str]:
		n, r = (len(toks), (-1, ''))
		if fn_i + 1 < n and '(' == toks[fn_i + 1][1]:
			p_close = JsLexer.match_delim(toks, fn_i + 1, '(', ')')
			params = [toks[s][1] for s, _ in cls.__top_call_arg_spans(toks, fn_i + 1) if 'word' == toks[s][0]]
			match_pos = next((k for k, nm in enumerate(params) if nm in amd_names), -1)
			if -1 != match_pos and p_close + 1 < n and '{' == toks[p_close + 1][1]:
				b_end = JsLexer.match_delim(toks, p_close + 1, '{', '}')
				if any(('word' == toks[k][0] and 'define' == toks[k][1] for k in range(p_close + 2, b_end))):
					r = (cls.__iife_call_arg(toks, b_end, match_pos), params[match_pos])
		return r
	# 2026-12-27
	# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
	# https://github.com/dmitry-ai/harness/issues/1088
	# @used-by :meth:`JsOverrideContextResolver.collect_ext_braces()`
	@classmethod
	def __mark_call_obj_args(cls, toks: list[tuple[str, str, int]], open_p: int, start_arg: int, out: dict[int, tuple[str, str, bool, bool]]) -> None:
		for idx, (s, _) in enumerate(cls.__top_call_arg_spans(toks, open_p)):
			if idx >= start_arg and '{' == toks[s][1]:
				out[s] = ('ext_obj', '', False, True)
	# 2026-12-27
	# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
	# https://github.com/dmitry-ai/harness/issues/1088
	# @used-by :meth:`JsOverrideContextResolver.__collect_amd_factory_names()`
	# @used-by :meth:`JsOverrideContextResolver.__iife_call_arg()`
	# @used-by :meth:`JsOverrideContextResolver.__iife_factory_arg_idx()`
	# @used-by :meth:`JsOverrideContextResolver.__mark_call_obj_args()`
	# @used-by :meth:`JsOverrideContextResolver.collect_ext_braces()`
	@staticmethod
	def __top_call_arg_spans(toks: list[tuple[str, str, int]], open_p: int) -> list[tuple[int, int]]:
		close_p = JsLexer.match_delim(toks, open_p, '(', ')')
		spans, seg_s, depth = ([], open_p + 1, 0)
		for k in range(open_p + 1, close_p + 1):
			t = toks[k][1] if k < close_p else ','
			if ',' == t and 0 == depth:
				if seg_s < k:
					spans.append((seg_s, k))
				seg_s = k + 1
			elif t in ('(', '[', '{'):
				depth += 1
			elif t in (')', ']', '}') and 0 < depth:
				depth -= 1
		return spans
	# 2026-12-27
	# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
	# https://github.com/dmitry-ai/harness/issues/1088
	# @used-by :meth:`Df.Harness.Gate.JsFuncParamsScanner.JsFuncParamsScanner.extract()`
	@classmethod
	def collect_ext_braces(cls, toks: list[tuple[str, str, int]]) -> dict[int, tuple[str, str, bool, bool]]:
		out, n = ({}, len(toks))
		for i, (kind, txt, _) in enumerate(toks):
			if 'word' == kind and 0 < i and '.' == toks[i - 1][1] and i + 1 < n and '(' == toks[i + 1][1]:
				if txt in ('extend', 'widget'):
					cls.__mark_call_obj_args(toks, i + 1, 0, out)
				elif 'assign' == txt and 2 <= i and 'Object' == toks[i - 2][1]:
					args = cls.__top_call_arg_spans(toks, i + 1)
					if args and 2 <= args[0][1] - args[0][0] and 'prototype' == toks[args[0][1] - 1][1] and '.' == toks[args[0][1] - 2][1]:
						cls.__mark_call_obj_args(toks, i + 1, 1, out)
		return out
	# 2026-12-27
	# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
	# https://github.com/dmitry-ai/harness/issues/1088
	# @used-by :meth:`Df.Harness.Gate.JsFuncParamsScanner.JsFuncParamsScanner.__is_method_exempt()`
	# @used-by :meth:`JsOverrideContextResolver.scan_class_header()`
	@classmethod
	def collect_member_meta(cls, toks: list[tuple[str, str, int]], idx: int, lines: list[str], *, for_class: bool=False) -> tuple[bool, bool, bool]:
		mods = cls.__CLS_MOD_KWS if for_class else cls.__MOD_KWS
		is_priv = (not for_class) and 0 < idx and '#' == toks[idx - 1][1]
		has_ov, has_di, j, anchor_ln = (False, False, idx - 2 if is_priv else idx - 1, toks[idx][2])
		while 0 <= j:
			t = toks[j][1]
			if t in mods and toks[j][2] == anchor_ln and (0 == j or '.' != toks[j - 1][1]):
				has_ov, is_priv = (has_ov or 'override' == t, is_priv or 'private' == t)
				j -= 1
			else:
				dec_end, dec_name = cls.step_back_decorator(toks, j)
				if -1 != dec_end:
					has_di = has_di or dec_name in cls.__DI_DECS
					anchor_ln, j = (toks[dec_end][2], dec_end - 1)
				else:
					break
		return (has_ov or cls.__has_jsdoc_override(lines, anchor_ln), has_di, is_priv)
	# 2026-12-27
	# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
	# https://github.com/dmitry-ai/harness/issues/1088
	# @used-by :meth:`Df.Harness.Gate.JsFuncParamsScanner.JsFuncParamsScanner.extract()`
	@classmethod
	def collect_umd_factories(cls, toks: list[tuple[str, str, int]]) -> tuple[frozenset[str], frozenset[int]]:
		amd_names = cls.__collect_amd_factory_names(toks)
		umd_idxs, iife_bound = (set(), set())
		if amd_names:
			for i, (kind, txt, _) in enumerate(toks):
				if 'word' == kind and 'function' == txt:
					f_idx, bound_nm = cls.__iife_factory_arg_idx(toks, i, amd_names)
					if bound_nm:
						iife_bound.add(bound_nm)
					if -1 != f_idx:
						umd_idxs.add(f_idx)
		return (frozenset(amd_names - iife_bound), frozenset(umd_idxs))
	# 2026-12-27
	# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
	# https://github.com/dmitry-ai/harness/issues/1088
	# @used-by :meth:`Df.Harness.Gate.JsFuncParamsScanner.JsFuncParamsScanner.extract()`
	@staticmethod
	def has_wrapper_import(toks: list[tuple[str, str, int]]) -> bool:
		return any(('str' == k and 'mage/utils/wrapper' in t for k, t, _ in toks))
	# 2026-12-27
	# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
	# https://github.com/dmitry-ai/harness/issues/1088
	# @used-by :meth:`Df.Harness.Gate.JsFuncParamsScanner.JsFuncParamsScanner.__is_fn_exempt()`
	@classmethod
	def is_amd_callback(cls, toks: list[tuple[str, str, int]], start_idx: int) -> bool:
		k = start_idx - 1 if 0 < start_idx and 'async' == toks[start_idx - 1][1] else start_idx
		r = False
		if 2 <= k and ',' == toks[k - 1][1] and ']' == toks[k - 2][1]:
			sq = JsTypeContextTracker.back_match_delim(toks, k - 2, '[', ']')
			if 2 <= sq and '(' == toks[sq - 1][1] and toks[sq - 2][1] in cls.__AMD_CALLEES and (3 > sq or '.' != toks[sq - 3][1]):
				r = True
			elif 4 <= sq and ',' == toks[sq - 1][1] and 'str' == toks[sq - 2][0] and '(' == toks[sq - 3][1] and 'define' == toks[sq - 4][1] and (5 > sq or '.' != toks[sq - 5][1]):
				r = True
		return r
	# 2026-12-27
	# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
	# https://github.com/dmitry-ai/harness/issues/1088
	# @used-by :meth:`Df.Harness.Gate.JsFuncParamsScanner.JsFuncParamsScanner.__is_fn_exempt()`
	@classmethod
	def is_ext_obj_prop_override(cls, toks: list[tuple[str, str, int]], fn_idx: int, lines: list[str], in_ext_obj: bool) -> bool:
		r = False
		if in_ext_obj:
			k = fn_idx - 1 if 0 < fn_idx and 'async' == toks[fn_idx - 1][1] else fn_idx
			if 2 <= k and ':' == toks[k - 1][1] and toks[k - 2][0] in ('str', 'word'):
				r = cls.__has_jsdoc_override(lines, toks[k - 2][2])
		return r
	# 2026-12-27
	# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
	# https://github.com/dmitry-ai/harness/issues/1088
	# @used-by :meth:`Df.Harness.Gate.JsFuncParamsScanner.JsFuncParamsScanner.__is_fn_exempt()`
	@classmethod
	def is_proto_override(cls, toks: list[tuple[str, str, int]], fn_idx: int, lines: list[str]) -> bool:
		k = fn_idx - 1 if 0 < fn_idx and 'async' == toks[fn_idx - 1][1] else fn_idx
		r = False
		if 1 <= k and '=' == toks[k - 1][1]:
			j, has_proto = (k - 2, False)
			while 0 <= j and (toks[j][0] in ('str', 'word') or toks[j][1] in ('.', '[', ']')) and (j == k - 2 or toks[j][2] == toks[j + 1][2]):
				if 'prototype' == toks[j][1] and 0 < j and '.' == toks[j - 1][1] and j + 1 < k - 1 and toks[j + 1][1] in ('.', '['):
					has_proto = True
				j -= 1
			if has_proto and j + 1 < k:
				r = cls.__has_jsdoc_override(lines, toks[j + 1][2])
		return r
	# 2026-12-27
	# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
	# https://github.com/dmitry-ai/harness/issues/1088
	# @used-by :meth:`Df.Harness.Gate.JsFuncParamsScanner.JsFuncParamsScanner.__is_fn_exempt()`
	@classmethod
	def is_wrapper_mixin_cb(cls, toks: list[tuple[str, str, int]], fn_idx: int, has_wrapper_imp: bool) -> bool:
		k = fn_idx - 1 if 0 < fn_idx and 'async' == toks[fn_idx - 1][1] else fn_idx
		r = False
		if 1 <= k and ',' == toks[k - 1][1]:
			op = cls.__find_enclosing_paren(toks, k - 2)
			if 1 <= op and toks[op - 1][1] in ('wrap', 'wrapSuper'):
				is_named_wrapper = 3 <= op and '.' == toks[op - 2][1] and 'wrapper' == toks[op - 3][1]
				r = is_named_wrapper or has_wrapper_imp
		return r
	# 2026-12-27
	# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
	# https://github.com/dmitry-ai/harness/issues/1088
	# @used-by :meth:`Df.Harness.Gate.JsFuncParamsScanner.JsFuncParamsScanner.__mark_block_body()`
	@classmethod
	def scan_class_header(cls, toks: list[tuple[str, str, int]], idx: int, lines: list[str], kind_kw: str) -> tuple[str, int, bool, bool]:
		j, n = (idx + 1, len(toks))
		cname = toks[j][1] if j < n and 'word' == toks[j][0] and toks[j][1] not in ('extends', 'implements') else '<anon>'
		_, has_di, _ = cls.collect_member_meta(toks, idx, lines, for_class=True) if 'class' == kind_kw else (False, False, False)
		has_super = False
		delims = {'(': ')', '<': '>', '[': ']'}
		while j < n and '{' != toks[j][1] and ';' != toks[j][1]:
			if toks[j][1] in delims:
				j = JsLexer.match_delim(toks, j, toks[j][1], delims[toks[j][1]]) + 1
			else:
				has_super = has_super or ('word' == toks[j][0] and toks[j][1] in ('extends', 'implements'))
				j += 1
		brace_i = j if j < n and '{' == toks[j][1] else -1
		return (cname, brace_i, has_di, has_super)
	# 2026-12-27
	# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
	# https://github.com/dmitry-ai/harness/issues/1088
	# @used-by :meth:`JsOverrideContextResolver.collect_member_meta()`
	@staticmethod
	def step_back_decorator(toks: list[tuple[str, str, int]], idx: int) -> tuple[int, str]:
		j, r = (idx, (-1, ''))
		if 0 <= j and ')' == toks[j][1]:
			j = JsTypeContextTracker.back_match_delim(toks, j, '(', ')') - 1
		if 0 <= j and 'word' == toks[j][0]:
			name = toks[j][1]
			while 2 <= j and '.' == toks[j - 1][1] and 'word' == toks[j - 2][0]:
				j -= 2
			if 1 <= j and '@' == toks[j - 1][1]:
				r = (j - 1, name)
		return r