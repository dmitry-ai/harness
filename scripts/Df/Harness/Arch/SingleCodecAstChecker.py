# 2026-12-20 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-20 "Filter comment-only diffs and harden Tier-0 architecture preflight": https://github.com/dmitry-ai/harness/issues/798
from __future__ import annotations
from pathlib import Path
import ast
import re
class SingleCodecAstChecker(ast.NodeVisitor):
	__ALLOWED_PREFIXES = ('scripts/Df/Core/Codec/', 'scripts/Df/Harness/Codec/')
	__BANNED_FENCE_STEMS = frozenset({'mask_fenced_lines', 'mask_fences', 'split_inline_code', 'step_fence', 'strip_fenced_blocks', 'strip_fences'})
	__BANNED_UNQUOTE_FUNCS = frozenset({'__unquote', '_unquote', 'unquote_shell'})
	__CYGDRIVE_RE_PAT = re.compile(r'/(?:\(\?:|\()?(?:cygdrive|mnt)\b')
	__DRIVE_CLASS_RE_PAT = re.compile(r'\[(?:a-z|a-za-z)\](?:\))?:')
	__FENCE_ALLOWED_PAIRS = frozenset({('scripts/Df/Harness/Issue/Linter.py', 'strip_fenced_blocks'), ('scripts/agent_tools/statements.py', '_mask_fenced_lines')})
	__FENCE_ALLOWED_PATHS = frozenset({'scripts/Df/Harness/lib/artifact_envelope_ops.py', 'scripts/Df/Harness/lib/grounding_md.py'})
	__FILE_ANCHOR_RE_PAT = re.compile(r'(?:\^|\\a)file:(?:/{3,}|//\+?/)')
	__INLINE_FLAGS_RE_PAT = re.compile(r'^(?:\(\?[a-z-]+\))+')
	__LEAD_SLASH_DRIVE_RE_PAT = re.compile(r'(?:\^|\\a)/(?:\+|\*|\{\d+,?\d*\})?(?:\(\?:|\(\?=|\()*\[(?:a-z|a-za-z)\](?:\))?:')
	__RE_ANCHORED_OR_SUB_FUNCS = frozenset({'fullmatch', 'match', 'sub', 'subn'})
	__RE_FUNCS = frozenset({'compile', 'findall', 'finditer', 'fullmatch', 'match', 'search', 'split', 'sub', 'subn'})
	__SELF_PATHS = frozenset({'scripts/Df/Harness/Arch/SingleCodecAstChecker.py', 'scripts/Df/Harness/Gate/SingleCodecAstVisitor.py'})
	__SHELL_CODEC_METHODS = frozenset({'unquote', 'unquote_literal'})
	__SHELL_CODEC_MOD = 'Df.Harness.Codec.ShellArgCodec'
	__UNESCAPE_PAIRS = frozenset({('\\"', '"'), ("\\'", "'")})
	# @used-by :meth:`SingleCodecAstChecker.evaluate_source()`
	def __init__(self, rel_path: str) -> None:
		self.__rel = self.norm_rel(rel_path)
		self.__re_mod_names: set[str] = set()
		self.__re_fn_map: dict[str, str] = {}
		self.__shell_codec_aliases: set[str] = set()
		self.__mod_str_consts: dict[str, str] = {}
		self.__str_consts: dict[str, str] = {}
		self.__class_outer_consts: dict[str, str] | None = None
		self.__enclosing_params: set[str] = set()
		self.__func_depth = 0
		self.violations: list[str] = []
	# @used-by :meth:`SingleCodecAstChecker.__collect_mod_str_consts()`
	# @used-by :meth:`SingleCodecAstChecker.__record_str_assign()`
	@staticmethod
	def __assign_targets_and_value(node: ast.AST) -> tuple[list[str], ast.AST | None]:
		if isinstance(node, ast.Assign):
			r: tuple[list[str], ast.AST | None] = ([t.id for t in node.targets if isinstance(t, ast.Name)], node.value)
		elif isinstance(node, (ast.AnnAssign, ast.NamedExpr)) and isinstance(node.target, ast.Name):
			r = ([node.target.id], node.value)
		else:
			r = ([], None)
		return r
	# @used-by :meth:`SingleCodecAstChecker.__collect_imports()`
	# @used-by :meth:`SingleCodecAstChecker.__collect_mod_str_consts()`
	# @used-by :meth:`SingleCodecAstChecker.__record_str_assign()`
	@classmethod
	def __binding_names(cls, node: ast.AST) -> set[str]:
		r: set[str] = set()
		if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
			r.add(node.name)
		elif isinstance(node, ast.Assign):
			r.update((n for tgt in node.targets for n in cls.__extract_target_names(tgt)))
		elif isinstance(node, (ast.AnnAssign, ast.AugAssign, ast.NamedExpr, ast.For, ast.AsyncFor)):
			r.update(cls.__extract_target_names(node.target))
		elif isinstance(node, (ast.With, ast.AsyncWith)):
			r.update((n for item in node.items for n in cls.__extract_target_names(item.optional_vars)))
		else:
			r.update(cls.__named_clause_bindings(node))
		return r
	# @used-by :meth:`SingleCodecAstChecker.visit_Call()`
	def __check_re_call(self, node: ast.Call) -> None:
		re_fn = self.__re_call_name(node)
		if None is not re_fn:
			pat_node = self.__extract_re_pattern_arg(node)
			pat = self.__resolve_str_with(pat_node, self.__str_consts) if None is not pat_node else None
			if None is not pat and self.__is_prohibited_uri_regex(pat, re_fn):
				self.violations.append(f'SingleCodecAstVisitor: prohibited duplicate URI/path codec regex ({re_fn}) in {self.__rel}:{node.lineno}; use Df.Core.Codec.FileUriCodec or Df.Harness.Codec.PathUriCodec')
	# @used-by :meth:`SingleCodecAstChecker.visit_Call()`
	def __check_replace_call(self, node: ast.Call) -> None:
		fn = node.func
		if isinstance(fn, ast.Attribute) and 'replace' == fn.attr and 2 <= len(node.args):
			old = self.__resolve_str_with(node.args[0], self.__str_consts)
			new = self.__resolve_str_with(node.args[1], self.__str_consts)
			if (old, new) in self.__UNESCAPE_PAIRS:
				self.violations.append(f'SingleCodecAstVisitor: prohibited ad-hoc quote unescaping .replace({old!r}, {new!r}) in {self.__rel}:{node.lineno}; use Df.Harness.Codec.ShellArgCodec or structured decoding')
	# @used-by :meth:`SingleCodecAstChecker.__visit_func_scope()`
	def __check_unquote_func(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
		if node.name in self.__BANNED_UNQUOTE_FUNCS and (not self.__is_canonical_shell_delegator(node)):
			self.violations.append(f'SingleCodecAstVisitor: prohibited duplicate shell unquoting helper `{node.name}` in {self.__rel}:{node.lineno}; use Df.Harness.Codec.ShellArgCodec')
		elif node.name.lstrip('_') in self.__BANNED_FENCE_STEMS and self.__rel not in self.__FENCE_ALLOWED_PATHS and (self.__rel, node.name) not in self.__FENCE_ALLOWED_PAIRS:
			self.violations.append(f'SingleCodecAstVisitor: prohibited duplicate CommonMark fence helper `{node.name}` in {self.__rel}:{node.lineno}; use Df.Harness.lib.artifact_envelope_ops or Df.Harness.lib.grounding_md')
	# @used-by :meth:`SingleCodecAstChecker.visit_Module()`
	def __collect_imports(self, tree: ast.Module) -> None:
		top_ids = {id(stmt) for stmt in tree.body}
		shadowed: set[str] = set()
		has_star = False
		for node in ast.walk(tree):
			if isinstance(node, ast.Import):
				self.__record_import(node, shadowed)
			elif isinstance(node, ast.ImportFrom):
				has_star = self.__record_import_from(node, id(node) in top_ids, shadowed) or has_star
			else:
				shadowed.update(self.__binding_names(node))
		if has_star:
			self.__shell_codec_aliases.clear()
		else:
			self.__shell_codec_aliases -= shadowed
	# @used-by :meth:`SingleCodecAstChecker.visit_Module()`
	def __collect_mod_str_consts(self, tree: ast.Module) -> None:
		counts: dict[str, int] = {}
		vals: dict[str, str] = {}
		for stmt in tree.body:
			for name in self.__binding_names(stmt):
				counts[name] = counts.get(name, 0) + 1
			t_names, val_node = self.__assign_targets_and_value(stmt)
			val = self.__resolve_str_with(val_node, vals) if t_names and None is not val_node else None
			if None is not val:
				vals.update({name: val for name in t_names})
		self.__mod_str_consts = {k: v for k, v in vals.items() if 1 == counts.get(k, 0)}
	# @used-by :meth:`SingleCodecAstChecker.__check_re_call()`
	@staticmethod
	def __extract_re_pattern_arg(node: ast.Call) -> ast.AST | None:
		return node.args[0] if node.args else next((kw.value for kw in node.keywords if 'pattern' == kw.arg), None)
	# @used-by :meth:`SingleCodecAstChecker.__binding_names()`
	@classmethod
	def __extract_target_names(cls, target: ast.AST | None) -> list[str]:
		if isinstance(target, ast.Name):
			r = [target.id]
		elif isinstance(target, (ast.Tuple, ast.List)):
			r = [name for elt in target.elts for name in cls.__extract_target_names(elt)]
		elif isinstance(target, ast.Starred):
			r = cls.__extract_target_names(target.value)
		else:
			r = []
		return r
	# @used-by :meth:`SingleCodecAstChecker.__check_unquote_func()`
	def __is_canonical_shell_delegator(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
		r = False
		if 1 == len(node.body) and isinstance(node.body[0], ast.Return) and isinstance(node.body[0].value, ast.Call):
			call = node.body[0].value
			fn = call.func
			params = self.__param_names(node.args)
			blocked = params | self.__enclosing_params
			is_codec = isinstance(fn, ast.Attribute) and isinstance(fn.value, ast.Name) and fn.value.id in self.__shell_codec_aliases and (fn.value.id not in blocked) and fn.attr in self.__SHELL_CODEC_METHODS
			r = is_codec and all((isinstance(arg, ast.Name) and arg.id in params for arg in call.args)) and all((isinstance(kw.value, ast.Name) and kw.value.id in params for kw in call.keywords))
		return r
	# @used-by :meth:`SingleCodecAstChecker.__check_re_call()`
	@classmethod
	def __is_prohibited_uri_regex(cls, pat_text: str, re_fn: str) -> bool:
		clean = cls.__INLINE_FLAGS_RE_PAT.sub('', pat_text.lower())
		return bool(cls.__LEAD_SLASH_DRIVE_RE_PAT.search(clean) or cls.__CYGDRIVE_RE_PAT.search(clean) or 'file:///+' in clean or 'file:/{3' in clean or cls.__FILE_ANCHOR_RE_PAT.search(clean) or ('file:///' in clean and (re_fn in cls.__RE_ANCHORED_OR_SUB_FUNCS or cls.__DRIVE_CLASS_RE_PAT.search(clean))))
	# @used-by :meth:`SingleCodecAstChecker.__binding_names()`
	@staticmethod
	def __named_clause_bindings(node: ast.AST) -> set[str]:
		raw = node.rest if hasattr(ast, 'MatchMapping') and isinstance(node, ast.MatchMapping) else (node.name if isinstance(node, ast.ExceptHandler) or (hasattr(ast, 'MatchAs') and isinstance(node, (ast.MatchAs, ast.MatchStar))) else None)
		return {raw} if isinstance(raw, str) else set()
	# @used-by :meth:`SingleCodecAstChecker.__is_canonical_shell_delegator()`
	# @used-by :meth:`SingleCodecAstChecker.__visit_func_scope()`
	@staticmethod
	def __param_names(args: ast.arguments) -> set[str]:
		return {a.arg for a in (*args.posonlyargs, *args.args, *args.kwonlyargs, args.vararg, args.kwarg) if None is not a}
	# @used-by :meth:`SingleCodecAstChecker.__check_re_call()`
	def __re_call_name(self, call: ast.Call) -> str | None:
		fn = call.func
		if isinstance(fn, ast.Attribute) and isinstance(fn.value, ast.Name) and fn.value.id in self.__re_mod_names and fn.attr in self.__RE_FUNCS:
			r: str | None = fn.attr
		elif isinstance(fn, ast.Name) and fn.id in self.__re_fn_map:
			r = self.__re_fn_map[fn.id]
		else:
			r = None
		return r
	# @used-by :meth:`SingleCodecAstChecker.__collect_imports()`
	def __record_import(self, node: ast.Import, shadowed: set[str]) -> None:
		for alias in node.names:
			shadowed.add(alias.asname or alias.name.split('.', 1)[0])
			if 're' == alias.name:
				self.__re_mod_names.add(alias.asname or 're')
	# @used-by :meth:`SingleCodecAstChecker.__collect_imports()`
	def __record_import_from(self, node: ast.ImportFrom, is_top_level: bool, shadowed: set[str]) -> bool:
		is_abs = 0 == (node.level or 0)
		has_star = False
		for alias in node.names:
			local = alias.asname or alias.name
			if '*' == alias.name:
				has_star = True
			elif is_abs and is_top_level and self.__SHELL_CODEC_MOD == node.module and 'ShellArgCodec' == alias.name:
				self.__shell_codec_aliases.add(local)
			else:
				shadowed.add(local)
				if is_abs and 're' == node.module and alias.name in self.__RE_FUNCS:
					self.__re_fn_map[local] = alias.name
		return has_star
	# @used-by :meth:`SingleCodecAstChecker.visit_AnnAssign()`
	# @used-by :meth:`SingleCodecAstChecker.visit_Assign()`
	# @used-by :meth:`SingleCodecAstChecker.visit_NamedExpr()`
	def __record_str_assign(self, node: ast.AST) -> None:
		t_names, val_node = self.__assign_targets_and_value(node)
		val = self.__resolve_str_with(val_node, self.__str_consts) if t_names and None is not val_node else None
		for name in self.__binding_names(node):
			if None is not val and name in t_names:
				self.__str_consts[name] = val
			else:
				self.__str_consts.pop(name, None)
	# @used-by :meth:`SingleCodecAstChecker.__check_re_call()`
	# @used-by :meth:`SingleCodecAstChecker.__check_replace_call()`
	# @used-by :meth:`SingleCodecAstChecker.__collect_mod_str_consts()`
	# @used-by :meth:`SingleCodecAstChecker.__record_str_assign()`
	@classmethod
	def __resolve_str_with(cls, node: ast.AST, env: dict[str, str]) -> str | None:
		r: str | None = None
		if isinstance(node, ast.Constant) and isinstance(node.value, str):
			r = node.value
		elif isinstance(node, ast.Name):
			r = env.get(node.id)
		elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
			left, right = (cls.__resolve_str_with(node.left, env), cls.__resolve_str_with(node.right, env))
			if None is not left and None is not right:
				r = left + right
		elif isinstance(node, ast.JoinedStr):
			parts = [v.value for v in node.values if isinstance(v, ast.Constant) and isinstance(v.value, str)]
			r = ''.join(parts) if parts else None
		return r
	# @used-by :meth:`SingleCodecAstChecker.visit_AsyncFunctionDef()`
	# @used-by :meth:`SingleCodecAstChecker.visit_FunctionDef()`
	def __visit_func_scope(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
		self.__check_unquote_func(node)
		saved_consts = dict(self.__str_consts)
		saved_outer = self.__class_outer_consts
		saved_params = set(self.__enclosing_params)
		base = saved_outer if None is not saved_outer else self.__str_consts
		self.__str_consts = {**self.__mod_str_consts, **base} if 0 == self.__func_depth else dict(base)
		self.__class_outer_consts = None
		params = self.__param_names(node.args)
		for pname in params:
			self.__str_consts.pop(pname, None)
		self.__enclosing_params |= params
		self.__func_depth += 1
		self.generic_visit(node)
		self.__func_depth -= 1
		self.__enclosing_params = saved_params
		self.__class_outer_consts = saved_outer
		self.__str_consts = saved_consts
	# @used-by :meth:`Df.Harness.Arch.PrePrepareStaticGate.PrePrepareStaticGate.__filter_code_budgets()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.StagedAstGuardsCheck.StagedAstGuardsCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Gate.SingleCodecAstVisitor.SingleCodecAstVisitor.verify_staged()`
	# @used-by :meth:`SingleCodecAstChecker.scan_tree()`
	# @used-by :meth:`test_single_codec_boundary.SingleCodecBoundaryTests.test_canonical_codec_paths_and_target_filtering()`
	# @used-by :meth:`test_single_codec_boundary.SingleCodecBoundaryTests.test_evaluate_source_rejects_violations_and_allows_legitimate_patterns()`
	# @used-by :meth:`test_single_codec_boundary.SingleCodecBoundaryTests.test_scope_isolation_self_rebinding_anti_spoofing_and_capture_variants()`
	# @used-by :meth:`test_wave4_tier0_arch_gates.Wave4Tier0ArchGatesTests.test_04_preprepare_invokes_single_codec_ast_visitor_and_blocks_duplicate_fence_helpers()`
	# @uses :meth:`SingleCodecAstChecker.visit_AnnAssign()`
	# @uses :meth:`SingleCodecAstChecker.visit_Assign()`
	# @uses :meth:`SingleCodecAstChecker.visit_AsyncFunctionDef()`
	# @uses :meth:`SingleCodecAstChecker.visit_Call()`
	# @uses :meth:`SingleCodecAstChecker.visit_ClassDef()`
	# @uses :meth:`SingleCodecAstChecker.visit_FunctionDef()`
	# @uses :meth:`SingleCodecAstChecker.visit_Module()`
	# @uses :meth:`SingleCodecAstChecker.visit_NamedExpr()`
	@classmethod
	def evaluate_source(cls, source: str, *, rel_path: str) -> list[str]:
		rel = cls.norm_rel(rel_path)
		if not cls.is_target(rel):
			r: list[str] = []
		else:
			try:
				tree = ast.parse(source or '')
			except SyntaxError as exc:
				r = [f'SingleCodecAstVisitor: syntax error in {rel}: {exc.msg}']
			else:
				visitor = cls(rel)
				visitor.visit(tree)
				r = visitor.violations
		return r
	# @used-by :meth:`Df.Harness.Aspect.Checks.StagedAstGuardsCheck.StagedAstGuardsCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Gate.SingleCodecAstVisitor.SingleCodecAstVisitor.verify_staged()`
	# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.__is_spec_target()`
	# @used-by :meth:`SingleCodecAstChecker.evaluate_source()`
	# @used-by :meth:`SingleCodecAstChecker.scan_tree()`
	# @used-by :meth:`test_single_codec_boundary.SingleCodecBoundaryTests.test_canonical_codec_paths_and_target_filtering()`
	@classmethod
	def is_target(cls, rel_path: str) -> bool:
		rel = cls.norm_rel(rel_path)
		return rel.startswith('scripts/') and rel.endswith('.py') and (not rel.startswith(cls.__ALLOWED_PREFIXES)) and (rel not in cls.__SELF_PATHS)
	# @used-by :meth:`Df.Harness.Gate.SingleCodecAstVisitor.SingleCodecAstVisitor.verify_staged()`
	# @used-by :meth:`SingleCodecAstChecker.__init__()`
	# @used-by :meth:`SingleCodecAstChecker.evaluate_source()`
	# @used-by :meth:`SingleCodecAstChecker.is_target()`
	@staticmethod
	def norm_rel(rel_path: str) -> str:
		r = str(rel_path or '').strip().replace('\\', '/')
		while r.startswith('./') or r.startswith('/'):
			r = r[2:] if r.startswith('./') else r[1:]
		return r
	# @used-by :meth:`test_single_codec_boundary.SingleCodecBoundaryTests.test_whole_scripts_tree_has_zero_codec_boundary_violations()`
	# @used-by :meth:`test_wave4_tier0_arch_gates.Wave4Tier0ArchGatesTests.test_04_preprepare_invokes_single_codec_ast_visitor_and_blocks_duplicate_fence_helpers()`
	@classmethod
	def scan_tree(cls, repo_root: Path) -> list[str]:
		root = Path(repo_root).resolve()
		scripts_dir = root / 'scripts'
		errs: list[str] = []
		if scripts_dir.is_dir():
			for pyf in sorted(scripts_dir.rglob('*.py')):
				rel = pyf.relative_to(root).as_posix()
				if cls.is_target(rel):
					errs.extend(cls.evaluate_source(pyf.read_text(encoding='utf-8', errors='replace'), rel_path=rel))
		return errs
	# @used-by :meth:`SingleCodecAstChecker.evaluate_source()`
	def visit_AnnAssign(self, node: ast.AnnAssign) -> None:
		self.generic_visit(node)
		self.__record_str_assign(node)
	# @used-by :meth:`SingleCodecAstChecker.evaluate_source()`
	def visit_Assign(self, node: ast.Assign) -> None:
		self.generic_visit(node)
		self.__record_str_assign(node)
	# @used-by :meth:`SingleCodecAstChecker.evaluate_source()`
	def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
		self.__visit_func_scope(node)
	# @used-by :meth:`SingleCodecAstChecker.evaluate_source()`
	def visit_Call(self, node: ast.Call) -> None:
		self.__check_re_call(node)
		self.__check_replace_call(node)
		self.generic_visit(node)
	# @used-by :meth:`SingleCodecAstChecker.evaluate_source()`
	def visit_ClassDef(self, node: ast.ClassDef) -> None:
		saved = dict(self.__str_consts)
		saved_outer = self.__class_outer_consts
		if None is saved_outer:
			self.__class_outer_consts = saved
		self.generic_visit(node)
		self.__class_outer_consts = saved_outer
		self.__str_consts = saved
	# @used-by :meth:`SingleCodecAstChecker.evaluate_source()`
	def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
		self.__visit_func_scope(node)
	# @used-by :meth:`SingleCodecAstChecker.evaluate_source()`
	def visit_Module(self, node: ast.Module) -> None:
		self.__collect_imports(node)
		self.__collect_mod_str_consts(node)
		self.generic_visit(node)
	# @used-by :meth:`SingleCodecAstChecker.evaluate_source()`
	def visit_NamedExpr(self, node: ast.NamedExpr) -> None:
		self.generic_visit(node)
		self.__record_str_assign(node)
