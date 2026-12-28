# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Sequence
from Df.Harness.Aspect.Violation import Violation
import ast
# 2026-12-29
# "Extract TestLivePathSpecification to block live governed prose reads":
# https://github.com/dmitry-ai/harness/issues/1200
class TestLivePathSpecification:
	ASPECT_ID = 'code4.test_quality_hygiene'
	LIVE_ANCHORS = frozenset({'HARNESS_CODE', 'HARNESS_META', 'REPO_ROOT', 'SCRIPTS_DIR', 'TESTS_DIR', '__file__'})
	LIVE_CALLS = frozenset({'dfh_harness_root', 'dfh_repo_root', 'dfh_var_value'})
	LOCAL_KEYS = ('bare_prose', 'live', 'prose')
	NON_PATH_ATTRS = frozenset({'exists', 'is_dir', 'is_file', 'name', 'parts', 'read_bytes', 'read_text', 'stat', 'stem', 'suffix', 'suffixes'})
	PATH_TYPES = frozenset({'Path', 'PurePath', 'PurePosixPath', 'PureWindowsPath'})
	PROSE_SEGMENTS = frozenset({'agents', 'platforms', 'references', 'rules', 'skills'})
	READ_METHODS = frozenset({'open', 'read_bytes', 'read_text'})
	RULE_REF = 'CODE-4'
	TRACKED_KEYS = ('bare_prose', 'bare_prose_attrs', 'live', 'live_attrs', 'prose', 'prose_attrs')
	# 2026-12-29
	# "Extract TestLivePathSpecification to block live governed prose reads":
	# https://github.com/dmitry-ai/harness/issues/1200
	# @used-by :meth:`TestLivePathSpecification.has_prose_segment()`
	# @used-by :meth:`TestLivePathSpecification.is_pure_literal_path()`
	# @used-by :meth:`TestLivePathSpecification.uses_live_anchor()`
	@staticmethod
	def __is_owner_attr(node: ast.AST, owners: set[str], attrs: set[str]) -> bool:
		return isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id in owners and node.attr in attrs
	# 2026-12-29
	# "Extract TestLivePathSpecification to block live governed prose reads":
	# https://github.com/dmitry-ai/harness/issues/1200
	# @used-by :meth:`TestLivePathSpecification.bind_targets()`
	@classmethod
	def __target_attrs(cls, targets: Sequence[ast.AST], owners: set[str]) -> list[str]:
		out: list[str] = []
		for t in targets:
			if isinstance(t, ast.Attribute) and isinstance(t.value, ast.Name) and t.value.id in owners:
				out.append(t.attr)
			elif isinstance(t, (ast.Tuple, ast.List)):
				out.extend(cls.__target_attrs(t.elts, owners))
			elif isinstance(t, ast.Starred):
				out.extend(cls.__target_attrs((t.value,), owners))
		return out
	# 2026-12-29
	# "Extract TestLivePathSpecification to block live governed prose reads":
	# https://github.com/dmitry-ai/harness/issues/1200
	# @used-by :meth:`TestLivePathSpecification.bind_targets()`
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
	# 2026-12-29
	# "Extract TestLivePathSpecification to block live governed prose reads":
	# https://github.com/dmitry-ai/harness/issues/1200
	# @used-by :meth:`TestLivePathSpecification.prose_read_target()`
	# @used-by :meth:`TestLivePathSpecification.tree_scan_target()`
	@staticmethod
	def arg_or_kw(node: ast.Call, idx: int, kw_name: str) -> ast.AST | None:
		return node.args[idx] if idx < len(node.args) else next((kw.value for kw in node.keywords if kw_name == kw.arg), None)
	# 2026-12-29
	# "Extract TestLivePathSpecification to block live governed prose reads":
	# https://github.com/dmitry-ai/harness/issues/1200
	# @used-by :meth:`Df.Harness.Aspect.Checks.TestQualityHygieneCheck.TestQualityHygieneCheck.__bind_one()`
	@classmethod
	def bind_targets(cls, tgt: ast.AST, val: ast.AST | None, snap: dict[str, set[str]], st: dict[str, set[str]]) -> list[str]:
		names = cls.__target_names((tgt,))
		attrs = cls.__target_attrs((tgt,), snap['class_owners'])
		if names or attrs:
			ok_p = None is not val and (not cls.is_non_path(val))
			is_live = ok_p and cls.uses_live_anchor(val, snap)
			has_pr = ok_p and cls.has_prose_segment(val, snap)
			is_bare = (not is_live) and has_pr and cls.is_pure_literal_path(val, snap)
			attr_tgts = [*attrs, *(names if st['class_body'] else ())]
			for key, flag in (('bare_prose', is_bare), ('live', is_live), ('prose', is_live and has_pr)):
				if names:
					st[key].update(names) if flag else st[key].difference_update(names)
				if attr_tgts:
					ak = f'{key}_attrs'
					st[ak].update(attr_tgts) if flag else st[ak].difference_update(attr_tgts)
		return names
	# 2026-12-29
	# "Extract TestLivePathSpecification to block live governed prose reads":
	# https://github.com/dmitry-ai/harness/issues/1200
	# @used-by :meth:`Df.Harness.Aspect.Checks.TestQualityHygieneCheck.TestQualityHygieneCheck.__drop_params()`
	@classmethod
	def drop_params(cls, st: dict[str, set[str]], pnames: set[str]) -> None:
		st['class_body'] = set()
		for k in cls.LOCAL_KEYS:
			st[k].difference_update(pnames)
	# 2026-12-29
	# "Extract TestLivePathSpecification to block live governed prose reads":
	# https://github.com/dmitry-ai/harness/issues/1200
	# @used-by :meth:`Df.Harness.Aspect.Checks.TestQualityHygieneCheck.TestQualityHygieneCheck.__scan_def()`
	@staticmethod
	def enter_class(st: dict[str, set[str]], cls_name: str) -> dict[str, set[str]]:
		out = {k: set(v) for k, v in st.items()}
		out['class_owners'].update({'cls', 'self', cls_name})
		out['class_body'] = {'1'}
		return out
	# 2026-12-29
	# "Extract TestLivePathSpecification to block live governed prose reads":
	# https://github.com/dmitry-ai/harness/issues/1200
	# @used-by :meth:`Df.Harness.Aspect.Checks.TestQualityHygieneCheck.TestQualityHygieneCheck.__check_call()`
	@classmethod
	def evaluate_call(cls, node: ast.Call, rel: str, st: dict[str, set[str]]) -> list[Violation]:
		out: list[Violation] = []
		if None is not (prose := cls.prose_read_target(node)) and cls.is_live_prose_target(prose, st):
			out.append(Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=f'CODE-4 ({rel}:{node.lineno}): reading live agents/platforms/references/rules/skills prose in tests is prohibited; test code contracts via synthetic temp fixtures', line=node.lineno, fingerprint=f'live_prose_read:{node.lineno}'))
		if None is not (scan := cls.tree_scan_target(node, st['os_mods'], st['walk_fns'])) and cls.is_live_tree_scan_target(scan, st):
			out.append(Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=f'CODE-4 ({rel}:{node.lineno}): scanning live repository trees via rglob/os.walk in tests is prohibited; use a temp fixture', line=node.lineno, fingerprint=f'live_repo_tree_scan:{node.lineno}'))
		return out
	# 2026-12-29
	# "Extract TestLivePathSpecification to block live governed prose reads":
	# https://github.com/dmitry-ai/harness/issues/1200
	# @used-by :meth:`TestLivePathSpecification.bind_targets()`
	# @used-by :meth:`TestLivePathSpecification.is_live_prose_target()`
	@classmethod
	def has_prose_segment(cls, expr: ast.AST, st: dict[str, set[str]]) -> bool:
		p_vars, p_attrs = (st['prose'] | st['bare_prose'], st['prose_attrs'] | st['bare_prose_attrs'])
		return any(((isinstance(n, ast.Name) and n.id in p_vars) or cls.__is_owner_attr(n, st['class_owners'], p_attrs) for n in ast.walk(expr))) or any(('SKILL.md' in n.value or any((seg in n.value.replace('\\', '/').split('/') for seg in cls.PROSE_SEGMENTS)) for n in ast.walk(expr) if isinstance(n, ast.Constant) and isinstance(n.value, str)))
	# 2026-12-29
	# "Extract TestLivePathSpecification to block live governed prose reads":
	# https://github.com/dmitry-ai/harness/issues/1200
	# @used-by :meth:`Df.Harness.Aspect.Checks.TestQualityHygieneCheck.TestQualityHygieneCheck.__collect_aliases()`
	@staticmethod
	def initial_state(tree: ast.Module) -> dict[str, set[str]]:
		os_mods, walk_fns = ({'os'}, set())
		for node in ast.walk(tree):
			if isinstance(node, ast.Import):
				os_mods.update((a.asname or a.name for a in node.names if 'os' == a.name))
			elif isinstance(node, ast.ImportFrom):
				walk_fns.update(('walk' if '*' == a.name else (a.asname or a.name) for a in node.names if 'os' == node.module and a.name in ('*', 'walk')))
		return {'bare_prose': set(), 'bare_prose_attrs': set(), 'class_body': set(), 'class_owners': set(), 'live': set(), 'live_attrs': set(), 'os_mods': os_mods, 'prose': set(), 'prose_attrs': set(), 'walk_fns': walk_fns}
	# 2026-12-29
	# "Extract TestLivePathSpecification to block live governed prose reads":
	# https://github.com/dmitry-ai/harness/issues/1200
	# @used-by :meth:`TestLivePathSpecification.evaluate_call()`
	@classmethod
	def is_live_prose_target(cls, expr: ast.AST, st: dict[str, set[str]]) -> bool:
		return (not cls.is_non_path(expr)) and cls.has_prose_segment(expr, st) and (cls.uses_live_anchor(expr, st) or cls.is_pure_literal_path(expr, st))
	# 2026-12-29
	# "Extract TestLivePathSpecification to block live governed prose reads":
	# https://github.com/dmitry-ai/harness/issues/1200
	# @used-by :meth:`TestLivePathSpecification.evaluate_call()`
	@classmethod
	def is_live_tree_scan_target(cls, expr: ast.AST, st: dict[str, set[str]]) -> bool:
		return cls.uses_live_anchor(expr, st) or cls.is_pure_literal_path(expr, st)
	# 2026-12-29
	# "Extract TestLivePathSpecification to block live governed prose reads":
	# https://github.com/dmitry-ai/harness/issues/1200
	# @used-by :meth:`TestLivePathSpecification.bind_targets()`
	# @used-by :meth:`TestLivePathSpecification.is_live_prose_target()`
	# @used-by :meth:`TestLivePathSpecification.is_pure_literal_path()`
	@classmethod
	def is_non_path(cls, expr: ast.AST) -> bool:
		return (isinstance(expr, ast.Attribute) and expr.attr in cls.NON_PATH_ATTRS) or (isinstance(expr, ast.Call) and ((isinstance(expr.func, ast.Attribute) and expr.func.attr in cls.NON_PATH_ATTRS) or (isinstance(expr.func, ast.Name) and expr.func.id in ('len', 'parse'))))
	# 2026-12-29
	# "Extract TestLivePathSpecification to block live governed prose reads":
	# https://github.com/dmitry-ai/harness/issues/1200
	# @used-by :meth:`TestLivePathSpecification.bind_targets()`
	# @used-by :meth:`TestLivePathSpecification.is_live_prose_target()`
	# @used-by :meth:`TestLivePathSpecification.is_live_tree_scan_target()`
	@classmethod
	def is_pure_literal_path(cls, expr: ast.AST, st: dict[str, set[str]]) -> bool:
		bare_v, bare_a, owners = (st['bare_prose'], st['bare_prose_attrs'], st['class_owners'])
		ok_owners = {id(n.value) for n in ast.walk(expr) if cls.__is_owner_attr(n, owners, bare_a)}
		has_val = any(((isinstance(n, ast.Constant) and isinstance(n.value, str)) or (isinstance(n, ast.Name) and n.id in bare_v) or cls.__is_owner_attr(n, owners, bare_a) for n in ast.walk(expr)))
		bad_name = any((isinstance(n, ast.Name) and id(n) not in ok_owners and n.id not in cls.PATH_TYPES and n.id not in ('join', 'os', 'path') and n.id not in bare_v for n in ast.walk(expr)))
		return (not cls.is_non_path(expr)) and has_val and (not bad_name)
	# 2026-12-29
	# "Extract TestLivePathSpecification to block live governed prose reads":
	# https://github.com/dmitry-ai/harness/issues/1200
	# @used-by :meth:`TestLivePathSpecification.evaluate_call()`
	@classmethod
	def prose_read_target(cls, node: ast.Call) -> ast.AST | None:
		fn = node.func
		if isinstance(fn, ast.Name) and 'open' == fn.id:
			r = cls.arg_or_kw(node, 0, 'file')
		elif isinstance(fn, ast.Attribute) and fn.attr in cls.READ_METHODS:
			vn = fn.value.id if isinstance(fn.value, ast.Name) else ''
			r = cls.arg_or_kw(node, 0, 'file' if vn in ('builtins', 'io') else 'self') if vn in ('builtins', 'io') or vn in cls.PATH_TYPES else fn.value
		else:
			r = None
		return r
	# 2026-12-29
	# "Extract TestLivePathSpecification to block live governed prose reads":
	# https://github.com/dmitry-ai/harness/issues/1200
	# @used-by :meth:`TestLivePathSpecification.evaluate_call()`
	@classmethod
	def tree_scan_target(cls, node: ast.Call, os_mods: set[str], walk_fns: set[str]) -> ast.AST | None:
		fn, r = (node.func, None)
		if isinstance(fn, ast.Attribute) and 'rglob' == fn.attr:
			r = cls.arg_or_kw(node, 0, 'self') if isinstance(fn.value, ast.Name) and fn.value.id in cls.PATH_TYPES else fn.value
		elif isinstance(fn, ast.Attribute) and 'glob' == fn.attr:
			unb = isinstance(fn.value, ast.Name) and fn.value.id in cls.PATH_TYPES
			pat = cls.arg_or_kw(node, 1 if unb else 0, 'pattern')
			if isinstance(pat, ast.Constant) and isinstance(pat.value, str) and '**' in pat.value:
				r = cls.arg_or_kw(node, 0, 'self') if unb else fn.value
		elif (isinstance(fn, ast.Attribute) and 'walk' == fn.attr and isinstance(fn.value, ast.Name) and fn.value.id in os_mods) or (isinstance(fn, ast.Name) and fn.id in walk_fns):
			r = cls.arg_or_kw(node, 0, 'top')
		return r
	# 2026-12-29
	# "Extract TestLivePathSpecification to block live governed prose reads":
	# https://github.com/dmitry-ai/harness/issues/1200
	# @used-by :meth:`TestLivePathSpecification.bind_targets()`
	# @used-by :meth:`TestLivePathSpecification.is_live_prose_target()`
	# @used-by :meth:`TestLivePathSpecification.is_live_tree_scan_target()`
	@classmethod
	def uses_live_anchor(cls, expr: ast.AST, st: dict[str, set[str]]) -> bool:
		return any(((isinstance(s, ast.Name) and (s.id in cls.LIVE_ANCHORS or s.id in st['live'])) or (isinstance(s, ast.Attribute) and (s.attr in cls.LIVE_ANCHORS or cls.__is_owner_attr(s, st['class_owners'], st['live_attrs']))) or (isinstance(s, ast.Call) and ((isinstance(s.func, ast.Name) and s.func.id in cls.LIVE_CALLS) or (isinstance(s.func, ast.Attribute) and s.func.attr in cls.LIVE_CALLS))) for s in ast.walk(expr)))