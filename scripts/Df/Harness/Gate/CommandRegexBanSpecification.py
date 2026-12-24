# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Sequence
from pathlib import Path
from Df.Harness.Tdd.Enforcement import Enforcement
import ast
# 2026-12-07 "Encapsulate CLI lazy_imports and add CommandRegexBanSpecification": https://github.com/dmitry-ai/harness/issues/567
class CommandRegexBanSpecification:
	PROSE_REGEX_ALLOWLIST = frozenset({
		('scripts/Df/Harness/Gate/BatchSynthesisGate.py', '__WRITE_CALL_RE'),
		# 2026-12-18 "Replace EXTERNAL_WRITE_INTENT_RE with RepoOwnershipSpecification and update EXEC-1/SCOPE-2 rules": https://github.com/dmitry-ai/harness/issues/784
		('scripts/Df/Harness/Gate/RulesAuditChecker.py', '__CODEX_LEAK_RE'),
		('scripts/Df/Harness/Git/GitReadAudit.py', '_ARGV_LIST_RE'),
		('scripts/Df/Harness/Git/GitReadAudit.py', '_EXEC_CMD_RE'),
		('scripts/Df/Harness/Grounding/CliCommandAuditor.py', '_CLI_CMD_RE'),
		('scripts/Df/Harness/Grounding/CliCommandAuditor.py', '_CONCRETE_TARGET_RE'),
		('scripts/Df/Harness/Grounding/CliCommandAuditor.py', '_DOMAIN_ARG_RE'),
		('scripts/Df/Harness/Issue/DiagnosticRepoScopeSpecification.py', '__CLI_PY_CMD_RE'),
		('scripts/Df/Harness/Tdd/RatchetGuard.py', 'SKIP_MARKER_RE'),
	})
	__BANNED_CLI_SCRIPTS = ('build_analyses', 'df_github_issue', 'harness', 'record_step', 'upwork_project', 'validate_step')
	__BANNED_PAT_TOKENS = (
		'&&|\\|\\|',
		'--auto' + 'connect',
		'--browser' + '-url',
		'--browser' + 'url',
		'/dev' + 'tools/',
		'/json/(?:list|version)',
		'add-content',
		'gh(?:\\.exe)?\\s+api',
		'gh(?:\\.exe)?\\s+issue',
		'gh\\s+api',
		'gh\\s+issue',
		'git_optional_locks',
		'invoke-restmethod',
		'invoke-webrequest',
		'nxcli' + '\\.io',
		'out-file',
		'prepare-experiment',
		'python(?:3)?',
		'python\\s+-c',
		'python\\s+-m',
		'remote-debugging-port',
		'remove-item',
		'set-content',
		'shadow-replay',
		'shutil\\.rmtree',
		'ss' + 'h\\.exe',
		'test-watchdog',
		'worktree-land',
		'worktree\\s+remove',
		'write_' + 'text|write_' + 'bytes',
		'writeallbytes',
		'writealltext',
	)
	__BANNED_SYMBOLS = frozenset({
		'HARNESS_WATCHDOG_PREFIX_RE',
		'RIGGED_FAILURE_RE',
		'_ADHOC_HTTP_CLIENT_RE',
		'_CDP_PROTOCOL_RE',
		'_GIT_SEG_RE',
		'_HARNESS_CLI_RE',
		'_KB_PERSIST_CMD_RE',
		'_OPT_LOCKS_RE',
		'_PY_INLINE_RE',
		'_RAW_WT_REMOVE_RE',
		'_SANCTIONED_HTTP_RUNNER_RE',
		'_SERVICE_CMD_RE',
		'_SHADOW_CLI_RE',
		'_SHELL_DELETE_RE',
		'_SHELL_KB_WRITE_RE',
		'_TOKEN_RE',
		'__AUTO_CONN_RE',
	})
	__RE_FUNCS = frozenset({'compile', 'findall', 'finditer', 'fullmatch', 'match', 'search', 'split', 'sub'})
	__SELF_PATH = 'scripts/Df/Harness/Gate/CommandRegexBanSpecification.py'
	# @used-by :meth:`CommandRegexBanSpecification.__scan_tree_calls()`
	@staticmethod
	def __collect_re_aliases(tree: ast.Module) -> tuple[set[str], set[str]]:
		mod_names, fn_names = (set(), set())
		for node in ast.walk(tree):
			if isinstance(node, ast.Import):
				for alias in node.names:
					if 're' == alias.name:
						mod_names.add(alias.asname or 're')
			elif isinstance(node, ast.ImportFrom) and 're' == node.module:
				for alias in node.names:
					if alias.name in CommandRegexBanSpecification.__RE_FUNCS:
						fn_names.add(alias.asname or alias.name)
		return (mod_names, fn_names)
	# @used-by :meth:`CommandRegexBanSpecification.evaluate_source()`
	@staticmethod
	def __find_shlex_imports(tree: ast.Module, rel: str) -> list[str]:
		errs: list[str] = []
		for node in ast.walk(tree):
			if isinstance(node, ast.Import) and any(('shlex' == a.name or a.name.startswith('shlex.') for a in node.names)):
				errs.append(f'CommandRegexBanSpecification: prohibited shlex import in {rel}:{node.lineno}; use Df.Harness.Command.ShellLexer/CommandParser')
			elif isinstance(node, ast.ImportFrom) and ('shlex' == node.module or str(node.module or '').startswith('shlex.')):
				errs.append(f'CommandRegexBanSpecification: prohibited shlex import in {rel}:{node.lineno}; use Df.Harness.Command.ShellLexer/CommandParser')
		return errs
	# @used-by :meth:`CommandRegexBanSpecification.__scan_tree_calls()`
	@staticmethod
	def __is_re_call(call: ast.Call, mod_names: set[str], fn_names: set[str]) -> bool:
		fn = call.func
		by_mod = isinstance(fn, ast.Attribute) and isinstance(fn.value, ast.Name) and fn.value.id in mod_names and fn.attr in CommandRegexBanSpecification.__RE_FUNCS
		by_fn = isinstance(fn, ast.Name) and fn.id in fn_names
		return by_mod or by_fn
	# @used-by :meth:`CommandRegexBanSpecification.evaluate_source()`
	# @used-by :meth:`CommandRegexBanSpecification.is_target()`
	# @used-by :meth:`CommandRegexBanSpecification.verify_staged()`
	@staticmethod
	def __norm_rel(rel_path: str) -> str:
		r = str(rel_path or '').strip().replace('\\', '/')
		while r.startswith('./') or r.startswith('/'):
			r = r[2:] if r.startswith('./') else r[1:]
		return r
	# @used-by :meth:`CommandRegexBanSpecification.__scan_tree_calls()`
	@classmethod
	def __pattern_is_banned(cls, pat_text: str) -> bool:
		low = pat_text.lower()
		has_tok = any((tok in low for tok in cls.__BANNED_PAT_TOKENS))
		has_cli_py = ('.py' in low) and any((sc in low for sc in cls.__BANNED_CLI_SCRIPTS))
		has_git_cmd = ('\\bgit' in low or 'git(?:\\.exe)?' in low) and any((k in low for k in ('\\s+add', '\\s+commit', '\\s+push', '\\s+rm', '\\s+status', '\\s+worktree')))
		has_net_cli = any((k in low for k in ('\\bcurl', '\\bwget'))) and '\\s+' in low
		return has_tok or has_cli_py or has_git_cmd or has_net_cli
	# @used-by :meth:`CommandRegexBanSpecification.verify_staged()`
	@staticmethod
	def __read_target_text(repo: Path, rel: str, use_index: bool) -> str | None:
		if use_index:
			r = Enforcement.git_index_text(repo, rel)
		else:
			fp = repo / rel
			r = fp.read_text(encoding='utf-8', errors='replace') if fp.is_file() else None
		return r
	# @used-by :meth:`CommandRegexBanSpecification.__scan_tree_calls()`
	@classmethod
	def __resolve_pattern_text(cls, node: ast.AST) -> str | None:
		r: str | None = None
		if isinstance(node, ast.Constant) and isinstance(node.value, str):
			r = node.value
		elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
			left, right = (cls.__resolve_pattern_text(node.left), cls.__resolve_pattern_text(node.right))
			if None is not left and None is not right:
				r = left + right
		elif isinstance(node, ast.JoinedStr):
			parts = [v.value for v in node.values if isinstance(v, ast.Constant) and isinstance(v.value, str)]
			r = ''.join(parts) if parts else None
		return r
	# @used-by :meth:`CommandRegexBanSpecification.evaluate_source()`
	@classmethod
	def __scan_tree_calls(cls, tree: ast.Module, rel: str) -> list[str]:
		mod_names, fn_names = cls.__collect_re_aliases(tree)
		assign_syms = cls.__symbol_by_call_id(tree)
		errs: list[str] = []
		for node in ast.walk(tree):
			if isinstance(node, ast.Call) and cls.__is_re_call(node, mod_names, fn_names) and node.args:
				sym = assign_syms.get(id(node), '')
				if (rel, sym) in cls.PROSE_REGEX_ALLOWLIST:
					continue
				pat = cls.__resolve_pattern_text(node.args[0]) or ''
				if sym in cls.__BANNED_SYMBOLS or (pat and cls.__pattern_is_banned(pat)):
					label = sym or 'inline re.*'
					errs.append(f'CommandRegexBanSpecification: prohibited command-parsing regex ({label}) in {rel}:{node.lineno}; use Df.Harness.Command.CommandParser/ShellLexer')
		return errs
	# @used-by :meth:`CommandRegexBanSpecification.__scan_tree_calls()`
	@staticmethod
	def __symbol_by_call_id(tree: ast.Module) -> dict[int, str]:
		mapping: dict[int, str] = {}
		for node in ast.walk(tree):
			if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call):
				for tgt in node.targets:
					if isinstance(tgt, ast.Name):
						mapping[id(node.value)] = tgt.id
			elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and isinstance(node.value, ast.Call):
				mapping[id(node.value)] = node.target.id
		return mapping
	# @used-by :meth:`CommandRegexBanSpecification.scan_tree()`
	# @used-by :meth:`CommandRegexBanSpecification.verify_staged()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.StagedAstGuardsCheck.StagedAstGuardsCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Gate.CommandRegexBanPreToolGate.CommandRegexBanPreToolGate.check()`
	# @used-by :meth:`test_command_regex_ban.TestCommandRegexBanAndCliLazyImports.test_specification_catches_shlex_and_command_regex_regressions()`
	@classmethod
	def evaluate_source(cls, source: str, *, rel_path: str) -> list[str]:
		rel = cls.__norm_rel(rel_path)
		if not cls.is_target(rel):
			r: list[str] = []
		else:
			try:
				tree = ast.parse(source or '')
			except SyntaxError:
				r = []
			else:
				r = cls.__find_shlex_imports(tree, rel) + cls.__scan_tree_calls(tree, rel)
		return r
	# @used-by :meth:`CommandRegexBanSpecification.evaluate_source()`
	# @used-by :meth:`CommandRegexBanSpecification.scan_tree()`
	# @used-by :meth:`CommandRegexBanSpecification.verify_staged()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.StagedAstGuardsCheck.StagedAstGuardsCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Gate.CommandRegexBanPreToolGate.CommandRegexBanPreToolGate.check()`
	# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.__is_spec_target()`
	@classmethod
	def is_target(cls, rel_path: str) -> bool:
		rel = cls.__norm_rel(rel_path)
		return rel.startswith('scripts/') and rel.endswith('.py') and (not rel.startswith('scripts/Df/Harness/Command/')) and cls.__SELF_PATH != rel
	# @used-by :meth:`test_command_regex_ban.TestCommandRegexBanAndCliLazyImports.test_whole_scripts_tree_has_zero_shlex_or_command_regex_violations()`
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
	# @used-by :meth:`test_staged_gates_aspect_engine.StagedGatesAspectEngineTests.test_03_staged_checks_enforce_hook_specs_ast_guards_and_gate_policy_invariants()`
	@classmethod
	def verify_staged(cls, repo_root: Path, staged_paths: Sequence[str], *, use_index: bool=True) -> list[str]:
		repo = Path(repo_root).resolve()
		errs: list[str] = []
		for raw_rel in staged_paths or ():
			rel = cls.__norm_rel(raw_rel)
			if cls.is_target(rel):
				text = cls.__read_target_text(repo, rel, use_index)
				if None is not text:
					errs.extend(cls.evaluate_source(text, rel_path=rel))
		return errs
