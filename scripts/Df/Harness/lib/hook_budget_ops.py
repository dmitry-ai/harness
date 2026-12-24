# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Extract acyclic code_size_ops and hook_budget_ops with Tier-0 AST manifest": https://github.com/dmitry-ai/harness/issues/612
from __future__ import annotations
from collections.abc import Collection, Sequence
from pathlib import Path
from typing import Any
import ast
# 2026-12-20 "Filter comment-only diffs and harden Tier-0 architecture preflight": https://github.com/dmitry-ai/harness/issues/798
import sys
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
	# 2026-12-23 "Clarify REVIEW-1 control-plane boundary and fix hook AST startup budgets": https://github.com/dmitry-ai/harness/issues/850
	'scripts/check_pre_invocation.py': {'fast_fn_prefixes': ('_fast_',), 'fast_fns': frozenset({'_try_fast_exit', 'main'}), 'forbidden_in_payload_fn': ('agent_tools.completion', 'agent_tools.runtime', 'agent_tools.statements', 'Df.Harness.Completion', 'Df.Harness.Policy', 'Df.Harness.lib.completion_commands', 'Df.Harness.lib.completion_core'), 'forbidden_top_prefixes': ('agent_tools', 'Df'), 'payload_fn': 'evaluate_pre_invocation_payload'},
	'scripts/check_rules_and_server_gate.py': {'forbidden_top_prefixes': ('agent_tools', 'Df.Harness.Analysis', 'Df.Harness.Completion', 'Df.Harness.Gate', 'Df.Harness.Git', 'Df.Harness.Hook.MarkdownSlopGate', 'Df.Harness.Hook.PreInvocationGate', 'Df.Harness.Hook.StopGate', 'Df.Harness.Path', 'Df.Harness.Runtime', 'Df.Harness.Tdd')},
	'scripts/check_stop_gate.py': {'forbidden_top_prefixes': ('agent_tools', 'Df')},
}
# 2026-12-20 "Filter comment-only diffs and harden Tier-0 architecture preflight": https://github.com/dmitry-ai/harness/issues/798
# 2026-12-23 "Clarify REVIEW-1 control-plane boundary and fix hook AST startup budgets": https://github.com/dmitry-ai/harness/issues/850
HOOK_TRANSITIVE_POLICIES: dict[str, dict[str, Any]] = {
	'check_markdown_slop.py': {'forbidden': HOOK_IMPORTTIME_BUDGETS['check_markdown_slop.py']['forbidden_prefixes'] + ('Df.Harness.Arch', 'Df.Harness.Meta', 'markdown_it'), 'max_static_modules': 24, 'roots': ('scripts/check_markdown_slop.py', 'scripts/Df/Harness/Hook/MarkdownSlopGate.py')},
	'check_pre_invocation.py': {'forbidden': HOOK_IMPORTTIME_BUDGETS['check_pre_invocation.py']['forbidden_prefixes'], 'max_static_modules': 16, 'roots': ('scripts/check_pre_invocation.py', 'scripts/pre_invocation_oc_fast.py')},
	'PreInvocationGate.py': {'forbidden': HOOK_TARGET_RULES['scripts/check_pre_invocation.py']['forbidden_in_payload_fn'] + ('Df.Harness.Analysis', 'Df.Harness.Arch', 'Df.Harness.Meta', 'Df.Harness.Shadow', 'markdown_it'), 'max_static_modules': 50, 'roots': ('scripts/Df/Harness/Hook/PreInvocationGate.py',)},
	'check_rules_and_server_gate.py': {'forbidden': HOOK_IMPORTTIME_BUDGETS['check_rules_and_server_gate.py']['forbidden_prefixes'] + ('Df.Harness.Arch', 'Df.Harness.Meta', 'markdown_it'), 'max_static_modules': 24, 'roots': ('scripts/check_rules_and_server_gate.py', 'scripts/Df/Harness/Hook/RulesServerGate.py', 'scripts/Df/Harness/Gate/PreToolRegistry.py')},
	'check_stop_gate.py': {'forbidden': HOOK_IMPORTTIME_BUDGETS['check_stop_gate.py']['forbidden_prefixes'] + ('Df.Harness.Meta', 'markdown_it'), 'max_static_modules': 90, 'roots': ('scripts/check_stop_gate.py', 'scripts/Df/Harness/Hook/StopGate.py')},
}
_TOP_IMPORTS_CACHE: dict[tuple[str, int, int], tuple[str, ...]] = {}
# 2026-12-20 "Filter comment-only diffs and harden Tier-0 architecture preflight": https://github.com/dmitry-ai/harness/issues/798
# @used-by :func:`_walk_hook_closure()`
def _cached_top_imports(fp: Path, rel_path: str, scripts_dir: Path) -> tuple[str, ...]:
	try:
		st = fp.stat()
		key = (str(fp), int(st.st_mtime_ns), int(st.st_size))
		cached = _TOP_IMPORTS_CACHE.get(key)
		if None is not cached:
			r = cached
		else:
			tree = _parse_top_ast(fp.read_text(encoding='utf-8', errors='replace'))
			r = _collect_top_module_imports(tree, rel_path, scripts_dir) if None is not tree else ()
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
# @used-by :func:`_cached_top_imports()`
def _collect_top_module_imports(tree: ast.Module, rel_path: str, scripts_dir: Path) -> tuple[str, ...]:
	mods = [m for node in _iter_exec_nodes(tree.body, recurse_if=True) for m in _node_top_imports(node, rel_path, scripts_dir) if m]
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
# @used-by :func:`_node_top_imports()`
def _from_import_modules(node: ast.ImportFrom, rel_path: str, scripts_dir: Path) -> list[str]:
	lvl = int(node.level or 0)
	base = _resolve_rel_mod(rel_path, node.module or '', lvl) if 0 < lvl else (node.module or '')
	out = [base] if base else []
	for alias in node.names:
		cand = f'{base}.{alias.name}' if base else alias.name
		if None is not _mod_to_rel(cand, scripts_dir, scripts_dir.parent):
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
# @used-by :func:`_from_import_modules()`
# @used-by :func:`_walk_hook_closure()`
def _mod_to_rel(mod: str, scripts_dir: Path, repo_p: Path) -> str | None:
	top, rel_p = (mod.split('.', 1)[0], mod.replace('.', '/'))
	cands = () if (not top) or top in sys.stdlib_module_names else (scripts_dir / f'{rel_p}.py', scripts_dir / rel_p / '__init__.py')
	hit = next((c for c in cands if c.is_file()), None)
	return hit.relative_to(repo_p).as_posix() if None is not hit else None
