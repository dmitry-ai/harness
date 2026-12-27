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
	# "Harden JS/TS CODE-4 wrapper arity, UMD factories, and bodyless signatures":
	# https://github.com/dmitry-ai/harness/issues/1120
	# @used-by :meth:`JsOverrideContextResolver.__record_amd_wrapper_alias()`
	@classmethod
	def __cb_param_at(cls, toks: list[tuple[str, str, int]], start: int, pos: int) -> str:
		j, n, r = (start, len(toks), '')
		if j < n and 'async' == toks[j][1]:
			j += 1
		if 0 == pos and j + 1 < n and 'word' == toks[j][0] and '=>' == toks[j + 1][1]:
			r = toks[j][1]
		else:
			if j < n and 'function' == toks[j][1]:
				j += 1
				while j < n and ('*' == toks[j][1] or 'word' == toks[j][0]):
					j += 1
			if j < n and '(' == toks[j][1]:
				p_spans = cls.__top_call_arg_spans(toks, j)
				if pos < len(p_spans) and 'word' == toks[p_spans[pos][0]][0]:
					r = toks[p_spans[pos][0]][1]
		return r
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
	# "Harden JS/TS CODE-4 wrapper arity, UMD factories, and bodyless signatures":
	# https://github.com/dmitry-ai/harness/issues/1120
	# @used-by :meth:`JsOverrideContextResolver.collect_wrapper_context()`
	@classmethod
	def __collect_amd_wrapper_aliases(cls, toks: list[tuple[str, str, int]], out: set[str]) -> None:
		n = len(toks)
		for i, (kind, txt, _) in enumerate(toks):
			if 'word' == kind and txt in cls.__AMD_CALLEES and (0 == i or '.' != toks[i - 1][1]) and i + 1 < n and '(' == toks[i + 1][1]:
				cls.__record_amd_wrapper_alias(toks, i + 1, out)
	# 2026-12-27
	# "Harden JS/TS CODE-4 wrapper arity, UMD factories, and bodyless signatures":
	# https://github.com/dmitry-ai/harness/issues/1120
	# @used-by :meth:`JsOverrideContextResolver.collect_wrapper_context()`
	@classmethod
	def __collect_req_imp_wrapper_aliases(cls, toks: list[tuple[str, str, int]], out: set[str]) -> None:
		n = len(toks)
		for i, (kind, txt, _) in enumerate(toks):
			if 'word' == kind and 'require' == txt and (0 == i or '.' != toks[i - 1][1]) and i + 3 < n and '(' == toks[i + 1][1] and 'str' == toks[i + 2][0] and 'mage/utils/wrapper' in toks[i + 2][1] and ')' == toks[i + 3][1]:
				nm = cls.assigned_var_name(toks, i)
				if nm:
					out.add(nm)
			elif 'word' == kind and 'import' == txt:
				nm = cls.__import_wrapper_alias(toks, i)
				if nm:
					out.add(nm)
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
	# "Harden JS/TS CODE-4 wrapper arity, UMD factories, and bodyless signatures":
	# https://github.com/dmitry-ai/harness/issues/1120
	# @used-by :meth:`JsOverrideContextResolver.__iife_factory_arg_idx()`
	@staticmethod
	def __iife_body_brace(toks: list[tuple[str, str, int]], idx: int) -> tuple[int, int]:
		n, is_fn, r = (len(toks), 'function' == toks[idx][1], (-1, -1))
		op = (idx + 2 if idx + 2 < n and 'word' == toks[idx + 1][0] else idx + 1) if is_fn else idx
		if op < n and '(' == toks[op][1]:
			cl = JsLexer.match_delim(toks, op, '(', ')')
			if is_fn and cl + 1 < n and '{' == toks[cl + 1][1]:
				r = (op, cl + 1)
			elif (not is_fn) and cl + 2 < n and '=>' == toks[cl + 1][1] and '{' == toks[cl + 2][1]:
				r = (op, cl + 2)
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
		r = (-1, '')
		# 2026-12-27
		# "Harden JS/TS CODE-4 wrapper arity, UMD factories, and bodyless signatures":
		# https://github.com/dmitry-ai/harness/issues/1120
		op, br = cls.__iife_body_brace(toks, fn_i)
		if -1 != br:
			params = [toks[s][1] for s, _ in cls.__top_call_arg_spans(toks, op) if 'word' == toks[s][0]]
			match_pos = next((k for k, nm in enumerate(params) if nm in amd_names), -1)
			if -1 != match_pos:
				b_end = JsLexer.match_delim(toks, br, '{', '}')
				if any(('word' == toks[k][0] and 'define' == toks[k][1] for k in range(br + 1, b_end))):
					r = (cls.__iife_call_arg(toks, b_end, match_pos), params[match_pos])
		return r
	# 2026-12-27
	# "Harden JS/TS CODE-4 wrapper arity, UMD factories, and bodyless signatures":
	# https://github.com/dmitry-ai/harness/issues/1120
	# @used-by :meth:`JsOverrideContextResolver.__collect_req_imp_wrapper_aliases()`
	@staticmethod
	def __import_wrapper_alias(toks: list[tuple[str, str, int]], idx: int) -> str:
		n, alias, j = (len(toks), '', idx)
		if idx + 3 < n and '*' == toks[idx + 1][1] and 'as' == toks[idx + 2][1] and 'word' == toks[idx + 3][0]:
			alias, j = (toks[idx + 3][1], idx + 4)
		elif idx + 1 < n and 'word' == toks[idx + 1][0]:
			alias, j = (toks[idx + 1][1], idx + 2)
		return alias if alias and j + 1 < n and 'from' == toks[j][1] and 'str' == toks[j + 1][0] and 'mage/utils/wrapper' in toks[j + 1][1] else ''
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
	# "Harden JS/TS CODE-4 wrapper arity, UMD factories, and bodyless signatures":
	# https://github.com/dmitry-ai/harness/issues/1120
	# @used-by :meth:`JsOverrideContextResolver.__collect_amd_wrapper_aliases()`
	@classmethod
	def __record_amd_wrapper_alias(cls, toks: list[tuple[str, str, int]], open_p: int, out: set[str]) -> None:
		args = cls.__top_call_arg_spans(toks, open_p)
		for idx, (s, _) in enumerate(args):
			if '[' == toks[s][1] and idx + 1 < len(args):
				dep_pos = cls.__wrapper_dep_index(toks, s)
				if -1 != dep_pos:
					alias = cls.__cb_param_at(toks, args[idx + 1][0], dep_pos)
					if alias:
						out.add(alias)
	# 2026-12-27
	# "Harden JS/TS CODE-4 wrapper arity, UMD factories, and bodyless signatures":
	# https://github.com/dmitry-ai/harness/issues/1120
	# @used-by :meth:`JsOverrideContextResolver.collect_wrapper_context()`
	@staticmethod
	def __record_wrapper_target(toks: list[tuple[str, str, int]], span: tuple[int, int], cb_idxs: set[int], fn_names: set[str]) -> None:
		s, e = span
		if s + 1 < e and 'async' == toks[s][1]:
			s += 1
		if toks[s][1] in ('(', 'function'):
			cb_idxs.add(s)
		elif s + 1 == e and 'word' == toks[s][0]:
			fn_names.add(toks[s][1])
	# 2026-12-27
	# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
	# https://github.com/dmitry-ai/harness/issues/1088
	# @used-by :meth:`JsOverrideContextResolver.__cb_param_at()`
	# @used-by :meth:`JsOverrideContextResolver.__collect_amd_factory_names()`
	# @used-by :meth:`JsOverrideContextResolver.__iife_call_arg()`
	# @used-by :meth:`JsOverrideContextResolver.__iife_factory_arg_idx()`
	# @used-by :meth:`JsOverrideContextResolver.__mark_call_obj_args()`
	# @used-by :meth:`JsOverrideContextResolver.__record_amd_wrapper_alias()`
	# @used-by :meth:`JsOverrideContextResolver.collect_ext_braces()`
	# @used-by :meth:`JsOverrideContextResolver.collect_wrapper_context()`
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
	# "Harden JS/TS CODE-4 wrapper arity, UMD factories, and bodyless signatures":
	# https://github.com/dmitry-ai/harness/issues/1120
	# @used-by :meth:`JsOverrideContextResolver.assigned_var_name()`
	@staticmethod
	def __typed_lhs_var(toks: list[tuple[str, str, int]], eq_i: int) -> str | None:
		close_ops = {')': '(', '>': '<', ']': '[', '}': '{'}
		j, r = (eq_i - 1, None)
		while 0 <= j and None is r:
			t = toks[j][1]
			if t in ('(', ',', ';', '=', 'const', 'let', 'var', '{'):
				break
			if t in close_ops:
				j = JsTypeContextTracker.back_match_delim(toks, j, close_ops[t], t) - 1
			elif ':' == t:
				v = j - 2 if 1 <= j and '!' == toks[j - 1][1] else j - 1
				r = toks[v][1] if 1 <= v and 'word' == toks[v][0] and toks[v - 1][1] in ('const', 'let', 'var') else ''
			else:
				j -= 1
		return r
	# 2026-12-27
	# "Harden JS/TS CODE-4 wrapper arity, UMD factories, and bodyless signatures":
	# https://github.com/dmitry-ai/harness/issues/1120
	# @used-by :meth:`JsOverrideContextResolver.__record_amd_wrapper_alias()`
	@staticmethod
	def __wrapper_dep_index(toks: list[tuple[str, str, int]], open_sq: int) -> int:
		close_sq = JsLexer.match_delim(toks, open_sq, '[', ']')
		pos, r = (0, -1)
		for k in range(open_sq + 1, close_sq):
			kind, txt, _ = toks[k]
			if ',' == txt:
				pos += 1
			elif 'str' == kind and 'mage/utils/wrapper' in txt:
				r = pos
				break
		return r
	# 2026-12-27
	# "Harden JS/TS CODE-4 wrapper arity, UMD factories, and bodyless signatures":
	# https://github.com/dmitry-ai/harness/issues/1120
	# @used-by :meth:`Df.Harness.Gate.JsFuncParamsScanner.JsFuncParamsScanner.__is_fn_exempt()`
	# @used-by :meth:`Df.Harness.Gate.JsFuncParamsScanner.JsFuncParamsScanner.__is_wrapper_fn()`
	# @used-by :meth:`JsOverrideContextResolver.__collect_req_imp_wrapper_aliases()`
	@classmethod
	def assigned_var_name(cls, toks: list[tuple[str, str, int]], start_idx: int) -> str:
		k = start_idx - 1 if 0 < start_idx and 'async' == toks[start_idx - 1][1] else start_idx
		if 2 <= k and '=' == toks[k - 1][1]:
			typed = cls.__typed_lhs_var(toks, k - 1)
			r = typed if None is not typed else (toks[k - 2][1] if 'word' == toks[k - 2][0] and (3 > k or '.' != toks[k - 3][1]) else '')
		else:
			r = ''
		return r
	# 2026-12-27
	# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
	# https://github.com/dmitry-ai/harness/issues/1088
	# @used-by :meth:`Df.Harness.Gate.JsFuncParamsScanner.JsFuncParamsScanner.__init_state()`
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
	# @used-by :meth:`Df.Harness.Gate.JsFuncParamsScanner.JsFuncParamsScanner.__init_state()`
	@classmethod
	def collect_umd_factories(cls, toks: list[tuple[str, str, int]]) -> tuple[frozenset[str], frozenset[int]]:
		amd_names = cls.__collect_amd_factory_names(toks)
		umd_idxs, iife_bound = (set(), set())
		if amd_names:
			for i, (kind, txt, _) in enumerate(toks):
				# 2026-12-27
				# "Harden JS/TS CODE-4 wrapper arity, UMD factories, and bodyless signatures":
				# https://github.com/dmitry-ai/harness/issues/1120
				if ('word' == kind and 'function' == txt) or ('punct' == kind and '(' == txt):
					f_idx, bound_nm = cls.__iife_factory_arg_idx(toks, i, amd_names)
					if bound_nm:
						iife_bound.add(bound_nm)
					if -1 != f_idx:
						umd_idxs.add(f_idx)
		return (frozenset(amd_names - iife_bound), frozenset(umd_idxs))
	# 2026-12-27
	# "Harden JS/TS CODE-4 wrapper arity, UMD factories, and bodyless signatures":
	# https://github.com/dmitry-ai/harness/issues/1120
	# @used-by :meth:`Df.Harness.Gate.JsFuncParamsScanner.JsFuncParamsScanner.__init_state()`
	@classmethod
	def collect_wrapper_context(cls, toks: list[tuple[str, str, int]]) -> tuple[frozenset[int], frozenset[str]]:
		aliases: set[str] = set()
		cls.__collect_amd_wrapper_aliases(toks, aliases)
		cls.__collect_req_imp_wrapper_aliases(toks, aliases)
		cb_idxs, fn_names, n = (set(), set(), len(toks))
		if aliases:
			for i, (kind, txt, _) in enumerate(toks):
				if 'word' == kind and txt in ('wrap', 'wrapSuper') and 2 <= i and '.' == toks[i - 1][1] and toks[i - 2][1] in aliases and (3 > i or '.' != toks[i - 3][1]) and i + 1 < n and '(' == toks[i + 1][1]:
					args = cls.__top_call_arg_spans(toks, i + 1)
					if 2 <= len(args):
						cls.__record_wrapper_target(toks, args[1], cb_idxs, fn_names)
		return (frozenset(cb_idxs), frozenset(fn_names))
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