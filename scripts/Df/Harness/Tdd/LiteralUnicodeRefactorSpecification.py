# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from Df.Core.lib.fs import df_path_suffix
from Df.Harness.Gate.PolyglotLiteralUnicodeAnalyzer import PolyglotLiteralUnicodeAnalyzer
from Df.Harness.Tdd.CommentDiff import CommentDiff
from Df.Harness.Tdd.MemberOrderRefactorSpecification import MemberOrderRefactorSpecification
# 2027-01-01
# "Exempt verified literal Yoda comparison flips in TDD diff executability":
# https://github.com/dmitry-ai/harness/issues/1619
from Df.Harness.Tdd.YodaLiteralRefactorSpecification import YodaLiteralRefactorSpecification
import ast
import re
import warnings
# 2026-12-31
# "Add LiteralUnicodeRefactorSpecification for verified literal-Unicode diff routing":
# https://github.com/dmitry-ai/harness/issues/1503
class LiteralUnicodeRefactorSpecification:
	# 2027-01-01
	# "Exempt verified literal Yoda comparison flips in TDD diff executability":
	# https://github.com/dmitry-ai/harness/issues/1619
	PURE_REFACTOR_CATEGORIES = frozenset({'literal_unicode_refactor', 'member_order_refactor', 'yoda_literal_refactor'})
	__RE_ESC_RE = re.compile(r'(\\+)(?:u([0-9A-Fa-f]{4})|U([0-9A-Fa-f]{8}))')
	__RE_FUNCS = frozenset({'compile', 'findall', 'finditer', 'fullmatch', 'match', 'search', 'split', 'sub', 'subn'})
	# 2026-12-31
	# "Add LiteralUnicodeRefactorSpecification for verified literal-Unicode diff routing":
	# https://github.com/dmitry-ai/harness/issues/1503
	# @used-by :meth:`LiteralUnicodeRefactorSpecification.__py_re_str_equiv()`
	@staticmethod
	def __decode_py_re_match(m: re.Match[str]) -> str:
		bs = len(m.group(1))
		cp = int(m.group(2) or m.group(3), 16) if 1 == bs % 2 else -1
		return m.group(1)[:-1] + chr(cp) if PolyglotLiteralUnicodeAnalyzer.is_printable_literal_codepoint(cp) else m.group(0)
	# 2026-12-31
	# "Add LiteralUnicodeRefactorSpecification for verified literal-Unicode diff routing":
	# https://github.com/dmitry-ai/harness/issues/1503
	# @used-by :meth:`LiteralUnicodeRefactorSpecification.__lex_equivalent()`
	@staticmethod
	def __is_lit_tok(tok: str) -> bool:
		return bool(tok) and (tok[0] in ("'", '"', '`', '/') or tok.startswith(('<<<', '@"', "@'")))
	# 2026-12-31
	# "Add LiteralUnicodeRefactorSpecification for verified literal-Unicode diff routing":
	# https://github.com/dmitry-ai/harness/issues/1503
	# @used-by :meth:`LiteralUnicodeRefactorSpecification.__py_nodes_equiv()`
	@classmethod
	def __is_py_re_call(cls, node: ast.Call) -> bool:
		return isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name) and 're' == node.func.value.id and node.func.attr in cls.__RE_FUNCS
	# 2026-12-31
	# "Add LiteralUnicodeRefactorSpecification for verified literal-Unicode diff routing":
	# https://github.com/dmitry-ai/harness/issues/1503
	# @used-by :meth:`LiteralUnicodeRefactorSpecification.is_literal_unicode_only()`
	@classmethod
	def __lex_equivalent(cls, rel: str, old_text: str, new_text: str) -> bool:
		lang = CommentDiff.detect_language(rel, content=old_text)
		ol = CommentDiff.lex_language(lang, old_text) if None is not lang else None
		nl = CommentDiff.lex_language(lang, new_text) if None is not lang else None
		if None is ol or None is nl or ol[1] != nl[1] or len(ol[0]) != len(nl[0]):
			r = False
		else:
			r = all((ot == nt or (cls.__is_lit_tok(ot) and cls.__is_lit_tok(nt)) for ot, nt in zip(ol[0], nl[0])))
		return r
	# 2026-12-31
	# "Add LiteralUnicodeRefactorSpecification for verified literal-Unicode diff routing":
	# https://github.com/dmitry-ai/harness/issues/1503
	# @used-by :meth:`LiteralUnicodeRefactorSpecification.is_literal_unicode_only()`
	@classmethod
	def __py_equivalent(cls, old_text: str, new_text: str) -> bool:
		try:
			with warnings.catch_warnings():
				warnings.simplefilter('ignore', SyntaxWarning)
				ot, nt = (ast.parse(old_text.encode('utf-8')), ast.parse(new_text.encode('utf-8')))
			r = cls.__py_nodes_equiv(ot, nt, 0)
		except SyntaxError:
			r = False
		return r
	# 2026-12-31
	# "Add LiteralUnicodeRefactorSpecification for verified literal-Unicode diff routing":
	# https://github.com/dmitry-ai/harness/issues/1503
	# @used-by :meth:`LiteralUnicodeRefactorSpecification.__py_equivalent()`
	# @used-by :meth:`LiteralUnicodeRefactorSpecification.__py_re_call_equiv()`
	@classmethod
	def __py_nodes_equiv(cls, a: Any, b: Any, re_mode: int) -> bool:
		if type(a) is not type(b):
			r = False
		elif isinstance(a, ast.Constant) and isinstance(a.value, str) and isinstance(b.value, str):
			r = a.value == b.value or (0 < re_mode and cls.__py_re_str_equiv(a.value, b.value, 1 == re_mode))
		elif isinstance(a, ast.Call) and cls.__is_py_re_call(a) and cls.__is_py_re_call(b):
			r = cls.__py_re_call_equiv(a, b)
		elif isinstance(a, list):
			r = len(a) == len(b) and all((cls.__py_nodes_equiv(x, y, re_mode) for x, y in zip(a, b)))
		elif isinstance(a, ast.AST):
			child_re = 2 if 0 < re_mode and (isinstance(a, ast.JoinedStr) or (isinstance(a, ast.BinOp) and isinstance(a.op, ast.Add))) else 0
			r = ast.dump(a, include_attributes=False) == ast.dump(b, include_attributes=False) or all((cls.__py_nodes_equiv(getattr(a, f), getattr(b, f), child_re) for f in a._fields))
		else:
			r = a == b
		return r
	# 2026-12-31
	# "Add LiteralUnicodeRefactorSpecification for verified literal-Unicode diff routing":
	# https://github.com/dmitry-ai/harness/issues/1503
	# @used-by :meth:`LiteralUnicodeRefactorSpecification.__py_nodes_equiv()`
	@classmethod
	def __py_re_call_equiv(cls, a: ast.Call, b: ast.Call) -> bool:
		same_fn = cls.__py_nodes_equiv(a.func, b.func, 0)
		same_args = len(a.args) == len(b.args) and all((cls.__py_nodes_equiv(x, y, 1 if 0 == idx else 0) for idx, (x, y) in enumerate(zip(a.args, b.args))))
		same_kw = len(a.keywords) == len(b.keywords) and all((ka.arg == kb.arg and cls.__py_nodes_equiv(ka.value, kb.value, 1 if 'pattern' == ka.arg else 0) for ka, kb in zip(a.keywords, b.keywords)))
		return same_fn and same_args and same_kw
	# 2026-12-31
	# "Add LiteralUnicodeRefactorSpecification for verified literal-Unicode diff routing":
	# https://github.com/dmitry-ai/harness/issues/1503
	# @used-by :meth:`LiteralUnicodeRefactorSpecification.__py_nodes_equiv()`
	@classmethod
	def __py_re_str_equiv(cls, old_val: str, new_val: str, must_compile: bool) -> bool:
		same = cls.__RE_ESC_RE.sub(cls.__decode_py_re_match, old_val) == cls.__RE_ESC_RE.sub(cls.__decode_py_re_match, new_val)
		if (not same) or (not must_compile):
			r = same
		else:
			try:
				r = None is not re.compile(old_val) and None is not re.compile(new_val)
			except re.error:
				r = False
		return r
	# 2026-12-31
	# "Add LiteralUnicodeRefactorSpecification for verified literal-Unicode diff routing":
	# https://github.com/dmitry-ai/harness/issues/1503
	# @used-by :meth:`Df.Harness.Tdd.DiffExecutability.DiffExecutability.__classify_modified_entry()`
	# @used-by :meth:`Df.Harness.Tdd.DiffExecutability.DiffExecutability.__classify_modified_text()`
	# @used-by :meth:`LiteralUnicodeRefactorSpecification.is_pure_refactor()`
	# @used-by tests/201–220/214.py::T214::t4
	@classmethod
	def classify_pure_refactor(cls, path: str | Path, old_text: str | None, new_text: str | None) -> str | None:
		if MemberOrderRefactorSpecification.is_member_order_only(path, old_text, new_text):
			r: str | None = 'member_order_refactor'
		elif cls.is_literal_unicode_only(path, old_text, new_text):
			r = 'literal_unicode_refactor'
		# 2027-01-01
		# "Exempt verified literal Yoda comparison flips in TDD diff executability":
		# https://github.com/dmitry-ai/harness/issues/1619
		elif YodaLiteralRefactorSpecification.is_yoda_literal_only(path, old_text, new_text):
			r = 'yoda_literal_refactor'
		else:
			r = None
		return r
	# 2026-12-31
	# "Add LiteralUnicodeRefactorSpecification for verified literal-Unicode diff routing":
	# https://github.com/dmitry-ai/harness/issues/1503
	# @used-by :meth:`Df.Harness.Tdd.DiffExecutability.DiffExecutability.resolve_land_test_plan()`
	# @used-by tests/201–220/214.py::T214::t4
	# @used-by tests/201–220/214.py::T214::t8
	@classmethod
	def has_pure_refactor_counts(cls, counts: Mapping[str, Any] | None) -> bool:
		return any((0 < int((counts or {}).get(cat) or 0) for cat in cls.PURE_REFACTOR_CATEGORIES))
	# 2026-12-31
	# "Add LiteralUnicodeRefactorSpecification for verified literal-Unicode diff routing":
	# https://github.com/dmitry-ai/harness/issues/1503
	# @used-by :meth:`Df.Harness.Gate.LiteralUnicodeFixer.LiteralUnicodeFixer.fix_source()`
	# @used-by :meth:`Df.Harness.Issue.AcceptanceGate.AcceptanceGate.__is_literal_unicode_only_commit()`
	# @used-by :meth:`LiteralUnicodeRefactorSpecification.classify_pure_refactor()`
	# @used-by tests/201–220/214.py::T214::t2
	# @used-by tests/201–220/214.py::T214::t3
	# @used-by tests/201–220/214.py::T214::t6
	@classmethod
	def is_literal_unicode_only(cls, path: str | Path, old_text: str | None, new_text: str | None) -> bool:
		rel = str(path or '').replace('\\', '/')
		suf = df_path_suffix(rel)
		if (not isinstance(old_text, str)) or (not isinstance(new_text, str)) or old_text == new_text or suf not in PolyglotLiteralUnicodeAnalyzer.ALL_EXTS or (not PolyglotLiteralUnicodeAnalyzer.has_escape_hint(rel, old_text)):
			r = False
		else:
			old_f = PolyglotLiteralUnicodeAnalyzer.analyze_source(rel, old_text)
			new_f = PolyglotLiteralUnicodeAnalyzer.analyze_source(rel, new_text)
			same_dec = len(old_f) > len(new_f) and PolyglotLiteralUnicodeAnalyzer.decode_literal_escapes(rel, old_text) == PolyglotLiteralUnicodeAnalyzer.decode_literal_escapes(rel, new_text)
			r = same_dec and (cls.__py_equivalent(old_text, new_text) if suf in PolyglotLiteralUnicodeAnalyzer.PY_EXTS else cls.__lex_equivalent(rel, old_text, new_text))
		return r
	# 2026-12-31
	# "Add LiteralUnicodeRefactorSpecification for verified literal-Unicode diff routing":
	# https://github.com/dmitry-ai/harness/issues/1503
	# @used-by :meth:`Df.Harness.Arch.DiffCohesionSpecification.DiffCohesionSpecification.__active_prod_files()`
	# @used-by :meth:`Df.Harness.Arch.Enforcement.Enforcement.__is_comment_only_staged()`
	# @used-by :meth:`Df.Harness.Arch.TriggerClassifier.TriggerClassifier.classify_code_change()`
	# @used-by :meth:`Df.Harness.Git.DiffPlanePuritySpecification.DiffPlanePuritySpecification.__classify_one()`
	# @used-by tests/201–220/214.py::T214::t4
	# @used-by tests/201–220/214.py::T214::t8
	@classmethod
	def is_pure_refactor(cls, path: str | Path, old_text: str | None, new_text: str | None) -> bool:
		return None is not cls.classify_pure_refactor(path, old_text, new_text)