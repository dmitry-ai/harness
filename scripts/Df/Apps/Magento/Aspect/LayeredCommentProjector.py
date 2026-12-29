# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.Tdd.CommentScanners import CommentScanners
import re
# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
class LayeredCommentProjector:
	__C_PFXS = {'css': (), 'scss': ('//',), 'sql': ('--', '#'), 'vcl': ('//', '#')}
	__END_RE = {'script': re.compile(r'</script\s*>', re.IGNORECASE), 'style': re.compile(r'</style\s*>', re.IGNORECASE)}
	__EXT_MODES = {'.bash': 'hash', '.cfg': 'hash', '.cjs': 'js', '.conf': 'hash', '.css': 'css', '.env': 'hash', '.graphqls': 'hash', '.htm': 'html', '.html': 'html', '.ini': 'ini', '.js': 'js', '.jsx': 'js', '.less': 'scss', '.mjs': 'js', '.php': 'php', '.phtml': 'php', '.properties': 'hash', '.py': 'hash', '.scss': 'scss', '.sh': 'hash', '.sql': 'sql', '.svg': 'xml', '.toml': 'hash', '.ts': 'js', '.tsx': 'js', '.vcl': 'vcl', '.xhtml': 'html', '.xml': 'xml', '.xsd': 'xml', '.xsl': 'xml', '.xslt': 'xml', '.yaml': 'hash', '.yml': 'hash', '.zsh': 'hash'}
	__HASH_NAMES = frozenset({'.editorconfig', '.gitignore', '.htaccess', '.user.ini', 'dockerfile', 'makefile', 'robots.txt'})
	__HEREDOC_TAG_RE = re.compile(r'<<<[ \t]*(?:"([A-Za-z_]\w*)"|\'([A-Za-z_]\w*)\'|([A-Za-z_]\w*))')
	__JS_IDENT_RE = re.compile(r'[A-Za-z_$][\w$]*')
	__JS_MIME = frozenset({'', 'application/ecmascript', 'application/javascript', 'application/x-javascript', 'module', 'text/ecmascript', 'text/javascript', 'text/jscript', 'text/livescript', 'text/x-javascript'})
	__JS_NUM_RE = re.compile(r'(?:0[xXbBoO][\da-fA-F_]+|\d[\d_]*(?:\.[\d_]*)?(?:[eE][+-]?[\d_]+)?|\.\d[\d_]*(?:[eE][+-]?[\d_]+)?)')
	__JS_REGEX_WORDS = frozenset({'await', 'case', 'delete', 'do', 'else', 'in', 'instanceof', 'new', 'of', 'return', 'throw', 'typeof', 'void', 'yield'})
	# 2026-12-29
	# "Align LayeredCommentProjector and CorePatchAnnotationSpecification precision with MagentoCommentDiffSpecification":
	# https://github.com/dmitry-ai/harness/issues/1227
	__PHP_OPEN_RE = re.compile(r'<\?(?:php(?:\s|$)|=)', re.IGNORECASE)
	__PHP_VAL_RE = re.compile(r'\b(?:echo|print)\b', re.IGNORECASE)
	__RAWTEXT_TAGS = frozenset({'iframe', 'noembed', 'noframes', 'noscript', 'plaintext', 'textarea', 'title', 'xmp'})
	__TAG_NAME_RE = re.compile(r'<([A-Za-z][\w:-]*)')
	__TYPE_ATTR_RE = re.compile(r'(?<=\s)type\s*=\s*(?:"([^"]*)"|\'([^\']*)\'|([^\s>"\']+))', re.IGNORECASE)
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`LayeredCommentProjector.build_line_maps()`
	def __init__(self, src: str) -> None:
		self.__src = src
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`LayeredCommentProjector.__extract_php()`
	def __classify_php_block(self, m: re.Match[str], blk_end: int, spans: list[tuple[int, int, bool]], before: int) -> str:
		src, open_s, open_e = (self.__src, m.start(), m.end())
		body_end = blk_end - 2 if '?>' == src[max(open_e, blk_end - 2):blk_end] else blk_end
		code_body = ''.join((src[a:b] for a, b in zip((open_e, *(ce for _, ce, _ in spans[before:])), (*(cs for cs, _, _ in spans[before:]), body_end))))
		if '<?=' != m.group(0) and (not code_body.strip()):
			spans.extend(((open_s, open_e, False), *((body_end, blk_end, False) for _ in (0,) if body_end < blk_end)))
			r = ' '
		else:
			r = '_' if '<?=' == m.group(0) or None is not self.__PHP_VAL_RE.search(code_body) else '; '
		return r
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`LayeredCommentProjector.build_line_maps()`
	def __emit_line_maps(self, spans: list[tuple[int, int, bool]]) -> tuple[list[str], list[str]]:
		src, cp, mp, pos = (self.__src, [], [], 0)
		for s, e, is_cmt in spans:
			seg, cseg = (src[pos:s], src[s:e])
			cp.extend((seg, ('\n' * cseg.count('\n')) or ' '))
			mp.extend((('\n' * seg.count('\n')) or (' ' if seg else ''), cseg if is_cmt else '\n' * cseg.count('\n')))
			pos = e
		tail = src[pos:]
		cl, ml = ((''.join(cp) + tail).split('\n'), (''.join(mp) + '\n' * tail.count('\n')).split('\n'))
		end = len(cl) - int(src.endswith('\n'))
		return ([ln.strip() for ln in cl[:end]], [ln.strip() for ln in ml[:end]]) if src else ([], [])
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`LayeredCommentProjector.build_line_maps()`
	def __extract_php(self) -> tuple[str, list[tuple[int, int, int]], list[tuple[int, int, bool]]]:
		src, hp, chunks, spans, pos, hlen = (self.__src, [], [], [], 0, 0)
		while pos < len(src):
			m = self.__PHP_OPEN_RE.search(src, pos)
			le = len(src) if None is m else m.start()
			if le > pos:
				hp.append(src[pos:le])
				chunks.append((hlen, hlen + le - pos, pos))
				hlen += le - pos
			if None is m:
				break
			before, pos = (len(spans), self.__scan_php_block(m.end(), spans))
			ph = self.__classify_php_block(m, pos, spans, before)
			hp.append(ph)
			hlen += len(ph)
		return (''.join(hp), chunks, spans)
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`LayeredCommentProjector.build_line_maps()`
	def __project_host(self, host_cmts: list[tuple[int, int]], chunks: list[tuple[int, int, int]]) -> list[tuple[int, int, bool]]:
		out, ci, li = ([], 0, 0)
		while ci < len(host_cmts) and li < len(chunks):
			(hs, he), (cs, ce, rs) = (host_cmts[ci], chunks[li])
			if he <= cs or ce <= hs:
				ci, li = (ci + int(he <= cs), li + int(ce <= hs))
			else:
				out.append((rs + max(hs, cs) - cs, rs + min(he, ce) - cs, True))
				ci, li = (ci + int(he <= ce), li + int(he > ce))
		return out
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`LayeredCommentProjector.__scan_embed()`
	# @used-by :meth:`LayeredCommentProjector.build_line_maps()`
	def __scan_css(self, src: str, line_pfxs: tuple[str, ...], base: int, out: list[tuple[int, int]]) -> None:
		i, n, pfxs, is_css = (0, len(src), ('/*', *line_pfxs), line_pfxs in ((), ('//',)))
		while i < n:
			if src.startswith(pfxs, i):
				s0, i = (i, n if 0 > (e := CommentScanners.scan_block_comment(src, i, '/*', '*/') if src.startswith('/*', i) else CommentScanners.scan_line_comment(src, i)) else e)
				out.append((base + s0, base + i))
			else:
				i = max(i + 4, CommentScanners.scan_css_url(src, i)) if is_css and 'url(' == src[i:i + 4].lower() else (max(i + 1, CommentScanners.scan_quoted(src, i, src[i], backslash=True, allow_nl=False)) if src[i] in ("'", '"') else i + 1)
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`LayeredCommentProjector.__scan_tag()`
	def __scan_embed(self, src: str, hdr: str, oe: int, out: list[tuple[int, int]]) -> int:
		is_st = hdr.lower().startswith('<style')
		me = self.__END_RE['style' if is_st else 'script'].search(src, oe)
		be, end = (len(src), len(src)) if None is me else (me.start(), me.end())
		if is_st:
			self.__scan_css(src[oe:be], (), oe, out)
		elif ('' if None is (tm := self.__TYPE_ATTR_RE.search(hdr)) else (tm.group(1) or tm.group(2) or tm.group(3) or '')).split(';', 1)[0].strip().lower() in self.__JS_MIME:
			self.__scan_js(src[oe:be], 0, (oe, out, False))
		return end
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`LayeredCommentProjector.build_line_maps()`
	def __scan_hash(self, allow_semi: bool) -> list[tuple[int, int]]:
		src, out, i, n = (self.__src, [], 0, len(self.__src))
		while i < n:
			if ('#' == src[i] or (allow_semi and ';' == src[i])) and (0 == i or src[i - 1] in ' \t\r\n'):
				s0, i = (i, CommentScanners.scan_line_comment(src, i))
				out.append((s0, i))
			else:
				i = max(i + 1, CommentScanners.scan_quoted(src, i, src[i], backslash=True, allow_nl=False)) if src[i] in ("'", '"') else i + 1
		return out
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`LayeredCommentProjector.__scan_embed()`
	# @used-by :meth:`LayeredCommentProjector.__scan_js_tpl()`
	# @used-by :meth:`LayeredCommentProjector.build_line_maps()`
	def __scan_js(self, src: str, pos: int, ctx: tuple[int, list[tuple[int, int]], bool]) -> int:
		base, out, _ = ctx
		st, i, n, done = ([True, False, False, [], 0], pos, len(src), False)
		while i < n and (not done):
			if src[i] in ' \t\r\n':
				i += 1
			elif src.startswith(('//', '/*'), i):
				s0, i = (i, n if 0 > (e := CommentScanners.scan_line_comment(src, i) if '/' == src[i + 1] else CommentScanners.scan_block_comment(src, i, '/*', '*/')) else e)
				out.append((base + s0, base + i))
			else:
				i, done = self.__scan_js_token(src, i, ctx, st)
		return i
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`LayeredCommentProjector.__scan_js_token()`
	def __scan_js_punct(self, src: str, i: int, stop_b: bool, st: list[Any]) -> tuple[int, bool]:
		ch, done = (src[i], False)
		if '(' == ch or ')' == ch:
			st[3].append(st[2]) if '(' == ch else None
			i, st[:3] = (i + 1, [True if '(' == ch else (bool(st[3]) and st[3].pop()), False, False])
		elif '{' == ch or '}' == ch:
			done, st[4] = ('}' == ch and stop_b and 0 == st[4], max(0, st[4] + (1 if '{' == ch else -1)))
			i, st[:3] = (i + 1, [True, False, False])
		else:
			is_dot = ('.' == ch and (not src.startswith('...', i))) or (src.startswith('?.', i) and (not src[i + 2:i + 3].isdigit()))
			st[:3] = [not (is_dot or ']' == ch or src.startswith(('++', '--'), i)), is_dot, False]
			i += 1 + int(src.startswith(('++', '--'), i) or (src.startswith('?.', i) and is_dot)) + 2 * int(src.startswith('...', i))
		return (i, done)
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`LayeredCommentProjector.__scan_js()`
	def __scan_js_token(self, src: str, i: int, ctx: tuple[int, list[tuple[int, int]], bool], st: list[Any]) -> tuple[int, bool]:
		ch, done = (src[i], False)
		if ch in ("'", '"', '`'):
			i, st[:3] = (self.__scan_js_tpl(src, i, ctx) if '`' == ch else max(i + 1, CommentScanners.scan_quoted(src, i, ch, backslash=True, allow_nl=False)), [False, False, False])
		elif '/' == ch:
			end = CommentScanners.scan_js_regex(src, i) if st[0] else -1
			i, st[:3] = (end if 0 <= end else i + 1 + int(src.startswith('/=', i)), [0 > end, False, False])
		elif (m := self.__JS_IDENT_RE.match(src, i)):
			i, st[:3] = (m.end(), [(not st[1]) and m.group(0) in self.__JS_REGEX_WORDS, False, (not st[1]) and m.group(0) in ('for', 'if', 'while', 'with')])
		elif (m := self.__JS_NUM_RE.match(src, i)):
			i, st[:3] = (m.end(), [False, False, False])
		else:
			i, done = self.__scan_js_punct(src, i, ctx[2], st)
		return (i, done)
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`LayeredCommentProjector.__scan_js_token()`
	def __scan_js_tpl(self, src: str, pos: int, ctx: tuple[int, list[tuple[int, int]], bool]) -> int:
		i, n = (pos + 1, len(src))
		while i < n and '`' != src[i]:
			i = i + 2 if '\\' == src[i] else (self.__scan_js(src, i + 2, (ctx[0], ctx[1], True)) if src.startswith('${', i) else i + 1)
		return min(n, i + 1)
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`LayeredCommentProjector.build_line_maps()`
	def __scan_markup(self, src: str, is_html: bool) -> list[tuple[int, int]]:
		out, i, n = ([], 0, len(src))
		while i < n:
			if src.startswith(('<!--', '<![CDATA['), i):
				is_c = src.startswith('<!--', i)
				s0, i = (i, n if 0 > (e := CommentScanners.scan_block_comment(src, i, '<!--' if is_c else '<![CDATA[', '-->' if is_c else ']]>')) else e)
				out.append((s0, i)) if is_c else None
			else:
				i = self.__scan_tag(src, i, is_html, out) if '<' == src[i] and i + 1 < n and (src[i + 1].isalpha() or src[i + 1] in '!?/') else i + 1
		return out
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`LayeredCommentProjector.__extract_php()`
	def __scan_php_block(self, pos: int, out: list[tuple[int, int, bool]]) -> int:
		src, i, n = (self.__src, pos, len(self.__src))
		while i < n and (not src.startswith('?>', i)):
			ch = src[i]
			if src.startswith(('//', '/*'), i) or ('#' == ch and (not src.startswith('#[', i))):
				s0, i = (i, n if 0 > (e := CommentScanners.scan_block_comment(src, i, '/*', '*/') if src.startswith('/*', i) else CommentScanners.scan_line_comment(src, i, stop_tag='?>')) else e)
				out.append((s0, i, True))
			elif src.startswith('<<<', i):
				i = max(i + 1, self.__scan_php_heredoc(i))
			else:
				i = (n if 0 > (e := CommentScanners.scan_quoted(src, i, ch, backslash=True)) else e) if ch in ("'", '"', '`') else i + 1
		return i + 2 * int(src.startswith('?>', i))
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`LayeredCommentProjector.__scan_php_block()`
	def __scan_php_heredoc(self, pos: int) -> int:
		src, std, m = (self.__src, CommentScanners.scan_heredoc(self.__src, pos, php=True), self.__HEREDOC_TAG_RE.match(self.__src, pos))
		nl = -1 if None is m else src.find('\n', m.end())
		r, i, lim, tag = (std, nl + 1, std if 0 <= std else len(src), '' if None is m else (m.group(1) or m.group(2) or m.group(3)))
		while 0 <= nl and i < lim:
			le = lim if -1 == (nxt := src.find('\n', i, lim)) else nxt
			st = src[i:le].lstrip(' \t')
			if st.startswith(tag) and (len(st) == len(tag) or not (st[len(tag)].isalnum() or '_' == st[len(tag)])):
				r = i + len(src[i:le]) - len(st) + len(tag)
				break
			i = le + 1
		return r
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`LayeredCommentProjector.__scan_markup()`
	def __scan_tag(self, src: str, pos: int, is_html: bool, out: list[tuple[int, int]]) -> int:
		i, n = (pos + 1, len(src))
		while i < n and '>' != src[i]:
			i = (n if 0 > (e := CommentScanners.scan_quoted(src, i, src[i], backslash=False)) else e) if src[i] in ("'", '"') else i + 1
		oe, hdr = (min(n, i + 1), src[pos:min(n, i + 1)])
		m = self.__TAG_NAME_RE.match(hdr) if is_html and (not hdr.rstrip().endswith('/>')) else None
		tl = '' if None is m else m.group(1).lower()
		# 2026-12-29
		# "Align LayeredCommentProjector and CorePatchAnnotationSpecification precision with MagentoCommentDiffSpecification":
		# https://github.com/dmitry-ai/harness/issues/1227
		if tl in ('script', 'style'):
			r = self.__scan_embed(src, hdr, oe, out)
		elif tl in self.__RAWTEXT_TAGS:
			me = None if 'plaintext' == tl else re.search(rf'</{tl}\s*>', src[oe:], re.IGNORECASE)
			r = n if None is me else oe + me.end()
		else:
			r = oe
		return r
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`LayeredCommentProjector.build_line_maps()`
	# @used-by :meth:`LayeredCommentProjector.supports_comments()`
	@classmethod
	def __detect_mode(cls, rel_path: str, src: str) -> str | None:
		p = Path(str(rel_path or '').replace('\\', '/'))
		ext, name = (p.suffix.lower(), p.name.lower())
		return cls.__EXT_MODES[ext] if ext in cls.__EXT_MODES else ('hash' if name in cls.__HASH_NAMES else (('php' if cls.__PHP_OPEN_RE.search(src[:512]) else ('hash' if src.startswith('#!') else None)) if not ext else None))
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`Df.Apps.Magento.Aspect.CorePatchAnnotationSpecification.CorePatchAnnotationSpecification.__audit_unmatched_or_added()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.CorePatchAnnotationSpecification.CorePatchAnnotationSpecification.__check_hunks()`
	# @used-by tests/121–140/127.py::T127::t1
	# @used-by tests/81–100/100.py::T100::t16
	# @used-by tests/81–100/100.py::T100::t19
	# @used-by tests/81–100/100.py::T100::t7
	# @used-by tests/81–100/100.py::T100::t8
	@classmethod
	def build_line_maps(cls, rel_path: str, text: str) -> tuple[list[str], list[str]]:
		src = str(text or '').replace('\r\n', '\n').replace('\r', '\n')
		mode, obj, raw_s = (cls.__detect_mode(rel_path, src), cls(src), [])
		if 'php' == mode:
			host, chunks, pspans = obj.__extract_php()
			spans = sorted((*pspans, *obj.__project_host(obj.__scan_markup(host, True), chunks)))
		else:
			if mode in ('html', 'xml'):
				raw_s = obj.__scan_markup(src, 'html' == mode)
			elif mode in cls.__C_PFXS:
				obj.__scan_css(src, cls.__C_PFXS[mode], 0, raw_s)
			elif 'js' == mode:
				obj.__scan_js(src, 0, (0, raw_s, False))
			elif mode in ('hash', 'ini'):
				raw_s = obj.__scan_hash('ini' == mode)
			spans = [(s, e, True) for s, e in raw_s]
		return obj.__emit_line_maps(spans)
	# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
	# @used-by :meth:`Df.Apps.Magento.Aspect.CorePatchAnnotationSpecification.CorePatchAnnotationSpecification.__is_comment_incapable()`
	# @used-by tests/81–100/100.py::T100::t18
	@classmethod
	def supports_comments(cls, rel_path: str, text: str) -> bool:
		return None is not cls.__detect_mode(rel_path, str(text or ''))