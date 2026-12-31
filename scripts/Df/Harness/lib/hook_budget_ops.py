# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Extract acyclic code_size_ops and hook_budget_ops with Tier-0 AST manifest": https://github.com/dmitry-ai/harness/issues/612
from __future__ import annotations
from collections.abc import Collection, Sequence
from pathlib import Path
from typing import Any
import ast
# 2026-12-26 "Fix cold-start duration spikes in T17 and T23 via lazy SSH resolution": https://github.com/dmitry-ai/harness/issues/973
import os
# 2026-12-20 "Filter comment-only diffs and harden Tier-0 architecture preflight": https://github.com/dmitry-ai/harness/issues/798
import sys
HOOK_IMPORTTIME_BUDGETS: dict[str, dict[str, Any]] = {
	'check_markdown_slop.py': {'forbidden_prefixes': ('agent_tools', 'Df.Harness.Analysis', 'Df.Harness.Completion', 'Df.Harness.Gate', 'Df.Harness.Git', 'Df.Harness.Path', 'Df.Harness.Runtime', 'Df.Harness.Tdd'), 'max_modules': 150},
	# 2026-12-28
	# "Wire Antigravity PostToolUse Git-delta hook producer":
	# https://github.com/dmitry-ai/harness/issues/1162
	'check_post_tool_delta.py': {'forbidden_prefixes': ('agent_tools', 'Df'), 'max_modules': 160},
	'check_pre_invocation.py': {'forbidden_prefixes': ('agent_tools', 'Df'), 'max_modules': 160},
	'check_rules_and_server_gate.py': {'forbidden_prefixes': ('agent_tools.completion', 'agent_tools.failfast_gate', 'agent_tools.git_gate', 'agent_tools.issue_first_gate', 'agent_tools.path_registry', 'agent_tools.runtime', 'agent_tools.statements', 'agent_tools.tdd_gate', 'agent_tools.workflow', 'Df.Harness.Analysis', 'Df.Harness.Completion', 'Df.Harness.Git', 'Df.Harness.Path', 'Df.Harness.Tdd'), 'max_modules': 175},
	'check_stop_gate.py': {'forbidden_prefixes': ('agent_tools.completion', 'agent_tools.statements', 'agent_tools.upwork_project', 'agent_tools.workflow', 'Df.Harness.Analysis', 'Df.Harness.Arch', 'Df.Harness.Shadow', 'Df.Harness.Upwork'), 'max_modules': 245},
}
HOOK_TARGET_RULES: dict[str, dict[str, Any]] = {
	'scripts/Df/Harness/Upwork/CliRunner.py': {'allowed_top_prefixes': ('agent_tools.runtime',), 'forbidden_top_prefixes': ('agent_tools', 'Df')},
	'scripts/agent_tools/__init__.py': {'allowed_top_exact': frozenset({'__future__', 'importlib'}), 'forbid_relative': True, 'forbid_top_dynamic': True},
	'scripts/check_markdown_slop.py': {'forbidden_top_prefixes': ('agent_tools', 'Df.Harness.Analysis', 'Df.Harness.Completion', 'Df.Harness.Gate', 'Df.Harness.Git', 'Df.Harness.Path', 'Df.Harness.Runtime', 'Df.Harness.Tdd')},
	# 2026-12-28
	# "Wire Antigravity PostToolUse Git-delta hook producer":
	# https://github.com/dmitry-ai/harness/issues/1162
	'scripts/check_post_tool_delta.py': {'fast_fns': frozenset({'_should_dispatch', 'main'}), 'forbidden_in_payload_fn': ('agent_tools', 'Df.Harness.Analysis', 'Df.Harness.Arch', 'Df.Harness.Completion', 'Df.Harness.Meta', 'Df.Harness.Shadow'), 'forbidden_top_prefixes': ('agent_tools', 'Df'), 'payload_fn': 'evaluate_post_tool_payload'},
	# 2026-12-23 "Clarify REVIEW-1 control-plane boundary and fix hook AST startup budgets": https://github.com/dmitry-ai/harness/issues/850
	'scripts/check_pre_invocation.py': {'fast_fn_prefixes': ('_fast_',), 'fast_fns': frozenset({'_try_fast_exit', 'main'}), 'forbidden_in_payload_fn': ('agent_tools.completion', 'agent_tools.runtime', 'agent_tools.statements', 'Df.Harness.Completion', 'Df.Harness.Policy', 'Df.Harness.lib.completion_commands', 'Df.Harness.lib.completion_core'), 'forbidden_top_prefixes': ('agent_tools', 'Df'), 'payload_fn': 'evaluate_pre_invocation_payload'},
	'scripts/check_rules_and_server_gate.py': {'forbidden_top_prefixes': ('agent_tools', 'Df.Harness.Analysis', 'Df.Harness.Completion', 'Df.Harness.Gate', 'Df.Harness.Git', 'Df.Harness.Hook.MarkdownSlopGate', 'Df.Harness.Hook.PreInvocationGate', 'Df.Harness.Hook.StopGate', 'Df.Harness.Path', 'Df.Harness.Runtime', 'Df.Harness.Tdd')},
	'scripts/check_stop_gate.py': {'forbidden_top_prefixes': ('agent_tools', 'Df')},
}
# 2026-12-20 "Filter comment-only diffs and harden Tier-0 architecture preflight": https://github.com/dmitry-ai/harness/issues/798
# 2026-12-23 "Clarify REVIEW-1 control-plane boundary and fix hook AST startup budgets": https://github.com/dmitry-ai/harness/issues/850
HOOK_TRANSITIVE_POLICIES: dict[str, dict[str, Any]] = {
	'check_markdown_slop.py': {'forbidden': HOOK_IMPORTTIME_BUDGETS['check_markdown_slop.py']['forbidden_prefixes'] + ('Df.Harness.Arch', 'Df.Harness.Meta', 'markdown_it'), 'max_static_modules': 24, 'roots': ('scripts/check_markdown_slop.py', 'scripts/Df/Harness/Hook/MarkdownSlopGate.py')},
	# 2026-12-28
	# "Wire Antigravity PostToolUse Git-delta hook producer":
	# https://github.com/dmitry-ai/harness/issues/1162
	'check_post_tool_delta.py': {'forbidden': HOOK_IMPORTTIME_BUDGETS['check_post_tool_delta.py']['forbidden_prefixes'], 'max_static_modules': 16, 'roots': ('scripts/check_post_tool_delta.py',)},
	'PostToolDeltaHook.py': {'forbidden': HOOK_TARGET_RULES['scripts/check_post_tool_delta.py']['forbidden_in_payload_fn'] + ('markdown_it',), 'max_static_modules': 24, 'roots': ('scripts/Df/Harness/Hook/PostToolDeltaHook.py',)},
	'check_pre_invocation.py': {'forbidden': HOOK_IMPORTTIME_BUDGETS['check_pre_invocation.py']['forbidden_prefixes'], 'max_static_modules': 16, 'roots': ('scripts/check_pre_invocation.py', 'scripts/pre_invocation_oc_fast.py')},
	'PreInvocationGate.py': {'forbidden': HOOK_TARGET_RULES['scripts/check_pre_invocation.py']['forbidden_in_payload_fn'] + ('Df.Harness.Analysis', 'Df.Harness.Arch', 'Df.Harness.Meta', 'Df.Harness.Shadow', 'markdown_it'), 'max_static_modules': 50, 'roots': ('scripts/Df/Harness/Hook/PreInvocationGate.py',)},
	'check_rules_and_server_gate.py': {'forbidden': HOOK_IMPORTTIME_BUDGETS['check_rules_and_server_gate.py']['forbidden_prefixes'] + ('Df.Harness.Arch', 'Df.Harness.Meta', 'markdown_it'), 'max_static_modules': 24, 'roots': ('scripts/check_rules_and_server_gate.py', 'scripts/Df/Harness/Hook/RulesServerGate.py', 'scripts/Df/Harness/Gate/PreToolRegistry.py')},
	'check_stop_gate.py': {'forbidden': HOOK_IMPORTTIME_BUDGETS['check_stop_gate.py']['forbidden_prefixes'] + ('Df.Harness.Meta', 'markdown_it'), 'max_static_modules': 90, 'roots': ('scripts/check_stop_gate.py', 'scripts/Df/Harness/Hook/StopGate.py')},
}
# 2026-12-26 "Fix cold-start duration spikes in T17 and T23 via lazy SSH resolution": https://github.com/dmitry-ai/harness/issues/973
_SKIP_TOP_MODS: frozenset[str] = frozenset(sys.stdlib_module_names) | {''}
_TOP_IMPORTS_CACHE: dict[tuple[str, int, int], tuple[str, ...]] = {}
# 2026-12-20 "Filter comment-only diffs and harden Tier-0 architecture preflight": https://github.com/dmitry-ai/harness/issues/798
# 2026-12-26 "Fix cold-start duration spikes in T17 and T23 via lazy SSH resolution": https://github.com/dmitry-ai/harness/issues/973
# @used-by :func:`_walk_hook_closure()`
def _cached_top_imports(fp: Path, rel_path: str, scripts_dir: Path, mod_cache: dict[str, str | None] | None=None) -> tuple[str, ...]:
	try:
		st = fp.stat()
		key = (str(fp), int(st.st_mtime_ns), int(st.st_size))
		cached = _TOP_IMPORTS_CACHE.get(key)
		if None is not cached:
			r = cached
		else:
			tree = _parse_top_ast(fp.read_text(encoding='utf-8', errors='replace'))
			r = _collect_top_module_imports(tree, rel_path, scripts_dir, mod_cache) if None is not tree else ()
			_TOP_IMPORTS_CACHE[key] = r
	except OSError:
		r = ()
	return r
