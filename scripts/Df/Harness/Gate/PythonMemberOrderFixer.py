# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any
from Df.Core.lib.fs import df_path_suffix
from Df.Harness.Gate.PolyglotMemberStaticOrderAnalyzer import PolyglotMemberStaticOrderAnalyzer
from Df.Harness.Tdd.MemberOrderRefactorSpecification import MemberOrderRefactorSpecification
from Df.Harness.lib.storage import dfh_replace_bytes
import ast
import os
# 2026-12-29
# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
# https://github.com/dmitry-ai/harness/issues/1247
# @used-by :func:`Df.Harness.lib.cli_registry_defs._register_cli_group()`
class PythonMemberOrderFixer:
	SKIP_PARTS = frozenset({'.agents', '.git', '.venv', '__pycache__', 'build', 'dist', 'node_modules', 'out', 'target', 'venv', 'ꘖ', 'ꙮ'})
	__PY_STATIC_DECS = frozenset({'classmethod', 'staticmethod'})
	# 2026-12-29
	# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
	# https://github.com/dmitry-ai/harness/issues/1247
	# @used-by :meth:`PythonMemberOrderFixer.register_commands()`
	def register(self, register_fn: Callable) -> None:
		specs = (
			('target', {'nargs': '?', 'type': Path, 'default': Path('.'), 'help': 'Target file or repository root (default: .)'}),
			('--check', {'action': 'store_true', 'help': 'Audit code1.member_static_order violations without mutating files (default)'}),
			('--apply', {'action': 'store_true', 'help': 'Deterministically reorder Python classes and self-verify AST isomorphism'}),
			('--ext', {'action': 'append', 'default': [], 'help': 'Optional file extension filter such as .py or .java (repeatable)'}),
		)
		register_fn('member-order-fix', 'Audit polyglot non-static-before-static class member order and apply verified Python reordering', specs, PythonMemberOrderFixer.exec_cli, exit_code_fn=lambda res: 0 if res.get('valid') else 2)
	# 2026-12-29
	# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
	# https://github.com/dmitry-ai/harness/issues/1247
	# @used-by :meth:`PythonMemberOrderFixer.__reorder_contiguous()`
	@staticmethod
	def __class_header_end(lines: list[str], node: ast.ClassDef) -> int:
		first_body = min((PythonMemberOrderFixer.__stmt_ast_start(st) for st in node.body))
		ln, depth = (int(node.lineno), 0)
		while ln < first_body:
			txt = lines[ln - 1].split('#', 1)[0]
			depth += txt.count('(') - txt.count(')')
			if 0 >= depth and txt.rstrip().endswith(':'):
				break
			ln += 1
		return ln
	# 2026-12-29
	# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
	# https://github.com/dmitry-ai/harness/issues/1247
	# @used-by :meth:`PythonMemberOrderFixer.apply_repo()`
	# @used-by :meth:`PythonMemberOrderFixer.audit_repo()`
	@classmethod
	def __discover_files(cls, target: Path, exts: frozenset[str]) -> list[tuple[Path, str]]:
		root = Path(target).resolve()
		if root.is_file():
			r = [(root, root.name)] if df_path_suffix(root) in exts else []
		else:
			out: list[tuple[Path, str]] = []
			for dirpath, dirnames, filenames in os.walk(root):
				dirnames[:] = sorted((d for d in dirnames if d not in cls.SKIP_PARTS and d.lower() not in cls.SKIP_PARTS))
				base = Path(dirpath)
				for fn in sorted(filenames):
					fp = base / fn
					if df_path_suffix(fp) in exts:
						out.append((fp, fp.relative_to(root).as_posix()))
			r = sorted(out, key=lambda item: item[1])
		return r
	# 2026-12-29
	# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
	# https://github.com/dmitry-ai/harness/issues/1247
	# @used-by :meth:`PythonMemberOrderFixer.__reorder_class()`
	# @used-by :meth:`PythonMemberOrderFixer.__reorder_contiguous()`
	@classmethod
	def __is_static_method(cls, node: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
		r = False
		for dec in node.decorator_list:
			name = dec.id if isinstance(dec, ast.Name) else (dec.attr if isinstance(dec, ast.Attribute) else '')
			if name in cls.__PY_STATIC_DECS:
				r = True
				break
		return r
	# 2026-12-29
	# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
	# https://github.com/dmitry-ai/harness/issues/1247
	# @used-by :meth:`PythonMemberOrderFixer.__reorder_contiguous()`
	@staticmethod
	def __leading_start(lines: list[str], ast_start: int, min_line: int) -> int:
		cur = ast_start
		while cur - 1 >= min_line:
			prev = lines[cur - 2].lstrip()
			if '' == prev or prev.startswith('#'):
				cur -= 1
			else:
				break
		return cur
	# 2026-12-29
	# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
	# https://github.com/dmitry-ai/harness/issues/1247
	# @used-by :meth:`PythonMemberOrderFixer.apply_repo()`
	# @used-by :meth:`PythonMemberOrderFixer.audit_repo()`
	@staticmethod
	def __normalize_exts(exts: Sequence[str] | None, default: frozenset[str]) -> frozenset[str]:
		cleaned = {f".{str(e).strip().lstrip('.').lower()}" for e in (exts or ()) if str(e).strip()}
		return frozenset(cleaned & PolyglotMemberStaticOrderAnalyzer.ALL_EXTS) if cleaned else default
	# 2026-12-29
	# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
	# https://github.com/dmitry-ai/harness/issues/1247
	# @used-by :meth:`PythonMemberOrderFixer.fix_python_source()`
	@classmethod
	def __reorder_class(cls, lines: list[str], node: ast.ClassDef) -> str | None:
		m_idxs = [i for i, st in enumerate(node.body) if isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef))]
		flags = [cls.__is_static_method(node.body[i]) for i in m_idxs]
		has_mix = any((flags[k] and (not flags[j]) for k in range(len(flags)) for j in range(k + 1, len(flags))))
		if not has_mix:
			r: str | None = None
		elif any((not isinstance(node.body[i], (ast.FunctionDef, ast.AsyncFunctionDef)) for i in range(m_idxs[0], m_idxs[-1] + 1))):
			r = 'non_method_between_methods'
		elif MemberOrderRefactorSpecification.has_py_header_conflict([node.body[i] for i in m_idxs]):
			r = 'static_ref_in_non_static_header'
		else:
			r = cls.__reorder_contiguous(lines, node, m_idxs)
		return r
	# 2026-12-29
	# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
	# https://github.com/dmitry-ai/harness/issues/1247
	# @used-by :meth:`PythonMemberOrderFixer.__reorder_class()`
	@classmethod
	def __reorder_contiguous(cls, lines: list[str], node: ast.ClassDef, m_idxs: list[int]) -> str | None:
		prev_end = int(node.body[m_idxs[0] - 1].end_lineno or node.lineno) if 0 < m_idxs[0] else cls.__class_header_end(lines, node)
		blocks: list[tuple[bool, list[str]]] = []
		region_start, region_end, err = (0, 0, None)
		for pos, idx in enumerate(m_idxs):
			st = node.body[idx]
			ast_start, end_ln = (cls.__stmt_ast_start(st), int(st.end_lineno or st.lineno))
			start_ln = cls.__leading_start(lines, ast_start, prev_end + 1)
			if start_ln <= prev_end or end_ln < start_ln:
				err = 'overlapping_method_span'
				break
			region_start = start_ln if 0 == pos else region_start
			region_end, prev_end = (end_ln, end_ln)
			blocks.append((cls.__is_static_method(st), lines[start_ln - 1:end_ln]))
		if None is err and blocks:
			reordered = [ln for is_s, chunk in blocks if not is_s for ln in chunk] + [ln for is_s, chunk in blocks if is_s for ln in chunk]
			lines[region_start - 1:region_end] = reordered
		return err
	# 2026-12-29
	# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
	# https://github.com/dmitry-ai/harness/issues/1247
	# @used-by :meth:`PythonMemberOrderFixer.__class_header_end()`
	# @used-by :meth:`PythonMemberOrderFixer.__reorder_contiguous()`
	@staticmethod
	def __stmt_ast_start(stmt: ast.stmt) -> int:
		decs = [int(d.lineno) for d in getattr(stmt, 'decorator_list', ())]
		return min((int(stmt.lineno), *decs)) if decs else int(stmt.lineno)
	# 2026-12-29
	# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
	# https://github.com/dmitry-ai/harness/issues/1247
	# @used-by :meth:`PythonMemberOrderFixer.exec_cli()`
	# @used-by tests/121–140/131.py::T131::t10
	@classmethod
	def apply_repo(cls, target: Path, *, exts: Sequence[str] | None=None) -> dict[str, Any]:
		eff_exts = cls.__normalize_exts(exts, PolyglotMemberStaticOrderAnalyzer.PY_EXTS) & PolyglotMemberStaticOrderAnalyzer.PY_EXTS
		fixed, skipped, scanned = ([], [], 0)
		for fp, rel in cls.__discover_files(target, eff_exts):
			scanned += 1
			raw = fp.read_text(encoding='utf-8')
			new_src, changed, reason = cls.fix_python_source(rel, raw)
			if changed:
				dfh_replace_bytes(fp, new_src.encode('utf-8'))
				fixed.append(rel)
			elif None is not reason:
				skipped.append({'file': rel, 'reason': reason})
		return {'fixed_count': len(fixed), 'fixed_files': fixed, 'scanned_files': scanned, 'skipped_count': len(skipped), 'skipped_files': skipped, 'valid': 0 == len(skipped)}
	# 2026-12-29
	# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
	# https://github.com/dmitry-ai/harness/issues/1247
	# @used-by :meth:`PythonMemberOrderFixer.exec_cli()`
	# @used-by tests/121–140/131.py::T131::t5
	@classmethod
	def audit_repo(cls, target: Path, *, exts: Sequence[str] | None=None) -> dict[str, Any]:
		eff_exts = cls.__normalize_exts(exts, PolyglotMemberStaticOrderAnalyzer.ALL_EXTS)
		files: list[dict[str, Any]] = []
		scanned = 0
		for fp, rel in cls.__discover_files(target, eff_exts):
			scanned += 1
			errs = PolyglotMemberStaticOrderAnalyzer.check(rel, fp.read_text(encoding='utf-8', errors='replace'))
			if errs:
				files.append({'errors': errs, 'file': rel})
		return {'scanned_files': scanned, 'valid': 0 == len(files), 'violation_file_count': len(files), 'violations': files}
	# 2026-12-29
	# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
	# https://github.com/dmitry-ai/harness/issues/1247
	# @used-by :meth:`PythonMemberOrderFixer.register()`
	# @used-by tests/121–140/131.py::T131::t5
	@classmethod
	def exec_cli(cls, args: Any) -> dict[str, Any]:
		target = Path(getattr(args, 'target', None) or '.').resolve()
		exts = list(getattr(args, 'ext', None) or ())
		return cls.apply_repo(target, exts=exts) if bool(getattr(args, 'apply', False)) else cls.audit_repo(target, exts=exts)
	# 2026-12-29
	# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
	# https://github.com/dmitry-ai/harness/issues/1247
	# @used-by :meth:`PythonMemberOrderFixer.apply_repo()`
	# @used-by tests/121–140/131.py::T131::t11
	# @used-by tests/121–140/131.py::T131::t4
	# @used-by tests/121–140/131.py::T131::t9
	@classmethod
	def fix_python_source(cls, rel_path: str, source: str) -> tuple[str, bool, str | None]:
		if not PolyglotMemberStaticOrderAnalyzer.has_violations(PolyglotMemberStaticOrderAnalyzer.analyze_source(rel_path, source)):
			r: tuple[str, bool, str | None] = (source, False, None)
		else:
			nl = '\r\n' if '\r\n' in source else '\n'
			lines = source.splitlines()
			classes = sorted((n for n in ast.walk(ast.parse(source)) if isinstance(n, ast.ClassDef)), key=lambda n: (-int(n.lineno), -int(n.col_offset)))
			skip_err = next((e for c in classes if None is not (e := cls.__reorder_class(lines, c))), None)
			new_src = nl.join(lines) + (nl if source.endswith('\n') else '')
			if None is not skip_err:
				r = (source, False, skip_err)
			elif MemberOrderRefactorSpecification.is_member_order_only(rel_path, source, new_src) and (not PolyglotMemberStaticOrderAnalyzer.has_violations(PolyglotMemberStaticOrderAnalyzer.analyze_source(rel_path, new_src))):
				r = (new_src, True, None)
			else:
				r = (source, False, 'verification_failed')
		return r
	# 2026-12-29
	# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
	# https://github.com/dmitry-ai/harness/issues/1247
	# @used-by :func:`Df.Harness.lib.cli_registry_defs._register_tool_group()`
	@staticmethod
	def register_commands(register_fn: Callable) -> None:
		PythonMemberOrderFixer().register(register_fn)