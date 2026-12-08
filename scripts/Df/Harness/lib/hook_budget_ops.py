# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Extract acyclic code_size_ops and hook_budget_ops with Tier-0 AST manifest": https://github.com/dmitry-ai/harness/issues/612
from __future__ import annotations
from collections.abc import Collection, Sequence
from pathlib import Path
from typing import Any
import ast
HOOK_IMPORTTIME_BUDGETS: dict[str, dict[str, Any]] = {
	'check_markdown_slop.py': {'forbidden_prefixes': ('agent_tools', 'Df.Harness.Analysis', 'Df.Harness.Completion', 'Df.Harness.Gate', 'Df.Harness.Git', 'Df.Harness.Path', 'Df.Harness.Runtime', 'Df.Harness.Tdd'), 'max_modules': 150},
	'check_pre_invocation.py': {'forbidden_prefixes': ('agent_tools', 'Df'), 'max_modules': 160},
	'check_rules_and_server_gate.py': {'forbidden_prefixes': ('agent_tools.completion', 'agent_tools.failfast_gate', 'agent_tools.git_gate', 'agent_tools.issue_first_gate', 'agent_tools.path_registry', 'agent_tools.runtime', 'agent_tools.statements', 'agent_tools.tdd_gate', 'agent_tools.workflow', 'Df.Harness.Analysis', 'Df.Harness.Completion', 'Df.Harness.Git', 'Df.Harness.Path', 'Df.Harness.Tdd'), 'max_modules': 175},
	'check_stop_gate.py': {'forbidden_prefixes': ('agent_tools.completion', 'agent_tools.statements', 'agent_tools.upwork_project', 'agent_tools.workflow', 'Df.Harness.Analysis', 'Df.Harness.Arch', 'Df.Harness.Shadow', 'Df.Harness.Upwork'), 'max_modules': 245},
}
HOOK_TARGET_RULES: dict[str, dict[str, Any]] = {
	'scripts/Df/Harness/Upwork/CliRunner.py': {'allowed_top_prefixes': ('agent_tools.runtime',), 'forbidden_top_prefixes': ('agent_tools', 'Df')},
	'scripts/agent_tools/__init__.py': {'allowed_top_exact': frozenset({'__future__', 'importlib'}), 'forbid_relative': True, 'forbid_top_dynamic': True},
	'scripts/check_markdown_slop.py': {'forbidden_top_prefixes': ('agent_tools', 'Df.Harness.Analysis', 'Df.Harness.Completion', 'Df.Harness.Gate', 'Df.Harness.Git', 'Df.Harness.Path', 'Df.Harness.Runtime', 'Df.Harness.Tdd')},
	'scripts/check_pre_invocation.py': {'fast_fn_prefixes': ('_fast_',), 'fast_fns': frozenset({'_try_fast_exit', 'main'}), 'forbidden_in_payload_fn': ('agent_tools.completion', 'agent_tools.runtime', 'agent_tools.statements', 'Df.Harness.Completion', 'Df.Harness.lib.completion_commands', 'Df.Harness.lib.completion_core'), 'forbidden_top_prefixes': ('agent_tools', 'Df'), 'payload_fn': 'evaluate_pre_invocation_payload'},
	'scripts/check_rules_and_server_gate.py': {'forbidden_top_prefixes': ('agent_tools', 'Df.Harness.Analysis', 'Df.Harness.Completion', 'Df.Harness.Gate', 'Df.Harness.Git', 'Df.Harness.Hook.MarkdownSlopGate', 'Df.Harness.Hook.PreInvocationGate', 'Df.Harness.Hook.StopGate', 'Df.Harness.Path', 'Df.Harness.Runtime', 'Df.Harness.Tdd')},
	'scripts/check_stop_gate.py': {'forbidden_top_prefixes': ('agent_tools', 'Df')},
}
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
# @used-by :func:`_extract_import_targets()`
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
# @used-by :func:`_collect_child_blocks()`
# @used-by :func:`_iter_exec_nodes()`
def _is_type_checking_guard(test: ast.AST) -> bool:
	return (isinstance(test, ast.Name) and 'TYPE_CHECKING' == test.id) or (isinstance(test, ast.Attribute) and 'TYPE_CHECKING' == test.attr)
# @used-by :func:`_check_function_rules()`
# @used-by :func:`_check_top_level()`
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
def _matches_prefix(name: str, prefixes: tuple[str, ...]) -> bool:
	return any((name == pfx or name.startswith(f'{pfx}.') for pfx in prefixes))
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
# @used-by :meth:`Df.Harness.Gate.HookStartupBudgetSpecification.HookStartupBudgetSpecification.evaluate_importtime()`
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
# @used-by :meth:`Df.Harness.Arch.PrePrepareStaticGate.PrePrepareStaticGate.__filter_code_budgets()`
# @used-by :meth:`Df.Harness.Gate.HookStartupBudgetSpecification.HookStartupBudgetSpecification.evaluate_source()`
# @used-by :meth:`test_tier0_code_budget_and_ast_manifest.Tier0CodeBudgetAndAstManifestTests.test_01_stdlib_layers_code_size_ops_and_hook_budget_ops_parity()`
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
# @used-by :meth:`Df.Harness.Gate.HookStartupBudgetSpecification.HookStartupBudgetSpecification.is_target()`
def dfh_is_hook_budget_target(rel_path: str) -> bool:
	return dfh_norm_hook_rel(rel_path) in HOOK_TARGET_RULES
# @used-by :func:`dfh_evaluate_hook_source()`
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