# @used-by :func:`dfh_evaluate_hook_source()`
def _check_function_rules(rel: str, tree: ast.Module, rule: dict[str, Any]) -> list[str]:
	violations: list[str] = []
	fast_fns = rule.get('fast_fns') or ()
	fast_pfxs = rule.get('fast_fn_prefixes') or ()
	payload_fn = rule.get('payload_fn')
	for node in tree.body:
		if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
			continue
		if node.name in fast_fns or node.name.startswith(fast_pfxs):
			violations.extend(_check_nodes(rel, f'function {node.name}', _iter_exec_nodes(node.body, recurse_if=True), rule.get('forbidden_top_prefixes') or ()))
		elif payload_fn == node.name:
			violations.extend(_check_nodes(rel, f'unconditional {node.name}', _iter_exec_nodes(node.body, recurse_if=False), rule.get('forbidden_top_prefixes') or ()))
			violations.extend(_check_nodes(rel, f'function {node.name}', _iter_exec_nodes(node.body, recurse_if=True), rule.get('forbidden_in_payload_fn') or ()))
	return violations
# @used-by :func:`_check_function_rules()`
def _check_nodes(rel: str, scope: str, nodes: Sequence[ast.AST], forbidden: tuple[str, ...]) -> list[str]:
	r: list[str] = []
	for node in nodes:
		for mod, _, lineno in _extract_import_targets(node):
			if _matches_prefix(mod, forbidden):
				r.append(f'HookStartupBudgetSpecification: forbidden eager import "{mod}" in {rel}:{lineno} ({scope})')
	return r
