# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Sequence
from typing import Any
from Df.Harness.Gate.JsTypeContextTracker import JsTypeContextTracker
from Df.Harness.Gate.PhpHeaderContextScanner import PhpHeaderContextScanner
from Df.Harness.Xref.Js.Lexer import Lexer as JsLexer
import re
# 2026-12-29
# "Enforce polyglot non-static-before-static class member ordering via AspectCatalog gate":
# https://github.com/dmitry-ai/harness/issues/1240
class PhpJsMemberOrderScanner:
	__JS_MODS = frozenset({'*', 'abstract', 'accessor', 'async', 'declare', 'get', 'override', 'private', 'protected', 'public', 'readonly', 'set', 'static'})
	__JS_SKIP = frozenset({'case', 'catch', 'class', 'const', 'default', 'do', 'else', 'export', 'extends', 'finally', 'for', 'function', 'if', 'implements', 'import', 'let', 'new', 'return', 'static', 'switch', 'throw', 'try', 'var', 'while', 'with'})
	__PHP_CLASS_KWS = frozenset({'class', 'enum', 'interface', 'trait'})
	__PHP_MODS = frozenset({'abstract', 'final', 'private', 'protected', 'public', 'readonly', 'static', 'var'})
	__PHP_TYPE_PUNCT = frozenset({'&', '?', '\\', '|'})
	__PHP_WORD_RE = re.compile(r'[A-Za-z_\x80-\xff][A-Za-z0-9_\x80-\xff]*')
	# 2026-12-29
	# "Enforce polyglot non-static-before-static class member ordering via AspectCatalog gate":
	# https://github.com/dmitry-ai/harness/issues/1240
	# @used-by :meth:`PhpJsMemberOrderScanner.extract_js()`
	# @used-by :meth:`PhpJsMemberOrderScanner.extract_php()`
	@staticmethod
	def __advance_delim(st: dict[str, Any], kind: str, txt: str, i: int) -> bool:
		r = True
		if 'punct' == kind and '{' == txt:
			st['p_stack'].append(st['p_depth'])
			st['p_depth'] = 0
			st['stack'].append(st['body_opens'].get(i, ('block', '')))
		elif 'punct' == kind and '}' == txt and st['stack']:
			st['stack'].pop()
			st['p_depth'] = st['p_stack'].pop()
		elif 'punct' == kind and '(' == txt:
			st['p_depth'] += 1
		elif 'punct' == kind and ')' == txt:
			st['p_depth'] = max(0, st['p_depth'] - 1)
		else:
			r = False
		return r
	# 2026-12-29
	# "Enforce polyglot non-static-before-static class member ordering via AspectCatalog gate":
	# https://github.com/dmitry-ai/harness/issues/1240
	# @used-by :meth:`PhpJsMemberOrderScanner.__js_step_class_member()`
	@classmethod
	def __js_collect_mods(cls, toks: list[tuple[str, str, int]], idx: int) -> tuple[bool, bool, bool]:
		j = idx - 2 if 0 < idx and toks[idx - 1][1] in ('#', '*') else idx - 1
		is_static, is_ambient, is_abstract = (False, False, False)
		while 0 <= j:
			t = toks[j][1]
			if t in cls.__JS_MODS and (0 == j or '.' != toks[j - 1][1]):
				is_static = is_static or 'static' == t
				is_ambient = is_ambient or 'declare' == t
				is_abstract = is_abstract or 'abstract' == t
				j -= 1
			else:
				nxt = cls.__js_step_back_dec(toks, j)
				if -2 == nxt:
					break
				j = nxt
		return (is_static, is_ambient, is_abstract)
	# 2026-12-29
	# "Enforce polyglot non-static-before-static class member ordering via AspectCatalog gate":
	# https://github.com/dmitry-ai/harness/issues/1240
	# @used-by :meth:`PhpJsMemberOrderScanner.extract_js()`
	@staticmethod
	def __js_find_class_brace(toks: list[tuple[str, str, int]], idx: int) -> tuple[str, int]:
		n, j = (len(toks), idx + 1)
		cname = toks[j][1] if j < n and 'word' == toks[j][0] and toks[j][1] not in ('extends', 'implements') else '<anon>'
		while j < n and '{' != toks[j][1]:
			t = toks[j][1]
			j = JsLexer.match_delim(toks, j, t, ')' if '(' == t else '>') + 1 if t in ('(', '<') else j + 1
		return (cname, j if j < n else -1)
	# 2026-12-29
	# "Enforce polyglot non-static-before-static class member ordering via AspectCatalog gate":
	# https://github.com/dmitry-ai/harness/issues/1240
	# @used-by :meth:`PhpJsMemberOrderScanner.__js_step_class_member()`
	@staticmethod
	def __js_method_end(toks: list[tuple[str, str, int]], idx: int, is_abstract: bool) -> tuple[bool, int]:
		n = len(toks)
		j = idx + 2 if idx + 1 < n and '?' == toks[idx + 1][1] else idx + 1
		j = JsLexer.match_delim(toks, j, '<', '>') + 1 if j < n and '<' == toks[j][1] else j
		if j < n and '(' == toks[j][1]:
			p_close = JsLexer.match_delim(toks, j, '(', ')')
			end_i = JsTypeContextTracker.skip_ret_type(toks, p_close + 1, set(), for_arrow=False)
			if end_i < n and '{' == toks[end_i][1]:
				r = (True, end_i)
			elif is_abstract and (end_i >= n or ';' == toks[end_i][1] or toks[end_i][2] > toks[end_i - 1][2]):
				r = (True, -1)
			else:
				r = (False, -1)
		else:
			r = (False, -1)
		return r
	# 2026-12-29
	# "Enforce polyglot non-static-before-static class member ordering via AspectCatalog gate":
	# https://github.com/dmitry-ai/harness/issues/1240
	# @used-by :meth:`PhpJsMemberOrderScanner.__js_collect_mods()`
	@staticmethod
	def __js_step_back_dec(toks: list[tuple[str, str, int]], j: int) -> int:
		k = JsTypeContextTracker.back_match_delim(toks, j, '(', ')') - 1 if ')' == toks[j][1] else j
		if 0 <= k and 'word' == toks[k][0]:
			while 2 <= k and '.' == toks[k - 1][1] and 'word' == toks[k - 2][0]:
				k -= 2
		return k - 2 if 1 <= k and '@' == toks[k - 1][1] else -2
	# 2026-12-29
	# "Enforce polyglot non-static-before-static class member ordering via AspectCatalog gate":
	# https://github.com/dmitry-ai/harness/issues/1240
	# @used-by :meth:`PhpJsMemberOrderScanner.extract_js()`
	@classmethod
	def __js_step_class_member(cls, st: dict[str, Any], toks: list[tuple[str, str, int]], i: int) -> None:
		name = toks[i][1]
		if name not in cls.__JS_SKIP and JsTypeContextTracker.is_class_member_start(toks, i):
			is_static, is_ambient, is_abstract = cls.__js_collect_mods(toks, i)
			if not is_ambient:
				is_m, brace_i = cls.__js_method_end(toks, i, is_abstract)
				if is_m:
					cname = st['stack'][-1][1]
					mname = f'#{name}' if 0 < i and '#' == toks[i - 1][1] else name
					st['scopes'].setdefault(f'{cname}:methods', []).append((is_static, toks[i][2], mname))
					if -1 != brace_i:
						st['body_opens'][brace_i] = ('block', '')
	# 2026-12-29
	# "Enforce polyglot non-static-before-static class member ordering via AspectCatalog gate":
	# https://github.com/dmitry-ai/harness/issues/1240
	# @used-by :meth:`PhpJsMemberOrderScanner.__php_step_class_body()`
	@classmethod
	def __php_leading_mods(cls, toks: list[tuple[str, str, int]], idx: int) -> tuple[bool, bool]:
		j, has_mod, is_static = (idx - 1, False, False)
		while 0 <= j:
			k, t, _ = toks[j]
			if 'word' == k and t.lower() in cls.__PHP_MODS:
				has_mod = True
				is_static = is_static or 'static' == t.lower()
				j -= 1
			elif k in ('attr', 'doc') or '&' == t:
				j -= 1
			else:
				break
		return (has_mod, is_static)
	# 2026-12-29
	# "Enforce polyglot non-static-before-static class member ordering via AspectCatalog gate":
	# https://github.com/dmitry-ai/harness/issues/1240
	# @used-by :meth:`PhpJsMemberOrderScanner.__php_step_class_body()`
	@classmethod
	def __php_prop_modifiers(cls, toks: list[tuple[str, str, int]], var_idx: int) -> tuple[bool, bool]:
		j, has_mod, is_static = (var_idx - 1, False, False)
		while 0 <= j:
			k, t, _ = toks[j]
			low = t.lower() if 'word' == k else ''
			if 'word' == k and low in cls.__PHP_MODS:
				has_mod = True
				is_static = is_static or 'static' == low
				j -= 1
			elif ((not has_mod) and ('word' == k or t in cls.__PHP_TYPE_PUNCT)) or k in ('attr', 'doc'):
				j -= 1
			elif t in ('{', ';', '}'):
				break
			else:
				has_mod = False
				break
		return (has_mod, is_static)
	# 2026-12-29
	# "Enforce polyglot non-static-before-static class member ordering via AspectCatalog gate":
	# https://github.com/dmitry-ai/harness/issues/1240
	# @used-by :meth:`PhpJsMemberOrderScanner.__php_scan_tok()`
	@staticmethod
	def __php_scan_attr(src: str, i: int, line: int) -> tuple[tuple[str, str, int], int, int]:
		j, n, depth, ln = (i + 2, len(src), 1, line)
		while j < n and 0 < depth:
			ch = src[j]
			if ch in ("'", '"'):
				j, ln = PhpJsMemberOrderScanner.__php_scan_quoted(src, j, ch, ln)
			else:
				ln += 1 if '\n' == ch else 0
				depth += 1 if '[' == ch else (-1 if ']' == ch else 0)
				j += 1
		return (('attr', src[i:j], line), j, ln)
	# 2026-12-29
	# "Enforce polyglot non-static-before-static class member ordering via AspectCatalog gate":
	# https://github.com/dmitry-ai/harness/issues/1240
	# @used-by :meth:`PhpJsMemberOrderScanner.__php_scan_attr()`
	# @used-by :meth:`PhpJsMemberOrderScanner.__php_scan_val()`
	@staticmethod
	def __php_scan_quoted(src: str, i: int, quote: str, line: int) -> tuple[int, int]:
		j, n, ln = (i + 1, len(src), line)
		while j < n:
			ch = src[j]
			if '\\' == ch:
				ln += 1 if j + 1 < n and '\n' == src[j + 1] else 0
				j += 2
			elif quote == ch:
				j += 1
				break
			else:
				ln += 1 if '\n' == ch else 0
				j += 1
		return (j, ln)
	# 2026-12-29
	# "Enforce polyglot non-static-before-static class member ordering via AspectCatalog gate":
	# https://github.com/dmitry-ai/harness/issues/1240
	# @used-by :meth:`PhpJsMemberOrderScanner.__php_tokenize()`
	@classmethod
	def __php_scan_tok(cls, src: str, i: int, line: int, toks: list[tuple[str, str, int]]) -> tuple[int, int]:
		ch = src[i]
		if src.startswith('/*', i):
			end = src.find('*/', i + 2)
			end = len(src) if -1 == end else end + 2
			if src.startswith('/**', i):
				toks.append(('doc', src[i:end], line))
			r = (end, line + src[i:end].count('\n'))
		elif src.startswith('//', i) or ('#' == ch and (not src.startswith('#[', i))):
			nl, cl = (src.find('\n', i), src.find('?>', i))
			end = cl if -1 != cl and (-1 == nl or cl < nl) else (len(src) if -1 == nl else nl)
			r = (end, line)
		elif src.startswith('#[', i):
			tok, nxt, ln = cls.__php_scan_attr(src, i, line)
			toks.append(tok)
			r = (nxt, ln)
		else:
			r = cls.__php_scan_val(src, i, line, toks)
		return r
	# 2026-12-29
	# "Enforce polyglot non-static-before-static class member ordering via AspectCatalog gate":
	# https://github.com/dmitry-ai/harness/issues/1240
	# @used-by :meth:`PhpJsMemberOrderScanner.__php_scan_tok()`
	@classmethod
	def __php_scan_val(cls, src: str, i: int, line: int, toks: list[tuple[str, str, int]]) -> tuple[int, int]:
		ch = src[i]
		if src.startswith('<<<', i):
			r = PhpHeaderContextScanner.scan_heredoc(src, i, line)
		elif ch in ("'", '"'):
			nxt, ln = cls.__php_scan_quoted(src, i, ch, line)
			toks.append(('str', '""', line))
			r = (nxt, ln)
		elif src.startswith(('?->', '->', '::', '=>'), i):
			step = 3 if src.startswith('?->', i) else 2
			toks.append(('punct', src[i:i + step], line))
			r = (i + step, line)
		else:
			r = cls.__php_scan_word(src, i, line, toks)
		return r
	# 2026-12-29
	# "Enforce polyglot non-static-before-static class member ordering via AspectCatalog gate":
	# https://github.com/dmitry-ai/harness/issues/1240
	# @used-by :meth:`PhpJsMemberOrderScanner.__php_scan_val()`
	@classmethod
	def __php_scan_word(cls, src: str, i: int, line: int, toks: list[tuple[str, str, int]]) -> tuple[int, int]:
		ch = src[i]
		if '$' == ch and None is not (vm := cls.__PHP_WORD_RE.match(src, i + 1)):
			toks.append(('var', src[i:vm.end()], line))
			r = (vm.end(), line)
		elif None is not (wm := cls.__PHP_WORD_RE.match(src, i)):
			toks.append(('word', wm.group(0), line))
			r = (wm.end(), line)
		else:
			toks.append(('punct', ch, line))
			r = (i + 1, line)
		return r
	# 2026-12-29
	# "Enforce polyglot non-static-before-static class member ordering via AspectCatalog gate":
	# https://github.com/dmitry-ai/harness/issues/1240
	# @used-by :meth:`PhpJsMemberOrderScanner.extract_php()`
	@classmethod
	def __php_step_class_body(cls, st: dict[str, Any], toks: list[tuple[str, str, int]], i: int) -> None:
		kind, txt, ln = toks[i]
		cname = st['stack'][-1][1]
		if 'word' == kind and 'function' == txt.lower():
			j = i + 2 if i + 1 < len(toks) and '&' == toks[i + 1][1] else i + 1
			if j + 1 < len(toks) and 'word' == toks[j][0] and '(' == toks[j + 1][1]:
				_, is_static = cls.__php_leading_mods(toks, i)
				st['scopes'].setdefault(f'{cname}:methods', []).append((is_static, ln, toks[j][1]))
				p_close = PhpHeaderContextScanner.match_delim(toks, j + 1, '(', ')')
				br = PhpHeaderContextScanner.find_body_brace(toks, p_close + 1)
				if -1 != br:
					st['body_opens'][br] = ('block', '')
		elif 'var' == kind:
			is_prop, is_static = cls.__php_prop_modifiers(toks, i)
			if is_prop:
				st['scopes'].setdefault(f'{cname}:properties', []).append((is_static, ln, txt))
	# 2026-12-29
	# "Enforce polyglot non-static-before-static class member ordering via AspectCatalog gate":
	# https://github.com/dmitry-ai/harness/issues/1240
	# @used-by :meth:`PhpJsMemberOrderScanner.extract_php()`
	@classmethod
	def __php_tokenize(cls, src: str) -> list[tuple[str, str, int]]:
		toks: list[tuple[str, str, int]] = []
		i, n, line, in_php = (0, len(src), 1, False)
		while i < n:
			if not in_php:
				m = re.search(r'<\?(?:php\b|=)', src[i:], re.I)
				if None is m:
					break
				line += src[i:i + m.end()].count('\n')
				i, in_php = (i + m.end(), True)
			elif src.startswith('?>', i):
				i, in_php = (i + 2, False)
			elif src[i] in ' \t\r\n':
				line += 1 if '\n' == src[i] else 0
				i += 1
			else:
				i, line = cls.__php_scan_tok(src, i, line, toks)
		return toks
	# 2026-12-29
	# "Enforce polyglot non-static-before-static class member ordering via AspectCatalog gate":
	# https://github.com/dmitry-ai/harness/issues/1240
	# @used-by :meth:`PhpJsMemberOrderScanner.extract_js()`
	# @used-by :meth:`PhpJsMemberOrderScanner.extract_php()`
	@staticmethod
	def __register_class_brace(st: dict[str, Any], cname: str, br: int) -> None:
		if -1 != br and br not in st['body_opens']:
			st['seq'] += 1
			key = cname if '<anon>' != cname else f"<anon>#{st['seq']}"
			st['body_opens'][br] = ('class', key)
	# 2026-12-29
	# "Enforce polyglot non-static-before-static class member ordering via AspectCatalog gate":
	# https://github.com/dmitry-ai/harness/issues/1240
	# @used-by :meth:`Df.Harness.Gate.PolyglotMemberStaticOrderAnalyzer.PolyglotMemberStaticOrderAnalyzer.analyze_source()`
	@classmethod
	def extract_js(cls, source: str, *, tokens: Sequence[tuple[str, str, int]] | None=None) -> dict[str, list[tuple[bool, int, str]]]:
		toks = list(tokens) if None is not tokens else JsLexer(source or '').tokenize()
		st: dict[str, Any] = {'body_opens': {}, 'p_depth': 0, 'p_stack': [], 'scopes': {}, 'seq': 0, 'stack': []}
		for i, (kind, txt, _) in enumerate(toks):
			if cls.__advance_delim(st, kind, txt, i):
				continue
			if 'word' == kind and 'class' == txt and (0 == i or '.' != toks[i - 1][1]):
				cname, br = cls.__js_find_class_brace(toks, i)
				cls.__register_class_brace(st, cname, br)
			elif 'word' == kind and 0 == st['p_depth'] and st['stack'] and 'class' == st['stack'][-1][0]:
				cls.__js_step_class_member(st, toks, i)
		return st['scopes']
	# 2026-12-29
	# "Enforce polyglot non-static-before-static class member ordering via AspectCatalog gate":
	# https://github.com/dmitry-ai/harness/issues/1240
	# @used-by :meth:`Df.Harness.Gate.PolyglotMemberStaticOrderAnalyzer.PolyglotMemberStaticOrderAnalyzer.analyze_source()`
	@classmethod
	def extract_php(cls, source: str) -> dict[str, list[tuple[bool, int, str]]]:
		toks = cls.__php_tokenize(source or '')
		st: dict[str, Any] = {'body_opens': {}, 'p_depth': 0, 'p_stack': [], 'scopes': {}, 'seq': 0, 'stack': []}
		for i, (kind, txt, _) in enumerate(toks):
			if cls.__advance_delim(st, kind, txt, i):
				continue
			if 'word' == kind and txt.lower() in cls.__PHP_CLASS_KWS and PhpHeaderContextScanner.is_class_decl(toks, i):
				cname, br, _ = PhpHeaderContextScanner.scan_class_header(toks, i)
				cls.__register_class_brace(st, cname, br)
			elif 0 == st['p_depth'] and st['stack'] and 'class' == st['stack'][-1][0]:
				cls.__php_step_class_body(st, toks, i)
		return st['scopes']