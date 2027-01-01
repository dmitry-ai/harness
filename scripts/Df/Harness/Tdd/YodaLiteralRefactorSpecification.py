# 2027-01-01 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Core.lib.fs import df_path_suffix
from Df.Harness.Gate.PolyglotYodaScanner import PolyglotYodaScanner
from Df.Harness.Tdd.CommentDiff import CommentDiff
import ast
import re
# 2027-01-01
# "Exempt verified literal Yoda comparison flips in TDD diff executability":
# https://github.com/dmitry-ai/harness/issues/1619
class YodaLiteralRefactorSpecification:
	CODE_EXTS = frozenset({'.cjs', '.java', '.js', '.jsx', '.mjs', '.php', '.phtml', '.ts', '.tsx'})
	PY_EXTS = frozenset({'.py'})
	SUPPORTED_EXTS = PY_EXTS | CODE_EXTS
	__ASI_STMT_KW = frozenset({'break', 'class', 'const', 'continue', 'export', 'for', 'function', 'if', 'import', 'let', 'return', 'switch', 'throw', 'try', 'var', 'while'})
	__DISALLOWED_ATOM_KW = frozenset({'and', 'as', 'await', 'break', 'case', 'catch', 'class', 'const', 'continue', 'default', 'do', 'echo', 'else', 'elseif', 'export', 'extends', 'finally', 'for', 'foreach', 'function', 'if', 'implements', 'import', 'in', 'instanceof', 'interface', 'let', 'new', 'of', 'or', 'print', 'private', 'protected', 'public', 'return', 'switch', 'throw', 'trait', 'try', 'typeof', 'use', 'var', 'void', 'while', 'yield'})
	__FLIP_OP = {'!=': '!=', '!==': '!==', '<': '>', '<=': '>=', '==': '==', '===': '===', '>': '<', '>=': '<='}
	__JS_CONST_WORDS = frozenset({'false', 'null', 'true', 'undefined'})
	__MULTI_OPS = ('!==', '===', '!=', '<=', '==', '>=', '&&', '||', '??', '->', '::', '=>', '?.', '<<', '>>', '+=', '-=', '*=', '/=', '.=', '**')
	__NUM_RE = re.compile(r'^(?:0[xXbBoO][0-9A-Fa-f_]+|\d[\d_]*(?:\.[\d_]+)?(?:[eE][+-]?\d+)?)$')
	__PHP_CONST_WORDS = frozenset({'false', 'null', 'true'})
	__PY_CODING_RE = re.compile(r'coding[:=]\s*[-\w.]+')
	__PY_FLIP: dict[type[ast.cmpop], type[ast.cmpop]] = {ast.Eq: ast.Eq, ast.Gt: ast.Lt, ast.GtE: ast.LtE, ast.Is: ast.Is, ast.IsNot: ast.IsNot, ast.Lt: ast.Gt, ast.LtE: ast.GtE, ast.NotEq: ast.NotEq}
	__SAFE_LEFT = frozenset({'(', ',', ':', ';', '<?=', '<?php', '=', '=>', '?', '??', '[', '{', '&&', '||', '+=', '-=', '.=', 'and', 'case', 'do', 'echo', 'else', 'or', 'print', 'return', 'throw', 'yield'})
	__SAFE_RIGHT = frozenset({')', ',', ':', ';', '?', '??', '?>', ']', '}', '&&', '||', 'and', 'or'})
	# 2027-01-01
	# "Exempt verified literal Yoda comparison flips in TDD diff executability":
	# https://github.com/dmitry-ai/harness/issues/1619
	# @used-by :meth:`YodaLiteralRefactorSpecification.__lex_equivalent()`
	@classmethod
	def __group_ops(cls, raw: tuple[str, ...]) -> list[str]:
		out, i, n = ([], 0, len(raw))
		while i < n:
			hit = next((op for op in cls.__MULTI_OPS if i + len(op) <= n and ''.join(raw[i:i + len(op)]) == op), '')
			if hit:
				out.append(hit)
				i += len(hit)
			else:
				out.append(raw[i])
				i += 1
		return out
	# 2027-01-01
	# "Exempt verified literal Yoda comparison flips in TDD diff executability":
	# https://github.com/dmitry-ai/harness/issues/1619
	# @used-by :meth:`YodaLiteralRefactorSpecification.__is_pure_str()`
	@staticmethod
	def __has_unescaped_dollar(inner: str) -> bool:
		i, n, r = (0, len(inner), False)
		while i < n:
			if '\\' == inner[i]:
				i += 2
			elif '$' == inner[i]:
				r = True
				break
			else:
				i += 1
		return r
	# 2027-01-01
	# "Exempt verified literal Yoda comparison flips in TDD diff executability":
	# https://github.com/dmitry-ai/harness/issues/1619
	# @used-by :meth:`YodaLiteralRefactorSpecification.__parse_literal()`
	@classmethod
	def __is_const_word(cls, tok: str, lang: str) -> bool:
		if 'php' == lang:
			r = tok.lower() in cls.__PHP_CONST_WORDS
		elif lang in ('javascript', 'typescript'):
			r = tok in cls.__JS_CONST_WORDS
		elif 'java' == lang:
			r = tok in cls.__PHP_CONST_WORDS
		else:
			r = False
		return r
	# 2027-01-01
	# "Exempt verified literal Yoda comparison flips in TDD diff executability":
	# https://github.com/dmitry-ai/harness/issues/1619
	# @used-by :meth:`YodaLiteralRefactorSpecification.__parse_atom_expr()`
	# @used-by :meth:`YodaLiteralRefactorSpecification.__parse_atom_head()`
	@staticmethod
	def __is_ident(tok: str) -> bool:
		return bool(tok) and (tok[0].isalpha() or tok[0] in ('_', '$'))
	# 2027-01-01
	# "Exempt verified literal Yoda comparison flips in TDD diff executability":
	# https://github.com/dmitry-ai/harness/issues/1619
	# @used-by :meth:`YodaLiteralRefactorSpecification.__parse_literal()`
	@classmethod
	def __is_pure_str(cls, tok: str, is_php: bool) -> bool:
		if 2 > len(tok) or tok[0] != tok[-1]:
			r = False
		elif "'" == tok[0]:
			r = True
		elif '"' == tok[0]:
			r = (not is_php) or (not cls.__has_unescaped_dollar(tok[1:-1]))
		elif '`' == tok[0]:
			r = (not is_php) and ('${' not in tok)
		else:
			r = False
		return r
	# 2027-01-01
	# "Exempt verified literal Yoda comparison flips in TDD diff executability":
	# https://github.com/dmitry-ai/harness/issues/1619
	# @used-by :meth:`YodaLiteralRefactorSpecification.__py_compare_eq()`
	@staticmethod
	def __is_py_pure_literal(node: ast.AST) -> bool:
		if isinstance(node, ast.Constant):
			r = True
		elif isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
			r = isinstance(node.operand, ast.Constant) and isinstance(node.operand.value, (int, float)) and (not isinstance(node.operand.value, bool))
		else:
			r = False
		return r
	# 2027-01-01
	# "Exempt verified literal Yoda comparison flips in TDD diff executability":
	# https://github.com/dmitry-ai/harness/issues/1619
	# @used-by :meth:`YodaLiteralRefactorSpecification.__match_yoda_flip()`
	@classmethod
	def __is_safe_left(cls, toks: list[str], idx: int) -> bool:
		k = idx - 1
		while 0 <= k and '\n' == toks[k]:
			k -= 1
		return 0 > k or toks[k] in cls.__SAFE_LEFT
	# 2027-01-01
	# "Exempt verified literal Yoda comparison flips in TDD diff executability":
	# https://github.com/dmitry-ai/harness/issues/1619
	# @used-by :meth:`YodaLiteralRefactorSpecification.__match_yoda_flip()`
	@classmethod
	def __is_safe_right(cls, toks: list[str], idx: int) -> bool:
		k, n = (idx, len(toks))
		while k < n and '\n' == toks[k]:
			k += 1
		return k >= n or toks[k] in cls.__SAFE_RIGHT or (k > idx and toks[k] in cls.__ASI_STMT_KW)
	# 2027-01-01
	# "Exempt verified literal Yoda comparison flips in TDD diff executability":
	# https://github.com/dmitry-ai/harness/issues/1619
	# @used-by :meth:`YodaLiteralRefactorSpecification.is_yoda_literal_only()`
	@classmethod
	def __lex_equivalent(cls, rel: str, old_text: str, new_text: str) -> bool:
		old_hits, new_hits = (PolyglotYodaScanner.scan_hits(rel, old_text), PolyglotYodaScanner.scan_hits(rel, new_text))
		lang = CommentDiff.detect_language(rel, content=old_text) if len(old_hits) >= len(new_hits) else None
		ol = CommentDiff.lex_language(lang, old_text) if None is not lang else None
		nl = CommentDiff.lex_language(lang, new_text) if None is not lang else None
		if None is ol or None is nl or None is lang:
			r = False
		else:
			r = cls.__tokens_yoda_equiv(cls.__group_ops(ol[0]), cls.__group_ops(nl[0]), lang)
		return r
	# 2027-01-01
	# "Exempt verified literal Yoda comparison flips in TDD diff executability":
	# https://github.com/dmitry-ai/harness/issues/1619
	# @used-by :meth:`YodaLiteralRefactorSpecification.__parse_atom_expr()`
	# @used-by :meth:`YodaLiteralRefactorSpecification.__parse_atom_head()`
	@staticmethod
	def __match_balanced(toks: list[str], start: int, open_ch: str, close_ch: str) -> int:
		depth, i, n, r = (0, start, len(toks), -1)
		while i < n:
			if open_ch == toks[i]:
				depth += 1
			elif close_ch == toks[i]:
				depth -= 1
				if 0 == depth:
					r = i
					break
			i += 1
		return r
	# 2027-01-01
	# "Exempt verified literal Yoda comparison flips in TDD diff executability":
	# https://github.com/dmitry-ai/harness/issues/1619
	# @used-by :meth:`YodaLiteralRefactorSpecification.__tokens_yoda_equiv()`
	@classmethod
	def __match_yoda_flip(cls, old_t: list[str], new_t: list[str], pos: tuple[int, int], lang: str) -> tuple[int, int] | None:
		i, j = pos
		r: tuple[int, int] | None = None
		if cls.__is_safe_left(old_t, i) and cls.__is_safe_left(new_t, j):
			j_lit = cls.__parse_literal(new_t, j, lang)
			new_op = new_t[j_lit] if 0 < j_lit < len(new_t) else ''
			old_op = cls.__FLIP_OP.get(new_op, '')
			i_exp = cls.__parse_atom_expr(old_t, i, lang) if old_op else -1
			if 0 < i_exp < len(old_t) and old_op == old_t[i_exp]:
				lit, exp = (new_t[j:j_lit], old_t[i:i_exp])
				i_end, j_end = (i_exp + 1 + len(lit), j_lit + 1 + len(exp))
				ok_s = old_t[i_exp + 1:i_end] == lit and new_t[j_lit + 1:j_end] == exp
				if ok_s and cls.__is_safe_right(old_t, i_end) and cls.__is_safe_right(new_t, j_end):
					r = (i_end, j_end)
		return r
	# 2027-01-01
	# "Exempt verified literal Yoda comparison flips in TDD diff executability":
	# https://github.com/dmitry-ai/harness/issues/1619
	# @used-by :meth:`YodaLiteralRefactorSpecification.__match_yoda_flip()`
	@classmethod
	def __parse_atom_expr(cls, toks: list[str], start: int, lang: str) -> int:
		p, n, mem_ops = (start, len(toks), ('->', '::') if 'php' == lang else ('.', '?.', '::'))
		while p < n and toks[p] in ('!', '~'):
			p += 1
		p = cls.__parse_atom_head(toks, p, lang)
		while 0 < p < n:
			if toks[p] in ('(', '['):
				end = cls.__match_balanced(toks, p, toks[p], ')' if '(' == toks[p] else ']')
				p = -1 if 0 > end else end + 1
			elif toks[p] in mem_ops and p + 1 < n and cls.__is_ident(toks[p + 1]):
				p += 2
			else:
				break
		return p
	# 2027-01-01
	# "Exempt verified literal Yoda comparison flips in TDD diff executability":
	# https://github.com/dmitry-ai/harness/issues/1619
	# @used-by :meth:`YodaLiteralRefactorSpecification.__parse_atom_expr()`
	@classmethod
	def __parse_atom_head(cls, toks: list[str], p: int, lang: str) -> int:
		n, r = (len(toks), -1)
		if p < n and '(' == toks[p]:
			end = cls.__match_balanced(toks, p, '(', ')')
			r = -1 if 0 > end else end + 1
		elif p < n and cls.__is_ident(toks[p]) and toks[p].lower() not in cls.__DISALLOWED_ATOM_KW and 0 > cls.__parse_literal(toks, p, lang):
			r = p + 1
			while 'php' == lang and r + 1 < n and '\\' == toks[r] and cls.__is_ident(toks[r + 1]):
				r += 2
		return r
	# 2027-01-01
	# "Exempt verified literal Yoda comparison flips in TDD diff executability":
	# https://github.com/dmitry-ai/harness/issues/1619
	# @used-by :meth:`YodaLiteralRefactorSpecification.__match_yoda_flip()`
	# @used-by :meth:`YodaLiteralRefactorSpecification.__parse_atom_head()`
	@classmethod
	def __parse_literal(cls, toks: list[str], idx: int, lang: str) -> int:
		n, r = (len(toks), -1)
		if idx < n:
			tok = toks[idx]
			if tok in ('+', '-') and idx + 1 < n and None is not cls.__NUM_RE.match(toks[idx + 1]):
				r = idx + 2
			elif None is not cls.__NUM_RE.match(tok) or cls.__is_const_word(tok, lang) or cls.__is_pure_str(tok, 'php' == lang):
				r = idx + 1
		return r
	# 2027-01-01
	# "Exempt verified literal Yoda comparison flips in TDD diff executability":
	# https://github.com/dmitry-ai/harness/issues/1619
	# @used-by :meth:`YodaLiteralRefactorSpecification.__py_node_eq()`
	@classmethod
	def __py_compare_eq(cls, a: ast.Compare, b: ast.Compare, flips: list[int]) -> bool:
		same = len(a.ops) == len(b.ops) and all((type(oa) is type(ob) for oa, ob in zip(a.ops, b.ops))) and cls.__py_node_eq(a.left, b.left, flips) and cls.__py_node_eq(a.comparators, b.comparators, flips)
		if same:
			r = True
		elif 1 == len(a.ops) and 1 == len(b.ops) and type(b.ops[0]) is cls.__PY_FLIP.get(type(a.ops[0])) and cls.__is_py_pure_literal(a.comparators[0]) and (not cls.__is_py_pure_literal(a.left)):
			r = cls.__py_node_eq(a.left, b.comparators[0], flips) and cls.__py_node_eq(a.comparators[0], b.left, flips)
			if r:
				flips[0] += 1
		else:
			r = False
		return r
	# 2027-01-01
	# "Exempt verified literal Yoda comparison flips in TDD diff executability":
	# https://github.com/dmitry-ai/harness/issues/1619
	# @used-by :meth:`YodaLiteralRefactorSpecification.is_yoda_literal_only()`
	@classmethod
	def __py_equivalent(cls, old_text: str, new_text: str) -> bool:
		ctrl = lambda s: tuple(((i, ln) for i, ln in enumerate(s.splitlines()[:2], 1) if (1 == i and ln.startswith('#!')) or (ln.lstrip().startswith('#') and None is not cls.__PY_CODING_RE.search(ln))))
		try:
			flips = [0]
			r = ctrl(old_text) == ctrl(new_text) and cls.__py_node_eq(ast.parse(old_text).body, ast.parse(new_text).body, flips) and 0 < flips[0]
		except SyntaxError:
			r = False
		return r
	# 2027-01-01
	# "Exempt verified literal Yoda comparison flips in TDD diff executability":
	# https://github.com/dmitry-ai/harness/issues/1619
	# @used-by :meth:`YodaLiteralRefactorSpecification.__py_compare_eq()`
	# @used-by :meth:`YodaLiteralRefactorSpecification.__py_equivalent()`
	@classmethod
	def __py_node_eq(cls, a: Any, b: Any, flips: list[int]) -> bool:
		if type(a) is not type(b):
			r = False
		elif isinstance(a, ast.Compare):
			r = cls.__py_compare_eq(a, b, flips)
		elif isinstance(a, list):
			r = len(a) == len(b) and all((cls.__py_node_eq(x, y, flips) for x, y in zip(a, b)))
		elif isinstance(a, ast.AST):
			r = ast.dump(a, include_attributes=False) == ast.dump(b, include_attributes=False) or all((cls.__py_node_eq(getattr(a, f), getattr(b, f), flips) for f in a._fields))
		else:
			r = a == b
		return r
	# 2027-01-01
	# "Exempt verified literal Yoda comparison flips in TDD diff executability":
	# https://github.com/dmitry-ai/harness/issues/1619
	# @used-by :meth:`YodaLiteralRefactorSpecification.__lex_equivalent()`
	@classmethod
	def __tokens_yoda_equiv(cls, old_t: list[str], new_t: list[str], lang: str) -> bool:
		i, j, flips, ok = (0, 0, 0, True)
		while i < len(old_t) and j < len(new_t) and ok:
			if old_t[i] == new_t[j]:
				i, j = (i + 1, j + 1)
			elif None is not (step := cls.__match_yoda_flip(old_t, new_t, (i, j), lang)):
				i, j, flips = (step[0], step[1], flips + 1)
			else:
				ok = False
		return ok and i == len(old_t) and j == len(new_t) and 0 < flips
	# 2027-01-01
	# "Exempt verified literal Yoda comparison flips in TDD diff executability":
	# https://github.com/dmitry-ai/harness/issues/1619
	# @used-by :meth:`Df.Harness.Tdd.LiteralUnicodeRefactorSpecification.LiteralUnicodeRefactorSpecification.classify_pure_refactor()`
	# @used-by tests/201–220/214.py::T214::t10
	# @used-by tests/201–220/214.py::T214::t11
	# @used-by tests/201–220/214.py::T214::t9
	@classmethod
	def is_yoda_literal_only(cls, path: str | Path, old_text: str | None, new_text: str | None) -> bool:
		rel = str(path or '').replace('\\', '/')
		suf = df_path_suffix(rel)
		if (not isinstance(old_text, str)) or (not isinstance(new_text, str)) or old_text == new_text or suf not in cls.SUPPORTED_EXTS:
			r = False
		elif suf in cls.PY_EXTS:
			r = cls.__py_equivalent(old_text, new_text)
		else:
			r = cls.__lex_equivalent(rel, old_text, new_text)
		return r