# @used-by :func:`dfh_evaluate_hook_source()`
def _check_top_level(rel: str, tree: ast.Module, rule: dict[str, Any]) -> list[str]:
	r: list[str] = []
	for node in _iter_exec_nodes(tree.body, recurse_if=True):
		is_dyn = isinstance(node, ast.Call)
		for mod, is_rel, lineno in _extract_import_targets(node):
			err = _top_level_violation(rel, mod, is_rel, is_dyn, lineno, rule)
			if None is not err:
				r.append(err)
	return r
# @used-by :func:`_iter_exec_nodes()`
def _collect_child_blocks(stmt: ast.stmt, *, recurse_if: bool) -> list[Sequence[ast.stmt]]:
	r: list[Sequence[ast.stmt]] = []
	if isinstance(stmt, ast.If):
		if recurse_if and (not _is_type_checking_guard(stmt.test)):
			r.extend((stmt.body, stmt.orelse))
	elif isinstance(stmt, (ast.With, ast.AsyncWith, ast.For, ast.AsyncFor, ast.While)):
		r.extend((stmt.body, getattr(stmt, 'orelse', ())))
	elif isinstance(stmt, ast.Try) or (hasattr(ast, 'TryStar') and isinstance(stmt, ast.TryStar)):
		r.extend((stmt.body, stmt.orelse, stmt.finalbody, *(h.body for h in stmt.handlers)))
	elif recurse_if and hasattr(ast, 'Match') and isinstance(stmt, ast.Match):
		r.extend((c.body for c in stmt.cases))
	return r
