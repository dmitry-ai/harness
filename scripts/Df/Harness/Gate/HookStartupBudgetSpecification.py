# 2026-12-06 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Collection, Sequence
from pathlib import Path
from typing import Any
from Df.Harness.Tdd.Enforcement import Enforcement
import ast
# 2026-12-06 "Add hook startup and manifest specifications to StagedGates and CanaryProbe": https://github.com/dmitry-ai/harness/issues/559
class HookStartupBudgetSpecification:
	HOOK_IMPORTTIME_BUDGETS: dict[str, dict[str, Any]] = {
		'check_markdown_slop.py': {'forbidden_prefixes': ('agent_tools', 'Df.Harness.Analysis', 'Df.Harness.Completion', 'Df.Harness.Gate', 'Df.Harness.Git', 'Df.Harness.Path', 'Df.Harness.Runtime', 'Df.Harness.Tdd'), 'max_modules': 150},
		'check_pre_invocation.py': {'forbidden_prefixes': ('agent_tools', 'Df'), 'max_modules': 160},
		'check_rules_and_server_gate.py': {'forbidden_prefixes': ('agent_tools.completion', 'agent_tools.failfast_gate', 'agent_tools.git_gate', 'agent_tools.issue_first_gate', 'agent_tools.path_registry', 'agent_tools.runtime', 'agent_tools.statements', 'agent_tools.tdd_gate', 'agent_tools.workflow', 'Df.Harness.Analysis', 'Df.Harness.Completion', 'Df.Harness.Git', 'Df.Harness.Path', 'Df.Harness.Tdd'), 'max_modules': 175},
		'check_stop_gate.py': {'forbidden_prefixes': ('agent_tools.completion', 'agent_tools.statements', 'agent_tools.upwork_project', 'agent_tools.workflow', 'Df.Harness.Analysis', 'Df.Harness.Arch', 'Df.Harness.Shadow', 'Df.Harness.Upwork'), 'max_modules': 245},
	}
	TARGET_RULES: dict[str, dict[str, Any]] = {
		'scripts/Df/Harness/Upwork/CliRunner.py': {'allowed_top_prefixes': ('agent_tools.runtime',), 'forbidden_top_prefixes': ('agent_tools', 'Df')},
		'scripts/agent_tools/__init__.py': {'allowed_top_exact': frozenset({'__future__', 'importlib'}), 'forbid_relative': True, 'forbid_top_dynamic': True},
		'scripts/check_markdown_slop.py': {'forbidden_top_prefixes': ('agent_tools', 'Df.Harness.Analysis', 'Df.Harness.Completion', 'Df.Harness.Gate', 'Df.Harness.Git', 'Df.Harness.Path', 'Df.Harness.Runtime', 'Df.Harness.Tdd')},
		'scripts/check_pre_invocation.py': {'fast_fn_prefixes': ('_fast_',), 'fast_fns': frozenset({'_try_fast_exit', 'main'}), 'forbidden_in_payload_fn': ('agent_tools.completion', 'agent_tools.runtime', 'agent_tools.statements', 'Df.Harness.Completion', 'Df.Harness.lib.completion_commands', 'Df.Harness.lib.completion_core'), 'forbidden_top_prefixes': ('agent_tools', 'Df'), 'payload_fn': 'evaluate_pre_invocation_payload'},
		'scripts/check_rules_and_server_gate.py': {'forbidden_top_prefixes': ('agent_tools', 'Df.Harness.Analysis', 'Df.Harness.Completion', 'Df.Harness.Gate', 'Df.Harness.Git', 'Df.Harness.Hook.MarkdownSlopGate', 'Df.Harness.Hook.PreInvocationGate', 'Df.Harness.Hook.StopGate', 'Df.Harness.Path', 'Df.Harness.Runtime', 'Df.Harness.Tdd')},
		'scripts/check_stop_gate.py': {'forbidden_top_prefixes': ('agent_tools', 'Df')},
	}
	# @used-by :meth:`HookStartupBudgetSpecification.evaluate_source()`
	@classmethod
	def __check_function_rules(cls, rel: str, tree: ast.Module, rule: dict[str, Any]) -> list[str]:
		violations: list[str] = []
		fast_fns = rule.get('fast_fns') or ()
		fast_pfxs = rule.get('fast_fn_prefixes') or ()
		payload_fn = rule.get('payload_fn')
		for node in tree.body:
			if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
				continue
			if node.name in fast_fns or node.name.startswith(fast_pfxs):
				violations.extend(cls.__check_nodes(rel, f'function {node.name}', cls.__iter_exec_nodes(node.body, recurse_if=True), rule.get('forbidden_top_prefixes') or ()))
			elif payload_fn == node.name:
				violations.extend(cls.__check_nodes(rel, f'unconditional {node.name}', cls.__iter_exec_nodes(node.body, recurse_if=False), rule.get('forbidden_top_prefixes') or ()))
				violations.extend(cls.__check_nodes(rel, f'function {node.name}', cls.__iter_exec_nodes(node.body, recurse_if=True), rule.get('forbidden_in_payload_fn') or ()))
		return violations
	# @used-by :meth:`HookStartupBudgetSpecification.__check_function_rules()`
	@classmethod
	def __check_nodes(cls, rel: str, scope: str, nodes: Sequence[ast.AST], forbidden: tuple[str, ...]) -> list[str]:
		r: list[str] = []
		for node in nodes:
			for mod, _, lineno in cls.__extract_import_targets(node):
				if cls.__matches_prefix(mod, forbidden):
					r.append(f'HookStartupBudgetSpecification: forbidden eager import "{mod}" in {rel}:{lineno} ({scope})')
		return r
	# @used-by :meth:`HookStartupBudgetSpecification.evaluate_source()`
	@classmethod
	def __check_top_level(cls, rel: str, tree: ast.Module, rule: dict[str, Any]) -> list[str]:
		r: list[str] = []
		for node in cls.__iter_exec_nodes(tree.body, recurse_if=True):
			is_dyn = isinstance(node, ast.Call)
			for mod, is_rel, lineno in cls.__extract_import_targets(node):
				err = cls.__top_level_violation(rel, mod, is_rel, is_dyn, lineno, rule)
				if None is not err:
					r.append(err)
		return r
	# @used-by :meth:`HookStartupBudgetSpecification.__iter_exec_nodes()`
	@classmethod
	def __collect_child_blocks(cls, stmt: ast.stmt, *, recurse_if: bool) -> list[Sequence[ast.stmt]]:
		r: list[Sequence[ast.stmt]] = []
		if isinstance(stmt, ast.If):
			if recurse_if and (not cls.__is_type_checking_guard(stmt.test)):
				r.extend((stmt.body, stmt.orelse))
		elif isinstance(stmt, (ast.With, ast.AsyncWith, ast.For, ast.AsyncFor, ast.While)):
			r.extend((stmt.body, getattr(stmt, 'orelse', ())))
		elif isinstance(stmt, ast.Try) or (hasattr(ast, 'TryStar') and isinstance(stmt, ast.TryStar)):
			r.extend((stmt.body, stmt.orelse, stmt.finalbody, *(h.body for h in stmt.handlers)))
		elif recurse_if and hasattr(ast, 'Match') and isinstance(stmt, ast.Match):
			r.extend((c.body for c in stmt.cases))
		return r
	# @used-by :meth:`HookStartupBudgetSpecification.__extract_import_targets()`
	@staticmethod
	def __dynamic_import_target(node: ast.Call) -> str | None:
		fn = node.func
		is_imp = (isinstance(fn, ast.Name) and fn.id in ('__import__', 'import_module')) or (isinstance(fn, ast.Attribute) and 'import_module' == fn.attr)
		if is_imp and node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
			r: str | None = node.args[0].value.strip()
		else:
			r = None
		return r
	# @used-by :meth:`HookStartupBudgetSpecification.__check_nodes()`
	# @used-by :meth:`HookStartupBudgetSpecification.__check_top_level()`
	@classmethod
	def __extract_import_targets(cls, node: ast.AST) -> list[tuple[str, bool, int]]:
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
			dyn = cls.__dynamic_import_target(node)
			if None is not dyn:
				r = [(dyn, dyn.startswith('.'), ln)]
		return r
	# @used-by :meth:`HookStartupBudgetSpecification.__collect_child_blocks()`
	# @used-by :meth:`HookStartupBudgetSpecification.__iter_exec_nodes()`
	@staticmethod
	def __is_type_checking_guard(test: ast.AST) -> bool:
		return (isinstance(test, ast.Name) and 'TYPE_CHECKING' == test.id) or (isinstance(test, ast.Attribute) and 'TYPE_CHECKING' == test.attr)
	# @used-by :meth:`HookStartupBudgetSpecification.__check_function_rules()`
	# @used-by :meth:`HookStartupBudgetSpecification.__check_top_level()`
	@classmethod
	def __iter_exec_nodes(cls, stmts: Sequence[ast.stmt], *, recurse_if: bool) -> list[ast.AST]:
		compound = (ast.If, ast.With, ast.AsyncWith, ast.For, ast.AsyncFor, ast.While, ast.Try) + tuple((getattr(ast, n) for n in ('Match', 'TryStar') if hasattr(ast, n)))
		r: list[ast.AST] = []
		for stmt in stmts:
			if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) or (isinstance(stmt, ast.If) and cls.__is_type_checking_guard(stmt.test)):
				continue
			if isinstance(stmt, (ast.Import, ast.ImportFrom)):
				r.append(stmt)
			elif isinstance(stmt, compound):
				r.extend(cls.__stmt_header_calls(stmt))
				for blk in cls.__collect_child_blocks(stmt, recurse_if=recurse_if):
					r.extend(cls.__iter_exec_nodes(blk, recurse_if=recurse_if))
			else:
				r.extend((sub for sub in ast.walk(stmt) if isinstance(sub, ast.Call)))
		return r
	# @used-by :meth:`HookStartupBudgetSpecification.__check_nodes()`
	# @used-by :meth:`HookStartupBudgetSpecification.__top_level_violation()`
	# @used-by :meth:`HookStartupBudgetSpecification.evaluate_importtime()`
	@staticmethod
	def __matches_prefix(name: str, prefixes: tuple[str, ...]) -> bool:
		return any((name == pfx or name.startswith(f'{pfx}.') for pfx in prefixes))
	# @used-by :meth:`HookStartupBudgetSpecification.evaluate_source()`
	# @used-by :meth:`HookStartupBudgetSpecification.is_target()`
	# @used-by :meth:`HookStartupBudgetSpecification.verify_staged()`
	@staticmethod
	def __norm_rel(rel_path: str) -> str:
		r = str(rel_path or '').strip().replace('\\', '/')
		while r.startswith('./') or r.startswith('/'):
			r = r[2:] if r.startswith('./') else r[1:]
		return r
	# @used-by :meth:`HookStartupBudgetSpecification.verify_staged()`
	@staticmethod
	def __read_target_text(repo: Path, rel: str, use_index: bool) -> str | None:
		if use_index:
			r = Enforcement.git_index_text(repo, rel)
		else:
			fp = repo / rel
			r = fp.read_text(encoding='utf-8', errors='replace') if fp.is_file() else None
		return r
	# @used-by :meth:`HookStartupBudgetSpecification.__iter_exec_nodes()`
	@staticmethod
	def __stmt_header_calls(stmt: ast.stmt) -> list[ast.AST]:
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
	# @used-by :meth:`HookStartupBudgetSpecification.__check_top_level()`
	@classmethod
	def __top_level_violation(cls, rel: str, mod: str, is_rel: bool, is_dyn: bool, lineno: int, rule: dict[str, Any]) -> str | None:
		allowed_exact = rule.get('allowed_top_exact')
		allowed_pfxs = rule.get('allowed_top_prefixes') or ()
		forbidden_pfxs = rule.get('forbidden_top_prefixes') or ()
		if rule.get('forbid_top_dynamic') and is_dyn:
			r: str | None = f'HookStartupBudgetSpecification: forbidden top-level dynamic import "{mod}" in {rel}:{lineno}'
		elif rule.get('forbid_relative') and is_rel:
			r = f'HookStartupBudgetSpecification: forbidden top-level relative import "{mod}" in {rel}:{lineno}'
		elif None is not allowed_exact and mod.split('.', 1)[0] not in allowed_exact:
			r = f'HookStartupBudgetSpecification: top-level import "{mod}" in {rel}:{lineno} violates lazy package allowlist'
		elif cls.__matches_prefix(mod, forbidden_pfxs) and (not cls.__matches_prefix(mod, allowed_pfxs)):
			r = f'HookStartupBudgetSpecification: forbidden top-level eager import "{mod}" in {rel}:{lineno}'
		else:
			r = None
		return r
	# @used-by :func:`Df.Harness.lib.snapshot_canary_ops._evaluate_hook_spec_report()`
	# @used-by :meth:`HookStartupBudgetSpecification.is_importtime_satisfied()`
	# @used-by :meth:`test_hook_startup_and_manifest_specs.HookStartupAndManifestSpecsTests.test_02_startup_budget_spec_importtime_parser_and_hook_budgets()`
	# @used-by :meth:`test_workspace_context_facade.WorkspaceContextFacadeTests.test_02_multi_instance_terminate_fast_path_and_startup_budget()`
	@classmethod
	def evaluate_importtime(cls, hook_name: str, imported_modules: Collection[str]) -> list[str]:
		budget = cls.HOOK_IMPORTTIME_BUDGETS.get(Path(hook_name).name)
		r: list[str] = []
		if None is not budget:
			uniq = list(dict.fromkeys((str(m).strip() for m in imported_modules if str(m).strip())))
			max_mods = int(budget['max_modules'])
			if max_mods < len(uniq):
				r.append(f'HookStartupBudgetSpecification: {hook_name} imported {len(uniq)} modules (budget <= {max_mods})')
			forbidden = budget['forbidden_prefixes']
			bad = sorted({m for m in uniq if cls.__matches_prefix(m, forbidden)})
			if bad:
				joined = ', '.join(bad[:8])
				r.append(f'HookStartupBudgetSpecification: {hook_name} imported forbidden module(s): {joined}')
		return r
	# @used-by :meth:`HookStartupBudgetSpecification.is_satisfied_by()`
	# @used-by :meth:`HookStartupBudgetSpecification.verify_staged()`
	# @used-by :meth:`test_hook_startup_and_manifest_specs.HookStartupAndManifestSpecsTests.test_01_startup_budget_spec_static_ast_guards_hooks_init_and_cli_runner()`
	@classmethod
	def evaluate_source(cls, rel_path: str, source: str) -> list[str]:
		rel = cls.__norm_rel(rel_path)
		rule = cls.TARGET_RULES.get(rel)
		if None is rule:
			r: list[str] = []
		else:
			try:
				tree = ast.parse(source or '')
			except SyntaxError as exc:
				r = [f'HookStartupBudgetSpecification: syntax error in {rel}: {exc.msg}']
			else:
				r = cls.__check_top_level(rel, tree, rule) + cls.__check_function_rules(rel, tree, rule)
		return r
	# @used-by :meth:`test_hook_startup_and_manifest_specs.HookStartupAndManifestSpecsTests.test_02_startup_budget_spec_importtime_parser_and_hook_budgets()`
	@classmethod
	def is_importtime_satisfied(cls, hook_name: str, imported_modules: Collection[str]) -> bool:
		return 0 == len(cls.evaluate_importtime(hook_name, imported_modules))
	# @used-by :meth:`test_hook_startup_and_manifest_specs.HookStartupAndManifestSpecsTests.test_01_startup_budget_spec_static_ast_guards_hooks_init_and_cli_runner()`
	@classmethod
	def is_satisfied_by(cls, rel_path: str, source: str) -> bool:
		return 0 == len(cls.evaluate_source(rel_path, source))
	# @used-by :meth:`HookStartupBudgetSpecification.verify_staged()`
	# @used-by :meth:`test_hook_startup_and_manifest_specs.HookStartupAndManifestSpecsTests.test_01_startup_budget_spec_static_ast_guards_hooks_init_and_cli_runner()`
	@classmethod
	def is_target(cls, rel_path: str) -> bool:
		return cls.__norm_rel(rel_path) in cls.TARGET_RULES
	# @used-by :meth:`test_hook_startup_and_manifest_specs.HookStartupAndManifestSpecsTests.test_02_startup_budget_spec_importtime_parser_and_hook_budgets()`
	# @used-by :meth:`test_workspace_context_facade.WorkspaceContextFacadeTests.test_02_multi_instance_terminate_fast_path_and_startup_budget()`
	@staticmethod
	def parse_importtime(stderr_text: str) -> tuple[str, ...]:
		mods: list[str] = []
		for line in (stderr_text or '').splitlines():
			if line.startswith('import time:') and '|' in line:
				parts = line.split('|')
				if 3 <= len(parts):
					mod = parts[2].strip()
					if mod and 'imported package' != mod and mod not in mods:
						mods.append(mod)
		return tuple(mods)
	# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.verify()`
	# @used-by :meth:`test_hook_startup_and_manifest_specs.HookStartupAndManifestSpecsTests.test_01_startup_budget_spec_static_ast_guards_hooks_init_and_cli_runner()`
	@classmethod
	def verify_staged(cls, repo_root: Path, staged_paths: Sequence[str], *, use_index: bool=True) -> list[str]:
		repo = Path(repo_root).resolve()
		r: list[str] = []
		for raw_rel in staged_paths or ():
			rel = cls.__norm_rel(raw_rel)
			if cls.is_target(rel):
				text = cls.__read_target_text(repo, rel, use_index)
				if None is not text:
					r.extend(cls.evaluate_source(rel, text))
		return r
