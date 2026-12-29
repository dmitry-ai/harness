# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Sequence
from pathlib import Path
import ast
# 2026-12-29
# "Enforce operational atomicity and resource-leak rejection in Tier-0 preflight and arch-auditor":
# https://github.com/dmitry-ai/harness/issues/1232
class ResourceAtomicitySpecification:
	__GUARDED_FUNCS = frozenset({'open'})
	__GUARDED_ATTRS = frozenset({('sqlite3', 'connect'), ('subprocess', 'Popen'), ('tempfile', 'NamedTemporaryFile'), ('tempfile', 'mkdtemp')})
	# @used-by :meth:`ResourceAtomicitySpecification.__check_func()`
	@classmethod
	def __call_label(cls, node: ast.Call) -> str | None:
		fn = node.func
		if isinstance(fn, ast.Name) and fn.id in cls.__GUARDED_FUNCS:
			r: str | None = f'{fn.id}()'
		elif isinstance(fn, ast.Attribute) and isinstance(fn.value, ast.Name) and (fn.value.id, fn.attr) in cls.__GUARDED_ATTRS:
			r = f'{fn.value.id}.{fn.attr}()'
		else:
			r = None
		return r
	# @used-by :meth:`ResourceAtomicitySpecification.check_source()`
	@classmethod
	def __check_func(cls, rel: str, fn: ast.FunctionDef | ast.AsyncFunctionDef) -> list[str]:
		if cls.__has_cleanup_scope(fn):
			r: list[str] = []
		else:
			safe_ids = cls.__safe_call_ids(fn)
			r = []
			for node in ast.walk(fn):
				if isinstance(node, ast.Call) and id(node) not in safe_ids and None is not (lbl := cls.__call_label(node)):
					r.append(f'ATOMICITY_UNGUARDED_RESOURCE: {rel}:{node.lineno} {fn.name} calls {lbl} without `with` or `try..finally` cleanup')
		return r
	# @used-by :meth:`ResourceAtomicitySpecification.check_source()`
	@staticmethod
	def __check_maintenance_trap(rel: str, tree: ast.AST) -> list[str]:
		lits = [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
		has_en = any(('maintenance:enable' in s for s in lits))
		r: list[str] = []
		if has_en:
			has_dis = any(('maintenance:disable' in s for s in lits))
			has_trap = any(('trap ' in s for s in lits)) or any((isinstance(n, ast.Try) and bool(n.finalbody) for n in ast.walk(tree)))
			if (not has_dis) or (not has_trap):
				r.append(f'ATOMICITY_MAINTENANCE_NO_TRAP: {rel} enables maintenance mode without paired `maintenance:disable` and cleanup trap/finally')
		return r
	# @used-by :meth:`ResourceAtomicitySpecification.__check_func()`
	@staticmethod
	def __has_cleanup_scope(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
		has_cm = any(((isinstance(d, ast.Name) and 'contextmanager' == d.id) or (isinstance(d, ast.Attribute) and 'contextmanager' == d.attr) for d in fn.decorator_list))
		return has_cm or any((isinstance(n, ast.Try) and bool(n.finalbody) for n in ast.walk(fn)))
	# @used-by :meth:`ResourceAtomicitySpecification.__check_func()`
	@staticmethod
	def __safe_call_ids(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> set[int]:
		safe: set[int] = set()
		for node in ast.walk(fn):
			if isinstance(node, (ast.With, ast.AsyncWith)):
				for item in node.items:
					for sub in ast.walk(item.context_expr):
						if isinstance(sub, ast.Call):
							safe.add(id(sub))
			elif isinstance(node, ast.Return) and isinstance(node.value, ast.Call):
				safe.add(id(node.value))
			elif isinstance(node, ast.Assign) and isinstance(node.value, ast.Call) and any((isinstance(t, (ast.Attribute, ast.Subscript)) for t in node.targets)):
				safe.add(id(node.value))
		return safe
	# @used-by :meth:`Df.Harness.Arch.PrePrepareStaticGate.PrePrepareStaticGate.check()`
	@classmethod
	def check_files(cls, repo: Path | None, target_rels: Sequence[str]) -> list[str]:
		errs: list[str] = []
		if None is not repo:
			root = Path(repo).resolve()
			for raw in target_rels:
				rel = str(raw or '').strip().replace('\\', '/').lstrip('./')
				if rel.endswith('.py') and (not rel.startswith('tests/')) and (fp := root / rel).is_file():
					errs.extend(cls.check_source(rel, fp.read_text(encoding='utf-8', errors='replace')))
		return errs
	# @used-by :meth:`ResourceAtomicitySpecification.check_files()`
	# @used-by tests/121–140/129.py::T129::t5
	@classmethod
	def check_source(cls, rel: str, text: str) -> list[str]:
		try:
			tree = ast.parse(text, filename=rel)
		except SyntaxError:
			r: list[str] = []
		else:
			r = cls.__check_maintenance_trap(rel, tree)
			for node in ast.walk(tree):
				if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
					r.extend(cls.__check_func(rel, node))
		return r