# 2026-12-20 "Filter comment-only diffs and harden Tier-0 architecture preflight": https://github.com/dmitry-ai/harness/issues/798
# 2026-12-26 "Fix cold-start duration spikes in T17 and T23 via lazy SSH resolution": https://github.com/dmitry-ai/harness/issues/973
# @used-by :func:`_cached_top_imports()`
def _collect_top_module_imports(tree: ast.Module, rel_path: str, scripts_dir: Path, mod_cache: dict[str, str | None] | None=None) -> tuple[str, ...]:
	mods = [m for node in _iter_exec_nodes(tree.body, recurse_if=True) for m in _node_top_imports(node, rel_path, scripts_dir, mod_cache) if m]
	return tuple(dict.fromkeys(mods))
# @used-by :func:`_extract_import_targets()`
# @used-by :func:`_node_top_imports()`
def _dynamic_import_target(node: ast.Call) -> str | None:
	fn = node.func
	is_imp = (isinstance(fn, ast.Name) and fn.id in ('__import__', 'import_module')) or (isinstance(fn, ast.Attribute) and 'import_module' == fn.attr)
	if is_imp and node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
		r: str | None = node.args[0].value.strip()
	else:
		r = None
	return r
# @used-by :func:`_check_nodes()`
# @used-by :func:`_check_top_level()`
def _extract_import_targets(node: ast.AST) -> list[tuple[str, bool, int]]:
	r: list[tuple[str, bool, int]] = []
	ln = int(getattr(node, 'lineno', 0) or 0)
	if isinstance(node, ast.Import):
		r = [(alias.name, False, ln) for alias in node.names]
	elif isinstance(node, ast.ImportFrom):
		is_rel = 0 < (node.level or 0)
		base = node.module or ''
		if base:
			r.append((base, is_rel, ln))
		for alias in node.names:
			r.append((f'{base}.{alias.name}' if base else alias.name, is_rel, ln))
	elif isinstance(node, ast.Call):
		dyn = _dynamic_import_target(node)
		if None is not dyn:
			r = [(dyn, dyn.startswith('.'), ln)]
	return r
# 2026-12-20 "Filter comment-only diffs and harden Tier-0 architecture preflight": https://github.com/dmitry-ai/harness/issues/798
# 2026-12-26 "Fix cold-start duration spikes in T17 and T23 via lazy SSH resolution": https://github.com/dmitry-ai/harness/issues/973
# @used-by :func:`_node_top_imports()`
def _from_import_modules(node: ast.ImportFrom, rel_path: str, scripts_dir: Path, mod_cache: dict[str, str | None] | None=None) -> list[str]:
	lvl = int(node.level or 0)
	base = _resolve_rel_mod(rel_path, node.module or '', lvl) if 0 < lvl else (node.module or '')
	out = [base] if base else []
	for alias in node.names:
		cand = f'{base}.{alias.name}' if base else alias.name
		if None is not _mod_to_rel(cand, scripts_dir, scripts_dir.parent, mod_cache):
			out.append(cand)
	return out
# @used-by :func:`_collect_child_blocks()`
# @used-by :func:`_iter_exec_nodes()`
def _is_type_checking_guard(test: ast.AST) -> bool:
	return (isinstance(test, ast.Name) and 'TYPE_CHECKING' == test.id) or (isinstance(test, ast.Attribute) and 'TYPE_CHECKING' == test.attr)
