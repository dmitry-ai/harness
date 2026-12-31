# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from bisect import bisect_right
from itertools import accumulate
from typing import Any
from Df.Core.lib.fs import df_path_suffix
from Df.Harness.Tdd.CLikeCommentLexer import CLikeCommentLexer
from Df.Harness.Tdd.CommentScanners import CommentScanners
import ast
import io
import re
import tokenize
import unicodedata
import warnings
# 2026-12-31
# "Enforce literal UTF-8 Unicode via code1.literal_unicode gate":
# https://github.com/dmitry-ai/harness/issues/1499
class PolyglotLiteralUnicodeAnalyzer:
	CPP_EXTS = frozenset({'.c', '.cc', '.cpp', '.cxx', '.h', '.hpp', '.hxx'})
	JAVA_EXTS = frozenset({'.java'})
	JS_EXTS = frozenset({'.cjs', '.js', '.jsx', '.mjs', '.ts', '.tsx'})
	KOTLIN_EXTS = frozenset({'.kt', '.kts'})
	PHP_EXTS = frozenset({'.php', '.phtml'})
	PS_EXTS = frozenset({'.ps1', '.psd1', '.psm1'})
	PY_EXTS = frozenset({'.py'})
	ALL_EXTS = CPP_EXTS | JAVA_EXTS | JS_EXTS | KOTLIN_EXTS | PHP_EXTS | PS_EXTS | PY_EXTS
	__BS_ESC_RE = re.compile(r'(\\+)(?:u([0-9A-Fa-f]{4})|U([0-9A-Fa-f]{8})|u\{([0-9A-Fa-f]{1,6})\})')
	__FSTR = (getattr(tokenize, 'FSTRING_START', -1), getattr(tokenize, 'FSTRING_MIDDLE', -1), getattr(tokenize, 'FSTRING_END', -1))
	__PS_ESC_RE = re.compile(r'(`+)u\{([0-9A-Fa-f]{1,6})\}')
	__SKIP_CATS = frozenset({'Cc', 'Cf', 'Cn', 'Co', 'Cs', 'Mc', 'Me', 'Mn', 'Zl', 'Zp', 'Zs'})
	# 2026-12-31
	# "Enforce literal UTF-8 Unicode via code1.literal_unicode gate":
	# https://github.com/dmitry-ai/harness/issues/1499
	# @used-by :meth:`PolyglotLiteralUnicodeAnalyzer.__scan_c_quoted()`
	# @used-by :meth:`PolyglotLiteralUnicodeAnalyzer.__scan_c_triple()`
	# @used-by :meth:`PolyglotLiteralUnicodeAnalyzer.__scan_js_lit()`
	# @used-by :meth:`PolyglotLiteralUnicodeAnalyzer.__scan_js_template()`
	# @used-by :meth:`PolyglotLiteralUnicodeAnalyzer.__scan_php_heredoc()`
	# @used-by :meth:`PolyglotLiteralUnicodeAnalyzer.__scan_php_step()`
	# @used-by :meth:`PolyglotLiteralUnicodeAnalyzer.__scan_py_str()`
	# @used-by :meth:`PolyglotLiteralUnicodeAnalyzer.__scan_py_token()`
	@classmethod
	def __append_bs(cls, seg: str, base_off: int, cfg: tuple[str, bool, bool, bool, bool], out: list[dict[str, Any]]) -> None:
		kind, allow_u4, allow_u8, allow_brace, allow_re_dbl = cfg
		for m in cls.__BS_ESC_RE.finditer(seg):
			bs, h4, h8, hb = (len(m.group(1)), m.group(2), m.group(3), m.group(4))
			ok_form = (allow_u4 and None is not h4) or (allow_u8 and None is not h8) or (allow_brace and None is not hb)
			consume = 1 if 1 == bs % 2 else (2 if allow_re_dbl and 2 == bs % 4 else 0)
			cp = int(h4 or h8 or hb, 16) if ok_form and consume else -1
			if cls.is_printable_literal_codepoint(cp):
				st = m.start() + bs - consume
				out.append({'char': chr(cp), 'codepoint': cp, 'end': base_off + m.end(), 'escape': seg[st:m.end()], 'kind': kind, 'start': base_off + st})
	# 2026-12-31
	# "Enforce literal UTF-8 Unicode via code1.literal_unicode gate":
	# https://github.com/dmitry-ai/harness/issues/1499
	# @used-by :meth:`PolyglotLiteralUnicodeAnalyzer.__scan_ps_step()`
	@classmethod
	def __append_ps(cls, seg: str, base_off: int, out: list[dict[str, Any]]) -> None:
		for m in cls.__PS_ESC_RE.finditer(seg):
			cp = int(m.group(2), 16) if 1 == len(m.group(1)) % 2 else -1
			if cls.is_printable_literal_codepoint(cp):
				st = m.start() + len(m.group(1)) - 1
				out.append({'char': chr(cp), 'codepoint': cp, 'end': base_off + m.end(), 'escape': seg[st:m.end()], 'kind': 'ps_str', 'start': base_off + st})
	# 2026-12-31
	# "Enforce literal UTF-8 Unicode via code1.literal_unicode gate":
	# https://github.com/dmitry-ai/harness/issues/1499
	# @used-by :meth:`PolyglotLiteralUnicodeAnalyzer.__collect_re_spans()`
	@classmethod
	def __collect_expr_spans(cls, node: ast.AST, line_idx: tuple[list[str], list[int]], out: list[tuple[int, int]]) -> None:
		lines, offs = line_idx
		if isinstance(node, (ast.Constant, ast.JoinedStr)) and (isinstance(node, ast.JoinedStr) or isinstance(node.value, str)) and None is not getattr(node, 'end_lineno', None):
			b2c = lambda ln, bc: offs[ln - 1] + len(lines[ln - 1].encode('utf-8')[:bc].decode('utf-8', errors='replace'))
			out.append((b2c(node.lineno, node.col_offset), b2c(int(node.end_lineno), int(node.end_col_offset or 0))))
		elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
			cls.__collect_expr_spans(node.left, line_idx, out)
			cls.__collect_expr_spans(node.right, line_idx, out)
	# 2026-12-31
	# "Enforce literal UTF-8 Unicode via code1.literal_unicode gate":
	# https://github.com/dmitry-ai/harness/issues/1499
	# @used-by :meth:`PolyglotLiteralUnicodeAnalyzer.__scan_python()`
	@classmethod
	def __collect_re_spans(cls, tree: ast.AST | None, line_idx: tuple[list[str], list[int]]) -> list[tuple[int, int]]:
		spans: list[tuple[int, int]] = []
		for node in (ast.walk(tree) if None is not tree else ()):
			if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name) and 're' == node.func.value.id and node.func.attr in {'compile', 'findall', 'finditer', 'fullmatch', 'match', 'search', 'split', 'sub', 'subn'}:
				pat = node.args[0] if node.args else next((kw.value for kw in node.keywords if 'pattern' == kw.arg), None)
				if None is not pat and cls.__is_re_expr(pat):
					cls.__collect_expr_spans(pat, line_idx, spans)
		return spans
	# 2026-12-31
	# "Enforce literal UTF-8 Unicode via code1.literal_unicode gate":
	# https://github.com/dmitry-ai/harness/issues/1499
	# @used-by :meth:`PolyglotLiteralUnicodeAnalyzer.__collect_re_spans()`
	@staticmethod
	def __is_re_expr(node: ast.AST) -> bool:
		try:
			r = (not (isinstance(node, ast.Constant) and isinstance(node.value, str))) or None is not re.compile(node.value)
		except re.error:
			r = False
		return r
	# 2026-12-31
	# "Enforce literal UTF-8 Unicode via code1.literal_unicode gate":
	# https://github.com/dmitry-ai/harness/issues/1499
	# @used-by :meth:`PolyglotLiteralUnicodeAnalyzer.analyze_source()`
	@classmethod
	def __run_ps(cls, source: str, out: list[dict[str, Any]]) -> None:
		i, n = (0, len(source))
		while i < n:
			i = cls.__scan_ps_step(source, i, out)
	# 2026-12-31
	# "Enforce literal UTF-8 Unicode via code1.literal_unicode gate":
	# https://github.com/dmitry-ai/harness/issues/1499
	# @used-by :meth:`PolyglotLiteralUnicodeAnalyzer.analyze_source()`
	@classmethod
	def __scan_c_family(cls, source: str, suf: str, out: list[dict[str, Any]]) -> None:
		i, n, flags = (0, len(source), (suf in cls.CPP_EXTS, suf in cls.KOTLIN_EXTS))
		while i < n:
			if source.startswith(('//', '/*'), i):
				nxt = CommentScanners.scan_line_comment(source, i) if '/' == source[i + 1] else CommentScanners.scan_block_comment(source, i, '/*', '*/', nested=flags[1])
				i = n if 0 > nxt else nxt
			else:
				i = cls.__scan_c_lit(source, i, flags, out)
	# 2026-12-31
	# "Enforce literal UTF-8 Unicode via code1.literal_unicode gate":
	# https://github.com/dmitry-ai/harness/issues/1499
	# @used-by :meth:`PolyglotLiteralUnicodeAnalyzer.__scan_c_family()`
	@classmethod
	def __scan_c_lit(cls, source: str, i: int, flags: tuple[bool, bool], out: list[dict[str, Any]]) -> int:
		ch, (is_cpp, is_kt), nxt = (source[i], flags, i + 1)
		if is_cpp and source.startswith('R"', i) and None is not re.compile(r'(?:^|[^A-Za-z0-9_])(?:u8|[uUL])?$').search(source, max(0, i - 3), i):
			nxt = CommentScanners.scan_cpp_raw(source, i)
		elif (not is_cpp) and source.startswith('"""', i):
			nxt = cls.__scan_c_triple(source, i, is_kt, out)
		elif ch in ('"', "'"):
			nxt = cls.__scan_c_quoted(source, i, is_cpp, out)
		return i + 1 if 0 > nxt else nxt
	# 2026-12-31
	# "Enforce literal UTF-8 Unicode via code1.literal_unicode gate":
	# https://github.com/dmitry-ai/harness/issues/1499
	# @used-by :meth:`PolyglotLiteralUnicodeAnalyzer.__scan_c_lit()`
	@classmethod
	def __scan_c_quoted(cls, source: str, i: int, is_cpp: bool, out: list[dict[str, Any]]) -> int:
		ch, r = (source[i], i + 1)
		if not (is_cpp and "'" == ch and None is not re.compile(r"(?:^|[^A-Za-z0-9_])[0-9][A-Za-z0-9_']*$").search(source, max(0, i - 64), i)):
			nxt = CommentScanners.scan_quoted(source, i, ch, backslash=True, allow_nl=False)
			if 0 <= nxt and (not (is_cpp and "'" == ch)):
				cls.__append_bs(source[i + 1:nxt - 1], i + 1, ('c_str', True, is_cpp, False, False), out)
			r = i + 1 if 0 > nxt else nxt
		return r
	# 2026-12-31
	# "Enforce literal UTF-8 Unicode via code1.literal_unicode gate":
	# https://github.com/dmitry-ai/harness/issues/1499
	# @used-by :meth:`PolyglotLiteralUnicodeAnalyzer.__scan_c_lit()`
	@classmethod
	def __scan_c_triple(cls, source: str, i: int, is_kt: bool, out: list[dict[str, Any]]) -> int:
		nxt = m.end() if is_kt and None is not (m := re.compile(r'"{3,}').search(source, i + 3)) else (-1 if is_kt else CommentScanners.scan_triple_quote(source, i, '"'))
		if 0 <= nxt and (not is_kt):
			cls.__append_bs(source[i + 3:nxt - 3], i + 3, ('java_tb', True, False, False, False), out)
		return i + 1 if 0 > nxt else nxt
	# 2026-12-31
	# "Enforce literal UTF-8 Unicode via code1.literal_unicode gate":
	# https://github.com/dmitry-ai/harness/issues/1499
	# @used-by :meth:`PolyglotLiteralUnicodeAnalyzer.analyze_source()`
	@classmethod
	def __scan_js_like(cls, source: str, out: list[dict[str, Any]]) -> None:
		n, toks, i = (len(source), [], (source.find('\n') + 1 or len(source)) if source.startswith('#!') else 0)
		while i < n:
			if source[i] in ' \t\r\n':
				toks.extend(('\n',) if '\n' == source[i] else ())
				i += 1
			else:
				i = cls.__scan_js_step(source, i, toks, out)
	# 2026-12-31
	# "Enforce literal UTF-8 Unicode via code1.literal_unicode gate":
	# https://github.com/dmitry-ai/harness/issues/1499
	# @used-by :meth:`PolyglotLiteralUnicodeAnalyzer.__scan_js_step()`
	@classmethod
	def __scan_js_lit(cls, source: str, i: int, toks: list[str], out: list[dict[str, Any]]) -> int:
		ch = source[i]
		if '/' == ch:
			nxt = CommentScanners.scan_js_regex(source, i)
			if 0 <= nxt:
				sl = source.rfind('/', i, nxt)
				cls.__append_bs(source[i + 1:sl], i + 1, ('js_re', True, False, bool({'u', 'v'} & set(source[sl + 1:nxt])), False), out)
		elif ch in ('"', "'"):
			nxt = cls.__scan_js_quoted(source, i, ch)
			if 0 <= nxt:
				cls.__append_bs(source[i + 1:nxt - 1], i + 1, ('js_str', True, False, True, False), out)
		else:
			prev = next((t for t in reversed(toks) if '\n' != t), '')
			tagged = prev not in {'await', 'case', 'const', 'default', 'delete', 'do', 'else', 'export', 'in', 'instanceof', 'let', 'new', 'of', 'return', 'throw', 'typeof', 'var', 'void', 'yield'} and None is not re.match(r'[A-Za-z0-9_$)\]]', prev[-1:])
			nxt = cls.__scan_js_template(source, i, tagged, out)
		toks.append('``' if '`' == ch else source[i:max(i + 1, nxt)])
		return i + 1 if 0 > nxt else nxt
	# 2026-12-31
	# "Enforce literal UTF-8 Unicode via code1.literal_unicode gate":
	# https://github.com/dmitry-ai/harness/issues/1499
	# @used-by :meth:`PolyglotLiteralUnicodeAnalyzer.__scan_js_lit()`
	@staticmethod
	def __scan_js_quoted(source: str, pos: int, quote: str) -> int:
		i, n = (pos + 1, len(source))
		while i < n and source[i] not in '\r\n' and quote != source[i]:
			i += (3 if source.startswith('\\\r\n', i) else 2) if '\\' == source[i] else 1
		return i + 1 if i < n and quote == source[i] else -1
	# 2026-12-31
	# "Enforce literal UTF-8 Unicode via code1.literal_unicode gate":
	# https://github.com/dmitry-ai/harness/issues/1499
	# @used-by :meth:`PolyglotLiteralUnicodeAnalyzer.__scan_js_like()`
	# @used-by :meth:`PolyglotLiteralUnicodeAnalyzer.__scan_js_tpl_expr()`
	@classmethod
	def __scan_js_step(cls, source: str, i: int, toks: list[str], out: list[dict[str, Any]]) -> int:
		ch = source[i]
		if source.startswith(('//', '/*'), i):
			nxt = CommentScanners.scan_line_comment(source, i) if '/' == source[i + 1] else CommentScanners.scan_block_comment(source, i, '/*', '*/')
			r = len(source) if 0 > nxt else nxt
		elif ch in ('"', "'", '`') or ('/' == ch and CLikeCommentLexer.can_start_regex(toks)):
			r = cls.__scan_js_lit(source, i, toks, out)
		else:
			tok = m.group(0) if None is not (m := re.compile(r'[A-Za-z0-9_$]+').match(source, i)) else ch
			toks.append(tok)
			r = i + len(tok)
		return r
	# 2026-12-31
	# "Enforce literal UTF-8 Unicode via code1.literal_unicode gate":
	# https://github.com/dmitry-ai/harness/issues/1499
	# @used-by :meth:`PolyglotLiteralUnicodeAnalyzer.__scan_js_lit()`
	@classmethod
	def __scan_js_template(cls, source: str, pos: int, tagged: bool, out: list[dict[str, Any]]) -> int:
		i, n, seg_start = (pos + 1, len(source), pos + 1)
		while i < n:
			if '\\' == source[i]:
				i += 2
			elif '`' == source[i] or source.startswith('${', i):
				if not tagged:
					cls.__append_bs(source[seg_start:i], seg_start, ('js_tpl', True, False, True, False), out)
				if '`' == source[i]:
					i += 1
					break
				i = seg_start = cls.__scan_js_tpl_expr(source, i + 2, out)
			else:
				i += 1
		return i
	# 2026-12-31
	# "Enforce literal UTF-8 Unicode via code1.literal_unicode gate":
	# https://github.com/dmitry-ai/harness/issues/1499
	# @used-by :meth:`PolyglotLiteralUnicodeAnalyzer.__scan_js_template()`
	@classmethod
	def __scan_js_tpl_expr(cls, source: str, pos: int, out: list[dict[str, Any]]) -> int:
		i, n, depth, toks = (pos, len(source), 1, [])
		while i < n and 0 < depth:
			ch = source[i]
			if ch in ' \t\r\n{}':
				depth += 1 if '{' == ch else (-1 if '}' == ch else 0)
				toks.extend((ch,) if ch in '{}' else ())
				i += 1
			else:
				i = cls.__scan_js_step(source, i, toks, out)
		return i
	# 2026-12-31
	# "Enforce literal UTF-8 Unicode via code1.literal_unicode gate":
	# https://github.com/dmitry-ai/harness/issues/1499
	# @used-by :meth:`PolyglotLiteralUnicodeAnalyzer.analyze_source()`
	@classmethod
	def __scan_php(cls, source: str, out: list[dict[str, Any]]) -> None:
		pos, n = (0, len(source))
		while pos < n and None is not (m := re.compile(r'<\?(?:php\b|=)?', re.IGNORECASE).search(source, pos)):
			i = m.end()
			while i < n and (not source.startswith('?>', i)):
				i = cls.__scan_php_step(source, i, out)
			pos = i + 2 if source.startswith('?>', i) else i
	# 2026-12-31
	# "Enforce literal UTF-8 Unicode via code1.literal_unicode gate":
	# https://github.com/dmitry-ai/harness/issues/1499
	# @used-by :meth:`PolyglotLiteralUnicodeAnalyzer.__scan_php_step()`
	@classmethod
	def __scan_php_heredoc(cls, source: str, i: int, out: list[dict[str, Any]]) -> int:
		m, r = (re.compile(r'<<<[ \t]*(?:"([A-Za-z_]\w*)"|\'([A-Za-z_]\w*)\'|([A-Za-z_]\w*))').match(source, i), -1)
		if None is not m:
			tag, nl = (m.group(1) or m.group(2) or m.group(3), source.find('\n', m.end()))
			end_m = re.compile(rf'^[ \t]*{re.escape(tag)}(?![A-Za-z0-9_])', re.MULTILINE).search(source, nl + 1) if 0 <= nl else None
			if None is not end_m:
				if None is m.group(2):
					cls.__append_bs(source[nl + 1:end_m.start()], nl + 1, ('php_heredoc', False, False, True, False), out)
				r = end_m.end()
		return r
	# 2026-12-31
	# "Enforce literal UTF-8 Unicode via code1.literal_unicode gate":
	# https://github.com/dmitry-ai/harness/issues/1499
	# @used-by :meth:`PolyglotLiteralUnicodeAnalyzer.__scan_php()`
	@classmethod
	def __scan_php_step(cls, source: str, i: int, out: list[dict[str, Any]]) -> int:
		ch, nxt = (source[i], i + 1)
		if source.startswith(('//', '/*'), i) or ('#' == ch and (not source.startswith('#[', i))):
			nxt = CommentScanners.scan_block_comment(source, i, '/*', '*/') if '*' == source[i + 1:i + 2] else CommentScanners.scan_line_comment(source, i, stop_tag='?>')
		elif source.startswith('<<<', i):
			nxt = cls.__scan_php_heredoc(source, i, out)
		elif ch in ("'", '"', '`'):
			nxt = CommentScanners.scan_quoted(source, i, ch, backslash=True)
			if 0 <= nxt and '"' == ch:
				cls.__append_bs(source[i + 1:nxt - 1], i + 1, ('php_str', False, False, True, False), out)
		return i + 1 if 0 > nxt else nxt
	# 2026-12-31
	# "Enforce literal UTF-8 Unicode via code1.literal_unicode gate":
	# https://github.com/dmitry-ai/harness/issues/1499
	# @used-by :meth:`PolyglotLiteralUnicodeAnalyzer.__run_ps()`
	@classmethod
	def __scan_ps_step(cls, source: str, i: int, out: list[dict[str, Any]]) -> int:
		ch, nxt = (source[i], i + 1)
		if source.startswith('<#', i) or '#' == ch:
			nxt = CommentScanners.scan_block_comment(source, i, '<#', '#>') if '<' == ch else CommentScanners.scan_line_comment(source, i)
		elif '@' == ch and source[i + 1:i + 2] in ('"', "'"):
			nxt = CommentScanners.scan_ps_herestring(source, i, source[i + 1])
			if 0 <= nxt and '"' == source[i + 1]:
				cls.__append_ps(source[i + 2:nxt - 2], i + 2, out)
		elif ch in ('"', "'"):
			nxt = CommentScanners.scan_quoted(source, i, ch, backslash=False, doubled="'" == ch, backtick='"' == ch)
			if 0 <= nxt and '"' == ch:
				cls.__append_ps(source[i + 1:nxt - 1], i + 1, out)
		return i + 1 if 0 > nxt else nxt
	# 2026-12-31
	# "Enforce literal UTF-8 Unicode via code1.literal_unicode gate":
	# https://github.com/dmitry-ai/harness/issues/1499
	# @used-by :meth:`PolyglotLiteralUnicodeAnalyzer.__scan_py_token()`
	@classmethod
	def __scan_py_str(cls, text: str, start: int, in_re: bool, out: list[dict[str, Any]]) -> None:
		q_idx = next((idx for idx, ch in enumerate(text) if ch in ("'", '"')), -1)
		pfx = text[:q_idx].lower() if 0 <= q_idx else ''
		if 0 <= q_idx and 'b' not in pfx:
			ql = 3 if text[q_idx:q_idx + 3] in ("'''", '"""') else 1
			body, base = (text[q_idx + ql:len(text) - ql], start + q_idx + ql)
			if 'r' not in pfx:
				cls.__append_bs(body, base, ('py_str', True, True, False, in_re), out)
			elif in_re:
				cls.__append_bs(body, base, ('py_raw_re', True, True, False, False), out)
	# 2026-12-31
	# "Enforce literal UTF-8 Unicode via code1.literal_unicode gate":
	# https://github.com/dmitry-ai/harness/issues/1499
	# @used-by :meth:`PolyglotLiteralUnicodeAnalyzer.__scan_python()`
	@classmethod
	def __scan_py_token(cls, tok: tokenize.TokenInfo, offs: list[int], re_spans: list[tuple[int, int]], fstack: list[tuple[bool, bool]]) -> list[dict[str, Any]]:
		out: list[dict[str, Any]] = []
		start, end = (offs[tok.start[0] - 1] + tok.start[1], offs[tok.end[0] - 1] + tok.end[1])
		in_re = any((lo <= start and end <= hi for lo, hi in re_spans))
		if cls.__FSTR[0] == tok.type:
			fstack.append(('r' in tok.string.lower(), in_re))
		elif cls.__FSTR[2] == tok.type and fstack:
			fstack.pop()
		elif cls.__FSTR[1] == tok.type and fstack and ((not fstack[-1][0]) or fstack[-1][1]):
			cls.__append_bs(tok.string, start, ('py_raw_fstr_re' if fstack[-1][0] else 'py_fstr', True, True, False, False), out)
		elif tokenize.STRING == tok.type:
			cls.__scan_py_str(tok.string, start, in_re, out)
		return out
	# 2026-12-31
	# "Enforce literal UTF-8 Unicode via code1.literal_unicode gate":
	# https://github.com/dmitry-ai/harness/issues/1499
	# @used-by :meth:`PolyglotLiteralUnicodeAnalyzer.analyze_source()`
	@classmethod
	def __scan_python(cls, source: str, line_idx: tuple[list[str], list[int]], ast_tree: ast.AST | None, out: list[dict[str, Any]]) -> None:
		try:
			with warnings.catch_warnings():
				warnings.simplefilter('ignore', SyntaxWarning)
				tree = ast.parse(source) if None is ast_tree else ast_tree
		except SyntaxError:
			tree = None
		re_spans, fstack = (cls.__collect_re_spans(tree, line_idx), [])
		try:
			for tok in tokenize.generate_tokens(io.StringIO(source).readline):
				out.extend(cls.__scan_py_token(tok, line_idx[1], re_spans, fstack))
		except (IndentationError, tokenize.TokenError):
			out.clear()
	# 2026-12-31
	# "Enforce literal UTF-8 Unicode via code1.literal_unicode gate":
	# https://github.com/dmitry-ai/harness/issues/1499
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1LiteralUnicodeCheck.Code1LiteralUnicodeCheck.__eval_raw()`
	# @used-by :meth:`Df.Harness.Gate.LiteralUnicodeFixer.LiteralUnicodeFixer.audit_repo()`
	# @used-by :meth:`Df.Harness.Gate.LiteralUnicodeFixer.LiteralUnicodeFixer.fix_source()`
	# @used-by :meth:`Df.Harness.Tdd.LiteralUnicodeRefactorSpecification.LiteralUnicodeRefactorSpecification.is_literal_unicode_only()`
	# @used-by :meth:`PolyglotLiteralUnicodeAnalyzer.decode_literal_escapes()`
	# @used-by tests/201–220/213.py::T213::t2
	# @used-by tests/201–220/213.py::T213::t3
	# @used-by tests/201–220/213.py::T213::t4
	# @used-by tests/201–220/213.py::T213::t5
	# @used-by tests/201–220/213.py::T213::t9
	@classmethod
	def analyze_source(cls, rel_path: str, source: str, *, ast_tree: ast.AST | None=None) -> list[dict[str, Any]]:
		suf, out = (df_path_suffix(rel_path), [])
		if suf in cls.ALL_EXTS and cls.has_escape_hint(rel_path, source):
			lines = source.splitlines(keepends=True)
			offs = [0, *accumulate(map(len, lines))]
			dispatch = ((cls.PY_EXTS, lambda: cls.__scan_python(source, (lines, offs), ast_tree, out)), (cls.JS_EXTS, lambda: cls.__scan_js_like(source, out)), (cls.PHP_EXTS, lambda: cls.__scan_php(source, out)), (cls.PS_EXTS, lambda: cls.__run_ps(source, out)))
			next((cb for exts, cb in dispatch if suf in exts), lambda: cls.__scan_c_family(source, suf, out))()
			for item in out:
				ln = bisect_right(offs, int(item['start']))
				item['line'], item['col'] = (ln, int(item['start']) - offs[ln - 1] + 1)
		return out
	# 2026-12-31
	# "Enforce literal UTF-8 Unicode via code1.literal_unicode gate":
	# https://github.com/dmitry-ai/harness/issues/1499
	# @used-by :meth:`Df.Harness.Gate.LiteralUnicodeFixer.LiteralUnicodeFixer.fix_source()`
	# @used-by :meth:`Df.Harness.Tdd.LiteralUnicodeRefactorSpecification.LiteralUnicodeRefactorSpecification.is_literal_unicode_only()`
	# @used-by tests/201–220/213.py::T213::t8
	# @used-by tests/201–220/213.py::T213::t9
	@classmethod
	def decode_literal_escapes(cls, rel_path: str, source: str, *, ast_tree: ast.AST | None=None) -> str:
		parts, pos = ([], 0)
		for item in sorted(cls.analyze_source(rel_path, source, ast_tree=ast_tree), key=lambda f: int(f['start'])):
			if int(item['start']) >= pos:
				parts.extend((source[pos:int(item['start'])], str(item['char'])))
				pos = int(item['end'])
		return ''.join((*parts, source[pos:])) if parts else source
	# 2026-12-31
	# "Enforce literal UTF-8 Unicode via code1.literal_unicode gate":
	# https://github.com/dmitry-ai/harness/issues/1499
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1LiteralUnicodeCheck.Code1LiteralUnicodeCheck.__eval_raw()`
	# @used-by :meth:`Df.Harness.Gate.LiteralUnicodeFixer.LiteralUnicodeFixer.audit_repo()`
	@staticmethod
	def format_message(rel_path: str, finding: dict[str, Any]) -> str:
		return f"CODE-1 (code1.literal_unicode): Escape sequence {finding['escape']} in {rel_path}:{finding['line']} represents printable Unicode character '{finding['char']}' (U+{int(finding['codepoint']):04X}); write '{finding['char']}' literally in UTF-8."
	# 2026-12-31
	# "Enforce literal UTF-8 Unicode via code1.literal_unicode gate":
	# https://github.com/dmitry-ai/harness/issues/1499
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1LiteralUnicodeCheck.Code1LiteralUnicodeCheck.__is_candidate()`
	# @used-by :meth:`Df.Harness.Tdd.LiteralUnicodeRefactorSpecification.LiteralUnicodeRefactorSpecification.is_literal_unicode_only()`
	# @used-by :meth:`PolyglotLiteralUnicodeAnalyzer.analyze_source()`
	@classmethod
	def has_escape_hint(cls, rel_path: str, source: str) -> bool:
		suf = df_path_suffix(rel_path)
		return '`u{' in source if suf in cls.PS_EXTS else ('\\u{' in source if suf in cls.PHP_EXTS else ('\\u' in source or '\\U' in source if suf in cls.PY_EXTS or suf in cls.CPP_EXTS else '\\u' in source))
	# 2026-12-31
	# "Enforce literal UTF-8 Unicode via code1.literal_unicode gate":
	# https://github.com/dmitry-ai/harness/issues/1499
	# @used-by :meth:`Df.Harness.Tdd.LiteralUnicodeRefactorSpecification.LiteralUnicodeRefactorSpecification.__decode_py_re_match()`
	# @used-by :meth:`PolyglotLiteralUnicodeAnalyzer.__append_bs()`
	# @used-by :meth:`PolyglotLiteralUnicodeAnalyzer.__append_ps()`
	@classmethod
	def is_printable_literal_codepoint(cls, cp: int) -> bool:
		return 0x80 <= cp <= 0x10FFFF and 0xFFFD != cp and unicodedata.category(chr(cp)) not in cls.__SKIP_CATS
