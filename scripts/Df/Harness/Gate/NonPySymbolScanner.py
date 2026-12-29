# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Xref.Java.Lexer import Lexer as JavaLexer
from Df.Harness.Xref.Java.Model import Model as JavaModel
from Df.Harness.Xref.Js.Model import Model as JsModel
# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
class NonPySymbolScanner:
	JAVA_SUFFIXES = frozenset({'.java'})
	JS_SUFFIXES = frozenset({'.cjs', '.js', '.jsx', '.mjs', '.ts', '.tsx'})
	PHP_SUFFIXES = frozenset({'.php', '.phtml'})
	SUPPORTED_SUFFIXES = JAVA_SUFFIXES | JS_SUFFIXES | PHP_SUFFIXES
	__JAVA_MODS = frozenset({'abstract', 'final', 'non-sealed', 'private', 'protected', 'public', 'sealed', 'static', 'strictfp'})
	__JS_CLS_PRE = frozenset({'abstract', 'declare', 'default', 'export'})
	__PHP_MODS = frozenset({'abstract', 'final', 'private', 'protected', 'public', 'readonly', 'static'})
	__PHP_NON_NAMES = frozenset({'and', 'as', 'extends', 'implements', 'or', 'xor'})
	__PHP_TYPES = frozenset({'class', 'enum', 'interface', 'trait'})
	# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
	# @used-by :meth:`NonPySymbolScanner.build_info()`
	@classmethod
	def __build_java(cls, rel_label: str, source: str) -> dict:
		out, finfo = (cls.__empty_info(), JavaModel.index_file(rel_label, source))
		toks, type_st = (finfo['tokens'], {})
		for tinfo in finfo['types'].values():
			if not tinfo['is_anon']:
				st, def_ln, en = cls.__java_type_span(toks, tinfo['kind'], tinfo['name'], int(tinfo['lineno']))
				type_st[tinfo['qualname']] = st
				cls.__record_symbol(out, tinfo['qualname'], st, def_ln, en, 'class')
		for dinfo in finfo['defs']:
			if not dinfo['is_anon']:
				st, def_ln = (int(dinfo['doc_anchor_line']), int(dinfo['lineno']))
				hdr_end = cls.__tok_line(toks, int(dinfo['body_start']), def_ln)
				en = cls.__tok_line(toks, int(dinfo['body_end']), hdr_end)
				qname = f"{dinfo['type_qual']}.{dinfo['sig']}" if dinfo['type_qual'] else dinfo['sig']
				cls.__record_symbol(out, qname, st, def_ln, en, 'method', hdr_end=hdr_end, cls_st=type_st.get(dinfo['type_qual']))
		return out
	# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
	# @used-by :meth:`NonPySymbolScanner.build_info()`
	@classmethod
	def __build_js(cls, rel_label: str, source: str) -> dict:
		out, finfo = (cls.__empty_info(), JsModel.index_file(rel_label, source))
		toks, cls_st = (finfo['tokens'], {})
		for cname, cinfo in finfo['classes'].items():
			def_ln = int(cinfo['lineno'])
			kw_i = next((k for k in range(len(toks) - 1) if 'class' == toks[k][1] and def_ln == toks[k][2] and cname == toks[k + 1][1]), -1)
			st, en = (cls.__walk_back_pre(toks, kw_i, cls.__JS_CLS_PRE) if -1 != kw_i else def_ln, cls.__tok_line(toks, int(cinfo['body_end']), def_ln))
			cls_st[cname] = st
			cls.__record_symbol(out, cname, st, def_ln, en, 'class')
		for dinfo in finfo['defs']:
			st, b_st, b_en = (int(dinfo['lineno']), int(dinfo['body_start']), int(dinfo['body_end']))
			hdr_i = b_st if 0 <= b_st < len(toks) and '{' == toks[b_st][1] else max(0, b_st - 1)
			hdr_end = cls.__tok_line(toks, hdr_i, st)
			cls.__record_symbol(out, dinfo['qualname'], st, st, cls.__tok_line(toks, b_en, hdr_end), 'method' if dinfo['is_method'] else 'function', hdr_end=hdr_end, cls_st=cls_st.get(dinfo['class_name'] or ''))
		return out
	# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
	# @used-by :meth:`NonPySymbolScanner.build_info()`
	@classmethod
	def __build_php(cls, source: str) -> dict:
		out, toks = (cls.__empty_info(), cls.__lex_php(source))
		cls.__parse_php_block(toks, 0, len(toks), '', None, out)
		return out
	# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
	# @used-by :meth:`NonPySymbolScanner.__build_java()`
	# @used-by :meth:`NonPySymbolScanner.__build_js()`
	# @used-by :meth:`NonPySymbolScanner.__build_php()`
	# @used-by :meth:`NonPySymbolScanner.build_info()`
	@staticmethod
	def __empty_info() -> dict:
		return {'class_methods': {}, 'func_header_end': {}, 'spans': {}, 'symbols': {}}
	# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
	# @used-by :meth:`NonPySymbolScanner.__build_java()`
	@classmethod
	def __java_type_span(cls, toks: list[tuple[str, str, int]], kind: str, name: str, lineno: int) -> tuple[int, int, int]:
		kw_i = next((i for i in range(len(toks) - 1) if kind == toks[i][1] and lineno == toks[i][2] and name == toks[i + 1][1]), -1)
		if -1 == kw_i:
			r = (lineno, lineno, lineno)
		else:
			st, i, n = (cls.__walk_back_pre(toks, kw_i, cls.__JAVA_MODS), kw_i + 2, len(toks))
			while i < n and '{' != toks[i][1]:
				i = JavaLexer.match_delim(toks, i, '(', ')') + 1 if '(' == toks[i][1] else (JavaLexer.match_delim(toks, i, '<', '>') + 1 if '<' == toks[i][1] else i + 1)
			r = (st, lineno, cls.__tok_line(toks, JavaLexer.match_delim(toks, i, '{', '}'), lineno) if i < n else lineno)
		return r
	# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
	# @used-by :meth:`NonPySymbolScanner.__build_php()`
	@classmethod
	def __lex_php(cls, source: str) -> list[tuple[str, str, int]]:
		src = (source or '').replace('\r\n', '\n').replace('\r', '\n')
		out: list[tuple[str, str, int]] = []
		i, n, ln = (0, len(src), 1)
		while -1 != (pos := src.find('<?', i)):
			ln += src.count('\n', i, pos)
			if '<?php' == src[pos:pos + 5].lower() and (pos + 5 == n or src[pos + 5].isspace()):
				i, ln = cls.__lex_php_segment(src, pos + 5, ln, out)
			elif '<?=' == src[pos:pos + 3]:
				i, ln = cls.__lex_php_segment(src, pos + 3, ln, out)
			else:
				i = pos + 2
		return out
	# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
	# @used-by :meth:`NonPySymbolScanner.__lex_php()`
	@classmethod
	def __lex_php_segment(cls, src: str, i: int, ln: int, out: list[tuple[str, str, int]]) -> tuple[int, int]:
		n = len(src)
		while i < n:
			i, ln = cls.__skip_php_trivia(src, i, ln)
			if i >= n or '?>' == src[i:i + 2]:
				i += 2 if i < n else 0
				break
			tok, i, ln = cls.__scan_php_tok(src, i, ln)
			out.append(tok)
		return (i, ln)
	# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
	# @used-by :meth:`NonPySymbolScanner.__walk_back_pre()`
	@staticmethod
	def __match_back(toks: list[tuple[str, str, int]], idx: int, close_v: str, open_v: str) -> int:
		depth, j = (1, idx - 1)
		while 0 <= j and 0 < depth:
			depth += 1 if close_v == toks[j][1] else (-1 if open_v == toks[j][1] else 0)
			j -= 1
		return j + 1 if 0 == depth else -1
	# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
	# @used-by :meth:`NonPySymbolScanner.__parse_php_block()`
	# @used-by :meth:`NonPySymbolScanner.__parse_php_decl()`
	# @used-by :meth:`NonPySymbolScanner.__parse_php_func()`
	# @used-by :meth:`NonPySymbolScanner.__parse_php_ns()`
	# @used-by :meth:`NonPySymbolScanner.__parse_php_type()`
	# @used-by :meth:`NonPySymbolScanner.__skip_php_stmt()`
	@staticmethod
	def __match_tok(toks: list[tuple[str, str, int]], idx: int, open_v: str, close_v: str, end: int) -> int:
		depth, i = (1, idx + 1)
		while i < end and 0 < depth:
			v = toks[i][1]
			depth += 1 if open_v == v or ('[' == open_v and '#[' == v) else (-1 if close_v == v else 0)
			i += 1
		return i - 1 if 0 == depth else end - 1
	# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
	# @used-by :meth:`NonPySymbolScanner.__build_php()`
	# @used-by :meth:`NonPySymbolScanner.__parse_php_ns()`
	# @used-by :meth:`NonPySymbolScanner.__parse_php_type()`
	@classmethod
	def __parse_php_block(cls, toks: list[tuple[str, str, int]], start: int, end: int, prefix: str, cls_st: int | None, out: dict) -> None:
		i, mod_st, after_new = (start, None, False)
		while i < end:
			kind, val, ln = toks[i]
			if 'ATTR' == kind:
				mod_st, i = (ln if None is mod_st else mod_st, cls.__match_tok(toks, i, '[', ']', end) + 1)
			elif 'ID' == kind and val.lower() in cls.__PHP_MODS:
				mod_st, i = (ln if None is mod_st else mod_st, i + 1)
			elif 'ID' == kind and 'new' == val.lower():
				mod_st, after_new, i = (None, True, i + 1)
			else:
				i = cls.__parse_php_decl(toks, i, start, end, ln if None is mod_st else mod_st, after_new, prefix, cls_st, out)
				mod_st, after_new = (None, False)
	# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
	# @used-by :meth:`NonPySymbolScanner.__parse_php_block()`
	@classmethod
	def __parse_php_decl(cls, toks: list[tuple[str, str, int]], i: int, start: int, end: int, st: int, after_new: bool, prefix: str, cls_st: int | None, out: dict) -> int:
		kind, val, _ = toks[i]
		low, prev = (val.lower(), toks[i - 1][1].lower() if i > start else '')
		if 'ID' == kind and prev not in ('\\', '::', '->', '?->'):
			if low in ('const', 'use'):
				r = cls.__skip_php_stmt(toks, i + 1, end)
			elif low in cls.__PHP_TYPES and (not after_new) and prev not in ('const', 'instanceof', 'new'):
				r = cls.__parse_php_type(toks, i, end, st, prefix, out)
			elif 'function' == low:
				r = cls.__parse_php_func(toks, i, end, st, prefix, cls_st, out)
			elif 'namespace' == low:
				r = cls.__parse_php_ns(toks, i + 1, end, out)
			else:
				r = i + 1
		else:
			r = cls.__match_tok(toks, i, '{', '}', end) + 1 if '{' == val else i + 1
		return r
	# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
	# @used-by :meth:`NonPySymbolScanner.__parse_php_decl()`
	@classmethod
	def __parse_php_func(cls, toks: list[tuple[str, str, int]], fn_i: int, end: int, st: int, prefix: str, cls_st: int | None, out: dict) -> int:
		j = fn_i + 2 if fn_i + 1 < end and '&' == toks[fn_i + 1][1] else fn_i + 1
		if not (j + 1 < end and 'ID' == toks[j][0] and '(' == toks[j + 1][1]):
			r = fn_i + 1
		else:
			name, def_ln, k = (toks[j][1], toks[j][2], cls.__match_tok(toks, j + 1, '(', ')', end) + 1)
			while k < end and toks[k][1] not in ('{', ';'):
				k += 1
			b_end = cls.__match_tok(toks, k, '{', '}', end) if k < end and '{' == toks[k][1] else min(k, end - 1)
			cls.__record_symbol(out, f'{prefix}.{name}' if prefix else name, st, def_ln, cls.__tok_line(toks, b_end, def_ln), 'method' if prefix else 'function', hdr_end=cls.__tok_line(toks, k, def_ln), cls_st=cls_st)
			r = b_end + 1
		return r
	# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
	# @used-by :meth:`NonPySymbolScanner.__parse_php_decl()`
	@classmethod
	def __parse_php_ns(cls, toks: list[tuple[str, str, int]], i: int, end: int, out: dict) -> int:
		while i < end and toks[i][1] not in ('{', ';'):
			i += 1
		if i < end and '{' == toks[i][1]:
			b_end = cls.__match_tok(toks, i, '{', '}', end)
			cls.__parse_php_block(toks, i + 1, b_end, '', None, out)
			r = b_end + 1
		else:
			r = min(i + 1, end)
		return r
	# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
	# @used-by :meth:`NonPySymbolScanner.__parse_php_decl()`
	@classmethod
	def __parse_php_type(cls, toks: list[tuple[str, str, int]], kw_i: int, end: int, st: int, prefix: str, out: dict) -> int:
		if not (kw_i + 1 < end and 'ID' == toks[kw_i + 1][0] and toks[kw_i + 1][1].lower() not in cls.__PHP_NON_NAMES):
			r = kw_i + 1
		else:
			name, def_ln, j = (toks[kw_i + 1][1], toks[kw_i][2], kw_i + 2)
			while j < end and toks[j][1] not in ('{', ';'):
				j += 1
			if j < end and '{' == toks[j][1]:
				b_end, qname = (cls.__match_tok(toks, j, '{', '}', end), f'{prefix}.{name}' if prefix else name)
				cls.__record_symbol(out, qname, st, def_ln, cls.__tok_line(toks, b_end, def_ln), 'class')
				cls.__parse_php_block(toks, j + 1, b_end, qname, st, out)
				r = b_end + 1
			else:
				r = kw_i + 1
		return r
	# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
	# @used-by :meth:`NonPySymbolScanner.__build_java()`
	# @used-by :meth:`NonPySymbolScanner.__build_js()`
	# @used-by :meth:`NonPySymbolScanner.__parse_php_func()`
	# @used-by :meth:`NonPySymbolScanner.__parse_php_type()`
	@staticmethod
	def __record_symbol(out: dict, qname: str, st: int, def_ln: int, en: int, kind: str, *, hdr_end: int | None=None, cls_st: int | None=None) -> None:
		out['spans'][st] = out['spans'][def_ln] = (st, en, 'class' if 'class' == kind else 'func')
		out['symbols'].setdefault(qname, []).append((st, def_ln, kind))
		if 'class' == kind:
			out['class_methods'].setdefault(st, [])
		else:
			out['func_header_end'][st] = out['func_header_end'][def_ln] = hdr_end if None is not hdr_end else def_ln
			if None is not cls_st:
				out['class_methods'].setdefault(cls_st, []).append((st, en))
	# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
	# @used-by :meth:`NonPySymbolScanner.__scan_php_tok()`
	@staticmethod
	def __scan_php_heredoc(src: str, i: int, ln: int) -> tuple[tuple[str, str, int], int, int]:
		nl, n = (src.find('\n', i + 3), len(src))
		label = src[i + 3:nl].strip().strip('\'"') if -1 != nl else ''
		if not label or (not label.replace('_', '').isalnum()):
			r = (('OP', '<<<', ln), i + 3, ln)
		else:
			pos, found = (nl + 1, -1)
			while pos < n:
				ln_end = src.find('\n', pos)
				raw_ln = src[pos:n if -1 == ln_end else ln_end]
				line = raw_ln.lstrip(' \t')
				if line.startswith(label) and (len(line) == len(label) or not (line[len(label)].isalnum() or '_' == line[len(label)])):
					found = pos + (len(raw_ln) - len(line)) + len(label)
					break
				pos = n if -1 == ln_end else ln_end + 1
			nxt = found if -1 != found else n
			r = (('STR', '', ln), nxt, ln + src.count('\n', i, nxt))
		return r
	# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
	# @used-by :meth:`NonPySymbolScanner.__scan_php_tok()`
	@staticmethod
	def __scan_php_quoted(src: str, i: int, ln: int) -> tuple[tuple[str, str, int], int, int]:
		q, j, n = (src[i], i + 1, len(src))
		while j < n:
			if '\\' == src[j] and j + 1 < n:
				j += 2
			elif q == src[j]:
				j += 1
				break
			else:
				j += 1
		return (('STR', '', ln), j, ln + src.count('\n', i, j))
	# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
	# @used-by :meth:`NonPySymbolScanner.__lex_php_segment()`
	@classmethod
	def __scan_php_tok(cls, src: str, i: int, ln: int) -> tuple[tuple[str, str, int], int, int]:
		ch = src[i]
		if '#[' == src[i:i + 2]:
			r = (('ATTR', '#[', ln), i + 2, ln)
		elif ch in ("'", '"'):
			r = cls.__scan_php_quoted(src, i, ln)
		elif '<<<' == src[i:i + 3]:
			r = cls.__scan_php_heredoc(src, i, ln)
		elif '$' == ch or ch.isalpha() or '_' == ch or 128 <= ord(ch):
			r = cls.__scan_php_word(src, i, ln)
		else:
			w = 3 if '?->' == src[i:i + 3] else (2 if src[i:i + 2] in ('::', '->', '=>') else 1)
			r = (('OP', src[i:i + w], ln), i + w, ln)
		return r
	# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
	# @used-by :meth:`NonPySymbolScanner.__scan_php_tok()`
	@staticmethod
	def __scan_php_word(src: str, i: int, ln: int) -> tuple[tuple[str, str, int], int, int]:
		j, n = (i + 1, len(src))
		while j < n and (src[j].isalnum() or '_' == src[j] or 128 <= ord(src[j])):
			j += 1
		return (('VAR' if '$' == src[i] else 'ID', src[i:j], ln), j, ln)
	# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
	# @used-by :meth:`NonPySymbolScanner.__skip_php_trivia()`
	@staticmethod
	def __skip_php_cmt(src: str, i: int, ln: int) -> tuple[int, int]:
		n = len(src)
		if '/*' == src[i:i + 2]:
			end = src.find('*/', i + 2)
			nxt = n if -1 == end else end + 2
		else:
			nl, close = (src.find('\n', i), src.find('?>', i))
			nxt = close if -1 != close and (-1 == nl or close < nl) else (n if -1 == nl else nl + 1)
		return (nxt, ln + src.count('\n', i, nxt))
	# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
	# @used-by :meth:`NonPySymbolScanner.__parse_php_decl()`
	@classmethod
	def __skip_php_stmt(cls, toks: list[tuple[str, str, int]], i: int, end: int) -> int:
		while i < end and toks[i][1] not in ('{', ';'):
			i += 1
		return (cls.__match_tok(toks, i, '{', '}', end) + 1 if '{' == toks[i][1] else i + 1) if i < end else end
	# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
	# @used-by :meth:`NonPySymbolScanner.__lex_php_segment()`
	@classmethod
	def __skip_php_trivia(cls, src: str, i: int, ln: int) -> tuple[int, int]:
		n = len(src)
		while i < n:
			if src[i].isspace():
				ln += 1 if '\n' == src[i] else 0
				i += 1
			elif src[i:i + 2] in ('//', '/*') or ('#' == src[i] and '#[' != src[i:i + 2]):
				i, ln = cls.__skip_php_cmt(src, i, ln)
			else:
				break
		return (i, ln)
	# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
	# @used-by :meth:`NonPySymbolScanner.__build_java()`
	# @used-by :meth:`NonPySymbolScanner.__build_js()`
	# @used-by :meth:`NonPySymbolScanner.__java_type_span()`
	# @used-by :meth:`NonPySymbolScanner.__parse_php_func()`
	# @used-by :meth:`NonPySymbolScanner.__parse_php_type()`
	@staticmethod
	def __tok_line(toks: list[tuple[str, str, int]], idx: int, fallback: int) -> int:
		return toks[idx][2] if 0 <= idx < len(toks) else fallback
	# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
	# @used-by :meth:`NonPySymbolScanner.__build_js()`
	# @used-by :meth:`NonPySymbolScanner.__java_type_span()`
	@classmethod
	def __walk_back_pre(cls, toks: list[tuple[str, str, int]], kw_i: int, mods: frozenset[str]) -> int:
		i, st = (kw_i - 1, toks[kw_i][2])
		while 0 <= i:
			v = toks[i][1]
			if v in mods:
				st, i = (toks[i][2], i - 1)
			elif ')' == v or 'word' == toks[i][0]:
				j = cls.__match_back(toks, i, ')', '(') if ')' == v else i + 1
				while 1 < j and 'word' == toks[j - 1][0] and '.' == toks[j - 2][1]:
					j -= 2
				if 1 < j and 'word' == toks[j - 1][0] and '@' == toks[j - 2][1]:
					st, i = (toks[j - 2][2], j - 3)
				else:
					break
			else:
				break
		return st
	# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
	# @used-by :meth:`Df.Harness.Gate.IssueCommentScanner.IssueCommentScanner.build_symbol_info()`
	# @used-by :meth:`Df.Harness.Xref.Php.Syncer.Syncer.__build_baseline_slices()`
	# @used-by :meth:`Df.Harness.Xref.Php.Syncer.Syncer.check_file_local()`
	# @used-by :meth:`Df.Harness.Xref.Php.Syncer.Syncer.sync_source()`
	# @used-by tests/1–20/13.py::T13::t15
	@classmethod
	def build_info(cls, rel_label: str, source: str, suffix: str) -> dict:
		if suffix in cls.JS_SUFFIXES:
			r = cls.__build_js(rel_label, source)
		elif suffix in cls.JAVA_SUFFIXES:
			r = cls.__build_java(rel_label, source)
		elif suffix in cls.PHP_SUFFIXES:
			r = cls.__build_php(source)
		else:
			r = cls.__empty_info()
		return r