# @used-by :func:`_check_function_rules()`
# @used-by :func:`_check_top_level()`
# @used-by :func:`_collect_top_module_imports()`
def _iter_exec_nodes(stmts: Sequence[ast.stmt], *, recurse_if: bool) -> list[ast.AST]:
	compound = (ast.If, ast.With, ast.AsyncWith, ast.For, ast.AsyncFor, ast.While, ast.Try) + tuple((getattr(ast, n) for n in ('Match', 'TryStar') if hasattr(ast, n)))
	r: list[ast.AST] = []
	for stmt in stmts:
		if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) or (isinstance(stmt, ast.If) and _is_type_checking_guard(stmt.test)):
			continue
		if isinstance(stmt, (ast.Import, ast.ImportFrom)):
			r.append(stmt)
		elif isinstance(stmt, compound):
			r.extend(_stmt_header_calls(stmt))
			for blk in _collect_child_blocks(stmt, recurse_if=recurse_if):
				r.extend(_iter_exec_nodes(blk, recurse_if=recurse_if))
		else:
			r.extend((sub for sub in ast.walk(stmt) if isinstance(sub, ast.Call)))
	return r
# @used-by :func:`_check_nodes()`
# @used-by :func:`_top_level_violation()`
# @used-by :func:`dfh_evaluate_hook_importtime()`
# @used-by :func:`dfh_evaluate_hot_hook_transitive_budgets()`
def _matches_prefix(name: str, prefixes: tuple[str, ...]) -> bool:
	return any((name == pfx or name.startswith(f'{pfx}.') for pfx in prefixes))
# 2026-12-20 "Filter comment-only diffs and harden Tier-0 architecture preflight": https://github.com/dmitry-ai/harness/issues/798
# 2026-12-26 "Fix cold-start duration spikes in T17 and T23 via lazy SSH resolution": https://github.com/dmitry-ai/harness/issues/973
# @used-by :func:`_from_import_modules()`
# @used-by :func:`_walk_hook_closure()`
# @used-by tests/1–20/17.py::T17::t16
def _mod_to_rel(mod: str, scripts_dir: Path, repo_p: Path, mod_cache: dict[str, str | None] | None=None) -> str | None:
	cache = {} if None is mod_cache else mod_cache
	if mod in cache:
		r: str | None = cache[mod]
	else:
		top, rel_p = (mod.split('.', 1)[0], mod.replace('.', '/'))
		s_base = str(scripts_dir)
		pfx = scripts_dir.name if scripts_dir.parent == repo_p else scripts_dir.relative_to(repo_p).as_posix()
		cands = () if top in _SKIP_TOP_MODS else ((f'{s_base}/{rel_p}.py', f'{pfx}/{rel_p}.py'), (f'{s_base}/{rel_p}/__init__.py', f'{pfx}/{rel_p}/__init__.py'))
		r = next((rel for fp, rel in cands if os.path.isfile(fp)), None)
		cache[mod] = r
	return r
# 2026-12-20 "Filter comment-only diffs and harden Tier-0 architecture preflight": https://github.com/dmitry-ai/harness/issues/798
# 2026-12-26 "Fix cold-start duration spikes in T17 and T23 via lazy SSH resolution": https://github.com/dmitry-ai/harness/issues/973
# @used-by :func:`_collect_top_module_imports()`
def _node_top_imports(node: ast.AST, rel_path: str, scripts_dir: Path, mod_cache: dict[str, str | None] | None=None) -> list[str]:
	if isinstance(node, ast.Import):
		r = [a.name for a in node.names if a.name]
	elif isinstance(node, ast.ImportFrom):
		r = _from_import_modules(node, rel_path, scripts_dir, mod_cache)
	elif isinstance(node, ast.Call):
		dyn = _dynamic_import_target(node)
		r = [_resolve_rel_mod(rel_path, dyn) if dyn.startswith('.') else dyn] if None is not dyn else []
	else:
		r = []
	return r
# 2026-12-20 "Filter comment-only diffs and harden Tier-0 architecture preflight": https://github.com/dmitry-ai/harness/issues/798
# @used-by :func:`_cached_top_imports()`
def _parse_top_ast(text: str) -> ast.Module | None:
	r: ast.Module | None = None
	for src in ((_strip_def_class_bodies(text), text) if '"""' not in text and "'''" not in text else (text,)):
		try:
			r = ast.parse(src)
			break
		except SyntaxError:
			pass
	return r