# 2026-12-20 "Filter comment-only diffs and harden Tier-0 architecture preflight": https://github.com/dmitry-ai/harness/issues/798
# @used-by :func:`_collect_top_module_imports()`
def _node_top_imports(node: ast.AST, rel_path: str, scripts_dir: Path) -> list[str]:
	if isinstance(node, ast.Import):
		r = [a.name for a in node.names if a.name]
	elif isinstance(node, ast.ImportFrom):
		r = _from_import_modules(node, rel_path, scripts_dir)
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
# @used-by :func:`dfh_evaluate_hot_hook_transitive_budgets()`
# @used-by :meth:`test_hook_startup_budgets.HookStartupBudgetsTests.test_01_static_ast_policies_separate_dimension_from_dynamic_importtime()`
def _walk_hook_closure(repo_p: Path, scripts_dir: Path, entry_rels: tuple[str, ...]) -> tuple[set[str], set[str]]:
	seen_rels: set[str] = set()
	seen_mods: set[str] = set()
	queue = [rel for rel in entry_rels if (repo_p / rel).is_file()]
	while queue:
		rel = queue.pop()
		if rel in seen_rels:
			continue
		seen_rels.add(rel)
		for mod in _cached_top_imports(repo_p / rel, rel, scripts_dir):
			seen_mods.add(mod)
			nxt = _mod_to_rel(mod, scripts_dir, repo_p)
			if None is not nxt and nxt not in seen_rels:
				queue.append(nxt)
	return (seen_rels, seen_mods)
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
# @used-by :meth:`test_hook_startup_budgets.HookStartupBudgetsTests.test_02_pre_invocation_forbids_eager_policy_imports_and_enforces_tight_static_ceiling()`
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
# 2026-12-20 "Filter comment-only diffs and harden Tier-0 architecture preflight": https://github.com/dmitry-ai/harness/issues/798
# @used-by :meth:`Df.Harness.Arch.PrePrepareStaticGate.PrePrepareStaticGate.__filter_code_budgets()`
# @used-by :meth:`test_answer_prepare_receipt.AnswerPrepareReceiptTests.test_04_legacy_receiptless_state_fallback_and_stop_gate_budgets()`
# @used-by :meth:`test_arch_strategist_role_and_envelope.ArchStrategistRoleAndEnvelopeTests.test_04_review_prompt_pre_tool_gate_enforces_strategist_envelope_across_surfaces_and_hook_budget()`
# @used-by :meth:`test_aspect_core_registry.AspectCoreRegistryTests.test_05_aspect_core_is_stdlib_only_and_preserves_hook_startup_budgets()`
# @used-by :meth:`test_aspect_gate_engine.AspectGateEngineTests.test_05_stage_context_and_providers_preserve_hook_startup_budgets()`
# @used-by :meth:`test_aspect_observers_and_mutators.AspectObserversAndMutatorsTests.test_04_observers_and_adapters_preserve_hook_startup_budgets()`
# @used-by :meth:`test_aspect_policy_end_to_end.AspectPolicyEndToEndTests.test_01_policy_verifier_manifests_role_and_pretool_filters_are_retired()`
# @used-by :meth:`test_aspect_policy_lite_and_meta.AspectPolicyLiteAndMetaTests.test_04_hot_hook_budgets_preserved_after_stage4b_changes()`
# @used-by :meth:`test_cdp_browser_aspect_checks.CdpBrowserAspectChecksTests.test_04_browser_mcp_hard_invariants_lazy_selector_and_hot_hook_budgets()`
# @used-by :meth:`test_cdp_browser_gate_switch.CdpBrowserGateSwitchTests.test_03_cdp_and_browser_gates_preserve_hot_hook_budgets()`
# @used-by :meth:`test_composite_answer_consumer_parity.CompositeAnswerConsumerParityTests.test_04_hot_hook_transitive_budgets_clean_for_stage3b2()`
# @used-by :meth:`test_composite_answer_gate_engine.CompositeAnswerGateEngineTests.test_04_hot_hook_transitive_budgets_clean_for_stage3b_expand()`
# @used-by :meth:`test_daemon_policy_adapters.DaemonPolicyAdaptersTests.test_05_daemon_policy_adapters_preserve_hot_hook_startup_budgets()`
# @used-by :meth:`test_df_analysis_aspect_checks.DfAnalysisAspectChecksTests.test_01_stage_context_heading_tree_is_lazy_and_memoized()`
# @used-by :meth:`test_df_analysis_gate_engine.DfAnalysisGateEngineTests.test_01_aspect_catalog_registers_all_eight_df_analysis_specs_lazily()`
# @used-by :meth:`test_hook_startup_budgets.HookStartupBudgetsTests.test_01_static_ast_policies_separate_dimension_from_dynamic_importtime()`
# @used-by :meth:`test_hook_startup_budgets.HookStartupBudgetsTests.test_02_pre_invocation_forbids_eager_policy_imports_and_enforces_tight_static_ceiling()`
# @used-by :meth:`test_main_checkout_git_mutation_guard.MainCheckoutGitMutationGuardTests.test_04_registry_non_waivable_policy_and_hot_hook_startup_budget()`
# @used-by :meth:`test_markdown_slop_builtin_gate.MarkdownSlopBuiltinGateTests.test_04_hot_hook_transitive_budgets_clean()`
# @used-by :meth:`test_markdown_slop_gate_engine.MarkdownSlopGateEngineTests.test_04_hot_hook_budgets_remain_clean_for_stage3a1_targets()`
# @used-by :meth:`test_policy_compiler_lifecycle.PolicyCompilerLifecycleTests.test_05_hot_hook_startup_and_transitive_budgets_clean()`
# @used-by :meth:`test_policy_provenance_and_circuit_breaker.PolicyProvenanceAndCircuitBreakerTests.test_03_policy_circuit_breaker_blocks_unchanged_retries_and_opens_on_change()`
# @used-by :meth:`test_policy_timeout_and_pretool_retry.PolicyTimeoutAndPretoolRetryTests.test_03_pretool_retry_caps_at_single_attempt_and_keeps_hot_hook_budget_clean()`
# @used-by :meth:`test_pretool_incremental_projection.PreToolIncrementalProjectionTests.test_05_hot_hook_budgets_preserved_with_wave1_checkpoints()`
# @used-by :meth:`test_refusal_banner_and_ask_question_gate.RefusalBannerAndAskQuestionGateTests.test_05_hot_hook_startup_budget_preserved_for_refusal_banner_and_ask_gate()`
# @used-by :meth:`test_response_auditor_aspect_checks.ResponseAuditorAspectChecksTests.test_04_hot_hook_budgets_preserved_with_stage5a1_specs()`
# @used-by :meth:`test_response_auditor_gate_engine.ResponseAuditorGateEngineTests.test_03_response_auditor_delegation_surface_and_hot_hook_budgets_preserved()`
# @used-by :meth:`test_scope1_markdown_table_permission.Scope1MarkdownTablePermissionTests.test_04_plan_deliverable_backfill_and_hook_transitive_budgets_use_aspect_policy()`
# @used-by :meth:`test_stage4c_contract_cleanup.Stage4cContractCleanupTests.test_06_hot_hook_budgets_preserved_after_stage4c_cleanup()`
# @used-by :meth:`test_table_permission_o1_lazy_consumers.TablePermissionO1LazyConsumersTests.test_04_hot_hook_transitive_budgets_remain_clean()`
# @used-by :meth:`test_tdd_count_repo_test_files_cache.TddCountRepoTestFilesCacheTests.test_04_hot_hook_transitive_budgets_remain_clean()`
# @used-by :meth:`test_turn_state_perimeter_and_policy_repo.TurnStatePerimeterAndPolicyRepoTests.test_05_hot_hook_transitive_budgets_remain_clean()`
# @used-by :meth:`test_wave1_aspect_checks.Wave1AspectChecksTests.test_05_hot_hook_transitive_budgets_remain_clean()`
# @used-by :meth:`test_wave4_tier0_arch_gates.Wave4Tier0ArchGatesTests.test_03_hot_hook_transitive_ast_budget_catches_forbidden_imports_in_under_50ms_without_lib_false_positives()`
def dfh_evaluate_hot_hook_transitive_budgets(repo_root: Path, target_rels: Sequence[str]) -> list[str]:
	repo_p = Path(repo_root).resolve()
	scripts_dir = repo_p / 'scripts'
	targets = {dfh_norm_hook_rel(rel) for rel in target_rels if str(rel).endswith('.py')}
	errs: list[str] = []
	if targets and scripts_dir.is_dir():
		for hook_name, pol in HOOK_TRANSITIVE_POLICIES.items():
			closure_files, seen_mods = _walk_hook_closure(repo_p, scripts_dir, pol['roots'])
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
