# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Core.lib.fs import df_path_suffix
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.Aspect.ViolationRatchet import ViolationRatchet
from Df.Harness.Gate.NonPyCodeStyleSpecification import NonPyCodeStyleSpecification
import re
# 2026-12-30
# "Forbid stringified class names across all languages": https://github.com/dmitry-ai/harness/issues/1346
class Code1StringifiedClassNameCheck:
	ASPECT_ID = 'code1.stringified_class_name'
	RULE_REF = 'CODE-1'
	__DOT_PASCAL_RE = re.compile(r'^[A-Z][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)+\.[A-Z][A-Za-z0-9_]*[a-z][A-Za-z0-9_]*$')
	__EXEMPT_CALLS = frozenset({'AspectSpec', 'find_spec', 'import_module', 'patch'})
	__EXEMPT_SUFFIXES = (
		'appregistry.py',
		'aspectcatalog.py',
		'cli_registry_defs.py',
		'code1stringifiedclassnamecheck.py',
		'harnessgatespecs.py',
		'hook_budget_ops.py',
	)
	__HINT_RE = re.compile(r'''['"`]\s*(?:\\{0,2}[A-Z][A-Za-z0-9_]*\\[A-Za-z0-9_\\]+|[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)+\.[A-Z][A-Za-z0-9_]*[a-z])''')
	__JAVA_FQCN_RE = re.compile(r'^(?:android|app|com|dev|edu|gov|io|jakarta|java|javax|kotlin|net|org|scala)\.[a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*)*\.[A-Z][A-Za-z0-9_]*[a-z][A-Za-z0-9_]*$')
	__PHP_EXTS = frozenset({'.php', '.phtml'})
	__PHP_FQCN_RE = re.compile(r'^\\?[A-Z][A-Za-z0-9_]*(?:\\[A-Z][A-Za-z0-9_]*)+\\[A-Z][A-Za-z0-9_]*[a-z][A-Za-z0-9_]*$')
	__PY_PEP8_RE = re.compile(r'^(?!com\.|org\.|net\.|io\.|gov\.|edu\.)[a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*)+\.[A-Z][A-Za-z0-9_]*[a-z][A-Za-z0-9_]*$')
	__SUPPORTED_EXTS = frozenset({'.cjs', '.java', '.js', '.jsx', '.mjs', '.php', '.phtml', '.py', '.ts', '.tsx'})
	# 2026-12-30
	# "Forbid stringified class names across all languages":
	# https://github.com/dmitry-ai/harness/issues/1346
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.__non_py_code_style_specs()`
	# @used-by tests/161–180/172.py::T172::t3
	# @used-by tests/161–180/172.py::T172::t5
	# @used-by tests/161–180/172.py::T172::t6
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		rel = NonPyCodeStyleSpecification.rel_for_context(ctx)
		suf = df_path_suffix(rel)
		raw = ctx.raw_text()
		out: tuple[Violation, ...] = ()
		if self.__is_candidate(ctx, rel, suf, raw):
			tree = ctx.py_ast() if '.py' == suf else None
			found = self.__eval_raw(rel, raw, py_tree=tree)
			if found:
				base = self.__resolve_baseline(ctx)
				out = ViolationRatchet.filter_new(found, self.__eval_raw(rel, base)) if None is not base else found
		return out
	# 2026-12-30
	# "Forbid stringified class names across all languages":
	# https://github.com/dmitry-ai/harness/issues/1346
	# @used-by :meth:`Code1StringifiedClassNameCheck.__extract_py_strings()`
	@classmethod
	def __collect_mod_vars(cls, tree: Any) -> frozenset[str]:
		import ast
		names: set[str] = set()
		for node in ast.walk(tree):
			if isinstance(node, ast.For) and isinstance(node.iter, ast.Name) and any((cls.__refs_mod_api(s) for s in node.body)):
				names.add(node.iter.id)
		return frozenset(names)
	# 2026-12-30
	# "Forbid stringified class names across all languages":
	# https://github.com/dmitry-ai/harness/issues/1346
	# @used-by :meth:`Code1StringifiedClassNameCheck.evaluate()`
	@classmethod
	def __eval_raw(cls, rel: str, raw: str, *, py_tree: Any=None) -> tuple[Violation, ...]:
		return tuple((Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=cls.format_message(rel, fqcn), fingerprint=fp) for fp, fqcn in cls.findings(rel, raw, py_tree=py_tree)))
	# 2026-12-30
	# "Forbid stringified class names across all languages":
	# https://github.com/dmitry-ai/harness/issues/1346
	# @used-by :meth:`Code1StringifiedClassNameCheck.findings()`
	@classmethod
	def __extract_lexed_strings(cls, norm: str, source: str) -> list[str]:
		from Df.Harness.Tdd.CommentDiff import CommentDiff
		lang = CommentDiff.detect_language(norm, content=source)
		lexed = CommentDiff.lex_language(lang, source) if None is not lang else None
		out: list[str] = []
		if None is not lexed:
			toks = [t for t in lexed[0] if '\n' != t]
			for i, tok in enumerate(toks):
				if cls.__is_non_import_string(toks, i, tok):
					body = tok[3:-3] if tok.startswith('"""') and tok.endswith('"""') and 6 <= len(tok) else tok[1:-1]
					out.append(body.replace('\\\\', '\\'))
		return out
	# 2026-12-30
	# "Forbid stringified class names across all languages":
	# https://github.com/dmitry-ai/harness/issues/1346
	# @used-by :meth:`Code1StringifiedClassNameCheck.findings()`
	@classmethod
	def __extract_py_strings(cls, source: str, py_tree: Any) -> list[str]:
		import ast
		tree = py_tree
		if None is tree:
			try:
				tree = ast.parse(source)
			except SyntaxError:
				tree = None
		out: list[str] = []
		if None is not tree:
			cls.__walk_py_node(tree, source.splitlines(), out, cls.__collect_mod_vars(tree))
		return out
	# 2026-12-30
	# "Forbid stringified class names across all languages":
	# https://github.com/dmitry-ai/harness/issues/1346
	# @used-by :meth:`Code1StringifiedClassNameCheck.__is_exempt_py_node()`
	@classmethod
	def __has_sys_modules_child(cls, node: Any) -> bool:
		import ast
		return any((cls.__is_sys_modules(ch) for ch in ast.iter_child_nodes(node)))
	# 2026-12-30
	# "Forbid stringified class names across all languages":
	# https://github.com/dmitry-ai/harness/issues/1346
	# @used-by :meth:`Code1StringifiedClassNameCheck.evaluate()`
	@classmethod
	def __is_candidate(cls, ctx: StageContext, rel: str, suf: str, raw: str) -> bool:
		ok_path = suf in cls.__SUPPORTED_EXTS and (not rel.casefold().startswith(('ꘖ/', 'ꙮ/', '.git/'))) and (not cls.__is_exempt_file(rel))
		has_hint = ('.' in raw) if '.py' == suf else (('\\' in raw or '.' in raw) and None is not cls.__HINT_RE.search(raw))
		return ok_path and has_hint and (not NonPyCodeStyleSpecification.is_upstream_magento_core_file(ctx))
	# 2026-12-30
	# "Forbid stringified class names across all languages":
	# https://github.com/dmitry-ai/harness/issues/1346
	# @used-by :meth:`Code1StringifiedClassNameCheck.__is_candidate()`
	# @used-by :meth:`Code1StringifiedClassNameCheck.findings()`
	@classmethod
	def __is_exempt_file(cls, norm_rel: str) -> bool:
		low = Path(str(norm_rel or '')).as_posix().lower()
		return any((low == sfx or low.endswith(f'/{sfx}') for sfx in cls.__EXEMPT_SUFFIXES))
	# 2026-12-30
	# "Forbid stringified class names across all languages":
	# https://github.com/dmitry-ai/harness/issues/1346
	# @used-by :meth:`Code1StringifiedClassNameCheck.__is_exempt_py_node()`
	@classmethod
	def __is_exempt_py_call(cls, node: Any) -> bool:
		import ast
		fn = node.func
		name = fn.id if isinstance(fn, ast.Name) else (fn.attr if isinstance(fn, ast.Attribute) else '')
		is_patch_dict = 'dict' == name and isinstance(fn, ast.Attribute) and isinstance(fn.value, ast.Name) and 'patch' == fn.value.id
		is_sys_call = isinstance(fn, ast.Attribute) and cls.__is_sys_modules(fn.value)
		return name in cls.__EXEMPT_CALLS or is_patch_dict or is_sys_call or any((cls.__is_sys_modules(a) for a in node.args))
	# 2026-12-30
	# "Forbid stringified class names across all languages":
	# https://github.com/dmitry-ai/harness/issues/1346
	# @used-by :meth:`Code1StringifiedClassNameCheck.__walk_py_node()`
	@classmethod
	def __is_exempt_py_node(cls, node: Any, mod_vars: frozenset[str]) -> bool:
		import ast
		if isinstance(node, ast.Call):
			r = cls.__is_exempt_py_call(node)
		elif isinstance(node, (ast.Subscript, ast.Compare)):
			r = cls.__has_sys_modules_child(node)
		elif isinstance(node, ast.Assign):
			r = any((isinstance(t, ast.Name) and t.id in mod_vars for t in node.targets))
		else:
			r = False
		return r
	# 2026-12-30
	# "Forbid stringified class names across all languages":
	# https://github.com/dmitry-ai/harness/issues/1346
	# @used-by :meth:`Code1StringifiedClassNameCheck.findings()`
	@classmethod
	def __is_fqcn(cls, suf: str, val: str) -> bool:
		clean = val.strip()
		if (not clean) or any((ch in clean for ch in (' ', '\t', '\n', '/', ':'))):
			r = False
		elif suf in cls.__PHP_EXTS:
			r = bool(cls.__PHP_FQCN_RE.match(clean))
		elif '.py' == suf:
			r = bool(cls.__DOT_PASCAL_RE.match(clean) or cls.__PY_PEP8_RE.match(clean))
		elif '.java' == suf:
			r = bool(cls.__JAVA_FQCN_RE.match(clean) or cls.__DOT_PASCAL_RE.match(clean))
		else:
			r = bool(cls.__DOT_PASCAL_RE.match(clean))
		return r
	# 2026-12-30
	# "Forbid stringified class names across all languages":
	# https://github.com/dmitry-ai/harness/issues/1346
	# @used-by :meth:`Code1StringifiedClassNameCheck.__extract_lexed_strings()`
	@staticmethod
	def __is_non_import_string(toks: list[str], i: int, tok: str) -> bool:
		quoted = 7 <= len(tok) and tok[0] in ("'", '"', '`') and tok[-1] == tok[0] and ('${' not in tok)
		is_imp = (0 < i and toks[i - 1] in ('import', 'from', 'export')) or (1 < i and toks[i - 2] in ('import', 'require') and '(' == toks[i - 1])
		return quoted and (not is_imp)
	# 2026-12-30
	# "Forbid stringified class names across all languages":
	# https://github.com/dmitry-ai/harness/issues/1346
	# @used-by :meth:`Code1StringifiedClassNameCheck.__walk_py_joined()`
	# @used-by :meth:`Code1StringifiedClassNameCheck.__walk_py_node()`
	@staticmethod
	def __is_py_raw_string(lines: list[str], node: Any) -> bool:
		ln = getattr(node, 'lineno', 0)
		col = getattr(node, 'col_offset', 0)
		raw_bytes = lines[ln - 1].encode('utf-8')[col:col + 3] if 1 <= ln <= len(lines) else b''
		prefix = raw_bytes.decode('utf-8', errors='ignore').lower()
		q_idx = next((i for i, ch in enumerate(prefix) if ch in ("'", '"')), -1)
		return 0 < q_idx and 'r' in prefix[:q_idx]
	# 2026-12-30
	# "Forbid stringified class names across all languages":
	# https://github.com/dmitry-ai/harness/issues/1346
	# @used-by :meth:`Code1StringifiedClassNameCheck.__has_sys_modules_child()`
	# @used-by :meth:`Code1StringifiedClassNameCheck.__is_exempt_py_call()`
	# @used-by :meth:`Code1StringifiedClassNameCheck.__refs_mod_api()`
	@staticmethod
	def __is_sys_modules(node: Any) -> bool:
		import ast
		return isinstance(node, ast.Attribute) and 'modules' == node.attr and isinstance(node.value, ast.Name) and 'sys' == node.value.id
	# 2026-12-30
	# "Forbid stringified class names across all languages":
	# https://github.com/dmitry-ai/harness/issues/1346
	# @used-by :meth:`Code1StringifiedClassNameCheck.__walk_py_node()`
	@classmethod
	def __py_children(cls, node: Any) -> list[Any]:
		import ast
		if isinstance(node, (ast.List, ast.Tuple)):
			elts = node.elts
			r = [e for i, e in enumerate(elts) if not (0 < i and isinstance(elts[i - 1], ast.Constant) and '-m' == elts[i - 1].value)]
		elif isinstance(node, ast.For) and any((cls.__refs_mod_api(s) for s in node.body)):
			r = list(node.body) + list(node.orelse)
		else:
			r = list(ast.iter_child_nodes(node))
		return r
	# 2026-12-30
	# "Forbid stringified class names across all languages":
	# https://github.com/dmitry-ai/harness/issues/1346
	# @used-by :meth:`Code1StringifiedClassNameCheck.__collect_mod_vars()`
	# @used-by :meth:`Code1StringifiedClassNameCheck.__py_children()`
	@classmethod
	def __refs_mod_api(cls, node: Any) -> bool:
		import ast
		return any((cls.__is_sys_modules(n) or (isinstance(n, ast.Name) and 'import_module' == n.id) or (isinstance(n, ast.Attribute) and 'import_module' == n.attr) for n in ast.walk(node)))
	# 2026-12-30
	# "Forbid stringified class names across all languages":
	# https://github.com/dmitry-ai/harness/issues/1346
	# @used-by :meth:`Code1StringifiedClassNameCheck.evaluate()`
	@staticmethod
	def __resolve_baseline(ctx: StageContext) -> str | None:
		base = ctx.baseline_text()
		resolver = ctx.extra.get('git_head_resolver')
		return resolver() if None is base and callable(resolver) else base
	# 2026-12-30
	# "Forbid stringified class names across all languages":
	# https://github.com/dmitry-ai/harness/issues/1346
	# @used-by :meth:`Code1StringifiedClassNameCheck.__walk_py_node()`
	@classmethod
	def __walk_py_joined(cls, node: Any, lines: list[str], out: list[str], mod_vars: frozenset[str]) -> None:
		import ast
		if all((isinstance(v, ast.Constant) for v in node.values)):
			if not cls.__is_py_raw_string(lines, node):
				out.append(''.join((str(v.value) for v in node.values)))
		else:
			for child in node.values:
				if isinstance(child, ast.FormattedValue):
					cls.__walk_py_node(child, lines, out, mod_vars)
	# 2026-12-30
	# "Forbid stringified class names across all languages":
	# https://github.com/dmitry-ai/harness/issues/1346
	# @used-by :meth:`Code1StringifiedClassNameCheck.__extract_py_strings()`
	# @used-by :meth:`Code1StringifiedClassNameCheck.__walk_py_joined()`
	@classmethod
	def __walk_py_node(cls, node: Any, lines: list[str], out: list[str], mod_vars: frozenset[str]) -> None:
		import ast
		if not cls.__is_exempt_py_node(node, mod_vars):
			if isinstance(node, ast.JoinedStr):
				cls.__walk_py_joined(node, lines, out, mod_vars)
			elif isinstance(node, ast.Constant) and isinstance(node.value, str) and (not cls.__is_py_raw_string(lines, node)):
				out.append(node.value)
			else:
				for child in cls.__py_children(node):
					cls.__walk_py_node(child, lines, out, mod_vars)
	# 2026-12-30
	# "Forbid stringified class names across all languages":
	# https://github.com/dmitry-ai/harness/issues/1346
	# @used-by :meth:`Code1StringifiedClassNameCheck.__eval_raw()`
	# @used-by :meth:`Code1StringifiedClassNameCheck.violations()`
	@classmethod
	def findings(cls, rel: str, source: str, *, py_tree: Any=None) -> list[tuple[str, str]]:
		norm = Path(str(rel or '')).as_posix()
		suf = df_path_suffix(norm)
		out: list[tuple[str, str]] = []
		if norm and source and (not cls.__is_exempt_file(norm)):
			vals = cls.__extract_py_strings(source, py_tree) if '.py' == suf else cls.__extract_lexed_strings(norm, source)
			for val in vals:
				if cls.__is_fqcn(suf, val):
					out.append((f'{norm}|{val.strip()}', val.strip()))
		return out
	# 2026-12-30
	# "Forbid stringified class names across all languages":
	# https://github.com/dmitry-ai/harness/issues/1346
	# @used-by :meth:`Code1StringifiedClassNameCheck.__eval_raw()`
	# @used-by :meth:`Code1StringifiedClassNameCheck.violations()`
	@staticmethod
	def format_message(rel: str, fqcn: str) -> str:
		return f"CODE-1 ({rel}): stringified class name '{fqcn}'; use compile-time imports and ::class / .class / class symbol references instead (code1.stringified_class_name)."
	# 2026-12-30
	# "Forbid stringified class names across all languages":
	# https://github.com/dmitry-ai/harness/issues/1346
	# @used-by tests/161–180/172.py::T172::t1
	# @used-by tests/161–180/172.py::T172::t2
	# @used-by tests/161–180/172.py::T172::t5
	@classmethod
	def violations(cls, rel: str, source: str) -> list[str]:
		return [cls.format_message(rel, fqcn) for _, fqcn in cls.findings(rel, source)]