# 2026-12-20 "Filter comment-only diffs and harden Tier-0 architecture preflight": https://github.com/dmitry-ai/harness/issues/798
# @used-by :func:`_from_import_modules()`
# @used-by :func:`_node_top_imports()`
def _resolve_rel_mod(rel_path: str, raw: str, level: int=0) -> str:
	norm = dfh_norm_hook_rel(rel_path).removeprefix('scripts/')
	pkg = norm.removesuffix('/__init__.py').split('/') if norm.endswith('/__init__.py') else norm.removesuffix('.py').split('/')[:-1]
	dots = level if 0 < level else (len(raw) - len(raw.lstrip('.')))
	tail = raw if 0 < level else raw[dots:]
	up = max(0, dots - 1)
	pfx = pkg[:len(pkg) - up] if up <= len(pkg) else []
	return '.'.join((*pfx, tail)) if tail else '.'.join(pfx)
# @used-by :func:`_iter_exec_nodes()`
def _stmt_header_calls(stmt: ast.stmt) -> list[ast.AST]:
	exprs: list[ast.AST] = []
	if isinstance(stmt, (ast.If, ast.While)):
		exprs.append(stmt.test)
	elif isinstance(stmt, (ast.For, ast.AsyncFor)):
		exprs.append(stmt.iter)
	elif isinstance(stmt, (ast.With, ast.AsyncWith)):
		exprs.extend((item.context_expr for item in stmt.items))
	elif hasattr(ast, 'Match') and isinstance(stmt, ast.Match):
		exprs.append(stmt.subject)
	return [sub for expr in exprs for sub in ast.walk(expr) if isinstance(sub, ast.Call)]
# 2026-12-20 "Filter comment-only diffs and harden Tier-0 architecture preflight": https://github.com/dmitry-ai/harness/issues/798
# @used-by :func:`_parse_top_ast()`
def _strip_def_class_bodies(text: str) -> str:
	out: list[str] = []
	skip = False
	for ln in text.splitlines():
		if (not ln) or ln[0] in '# \t':
			if (not skip) and ln and ln[0] in ' \t':
				out.append(ln)
			continue
		if ln.startswith(('def ', 'async def ', 'class ', '@')):
			skip = True
			continue
		skip = False
		out.append(ln)
	return '\n'.join(out)
# @used-by :func:`_check_top_level()`
def _top_level_violation(rel: str, mod: str, is_rel: bool, is_dyn: bool, lineno: int, rule: dict[str, Any]) -> str | None:
	allowed_exact = rule.get('allowed_top_exact')
	allowed_pfxs = rule.get('allowed_top_prefixes') or ()
	forbidden_pfxs = rule.get('forbidden_top_prefixes') or ()
	if rule.get('forbid_top_dynamic') and is_dyn:
		r: str | None = f'HookStartupBudgetSpecification: forbidden top-level dynamic import "{mod}" in {rel}:{lineno}'
	elif rule.get('forbid_relative') and is_rel:
		r = f'HookStartupBudgetSpecification: forbidden top-level relative import "{mod}" in {rel}:{lineno}'
	elif None is not allowed_exact and mod.split('.', 1)[0] not in allowed_exact:
		r = f'HookStartupBudgetSpecification: top-level import "{mod}" in {rel}:{lineno} violates lazy package allowlist'
	elif _matches_prefix(mod, forbidden_pfxs) and (not _matches_prefix(mod, allowed_pfxs)):
		r = f'HookStartupBudgetSpecification: forbidden top-level eager import "{mod}" in {rel}:{lineno}'
	else:
		r = None
	return r
