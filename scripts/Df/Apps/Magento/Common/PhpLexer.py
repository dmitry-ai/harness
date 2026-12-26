# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Sequence
# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
class PhpLexer:
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`PhpLexer.__next_token()`
	@staticmethod
	def __is_ident_start(ch: str) -> bool:
		return ch.isalpha() or '_' == ch or 128 <= ord(ch)
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`PhpLexer.tokenize()`
	@classmethod
	def __lex_segment(cls, src: str, i: int, n: int, out: list[tuple[str, str]]) -> tuple[int, bool]:
		incomplete = False
		while i < n:
			if '?>' == src[i:i + 2]:
				i += 2
				break
			tok, nxt, bad = cls.__next_token(src, i, n)
			if bad:
				incomplete, i = (True, n)
				break
			if None is not tok:
				out.append(tok)
			i = nxt
		return (i, incomplete)
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`PhpLexer.__lex_segment()`
	@classmethod
	def __next_token(cls, src: str, i: int, n: int) -> tuple[tuple[str, str] | None, int, bool]:
		ch = src[i]
		if ch.isspace():
			r: tuple[tuple[str, str] | None, int, bool] = (None, i + 1, False)
		elif '#[' == src[i:i + 2]:
			r = (('ATTR', '#['), i + 2, False)
		elif '//' == src[i:i + 2] or '#' == ch:
			r = (None, cls.__skip_line_comment(src, i), False)
		elif '/*' == src[i:i + 2]:
			r = cls.__scan_block_comment(src, i)
		elif ch in ("'", '"'):
			r = cls.__scan_quoted(src, i, n)
		elif '<<<' == src[i:i + 3]:
			r = cls.__scan_heredoc(src, i, n)
		elif '$' == ch or cls.__is_ident_start(ch) or ch.isdigit():
			r = cls.__scan_word(src, i, n)
		else:
			r = cls.__scan_punct(src, i)
		return r
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`PhpLexer.__next_token()`
	@staticmethod
	def __scan_block_comment(src: str, i: int) -> tuple[tuple[str, str] | None, int, bool]:
		end = src.find('*/', i + 2)
		if -1 == end:
			r: tuple[tuple[str, str] | None, int, bool] = (None, len(src), True)
		else:
			raw = src[i:end + 2]
			tok = ('DOC', raw) if raw.startswith('/**') and 4 < len(raw) else None
			r = (tok, end + 2, False)
		return r
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`PhpLexer.__next_token()`
	@staticmethod
	def __scan_heredoc(src: str, i: int, n: int) -> tuple[tuple[str, str] | None, int, bool]:
		nl = src.find('\n', i + 3)
		label = src[i + 3:nl].strip().strip('\'"') if -1 != nl else ''
		if not label or (not label.replace('_', '').isalnum()):
			r: tuple[tuple[str, str] | None, int, bool] = (('OP', '<<<'), i + 3, False)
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
			r = (('STR', src[i:found]), found, False) if -1 != found else (None, n, True)
		return r
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`PhpLexer.__next_token()`
	@staticmethod
	def __scan_punct(src: str, i: int) -> tuple[tuple[str, str], int, bool]:
		if '...' == src[i:i + 3]:
			r = (('OP', '...'), i + 3, False)
		elif src[i:i + 2] in ('::', '->', '=>', '??'):
			r = (('OP', src[i:i + 2]), i + 2, False)
		elif '\\' == src[i]:
			r = (('NS', '\\'), i + 1, False)
		else:
			r = (('OP', src[i]), i + 1, False)
		return r
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`PhpLexer.__next_token()`
	@staticmethod
	def __scan_quoted(src: str, i: int, n: int) -> tuple[tuple[str, str] | None, int, bool]:
		q, j, closed = (src[i], i + 1, False)
		while j < n:
			if '\\' == src[j] and j + 1 < n:
				j += 2
			elif q == src[j]:
				j += 1
				closed = True
				break
			else:
				j += 1
		return (('STR', src[i:j]), j, False) if closed else (None, n, True)
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`PhpLexer.__next_token()`
	@staticmethod
	def __scan_word(src: str, i: int, n: int) -> tuple[tuple[str, str], int, bool]:
		j = i + 1
		if src[i].isdigit():
			while j < n and (src[j].isalnum() or src[j] in ('.', '_')):
				j += 1
			r = (('NUM', src[i:j]), j, False)
		else:
			while j < n and (src[j].isalnum() or '_' == src[j] or 128 <= ord(src[j])):
				j += 1
			r = (('VAR' if '$' == src[i] else 'ID', src[i:j]), j, False)
		return r
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`PhpLexer.__next_token()`
	@staticmethod
	def __skip_line_comment(src: str, i: int) -> int:
		nl, close = (src.find('\n', i), src.find('?>', i))
		if -1 != close and (-1 == nl or close < nl):
			r = close
		else:
			r = len(src) if -1 == nl else nl + 1
		return r
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`Df.Apps.Magento.Common.PhpAstAbiExtractor.PhpAstAbiExtractor.__parse_method()`
	# @used-by :meth:`Df.Apps.Magento.Common.PhpAstAbiExtractor.PhpAstAbiExtractor.__try_parse_type()`
	@staticmethod
	def normalize_docblock(raw: str) -> str:
		lines = []
		for ln in raw.replace('\r\n', '\n').replace('\r', '\n').splitlines():
			s = ln.strip().removeprefix('/**').removesuffix('*/').strip().lstrip('*').strip()
			if s:
				lines.append(' '.join(s.split()))
		return '\n'.join(lines)
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`Df.Apps.Magento.Common.PhpAstAbiExtractor.PhpAstAbiExtractor.__parse_one_param()`
	@classmethod
	def peel_param_prefix(cls, pre_raw: Sequence[tuple[str, str]]) -> tuple[str, bool, bool]:
		pre = cls.strip_attrs(pre_raw)
		variadic = bool(pre) and '...' == pre[-1][1]
		if variadic:
			pre.pop()
		by_ref = bool(pre) and '&' == pre[-1][1]
		if by_ref:
			pre.pop()
		return (''.join((v for tk, v in pre if tk in ('ID', 'NS', 'OP'))), by_ref, variadic)
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`Df.Apps.Magento.Common.PhpAstAbiExtractor.PhpAstAbiExtractor.__collect_modifiers()`
	# @used-by :meth:`Df.Apps.Magento.Common.PhpAstAbiExtractor.PhpAstAbiExtractor.__consume_trait_use()`
	# @used-by :meth:`Df.Apps.Magento.Common.PhpAstAbiExtractor.PhpAstAbiExtractor.__parse_method()`
	# @used-by :meth:`Df.Apps.Magento.Common.PhpAstAbiExtractor.PhpAstAbiExtractor.__parse_tokens()`
	# @used-by :meth:`Df.Apps.Magento.Common.PhpAstAbiExtractor.PhpAstAbiExtractor.__skip_member_stmt()`
	# @used-by :meth:`Df.Apps.Magento.Common.PhpAstAbiExtractor.PhpAstAbiExtractor.__skip_method_body()`
	# @used-by :meth:`PhpLexer.strip_attrs()`
	@staticmethod
	def skip_balanced(toks: Sequence[tuple[str, str]], i: int, open_ch: str, close_ch: str) -> int:
		depth = 1
		while i < len(toks) and 0 < depth:
			v = toks[i][1]
			if open_ch == v or ('[' == open_ch and '#[' == v):
				depth += 1
			elif close_ch == v:
				depth -= 1
			i += 1
		return i if 0 == depth else len(toks) + 1
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`Df.Apps.Magento.Common.PhpAstAbiExtractor.PhpAstAbiExtractor.__parse_method()`
	@staticmethod
	def split_comma_groups(toks: Sequence[tuple[str, str]]) -> list[list[tuple[str, str]]]:
		parts, cur, depth = ([], [], 0)
		for tok in toks:
			v = tok[1]
			if v in ('(', '[', '{', '#['):
				depth += 1
				cur.append(tok)
			elif v in (')', ']', '}'):
				depth = max(0, depth - 1)
				cur.append(tok)
			elif 0 == depth and ',' == v:
				if cur:
					parts.append(cur)
					cur = []
			else:
				cur.append(tok)
		if cur:
			parts.append(cur)
		return parts
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`PhpLexer.peel_param_prefix()`
	@classmethod
	def strip_attrs(cls, toks: Sequence[tuple[str, str]]) -> list[tuple[str, str]]:
		out: list[tuple[str, str]] = []
		i = 0
		while i < len(toks):
			if 'DOC' == toks[i][0]:
				i += 1
			elif 'ATTR' == toks[i][0]:
				i = cls.skip_balanced(toks, i + 1, '[', ']')
			else:
				out.append(toks[i])
				i += 1
		return out
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`Df.Apps.Magento.Common.PhpAstAbiExtractor.PhpAstAbiExtractor.extract_abi()`
	@classmethod
	def tokenize(cls, source: str) -> tuple[list[tuple[str, str]], bool]:
		src = str(source or '').replace('\r\n', '\n').replace('\r', '\n')
		out: list[tuple[str, str]] = []
		i, n, bad = (0, len(src), False)
		while i < n:
			open_pos = src.find('<?', i)
			if -1 == open_pos:
				break
			tag = src[open_pos:open_pos + 5].lower()
			if '<?php' == tag and (open_pos + 5 == n or src[open_pos + 5].isspace()):
				i, seg_bad = cls.__lex_segment(src, open_pos + 5, n, out)
			elif '<?=' == src[open_pos:open_pos + 3]:
				i, seg_bad = cls.__lex_segment(src, open_pos + 3, n, out)
			else:
				i, seg_bad = (open_pos + 2, False)
			bad = bad or seg_bad
		return (out, bad)