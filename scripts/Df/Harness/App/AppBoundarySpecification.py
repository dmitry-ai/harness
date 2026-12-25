# 2026-12-25 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-25 "Open Df.Apps architecture boundaries and implement AppRegistry microkernel loader": https://github.com/dmitry-ai/harness/issues/913
from __future__ import annotations
from pathlib import Path
import ast
class AppBoundarySpecification(ast.NodeVisitor):
	# @used-by :meth:`AppBoundarySpecification.evaluate_source()`
	def __init__(self, rel_path: str) -> None:
		self.__rel = self.norm_rel(rel_path)
		self.__caller_app, self.__module, self.__is_pkg = self.__caller_app_and_module(self.__rel)
		self.__importlib_aliases: set[str] = set()
		self.__import_module_aliases: set[str] = set()
		self.violations: list[str] = []
	# @used-by :meth:`AppBoundarySpecification.__init__()`
	@staticmethod
	def __caller_app_and_module(rel: str) -> tuple[str | None, str, bool]:
		trimmed = rel[len('scripts/'):] if rel.startswith('scripts/') else rel
		is_pkg = trimmed.endswith('/__init__.py') or '__init__.py' == trimmed
		if trimmed.endswith('/__init__.py'):
			mod = trimmed[:-len('/__init__.py')]
		elif '__init__.py' == trimmed:
			mod = ''
		else:
			mod = trimmed[:-3] if trimmed.endswith('.py') else trimmed
		parts = Path(rel).parts
		app = parts[3] if 4 <= len(parts) and ('scripts', 'Df', 'Apps') == parts[:3] and '__init__.py' != parts[3] else None
		return (app, mod.replace('/', '.'), is_pkg)
	# @used-by :meth:`AppBoundarySpecification.visit_Call()`
	# @used-by :meth:`AppBoundarySpecification.visit_Import()`
	# @used-by :meth:`AppBoundarySpecification.visit_ImportFrom()`
	def __check_target_module(self, target_mod: str, lineno: int) -> None:
		segs = [s for s in target_mod.split('.') if s]
		if 2 <= len(segs) and ('Df', 'Apps') == (segs[0], segs[1]):
			if None is self.__caller_app:
				self.violations.append(f'APP_REVERSE_LAYER_IMPORT: {self.__rel}:{lineno} imports {target_mod}; core modules outside scripts/Df/Apps/ must dispatch via AppRegistry')
			else:
				target_app = segs[2] if 3 <= len(segs) else ''
				if target_app != self.__caller_app:
					tgt_label = target_app or 'Df.Apps'
					self.violations.append(f'APP_CROSS_BOUNDARY_IMPORT: {self.__rel}:{lineno} imports {target_mod}; application {self.__caller_app} must not import from {tgt_label}')
	# @used-by :meth:`AppBoundarySpecification.evaluate_source()`
	def __collect_import_aliases(self, tree: ast.AST) -> None:
		for node in ast.walk(tree):
			if isinstance(node, ast.Import):
				self.__record_importlib_names(node.names)
			elif isinstance(node, ast.ImportFrom) and 0 == (node.level or 0) and 'importlib' == node.module:
				self.__record_import_module_names(node.names)
	# @used-by :meth:`AppBoundarySpecification.visit_Call()`
	def __dynamic_import_arg(self, call: ast.Call) -> str | None:
		raw = self.__extract_call_str_arg(call, 0, 'name') if self.__is_dynamic_import_callee(call.func) else None
		if None is raw:
			r = None
		else:
			pkg = self.__extract_call_str_arg(call, 1, 'package')
			dots = len(raw) - len(raw.lstrip('.'))
			r = self.__resolve_from_module(dots, raw[dots:], pkg)
		return r
	# @used-by :meth:`AppBoundarySpecification.__dynamic_import_arg()`
	@staticmethod
	def __extract_call_str_arg(call: ast.Call, pos: int, kw_name: str) -> str | None:
		node: ast.expr | None = call.args[pos] if pos < len(call.args) else None
		if None is node:
			for kw in call.keywords:
				if kw_name == kw.arg:
					node = kw.value
					break
		return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None
	# @used-by :meth:`AppBoundarySpecification.__dynamic_import_arg()`
	def __is_dynamic_import_callee(self, fn: ast.expr) -> bool:
		if isinstance(fn, ast.Name):
			r = '__import__' == fn.id or fn.id in self.__import_module_aliases
		elif isinstance(fn, ast.Attribute) and isinstance(fn.value, ast.Name):
			r = 'import_module' == fn.attr and fn.value.id in self.__importlib_aliases
		else:
			r = False
		return r
	# @used-by :meth:`AppBoundarySpecification.__resolve_from_module()`
	def __package_parts(self, pkg_override: str | None = None) -> list[str]:
		if pkg_override:
			r = [p for p in pkg_override.split('.') if p]
		else:
			parts = self.__module.split('.') if self.__module else []
			r = parts if self.__is_pkg else parts[:-1]
		return r
	# @used-by :meth:`AppBoundarySpecification.__collect_import_aliases()`
	def __record_import_module_names(self, names: list[ast.alias]) -> None:
		for alias in names:
			if 'import_module' == alias.name:
				self.__import_module_aliases.add(alias.asname or 'import_module')
	# @used-by :meth:`AppBoundarySpecification.__collect_import_aliases()`
	def __record_importlib_names(self, names: list[ast.alias]) -> None:
		for alias in names:
			if 'importlib' == alias.name:
				self.__importlib_aliases.add(alias.asname or 'importlib')
	# @used-by :meth:`AppBoundarySpecification.__dynamic_import_arg()`
	# @used-by :meth:`AppBoundarySpecification.visit_ImportFrom()`
	def __resolve_from_module(self, level: int, sub: str, pkg_override: str | None = None) -> str:
		if 0 == level:
			r = sub
		else:
			base = self.__package_parts(pkg_override)
			up = level - 1
			kept = base[:-up] if 0 < up else base
			pref = '.'.join(kept)
			r = f'{pref}.{sub}' if pref and sub else f'{pref}{sub}'
		return r
	# @used-by :meth:`AppBoundarySpecification.scan_tree()`
	# @used-by :meth:`Df.Harness.Arch.PrePrepareStaticGate.PrePrepareStaticGate.__filter_code_budgets()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.StagedAstGuardsCheck.StagedAstGuardsCheck.evaluate()`
	# @used-by :meth:`test_app_registry_and_boundaries.AppRegistryAndBoundariesTests.test_02_app_boundary_specification_enforces_one_way_ast_imports()`
	# @used-by :meth:`test_app_registry_and_boundaries.AppRegistryAndBoundariesTests.test_05_round1_boundary_preprepare_and_genealogy_contracts()`
	# @uses :meth:`AppBoundarySpecification.visit_Call()`
	# @uses :meth:`AppBoundarySpecification.visit_Import()`
	# @uses :meth:`AppBoundarySpecification.visit_ImportFrom()`
	@classmethod
	def evaluate_source(cls, source: str, *, rel_path: str) -> list[str]:
		rel = cls.norm_rel(rel_path)
		src = source or ''
		if (not cls.is_target(rel)) or ((not rel.startswith('scripts/Df/Apps/')) and 'Apps' not in src):
			r: list[str] = []
		else:
			try:
				tree = ast.parse(src)
			except SyntaxError as exc:
				r = [f'AppBoundarySpecification: syntax error in {rel}: {exc.msg}']
			else:
				visitor = cls(rel)
				visitor.__collect_import_aliases(tree)
				visitor.visit(tree)
				r = visitor.violations
		return r
	# @used-by :meth:`AppBoundarySpecification.evaluate_source()`
	# @used-by :meth:`AppBoundarySpecification.scan_tree()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.StagedAstGuardsCheck.StagedAstGuardsCheck.evaluate()`
	@classmethod
	def is_target(cls, rel_path: str) -> bool:
		rel = cls.norm_rel(rel_path)
		return rel.startswith('scripts/') and rel.endswith('.py')
	# @used-by :meth:`AppBoundarySpecification.__init__()`
	# @used-by :meth:`AppBoundarySpecification.evaluate_source()`
	# @used-by :meth:`AppBoundarySpecification.is_target()`
	@staticmethod
	def norm_rel(rel_path: str) -> str:
		r = str(rel_path or '').strip().replace('\\', '/')
		while r.startswith('./') or r.startswith('/'):
			r = r[2:] if r.startswith('./') else r[1:]
		return r
	# @used-by :meth:`test_app_registry_and_boundaries.AppRegistryAndBoundariesTests.test_02_app_boundary_specification_enforces_one_way_ast_imports()`
	@classmethod
	def scan_tree(cls, repo_root: Path) -> list[str]:
		root = Path(repo_root).resolve()
		scripts_dir = root / 'scripts'
		errs: list[str] = []
		if scripts_dir.is_dir():
			for pyf in sorted(scripts_dir.rglob('*.py')):
				rel = pyf.relative_to(root).as_posix()
				if cls.is_target(rel):
					errs.extend(cls.evaluate_source(pyf.read_text(encoding='utf-8', errors='replace'), rel_path=rel))
		return errs
	# @used-by :meth:`AppBoundarySpecification.evaluate_source()`
	def visit_Call(self, node: ast.Call) -> None:
		dyn = self.__dynamic_import_arg(node)
		if None is not dyn:
			self.__check_target_module(dyn, node.lineno)
		self.generic_visit(node)
	# @used-by :meth:`AppBoundarySpecification.evaluate_source()`
	def visit_Import(self, node: ast.Import) -> None:
		for alias in node.names:
			self.__check_target_module(alias.name, node.lineno)
		self.generic_visit(node)
	# @used-by :meth:`AppBoundarySpecification.evaluate_source()`
	def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
		base = self.__resolve_from_module(node.level or 0, node.module or '')
		if base:
			self.__check_target_module(base, node.lineno)
		for alias in node.names:
			if '*' != alias.name:
				full = f'{base}.{alias.name}' if base else alias.name
				self.__check_target_module(full, node.lineno)
		self.generic_visit(node)