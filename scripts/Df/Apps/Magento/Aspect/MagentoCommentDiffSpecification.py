# 2026-12-28 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable
from html.parser import HTMLParser
from itertools import accumulate
from pathlib import Path
from xml.parsers import expat
import difflib
import json
import re
import subprocess
# 2026-12-28
# "Permit verified Magento clean-core restoration across boundary guards":
# https://github.com/dmitry-ai/harness/issues/1147
class MagentoCommentDiffSpecification:
	__INI_NAMES = frozenset({'.editorconfig', '.user.ini'})
	__PHP_OUT_TOKS = frozenset({'T_ECHO', 'T_INCLUDE', 'T_INCLUDE_ONCE', 'T_OPEN_TAG_WITH_ECHO', 'T_PRINT', 'T_REQUIRE', 'T_REQUIRE_ONCE'})
	# 2026-12-30
	# "Extract MagentoCommentDiffSpecification tokenizer PHP blob into comment_diff_tokenize.php":
	# https://github.com/dmitry-ai/harness/issues/1358
	# 2027-01-01
	# "Refactor PHP lexer helper scripts into one-class PascalCase commands":
	# https://github.com/dmitry-ai/harness/issues/1644
	__PHP_TOKENIZE_SCRIPT = (Path(__file__).resolve().parents[1] / 'Php/CommentDiffTokenizer.php').resolve()
	__RAWTEXT_TAGS = frozenset({'iframe', 'noembed', 'noframes', 'noscript', 'plaintext', 'script', 'style', 'textarea', 'title', 'xmp'})
	__VOID_TAGS = frozenset({'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'source', 'track', 'wbr'})
	__NO_SELF_END = __RAWTEXT_TAGS | __VOID_TAGS | {'pre'}
	# 2026-12-28
	# "Permit verified Magento clean-core restoration across boundary guards":
	# https://github.com/dmitry-ai/harness/issues/1147
	# @used-by :meth:`MagentoCommentDiffSpecification.__strip_html_bytes()`
	@classmethod
	def __html_spans(cls, s: str) -> list[tuple[int, int, bool]] | None:
		offs, p = ([0, *accumulate(map(len, s.splitlines(keepends=True)))], HTMLParser(convert_charrefs=False))
		st = {'dyn': bool(re.search(r'</?[^\s>/]*[\x00\x01]', s)), 'evts': [], 'pre': 0, 'raw': '', 'unsafe': False}
		cls.__wire_html(p, s, offs, st)
		p.feed(s)
		st['unsafe'] = st['unsafe'] or bool(p.rawdata)
		p.close()
		return None if st['unsafe'] else cls.__mark_inter_tag(st['evts'])
	# 2026-12-28
	# "Permit verified Magento clean-core restoration across boundary guards":
	# https://github.com/dmitry-ai/harness/issues/1147
	# @used-by :meth:`MagentoCommentDiffSpecification.is_comment_only()`
	@classmethod
	def __is_line_format_ok(cls, fmt: tuple[str, str], base: str, raw_text: str) -> bool:
		b_l, r_l = (base.replace('\r\n', '\n').replace('\r', '\n').split('\n'), raw_text.replace('\r\n', '\n').replace('\r', '\n').split('\n'))
		pfxs = (';',) if '.ini' == fmt[0] or '.user.ini' == fmt[1] else (('#', ';') if '.editorconfig' == fmt[1] else ('#',))
		ops = [op for op in difflib.SequenceMatcher(None, b_l, r_l, autojunk=False).get_opcodes() if 'equal' != op[0]]
		cmt_only = all((all((ln.lstrip(' \t').startswith(pfxs) for ln in (*b_l[i1:i2], *r_l[j1:j2]))) for _, i1, i2, j1, j2 in ops))
		if not cmt_only:
			r = False
		elif fmt[0] in ('.yaml', '.yml'):
			r = cls.__yaml_equal(base, raw_text)
		else:
			r = all(((i1 == i2 or cls.__line_ctx_safe(fmt, b_l, (i1, i2))) and (j1 == j2 or cls.__line_ctx_safe(fmt, r_l, (j1, j2))) for _, i1, i2, j1, j2 in ops))
		return r
	# 2026-12-28
	# "Permit verified Magento clean-core restoration across boundary guards":
	# https://github.com/dmitry-ai/harness/issues/1147
	# @used-by :meth:`MagentoCommentDiffSpecification.__is_line_format_ok()`
	@classmethod
	def __line_ctx_safe(cls, fmt: tuple[str, str], lines: list[str], span: tuple[int, int]) -> bool:
		ext, name = fmt
		if '.ini' == ext or name in cls.__INI_NAMES:
			is_ec = '.editorconfig' == name
			pfxs = ('#', ';') if is_ec else (';',)
			r = not any((cls.__ini_quote_open(ln, is_ec) for ln in lines[:span[0]] if not ln.lstrip(' \t').startswith(pfxs)))
		else:
			r = '.htaccess' != name or ((0 == span[0] or (not lines[span[0] - 1].endswith('\\'))) and (not any((ln.endswith('\\') for ln in lines[span[0]:span[1]]))))
		return r
	# 2026-12-28
	# "Permit verified Magento clean-core restoration across boundary guards":
	# https://github.com/dmitry-ai/harness/issues/1147
	# @used-by :meth:`MagentoCommentDiffSpecification.__html_spans()`
	# @used-by :meth:`MagentoCommentDiffSpecification.__strip_xml()`
	@staticmethod
	def __mark_inter_tag(evts: list[tuple[str, int, int]]) -> list[tuple[int, int, bool]]:
		return [(cs, ce, 'text' != next((evts[j][0] for j in range(i - 1, -1, -1) if 'cmt' != evts[j][0]), 'bof') and 'text' != next((evts[j][0] for j in range(i + 1, len(evts)) if 'cmt' != evts[j][0]), 'eof') and ('start', 'end') != (next((evts[j][0] for j in range(i - 1, -1, -1) if 'cmt' != evts[j][0]), 'bof'), next((evts[j][0] for j in range(i + 1, len(evts)) if 'cmt' != evts[j][0]), 'eof'))) for i, (k, cs, ce) in enumerate(evts) if 'cmt' == k]
	# 2026-12-28
	# "Permit verified Magento clean-core restoration across boundary guards":
	# https://github.com/dmitry-ai/harness/issues/1147
	# @used-by :meth:`MagentoCommentDiffSpecification.__wire_html()`
	@staticmethod
	def __on_html_data(d: str, st: dict) -> None:
		st['unsafe'], st['dyn'] = (st['unsafe'] or ('script' == st['raw'] and '<!--' in d), st['dyn'] or '\x01' in d)
		st['evts'].append(('text', 0, 0)) if d.strip(' \t\r\n\x00\x01') else (st['evts'].append(('decl', 0, 0)) if '\x00' in d else None)
	# 2026-12-28
	# "Permit verified Magento clean-core restoration across boundary guards":
	# https://github.com/dmitry-ai/harness/issues/1147
	# @used-by :meth:`MagentoCommentDiffSpecification.__strip_php_pair()`
	@classmethod
	def __parse_php_tokens(cls, raw: bytes, toks: list[tuple[str, int, int]], cfg: tuple[int, bool]) -> tuple[tuple[tuple[str, bytes], ...], bytes] | None:
		php_t, host_p, has_html, halted, idx, ok = ([], [], False, False, 0, True)
		while idx < len(toks):
			nm, pos, ln = toks[idx]
			if 'T_INLINE_HTML' == nm:
				raw_seg = (not cfg[1]) or halted or idx < cfg[0]
				php_t.append((nm, raw[pos:pos + ln])) if raw_seg else host_p.append(raw[pos:pos + ln])
				has_html, idx = (has_html or (not raw_seg), idx + 1)
			elif nm in ('T_OPEN_TAG', 'T_OPEN_TAG_WITH_ECHO'):
				idx, blk_halt = cls.__push_php_block(raw, toks, idx, (php_t, host_p, idx > cfg[0]))
				halted = halted or blk_halt
			else:
				ok = False
				break
		host_n = cls.__strip_html_bytes(b''.join(host_p)) if ok and has_html else b''.join(host_p)
		return (tuple(php_t), host_n) if ok and None is not host_n else None
	# 2026-12-28
	# "Permit verified Magento clean-core restoration across boundary guards":
	# https://github.com/dmitry-ai/harness/issues/1147
	# @used-by :meth:`MagentoCommentDiffSpecification.__parse_php_tokens()`
	@classmethod
	def __push_php_block(cls, raw: bytes, toks: list[tuple[str, int, int]], idx: int, out: tuple[list[tuple[str, bytes]], list[bytes], bool]) -> tuple[int, bool]:
		end = next((j + 1 for j in range(idx + 1, len(toks)) if 'T_CLOSE_TAG' == toks[j][0]), len(toks))
		blk = toks[idx:end]
		(nm, pos, ln), closed = (blk[0], 'T_CLOSE_TAG' == blk[-1][0])
		inner = blk[1:-1 if closed else None]
		if not (out[2] and closed and 'T_OPEN_TAG' == nm and bool(inner) and all((t[0] in ('T_COMMENT', 'T_WHITESPACE') for t in inner)) and any(('T_COMMENT' == t[0] for t in inner))):
			out[0].append(('T_OPEN_TAG', b'<?php') if 'T_OPEN_TAG' == nm else (nm, raw[pos:pos + ln]))
			out[0].extend(((tn, raw[tp:tp + tl]) for tn, tp, tl in blk[1:] if tn not in ('T_COMMENT', 'T_WHITESPACE')))
			is_out = nm in cls.__PHP_OUT_TOKS or any((tn in cls.__PHP_OUT_TOKS or (tn in ('T_CONSTANT_ENCAPSED_STRING', 'T_ENCAPSED_AND_WHITESPACE') and b'<' in raw[tp:tp + tl]) for tn, tp, tl in blk[1:]))
			out[1].append((b'\x01' if is_out else b'\x00') + (b'\n' if closed and raw[blk[-1][1]:blk[-1][1] + blk[-1][2]].endswith(b'\n') else b''))
		return (end, any(('T_HALT_COMPILER' == t[0] for t in blk)))
	# 2026-12-28
	# "Permit verified Magento clean-core restoration across boundary guards":
	# https://github.com/dmitry-ai/harness/issues/1147
	# @used-by :meth:`MagentoCommentDiffSpecification.__strip_php_pair()`
	@classmethod
	def __run_php_tokenize(cls, pair: tuple[str, str]) -> list[list[tuple[str, int, int]]] | None:
		r: list[list[tuple[str, int, int]]] | None = None
		try:
			# 2026-12-30
			# "Extract MagentoCommentDiffSpecification tokenizer PHP blob into comment_diff_tokenize.php":
			# https://github.com/dmitry-ai/harness/issues/1358
			proc = subprocess.run(['php', '-d', 'short_open_tag=0', str(cls.__PHP_TOKENIZE_SCRIPT)], input=json.dumps(list(pair)).encode('utf-8'), capture_output=True, timeout=10, check=False, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
			r = [[(str(n), int(pos), int(ln)) for n, pos, ln in row] for row in data] if 0 == proc.returncode and isinstance((data := json.loads(proc.stdout.decode('utf-8'))), list) and 2 == len(data) else None
		except (OSError, ValueError, subprocess.SubprocessError):
			r = None
		return r
	# 2026-12-28
	# "Permit verified Magento clean-core restoration across boundary guards":
	# https://github.com/dmitry-ai/harness/issues/1147
	# @used-by :meth:`MagentoCommentDiffSpecification.__line_ctx_safe()`
	@staticmethod
	def __ini_quote_open(ln: str, allow_hash: bool) -> bool:
		i, n, cur, cmt = (0, len(ln), '', (';', '#') if allow_hash else (';',))
		while i < n:
			ch = ln[i]
			if (not cur) and ch in cmt:
				break
			if cur and '"' == cur and '\\' == ch:
				i += 2
			elif cur:
				cur, i = (cur * int(cur != ch), i + 1)
			elif ch in ("'", '"'):
				cur, i = (ch, i + 1)
			else:
				i += 1
		return bool(cur)
	# 2026-12-28
	# "Permit verified Magento clean-core restoration across boundary guards":
	# https://github.com/dmitry-ai/harness/issues/1147
	# @used-by :meth:`MagentoCommentDiffSpecification.__strip_html_bytes()`
	# @used-by :meth:`MagentoCommentDiffSpecification.__strip_xml()`
	@staticmethod
	def __slice_markup_spans(raw: bytes, spans: list[tuple[int, int, bool]]) -> bytes:
		out, pos, n = ([], 0, len(raw))
		for cs, ce, drop_ln in spans:
			if drop_ln:
				ls, le = (raw.rfind(b'\n', 0, cs) + 1, n if -1 == (nl := raw.find(b'\n', ce)) else nl)
				cs, ce = (ls, min(n, le + 1)) if (not raw[ls:cs].strip(b' \t')) and (not raw[ce:le].strip(b' \t')) else (cs, ce)
			out.append(raw[pos:cs]) if cs > pos else None
			pos = max(pos, ce)
		return b''.join((*out, raw[pos:]))
	# 2026-12-28
	# "Permit verified Magento clean-core restoration across boundary guards":
	# https://github.com/dmitry-ai/harness/issues/1147
	# @used-by :meth:`MagentoCommentDiffSpecification.__parse_php_tokens()`
	# @used-by :meth:`MagentoCommentDiffSpecification.is_comment_only()`
	@classmethod
	def __strip_html_bytes(cls, raw: bytes) -> bytes | None:
		try:
			s, spans = (dec := raw.decode('utf-8'), cls.__html_spans(dec))
		except UnicodeDecodeError:
			s, spans = ('', None)
		return None if None is spans else cls.__slice_markup_spans(raw, [(len(s[:a].encode('utf-8')), len(s[:b].encode('utf-8')), dl) for a, b, dl in spans])
	# 2026-12-28
	# "Permit verified Magento clean-core restoration across boundary guards":
	# https://github.com/dmitry-ai/harness/issues/1147
	# @used-by :meth:`MagentoCommentDiffSpecification.is_comment_only()`
	@classmethod
	def __strip_php_pair(cls, base: str, raw_text: str, php_runner: Callable[[tuple[str, str]], list[list[tuple[str, int, int]]] | None] | None, *, is_phtml: bool) -> bool:
		b_s, r_s = (base.replace('\r\n', '\n').replace('\r', '\n'), raw_text.replace('\r\n', '\n').replace('\r', '\n'))
		toks = (php_runner if None is not php_runner else cls.__run_php_tokenize)((b_s, r_s))
		sb, sr = (cls.__parse_php_tokens(b_s.encode('utf-8'), toks[0], (max((i for i, t in enumerate(toks[0]) if t[0] in ('T_DECLARE', 'T_NAMESPACE')), default=-1), is_phtml)), cls.__parse_php_tokens(r_s.encode('utf-8'), toks[1], (max((i for i, t in enumerate(toks[1]) if t[0] in ('T_DECLARE', 'T_NAMESPACE')), default=-1), is_phtml))) if None is not toks and 2 == len(toks) else (None, None)
		return None is not sb and sb == sr
	# 2026-12-28
	# "Permit verified Magento clean-core restoration across boundary guards":
	# https://github.com/dmitry-ai/harness/issues/1147
	# @used-by :meth:`MagentoCommentDiffSpecification.is_comment_only()`
	@classmethod
	def __strip_xml(cls, text: str) -> bytes | None:
		raw, p, st = (text.replace('\r\n', '\n').replace('\r', '\n').encode('utf-8'), expat.ParserCreate('utf-8'), {'dtd': False, 'evts': [], 'ok': True})
		# @used-by :meth:`MagentoCommentDiffSpecification.__strip_xml()`
		def _cmt(data: str) -> None:
			if not st['dtd']:
				pos, tok = (p.CurrentByteIndex, b'<!--' + data.encode('utf-8') + b'-->')
				st['evts'].append(('cmt', pos, pos + len(tok))) if raw[pos:pos + len(tok)] == tok else st.__setitem__('ok', False)
		p.StartDoctypeDeclHandler, p.EndDoctypeDeclHandler, p.CommentHandler, p.StartElementHandler, p.EndElementHandler = (lambda *_a: st.__setitem__('dtd', True), lambda: st.__setitem__('dtd', False), _cmt, lambda *_a: st['evts'].append(('start', 0, 0)), lambda *_a: st['evts'].append(('end', 0, 0)))
		p.CharacterDataHandler, p.StartCdataSectionHandler, p.XmlDeclHandler, p.ProcessingInstructionHandler = (lambda d: st['evts'].append(('text', 0, 0)) if d.strip() else None, lambda: st['evts'].append(('text', 0, 0)), lambda *_a: st['evts'].append(('decl', 0, 0)), lambda *_a: st['evts'].append(('decl', 0, 0)))
		try:
			p.Parse(raw, True)
			r: bytes | None = cls.__slice_markup_spans(raw, cls.__mark_inter_tag(st['evts'])) if st['ok'] else None
		except expat.ExpatError:
			r = None
		return r
	# 2026-12-28
	# "Permit verified Magento clean-core restoration across boundary guards":
	# https://github.com/dmitry-ai/harness/issues/1147
	# @used-by :meth:`MagentoCommentDiffSpecification.__html_spans()`
	@classmethod
	def __wire_html(cls, p: HTMLParser, s: str, offs: list[int], st: dict) -> None:
		# @used-by :meth:`MagentoCommentDiffSpecification.__wire_html()`
		def _start(tag: str, _attrs: list) -> None:
			tl, raw_t = (tag.lower(), p.get_starttag_text() or '')
			bad_d = ('\x00' in raw_t or '\x01' in raw_t) and None is re.fullmatch(r'<[A-Za-z][^\s/>=\x00\x01]*(?:\s+[^\s/>="\'\x00\x01]+(?:\s*=\s*(?:"[^"]*"|\'[^\']*\'|[^\s>"\'`<\x00\x01]+))?)*\s*/?>', raw_t)
			st['dyn'], st['raw'], st['pre'] = (st['dyn'] or bad_d, tl if (not st['raw']) and tl in cls.__RAWTEXT_TAGS else st['raw'], st['pre'] + int('pre' == tl))
			st['evts'].append((('start', 'decl')[tl in cls.__VOID_TAGS], 0, 0))
		# @used-by :meth:`MagentoCommentDiffSpecification.__wire_html()`
		def _cmt(data: str) -> None:
			if 'script' == st['raw']:
				st['unsafe'] = True
			elif (not st['raw']) and (not st['pre']) and (not st['dyn']):
				pos, tok = (offs[p.getpos()[0] - 1] + p.getpos()[1], f'<!--{data}-->')
				if (not s.startswith(tok, pos)) or data.startswith(('>', '->')) or '--!>' in data:
					st['unsafe'] = True
				elif '\x00' not in data and '\x01' not in data and None is re.match(r'^\s*(?:/?ko(?:\s|$)|\[)', data, re.IGNORECASE):
					st['evts'].append(('cmt', pos, pos + len(tok)))
		p.handle_starttag, p.handle_startendtag, p.handle_endtag, p.handle_comment, p.handle_data = (_start, lambda tag, attrs: (_start(tag, attrs), st['evts'].append(('end', 0, 0)) if tag.lower() not in cls.__NO_SELF_END else None), lambda tag: (st.__setitem__('raw', '' if st['raw'] and 'plaintext' != st['raw'] and tag.lower() == st['raw'] else st['raw']), st.__setitem__('pre', max(0, st['pre'] - int('pre' == tag.lower()))), st['evts'].append(('end', 0, 0))), _cmt, lambda d: cls.__on_html_data(d, st))
	# 2026-12-28
	# "Permit verified Magento clean-core restoration across boundary guards":
	# https://github.com/dmitry-ai/harness/issues/1147
	# @used-by :meth:`MagentoCommentDiffSpecification.__is_line_format_ok()`
	@classmethod
	def __yaml_equal(cls, base: str, raw_text: str) -> bool:
		try:
			import yaml
			r = cls.__typed_eq(list(yaml.safe_load_all(base)), list(yaml.safe_load_all(raw_text)))
		except Exception:
			r = False
		return r
	# 2026-12-28
	# "Permit verified Magento clean-core restoration across boundary guards":
	# https://github.com/dmitry-ai/harness/issues/1147
	# @used-by :meth:`MagentoCommentDiffSpecification.__yaml_equal()`
	@classmethod
	def __typed_eq(cls, a: object, b: object) -> bool:
		if type(a) is not type(b):
			r = False
		elif isinstance(a, dict):
			r = len(a) == len(b) and all((k in b and cls.__typed_eq(v, b[k]) for k, v in a.items()))
		elif isinstance(a, (list, tuple)):
			r = len(a) == len(b) and all((cls.__typed_eq(x, y) for x, y in zip(a, b)))
		else:
			r = a == b
		return r
	# 2026-12-28
	# "Permit verified Magento clean-core restoration across boundary guards":
	# https://github.com/dmitry-ai/harness/issues/1147
	# @used-by :meth:`Df.Apps.Magento.Aspect.CorePatchAnnotationSpecification.CorePatchAnnotationSpecification.__check_hunks()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.ForeignVendorPatchCheck.ForeignVendorPatchCheck.__is_comment_only_whitelisted()`
	# @used-by tests/121–140/125.py::T125::t10
	# @used-by tests/121–140/125.py::T125::t11
	# @used-by tests/121–140/125.py::T125::t12
	# @used-by tests/121–140/125.py::T125::t14
	# @used-by tests/121–140/125.py::T125::t15
	# @used-by tests/121–140/125.py::T125::t16
	# @used-by tests/121–140/125.py::T125::t17
	# @used-by tests/121–140/125.py::T125::t7
	# @used-by tests/121–140/125.py::T125::t8
	# @used-by tests/121–140/125.py::T125::t9
	# @used-by tests/161–180/176.py::T176::t1
	# @used-by tests/161–180/176.py::T176::t2
	@classmethod
	def is_comment_only(cls, rel: str, base: str, raw_text: str, *, php_runner: Callable[[tuple[str, str]], list[list[tuple[str, int, int]]] | None] | None=None) -> bool:
		from Df.Harness.Tdd.CommentDiff import CommentDiff
		ext, name = (Path(rel).suffix.lower(), Path(rel).name.lower())
		if ext in ('.php', '.phtml'):
			r = cls.__strip_php_pair(base, raw_text, php_runner, is_phtml='.phtml' == ext)
		elif ext in ('.svg', '.xml', '.xsd', '.xsl', '.xslt', '.htm', '.html', '.xhtml'):
			fn = cls.__strip_xml if ext in ('.svg', '.xml', '.xsd', '.xsl', '.xslt') else (lambda t: cls.__strip_html_bytes(t.replace('\r\n', '\n').replace('\r', '\n').encode('utf-8')))
			sb, sr = (fn(base), fn(raw_text))
			r = None is not sb and sb == sr
		elif ext in ('.ini', '.yaml', '.yml') or name in ('.editorconfig', '.htaccess', '.user.ini', 'robots.txt'):
			r = cls.__is_line_format_ok((ext, name), base, raw_text)
		else:
			lb, lr = (CommentDiff.detect_language(rel, content=base), CommentDiff.detect_language(rel, content=raw_text))
			r = cls.__strip_php_pair(base, raw_text, php_runner, is_phtml=False) if 'php' == lb == lr else (None is not lb and lb == lr and CommentDiff(rel, base, raw_text).classify() in ('comment_only', 'unchanged'))
		return r