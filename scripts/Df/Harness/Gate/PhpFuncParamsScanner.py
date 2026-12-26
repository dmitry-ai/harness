# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from typing import Any
import re
# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
class PhpFuncParamsScanner:
	__ATTR_STR_RE = re.compile(r"'(?:\\.|[^'\\])*'|\"(?:\\.|[^\"\\])*\"")
	__CLASS_KWS = frozenset({'class', 'enum', 'interface', 'trait'})
	__MOD_KWS = frozenset({'abstract', 'final', 'private', 'protected', 'public', 'readonly', 'static'})
	__OVERRIDE_DOC_RE = re.compile(r'(?:@override\b|\{?@inheritdoc\b)', re.I)
	__PLUGIN_PFX = ('after', 'around', 'before')
	__WORD_RE = re.compile(r'[A-Za-z_\x80-\xff][A-Za-z0-9_\x80-\xff]*')
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`PhpFuncParamsScanner.__store_fn()`
	@classmethod
	def __collect_leading(cls, toks: list[tuple[str, str, int]], idx: int) -> tuple[bool, bool]:
		has_attr, has_doc, j = (False, False, idx - 1)
		while 0 <= j:
			kind, txt, _ = toks[j]
			if 'attr' == kind:
				has_attr = has_attr or cls.__is_override_attr(txt)
			elif 'doc' == kind:
				has_doc = has_doc or bool(cls.__OVERRIDE_DOC_RE.search(txt))
			elif not (('word' == kind and txt.lower() in cls.__MOD_KWS) or '&' == txt):
				break
			j -= 1
		return (has_attr, has_doc)
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`PhpFuncParamsScanner.__record_fn()`
	@classmethod
	def __count_params(cls, toks: list[tuple[str, str, int]], open_p: int, close_p: int) -> tuple[int, str]:
		cnt, depth, has_tok, first_var = (0, 0, False, '')
		for k in range(open_p + 1, close_p):
			kind, t, _ = toks[k]
			if ',' == t and 0 == depth:
				cnt += 1 if has_tok else 0
				has_tok = False
			else:
				depth += cls.__depth_delta(t, depth)
				if 0 == cnt and (not first_var) and 'var' == kind:
					first_var = t.lower()
				has_tok = True
		return (cnt + (1 if has_tok else 0), first_var)
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`PhpFuncParamsScanner.__count_params()`
	# @used-by :meth:`PhpFuncParamsScanner.__has_arrow_after()`
	# @used-by :meth:`PhpFuncParamsScanner.__is_override_attr()`
	@staticmethod
	def __depth_delta(tok: str, depth: int) -> int:
		if tok in ('(', '[', '{'):
			r = 1
		elif tok in (')', ']', '}') and 0 < depth:
			r = -1
		else:
			r = 0
		return r
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`PhpFuncParamsScanner.__mark_class_body()`
	# @used-by :meth:`PhpFuncParamsScanner.__store_fn()`
	@classmethod
	def __find_body_brace(cls, toks: list[tuple[str, str, int]], start: int) -> int:
		i, n, r = (start, len(toks), -1)
		while i < n:
			t = toks[i][1]
			if '{' == t:
				r = i
				break
			if ';' == t:
				break
			i = cls.__match_delim(toks, i, '(', ')') + 1 if '(' == t else i + 1
		return r
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`PhpFuncParamsScanner.__record_fn()`
	@classmethod
	def __has_arrow_after(cls, toks: list[tuple[str, str, int]], start: int) -> bool:
		i, n, depth, r = (start, len(toks), 0, False)
		while i < n:
			t = toks[i][1]
			if '=>' == t and 0 == depth:
				r = True
				break
			if 0 == depth and t in (';', '{', '}', ',', ')'):
				break
			depth += cls.__depth_delta(t, depth)
			i += 1
		return r
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`PhpFuncParamsScanner.__collect_leading()`
	@classmethod
	def __is_override_attr(cls, raw: str) -> bool:
		inner = cls.__ATTR_STR_RE.sub('', raw[2:].rstrip(']'))
		depth, seg, r = (0, [], False)
		for ch in f'{inner},':
			if ',' == ch and 0 == depth:
				r = r or ''.join(seg).split('(', 1)[0].strip().lower() in ('override', '\\override')
				seg = []
			else:
				depth += cls.__depth_delta(ch, depth)
				seg.append(ch)
		return r
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`PhpFuncParamsScanner.__store_fn()`
	@classmethod
	def __is_plugin_method(cls, rel_l: str, cls_name: str, mname: str, first_var: str) -> bool:
		ml = mname.lower()
		is_hook = any((ml.startswith(p) and len(ml) > len(p) for p in cls.__PLUGIN_PFX))
		in_plugin = '/plugin/' in f'/{rel_l}' or cls_name.lower().endswith('plugin') or '$subject' == first_var
		return is_hook and in_plugin
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`PhpFuncParamsScanner.extract()`
	@classmethod
	def __mark_class_body(cls, st: dict[str, Any], toks: list[tuple[str, str, int]], idx: int) -> None:
		prev = toks[idx - 1][1].lower() if 0 < idx else ''
		if prev not in ('&', '->', '?->', '::', 'const', 'function'):
			j = idx + 1
			is_nm = j < len(toks) and 'word' == toks[j][0] and toks[j][1].lower() not in ('extends', 'implements')
			cname = toks[j][1] if is_nm else '<anon>'
			brace_i = cls.__find_body_brace(toks, j)
			if -1 != brace_i:
				st['body_opens'][brace_i] = ('class', cname)
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`PhpFuncParamsScanner.__find_body_brace()`
	# @used-by :meth:`PhpFuncParamsScanner.__record_fn()`
	@staticmethod
	def __match_delim(toks: list[tuple[str, str, int]], start: int, op: str, cl: str) -> int:
		depth, i, n = (0, start, len(toks))
		while i < n:
			t = toks[i][1]
			if 'punct' == toks[i][0]:
				depth += 1 if op == t else (-1 if cl == t else 0)
				if 0 == depth:
					break
			i += 1
		return i if i < n else n - 1
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`PhpFuncParamsScanner.extract()`
	@classmethod
	def __record_fn(cls, st: dict[str, Any], toks: list[tuple[str, str, int]], idx: int, fn_kw: str) -> None:
		prev = toks[idx - 1][1].lower() if 0 < idx else ''
		if prev not in ('->', '?->', '::') and ('fn' != fn_kw or prev not in ('&', 'function')):
			j, n = (idx + 1, len(toks))
			j = j + 1 if j < n and '&' == toks[j][1] else j
			name = toks[j][1] if 'function' == fn_kw and j < n and 'word' == toks[j][0] else ''
			p_open = j + 1 if name else j
			if p_open < n and '(' == toks[p_open][1]:
				p_close = cls.__match_delim(toks, p_open, '(', ')')
				if 'function' == fn_kw or cls.__has_arrow_after(toks, p_close + 1):
					cnt, first_var = cls.__count_params(toks, p_open, p_close)
					cls.__store_fn(st, toks, idx, (name, fn_kw, p_close, cnt, first_var))
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`PhpFuncParamsScanner.__scan_php_tok()`
	@staticmethod
	def __scan_attr(src: str, i: int, line: int) -> tuple[tuple[str, str, int], int, int]:
		j, n, depth, ln = (i + 2, len(src), 1, line)
		while j < n and 0 < depth:
			ch = src[j]
			if ch in ("'", '"'):
				j, ln = PhpFuncParamsScanner.__scan_quoted(src, j, ch, ln)
			else:
				ln += 1 if '\n' == ch else 0
				depth += 1 if '[' == ch else (-1 if ']' == ch else 0)
				j += 1
		return (('attr', src[i:j], line), j, ln)
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`PhpFuncParamsScanner.__scan_php_value()`
	@staticmethod
	def __scan_heredoc(src: str, i: int, line: int) -> tuple[int, int]:
		m = re.match(r"<<<[ \t]*['\"]?([A-Za-z_\x80-\xff][A-Za-z0-9_\x80-\xff]*)['\"]?[ \t]*\r?\n", src[i:])
		if None is m:
			r = (i + 3, line)
		else:
			end_re = re.compile(rf'(?m)^[ \t]*{re.escape(m.group(1))}\b')
			em = end_re.search(src, i + m.end())
			end = em.end() if None is not em else len(src)
			r = (end, line + src[i:end].count('\n'))
		return r
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`PhpFuncParamsScanner.__tokenize()`
	@classmethod
	def __scan_php_tok(cls, src: str, i: int, line: int, toks: list[tuple[str, str, int]]) -> tuple[int, int]:
		ch = src[i]
		if src.startswith('/*', i):
			end = src.find('*/', i + 2)
			end = len(src) if -1 == end else end + 2
			if src.startswith('/**', i):
				toks.append(('doc', src[i:end], line))
			r = (end, line + src[i:end].count('\n'))
		elif src.startswith('//', i) or ('#' == ch and (not src.startswith('#[', i))):
			nl, close_tag = (src.find('\n', i), src.find('?>', i))
			end = close_tag if -1 != close_tag and (-1 == nl or close_tag < nl) else (len(src) if -1 == nl else nl)
			r = (end, line)
		elif src.startswith('#[', i):
			tok, nxt, ln = cls.__scan_attr(src, i, line)
			toks.append(tok)
			r = (nxt, ln)
		else:
			r = cls.__scan_php_value(src, i, line, toks)
		return r
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`PhpFuncParamsScanner.__scan_php_tok()`
	@classmethod
	def __scan_php_value(cls, src: str, i: int, line: int, toks: list[tuple[str, str, int]]) -> tuple[int, int]:
		ch = src[i]
		if src.startswith('<<<', i):
			r = cls.__scan_heredoc(src, i, line)
		elif ch in ("'", '"'):
			nxt, ln = cls.__scan_quoted(src, i, ch, line)
			toks.append(('str', '""', line))
			r = (nxt, ln)
		elif src.startswith('?->', i):
			toks.append(('punct', '?->', line))
			r = (i + 3, line)
		elif src.startswith(('->', '::', '=>'), i):
			toks.append(('punct', src[i:i + 2], line))
			r = (i + 2, line)
		else:
			r = cls.__scan_word_or_punct(src, i, line, toks)
		return r
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`PhpFuncParamsScanner.__scan_attr()`
	# @used-by :meth:`PhpFuncParamsScanner.__scan_php_value()`
	@staticmethod
	def __scan_quoted(src: str, i: int, quote: str, line: int) -> tuple[int, int]:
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
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`PhpFuncParamsScanner.__scan_php_value()`
	@classmethod
	def __scan_word_or_punct(cls, src: str, i: int, line: int, toks: list[tuple[str, str, int]]) -> tuple[int, int]:
		ch = src[i]
		vm = cls.__WORD_RE.match(src, i + 1) if '$' == ch and i + 1 < len(src) else None
		if None is not vm:
			toks.append(('var', src[i:vm.end()], line))
			r = (vm.end(), line)
		else:
			wm = cls.__WORD_RE.match(src, i)
			if None is not wm:
				toks.append(('word', wm.group(0), line))
				r = (wm.end(), line)
			else:
				toks.append(('punct', ch, line))
				r = (i + 1, line)
		return r
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`PhpFuncParamsScanner.__record_fn()`
	@classmethod
	def __store_fn(cls, st: dict[str, Any], toks: list[tuple[str, str, int]], idx: int, meta: tuple[str, str, int, int, str]) -> None:
		name, fn_kw, p_close, cnt, first_var = meta
		in_cls = bool(st['stack']) and 'class' == st['stack'][-1][0]
		cls_name = st['stack'][-1][1] if in_cls else ''
		if name:
			has_attr, has_doc = cls.__collect_leading(toks, idx)
			exempt = in_cls and (has_attr or has_doc or '__construct' == name.lower() or cls.__is_plugin_method(st['rel_l'], cls_name, name, first_var))
			qname = f'{cls_name}.{name}' if cls_name else name
			seq = st['seen'].get(qname, 0) + 1
			st['seen'][qname] = seq
			key = qname if 1 == seq else f'{qname}#{seq}'
			st['functions'][key] = {'exempt': exempt, 'lineno': toks[idx][2], 'params': cnt}
		else:
			key = st['stack'][-1][1] if st['stack'] and st['stack'][-1][1] else '<module>'
			st['lambdas'].setdefault(key, []).append((cnt, toks[idx][2]))
		if 'function' == fn_kw:
			brace_i = cls.__find_body_brace(toks, p_close + 1)
			if -1 != brace_i:
				st['body_opens'][brace_i] = ('fn', key)
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`PhpFuncParamsScanner.extract()`
	@classmethod
	def __tokenize(cls, src: str) -> list[tuple[str, str, int]]:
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
				i, line = cls.__scan_php_tok(src, i, line, toks)
		return toks
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`Df.Harness.Gate.PolyglotFuncParamsAnalyzer.PolyglotFuncParamsAnalyzer.analyze_source()`
	@classmethod
	def extract(cls, rel_path: str, source: str) -> dict[str, Any]:
		toks = cls.__tokenize(source or '')
		st: dict[str, Any] = {'body_opens': {}, 'functions': {}, 'lambdas': {}, 'rel_l': rel_path.replace('\\', '/').lower(), 'seen': {}, 'stack': []}
		for i, (kind, txt, _) in enumerate(toks):
			if 'punct' == kind and '{' == txt:
				st['stack'].append(st['body_opens'].get(i, ('block', '')))
			elif 'punct' == kind and '}' == txt and st['stack']:
				st['stack'].pop()
			elif 'word' == kind:
				low = txt.lower()
				if low in cls.__CLASS_KWS:
					cls.__mark_class_body(st, toks, i)
				elif low in ('fn', 'function'):
					cls.__record_fn(st, toks, i, low)
		return {'functions': st['functions'], 'lambdas': st['lambdas']}