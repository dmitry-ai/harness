# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from typing import Any
import re
# 2026-12-27
# "Decompose PHP header scanner for polyglot CODE-4 taxonomy hardening":
# https://github.com/dmitry-ai/harness/issues/1083
class PhpHeaderContextScanner:
	__ATTR_STR_RE = re.compile(r"'(?:\\.|[^'\\])*'|\"(?:\\.|[^\"\\])*\"")
	__CLASS_KWS = frozenset({'class', 'enum', 'interface', 'trait'})
	__CLS_PREV_KWS = frozenset({'abstract', 'final', 'readonly'})
	__HEREDOC_OPEN_RE = re.compile(r"<<<[ \t]*['\"]?([A-Za-z_\x80-\xff][A-Za-z0-9_\x80-\xff]*)['\"]?[ \t]*\r?\n")
	__MOD_KWS = frozenset({'abstract', 'final', 'private', 'protected', 'public', 'readonly', 'static'})
	__OVERRIDE_DOC_RE = re.compile(r'(?:@override\b|\{?@inheritdoc\b)', re.I)
	# 2026-12-27
	# "Decompose PHP header scanner for polyglot CODE-4 taxonomy hardening":
	# https://github.com/dmitry-ai/harness/issues/1083
	# @used-by :meth:`PhpHeaderContextScanner.__is_ns_decl()`
	# @used-by :meth:`PhpHeaderContextScanner.__is_use_decl()`
	@staticmethod
	def __at_stmt_boundary(toks: list[tuple[str, str, int]], i: int) -> bool:
		return 0 == i or toks[i - 1][1] in (';', '{', '}') or 'doc' == toks[i - 1][0]
	# 2026-12-28
	# "Scope PHP Override aliases per namespace block in CODE-4":
	# https://github.com/dmitry-ai/harness/issues/1144
	# @used-by :meth:`PhpHeaderContextScanner.collect_override_alias_ranges()`
	@classmethod
	def __consume_ns_decl(cls, toks: list[tuple[str, str, int]], i: int, st: dict[str, Any]) -> int:
		if st['seg_s'] < i:
			st['ranges'].append((st['seg_s'], i, cls.__finalize_ns_aliases(st['has_ns'], st['aliases'], st['shadowed'])))
		ns_named, bs, be, nxt = cls.__parse_ns_header(toks, i)
		if -1 == be:
			st.update({'aliases': set(), 'has_ns': ns_named, 'seg_s': i, 'shadowed': set()})
		else:
			st['ranges'].append((i, nxt, cls.__scan_ns_body(toks, bs, be, ns_named)))
			st.update({'aliases': set(), 'has_ns': False, 'seg_s': nxt, 'shadowed': set()})
		return nxt
	# 2026-12-28
	# "Scope PHP Override aliases per namespace block in CODE-4":
	# https://github.com/dmitry-ai/harness/issues/1144
	# @used-by :meth:`PhpHeaderContextScanner.__consume_ns_decl()`
	# @used-by :meth:`PhpHeaderContextScanner.__scan_ns_body()`
	# @used-by :meth:`PhpHeaderContextScanner.collect_override_alias_ranges()`
	@staticmethod
	def __finalize_ns_aliases(has_ns: bool, aliases: set[str], shadowed: set[str]) -> frozenset[str]:
		base = {'\\override'} | (set() if (has_ns or 'override' in shadowed) else {'override'})
		return frozenset(base | aliases)
	# 2026-12-27
	# "Decompose PHP header scanner for polyglot CODE-4 taxonomy hardening":
	# https://github.com/dmitry-ai/harness/issues/1083
	# @used-by :meth:`PhpHeaderContextScanner.scan_class_header()`
	@classmethod
	def __header_has_super(cls, toks: list[tuple[str, str, int]], start: int, brace_i: int) -> bool:
		i, r = (start, False)
		while i < brace_i:
			kind, txt, _ = toks[i]
			if '(' == txt:
				i = cls.match_delim(toks, i, '(', ')') + 1
			elif 'word' == kind and txt.lower() in ('extends', 'implements'):
				r = True
				break
			else:
				i += 1
		return r
	# 2026-12-28
	# "Scope PHP Override aliases per namespace block in CODE-4":
	# https://github.com/dmitry-ai/harness/issues/1144
	# @used-by :meth:`PhpHeaderContextScanner.collect_override_alias_ranges()`
	@classmethod
	def __is_ns_decl(cls, toks: list[tuple[str, str, int]], i: int, low: str) -> bool:
		return 'namespace' == low and cls.__at_stmt_boundary(toks, i) and i + 1 < len(toks) and ('word' == toks[i + 1][0] or '{' == toks[i + 1][1])
	# 2026-12-27
	# "Decompose PHP header scanner for polyglot CODE-4 taxonomy hardening":
	# https://github.com/dmitry-ai/harness/issues/1083
	# @used-by :meth:`PhpHeaderContextScanner.collect_leading()`
	@classmethod
	def __is_override_attr(cls, raw: str, ov_aliases: frozenset[str]) -> bool:
		inner = cls.__ATTR_STR_RE.sub('', raw[2:].rstrip(']'))
		depth, seg, r = (0, [], False)
		for ch in f'{inner},':
			if ',' == ch and 0 == depth:
				r = r or ''.join(seg).split('(', 1)[0].strip().lower() in ov_aliases
				seg = []
			else:
				depth += cls.depth_delta(ch, depth)
				seg.append(ch)
		return r
	# 2026-12-27
	# "Decompose PHP header scanner for polyglot CODE-4 taxonomy hardening":
	# https://github.com/dmitry-ai/harness/issues/1083
	# @used-by :meth:`PhpHeaderContextScanner.__scan_ns_body()`
	# @used-by :meth:`PhpHeaderContextScanner.collect_override_alias_ranges()`
	@classmethod
	def __is_scoped_decl(cls, toks: list[tuple[str, str, int]], i: int, low: str) -> bool:
		prev = toks[i - 1][1].lower() if 0 < i else ''
		nxt = toks[i + 1][1] if i + 1 < len(toks) else ''
		return cls.is_class_decl(toks, i) or ('function' == low and prev not in ('->', '?->', '::', '\\') and '\\' != nxt)
	# 2026-12-28
	# "Scope PHP Override aliases per namespace block in CODE-4":
	# https://github.com/dmitry-ai/harness/issues/1144
	# @used-by :meth:`PhpHeaderContextScanner.__scan_ns_body()`
	# @used-by :meth:`PhpHeaderContextScanner.collect_override_alias_ranges()`
	@classmethod
	def __is_use_decl(cls, toks: list[tuple[str, str, int]], i: int, end: int) -> bool:
		return 'word' == toks[i][0] and 'use' == toks[i][1].lower() and cls.__at_stmt_boundary(toks, i) and i + 1 < end and ('word' == toks[i + 1][0] or '\\' == toks[i + 1][1])
	# 2026-12-28
	# "Scope PHP Override aliases per namespace block in CODE-4":
	# https://github.com/dmitry-ai/harness/issues/1144
	# @used-by :meth:`PhpHeaderContextScanner.__consume_ns_decl()`
	@classmethod
	def __parse_ns_header(cls, toks: list[tuple[str, str, int]], i: int) -> tuple[bool, int, int, int]:
		j, n, has_ns = (i + 1, len(toks), False)
		while j < n and toks[j][1] not in ('{', ';'):
			has_ns = has_ns or 'word' == toks[j][0]
			j += 1
		if j >= n or '{' != toks[j][1]:
			r = (has_ns, j + 1, -1, j + 1 if j < n else n)
		else:
			cl = cls.match_delim(toks, j, '{', '}')
			r = (has_ns, j + 1, cl, cl + 1)
		return r
	# 2026-12-27
	# "Decompose PHP header scanner for polyglot CODE-4 taxonomy hardening":
	# https://github.com/dmitry-ai/harness/issues/1083
	# @used-by :meth:`PhpHeaderContextScanner.__parse_use_stmt()`
	@classmethod
	def __parse_use_clause(cls, toks: list[tuple[str, str, int]], start: int, stop_toks: tuple[str, ...], state: tuple[str, set[str], set[str]]) -> int:
		pfx, aliases, shadowed = state
		parts, i, n = ([], start, len(toks))
		while i < n and ('\\' == toks[i][1] or ('word' == toks[i][0] and 'as' != toks[i][1].lower())):
			parts.append(toks[i][1])
			i += 1
		alias = ''
		if i + 1 < n and 'word' == toks[i][0] and 'as' == toks[i][1].lower() and 'word' == toks[i + 1][0]:
			alias, i = (toks[i + 1][1], i + 2)
		if parts:
			fqn = f"{pfx}{''.join(parts)}".lstrip('\\').lower()
			local = (alias or fqn.rsplit('\\', 1)[-1]).lower()
			if 'override' == fqn:
				aliases.add(local)
			elif 'override' == local:
				shadowed.add('override')
		while i < n and toks[i][1] not in stop_toks:
			i += 1
		return i + 1 if i < n and ',' == toks[i][1] else i
	# 2026-12-27
	# "Decompose PHP header scanner for polyglot CODE-4 taxonomy hardening":
	# https://github.com/dmitry-ai/harness/issues/1083
	# @used-by :meth:`PhpHeaderContextScanner.__scan_ns_body()`
	# @used-by :meth:`PhpHeaderContextScanner.collect_override_alias_ranges()`
	@classmethod
	def __parse_use_stmt(cls, toks: list[tuple[str, str, int]], start: int, aliases: set[str], shadowed: set[str]) -> int:
		i, n = (start, len(toks))
		if i < n and 'word' == toks[i][0] and toks[i][1].lower() in ('const', 'function'):
			while i < n and ';' != toks[i][1]:
				i += 1
		else:
			while i < n and ';' != toks[i][1]:
				j, pfx_parts = (i, [])
				while j < n and ('\\' == toks[j][1] or ('word' == toks[j][0] and 'as' != toks[j][1].lower())):
					pfx_parts.append(toks[j][1])
					j += 1
				if j < n and '{' == toks[j][1]:
					end_g, k, pfx = (cls.match_delim(toks, j, '{', '}'), j + 1, ''.join(pfx_parts))
					while k < end_g:
						k = cls.__parse_use_clause(toks, k, (',', '}'), (pfx, aliases, shadowed))
					i = end_g + 1
				else:
					i = cls.__parse_use_clause(toks, i, (',', ';'), ('', aliases, shadowed))
		return i + 1 if i < n and ';' == toks[i][1] else i
	# 2026-12-28
	# "Scope PHP Override aliases per namespace block in CODE-4":
	# https://github.com/dmitry-ai/harness/issues/1144
	# @used-by :meth:`PhpHeaderContextScanner.__consume_ns_decl()`
	@classmethod
	def __scan_ns_body(cls, toks: list[tuple[str, str, int]], start: int, end: int, has_ns: bool) -> frozenset[str]:
		aliases, shadowed, i = (set(), set(), start)
		while i < end:
			low = toks[i][1].lower() if 'word' == toks[i][0] else ''
			if cls.__is_scoped_decl(toks, i, low):
				i = cls.__skip_scoped_decl(toks, i)
			elif cls.__is_use_decl(toks, i, end):
				i = cls.__parse_use_stmt(toks, i + 1, aliases, shadowed)
			else:
				i += 1
		return cls.__finalize_ns_aliases(has_ns, aliases, shadowed)
	# 2026-12-28
	# "Scope PHP Override aliases per namespace block in CODE-4":
	# https://github.com/dmitry-ai/harness/issues/1144
	# @used-by :meth:`PhpHeaderContextScanner.__scan_ns_body()`
	# @used-by :meth:`PhpHeaderContextScanner.collect_override_alias_ranges()`
	@classmethod
	def __skip_scoped_decl(cls, toks: list[tuple[str, str, int]], i: int) -> int:
		br = cls.find_body_brace(toks, i + 1)
		return cls.match_delim(toks, br, '{', '}') + 1 if -1 != br else i + 1
	# 2026-12-28
	# "Scope PHP Override aliases per namespace block in CODE-4":
	# https://github.com/dmitry-ai/harness/issues/1144
	# @used-by :meth:`Df.Harness.Gate.PhpFuncParamsScanner.PhpFuncParamsScanner.__store_fn()`
	@staticmethod
	def aliases_at(ranges: list[tuple[int, int, frozenset[str]]], idx: int) -> frozenset[str]:
		return next((al for start, end, al in ranges if start <= idx < end), frozenset({'\\override'}))
	# 2026-12-27
	# "Decompose PHP header scanner for polyglot CODE-4 taxonomy hardening":
	# https://github.com/dmitry-ai/harness/issues/1083
	# @used-by :meth:`PhpHeaderContextScanner.scan_class_header()`
	@classmethod
	def class_has_trait(cls, toks: list[tuple[str, str, int]], brace_i: int) -> bool:
		end, i, r = (cls.match_delim(toks, brace_i, '{', '}'), brace_i + 1, False)
		while i < end:
			kind, txt, _ = toks[i]
			if '{' == txt:
				i = cls.match_delim(toks, i, '{', '}') + 1
			elif '(' == txt:
				i = cls.match_delim(toks, i, '(', ')') + 1
			elif 'word' == kind and 'use' == txt.lower() and (toks[i - 1][1] in ('{', ';', '}') or toks[i - 1][0] in ('attr', 'doc')) and i + 1 < end and ('word' == toks[i + 1][0] or '\\' == toks[i + 1][1]):
				r = True
				break
			else:
				i += 1
		return r
	# 2026-12-27
	# "Decompose PHP header scanner for polyglot CODE-4 taxonomy hardening":
	# https://github.com/dmitry-ai/harness/issues/1083
	# @used-by :meth:`Df.Harness.Gate.PhpFuncParamsScanner.PhpFuncParamsScanner.__store_fn()`
	@classmethod
	def collect_leading(cls, toks: list[tuple[str, str, int]], idx: int, ov_aliases: frozenset[str]) -> tuple[bool, bool, bool]:
		has_attr, has_doc, is_priv, j = (False, False, False, idx - 1)
		while 0 <= j:
			kind, txt, _ = toks[j]
			if 'attr' == kind:
				has_attr = has_attr or cls.__is_override_attr(txt, ov_aliases)
			elif 'doc' == kind:
				has_doc = has_doc or bool(cls.__OVERRIDE_DOC_RE.search(txt))
			elif 'word' == kind and txt.lower() in cls.__MOD_KWS:
				is_priv = is_priv or 'private' == txt.lower()
			elif '&' != txt:
				break
			j -= 1
		return (has_attr, has_doc, is_priv)
	# 2026-12-28
	# "Scope PHP Override aliases per namespace block in CODE-4":
	# https://github.com/dmitry-ai/harness/issues/1144
	# @used-by :meth:`Df.Harness.Gate.PhpFuncParamsScanner.PhpFuncParamsScanner.extract()`
	@classmethod
	def collect_override_alias_ranges(cls, toks: list[tuple[str, str, int]]) -> list[tuple[int, int, frozenset[str]]]:
		st: dict[str, Any] = {'aliases': set(), 'has_ns': False, 'ranges': [], 'seg_s': 0, 'shadowed': set()}
		i, n = (0, len(toks))
		while i < n:
			low = toks[i][1].lower() if 'word' == toks[i][0] else ''
			if cls.__is_scoped_decl(toks, i, low):
				i = cls.__skip_scoped_decl(toks, i)
			elif cls.__is_ns_decl(toks, i, low):
				i = cls.__consume_ns_decl(toks, i, st)
			elif cls.__is_use_decl(toks, i, n):
				i = cls.__parse_use_stmt(toks, i + 1, st['aliases'], st['shadowed'])
			else:
				i += 1
		if st['seg_s'] < n or (not st['ranges']):
			st['ranges'].append((st['seg_s'], n, cls.__finalize_ns_aliases(st['has_ns'], st['aliases'], st['shadowed'])))
		return st['ranges']
	# 2026-12-27
	# "Decompose PHP header scanner for polyglot CODE-4 taxonomy hardening":
	# https://github.com/dmitry-ai/harness/issues/1083
	# @used-by :meth:`Df.Harness.Gate.PhpFuncParamsScanner.PhpFuncParamsScanner.__count_params()`
	# @used-by :meth:`Df.Harness.Gate.PhpFuncParamsScanner.PhpFuncParamsScanner.__has_arrow_after()`
	# @used-by :meth:`PhpHeaderContextScanner.__is_override_attr()`
	@staticmethod
	def depth_delta(tok: str, depth: int) -> int:
		if tok in ('(', '[', '{'):
			r = 1
		elif tok in (')', ']', '}') and 0 < depth:
			r = -1
		else:
			r = 0
		return r
	# 2026-12-27
	# "Decompose PHP header scanner for polyglot CODE-4 taxonomy hardening":
	# https://github.com/dmitry-ai/harness/issues/1083
	# @used-by :meth:`Df.Harness.Gate.PhpFuncParamsScanner.PhpFuncParamsScanner.__store_fn()`
	# @used-by :meth:`Df.Harness.Gate.PhpJsMemberOrderScanner.PhpJsMemberOrderScanner.__php_step_class_body()`
	# @used-by :meth:`PhpHeaderContextScanner.__skip_scoped_decl()`
	# @used-by :meth:`PhpHeaderContextScanner.scan_class_header()`
	@classmethod
	def find_body_brace(cls, toks: list[tuple[str, str, int]], start: int) -> int:
		i, n, r = (start, len(toks), -1)
		while i < n:
			t = toks[i][1]
			if '{' == t:
				r = i
				break
			if ';' == t:
				break
			i = cls.match_delim(toks, i, '(', ')') + 1 if '(' == t else i + 1
		return r
	# 2026-12-27
	# "Decompose PHP header scanner for polyglot CODE-4 taxonomy hardening":
	# https://github.com/dmitry-ai/harness/issues/1083
	# @used-by :meth:`Df.Harness.Gate.PhpFuncParamsScanner.PhpFuncParamsScanner.__mark_class_body()`
	# @used-by :meth:`Df.Harness.Gate.PhpJsMemberOrderScanner.PhpJsMemberOrderScanner.extract_php()`
	# @used-by :meth:`PhpHeaderContextScanner.__is_scoped_decl()`
	@classmethod
	def is_class_decl(cls, toks: list[tuple[str, str, int]], idx: int) -> bool:
		low = toks[idx][1].lower() if 'word' == toks[idx][0] else ''
		nxt_k, nxt_t = (toks[idx + 1][0], toks[idx + 1][1]) if idx + 1 < len(toks) else ('', '')
		ok_nxt = 'word' == nxt_k or ('class' == low and nxt_t in ('(', '{'))
		if low not in cls.__CLASS_KWS or (not ok_nxt):
			r = False
		elif 0 == idx:
			r = True
		else:
			pk, pt, _ = toks[idx - 1]
			pl = pt.lower()
			r = pk in ('attr', 'doc') or pt in (';', '{', '}') or ('word' == pk and (pl in cls.__CLS_PREV_KWS or ('new' == pl and 'class' == low)))
		return r
	# 2026-12-27
	# "Decompose PHP header scanner for polyglot CODE-4 taxonomy hardening":
	# https://github.com/dmitry-ai/harness/issues/1083
	# @used-by :meth:`Df.Harness.Gate.PhpFuncParamsScanner.PhpFuncParamsScanner.__record_fn()`
	# @used-by :meth:`Df.Harness.Gate.PhpJsMemberOrderScanner.PhpJsMemberOrderScanner.__php_step_class_body()`
	# @used-by :meth:`PhpHeaderContextScanner.__header_has_super()`
	# @used-by :meth:`PhpHeaderContextScanner.__parse_ns_header()`
	# @used-by :meth:`PhpHeaderContextScanner.__parse_use_stmt()`
	# @used-by :meth:`PhpHeaderContextScanner.__skip_scoped_decl()`
	# @used-by :meth:`PhpHeaderContextScanner.class_has_trait()`
	# @used-by :meth:`PhpHeaderContextScanner.find_body_brace()`
	@staticmethod
	def match_delim(toks: list[tuple[str, str, int]], start: int, op: str, cl: str) -> int:
		depth, i, n = (0, start, len(toks))
		while i < n:
			t = toks[i][1]
			if 'punct' == toks[i][0]:
				depth += 1 if op == t else (-1 if cl == t else 0)
				if 0 == depth:
					break
			i += 1
		return i if i < n else n - 1
	# 2026-12-27
	# "Decompose PHP header scanner for polyglot CODE-4 taxonomy hardening":
	# https://github.com/dmitry-ai/harness/issues/1083
	# @used-by :meth:`Df.Harness.Gate.PhpFuncParamsScanner.PhpFuncParamsScanner.__mark_class_body()`
	# @used-by :meth:`Df.Harness.Gate.PhpJsMemberOrderScanner.PhpJsMemberOrderScanner.extract_php()`
	@classmethod
	def scan_class_header(cls, toks: list[tuple[str, str, int]], idx: int) -> tuple[str, int, bool]:
		kw, j = (toks[idx][1].lower(), idx + 1)
		is_nm = j < len(toks) and 'word' == toks[j][0] and toks[j][1].lower() not in ('extends', 'implements')
		cname = toks[j][1] if is_nm else '<anon>'
		brace_i = cls.find_body_brace(toks, j)
		has_super = -1 != brace_i and ('trait' == kw or cls.__header_has_super(toks, j, brace_i) or (kw in ('class', 'enum') and cls.class_has_trait(toks, brace_i)))
		return (cname, brace_i, has_super)
	# 2026-12-27
	# "Decompose PHP header scanner for polyglot CODE-4 taxonomy hardening":
	# https://github.com/dmitry-ai/harness/issues/1083
	# @used-by :meth:`Df.Harness.Gate.PhpFuncParamsScanner.PhpFuncParamsScanner.__scan_php_value()`
	# @used-by :meth:`Df.Harness.Gate.PhpJsMemberOrderScanner.PhpJsMemberOrderScanner.__php_scan_val()`
	@classmethod
	def scan_heredoc(cls, src: str, i: int, line: int) -> tuple[int, int]:
		m = cls.__HEREDOC_OPEN_RE.match(src, i)
		if None is m:
			r = (i + 3, line)
		else:
			end_re = re.compile(rf'(?m)^[ \t]*({re.escape(m.group(1))})(?=[ \t]*(?:[;,)\].?:&|+*/%<>=!-]|\r?\n|$))')
			em = end_re.search(src, m.end())
			end = em.end(1) if None is not em else len(src)
			r = (end, line + src[i:end].count('\n'))
		return r