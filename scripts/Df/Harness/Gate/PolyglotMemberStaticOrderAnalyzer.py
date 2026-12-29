# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Sequence
from pathlib import Path
from Df.Core.lib.fs import df_path_suffix
from Df.Harness.Gate.PhpJsMemberOrderScanner import PhpJsMemberOrderScanner
from Df.Harness.Xref.Java.Lexer import Lexer as JavaLexer
from Df.Harness.Xref.Java.Model import Model as JavaModel
import ast
# 2026-12-29
# "Enforce polyglot non-static-before-static class member ordering via AspectCatalog gate":
# https://github.com/dmitry-ai/harness/issues/1240
class PolyglotMemberStaticOrderAnalyzer:
	JAVA_EXTS = frozenset({'.java'})
	JS_EXTS = frozenset({'.cjs', '.js', '.jsx', '.mjs', '.ts', '.tsx'})
	PHP_EXTS = frozenset({'.php', '.phtml'})
	PY_EXTS = frozenset({'.py'})
	ALL_EXTS = PY_EXTS | PHP_EXTS | JS_EXTS | JAVA_EXTS
	__PY_STATIC_DECS = frozenset({'classmethod', 'staticmethod'})
	# 2026-12-29
	# "Enforce polyglot non-static-before-static class member ordering via AspectCatalog gate":
	# https://github.com/dmitry-ai/harness/issues/1240
	# @used-by :meth:`PolyglotMemberStaticOrderAnalyzer.analyze_source()`
	@classmethod
	def __extract_java(cls, rel_path: str, source: str) -> dict[str, list[tuple[bool, int, str]]]:
		finfo = JavaModel.index_file(rel_path, source or '')
		toks, scopes = (finfo['tokens'], {})
		for dinfo in finfo['defs']:
			p_open = cls.__find_java_method_paren(toks, dinfo['lineno'], dinfo['body_start'], dinfo['name'])
			if -1 != p_open:
				is_s = False if dinfo['is_ctor'] else cls.__java_header_is_static(toks, p_open)
				scopes.setdefault(f"{dinfo['type_fqn']}:methods", []).append((is_s, int(dinfo['lineno']), dinfo['name']))
		return scopes
	# 2026-12-29
	# "Enforce polyglot non-static-before-static class member ordering via AspectCatalog gate":
	# https://github.com/dmitry-ai/harness/issues/1240
	# @used-by :meth:`PolyglotMemberStaticOrderAnalyzer.analyze_source()`
	@classmethod
	def __extract_python(cls, source: str, *, ast_tree: ast.AST | None=None) -> dict[str, list[tuple[bool, int, str]]]:
		if None is not ast_tree:
			tree: ast.AST | None = ast_tree
		else:
			try:
				tree = ast.parse(source or '')
			except SyntaxError:
				tree = None
		scopes: dict[str, list[tuple[bool, int, str]]] = {}
		if None is not tree:
			cls.__walk_py_classes(tree, '', scopes)
		return scopes
	# 2026-12-29
	# "Enforce polyglot non-static-before-static class member ordering via AspectCatalog gate":
	# https://github.com/dmitry-ai/harness/issues/1240
	# @used-by :meth:`PolyglotMemberStaticOrderAnalyzer.__extract_java()`
	@staticmethod
	def __find_java_method_paren(toks: list[tuple[str, str, int]], lineno: int, body_start: int, mname: str) -> int:
		r = -1
		for i in range(min(body_start, len(toks)) - 1, 0, -1):
			if toks[i][2] < lineno:
				break
			if '(' == toks[i][1] and mname == toks[i - 1][1] and lineno == toks[i - 1][2]:
				r = i
				break
		return r
	# 2026-12-29
	# "Enforce polyglot non-static-before-static class member ordering via AspectCatalog gate":
	# https://github.com/dmitry-ai/harness/issues/1240
	# @used-by :meth:`PolyglotMemberStaticOrderAnalyzer.__extract_java()`
	@classmethod
	def __java_header_is_static(cls, toks: list[tuple[str, str, int]], p_open: int) -> bool:
		i, r = (cls.__java_header_start(toks, p_open), False)
		while i < p_open:
			if '@' == toks[i][1]:
				i = JavaLexer.skip_annotation(toks, i, p_open)
			elif 'word' == toks[i][0] and 'static' == toks[i][1]:
				r = True
				break
			else:
				i += 1
		return r
	# 2026-12-29
	# "Enforce polyglot non-static-before-static class member ordering via AspectCatalog gate":
	# https://github.com/dmitry-ai/harness/issues/1240
	# @used-by :meth:`PolyglotMemberStaticOrderAnalyzer.__java_header_is_static()`
	@staticmethod
	def __java_header_start(toks: list[tuple[str, str, int]], p_open: int) -> int:
		start, pdepth = (p_open - 1, 0)
		while 0 <= start:
			t = toks[start][1]
			if ')' == t:
				pdepth += 1
			elif '(' == t and 0 < pdepth:
				pdepth -= 1
			elif 0 == pdepth and t in (';', '{', '}'):
				break
			start -= 1
		return start + 1
	# 2026-12-29
	# "Enforce polyglot non-static-before-static class member ordering via AspectCatalog gate":
	# https://github.com/dmitry-ai/harness/issues/1240
	# @used-by :meth:`PolyglotMemberStaticOrderAnalyzer.__walk_py_classes()`
	@classmethod
	def __py_class_methods(cls, node: ast.ClassDef) -> list[tuple[bool, int, str]]:
		return [(cls.__py_is_static_method(m), int(m.lineno), m.name) for m in node.body if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))]
	# 2026-12-29
	# "Enforce polyglot non-static-before-static class member ordering via AspectCatalog gate":
	# https://github.com/dmitry-ai/harness/issues/1240
	# @used-by :meth:`PolyglotMemberStaticOrderAnalyzer.__py_class_methods()`
	@classmethod
	def __py_is_static_method(cls, fn_node: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
		r = False
		for dec in fn_node.decorator_list:
			name = dec.id if isinstance(dec, ast.Name) else (dec.attr if isinstance(dec, ast.Attribute) else '')
			if name in cls.__PY_STATIC_DECS:
				r = True
				break
		return r
	# 2026-12-29
	# "Enforce polyglot non-static-before-static class member ordering via AspectCatalog gate":
	# https://github.com/dmitry-ai/harness/issues/1240
	# @used-by :meth:`PolyglotMemberStaticOrderAnalyzer.analyze_source()`
	@staticmethod
	def __scope_violations(scopes: dict[str, list[tuple[bool, int, str]]]) -> dict[str, list[tuple[int, str, str]]]:
		out: dict[str, list[tuple[int, str, str]]] = {}
		for key, members in scopes.items():
			first_static = ''
			errs: list[tuple[int, str, str]] = []
			for is_static, lineno, name in members:
				if is_static and (not first_static):
					first_static = name
				elif (not is_static) and first_static:
					errs.append((lineno, name, first_static))
			if errs:
				out[key] = errs
		return out
	# 2026-12-29
	# "Enforce polyglot non-static-before-static class member ordering via AspectCatalog gate":
	# https://github.com/dmitry-ai/harness/issues/1240
	# @used-by :meth:`PolyglotMemberStaticOrderAnalyzer.__extract_python()`
	@classmethod
	def __walk_py_classes(cls, node: ast.AST, prefix: str, scopes: dict[str, list[tuple[bool, int, str]]]) -> None:
		for child in getattr(node, 'body', ()):
			if isinstance(child, ast.ClassDef):
				qname = f'{prefix}.{child.name}' if prefix else child.name
				items = cls.__py_class_methods(child)
				if items:
					scopes[f'{qname}:methods'] = items
				cls.__walk_py_classes(child, qname, scopes)
			elif isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
				cls.__walk_py_classes(child, f'{prefix}.{child.name}' if prefix else child.name, scopes)
	# 2026-12-29
	# "Enforce polyglot non-static-before-static class member ordering via AspectCatalog gate":
	# https://github.com/dmitry-ai/harness/issues/1240
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1MemberStaticOrderCheck.Code1MemberStaticOrderCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Gate.PythonMemberOrderFixer.PythonMemberOrderFixer.fix_python_source()`
	# @used-by :meth:`Df.Harness.Tdd.MemberOrderRefactorSpecification.MemberOrderRefactorSpecification.__strictly_reduces_violations()`
	# @used-by :meth:`PolyglotMemberStaticOrderAnalyzer.check()`
	# @used-by :meth:`PolyglotMemberStaticOrderAnalyzer.check_analyzed()`
	@classmethod
	def analyze_source(cls, rel_path: str, source: str, *, ast_tree: ast.AST | None=None, js_tokens: Sequence[tuple[str, str, int]] | None=None) -> dict[str, list[tuple[int, str, str]]]:
		suf = df_path_suffix(rel_path)
		if suf in cls.PY_EXTS:
			raw = cls.__extract_python(source, ast_tree=ast_tree)
		elif suf in cls.PHP_EXTS:
			raw = PhpJsMemberOrderScanner.extract_php(source)
		elif suf in cls.JS_EXTS:
			raw = PhpJsMemberOrderScanner.extract_js(source, tokens=js_tokens)
		elif suf in cls.JAVA_EXTS:
			raw = cls.__extract_java(rel_path, source)
		else:
			raw = {}
		return cls.__scope_violations(raw)
	# 2026-12-29
	# "Enforce polyglot non-static-before-static class member ordering via AspectCatalog gate":
	# https://github.com/dmitry-ai/harness/issues/1240
	# @used-by :meth:`Df.Harness.Gate.PythonMemberOrderFixer.PythonMemberOrderFixer.audit_repo()`
	# @used-by tests/121–140/130.py::T130::t1
	# @used-by tests/121–140/130.py::T130::t2
	# @used-by tests/121–140/130.py::T130::t3
	# @used-by tests/121–140/130.py::T130::t4
	# @used-by tests/121–140/130.py::T130::t5
	# @used-by tests/121–140/131.py::T131::t4
	@classmethod
	def check(cls, rel_path: str, source: str, *, baseline_source: str | None=None, js_tokens: Sequence[tuple[str, str, int]] | None=None) -> list[str]:
		cur = cls.analyze_source(rel_path, source, js_tokens=js_tokens)
		return cls.check_analyzed(rel_path, cur, baseline_source=baseline_source) if cls.has_violations(cur) else []
	# 2026-12-29
	# "Enforce polyglot non-static-before-static class member ordering via AspectCatalog gate":
	# https://github.com/dmitry-ai/harness/issues/1240
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1MemberStaticOrderCheck.Code1MemberStaticOrderCheck.evaluate()`
	# @used-by :meth:`PolyglotMemberStaticOrderAnalyzer.check()`
	@classmethod
	def check_analyzed(cls, rel_path: str, cur: dict[str, list[tuple[int, str, str]]], *, baseline_source: str | None=None) -> list[str]:
		rel_label = Path(rel_path).as_posix()
		base = cls.analyze_source(rel_path, baseline_source) if None is not baseline_source else {}
		errs: list[str] = []
		for scope, items in cur.items():
			base_cnt = len(base.get(scope, ()))
			if base_cnt < len(items):
				ln, mname, sname = items[base_cnt]
				errs.append(f"CODE-1 ({rel_label}:{ln}): Non-static member '{mname}' in {scope} appears after static member '{sname}'; place all non-static (instance) members before static members (code1.member_static_order)")
		return errs
	# 2026-12-29
	# "Enforce polyglot non-static-before-static class member ordering via AspectCatalog gate":
	# https://github.com/dmitry-ai/harness/issues/1240
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1MemberStaticOrderCheck.Code1MemberStaticOrderCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Gate.PythonMemberOrderFixer.PythonMemberOrderFixer.fix_python_source()`
	# @used-by :meth:`PolyglotMemberStaticOrderAnalyzer.check()`
	@staticmethod
	def has_violations(cur: dict[str, list[tuple[int, str, str]]]) -> bool:
		return any(cur.values())