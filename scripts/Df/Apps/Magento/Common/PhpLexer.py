# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Sequence
# 2026-12-30
# "Extract PhpLexer tokenizer PHP blob into lexer_tokenize.php":
# https://github.com/dmitry-ai/harness/issues/1365
from pathlib import Path
from typing import Any
import json
import subprocess
# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
class PhpLexer:
	# 2026-12-30
	# "Extract PhpLexer tokenizer PHP blob into lexer_tokenize.php":
	# https://github.com/dmitry-ai/harness/issues/1365
	# 2027-01-01
	# "Refactor lexer_tokenize.php into LexerTokenizer class":
	# https://github.com/dmitry-ai/harness/issues/1648
	__LEXER_SCRIPT = (Path(__file__).resolve().parents[1] / 'Php/LexerTokenizer.php').resolve()
	# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
	# @used-by :meth:`PhpLexer.from_php_tokens()`
	@staticmethod
	def __append_php_name(out: list[tuple[str, str]], text: str) -> None:
		parts = text.split('\\')
		for idx, seg in enumerate(parts):
			if 0 < idx:
				out.append(('NS', '\\'))
			if seg:
				out.append(('ID', seg))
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
	# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
	# @used-by :meth:`PhpLexer.parse_typed_property()`
	@classmethod
	def __scan_stmt_end(cls, toks: Sequence[tuple[str, str]], i: int) -> tuple[int, int]:
		j = i
		while j < len(toks) and toks[j][1] not in (';', '{', '}'):
			j += 1
		nxt = cls.skip_balanced(toks, j + 1, '{', '}') if j < len(toks) and '{' == toks[j][1] else j + 1
		return (j, nxt)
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
	# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
	# @used-by :meth:`Df.Apps.Magento.Common.PhpAstAbiExtractor.PhpAstAbiExtractor.__collect_modifiers()`
	# @used-by :meth:`Df.Apps.Magento.Common.PhpAstAbiExtractor.PhpAstAbiExtractor.__parse_tokens()`
	@classmethod
	def collect_attrs_and_mods(cls, toks: Sequence[tuple[str, str]], i: int, mod_set: frozenset[str]) -> tuple[set[str], str, list[str], int]:
		mods, last_doc, attrs = (set(), '', [])
		while i < len(toks):
			k, v = toks[i]
			if 'DOC' == k:
				last_doc, i = (v, i + 1)
			elif 'ATTR' == k:
				end = cls.skip_balanced(toks, i + 1, '[', ']')
				attrs.append('#[' + ''.join((tv for _, tv in toks[i + 1:min(len(toks), end - 1)])) + ']')
				i = end
			elif 'ID' == k and v.lower() in mod_set:
				mods.add(v.lower())
				i += 1
			else:
				break
		return (mods, last_doc, attrs, i)
	# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
	# @used-by :meth:`PhpLexer.tokenize_via_php_bin()`
	# @used-by tests/21–40/39.py::T39::t4
	# @used-by tests/21–40/39.py::T39::t7
	@classmethod
	def from_php_tokens(cls, raw_tokens: Sequence[tuple[str, str]]) -> list[tuple[str, str]]:
		skip = frozenset({'T_CLOSE_TAG', 'T_COMMENT', 'T_INLINE_HTML', 'T_OPEN_TAG', 'T_OPEN_TAG_WITH_ECHO', 'T_WHITESPACE'})
		fixed = {'T_ATTRIBUTE': ('ATTR', '#['), 'T_CURLY_OPEN': ('OP', '{'), 'T_DOLLAR_OPEN_CURLY_BRACES': ('OP', '{')}
		kmap = {'T_CONSTANT_ENCAPSED_STRING': 'STR', 'T_DNUMBER': 'NUM', 'T_DOC_COMMENT': 'DOC', 'T_LNUMBER': 'NUM', 'T_NS_SEPARATOR': 'NS', 'T_VARIABLE': 'VAR'}
		out: list[tuple[str, str]] = []
		for tname, text in raw_tokens:
			if tname in skip or (not text):
				continue
			if tname in ('T_NAME_FULLY_QUALIFIED', 'T_NAME_QUALIFIED', 'T_NAME_RELATIVE'):
				cls.__append_php_name(out, text)
			elif tname in fixed:
				out.append(fixed[tname])
			elif tname in ('T_ENCAPSED_AND_WHITESPACE', 'T_END_HEREDOC', 'T_START_HEREDOC'):
				out.append(('STR', f'"{text}"'))
			else:
				out.append((kmap.get(tname) or ('ID' if text[0].isalpha() or '_' == text[0] else 'OP'), text))
		return out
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
	# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
	# @used-by :meth:`Df.Apps.Magento.Common.PhpAstAbiExtractor.PhpAstAbiExtractor.__parse_member()`
	@staticmethod
	def parse_enum_case(toks: Sequence[tuple[str, str]], i: int, attrs: Sequence[str]) -> tuple[dict[str, Any] | None, int]:
		name = toks[i][1] if i < len(toks) and 'ID' == toks[i][0] else ''
		j, val_toks = (i + 1 if name else i, [])
		while j < len(toks) and ';' != toks[j][1]:
			val_toks.append(toks[j][1])
			j += 1
		ent = {'attrs': list(attrs), 'name': name, 'value': val_toks} if name else None
		return (ent, j + 1 if j < len(toks) else j)
	# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
	# @used-by :meth:`Df.Apps.Magento.Common.PhpAstAbiExtractor.PhpAstAbiExtractor.__consume_trait_use()`
	@classmethod
	def parse_trait_adaptations(cls, toks: Sequence[tuple[str, str]], i: int) -> tuple[list[str], int]:
		end = cls.skip_balanced(toks, i + 1, '{', '}')
		stmts, cur = ([], [])
		for _, val in toks[i + 1:min(len(toks), end - 1)]:
			if ';' == val:
				if cur:
					stmts.append(' '.join(cur))
					cur = []
			else:
				cur.append(val)
		if cur:
			stmts.append(' '.join(cur))
		return (sorted(stmts), end)
	# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
	# @used-by :meth:`Df.Apps.Magento.Common.PhpAstAbiExtractor.PhpAstAbiExtractor.__parse_member()`
	@classmethod
	def parse_typed_property(cls, toks: Sequence[tuple[str, str]], i: int, mods: set[str], attrs: Sequence[str], resolve_type_fn: Callable[[str], str]) -> tuple[list[dict[str, Any]], int]:
		j, nxt = cls.__scan_stmt_end(toks, i)
		seg = toks[i:j]
		var_idx = next((idx for idx, tk in enumerate(seg) if 'VAR' == tk[0]), -1)
		vis = next((v for v in ('private', 'protected') if v in mods), 'public')
		props: list[dict[str, Any]] = []
		if -1 != var_idx and 'private' != vis:
			ptype = resolve_type_fn(''.join((v for k, v in seg[:var_idx] if k in ('ID', 'NS', 'OP'))))
			base = {'attrs': list(attrs), 'readonly': 'readonly' in mods, 'static': 'static' in mods, 'type': ptype, 'visibility': vis}
			for part in cls.split_comma_groups(seg[var_idx:]):
				if part and 'VAR' == part[0][0]:
					tail = [v for _, v in part[1:]]
					props.append({**base, 'default': tail[tail.index('=') + 1:] if '=' in tail else [], 'name': part[0][1]})
		return (props, nxt)
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`Df.Apps.Magento.Aspect.MagentoModuleMirrorCompatCheck.MagentoModuleMirrorCompatCheck.__check_param_tokens()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.MagentoPhpDocStyleCheck.MagentoPhpDocStyleCheck.__parse_param_types()`
	# @used-by :meth:`Df.Apps.Magento.Common.PhpAstAbiExtractor.PhpAstAbiExtractor.__parse_one_param()`
	# @used-by :meth:`Df.Apps.Magento.Common.PluginSignaturePolicy.PluginSignaturePolicy.__extract_param()`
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
	# @used-by :meth:`Df.Apps.Magento.Aspect.MagentoCodegenFinalCheck.MagentoCodegenFinalCheck.__ctor_violation()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.MagentoCodegenFinalCheck.MagentoCodegenFinalCheck.__parse_class_at()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.MagentoCodegenFinalCheck.MagentoCodegenFinalCheck.__parse_classes()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.MagentoCodegenFinalCheck.MagentoCodegenFinalCheck.__parse_group_use()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.MagentoModuleMirrorCompatCheck.MagentoModuleMirrorCompatCheck.__parse_group_use()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.MagentoModuleMirrorCompatCheck.MagentoModuleMirrorCompatCheck.__scan_func_params()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.MagentoPhpDocStyleCheck.MagentoPhpDocStyleCheck.__toks_assign_facade()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.MagentoPhpDocStyleCheck.MagentoPhpDocStyleCheck.__try_parse_func()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.PhpTestHygieneCheck.PhpTestHygieneCheck.__scope_has_source_grep()`
	# @used-by :meth:`Df.Apps.Magento.Common.CoreHelperCatalog.CoreHelperCatalog.__parse_func()`
	# @used-by :meth:`Df.Apps.Magento.Common.CoreHelperIdiomMatcher.CoreHelperIdiomMatcher.__call_end()`
	# @used-by :meth:`Df.Apps.Magento.Common.PhpAstAbiExtractor.PhpAstAbiExtractor.__parse_method()`
	# @used-by :meth:`Df.Apps.Magento.Common.PhpAstAbiExtractor.PhpAstAbiExtractor.__skip_method_body()`
	# @used-by :meth:`Df.Apps.Magento.Common.PhpTestAnalyzer.PhpTestAnalyzer.__match_stub_assign()`
	# @used-by :meth:`Df.Apps.Magento.Common.PhpTestAnalyzer.PhpTestAnalyzer.__parse_class()`
	# @used-by :meth:`Df.Apps.Magento.Common.PhpTestAnalyzer.PhpTestAnalyzer.__record_method()`
	# @used-by :meth:`Df.Apps.Magento.Common.PhpTestAnalyzer.PhpTestAnalyzer.__step_class_token()`
	# @used-by :meth:`Df.Apps.Magento.Common.PhpTestAnalyzer.PhpTestAnalyzer.strip_anon_classes()`
	# @used-by :meth:`Df.Apps.Magento.Common.WinAdaptationRecipes.WinAdaptationRecipes.__extract_brace_body()`
	# @used-by :meth:`PhpLexer.__scan_stmt_end()`
	# @used-by :meth:`PhpLexer.collect_attrs_and_mods()`
	# @used-by :meth:`PhpLexer.parse_trait_adaptations()`
	# @used-by :meth:`PhpLexer.strip_attrs()`
	@staticmethod
	def skip_balanced(toks: Sequence[tuple[str, str]], i: int, open_ch: str, close_ch: str) -> int:
		depth = 1
		while i < len(toks) and 0 < depth:
			# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
			k, v = toks[i]
			if k in ('ATTR', 'OP'):
				if open_ch == v or ('[' == open_ch and '#[' == v):
					depth += 1
				elif close_ch == v:
					depth -= 1
			i += 1
		return i if 0 == depth else len(toks) + 1
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`Df.Apps.Magento.Aspect.MagentoCodegenFinalCheck.MagentoCodegenFinalCheck.__parse_group_use()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.MagentoModuleMirrorCompatCheck.MagentoModuleMirrorCompatCheck.__check_param_tokens()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.MagentoModuleMirrorCompatCheck.MagentoModuleMirrorCompatCheck.__parse_group_use()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.MagentoPhpDocStyleCheck.MagentoPhpDocStyleCheck.__parse_param_types()`
	# @used-by :meth:`Df.Apps.Magento.Common.PhpAstAbiExtractor.PhpAstAbiExtractor.__parse_method()`
	# @used-by :meth:`Df.Apps.Magento.Common.PluginSignaturePolicy.PluginSignaturePolicy.check_method()`
	# @used-by :meth:`PhpLexer.parse_typed_property()`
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
	# @used-by :meth:`Df.Apps.Magento.Aspect.MagentoModuleMirrorCompatCheck.MagentoModuleMirrorCompatCheck.__check_param_tokens()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.MagentoPhpDocStyleCheck.MagentoPhpDocStyleCheck.__parse_param_types()`
	# @used-by :meth:`Df.Apps.Magento.Common.PluginSignaturePolicy.PluginSignaturePolicy.__extract_param()`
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
	# @used-by :meth:`Df.Apps.Magento.Aspect.MagentoCodegenFinalCheck.MagentoCodegenFinalCheck.evaluate()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.MagentoModuleMirrorCompatCheck.MagentoModuleMirrorCompatCheck.__check_php_optional_types()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.MagentoPhpDocStyleCheck.MagentoPhpDocStyleCheck.__assigns_facade()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.MagentoPhpDocStyleCheck.MagentoPhpDocStyleCheck.__extract_scopes()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.PhpTestHygieneCheck.PhpTestHygieneCheck.evaluate()`
	# @used-by :meth:`Df.Apps.Magento.Common.CoreHelperCatalog.CoreHelperCatalog.__index_file()`
	# @used-by :meth:`Df.Apps.Magento.Common.CoreHelperIdiomMatcher.CoreHelperIdiomMatcher.match_source()`
	# @used-by :meth:`Df.Apps.Magento.Common.PhpAstAbiExtractor.PhpAstAbiExtractor.__tokenize()`
	# @used-by :meth:`Df.Apps.Magento.Common.PhpTestStrictRules.PhpTestStrictRules.collect_strict_raw()`
	# @used-by :meth:`Df.Apps.Magento.Common.WinAdaptationRecipes.WinAdaptationRecipes.__find_php_close()`
	# @used-by :meth:`Df.Apps.Magento.Common.WinAdaptationRecipes.WinAdaptationRecipes.__lex_php_code()`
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
	# 2026-12-26 "Harden Magento WinAdaptationCatalog recipes and PHP 8/Composer/theme analyzers": https://github.com/dmitry-ai/harness/issues/987
	# @used-by tests/21–40/39.py::T39::t7
	# @used-by tests/21–40/39.py::T39::t9
	@classmethod
	def tokenize_via_php_bin(cls, source: str, *, php_bin: str='php', runner_fn: Callable[..., Any] | None=None) -> tuple[list[tuple[str, str]], bool]:
		# 2026-12-30
		# "Extract PhpLexer tokenizer PHP blob into lexer_tokenize.php":
		# https://github.com/dmitry-ai/harness/issues/1365
		proc = (runner_fn or subprocess.run)([php_bin, str(cls.__LEXER_SCRIPT)], capture_output=True, encoding='utf-8', input=str(source or ''), text=True, timeout=15)
		out_s = str(getattr(proc, 'stdout', '') or '').strip()
		if 0 != int(getattr(proc, 'returncode', 1)) or (not out_s):
			raise ValueError(f"php_tokenize_failed:{getattr(proc, 'stderr', '')}")
		raw = json.loads(out_s)
		if not (isinstance(raw, list) or (isinstance(raw, dict) and raw.get('parse_error'))):
			raise ValueError('php_tokenize_invalid_json')
		pairs = [(str(it[0]), str(it[1])) for it in raw if isinstance(it, (list, tuple)) and 2 <= len(it)] if isinstance(raw, list) else []
		return ([], True) if (isinstance(raw, dict) or any(('T_BAD_CHARACTER' == k for k, _ in pairs))) else (cls.from_php_tokens(pairs), False)