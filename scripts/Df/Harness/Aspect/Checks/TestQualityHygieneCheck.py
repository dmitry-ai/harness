# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Sequence
from pathlib import Path
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.Tdd.TestLayoutSpecification import TestLayoutSpecification
import ast
# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
class TestQualityHygieneCheck:
	ASPECT_ID = 'code4.test_quality_hygiene'
	RULE_REF = 'CODE-4'
	__ASSERT_BOOL = frozenset({'assertFalse', 'assertTrue'})
	__ASSERT_CMP = frozenset({'assertEqual', 'assertIs', 'assertIsNot', 'assertNotEqual'})
	__ASSERT_TRIVIAL = frozenset({'assertIsInstance', 'assertNotIsInstance'})
	__LIVE_ANCHORS = frozenset({'HARNESS_CODE', 'HARNESS_META', 'REPO_ROOT', 'SCRIPTS_DIR', 'TESTS_DIR', '__file__'})
	__LIVE_CALLS = frozenset({'dfh_harness_root', 'dfh_repo_root', 'dfh_var_value'})
	__NON_PATH_ATTRS = frozenset({'exists', 'is_dir', 'is_file', 'name', 'parts', 'read_bytes', 'read_text', 'stat', 'stem', 'suffix', 'suffixes'})
	__PATH_TYPES = frozenset({'Path', 'PurePath', 'PurePosixPath', 'PureWindowsPath'})
	__PROSE_SEGMENTS = frozenset({'rules', 'skills'})
	__READ_METHODS = frozenset({'open', 'read_bytes', 'read_text'})
	__RUNNER_CLASSES = frozenset({'LandSuiteRunner', 'ParallelRunner', 'PytestWorkstealRunner', 'SuiteRunner'})
	__RUNNER_METHODS = frozenset({'run', 'run_for_parallel', 'run_for_suite', 'run_suite'})
	__TRACKED = ('bare_prose', 'live', 'prose', 'runners')
	__TRIVIAL_FUNCS = frozenset({'callable', 'hasattr', 'isinstance'})
	# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
	# @used-by :meth:`TestQualityHygieneCheck.__scan_comp()`
	# @used-by :meth:`TestQualityHygieneCheck.__scan_expr_calls()`
	# @used-by :meth:`TestQualityHygieneCheck.__scan_stmt()`
	# @used-by :meth:`TestQualityHygieneCheck.__scan_with()`
	@classmethod
	def __apply_binding(cls, targets: Sequence[ast.AST], val: ast.AST | None, st: dict[str, set[str]]) -> None:
		snap = cls.__copy_state(st)
		for tgt in targets:
			cls.__bind_one(tgt, val, snap, st)
	# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
	# @used-by :meth:`TestQualityHygieneCheck.__prose_read_target()`
	# @used-by :meth:`TestQualityHygieneCheck.__tree_scan_target()`
	@staticmethod
	def __arg_or_kw(node: ast.Call, idx: int, kw_name: str) -> ast.AST | None:
		return node.args[idx] if idx < len(node.args) else next((kw.value for kw in node.keywords if kw_name == kw.arg), None)
	# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
	# @used-by :meth:`TestQualityHygieneCheck.__check_tree()`
	@classmethod
	def __assert_helpers(cls, cls_node: ast.ClassDef) -> set[str]:
		helpers = {m.name: m for m in cls_node.body if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)) and TestLayoutSpecification.is_helper_method_name(m.name)}
		ok = {nm for nm, fn in helpers.items() if cls.__has_behavioral_assert(fn)}
		while (added := {nm for nm, fn in helpers.items() if nm not in ok and cls.__calls_helper(fn, ok, cls_node.name)}):
			ok.update(added)
		return ok
	# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
	# @used-by :meth:`TestQualityHygieneCheck.__apply_binding()`
	@classmethod
	def __bind_one(cls, tgt: ast.AST, val: ast.AST | None, snap: dict[str, set[str]], st: dict[str, set[str]]) -> None:
		if isinstance(tgt, (ast.Tuple, ast.List)) and isinstance(val, (ast.Tuple, ast.List)) and len(tgt.elts) == len(val.elts) and (not any((isinstance(e, ast.Starred) for e in tgt.elts))):
			for t_el, v_el in zip(tgt.elts, val.elts):
				cls.__bind_one(t_el, v_el, snap, st)
		elif (names := cls.__target_names((tgt,))):
			ok_p = None is not val and (not cls.__is_non_path(val))
			is_live = ok_p and cls.__uses_live_anchor(val, snap['live'])
			has_pr = ok_p and cls.__has_prose_segment(val, snap['prose'] | snap['bare_prose'])
			is_bare = (not is_live) and has_pr and cls.__is_pure_literal_path(val, snap['bare_prose'])
			for key, flag in (('bare_prose', is_bare), ('live', is_live), ('prose', is_live and has_pr), ('runners', isinstance(val, ast.Call) and cls.__expr_is_runner_cls(val.func, snap['runner_cls']))):
				st[key].update(names) if flag else st[key].difference_update(names)
	# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
	# @used-by :meth:`TestQualityHygieneCheck.__assert_helpers()`
	# @used-by :meth:`TestQualityHygieneCheck.__check_tree()`
	@classmethod
	def __calls_helper(cls, fn: ast.FunctionDef | ast.AsyncFunctionDef, names: set[str], cls_name: str) -> bool:
		owners = {'cls', 'self', cls_name}
		return any((isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in names and isinstance(n.func.value, ast.Name) and n.func.value.id in owners for n in cls.__direct_nodes(fn.body)))
	# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
	# @used-by :meth:`TestQualityHygieneCheck.__scan_expr_calls()`
	@classmethod
	def __check_call(cls, node: ast.Call, rel: str, st: dict[str, set[str]], in_patch: bool) -> list[Violation]:
		out: list[Violation] = []
		if None is not (prose := cls.__prose_read_target(node)) and cls.__is_live_prose_target(prose, st):
			out.append(Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=f'CODE-4 ({rel}:{node.lineno}): reading live rules/skills prose in tests is prohibited; test code contracts via synthetic temp fixtures', line=node.lineno, fingerprint=f'live_prose_read:{node.lineno}'))
		if None is not (scan := cls.__tree_scan_target(node, st['os_mods'], st['walk_fns'])) and (cls.__uses_live_anchor(scan, st['live']) or cls.__is_pure_literal_path(scan, st['bare_prose'])):
			out.append(Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=f'CODE-4 ({rel}:{node.lineno}): scanning live repository trees via rglob/os.walk in tests is prohibited; use a temp fixture', line=node.lineno, fingerprint=f'live_repo_tree_scan:{node.lineno}'))
		if (not in_patch) and cls.__is_unmocked_runner_call(node, st['runners'], st['runner_cls']):
			out.append(Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=f'CODE-4 ({rel}:{node.lineno}): unmocked nested test-runner execution prohibited in tests; mock runner worker or inject anchor_fn', line=node.lineno, fingerprint=f'unmocked_nested_runner:{node.lineno}'))
		return out
	# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
	# @used-by :meth:`TestQualityHygieneCheck.evaluate()`
	@classmethod
	def __check_tree(cls, tree: ast.Module, rel: str) -> list[Violation]:
		out = cls.__scan_stmts(tree.body, rel, cls.__collect_aliases(tree), False)
		for node in tree.body:
			if isinstance(node, ast.ClassDef):
				ok_helpers = cls.__assert_helpers(node)
				for item in node.body:
					if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and TestLayoutSpecification.is_test_method_name(item.name) and (not cls.__has_behavioral_assert(item)) and (not cls.__calls_helper(item, ok_helpers, node.name)):
						out.append(Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=f'CODE-4 ({rel}:{item.lineno}): test method {item.name} lacks a behavioral assertion (non-trivial assert/self.assert*/pytest.raises)', line=item.lineno, fingerprint=f'no_behavioral_assert:{item.name}'))
		return out
	# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
	# @used-by :meth:`TestQualityHygieneCheck.__scan_stmt()`
	@staticmethod
	def __child_blocks(stmt: ast.stmt) -> list[Sequence[ast.stmt]]:
		if isinstance(stmt, (ast.Try, getattr(ast, 'TryStar', ast.Try))):
			blocks: list[Sequence[ast.stmt]] = [[*stmt.body, *stmt.orelse]] if stmt.body or stmt.orelse else []
			blocks.extend((h.body for h in stmt.handlers if h.body))
		else:
			blocks = [val for attr in ('body', 'orelse') if isinstance((val := getattr(stmt, attr, None)), list) and val and isinstance(val[0], ast.stmt)]
			blocks.extend((c.body for c in getattr(stmt, 'cases', ()) if getattr(c, 'body', None)))
		return blocks
	# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
	# @used-by :meth:`TestQualityHygieneCheck.__check_tree()`
	@classmethod
	def __collect_aliases(cls, tree: ast.Module) -> dict[str, set[str]]:
		os_mods, walk_fns, runner_cls = ({'os'}, set(), set(cls.__RUNNER_CLASSES))
		for node in ast.walk(tree):
			if isinstance(node, ast.Import):
				os_mods.update((a.asname or a.name for a in node.names if 'os' == a.name))
			elif isinstance(node, ast.ImportFrom):
				walk_fns.update(('walk' if '*' == a.name else (a.asname or a.name) for a in node.names if 'os' == node.module and a.name in ('*', 'walk')))
				runner_cls.update((a.asname or a.name for a in node.names if a.name in cls.__RUNNER_CLASSES))
		return {'bare_prose': set(), 'live': set(), 'os_mods': os_mods, 'prose': set(), 'runner_cls': runner_cls, 'runners': set(), 'walk_fns': walk_fns}
	# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
	# @used-by :meth:`TestQualityHygieneCheck.__apply_binding()`
	# @used-by :meth:`TestQualityHygieneCheck.__drop_params()`
	# @used-by :meth:`TestQualityHygieneCheck.__scan_comp()`
	# @used-by :meth:`TestQualityHygieneCheck.__scan_compound()`
	# @used-by :meth:`TestQualityHygieneCheck.__scan_def()`
	# @used-by :meth:`TestQualityHygieneCheck.__scan_stmt()`
	@staticmethod
	def __copy_state(st: dict[str, set[str]]) -> dict[str, set[str]]:
		return {k: set(v) for k, v in st.items()}
	# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
	# @used-by :meth:`TestQualityHygieneCheck.__calls_helper()`
	# @used-by :meth:`TestQualityHygieneCheck.__has_behavioral_assert()`
	@classmethod
	def __direct_nodes(cls, nodes: Sequence[ast.AST]) -> list[ast.AST]:
		out: list[ast.AST] = []
		for n in nodes:
			if not isinstance(n, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
				out.append(n)
				out.extend(cls.__direct_nodes(tuple(ast.iter_child_nodes(n))))
		return out
	# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
	# @used-by :meth:`TestQualityHygieneCheck.__scan_def()`
	# @used-by :meth:`TestQualityHygieneCheck.__scan_expr_calls()`
	@classmethod
	def __drop_params(cls, st: dict[str, set[str]], args: ast.arguments) -> dict[str, set[str]]:
		out = cls.__copy_state(st)
		pnames = {a.arg for a in (*args.posonlyargs, *args.args, *args.kwonlyargs, args.vararg, args.kwarg) if None is not a}
		for k in cls.__TRACKED:
			out[k].difference_update(pnames)
		return out
	# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
	# @used-by :meth:`TestQualityHygieneCheck.__bind_one()`
	# @used-by :meth:`TestQualityHygieneCheck.__is_unmocked_runner_call()`
	@staticmethod
	def __expr_is_runner_cls(expr: ast.AST, runner_cls: set[str]) -> bool:
		return (isinstance(expr, ast.Name) and expr.id in runner_cls) or (isinstance(expr, ast.Attribute) and expr.attr in runner_cls)
	# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
	# @used-by :meth:`TestQualityHygieneCheck.__scan_def()`
	# @used-by :meth:`TestQualityHygieneCheck.__scan_with()`
	@staticmethod
	def __expr_patches_runner(expr: ast.AST, runner_cls: set[str]) -> bool:
		has_patch, has_runner = (False, False)
		for sub in ast.walk(expr):
			if (isinstance(sub, ast.Name) and 'patch' == sub.id) or (isinstance(sub, ast.Attribute) and sub.attr in ('multiple', 'object', 'patch', 'setattr')):
				has_patch = True
			if (isinstance(sub, ast.Name) and sub.id in runner_cls) or (isinstance(sub, ast.Attribute) and sub.attr in runner_cls) or (isinstance(sub, ast.Constant) and isinstance(sub.value, str) and any((r in sub.value for r in runner_cls))):
				has_runner = True
		return has_patch and has_runner
	# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
	# @used-by :meth:`TestQualityHygieneCheck.__assert_helpers()`
	# @used-by :meth:`TestQualityHygieneCheck.__check_tree()`
	@classmethod
	def __has_behavioral_assert(cls, fn: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
		return any(((isinstance(n, ast.Assert) and (not cls.__is_trivial_expr(n.test))) or (isinstance(n, ast.Call) and cls.__is_behavioral_assert_call(n)) for n in cls.__direct_nodes(fn.body)))
	# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
	# @used-by :meth:`TestQualityHygieneCheck.__bind_one()`
	# @used-by :meth:`TestQualityHygieneCheck.__is_live_prose_target()`
	@classmethod
	def __has_prose_segment(cls, expr: ast.AST, prose_vars: set[str]) -> bool:
		return any((isinstance(n, ast.Name) and n.id in prose_vars for n in ast.walk(expr))) or any(('SKILL.md' in n.value or any((seg in n.value.replace('\\', '/').split('/') for seg in cls.__PROSE_SEGMENTS)) for n in ast.walk(expr) if isinstance(n, ast.Constant) and isinstance(n.value, str)))
	# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
	# @used-by :meth:`TestQualityHygieneCheck.__has_behavioral_assert()`
	@classmethod
	def __is_behavioral_assert_call(cls, node: ast.Call) -> bool:
		fn, r = (node.func, False)
		if isinstance(fn, ast.Attribute) and isinstance(fn.value, ast.Name):
			if 'pytest' == fn.value.id:
				r = fn.attr in ('raises', 'warns')
			elif 'self' == fn.value.id and (fn.attr.startswith('assert') or 'fail' == fn.attr):
				if fn.attr in cls.__ASSERT_BOOL:
					r = bool(node.args) and (not cls.__is_trivial_expr(node.args[0]))
				elif fn.attr in cls.__ASSERT_CMP:
					r = 2 <= len(node.args) and (not (isinstance(node.args[0], ast.Constant) and isinstance(node.args[1], ast.Constant)))
				else:
					r = fn.attr not in cls.__ASSERT_TRIVIAL
		return r
	# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
	# @used-by :meth:`TestQualityHygieneCheck.__check_call()`
	@classmethod
	def __is_live_prose_target(cls, expr: ast.AST, st: dict[str, set[str]]) -> bool:
		return (not cls.__is_non_path(expr)) and cls.__has_prose_segment(expr, st['prose'] | st['bare_prose']) and (cls.__uses_live_anchor(expr, st['live']) or cls.__is_pure_literal_path(expr, st['bare_prose']))
	# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
	# @used-by :meth:`TestQualityHygieneCheck.__bind_one()`
	# @used-by :meth:`TestQualityHygieneCheck.__is_live_prose_target()`
	# @used-by :meth:`TestQualityHygieneCheck.__is_pure_literal_path()`
	@classmethod
	def __is_non_path(cls, expr: ast.AST) -> bool:
		return (isinstance(expr, ast.Attribute) and expr.attr in cls.__NON_PATH_ATTRS) or (isinstance(expr, ast.Call) and ((isinstance(expr.func, ast.Attribute) and expr.func.attr in cls.__NON_PATH_ATTRS) or (isinstance(expr.func, ast.Name) and expr.func.id in ('len', 'parse'))))
	# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
	# @used-by :meth:`TestQualityHygieneCheck.__bind_one()`
	# @used-by :meth:`TestQualityHygieneCheck.__check_call()`
	# @used-by :meth:`TestQualityHygieneCheck.__is_live_prose_target()`
	@classmethod
	def __is_pure_literal_path(cls, expr: ast.AST, bare_vars: set[str]) -> bool:
		has_val = any(((isinstance(n, ast.Constant) and isinstance(n.value, str)) or (isinstance(n, ast.Name) and n.id in bare_vars) for n in ast.walk(expr)))
		bad_name = any((isinstance(n, ast.Name) and n.id not in cls.__PATH_TYPES and n.id not in ('join', 'os', 'path') and n.id not in bare_vars for n in ast.walk(expr)))
		return (not cls.__is_non_path(expr)) and has_val and (not bad_name)
	# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
	# @used-by :meth:`TestQualityHygieneCheck.__has_behavioral_assert()`
	# @used-by :meth:`TestQualityHygieneCheck.__is_behavioral_assert_call()`
	@classmethod
	def __is_trivial_expr(cls, expr: ast.AST) -> bool:
		if isinstance(expr, ast.Constant):
			r = True
		elif isinstance(expr, (ast.BoolOp, ast.UnaryOp)):
			r = cls.__is_trivial_expr(expr.operand) if isinstance(expr, ast.UnaryOp) else all((cls.__is_trivial_expr(v) for v in expr.values))
		elif isinstance(expr, ast.Compare):
			r = isinstance(expr.left, ast.Constant) and all((isinstance(c, ast.Constant) for c in expr.comparators))
		elif isinstance(expr, ast.Call):
			nm = expr.func.id if isinstance(expr.func, ast.Name) else (expr.func.attr if isinstance(expr.func, ast.Attribute) else '')
			r = nm in cls.__TRIVIAL_FUNCS or ('bool' == nm and 1 == len(expr.args) and cls.__is_trivial_expr(expr.args[0]))
		else:
			r = False
		return r
	# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
	# @used-by :meth:`TestQualityHygieneCheck.__check_call()`
	@classmethod
	def __is_unmocked_runner_call(cls, node: ast.Call, runner_vars: set[str], runner_cls: set[str]) -> bool:
		fn = node.func
		is_m = isinstance(fn, ast.Attribute) and fn.attr in cls.__RUNNER_METHODS
		is_r = is_m and (cls.__expr_is_runner_cls(fn.value, runner_cls) or (isinstance(fn.value, ast.Name) and fn.value.id in runner_vars) or (isinstance(fn.value, ast.Call) and cls.__expr_is_runner_cls(fn.value.func, runner_cls)))
		return is_r and (not ('run_suite' == fn.attr and any(('anchor_fn' == kw.arg for kw in node.keywords))))
	# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
	# @used-by :meth:`TestQualityHygieneCheck.__scan_compound()`
	# @used-by :meth:`TestQualityHygieneCheck.__scan_stmt()`
	@classmethod
	def __merge_states(cls, st: dict[str, set[str]], orig: dict[str, set[str]], branches: Sequence[dict[str, set[str]]]) -> None:
		for k in cls.__TRACKED:
			st[k] = (orig[k] - set().union(*(orig[k] - b[k] for b in branches))) | set().union(*(b[k] - orig[k] for b in branches))
	# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
	# @used-by :meth:`TestQualityHygieneCheck.__check_call()`
	@classmethod
	def __prose_read_target(cls, node: ast.Call) -> ast.AST | None:
		fn = node.func
		if isinstance(fn, ast.Name) and 'open' == fn.id:
			r = cls.__arg_or_kw(node, 0, 'file')
		elif isinstance(fn, ast.Attribute) and fn.attr in cls.__READ_METHODS:
			vn = fn.value.id if isinstance(fn.value, ast.Name) else ''
			r = cls.__arg_or_kw(node, 0, 'file' if vn in ('builtins', 'io') else 'self') if vn in ('builtins', 'io') or vn in cls.__PATH_TYPES else fn.value
		else:
			r = None
		return r
	# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
	# @used-by :meth:`TestQualityHygieneCheck.__scan_expr_calls()`
	@classmethod
	def __scan_comp(cls, expr: ast.DictComp | ast.GeneratorExp | ast.ListComp | ast.SetComp, rel: str, st: dict[str, set[str]], in_patch: bool) -> list[Violation]:
		out, c_st = ([], cls.__copy_state(st))
		for gen in expr.generators:
			out.extend(cls.__scan_expr_calls(gen.iter, rel, c_st, in_patch))
			cls.__apply_binding((gen.target,), gen.iter, c_st)
			out.extend([v for cond in gen.ifs for v in cls.__scan_expr_calls(cond, rel, c_st, in_patch)])
		for sub in (expr.key, expr.value) if isinstance(expr, ast.DictComp) else (expr.elt,):
			out.extend(cls.__scan_expr_calls(sub, rel, c_st, in_patch))
		return out
	# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
	# @used-by :meth:`TestQualityHygieneCheck.__scan_stmt()`
	@classmethod
	def __scan_compound(cls, stmt: ast.stmt, blocks: list[Sequence[ast.stmt]], rel: str, st: dict[str, set[str]], in_patch: bool) -> list[Violation]:
		out = [v for ch in ast.iter_child_nodes(stmt) for v in (cls.__scan_expr_calls(ch.guard, rel, st, in_patch) if isinstance(ch, ast.match_case) and None is not ch.guard else (() if isinstance(ch, (ast.ExceptHandler, ast.match_case, ast.stmt)) else cls.__scan_expr_calls(ch, rel, st, in_patch)))]
		orig, branches = (cls.__copy_state(st), [])
		for blk in blocks:
			b_st = cls.__copy_state(orig)
			out.extend(cls.__scan_stmts(blk, rel, b_st, in_patch))
			branches.append(b_st)
		cls.__merge_states(st, orig, branches)
		if isinstance(stmt, (ast.Try, getattr(ast, 'TryStar', ast.Try))) and stmt.finalbody:
			out.extend(cls.__scan_stmts(stmt.finalbody, rel, st, in_patch))
		return out
	# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
	# @used-by :meth:`TestQualityHygieneCheck.__scan_stmt()`
	@classmethod
	def __scan_def(cls, stmt: ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef, rel: str, st: dict[str, set[str]], in_patch: bool) -> list[Violation]:
		hdr = [*stmt.decorator_list, *((*stmt.bases, *(kw.value for kw in stmt.keywords)) if isinstance(stmt, ast.ClassDef) else (*stmt.args.defaults, *(d for d in stmt.args.kw_defaults if None is not d)))]
		out = [v for e in hdr for v in cls.__scan_expr_calls(e, rel, st, in_patch)]
		body_st = cls.__copy_state(st) if isinstance(stmt, ast.ClassDef) else cls.__drop_params(st, stmt.args)
		dec_p = in_patch or any((cls.__expr_patches_runner(d, body_st['runner_cls']) for d in stmt.decorator_list))
		return out + cls.__scan_stmts(stmt.body, rel, body_st, dec_p)
	# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
	# @used-by :meth:`TestQualityHygieneCheck.__scan_comp()`
	# @used-by :meth:`TestQualityHygieneCheck.__scan_compound()`
	# @used-by :meth:`TestQualityHygieneCheck.__scan_def()`
	# @used-by :meth:`TestQualityHygieneCheck.__scan_stmt()`
	# @used-by :meth:`TestQualityHygieneCheck.__scan_with()`
	@classmethod
	def __scan_expr_calls(cls, expr: ast.AST, rel: str, st: dict[str, set[str]], in_patch: bool) -> list[Violation]:
		if isinstance(expr, (ast.DictComp, ast.GeneratorExp, ast.ListComp, ast.SetComp)):
			out = cls.__scan_comp(expr, rel, st, in_patch)
		elif isinstance(expr, ast.NamedExpr):
			out = cls.__scan_expr_calls(expr.value, rel, st, in_patch)
			cls.__apply_binding((expr.target,), expr.value, st)
		elif isinstance(expr, ast.Lambda):
			out = [v for d in (*expr.args.defaults, *(k for k in expr.args.kw_defaults if None is not k)) for v in cls.__scan_expr_calls(d, rel, st, in_patch)]
			out.extend(cls.__scan_expr_calls(expr.body, rel, cls.__drop_params(st, expr.args), in_patch))
		else:
			out = cls.__check_call(expr, rel, st, in_patch) if isinstance(expr, ast.Call) else []
			for ch in ast.iter_child_nodes(expr):
				out.extend(cls.__scan_expr_calls(ch, rel, st, in_patch))
		return out
	# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
	# @used-by :meth:`TestQualityHygieneCheck.__scan_stmts()`
	@classmethod
	def __scan_stmt(cls, stmt: ast.stmt, rel: str, st: dict[str, set[str]], in_patch: bool) -> list[Violation]:
		if isinstance(stmt, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
			out = cls.__scan_def(stmt, rel, st, in_patch)
		elif isinstance(stmt, (ast.With, ast.AsyncWith)):
			out = cls.__scan_with(stmt, rel, st, in_patch)
		elif isinstance(stmt, (ast.For, ast.AsyncFor)):
			out, orig = (cls.__scan_expr_calls(stmt.iter, rel, st, in_patch), cls.__copy_state(st))
			loop_st, else_st = (cls.__copy_state(orig), cls.__copy_state(orig))
			cls.__apply_binding((stmt.target,), stmt.iter, loop_st)
			out.extend(cls.__scan_stmts(stmt.body, rel, loop_st, in_patch))
			out.extend(cls.__scan_stmts(stmt.orelse, rel, else_st, in_patch))
			cls.__merge_states(st, orig, (loop_st, else_st) if stmt.orelse else (loop_st,))
		elif (blocks := cls.__child_blocks(stmt)):
			out = cls.__scan_compound(stmt, blocks, rel, st, in_patch)
		else:
			out = cls.__scan_expr_calls(stmt, rel, st, in_patch)
			if isinstance(stmt, (ast.Assign, ast.AnnAssign)):
				cls.__apply_binding(stmt.targets if isinstance(stmt, ast.Assign) else (stmt.target,), stmt.value, st)
		return out
	# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
	# @used-by :meth:`TestQualityHygieneCheck.__check_tree()`
	# @used-by :meth:`TestQualityHygieneCheck.__scan_compound()`
	# @used-by :meth:`TestQualityHygieneCheck.__scan_def()`
	# @used-by :meth:`TestQualityHygieneCheck.__scan_stmt()`
	# @used-by :meth:`TestQualityHygieneCheck.__scan_with()`
	@classmethod
	def __scan_stmts(cls, stmts: Sequence[ast.stmt], rel: str, st: dict[str, set[str]], in_patch: bool) -> list[Violation]:
		return [v for stmt in stmts for v in cls.__scan_stmt(stmt, rel, st, in_patch)]
	# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
	# @used-by :meth:`TestQualityHygieneCheck.__scan_stmt()`
	@classmethod
	def __scan_with(cls, stmt: ast.With | ast.AsyncWith, rel: str, st: dict[str, set[str]], in_patch: bool) -> list[Violation]:
		w_p = in_patch or any((cls.__expr_patches_runner(it.context_expr, st['runner_cls']) for it in stmt.items))
		out: list[Violation] = []
		for it in stmt.items:
			out.extend(cls.__scan_expr_calls(it.context_expr, rel, st, in_patch))
			if None is not it.optional_vars:
				cls.__apply_binding((it.optional_vars,), it.context_expr, st)
		return out + cls.__scan_stmts(stmt.body, rel, st, w_p)
	# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
	# @used-by :meth:`TestQualityHygieneCheck.__bind_one()`
	@classmethod
	def __target_names(cls, targets: Sequence[ast.AST]) -> list[str]:
		out: list[str] = []
		for t in targets:
			if isinstance(t, ast.Name):
				out.append(t.id)
			elif isinstance(t, (ast.Tuple, ast.List)):
				out.extend(cls.__target_names(t.elts))
			elif isinstance(t, ast.Starred):
				out.extend(cls.__target_names((t.value,)))
		return out
	# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
	# @used-by :meth:`TestQualityHygieneCheck.__check_call()`
	@classmethod
	def __tree_scan_target(cls, node: ast.Call, os_mods: set[str], walk_fns: set[str]) -> ast.AST | None:
		fn, r = (node.func, None)
		if isinstance(fn, ast.Attribute) and 'rglob' == fn.attr:
			r = cls.__arg_or_kw(node, 0, 'self') if isinstance(fn.value, ast.Name) and fn.value.id in cls.__PATH_TYPES else fn.value
		elif isinstance(fn, ast.Attribute) and 'glob' == fn.attr:
			unb = isinstance(fn.value, ast.Name) and fn.value.id in cls.__PATH_TYPES
			pat = cls.__arg_or_kw(node, 1 if unb else 0, 'pattern')
			if isinstance(pat, ast.Constant) and isinstance(pat.value, str) and '**' in pat.value:
				r = cls.__arg_or_kw(node, 0, 'self') if unb else fn.value
		elif (isinstance(fn, ast.Attribute) and 'walk' == fn.attr and isinstance(fn.value, ast.Name) and fn.value.id in os_mods) or (isinstance(fn, ast.Name) and fn.id in walk_fns):
			r = cls.__arg_or_kw(node, 0, 'top')
		return r
	# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
	# @used-by :meth:`TestQualityHygieneCheck.__bind_one()`
	# @used-by :meth:`TestQualityHygieneCheck.__check_call()`
	# @used-by :meth:`TestQualityHygieneCheck.__is_live_prose_target()`
	@classmethod
	def __uses_live_anchor(cls, expr: ast.AST, live_vars: set[str]) -> bool:
		return any(((isinstance(s, ast.Name) and (s.id in cls.__LIVE_ANCHORS or s.id in live_vars)) or (isinstance(s, ast.Attribute) and s.attr in cls.__LIVE_ANCHORS) or (isinstance(s, ast.Call) and ((isinstance(s.func, ast.Name) and s.func.id in cls.__LIVE_CALLS) or (isinstance(s.func, ast.Attribute) and s.func.attr in cls.__LIVE_CALLS))) for s in ast.walk(expr)))
	# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.__python_code_style_specs()`
	# @used-by tests/1–20/2.py::T2::t10
	# @used-by tests/1–20/2.py::T2::t11
	# @used-by tests/1–20/2.py::T2::t12
	# @used-by tests/1–20/2.py::T2::t13
	# @used-by tests/1–20/2.py::T2::t14
	# @used-by tests/1–20/2.py::T2::t15
	# @used-by tests/1–20/2.py::T2::t8
	# @used-by tests/1–20/2.py::T2::t9
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		tail = TestLayoutSpecification.test_tail(ctx.target.path, repo_root=getattr(ctx.target, 'repo_root', None))
		return tuple(self.__check_tree(tree, Path(ctx.target.path).as_posix())) if None is not tail and tail.endswith('.py') and (not TestLayoutSpecification.is_infra_test_tail(tail)) and None is not (tree := ctx.py_ast()) else ()