# 2026-12-20 "Filter comment-only diffs and harden Tier-0 architecture preflight": https://github.com/dmitry-ai/harness/issues/798
# 2026-12-26 "Fix cold-start duration spikes in T17 and T23 via lazy SSH resolution": https://github.com/dmitry-ai/harness/issues/973
# @used-by :func:`dfh_evaluate_hot_hook_transitive_budgets()`
# @used-by tests/1–20/17.py::T17::t12
# @used-by tests/1–20/17.py::T17::t16
# @used-by tests/1–20/17.py::T17::t9
# @used-by tests/61–80/67.py::T67::t9
def _walk_hook_closure(repo_p: Path, scripts_dir: Path, entry_rels: tuple[str, ...], mod_cache: dict[str, str | None] | None=None) -> tuple[set[str], set[str]]:
	cache = {} if None is mod_cache else mod_cache
	seen_rels: set[str] = set()
	seen_mods: set[str] = set()
	queue = [rel for rel in entry_rels if (repo_p / rel).is_file()]
	while queue:
		rel = queue.pop()
		if rel in seen_rels:
			continue
		seen_rels.add(rel)
		for mod in _cached_top_imports(repo_p / rel, rel, scripts_dir, cache):
			seen_mods.add(mod)
			nxt = _mod_to_rel(mod, scripts_dir, repo_p, cache)
			if None is not nxt and nxt not in seen_rels:
				queue.append(nxt)
	return (seen_rels, seen_mods)
# @used-by :meth:`Df.Harness.Gate.HookStartupBudgetSpecification.HookStartupBudgetSpecification.evaluate_importtime()`
# @used-by tests/101–120/111.py::T111::t7
def dfh_evaluate_hook_importtime(hook_name: str, imported_modules: Collection[str]) -> list[str]:
	budget = HOOK_IMPORTTIME_BUDGETS.get(Path(hook_name).name)
	r: list[str] = []
	if None is not budget:
		uniq = list(dict.fromkeys((str(m).strip() for m in imported_modules if str(m).strip())))
		max_mods = int(budget['max_modules'])
		if max_mods < len(uniq):
			r.append(f'HookStartupBudgetSpecification: {hook_name} imported {len(uniq)} modules (budget <= {max_mods})')
		forbidden = budget['forbidden_prefixes']
		bad = sorted({m for m in uniq if _matches_prefix(m, forbidden)})
		if bad:
			joined = ', '.join(bad[:8])
			r.append(f'HookStartupBudgetSpecification: {hook_name} imported forbidden module(s): {joined}')
	return r
# @used-by :meth:`Df.Harness.Arch.PreflightSourceGuards.PreflightSourceGuards.__check_python()`
# @used-by :meth:`Df.Harness.Gate.HookStartupBudgetSpecification.HookStartupBudgetSpecification.evaluate_source()`
def dfh_evaluate_hook_source(rel_path: str, source: str) -> list[str]:
	rel = dfh_norm_hook_rel(rel_path)
	rule = HOOK_TARGET_RULES.get(rel)
	if None is rule:
		r: list[str] = []
	else:
		try:
			tree = ast.parse(source or '')
		except SyntaxError as exc:
			r = [f'HookStartupBudgetSpecification: syntax error in {rel}: {exc.msg}']
		else:
			r = _check_top_level(rel, tree, rule) + _check_function_rules(rel, tree, rule)
	return r
