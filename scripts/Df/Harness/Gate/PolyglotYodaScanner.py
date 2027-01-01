# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-30
# "Extend code1.yoda check to polyglot code and SQL predicates":
# https://github.com/dmitry-ai/harness/issues/1387
from __future__ import annotations
from pathlib import Path
import re
# 2026-12-30
# "Extend code1.yoda check to polyglot code and SQL predicates":
# https://github.com/dmitry-ai/harness/issues/1387
class PolyglotYodaScanner:
	SUPPORTED_EXTS: frozenset[str] = frozenset({'.cjs', '.java', '.js', '.jsx', '.mjs', '.php', '.phtml', '.sql', '.ts', '.tsx'})
	__CODE_EQ_OPS: frozenset[str] = frozenset({'!=', '!==', '==', '==='})
	__CODE_REL_OPS: frozenset[str] = frozenset({'<', '<=', '>', '>='})
	__CONST_WORDS: frozenset[str] = frozenset({'false', 'null', 'true', 'undefined'})
	__MULTI_OPS: tuple[str, ...] = ('!==', '===', '!=', '<=', '<>', '==', '>=', '->', '=>', '::', '&&', '||', '??', '?.')
	__PHP_TAG_RE = re.compile(r'<\?(?:php\b|=)([\s\S]*?)(?:\?>|$)', re.I)
	__RHS_END: frozenset[str] = frozenset({'&&', ')', ',', ':', ';', '?', ']', 'and', 'or', '||', '}'})
	__SQL_CLAUSE_RE = re.compile(r'\b(?:from|into|join|set|where)\b', re.I)
	__SQL_NON_PRED: frozenset[str] = frozenset({'alter', 'create', 'from', 'group', 'into', 'limit', 'order', 'set', 'update', 'values'})
	__SQL_OPS: frozenset[str] = frozenset({'!=', '<', '<=', '<>', '=', '>', '>='})
	__SQL_PRED_ARGS: dict[str, tuple[int, bool]] = {'delete': (1, True), 'df_db_quote_into': (0, False), 'having': (0, True), 'join': (1, True), 'joincross': (1, True), 'joinfull': (1, True), 'joininner': (1, True), 'joinleft': (1, True), 'joinright': (1, True), 'orhaving': (0, True), 'orwhere': (0, True), 'quoteinto': (0, True), 'update': (2, True), 'where': (0, True)}
	__SQL_PRED_KW: frozenset[str] = frozenset({'having', 'on', 'where'})
	__SQL_STMT_KW: frozenset[str] = frozenset({'delete', 'insert', 'select', 'update'})
	# 2026-12-30
	# "Extend code1.yoda check to polyglot code and SQL predicates":
	# https://github.com/dmitry-ai/harness/issues/1387
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1YodaCheck.Code1YodaCheck.__eval_non_py()`
	@classmethod
	def is_supported(cls, rel: str) -> bool:
		return Path(rel).suffix.lower() in cls.SUPPORTED_EXTS
	# 2026-12-30
	# "Extend code1.yoda check to polyglot code and SQL predicates":
	# https://github.com/dmitry-ai/harness/issues/1387
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1YodaCheck.Code1YodaCheck.__eval_non_py()`
	# @used-by :meth:`Df.Harness.Tdd.YodaLiteralRefactorSpecification.YodaLiteralRefactorSpecification.__lex_equivalent()`
	# @used-by :meth:`PolyglotYodaScanner.scan_lines()`
	# @used-by tests/181–200/187.py::T187::t6
	@classmethod
	def scan_hits(cls, rel: str, text: str) -> list[int]:
		ext = Path(rel).suffix.lower()
		r: list[int] = []
		if ext in cls.SUPPORTED_EXTS and text:
			if '.sql' == ext:
				r = sorted(cls.__scan_sql(text, 1, False))
			elif '.phtml' == ext:
				r = sorted(cls.__scan_phtml(text))
			else:
				mode = 'php' if '.php' == ext else 'code'
				toks = cls.__tokenize(text, mode, 1)
				r = sorted([*cls.__scan_code(toks), *cls.__scan_sql_strings(toks)])
		return r
	# 2026-12-30
	# "Extend code1.yoda check to polyglot code and SQL predicates":
	# https://github.com/dmitry-ai/harness/issues/1387
	# @used-by tests/181–200/187.py::T187::t1
	# @used-by tests/181–200/187.py::T187::t2
	# @used-by tests/181–200/187.py::T187::t3
	# @used-by tests/181–200/187.py::T187::t5
	# @used-by tests/181–200/187.py::T187::t6
	@classmethod
	def scan_lines(cls, rel: str, text: str) -> list[int]:
		return sorted(set(cls.scan_hits(rel, text)))
	# 2026-12-30
	# "Extend code1.yoda check to polyglot code and SQL predicates":
	# https://github.com/dmitry-ai/harness/issues/1387
	# @used-by :meth:`PolyglotYodaScanner.__is_non_const_lhs()`
	# @used-by :meth:`PolyglotYodaScanner.__match_rhs_const()`
	@classmethod
	def __is_const_tok(cls, tok: tuple[str, str, int], allow_placeholder: bool) -> bool:
		k, v, _ = tok
		return ('NUM' == k or 'STR' == k or ('ID' == k and v.lower() in cls.__CONST_WORDS) or (allow_placeholder and 'OP' == k and '?' == v))
	# 2026-12-30
	# "Extend code1.yoda check to polyglot code and SQL predicates":
	# https://github.com/dmitry-ai/harness/issues/1387
	# @used-by :meth:`PolyglotYodaScanner.__scan_code()`
	@staticmethod
	def __is_generic_or_tag(toks: list[tuple[str, str, int]], i: int, op: str) -> bool:
		if '>' == op:
			r = 2 <= i and ('OP', '<') == toks[i - 2][:2]
		elif '<' == op:
			is_type = 0 < i and 'ID' == toks[i - 1][0] and toks[i - 1][1][:1].isupper()
			r = is_type and i + 2 < len(toks) and toks[i + 2][1] in {',', '>'}
		else:
			r = False
		return r
	# 2026-12-30
	# "Extend code1.yoda check to polyglot code and SQL predicates":
	# https://github.com/dmitry-ai/harness/issues/1387
	# @used-by :meth:`PolyglotYodaScanner.__scan_code()`
	# @used-by :meth:`PolyglotYodaScanner.__scan_sql()`
	@classmethod
	def __is_non_const_lhs(cls, toks: list[tuple[str, str, int]], idx: int, allow_placeholder: bool) -> bool:
		r = False
		if 0 <= idx:
			k, v, _ = toks[idx]
			if not cls.__is_const_tok(toks[idx], allow_placeholder):
				r = ('ID' == k or ('OP' == k and v in {')', ']'}))
		return r
	# 2026-12-30
	# "Extend code1.yoda check to polyglot code and SQL predicates":
	# https://github.com/dmitry-ai/harness/issues/1387
	# @used-by :meth:`PolyglotYodaScanner.__scan_sql_strings()`
	@classmethod
	def __is_sql_stmt_str(cls, raw: str) -> bool:
		inner = raw.lstrip()
		head = inner.split(None, 1)[0].lower() if inner else ''
		return head in cls.__SQL_STMT_KW and None is not cls.__SQL_CLAUSE_RE.search(inner)
	# 2026-12-30
	# "Extend code1.yoda check to polyglot code and SQL predicates":
	# https://github.com/dmitry-ai/harness/issues/1387
	# @used-by :meth:`PolyglotYodaScanner.__scan_code()`
	# @used-by :meth:`PolyglotYodaScanner.__scan_sql()`
	@classmethod
	def __match_rhs_const(cls, toks: list[tuple[str, str, int]], idx: int, allow_placeholder: bool) -> bool:
		n, r = (len(toks), False)
		if idx < n:
			cur = idx
			if 'OP' == toks[cur][0] and toks[cur][1] in {'+', '-'} and (cur + 1 < n) and ('NUM' == toks[cur + 1][0]):
				cur += 1
			if cls.__is_const_tok(toks[cur], allow_placeholder):
				nxt = toks[cur + 1] if cur + 1 < n else None
				r = None is nxt or (nxt[1].lower() in cls.__RHS_END) or ('ID' == nxt[0] and nxt[1].lower() in cls.__SQL_NON_PRED)
		return r
	# 2026-12-30
	# "Extend code1.yoda check to polyglot code and SQL predicates":
	# https://github.com/dmitry-ai/harness/issues/1387
	# @used-by :meth:`PolyglotYodaScanner.__scan_sql_strings()`
	@classmethod
	def __match_sql_call(cls, toks: list[tuple[str, str, int]], i: int) -> tuple[int, str, int] | None:
		spec = cls.__SQL_PRED_ARGS.get(toks[i][1].lower()) if i + 1 < len(toks) and ('OP', '(') == toks[i + 1][:2] else None
		r: tuple[int, str, int] | None = None
		if None is not spec:
			arg_idx, need_mem = spec
			is_mem = 0 < i and 'OP' == toks[i - 1][0] and toks[i - 1][1] in {'->', '.'}
			if (not need_mem) or is_mem:
				r = cls.__nth_call_arg_str(toks, i + 1, arg_idx)
		return r
	# 2026-12-30
	# "Extend code1.yoda check to polyglot code and SQL predicates":
	# https://github.com/dmitry-ai/harness/issues/1387
	# @used-by :meth:`PolyglotYodaScanner.__tokenize()`
	@classmethod
	def __next_tok(cls, text: str, i: int, line: int, mode: str) -> tuple[tuple[str, str, int], int, int]:
		ch = text[i]
		if ch in {'"', "'", '`'}:
			tok, j, nline = cls.__read_string(text, i, line, 'ID' if 'sql' == mode and '`' == ch else 'STR')
		elif ch.isdigit():
			j = i + 1
			while j < len(text) and (text[j].isalnum() or '.' == text[j] or '_' == text[j]):
				j += 1
			tok, nline = (('NUM', text[i:j], line), line)
		elif ch.isalpha() or '_' == ch or '$' == ch:
			j = i + 1
			while j < len(text) and (text[j].isalnum() or '_' == text[j]):
				j += 1
			tok, nline = (('ID', text[i:j], line), line)
		else:
			tok, j, nline = cls.__read_op(text, i, line, 'sql' == mode)
		return (tok, j, nline)
	# 2026-12-30
	# "Extend code1.yoda check to polyglot code and SQL predicates":
	# https://github.com/dmitry-ai/harness/issues/1387
	# @used-by :meth:`PolyglotYodaScanner.__match_sql_call()`
	@classmethod
	def __nth_call_arg_str(cls, toks: list[tuple[str, str, int]], open_idx: int, target_arg: int) -> tuple[int, str, int] | None:
		depth, arg, r = (0, 0, None)
		for j in range(open_idx + 1, len(toks)):
			tk, tv, tl = toks[j]
			if 'OP' == tk and tv in {'(', '[', '{'}:
				depth += 1
			elif 'OP' == tk and tv in {')', ']', '}'}:
				if 0 == depth:
					break
				depth -= 1
			elif 0 == depth and 'OP' == tk and ',' == tv:
				arg += 1
			elif 0 == depth and arg == target_arg:
				r = (j, cls.__unescape_str(tv), tl) if 'STR' == tk else None
				break
		return r
	# 2026-12-30
	# "Extend code1.yoda check to polyglot code and SQL predicates":
	# https://github.com/dmitry-ai/harness/issues/1387
	# @used-by :meth:`PolyglotYodaScanner.__next_tok()`
	@classmethod
	def __read_op(cls, text: str, i: int, line: int, sql_mode: bool) -> tuple[tuple[str, str, int], int, int]:
		hit = ''
		if sql_mode and ':' == text[i] and (i + 1 < len(text)) and (text[i + 1].isalpha() or '_' == text[i + 1]):
			j = i + 2
			while j < len(text) and (text[j].isalnum() or '_' == text[j]):
				j += 1
			r = (('NUM', text[i:j], line), j, line)
		else:
			for op in cls.__MULTI_OPS:
				if text.startswith(op, i):
					hit = op
					break
			val = hit or text[i]
			r = (('OP', val, line), i + len(val), line)
		return r
	# 2026-12-30
	# "Extend code1.yoda check to polyglot code and SQL predicates":
	# https://github.com/dmitry-ai/harness/issues/1387
	# @used-by :meth:`PolyglotYodaScanner.__next_tok()`
	@staticmethod
	def __read_string(text: str, i: int, line: int, kind: str) -> tuple[tuple[str, str, int], int, int]:
		q, j, n, nline = (text[i], i + 1, len(text), line)
		while j < n:
			c = text[j]
			if '\\' == c and 'STR' == kind and j + 1 < n:
				nline += 1 if '\n' == text[j + 1] else 0
				j += 2
			elif q == c:
				j += 1
				break
			else:
				nline += 1 if '\n' == c else 0
				j += 1
		return ((kind, text[i:j], line), j, nline)
	# 2026-12-30
	# "Extend code1.yoda check to polyglot code and SQL predicates":
	# https://github.com/dmitry-ai/harness/issues/1387
	# @used-by :meth:`PolyglotYodaScanner.__scan_phtml()`
	# @used-by :meth:`PolyglotYodaScanner.scan_hits()`
	@classmethod
	def __scan_code(cls, toks: list[tuple[str, str, int]]) -> list[int]:
		hits: list[int] = []
		for i, (k, v, line) in enumerate(toks):
			if 'OP' == k and (v in cls.__CODE_EQ_OPS or v in cls.__CODE_REL_OPS) and (not cls.__is_generic_or_tag(toks, i, v)):
				if cls.__is_non_const_lhs(toks, i - 1, False) and cls.__match_rhs_const(toks, i + 1, False):
					hits.append(line)
		return hits
	# 2026-12-30
	# "Extend code1.yoda check to polyglot code and SQL predicates":
	# https://github.com/dmitry-ai/harness/issues/1387
	# @used-by :meth:`PolyglotYodaScanner.scan_hits()`
	@classmethod
	def __scan_phtml(cls, text: str) -> list[int]:
		hits: list[int] = []
		for m in cls.__PHP_TAG_RE.finditer(text):
			base = text.count('\n', 0, m.start(1)) + 1
			toks = cls.__tokenize(m.group(1), 'php', base)
			hits.extend(cls.__scan_code(toks))
			hits.extend(cls.__scan_sql_strings(toks))
		return hits
	# 2026-12-30
	# "Extend code1.yoda check to polyglot code and SQL predicates":
	# https://github.com/dmitry-ai/harness/issues/1387
	# @used-by :meth:`PolyglotYodaScanner.__scan_sql_strings()`
	# @used-by :meth:`PolyglotYodaScanner.scan_hits()`
	@classmethod
	def __scan_sql(cls, sql: str, base_line: int, predicate_fragment: bool) -> list[int]:
		toks = cls.__tokenize(sql, 'sql', 1)
		in_pred, hits = (predicate_fragment, [])
		for i, (k, v, rel_line) in enumerate(toks):
			lv = v.lower()
			if 'OP' == k and ';' == v:
				in_pred = False
			elif 'ID' == k and lv in cls.__SQL_PRED_KW:
				in_pred = True
			elif 'ID' == k and lv in cls.__SQL_NON_PRED:
				in_pred = False
			elif in_pred and 'OP' == k and v in cls.__SQL_OPS:
				if cls.__is_non_const_lhs(toks, i - 1, True) and cls.__match_rhs_const(toks, i + 1, True):
					hits.append(base_line + rel_line - 1)
		return hits
	# 2026-12-30
	# "Extend code1.yoda check to polyglot code and SQL predicates":
	# https://github.com/dmitry-ai/harness/issues/1387
	# @used-by :meth:`PolyglotYodaScanner.__scan_phtml()`
	# @used-by :meth:`PolyglotYodaScanner.scan_hits()`
	@classmethod
	def __scan_sql_strings(cls, toks: list[tuple[str, str, int]]) -> list[int]:
		hits, seen_idx = ([], set())
		for i, (k, v, line) in enumerate(toks):
			if 'ID' == k:
				found = cls.__match_sql_call(toks, i)
				if None is not found:
					seen_idx.add(found[0])
					hits.extend(cls.__scan_sql(found[1], found[2], True))
			elif 'STR' == k and i not in seen_idx and 12 < len(v):
				inner = cls.__unescape_str(v)
				if cls.__is_sql_stmt_str(inner):
					hits.extend(cls.__scan_sql(inner, line, False))
		return hits
	# 2026-12-30
	# "Extend code1.yoda check to polyglot code and SQL predicates":
	# https://github.com/dmitry-ai/harness/issues/1387
	# @used-by :meth:`PolyglotYodaScanner.__tokenize()`
	@staticmethod
	def __skip_comment(text: str, i: int, line: int, mode: str) -> tuple[int, int]:
		n, j, nline = (len(text), i, line)
		if text.startswith('//', i) or ('php' == mode and '#' == text[i]) or ('sql' == mode and text.startswith('--', i)):
			j = text.find('\n', i)
			j = n if -1 == j else j
		elif text.startswith('/*', i):
			end = text.find('*/', i + 2)
			end = n if -1 == end else end + 2
			nline += text.count('\n', i, end)
			j = end
		return (j, nline)
	# 2026-12-30
	# "Extend code1.yoda check to polyglot code and SQL predicates":
	# https://github.com/dmitry-ai/harness/issues/1387
	# @used-by :meth:`PolyglotYodaScanner.__scan_phtml()`
	# @used-by :meth:`PolyglotYodaScanner.__scan_sql()`
	# @used-by :meth:`PolyglotYodaScanner.scan_hits()`
	@classmethod
	def __tokenize(cls, text: str, mode: str, base_line: int) -> list[tuple[str, str, int]]:
		toks: list[tuple[str, str, int]] = []
		i, n, line = (0, len(text), base_line)
		while i < n:
			ch = text[i]
			if ch.isspace():
				line += 1 if '\n' == ch else 0
				i += 1
			else:
				j, line = cls.__skip_comment(text, i, line, mode)
				if j != i:
					i = j
				else:
					tok, i, line = cls.__next_tok(text, i, line, mode)
					toks.append(tok)
		return toks
	# 2026-12-30
	# "Extend code1.yoda check to polyglot code and SQL predicates":
	# https://github.com/dmitry-ai/harness/issues/1387
	# @used-by :meth:`PolyglotYodaScanner.__nth_call_arg_str()`
	# @used-by :meth:`PolyglotYodaScanner.__scan_sql_strings()`
	@staticmethod
	def __unescape_str(raw: str) -> str:
		if 2 <= len(raw) and raw[0] == raw[-1] and raw[0] in {'"', "'"}:
			q = raw[0]
			r = raw[1:-1].replace(f'\\{q}', q).replace('\\\\', '\\')
		else:
			r = raw[1:-1] if 2 <= len(raw) else raw
		return r