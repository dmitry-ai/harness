# 2026-12-09 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-09 "Implement GatePolicyInvariantSpecification and wire into StagedGates": https://github.com/dmitry-ai/harness/issues/644
from __future__ import annotations
from collections.abc import Sequence
from pathlib import Path
from Df.Harness.Review.PromptBiasSpecification import PromptBiasSpecification
from Df.Harness.Review.ReportContract import REPORT_CONTRACT, REVIEW_SCHEMA
from Df.Harness.Tdd.Enforcement import Enforcement
import ast
import json
class GatePolicyInvariantSpecification:
	__BUILDER_PATH = 'scripts/Df/Harness/Review/ReviewerPromptBuilder.py'
	__CEILING_CONSTS = frozenset({'DEFAULT_MAX_CHECKPOINTS', 'DEFAULT_MAX_TOOL_STEPS', 'DEFAULT_MAX_WINDOW_5H_STEPS', 'MAX_CHECKPOINTS', 'MAX_TOOL_STEPS', 'MAX_WINDOW_5H_STEPS'})
	__CEILING_KEYS = frozenset({'max_checkpoints', 'max_tool_steps', 'max_window_5h_tool_steps'})
	__EXACT_TARGETS = frozenset({'scripts/Df/Harness/Analysis/SchemaHelp.py', 'scripts/Df/Harness/Completion/BudgetEvaluator.py', 'scripts/Df/Harness/Review/ReviewerPromptBuilder.py', 'scripts/Df/Harness/lib/hook_markdown_ops.py', 'scripts/Df/Harness/lib/trace_review.py', 'skills/upwork-init/references/review.example.json'})
	__GATE_PREFIXES = ('scripts/Df/Harness/Gate/', 'scripts/agent_tools/gates/')
	# 2026-12-24 "Retire legacy regex consent and journal opt-out parsers into AspectCatalog": https://github.com/dmitry-ai/harness/issues/874
	# 2026-12-24 "Enforce RefusalBannerSpecification and semantic AskQuestionGate while retiring LitePromptSpecification": https://github.com/dmitry-ai/harness/issues/881
	__LITE_SANCTIONED = frozenset({'scripts/Df/Harness/Gate/AskQuestionGate.py', 'scripts/Df/Harness/Gate/GateEnforcementPolicy.py', 'scripts/Df/Harness/Gate/LiteOverrideCli.py', 'scripts/Df/Harness/Gate/LiteOverrideStore.py', 'scripts/agent_tools/gates/ask_question_gate.py'})
	__RETIRED_IMPORT_NAMES = frozenset({'TurnBudgetPreToolGate', 'dfh_check_turn_budget_gate', 'turn_budget'})
	__RETIRED_SYMBOLS = frozenset({'TurnBudgetPreToolGate', 'dfh_check_turn_budget_gate'})
	__REVIEW_JSON_PATH = 'skills/upwork-init/references/review.example.json'
	__SCHEMA_HELP_PATH = 'scripts/Df/Harness/Analysis/SchemaHelp.py'
	__SELF_PATH = 'scripts/Df/Harness/Gate/GatePolicyInvariantSpecification.py'
	__TRACE_BIAS_FUNCS = ('dfh_collect_prompt_bias_issues', 'dfh_prompt_bias_issues')
	__TRACE_REVIEW_PATH = 'scripts/Df/Harness/lib/trace_review.py'
	# 2026-12-09 "Implement GatePolicyInvariantSpecification and wire into StagedGates": https://github.com/dmitry-ai/harness/issues/644
	# @used-by :meth:`GatePolicyInvariantSpecification.__check_python()`
	# @used-by :meth:`GatePolicyInvariantSpecification.__check_schema_help()`
	@classmethod
	def __check_builder_neutrality(cls, tree: ast.AST, rel: str) -> list[str]:
		spec = PromptBiasSpecification('upwork')
		return [f'GatePolicyInvariantSpecification: {rel}:{ln} biased prompt literal: {m}' for ln, txt in cls.__iter_str_exprs(tree) for m in spec.issues(txt)]
	# 2026-12-09 "Implement GatePolicyInvariantSpecification and wire into StagedGates": https://github.com/dmitry-ai/harness/issues/644
	# @used-by :meth:`GatePolicyInvariantSpecification.__check_gate_policy()`
	@classmethod
	def __check_ceiling_dict(cls, node: ast.Dict, rel: str) -> list[str]:
		errs: list[str] = []
		for key_node, val_node in zip(node.keys, node.values):
			if isinstance(key_node, ast.Constant) and isinstance(key_node.value, str):
				key = key_node.value
				if key in cls.__CEILING_KEYS and (not (isinstance(val_node, ast.Constant) and (None is val_node.value))):
					errs.append(f'GatePolicyInvariantSpecification: {rel}:{node.lineno} non-null volume ceiling {key!r}')
				elif 'graceful_checkpoint_required' == key and (not (isinstance(val_node, ast.Constant) and (False is val_node.value))):
					errs.append(f'GatePolicyInvariantSpecification: {rel}:{node.lineno} non-false graceful_checkpoint_required prohibited')
		return errs
	# 2026-12-09 "Implement GatePolicyInvariantSpecification and wire into StagedGates": https://github.com/dmitry-ai/harness/issues/644
	# @used-by :meth:`GatePolicyInvariantSpecification.__check_python()`
	@classmethod
	def __check_gate_policy(cls, tree: ast.Module, rel: str) -> list[str]:
		errs: list[str] = []
		for node in ast.walk(tree):
			if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in cls.__RETIRED_SYMBOLS:
				errs.append(f'GatePolicyInvariantSpecification: {rel}:{node.lineno} retired turn-budget gate symbol {node.name!r}')
			elif isinstance(node, (ast.Import, ast.ImportFrom)):
				errs.extend(cls.__check_retired_import(node, rel))
			elif isinstance(node, (ast.Assign, ast.AnnAssign)):
				errs.extend(cls.__check_retired_assign(node, rel))
			elif isinstance(node, ast.Dict):
				errs.extend(cls.__check_ceiling_dict(node, rel))
		errs.extend(cls.__check_gate_strings(tree, rel))
		return errs
	# @used-by :meth:`GatePolicyInvariantSpecification.__check_gate_policy()`
	@classmethod
	def __check_gate_strings(cls, tree: ast.Module, rel: str) -> list[str]:
		check_lite = rel not in cls.__LITE_SANCTIONED
		errs: list[str] = []
		for lineno, text in cls.__iter_str_exprs(tree):
			if 'turn_budget' == text:
				errs.append(f"GatePolicyInvariantSpecification: {rel}:{lineno} retired PreToolUse module key 'turn_budget'")
			if check_lite:
				norm = ' '.join(text.lower().replace('-', ' ').split())
				if 'one shot lite permission' in norm:
					errs.append(f'GatePolicyInvariantSpecification: {rel}:{lineno} unsolicited one-shot lite permission prompt outside sanctioned lite modules')
		return errs
	# @used-by :meth:`GatePolicyInvariantSpecification.__check_review_json_items()`
	@staticmethod
	def __check_json_section(items: list, section: str, key: str, rel: str) -> list[str]:
		errs: list[str] = []
		for item in items:
			if not isinstance(item, dict):
				errs.append(f'GatePolicyInvariantSpecification: {rel} {section} entries must be JSON objects')
			else:
				miss = [f for f in REPORT_CONTRACT[key] if f not in item]
				if miss:
					errs.append(f'GatePolicyInvariantSpecification: {rel} {section} item missing fields: {miss}')
		return errs
	# @used-by :meth:`GatePolicyInvariantSpecification.evaluate_source()`
	@classmethod
	def __check_python(cls, source: str, rel: str) -> list[str]:
		try:
			tree = ast.parse(source, filename=rel)
		except SyntaxError as exc:
			r = [f'GatePolicyInvariantSpecification: {rel}:{exc.lineno or 1} syntax error: {exc.msg}']
		else:
			if cls.__SCHEMA_HELP_PATH == rel:
				r = cls.__check_schema_help(tree, rel)
			elif cls.__BUILDER_PATH == rel:
				r = cls.__check_builder_neutrality(tree, rel)
			elif cls.__TRACE_REVIEW_PATH == rel:
				r = cls.__check_trace_review(tree, rel)
			else:
				r = cls.__check_gate_policy(tree, rel)
		return r
	# @used-by :meth:`GatePolicyInvariantSpecification.__check_gate_policy()`
	@classmethod
	def __check_retired_assign(cls, node: ast.Assign | ast.AnnAssign, rel: str) -> list[str]:
		errs: list[str] = []
		val = node.value
		is_non_null = None is not val and (not (isinstance(val, ast.Constant) and (None is val.value)))
		if is_non_null:
			targets = [node.target] if isinstance(node, ast.AnnAssign) else list(node.targets)
			for tgt in targets:
				for name in cls.__target_names(tgt):
					if name.lstrip('_') in cls.__CEILING_CONSTS:
						errs.append(f'GatePolicyInvariantSpecification: {rel}:{node.lineno} static volume ceiling constant {name!r}')
		return errs
	# @used-by :meth:`GatePolicyInvariantSpecification.__check_gate_policy()`
	@classmethod
	def __check_retired_import(cls, node: ast.Import | ast.ImportFrom, rel: str) -> list[str]:
		errs: list[str] = []
		names = [a.name for a in node.names]
		if isinstance(node, ast.ImportFrom) and node.module:
			names.append(node.module)
		for raw in names:
			if any((sym == raw or raw.endswith(f'.{sym}') for sym in cls.__RETIRED_IMPORT_NAMES)):
				errs.append(f'GatePolicyInvariantSpecification: {rel}:{node.lineno} retired turn-budget import {raw!r}')
		return errs
	# @used-by :meth:`GatePolicyInvariantSpecification.evaluate_source()`
	@classmethod
	def __check_review_json(cls, source: str, rel: str) -> list[str]:
		errs: list[str] = []
		try:
			doc = json.loads(source)
		except ValueError as exc:
			errs.append(f'GatePolicyInvariantSpecification: {rel} invalid JSON: {exc}')
		else:
			if not isinstance(doc, dict):
				errs.append(f'GatePolicyInvariantSpecification: {rel} root must be a JSON object')
			else:
				missing = [f for f in REPORT_CONTRACT['falsifier_required_top_level_fields'] if f not in doc]
				if missing:
					errs.append(f'GatePolicyInvariantSpecification: {rel} missing required review fields: {missing}')
				if REVIEW_SCHEMA != doc.get('schema_version'):
					errs.append(f'GatePolicyInvariantSpecification: {rel} schema_version must be {REVIEW_SCHEMA}')
				errs.extend(cls.__check_review_json_items(doc, rel))
				errs.extend((f'GatePolicyInvariantSpecification: {rel} biased review template: {m}' for m in PromptBiasSpecification('upwork').issues(source)))
		return errs
	# @used-by :meth:`GatePolicyInvariantSpecification.__check_review_json()`
	@classmethod
	def __check_review_json_items(cls, doc: dict, rel: str) -> list[str]:
		errs: list[str] = []
		for section, key in (('findings', 'finding_fields'), ('disproved_claims', 'disproved_claim_fields')):
			items = doc.get(section)
			if section in doc and (not isinstance(items, list)):
				errs.append(f'GatePolicyInvariantSpecification: {rel} {section} must be a JSON array')
			elif isinstance(items, list):
				errs.extend(cls.__check_json_section(items, section, key, rel))
		return errs
	# 2026-12-09 "Implement GatePolicyInvariantSpecification and wire into StagedGates": https://github.com/dmitry-ai/harness/issues/644
	# @used-by :meth:`GatePolicyInvariantSpecification.__check_python()`
	@classmethod
	def __check_schema_help(cls, tree: ast.Module, rel: str) -> list[str]:
		review_fn = next((n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and '__review' == n.name), None)
		if None is review_fn:
			r = [f'GatePolicyInvariantSpecification: {rel} missing __review method']
		else:
			r = cls.__check_builder_neutrality(review_fn, rel)
			bindings = cls.__local_assigns(review_fn)
			examples = [v for n in ast.walk(review_fn) if isinstance(n, ast.Dict) for k, v in zip(n.keys, n.values) if isinstance(k, ast.Constant) and 'minimal_example' == k.value]
			if not examples:
				r.append(f'GatePolicyInvariantSpecification: {rel}:{review_fn.lineno} __review missing minimal_example')
			for ex in examples:
				r.extend(cls.__check_schema_help_example(ex, bindings, rel) if isinstance(ex, ast.Dict) else [f'GatePolicyInvariantSpecification: {rel}:{review_fn.lineno} minimal_example must be an inline dict'])
		return r
	# @used-by :meth:`GatePolicyInvariantSpecification.__check_schema_help()`
	@classmethod
	def __check_schema_help_example(cls, ex_dict: ast.Dict, bindings: dict[str, ast.AST], rel: str) -> list[str]:
		pairs = {k.value: v for k, v in zip(ex_dict.keys, ex_dict.values) if isinstance(k, ast.Constant) and isinstance(k.value, str)}
		errs: list[str] = []
		missing = [f for f in REPORT_CONTRACT['falsifier_required_top_level_fields'] if f not in pairs]
		if missing:
			errs.append(f'GatePolicyInvariantSpecification: {rel}:{ex_dict.lineno} minimal_example missing required fields: {missing}')
		sv = pairs.get('schema_version')
		if None is not sv and (not (isinstance(sv, ast.Name) and 'REVIEW_SCHEMA' == sv.id)) and (not (isinstance(sv, ast.Constant) and REVIEW_SCHEMA == sv.value)):
			errs.append(f'GatePolicyInvariantSpecification: {rel}:{ex_dict.lineno} minimal_example schema_version must equal REVIEW_SCHEMA ({REVIEW_SCHEMA})')
		errs.extend(cls.__check_schema_help_result(pairs.get('result'), rel, ex_dict.lineno))
		errs.extend(cls.__check_schema_help_list(pairs.get('findings'), bindings, 'findings', 'finding_fields', rel, ex_dict.lineno, allow_empty=False))
		errs.extend(cls.__check_schema_help_list(pairs.get('disproved_claims'), bindings, 'disproved_claims', 'disproved_claim_fields', rel, ex_dict.lineno, allow_empty=True))
		return errs
	# @used-by :meth:`GatePolicyInvariantSpecification.__check_schema_help_example()`
	@classmethod
	def __check_schema_help_list(cls, node: ast.AST | None, bindings: dict[str, ast.AST], section: str, key: str, rel: str, lineno: int, *, allow_empty: bool) -> list[str]:
		errs: list[str] = []
		if None is not node and (not isinstance(node, ast.List)):
			errs.append(f'GatePolicyInvariantSpecification: {rel}:{lineno} minimal_example {section} must be a list literal')
		elif isinstance(node, ast.List):
			if (not allow_empty) and 0 == len(node.elts):
				errs.append(f'GatePolicyInvariantSpecification: {rel}:{lineno} minimal_example hardcodes empty {section}=[]')
			for elt in node.elts:
				if not isinstance(elt, ast.Dict):
					if not (isinstance(elt, ast.Name) and elt.id in bindings and cls.__refs_contract_key(bindings[elt.id], key)):
						errs.append(f'GatePolicyInvariantSpecification: {rel}:{lineno} minimal_example {section} entry must be a dict literal or REPORT_CONTRACT[{key!r}] binding')
				else:
					miss = cls.__missing_ast_keys(elt, key)
					if miss:
						errs.append(f'GatePolicyInvariantSpecification: {rel}:{lineno} minimal_example {section} item missing fields: {miss}')
		return errs
	# @used-by :meth:`GatePolicyInvariantSpecification.__check_schema_help_example()`
	@classmethod
	def __check_schema_help_result(cls, node: ast.AST | None, rel: str, lineno: int) -> list[str]:
		res_txt = cls.__eval_str_expr(node) if None is not node else None
		if None is not res_txt:
			r = [f'GatePolicyInvariantSpecification: {rel}:{lineno} minimal_example result drift: {m}' for m in PromptBiasSpecification('upwork').issues(f'"result": "{res_txt}"')]
		else:
			r = [f'GatePolicyInvariantSpecification: {rel}:{lineno} minimal_example result must be a neutral string or REPORT_CONTRACT[result_options]'] if None is not node and (not cls.__refs_contract_key(node, 'result_options')) else []
		return r
	# @used-by :meth:`GatePolicyInvariantSpecification.__check_python()`
	@classmethod
	def __check_trace_review(cls, tree: ast.Module, rel: str) -> list[str]:
		errs: list[str] = []
		has_import = any((isinstance(n, ast.ImportFrom) and 'Df.Harness.Review.PromptBiasSpecification' == n.module and any(('PromptBiasSpecification' == a.name for a in n.names)) for n in ast.walk(tree)))
		funcs = {n.name: n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name in cls.__TRACE_BIAS_FUNCS}
		for fn_name in cls.__TRACE_BIAS_FUNCS:
			fn = funcs.get(fn_name)
			if None is fn:
				errs.append(f'GatePolicyInvariantSpecification: {rel} missing required {fn_name}')
			elif not (has_import and any((isinstance(sub, ast.Call) and isinstance(sub.func, ast.Name) and 'PromptBiasSpecification' == sub.func.id for sub in ast.walk(fn)))):
				errs.append(f'GatePolicyInvariantSpecification: {rel}:{fn.lineno} {fn_name} must delegate to PromptBiasSpecification')
		return errs
	# @used-by :meth:`GatePolicyInvariantSpecification.__iter_str_exprs()`
	@classmethod
	def __collect_str_exprs(cls, node: ast.AST, out: list[tuple[int, str]]) -> None:
		txt = cls.__eval_str_expr(node) if isinstance(node, (ast.Constant, ast.JoinedStr, ast.BinOp)) else None
		if None is not txt:
			if txt.strip():
				out.append((getattr(node, 'lineno', 1), txt))
			children = cls.__str_expr_children(node)
		else:
			children = list(ast.iter_child_nodes(node))
		for child in children:
			cls.__collect_str_exprs(child, out)
	# @used-by :meth:`GatePolicyInvariantSpecification.__eval_str_expr()`
	@staticmethod
	def __eval_joined(node: ast.JoinedStr) -> str:
		return ''.join((v.value if isinstance(v, ast.Constant) and isinstance(v.value, str) else ' <expr> ' for v in node.values))
	# @used-by :meth:`GatePolicyInvariantSpecification.__check_schema_help_result()`
	# @used-by :meth:`GatePolicyInvariantSpecification.__collect_str_exprs()`
	# @used-by :meth:`GatePolicyInvariantSpecification.__str_expr_children()`
	@classmethod
	def __eval_str_expr(cls, node: ast.AST) -> str | None:
		r: str | None = None
		if isinstance(node, ast.Constant) and isinstance(node.value, str):
			r = node.value
		elif isinstance(node, ast.JoinedStr):
			r = cls.__eval_joined(node)
		elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
			left, right = (cls.__eval_str_expr(node.left), cls.__eval_str_expr(node.right))
			if None is not left or (None is not right):
				r = (' <expr> ' if None is left else left) + (' <expr> ' if None is right else right)
		return r
	# @used-by :meth:`GatePolicyInvariantSpecification.__check_builder_neutrality()`
	# @used-by :meth:`GatePolicyInvariantSpecification.__check_gate_strings()`
	@classmethod
	def __iter_str_exprs(cls, tree: ast.AST) -> list[tuple[int, str]]:
		out: list[tuple[int, str]] = []
		cls.__collect_str_exprs(tree, out)
		return out
	# 2026-12-09 "Implement GatePolicyInvariantSpecification and wire into StagedGates": https://github.com/dmitry-ai/harness/issues/644
	# @used-by :meth:`GatePolicyInvariantSpecification.__check_schema_help()`
	@staticmethod
	def __local_assigns(fn: ast.AST) -> dict[str, ast.AST]:
		return {t.id: n.value for n in ast.walk(fn) if isinstance(n, ast.Assign) for t in n.targets if isinstance(t, ast.Name)}
	# 2026-12-09 "Implement GatePolicyInvariantSpecification and wire into StagedGates": https://github.com/dmitry-ai/harness/issues/644
	# @used-by :meth:`GatePolicyInvariantSpecification.__check_schema_help_list()`
	@staticmethod
	def __missing_ast_keys(elt: ast.Dict, key: str) -> list[str]:
		keys = {k.value for k in elt.keys if isinstance(k, ast.Constant) and isinstance(k.value, str)}
		return [f for f in REPORT_CONTRACT[key] if f not in keys]
	# @used-by :meth:`GatePolicyInvariantSpecification.evaluate_source()`
	# @used-by :meth:`GatePolicyInvariantSpecification.is_target()`
	# @used-by :meth:`GatePolicyInvariantSpecification.verify_staged()`
	@staticmethod
	def __norm_rel(rel_path: str) -> str:
		r = str(rel_path or '').strip().replace('\\', '/')
		while r.startswith('./') or r.startswith('/'):
			r = r[2:] if r.startswith('./') else r[1:]
		return r
	# 2026-12-09 "Implement GatePolicyInvariantSpecification and wire into StagedGates": https://github.com/dmitry-ai/harness/issues/644
	# @used-by :meth:`GatePolicyInvariantSpecification.__check_schema_help_list()`
	# @used-by :meth:`GatePolicyInvariantSpecification.__check_schema_help_result()`
	@staticmethod
	def __refs_contract_key(node: ast.AST, key: str) -> bool:
		return any((isinstance(n, ast.Subscript) and isinstance(n.value, ast.Name) and 'REPORT_CONTRACT' == n.value.id and isinstance(n.slice, ast.Constant) and key == n.slice.value for n in ast.walk(node)))
	# @used-by :meth:`GatePolicyInvariantSpecification.__collect_str_exprs()`
	@classmethod
	def __str_expr_children(cls, node: ast.AST) -> list[ast.AST]:
		if isinstance(node, ast.JoinedStr):
			r = [v.value for v in node.values if isinstance(v, ast.FormattedValue)]
		elif isinstance(node, ast.BinOp):
			r = []
			for s in (node.left, node.right):
				r.extend([s] if None is cls.__eval_str_expr(s) else cls.__str_expr_children(s))
		else:
			r = []
		return r
	# @used-by :meth:`GatePolicyInvariantSpecification.__check_retired_assign()`
	@classmethod
	def __target_names(cls, target: ast.AST) -> list[str]:
		if isinstance(target, ast.Name):
			r = [target.id]
		elif isinstance(target, ast.Attribute):
			r = [target.attr]
		elif isinstance(target, (ast.Tuple, ast.List)):
			r = [n for elt in target.elts for n in cls.__target_names(elt)]
		else:
			r = []
		return r
	# 2026-12-09 "Implement GatePolicyInvariantSpecification and wire into StagedGates": https://github.com/dmitry-ai/harness/issues/644
	# @used-by :meth:`Df.Harness.Aspect.Checks.StagedGatePolicyCheck.StagedGatePolicyCheck.evaluate()`
	# @used-by :meth:`GatePolicyInvariantSpecification.verify_staged()`
	# @used-by :meth:`test_gate_policy_invariant_spec.GatePolicyInvariantSpecTests.test_01_target_filtering_and_sanctioned_lite_preservation()`
	# @used-by :meth:`test_gate_policy_invariant_spec.GatePolicyInvariantSpecTests.test_02_rejects_client_volume_ceilings_and_unsolicited_lite_prompts()`
	# @used-by :meth:`test_gate_policy_invariant_spec.GatePolicyInvariantSpecTests.test_03_rejects_review_template_schema_and_bias_drift()`
	# @used-by :meth:`test_gate_policy_invariant_spec.GatePolicyInvariantSpecTests.test_06_compound_string_neutrality_and_fail_closed_schema_checks()`
	# @used-by :meth:`test_gate_policy_invariant_spec.GatePolicyInvariantSpecTests.test_07_recursive_binop_children_and_fail_closed_non_dict_or_non_string_schema_entries()`
	@classmethod
	def evaluate_source(cls, source: str, *, rel_path: str) -> list[str]:
		rel = cls.__norm_rel(rel_path)
		return [] if not cls.is_target(rel) else (cls.__check_review_json(source, rel) if cls.__REVIEW_JSON_PATH == rel else cls.__check_python(source, rel))
	# @used-by :meth:`Df.Harness.Aspect.Checks.StagedGatePolicyCheck.StagedGatePolicyCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.__is_spec_target()`
	# @used-by :meth:`GatePolicyInvariantSpecification.evaluate_source()`
	# @used-by :meth:`GatePolicyInvariantSpecification.verify_staged()`
	# @used-by :meth:`test_gate_policy_invariant_spec.GatePolicyInvariantSpecTests.test_01_target_filtering_and_sanctioned_lite_preservation()`
	@classmethod
	def is_target(cls, rel_path: str) -> bool:
		rel = cls.__norm_rel(rel_path)
		return cls.__SELF_PATH != rel and (rel in cls.__EXACT_TARGETS or (rel.endswith('.py') and rel.startswith(cls.__GATE_PREFIXES)))
	# @used-by :meth:`test_gate_policy_invariant_spec.GatePolicyInvariantSpecTests.test_05_whole_repository_tree_has_zero_gate_policy_invariant_violations()`
	@classmethod
	def scan_tree(cls, repo_root: Path) -> list[str]:
		root = Path(repo_root).resolve()
		rels = [p.relative_to(root).as_posix() for pfx in cls.__GATE_PREFIXES if (root / pfx).is_dir() for p in sorted((root / pfx).rglob('*.py'))]
		rels.extend((e for e in sorted(cls.__EXACT_TARGETS) if (root / e).is_file()))
		return cls.verify_staged(root, sorted(dict.fromkeys(rels)), use_index=False)
	# @used-by :meth:`GatePolicyInvariantSpecification.scan_tree()`
	# @used-by :meth:`test_gate_policy_invariant_spec.GatePolicyInvariantSpecTests.test_04_git_index_isolation_and_staged_gates_integration()`
	@classmethod
	def verify_staged(cls, repo_root: Path, staged_paths: Sequence[str], *, use_index: bool=True) -> list[str]:
		root, errs = (Path(repo_root).resolve(), [])
		for rel in (cls.__norm_rel(raw) for raw in staged_paths if cls.is_target(raw)):
			path = root / rel
			text = Enforcement.git_index_text(root, rel) if use_index else (path.read_text(encoding='utf-8') if path.is_file() else None)
			if None is not text:
				errs.extend(cls.evaluate_source(text, rel_path=rel))
		return errs