# 2026-12-20 "Filter comment-only diffs and harden Tier-0 architecture preflight": https://github.com/dmitry-ai/harness/issues/798
# @used-by :meth:`Df.Harness.Arch.PrePrepareStaticGate.PrePrepareStaticGate.__filter_code_budgets()`
# @used-by tests/101–120/111.py
# @used-by tests/101–120/111.py::T111::t7
# @used-by tests/101–120/113.py::T113::t6
# @used-by tests/101–120/119.py
# @used-by tests/101–120/119.py::T119::t7
# @used-by tests/1–20/17.py
# @used-by tests/1–20/17.py::T17::t12
# @used-by tests/201–220/210.py
# @used-by tests/201–220/210.py::T210::t6
# @used-by tests/21–40/25.py::T25::t6
# @used-by tests/221–240/222.py::T222::t5
# @used-by tests/221–240/231.py::T231::t5
# @used-by tests/41–60/41.py
# @used-by tests/41–60/41.py::T41::t7
# @used-by tests/41–60/42.py
# @used-by tests/41–60/42.py::T42::t8
# @used-by tests/41–60/43.py
# @used-by tests/41–60/43.py::T43::t7
# @used-by tests/41–60/44.py
# @used-by tests/41–60/44.py::T44::t8
# @used-by tests/41–60/45.py
# @used-by tests/41–60/45.py::T45::t9
# @used-by tests/41–60/47.py::T47::t7
# @used-by tests/41–60/50.py
# @used-by tests/41–60/50.py::T50::t6
# @used-by tests/41–60/53.py
# @used-by tests/41–60/53.py::T53::t6
# @used-by tests/41–60/55.py::T55::t7
# @used-by tests/41–60/56.py
# @used-by tests/41–60/56.py::T56::t9
# @used-by tests/61–80/63.py
# @used-by tests/61–80/63.py::T63::t7
# @used-by tests/61–80/63.py::T63::t9
# @used-by tests/61–80/66.py
# @used-by tests/61–80/66.py::T66::t9
# @used-by tests/61–80/67.py
# @used-by tests/61–80/67.py::T67::t9
# @used-by tests/61–80/77.py::T77::t1
# @used-by tests/81–100/81.py
# @used-by tests/81–100/81.py::T81::t4
# @used-by tests/81–100/81.py::T81::t6
# @used-by tests/81–100/89.py
# @used-by tests/81–100/89.py::T89::t7
def dfh_evaluate_hot_hook_transitive_budgets(repo_root: Path, target_rels: Sequence[str]) -> list[str]:
	repo_p = Path(repo_root).resolve()
	scripts_dir = repo_p / 'scripts'
	targets = {dfh_norm_hook_rel(rel) for rel in target_rels if str(rel).endswith('.py')}
	errs: list[str] = []
	if targets and scripts_dir.is_dir():
		# 2026-12-26 "Fix cold-start duration spikes in T17 and T23 via lazy SSH resolution": https://github.com/dmitry-ai/harness/issues/973
		mod_cache: dict[str, str | None] = {}
		for hook_name, pol in HOOK_TRANSITIVE_POLICIES.items():
			closure_files, seen_mods = _walk_hook_closure(repo_p, scripts_dir, pol['roots'], mod_cache)
			if not (targets & closure_files):
				continue
			bad = sorted({m for m in seen_mods if _matches_prefix(m, pol['forbidden'])})
			if bad:
				errs.append(f"HookStartupBudgetSpecification: {hook_name} transitively imports forbidden module(s): {', '.join(bad[:8])}")
			# 2026-12-23 "Clarify REVIEW-1 control-plane boundary and fix hook AST startup budgets": https://github.com/dmitry-ai/harness/issues/850
			max_mods = int(pol['max_static_modules'])
			if max_mods < len(seen_mods):
				errs.append(f'HookStartupBudgetSpecification: {hook_name} static local AST closure reached {len(seen_mods)} modules (budget <= {max_mods})')
	return errs
# @used-by :meth:`Df.Harness.Gate.HookStartupBudgetSpecification.HookStartupBudgetSpecification.is_target()`
def dfh_is_hook_budget_target(rel_path: str) -> bool:
	return dfh_norm_hook_rel(rel_path) in HOOK_TARGET_RULES
# @used-by :func:`_resolve_rel_mod()`
# @used-by :func:`dfh_evaluate_hook_source()`
# @used-by :func:`dfh_evaluate_hot_hook_transitive_budgets()`
# @used-by :func:`dfh_is_hook_budget_target()`
# @used-by :meth:`Df.Harness.Gate.HookStartupBudgetSpecification.HookStartupBudgetSpecification.verify_staged()`
def dfh_norm_hook_rel(rel_path: str) -> str:
	r = str(rel_path or '').strip().replace('\\', '/')
	while r.startswith('./') or r.startswith('/'):
		r = r[2:] if r.startswith('./') else r[1:]
	return r
# @used-by :meth:`Df.Harness.Gate.HookStartupBudgetSpecification.HookStartupBudgetSpecification.parse_importtime()`
def dfh_parse_importtime(stderr_text: str) -> tuple[str, ...]:
	mods: list[str] = []
	for line in (stderr_text or '').splitlines():
		if line.startswith('import time:') and '|' in line:
			parts = line.split('|')
			if 3 <= len(parts):
				mod = parts[2].strip()
				if mod and 'imported package' != mod and mod not in mods:
					mods.append(mod)
	return tuple(mods)
