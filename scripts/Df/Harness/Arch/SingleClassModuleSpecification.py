# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
import ast
# 2026-12-27 "Harden PreTool edit_file size checks and static AST meta-gates": https://github.com/dmitry-ai/harness/issues/1043
class SingleClassModuleSpecification:
	__ALLOWED_BASE_NAMES = frozenset({'BaseException', 'Enum', 'Exception', 'IntEnum', 'Protocol', 'StrEnum', 'TypedDict'})
	__ALLOWED_BASE_SUFFIXES = ('Enum', 'Error', 'Exception')
	__ALLOWED_CONTAINER_CALLS = frozenset({'dict', 'frozenset', 'list', 'set', 'tuple'})
	__SINGLE_CLASS_PREFIXES = ('Df/Apps/', 'Df/Harness/', 'scripts/Df/Apps/', 'scripts/Df/Harness/')
	# 2026-12-27 "Harden PreTool edit_file size checks and static AST meta-gates": https://github.com/dmitry-ai/harness/issues/1043
	# @used-by :meth:`SingleClassModuleSpecification.evaluate_source()`
	@classmethod
	def __baseline_has_methodless(cls, baseline_source: str | None, stem: str) -> bool:
		r = False
		if None is not baseline_source:
			try:
				btree = ast.parse(baseline_source)
			except SyntaxError:
				btree = None
			if None is not btree:
				b_cls = [n for n in btree.body if isinstance(n, ast.ClassDef)]
				r = 1 == len(b_cls) and stem == b_cls[0].name and cls.__has_methodless_violation(b_cls[0])
		return r
	# 2026-12-27 "Harden PreTool edit_file size checks and static AST meta-gates": https://github.com/dmitry-ai/harness/issues/1043
	# @used-by :meth:`SingleClassModuleSpecification.__baseline_has_methodless()`
	# @used-by :meth:`SingleClassModuleSpecification.evaluate_source()`
	@classmethod
	def __has_methodless_violation(cls, cls_node: ast.ClassDef) -> bool:
		has_method = any((isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)) for stmt in cls_node.body))
		if has_method or cls.__is_dataclass(cls_node) or any((cls.__is_allowed_base(b) for b in cls_node.bases)):
			r = False
		else:
			r = not cls.__is_declarative_contract(cls_node)
		return r
	# 2026-12-27 "Harden PreTool edit_file size checks and static AST meta-gates": https://github.com/dmitry-ai/harness/issues/1043
	# @used-by :meth:`SingleClassModuleSpecification.__has_methodless_violation()`
	@classmethod
	def __is_allowed_base(cls, base: ast.expr) -> bool:
		cur: ast.AST = base.value if isinstance(base, ast.Subscript) else base
		if isinstance(cur, ast.Name):
			name = cur.id
		elif isinstance(cur, ast.Attribute):
			name = cur.attr
		else:
			name = ''
		return name in cls.__ALLOWED_BASE_NAMES or name.endswith(cls.__ALLOWED_BASE_SUFFIXES)
	# 2026-12-27 "Harden PreTool edit_file size checks and static AST meta-gates": https://github.com/dmitry-ai/harness/issues/1043
	# @used-by :meth:`SingleClassModuleSpecification.__has_methodless_violation()`
	@staticmethod
	def __is_dataclass(cls_node: ast.ClassDef) -> bool:
		r = False
		for dec in cls_node.decorator_list:
			tgt = dec.func if isinstance(dec, ast.Call) else dec
			if (isinstance(tgt, ast.Name) and 'dataclass' == tgt.id) or (isinstance(tgt, ast.Attribute) and 'dataclass' == tgt.attr):
				r = True
				break
		return r
	# 2026-12-27 "Harden PreTool edit_file size checks and static AST meta-gates": https://github.com/dmitry-ai/harness/issues/1043
	# @used-by :meth:`SingleClassModuleSpecification.__has_methodless_violation()`
	@classmethod
	def __is_declarative_contract(cls, cls_node: ast.ClassDef) -> bool:
		r = False
		if cls_node.name.endswith('Contract'):
			r = True
			for stmt in cls_node.body:
				if isinstance(stmt, ast.Pass) or (isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant) and isinstance(stmt.value.value, str)):
					continue
				if not (isinstance(stmt, (ast.Assign, ast.AnnAssign)) and (None is stmt.value or cls.__is_declarative_expr(stmt.value))):
					r = False
					break
		return r
	# 2026-12-27 "Harden PreTool edit_file size checks and static AST meta-gates": https://github.com/dmitry-ai/harness/issues/1043
	# @used-by :meth:`SingleClassModuleSpecification.__is_declarative_contract()`
	@classmethod
	def __is_declarative_expr(cls, node: ast.AST) -> bool:
		if isinstance(node, ast.Constant):
			r = (not isinstance(node.value, str)) or ('\n' not in node.value)
		elif isinstance(node, ast.Name):
			r = True
		elif isinstance(node, ast.UnaryOp):
			r = cls.__is_declarative_expr(node.operand)
		elif isinstance(node, (ast.List, ast.Tuple, ast.Set)):
			r = all((cls.__is_declarative_expr(el) for el in node.elts))
		elif isinstance(node, ast.Dict):
			r = all(((None is k or cls.__is_declarative_expr(k)) and cls.__is_declarative_expr(v) for k, v in zip(node.keys, node.values)))
		elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in cls.__ALLOWED_CONTAINER_CALLS and (not node.keywords):
			r = all((cls.__is_declarative_expr(arg) for arg in node.args))
		else:
			r = False
		return r
	# 2026-12-27 "Harden PreTool edit_file size checks and static AST meta-gates": https://github.com/dmitry-ai/harness/issues/1043
	# @used-by :meth:`SingleClassModuleSpecification.evaluate_source()`
	# @used-by :meth:`SingleClassModuleSpecification.requires_single_class()`
	@staticmethod
	def __norm_rel(rel_path: str) -> str:
		r = str(rel_path or '').strip().replace('\\', '/')
		while r.startswith('./') or r.startswith('/'):
			r = r[2:] if r.startswith('./') else r[1:]
		return r
	# 2026-12-27 "Harden PreTool edit_file size checks and static AST meta-gates": https://github.com/dmitry-ai/harness/issues/1043
	# @used-by :meth:`Df.Harness.Arch.PreflightSourceGuards.PreflightSourceGuards.evaluate_python_modules()`
	# @used-by tests/21–40/31.py::T31::t9
	@classmethod
	def evaluate_source(cls, source: str, *, rel_path: str, baseline_source: str | None=None) -> tuple[list[str], bool]:
		rel = cls.__norm_rel(rel_path)
		errs: list[str] = []
		syntax_err = False
		try:
			tree = ast.parse(source or '', filename=rel)
		except SyntaxError as exc:
			syntax_err = True
			errs.append(f'AST_SYNTAX_ERROR: {rel}:{exc.lineno or 0} {exc.msg}')
		else:
			if cls.requires_single_class(rel):
				classes = [n for n in tree.body if isinstance(n, ast.ClassDef)]
				names, stem = ([n.name for n in classes], Path(rel).stem)
				if [stem] != names:
					errs.append(f'SINGLE_CLASS_MODULE_VIOLATION: {rel} must define exactly one top-level class named {stem}, found {names}')
				elif cls.__has_methodless_violation(classes[0]) and (not cls.__baseline_has_methodless(baseline_source, stem)):
					errs.append(f'METHODLESS_CLASS_VIOLATION: {rel} defines methodless class {stem} without Enum/Protocol/TypedDict/Exception/@dataclass or declarative *Contract schema; add behavior or extract a module')
		return (errs, syntax_err)
	# 2026-12-27 "Harden PreTool edit_file size checks and static AST meta-gates": https://github.com/dmitry-ai/harness/issues/1043
	# @used-by :meth:`SingleClassModuleSpecification.evaluate_source()`
	@classmethod
	def requires_single_class(cls, rel_path: str) -> bool:
		rel = cls.__norm_rel(rel_path)
		return rel.startswith(cls.__SINGLE_CLASS_PREFIXES) and 'lib' not in Path(rel).parts and '__init__.py' != Path(rel).name
