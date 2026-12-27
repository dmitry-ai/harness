# 2026-12-25 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-25 "Enforce non-waivable static AST guards for numbered tests": https://github.com/dmitry-ai/harness/issues/943
from __future__ import annotations
from pathlib import Path
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
# 2026-12-27 "Comment wrap and continuity": https://github.com/dmitry-ai/harness/issues/1059
from Df.Harness.Gate.IssueCommentScanner import IssueCommentScanner
from Df.Harness.Tdd.TestLayoutSpecification import TestLayoutSpecification
from agent_tools.shell_audit import _GITHUB_ISSUE_URL_RE
import ast
import re
class TestStructureHeaderCheck:
	ASPECT_ID = 'code3.test_structure_header'
	RULE_REF = 'CODE-3'
	__DATE_RE = re.compile(r'\b\d{4}-\d{2}-\d{2}\b')
	__INFRA_IMPORTS = frozenset({'conftest', 'git_fixture_cache'})
	# @used-by :meth:`TestStructureHeaderCheck.__check_tree()`
	@classmethod
	def __check_class(cls, cls_node: ast.ClassDef, expected_cls: str, lines: list[str], rel: str, u_aliases: set[str], tc_aliases: set[str]) -> list[Violation]:
		out: list[Violation] = []
		if expected_cls != cls_node.name:
			out.append(Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=f'CODE-3 ({rel}:{cls_node.lineno}): test class must be named {expected_cls!r}, got {cls_node.name!r}', line=cls_node.lineno, fingerprint=f'cls_name:{cls_node.name}'))
		if not any((cls.__is_testcase_base(b, u_aliases, tc_aliases) for b in cls_node.bases)):
			out.append(Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=f'CODE-3 ({rel}:{cls_node.lineno}): test class {cls_node.name} must inherit from unittest.TestCase', line=cls_node.lineno, fingerprint=f'cls_base:{cls_node.name}'))
		# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
		if not cls.__has_date_issue_header(lines, cls_node):
			out.append(Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=f'CODE-3 ({rel}:{cls_node.lineno}): test class {cls_node.name} missing YYYY-MM-DD + GitHub issue URL header comment', line=cls_node.lineno, fingerprint=f'cls_hdr:{cls_node.name}'))
		out.extend(cls.__check_methods(cls_node, lines, rel))
		return out
	# @used-by :meth:`TestStructureHeaderCheck.__check_tree()`
	@classmethod
	def __check_cross_imports(cls, tree: ast.Module, rel: str) -> list[Violation]:
		imp_fns = cls.__collect_import_fns(tree)
		out: list[Violation] = []
		for node in ast.walk(tree):
			if isinstance(node, ast.Import):
				out.extend((Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=f'CODE-3 ({rel}:{node.lineno}): cross-test import {a.name!r} prohibited; share only conftest/git_fixture_cache', line=node.lineno, fingerprint=f'cross_imp:{a.name}') for a in node.names if cls.__is_forbidden_import(a.name, 0, ())))
			elif isinstance(node, ast.ImportFrom) and cls.__is_forbidden_import(str(node.module or ''), int(node.level or 0), tuple((a.name for a in node.names))):
				out.append(Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=f'CODE-3 ({rel}:{node.lineno}): cross-test import from {node.module!r} prohibited; share only conftest/git_fixture_cache', line=node.lineno, fingerprint=f'cross_from:{node.module}'))
			elif isinstance(node, ast.Call):
				hit = cls.__check_dynamic_cross_import(node, rel, imp_fns)
				if None is not hit:
					out.append(hit)
		return out
	# @used-by :meth:`TestStructureHeaderCheck.__check_cross_imports()`
	@classmethod
	def __check_dynamic_cross_import(cls, node: ast.Call, rel: str, imp_fns: set[str]) -> Violation | None:
		fn = node.func
		is_dyn = (isinstance(fn, ast.Name) and (fn.id in imp_fns or '__import__' == fn.id)) or (isinstance(fn, ast.Attribute) and fn.attr in ('__import__', 'import_module'))
		arg = node.args[0] if node.args else next((kw.value for kw in node.keywords if 'name' == kw.arg), None)
		r: Violation | None = None
		if is_dyn and isinstance(arg, ast.Constant) and isinstance(arg.value, str) and cls.__is_forbidden_dynamic_target(arg.value):
			r = Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=f'CODE-3 ({rel}:{node.lineno}): dynamic cross-test import {arg.value!r} prohibited; share only conftest/git_fixture_cache', line=node.lineno, fingerprint=f'cross_dyn:{arg.value}')
		return r
	# @used-by :meth:`TestStructureHeaderCheck.__check_class()`
	@classmethod
	def __check_methods(cls, cls_node: ast.ClassDef, lines: list[str], rel: str) -> list[Violation]:
		out, test_cnt = ([], 0)
		for item in cls_node.body:
			if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
				if not TestLayoutSpecification.is_valid_method_name(item.name):
					out.append(Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=f'CODE-3 ({rel}:{item.lineno}): method {item.name!r} must be numbered test t<M> or ordinary private helper _...', line=item.lineno, fingerprint=f'meth_name:{item.name}'))
				elif TestLayoutSpecification.is_test_method_name(item.name):
					test_cnt += 1
					if not cls.__has_date_issue_header(lines, item):
						out.append(Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=f'CODE-3 ({rel}:{item.lineno}): test method {item.name} missing YYYY-MM-DD + GitHub issue URL header comment', line=item.lineno, fingerprint=f'meth_hdr:{item.name}'))
		if 0 == test_cnt:
			out.append(Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=f'CODE-3 ({rel}:{cls_node.lineno}): test class {cls_node.name} must define at least one numbered test method (t1, t2, ...)', line=cls_node.lineno, fingerprint='no_tests'))
		return out
	# @used-by :meth:`TestStructureHeaderCheck.evaluate()`
	@classmethod
	def __check_tree(cls, tree: ast.Module, expected_cls: str, lines: list[str], rel: str) -> list[Violation]:
		out = cls.__check_cross_imports(tree, rel)
		for node in tree.body:
			if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
				out.append(Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=f'CODE-3 ({rel}:{node.lineno}): top-level function {node.name!r} prohibited in numbered tests; move inside {expected_cls}', line=node.lineno, fingerprint=f'top_fn:{node.name}'))
		classes = [n for n in tree.body if isinstance(n, ast.ClassDef)]
		if 1 != len(classes):
			out.append(Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=f'CODE-3 ({rel}:1): numbered test module must define exactly one class {expected_cls}(unittest.TestCase), found {len(classes)}', line=1, fingerprint=f'cls_cnt:{len(classes)}'))
		else:
			u_aliases, tc_aliases = cls.__collect_unittest_aliases(tree)
			out.extend(cls.__check_class(classes[0], expected_cls, lines, rel, u_aliases, tc_aliases))
		return out
	# @used-by :meth:`TestStructureHeaderCheck.__check_cross_imports()`
	@staticmethod
	def __collect_import_fns(tree: ast.Module) -> set[str]:
		fns: set[str] = set()
		for node in ast.walk(tree):
			if isinstance(node, ast.ImportFrom) and 'importlib' == node.module:
				fns.update((a.asname or a.name for a in node.names if 'import_module' == a.name))
			elif isinstance(node, ast.ImportFrom) and 'builtins' == node.module:
				fns.update((a.asname or a.name for a in node.names if '__import__' == a.name))
		return fns
	# @used-by :meth:`TestStructureHeaderCheck.__check_tree()`
	@staticmethod
	def __collect_unittest_aliases(tree: ast.Module) -> tuple[set[str], set[str]]:
		u_aliases, tc_aliases = ({'unittest'}, {'TestCase'})
		for node in tree.body:
			if isinstance(node, ast.Import):
				u_aliases.update((a.asname or a.name for a in node.names if 'unittest' == a.name))
			elif isinstance(node, ast.ImportFrom) and 'unittest' == node.module:
				tc_aliases.update((a.asname or a.name for a in node.names if 'TestCase' == a.name))
		return (u_aliases, tc_aliases)
	# @used-by :meth:`TestStructureHeaderCheck.__check_class()`
	# @used-by :meth:`TestStructureHeaderCheck.__check_methods()`
	@classmethod
	def __has_date_issue_header(cls, lines: list[str], node: ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
		decs = [int(d.lineno) for d in node.decorator_list]
		idx = (min(decs) if decs else int(node.lineno)) - 2
		# 2026-12-27 "Comment wrap and continuity": https://github.com/dmitry-ai/harness/issues/1059
		has_date, has_url = (False, False)
		while 0 <= idx and idx < len(lines) and lines[idx].lstrip().startswith('#'):
			line = lines[idx]
			if not IssueCommentScanner.is_author_line(line):
				has_date = has_date or None is not cls.__DATE_RE.search(line)
				has_url = has_url or None is not _GITHUB_ISSUE_URL_RE.search(line)
			idx -= 1
		return has_date and has_url
	# @used-by :meth:`TestStructureHeaderCheck.__check_dynamic_cross_import()`
	@classmethod
	def __is_forbidden_dynamic_target(cls, raw_target: str) -> bool:
		norm = raw_target.strip().replace('\\', '/').replace('/', '.')
		parts = [p for p in norm.split('.') if p]
		head = parts[0] if parts else ''
		if 'tests' == head:
			r = not (2 == len(parts) and parts[1] in cls.__INFRA_IMPORTS)
		else:
			r = bool(head) and (head.startswith('test_') or TestLayoutSpecification.is_bucket_dir_name(head) or head.isdigit())
		return r
	# @used-by :meth:`TestStructureHeaderCheck.__check_cross_imports()`
	@classmethod
	def __is_forbidden_import(cls, mod: str, level: int, names: tuple[str, ...]) -> bool:
		parts = [p for p in mod.split('.') if p]
		root = parts[0] if parts else ''
		if 0 < level:
			r = (root not in cls.__INFRA_IMPORTS) and (not (not root and names and all((n in cls.__INFRA_IMPORTS for n in names))))
		elif 'tests' == root:
			r = not ((2 == len(parts) and parts[1] in cls.__INFRA_IMPORTS) or (1 == len(parts) and bool(names) and all((n in cls.__INFRA_IMPORTS for n in names))))
		else:
			r = bool(root) and root.startswith('test_')
		return r
	# @used-by :meth:`TestStructureHeaderCheck.__check_class()`
	@staticmethod
	def __is_testcase_base(base: ast.expr, u_aliases: set[str], tc_aliases: set[str]) -> bool:
		return (isinstance(base, ast.Name) and base.id in tc_aliases) or (isinstance(base, ast.Attribute) and isinstance(base.value, ast.Name) and base.value.id in u_aliases and 'TestCase' == base.attr)
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.__python_code_style_specs()`
	# @used-by tests/1–20/2.py::T2::t12
	# @used-by tests/1–20/2.py::T2::t3
	# @used-by tests/1–20/2.py::T2::t7
	# @used-by tests/81–100/83.py::T83::t2
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		tail = TestLayoutSpecification.test_tail(ctx.target.path, repo_root=getattr(ctx.target, 'repo_root', None))
		out: list[Violation] = []
		if None is not tail and tail.endswith('.py') and (not TestLayoutSpecification.is_infra_test_tail(tail)):
			rel = Path(ctx.target.path).as_posix()
			canon_rel = f'tests/{tail}'
			parsed = TestLayoutSpecification.parse_numbered_rel(canon_rel) if None is not TestLayoutSpecification.classify_land_test_rel(canon_rel) else None
			if None is parsed:
				out.append(Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=f'CODE-3 ({rel}:1): invalid test path; expected Journal-mirrored tests/<A>\u2013<B>/<N>.py', line=1, fingerprint='bad_path'))
			elif None is not (tree := ctx.py_ast()):
				out.extend(self.__check_tree(tree, TestLayoutSpecification.expected_class_name(parsed[1]), ctx.raw_text().splitlines(), rel))
		return tuple(out)