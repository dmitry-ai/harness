# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Sequence
from typing import Any
# 2026-12-27
# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
# https://github.com/dmitry-ai/harness/issues/1088
from Df.Harness.Gate.JsOverrideContextResolver import JsOverrideContextResolver
from Df.Harness.Gate.JsTypeContextTracker import JsTypeContextTracker
from Df.Harness.Xref.Js.Lexer import Lexer as JsLexer
# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
class JsFuncParamsScanner:
	__ARROW_PREV_KWS = frozenset({'async', 'await', 'case', 'default', 'else', 'export', 'in', 'new', 'of', 'return', 'throw', 'typeof', 'void', 'yield'})
	__DI_DECS = frozenset({'Autowired', 'Inject', 'Injectable'})
	__MOD_KWS = frozenset({'*', 'abstract', 'async', 'get', 'override', 'private', 'protected', 'public', 'readonly', 'set', 'static'})
	__PARAM_PROP_KWS = frozenset({'private', 'protected', 'public', 'readonly'})
	__SKIP_METHOD_NAMES = frozenset({'await', 'case', 'catch', 'class', 'const', 'default', 'delete', 'do', 'else', 'export', 'extends', 'finally', 'for', 'from', 'function', 'if', 'implements', 'import', 'in', 'instanceof', 'interface', 'let', 'new', 'of', 'return', 'super', 'switch', 'throw', 'try', 'type', 'typeof', 'var', 'void', 'while', 'with', 'yield'})
	# 2026-12-27
	# "Harden JS/TS CODE-4 wrapper arity, UMD factories, and bodyless signatures":
	# https://github.com/dmitry-ai/harness/issues/1120
	# @used-by :meth:`JsFuncParamsScanner.__mark_block_body()`
	@staticmethod
	def __ambient_brace(toks: list[tuple[str, str, int]], idx: int) -> int:
		delims = {'(': ')', '<': '>', '[': ']'}
		j, n = (idx + 1, len(toks))
		while j < n and toks[j][1] not in (';', '{'):
			j = JsLexer.match_delim(toks, j, toks[j][1], delims[toks[j][1]]) + 1 if toks[j][1] in delims else j + 1
		return j if j < n and '{' == toks[j][1] else -1
	# 2026-12-27
	# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
	# https://github.com/dmitry-ai/harness/issues/1088
	# @used-by :meth:`JsFuncParamsScanner.__record_arrow()`
	# @used-by :meth:`JsFuncParamsScanner.__record_bodyless()`
	# @used-by :meth:`JsFuncParamsScanner.__store_entry()`
	@staticmethod
	def __closest_scope(stack: list[tuple[str, str, bool, bool]]) -> str:
		return next((name for _, name, _, _ in reversed(stack) if name), '')
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`JsFuncParamsScanner.__record_arrow()`
	# @used-by :meth:`JsFuncParamsScanner.__record_function()`
	# @used-by :meth:`JsFuncParamsScanner.__record_method()`
	@classmethod
	def __count_params(cls, st: dict[str, Any], open_p: int, close_p: int) -> tuple[int, bool]:
		toks = st['toks']
		# 2026-12-27
		# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
		# https://github.com/dmitry-ai/harness/issues/1088
		segs = JsTypeContextTracker.split_param_segs(toks, open_p, close_p, st['seen_parens'])
		if segs and cls.__is_ts_this_param(toks, segs[0][0], segs[0][1]):
			segs = segs[1:]
		has_di_prop = any((cls.__is_di_or_prop_param(toks, s, e) for s, e in segs))
		return (len(segs), has_di_prop)
	# 2026-12-27
	# "Harden JS/TS CODE-4 wrapper arity, UMD factories, and bodyless signatures":
	# https://github.com/dmitry-ai/harness/issues/1120
	# @used-by :meth:`JsFuncParamsScanner.extract()`
	@staticmethod
	def __flush_overloads(st: dict[str, Any], pending: dict[str, tuple[int, int, bool]]) -> None:
		for qname, (cnt, lineno, exempt) in pending.items():
			seq = st['seen'].get(qname, 0) + 1
			st['seen'][qname] = seq
			key = qname if 1 == seq else f'{qname}#{seq}'
			st['functions'][key] = {'exempt': exempt, 'lineno': lineno, 'params': cnt}
	# 2026-12-27
	# "Harden JS/TS CODE-4 wrapper arity, UMD factories, and bodyless signatures":
	# https://github.com/dmitry-ai/harness/issues/1120
	# @used-by :meth:`JsFuncParamsScanner.__record_function()`
	@staticmethod
	def __fn_header_paren(toks: list[tuple[str, str, int]], idx: int) -> tuple[str, int]:
		j, n = (idx + 1, len(toks))
		j = j + 1 if j < n and '*' == toks[j][1] else j
		name = toks[j][1] if j < n and 'word' == toks[j][0] else ''
		j = j + 1 if name else j
		j = JsLexer.match_delim(toks, j, '<', '>') + 1 if j < n and '<' == toks[j][1] else j
		return (name, j)
	# 2026-12-27
	# "Harden JS/TS CODE-4 wrapper arity, UMD factories, and bodyless signatures":
	# https://github.com/dmitry-ai/harness/issues/1120
	# @used-by :meth:`JsFuncParamsScanner.__record_arrow()`
	# @used-by :meth:`JsFuncParamsScanner.__record_function()`
	# @used-by :meth:`JsFuncParamsScanner.__record_method()`
	@staticmethod
	def __in_ambient(st: dict[str, Any]) -> bool:
		return any(('ambient' == f[0] for f in st['stack']))
	# 2026-12-27
	# "Harden JS/TS CODE-4 wrapper arity, UMD factories, and bodyless signatures":
	# https://github.com/dmitry-ai/harness/issues/1120
	# @used-by :meth:`JsFuncParamsScanner.extract()`
	@staticmethod
	def __init_state(src: str, toks: list[tuple[str, str, int]]) -> dict[str, Any]:
		amd_names, umd_idxs = JsOverrideContextResolver.collect_umd_factories(toks)
		wrapper_idxs, wrapper_names = JsOverrideContextResolver.collect_wrapper_context(toks)
		return {'amd_names': amd_names, 'body_opens': JsOverrideContextResolver.collect_ext_braces(toks), 'functions': {}, 'lambdas': {}, 'lines': src.splitlines(), 'ovl_stack': [{}], 'p_depth': 0, 'p_stack': [], 'seen': {}, 'seen_parens': set(), 'stack': [], 'tok_len': len(toks), 'toks': toks, 'type_parens': JsTypeContextTracker.collect_type_parens(toks), 'umd_idxs': umd_idxs, 'wrapper_idxs': wrapper_idxs, 'wrapper_names': wrapper_names}
	# 2026-12-27
	# "Harden JS/TS CODE-4 wrapper arity, UMD factories, and bodyless signatures":
	# https://github.com/dmitry-ai/harness/issues/1120
	# @used-by :meth:`JsFuncParamsScanner.__mark_block_body()`
	# @used-by :meth:`JsFuncParamsScanner.__record_function()`
	# @used-by :meth:`JsFuncParamsScanner.__record_method()`
	# @used-by :meth:`JsFuncParamsScanner.__step_word_or_paren()`
	@staticmethod
	def __is_ambient_decl(toks: list[tuple[str, str, int]], idx: int) -> bool:
		j, ln = (idx - 1, toks[idx][2])
		while 0 <= j and toks[j][2] == ln and toks[j][1] in ('abstract', 'async', 'default', 'export', 'override', 'private', 'protected', 'public', 'readonly', 'static'):
			j -= 1
		return 0 <= j and toks[j][2] == ln and 'declare' == toks[j][1]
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
	# 2026-12-27
	# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
	# https://github.com/dmitry-ai/harness/issues/1088
	# @used-by :meth:`JsFuncParamsScanner.__record_arrow()`
	# @used-by :meth:`JsFuncParamsScanner.__record_function()`
	@staticmethod
	def __is_fn_exempt(st: dict[str, Any], fn_idx: int, name: str) -> bool:
		toks, lines = (st['toks'], st['lines'])
		in_ext = bool(st['stack']) and 'ext_obj' == st['stack'][-1][0]
		# 2026-12-27
		# "Harden JS/TS CODE-4 wrapper arity, UMD factories, and bodyless signatures":
		# https://github.com/dmitry-ai/harness/issues/1120
		eff_name = name or (JsOverrideContextResolver.assigned_var_name(toks, fn_idx) if 0 == st['p_depth'] else '')
		is_top_amd = (not st['stack']) and bool(eff_name) and eff_name in st['amd_names']
		return JsOverrideContextResolver.is_amd_callback(toks, fn_idx) or fn_idx in st['umd_idxs'] or is_top_amd or JsOverrideContextResolver.is_proto_override(toks, fn_idx, lines) or JsOverrideContextResolver.is_ext_obj_prop_override(toks, fn_idx, lines, in_ext)
	# 2026-12-27
	# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
	# https://github.com/dmitry-ai/harness/issues/1088
	# @used-by :meth:`JsFuncParamsScanner.__record_method()`
	@staticmethod
	def __is_method_exempt(st: dict[str, Any], idx: int, name: str, has_prop: bool) -> bool:
		top = st['stack'][-1] if st['stack'] else ('', '', False, False)
		# 2026-12-27
		# "Harden JS/TS CODE-4 wrapper arity, UMD factories, and bodyless signatures":
		# https://github.com/dmitry-ai/harness/issues/1120
		if top[0] in ('class', 'interface'):
			has_ov, has_di, is_priv = JsOverrideContextResolver.collect_member_meta(st['toks'], idx, st['lines'])
			r = (has_prop or has_di or top[2]) if 'class' == top[0] and 'constructor' == name else (has_ov and top[3] and (not is_priv))
		elif 'ext_obj' == top[0]:
			has_ov, _, is_priv = JsOverrideContextResolver.collect_member_meta(st['toks'], idx, st['lines'])
			r = has_ov and (not is_priv)
		else:
			r = False
		return r
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`JsFuncParamsScanner.__count_params()`
	@staticmethod
	def __is_ts_this_param(toks: list[tuple[str, str, int]], seg_s: int, seg_e: int) -> bool:
		return seg_s < seg_e and 'this' == toks[seg_s][1] and (seg_s + 1 == seg_e or ':' == toks[seg_s + 1][1])
	# 2026-12-27
	# "Harden JS/TS CODE-4 wrapper arity, UMD factories, and bodyless signatures":
	# https://github.com/dmitry-ai/harness/issues/1120
	# @used-by :meth:`JsFuncParamsScanner.__record_arrow()`
	# @used-by :meth:`JsFuncParamsScanner.__record_function()`
	@staticmethod
	def __is_wrapper_fn(st: dict[str, Any], fn_idx: int, name: str) -> bool:
		eff_name = name or (JsOverrideContextResolver.assigned_var_name(st['toks'], fn_idx) if 0 == st['p_depth'] else '')
		return fn_idx in st['wrapper_idxs'] or (bool(eff_name) and eff_name in st['wrapper_names'])
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`JsFuncParamsScanner.__step_word_or_paren()`
	@classmethod
	def __mark_block_body(cls, st: dict[str, Any], toks: list[tuple[str, str, int]], idx: int, kind_kw: str) -> None:
		prev = toks[idx - 1][1] if 0 < idx else ''
		if '.' != prev:
			# 2026-12-27
			# "Harden JS/TS CODE-4 wrapper arity, UMD factories, and bodyless signatures":
			# https://github.com/dmitry-ai/harness/issues/1120
			if cls.__is_ambient_decl(toks, idx):
				brace_i = cls.__ambient_brace(toks, idx)
				if -1 != brace_i and brace_i not in st['body_opens']:
					st['body_opens'][brace_i] = ('ambient', '', False, False)
			else:
				cname, brace_i, has_di, has_super = JsOverrideContextResolver.scan_class_header(toks, idx, st['lines'], kind_kw)
				if -1 != brace_i and brace_i not in st['body_opens']:
					st['body_opens'][brace_i] = (kind_kw, cname, has_di, has_super)
	# 2026-12-27
	# "Harden JS/TS CODE-4 wrapper arity, UMD factories, and bodyless signatures":
	# https://github.com/dmitry-ai/harness/issues/1120
	# @used-by :meth:`JsFuncParamsScanner.__record_bodyless()`
	# @used-by :meth:`JsFuncParamsScanner.__store_entry()`
	@staticmethod
	def __merge_overload(prev: tuple[int, int, bool], cur: tuple[int, int, bool]) -> tuple[int, int, bool]:
		return (max(prev[0], cur[0]), cur[1], prev[2] or cur[2])
	# 2026-12-27
	# "Harden JS/TS CODE-4 wrapper arity, UMD factories, and bodyless signatures":
	# https://github.com/dmitry-ai/harness/issues/1120
	# @used-by :meth:`JsFuncParamsScanner.__record_method()`
	@staticmethod
	def __method_header_paren(toks: list[tuple[str, str, int]], idx: int) -> int:
		n = len(toks)
		j = idx + 2 if idx + 1 < n and '?' == toks[idx + 1][1] else idx + 1
		return JsLexer.match_delim(toks, j, '<', '>') + 1 if j < n and '<' == toks[j][1] else j
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`JsFuncParamsScanner.__step_word_or_paren()`
	@classmethod
	def __record_arrow(cls, st: dict[str, Any], toks: list[tuple[str, str, int]], open_p: int) -> None:
		is_call = 0 < open_p and (toks[open_p - 1][1] in (')', ']') or ('word' == toks[open_p - 1][0] and toks[open_p - 1][1] not in cls.__ARROW_PREV_KWS))
		if (not is_call) and open_p not in st['seen_parens']:
			close_p = JsLexer.match_delim(toks, open_p, '(', ')')
			# 2026-12-27
			# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
			# https://github.com/dmitry-ai/harness/issues/1088
			ret_parens: set[int] = set()
			after = JsTypeContextTracker.skip_ret_type(toks, close_p + 1, ret_parens, for_arrow=True)
			is_ret = close_p + 1 == after or (not JsTypeContextTracker.is_ternary_colon(toks, open_p, close_p + 1, after))
			if is_ret and after < len(toks) and '=>' == toks[after][1] and (not JsTypeContextTracker.is_ts_type_arrow(st, toks, open_p)):
				st['seen_parens'].update(ret_parens)
				scope = cls.__closest_scope(st['stack']) or '<module>'
				if (not cls.__in_ambient(st)) and (not cls.__is_fn_exempt(st, open_p, '')):
					cnt, _ = cls.__count_params(st, open_p, close_p)
					# 2026-12-27
					# "Harden JS/TS CODE-4 wrapper arity, UMD factories, and bodyless signatures":
					# https://github.com/dmitry-ai/harness/issues/1120
					cnt = max(0, cnt - 1) if cls.__is_wrapper_fn(st, open_p, '') else cnt
					st['lambdas'].setdefault(scope, []).append((cnt, toks[open_p][2]))
				if after + 1 < len(toks) and '{' == toks[after + 1][1]:
					st['body_opens'][after + 1] = ('fn', scope, False, False)
	# 2026-12-27
	# "Harden JS/TS CODE-4 wrapper arity, UMD factories, and bodyless signatures":
	# https://github.com/dmitry-ai/harness/issues/1120
	# @used-by :meth:`JsFuncParamsScanner.__record_function()`
	# @used-by :meth:`JsFuncParamsScanner.__record_method()`
	@classmethod
	def __record_bodyless(cls, st: dict[str, Any], name: str, lineno: int, meta: tuple[int, bool]) -> None:
		if name:
			cnt, exempt = meta
			scope = cls.__closest_scope(st['stack'])
			qname = f'{scope}.{name}' if scope else name
			cur = (cnt, lineno, exempt)
			ovls = st['ovl_stack'][-1]
			prev = ovls.get(qname)
			ovls[qname] = cur if None is prev else cls.__merge_overload(prev, cur)
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`JsFuncParamsScanner.__step_word_or_paren()`
	@classmethod
	def __record_function(cls, st: dict[str, Any], toks: list[tuple[str, str, int]], idx: int) -> None:
		# 2026-12-27
		# "Harden JS/TS CODE-4 wrapper arity, UMD factories, and bodyless signatures":
		# https://github.com/dmitry-ai/harness/issues/1120
		name, j = cls.__fn_header_paren(toks, idx)
		if j < len(toks) and '(' == toks[j][1]:
			st['seen_parens'].add(j)
			close_p = JsLexer.match_delim(toks, j, '(', ')')
			after = JsTypeContextTracker.skip_ret_type(toks, close_p + 1, st['seen_parens'], for_arrow=False)
			cnt, _ = cls.__count_params(st, j, close_p)
			adj = max(0, cnt - 1) if cls.__is_wrapper_fn(st, idx, name) else cnt
			if after < len(toks) and '{' == toks[after][1]:
				cls.__store_entry(st, toks[idx][2], (name, adj, cls.__in_ambient(st) or cls.__is_fn_exempt(st, idx, name), after))
			elif not (cls.__in_ambient(st) or cls.__is_ambient_decl(toks, idx)):
				cls.__record_bodyless(st, name, toks[idx][2], (adj, cls.__is_fn_exempt(st, idx, name)))
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`JsFuncParamsScanner.__step_word_or_paren()`
	@classmethod
	def __record_method(cls, st: dict[str, Any], toks: list[tuple[str, str, int]], idx: int) -> None:
		name, j = (toks[idx][1], cls.__method_header_paren(toks, idx))
		prev = toks[idx - 1][1] if 0 < idx else ''
		in_type = bool(st['stack']) and st['stack'][-1][0] in ('class', 'interface')
		# 2026-12-27
		# "Harden JS/TS CODE-4 wrapper arity, UMD factories, and bodyless signatures":
		# https://github.com/dmitry-ai/harness/issues/1120
		ok_prev = (0 == st['p_depth'] and JsTypeContextTracker.is_class_member_start(toks, idx)) if in_type else (prev in ('{', ';', '}', ',') or prev in cls.__MOD_KWS)
		if ok_prev and j < len(toks) and '(' == toks[j][1] and j not in st['seen_parens']:
			close_p = JsLexer.match_delim(toks, j, '(', ')')
			after = JsTypeContextTracker.skip_ret_type(toks, close_p + 1, st['seen_parens'], for_arrow=False)
			st['seen_parens'].add(j)
			mname = f'#{name}' if '#' == prev else name
			if after < len(toks) and '{' == toks[after][1]:
				cnt, has_prop = cls.__count_params(st, j, close_p)
				cls.__store_entry(st, toks[idx][2], (mname, cnt, cls.__in_ambient(st) or cls.__is_method_exempt(st, idx, name, has_prop), after))
			elif in_type:
				cnt, _ = cls.__count_params(st, j, close_p)
				if not (cls.__in_ambient(st) or cls.__is_ambient_decl(toks, idx)):
					cls.__record_bodyless(st, mname, toks[idx][2], (cnt, cls.__is_method_exempt(st, idx, name, False)))
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`JsFuncParamsScanner.extract()`
	@classmethod
	def __step_word_or_paren(cls, st: dict[str, Any], toks: list[tuple[str, str, int]], i: int) -> None:
		kind, txt, _ = toks[i]
		if 'word' == kind:
			if txt in ('class', 'interface') or (txt in ('global', 'module', 'namespace') and cls.__is_ambient_decl(toks, i)):
				cls.__mark_block_body(st, toks, i, txt)
			elif 'function' == txt:
				cls.__record_function(st, toks, i)
			elif txt not in cls.__SKIP_METHOD_NAMES:
				cls.__record_method(st, toks, i)
		elif 'punct' == kind and '(' == txt:
			cls.__record_arrow(st, toks, i)
			st['p_depth'] += 1
		elif 'punct' == kind and ':' == txt and 0 == st['p_depth'] and st['stack'] and 'class' == st['stack'][-1][0] and JsTypeContextTracker.is_class_field_type_colon(toks, i):
			JsTypeContextTracker.mark_type_expr(toks, i + 1, frozenset({';', '=', '}'}), st['type_parens'])
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`JsFuncParamsScanner.__record_function()`
	# @used-by :meth:`JsFuncParamsScanner.__record_method()`
	@classmethod
	def __store_entry(cls, st: dict[str, Any], lineno: int, meta: tuple[str, int, bool, int]) -> None:
		name, cnt, exempt, after = meta
		# 2026-12-27
		# "Decompose JsFuncParamsScanner for Magento JS and TypeScript CODE-4 taxonomy":
		# https://github.com/dmitry-ai/harness/issues/1088
		scope = cls.__closest_scope(st['stack'])
		if name:
			qname = f'{scope}.{name}' if scope else name
			# 2026-12-27
			# "Harden JS/TS CODE-4 wrapper arity, UMD factories, and bodyless signatures":
			# https://github.com/dmitry-ai/harness/issues/1120
			ov = st['ovl_stack'][-1].pop(qname, None)
			if None is not ov:
				cnt, lineno, exempt = cls.__merge_overload(ov, (cnt, lineno, exempt))
			seq = st['seen'].get(qname, 0) + 1
			st['seen'][qname] = seq
			key = qname if 1 == seq else f'{qname}#{seq}'
			st['functions'][key] = {'exempt': exempt, 'lineno': lineno, 'params': cnt}
		else:
			key = scope or '<module>'
			if not exempt:
				st['lambdas'].setdefault(key, []).append((cnt, lineno))
		if after < st['tok_len'] and '{' == st['toks'][after][1]:
			st['body_opens'][after] = ('fn', key, False, False)
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`Df.Harness.Gate.PolyglotFuncParamsAnalyzer.PolyglotFuncParamsAnalyzer.analyze_source()`
	@classmethod
	def extract(cls, source: str, *, tokens: Sequence[tuple[str, str, int]] | None=None) -> dict[str, Any]:
		src = source or ''
		toks = list(tokens) if None is not tokens else JsLexer(src).tokenize()
		# 2026-12-27
		# "Harden JS/TS CODE-4 wrapper arity, UMD factories, and bodyless signatures":
		# https://github.com/dmitry-ai/harness/issues/1120
		st = cls.__init_state(src, toks)
		for i, (kind, txt, _) in enumerate(toks):
			if 'punct' == kind and '{' == txt:
				st['p_stack'].append(st['p_depth'])
				st['p_depth'] = 0
				st['stack'].append(st['body_opens'].get(i, ('block', '', False, False)))
				st['ovl_stack'].append({})
			elif 'punct' == kind and '}' == txt and st['stack']:
				st['stack'].pop()
				st['p_depth'] = st['p_stack'].pop()
				cls.__flush_overloads(st, st['ovl_stack'].pop())
			elif 'punct' == kind and ')' == txt:
				st['p_depth'] = max(0, st['p_depth'] - 1)
			else:
				cls.__step_word_or_paren(st, toks, i)
		cls.__flush_overloads(st, st['ovl_stack'][0])
		return {'functions': st['functions'], 'lambdas': st['lambdas']}