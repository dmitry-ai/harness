# 2026-12-06 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
from Df.Harness.Tdd.Enforcement import Enforcement
import ast
import json
import re
# 2026-12-06 "Add hook startup and manifest specifications to StagedGates and CanaryProbe": https://github.com/dmitry-ai/harness/issues/559
class HookManifestOverlapSpecification:
	EMBEDDED_GATE_SCRIPTS: dict[str, tuple[str, frozenset[str]]] = {'MarkdownSlopGate': ('check_markdown_slop.py', frozenset({'edit_file', 'write_file'}))}
	GLOBAL_CUSTOMIZATION_PATH = 'scripts/Df/Harness/Upwork/GlobalCustomizationManager.py'
	HOOKS_JSON_PATH = 'platforms/antigravity/hooks.json'
	KNOWN_TOOLS = ('ask_question', 'edit_file', 'invoke_subagent', 'mcp_chrome_new_page', 'read_file', 'run_command', 'schedule', 'send_message', 'write_file')
	RULES_SERVER_GATE_PATH = 'scripts/Df/Harness/Hook/RulesServerGate.py'
	TARGET_PATHS = frozenset({GLOBAL_CUSTOMIZATION_PATH, HOOKS_JSON_PATH, RULES_SERVER_GATE_PATH})
	__HOOK_SCRIPT_RE = re.compile(r'\b(check_[a-z0-9_]+\.py)\b', re.I)
	__SENTINEL = object()
	# @used-by :meth:`HookManifestOverlapSpecification.__extract_event_entries()`
	@classmethod
	def __append_hook_commands(cls, out: list[dict[str, Any]], group: str, event: str, matcher: str, items: Sequence[Any]) -> None:
		for item in items:
			if isinstance(item, Mapping):
				cmd = str(item.get('command') or '')
				for script in dict.fromkeys(cls.__HOOK_SCRIPT_RE.findall(cmd)):
					out.append({'event': event, 'group': group, 'matcher': matcher, 'script': script})
	# @used-by :meth:`HookManifestOverlapSpecification.__extract_callable_manifest()`
	@classmethod
	def __apply_stmt_mutation(cls, stmt: ast.stmt, env: dict[str, Any], methods: dict[str, ast.FunctionDef], seen: set[str]) -> None:
		if isinstance(stmt, ast.Assign) and 1 == len(stmt.targets):
			tgt = stmt.targets[0]
			val = cls.__eval_ast_expr(stmt.value, methods, env, seen)
			if isinstance(tgt, ast.Name) and val is not cls.__SENTINEL:
				env[tgt.id] = val
			elif isinstance(tgt, ast.Subscript) and isinstance(tgt.value, ast.Name) and isinstance(env.get(tgt.value.id), dict):
				key = cls.__eval_ast_expr(tgt.slice, methods, env, seen)
				if isinstance(key, str) and val is not cls.__SENTINEL:
					env[tgt.value.id][key] = val
		elif isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Call) and isinstance(stmt.value.func, ast.Attribute) and 'update' == stmt.value.func.attr and isinstance(stmt.value.func.value, ast.Name) and isinstance(env.get(stmt.value.func.value.id), dict) and stmt.value.args:
			upd = cls.__eval_ast_expr(stmt.value.args[0], methods, env, seen)
			if isinstance(upd, dict):
				env[stmt.value.func.value.id].update(upd)
	# @used-by :meth:`HookManifestOverlapSpecification.evaluate_manifest()`
	@classmethod
	def __check_duplicate_entries(cls, entries: list[dict[str, Any]], cands: set[str], source_label: str) -> list[str]:
		r: list[str] = []
		for idx, left in enumerate(entries):
			for right in entries[idx + 1:]:
				if left['event'] == right['event'] and left['script'].lower() == right['script'].lower():
					overlap = sorted(cls.__matched_tools(left['matcher'], cands) & cls.__matched_tools(right['matcher'], cands))
					if (not overlap) and left['matcher'] == right['matcher']:
						overlap = [left['matcher']]
					if overlap:
						r.append(f"HookManifestOverlapSpecification: duplicate {left['event']} dispatch of {left['script']} across {left['group']} and {right['group']} for {','.join(overlap)} in {source_label}")
		return r
	# @used-by :meth:`HookManifestOverlapSpecification.evaluate_manifest()`
	@classmethod
	def __check_embedded_overlaps(cls, entries: list[dict[str, Any]], embedded: dict[str, frozenset[str]], cands: set[str], source_label: str) -> list[str]:
		r: list[str] = []
		rg_entries = [e for e in entries if 'PreToolUse' == e['event'] and 'check_rules_and_server_gate.py' == e['script'].lower()]
		for rg in rg_entries:
			rg_tools = cls.__matched_tools(rg['matcher'], cands)
			for emb_script, guarded_tools in embedded.items():
				active_embedded = rg_tools & set(guarded_tools)
				for other in entries:
					if 'PreToolUse' == other['event'] and other['script'].lower() == emb_script.lower():
						overlap = sorted(active_embedded & cls.__matched_tools(other['matcher'], cands))
						if overlap:
							r.append(f"HookManifestOverlapSpecification: {other['group']} ({emb_script}) overlaps RulesServerGate embedded dispatch in {rg['group']} for {','.join(overlap)} in {source_label}")
		return r
	# @used-by :meth:`HookManifestOverlapSpecification.__eval_ast_expr()`
	@classmethod
	def __eval_ast_compound(cls, node: ast.AST, methods: dict[str, ast.FunctionDef], env: dict[str, Any], seen: set[str]) -> Any:
		if isinstance(node, ast.Dict):
			r: Any = cls.__eval_ast_dict(node, methods, env, seen)
		elif isinstance(node, (ast.List, ast.Tuple)):
			items = [cls.__eval_ast_expr(el, methods, env, seen) for el in node.elts]
			r = cls.__SENTINEL if any((it is cls.__SENTINEL for it in items)) else items
		elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
			lv, rv = (cls.__eval_ast_expr(node.left, methods, env, seen), cls.__eval_ast_expr(node.right, methods, env, seen))
			r = f'{lv}{rv}' if isinstance(lv, str) and isinstance(rv, str) else cls.__SENTINEL
		elif isinstance(node, ast.Call):
			mname = cls.__same_class_call_name(node, methods)
			r = cls.__extract_callable_manifest(methods[mname], methods, seen | {mname}) if None is not mname and mname not in seen else cls.__SENTINEL
		else:
			r = cls.__SENTINEL
		return r
	# @used-by :meth:`HookManifestOverlapSpecification.__eval_ast_compound()`
	@classmethod
	def __eval_ast_dict(cls, node: ast.Dict, methods: dict[str, ast.FunctionDef], env: dict[str, Any], seen: set[str]) -> Any:
		out: dict[Any, Any] = {}
		ok = True
		for k_node, v_node in zip(node.keys, node.values):
			v = cls.__eval_ast_expr(v_node, methods, env, seen)
			if v is cls.__SENTINEL:
				ok = False
				break
			k = None if None is k_node else cls.__eval_ast_expr(k_node, methods, env, seen)
			if None is k_node and isinstance(v, dict):
				out.update(v)
			elif None is not k_node and k is not cls.__SENTINEL:
				out[k] = v
			else:
				ok = False
				break
		return out if ok else cls.__SENTINEL
	# @used-by :meth:`HookManifestOverlapSpecification.__apply_stmt_mutation()`
	# @used-by :meth:`HookManifestOverlapSpecification.__eval_ast_compound()`
	# @used-by :meth:`HookManifestOverlapSpecification.__eval_ast_dict()`
	# @used-by :meth:`HookManifestOverlapSpecification.__extract_callable_manifest()`
	@classmethod
	def __eval_ast_expr(cls, node: ast.AST, methods: dict[str, ast.FunctionDef], env: dict[str, Any], seen: set[str]) -> Any:
		if isinstance(node, ast.Constant):
			r: Any = node.value
		elif isinstance(node, ast.JoinedStr):
			r = ''.join((str(p.value) if isinstance(p, ast.Constant) else 'python' for p in node.values))
		elif isinstance(node, ast.Name):
			r = env.get(node.id, cls.__SENTINEL)
		else:
			r = cls.__eval_ast_compound(node, methods, env, seen)
		return r
	# @used-by :meth:`HookManifestOverlapSpecification.__eval_ast_compound()`
	# @used-by :meth:`HookManifestOverlapSpecification.evaluate_global_customization_source()`
	@classmethod
	def __extract_callable_manifest(cls, fn: ast.FunctionDef, methods: dict[str, ast.FunctionDef], seen: set[str]) -> Any:
		env: dict[str, Any] = {}
		r: Any = cls.__SENTINEL
		for stmt in fn.body:
			if isinstance(stmt, ast.Return) and None is not stmt.value:
				r = cls.__eval_ast_expr(stmt.value, methods, env, seen)
			else:
				cls.__apply_stmt_mutation(stmt, env, methods, seen)
		return r
	# @used-by :meth:`HookManifestOverlapSpecification.evaluate_manifest()`
	@classmethod
	def __extract_entries(cls, manifest: Mapping[str, Any]) -> tuple[list[dict[str, Any]], list[str]]:
		out: list[dict[str, Any]] = []
		errs: list[str] = []
		for group, events in manifest.items():
			if isinstance(events, Mapping):
				for event, raw_list in events.items():
					if isinstance(raw_list, list):
						cls.__extract_event_entries(out, errs, str(group), str(event), raw_list)
		return (out, errs)
	# @used-by :meth:`HookManifestOverlapSpecification.__extract_entries()`
	@classmethod
	def __extract_event_entries(cls, out: list[dict[str, Any]], errs: list[str], group: str, event: str, raw_list: list[Any]) -> None:
		for entry in raw_list:
			if isinstance(entry, Mapping) and isinstance(entry.get('hooks'), list):
				matcher = str(entry.get('matcher') or '.*')
				try:
					re.compile(f'^(?:{matcher})$')
				except re.error as exc:
					errs.append(f'HookManifestOverlapSpecification: invalid matcher regex "{matcher}" in {group}.{event}: {exc}')
				else:
					cls.__append_hook_commands(out, group, event, matcher, entry['hooks'])
			elif isinstance(entry, Mapping) and entry.get('command'):
				cls.__append_hook_commands(out, group, event, '*', (entry,))
	# @used-by :meth:`HookManifestOverlapSpecification.__scan_embedded_in_tree()`
	@staticmethod
	def __extract_guarded_tools(fn: ast.FunctionDef, default_tools: frozenset[str]) -> frozenset[str]:
		found: set[str] = set()
		for node in ast.walk(fn):
			if isinstance(node, ast.Compare):
				for comp in (node.left, *node.comparators):
					if isinstance(comp, (ast.Tuple, ast.List, ast.Set)):
						found.update((el.value for el in comp.elts if isinstance(el, ast.Constant) and isinstance(el.value, str) and el.value in HookManifestOverlapSpecification.KNOWN_TOOLS))
					elif isinstance(comp, ast.Constant) and isinstance(comp.value, str) and comp.value in HookManifestOverlapSpecification.KNOWN_TOOLS:
						found.add(comp.value)
		return frozenset(found) if found else default_tools
	# @used-by :meth:`HookManifestOverlapSpecification.__check_duplicate_entries()`
	# @used-by :meth:`HookManifestOverlapSpecification.__check_embedded_overlaps()`
	@staticmethod
	def __matched_tools(matcher: str, candidates: set[str]) -> set[str]:
		if '*' == matcher:
			r = {'*'}
		else:
			pat = re.compile(f'^(?:{matcher})$')
			r = {tok for tok in candidates if None is not pat.match(tok)}
		return r
	# @used-by :meth:`HookManifestOverlapSpecification.evaluate_manifest()`
	@classmethod
	def __matcher_candidates(cls, entries: list[dict[str, Any]]) -> set[str]:
		cands = set(cls.KNOWN_TOOLS)
		for entry in entries:
			matcher = str(entry.get('matcher') or '')
			if '*' != matcher:
				for alt in matcher.split('|'):
					tok = alt.strip()
					if tok and re.fullmatch(r'[A-Za-z0-9_.-]+', tok):
						cands.add(tok)
		return cands
	# @used-by :meth:`HookManifestOverlapSpecification.is_target()`
	# @used-by :meth:`HookManifestOverlapSpecification.verify_staged()`
	@staticmethod
	def __norm_rel(rel_path: str) -> str:
		r = str(rel_path or '').strip().replace('\\', '/')
		while r.startswith('./') or r.startswith('/'):
			r = r[2:] if r.startswith('./') else r[1:]
		return r
	# @used-by :meth:`HookManifestOverlapSpecification.__scan_embedded_in_tree()`
	@staticmethod
	def __reachable_class_methods(cls_node: ast.ClassDef, entry_name: str) -> list[ast.FunctionDef]:
		methods = {n.name: n for n in cls_node.body if isinstance(n, ast.FunctionDef)}
		queue = [entry_name] if entry_name in methods else []
		visited: set[str] = set()
		ordered: list[ast.FunctionDef] = []
		while queue:
			cur = queue.pop(0)
			if cur in visited:
				continue
			visited.add(cur)
			fn = methods[cur]
			ordered.append(fn)
			for sub in ast.walk(fn):
				if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Attribute) and sub.func.attr in methods and sub.func.attr not in visited:
					queue.append(sub.func.attr)
		return ordered
	# @used-by :meth:`HookManifestOverlapSpecification.verify_staged()`
	@staticmethod
	def __read_repo_text(repo: Path, rel: str, use_index: bool) -> str | None:
		if use_index:
			r = Enforcement.git_index_text(repo, rel)
		else:
			fp = repo / rel
			r = fp.read_text(encoding='utf-8', errors='replace') if fp.is_file() else None
		return r
	# @used-by :meth:`HookManifestOverlapSpecification.__eval_ast_compound()`
	@staticmethod
	def __same_class_call_name(node: ast.Call, methods: dict[str, ast.FunctionDef]) -> str | None:
		fn = node.func
		if isinstance(fn, ast.Attribute) and fn.attr in methods:
			r: str | None = fn.attr
		elif isinstance(fn, ast.Name) and fn.id in methods:
			r = fn.id
		else:
			r = None
		return r
	# @used-by :meth:`HookManifestOverlapSpecification.detect_embedded_gates()`
	@classmethod
	def __scan_embedded_in_tree(cls, tree: ast.Module) -> dict[str, frozenset[str]]:
		cls_node = next((n for n in tree.body if isinstance(n, ast.ClassDef) and 'RulesServerGate' == n.name), None)
		fns = cls.__reachable_class_methods(cls_node, 'run') if None is not cls_node else []
		found: dict[str, frozenset[str]] = {}
		for fn in fns:
			names = {n.id for n in ast.walk(fn) if isinstance(n, ast.Name)} | {a.name for n in ast.walk(fn) if isinstance(n, ast.ImportFrom) for a in n.names}
			for gate_cls, (script, default_tools) in cls.EMBEDDED_GATE_SCRIPTS.items():
				if gate_cls in names:
					found[script] = cls.__extract_guarded_tools(fn, default_tools)
		return found
	# @used-by :meth:`HookManifestOverlapSpecification.evaluate_manifest()`
	# @used-by :meth:`test_hook_startup_and_manifest_specs.HookStartupAndManifestSpecsTests.test_03_manifest_overlap_spec_detects_embedded_and_duplicate_dispatch()`
	@classmethod
	def detect_embedded_gates(cls, rules_server_gate_source: str | None) -> tuple[dict[str, frozenset[str]], list[str]]:
		if None is rules_server_gate_source:
			r: tuple[dict[str, frozenset[str]], list[str]] = ({script: tools for script, tools in cls.EMBEDDED_GATE_SCRIPTS.values()}, [])
		else:
			try:
				tree = ast.parse(rules_server_gate_source)
			except SyntaxError as exc:
				r = ({}, [f'HookManifestOverlapSpecification: syntax error in {cls.RULES_SERVER_GATE_PATH}: {exc.msg}'])
			else:
				r = (cls.__scan_embedded_in_tree(tree), [])
		return r
	# @used-by :meth:`HookManifestOverlapSpecification.verify_staged()`
	# @used-by :meth:`test_hook_startup_and_manifest_specs.HookStartupAndManifestSpecsTests.test_03_manifest_overlap_spec_detects_embedded_and_duplicate_dispatch()`
	@classmethod
	def evaluate_global_customization_source(cls, source: str, rules_server_gate_source: str | None=None, *, source_label: str=GLOBAL_CUSTOMIZATION_PATH) -> list[str]:
		try:
			tree = ast.parse(source or '')
		except SyntaxError as exc:
			r = [f'HookManifestOverlapSpecification: syntax error in {source_label}: {exc.msg}']
		else:
			cls_node = next((n for n in tree.body if isinstance(n, ast.ClassDef) and 'GlobalCustomizationManager' == n.name), None)
			methods = {n.name: n for n in cls_node.body if isinstance(n, ast.FunctionDef)} if None is not cls_node else {}
			if 'canonical_global_hooks' not in methods:
				r = [f'HookManifestOverlapSpecification: missing GlobalCustomizationManager.canonical_global_hooks in {source_label}']
			else:
				manifest = cls.__extract_callable_manifest(methods['canonical_global_hooks'], methods, {'canonical_global_hooks'})
				if isinstance(manifest, Mapping):
					r = cls.evaluate_manifest(manifest, rules_server_gate_source, source_label=source_label)
				else:
					r = [f'HookManifestOverlapSpecification: unable to statically resolve canonical_global_hooks() manifest in {source_label}']
		return r
	# @used-by :func:`Df.Harness.lib.snapshot_canary_ops._evaluate_hook_spec_report()`
	# @used-by :meth:`HookManifestOverlapSpecification.evaluate_global_customization_source()`
	# @used-by :meth:`HookManifestOverlapSpecification.evaluate_manifest_json()`
	# @used-by :meth:`HookManifestOverlapSpecification.is_satisfied_by()`
	# @used-by :meth:`test_hook_startup_and_manifest_specs.HookStartupAndManifestSpecsTests.test_03_manifest_overlap_spec_detects_embedded_and_duplicate_dispatch()`
	@classmethod
	def evaluate_manifest(cls, manifest: Mapping[str, Any], rules_server_gate_source: str | None=None, *, source_label: str=HOOKS_JSON_PATH) -> list[str]:
		if not isinstance(manifest, Mapping):
			r = [f'HookManifestOverlapSpecification: hook manifest must be a JSON object in {source_label}']
		else:
			embedded, parse_errs = cls.detect_embedded_gates(rules_server_gate_source)
			entries, entry_errs = cls.__extract_entries(manifest)
			cands = cls.__matcher_candidates(entries)
			r = parse_errs + entry_errs + cls.__check_duplicate_entries(entries, cands, source_label) + cls.__check_embedded_overlaps(entries, embedded, cands, source_label)
		return r
	# @used-by :meth:`HookManifestOverlapSpecification.verify_staged()`
	# @used-by :meth:`test_hook_startup_and_manifest_specs.HookStartupAndManifestSpecsTests.test_03_manifest_overlap_spec_detects_embedded_and_duplicate_dispatch()`
	@classmethod
	def evaluate_manifest_json(cls, raw_json: str, rules_server_gate_source: str | None=None, *, source_label: str=HOOKS_JSON_PATH) -> list[str]:
		try:
			parsed = json.loads(raw_json or '')
		except ValueError as exc:
			r = [f'HookManifestOverlapSpecification: invalid JSON in {source_label}: {exc}']
		else:
			r = cls.evaluate_manifest(parsed, rules_server_gate_source, source_label=source_label)
		return r
	# @used-by :meth:`test_hook_startup_and_manifest_specs.HookStartupAndManifestSpecsTests.test_03_manifest_overlap_spec_detects_embedded_and_duplicate_dispatch()`
	@classmethod
	def is_satisfied_by(cls, manifest: Mapping[str, Any], rules_server_gate_source: str | None=None) -> bool:
		return 0 == len(cls.evaluate_manifest(manifest, rules_server_gate_source))
	# @used-by :meth:`HookManifestOverlapSpecification.verify_staged()`
	@classmethod
	def is_target(cls, rel_path: str) -> bool:
		return cls.__norm_rel(rel_path) in cls.TARGET_PATHS
	# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.verify()`
	# @used-by :meth:`test_hook_startup_and_manifest_specs.HookStartupAndManifestSpecsTests.test_03_manifest_overlap_spec_detects_embedded_and_duplicate_dispatch()`
	@classmethod
	def verify_staged(cls, repo_root: Path, staged_paths: Sequence[str], *, use_index: bool=True) -> list[str]:
		touched = {cls.__norm_rel(p) for p in (staged_paths or ()) if cls.is_target(p)}
		r: list[str] = []
		if touched:
			repo = Path(repo_root).resolve()
			rg_src = cls.__read_repo_text(repo, cls.RULES_SERVER_GATE_PATH, use_index)
			if cls.HOOKS_JSON_PATH in touched or cls.RULES_SERVER_GATE_PATH in touched:
				hooks_raw = cls.__read_repo_text(repo, cls.HOOKS_JSON_PATH, use_index)
				if None is not hooks_raw:
					r.extend(cls.evaluate_manifest_json(hooks_raw, rg_src, source_label=cls.HOOKS_JSON_PATH))
			if cls.GLOBAL_CUSTOMIZATION_PATH in touched or cls.RULES_SERVER_GATE_PATH in touched:
				gcm_src = cls.__read_repo_text(repo, cls.GLOBAL_CUSTOMIZATION_PATH, use_index)
				if None is not gcm_src:
					r.extend(cls.evaluate_global_customization_source(gcm_src, rg_src, source_label=cls.GLOBAL_CUSTOMIZATION_PATH))
		return r
